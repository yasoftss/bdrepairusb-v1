# -*- coding: utf-8 -*-
"""Regresión: toda clave literal de i18n usada en el código debe existir en idiomas/es.json.

Evita que una reescritura/renombre deje claves huérfanas y que la UI muestre
literales como 'btn.activar' (idioma.t() devuelve la clave cuando falta).
"""
import ast
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDIOMA = os.path.join(RAIZ, "idiomas", "es.json")

# Módulos de la app donde se usan claves de UI. Se limita a la raíz para no
# escanear build/dist/vendor; los tests en _devtest quedan fuera a propósito.
ARCHIVOS = sorted(
    nombre for nombre in os.listdir(RAIZ)
    if nombre.endswith(".py") and os.path.isfile(os.path.join(RAIZ, nombre))
)


def _claves_literales(ruta):
    """Devuelve [(clave, lineno)] para llamadas idioma.t('...') / self.t('...')."""
    with open(ruta, "r", encoding="utf-8") as fh:
        fuente = fh.read()
    try:
        arbol = ast.parse(fuente, filename=ruta)
    except SyntaxError as exc:
        return [("__SYNTAX_ERROR__", exc.lineno or 0)]

    halladas = []
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, ast.Call):
            continue
        func = nodo.func
        es_t = (
            isinstance(func, ast.Attribute)
            and func.attr == "t"
            and (
                (isinstance(func.value, ast.Name) and func.value.id in ("idioma", "self"))
                or (isinstance(func.value, ast.Attribute) and func.value.attr == "idioma")
            )
        )
        if not es_t or not nodo.args:
            continue
        arg0 = nodo.args[0]
        if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
            halladas.append((arg0.value, nodo.lineno))
    return halladas


def main():
    fallos = []
    with open(IDIOMA, "r", encoding="utf-8") as fh:
        catalogo = json.load(fh)

    total_refs = 0
    for nombre in ARCHIVOS:
        ruta = os.path.join(RAIZ, nombre)
        for clave, lineno in _claves_literales(ruta):
            if clave == "__SYNTAX_ERROR__":
                fallos.append("%s:%s: error de sintaxis al analizar" % (nombre, lineno))
                continue
            total_refs += 1
            if clave not in catalogo:
                fallos.append("%s:%s: clave ausente en idiomas/es.json -> %r" % (nombre, lineno, clave))

    print("Archivos escaneados: %d" % len(ARCHIVOS))
    print("Referencias literales a t(): %d" % total_refs)
    print("Claves definidas en es.json: %d" % len(catalogo))

    if fallos:
        # Deduplicar por clave para que el reporte sea legible, pero conservar
        # la primera ubicación como evidencia.
        vistas = set()
        unicos = []
        for fallo in fallos:
            clave = fallo.rsplit(" -> ", 1)[-1]
            if clave in vistas:
                continue
            vistas.add(clave)
            unicos.append(fallo)
        print("FALLOS: %d claves ausentes (mostrando primera ubicación de cada una)" % len(unicos))
        for fallo in unicos:
            print(" -", fallo)
        sys.exit(1)

    print("OK: todas las claves literales existen en idiomas/es.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
