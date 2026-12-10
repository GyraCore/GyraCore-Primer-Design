#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Builds a single AppImage file: the user downloads it, makes it executable
# and clicks - with no installing of Python, packages or anything else.
#
#   bash packaging/build_linux.sh
#
# Result: dist/GyraCore_Primer_Design-<version>-x86_64.AppImage
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
VER="$(python3 -c 'import re;print(re.search(r"VERSION = \"([^\"]+)\"", open("gyracore_primer/version.py").read()).group(1))')"
echo "== GyraCore Primer Design $VER — AppImage"

python3 -m pip install --quiet --upgrade pyinstaller
python3 -m pip install --quiet -r requirements.txt

# the licence texts of the libraries that travel in the package (required by MIT/BSD/GPL)
python3 packaging/collect_licenses.py

rm -rf build dist/GyraCorePrimerDesign
python3 -m PyInstaller packaging/gyracore_primer.spec --noconfirm --distpath dist --workpath build

APP="build/AppDir"
rm -rf "$APP"; mkdir -p "$APP/usr/bin" "$APP/usr/share/applications" "$APP/usr/share/icons/hicolor/256x256/apps"
cp -a dist/GyraCorePrimerDesign/. "$APP/usr/bin/"
cp assets/primer_design_icon_256.png "$APP/usr/share/icons/hicolor/256x256/apps/gyracore-primer-design.png"
cp assets/primer_design_icon_256.png "$APP/gyracore-primer-design.png"

cat > "$APP/usr/share/applications/gyracore-primer-design.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=GyraCore Primer Design
Comment=RT-qPCR primer and probe design
Comment[pl]=Projektowanie starterów i sond RT-qPCR
Exec=GyraCorePrimerDesign
Icon=gyracore-primer-design
Categories=Science;Biology;Education;
Terminal=false
StartupWMClass=GyraCorePrimerDesign
X-AppImage-Name=GyraCore Primer Design
X-AppImage-Version=$VER
DESK
cp "$APP/usr/share/applications/gyracore-primer-design.desktop" "$APP/gyracore-primer-design.desktop"

cat > "$APP/AppRun" <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/GyraCorePrimerDesign" "$@"
RUN
chmod +x "$APP/AppRun"

# appimagetool packs the folder into the single .AppImage file. The AppImage
# project publishes it only under the "continuous" tag - there is no numbered
# release of that file to point at - and that tag is meant to move. So the
# binary is pinned by its CONTENT instead: APPIMAGETOOL_SHA256 is the checksum
# of the build this release was made with, and a different file stops the build
# rather than being run.
#
# When the AppImage project publishes a new build, this script stops with
# "checksum does not match" and prints what it got. That is the intended
# behaviour, not a bug: check what changed, then put the new checksum here.
APPIMAGETOOL_URL="https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage"
APPIMAGETOOL_SHA256="b90f4a8b18967545fda78a445b27680a1642f1ef9488ced28b65398f2be7add2"

TOOL="build/appimagetool"
if [ ! -x "$TOOL" ]; then
  echo "== downloading appimagetool"
  curl -fsSL -o "$TOOL" "$APPIMAGETOOL_URL"
  got="$(sha256sum "$TOOL" | cut -d" " -f1)"
  if [ -z "$APPIMAGETOOL_SHA256" ]; then
    echo "== appimagetool sha256: $got (not verified - put it in APPIMAGETOOL_SHA256)"
  elif [ "$got" != "$APPIMAGETOOL_SHA256" ]; then
    echo "!! the AppImage project has published a new appimagetool" >&2
    rm -f "$TOOL"
    echo "!! appimagetool checksum does not match" >&2
    echo "   expected: $APPIMAGETOOL_SHA256" >&2
    echo "   got:      $got" >&2
    exit 1
  fi
  chmod +x "$TOOL"
fi
OUT="dist/GyraCore_Primer_Design-${VER}-x86_64.AppImage"
ARCH=x86_64 "$TOOL" --appimage-extract-and-run "$APP" "$OUT"
echo "== done: $OUT"
