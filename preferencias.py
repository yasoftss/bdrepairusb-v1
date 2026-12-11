# -*- coding: utf-8 -*-
"""Preferencias de apariencia de BDRepairUSB.

Se guardan en un JSON pequeno junto a los datos de la aplicacion
(%LOCALAPPDATA%\\BDRepairUSB\\preferencias.json, o la carpeta que indique la
variable BDRUSB_PREFS). La lectura nunca falla: si el fichero no existe, esta
roto o trae valores raros se usan los valores de fabrica. La escritura es
atomica (fichero temporal + reemplazo) para no dejar un JSON a medias.
"""

import json
import os
import re

ESCALAS = (90, 100, 110, 125, 150)
TEMAS = ("oscuro", "claro")
DENSIDADES = ("comoda", "compacta")
IDIOMAS = ("es", "en", "pt")

DEFECTO = {
    "geometria": "",        # "ancho x alto + x + y" (misma forma en Qt y tk)
    "maximizado": False,
    "tema": "oscuro",
    "escala": 100,
    "densidad": "comoda",
    "idioma": "es",         # es / en / pt
    "primera_vez": True,    # bienvenida solo la primera vez
    "pestana": 0,
    "splitter": [],         # alturas del divisor vertical de Soluciones
    "columnas": {},         # {"soluciones": [anchos...], ...}
}

_PX = re.compile(r"font-size:\s*(\d+)px")


def ruta():
    """Ruta del JSON de preferencias (BDRUSB_PREFS manda, para las pruebas)."""
    override = os.environ.get("BDRUSB_PREFS")
    if override:
        return override
    try:
        from nucleo import _dir_datos
        carpeta = _dir_datos()
    except Exception:
        carpeta = ""
    if not carpeta:
        carpeta = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(carpeta, "preferencias.json")


def _entero(valor, minimo, maximo, defecto):
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return defecto
    return max(minimo, min(maximo, numero))


def _normaliza(datos):
    """Devuelve una copia saneada: tipos correctos y sin claves extranas."""
    salida = dict(DEFECTO)
    salida["columnas"] = {}
    salida["splitter"] = []
    if not isinstance(datos, dict):
        return salida

    geo = datos.get("geometria")
    if isinstance(geo, str):
        salida["geometria"] = geo.strip()[:120]

    salida["maximizado"] = bool(datos.get("maximizado", False))

    tema = datos.get("tema")
    salida["tema"] = tema if tema in TEMAS else "oscuro"

    salida["escala"] = _entero(datos.get("escala"), 90, 150, 100)

    densidad = datos.get("densidad")
    salida["densidad"] = densidad if densidad in DENSIDADES else "comoda"

    idioma = datos.get("idioma")
    salida["idioma"] = idioma if idioma in IDIOMAS else "es"

    salida["pestana"] = _entero(datos.get("pestana"), 0, 20, 0)

    splitter = datos.get("splitter")
    if isinstance(splitter, (list, tuple)):
        salida["splitter"] = [
            _entero(v, 0, 20000, 0) for v in splitter[:4] if str(v).isdigit()]

    columnas = datos.get("columnas")
    if isinstance(columnas, dict):
        limpias = {}
        for clave, anchos in columnas.items():
            if (not isinstance(clave, str) or not clave.strip()
                    or not isinstance(anchos, (list, tuple))):
                continue
            fila = [_entero(v, 20, 1200, 80) for v in anchos[:20]]
            if fila:
                limpias[clave[:40]] = fila
        salida["columnas"] = limpias
    return salida


def cargar():
    """Preferencias guardadas, siempre con todas las claves y tipos validos."""
    try:
        with open(ruta(), "r", encoding="utf-8") as fh:
            datos = json.load(fh)
    except (OSError, ValueError, TypeError):
        return _normaliza({})
    return _normaliza(datos)


def guardar(datos):
    """Guarda las preferencias de forma atomica. True si se pudo escribir."""
    limpio = _normaliza(datos)
    destino = ruta()
    temporal = destino + ".tmp"
    try:
        carpeta = os.path.dirname(destino)
        if carpeta:
            os.makedirs(carpeta, exist_ok=True)
        with open(temporal, "w", encoding="utf-8") as fh:
            json.dump(limpio, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(temporal, destino)
        return True
    except OSError:
        try:
            os.remove(temporal)
        except OSError:
            pass
        return False


def reiniciar():
    """Borra el fichero (si existe) y devuelve los valores de fabrica."""
    try:
        os.remove(ruta())
    except OSError:
        pass
    return _normaliza({})


def qss_escala(qss, escala):
    """Copia la hoja de estilos con los font-size en px escalados."""
    factor = _entero(escala, 90, 150, 100) / 100.0
    if factor == 1.0:
        return qss or ""

    def _cambia(coincidencia):
        return "font-size: %dpx" % max(10, int(round(
            int(coincidencia.group(1)) * factor)))

    return _PX.sub(_cambia, qss or "")


def escalas_cercanas(escala):
    """Escala valida mas cercana de ESCALAS (para los combos de la interfaz)."""
    escala = _entero(escala, 90, 150, 100)
    return min(ESCALAS, key=lambda valor: abs(valor - escala))
