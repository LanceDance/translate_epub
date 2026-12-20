#!/bin/bash
# Build the Linux AppImage (x86_64). Usage: packaging/build_linux.sh [version]
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION="${1:-${BT_VERSION:-0.1.0}}"
VENV="${BT_BUILD_VENV:-build/venv}"

python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet -r requirements.txt pyinstaller pillow

"$VENV/bin/python" packaging/make_icon.py
BT_VERSION="$VERSION" "$VENV/bin/pyinstaller" --noconfirm --clean \
    --distpath dist --workpath build/pyinstaller packaging/book_translator.spec

APPDIR=build/AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib"
cp -R dist/BookTranslator "$APPDIR/usr/lib/BookTranslator"
cp packaging/icon.png "$APPDIR/book-translator.png"
cat > "$APPDIR/book-translator.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Book Translator
Comment=Translate EPUB novels with AI
Exec=BookTranslator
Icon=book-translator
Categories=Office;
Terminal=false
DESKTOP
cat > "$APPDIR/AppRun" <<'APPRUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/BookTranslator/BookTranslator" "$@"
APPRUN
chmod +x "$APPDIR/AppRun"

TOOL=build/appimagetool
if [ ! -x "$TOOL" ]; then
    curl -fsSL -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
    chmod +x "$TOOL"
fi
# --appimage-extract-and-run avoids needing FUSE on the build machine.
ARCH=x86_64 "$TOOL" --appimage-extract-and-run "$APPDIR" dist/BookTranslator-linux-x86_64.AppImage
echo "Built: dist/BookTranslator-linux-x86_64.AppImage"
