# -*- mode: python ; coding: utf-8 -*-
# ---------------------------------------------------------------------------
# BDSolutionsUSB 2.2 - spec de PyInstaller (modo carpeta / onedir)
#
# Genera  dist\\BDSolutionsUSB\\BDSolutionsUSB.exe  junto con la carpeta
# _internal, que contiene el interprete de Python 3.15 de esta laptop, PyQt5,
# openpyxl y el resto de dependencias.
#
# El equipo destino NO necesita Python ni pip: todo viaja dentro del paquete.
# Este layout arranca mucho mas rapido que el .exe unico y provoca menos
# falsos positivos de antivirus.
# ---------------------------------------------------------------------------
import os
import sys

from PyInstaller.utils.hooks import collect_submodules

APP_NAME = 'BDSolutionsUSB'

hidden = [
    'idioma', 'preferencias', 'nucleo', 'asistente', 'detector_usb',
    'fuentes', 'ui_tema', 'ui_shell', 'marcas', 'ranking', 'repositorio',
    'indice', 'wizard', 'chipgenius',
]
# openpyxl se importa dentro de funciones (exportar_xlsx): forzar su inclusion
hidden += collect_submodules('openpyxl')

datas = [
    ('dbusb.db', '.'),
    ('iconos', 'iconos'),
    ('idiomas', 'idiomas'),
    ('BDSolutionsUSB.ico', '.'),
]

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pandas', 'numpy', 'matplotlib', 'weasyprint', 'reportlab',
              'lxml', 'PIL', 'setuptools', 'tkinter', 'unittest', 'pydoc', 'test'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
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
    icon=['BDSolutionsUSB.ico'],
    version='version_info.txt',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)
