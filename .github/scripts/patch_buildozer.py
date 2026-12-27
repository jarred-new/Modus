"""Make Buildozer ignore pre-release Android build-tools.

Buildozer 1.6.0 picks the newest `build-tools` from `sdkmanager --list` and
installs it. Since December 2026 that list contains pre-releases such as
`build-tools;38.0.0-rc2`. `packaging.version.parse` normalises the version to
`38.0.0rc2`, so Buildozer then asks sdkmanager for `build-tools;38.0.0rc2`, an
id that does not exist. Nothing installs, the build-tools folder stays empty,
and the build stops with "Aidl not found, please install it."

Filtering version strings down to plain `X.Y.Z` releases makes Buildozer pick
the newest stable build-tools instead.

Upstream: https://github.com/kivy/buildozer/pull/2068
Delete this script and its workflow step once that fix ships in a release.
"""

import pathlib
import sys

import buildozer

TARGET = pathlib.Path(buildozer.__file__).parent / "targets" / "android.py"

OLD = "            build_tools_versions.append(parse(version))"
NEW = (
    "            if version.replace('.', '').isdigit():\n"
    "                build_tools_versions.append(parse(version))"
)


def main():
    source = TARGET.read_text()
    if OLD not in source:
        # Either the fix landed upstream or the code moved. Either way the
        # build should proceed, so warn instead of failing the job.
        print("Buildozer no longer matches the patch target; skipping.")
        return 0

    TARGET.write_text(source.replace(OLD, NEW))
    print("Patched {}".format(TARGET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
