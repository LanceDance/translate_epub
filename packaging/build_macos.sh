#!/bin/bash
# Build "Book Translator.app" and a .dmg for the current Mac's architecture.
# Usage: packaging/build_macos.sh [version]      (needs Python 3.10+; uses a throwaway venv)
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION="${1:-${BT_VERSION:-0.1.0}}"
ARCH="$(uname -m)"
VENV="${BT_BUILD_VENV:-build/venv}"

python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet -r requirements.txt pyinstaller pillow

"$VENV/bin/python" packaging/make_icon.py
BT_VERSION="$VERSION" "$VENV/bin/pyinstaller" --noconfirm --clean \
    --distpath dist --workpath build/pyinstaller packaging/book_translator.spec

# Ad-hoc signature so macOS accepts the bundle structure (not a Developer ID signature).
codesign --force --deep --sign - "dist/Book Translator.app"

# Stable file names, so the download links can point at the latest release.
case "$ARCH" in arm64) LABEL=apple-silicon ;; x86_64) LABEL=intel ;; *) LABEL="$ARCH" ;; esac
DMG="dist/BookTranslator-macos-${LABEL}.dmg"
STAGE="build/dmg"
rm -rf "$STAGE" "$DMG"
mkdir -p "$STAGE"
cp -R "dist/Book Translator.app" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
# hdiutil occasionally fails with "Resource busy" on CI; retry a few times.
for attempt in 1 2 3 4 5; do
    hdiutil create -quiet -volname "Book Translator" -srcfolder "$STAGE" -ov -format UDZO "$DMG" && break
    [ "$attempt" = 5 ] && exit 1
    sleep 5
done
echo "Built: dist/Book Translator.app and $DMG"
