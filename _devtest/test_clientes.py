# -*- coding: utf-8 -*-
"""Pruebas de la tabla cliente (migracion, validacion y CRUD)."""
import os
import shutil
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from nucleo import DB, COLS_CLIENTE, validar_cliente            # noqa: E402

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


# trabajamos sobre una copia para no tocar la base real
_carpeta = tempfile.mkdtemp(prefix="cli_test_")
_ruta = os.path.join(_carpeta, "dbusb.db")
shutil.copyfile(os.path.join(RAIZ, "dbusb.db"), _ruta)
db = DB(_ruta)

print("== migracion ==")
db.check()
db.check()   # idempotente
N_SOL = db.stats()["total"]   # la BD del usuario crece: solo se exige no tocarla
with db.connect() as c:
    filas_pr = list(c.execute("PRAGMA table_info(cliente)"))
    cols = [r[1] for r in filas_pr]
check("tabla cliente creada", "nombre_apellidos" in cols, cols)
check("columnas esperadas", all(
    k in cols for k in ("nombre_apellidos", "carnet", "marca_memoria",
                        "celular", "fecha_alta", "solucion_id", "notas")), cols)
check("sin clientes al empezar", db.clientes_conteo() == 0,
      db.clientes_conteo())
check("no ha tocado soluciones", db.stats()["total"] == N_SOL, db.stats()["total"])

print("== validacion ==")
reg, err = validar_cliente(dict(nombre_apellidos="   Juan   Perez  ",
                                carnet=" 99111222333 ", marca_memoria="HP",
                                celular="+53 52123456", solucion_id="",
                                notas="x"))
check("valida un caso correcto", err is None, err)
check("nombre colapsado", reg["nombre_apellidos"] == "Juan Perez",
      reg["nombre_apellidos"])
check("carnet recortado", reg["carnet"] == "99111222333", reg["carnet"])
check("celular sin +53", reg["celular"] == "52123456", reg["celular"])
check("fecha de hoy", len(reg["fecha_alta"]) == 10, reg["fecha_alta"])
check("solucion_id vacio -> None", reg["solucion_id"] is None,
      reg["solucion_id"])

_malo = [
    ("sin nombre", dict(nombre_apellidos="", carnet="99111222333")),
    ("carnet corto", dict(nombre_apellidos="A B", carnet="12345")),
    ("carnet con letras", dict(nombre_apellidos="A B", carnet="99111ABC233")),
    ("celular con letras", dict(nombre_apellidos="A B", carnet="99111222333",
                                celular="52123abc")),
    ("celular corto", dict(nombre_apellidos="A B", carnet="99111222333",
                           celular="5212")),
]
for nombre, datos in _malo:
    _r, _e = validar_cliente(datos)
    check("rechaza " + nombre, _e is not None and _r is None, _e)

_r, _e = validar_cliente(dict(nombre_apellidos="A B", carnet="99111222333",
                              solucion_id="595"))
check("solucion_id numerico", _e is None and _r["solucion_id"] == 595,
      (_e, _r and _r["solucion_id"]))

print("== CRUD ==")
datos = dict(nombre_apellidos="Cliente Prueba", carnet="99000111222",
             marca_memoria="Kingston", celular="52000001",
             solucion_id=595, notas="trae memoria")
nid = db.add_cliente(datos)
check("alta devuelve id", isinstance(nid, int) and nid > 0, nid)
check("conteo", db.clientes_conteo() == 1, db.clientes_conteo())
check("marcas registradas incluyen Kingston", "Kingston" in
      db.marcas_registradas())
check("casos listados", len(db.list_casos()) == 500, len(db.list_casos()))

filas = db.list_clientes()
check("listado sin filtro", len(filas) == 1, len(filas))
f = filas[0]
check("campos de la fila", all(k in f for k in ("id", "nombre_apellidos",
                                                "carnet", "marca_memoria",
                                                "celular", "fecha_alta",
                                                "caso", "notas")), sorted(f))
check("caso enlazado visible", f["caso"].startswith("595"), f["caso"])
check("filtro por carnet", len(db.list_clientes("99000111222")) == 1)
check("filtro por celular", len(db.list_clientes("52000001")) == 1)
check("filtro sin resultados", len(db.list_clientes("zzzznoexiste")) == 0)

check("actualizar", db.upd_cliente(nid, dict(celular="52000002",
                                             notas="cambiado")) == 1)
g = db.cliente_por_id(nid)
check("tras actualizar", g["celular"] == "52000002" and
      g["notas"] == "cambiado", (g["celular"], g["notas"]))
check("actualizar caso", db.upd_cliente(nid, dict(solucion_id=None)) == 1)
check("caso desenlazado", db.cliente_por_id(nid)["solucion_id"] is None)

try:
    db.add_cliente(dict(nombre_apellidos="Otro", carnet="99000111222"))
    check("carnet duplicado rechazado", False, "sin excepcion")
except ValueError:
    check("carnet duplicado rechazado", True)
# segundo cliente: ahora si hay carnet ajeno que chocar
otro = db.add_cliente(dict(nombre_apellidos="Segundo Cliente",
                           carnet="99999888777"))
try:
    db.upd_cliente(nid, dict(carnet="99999888777"))
    check("carnet duplicado al editar rechazado", False, "sin excepcion")
except ValueError:
    check("carnet duplicado al editar rechazado", True)
check("editar al mismo carnet propio si vale",
      db.upd_cliente(nid, dict(carnet="99000111222")) == 1)
db.del_cliente(otro)
try:
    db.upd_cliente(nid, dict(estado="no es un campo"))
    check("columna desconocida rechazada", False, "sin excepcion")
except ValueError:
    check("columna desconocida rechazada", True)

check("borrar", db.del_cliente(nid) == 1)
check("conteo final", db.clientes_conteo() == 0, db.clientes_conteo())
check("la solucion 595 sigue intacta",
      db.cliente_por_id(nid) is None and db.stats()["total"] == N_SOL)

print("== marcas registradas ==")
_m = db.marcas_registradas()
check("uniones sin duplicados", len(_m) == len(set(_m)), len(_m))
check("sin vacios", all(str(x).strip() for x in _m))
check("incluye marcas de la tabla marcas y de soluciones",
      "SanDisk" in _m and "ADATA" in _m)

shutil.rmtree(_carpeta, ignore_errors=True)
print()
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("TODAS LAS COMPROBACIONES DE CLIENTES OK")
