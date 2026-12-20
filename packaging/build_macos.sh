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

DMG="dist/BookTranslator-${VERSION}-macos-${ARCH}.dmg"
STAGE="build/dmg"
rm -rf "$STAGE" "$DMG"
mkdir -p "$STAGE"
cp -R "dist/Book Translator.app" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -quiet -volname "Book Translator" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
echo "Built: dist/Book Translator.app and $DMG"
