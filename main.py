"""
Mirrorless-style camera app for Android - starter skeleton.

Layout lives in main.kv. This file only holds behaviour:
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
from kivy.lang import Builder
from kivy.properties import BooleanProperty, NumericProperty, StringProperty
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.utils import platform

IS_ANDROID = platform == "android"

try:
    from camera4kivy import Preview
except Exception:
    Preview = None

# Shown in the lens strip. Add or remove entries and update main.kv to match.
LENSES = ["24mm", "35mm", "50mm", "85mm"]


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
                self.preview = Preview(filepath_callback=self._file_ready)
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

    def _file_ready(self, filepath):
        self.dispatch("on_saved", filepath)

    def on_saved(self, filepath):
        pass


# ---------------------------------------------------------------------------
# Screen
# ---------------------------------------------------------------------------


class CameraScreen(FloatLayout):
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
        self.active_lens = lens
        self.status = "LENS " + lens
        # Hook point: real switching would call select_camera() on the
        # preview, or apply a crop / zoom for a simulated focal length.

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
# App
# ---------------------------------------------------------------------------


class MirrorlessApp(App):
    def build(self):
        Builder.load_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.kv"))
        return CameraScreen()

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
