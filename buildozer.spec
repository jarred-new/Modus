[app]

# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------
title = Modus
package.name = modus
package.domain = org.modus

# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,json,ttf,otf

# Build scaffolding, not app content. camerax_provider is cloned at build time
# (locally and in CI) and must never be packaged into the APK.
source.exclude_dirs = camerax_provider,.git,.github,.buildozer,bin,__pycache__

version = 0.1.0

# ---------------------------------------------------------------------------
# Python dependencies
# ---------------------------------------------------------------------------
# camera4kivy gets its CameraX bindings through the provider hook below.
# Optional later: gestures4kivy (pinch zoom / tap focus), numpy (frame math).
requirements = python3,kivy,camera4kivy,pyjnius

# ---------------------------------------------------------------------------
# Orientation / window
# ---------------------------------------------------------------------------
orientation = landscape
fullscreen = 1
android.hide_status_bar = True

# ---------------------------------------------------------------------------
# Android SDK / NDK
# ---------------------------------------------------------------------------
# Bump android.api if CameraX or the Play Store demands it; each change makes
# the first CI build slower because the SDK platform is re-downloaded.
android.api = 33
android.minapi = 21
android.ndk_api = 21

# One arch keeps CI builds fast. Add armeabi-v7a only if you need 32-bit
# hardware; an armeabi-v7a-only build crashes on 64-bit devices.
android.archs = arm64-v8a

# Required in CI: nobody is there to accept the SDK licence prompt.
android.accept_sdk_license = True

# ---------------------------------------------------------------------------
# Permissions
# ---------------------------------------------------------------------------
android.permissions = CAMERA
# android.permissions = CAMERA,READ_MEDIA_IMAGES

# ---------------------------------------------------------------------------
# Camera4Kivy / CameraX provider hook
# ---------------------------------------------------------------------------
# Expects a camerax_provider folder beside this file, cloned from
# https://github.com/Android-for-Python/camerax_provider with its .git removed.
# The GitHub Actions workflow does this automatically.
p4a.hook = camerax_provider/gradle_options.py

# ---------------------------------------------------------------------------
# Feature flags
# ---------------------------------------------------------------------------
android.wakelock = True
android.private_storage = True
android.logcat_filters = *:S python:D

android.presplash_color = #17171A

# ---------------------------------------------------------------------------
# Artifacts
# ---------------------------------------------------------------------------
# `buildozer android debug` produces bin/*.apk, which the workflow uploads.
android.debug_artifact = apk
# android.release_artifact = aab

[buildozer]

# 2 = info. Raise to 1 if CI logs get unwieldy, lower to 0 to quiet them.
log_level = 2
warn_on_root = 1
