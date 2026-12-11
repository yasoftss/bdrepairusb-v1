# -*- coding: utf-8 -*-
"""Internacionalización ligera de BDRepairUSB (versión 1.2).

Carga diccionarios JSON por idioma (idiomas/es.json, en.json, pt.json)
y expone una función t(clave, **kwargs) para traducir cadenas con
placeholders opcionales ({nombre}).

El idioma se guarda en preferencias.json bajo la clave "idioma".
Al primer arranque se detecta el idioma del sistema (Windows) y, si no
hay una traducción para él, se usa español.

Uso:
    from idioma import t, idioma_actual, establecer_idioma
    btn.setText(t("btn.nuevo_caso"))
"""

from __future__ import annotations

import json
import locale
import os
from typing import Any, Callable, Dict, List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IDIOMAS_DIR = os.path.join(BASE_DIR, "idiomas")

# Idiomas soportados y su nombre para mostrar.
IDIOMAS_SOPORTADOS: Dict[str, str] = {
    "es": "Español",
    "en": "English",
    "pt": "Português",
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
    """Carga en memoria los diccionarios disponibles."""
    global _diccionarios
    _diccionarios = {}
    for codigo in IDIOMAS_SOPORTADOS:
        _diccionarios[codigo] = _cargar_diccionario(codigo)


def detectar_idioma_sistema() -> str:
    """Devuelve el código de idioma del sistema si lo soportamos."""
    try:
        codigo = (locale.getdefaultlocale()[0] or "").replace("_", "-")
    except Exception:
        codigo = ""
    if not codigo:
        return IDIOMA_DEFECTO
    # locale devuelve "es_ES" -> normalizamos a "es"
    base = codigo.split("-")[0].split("_")[0].lower()
    return base if base in IDIOMAS_SOPORTADOS else IDIOMA_DEFECTO


def idioma_actual() -> str:
    return _idioma_actual


def establecer_idioma(codigo: str, guardar: bool = True) -> None:
    """Establece el idioma activo y dispara los callbacks de reetiquetado."""
    global _idioma_actual
    if codigo not in IDIOMAS_SOPORTADOS:
        codigo = IDIOMA_DEFECTO
    _idioma_actual = codigo
    if guardar:
        try:
            from preferencias import cargar, guardar as _guardar_pref
            prefs = cargar()
            prefs["idioma"] = codigo
            _guardar_pref(prefs)
        except Exception:
            pass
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
        # Fallback a español si falta en el idioma activo.
        texto = _diccionarios.get(IDIOMA_DEFECTO, {}).get(clave, clave)
    if kwargs:
        try:
            texto = texto.format(**kwargs)
        except (KeyError, ValueError):
            pass
    return texto


# Inicialización perezosa al importar.
cargar_idiomas()
