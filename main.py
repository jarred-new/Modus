"""
Mirrorless-style camera app for Android - starter skeleton.

Layout is split across three .kv files, all sitting next to this one:
    main.kv       shared look (lens chip, shutter button)
    portrait.kv   vertical layout   -> PortraitScreen
    landscape.kv  horizontal layout -> LandscapeScreen

This file holds the behaviour plus the small root widget that swaps between
the two layouts when the phone is rotated:
    - mounting the Camera4Kivy preview (or a placeholder off-device)
    - runtime CAMERA permission
    - lens selection
    - shutter capture

Add your own features on top of these four pieces.

Notes
-----
Camera4Kivy saves captures into app storage and reports the path through
`filepath_callback`. Pushing that file into the shared gallery (MediaStore)
is left out here on purpose - see photo_saved() for the hook.
"""

import os

from kivy.app import App
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.lang import Builder
from kivy.properties import BooleanProperty, NumericProperty, StringProperty
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.utils import platform

IS_ANDROID = platform == "android"

HERE = os.path.dirname(os.path.abspath(__file__))

# Order matters: the layout files use the classes defined in main.kv.
KV_FILES = ("main.kv", "portrait.kv", "landscape.kv")

# Matches the background colour in main.kv, so any leftover letterbox padding
# blends in rather than showing up as a black slab.
BACKGROUND = (0.06, 0.06, 0.07, 1)

try:
    from camera4kivy import Preview
except Exception:
    Preview = None


if Preview is not None:

    class FillPreview(Preview):
        """Preview that covers its box instead of letterboxing inside it.

        Camera4Kivy always fits the whole frame into the widget and pads the
        remainder with `letterbox_color`, which is the behaviour a camera app
        does not want - the frame should reach the edges of the viewfinder.

        The library calls `canvas_instructions_callback` once per frame with
        the live texture and the box it was fitted into. Drawing that texture
        again, centre cropped to the widget, covers the padding. Cropping is
        what a phone camera does: the preview fills the screen and the edges
        beyond it are simply out of frame. Captures are unaffected - they come
        straight from the sensor at full frame.
        """

        def __init__(self, **kwargs):
            kwargs.setdefault("letterbox_color", BACKGROUND)
            super().__init__(**kwargs)
            self._fill = None

        def canvas_instructions_callback(self, texture, tex_size, tex_pos):
            if texture is None:
                return
            box_w, box_h = self.size
            # tex_size is the fitted frame, so its shape is the frame's shape,
            # already accounting for sensor rotation. A negative width means
            # the library mirrored the frame for a front facing camera.
            frame_w, frame_h = abs(tex_size[0]), tex_size[1]
            if min(box_w, box_h, frame_w, frame_h) <= 0:
                return

            # Largest centred slice of the frame with the box's shape.
            scale = max(box_w / frame_w, box_h / frame_h)
            u = (box_w / scale) / frame_w
            v = (box_h / scale) / frame_h
            u0, v0 = (1 - u) / 2, (1 - v) / 2
            u1, v1 = u0 + u, v0 + v
            if tex_size[0] < 0:
                u0, u1 = 1 - u0, 1 - u1

            if self._fill is None:
                with self.canvas.after:
                    Color(1, 1, 1, 1)
                    self._fill = Rectangle()

            # The library hands over a region of its frame buffer, so map the
            # crop through that region's uv window rather than assuming the
            # whole texture.
            ux, uy = texture.uvpos
            uw, uh = texture.uvsize

            def u_map(t):
                return ux + t * uw

            def v_map(t):
                return uy + t * uh

            self._fill.texture = texture
            self._fill.pos = self.pos
            self._fill.size = self.size
            self._fill.tex_coords = (
                u_map(u0), v_map(v0),
                u_map(u1), v_map(v0),
                u_map(u1), v_map(v1),
                u_map(u0), v_map(v1),
            )

# Shown in the lens strip. Add or remove entries and update main.kv to match.
LENSES = None
if IS_ANDROID:
    from jnius import autoclass

    PythonActivity = autoclass('org.kivy.android.PythonActivity')
    Context = autoclass('android.content.Context')
    CameraCharacteristics = autoclass('android.hardware.camera2.CameraCharacteristics')
    
    def get_android_lenses():
        activity = PythonActivity.mActivity
        camera_manager = activity.getSystemService(Context.CAMERA_SERVICE)
        lenses = {}
    
        for cam_id in camera_manager.getCameraIdList():
            chars = camera_manager.getCameraCharacteristics(cam_id)
            facing = chars.get(CameraCharacteristics.LENS_FACING)
            focal_lengths = chars.get(CameraCharacteristics.LENS_INFO_AVAILABLE_FOCAL_LENGTHS)
            
            # facing: 0 = FRONT, 1 = BACK, 2 = EXTERNAL
            lenses[cam_id] = {
                'facing': facing,
                'focal_lengths': list(focal_lengths) if focal_lengths else []
            }
            return lenses
    
    LENSES = get_android_lenses()
else:
    LENSES = ["24mm", "35mm", "50mm", "85mm"] # Dummy when runned from Desktop


# The widest chip in the strip is the 1x reference, so 50mm on a 24mm base is
# a little over 2x. CameraX wants a zoom ratio rather than a focal length, and
# clamps whatever it is given to the sensor's real range.
ZOOM_BASE_MM = 24.0


def lens_zoom_ratio(lens):
    """Zoom ratio for a chip label such as '50mm'. Bad labels fall back to 1x."""
    digits = ""
    for char in str(lens):
        if char.isdigit() or char == ".":
            digits += char
        elif digits:
            break
    try:
        mm = float(digits)
    except ValueError:
        return 1.0
    if mm <= 0:
        return 1.0
    return max(1.0, mm / ZOOM_BASE_MM)


# ---------------------------------------------------------------------------
# Permissions
# ---------------------------------------------------------------------------


def request_camera_permission(callback):
    """Call callback(True/False) once CAMERA is granted or refused."""
    if not IS_ANDROID:
        callback(True)
        return
    try:
        from android.permissions import (
            Permission,
            check_permission,
            request_permissions,
        )
    except Exception:
        callback(False)
        return

    if check_permission(Permission.CAMERA):
        callback(True)
        return

    def _result(_permissions, grants):
        callback(bool(grants) and all(grants))

    request_permissions([Permission.CAMERA], _result)


# ---------------------------------------------------------------------------
# Camera surface
# ---------------------------------------------------------------------------


class CameraView(FloatLayout):
    """Holds the live preview, or a placeholder when there is no camera.

    Fires `on_saved` with the captured file path so the screen can react.
    """

    __events__ = ("on_saved",)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.preview = None
        if Preview is not None and IS_ANDROID:
            try:
                self.preview = FillPreview(filepath_callback=self._file_ready)
            except Exception:
                self.preview = None
        if self.preview is None:
            # Desktop / missing provider: keep the layout usable.
            # FloatLayout only positions children that declare pos_hint, so
            # the placeholder gets an explicit centred hint and is sized by
            # its texture.
            self.preview = Label(
                text="NO CAMERA FEED",
                color=(0.5, 0.5, 0.55, 1),
                size_hint=(None, None),
            )
            self.preview.bind(
                texture_size=lambda inst, val: setattr(inst, "size", val)
            )
            self.preview.pos_hint = {"center_x": 0.5, "center_y": 0.5}
        self.add_widget(self.preview)

    # -- lifecycle --------------------------------------------------------

    def start(self):
        if not hasattr(self.preview, "connect_camera"):
            return
        try:
            self.preview.connect_camera()
        except Exception:
            pass

    def stop(self):
        if not hasattr(self.preview, "disconnect_camera"):
            return
        try:
            self.preview.disconnect_camera()
        except Exception:
            pass

    # -- capture ----------------------------------------------------------

    def capture(self):
        """Trigger a photo. Returns False when no camera is attached."""
        if not hasattr(self.preview, "capture_photo"):
            return False
        try:
            self.preview.capture_photo()
            return True
        except Exception:
            return False

    # -- zoom -------------------------------------------------------------

    def zoom_to(self, ratio):
        """Ask the camera for `ratio` magnification (2.0 is 2x).

        Returns False when there is nothing to zoom, which is the normal case
        on desktop. camera4kivy's public Preview only offers a relative zoom,
        so this uses the absolute call on the platform preview underneath it:
        the library starts the camera at mid range, which would make a
        relative step land somewhere different on every phone.
        """
        target = max(1.0, float(ratio))
        inner = getattr(self.preview, "preview", None)
        zoom_abs = getattr(inner, "zoom_abs", None)
        if zoom_abs is None:
            return False
        try:
            zoom_abs(target)
        except Exception:
            return False
        return True

    def _file_ready(self, filepath):
        self.dispatch("on_saved", filepath)

    def on_saved(self, filepath):
        pass


# ---------------------------------------------------------------------------
# Screen
# ---------------------------------------------------------------------------


class CameraScreen(FloatLayout):
    """Behaviour shared by both orientations - no layout of its own.

    The widgets it talks to (the CameraView with id `camera`, the status label,
    the shutter) are declared in portrait.kv and landscape.kv. Both files keep
    the same ids and bind to the same methods, so this class does not care
    which orientation is on screen.
    """

    active_lens = StringProperty("35mm")
    status = StringProperty("STARTING")
    shots = NumericProperty(0)
    camera_ready = BooleanProperty(False)

    # -- camera -----------------------------------------------------------

    def start_camera(self):
        self.status = "REQUESTING CAMERA"
        request_camera_permission(self._permission_result)

    def _permission_result(self, granted):
        if not granted:
            self.status = "CAMERA PERMISSION DENIED"
            return
        self.ids.camera.start()
        self.camera_ready = True
        self.status = "READY"

    def stop_camera(self):
        self.camera_ready = False
        self.ids.camera.stop()

    # -- controls ---------------------------------------------------------

    def select_lens(self, lens):
        """Lens chip tapped: highlight it and zoom to match its focal length."""
        self.active_lens = lens
        ratio = lens_zoom_ratio(lens)
        if self.ids.camera.zoom_to(ratio):
            self.status = "LENS %s  %.1fx" % (lens, ratio)
        else:
            self.status = "LENS " + lens
        # Hook point: a chip backed by a physically different rear camera
        # would call select_camera() on the preview instead of zooming.

    def take_photo(self):
        if not self.camera_ready:
            self.status = "CAMERA NOT READY"
            return
        if self.ids.camera.capture():
            self.status = "CAPTURING"
        else:
            self.status = "CAPTURE FAILED"

    def photo_saved(self, filepath):
        """Called by CameraView once a file exists on disk."""
        self.shots += 1
        self.status = "SAVED " + os.path.basename(filepath)
        # Hook point: copy `filepath` into MediaStore to reach the gallery.
        Clock.schedule_once(lambda dt: setattr(self, "status", "READY"), 1.5)


# ---------------------------------------------------------------------------
# Orientation
# ---------------------------------------------------------------------------


class PortraitScreen(CameraScreen):
    """Upright layout. Body lives in portrait.kv."""


class LandscapeScreen(CameraScreen):
    """Sideways layout. Body lives in landscape.kv."""


class RootLayout(FloatLayout):
    """Hosts the landscape screen.

    The app is locked to landscape in buildozer.spec, so there is no rotation
    to react to and this always mounts LandscapeScreen. PortraitScreen and
    portrait.kv are kept in the tree so switching back is a one line change.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._camera_started = False
        self.screen = LandscapeScreen()
        self.add_widget(self.screen)

    # The app talks to the root, and the root forwards to whichever screen
    # happens to be mounted right now.

    def start_camera(self):
        self._camera_started = True
        if self.screen is not None:
            self.screen.start_camera()

    def stop_camera(self):
        self._camera_started = False
        if self.screen is not None:
            self.screen.stop_camera()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------


class MirrorlessApp(App):
    def build(self):
        for name in KV_FILES:
            Builder.load_file(os.path.join(HERE, name))
        return RootLayout()

    def on_start(self):
        # Connecting after on_start is what Camera4Kivy expects on Android.
        Clock.schedule_once(lambda dt: self.root.start_camera(), 0.3)

    def on_pause(self):
        self.root.stop_camera()
        return True

    def on_resume(self):
        self.root.start_camera()


if __name__ == "__main__":
    MirrorlessApp().run()
