# -*- coding: utf-8 -*-
"""Pruebas de chipgenius.py (sin hardware ni ejecutar ChipGenius)."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import chipgenius

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


INFORME = """ChipGenius v4.20.1107
http://www.usbdev.ru

Description: [E:]USB Mass Storage Device(Kingston DataTraveler 3.0)
Device Vendor: Kingston
Device Name: DataTraveler 3.0
Device Revision: 1.00
Controller Vendor: Phison
Controller Part-Number: PS2251-09(PS2309) - F/W 08.01.5C [2017-06-22]
Flash ID code: 983C98B37672 - Toshiba TC58TEG5T2JTA00 -> Total Capacity = 32GB
USB Device ID: VID = 0951 PID = 1666
Serial Number: 0019E06B1234
Device Type: Standard USB device - USB2.0 High-Speed
Protocol Version: USB2.0
Current Speed: High-Speed
Max Current: 500mA
"""

INFORME_DOS = INFORME + """
Description: [F:]USB Mass Storage Device(Generic Flash Disk)
Device Vendor: Generic
Device Name: Flash Disk
Controller Vendor: Alcor Micro
Controller Part-Number: AU6989SN-GT - F/W 16.07.00
Flash ID code: 2C84643CA744 - Micron MT29F64G08CBABA -> Total Capacity = 8GB
USB Device ID: VID = 058F PID = 1234
"""

print("== deteccion de informe ==")
check("informe real detectado", chipgenius.parece_informe(INFORME))
check("texto cualquiera no", not chipgenius.parece_informe("hola que tal"))
check("una sola clave no basta",
      not chipgenius.parece_informe("Flash ID code: 45DE9493 - SanDisk"))
check("vacio no", not chipgenius.parece_informe(""))

print("== interpretacion de un informe ==")
interp = chipgenius.interpretar(INFORME)
check("es informe", interp["es_informe"])
check("un bloque", len(interp["bloques"]) == 1, len(interp["bloques"]))
campos = interp["campos"]
check("marca", campos.get("marca") == "Kingston", campos.get("marca"))
check("capacidad", campos.get("capacidad") == "32 GB", campos.get("capacidad"))
check("controlador", campos.get("controlador") == "Phison", campos.get("controlador"))
check("controller number limpio",
      campos.get("controller_number") == "PS2251-09(PS2309)",
      campos.get("controller_number"))
check("flash id code", campos.get("flash_id_code") == "983C98B37672",
      campos.get("flash_id_code"))
check("flash ide name",
      campos.get("flash_ide_name") == "Toshiba TC58TEG5T2JTA00",
      campos.get("flash_ide_name"))
check("vid", campos.get("vid") == "0951", campos.get("vid"))
check("pid", campos.get("pid") == "1666", campos.get("pid"))
check("herramienta sugerida", campos.get("herramienta") == "Phison MPALL",
      campos.get("herramienta"))
check("bloque guarda lineas",
      any("Description:" in l for l in interp["bloques"][0]["lineas"]))

print("== nunca inventa ==")
_minimo = chipgenius.interpretar(
    "Description: USB\nDevice Vendor: MarcaX\nUSB Device ID: VID = 1111 PID = 2222\n")
check("detecta informe minimo", _minimo["es_informe"])
check("sin flash no hay flash id", "flash_id_code" not in _minimo["campos"])
check("sin controlador no hay controlador",
      "controlador" not in _minimo["campos"])
check("sin flash no hay capacidad", "capacidad" not in _minimo["campos"])
check("sin controlador no hay herramienta",
      "herramienta" not in _minimo["campos"])
check("marca leida", _minimo["campos"].get("marca") == "MarcaX")
_vacio = chipgenius.interpretar("nada de nada")
check("texto sin informe no tiene bloques", _vacio["bloques"] == [])

print("== varios dispositivos ==")
_dos = chipgenius.interpretar(INFORME_DOS)
check("dos bloques", len(_dos["bloques"]) == 2, len(_dos["bloques"]))
check("elegir por vid/pid",
      chipgenius.elegir_bloque(_dos, {"vid": "058F", "pid": "1234"}) == 1)
check("elegir por capacidad",
      chipgenius.elegir_bloque(_dos, {"capacidad": "32 GB"}) == 0)
check("sin pistas no elige", chipgenius.elegir_bloque(_dos, {}) is None)
check("un bloque se elige solo", chipgenius.elegir_bloque(interp, {}) == 0)
check("segundo bloque tiene su herramienta",
      _dos["bloques"][1]["campos"].get("herramienta") == "Alcor MPTool",
      _dos["bloques"][1]["campos"].get("herramienta"))
check("segundo bloque capacidad",
      _dos["bloques"][1]["campos"].get("capacidad") == "8 GB",
      _dos["bloques"][1]["campos"].get("capacidad"))

print("== herramientas sugeridas ==")
check("alcor", chipgenius.herramienta_sugerida("Alcor Micro") == "Alcor MPTool")
check("silicon motion",
      chipgenius.herramienta_sugerida("Silicon Motion", "SM3267")
      == "Silicon Motion SM32X Test Tool")
check("desconocido", chipgenius.herramienta_sugerida("Marca Rara", "") == "")
check("vacio", chipgenius.herramienta_sugerida("", "") == "")

print("== configuracion y busqueda ==")
_tmp = tempfile.mkdtemp(prefix="bdr_cg_")
_orig_cfg = os.environ.get("BDRUSB_CHIPGENIUS_CFG")
_orig_env = os.environ.get("BDRUSB_CHIPGENIUS")
try:
    os.environ["BDRUSB_CHIPGENIUS_CFG"] = os.path.join(_tmp, "chipgenius.json")
    check("ruta_config usa la variable",
          chipgenius.ruta_config().endswith("chipgenius.json"))
    check("sin config vacia", chipgenius.leer_config() == {})
    _fake = os.path.join(_tmp, "ChipGenius.exe")
    with open(_fake, "wb") as fh:
        fh.write(b"MZ")
    check("guardar ruta", chipgenius.guardar_ruta(_fake))
    check("leer ruta", chipgenius.leer_config().get("ruta") == os.path.abspath(_fake))
    os.environ["BDRUSB_CHIPGENIUS"] = _tmp
    _cand = chipgenius.candidatas()
    check("carpeta se resuelve a exe",
          os.path.join(_tmp, "ChipGenius.exe") in _cand, _cand[:3])
    check("resolver encuentra el exe",
          chipgenius.resolver_ruta() == os.path.join(_tmp, "ChipGenius.exe"),
          chipgenius.resolver_ruta())
    os.environ["BDRUSB_CHIPGENIUS"] = os.path.join(_tmp, "no_existe")
    check("ruta de config sigue encontrando",
          chipgenius.resolver_ruta() == os.path.abspath(_fake))
    check("lanzar ruta inexistente falla",
          chipgenius.lanzar(os.path.join(_tmp, "no.exe"))[0] is False)
    check("leer archivo", chipgenius.leer_archivo(_fake) == "MZ"
          or chipgenius.leer_archivo(_fake).startswith("MZ"))
finally:
    if _orig_cfg is None:
        os.environ.pop("BDRUSB_CHIPGENIUS_CFG", None)
    else:
        os.environ["BDRUSB_CHIPGENIUS_CFG"] = _orig_cfg
    if _orig_env is None:
        os.environ.pop("BDRUSB_CHIPGENIUS", None)
    else:
        os.environ["BDRUSB_CHIPGENIUS"] = _orig_env
    shutil.rmtree(_tmp, ignore_errors=True)

print()
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("CHIPGENIUS TEST OK")
