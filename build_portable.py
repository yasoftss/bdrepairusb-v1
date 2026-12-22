#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Genera los paquetes distribuibles de BDSolutionsUSB 2.2.

Que hace, en orden:
  1. PyInstaller en modo carpeta (BDSolutionsUSB.spec) -> dist\BDSolutionsUSB\
     (incluye el Python 3.15 de esta maquina, PyQt5 y openpyxl: el equipo
     destino no necesita instalar nada).
  2. Copia LEEME.html, LICENSE y herramientas\ (ChipGenius) dentro de la carpeta del paquete.
  3. Crea dist\BDSolutionsUSB_portable_2.2.zip (portable para USB).
  4. Si existe Inno Setup, compila installer.iss -> installer_output\BDSolutionsUSB_Setup_2.2.exe.

Uso:
    python build_portable.py                # paquete + zip + instalador
    python build_portable.py --sin-instalador
    python build_portable.py --tambien-exe-unico   # ademas dist\BDSolutionsUSB.exe (onefile)
    python build_portable.py --solo-instalador     # recompila solo el .iss
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
DIST = RAIZ / "dist"
PAQUETE = DIST / "BDSolutionsUSB"
VERSION = "2.2"
ZIP = DIST / ("BDSolutionsUSB_portable_%s.zip" % VERSION)
INSTALADOR = RAIZ / "installer_output" / ("BDSolutionsUSB_Setup_%s.exe" % VERSION)
DOCS = ("LEEME.html", "LICENSE")

RUTAS_ISCC = (
    Path(r"C:\Program Files\Inno Setup 7\ISCC.exe"),
    Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
)


def paso(texto: str) -> None:
    print("\n=== %s ===" % texto, flush=True)


def ejecutar(orden: list[str]) -> None:
    print("> " + " ".join(orden), flush=True)
    subprocess.run(orden, cwd=str(RAIZ), check=True)


def pyinstaller(spec: str) -> None:
    ejecutar([sys.executable, "-m", "PyInstaller", spec, "--noconfirm", "--clean"])


def copiar_docs() -> None:
    for nombre in DOCS:
        origen = RAIZ / nombre
        if origen.exists():
            shutil.copy2(origen, PAQUETE / nombre)


def copiar_herramientas() -> None:
    r"""Copia herramientas\ (ChipGenius) dentro de la carpeta del paquete."""
    origen = RAIZ / "herramientas"
    if not origen.is_dir():
        print("Sin carpeta herramientas\\: se omite.")
        return
    destino = PAQUETE / "herramientas"
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(origen, destino)


def crear_zip() -> Path:
    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for ruta in sorted(PAQUETE.rglob("*")):
            if ruta.is_file():
                zf.write(ruta, Path(PAQUETE.name) / ruta.relative_to(PAQUETE))
    return ZIP


def buscar_iscc() -> Path | None:
    for ruta in RUTAS_ISCC:
        if ruta.exists():
            return ruta
    return None


def compilar_instalador() -> Path | None:
    iscc = buscar_iscc()
    if not iscc:
        print("Inno Setup no esta instalado: se omite el instalador.")
        print("Instalalo desde https://jrsoftware.org/isdl.php y vuelve a ejecutar este script.")
        return None
    INSTALADOR.parent.mkdir(parents=True, exist_ok=True)
    ejecutar([str(iscc), "installer.iss"])
    return INSTALADOR if INSTALADOR.exists() else None


def tamano_mb(ruta: Path) -> str:
    return "%.1f MB" % (ruta.stat().st_size / (1024 * 1024))


def main() -> int:
    ap = argparse.ArgumentParser(description="Empaqueta BDSolutionsUSB %s" % VERSION)
    ap.add_argument("--sin-instalador", action="store_true", help="no compilar installer.iss")
    ap.add_argument("--solo-instalador", action="store_true", help="recompilar solo el instalador")
    ap.add_argument("--tambien-exe-unico", action="store_true",
                    help="generar tambien dist\\BDSolutionsUSB.exe (un solo archivo)")
    args = ap.parse_args()

    if not args.solo_instalador:
        paso("1/4 PyInstaller (carpeta onedir)")
        pyinstaller("BDSolutionsUSB.spec")
        if not (PAQUETE / "BDSolutionsUSB.exe").exists():
            print("ERROR: no se genero %s" % (PAQUETE / "BDSolutionsUSB.exe"))
            return 1

        paso("2/4 Documentacion y herramientas")
        copiar_docs()
        copiar_herramientas()

        paso("3/4 ZIP portable")
        print("Creado: %s (%s)" % (crear_zip(), tamano_mb(ZIP)))

        if args.tambien_exe_unico:
            paso("Extra: ejecutable unico (onefile)")
            pyinstaller("BDRepairUSB.spec")

    if not args.sin_instalador:
        paso("4/4 Instalador Inno Setup")
        ruta = compilar_instalador()
        if ruta:
            print("Creado: %s (%s)" % (ruta, tamano_mb(ruta)))

    paso("Listo")
    if PAQUETE.exists():
        print("Carpeta portable : %s" % PAQUETE)
    if ZIP.exists():
        print("ZIP portable     : %s (%s)" % (ZIP, tamano_mb(ZIP)))
    if INSTALADOR.exists():
        print("Instalador       : %s (%s)" % (INSTALADOR, tamano_mb(INSTALADOR)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
