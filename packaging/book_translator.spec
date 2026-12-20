# PyInstaller spec for the Book Translator desktop app (macOS .app, Windows .exe, Linux folder).
# Build from the repository root:  pyinstaller --noconfirm packaging/book_translator.spec
# The same binary runs the web server (default) and the translator (first argument --translate).
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent
PKG = ROOT / 'packaging'
VERSION = os.environ.get('BT_VERSION', '0.1.0')

a = Analysis(
    [str(ROOT / 'app.py')],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / 'web'), 'web')],
    # keyring picks its backend at runtime; anthropic/openai are imported lazily.
    hiddenimports=['book_translator', 'anthropic', 'openai', 'dotenv'] + collect_submodules('keyring.backends'),
    excludes=['tkinter', 'unittest', 'pydoc_data', 'test'],
    noarchive=False,
)
pyz = PYZ(a.pure)

windowed = sys.platform in ('darwin', 'win32')  # no terminal window; the UI is the browser
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='BookTranslator',
    console=not windowed,
    icon=str(PKG / ('icon.icns' if sys.platform == 'darwin' else 'icon.ico')),
    target_arch=os.environ.get('BT_TARGET_ARCH') or None,
)
coll = COLLECT(exe, a.binaries, a.datas, name='BookTranslator')

if sys.platform == 'darwin':
    app = BUNDLE(
        coll,
        name='Book Translator.app',
        icon=str(PKG / 'icon.icns'),
        bundle_identifier='io.github.lancedance.booktranslator',
        version=VERSION,
        info_plist={
            'CFBundleDisplayName': 'Book Translator',
            'CFBundleShortVersionString': VERSION,
            'CFBundleVersion': VERSION,
            # No Dock icon or menu bar: the app is a local server whose window is the browser.
            # Opening it again shows the running instance; "Quit" in the page stops it.
            'LSUIElement': True,
            'NSHighResolutionCapable': True,
            'LSMinimumSystemVersion': '11.0',
        },
    )
