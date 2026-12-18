# -*- coding: utf-8 -*-
"""Pruebas del import TXT, de la edicion, de las consultas nuevas y de rutas."""
import os
import shutil
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import nucleo

ok = 0
fallos = []


def check(cond, txt):
    global ok
    if cond:
        ok += 1
    else:
        fallos.append(txt)
        print("FALLO:", txt)


tmp = tempfile.mkdtemp(prefix="bdru_")

# ---------------------------------------------------------- formato cabecera
ruta1 = os.path.join(tmp, "cabecera.txt")
with open(ruta1, "w", encoding="utf-8") as fh:
    fh.write(
        "# comentario inicial que debe ignorarse\n"
        "marca;capacidad;controlador;controller_number;flash_id_code;"
        "flash_ide_name;herramienta;fecha_agregado;observaciones;estado\n"
        "Kingston;32 GB;Phison;PS2251-07;45DE9493 7657;SDTNRGAMA-008G;"
        "Phison MPALL v5.03;12/01/2026;limpio a la primera;Reparado\n"
        "Ghost;64GB;SMI;SM3271;AD5C282A;X2200;SMI SM32Xtool;;sin notas;no reparado\n"
        "\n"
        ";;;\n"                                    # obligatorios vacios -> error
        "SanDisk;8GB;Alcor;AU6989;;;AlcorMP v18.03;13/01/2026;;Estado Malo\n"
    )

regs_a, errs_a, fmt_a = nucleo.leer_soluciones_txt(ruta1)
check(fmt_a == "cabecera", "formato cabecera detectado (got %r)" % fmt_a)
check(len(regs_a) == 2, "2 registros validos (got %d)" % len(regs_a))
check(len(errs_a) == 2, "2 errores (got %d %r)" % (len(errs_a), errs_a))
check(regs_a[0]["marca"] == "Kingston" and regs_a[0]["estado"] == "Reparado",
      "primer registro ok")
check(regs_a[1]["estado"] == "No reparado",
      "estado normalizado (got %r)" % regs_a[1]["estado"])
check(regs_a[1]["fecha_agregado"] != "", "fecha por defecto rellenada")
check(errs_a[0][0] == 6, "linea 6 del registro vacio (got %r)" % (errs_a[0],))
check(errs_a[1][0] == 7, "linea 7 incompleta (got %r)" % (errs_a[1],))
check("datos elementales" in errs_a[1][1]
      and "flash_id_code" in errs_a[1][1],
      "estricto nombra lo que falta: %r" % (errs_a[1][1],))
resumen = nucleo.resumen_import(regs_a, errs_a, fmt_a)
check("línea" in resumen and "Formato detectado" in resumen,
      "resumen con lineas: %r" % resumen)
check("Modo: estricto" in resumen, "resumen cita el modo estricto")
regs_a2, errs_a2, fmt_a2 = nucleo.leer_soluciones_txt(ruta1, False)
check(fmt_a2 == "cabecera" and len(regs_a2) == 2 and len(errs_a2) == 2,
      "relajado: mismos 2 validos (got %d/%d)" % (len(regs_a2), len(errs_a2)))
check("estado no valido" in errs_a2[1][1],
      "relajado mantiene el error de estado: %r" % (errs_a2[1][1],))
check("relajado" in nucleo.resumen_import(regs_a2, errs_a2, fmt_a2, False),
      "resumen cita el modo relajado")

# ---------------------------------------------------------- formato bloques
ruta2 = os.path.join(tmp, "bloques.txt")
with open(ruta2, "w", encoding="utf-8") as fh:
    fh.write(
        "# alta manual\n"
        "marca = ADATA\n"
        "capacidad: 128 GB(FALSA)\n"
        "controlador = SMI\n"
        "controller_number = SM3271AC\n"
        "flash_id_code = 45DE9493 7657\n"
        "herramienta = SMI SM32Xtool v2.5\n"
        "estado = En proceso\n"
        "observaciones = anuncia 128 GB\n"
        "\n"
        "marca = Kingston\n"
        "controlador = Phison\n"
        "herramienta = Phison MPALL v5.03\n"
        "estado = Reparado\n"
        "\n"
        "marca = Corto\n"          # controlador a secas: ya es suficiente
        "controlador = Alcor\n"
        "\n"
        "marca = SinControlador\n"   # sin controlador ni flash_id_code
        "capacidad = 4 GB\n"
        "\n"
        "campo_raro = no sirve\n"  # campo desconocido
        "linea suelta sin separador\n"
    )

regs_b, errs_b, fmt_b = nucleo.leer_soluciones_txt(ruta2)
check(fmt_b == "bloques", "formato bloques detectado (got %r)" % fmt_b)
check(len(regs_b) == 1 and regs_b[0]["marca"] == "ADATA",
      "estricto: solo el bloque completo (got %d)" % len(regs_b))
check(regs_b[0]["capacidad"] == "128 GB(FALSA)", "capacidad FALSA conservada")
check(regs_b[0]["estado"] == "En proceso", "estado bloque 1")
check(regs_b[0]["fecha_agregado"] != "", "fecha por defecto en bloques")
check(len(errs_b) == 5, "5 errores en bloques (got %d %r)" % (len(errs_b), errs_b))
check(any("datos elementales" in e[1] and "flash_id_code" in e[1] for e in errs_b),
      "estricto pide los datos elementales")
check(any("campo desconocido" in e[1] for e in errs_b), "campo desconocido")
check(any("linea sin" in e[1] for e in errs_b), "linea sin clave=valor")
regs_b2, errs_b2, fmt_b2 = nucleo.leer_soluciones_txt(ruta2, False)
check(fmt_b2 == "bloques" and len(regs_b2) == 3,
      "relajado: 3 bloques validos (got %d)" % len(regs_b2))
check(len(errs_b2) == 3, "relajado: 3 errores (got %d %r)" % (len(errs_b2), errs_b2))
check(any("faltan campos" in e[1] and "flash_id_code" in e[1] for e in errs_b2),
      "relajado: faltan campos obligatorios: controlador o flash_id_code")
check(any(r.get("controlador") == "Alcor" for r in regs_b2),
      "relajado: registro con solo controlador admitido")

# ---------------------------------------------------------- formato no valido
ruta3 = os.path.join(tmp, "raras.txt")
with open(ruta3, "w", encoding="utf-8") as fh:
    fh.write("esto no es una tabla\ndos lineas cualquiera\n")
regs_r, errs_r, fmt_r = nucleo.leer_soluciones_txt(ruta3)
check(fmt_r is None and regs_r == [] and len(errs_r) == 1, "formato no reconocido")

with open(os.path.join(tmp, "vacio.txt"), "w", encoding="utf-8") as fh:
    fh.write("# solo comentarios\n\n")
regs_v, errs_v, fmt_v = nucleo.leer_soluciones_txt(os.path.join(tmp, "vacio.txt"))
check(fmt_v is None and errs_v[0][1].startswith("el fichero"), "fichero vacio")

# codificacion latin-1 ajenos
ruta4 = os.path.join(tmp, "latin.txt")
with open(ruta4, "wb") as fh:
    fh.write(b"marca;controlador;herramienta;estado\n"
             b"Kingston;Phison;Phison MPALL;Reparado\n"
             b"Mi marca con a\xe3o;Alcor;AlcorMP;En proceso\n")
regs_l, errs_l, fmt_l = nucleo.leer_soluciones_txt(ruta4)
check(fmt_l == "cabecera" and len(regs_l) == 0 and len(errs_l) == 2,
      "estricto: latin sin elementales se rechaza (%d reg, %r)"
      % (len(regs_l), errs_l))
regs_l2, errs_l2, fmt_l2 = nucleo.leer_soluciones_txt(ruta4, False)
check(fmt_l2 == "cabecera" and len(regs_l2) == 2 and not errs_l2,
      "relajado: codificacion latin-1 (%d reg, %r)" % (len(regs_l2), errs_l2))

# ---------------------------------------------------------- estados
check(nucleo.normaliza_estado("no-reparado") == "No reparado", "alias con guion")
check(nucleo.normaliza_estado("  REPARADO ") == "Reparado", "mayusculas")
check(nucleo.normaliza_estado("loquesea") is None, "estado desconocido")

# ---------------------------------------------------------- insert en BD temporal
bd = os.path.join(tmp, "copia.db")
shutil.copyfile(os.path.join(RAIZ, "dbusb.db"), bd)
db = nucleo.DB(bd)
db.check()
antes = db.stats()["total"]
res = db.importar_soluciones(regs_b2, omitir_duplicados=True)
check(res["confirmado"] and res["importados"] == 3, "importados: %r" % res)
check(db.stats()["total"] == antes + 3, "total incrementado")
res2 = db.importar_soluciones(regs_b2, omitir_duplicados=True)
check(res2["importados"] == 0 and res2["saltados"] == 3,
      "duplicados saltados: %r" % res2)
res3 = db.importar_soluciones(regs_b2, omitir_duplicados=False,
                              registrar_auxiliares=False)
check(res3["importados"] == 3, "sin dedupe inserta: %r" % res3)
check(db.stats()["total"] == antes + 6, "total tras 6 altas")
check(db.existe_solucion(regs_b2[0]), "existe_solucion")
check(not db.existe_solucion(regs_a[0]), "existe_solucion negativo")
res4 = db.importar_soluciones(regs_a, omitir_duplicados=True)
check(res4["importados"] == 2, "import cabecera: %r" % res4)
check(db.existe_solucion(regs_a[0]), "existe_solucion tras importar")

# ---------------------------------------------------------- edicion
nid = db.add_solucion(dict(marca="PruebaEd", capacidad="1 GB", controlador="SMI",
                           herramienta="SMI SM32Xtool v2.5", estado="En proceso"))
filas = db.actualizar_solucion(nid, dict(estado="Reparado",
                                         observaciones="nota de prueba"))
check(filas == 1, "actualizar_solucion fila=1 (got %r)" % filas)
fila = [r for r in db.search(texto="PruebaEd") if r["id"] == nid][0]
check(fila["estado"] == "Reparado" and fila["observaciones"] == "nota de prueba",
      "campos editados")
check(db.actualizar_solucion(nid, dict(estado="No reparado")) == 1, "update estado")
try:
    db.actualizar_solucion(nid, dict(otracosa="x"))
    check(False, "deberia rechazar campo no permitido")
except ValueError:
    check(True, "campo no permitido rechazado")

# ---------------------------------------------------------- consultas nuevas
flash = db.buscar_flash_id("45DE9493")
check(len(flash) >= 1 and all(r["flash_id_code"].replace(" ", "").upper()
                              .startswith("45DE9493") for r in flash),
      "buscar_flash_id: %d" % len(flash))
check(db.buscar_flash_id("") == [], "prefijo vacio")
check(db.buscar_flash_id("zzzz") == [], "prefijo inexistente")
herr = db.por_herramienta()
check(herr and herr[0][1] >= 1, "por_herramienta")
check(0 <= herr[0][3] <= 100, "efectividad entre 0 y 100")
check(db.por_mes() and all("-" in m for m, _ in db.por_mes()), "por_mes")
check(db.por_capacidad(), "por_capacidad")
check(db.por_estado() and len(db.por_estado()) >= 3, "por_estado")
check(all(len(e) == 3 for e in db.por_estado()), "por_estado (estado, n, color)")

# ---------------------------------------------------------- pegado ChipGenius
ruta_cg = os.path.join(tmp, "alcor.txt")
with open(ruta_cg, "w", encoding="utf-8") as fh:
    fh.write(
        "Solucionado este controlador con el Mptool ALCOR MP v17.07.17.00 "
        "{89SN-GT}, se le cambio el Scan Mode a High Level Format.\n"
        "\n"
        "\n"
        "Description: [G:]Dispositivo de almacenamiento USB(Generic USB Flash Disk)\n"
        "Device Type:        Mass Storage Device\n"
        "\n"
        "Protocal Version: USB 2.00\n"
        "Current Speed: High Speed\n"
        "Max Current: 100mA\n"
        "\n"
        "USB Device ID: VID = 058F PID = 1234\n"
        "\n"
        "Device Vendor: Alcor Micro\n"
        "Device Name: Mass Storage Device\n"
        "Device Revision: 0001\n"
        "\n"
        "Manufacturer: Generic\n"
        "Product Model: USB Flash Disk\n"
        "Product Revision: 7.76\n"
        "\n"
        "Controller Vendor: Alcor Micro\n"
        "Controller Part-Number: AU6989SN-GT [EC05] - F/W 5811\n"
        "Flash ID code:      45DE98927257 - SanDisk SDTNRCAMA-008G -> Total Capacity = 8GB\n"
        "\n"
        "\n"
        "Nota de 8 Gb se quedo en 2 GB\n"
    )
regs_cg, errs_cg, fmt_cg = nucleo.leer_soluciones_txt(ruta_cg)
check(fmt_cg == "chipgenius", "formato chipgenius detectado (got %r)" % fmt_cg)
check(regs_cg == [] and len(errs_cg) == 1,
      "estricto rechaza sin herramienta (got %d/%d)" % (len(regs_cg), len(errs_cg)))
check("datos elementales" in errs_cg[0][1] and "herramienta" in errs_cg[0][1],
      "estricto nombra la herramienta que falta: %r" % (errs_cg[0][1],))
regs_cg2, errs_cg2, fmt_cg2 = nucleo.leer_soluciones_txt(ruta_cg, False)
check(fmt_cg2 == "chipgenius" and len(regs_cg2) == 1 and not errs_cg2,
      "relajado: 1 registro sin errores (got %d/%d)"
      % (len(regs_cg2), len(errs_cg2)))
rcg = regs_cg2[0]
check(rcg["marca"] == "Generic", "marca desde Manufacturer (got %r)" % rcg["marca"])
check(rcg["controlador"] == "Alcor Micro",
      "controlador desde Controller Vendor (got %r)" % rcg["controlador"])
check(rcg["controller_number"].startswith("AU6989SN-GT"),
      "part-number con alias (got %r)" % rcg["controller_number"])
check(rcg["vid"] == "058F", "VID extraido de USB Device ID (got %r)" % rcg["vid"])
check(rcg["pid"] == "1234", "PID extraido de USB Device ID (got %r)" % rcg["pid"])
check(rcg["flash_id_code"] == "45DE98927257",
      "flash_id_code limpio solo codigo (got %r)" % rcg["flash_id_code"])
check(rcg["flash_ide_name"] == "SanDisk SDTNRCAMA-008G",
      "nombre NAND extraido (got %r)" % rcg["flash_ide_name"])
check(rcg.get("capacidad") == "8GB", "capacidad extraida (got %r)" % rcg.get("capacidad"))
check("Solucionado" in rcg["observaciones"]
      and "Nota de 8 Gb" in rcg["observaciones"],
      "relato inicial y nota en observaciones")
check(rcg["estado"] == "En proceso" and rcg["fecha_agregado"] != "",
      "defectos aplicados en chipgenius")
res_cg = nucleo.resumen_import(regs_cg2, errs_cg2, fmt_cg2, False)
check("ChipGenius" in res_cg and "relajado" in res_cg,
      "resumen cita formato y modo: %r" % res_cg.splitlines()[:2])

# con la linea de herramienta pasa en estricto
ruta_cg2 = os.path.join(tmp, "dos_pegados.txt")
with open(ruta_cg2, "w", encoding="utf-8") as fh:
    fh.write(
        "Description: [G:]Dispositivo USB\n"
        "Controller Vendor: Alcor Micro\n"
        "Controller Part-Number: AU6989SN-GT\n"
        "Flash ID code: 45DE98927257\n"
        "Manufacturer: Generic\n"
        "herramienta = ALCOR MP v17.07.17.00\n"
        "Description: [H:]Dispositivo USB\n"
        "Controller Vendor: Phison\n"
        "Controller Part-Number: PS2251-07\n"
        "Flash ID code: 45DE9493 7657\n"
        "Manufacturer: Kingston\n"
        "herramienta = Phison MPALL v5.03\n"
    )
regs_cg3, errs_cg3, fmt_cg3 = nucleo.leer_soluciones_txt(ruta_cg2)
check(fmt_cg3 == "chipgenius" and len(regs_cg3) == 2 and not errs_cg3,
      "dos pegados con herramienta pasan en estricto (got %d/%d)"
      % (len(regs_cg3), len(errs_cg3)))
check(regs_cg3[0]["herramienta"].startswith("ALCOR MP")
      and regs_cg3[1]["marca"] == "Kingston",
      "registros separados por Description:")

# ---------------------------------------------------------- separador primero
check(nucleo._par_linea("clave = valor") == ("clave", "valor"),
      "igual como separador")
check(nucleo._par_linea("clave: valor") == ("clave", "valor"),
      "dos puntos como separador")
check(nucleo._par_linea("Flash ID code: 45DE -> Total Capacity = 8GB")
      == ("flash_id_code", "45DE -> Total Capacity = 8GB"),
      "gana el separador que aparece primero")
check(nucleo._par_linea("USB Device ID: VID = 058F PID = 1234")
      == ("usb_device_id", "VID = 058F PID = 1234"),
      "VID/PID no rompe la clave")
check(nucleo._par_linea("linea suelta") == (None, None), "sin separador")

# ---------------------------------------------------------- VID/PID y limpieza Flash ID
check(nucleo.extraer_vid_pid("USB Device ID: VID = 058F PID = 1234")
      == ("058F", "1234"), "extraer VID/PID con espacios")
check(nucleo.extraer_vid_pid("VID_0951&PID_1666") == ("0951", "1666"),
      "extraer VID/PID con guion bajo y ampersand")
check(nucleo.extraer_vid_pid("0951:1666") == ("0951", "1666"),
      "extraer VID/PID con dos puntos")
check(nucleo.extraer_vid_pid("sin nada") == ("", ""),
      "extraer VID/PID sin datos")
check(nucleo.partir_flash_id("45DE98927257 - SanDisk SDTNRCAMA-008G -> Total Capacity = 8GB")
      == ("45DE98927257", "SanDisk SDTNRCAMA-008G", "8GB"),
      "partir Flash ID con nombre y capacidad")
check(nucleo.partir_flash_id("45DE9493 7657")
      == ("45DE9493 7657", "", ""),
      "partir Flash ID solo codigo")
check(nucleo.partir_flash_id("") == ("", "", ""),
      "partir Flash ID vacio")

# ---------------------------------------------------------- modo estricto/relajado
dir_orig = nucleo._dir_datos
nucleo._dir_datos = lambda: os.path.join(tmp, "datos")
try:
    check(nucleo.modo_import_estricto() is True, "modo por defecto estricto")
    check(nucleo.guardar_modo_import(False) is True, "guardar relajado")
    check(nucleo.modo_import_estricto() is False, "modo relajado leido")
    check(nucleo.guardar_modo_import(True) is True
          and nucleo.modo_import_estricto() is True, "vuelta a estricto")
finally:
    nucleo._dir_datos = dir_orig
check(dir_orig() != os.path.join(tmp, "datos"), "restaurado _dir_datos")

# cada elemental por separado
base = dict(marca="M", controlador="C", controller_number="P",
            flash_id_code="F", herramienta="H")
for campo in nucleo.OBLIGATORIOS:
    parcial = dict(base)
    parcial[campo] = ""
    _r, _e = nucleo._validar(parcial, True)
    check(_r is None and campo in _e,
          "estricto rechaza sin %s" % campo)
_r, _e = nucleo._validar(dict(base), True)
check(_r is not None and _e is None, "estricto acepta los 5")
_r, _e = nucleo._validar(dict(base), False)
check(_r is not None and _e is None, "relajado acepta los 5")
_r, _e = nucleo._validar(dict(controlador="C"), False)
check(_r is not None, "relajado acepta solo controlador")

# ---------------------------------------------------------- rutas
check(nucleo.DB_PATH.endswith("dbusb.db"), "DB_PATH por defecto")
check(not nucleo.SOLO_LECTURA, "no es solo lectura en desarrollo")
check(os.path.exists(nucleo.preparar_bd()), "preparar_bd devuelve ruta existente")
check(nucleo.DB(bd).path == bd, "ruta explicita respetada")
check(nucleo.DB().path == nucleo.DB_PATH, "ruta por defecto")
check(nucleo.registrar_excepcion("prueba de log") != "", "log escrito")
check(os.path.exists(nucleo.LOG_PATH), "log existe")
try:
    os.remove(nucleo.LOG_PATH)
except OSError:
    pass

print("=" * 60)
print("COMPROBACIONES OK: %d" % ok)
if fallos:
    print("FALLOS: %d" % len(fallos))
    for f in fallos:
        print(" -", f)
    sys.exit(1)
print("TODAS LAS COMPROBACIONES OK")
