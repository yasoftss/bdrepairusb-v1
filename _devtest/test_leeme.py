# -*- coding: utf-8 -*-
"""Prueba estatica de LEEME.html: offline, accesibilidad y datos clave.

No necesita navegador ni red: lee el archivo y comprueba que sigue siendo una
guia autocontenida (sin recursos externos) y que conserva todos los datos de
la version 2.2.
"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA = os.path.join(RAIZ, "LEEME.html")

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra and not cond else ""))
    if not cond:
        fallos.append(nombre)


print("== LEEME.html ==")
check("existe", os.path.isfile(RUTA), RUTA)
if not os.path.isfile(RUTA):
    sys.exit(1)

with open(RUTA, "r", encoding="utf-8") as fh:
    html = fh.read()

bajo = html.lower()

# --- estructura y accesibilidad -------------------------------------------
check("doctype html5", bajo.lstrip().startswith("<!doctype html>"))
check("lang es", 'lang="es"' in html)
check("meta viewport", 'name="viewport"' in html)
check("meta charset", 'charset="utf-8"' in html)
check("title con version", "<title>" in html and "2.2" in html)
check("html semantico main", "<main" in html and "</main>" in html)
check("cabecera header", "<header" in html)
check("nav con aria-label", "<nav" in html and 'aria-label=' in html)
check("pie footer", "<footer" in html)
check("salto al contenido", 'class="salto"' in html and 'href="#contenido"' in html)
check("foco visible", ":focus-visible" in html)
check("prefers-reduced-motion", "prefers-reduced-motion" in html)
check("role status / aria-live", 'role="status"' in html and 'aria-live="polite"' in html)
check("details nativos", "<details" in html and "<summary" in html)
check("imagenes decorativas aria-hidden", 'aria-hidden="true"' in html)

# --- offline: sin recursos externos --------------------------------------
check("sin URLs http(s)", re.search(r"https?://", html) is None,
      (re.search(r"https?://\S+", html) or [""])[0])
check("sin @import", "@import" not in html)
check("sin link externo", re.search(r"<link\b", bajo) is None)
check("sin script src", re.search(r"<script[^>]+\bsrc\s*=", bajo) is None)
check("sin img raster", re.search(r"<img\b", bajo) is None)
check("sin @font-face", "@font-face" not in bajo)
check("un solo script inline", len(re.findall(r"<script\b", bajo)) == 1 and "</script>" in bajo)
check("css embebido", "<style>" in bajo and "</style>" in bajo)

# --- gracia sin JS --------------------------------------------------------
check("JS activa clase js", "classList.add('js')" in html)
check("sin secciones ocultas por defecto", re.search(r"<section[^>]*\bhidden\b", bajo) is None)
check("sin display none en secciones", re.search(r"\.seccion\s*\{[^}]*display\s*:\s*none", bajo) is None)

# --- enlaces internos y simbolos SVG -------------------------------------
ids = set(re.findall(r'\bid="([^"]+)"', html))
anclas = re.findall(r'<a\b[^>]*\bhref="#([^"]+)"', html)
rotas = sorted({a for a in anclas if a not in ids})
check("anclas internas validas", not rotas, rotas)
usos = set(re.findall(r'<use\b[^>]*\bhref="#([^"]+)"', html))
simbolos = set(re.findall(r'<symbol\b[^>]*\bid="([^"]+)"', html))
faltan_simbolos = sorted(usos - simbolos)
check("simbolos SVG definidos", not faltan_simbolos, faltan_simbolos)

# --- datos clave de la version 2.2 --------------------------------------
TOKENS = [
    "2.2", "Yasoft Soluciones Seguras", "Base de datos de casos resueltos",
    "Modo seguro", "ChipGenius incluido", "Windows",
    "ChipGenius", "4.20.1107", "herramientas\\ChipGenius",
    "ChipGenius.exe", "Chips.wdb", "chipgenius.json", "UAC",
    "Detectar USB con ChipGenius", "Leer informe", "Ctrl+C",
    "--- Informe ChipGenius ---", "Flash ID", "NAND", "VID", "PID",
    "controlador", "controller number", "herramienta sugerida",
    "Inicio rápido", "Soluciones", "Firmware", "Reescanear",
    "Asistente Guiado", "Asistente guiado", "Marcas", "Clientes",
    "MPTool", "ranking de efectividad", "Wilson 95%", "Ctrl+K",
    "Volume GUID", ".bdsolutions_root", "SHA-256", "staging",
    "%LOCALAPPDATA%\\BDSolutionsUSB", "datos.bin", "preferencias.json",
    "repositorio.json", "indice_herramientas.json", "mapeos.json",
    "reparaciones.jsonl", "licencia.dat", "staging\\&lt;caso&gt;\\",
    "H:\\FIXUSB\\Firmware por Marcas\\",
    "500 CUP", "9238-1299-7843-7335", "52980404",
    "Python 3.15", "PyQt5", "OpenPyXL", "Inno Setup",
    "%LOCALAPPDATA%\\Programs\\BDSolutionsUSB",
    "installer.iss", "BDSolutionsUSB_Setup_2.2.exe",
    "dist\\BDSolutionsUSB\\", "BDSolutionsUSB.exe", "_internal\\",
    "BDSolutionsUSB_portable_2.2.zip", "dist\\BDSolutionsUSB.exe",
    "python build_portable.py", "Respaldo", "Diagnóstico",
    "Ejecución manual", "Registro",
    "Empezar en 60 segundos", "Cómo funciona ChipGenius",
    "Controlador", "Flash ID", "Staging", "Volume GUID",
]
faltan = [t for t in TOKENS if t not in html]
check("datos clave presentes (%d)" % len(TOKENS), not faltan, faltan)

# --- titulos de seccion y glosario ---------------------------------------
for sid in ("que-es", "inicio", "chipgenius", "aporta", "flujo", "novedades",
            "modulos", "firmware", "datos", "glosario", "recomendaciones",
            "instalacion", "licencia"):
    check("seccion #%s" % sid, ('id="%s"' % sid) in html)
check("glosario con 8 terminos", html.count('<details class="termino">') >= 8,
      html.count('<details class="termino">'))

if fallos:
    print("\nFALLOS: %d" % len(fallos))
    for f in fallos:
        print("  - " + f)
    sys.exit(1)
print("\nLEEME TEST OK")
