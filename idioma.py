# -*- coding: utf-8 -*-
"""Internacionalización ligera de BDSolutionsUSB (versión 2.1, solo español).

Carga el diccionario JSON en español (idiomas/es.json) y expone una función
t(clave, **kwargs) para traducir cadenas con placeholders opcionales ({nombre}).

El multilingüe se eliminó en la versión 2.1: solo queda español como idioma
por defecto y único idioma soportado.

Uso:
    from idioma import t, idioma_actual, establecer_idioma
    btn.setText(t("btn.nuevo_caso"))
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Dict, List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IDIOMAS_DIR = os.path.join(BASE_DIR, "idiomas")

# Idiomas soportados y su nombre para mostrar.  Solo español en v2.1.
IDIOMAS_SOPORTADOS: Dict[str, str] = {
    "es": "Español",
}

IDIOMA_DEFECTO = "es"

# Funciones de callback que se ejecutan al cambiar el idioma
# (permiten reetiquetar la UI en vivo sin reiniciar).
_cambiadores: List[Callable[[str], None]] = []

_idioma_actual: str = IDIOMA_DEFECTO
_diccionarios: Dict[str, Dict[str, str]] = {}


def _cargar_diccionario(codigo: str) -> Dict[str, str]:
    ruta = os.path.join(IDIOMAS_DIR, f"{codigo}.json")
    try:
        with open(ruta, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def cargar_idiomas() -> None:
    """Carga en memoria los diccionarios disponibles (solo es)."""
    global _diccionarios
    _diccionarios = {}
    for codigo in IDIOMAS_SOPORTADOS:
        _diccionarios[codigo] = _cargar_diccionario(codigo)


def idioma_actual() -> str:
    return _idioma_actual


def establecer_idioma(codigo: str) -> None:
    """Establece el idioma activo y dispara los callbacks de reetiquetado.

    En v2.1 solo se admite "es"; cualquier otro valor se normaliza a español.
    No hay persistencia de idioma en preferencias (un solo idioma).
    """
    global _idioma_actual
    if codigo not in IDIOMAS_SOPORTADOS:
        codigo = IDIOMA_DEFECTO
    _idioma_actual = codigo
    for fn in list(_cambiadores):
        try:
            fn(codigo)
        except Exception:
            pass


def registrar_cambiador(fn: Callable[[str], None]) -> None:
    """Registra una función que se llama al cambiar el idioma."""
    if fn not in _cambiadores:
        _cambiadores.append(fn)


def t(clave: str, **kwargs: Any) -> str:
    """Traduce una clave. Si no existe, devuelve la propia clave."""
    diccionario = _diccionarios.get(_idioma_actual, {})
    texto = diccionario.get(clave)
    if texto is None:
        texto = _diccionarios.get(IDIOMA_DEFECTO, {}).get(clave, clave)
    if kwargs:
        try:
            texto = texto.format(**kwargs)
        except (KeyError, ValueError):
            pass
    return texto


# Inicialización perezosa al importar.
cargar_idiomas()
