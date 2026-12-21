#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
nucleo - Lógica de datos y textos de BDSolutionsUSB (sin dependencias de Qt).

Contiene el acceso a dbusb.db, los tips de proteccion contra escritura por
familia de controlador y el renderizado de la ficha y de la guia. Tanto la
app de PyQt5 (app.py) como la de tkinter (app_tk.py) importan este modulo,
de modo que la lógica y los textos se mantienen en un solo sitio.
"""

import html
import os
import re
import sqlite3
import zlib
import sys
import time
import traceback

SOLO_LECTURA = False

# ------------------------------------------------------- Marca del producto
APP_NAME = "BDSolutionsUSB"
MARCA = "Yasoft Soluciones Seguras"
MARCA_LARGA = "Desarrollado por " + MARCA
APP_VERSION = "2.1"


def _dir_origen():
    """Carpeta que contiene nucleo.py (desarrollo o _MEIPASS en el .exe)."""
    return os.path.dirname(os.path.abspath(__file__))


def _dir_programa():
    """Carpeta del ejecutable cuando esta empaquetado con PyInstaller."""
    return os.path.dirname(os.path.abspath(sys.executable))


def _es_congelado():
    return bool(getattr(sys, "frozen", False))


def dir_datos_usuario():
    """Carpeta de datos del usuario para la base cifrada (%LOCALAPPDATA%\\BDRepairUSB).

    Se usa tanto en desarrollo como en el ejecutable para que los datos del
    usuario nunca queden atrapados en Program Files (solo lectura) ni se
    pierdan al recompilar.
    """
    base = os.environ.get("LOCALAPPDATA") or _dir_origen()
    carpeta = os.path.join(base, "BDSolutionsUSB")
    try:
        os.makedirs(carpeta, exist_ok=True)
    except OSError:
        pass
    return carpeta


BASE_DIR = _dir_origen()
DB_PATH = os.path.join(BASE_DIR, "dbusb.db")
LOG_PATH = os.path.join(_dir_programa() if _es_congelado() else _dir_origen(),
                        "BDSolutionsUSB.log")


def preparar_bd():
    """Prepara la base para el desarrollo y devuelve su ruta.

    En el desarrollo no hace nada (se usa el dbusb.db de la carpeta).
    En el ejecutable de PyInstaller la base ya no se copia: se guarda
    ofuscada en un unico fichero comprimido (ver `abrir_base`).
    """
    global BASE_DIR, DB_PATH, SOLO_LECTURA
    if not _es_congelado():
        return DB_PATH
    embebida = os.path.join(getattr(sys, "_MEIPASS", _dir_programa()),
                            "dbusb.db")
    destino = os.path.join(_dir_programa(), "dbusb.db")
    if os.path.exists(destino):
        BASE_DIR, DB_PATH, SOLO_LECTURA = _dir_programa(), destino, False
    else:
        BASE_DIR, DB_PATH, SOLO_LECTURA = embebida, embebida, True
    return DB_PATH


# ------------------------------------------- base oculta (zlib + ofuscacion)
# El ejecutable no deja un .db copiable al lado: la base se mantiene en
# memoria (`sqlite3.Connection.deserialize`) y al salir se vuelca comprimida
# y ofuscada en el fichero OCULTO, que no es una base sqlite valida.

OCULTO = "datos.bin"
_CABECERA = b"BDRUSB\x1a\x00"
_CLAVE = b"Yasoft Soluciones Seguras"


def cifrar(datos):
    """Comprime y ofusca los bytes de la base para guardarlos en disco."""
    bruto = zlib.compress(bytes(datos), 9)
    llave = _CLAVE
    mezcla = bytes(bruto[i] ^ llave[i % len(llave)] for i in range(len(bruto)))
    return _CABECERA + mezcla


def descifrar(blob):
    """Inverso de cifrar. Lanza ValueError si el fichero no es el nuestro."""
    blob = bytes(blob)
    if not blob.startswith(_CABECERA):
        raise ValueError("El fichero de datos no tiene el formato esperado.")
    cuerpo = blob[len(_CABECERA):]
    llave = _CLAVE
    bruto = bytes(cuerpo[i] ^ llave[i % len(llave)] for i in range(len(cuerpo)))
    try:
        return zlib.decompress(bruto)
    except zlib.error as exc:
        raise ValueError("No se pudo leer el fichero de datos: %s" % exc)


def ruta_oculta():
    """Fichero donde el ejecutable guarda la base (datos del usuario)."""
    if _es_congelado():
        return os.path.join(dir_datos_usuario(), OCULTO)
    return os.path.join(BASE_DIR, OCULTO)


def abrir_base():
    """Devuelve la lista DB sin dejar nunca un .db copiable en la carpeta.

    En desarrollo se mantiene el dbusb.db normal (los desarrolladores y
    las pruebas trabajan sobre el archivo). En el ejecutable la base se
    carga en memoria desde el volcado ofuscado o, si aun no existe, desde
    la dbusb.db embebida en el paquete.

    Si hay un datos.bin viejo junto al .exe (ruta anterior) y no hay uno
    en la carpeta de datos del usuario, se migra automaticamente para no
    perder los datos del usuario al actualizar.
    """
    if not _es_congelado():
        return DB(preparar_bd())
    global BASE_DIR, DB_PATH, SOLO_LECTURA
    BASE_DIR, DB_PATH, SOLO_LECTURA = _dir_programa(), ruta_oculta(), False
    ruta = DB_PATH
    datos = None

    # Migracion: si existe datos.bin viejo junto al .exe y no hay uno
    # nuevo en LOCALAPPDATA, copialo antes de seguir.
    if not os.path.exists(ruta):
        ruta_vieja = os.path.join(_dir_programa(), OCULTO)
        if os.path.exists(ruta_vieja):
            try:
                import shutil
                os.makedirs(os.path.dirname(ruta), exist_ok=True)
                shutil.copy2(ruta_vieja, ruta)
            except OSError:
                pass

    if os.path.exists(ruta):
        try:
            with open(ruta, "rb") as fh:
                datos = descifrar(fh.read())
        except (OSError, ValueError):
            datos = None
    if datos is None:
        origen = os.path.join(getattr(sys, "_MEIPASS", _dir_programa()),
                              "dbusb.db")
        if not os.path.exists(origen):
            raise FileNotFoundError(
                "No se encontro la base de datos embebida: %s" % origen)
        with open(origen, "rb") as fh:
            datos = fh.read()
    return DB(datos=datos, path=ruta)


def exportar_bd(db, ruta):
    """Escribe una copia completa y valida de la base en `ruta`."""
    datos = db.serializar()
    with open(ruta, "wb") as fh:
        fh.write(datos)
    return len(datos)


def registrar_excepcion(texto):
    """Anota una excepcion en el log junto al programa. Devuelve la ruta."""
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write("\n" + "=" * 72 + "\n")
            fh.write(texto.rstrip("\n") + "\n")
        return LOG_PATH
    except OSError:
        return ""


def ultima_excepcion():
    return traceback.format_exc()


def dir_recursos():
    """Carpeta de recursos embebidos (iconos)."""
    if _es_congelado():
        return getattr(sys, "_MEIPASS", _dir_programa())
    return _dir_origen()


def ruta_icono(nombre, tam=48):
    """Ruta al PNG de un icono o '' si no existe (el llamante usa texto)."""
    for base in (os.path.join(dir_recursos(), "iconos"),
                 os.path.join(BASE_DIR, "iconos")):
        ruta = os.path.join(base, "%s_%d.png" % (nombre, tam))
        if os.path.exists(ruta):
            return ruta
    return ""


COLS = [
    ("id", "ID", 50),
    ("marca", "Marca", 120),
    ("capacidad", "Capacidad", 90),
    ("controlador", "Controlador", 120),
    ("controller_number", "Controller N\u00ba", 160),
    ("flash_id_code", "Flash ID", 180),
    ("flash_ide_name", "Flash IDE name", 190),
    ("herramienta", "Herramienta", 220),
    ("estado", "Estado", 100),
]

ESTADO_STYLE = {
    "Reparado": ("#15803d", "#ffffff"),
    "No reparado": ("#b91c1c", "#ffffff"),
    "Sin reparar": ("#b91c1c", "#ffffff"),
    "En proceso": ("#d97706", "#ffffff"),
}

# Tinte suave para filas completas (modo oscuro): legible con texto claro.
ESTADO_ROW_BG = {
    "Reparado": "#14301E",
    "No reparado": "#301616",
    "Sin reparar": "#301616",
    "En proceso": "#2C2412",
}

# Estado vacio/desconocido: fila y badge neutros (siempre oscuros y legibles).
ESTADO_NEUTRO = ("#475569", "#ffffff")
ESTADO_ROW_BG_NEUTRO = "#111A14"


def normalizar_estado(valor):
    t = str(valor or "").strip().lower()
    if not t:
        return ""
    if "proceso" in t:
        return "En proceso"
    if "no repar" in t or "sin repar" in t or t in ("malo", "dañado", "danado"):
        return "No reparado"
    if "repar" in t or t in ("ok", "listo", "funciona"):
        return "Reparado"
    return str(valor or "").strip()


def estilo_estado(valor):
    """(bg_badge, fg_badge, bg_fila) para un estado normalizado.

    Nunca devuelve None: los estados vacios/desconocidos usan tono neutro
    oscuro, de modo que la fila siempre tiene fondo y texto legibles.
    """
    est = normalizar_estado(valor)
    badge = ESTADO_STYLE.get(est)
    if not badge:
        return (ESTADO_NEUTRO[0], ESTADO_NEUTRO[1], ESTADO_ROW_BG_NEUTRO)
    return (badge[0], badge[1], ESTADO_ROW_BG.get(est, ESTADO_ROW_BG_NEUTRO))

# ------------------------------------------------- Tips por familia

GENERAL_WP = [
    ("Interruptor fisico", "Muchos USB y adaptadores SD tienen un switch <b>Lock</b> en el lateral. "
     "Es la causa mas comun y la mas facil de descartar."),
    ("Otro puerto / otra PC", "Prueba otro puerto USB (preferiblemente trasero, sin hub) y otra "
     "maquina. Descarta directivas de grupo, antivirus o politica de empresa."),
    ("Atributo de solo lectura", "diskpart &rarr; <code>list disk</code> &rarr; <code>select disk N</code> "
     "&rarr; <code>attributes disk clear readonly</code>"),
    ("Registro de Windows", "Clave <code>HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\"
     "StorageDevicePolicies</code>: si <code>WriteProtect = 1</code> ponlo en <b>0</b> y reinicia."),
    ("Chkdsk", "<code>chkdsk X: /f</code> (X = letra de la unidad). Si el sistema de archivos esta "
     "danado, Windows bloquea la escritura."),
    ("Respaldo antes de flashear", "Copia todo lo que puedas leer. Si el NAND esta degradado, "
     "cualquier escritura puede dejar la memoria inutilizable."),
    ("MPTool del fabricante", "Si el controlador esta identificado (ver tabla de familias), usa su "
     "MPTool con el <b>firmware exacto</b> del Flash ID. Un firmware incorrecto = brick."),
    ("Capacidad falsa (FALSA)", "En la BD hay casos marcados como <b>128 GB (FALSA)</b> y "
     "<b>256 GB (FALSA)</b>: el pendrive anuncia mas de lo que tiene. En el MPTool hay que "
     "fijar el <b>User Area Size</b> real del NAND; si no, el sistema lo monta con solo "
     "lectura o se cuelga al escribir."),
    ("Formateo de bajo nivel", "Ultimo recurso: HDD Low Level Format / formato a nivel de bloque. "
     "Requiere que el MPTool reconozca el NAND; si no, no arranca."),
]

# (clave, nombre, MPTool, [consejos])
FAMILIAS = [
    ("smi", "SMI (Silicon Motion)", "SMI MPTool / SM32Xtool",
     ["Modelos frecuentes en la BD: SM3257ENAA, SM3257ENBA, SM3257ENLT, SM3267AE, SM3267AB, "
      "SM3268AB, SM3261AB.",
      "En <b>User Area Size</b> / <b>Flash Size</b> marca la capacidad real del NAND; si no "
      "coincide, la unidad se monta como solo lectura.",
      "Proceso tipico: Load Flash ID &rarr; F. Format (Make USB) &rarr; reinsertar y formatear "
      "en Windows. No lo interrumpas.",
      "Para pendrive ADATA, prueba antes <b>ADATA SMI RecoverTool</b>."]),
    ("phison", "Phison", "Phison MPALL / UPTool",
     ["Modelos frecuentes: PS2251-07 (PS2307), PS2251-61 (PS2261), PS2251-67 (PS2267), "
      "PS2251-68 (PS2268), PS2251-32 (PS2232).",
      "El firmware .dat debe corresponder al <b>numero de revision</b> del chip, no solo a la "
      "serie: PS2251-07 usa PS2307.",
      "MPALL: 1) Load Flash ID 2) F. All 3) Save Profiles. Desconecta solo cuando termine.",
      "Si el chip esta en modo DFU usa <b>Phison UPTool</b> en vez de MPALL."]),
    ("chipsbank", "Chipsbank", "Chipsbank V98 APTool",
     ["Modelos frecuentes: CBM2098S (V98S), CBM2099E.",
      "Usa el modo <b>Full Scan</b> para forzar la deteccion del NAND.",
      "Si el V98 no detecta nada, prueba la build V98S correspondiente al chip.",
      "Nunca uses un APTool de otra generacion de chip."]),
    ("ite", "ITE", "ITE MPTool (DFU)",
     ["Modelos frecuentes: IT1176 A1BA.",
      "El MPTool de ITE es muy sensible: pide exactamente la version de firmware del chip.",
      "Si el USB no aparece, entra en modo DFU con el pin o con el boton del adaptador.",
      "Copia el firmware antes de grabar; algunos ITE solo funcionan una vez."]),
    ("innostor", "Innostor", "Innostor MPTool",
     ["Modelos frecuentes: IS916 D1.",
      "Comprueba el <b>IS916</b> contra IS907/IS908: el firmware no es intercambiable.",
      "Selecciona la configuracion que coincida con marca + capacidad + NAND.",
      "Si el MPTool no lista el NAND, actualiza a la ultima version y reintenta."]),
    ("solid state systems", "Solid State Systems (SSS)", "SSS6692 MPTool",
     ["Modelos frecuentes: TC58NC6620 / SSS6692-B5.",
      "El SSS6692 usa firmware propio segun el NAND TC58.",
      "Muchos casos se resuelven solo con <b>Restore/Format</b>, sin flasheo a bajo nivel."]),
    ("firstchip", "FirstChip", "FirstChip MpTools",
     ["Modelos frecuentes: FC1178BC.",
      "Respeta el <b>Flash ID</b> al 100 %: si difiere en un bit, no arranca.",
      "Usa la version de MpTools que coincida con la fecha de firmware indicada en la BD."]),
    ("skymedi", "Skymedi", "Skymedi MPTool",
     ["Modelos frecuentes: SK6211BA.",
      "Selecciona el firmware SK6211 exacto segun el NAND.",
      "Skymedi suele pedir <b>Make USB</b> antes del formato del sistema de archivos."]),
    ("alcor", "Alcor", "AlcorMP",
     ["Modelos frecuentes: AU6989SN.",
      "En <b>Operation Mode</b> elige <b>Force IC</b> y fija el firmware segun el Flash ID.",
      "En modo Full Scan se formatea todo el NAND, descarta el contenido.",
      "Para AU6xxx antiguos prueba una version anterior de AlcorMP."]),
    ("toshiba", "Toshiba", "Toshiba Restore / MPTool TC58",
     ["Modelos frecuentes: TC58NC6620, TC58NC6621.",
      "<b>Toshiba Restore</b> funciona cuando el problema es solo de firmware.",
      "Verifica el idioma/región del firmware antes de grabar."]),
    ("samsung", "Samsung", "Samsung Formatter / MPTool",
     ["Los pendrive Samsung calidad OEM usan firmware propio.",
      "Samsung Formatter solo formatea: si el problema es de lectura del NAND, no sirve.",
      "Comprueba que el firmware corresponda a la capacidad real (8/16/32 GB)."]),
    ("ameco", "Ameco-Micov", "Ameco MPTool",
     ["MPTool de Ameco con firmware por modelo.",
      "Rara vez hace falta flashear: suele bastar con formato a bajo nivel."]),
    ("silicongo", "KingSpec / SiliconGo", "MPTool del fabricante",
     ["Marcas OEM con controlador SiliconGo: pide el MPTool al fabricante.",
      "Verifica la capacidad declarada frente al NAND real antes de flashear."]),
    ("huayi", "HuaYi", "HuaYi MPTool",
     ["Usa el firmware HY correspondiente al modelo.",
      "Comprueba que el NAND esté en la lista de soportados por la version."]),
    ("appotech", "Appotech", "Appotech MPTool (MSFormat)",
     ["MPTool Appotech con firmware por capacidad.",
      "El formato a bajo nivel suele bastar para desbloquear la escritura."]),
    ("asolid", "ASolid", "ASolid MPTool",
     ["Un solo caso en la BD. Usa el MPTool de ASolid para el chip detectado.",
      "Identifica el controlador con ChipGenius antes de descargar cualquier firmware."]),
]

GENERIC = ("Generico", "MPTool del fabricante",
           ["Identifica el controlador con <b>ChipGenius</b> o "
            "<b>Flash Drive Information Extractor</b>.",
            "Descarga la MPTool del <b>fabricante exacto</b> y el firmware que corresponda al "
            "Flash ID antes de grabar.",
            "Si no reconoces el chip, no flashees: un firmware erroneo deja la memoria sin "
            "arrancar y sin forma de recuperarla."])

FAMILIA_KEY = [f[0] for f in FAMILIAS]


def familia_de(row):
    """Devuelve (nombre, mptool, consejos) para el controlador del registro."""
    texto = " ".join([row.get("controlador") or "", row.get("controller_number") or ""]).lower()
    for key, nombre, mptool, consejos in FAMILIAS:
        if key in texto:
            return nombre, mptool, consejos
    return GENERIC


def sin_tags(txt):
    """Quita el HTML de los tips para poder mostrarlos en celdas de tabla."""
    return " ".join(re.sub(r"<[^>]+>", " ", txt or "").split())


def relacion_memoria(db, reg):
    """Resumen de lo que ya hay en la BD para la memoria descrita en el registro.

    Se usa en la previsualizacion de la importacion TXT para relacionar el
    Flash ID y el controlador del fichero con los casos existentes, mas la
    familia (MPTool) y el tip que corresponden a ese controlador.
    """
    fid = (reg.get("flash_id_code") or "").strip()
    ctrl = (reg.get("controlador") or "").strip()
    nombre_fam, mptool, consejos = familia_de(reg)
    partes = []

    if fid:
        try:
            n = len(db.buscar_flash_id(fid, limite=0))
        except Exception:
            n = 0
        if n:
            partes.append("Flash ID %s: %d caso(s) existentes" % (fid, n))
        else:
            partes.append("Flash ID %s: sin casos todavia" % fid)

    if ctrl:
        try:
            with db.connect() as c:
                n_ctrl = c.execute(
                    "SELECT COUNT(*) FROM soluciones WHERE controlador = ?",
                    (ctrl,)).fetchone()[0]
        except Exception:
            n_ctrl = 0
        partes.append("controlador %s: %d caso(s)" % (ctrl, n_ctrl))

    partes.append("Familia %s - %s" % (nombre_fam, mptool))

    tip = sin_tags(consejos[0]) if consejos else ""
    if tip:
        partes.append("Tip: " + (tip[:90] + ("…" if len(tip) > 90 else "")))
    return " · ".join(partes)


def relacion_tipos_completos(reg):
    """Todos los tips (sin HTML) de la familia del registro, para el tooltip."""
    _nombre, mptool, consejos = familia_de(reg)
    lineas = ["Familia / MPTool: %s" % mptool, ""]
    lineas += ["%d. %s" % (i + 1, sin_tags(c)) for i, c in enumerate(consejos)]
    return "\n".join(lineas)


# ------------------------------------------------- Temas

TEMAS = {
    "claro": {
        "bg": "#f7fbf7", "fg": "#1b2a1e", "muted": "#5f7a63",
        "sec": "#3f5a47", "placeholder": "#4f6b57",
        "card": "#e9f5ea", "line": "#cfe6d3", "accent": "#2f9e54",
        "tip_bg": "#e6f6e8", "tip_fg": "#1f6b32", "head": "#14532d",
        "qss": """
QWidget { background-color: #f4faf4; color: #1b2a1e; font-size: 13px; }
/* las etiquetas nunca pintan fondo: dentro del rail, del banner y de la
   barra de estado deben dejar ver el fondo oscuro (texto claro) */
QLabel { background: transparent; }
QMainWindow, QDialog { background-color: #eaf5eb; }
QTabWidget::pane { border: 1px solid #cfe6d3; border-radius: 8px; background: #ffffff; }
QTabBar::tab { background: #dceee0; color: #2c4632; padding: 9px 20px; margin-right: 4px;
    border-top-left-radius: 8px; border-top-right-radius: 8px; }
QTabBar::tab:hover { background: #cfe6d3; }
QTabBar::tab:selected { background: #2f9e54; color: #ffffff; font-weight: bold; }
QGroupBox { border: 1px solid #cfe6d3; border-radius: 8px; margin-top: 14px;
    background: #ffffff; font-weight: bold; color: #14532d; padding: 10px; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
QPushButton { background: #e3f2e6; border: 1px solid #bfdcc5; border-radius: 6px;
    padding: 7px 16px; }
QPushButton:hover { background: #d5ebd9; border-color: #9dc7a6; }
QPushButton:pressed { background: #c8e3cd; }
QPushButton#primary { background: #2f9e54; color: #ffffff; border: 1px solid #268545;
    font-weight: bold; }
QPushButton#primary:hover { background: #268545; }
QPushButton#success { background: #16a34a; color: #ffffff; border: 1px solid #14903f;
    font-weight: bold; }
QPushButton#success:hover { background: #14903f; }
QLineEdit, QComboBox { border: 1px solid #bfdcc5; border-radius: 6px; padding: 7px 8px;
    background: #ffffff; selection-background-color: #2f9e54; selection-color: #ffffff; }
QLineEdit:focus, QComboBox:focus { border: 2px solid #2f9e54; padding: 6px 7px; }
QLineEdit::placeholder { color: #4f6b57; }
QComboBox::drop-down { border: none; width: 18px; }
QTableWidget { background: #ffffff; gridline-color: #e4f1e6;
    alternate-background-color: #f4faf4; border: 1px solid #cfe6d3; border-radius: 6px;
    selection-background-color: #cfe9d5; selection-color: #14532d; }
QTableWidget::item { padding: 4px; }
QHeaderView::section { background: #14532d; color: #ffffff; font-weight: bold;
    padding: 8px; border: none; }
QHeaderView::section:hover { background: #2f9e54; }
QTextEdit, QTextBrowser, QPlainTextEdit { background-color: #ffffff;
    color: #1b2a1e; border: 1px solid #cfe6d3; border-radius: 8px; }
QSplitter::handle { background: #cfe6d3; height: 5px; }
QToolBar { background: #ffffff; border: 0px; border-bottom: 1px solid #cfe6d3;
    spacing: 6px; padding: 6px; }
QToolButton { background: transparent; border: 1px solid transparent; border-radius: 6px;
    padding: 7px 14px; color: #1b2a1e; }
QToolButton:hover { background: #e3f2e6; border-color: #bfdcc5; }
QToolButton#accentTool { background: #2f9e54; color: #ffffff; font-weight: bold; }
QToolButton#accentTool:hover { background: #268545; }
QToolButton#okTool { background: #16a34a; color: #ffffff; font-weight: bold; }
QToolButton#okTool:hover { background: #14903f; }
QMenuBar { background: #ffffff; border-bottom: 1px solid #cfe6d3; padding: 2px 8px; }
QMenuBar::item { background: transparent; padding: 6px 12px; border-radius: 6px; color: #1b2a1e; }
QMenuBar::item:selected { background: #2f9e54; color: #ffffff; }
QMenu { background: #ffffff; border: 1px solid #bfdcc5; padding: 5px; }
QMenu::item { padding: 7px 30px 7px 14px; border-radius: 6px; color: #1b2a1e; }
QMenu::item:selected { background: #2f9e54; color: #ffffff; }
QMenu::item:disabled { color: #9db5a3; }
QMenu::separator { height: 1px; background: #cfe6d3; margin: 4px 10px; }
QStatusBar { background: #14532d; color: #ffffff; }
QStatusBar::item { border: none; }
QFrame#banner { background: #14532d; border-radius: 10px; }
QWidget#rail { background: #10472a; border: none; }
QPushButton#rail { background: transparent; color: #cde9d4; border: none;
    border-radius: 8px; padding: 13px 10px; text-align: left; font-size: 13px; }
QPushButton#rail:hover { background: #1c5f37; color: #ffffff; }
QPushButton#rail:checked { background: #2f9e54; color: #ffffff; font-weight: bold; }
QToolButton#iconTool { padding: 6px 12px; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: #eaf5eb; width: 12px; border-radius: 6px; margin: 0; }
QScrollBar::handle:vertical { background: #b3d3ba; border-radius: 6px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #93c1a0; }
QScrollBar:horizontal { background: #eaf5eb; height: 12px; border-radius: 6px; margin: 0; }
QScrollBar::handle:horizontal { background: #b3d3ba; border-radius: 6px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QLabel#clienteCard { background: #ffffff; border: 1px solid #cfe6d3; border-radius: 10px; }
QLabel#licCard { background: #ffffff; border: 1px solid #cfe6d3; border-radius: 10px; }
""",
    },
    "oscuro": {
        "bg": "#061a0d", "fg": "#dcf5e2", "muted": "#8fbf9a",
        "sec": "#b7d6c2", "placeholder": "#9fc4ab",
        "card": "#0f2b18", "line": "#1e4a2c", "accent": "#34d35f",
        "tip_bg": "#12301c", "tip_fg": "#a8e6b6", "head": "#9ef0b4",
        "qss": """
QWidget { background-color: #0a2013; color: #dcf5e2; font-size: 13px; }
QLabel { background: transparent; }
QMainWindow, QDialog { background-color: #04140b; }
QTabWidget::pane { border: 1px solid #1e4a2c; border-radius: 8px; background: #0a2013; }
QTabBar::tab { background: #123019; color: #a8cfb3; padding: 9px 20px; margin-right: 4px;
    border-top-left-radius: 8px; border-top-right-radius: 8px; }
QTabBar::tab:hover { background: #1a4026; }
QTabBar::tab:selected { background: #34d35f; color: #04140a; font-weight: bold; }
QGroupBox { border: 1px solid #1e4a2c; border-radius: 8px; margin-top: 14px;
    background: #0a2013; font-weight: bold; color: #9ef0b4; padding: 10px; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
QPushButton { background: #15321f; border: 1px solid #27573a; border-radius: 6px;
    padding: 7px 16px; }
QPushButton:hover { background: #1d4229; border-color: #3a7a51; }
QPushButton:pressed { background: #0d2517; }
QPushButton#primary { background: #34d35f; color: #04140a; border: 1px solid #28bd53;
    font-weight: bold; }
QPushButton#primary:hover { background: #28bd53; }
QPushButton#success { background: #22c55e; color: #06281a; border: 1px solid #16a34a;
    font-weight: bold; }
QPushButton#success:hover { background: #16a34a; }
QLineEdit, QComboBox { border: 1px solid #27573a; border-radius: 6px; padding: 7px 8px;
    background: #0a2013; selection-background-color: #34d35f; selection-color: #04140a; }
QLineEdit:focus, QComboBox:focus { border: 2px solid #34d35f; padding: 6px 7px; }
QLineEdit::placeholder { color: #9fc4ab; }
QComboBox::drop-down { border: none; width: 18px; }
QTableWidget { background: #0a2013; gridline-color: #1a3d24;
    alternate-background-color: #0f2b18; border: 1px solid #1e4a2c; border-radius: 6px;
    selection-background-color: #1d7a41; selection-color: #ffffff; }
QTableWidget::item { padding: 4px; }
QHeaderView::section { background: #123019; color: #dcf5e2; font-weight: bold;
    padding: 8px; border: none; }
QHeaderView::section:hover { background: #256b3d; }
QTextEdit, QTextBrowser, QPlainTextEdit { background-color: #0a2013;
    color: #dcf5e2; border: 1px solid #1e4a2c; border-radius: 8px; }
QSplitter::handle { background: #1e4a2c; height: 5px; }
QToolBar { background: #0a2013; border: 0px; border-bottom: 1px solid #1e4a2c;
    spacing: 6px; padding: 6px; }
QToolButton { background: transparent; border: 1px solid transparent; border-radius: 6px;
    padding: 7px 14px; color: #dcf5e2; }
QToolButton:hover { background: #15321f; border-color: #27573a; }
QToolButton#accentTool { background: #34d35f; color: #04140a; font-weight: bold; }
QToolButton#accentTool:hover { background: #28bd53; }
QToolButton#okTool { background: #22c55e; color: #04140a; font-weight: bold; }
QToolButton#okTool:hover { background: #16a34a; }
QMenuBar { background: #0a2013; border-bottom: 1px solid #1e4a2c; padding: 2px 8px; }
QMenuBar::item { background: transparent; padding: 6px 12px; border-radius: 6px; color: #dcf5e2; }
QMenuBar::item:selected { background: #34d35f; color: #04140a; }
QMenu { background: #0f2b18; border: 1px solid #27573a; padding: 5px; }
QMenu::item { padding: 7px 30px 7px 14px; border-radius: 6px; color: #dcf5e2; }
QMenu::item:selected { background: #34d35f; color: #04140a; }
QMenu::item:disabled { color: #5f8a6c; }
QMenu::separator { height: 1px; background: #1e4a2c; margin: 4px 10px; }
QStatusBar { background: #04140b; color: #bfe6cb; }
QStatusBar::item { border: none; }
QFrame#banner { background: #04140b; border: 1px solid #1e4a2c; border-radius: 10px; }
QWidget#rail { background: #031008; border: none; }
QPushButton#rail { background: transparent; color: #9fc4aa; border: none;
    border-radius: 8px; padding: 13px 10px; text-align: left; font-size: 13px; }
QPushButton#rail:hover { background: #123019; color: #ffffff; }
QPushButton#rail:checked { background: #34d35f; color: #04140a; font-weight: bold; }
QToolButton#iconTool { padding: 6px 12px; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: #061a0d; width: 12px; border-radius: 6px; margin: 0; }
QScrollBar::handle:vertical { background: #27573a; border-radius: 6px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #3a7a51; }
QScrollBar:horizontal { background: #061a0d; height: 12px; border-radius: 6px; margin: 0; }
QScrollBar::handle:horizontal { background: #27573a; border-radius: 6px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QLabel#clienteCard { background: #0a2013; border: 1px solid #1e4a2c; border-radius: 10px; }
QLabel#licCard { background: #0a2013; border: 1px solid #1e4a2c; border-radius: 10px; }
""",
    },
}


# ------------------------------------------------------- Clientes

COLS_CLIENTE = [
    ("id", "ID", 50),
    ("nombre_apellidos", "Nombre y apellidos", 230),
    ("carnet", "Carnet", 130),
    ("marca_memoria", "Marca memoria", 160),
    ("celular", "Celular", 130),
    ("fecha_alta", "Fecha", 110),
    ("caso", "Caso atendido", 200),
]


def validar_cliente(data):
    """Normaliza y valida un cliente. Devuelve (registro, None) o (None, error)."""
    nombre = " ".join((data.get("nombre_apellidos") or "").split())
    carnet = (data.get("carnet") or "").strip()
    celular = (data.get("celular") or "").strip().replace(" ", "")
    celular = celular.replace("-", "")
    if celular.upper().startswith("+53"):
        celular = celular[3:]
    if celular.upper().startswith("0053"):
        celular = celular[4:]
    limpio = dict(
        nombre_apellidos=nombre,
        carnet=carnet,
        marca_memoria=(data.get("marca_memoria") or "").strip(),
        celular=celular,
        fecha_alta=(data.get("fecha_alta") or "").strip(),
        solucion_id=data.get("solucion_id"),
        notas=(data.get("notas") or "").strip(),
    )
    if not nombre:
        return None, "falta el nombre y apellidos"
    if not carnet:
        return None, "falta el carnet de identidad"
    carnet = carnet.replace(" ", "").replace("-", "").replace(".", "")
    limpio["carnet"] = carnet
    if not carnet.isdigit():
        return None, "el carnet debe contener solo digitos"
    if not 8 <= len(carnet) <= 12:
        return None, ("el carnet debe tener entre 8 y 12 digitos "
                      "(tiene %d)" % len(carnet))
    if celular:
        if not celular.isdigit():
            return None, "el celular debe contener solo digitos"
        if len(celular) != 8:
            return None, "el celular debe tener 8 digitos (tiene %d)" % len(celular)
    if not limpio["fecha_alta"]:
        limpio["fecha_alta"] = time.strftime("%d/%m/%Y")
    if limpio["solucion_id"] in (None, "", 0, "0", "-"):
        limpio["solucion_id"] = None
    else:
        try:
            limpio["solucion_id"] = int(limpio["solucion_id"])
        except (TypeError, ValueError):
            return None, "el caso asociado no es valido"
    return limpio, None


# ------------------------------------------------- Herramientas (catalogo)

#: Categorias admitidas en la pestana Herramientas.
HERR_CATEGORIAS = ("Diagnostico", "Reparacion", "MPTool", "MicroSD",
                   "Gestion", "Otro")

# Clasificacion inicial por nombre conocido (solo se aplica en la migracion
# y unicamente a las herramientas que ya estan en la base). El texto de la
# descripcion de cada herramienta no se toca.
_CATEGORIAS_NOMBRE = (
    ("chipgenius", "Diagnostico"),
    ("flash drive information extractor", "Diagnostico"),
    ("usbdeview", "Diagnostico"),
    ("h2testw", "Diagnostico"),
    ("mpall", "MPTool"),
    ("sm32xtool", "MPTool"),
    ("mptool", "MPTool"),
    ("alcormp", "MPTool"),
    ("rmprepusb", "Gestion"),
    ("check flash", "Reparacion"),
    ("hdd low level format", "Gestion"),
    ("formatter", "Reparacion"),
    ("restore", "Reparacion"),
)


def categoria_por_nombre(nombre):
    """Categoria de una herramienta segun su nombre, o '' si no se conoce."""
    base = (nombre or "").strip().lower()
    if not base:
        return ""
    for fragmento, cat in _CATEGORIAS_NOMBRE:
        if fragmento in base:
            return cat
    return ""


# ---------------------------------------------------------------- DB

class DB:
    def __init__(self, path=None, datos=None):
        # DB_PATH se resuelve en cada llamada para recoger la copia que
        # preparar_bd() deja junto al ejecutable en el empaquetado.
        self.path = path if path else DB_PATH
        # Cuando llega `datos` la base vive en memoria: no hay ningun
        # fichero .db que se pueda copiar ni reproducir.
        self._memoria = None
        if datos is not None:
            conn = sqlite3.connect(":memory:")
            conn.row_factory = sqlite3.Row
            conn.deserialize(bytes(datos))
            self._memoria = conn

    @property
    def es_memoria(self):
        return self._memoria is not None

    def connect(self):
        if self._memoria is not None:
            return self._memoria
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def serializar(self):
        """Bytes de la base completa (para exportar una copia valida)."""
        if self._memoria is not None:
            return self._memoria.serialize()
        with open(self.path, "rb") as fh:
            return fh.read()

    def guardar_oculto(self):
        """Vuelca la base en memoria al fichero ofuscado. True si guardo."""
        if self._memoria is None:
            return False
        destino = self.path
        temporal = destino + ".tmp"
        with open(temporal, "wb") as fh:
            fh.write(cifrar(self._memoria.serialize()))
        os.replace(temporal, destino)
        return True

    def check(self):
        if self._memoria is None and not os.path.exists(self.path):
            raise FileNotFoundError("No se encontro la base de datos: %s" % self.path)
        with self.connect() as c:
            cur = c.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tablas = {r[0] for r in cur.fetchall()}
        faltan = [t for t in ("soluciones", "marcas", "herramientas") if t not in tablas]
        if faltan:
            raise RuntimeError("Faltan tablas en dbusb.db: %s" % ", ".join(faltan))
        self.migrar()
        try:
            self.normalizar_ids()
        except Exception:
            registrar_excepcion(ultima_excepcion())

    def _necesita_normalizar(self, c):
        """True si hay huecos, duplicados o contadores por encima del maximo."""
        for tabla in ("soluciones", "marcas", "herramientas", "cliente"):
            ids = [r[0] for r in c.execute(
                "SELECT id FROM %s ORDER BY id" % tabla).fetchall()]
            seq = c.execute("SELECT seq FROM sqlite_sequence WHERE name=?",
                            (tabla,)).fetchone()
            seq = seq[0] if seq else 0
            if not ids:
                if seq:
                    return True
                continue
            if len(set(ids)) != len(ids):
                return True
            if ids != list(range(1, len(ids) + 1)):
                return True
            if seq > ids[-1]:
                return True
        return False

    def normalizar_ids(self):
        """Renumera los id 1..N, remapea cliente.solucion_id y ajusta conteos.

        Devuelve True si cambio algo. Es idempotente: una segunda llamada
        devuelve False sin tocar nada.
        """
        with self.connect() as c:
            if not self._necesita_normalizar(c):
                return False
            mapa = {}
            for tabla in ("soluciones", "marcas", "herramientas", "cliente"):
                ids = [r[0] for r in c.execute(
                    "SELECT id FROM %s ORDER BY id" % tabla).fetchall()]
                if not ids:
                    continue
                # primero todo a negativos unicos, luego al valor final
                c.execute("UPDATE %s SET id=-id" % tabla)
                for n, viejo in enumerate(ids, 1):
                    c.execute("UPDATE %s SET id=? WHERE id=?" % tabla,
                              (n, -viejo))
                if tabla == "soluciones":
                    mapa = {viejo: n for n, viejo in enumerate(ids, 1)}
            for viejo, nuevo in mapa.items():
                if viejo != nuevo:
                    c.execute("UPDATE cliente SET solucion_id=? "
                              "WHERE solucion_id=?", (nuevo, viejo))
            for tabla in ("soluciones", "marcas", "herramientas", "cliente"):
                mx = c.execute("SELECT MAX(id) FROM %s" % tabla
                               ).fetchone()[0] or 0
                if c.execute("SELECT 1 FROM sqlite_sequence WHERE name=?",
                             (tabla,)).fetchone():
                    c.execute("UPDATE sqlite_sequence SET seq=? WHERE name=?",
                              (mx, tabla))
                elif mx:
                    c.execute("INSERT INTO sqlite_sequence(name,seq) "
                              "VALUES(?,?)", (tabla, mx))
        return True

    # ---------------- clientes

    def migrar(self):
        """Crea tablas y columnas nuevas sin tocar los datos existentes."""
        with self.connect() as c:
            c.execute(
                """CREATE TABLE IF NOT EXISTS cliente (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre_apellidos TEXT NOT NULL,
                    carnet TEXT NOT NULL UNIQUE,
                    marca_memoria TEXT,
                    celular TEXT,
                    fecha_alta TEXT,
                    solucion_id INTEGER,
                    notas TEXT,
                    FOREIGN KEY (solucion_id) REFERENCES soluciones(id))""")
            cols = {r[1] for r in c.execute("PRAGMA table_info(herramientas)")}
            nuevas = [n for n in ("categoria", "url") if n not in cols]
            for n in nuevas:
                c.execute("ALTER TABLE herramientas ADD COLUMN %s TEXT" % n)
            if nuevas:
                # clasifica solo las herramientas cuyo nombre conocemos
                cur = c.cursor()
                for rid, nombre in cur.execute(
                        "SELECT id, nombre FROM herramientas").fetchall():
                    cat = categoria_por_nombre(nombre)
                    if cat:
                        cur.execute(
                            "UPDATE herramientas SET categoria=? "
                            "WHERE id=? AND (categoria IS NULL OR categoria='')",
                            (cat, rid))
            cols = {r[1] for r in c.execute("PRAGMA table_info(soluciones)")}
            nuevas = [n for n in ("vid", "pid") if n not in cols]
            for n in nuevas:
                c.execute("ALTER TABLE soluciones ADD COLUMN %s TEXT" % n)
            c.commit()
        return True

    def marcas_registradas(self):
        """Union de las marcas de la tabla marcas y las de soluciones."""
        out = set()
        with self.connect() as c:
            cur = c.cursor()
            for tabla, col in (("marcas", "nombre"), ("soluciones", "marca")):
                cur.execute("SELECT DISTINCT %s FROM %s WHERE %s IS NOT NULL "
                            "AND TRIM(%s) != ''" % (col, tabla, col, col))
                out.update((r[0] or "").strip() for r in cur.fetchall())
        out.discard("")
        return sorted(out, key=lambda s: s.lower())

    def list_casos(self, limite=500):
        """(id, etiqueta) de los casos, para el combo de clientes."""
        with self.connect() as c:
            cur = c.cursor()
            cur.execute("SELECT id, marca, capacidad, controlador FROM soluciones "
                        "ORDER BY id DESC LIMIT ?", (limite,))
            return [(r[0], "%s - %s %s (%s)" % (r[0], r[1] or "sin marca",
                                                r[2] or "", r[3] or "?"))
                    for r in cur.fetchall()]

    def list_clientes(self, texto=""):
        """Filas de la tabla cliente con los datos del caso asociado."""
        q = ("SELECT c.*, s.marca AS caso_marca, s.capacidad AS caso_cap, "
             "s.controlador AS caso_ctrl, s.estado AS caso_estado "
             "FROM cliente c LEFT JOIN soluciones s ON s.id = c.solucion_id "
             "WHERE 1=1")
        p = []
        t = (texto or "").strip()
        if t:
            q += (" AND (c.nombre_apellidos LIKE ? OR c.carnet LIKE ?"
                  " OR c.celular LIKE ? OR c.marca_memoria LIKE ?"
                  " OR c.notas LIKE ?)")
            like = "%" + t + "%"
            p.extend([like] * 5)
        q += " ORDER BY c.id DESC"
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(q, p)
            out = []
            for r in cur.fetchall():
                d = dict(r)
                if d.get("solucion_id") and d.get("caso_marca"):
                    d["caso"] = "%s - %s %s" % (d["solucion_id"],
                                                d["caso_marca"] or "",
                                                d["caso_cap"] or "")
                    d["caso_estado"] = d.get("caso_estado") or ""
                else:
                    d["caso"] = ""
                    d["caso_estado"] = ""
                out.append(d)
            return out

    def cliente_por_id(self, rid):
        for d in self.list_clientes():
            if d["id"] == rid:
                return d
        return None

    def add_cliente(self, data):
        """Alta de cliente. Devuelve el id. ValueError si no valida."""
        limpio, err = validar_cliente(data)
        if err:
            raise ValueError(err)
        with self.connect() as c:
            cur = c.cursor()
            if cur.execute("SELECT id FROM cliente WHERE carnet = ?",
                           (limpio["carnet"],)).fetchone():
                raise ValueError("Ya existe un cliente con el carnet %s"
                                 % limpio["carnet"])
            cur.execute(
                """INSERT INTO cliente (nombre_apellidos, carnet, marca_memoria,
                    celular, fecha_alta, solucion_id, notas)
                   VALUES (?,?,?,?,?,?,?)""",
                (limpio["nombre_apellidos"], limpio["carnet"],
                 limpio["marca_memoria"], limpio["celular"],
                 limpio["fecha_alta"], limpio["solucion_id"], limpio["notas"]))
            c.commit()
            return cur.lastrowid

    def upd_cliente(self, rid, campos):
        """Actualiza campos de un cliente. Devuelve el numero de filas."""
        permitidos = ("nombre_apellidos", "carnet", "marca_memoria", "celular",
                      "fecha_alta", "solucion_id", "notas")
        campos = {k: v for k, v in (campos or {}).items() if k in permitidos}
        if not campos:
            raise ValueError("Ningun campo valido que actualizar.")
        if any(k in campos for k in ("nombre_apellidos", "carnet")):
            actual = self.cliente_por_id(rid)
            if actual:
                base = dict(actual)
                base.update(campos)
                limpio, err = validar_cliente(base)
                if err:
                    raise ValueError(err)
                campos = {k: limpio[k] for k in campos}
                repetido = None
                with self.connect() as c:
                    repetido = c.execute(
                        "SELECT id FROM cliente WHERE carnet = ? AND id != ?",
                        (limpio["carnet"], rid)).fetchone()
                if repetido:
                    raise ValueError("Ya existe otro cliente con el carnet %s"
                                     % limpio["carnet"])
        q = "UPDATE cliente SET " + ", ".join("%s = ?" % k for k in campos)
        q += " WHERE id = ?"
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(q, list(campos.values()) + [rid])
            c.commit()
            return cur.rowcount

    def del_cliente(self, rid):
        with self.connect() as c:
            cur = c.cursor()
            cur.execute("DELETE FROM cliente WHERE id = ?", (rid,))
            c.commit()
            return cur.rowcount

    def clientes_conteo(self):
        with self.connect() as c:
            return c.execute("SELECT COUNT(*) FROM cliente").fetchone()[0]

    def distinct(self, tabla, columna):
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(
                "SELECT DISTINCT %s FROM %s WHERE %s IS NOT NULL AND TRIM(%s) != '' "
                "ORDER BY %s" % (columna, tabla, columna, columna, columna))
            return [r[0] for r in cur.fetchall()]

    def capacidades(self):
        """Capacidades normalizadas (unifica '8GB' y '8 GB')."""
        vals = self.distinct("soluciones", "capacidad")
        out = {}
        for v in vals:
            txt = str(v).replace(" ", "").upper()
            clave = txt.replace("GB", " GB").replace("MB", " MB").replace("TB", " TB")
            clave = clave.replace("  ", " ")
            out[clave] = out.get(clave, 0) + 1
        return sorted(out, key=lambda s: clave_capacidad(s))

    def search(self, marca="", controlador="", capacidad="", herramienta="",
               estado="", texto="", limite=500, controller_number="",
               flash_id_code=""):
        q = "SELECT * FROM soluciones WHERE 1=1"
        p = []
        if marca:
            q += " AND marca = ?"; p.append(marca)
        if controlador:
            q += " AND controlador = ?"; p.append(controlador)
        if capacidad:
            q += " AND REPLACE(UPPER(capacidad), ' ', '') = ?"
            p.append(capacidad.replace(" ", ""))
        if herramienta:
            q += " AND herramienta LIKE ?"; p.append("%" + herramienta + "%")
        if controller_number:
            q += (" AND REPLACE(UPPER(controller_number), ' ', '') LIKE ?")
            p.append("%" + controller_number.replace(" ", "").upper() + "%")
        if flash_id_code:
            q += (" AND REPLACE(UPPER(flash_id_code), ' ', '') LIKE ?")
            p.append("%" + flash_id_code.replace(" ", "").upper() + "%")
        if estado:
            q += " AND estado = ?"; p.append(estado)
        if texto:
            q += (" AND (controller_number LIKE ? OR flash_id_code LIKE ?"
                  " OR flash_ide_name LIKE ? OR marca LIKE ? OR herramienta LIKE ?"
                  " OR observaciones LIKE ? OR controlador LIKE ?)")
            like = "%" + texto + "%"
            p.extend([like] * 7)
        q += " ORDER BY id DESC"
        if limite:
            q += " LIMIT ?"; p.append(limite)
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(q, p)
            return [dict(r) for r in cur.fetchall()]

    def stats(self):
        with self.connect() as c:
            cur = c.cursor()
            total = cur.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0]
            rep = cur.execute(
                "SELECT COUNT(*) FROM soluciones WHERE estado='Reparado'").fetchone()[0]
            norep = cur.execute(
                "SELECT COUNT(*) FROM soluciones WHERE estado='No reparado'").fetchone()[0]
            proc = cur.execute(
                "SELECT COUNT(*) FROM soluciones WHERE estado='En proceso'").fetchone()[0]
            marcas = cur.execute("SELECT COUNT(*) FROM marcas").fetchone()[0]
            herr = cur.execute("SELECT COUNT(*) FROM herramientas").fetchone()[0]
            ctrl = cur.execute(
                "SELECT COUNT(DISTINCT controlador) FROM soluciones").fetchone()[0]
        return dict(total=total, reparado=rep, no_reparado=norep, en_proceso=proc,
                    marcas=marcas, herramientas=herr, controladores=ctrl)

    def familias_conteo(self):
        with self.connect() as c:
            cur = c.cursor()
            cur.execute("SELECT controlador, COUNT(*) n FROM soluciones "
                        "GROUP BY controlador ORDER BY n DESC")
            return [(r[0], r[1]) for r in cur.fetchall()]

    def list_marcas(self):
        with self.connect() as c:
            cur = c.cursor()
            cur.execute("SELECT nombre, pais_origen, sitio_web, confiabilidad "
                        "FROM marcas ORDER BY nombre")
            return [dict(r) for r in cur.fetchall()]

    def list_herramientas(self):
        with self.connect() as c:
            cur = c.cursor()
            cur.execute("SELECT id, nombre, version, descripcion, "
                        "sistema_operativo, categoria, url "
                        "FROM herramientas ORDER BY nombre")
            return [dict(r) for r in cur.fetchall()]

    # ---------------- CRUD de herramientas

    def add_herramienta(self, data):
        """Alta de una herramienta USB/MicroSD. Devuelve el id."""
        nombre = (data.get("nombre") or "").strip()
        if not nombre:
            raise ValueError("El nombre de la herramienta no puede quedar vacio.")
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(
                """INSERT INTO herramientas
                   (nombre, version, descripcion, sistema_operativo,
                    categoria, url)
                   VALUES (?,?,?,?,?,?)""",
                (nombre, (data.get("version") or "").strip(),
                 (data.get("descripcion") or "").strip(),
                 (data.get("sistema_operativo") or "").strip(),
                 (data.get("categoria") or "").strip(),
                 (data.get("url") or "").strip()))
            c.commit()
            return cur.lastrowid

    def upd_herramienta(self, rid, data):
        """Cambia los campos indicados de una herramienta existente."""
        campos = ("nombre", "version", "descripcion", "sistema_operativo",
                  "categoria", "url")
        cambios = {}
        for k in campos:
            if k in data:
                if k == "nombre" and not (data.get(k) or "").strip():
                    raise ValueError("El nombre de la herramienta no puede "
                                     "quedar vacio.")
                cambios[k] = (data.get(k) or "").strip()
        if not cambios:
            return 0
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(
                "UPDATE herramientas SET %s WHERE id=?"
                % ", ".join("%s=?" % k for k in cambios),
                list(cambios.values()) + [rid])
            c.commit()
            return cur.rowcount

    def del_herramienta(self, rid):
        with self.connect() as c:
            cur = c.cursor()
            cur.execute("DELETE FROM herramientas WHERE id=?", (rid,))
            c.commit()
            return cur.rowcount

    def herramientas_usadas_sin_catalogo(self):
        """Herramientas usadas en los casos (soluciones.herramienta) que no
        estan en el catalogo (herramientas). Devuelve [{nombre, usos}]."""
        with self.connect() as c:
            cur = c.cursor()
            cur.execute("SELECT nombre FROM herramientas")
            vistos = {(r[0] or "").strip().lower()
                      for r in cur.fetchall() if (r[0] or "").strip()}
            cur.execute(
                "SELECT TRIM(herramienta) AS nombre, COUNT(*) AS usos "
                "FROM soluciones "
                "WHERE herramienta IS NOT NULL AND TRIM(herramienta) <> '' "
                "GROUP BY LOWER(TRIM(herramienta)) "
                "ORDER BY usos DESC, nombre COLLATE NOCASE")
            faltan = []
            for nombre, usos in cur.fetchall():
                nombre = (nombre or "").strip()
                clave = nombre.lower()
                if not clave or clave in vistos:
                    continue
                vistos.add(clave)
                faltan.append({"nombre": nombre, "usos": int(usos or 0)})
            return faltan

    def agregar_herramientas(self, nombres):
        """Da de alta en el catalogo una lista de nombres (sin duplicados)."""
        with self.connect() as c:
            cur = c.cursor()
            cur.execute("SELECT nombre FROM herramientas")
            existentes = {(r[0] or "").strip().lower()
                          for r in cur.fetchall() if (r[0] or "").strip()}
            agregadas = []
            for nombre in nombres:
                nombre = (nombre or "").strip()
                clave = nombre.lower()
                if not clave or clave in existentes:
                    continue
                existentes.add(clave)
                cur.execute(
                    """INSERT INTO herramientas
                       (nombre, version, descripcion, sistema_operativo,
                        categoria, url)
                       VALUES (?,?,?,?,?,?)""",
                    (nombre, "", "", "Windows",
                     categoria_por_nombre(nombre) or "Otro", ""))
                agregadas.append(nombre)
            c.commit()
            return agregadas

    def add_solucion(self, data):
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(
                """INSERT INTO soluciones
                   (marca, capacidad, controlador, controller_number, flash_id_code,
                    flash_ide_name, herramienta, estado, observaciones, vid, pid)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (data["marca"], data.get("capacidad", ""), data["controlador"],
                 data.get("controller_number", ""), data.get("flash_id_code", ""),
                 data.get("flash_ide_name", ""), data["herramienta"],
                 data.get("estado", "En proceso"), data.get("observaciones", ""),
                 data.get("vid", ""), data.get("pid", "")),
            )
            c.commit()
            return cur.lastrowid

    # ---------------- edicion, import y estadisticas (bloques 1-5)

    def actualizar_solucion(self, rid, campos):
        """Actualiza campos de una solucion. Devuelve el numero de filas."""
        permitidos = ("marca", "capacidad", "controlador", "controller_number",
                      "flash_id_code", "flash_ide_name", "herramienta",
                      "fecha_agregado", "observaciones", "estado", "vid", "pid")
        cols = [c for c in campos if c in permitidos]
        if not cols:
            raise ValueError("Ningun campo valido que actualizar.")
        q = "UPDATE soluciones SET " + ", ".join("%s = ?" % c for c in cols)
        q += " WHERE id = ?"
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(q, [campos[k] for k in cols] + [rid])
            c.commit()
            return cur.rowcount

    def existe_solucion(self, fila):
        """True si ya hay un caso identico (Flash ID + herramienta + fecha)."""
        return self.clave_duplicado(fila) in self._claves()

    @staticmethod
    def clave_duplicado(fila):
        return ((fila.get("flash_id_code") or "").replace(" ", "").upper(),
                (fila.get("herramienta") or "").strip().lower(),
                (fila.get("fecha_agregado") or "").strip())

    def _claves(self):
        with self.connect() as c:
            cur = c.cursor()
            cur.execute("SELECT flash_id_code, herramienta, fecha_agregado "
                        "FROM soluciones")
            return {self.clave_duplicado(dict(r)) for r in cur.fetchall()}

    def importar_soluciones(self, registros, omitir_duplicados=True,
                            registrar_auxiliares=True):
        """Inserta registros de un TXT en una sola transaccion.

        Devuelve un dict con importados, saltados, errores (lista de textos)
        y si la transaccion llego a confirmarse.
        """
        res = dict(importados=0, saltados=0, errores=[], confirmado=False)
        claves = self._claves() if omitir_duplicados else None
        try:
            with self.connect() as c:
                cur = c.cursor()
                for n, fila in enumerate(registros, 1):
                    clave = self.clave_duplicado(fila)
                    if claves is not None and clave in claves:
                        res["saltados"] += 1
                        continue
                    try:
                        cur.execute(
                            """INSERT INTO soluciones
                               (marca, capacidad, controlador, controller_number,
                                flash_id_code, flash_ide_name, herramienta,
                                fecha_agregado, observaciones, estado, vid, pid)
                               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (fila.get("marca"), fila.get("capacidad", ""),
                             fila.get("controlador"),
                             fila.get("controller_number", ""),
                             fila.get("flash_id_code", ""),
                             fila.get("flash_ide_name", ""),
                             fila.get("herramienta"),
                             fila.get("fecha_agregado", ""),
                             fila.get("observaciones", ""),
                             fila.get("estado", "En proceso"),
                             fila.get("vid", ""), fila.get("pid", "")))
                    except sqlite3.Error as exc:
                        c.rollback()
                        res["errores"].append(
                            "Registro %d: %s" % (n, exc))
                        return res
                    res["importados"] += 1
                    if claves is not None:
                        claves.add(clave)
                    if registrar_auxiliares:
                        if fila.get("marca"):
                            cur.execute(
                                "INSERT OR IGNORE INTO marcas (nombre) VALUES (?)",
                                (fila["marca"],))
                        if fila.get("herramienta"):
                            cur.execute(
                                "INSERT OR IGNORE INTO herramientas (nombre) "
                                "VALUES (?)", (fila["herramienta"],))
                c.commit()
                res["confirmado"] = True
        except sqlite3.Error as exc:
            res["errores"].append(str(exc))
        return res

    def buscar_flash_id(self, prefijo, limite=500):
        """Casos cuyo Flash ID empieza por el prefijo indicado (sin espacios)."""
        p = (prefijo or "").replace(" ", "").upper()
        if not p:
            return []
        q = ("SELECT * FROM soluciones "
             "WHERE REPLACE(UPPER(flash_id_code), ' ', '') LIKE ? "
             "ORDER BY id DESC")
        args = [p + "%"]
        if limite:
            q += " LIMIT ?"; args.append(limite)
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(q, args)
            return [dict(r) for r in cur.fetchall()]

    def por_herramienta(self):
        """(herramienta, total, reparados, efectividad 0-100)."""
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(
                "SELECT herramienta, COUNT(*) n, "
                "SUM(CASE WHEN estado='Reparado' THEN 1 ELSE 0 END) ok "
                "FROM soluciones WHERE herramienta IS NOT NULL "
                "AND TRIM(herramienta) != '' "
                "GROUP BY herramienta ORDER BY n DESC")
            out = []
            for r in cur.fetchall():
                n, ok = r[1], r[2] or 0
                out.append((r[0], n, ok, int(round(100.0 * ok / n)) if n else 0))
            return out

    def por_mes(self):
        """(mes 'AAAA-MM', total) para las fechas dd/mm/aaaa validas."""
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(
                "SELECT substr(fecha_agregado,7,4)||'-'||substr(fecha_agregado,4,2) m, "
                "COUNT(*) n FROM soluciones "
                "WHERE length(fecha_agregado) = 10 "
                "AND substr(fecha_agregado,3,1) = '/' "
                "GROUP BY m ORDER BY m")
            return [(r[0], r[1]) for r in cur.fetchall()]

    def por_capacidad(self, limite=10):
        """(capacidad, total) de las mas frecuentes."""
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(
                "SELECT capacidad, COUNT(*) n FROM soluciones "
                "WHERE capacidad IS NOT NULL AND TRIM(capacidad) != '' "
                "GROUP BY capacidad ORDER BY n DESC, capacidad LIMIT ?",
                (limite,))
            return [(r[0], r[1]) for r in cur.fetchall()]

    def por_estado(self):
        """(estado, total, color) de los estados presentes en la BD."""
        with self.connect() as c:
            cur = c.cursor()
            cur.execute("SELECT estado, COUNT(*) n FROM soluciones "
                        "GROUP BY estado ORDER BY n DESC")
            return [(r[0], r[1], ESTADO_STYLE.get(r[0], ("#64748b", "#fff"))[0])
                    for r in cur.fetchall()]

    def filas_ranking_herramientas(self, controlador=""):
        """Filas mínimas para ranking por controlador/herramienta.

        Devuelve dicts con controlador, herramienta, estado.
        Si se indica controlador, filtra por coincidencia normalizada.
        """
        q = ("SELECT controlador, herramienta, estado FROM soluciones "
             "WHERE herramienta IS NOT NULL AND TRIM(herramienta) != '' "
             "AND controlador IS NOT NULL AND TRIM(controlador) != ''")
        args = []
        if (controlador or "").strip():
            q += " AND LOWER(TRIM(controlador)) = LOWER(TRIM(?))"
            args.append(controlador.strip())
        with self.connect() as c:
            cur = c.cursor()
            cur.execute(q, args)
            return [dict(r) for r in cur.fetchall()]


def clave_capacidad(txt):
    digitos = "".join(ch for ch in txt if ch.isdigit())
    try:
        return (int(digitos), txt)
    except ValueError:
        return (0, txt)


# ------------------------------------------------- Import de soluciones TXT

COLUMNAS_TXT = ["marca", "capacidad", "controlador", "controller_number",
                "flash_id_code", "flash_ide_name", "herramienta",
                "fecha_agregado", "observaciones", "estado",
                "vid", "pid"]
OBLIGATORIOS = ("marca", "controlador", "controller_number",
                "flash_id_code", "herramienta")
# Datos elementales del ChipGenius que exige el modo estricto de importacion.
ESTADOS = ("Reparado", "En proceso", "No reparado")

# Nombres alternativos que se aceptan en el TXT (cabecera o clave=valor).
# Se normalizan a las columnas reales de la tabla soluciones. Esto permite
# ficheros centrados en la memoria: "Flash ID", "Controlador" o "Tip".
_ALIAS_CAMPO = {
    # --- memoria / Flash ID
    "flash_id": "flash_id_code", "flashid": "flash_id_code",
    "id_flash": "flash_id_code", "flash": "flash_id_code",
    "nand": "flash_id_code", "nand_id": "flash_id_code",
    "id_nand": "flash_id_code", "codigo_flash": "flash_id_code",
    "id_code": "flash_id_code", "flash_code": "flash_id_code",
    # --- identidad USB (VID / PID)
    "vid": "vid", "usb_vid": "vid",
    "pid": "pid", "usb_pid": "pid",
    # --- nombre del chip flash
    "flash_ide": "flash_ide_name", "flash_id_name": "flash_ide_name",
    "nombre_flash": "flash_ide_name", "chip_flash": "flash_ide_name",
    # --- controlador
    "controller": "controlador", "chip": "controlador",
    "controlador_chip": "controlador", "familia": "controlador",
    "controller_vendor": "controlador",
    "controller_number": "controller_number",
    "controller_part_number": "controller_number",
    "controller_partnumber": "controller_number",
    "part_number": "controller_number", "partnumber": "controller_number",
    "num_controlador": "controller_number",
    "numero_controlador": "controller_number",
    "numero_de_controlador": "controller_number",
    "modelo": "controller_number", "model": "controller_number",
    # --- tip / observaciones
    "tip": "observaciones", "tips": "observaciones",
    "consejo": "observaciones", "consejos": "observaciones",
    "recomendacion": "observaciones", "recomendaciones": "observaciones",
    "nota": "observaciones", "notas": "observaciones",
    "observacion": "observaciones", "comentario": "observaciones",
    "solucion": "observaciones",
    # --- resto
    "marca_comercial": "marca", "brand": "marca",
    "manufacturer": "marca", "fabricante": "marca",
    "cap": "capacidad", "tamanio": "capacidad", "tamano": "capacidad",
    "herr": "herramienta", "herramientas": "herramienta",
    "tool": "herramienta", "mptool": "herramienta",
    "fecha": "fecha_agregado", "fecha_alta": "fecha_agregado",
    "fecha_registro": "fecha_agregado", "date": "fecha_agregado",
    "situacion": "estado", "status": "estado",
}

_ALIAS_ESTADO = {
    "reparada": "Reparado", "ok": "Reparado", "resuelto": "Reparado",
    "arreglado": "Reparado", "success": "Reparado",
    "no reparada": "No reparado", "fallido": "No reparado", "fallida": "No reparado",
    "en curso": "En proceso", "pendiente": "En proceso", "proceso": "En proceso",
}


def normaliza_estado(txt):
    """Devuelve un estado canónico o None si no es reconocido."""
    t = " ".join((txt or "").strip().lower().replace("_", " ").replace("-", " ").split())
    for e in ESTADOS:
        if t == e.lower():
            return e
    return _ALIAS_ESTADO.get(t)


def _par_linea(linea):
    """('clave_normalizada', valor) o (None, None).

    Se parte por el primer separador ('=' o ':') que aparezca en la
    linea, para no romper valores que contengan el otro (p. ej.
    'Flash ID code: 45DE... -> Total Capacity = 8GB').
    """
    i_ig = linea.find("=")
    i_dp = linea.find(":")
    if i_ig < 0 and i_dp < 0:
        return None, None
    if i_ig >= 0 and (i_dp < 0 or i_ig < i_dp):
        k, v = linea.split("=", 1)
    else:
        k, v = linea.split(":", 1)
    return _clave_norm(k), v.strip()


def _clave_norm(txt):
    k = (txt or "").strip().lower().replace(" ", "_").replace("-", "_")
    while "__" in k:
        k = k.replace("__", "_")
    return _ALIAS_CAMPO.get(k, k)


def _leer_texto(ruta):
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            with open(ruta, "r", encoding=enc) as fh:
                return fh.read()
        except UnicodeDecodeError:
            continue
    raise OSError("No se pudo leer el fichero: %s" % ruta)


def _es_comentario(linea):
    s = linea.strip()
    return (not s) or s.startswith(("#", "//"))


# Claves tipicas de un pegado ChipGenius (no son columnas de bloques).
_FIRMA_CHIPGENIUS = ("usb_device_id", "device_vendor", "device_name",
                     "device_revision", "device_type", "description",
                     "controller_vendor", "controller_part_number",
                     "product_model", "product_revision", "protocal_version",
                     "current_speed", "max_current")


def _firma(linea):
    """Clave sin alias de una linea 'clave: valor' (para detectar ChipGenius)."""
    s = (linea or "").strip()
    for sep in (":", "="):
        if sep in s:
            k = s.split(sep, 1)[0].strip().lower()
            k = k.replace(" ", "_").replace("-", "_")
            while "__" in k:
                k = k.replace("__", "_")
            return k
    return ""


def extraer_vid_pid(texto):
    """Extrae VID y PID de una linea ChipGenius.

    Acepta:
      'USB Device ID: VID = 058F PID = 1234'
      'VID_0951&PID_1666'
      '0951:1666'
    Devuelve (vid, pid) en hex mayusculas de 4 digitos o ('', '') si no hay.
    """
    s = (texto or "").strip().upper()
    vid = ""
    pid = ""
    m = re.search(r"\bVID[_\s=]*([0-9A-F]{4})\b", s)
    if m:
        vid = m.group(1)
    m = re.search(r"\bPID[_\s=]*([0-9A-F]{4})\b", s)
    if m:
        pid = m.group(1)
    if not vid and not pid:
        m = re.search(r"\b([0-9A-F]{4}):([0-9A-F]{4})\b", s)
        if m:
            vid, pid = m.group(1), m.group(2)
    return vid, pid


def partir_flash_id(texto):
    """Separa el Flash ID del nombre del NAND y la capacidad declarada.

    '45DE98927257 - SanDisk SDTNRCAMA-008G -> Total Capacity = 8GB'
      -> ('45DE98927257', 'SanDisk SDTNRCAMA-008G', '8GB')
    '45DE9493 7657'
      -> ('45DE9493 7657', '', '')
    Nunca inventa: si no hay guion ni flecha, devuelve el texto limpio.
    """
    s = (texto or "").strip()
    if not s:
        return "", "", ""
    nombre = ""
    capacidad = ""
    if "->" in s:
        s, despues = s.split("->", 1)
        capacidad = despues.strip()
        m = re.search(r"(\d+\s*(?:GB|MB|TB))", despues, re.IGNORECASE)
        if m:
            capacidad = m.group(1).upper()
    if "-" in s:
        codigo, despues2 = s.split("-", 1)
        codigo = codigo.strip()
        nombre = despues2.strip()
    else:
        codigo = s
    return codigo, nombre, capacidad


def _leer_chipgenius(lineas, estricto=True):
    """Lee un pegado ChipGenius (con o sin relato inicial).

    Cada informe empieza en una linea 'Description:'; las lineas en
    blanco no separan registros; las lineas sin separador se acumulan
    en observaciones (relato de la solucion); las claves desconocidas
    se ignoran.
    """
    registros, errores = [], []
    fila, linea_ini, obs = {}, 0, []

    def cerrar(nfin):
        if not fila and not obs:
            return
        f = dict(fila)
        if obs:
            extra = "\n".join(obs).strip()
            if f.get("observaciones"):
                f["observaciones"] = (f["observaciones"] + "\n" + extra).strip()
            else:
                f["observaciones"] = extra
        reg, err = _validar(f, estricto)
        if err:
            errores.append((linea_ini or nfin, err))
        else:
            registros.append(reg)

    for i, linea in enumerate(lineas, 1):
        if _es_comentario(linea):
            continue
        s = linea.strip()
        if s.lower().startswith("description:") and fila:
            cerrar(i)
            fila, linea_ini, obs = {}, 0, []
            continue
        k, v = _par_linea(s)
        if k is None:
            obs.append(s)
            if linea_ini == 0:
                linea_ini = i
            continue
        # usb_device_id trae VID y PID juntos: se extraen aparte
        if k == "usb_device_id":
            vid, pid = extraer_vid_pid(v)
            if vid:
                fila["vid"] = vid
            if pid:
                fila["pid"] = pid
            continue
        if k in COLUMNAS_TXT:
            if not fila:
                linea_ini = i
            if k == "flash_id_code":
                codigo, nombre, capacidad = partir_flash_id(v)
                fila["flash_id_code"] = codigo
                if nombre and not fila.get("flash_ide_name"):
                    fila["flash_ide_name"] = nombre
                if capacidad:
                    fila.setdefault("capacidad", capacidad)
            else:
                fila[k] = v
        # claves desconocidas (Description, Device Type, ...) se ignoran
    cerrar(len(lineas) + 1)
    return registros, errores


def _detectar_formato(lineas, utiles):
    """('cabecera', delim) | ('chipgenius', None) | ('bloques', None) | (None, None)."""
    linea = lineas[utiles[0]].strip()
    for delim in ("\t", ";", ",", "|"):
        partes = [_clave_norm(p) for p in linea.split(delim)]
        if len(partes) >= 4 and sum(p in COLUMNAS_TXT for p in partes) >= 3:
            return "cabecera", delim
    # pegado ChipGenius: se busca la firma en las primeras lineas porque
    # el relato inicial ("Solucionado...") no es clave = valor
    firmas = sum(1 for i in utiles[:20]
                 if _firma(lineas[i]) in _FIRMA_CHIPGENIUS)
    if firmas >= 2:
        return "chipgenius", None
    # bloques: primera linea util con clave = valor (se tolera relato previo)
    for i in utiles[:10]:
        k, _ = _par_linea(lineas[i].strip())
        if k in COLUMNAS_TXT:
            return "bloques", None
    return None, None


def _validar(fila, estricto=True):
    """Normaliza y valida un registro. Devuelve (registro, None) o (None, error).

    En modo estricto (por defecto) se exigen los datos elementales del
    ChipGenius: marca, controlador, controller part-number, flash id code
    y herramienta. En modo relajado basta con identificar la memoria
    (controlador o Flash ID). En ambos modos el estado vacio pasa a
    "En proceso" y la fecha vacia a hoy, de modo que tambien se admiten
    ficheros que solo traen Flash ID, Controlador y Tip.
    """
    limpio = {k: (fila.get(k) or "").strip() for k in COLUMNAS_TXT}
    if estricto:
        faltan = [c for c in OBLIGATORIOS if not limpio.get(c)]
        if faltan:
            return None, ("faltan datos elementales: %s (se necesita: marca, "
                          "controlador, controller part-number, flash id code, "
                          "herramienta)" % ", ".join(faltan))
    elif not (limpio.get("controlador") or limpio.get("flash_id_code")):
        return None, ("faltan campos obligatorios: controlador o flash_id_code "
                      "(al menos uno de los dos)")
    if limpio["estado"]:
        est = normaliza_estado(limpio["estado"])
        if est is None:
            return None, ("estado no valido '%s' (use: %s)"
                          % (limpio["estado"], ", ".join(ESTADOS)))
        limpio["estado"] = est
    else:
        limpio["estado"] = "En proceso"
    if not limpio["fecha_agregado"]:
        limpio["fecha_agregado"] = time.strftime("%d/%m/%Y")
    return limpio, None


def _leer_cabecera(lineas, idx_cab, delim, estricto=True):
    cab = [_clave_norm(p) for p in lineas[idx_cab].split(delim)]
    registros, errores = [], []
    for i in range(idx_cab + 1, len(lineas)):
        linea = lineas[i]
        if _es_comentario(linea):
            continue
        partes = [p.strip() for p in linea.split(delim)]
        fila = {}
        for k, v in zip(cab, partes):
            if k in COLUMNAS_TXT:
                fila[k] = v
        reg, err = _validar(fila, estricto)
        if err:
            errores.append((i + 1, err))
        else:
            registros.append(reg)
    return registros, errores


def _leer_bloques(lineas, estricto=True):
    registros, errores = [], []
    fila, linea_ini = {}, 0

    def cerrar(nfin):
        if not fila:
            return
        reg, err = _validar(dict(fila), estricto)
        if err:
            errores.append((linea_ini, err))
        else:
            registros.append(reg)

    for i, linea in enumerate(lineas, 1):
        if _es_comentario(linea):
            if fila:
                cerrar(i)
                fila = {}
                linea_ini = 0
            continue
        s = linea.strip()
        k, v = _par_linea(s)
        if k is None:
            errores.append((i, "linea sin 'clave = valor': %s" % s[:70]))
            continue
        if k in COLUMNAS_TXT:
            if not fila:
                linea_ini = i
            fila[k] = v
        else:
            errores.append((i, "campo desconocido '%s'" % k))
    if fila:
        cerrar(len(lineas) + 1)
    return registros, errores


def leer_soluciones_txt(ruta, estricto=True):
    """Lee un TXT de soluciones.

    Devuelve (registros, errores, formato) donde registros es una lista de
    dicts, errores una lista de tuplas (linea, motivo) y formato es
    'cabecera' (un registro por linea, separado por TAB, ';' ',' o '|'),
    'bloques' (bloques de 'clave = valor' separados por lineas en blanco),
    'chipgenius' (pegado ChipGenius, con o sin relato inicial)
    o None si no se reconoce el formato. En modo estricto (por defecto)
    cada registro debe traer los 5 datos elementales; en modo relajado
    basta con el controlador o el Flash ID.
    """
    texto = _leer_texto(ruta)
    lineas = texto.splitlines()
    utiles = [i for i, s in enumerate(lineas) if not _es_comentario(s)]
    if not utiles:
        return [], [(1, "el fichero esta vacio")], None
    formato, delim = _detectar_formato(lineas, utiles)
    if formato is None:
        return [], [(utiles[0] + 1,
                     "no se reconoce el formato: use una cabecera "
                     "'marca;capacidad;controlador;...', bloques "
                     "'clave = valor' o un pegado ChipGenius")], None
    if formato == "cabecera":
        registros, errores = _leer_cabecera(lineas, utiles[0], delim, estricto)
    elif formato == "chipgenius":
        registros, errores = _leer_chipgenius(lineas, estricto)
    else:
        registros, errores = _leer_bloques(lineas, estricto)
    return registros, errores, formato


def resumen_import(registros, errores, formato, estricto=True):
    """Texto de resumen para el diálogo de importación."""
    nombre = ("cabecera con separador" if formato == "cabecera"
              else "pegado ChipGenius" if formato == "chipgenius"
              else "bloques 'clave = valor'" if formato == "bloques"
              else "no reconocido")
    partes = ["Formato detectado: %s" % nombre,
              "Modo: %s" % ("estricto (5 datos elementales: marca, "
                             "controlador, controller part-number, "
                             "flash id code, herramienta)" if estricto else
                            "relajado (basta controlador o Flash ID)"),
              "%d registro(s) válidos" % len(registros),
              "%d línea(s) con error" % len(errores)]
    if errores:
        for linea, mot in errores[:6]:
            partes.append("  línea %d: %s" % (linea, mot))
        if len(errores) > 6:
            partes.append("  ... y %d más" % (len(errores) - 6))
    return "\n".join(partes)


def modo_import_estricto():
    """True si la importacion debe exigir los 5 datos elementales.

    Por defecto (si nunca se eligio) es estricto; la eleccion se guarda
    en la carpeta de datos de la aplicacion.
    """
    try:
        with open(os.path.join(_dir_datos(), "import_estricto.dat"),
                  "r", encoding="utf-8") as fh:
            return fh.read().strip() != "0"
    except OSError:
        return True


def guardar_modo_import(estricto):
    """Guarda la eleccion de modo de importacion. Devuelve True si pudo."""
    try:
        os.makedirs(_dir_datos(), exist_ok=True)
        with open(os.path.join(_dir_datos(), "import_estricto.dat"),
                  "w", encoding="utf-8") as fh:
            fh.write("1" if estricto else "0")
        return True
    except OSError:
        return False


# ------------------------------------------------- Casos reales por familia

def stats_familia(db, clave):
    """Estadisticas reales de la BD para una familia de controlador.

    `clave` es la palabra clave de FAMILIAS (p. ej. "phison"); "generico"
    devuelve el total de la base. Devuelve None si no hay base.
    """
    if db is None or not clave:
        return None
    try:
        with db.connect() as c:
            expr = ("LOWER(COALESCE(controlador,'') || ' ' || "
                    "COALESCE(controller_number,''))")
            if clave == "generico":
                filas = c.execute("SELECT herramienta, estado FROM soluciones"
                                  ).fetchall()
            else:
                filas = c.execute(
                    "SELECT herramienta, estado FROM soluciones WHERE " + expr +
                    " LIKE ?", ("%" + clave + "%",)).fetchall()
    except Exception:
        return None
    total = len(filas)
    if not total:
        return dict(casos=0, reparados=0, no_reparados=0, en_proceso=0,
                    efectividad=0, herramientas=[], mejor=None)
    por_estado = {"Reparado": 0, "No reparado": 0, "En proceso": 0}
    herramientas = {}
    for fila in filas:
        estado = normaliza_estado(fila[1]) or "En proceso"
        if estado not in por_estado:
            estado = "En proceso"
        por_estado[estado] += 1
        nombre = (fila[0] or "").strip() or "(sin herramienta)"
        datos = herramientas.setdefault(nombre, [0, 0])
        datos[0] += 1
        if estado == "Reparado":
            datos[1] += 1
    lista = []
    for nombre, (n, ok) in herramientas.items():
        pct = int(round(100.0 * ok / n)) if n else 0
        lista.append((nombre, n, ok, pct))
    lista.sort(key=lambda x: (-x[1], -x[3], x[0]))
    mejor = None
    con_datos = [x for x in lista if x[1] >= 2]
    if con_datos:
        mejor = max(con_datos, key=lambda x: (x[3], x[1]))
    reparados = por_estado["Reparado"]
    return dict(casos=total,
                reparados=reparados,
                no_reparados=por_estado["No reparado"],
                en_proceso=por_estado["En proceso"],
                efectividad=int(round(100.0 * reparados / total)),
                herramientas=lista[:5],
                mejor=mejor)


def bloque_stats(stats, e):
    """Texto corto «Segun tus casos» (ya escapado) para una familia."""
    if not stats or not stats.get("casos"):
        return ""
    partes = ["<b>%d casos</b> · %d reparados · %d no · %d en proceso"
              " (%d%% de efectividad)"
              % (stats["casos"], stats["reparados"], stats["no_reparados"],
                 stats["en_proceso"], stats["efectividad"])]
    if stats.get("mejor"):
        nombre, n, ok, pct = stats["mejor"]
        partes.append("Mejor en tus casos: <b>%s</b> (%d de %d = %d%%)"
                      % (e(nombre), ok, n, pct))
    if stats["casos"] and not stats["reparados"]:
        partes.append("&#9888;&#65039; En tus casos <b>no se reparó ninguno</b>")
    elif stats.get("no_reparados") and not stats.get("en_proceso"):
        if stats["reparados"] and stats["no_reparados"] >= stats["reparados"]:
            partes.append("Casos <b>fallidos</b> superan a los reparados: "
                          "cambia de herramienta")
    return "<br/>".join(partes)


# ------------------------------------------------- HTML

def doc_html(t, cuerpo):
    return (
        "<html><body style=\"margin:0; padding:0; background:%s; color:%s; "
        "font-family:'Segoe UI',Arial,sans-serif; font-size:13px;\">%s</body></html>"
        % (t["bg"], t["fg"], cuerpo)
    )


def mensaje_html(t, texto):
    """Documento simple para estados sin contenido (sin resultados, etc.)."""
    return doc_html(t, '<div style="padding:24px; color:%s;">%s</div>'
                    % (t["muted"], texto))


# ------------------------------------------------- Ayuda de la aplicacion
# `**texto**` en la fuente = negrita en HTML y texto llano en tkinter.

AYUDA_SECCIONES = (
    ("Que es BDSolutionsUSB", [
        "**BDSolutionsUSB es una base de datos de casos resueltos de memorias USB y microSD.** Sirve para **diagnosticar rapido** una falla comun (proteccion contra escritura, deteccion incorrecta, capacidad falsa o dano logico) y para **llegar a la reparacion con las herramientas de firmware de los controladores**.",
        "Cada caso guarda la **marca**, el **controlador**, el **Flash ID**, la **herramienta que funciono** y el **resultado real**. Al buscar una memoria parecida ves que se hizo antes y con que se resolvio.",
        "**No es un flasheador automatico.** La app identifica, ordena y prepara la herramienta de firmware adecuada (MPTool y utilidades equivalentes); el flasheo lo ejecuta el tecnico de forma manual y controlada.",
        "Tambien aprende de tu trabajo: los casos y resultados que registras alimentan el **ranking de efectividad** y las recomendaciones para el proximo tecnico.",
    ]),
    ("Primeros pasos", [
        "**0. Respalda la base cifrada antes de cambiar nada.** El archivo "
        "**datos.bin** contiene toda la base de datos. Antes de agregar, "
        "editar, importar o borrar, guarda una copia de seguridad de "
        "**datos.bin** (la aplicación también te pedirá confirmación y "
        "creará un respaldo automático .bak antes de cada cambio).",
        "**1. Identifica la memoria.** Conecta el pendrive o la microSD y ejecuta "
        "ChipGenius (o Flash Drive Information Extractor). Copia el **Flash ID** "
        "y el nombre del controlador.",
        "**2. Busca un caso parecido.** En la pestana Soluciones usa el boton "
        "Flash ID o escribe el controlador, la marca o la capacidad en los filtros.",
        "**3. Abre la ficha.** Ahi veras la **herramienta** que funciono, el estado "
        "del caso y los **tips** de la familia de ese controlador.",
        "**4. Aplica los tips.** Son recomendaciones contra la escritura protegida. "
        "Si no reconoces el chip, no flashees: un firmware equivocado deja la "
        "memoria sin arrancar.",
        "**5. Registra al cliente** en la pestana Clientes (nombre y apellidos, "
        "carnet, marca de la memoria y celular) y enlaza el caso atendido.",
        "**6. Exporta** el resultado en CSV, XLS o Informe PDF (funciones que "
        "necesitan licencia).",
    ]),
    ("Las seis pestanas", [
        "**Soluciones** - los casos de la base de datos, con filtros, orden, "
        "ficha detallada y busqueda por Flash ID.",
        "**Clientes** - alta, edicion y borrado de clientes; la marca de la "
        "memoria se toma de las marcas registradas.",
        "**Marcas** - las marcas comerciales conocidas.",
        "**Herramientas** - MPTools y utilidades USB y microSD, con su version "
        "y la comprobacion contra los sitios oficiales.",
        "**Tips escritura** - la guia completa por familia de controlador.",
        "**Estadisticas** - reparto por estado, efectividad por herramienta, "
        "capacidades y controladores.",
    ]),
    ("Formato del fichero TXT que se importa", [
        "Hay tres formatos: **bloques** (lineas de **clave = valor** separadas por "
        "una linea en blanco), **cabecera** (primera linea con los nombres de los "
        "campos; separador punto y coma, coma o tabulador) y **pegado ChipGenius** "
        "(el informe tal como lo copia el programa, con o sin relato inicial).",
        "En modo **estricto** (el que viene activado) cada registro debe traer los "
        "5 datos elementales: **marca**, **controlador**, **controller part-number**, "
        "**flash id code** y **herramienta**. En modo **relajado** basta con el "
        "**controlador** o el **flash id code**. El interruptor esta en la ventana "
        "de importacion y la app recuerda tu eleccion.",
        "Del pegado ChipGenius se aprovecha todo: **Manufacturer** como marca, "
        "**Controller Vendor** como controlador, **Controller Part-Number** como "
        "part-number, **Flash ID code** como flash, y el relato inicial y las notas "
        "sueltas se guardan en observaciones. Ejemplo minimo que pasa en estricto: "
        "las lineas del informe mas una linea **herramienta = ALCOR MP v17.07.17.00**.",
        "Claves admitidas: marca, capacidad, controlador, controller_number, "
        "flash_id_code, flash_ide_name, herramienta, estado, fecha y "
        "observaciones (tambien como **tip**, **consejo** o **nota**).",
        "Si el campo **estado** viene vacio se pone En proceso; si trae un valor "
        "no reconocido, la fila se rechaza con el aviso correspondiente.",
        "La previsualizacion muestra la columna **Relacionado** con los casos que "
        "ya existen para ese Flash ID o controlador, y el tip de su familia.",
    ]),
    ("Atajos de teclado", [
        "**Ctrl+F**  buscar en la tabla   |   **Ctrl+N**  agregar una solucion   "
        "|   **Ctrl+E**  exportar",
        "**F5**  cambiar de tema (claro / oscuro)   |   **F1**  esta ayuda   |   "
        "**Esc**  cerrar un dialogo",
    ]),
    ("Clientes y licencia", [
        "La app es **gratuita** para consultar, buscar y agregar casos y clientes.",
        "Para **importar TXT** y para exportar en **CSV**, **XLS**, **Informe PDF** "
        "y **copia completa de la base de datos** hace falta una licencia con "
        "caducidad (30, 90 o 365 dias) ligada a un solo PC.",
        "Al activarla se guarda en la carpeta de datos del usuario y el candado de "
        "la barra de estado pasa de cerrado a abierto.",
        "Para comprar, copia la **huella de tu equipo** desde el dialogo de "
        "Licencia y enviala junto con tu nombre y carnet.",
        "Las funciones con licencia son: importar TXT, exportar CSV, XLS, "
        "Informe PDF, copia de la base de datos y el **asistente con "
        "inteligencia artificial**.",
    ]),
    ("El asistente con inteligencia artificial", [
        "En la pestana **Asistente IA** tienes un **chat con un modelo de IA** "
        "(por defecto **Gemini de Google**) que responde en español sobre "
        "memorias **USB, microSD, SSD, SSD M.2 y HDD**: controladores, "
        "herramientas, tips de escritura protegida y casos parecidos.",
        "**Se activa una vez pagada la licencia** (funcion «Asistente con "
        "inteligencia artificial»); sin licencia el boton Enviar abre el "
        "dialogo de compra.",
        "**Tu clave de IA es tuya (BYOK):** la escribes tu en **Configurar** "
        "y se guarda solo en este equipo, en la carpeta de datos del usuario; "
        "no viaja con la aplicacion ni con el ejecutable.",
        "Se pueden cambiar el **proveedor** (**Gemini**, **LM Studio**, "
        "**OpenAI**, **OpenRouter**, **DeepSeek**, **Groq** o una **URL "
        "personalizada** compatible) y el **modelo**; al escribir tu clave, "
        "el dialogo **busca solo los modelos** de ese proveedor, y el boton "
        "**Buscar modelos** los vuelve a pedir si hace falta.",
        "Las direcciones de OpenRouter, DeepSeek y Groq son las oficiales, "
        "pero no se pudieron comprobar sin internet: si alguna deja de "
        "responder, usa el proveedor **Personalizado (URL propia)** con la "
        "direccion que te de tu proveedor.",
        "**Modelos en este equipo con LM Studio:** si prefieres no depender de "
        "internet, instala LM Studio en tu PC, descarga un modelo y pulsa "
        "**Start Server**. Luego elige el proveedor **LM Studio** en "
        "Configurar, pulsa **Buscar modelos**, elige el que descargaste y "
        "guarda: **no te pide clave** porque el modelo corre en tu propio "
        "equipo. Recuerda que la velocidad depende de la memoria de tu PC.",
        "Antes de cada pregunta el asistente **lee tu base de datos**: reparto "
        "de casos, efectividad por familia de controlador y las herramientas "
        "del catalogo, para responder con **tus casos reales** y no con "
        "suposiciones.",
        "El boton **Adjuntar caso seleccionado** mete en la pregunta la ficha "
        "del caso que tengas abierto en la pestana Soluciones.",
        "Si algo falla, el aviso se pinta en el propio chat: sin conexion a "
        "internet, clave no valida, limite de peticiones del proveedor o "
        "modelo inexistente.",
        "El asistente **no sustituye a la identificacion del chip**: antes de "
        "flashear identifica siempre el controlador con ChipGenius u otra "
        "herramienta de diagnostico.",
    ]),
)


def _marcado_html(txt):
    """Convierte **texto** en negrita y escapa el resto."""
    salida = []
    for i, parte in enumerate(str(txt).split("**")):
        if not parte:
            continue
        esc = html.escape(parte)
        salida.append("<b>%s</b>" % esc if i % 2 else esc)
    return "".join(salida)


def ayuda_html(t, lic=None):
    """Ayuda completa en HTML para el visor de PyQt5."""
    lic = lic or {}
    bloques = []
    for titulo, lineas in AYUDA_SECCIONES:
        items = "".join(
            '<div style="margin:5px 0 5px 2px;">%s</div>' % _marcado_html(x)
            for x in lineas)
        bloques.append(
            '<div style="margin-top:16px; padding:8px 12px; background:%s;'
            ' border-radius:8px; color:%s; font-size:14px; font-weight:bold;">'
            "%s</div>%s" % (t.get("card", "#f1f5f9"), t.get("fg", "#1b2430"),
                            html.escape(titulo), items))
    if lic:
        bloques.append(
            '<div style="margin-top:16px; padding:8px 12px; background:%s;'
            ' border-left:4px solid %s; border-radius:6px;">'
            '<b>Licencia:</b> %s<br><b>Precio:</b> %s &nbsp;•&nbsp; '
            '<b>Tarjeta:</b> %s &nbsp;•&nbsp; <b>Confirmar al:</b> %s'
            "</div>"
            % (t.get("card", "#f1f5f9"), t.get("accent", "#1f6feb"),
               html.escape(str(lic.get("estado", ""))),
               html.escape(str(lic.get("precio", ""))),
               html.escape(str(lic.get("tarjeta", ""))),
               html.escape(str(lic.get("telefono", "")))))
    return doc_html(t, '<div style="padding:16px 20px;">%s</div>'
                    % "".join(bloques))


def ayuda_texto(lic=None):
    """Misma ayuda en texto llano para tkinter (que no entiende HTML)."""
    lic = lic or {}
    lineas = []
    for titulo, items in AYUDA_SECCIONES:
        lineas.append("")
        lineas.append("=== %s ===" % titulo)
        for it in items:
            lineas.append("  - " + str(it).replace("**", ""))
    if lic:
        lineas.append("")
        lineas.append("=== Licencia ===")
        lineas.append("  " + str(lic.get("estado", "")))
        lineas.append("  Precio: %s | Tarjeta: %s | Confirmar al: %s"
                      % (lic.get("precio", ""), lic.get("tarjeta", ""),
                         lic.get("telefono", "")))
    return "\n".join(lineas) + "\n"


def _dir_datos():
    base = os.environ.get("LOCALAPPDATA") or BASE_DIR
    nueva = os.path.join(base, "BDSolutionsUSB")
    vieja = os.path.join(base, "BDRepairUSB")  # compatibilidad legado
    if os.path.isdir(nueva) or not os.path.isdir(vieja):
        return nueva
    return vieja


def visto(nombre):
    """True si el aviso (p. ej. primeros pasos) ya se mostro alguna vez."""
    try:
        return os.path.exists(os.path.join(_dir_datos(), nombre))
    except (OSError, TypeError):
        return True


def marcar_visto(nombre):
    try:
        os.makedirs(_dir_datos(), exist_ok=True)
        ruta = os.path.join(_dir_datos(), nombre)
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(time.strftime("%d/%m/%Y %H:%M"))
        return True
    except OSError:
        return False


def ficha_html(row, t):
    e = html.escape

    def celda(label, valor, mono=False):
        if valor in (None, "", "-"):
            v = '<span style="color:%s;">&mdash;</span>' % t["muted"]
        else:
            v = e(str(valor))
            if mono:
                v = ('<code style="background:%s; color:%s; padding:1px 6px; '
                     'border-radius:4px;">%s</code>' % (t["card"], t["fg"], v))
        return ('<tr><td style="color:%s; padding:4px 14px 4px 0; vertical-align:top; '
                'white-space:nowrap;">%s</td><td style="padding:4px 0;">%s</td></tr>'
                % (t["muted"], e(label), v))

    nombre, mptool, consejos = familia_de(row)
    estado = row.get("estado") or ""
    bg_estado = ESTADO_STYLE.get(estado, ("#475569", "#ffffff"))[0]

    ficha = "".join([
        celda("Marca comercial", row.get("marca")),
        celda("Capacidad", row.get("capacidad")),
        celda("Controlador", row.get("controlador")),
        celda("Controller N\u00ba", row.get("controller_number"), mono=True),
        celda("Flash ID", row.get("flash_id_code"), mono=True),
        celda("Flash IDE name", row.get("flash_ide_name")),
        celda("Herramienta", row.get("herramienta")),
        celda("Fecha agregada", row.get("fecha_agregado")),
        celda("Observaciones", row.get("observaciones")),
    ])

    bullets = "".join("<li style='margin:3px 0;'>%s</li>" % c for c in consejos)

    es_falsa = "FALSA" in str(row.get("capacidad") or "").upper()
    aviso = ""
    if es_falsa:
        aviso = (
            '<div style="margin:0 0 14px 0; background:%s; border-left:5px solid #dc2626; '
            'border-radius:6px; padding:10px 14px;">'
            '<b>&#9888;&#65039; Capacidad falsificada</b><br/>'
            'La BD marca esta unidad como <b>%s</b>. El pendrive anuncia mas de lo que '
            'realmente tiene el NAND: fija el <b>User Area Size</b> correcto en el MPTool '
            'y formatea a bajo nivel antes de usar la unidad.</div>'
            % (t["tip_bg"], e(str(row.get("capacidad"))))
        )

    cuerpo = (
        '<div style="padding:12px 16px;">'
        '<div style="font-size:17px; font-weight:bold; color:%s;">%s %s</div>'
        '<div style="margin:6px 0 14px 0;">'
        '<span style="background:%s; color:#ffffff; font-weight:bold; '
        'padding:3px 12px; border-radius:10px;">%s</span>'
        '<span style="color:%s; margin-left:10px;">Familia: <b>%s</b></span></div>'
        '%s'
        '<div style="background:%s; border:1px solid %s; border-radius:8px; padding:10px 14px;">'
        '<table cellspacing="0" cellpadding="0" width="100%%">%s</table></div>'
        '<div style="margin-top:14px; background:%s; border-left:5px solid #f59e0b; '
        'border-radius:6px; padding:10px 14px; color:%s;">'
        '<div style="font-weight:bold; margin-bottom:6px;">&#128161; Tip para este caso '
        '&mdash; %s</div>'
        '<div style="color:%s;">Herramienta sugerida por la BD: <b>%s</b></div>'
        '<ul style="margin:8px 0 0 0; padding-left:20px;">%s</ul>'
        '</div>'
        '</div>'
        % (t["head"], e(str(row.get("marca") or "")), e(str(row.get("capacidad") or "")),
           bg_estado, e(estado or "sin estado"), t["muted"], e(nombre),
           aviso,
           t["card"], t["line"], ficha,
           t["tip_bg"], t["tip_fg"],
           e(nombre),
           t["fg"], e(mptool if (row.get("herramienta") or mptool) else ""),
           bullets)
    )
    return doc_html(t, cuerpo)


def tips_html(t, familias_conteo, db=None):
    e = html.escape
    pasos = "".join(
        '<div style="background:%s; border:1px solid %s; border-radius:8px; padding:10px 12px; '
        'margin-bottom:8px;"><div style="font-weight:bold; color:%s;">%d. %s</div>'
        '<div style="color:%s; margin-top:3px;">%s</div></div>'
        % (t["card"], t["line"], t["fg"], i + 1, e(titulo), t["fg"], cuerpo)
        for i, (titulo, cuerpo) in enumerate(GENERAL_WP)
    )

    por_clave = {}
    for ctrl, n in familias_conteo:
        clave = next((f[0] for f in FAMILIAS if f[0] in (ctrl or "").lower()), "generico")
        por_clave.setdefault(clave, [0, []])
        por_clave[clave][0] += n
        por_clave[clave][1].append("%s (%d)" % (ctrl, n))

    filas = []
    for key, nombre, mptool, consejos in FAMILIAS:
        info = por_clave.get(key)
        if not info:
            continue
        lista_ctrl = e(", ".join(sorted(info[1], key=lambda s: -int(s.rsplit("(", 1)[1][:-1]))))
        tips = "".join("<li style='margin:2px 0;'>%s</li>" % c for c in consejos)
        stats = bloque_stats(stats_familia(db, key), e)
        filas.append(
            '<tr><td style="padding:8px 10px; vertical-align:top;">'
            '<b>%s</b><div style="color:%s; font-size:12px;">%s</div></td>'
            '<td style="padding:8px 10px; vertical-align:top;"><code>%s</code></td>'
            '<td style="padding:8px 10px; vertical-align:top;"><ul style="margin:0; '
            'padding-left:18px;">%s</ul></td>'
            '<td style="padding:8px 10px; vertical-align:top; background:%s;'
            ' font-size:12px; color:%s;">%s</td></tr>'
            % (e(nombre), t["muted"], lista_ctrl, e(mptool), tips,
               t["tip_bg"], t["fg"],
               stats or '<span style="color:%s;">Sin casos todavia</span>'
               % t["muted"])
        )
    if por_clave.get("generico"):
        info = por_clave["generico"]
        tips = "".join("<li style='margin:2px 0;'>%s</li>" % c for c in GENERIC[2])
        stats = bloque_stats(stats_familia(db, "generico"), e)
        filas.append(
            '<tr><td style="padding:8px 10px; vertical-align:top;"><b>Sin familia '
            'conocida</b><div style="color:%s; font-size:12px;">%s</div></td>'
            '<td style="padding:8px 10px; vertical-align:top;"><code>%s</code></td>'
            '<td style="padding:8px 10px; vertical-align:top;"><ul style="margin:0; '
            'padding-left:18px;">%s</ul></td>'
            '<td style="padding:8px 10px; vertical-align:top; background:%s;'
            ' font-size:12px; color:%s;">%s</td></tr>'
            % (t["muted"], e(", ".join(info[1])), e(GENERIC[1]), tips,
               t["tip_bg"], t["fg"],
               stats or '<span style="color:%s;">Sin casos todavia</span>'
               % t["muted"])
        )

    cuerpo = (
        '<div style="padding:12px 16px;">'
        '<div style="font-size:19px; font-weight:bold; color:%s;">&#128274; Memoria '
        'protegida contra escritura: como quitar la proteccion</div>'
        '<div style="color:%s; margin:4px 0 14px 0;">Sigue el orden. Los pasos 1-5 son de '
        'Windows y no tocan el firmware; a partir del 6 interviene el MPTool del '
        'controlador.</div>'
        '%s'
        '<div style="font-size:16px; font-weight:bold; color:%s; margin:18px 0 8px 0;">'
        'Herramienta por familia de controlador</div>'
        '<div style="color:%s; margin:0 0 8px 0; font-size:12px;">La ultima columna '
        'muestra <b>lo que dice tu propia base de datos</b>: casos, efectividad y la '
        'herramienta que mas te ha funcionado para esa familia.</div>'
        '<table cellspacing="0" cellpadding="0" width="100%%" '
        'style="border-collapse:collapse; background:%s; border:1px solid %s; '
        'border-radius:8px;">%s</table>'
        '<div style="margin-top:16px; background:%s; border-left:5px solid #dc2626; '
        'border-radius:6px; padding:10px 14px;">'
        '<b>&#9888;&#65039; Antes de flashear</b><br/>'
        'Identifica siempre el NAND con ChipGenius o Flash Drive Information Extractor y '
        'usa el firmware exacto. Grabar un firmware que no corresponde puede dejar la '
        'memoria sin enumerar, sin posibilidad de recuperacion.</div>'
        '</div>'
        % (t["head"], t["muted"], pasos, t["head"], t["muted"], t["card"],
           t["line"], "".join(filas), t["tip_bg"])
    )
    return doc_html(t, cuerpo)


def ficha_plana(row):
    nombre, mptool, consejos = familia_de(row)
    lineas = [
        "Marca comercial : %s %s" % (row.get("marca"), row.get("capacidad") or ""),
        "Controlador      : %s / %s" % (row.get("controlador"), row.get("controller_number")),
        "Flash ID         : %s" % (row.get("flash_id_code") or ""),
        "Flash IDE name   : %s" % (row.get("flash_ide_name") or ""),
        "Herramienta      : %s" % (row.get("herramienta") or mptool),
        "Estado           : %s" % (row.get("estado") or ""),
        "Familia          : %s" % nombre,
    ]
    if row.get("observaciones"):
        lineas.append("Observaciones    : %s" % row["observaciones"])
    if "FALSA" in str(row.get("capacidad") or "").upper():
        lineas.append("AVISO            : capacidad falsificada, fija el User Area Size "
                       "real del NAND en el MPTool")
    lineas.append("")
    lineas.append("Tips: " + nombre)
    lineas.extend("  - " + c.replace("<b>", "").replace("</b>", "") for c in consejos)
    return "\n".join(lineas)


def ficha_adjunta(row):
    """Encabezado con el id del caso + su ficha completa.

    Se usa al adjuntar casos al asistente: el encabezado permite citarlos
    («Caso #123») en la respuesta y separarlos cuando hay varios.
    """
    if not row:
        return ""
    cabecera = "Caso #%s: %s %s / %s" % (
        row.get("id") if row.get("id") is not None else "?",
        (row.get("marca") or "").strip(),
        (row.get("capacidad") or "").strip(),
        (row.get("controller_number") or row.get("controlador") or "").strip())
    return cabecera + "\n" + ficha_plana(row)


def fichas_adjuntas(rows):
    """Texto de varios casos, separados por una linea en blanco.

    `asistente.preparar_contexto` separa los casos por lineas en blanco y
    reconoce el prefijo «Caso #» de cada bloque.
    """
    partes = [ficha_adjunta(r) for r in (rows or []) if r]
    return "\n\n".join(p for p in partes if p)

# ------------------------------------------------- Texto plano (tkinter)

GENERAL_WP_PLAINO = [
    "1. Interruptor fisico: muchos USB y adaptadores SD tienen un switch Lock en el "
    "lateral. Es la causa mas comun y la mas facil de descartar.",
    "2. Otro puerto u otra PC: prueba un puerto trasero sin hub y otra maquina para "
    "descartar directivas de grupo, antivirus o politica de empresa.",
    "3. Atributo de solo lectura (diskpart): list disk -> select disk N -> "
    "attributes disk clear readonly",
    "4. Registro de Windows: HKLM\\SYSTEM\\CurrentControlSet\\Control\\StorageDevicePolicies; "
    "si WriteProtect = 1 ponlo en 0 y reinicia.",
    "5. Chkdsk X: /f (X = letra de la unidad) si el sistema de archivos esta danado.",
    "6. Respaldo antes de flashear: copia todo lo que puedas leer; si el NAND esta "
    "degradado, cualquier escritura puede inutilizar la memoria.",
    "7. MPTool del fabricante: usa su firmware exacto segun el Flash ID. Un firmware "
    "incorrecto deja la memoria sin arrancar (brick).",
    "8. Capacidad falsa (FALSA): hay casos 128 GB (FALSA) y 256 GB (FALSA). En el MPTool "
    "fija el User Area Size real del NAND, si no se monta como solo lectura.",
    "9. Ultimo recurso: formateo de bajo nivel (HDD Low Level Format).",
]


def sin_html(txt):
    return txt.replace("<b>", "").replace("</b>", "").replace("</code>", "").replace(
        "<code>", "").replace("&rarr;", "->").replace("&mdash;", "-")


def bloque_stats_plano(stats):
    """Lineas «Segun tu base de datos» para el visor de tkinter."""
    if not stats or not stats.get("casos"):
        return ["   [segun tu BD] todavia no hay casos de esta familia"]
    out = ["   [segun tu BD] %d casos: %d reparados, %d no reparados, "
           "%d en proceso (%d%% de efectividad)"
           % (stats["casos"], stats["reparados"], stats["no_reparados"],
              stats["en_proceso"], stats["efectividad"])]
    if stats.get("mejor"):
        nombre, n, ok, pct = stats["mejor"]
        out.append("                   mejor herramienta: %s (%d de %d = %d%%)"
                   % (nombre, ok, n, pct))
    if stats["casos"] and not stats["reparados"]:
        out.append("                   AVISO: en tus casos no se reparo ninguno")
    return out


def tips_planos(db=None):
    """Guia completa en texto plano para el visor de tkinter."""
    lineas = ["GUIA RAPIDA - MEMORIA PROTEGIDA CONTRA ESCRITURA", ""]
    lineas.extend(GENERAL_WP_PLAINO)
    lineas.append("")
    lineas.append("HERRAMIENTA POR FAMILIA DE CONTROLADOR")
    lineas.append("-" * 62)
    for key, nombre, mptool, consejos in FAMILIAS:
        lineas.append("")
        lineas.append("%s  ->  %s" % (nombre.upper(), mptool))
        for c in consejos:
            lineas.append("   - " + sin_html(c))
        lineas.extend(bloque_stats_plano(stats_familia(db, key)))
    lineas.append("")
    lineas.append("%s  ->  %s" % (GENERIC[0].upper(), GENERIC[1]))
    for c in GENERIC[2]:
        lineas.append("   - " + sin_html(c))
    lineas.extend(bloque_stats_plano(stats_familia(db, "generico")))
    return "\n".join(lineas)


def tabla_familias_plana(familias_conteo):
    """Resumen de familias con el numero de casos de la BD."""
    por_clave = {}
    for ctrl, n in familias_conteo:
        clave = next((f[0] for f in FAMILIAS if f[0] in (ctrl or "").lower()), "generico")
        por_clave.setdefault(clave, [0, []])
        por_clave[clave][0] += n
        por_clave[clave][1].append("%s (%d)" % (ctrl, n))
    filas = []
    for key, nombre, mptool, _c in FAMILIAS:
        if key in por_clave:
            filas.append((nombre, mptool, por_clave[key][1]))
    if "generico" in por_clave:
        filas.append(("Sin familia conocida", GENERIC[1], por_clave["generico"][1]))
    return filas
