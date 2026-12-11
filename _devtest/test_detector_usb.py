# -*- coding: utf-8 -*-
"""Pruebas del detector de memorias USB con unidades simuladas.

No toca hardware: se sustituyen las funciones de Windows por datos falsos.
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, r"G:\FIXUSB\BDRepairUSB")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import detector_usb

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


print("== capacidad legible ==")
check("cero", detector_usb.formatear_capacidad(0) == "")
check("negativo", detector_usb.formatear_capacidad(-5) == "")
check("texto", detector_usb.formatear_capacidad("no") == "")
check("nada", detector_usb.formatear_capacidad(None) == "")
check("kilobytes", detector_usb.formatear_capacidad(1024) == "1 KB",
      detector_usb.formatear_capacidad(1024))
check("32 GB exactos",
      detector_usb.formatear_capacidad(32 * 1024 ** 3) == "32 GB",
      detector_usb.formatear_capacidad(32 * 1024 ** 3))
check("8 GB exactos",
      detector_usb.formatear_capacidad(8 * 1024 ** 3) == "8 GB")
check("1 TB exacto",
      detector_usb.formatear_capacidad(1024 ** 4) == "1 TB",
      detector_usb.formatear_capacidad(1024 ** 4))
check("1.5 TB con decimal",
      detector_usb.formatear_capacidad(int(1.5 * 1024 ** 4)) == "1.5 TB",
      detector_usb.formatear_capacidad(int(1.5 * 1024 ** 4)))
check("29.8 GB con decimal",
      detector_usb.formatear_capacidad(int(29.8 * 1024 ** 3)) == "29.8 GB",
      detector_usb.formatear_capacidad(int(29.8 * 1024 ** 3)))
check("512 MB", detector_usb.formatear_capacidad(512 * 1024 ** 2) == "512 MB")

print("== deteccion simulada ==")
_unidades_real = detector_usb._unidades
_tipo_real = detector_usb._tipo_unidad
_info_real = detector_usb._info_unidad
_mapa_real = detector_usb._mapa_discos
_numero_real = detector_usb._numero_disco_letra

detector_usb._unidades = lambda: ["F:\\", "C:\\", "E:\\"]
detector_usb._tipo_unidad = lambda raiz: {"E:\\": 2, "F:\\": 2,
                                          "C:\\": 3}[raiz]


def info_falsa(raiz):
    if raiz == "F:\\":
        return None                      # lector sin tarjeta
    if raiz == "E:\\":
        return {"etiqueta": "KINGSTON", "sistema_archivos": "FAT32",
                "numero_serie": "1A2B3C4D",
                "capacidad_bytes": 32 * 1024 ** 3}
    return {"etiqueta": "", "sistema_archivos": "", "numero_serie": "",
            "capacidad_bytes": 0}


detector_usb._info_unidad = info_falsa
detector_usb._mapa_discos = lambda: {}
detector_usb._numero_disco_letra = lambda letra: None
try:
    unidades = detector_usb.listar_usb_extraibles()
    check("solo unidades extraibles con medio", len(unidades) == 1, unidades)
    check("letra de la unidad", unidades[0]["letra"] == "E")
    check("etiqueta leida", unidades[0]["etiqueta"] == "KINGSTON")
    check("capacidad en bytes", unidades[0]["capacidad_bytes"] == 32 * 1024 ** 3)
    check("sistema de archivos", unidades[0]["sistema_archivos"] == "FAT32")
    check("numero de serie", unidades[0]["numero_serie"] == "1A2B3C4D")

    # etiqueta vacia se sustituye y el orden es por letra
    detector_usb._unidades = lambda: ["G:\\", "D:\\"]
    detector_usb._tipo_unidad = lambda raiz: 2
    detector_usb._info_unidad = lambda raiz: {
        "etiqueta": "", "sistema_archivos": "exFAT",
        "numero_serie": "", "capacidad_bytes": 8 * 1024 ** 3}
    dos = detector_usb.listar_usb_extraibles()
    check("dos memorias", len(dos) == 2, dos)
    check("ordenadas por letra", [u["letra"] for u in dos] == ["D", "G"])
    check("etiqueta vacia es Sin nombre",
          dos[0]["etiqueta"] == "Sin nombre", dos[0]["etiqueta"])

    # fuera de Windows no se enumeran unidades
    detector_usb._unidades = _unidades_real
    _nombre_real = detector_usb.os.name
    detector_usb.os.name = "posix"
    try:
        check("fuera de Windows no hay unidades",
              detector_usb.listar_usb_extraibles() == [])
    finally:
        detector_usb.os.name = _nombre_real
finally:
    detector_usb._unidades = _unidades_real
    detector_usb._tipo_unidad = _tipo_real
    detector_usb._info_unidad = _info_real
    detector_usb._mapa_discos = _mapa_real
    detector_usb._numero_disco_letra = _numero_real

print("== datos para el formulario ==")
usb = {"letra": "E", "etiqueta": "KINGSTON", "capacidad_bytes": 32 * 1024 ** 3}
datos = detector_usb.datos_para_formulario(usb)
check("marca desde etiqueta", datos["marca"] == "KINGSTON")
check("capacidad formateada", datos["capacidad"] == "32 GB")
check("flash ide con etiqueta y capacidad",
      datos["flash_ide_name"] == "KINGSTON 32 GB", datos["flash_ide_name"])
sin_nombre = detector_usb.datos_para_formulario(
    {"letra": "E", "etiqueta": "  ", "capacidad_bytes": 8 * 1024 ** 3})
check("marca por defecto", sin_nombre["marca"] == "Sin nombre")
check("flash sin nombre",
      sin_nombre["flash_ide_name"] == "Sin nombre 8 GB",
      sin_nombre["flash_ide_name"])
sin_capacidad = detector_usb.datos_para_formulario(
    {"letra": "E", "etiqueta": "USB", "capacidad_bytes": 0})
check("sin capacidad no inventa", sin_capacidad["capacidad"] == "")
check("flash sin capacidad", sin_capacidad["flash_ide_name"] == "USB")

print("== textos de estado ==")
check("describe con letra y capacidad",
      detector_usb.describir(usb) == "E: KINGSTON (32 GB)",
      detector_usb.describir(usb))
check("describe con dos puntos pegados",
      detector_usb.describir(dict(usb, letra="E:")) == "E: KINGSTON (32 GB)")
check("describe sin etiqueta",
      detector_usb.describir({"letra": "F", "etiqueta": "",
                              "capacidad_bytes": 0}) == "F: Sin nombre")
check("mensaje para el usuario",
      detector_usb.mensaje_detectada(usb) ==
      "USB detectada: E: KINGSTON (32 GB). Controlador: por verificar. "
      "Flash ID: por verificar (se lee con ChipGenius). "
      "Revisa controlador y herramienta.",
      detector_usb.mensaje_detectada(usb))

print("== controlador y flash id ==")
_antes_chips = os.environ.get("BDRUSB_CHIPS")
os.environ["BDRUSB_CHIPS"] = os.path.join(
    tempfile.gettempdir(), "bdrepair_sin_chips.json")
check("familia PS2251",
      detector_usb.adivinar_controlador("USB DISK PS2251-07")
      == ("Phison PS2251", "PS2251"),
      detector_usb.adivinar_controlador("USB DISK PS2251-07"))
check("familia CBM209x",
      detector_usb.adivinar_controlador("CBM2099 flash disk")
      == ("Chipsbank CBM209x", "CBM209x"))
check("familia en minusculas",
      detector_usb.adivinar_controlador("alcor au6989")
      == ("Alcor AU698x", "AU698x"))
check("sin pistas no inventa",
      detector_usb.adivinar_controlador("USB DISK 3.0") == ("", ""))
check("kingston es fabricante del usb",
      detector_usb.FABRICANTES.get(0x0951) == "Kingston")
check("phison es fabricante de controladores",
      detector_usb.FABRICANTES_CONTROLADOR.get(0x13FE) == "Phison")

detector_usb._mapa_discos = lambda: {
    2: {"nombre": "USB DISK PS2251-07", "fabricante": "Phison",
        "vid": "13FE", "pid": "2251"}}
detector_usb._numero_disco_letra = lambda letra: 2
info = detector_usb._datos_controlador("E", detector_usb._mapa_discos())
check("controlador por el nombre", info["controlador"] == "Phison PS2251",
      info["controlador"])
check("part number leido del nombre",
      info["controller_number"] == "PS2251", info["controller_number"])
check("vid y pid", (info["vid"], info["pid"]) == ("13FE", "2251"))
check("fabricante del vid", info["fabricante_usb"] == "Phison",
      info["fabricante_usb"])
check("el flash no se inventa",
      info["flash_id_code"] == "" and info["flash_estado"] == "por verificar")
check("herramienta sugerida interna",
      info["herramienta_sugerida"] == "Phison MPALL",
      info["herramienta_sugerida"])

detector_usb._mapa_discos = lambda: {
    3: {"nombre": "USB DISK 3.0", "fabricante": "", "vid": "13FE",
        "pid": "1666"}}
detector_usb._numero_disco_letra = lambda letra: 3
info2 = detector_usb._datos_controlador("F", detector_usb._mapa_discos())
check("familia por vid de phison", info2["controlador"] == "Phison",
      info2["controlador"])
check("sin part number inventado",
      info2["controller_number"] == "", info2["controller_number"])

detector_usb._mapa_discos = lambda: {
    4: {"nombre": "Kingston DataTraveler 3.0", "fabricante": "",
        "vid": "0951", "pid": "1666"}}
detector_usb._numero_disco_letra = lambda letra: 4
info3 = detector_usb._datos_controlador("G", detector_usb._mapa_discos())
check("kingston no es un controlador", info3["controlador"] == "", info3)
check("kingston sin herramienta", info3["herramienta_sugerida"] == "")
detector_usb._mapa_discos = _mapa_real
detector_usb._numero_disco_letra = _numero_real

usb_ctrl = {"letra": "E", "etiqueta": "USB", "capacidad_bytes": 16 * 1024 ** 3,
            "controlador": "Phison PS2251", "controller_number": "PS2251",
            "flash_id_code": "", "flash_id_name": ""}
datos_ctrl = detector_usb.datos_para_formulario(usb_ctrl)
check("el formulario recibe controlador",
      datos_ctrl.get("controlador") == "Phison PS2251")
check("el formulario recibe part number",
      datos_ctrl.get("controller_number") == "PS2251")
check("sin flash id no se envia la clave",
      "flash_id_code" not in datos_ctrl)
check("el mensaje nombra el controlador",
      "Controlador: Phison PS2251" in detector_usb.mensaje_detectada(usb_ctrl))
check("el mensaje avisa del flash",
      "Flash ID: por verificar" in detector_usb.mensaje_detectada(usb_ctrl))

print("== chips externos (chips.json) ==")
_base_chips = tempfile.mkdtemp(prefix="bdrepair_chips_")
_ruta_chips = os.path.join(_base_chips, "chips.json")
os.environ["BDRUSB_CHIPS"] = _ruta_chips
try:
    check("sin fichero devuelve vacio",
          detector_usb.cargar_chips_externos() == {})
    with open(_ruta_chips, "w", encoding="utf-8") as fh:
        fh.write("{ roto")
    check("json roto no rompe", detector_usb.cargar_chips_externos() == {})
    with open(_ruta_chips, "w", encoding="utf-8") as fh:
        json.dump([
            {"vid": "13fe", "pid": "2251",
             "controlador": "Phison PS2251-07",
             "part_number": "PS2251-07",
             "herramienta": "Phison MPALL v5"},
            {"vid": "058F", "pid": "1234"},          # sin controlador
            "no es un objeto",
        ], fh)
    externos = detector_usb.cargar_chips_externos()
    check("clave vid:pid", "13FE:2251" in externos, externos)
    check("entrada sin controlador se ignora", len(externos) == 1, externos)
    check("controlador externo",
          externos["13FE:2251"]["controlador"] == "Phison PS2251-07")
    detector_usb._mapa_discos = lambda: {
        5: {"nombre": "USB DISK", "fabricante": "",
            "vid": "13FE", "pid": "2251"}}
    detector_usb._numero_disco_letra = lambda letra: 5
    ext = detector_usb._datos_controlador("H", detector_usb._mapa_discos())
    check("usa el chip externo", ext["controlador"] == "Phison PS2251-07", ext)
    check("part number externo", ext["controller_number"] == "PS2251-07")
    check("herramienta externa",
          ext["herramienta_sugerida"] == "Phison MPALL v5",
          ext["herramienta_sugerida"])
    _usb_ext = {"letra": "H", "etiqueta": "USB",
                "capacidad_bytes": 8 * 1024 ** 3,
                "controlador": ext["controlador"],
                "controller_number": ext["controller_number"],
                "herramienta_sugerida": ext["herramienta_sugerida"]}
    _datos_ext = detector_usb.datos_para_formulario(_usb_ext)
    check("formulario recibe la herramienta",
          _datos_ext.get("herramienta") == "Phison MPALL v5", _datos_ext)
    check("mensaje con herramienta sugerida",
          "Herramienta sugerida: Phison MPALL v5"
          in detector_usb.mensaje_detectada(_usb_ext))
    # un chip que no esta en ninguna tabla no se inventa
    detector_usb._mapa_discos = lambda: {
        6: {"nombre": "USB DISK", "fabricante": "",
            "vid": "AAAA", "pid": "BBBB"}}
    detector_usb._numero_disco_letra = lambda letra: 6
    desconocido = detector_usb._datos_controlador(
        "I", detector_usb._mapa_discos())
    check("chip desconocido no inventa",
          desconocido["controlador"] == ""
          and desconocido["herramienta_sugerida"] == "", desconocido)
    check("el flash sigue por verificar",
          desconocido["flash_estado"] == "por verificar")
finally:
    if _antes_chips is None:
        os.environ.pop("BDRUSB_CHIPS", None)
    else:
        os.environ["BDRUSB_CHIPS"] = _antes_chips
    shutil.rmtree(_base_chips, ignore_errors=True)
    detector_usb._mapa_discos = _mapa_real
    detector_usb._numero_disco_letra = _numero_real

print("== consulta real (solo lectura) ==")
try:
    reales = detector_usb.listar_usb_extraibles()
    check("la consulta real no falla", isinstance(reales, list), type(reales))
    check("cada unidad real trae sus claves",
          all(set(("letra", "etiqueta", "capacidad_bytes",
                   "sistema_archivos", "numero_serie")) <= set(u)
              for u in reales), reales)
except Exception as exc:
    check("la consulta real no falla", False, exc)

print()
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("TEST DETECTOR USB OK")
