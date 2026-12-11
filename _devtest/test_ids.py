# -*- coding: utf-8 -*-
"""Prueba de DB.normalizar_ids() y regresion del dialogo de licencia."""
import os
import shutil
import sqlite3
import sys
import tempfile

BASE = r"G:\FIXUSB\BDRepairUSB"
sys.path.insert(0, BASE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import nucleo  # noqa: E402

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


def ids_ordenados(con, tabla):
    return [r[0] for r in con.execute(
        "SELECT id FROM %s ORDER BY id" % tabla).fetchall()]


def secuencia(con, tabla):
    fila = con.execute("SELECT seq FROM sqlite_sequence WHERE name=?",
                       (tabla,)).fetchone()
    return fila[0] if fila else 0


print("== normalizar sobre copia con huecos fabricados ==")
carpeta = tempfile.mkdtemp(prefix="bdrp_ids_")
ruta = os.path.join(carpeta, "dbusb.db")
shutil.copyfile(os.path.join(BASE, "dbusb.db"), ruta)
_con0 = sqlite3.connect(ruta)
N0_SOL = _con0.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0]
N0_HER = _con0.execute("SELECT COUNT(*) FROM herramientas").fetchone()[0]
N0_MAR = _con0.execute("SELECT COUNT(*) FROM marcas").fetchone()[0]
_con0.close()

con = sqlite3.connect(ruta)
con.execute("DELETE FROM soluciones WHERE id IN (100, 200)")
con.execute("DELETE FROM herramientas WHERE id=5")
con.execute("DELETE FROM marcas WHERE id=3")
con.execute("INSERT INTO cliente (nombre_apellidos, carnet, solucion_id) "
            "VALUES ('Prueba Uno', '11111111111', 150)")
con.execute("INSERT INTO cliente (nombre_apellidos, carnet, solucion_id) "
            "VALUES ('Prueba Dos', '22222222222', 595)")
con.execute("UPDATE sqlite_sequence SET seq=900 WHERE name='soluciones'")
con.commit()
check("huecos fabricados", ids_ordenados(con, "soluciones")[:3] == [1, 2, 3]
      and 100 not in ids_ordenados(con, "soluciones"))
con.close()

db = nucleo.DB(ruta)
db.check()  # migra y normaliza
con = sqlite3.connect(ruta)
sol = ids_ordenados(con, "soluciones")
check("soluciones contiguas tras borrar 2",
      sol == list(range(1, N0_SOL - 1)), len(sol))
her = ids_ordenados(con, "herramientas")
check("herramientas contiguas tras borrar 1",
      her == list(range(1, N0_HER)), (len(her), N0_HER))
mar = ids_ordenados(con, "marcas")
check("marcas contiguas tras borrar 1",
      mar == list(range(1, N0_MAR)), (mar, N0_MAR))
cli = sorted(r[0] for r in con.execute(
    "SELECT solucion_id FROM cliente").fetchall())
check("cliente.solucion_id remapeado", cli == [149, 593], cli)
check("seq soluciones al maximo", secuencia(con, "soluciones") == N0_SOL - 2,
      secuencia(con, "soluciones"))
check("seq herramientas al maximo", secuencia(con, "herramientas") == 14,
      secuencia(con, "herramientas"))
check("seq marcas al maximo", secuencia(con, "marcas") == N0_MAR - 1,
      secuencia(con, "marcas"))
check("seq cliente al maximo", secuencia(con, "cliente") == 2,
      secuencia(con, "cliente"))
n_sol = con.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0]
check("sin perdida de soluciones", n_sol == N0_SOL - 2, (n_sol, N0_SOL))
con.close()

check("idempotente (ya limpio)", db.normalizar_ids() is False)

# tabla vacia con contador viejo tambien se resetea
con = sqlite3.connect(ruta)
con.execute("DELETE FROM cliente")
con.commit()
con.close()
check("cliente vacio pide normalizar", db.normalizar_ids() is True)
con = sqlite3.connect(ruta)
check("seq cliente a cero", secuencia(con, "cliente") == 0,
      secuencia(con, "cliente"))
con.close()
check("otra vez idempotente", db.normalizar_ids() is False)

print("== dialogo de licencia con dias ==")
from PyQt5.QtWidgets import QApplication  # noqa: E402
app_ = QApplication(sys.argv)
import app as appmod  # noqa: E402

base_estado = dict(activa=True, motivo="Licencia activa: quedan 30 dia(s)",
                   titular="Prueba", ci="11111111111",
                   emitida="01/10/2026", caduca="31/10/2026", dias=30,
                   equipo="ABCDEF", equipo_correcto=True, funciones=["*"],
                   ruta=os.path.join(carpeta, "licencia.txt"))
orig_estado = appmod.licencia.estado
try:
    appmod.licencia.estado = lambda *a, **k: dict(base_estado)
    dlg = appmod.LicenciaDialog()
    try:
        dlg.recargar()
        check("recargar con dias=30 no revienta", True)
    except ValueError as exc:
        check("recargar con dias=30 no revienta", False, exc)
    check("muestra 30 dia(s)", "30 dia(s)" in dlg.lbl_estado.text(),
          dlg.lbl_estado.text()[:80])
    appmod.licencia.estado = lambda *a, **k: dict(
        base_estado, dias=None, motivo="Licencia permanente")
    try:
        dlg.recargar()
        check("recargar con dias=None no revienta", True)
    except ValueError as exc:
        check("recargar con dias=None no revienta", False, exc)
    dlg.close()
finally:
    appmod.licencia.estado = orig_estado

print("== BD real intacta ==")
con = sqlite3.connect(os.path.join(BASE, "dbusb.db"))
n = con.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0]
nulos = con.execute(
    "SELECT COUNT(*) FROM soluciones WHERE observaciones IS NULL").fetchone()[0]
texto = con.execute("SELECT COUNT(*) FROM soluciones "
                    "WHERE observaciones IS NOT NULL "
                    "AND observaciones <> ''").fetchone()[0]
ids = ids_ordenados(con, "soluciones")
nh = con.execute("SELECT COUNT(*) FROM herramientas").fetchone()[0]
con.close()
check("real: ids contiguos", ids == list(range(1, n + 1)), n)
check("real: observaciones cuadran", nulos + texto == n, (nulos, texto))
check("real: 15 herramientas", nh == 15, nh)

print()
try:
    shutil.rmtree(carpeta, ignore_errors=True)
except Exception:
    pass
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("TEST IDS OK")
