# -*- coding: utf-8 -*-
r"""ChipGenius: localizacion, lanzamiento e interpretacion de su informe.

ChipGenius es una utilidad GUI de solo lectura que muestra la identidad USB
del dispositivo, el controlador y el Flash ID del NAND. Este modulo:

- Resuelve donde esta ChipGenius.exe: variable de entorno BDRUSB_CHIPGENIUS,
  ruta guardada por el usuario en %LOCALAPPDATA%\BDSolutionsUSB\chipgenius.json,
  copia empaquetada junto a la aplicacion (herramientas/ChipGenius) y rutas
  habituales de instalacion.
- Lanza ChipGenius sin pasar argumentos y sin tocar la unidad. En Windows usa
  ShellExecuteW para que el propio ChipGenius muestre su solicitud de permisos
  (el manifiesto del ejecutable exige administrador) y para fijar el
  directorio de trabajo donde esta su base Chips.wdb. La aplicacion no eleva
  privilegios.
- Interpreta el texto que muestra ChipGenius (copiado al portapapeles o
  guardado en un .txt) reutilizando las funciones de nucleo.py.
"""
import ctypes
import json
import os
import re
import subprocess
import sys

import detector_usb
import nucleo

NOMBRE_EXE = "ChipGenius.exe"
SUBCARPETA = ("herramientas", "ChipGenius")
_FIRMAS = tuple(nucleo._FIRMA_CHIPGENIUS)


def _carpeta_datos():
    """Carpeta de datos del usuario (misma que usa detector_usb)."""
    return detector_usb._carpeta_datos()


def ruta_config():
    """Ruta de chipgenius.json; BDRUSB_CHIPGENIUS_CFG la cambia en pruebas."""
    return (os.environ.get("BDRUSB_CHIPGENIUS_CFG")
            or os.path.join(_carpeta_datos(), "chipgenius.json"))


def leer_config():
    """Configuracion guardada (dict); {} si falta, esta rota o no es un dict."""
    try:
        with open(ruta_config(), "r", encoding="utf-8") as fh:
            datos = json.load(fh)
    except (OSError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def guardar_ruta(ruta):
    """Guarda la ruta de ChipGenius.exe elegida por el usuario."""
    ruta = _como_ejecutable(ruta)
    if not ruta:
        return False
    ruta = os.path.abspath(ruta)
    try:
        carpeta = os.path.dirname(ruta_config())
        if carpeta:
            os.makedirs(carpeta, exist_ok=True)
        datos = leer_config()
        datos["ruta"] = ruta
        with open(ruta_config(), "w", encoding="utf-8") as fh:
            json.dump(datos, fh, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False


def _como_ejecutable(ruta):
    """Si la ruta es una carpeta, devuelve el ChipGenius.exe que contiene."""
    ruta = (ruta or "").strip().strip('"')
    if not ruta:
        return ""
    if os.path.isdir(ruta):
        return os.path.join(ruta, NOMBRE_EXE)
    return ruta


def _carpeta_empaquetada():
    """Carpetas donde va la copia empaquetada (portable/instalador o repo)."""
    if nucleo._es_congelado():
        bases = [nucleo._dir_programa(), getattr(sys, "_MEIPASS", "") or ""]
    else:
        bases = [nucleo.BASE_DIR]
    salida = []
    for base in bases:
        if base:
            salida.append(os.path.join(base, *SUBCARPETA))
    return salida


def _rutas_habituales():
    salida = []
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if not base:
            continue
        salida.append(os.path.join(base, "ChipGenius"))
        if var == "LOCALAPPDATA":
            salida.append(os.path.join(base, "Programs", "ChipGenius"))
    salida.append(r"C:\ChipGenius")
    return salida


def candidatas():
    """Rutas donde se busca ChipGenius.exe, en orden de prioridad."""
    entradas = []
    env = (os.environ.get("BDRUSB_CHIPGENIUS") or "").strip()
    if env:
        entradas.append(env)
    cfg = (leer_config().get("ruta") or "").strip()
    if cfg:
        entradas.append(cfg)
    entradas.extend(_carpeta_empaquetada())
    entradas.extend(_rutas_habituales())
    salida = []
    vistas = set()
    for entrada in entradas:
        ruta = _como_ejecutable(entrada)
        if not ruta:
            continue
        clave = os.path.normcase(os.path.abspath(ruta))
        if clave in vistas:
            continue
        vistas.add(clave)
        salida.append(ruta)
    return salida


def resolver_ruta():
    """Primera ruta existente de ChipGenius.exe, o None si no hay."""
    for ruta in candidatas():
        if os.path.isfile(ruta):
            return ruta
    return None


def lanzar(ruta):
    """Abre ChipGenius (solo lectura). Devuelve (True, '') o (False, error).

    En Windows usa ShellExecuteW: el ejecutable de ChipGenius pide permisos
    propios y necesita cwd en su carpeta para encontrar Chips.wdb. La app no
    eleva privilegios ni pasa argumentos.
    """
    ruta = _como_ejecutable(ruta)
    if not ruta or not os.path.isfile(ruta):
        return False, "no se encontro %s" % NOMBRE_EXE
    carpeta = os.path.dirname(ruta)
    try:
        if os.name == "nt":
            resultado = ctypes.windll.shell32.ShellExecuteW(
                None, "open", ruta, None, carpeta, 1)
            if int(resultado) > 32:
                return True, ""
            return False, "ShellExecute devolvio %s" % int(resultado)
        subprocess.Popen([ruta], cwd=carpeta)
    except OSError as exc:
        return False, str(exc)
    return True, ""


def parece_informe(texto):
    """True si el texto trae al menos dos claves tipicas de ChipGenius."""
    if not texto or len(texto) > 200000:
        return False
    vistas = set()
    for linea in texto.splitlines():
        clave = nucleo._firma(linea)
        if clave in _FIRMAS and clave not in vistas:
            vistas.add(clave)
            if len(vistas) >= 2:
                return True
    return False


def leer_archivo(ruta):
    """Lee un .txt de informe; '' si no se puede."""
    try:
        return nucleo._leer_texto(ruta)
    except (OSError, UnicodeError):
        return ""


def _clave_valor(linea):
    """(clave sin alias, valor) de una linea 'Clave: valor' / 'Clave=valor'."""
    s = (linea or "").strip()
    if not s:
        return "", ""
    if ":" in s:
        _, valor = s.split(":", 1)
    elif "=" in s:
        _, valor = s.split("=", 1)
    else:
        return "", ""
    return nucleo._firma(s), valor.strip()


def bloques(texto):
    """Parte el informe en bloques (uno por cada linea 'Description:')."""
    salida = []
    actual = None
    for linea in (texto or "").splitlines():
        s = linea.strip()
        if not s:
            continue
        clave, valor = _clave_valor(s)
        if clave == "description":
            actual = {"description": valor, "lineas": [s]}
            salida.append(actual)
            continue
        if actual is None:
            actual = {"lineas": []}
            salida.append(actual)
        actual["lineas"].append(s)
        if clave and clave not in actual:
            actual[clave] = valor
    return [b for b in salida if any(k in b for k in _FIRMAS)]


def _formatear_capacidad_txt(valor):
    """'8GB' -> '8 GB'; deja igual lo que no sea numero + unidad."""
    s = (valor or "").strip()
    m = re.match(r"^(\d+(?:[.,]\d+)?)\s*(GB|MB|TB)$", s, re.IGNORECASE)
    if not m:
        return s
    return "%s %s" % (m.group(1), m.group(2).upper())


def _limpiar_part_number(valor):
    """Quita el sufijo de firmware (' - F/W ...', ' - ISP ...') si lo hay."""
    s = (valor or "").strip()
    if not s:
        return ""
    partes = re.split(r"\s+-\s+", s, 1)
    if len(partes) == 2 and re.search(r"(F/W|ISP|firmware|\bFW\b)",
                                      partes[1], re.IGNORECASE):
        return partes[0].strip()
    return s


def herramienta_sugerida(controlador, controller_number=""):
    """Herramienta sugerida por familia segun detector_usb; '' si no se sabe."""
    texto = ("%s %s" % (controlador or "", controller_number or "")).strip().lower()
    if not texto:
        return ""
    tabla = detector_usb.HERRAMIENTAS_SUGERIDAS
    for clave, herramienta in tabla.items():
        piezas = clave.lower().split()
        if len(piezas) >= 2 and piezas[1] in texto:
            return herramienta
    for clave, herramienta in tabla.items():
        vendedor = clave.lower().split()[0]
        if vendedor and vendedor in texto:
            return herramienta
    return ""


def campos_de_bloque(bloque, registro=None):
    """Campos del caso que se pueden leer de un bloque de ChipGenius.

    Nunca inventa: solo devuelve claves con un valor presente en el informe
    (o en chips.json para el VID/PID leido).
    """
    bloque = bloque or {}
    reg = registro or {}
    campos = {}
    flash = (bloque.get("flash_id_code") or "").strip()
    if flash:
        codigo, nombre, capacidad = nucleo.partir_flash_id(flash)
        if codigo:
            campos["flash_id_code"] = codigo
        if nombre:
            campos["flash_ide_name"] = nombre
        if capacidad:
            campos["capacidad"] = _formatear_capacidad_txt(capacidad)
    for clave in ("controlador", "controller_number", "flash_id_code",
                  "flash_ide_name", "capacidad", "vid", "pid"):
        valor = (reg.get(clave) or "").strip()
        if valor and clave not in campos:
            campos[clave] = valor
    if not campos.get("controlador") and bloque.get("controller_vendor"):
        campos["controlador"] = bloque["controller_vendor"].strip()
    if bloque.get("controller_part_number"):
        campos["controller_number"] = _limpiar_part_number(
            bloque["controller_part_number"])
    if bloque.get("device_vendor"):
        campos["marca"] = bloque["device_vendor"].strip()
    vid, pid = nucleo.extraer_vid_pid(bloque.get("usb_device_id") or "")
    if vid:
        campos["vid"] = vid
    if pid:
        campos["pid"] = pid
    if vid and pid:
        chip = detector_usb.cargar_chips_externos().get(
            "%s:%s" % (vid.upper(), pid.upper()))
        if chip:
            if chip.get("controlador") and not campos.get("controlador"):
                campos["controlador"] = chip["controlador"]
            if chip.get("part_number") and not campos.get("controller_number"):
                campos["controller_number"] = chip["part_number"]
            if chip.get("herramienta"):
                campos["herramienta"] = chip["herramienta"]
    if not campos.get("herramienta"):
        sugerida = herramienta_sugerida(campos.get("controlador", ""),
                                        campos.get("controller_number", ""))
        if sugerida:
            campos["herramienta"] = sugerida
    return campos


def interpretar(texto):
    """Interpreta un informe ChipGenius completo.

    Devuelve un dict con:
      es_informe: bool (parece_informe)
      texto: texto original
      bloques: lista de bloques con 'description', 'lineas', claves crudas,
               'registro' (validado por nucleo._leer_chipgenius en modo
               relajado) y 'campos' (campos listos para el formulario)
      registros: registros validados de todos los bloques
      campos: campos del primer bloque (o {})
      errores: lista de (linea, motivo) del parser de nucleo
    """
    texto = texto or ""
    bloques_txt = bloques(texto)
    salida = {"es_informe": parece_informe(texto), "texto": texto,
              "bloques": [], "registros": [], "campos": {}, "errores": []}
    for bruto in bloques_txt:
        registros, errores = nucleo._leer_chipgenius(bruto.get("lineas") or [],
                                                     estricto=False)
        reg = registros[0] if registros else None
        campos = campos_de_bloque(bruto, reg)
        bloque = dict(bruto)
        bloque["registro"] = reg or {}
        bloque["campos"] = campos
        salida["bloques"].append(bloque)
        if reg:
            salida["registros"].append(reg)
        salida["errores"].extend(errores)
    if salida["bloques"]:
        salida["campos"] = salida["bloques"][0]["campos"]
    return salida


def elegir_bloque(interpretacion, usb=None):
    """Indice del bloque que corresponde al medio USB, o None si no se sabe.

    Con un solo bloque devuelve 0. Con varios coincide por VID/PID y, si no,
    por capacidad; si no hay coincidencia devuelve None para que se pregunte.
    """
    bloques_txt = (interpretacion or {}).get("bloques") or []
    if not bloques_txt:
        return None
    if len(bloques_txt) == 1:
        return 0
    usb = usb or {}
    vid = (usb.get("vid") or "").strip().upper()
    pid = (usb.get("pid") or "").strip().upper()
    if vid and pid:
        for i, bloque in enumerate(bloques_txt):
            campos = bloque.get("campos") or {}
            if ((campos.get("vid") or "").upper() == vid
                    and (campos.get("pid") or "").upper() == pid):
                return i
    capacidad = (usb.get("capacidad") or "").strip().upper().replace(" ", "")
    if capacidad:
        for i, bloque in enumerate(bloques_txt):
            campos = bloque.get("campos") or {}
            cap = (campos.get("capacidad") or "").upper().replace(" ", "")
            if cap and cap == capacidad:
                return i
    return None
