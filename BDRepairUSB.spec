# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[('dbusb.db', '.'), ('iconos', 'iconos'), ('idiomas', 'idiomas')],
    hiddenimports=['idioma', 'preferencias', 'nucleo', 'asistente', 'detector_usb', 'fuentes', 'ui_tema', 'ui_shell', 'marcas', 'ranking', 'repositorio', 'indice', 'wizard', 'chipgenius'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pandas', 'numpy', 'matplotlib', 'weasyprint', 'reportlab', 'lxml', 'PIL', 'setuptools', 'tkinter', 'unittest', 'pydoc', 'test'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='BDSolutionsUSB',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['BDSolutionsUSB.ico'],
)
