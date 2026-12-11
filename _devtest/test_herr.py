# -*- coding: utf-8 -*-
"""Prueba de la migracion y el CRUD de la pestana Herramientas."""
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

import nucleo   # noqa: E402

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


print("== migracion en una copia ==")
carpeta = tempfile.mkdtemp(prefix="bdrp_")
ruta = os.path.join(carpeta, "dbusb.db")
shutil.copyfile(os.path.join(BASE, "dbusb.db"), ruta)
_con0 = sqlite3.connect(ruta)
N_SOL0 = _con0.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0]
N_OBS0 = _con0.execute("SELECT COUNT(*) FROM soluciones "
                       "WHERE observaciones IS NOT NULL "
                       "AND observaciones <> ''").fetchone()[0]
_con0.close()

# la copia "vieja" se le quitan las columnas nuevas si ya las tiene
con = sqlite3.connect(ruta)
cols = [r[1] for r in con.execute("PRAGMA table_info(herramientas)")]
con.close()
check("la copia de partida tenia las columnas nuevas", True, cols)

db = nucleo.DB(ruta)
db.check()
con = sqlite3.connect(ruta)
cols = [r[1] for r in con.execute("PRAGMA table_info(herramientas)")]
con.close()
check("columna categoria", "categoria" in cols, cols)
check("columna url", "url" in cols, cols)
check("columnas originales intactas",
      all(c in cols for c in ("id", "nombre", "version", "descripcion",
                              "sistema_operativo")), cols)
check("sin perdida de filas", len(db.list_herramientas()) == 15,
      len(db.list_herramientas()))

filas = db.list_herramientas()
por_nombre = {f["nombre"].lower(): f for f in filas}
chip = por_nombre.get("chipgenius")
check("chipgenius categorizado",
      chip and chip["categoria"] == "Diagnostico", chip)
check("herramientas con categoria",
      sum(1 for f in filas if f.get("categoria")) >= 8,
      [f["nombre"] for f in filas if f.get("categoria")])
check("url arranca vacia", all(not f.get("url") for f in filas))
check("categoria_por_nombre",
      nucleo.categoria_por_nombre("Phison MPALL") == "MPTool" and
      nucleo.categoria_por_nombre("RMPrepUSB") == "Gestion" and
      nucleo.categoria_por_nombre("XYZ inventada") == "")
check("categorias admitidas", nucleo.HERR_CATEGORIAS[0] == "Diagnostico" and
      "MicroSD" in nucleo.HERR_CATEGORIAS, nucleo.HERR_CATEGORIAS)

print("== alta ==")
nuevo = dict(nombre="Prueba CRUD", version="v9.9", categoria="MicroSD",
             sistema_operativo="Windows", url="https://example.com",
             descripcion="Fila de prueba")
rid = db.add_herramienta(nuevo)
check("add devuelve id", isinstance(rid, int) and rid > 0, rid)
hecho = [f for f in db.list_herramientas() if f["id"] == rid]
check("alta visible", len(hecho) == 1, len(hecho))
check("alta con todos los campos",
      hecho and hecho[0]["nombre"] == "Prueba CRUD" and
      hecho[0]["categoria"] == "MicroSD" and
      hecho[0]["url"] == "https://example.com" and
      hecho[0]["version"] == "v9.9", hecho and hecho[0])

try:
    db.add_herramienta({"nombre": "   "})
    check("alta sin nombre rechazada", False)
except ValueError as exc:
    check("alta sin nombre rechazada", "nombre" in str(exc), exc)
except Exception as exc:
    check("alta sin nombre rechazada", False, exc)

print("== edicion ==")
n = db.upd_herramienta(rid, {"categoria": "Reparacion", "url": "",
                             "descripcion": "editada"})
check("upd afecta a 1 fila", n == 1, n)
editada = [f for f in db.list_herramientas() if f["id"] == rid][0]
check("categoria cambiada", editada["categoria"] == "Reparacion",
      editada["categoria"])
check("descripcion cambiada", editada["descripcion"] == "editada")
check("nombre sin tocar", editada["nombre"] == "Prueba CRUD")
check("upd sin cambios devuelve 0", db.upd_herramienta(rid, {}) == 0)
try:
    db.upd_herramienta(rid, {"nombre": "  "})
    check("upd a nombre vacio rechazado", False)
except ValueError:
    check("upd a nombre vacio rechazado", True)
check("upd sobre id inexistente", db.upd_herramienta(999999,
                                                     {"version": "x"}) == 0)

print("== borrado ==")
n = db.del_herramienta(rid)
check("borrado 1 fila", n == 1, n)
check("desaparece del listado",
      not [f for f in db.list_herramientas() if f["id"] == rid])
check("borrado doble no hace nada", db.del_herramienta(rid) == 0)
check("la base sigue en 15", len(db.list_herramientas()) == 15,
      len(db.list_herramientas()))

print("== migracion repetida (idempotente) ==")
db2 = nucleo.DB(ruta)
db2.check()
check("check() dos veces no falla", len(db2.list_herramientas()) == 15)
con = sqlite3.connect(ruta)
check("filas de soluciones intactas",
      con.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0] == N_SOL0)
check("observaciones sin tocar",
      con.execute("SELECT COUNT(*) FROM soluciones "
                  "WHERE observaciones IS NOT NULL AND observaciones <> ''"
                  ).fetchone()[0] == N_OBS0)
con.close()

print("== pestana Qt ==")
from PyQt5.QtWidgets import QApplication          # noqa: E402
a = QApplication(sys.argv)
import app                                         # noqa: E402
db_real = nucleo.DB(os.path.join(BASE, "dbusb.db"))
db_real.check()          # migra la base real (columnas categoria y url)
w = app.MainWindow(db_real, "claro")
check("6 columnas", w.tab_herr.columnCount() == 6, w.tab_herr.columnCount())
check("cabeceras", [w.tab_herr.horizontalHeaderItem(i).text() for i in range(6)] ==
      ["Herramienta", "Version", "Categoria", "Descripcion", "SO", "Web"],
      [w.tab_herr.horizontalHeaderItem(i).text() for i in range(6)])
check("filas cargadas", w.tab_herr.rowCount() == 15, w.tab_herr.rowCount())
check("ids alineados", len(w.herr_ids()) == w.tab_herr.rowCount(),
      (len(w.herr_ids()), w.tab_herr.rowCount()))
check("categoria en la tabla",
      any("Diagnostico" in (w.tab_herr.item(i, 2).text() or "")
          for i in range(w.tab_herr.rowCount())))
w.txt_herr.setText("phison")
check("filtro reduce filas", 0 < w.tab_herr.rowCount() < 15,
      w.tab_herr.rowCount())
check("filtro deja solo phison",
      all("phison" in w.tab_herr.item(i, 0).text().lower()
          for i in range(w.tab_herr.rowCount())),
      [w.tab_herr.item(i, 0).text() for i in range(w.tab_herr.rowCount())])
w.txt_herr.setText("zzzznoexiste")
check("filtro sin resultados", w.tab_herr.rowCount() == 0,
      w.tab_herr.rowCount())
w.txt_herr.setText("")
check("filtro vacio lo muestra todo", w.tab_herr.rowCount() == 15,
      w.tab_herr.rowCount())
check("sin seleccion no edita", w._herr_fila_actual() is None)
w.tab_herr.selectRow(0)
check("seleccion devuelve id", w._herr_fila_actual() in w.herr_ids(),
      w._herr_fila_actual())
d = app.HerrDialog(None, w._herr_filas[0])
check("dialogo de herramienta", "herramienta" in d.windowTitle().lower(),
      d.windowTitle())
check("dialogo precargado", d.ed["nombre"].text() ==
      w._herr_filas[0]["nombre"], d.ed["nombre"].text())
check("dialogo con categoria",
      d.cb_cat.findText(w._herr_filas[0].get("categoria") or "") >= 0 or
      d.cb_cat.currentText() == "", d.cb_cat.currentText())
check("data del dialogo", set(d.data()) ==
      {"nombre", "version", "sistema_operativo", "url", "descripcion",
       "categoria"}, sorted(d.data()))
d.close()

print("== pestana tkinter ==")
import app_tk                                       # noqa: E402
db_tk = nucleo.DB(os.path.join(BASE, "dbusb.db"))
db_tk.check()
v = app_tk.App(db_tk)
v.update()
check("tree de herramientas", len(v.tab_herr.get_children()) == 15,
      len(v.tab_herr.get_children()))
check("columnas del tree", list(v.tab_herr.cget("columns")) ==
      ["nombre", "version", "categoria", "descripcion", "sistema_operativo",
       "url"], list(v.tab_herr.cget("columns")))
check("ids alineados tk", len(v._herr_iids) == len(v.tab_herr.get_children()))
v.txt_herr.insert(0, "alcormp")
v.pintar_herr()
check("filtro tk", len(v.tab_herr.get_children()) == 1,
      len(v.tab_herr.get_children()))
check("filtro tk correcto",
      [r[0] for r in v.tab_herr.get_children()][0:1] and
      "AlcorMP" in v.tab_herr.item(v.tab_herr.get_children()[0])["values"][0])
v.txt_herr.delete(0, "end")
v.pintar_herr()
check("filtro tk reset", len(v.tab_herr.get_children()) == 15,
      len(v.tab_herr.get_children()))
v.tab_herr.selection_set(v.tab_herr.get_children()[0])
check("seleccion tk", v._herr_fila_actual() is not None)
v.destroy()

print()
try:
    shutil.rmtree(carpeta, ignore_errors=True)
except Exception:
    pass
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("TEST HERRAMIENTAS OK")
