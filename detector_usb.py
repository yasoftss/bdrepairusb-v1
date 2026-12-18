# -*- coding: utf-8 -*-
"""Detector de memorias USB extraibles, sin dependencias externas.

Lee lo que Windows ya sabe de la unidad (letra, etiqueta, serial, sistema de
archivos y capacidad) y, cuando puede, la identidad USB del dispositivo
(VID/PID, fabricante y producto) para deducir la familia de controlador.

Ademas de las tablas internas de fabricantes y controladores, lee un
`chips.json` opcional del usuario (en la carpeta de datos de la aplicacion)
que amplia o sobrescribe esas tablas por VID/PID.  Asi un chip que no viene
en el programa se puede reconocer sin recompilarlo.

No formatea, no escribe y no abre la unidad para leer datos: es una consulta
de solo lectura.  El Flash ID real del chip de memoria no se expone por las
API estandar de Windows; cuando no se conoce queda marcado «por verificar»,
nunca se inventa.
"""
import ctypes
import json
import os
import re
import string

DRIVE_REMOVABLE = 2
_SIN_NOMBRE = "Sin nombre"

# unidades que se usan para presentar la capacidad de forma legible
_TAMANOS = (("TB", 1024 ** 4), ("GB", 1024 ** 3),
            ("MB", 1024 ** 2), ("KB", 1024))

# identificadores de fabricante USB mas habituales en memorias (publicos)
FABRICANTES = {
    0x13FE: "Phison",
    0x058F: "Alcor Micro",
    0x1E3D: "Chipsbank",
    0x0BDA: "Realtek",
    0x0781: "SanDisk",
    0x0951: "Kingston",
    0x090C: "Silicon Motion",
    0x125F: "A-DATA",
    0x8564: "Transcend",
    0x1058: "Western Digital",
    0x0930: "Toshiba",
    0x04E8: "Samsung",
    0x18A5: "Verbatim",
    0x13FD: "Initio",
    0x1F75: "Innostor",
    0x2537: "Norelsys",
}

# fabricantes que son a su vez fabricantes de controladores: si el VID es
# suyo, la familia del controlador es cuando menos la suya (sin inventar el
# part-number exacto)
FABRICANTES_CONTROLADOR = {
    0x13FE: "Phison",
    0x058F: "Alcor Micro",
    0x1E3D: "Chipsbank",
    0x090C: "Silicon Motion",
    0x1F75: "Innostor",
    0x2537: "Norelsys",
    0x0BDA: "Realtek",
}

# familias de controlador reconocibles por el texto del dispositivo
CONTROLADORES = (
    ("PS2303", "Phison PS2303", "PS2303"),
    ("PS2251", "Phison PS2251", "PS2251"),
    ("PS2250", "Phison PS2250", "PS2250"),
    ("AU698", "Alcor AU698x", "AU698x"),
    ("AU699", "Alcor AU699x", "AU699x"),
    ("CBM209", "Chipsbank CBM209x", "CBM209x"),
    ("CBM219", "Chipsbank CBM219x", "CBM219x"),
    ("SM326", "Silicon Motion SM326x", "SM326x"),
    ("SM327", "Silicon Motion SM327x", "SM327x"),
    ("SM325", "Silicon Motion SM325x", "SM325x"),
    ("IS903", "Innostor IS903", "IS903"),
    ("IS917", "Innostor IS917", "IS917"),
    ("IS916", "Innostor IS916", "IS916"),
    ("FC1178", "FirstChip FC1178", "FC1178"),
    ("FC1179", "FirstChip FC1179", "FC1179"),
    ("FC2279", "FirstChip FC2279", "FC2279"),
    ("MW8209", "MetoWell MW8209", "MW8209"),
    ("MW8219", "MetoWell MW8219", "MW8219"),
    ("RTL9210", "Realtek RTL9210", "RTL9210"),
    ("NS1081", "Norelsys NS1081", "NS1081"),
)

# herramienta de reparacion sugerida por familia de controlador.  Es una
# pista para el formulario: la version concreta queda «por verificar».
HERRAMIENTAS_SUGERIDAS = {
    "Phison PS2251": "Phison MPALL",
    "Phison PS2303": "Phison MPALL",
    "Phison PS2250": "Phison MPALL",
    "Alcor AU698x": "Alcor MPTool",
    "Alcor AU699x": "Alcor MPTool",
    "Chipsbank CBM209x": "Chipsbank APTool",
    "Chipsbank CBM219x": "Chipsbank APTool",
    "Silicon Motion SM326x": "Silicon Motion SM32X Test Tool",
    "Silicon Motion SM327x": "Silicon Motion SM32X Test Tool",
    "Silicon Motion SM325x": "Silicon Motion SM32X Test Tool",
    "Innostor IS903": "Innostor MPTool",
    "Innostor IS917": "Innostor MPTool",
    "Innostor IS916": "Innostor MPTool",
    "FirstChip FC1178": "FirstChip MpTools",
    "FirstChip FC1179": "FirstChip MpTools",
    "FirstChip FC2279": "FirstChip MpTools",
    "MetoWell MW8209": "MetoWell MPTool",
    "MetoWell MW8219": "MetoWell MPTool",
    "Realtek RTL9210": "Realtek MPTool",
    "Norelsys NS1081": "Norelsys MPTool",
}


def _carpeta_datos():
    """Carpeta de datos del usuario (misma que usa nucleo._dir_datos)."""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "BDSolutionsUSB")


def ruta_chips():
    """Ruta del chips.json opcional; BDRUSB_CHIPS la cambia en pruebas."""
    return (os.environ.get("BDRUSB_CHIPS")
            or os.path.join(_carpeta_datos(), "chips.json"))


def _clave_chip(vid, pid):
    vid = (vid or "").strip().upper()
    pid = (pid or "").strip().upper()
    return "%s:%s" % (vid, pid) if vid and pid else ""


def cargar_chips_externos(ruta=None):
    """Lee chips.json; {} si falta, esta roto o no tiene entradas validas.

    Formato: lista de objetos con vid, pid y controlador; opcionalmente
    part_number y herramienta.  Tambien acepta {"chips": [...]}.
    """
    ruta = ruta or ruta_chips()
    try:
        with open(ruta, "r", encoding="utf-8") as fh:
            datos = json.load(fh)
    except (OSError, ValueError):
        return {}
    if isinstance(datos, dict):
        datos = datos.get("chips", [])
    if not isinstance(datos, list):
        return {}
    salida = {}
    for fila in datos:
        if not isinstance(fila, dict):
            continue
        clave = _clave_chip(fila.get("vid"), fila.get("pid"))
        controlador = (fila.get("controlador") or "").strip()
        if not clave or not controlador:
            continue
        salida[clave] = {
            "controlador": controlador,
            "part_number": (fila.get("part_number") or "").strip(),
            "herramienta": (fila.get("herramienta") or "").strip(),
        }
    return salida



def formatear_capacidad(bytes_):
    """Convierte bytes en un texto corto: «32 GB», «1 TB», «512 MB»."""
    try:
        numero = float(bytes_)
    except (TypeError, ValueError):
        return ""
    if numero <= 0:
        return ""
    for nombre, tamano in _TAMANOS:
        if numero >= tamano:
            valor = numero / tamano
            if abs(valor - round(valor)) < 0.05:
                return "%d %s" % (round(valor), nombre)
            return "%.1f %s" % (valor, nombre)
    return "%d bytes" % round(numero)


def _unidades():
    """Letras de unidad presentes, como «E:\\»."""
    if os.name != "nt":
        return []
    try:
        mascara = ctypes.windll.kernel32.GetLogicalDrives()
    except Exception:
        return []
    letras = []
    for indice in range(26):
        if mascara & (1 << indice):
            letras.append(string.ascii_uppercase[indice] + ":\\")
    return letras


def _tipo_unidad(raiz):
    try:
        return int(ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(raiz)))
    except Exception:
        return 0


def _info_unidad(raiz):
    """Datos de la unidad; None si Windows no puede leerla."""
    try:
        kernel32 = ctypes.windll.kernel32
        etiqueta = ctypes.create_unicode_buffer(261)
        sistema = ctypes.create_unicode_buffer(261)
        serial = ctypes.c_ulong()
        ok = kernel32.GetVolumeInformationW(
            ctypes.c_wchar_p(raiz), etiqueta, 261,
            ctypes.byref(serial), None, None, sistema, 261)
        if not ok:
            return None
        libre = ctypes.c_ulonglong()
        total = ctypes.c_ulonglong()
        kernel32.GetDiskFreeSpaceExW(
            ctypes.c_wchar_p(raiz), ctypes.byref(libre),
            ctypes.byref(total), None)
        return {
            "etiqueta": (etiqueta.value or "").strip(),
            "sistema_archivos": (sistema.value or "").strip(),
            "numero_serie": ("%08X" % serial.value) if serial.value else "",
            "capacidad_bytes": int(total.value),
        }
    except Exception:
        return None


def adivinar_controlador(texto):
    """Familia de controlador a partir del texto del dispositivo.

    Devuelve (nombre, part-number) o ("", "") si el texto no la nombra.
    """
    limpio = (texto or "").upper()
    for clave, nombre, pieza in CONTROLADORES:
        if clave in limpio:
            return nombre, pieza
    return "", ""


def _numero_disco_letra(letra):
    """Numero de disco fisico de una letra de unidad (solo lectura)."""
    if os.name != "nt":
        return None
    try:
        import ctypes.wintypes as wt

        class DISK_EXTENT(ctypes.Structure):
            _fields_ = [("DiskNumber", wt.DWORD),
                        ("StartingOffset", ctypes.c_longlong),
                        ("ExtentLength", ctypes.c_longlong)]

        class VOLUME_DISK_EXTENTS(ctypes.Structure):
            _fields_ = [("NumberOfDiskExtents", wt.DWORD),
                        ("Extents", DISK_EXTENT * 4)]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateFileW.restype = ctypes.c_void_p
        kernel32.CreateFileW.argtypes = [ctypes.c_wchar_p, wt.DWORD, wt.DWORD,
                                         ctypes.c_void_p, wt.DWORD, wt.DWORD,
                                         ctypes.c_void_p]
        kernel32.DeviceIoControl.argtypes = [ctypes.c_void_p, wt.DWORD,
                                             ctypes.c_void_p, wt.DWORD,
                                             ctypes.c_void_p, wt.DWORD,
                                             ctypes.POINTER(wt.DWORD),
                                             ctypes.c_void_p]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        manejador = kernel32.CreateFileW(
            "\\\\.\\%s:" % letra, 0, 3, None, 3, 0, None)
        if not manejador or manejador == ctypes.c_void_p(-1).value:
            return None
        try:
            datos = VOLUME_DISK_EXTENTS()
            devuelto = wt.DWORD()
            ok = kernel32.DeviceIoControl(
                manejador, 0x00560000, None, 0, ctypes.byref(datos),
                ctypes.sizeof(datos), ctypes.byref(devuelto), None)
            if ok and datos.NumberOfDiskExtents:
                return int(datos.Extents[0].DiskNumber)
            return None
        finally:
            kernel32.CloseHandle(manejador)
    except Exception:
        return None


def _mapa_discos():
    """{numero_de_disco: {nombre, fabricante, vid, pid}} via SetupAPI.

    Es una consulta de solo lectura de las interfaces de disco presentes.
    Si algo falla devuelve {} y el detector sigue funcionando con la unidad.
    """
    if os.name != "nt":
        return {}
    try:
        import ctypes.wintypes as wt
    except ImportError:
        return {}
    try:
        setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
        cfgmgr = ctypes.WinDLL("cfgmgr32", use_last_error=True)

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD),
                        ("Data3", wt.WORD), ("Data4", wt.BYTE * 8)]

        class SP_DEVINFO_DATA(ctypes.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("ClassGuid", GUID),
                        ("DevInst", wt.DWORD), ("Reserved", ctypes.c_size_t)]

        class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("InterfaceClassGuid", GUID),
                        ("Flags", wt.DWORD), ("Reserved", ctypes.c_size_t)]

        class STORAGE_DEVICE_NUMBER(ctypes.Structure):
            _fields_ = [("DeviceType", wt.DWORD),
                        ("DeviceNumber", wt.DWORD),
                        ("PartitionNumber", wt.DWORD)]

        guia = GUID(0x53F56307, 0xB6BF, 0x11D0,
                    (wt.BYTE * 8)(0x94, 0xF2, 0x00, 0xA0, 0xC9, 0x1E, 0xFB,
                                  0x8B))
        setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
        setupapi.SetupDiGetClassDevsW.argtypes = [
            ctypes.POINTER(GUID), ctypes.c_wchar_p, ctypes.c_void_p,
            wt.DWORD]
        setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID),
            wt.DWORD, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
        setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
            ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD),
            ctypes.POINTER(SP_DEVINFO_DATA)]
        setupapi.SetupDiGetDeviceRegistryPropertyW.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(SP_DEVINFO_DATA), wt.DWORD,
            ctypes.POINTER(wt.DWORD), ctypes.POINTER(wt.BYTE), wt.DWORD,
            ctypes.POINTER(wt.DWORD)]
        setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
        cfgmgr.CM_Get_Device_IDW.argtypes = [wt.DWORD, ctypes.c_wchar_p,
                                             wt.ULONG, wt.ULONG]
        cfgmgr.CM_Get_Parent.argtypes = [ctypes.POINTER(wt.DWORD), wt.DWORD,
                                         wt.ULONG]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateFileW.restype = ctypes.c_void_p
        kernel32.CreateFileW.argtypes = [ctypes.c_wchar_p, wt.DWORD, wt.DWORD,
                                         ctypes.c_void_p, wt.DWORD, wt.DWORD,
                                         ctypes.c_void_p]
        kernel32.DeviceIoControl.argtypes = [
            ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD,
            ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD),
            ctypes.c_void_p]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

        conjunto = setupapi.SetupDiGetClassDevsW(
            ctypes.byref(guia), None, None, 0x02 | 0x10)
        if not conjunto or conjunto == ctypes.c_void_p(-1).value:
            return {}

        def propiedad(dev, codigo):
            tipo = wt.DWORD()
            tam = wt.DWORD()
            bufer = ctypes.create_unicode_buffer(512)
            ok = setupapi.SetupDiGetDeviceRegistryPropertyW(
                conjunto, ctypes.byref(dev), codigo, ctypes.byref(tipo),
                ctypes.cast(bufer, ctypes.POINTER(wt.BYTE)),
                ctypes.sizeof(bufer), ctypes.byref(tam))
            return (bufer.value or "").strip() if ok else ""

        def vid_pid(dev):
            actual = int(dev.DevInst)
            for _ in range(8):
                ident = ctypes.create_unicode_buffer(512)
                if cfgmgr.CM_Get_Device_IDW(actual, ident, 512, 0) != 0:
                    break
                hallado = re.search(
                    r"VID_([0-9A-Fa-f]{4})&PID_([0-9A-Fa-f]{4})",
                    ident.value)
                if hallado:
                    return hallado.group(1).upper(), hallado.group(2).upper()
                padre = wt.DWORD()
                if cfgmgr.CM_Get_Parent(ctypes.byref(padre), actual, 0) != 0:
                    break
                actual = int(padre.value)
            return "", ""

        salida = {}
        try:
            indice = 0
            while True:
                interfaz = SP_DEVICE_INTERFACE_DATA()
                interfaz.cbSize = ctypes.sizeof(interfaz)
                if not setupapi.SetupDiEnumDeviceInterfaces(
                        conjunto, None, ctypes.byref(guia), indice,
                        ctypes.byref(interfaz)):
                    break
                indice += 1
                necesario = wt.DWORD()
                setupapi.SetupDiGetDeviceInterfaceDetailW(
                    conjunto, ctypes.byref(interfaz), None, 0,
                    ctypes.byref(necesario), None)
                if not necesario.value:
                    continue
                bufer = ctypes.create_string_buffer(necesario.value)
                ctypes.cast(bufer, ctypes.POINTER(wt.DWORD))[0] = (
                    8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6)
                dev = SP_DEVINFO_DATA()
                dev.cbSize = ctypes.sizeof(dev)
                if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                        conjunto, ctypes.byref(interfaz), bufer,
                        necesario.value, None, ctypes.byref(dev)):
                    continue
                ruta = ctypes.wstring_at(ctypes.addressof(bufer) + 4)
                manejador = kernel32.CreateFileW(
                    ruta, 0, 3, None, 3, 0, None)
                if not manejador or manejador == ctypes.c_void_p(-1).value:
                    continue
                try:
                    numero = STORAGE_DEVICE_NUMBER()
                    devuelto = wt.DWORD()
                    ok = kernel32.DeviceIoControl(
                        manejador, 0x002D1080, None, 0,
                        ctypes.byref(numero), ctypes.sizeof(numero),
                        ctypes.byref(devuelto), None)
                    if not ok:
                        continue
                    vid, pid = vid_pid(dev)
                    salida[int(numero.DeviceNumber)] = {
                        "nombre": propiedad(dev, 0x0C) or propiedad(dev, 0x00),
                        "fabricante": propiedad(dev, 0x0B),
                        "vid": vid,
                        "pid": pid,
                    }
                finally:
                    kernel32.CloseHandle(manejador)
        finally:
            setupapi.SetupDiDestroyDeviceInfoList(conjunto)
        return salida
    except Exception:
        return {}


def _datos_controlador(letra, mapa, chips=None):
    """Identidad USB de la unidad; {} si Windows no la expone.

    `chips` es el resultado de cargar_chips_externos(); si es None se lee
    del disco en ese momento (util para pruebas y consultas sueltas).
    """
    numero = _numero_disco_letra(letra)
    if numero is None:
        return {}
    datos = mapa.get(numero) or {}
    texto = " ".join(parte for parte in (datos.get("nombre"),
                                         datos.get("fabricante")) if parte)
    vid = (datos.get("vid") or "").upper()
    pid = (datos.get("pid") or "").upper()
    fabricante = ""
    familia_vid = ""
    if vid:
        try:
            numero_vid = int(vid, 16)
        except ValueError:
            numero_vid = 0
        fabricante = FABRICANTES.get(numero_vid, "")
        familia_vid = FABRICANTES_CONTROLADOR.get(numero_vid, "")
    controlador = ""
    pieza = ""
    herramienta = ""
    if chips is None:
        chips = cargar_chips_externos()
    externo = chips.get(_clave_chip(vid, pid)) if (vid and pid) else None
    if externo:
        # el JSON del usuario manda: puede corregir o ampliar la tabla
        controlador = externo["controlador"]
        pieza = externo.get("part_number", "")
        herramienta = externo.get("herramienta", "")
    else:
        controlador, pieza = adivinar_controlador(texto)
        if not controlador and familia_vid:
            # el VID pertenece a un fabricante de controladores: se informa
            # la familia, nunca un part-number que no se ha leido
            controlador = familia_vid
    if not herramienta:
        herramienta = HERRAMIENTAS_SUGERIDAS.get(controlador, "")
    return {
        "vid": vid,
        "pid": pid,
        "fabricante_usb": fabricante,
        "producto": datos.get("nombre") or "",
        "controlador": controlador,
        "controller_number": pieza,
        "herramienta_sugerida": herramienta,
        # Windows no entrega el Flash ID del chip sin comandos del fabricante
        "flash_id_code": "",
        "flash_id_name": "",
        "flash_estado": "por verificar",
    }


def listar_usb_extraibles():
    """Memorias USB conectadas y con medio, en orden de letra.

    Devuelve dicts con letra, etiqueta, capacidad_bytes, sistema_archivos,
    numero_serie y, cuando Windows lo permite, vid, pid, fabricante_usb,
    producto, controlador, controller_number y el estado del Flash ID.
    Fuera de Windows devuelve una lista vacia.
    """
    salida = []
    mapa = _mapa_discos()
    chips = cargar_chips_externos()
    for raiz in _unidades():
        if _tipo_unidad(raiz) != DRIVE_REMOVABLE:
            continue
        info = _info_unidad(raiz)
        if not info or info["capacidad_bytes"] <= 0:
            # lectores de tarjetas sin medio: no se ofrecen
            continue
        info["letra"] = raiz[0]
        info["etiqueta"] = info["etiqueta"] or _SIN_NOMBRE
        try:
            info.update(_datos_controlador(raiz[0], mapa, chips))
        except Exception:
            pass
        salida.append(info)
    salida.sort(key=lambda unidad: unidad["letra"])
    return salida


def datos_para_formulario(usb):
    """Valores para rellenar el formulario de alta con lo detectado.

    Solo incluye las claves que se conocen: marca, capacidad y Flash IDE
    name siempre; controlador, controller number, herramienta sugerida y
    Flash ID code cuando se conocen.  Nunca inventa un Flash ID.
    """
    etiqueta = (usb.get("etiqueta") or "").strip() or _SIN_NOMBRE
    capacidad = formatear_capacidad(usb.get("capacidad_bytes"))
    flash = (usb.get("flash_id_name") or "").strip()
    if not flash:
        flash = ("%s %s" % (etiqueta, capacidad)).strip()
    datos = {"marca": etiqueta, "capacidad": capacidad,
             "flash_ide_name": flash}
    if (usb.get("controlador") or "").strip():
        datos["controlador"] = usb["controlador"].strip()
    if (usb.get("controller_number") or "").strip():
        datos["controller_number"] = usb["controller_number"].strip()
    if (usb.get("herramienta_sugerida") or "").strip():
        datos["herramienta"] = usb["herramienta_sugerida"].strip()
    if (usb.get("flash_id_code") or "").strip():
        datos["flash_id_code"] = usb["flash_id_code"].strip()
    if (usb.get("vid") or "").strip():
        datos["vid"] = usb["vid"].strip()
    if (usb.get("pid") or "").strip():
        datos["pid"] = usb["pid"].strip()
    return datos


def describir(usb):
    """Texto de estado: «E: KINGSTON (32 GB)»."""
    etiqueta = (usb.get("etiqueta") or "").strip() or _SIN_NOMBRE
    letra = (usb.get("letra") or "").strip().rstrip(":\\")
    capacidad = formatear_capacidad(usb.get("capacidad_bytes"))
    base = "%s: %s" % (letra, etiqueta) if letra else etiqueta
    return "%s (%s)" % (base, capacidad) if capacidad else base


def mensaje_detectada(usb):
    """Aviso para el usuario tras rellenar el formulario."""
    partes = ["USB detectada: %s." % describir(usb)]
    if (usb.get("controlador") or "").strip():
        partes.append("Controlador: %s." % usb["controlador"].strip())
    else:
        partes.append("Controlador: por verificar.")
    if (usb.get("herramienta_sugerida") or "").strip():
        partes.append("Herramienta sugerida: %s (por verificar)."
                      % usb["herramienta_sugerida"].strip())
    if (usb.get("flash_id_code") or "").strip():
        partes.append("Flash ID: %s." % usb["flash_id_code"].strip())
    else:
        partes.append("Flash ID: por verificar (se lee con ChipGenius).")
    partes.append("Revisa controlador y herramienta.")
    return " ".join(partes)
