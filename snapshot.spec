# -*- mode: python ; coding: utf-8 -*-

EXCLUDED_MODULES = [
    'PySide6.QtNetwork',
    'PySide6.QtQml',
    'PySide6.QtQuick',
    'PySide6.QtSvg',
    'PySide6.QtPdf',
    'PySide6.QtOpenGL',
    'PySide6.QtOpenGLWidgets',
    'tkinter',
    'unittest',
    'pydoc',
    'test',
]

DROP_PREFIXES = (
    'pyside6/opengl32sw.dll',
    'pyside6/d3dcompiler',
    'pyside6/qt6pdf',
    'pyside6/qt6network',
    'pyside6/qtnetwork',
    'pyside6/qt6svg',
    'pyside6/qt6quick',
    'pyside6/qt6qml',
    'pyside6/qt6opengl',
    'pyside6/qt6virtualkeyboard',
    'pyside6/translations/',
    'pyside6/plugins/tls/',
    'pyside6/plugins/networkinformation/',
    'pyside6/plugins/iconengines/',
    'pyside6/plugins/generic/',
    'pyside6/plugins/platforminputcontexts/',
)

_drop_counts = {p: 0 for p in DROP_PREFIXES}


def keep_entry(entry):
    dest = entry[0].replace('\\', '/').lower()
    for prefix in DROP_PREFIXES:
        if dest.startswith(prefix):
            _drop_counts[prefix] += 1
            return False
    if dest.startswith('pyside6/plugins/imageformats/') and not dest.endswith('/qjpeg.dll'):
        return False
    if dest.startswith('pyside6/plugins/platforms/') and not dest.endswith('/qwindows.dll'):
        return False
    if dest.endswith('.qm') and 'pyside6/translations' in dest:
        return False
    return True


a = Analysis(
    ['snapshot.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=['pynput.keyboard._win32', 'pynput.mouse._win32'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDED_MODULES,
    noarchive=False,
    optimize=0,
)

a.binaries = [b for b in a.binaries if keep_entry(b)]
a.datas = [d for d in a.datas if keep_entry(d)]

for _prefix, _cnt in _drop_counts.items():
    print(f"FILTER DROP {_prefix!r}: {_cnt} matched")

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='SnapShot',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/app.ico',
    version='version_info.txt',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='SnapShot',
)
