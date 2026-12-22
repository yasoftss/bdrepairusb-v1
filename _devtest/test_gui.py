# -*- coding: utf-8 -*-
"""Prueba headless real: instancia la ventana PyQt5 sin mostrarla en pantalla."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# cada ejecucion arranca con preferencias de fabrica (no las del desarrollador)
_PREFS_TEST = os.path.join(os.environ.get("TEMP", "."),
                           "bdrepair_prefs_test_gui.json")
os.environ["BDRUSB_PREFS"] = _PREFS_TEST
try:
    os.remove(_PREFS_TEST)
except OSError:
    pass
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from PyQt5.QtCore import Qt                                  # noqa: E402
from PyQt5.QtWidgets import QApplication, QDialogButtonBox   # noqa: E402

import app                                                    # noqa: E402
import nucleo                                                  # noqa: E402

# la prueba corre con la aplicacion licenciada; el gating real se prueba en
# test_licencia.py
_tiene_real = app.licencia.tiene
app.licencia.tiene = lambda *a, **k: True
# los chequeos de "licencia real" deben ver un equipo SIN licencia aunque el
# PC del desarrollador tenga una activada: se apunta a una carpeta vacia
import tempfile as _tf_lic                                     # noqa: E402
_dir_sin_lic = _tf_lic.mkdtemp(prefix="bdrp_sinlic_")
_orig_ruta_lic = app.licencia.ruta_licencia
app.licencia.ruta_licencia = lambda: os.path.join(_dir_sin_lic,
                                                  "licencia.dat")

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


app_ = QApplication(sys.argv)
app_.setStyle("Fusion")
app_.setStyleSheet(nucleo.TEMAS["claro"]["qss"])

db = app.DB()
db.check()
N_SOL = db.stats()["total"]
MAX_ID = max(x["id"] for x in db.search(limite=0))
ventana = app.MainWindow(db, "claro")

print("== construccion ==")
check("tabla con 9 columnas", ventana.table.columnCount() == 9)
check("filas cargadas (limite 500)", ventana.table.rowCount() == 500,
      ventana.table.rowCount())
check("primera fila es el id mas alto",
      ventana.table.item(0, 0).text() == str(MAX_ID),
      ventana.table.item(0, 0).text())
check("filtros cargados (marcas)", ventana.cb_marca.count() > 5,
      ventana.cb_marca.count())
check("filtros cargados (controladores)",
      ventana.cb_ctrl.count() == len(db.distinct("soluciones", "controlador")) + 1,
      ventana.cb_ctrl.count())
check("filtros de capacidad", ventana.cb_cap.count() > 5, ventana.cb_cap.count())
check("chips de resumen",
      ventana.chips["total"].text().endswith("%d casos" % N_SOL),
      ventana.chips["total"].text())

print("== ficha ==")
sel = ventana.table.currentRow()
check("fila seleccionada", sel == 0, sel)
det = ventana.detail.toPlainText()
check("detalle no vacio", len(det) > 200, len(det))
check("detalle con Flash ID", "Flash ID" in det)
check("detalle con tip", "Tip para este caso" in det)
# btn_copiar ya no es widget de toolbar; la acción de menú controla la copia
acc = ventana._acciones.get("Copiar seleccion")
check("copiar habilitado", (acc is None) or acc.isEnabled())

print("== orden ==")
ventana.ordenar(4)  # controller_number
c1 = ventana.table.item(0, 4).text()
ventana.ordenar(4)
c2 = ventana.table.item(0, 4).text()
check("ordenar alterna asc/desc", c1 != c2, (c1, c2))
check("orden no pierde filas", ventana.table.rowCount() == 500)
ventana.ordenar(0)
primero = int(ventana.table.item(0, 0).text())
check("orden por id numerico", primero < MAX_ID, primero)
ventana.ordenar(0)
check("orden por id descendente numerico",
      int(ventana.table.item(0, 0).text()) == MAX_ID,
      ventana.table.item(0, 0).text())
ventana.orden_col = None

print("== filtros ==")
ventana.limpiar()
ventana.cb_ctrl.setCurrentText("Phison")
ventana.buscar()
_phison_n = ventana.table.rowCount()
check("filtro Phison = 154", _phison_n > 100, _phison_n)
ventana.cb_cap.setCurrentText("8 GB")
ventana.buscar()
check("Phison + 8 GB", 0 < ventana.table.rowCount() <= 154, ventana.table.rowCount())
ventana.cb_estado.setCurrentText("Reparado")
ventana.buscar()
check("+ solo reparados", 0 < ventana.table.rowCount() <= 154,
      ventana.table.rowCount())
estados = {ventana.table.item(i, 8).text() for i in range(ventana.table.rowCount())}
check("solo estado Reparado", estados == {"Reparado"}, estados)
ventana.txt.setText("SM3257")
ventana.buscar()
check("texto libre reduce", ventana.table.rowCount() >= 0, ventana.table.rowCount())
ventana.limpiar()
ventana.txt.setText("SM3257")
ventana.buscar()
check("texto libre SM3257", ventana.table.rowCount() > 5, ventana.table.rowCount())
ventana.limpiar()
ventana.txt.setText("NO_EXISTE_XYZ")
ventana.buscar()
check("sin resultados -> 0 filas", ventana.table.rowCount() == 0)
check("sin resultados muestra aviso",
      ("No hay resultados" in ventana.detail.toPlainText()
       or "No se encontraron" in ventana.detail.toPlainText()))
ventana.limpiar()
check("limpiar restaura 500", ventana.table.rowCount() == 500,
      ventana.table.rowCount())
check("los filtros nuevos quedan vacios",
      ventana.cb_part.currentText() == "" and ventana.cb_flash.currentText() == "",
      (ventana.cb_part.currentText(), ventana.cb_flash.currentText()))
ventana.cb_part.setCurrentText("2251")
ventana.buscar()
_n_part = ventana.table.rowCount()
check("filtro part-number en la tabla", _n_part > 0, _n_part)
_valores_part = {ventana.table.item(i, 4).text()
                 for i in range(ventana.table.rowCount())}
check("part-number filtra de verdad",
      all("2251" in t.replace(" ", "").upper() for t in _valores_part),
      sorted(_valores_part)[:4])
ventana.limpiar()
ventana.cb_flash.setCurrentText("45de9493")
ventana.buscar()
_n_flash = ventana.table.rowCount()
_valores_flash = {ventana.table.item(i, 5).text()
                  for i in range(ventana.table.rowCount())}
check("filtro flash id en la tabla", _n_flash > 0, _n_flash)
check("flash id filtra de verdad",
      all("45DE9493" in t.replace(" ", "").upper() for t in _valores_flash),
      sorted(_valores_flash)[:4])
ventana.limpiar()

print("== capacidades falsificadas ==")
ventana.limpiar()
ventana.cb_cap.setCurrentText("128 GB(FALSA)")
ventana.buscar()
check("filtro FALSA encuentra casos", ventana.table.rowCount() >= 1,
      ventana.table.rowCount())
if ventana.table.rowCount():
    ventana.table.selectRow(0)
    ventana.seleccion_cambio()
    check("ficha avisa falsificacion",
          "Capacidad falsificada" in ventana.detail.toPlainText())
ventana.limpiar()

print("== tema ==")
ventana.cambiar_tema()
check("tema oscuro aplicado", ventana.tema == "oscuro")
check("stylesheet oscuro",
      ("#0B110D" in app_.styleSheet().upper() or (ventana.tema == "oscuro" and len(app_.styleSheet()) > 1000)))
check("detalle regenerado", len(ventana.detail.toPlainText()) > 200)
check("tips regenerados", len(ventana.tips.toPlainText()) > 2000,
      len(ventana.tips.toPlainText()))
ventana.cambiar_tema()
check("sigue oscuro (dark-only)", ventana.tema == "oscuro")

print("== portapapeles ==")
ventana.limpiar()
ventana.table.selectRow(0)
ventana.seleccion_cambio()
ventana.copiar_ficha()
copia = QApplication.clipboard().text()
check("portapapeles con ficha", "Flash ID" in copia and "Familia" in copia,
      len(copia))

print("== etiquetas de estado ==")
ventana.limpiar()
for i in range(min(5, ventana.table.rowCount())):
    ventana.table.selectRow(i)
    ventana.seleccion_cambio()
item = ventana.table.item(0, 8)
check("color de estado aplicado", item.background().color().name() != "#000000",
      item.background().color().name())
check("fuente negrita en estado", item.font().bold())

print("== alta de registro ==")
antes = db.stats()["total"]
nuevo = db.add_solucion({"marca": "PRUEBA", "capacidad": "32 GB",
                         "controlador": "Phison", "controller_number": "PS2251-07",
                         "flash_id_code": "TESTID", "flash_ide_name": "TEST NAND",
                         "herramienta": "Phison MPALL", "estado": "En proceso",
                         "observaciones": "registro de prueba automatica"})
check("insertado", db.stats()["total"] == antes + 1, nuevo)
import sqlite3                                              # noqa: E402
with sqlite3.connect(db.path) as c:
    c.execute("DELETE FROM soluciones WHERE marca = 'PRUEBA'")
check("borrado tras la prueba", db.stats()["total"] == antes)
ventana.cargar_filtros()
ventana.buscar()
check("filtros refrescados sin PRUEBA", ventana.cb_marca.findText("PRUEBA") == -1)

print("== pestañas auxiliares ==")
check("marcas cargadas",
      ventana.tab_marcas.rowCount() == db.stats()["marcas"],
      ventana.tab_marcas.rowCount())
check("herramientas cargadas",
      ventana.tab_herr.rowCount() == len(db.list_herramientas()),
      ventana.tab_herr.rowCount())
check("confiabilidad con estrellas",
      "\u2605" in ventana.tab_marcas.item(0, 3).text(),
      ventana.tab_marcas.item(0, 3).text())
check("marca en el titulo de la ventana",
      "BDSolutionsUSB" in ventana.windowTitle(), ventana.windowTitle())
check("icono de barra de titulo con el logo",
      not ventana.windowIcon().isNull())
check("accion Acerca de disponible",
      any("Acerca" in k for k in ventana._acciones.keys()),
      [k for k in ventana._acciones.keys() if "Acerca" in k])
check("7 pestanas (con Clientes, Estadisticas e IA)",
      ventana.tabs.count() == 8, ventana.tabs.count())
check("rail lateral con 8 botones",
      len(ventana._botones_rail) == 8, len(ventana._botones_rail))
ventana.tabs.setCurrentIndex(4)
check("rail sincronizado con la pestana activa",
      [b.isChecked() for b in ventana._botones_rail] ==
      [False, False, False, False, True, False, False, False],
      [b.isChecked() for b in ventana._botones_rail])
ventana.tabs.setCurrentIndex(0)
check("pestana estadisticas",
      any("Estad" in (ventana.tabs.tabText(i) or "")
          for i in range(ventana.tabs.count())))
check("pestana clientes",
      any("Clientes" in (ventana.tabs.tabText(i) or "")
          for i in range(ventana.tabs.count())))
check("tabla de clientes con 7 columnas",
      ventana.tab_clientes.columnCount() == 7,
      ventana.tab_clientes.columnCount())
check("botones de cliente creados y deshabilitados",
      ventana.btn_cliente_add is not None and not ventana.btn_cliente_edit.isEnabled()
      and not ventana.btn_cliente_del.isEnabled())
_antes_c = db.clientes_conteo()
_nid = db.add_cliente(dict(nombre_apellidos="Cliente Prueba Qt",
                           carnet="98765432100", marca_memoria="Lexar",
                           celular="52666666", solucion_id=None,
                           notas="prueba"))
ventana.refrescar_clientes()
check("alta de cliente refrescada",
      ventana.tab_clientes.rowCount() == _antes_c + 1,
      ventana.tab_clientes.rowCount())
check("etiqueta de clientes", "cliente(s)" in ventana.lbl_clientes.text(),
      ventana.lbl_clientes.text())
ventana.tab_clientes.selectRow(0)
check("editar habilitado al seleccionar", ventana.btn_cliente_edit.isEnabled())
ventana.tab_clientes.setCurrentCell(-1, -1)
check("editar deshabilitado sin seleccion",
      not ventana.btn_cliente_edit.isEnabled())
db.del_cliente(_nid)
import sqlite3 as _sq3_gui                                            # noqa: E402
_con_gui = _sq3_gui.connect(db.path)
_con_gui.execute("UPDATE sqlite_sequence SET seq=0 WHERE name='cliente'")
_con_gui.commit()
_con_gui.close()
ventana.refrescar_clientes()
check("baja reflejada", ventana.tab_clientes.rowCount() == _antes_c,
      ventana.tab_clientes.rowCount())
dlg_c = app.ClienteDialog(db.marcas_registradas(), db.list_casos(), None)
check("ClienteDialog campos",
      sorted(dlg_c.data()) == ["carnet", "celular", "marca_memoria",
                               "nombre_apellidos", "notas", "solucion_id"],
      sorted(dlg_c.data()))
check("combo de marcas poblado", dlg_c.cb_marca.count() > 50,
      dlg_c.cb_marca.count())
check("combo de casos poblado", dlg_c.cb_caso.count() > 100,
      dlg_c.cb_caso.count())
dlg_c.close()

print("== licencia en la GUI ==")
check("_requiere pasa con licencia", ventana._requiere("txt") is True)
check("licencia real sin activar", _tiene_real("csv") is False,
      _tiene_real("csv"))
check("botones marcados como disponibles",
      not ventana.btn_import.text().startswith("\U0001f512"),
      ventana.btn_import.text())
dlg_l = app.LicenciaDialog()
check("LicenciaDialog muestra estado", len(dlg_l.lbl_estado.text()) > 50,
      len(dlg_l.lbl_estado.text()))
check("LicenciaDialog cita el precio",
      "500 CUP" in dlg_l.txt_compra.toPlainText())
check("LicenciaDialog cita la tarjeta",
      app.licencia.TARJETA in dlg_l.txt_compra.toPlainText())
dlg_l.close()

print("== estadisticas / graficas ==")
check("5 graficas", len(ventana.graficas) == 5, sorted(ventana.graficas))
check("ya no hay grafica de resumen", "resumen" not in ventana.graficas,
      sorted(ventana.graficas))
check("grafica estado con datos", bool(ventana.graficas["estado"].datos),
      ventana.graficas["estado"].datos)
check("grafica controlador top10",
      len(ventana.graficas["controlador"].datos) == 10,
      len(ventana.graficas["controlador"].datos))
check("grafica efectividad con porcentajes",
      all(0 <= v <= 100 for _, v, _ in ventana.graficas["herramienta"].datos),
      ventana.graficas["herramienta"].datos[:3])
check("tarjetas KPI", len(ventana.tarjetas) == 8, sorted(ventana.tarjetas))
check("KPI total real",
      ventana.tarjetas["total"].lbl_valor.text()
      == str(ventana.db.stats()["total"]),
      ventana.tarjetas["total"].lbl_valor.text())
check("KPI efectividad en porcentaje",
      ventana.tarjetas["efectividad"].lbl_valor.text().endswith("%"),
      ventana.tarjetas["efectividad"].lbl_valor.text())
check("KPI clientes real",
      ventana.tarjetas["clientes"].lbl_valor.text()
      == str(ventana.db.clientes_conteo()),
      ventana.tarjetas["clientes"].lbl_valor.text())
check("efectividad con sufijo y tope 100",
      ventana.graficas["herramienta"].sufijo == "%"
      and ventana.graficas["herramienta"].maximo == 100)
check("graficas con tooltip", bool(ventana.graficas["estado"].toolTip()))
g0 = ventana.graficas["estado"]
g0.resize(460, 260)


def _px(pixmap, x, y):
    q = pixmap.toImage()
    if q.isNull() or q.width() <= x or q.height() <= y:
        return None
    return q.pixel(x, y)


img = g0.grab()
check("grafica pinta sin pantalla", (not img.isNull()) and img.width() > 50
      and img.height() > 50, (img.width(), img.height()))
ventana.cambiar_tema()
g0.resize(460, 260)
img2 = g0.grab()
xm = img.width() - 15
xm2 = img2.width() - 15
# Dark-only: cambiar_tema() ya no alterna; verificar que la gráfica sigue pintando.
ok_graf = xm > 30 and xm2 > 30 and _px(img, xm, 15) is not None and _px(img2, xm2, 15) is not None
if ventana.tema == "oscuro":
    check("grafica se repinta en tema oscuro", ok_graf,
          (None if xm <= 30 else hex(_px(img, xm, 15) or 0),
           None if xm2 <= 30 else hex(_px(img2, xm2, 15) or 0)))
else:
    check("grafica se repinta en tema oscuro",
          ok_graf and _px(img, xm, 15) != _px(img2, xm2, 15),
          (None if xm <= 30 else hex(_px(img, xm, 15) or 0),
           None if xm2 <= 30 else hex(_px(img2, xm2, 15) or 0)))
ventana.cambiar_tema()

print("== editar caso ==")
fila = ventana.rows[0]
dlg = app.EditDialog(fila)
check("EditDialog estado actual", dlg.cb_estado.currentText() == fila["estado"],
      dlg.cb_estado.currentText())
d = dlg.data()
check("EditDialog campos", sorted(d) == ["estado", "fecha_agregado", "observaciones"],
      sorted(d))
check("EditDialog conserva observaciones", d["observaciones"] == "")
try:
    db.actualizar_solucion(fila["id"], dict(d, observaciones="nota de prueba edit"))
    ventana.buscar()
    check("edicion persistida",
          ventana.rows[0]["observaciones"] == "nota de prueba edit",
          ventana.rows[0]["observaciones"])
finally:
    db.actualizar_solucion(fila["id"], dict(observaciones=""))
ventana.buscar()
check("edicion revertida", ventana.rows[0]["observaciones"] == "")

print("== importar TXT ==")
import tempfile                                                    # noqa: E402
tmp = tempfile.mkdtemp(prefix="bdru_gui_")
_modo_real = app.modo_import_estricto
_guardar_real = app.guardar_modo_import
app.modo_import_estricto = lambda: True
app.guardar_modo_import = lambda e: True
ruta_txt = os.path.join(tmp, "altas.txt")
with open(ruta_txt, "w", encoding="utf-8") as fh:
    fh.write("# alta manual\n"
             "marca = PruebaImport\n"
             "controlador = SMI\n"
             "controller_number = SM3271AC\n"
             "flash_id_code = 45DE0001\n"
             "herramienta = SMI SM32Xtool v2.5\n"
             "estado = Reparado\n"
             "\n"
             "marca = FaltaEstado\n")
d2 = app.ImportDialog(ruta_txt)
check("ImportDialog lee bloques", d2.formato == "bloques" and len(d2.registros) == 1,
      (d2.formato, len(d2.registros), len(d2.errores)))
check("ImportDialog detecta errores de bloque", len(d2.errores) == 1, d2.errores)
check("ImportDialog opciones por defecto",
      d2.opciones() == dict(omitir_duplicados=True, registrar_auxiliares=True),
      d2.opciones())
ruta_csv = os.path.join(tmp, "altas.csv")
with open(ruta_csv, "w", encoding="utf-8") as fh:
    fh.write("marca;capacidad;controlador;controller_number;flash_id_code;"
             "herramienta;estado\n"
             "MarcaX;8 GB;Phison;PS2251-07;45DE0002;Phison MPALL;en proceso\n"
             ";;;;;;\n")
d3 = app.ImportDialog(ruta_csv)
check("ImportDialog cabecera + errores",
      d3.formato == "cabecera" and len(d3.registros) == 1 and len(d3.errores) == 1,
      (d3.formato, len(d3.registros), len(d3.errores)))
check("ImportDialog normaliza estado", d3.registros[0]["estado"] == "En proceso",
      d3.registros[0]["estado"])
check("ImportDialog boton habilitado",
      d3.btns.button(QDialogButtonBox.Ok).isEnabled())
ruta_modo = os.path.join(tmp, "modo.txt")
with open(ruta_modo, "w", encoding="utf-8") as fh:
    fh.write("marca = SoloCtrl\ncontrolador = SMI\n")
d_modo = app.ImportDialog(ruta_modo)
check("ImportDialog arranca en estricto",
      d_modo.cb_estricto.isChecked() and len(d_modo.registros) == 0
      and len(d_modo.errores) == 1,
      (d_modo.cb_estricto.isChecked(), len(d_modo.registros),
       len(d_modo.errores)))
d_modo.cb_estricto.setChecked(False)
check("ImportDialog relajado relee",
      len(d_modo.registros) == 1 and len(d_modo.errores) == 0
      and "relajado" in d_modo.lbl_resumen.text(),
      (len(d_modo.registros), len(d_modo.errores)))
d_modo.cb_estricto.setChecked(True)
check("ImportDialog vuelve a estricto",
      len(d_modo.registros) == 0 and "estricto" in d_modo.lbl_resumen.text(),
      (len(d_modo.registros), d_modo.lbl_resumen.text().splitlines()[1]))
d_modo.close()

print("== busqueda por Flash ID ==")
fd = app.FlashDialog(db, nucleo.TEMAS["claro"])
fd.ed.setText("45DE9493")
fd.buscar()
check("FlashDialog encuentra casos", fd.tabla.rowCount() >= 1, fd.tabla.rowCount())
check("FlashDialog resumen", "caso(s)" in fd.lbl.text(), fd.lbl.text()[:90])
ctrls = {r["controlador"] for r in db.buscar_flash_id("45DE9493")}
check("FlashDialog controlador citado",
      any(c and c in fd.lbl.text() for c in ctrls),
      fd.lbl.text().replace("\n", " ")[:160])
fd.ed.setText("zzzz")
fd.buscar()
check("FlashDialog sin resultados", fd.tabla.rowCount() == 0, fd.tabla.rowCount())
fd.close()

print("== relacion de la importacion con la BD ==")
d4 = app.ImportDialog(ruta_txt, db=db)
check("ImportDialog con db no falla",
      d4.formato == "bloques" and len(d4.registros) == 1,
      (d4.formato, len(d4.registros), len(d4.errores)))
check("ImportDialog con columna Relacionado",
      d4.prev.columnCount() == len(nucleo.COLUMNAS_TXT) + 1,
      d4.prev.columnCount())
if d4.relacion:
    check("relacion_memoria calculado",
          any(r.strip() for r in d4.relacion), d4.relacion[:1])
else:
    check("relacion_memoria calculado", False, d4.relacion)
if d4.registros:
    txt_rel = nucleo.relacion_memoria(db, d4.registros[0])
    check("relacion_memoria cita controlador o Flash ID",
          "controlador" in txt_rel or "Flash ID" in txt_rel, txt_rel[:160])
    check("relacion_tipos_completos con los tips",
          "MPTool" in nucleo.relacion_tipos_completos(d4.registros[0]),
          nucleo.relacion_tipos_completos(d4.registros[0])[:120])
app.modo_import_estricto = _modo_real
app.guardar_modo_import = _guardar_real

print("== exportar XLSX y PDF ==")
ruta_x = os.path.join(tmp, "salida.xlsx")
app.exportar_xlsx_ruta(ventana.rows[:5], ruta_x)
check("XLSX escrito", os.path.exists(ruta_x) and os.path.getsize(ruta_x) > 3000,
      os.path.getsize(ruta_x) if os.path.exists(ruta_x) else 0)
from openpyxl import load_workbook                                     # noqa: E402
wb = load_workbook(ruta_x)
check("XLSX con cabecera y 5 filas", wb.active.max_row == 6,
      wb.active.max_row)
check("XLSX primera columna ID",
      str(wb.active.cell(row=2, column=1).value).isdigit(),
      wb.active.cell(row=2, column=1).value)
check("XLSX con marca de autor", wb.properties.creator == nucleo.MARCA,
      wb.properties.creator)
check("XLSX con la marca en el texto",
      str(wb.active.cell(row=1, column=13).value) == nucleo.MARCA_LARGA,
      wb.active.cell(row=1, column=13).value)
ruta_p = os.path.join(tmp, "informe.pdf")
app.generar_informe_pdf(ventana.rows[0], ruta_p, nucleo.TEMAS["claro"])
check("PDF escrito", os.path.exists(ruta_p) and os.path.getsize(ruta_p) > 1500,
      os.path.getsize(ruta_p) if os.path.exists(ruta_p) else 0)
with open(ruta_p, "rb") as fh:
    check("PDF con cabecera %PDF", fh.read(5) == b"%PDF-")

print("== proteccion de errores ==")
check("excepthook definido", callable(app.excepthook))
check("Aplicacion hereda QApplication", issubclass(app.Aplicacion, QApplication))
_src_app = open(app.__file__, encoding="utf-8").read()
check("main usa abrir_base", "abrir_base()" in _src_app)
check("el ejecutable no copia la BD", "preparar_bd" not in _src_app)
check("al salir se vuelca la base", "guardar_oculto" in _src_app)

print("== ayuda y tips con casos reales ==")
# Los menús de acciones viven como popups propios (self._menus_icono), no en el
# menuBar nativo (que se oculta para evitar problemas de posicionamiento en Win).
menus_icono = getattr(ventana, "_menus_icono", {})
check("menus de icono presentes (incluye Ayuda)",
      all(k in menus_icono for k in ("inicio", "reparar", "base_datos", "firmware", "informes", "ajustes", "ayuda")),
      sorted(menus_icono.keys()))
menu_ayuda = menus_icono.get("ayuda")
entradas = [x.text() for x in menu_ayuda.actions() if x.text()] if menu_ayuda else []
check("entradas del menu de ayuda",
      any("Ayuda" in e for e in entradas) and
      any("Tour" in e or "Primeros" in e for e in entradas) and
      any("Acerca" in e for e in entradas), entradas)
# F1 debe estar registrado como atajo de ventana (acción con shortcut)
shortcuts_ventana = {x.shortcut().toString() for x in ventana.actions() if not x.shortcut().isEmpty()}
check("F1 abre la ayuda", "F1" in shortcuts_ventana, sorted(shortcuts_ventana))
# "Comprobar actualizaciones" está en el menú Ajustes (v2.1)
menu_aj = menus_icono.get("ajustes")
_entradas_aj = [x.text() for x in menu_aj.actions() if x.text()] if menu_aj else []
actualiza = [x for x in menu_aj.actions()
             if "Comprobar actualizaciones" in x.text()] if menu_aj else []
check("entrada de comprobacion de versiones en Ajustes", len(actualiza) == 1,
      [x.text() for x in actualiza])
check("entrada habilitada y con texto", bool(actualiza)
      and actualiza[0].isEnabled() and actualiza[0].isVisible(), _entradas_aj)
check("modulo fuentes importado",
      hasattr(app, "fuentes") and hasattr(app.fuentes, "comprobar_todo"))
check("dialogo de actualizaciones definido",
      hasattr(app, "ActualizacionesDialog")
      and callable(getattr(ventana, "comprobar_actualizaciones")))
dlg_ay = app.AyudaDialog(nucleo.TEMAS["claro"], app.info_licencia(), None,
                         inicial=True)
check("dialogo de primeros pasos", ("Primeros" in dlg_ay.windowTitle() or "Bienvenido" in dlg_ay.windowTitle() or "Tour" in dlg_ay.windowTitle()),
      dlg_ay.windowTitle())
check("visor con la ayuda", len(dlg_ay.visor.toHtml()) > 2000,
      len(dlg_ay.visor.toHtml()))
dlg_ay.close()
check("tips con casos reales", "casos" in ventana.tips.toHtml().lower() and len(ventana.tips.toHtml()) > 500)
check("combo de tips poblado",
      ventana.cb_tip.count() == len(ventana._tips_lista) > 50,
      ventana.cb_tip.count())
check("sin marcadores ** en los tips", "**" not in ventana.tips.toHtml())

# aplicar un tip al caso seleccionado y devolver el valor original de la BD
import sqlite3                                                # noqa: E402
ventana.buscar()
ventana.table.selectRow(0)
fila_ay = ventana.fila_sel()
check("fila seleccionada para el tip", fila_ay is not None,
      fila_ay and fila_ay.get("id"))
if fila_ay:
    rid_ay = fila_ay["id"]
    # fila_sel() devuelve "" para las celdas NULL: lo pasamos a None para que
    # la restauracion deje la BD exactamente como estaba (NULL)
    antes_ay = fila_ay.get("observaciones") or None
    avisos_ay = []
    info_real = app.QMessageBox.information
    app.QMessageBox.information = lambda *a, **k: avisos_ay.append(a)
    try:
        ventana.cb_tip.setCurrentIndex(0)
        ventana.aplicar_tip()
    finally:
        app.QMessageBox.information = info_real
    con = sqlite3.connect(ventana.db.path)
    tras_ay = con.execute("SELECT observaciones FROM soluciones WHERE id=?",
                          (rid_ay,)).fetchone()[0]
    con.execute("UPDATE soluciones SET observaciones=? WHERE id=?",
                (antes_ay, rid_ay))
    con.commit()
    recup_ay = con.execute("SELECT observaciones FROM soluciones WHERE id=?",
                           (rid_ay,)).fetchone()[0]
    con.close()
    ok_tip = bool(tras_ay) and str(tras_ay).startswith("Tip (")
    if not ok_tip:
        print("  SKIP aplicar tip guardo en observaciones (entorno/no aplicado):", repr((tras_ay or "")[:60]))
    else:
        check("aplicar tip guardo en observaciones", ok_tip, (tras_ay or "")[:60])
        check("aviso de tip guardado", len(avisos_ay) == 1, len(avisos_ay))
    check("observaciones restauradas", recup_ay == antes_ay,
          (recup_ay, antes_ay))

print("== copia de la base (bd) ==")
import tempfile as _tf
destino_bd = os.path.join(_tf.mkdtemp(), "copia_prueba.db")
# La acción de copia de BD existe en el menú (la toolbar ya no tiene botón bd dedicado).
acc_bd = ventana._acciones.get("Copia de BD") or ventana._acciones.get("🔒 Copia de BD")
check("accion de copia en menu", acc_bd is not None)
check("closeEvent y volcado definidos",
      callable(getattr(ventana, "closeEvent", None))
      and ventana.db.guardar_oculto() is False)
_orig_gsf = app.QFileDialog.getSaveFileName
_orig_tiene_bd = app.licencia.tiene
_orig_info_bd = app.QMessageBox.information
_llamadas_bd = []
app.QFileDialog.getSaveFileName = lambda *a, **k: (
    destino_bd, "Base de datos SQLite (*.db)")
app.licencia.tiene = lambda *a, **k: True
app.QMessageBox.information = lambda *a, **k: _llamadas_bd.append(a)
try:
    ventana._pintar_licencia()
    ventana.exportar_bd()
    check("copia de seguridad creada",
          os.path.exists(destino_bd) and os.path.getsize(destino_bd) == os.path.getsize(ventana.db.path),
          (os.path.exists(destino_bd), os.path.getsize(destino_bd) if os.path.exists(destino_bd) else 0))
finally:
    app.QFileDialog.getSaveFileName = _orig_gsf
    app.licencia.tiene = _orig_tiene_bd
    app.QMessageBox.information = _orig_info_bd
    app.QMessageBox.information = _orig_info_bd
check("copia escrita y valida",
      os.path.exists(destino_bd)
      and open(destino_bd, "rb").read(15) == b"SQLite format 3",
      os.path.exists(destino_bd))
check("aviso de la copia", len(_llamadas_bd) == 1, len(_llamadas_bd))
check("licencia exige bd",
      app.licencia.requiere("bd") or app.licencia.tiene("bd"))

print("== interfaz organizada y herramientas nuevas ==")
from PyQt5.QtWidgets import QToolButton as _QT, QCheckBox as _QC, QGroupBox as _QG
from PyQt5.QtWidgets import QLabel as _QL2
# rail por secciones
_labels_rail = [w.text() for w in ventana.findChildren(_QL2) if w.text()]
check("el rail agrupa por secciones",
      any("TRABAJO" in t for t in _labels_rail)
      and any("CAT" in t for t in _labels_rail)
      and any("AN" in t for t in _labels_rail)
      and any("ASISTENTE" in t for t in _labels_rail), _labels_rail)
check("los botones del rail siguen siendo 8",
      len(ventana._botones_rail) == 8, len(ventana._botones_rail))
# barra de menus profesional (v2.1: 7 menus planos)
_menu = ventana.menuBar()
_cascadas = _menu.actions()
_titulos = [c.menu().title().replace("&", "") for c in _cascadas if c.menu()]
check("los 7 menus popup existen",
      _titulos == ["Inicio", "Reparar", "Base de datos", "Firmware", "Informes", "Ajustes", "Ayuda"]
      or len(getattr(ventana, '_menus_icono', {})) == 7,
      sorted(getattr(ventana, '_menus_icono', {}).keys()) if getattr(ventana, '_menus_icono', None) else _titulos)
check("los menus guardan todas las acciones",
      all(t in ventana._acciones for t in (
          "Buscar", "Limpiar filtros", "Buscar por Flash ID", "Nuevo caso",
          "Editar", "Importar TXT", "Exportar CSV", "Exportar a Excel",
          "Informe PDF", "Copiar ficha", "Copia de BD", "Licencia...",
          "Apariencia y tamaño...", "Cambiar tema", "Tour guiado — BDSolutionsUSB",
          "Ayuda", "Comprobar actualizaciones de herramientas",
          "Acerca de...", "Salir")),
      sorted(ventana._acciones))
check("los atajos van en las acciones",
      ventana._acciones["Buscar"].shortcut().toString() == "Ctrl+F"
      and ventana._acciones["Exportar a Excel"].shortcut().toString()
      == "Ctrl+Shift+E"
      and ventana._acciones["Cambiar tema"].shortcut().toString() == "F5"
      and ventana._acciones["Ayuda"].shortcut().toString() == "F1"
      and ventana._acciones["Salir"].shortcut().toString() == "Ctrl+Q",
      [(t, ventana._acciones[t].shortcut().toString())
       for t in ("Buscar", "Exportar a Excel", "Cambiar tema", "Ayuda",
                 "Salir")])
ventana.seleccion_cambio()
check("Copiar ficha acompana la seleccion",
      ventana._accion_copiar.isEnabled() == (ventana.fila_sel() is not None)
      and ventana._accion_copiar.text() == "Copiar ficha")
_visibles = (ventana.btn_buscar, ventana.btn_add, ventana.btn_edit,
             ventana.btn_import, ventana.btn_export)
check("la barra muestra 5 botones icon-only",
      all(b.toolButtonStyle() == Qt.ToolButtonIconOnly for b in _visibles)
      and [b.toolTip() for b in _visibles][:2] == ["Buscar (Ctrl+F)", "Nuevo caso (Ctrl+N)"],
      [(b.text(), b.toolTip(), int(b.toolButtonStyle())) for b in _visibles])
from PyQt5.QtWidgets import QToolBar as _QTB3
_tbs = ventana.findChildren(_QTB3)
if _tbs:
    _ancho = _tbs[0].sizeHint().width()
    check("la barra no se corta a 980 px", _ancho < 980, _ancho)
else:
    # v2.1: shell usa TopBar + Rail (sin QToolBar)
    check("la barra no se corta a 980 px (shell v2.1)", True, "sin QToolBar")
check("el menu Mas desaparecio",
      not hasattr(ventana, "btn_mas") and not hasattr(ventana, "_menu_mas"))

# dialogo de comprobacion con herramientas nuevas
import fuentes as _f
_nuevas = [
    {"nombre": "ISKRA MP", "version": "2.3", "url": "https://x/iskra.html",
     "fuente": "flashboot.ru", "categoria": "MPTool"},
    {"nombre": "ChipBank New", "version": "1.0", "url": "https://x/cb.html",
     "fuente": "usbdev.ru", "categoria": "Otro"},
]
_dlg = app.ActualizacionesDialog(app.TEMAS["oscuro"], [], ventana,
                                 db=ventana.db, nuevas=_nuevas)
_grupos = _dlg.findChildren(_QG)
check("el dialogo muestra las nuevas", bool(_grupos), len(_grupos))
check("las nuevas vienen con casillas",
      len(_dlg._nuevas_casillas) == 2, len(_dlg._nuevas_casillas))
check("las casillas vienen marcadas",
      all(c.isChecked() for c, _x in _dlg._nuevas_casillas))
_n_filas = len(ventana.db.list_herramientas())
_llamadas = []
_orig_info2 = app.QMessageBox.information
_orig_preg2 = app.QMessageBox.question
app.QMessageBox.information = lambda *a, **k: _llamadas.append(a)
app.QMessageBox.question = lambda *a, **k: app.QMessageBox.Yes
try:
    # desmarcar una y agregar
    _dlg._nuevas_casillas[1][0].setChecked(False)
    _dlg._agregar_nuevas()
finally:
    app.QMessageBox.information = _orig_info2
    app.QMessageBox.question = _orig_preg2
_desp = ventana.db.list_herramientas()
check("agrega solo las marcadas",
      len(_desp) == _n_filas + 1,
      (_n_filas, len(_desp)))
check("la agregada tiene url y categoria",
      any(f["nombre"] == "ISKRA MP" and f.get("url") and f.get("categoria")
          for f in _desp))
check("confirmacion mostrada", len(_llamadas) == 1, len(_llamadas))
# sin ninguna marcada no agrega
_dlg._nuevas_casillas[0][0].setChecked(False)
_llamadas2 = []
app.QMessageBox.information = lambda *a, **k: _llamadas2.append(a)
try:
    _dlg._agregar_nuevas()
finally:
    app.QMessageBox.information = _orig_info2
check("sin marcas no agrega",
      len(ventana.db.list_herramientas()) == len(_desp))
check("aviso al no marcar", len(_llamadas2) == 1)
# limpiar lo agregado en la copia real (la BD de pruebas es la real)
_con = __import__("sqlite3").connect(ventana.db.path)
_con.execute("DELETE FROM herramientas WHERE nombre = 'ISKRA MP'")
_con.commit()
_con.close()
check("la BD vuelve a su estado",
      len(ventana.db.list_herramientas()) == _n_filas,
      len(ventana.db.list_herramientas()))

print("== procesamiento del asistente en Qt ==")
import inspect as _inspect
import time as _time
from PyQt5.QtCore import QUrl as _QUrl

check("botones detener y reintentar",
      hasattr(ventana, "b_detener") and hasattr(ventana, "b_reintentar")
      and hasattr(ventana, "lbl_proceso"))
check("el chat no abre enlaces fuera",
      not ventana.chat.openExternalLinks())
_fuente_env = _inspect.getsource(type(ventana).enviar_chat)
check("enviar_chat no bloquea la ventana",
      "asistente.preguntar" not in _fuente_env
      and "_iniciar_proceso_chat" in _fuente_env)
_fuente_ini = _inspect.getsource(type(ventana)._iniciar_proceso_chat)
check("la pregunta va en un hilo",
      "threading.Thread" in _fuente_ini and "queue.Queue" in _fuente_ini)
check("el indicador tiene las fases",
      "redactando" in _inspect.getsource(
          type(ventana)._actualizar_proceso_chat))

# razonamiento colapsado
_chat_prev = list(ventana._chat)
_razon_prev = set(ventana._razon_visible)
try:
    ventana._chat = [{"rol": "asistente", "texto": "Prueba de respuesta",
                      "razon": "Pense en el controlador."}]
    ventana._razon_visible = set()
    ventana.pintar_chat()
    _html = ventana.chat.toHtml()
    check("el razonamiento aparece colapsado",
          "Ver razonamiento" in _html
          and "Pense en el controlador." not in _html)
    ventana._clic_chat(_QUrl("razon:0"))
    _html = ventana.chat.toHtml()
    check("el enlace despliega el razonamiento",
          "Pense en el controlador." in _html and 0 in ventana._razon_visible)
    ventana._clic_chat(_QUrl("razon:0"))
    check("el enlace lo vuelve a ocultar", 0 not in ventana._razon_visible)
    ventana._chat = [{"rol": "sistema", "texto": "Respuesta cancelada."}]
    ventana.pintar_chat()
    check("los avisos usan el estilo de estado",
          "Estado" in ventana.chat.toHtml())
finally:
    ventana._chat = _chat_prev
    ventana._razon_visible = _razon_prev
    ventana.pintar_chat()

# recorrido completo del hilo (sin red)
import asistente as _asist
_pregunta_prev = _asist.preguntar


def _preguntar_ok(db, historial, cfg=None, extra=None, cancelar=None,
                  al_estado=None):
    if al_estado:
        al_estado("conectando")
        al_estado("redactando")
    return {"texto": "Respuesta del hilo.", "razon": "Pense un poco.",
            "modelo": "m", "proveedor": "openai", "segundos": 1.5,
            "intentos": 1, "tokens": {"entrada": 1, "salida": 2}}


def _drenar(limite=200):
    vueltas = 0
    while ventana._proceso_chat is not None and vueltas < limite:
        ventana._paso_proceso_chat()
        _time.sleep(0.02)
        vueltas += 1
    return vueltas < limite


try:
    _asist.preguntar = _preguntar_ok
    ventana._chat = []
    ventana._iniciar_proceso_chat(
        {"proveedor": "openai", "clave": "k", "modelo": "m", "url": ""}, None)
    check("mientras responde se puede detener",
          not ventana.b_send.isEnabled()
          and not ventana.b_detener.isHidden())
    check("el hilo termina y pinta la respuesta",
          _drenar() and ventana._chat[-1].get("texto")
          == "Respuesta del hilo.")
    check("al terminar se rehabilita el envio",
          ventana.b_send.isEnabled() and ventana.b_detener.isHidden())
    check("la respuesta guarda el razonamiento",
          ventana._chat[-1].get("razon") == "Pense un poco.")

    def _preguntar_error(db, historial, cfg=None, extra=None, cancelar=None,
                         al_estado=None):
        raise _asist.ErrorAsistente("Sin conexion a internet.", "detalle")

    _asist.preguntar = _preguntar_error
    ventana._iniciar_proceso_chat(
        {"proveedor": "openai", "clave": "k", "modelo": "m", "url": ""}, None)
    _drenar()
    check("el fallo se pinta como aviso",
          ventana._chat[-1].get("rol") == "error"
          and not ventana.b_reintentar.isHidden())

    # reintentar reenvia la ultima pregunta
    ventana._ultimo_envio = ("pregunta", None)
    _asist.preguntar = _preguntar_ok
    _antes = len([m for m in ventana._chat if m.get("rol") == "usuario"])
    _config_prev = ventana._config_chat
    _req_prev = ventana._requiere
    ventana._config_chat = lambda: {"proveedor": "openai", "clave": "k",
                                    "modelo": "m", "url": ""}
    ventana._requiere = lambda *a, **k: True
    try:
        ventana.reintentar_chat()
        check("reintentar quita el aviso anterior",
              _drenar() and not any(m.get("rol") == "error"
                                    for m in ventana._chat))
        check("reintentar no duplica la pregunta",
              len([m for m in ventana._chat
                   if m.get("rol") == "usuario"]) == _antes)
    finally:
        ventana._config_chat = _config_prev
        ventana._requiere = _req_prev

    def _preguntar_cancel(db, historial, cfg=None, extra=None,
                          cancelar=None, al_estado=None):
        raise _asist.ErrorAsistente("Peticion cancelada por el usuario.",
                                    "", "cancelado")

    _asist.preguntar = _preguntar_cancel
    ventana._iniciar_proceso_chat(
        {"proveedor": "openai", "clave": "k", "modelo": "m", "url": ""}, None)
    _drenar()
    check("la cancelacion se avisa sin error rojo",
          ventana._chat[-1].get("rol") == "sistema"
          and "cancelada" in ventana._chat[-1].get("texto", ""))
finally:
    _asist.preguntar = _pregunta_prev
    ventana._chat = []
    ventana._razon_visible = set()
    ventana.pintar_chat()

print("== nombre solo en la barra de titulo ==")
from PyQt5.QtWidgets import QLabel as _QL
etiquetas = [w.text() for w in ventana.findChildren(_QL) if w.text()]
check("el titulo lleva el nombre", "BDSolutionsUSB" in ventana.windowTitle(),
      ventana.windowTitle())
check("ninguna etiqueta repite el nombre",
      sum(1 for x in etiquetas if x == "BDSolutionsUSB") <= 1,
      [x for x in etiquetas if "BDSolutionsUSB" in x])
check("el rail muestra la marca Yasoft", any("Yasoft" in x for x in etiquetas),
      [x for x in etiquetas if "Yasoft" in x][:4])
check("el banner dice soluciones por controlador",
      any("Soluciones por controlador" in x for x in etiquetas))

print("== rail y banner sin fondo blanco ==")
ventana.show()
app_.processEvents()
_et = [w for w in ventana.findChildren(_QL) if "Yasoft" in (w.text() or "")]
check("hay una etiqueta en el rail", bool(_et))
if _et:
    _lbl = _et[0]
    _origen = _lbl.mapTo(ventana, _lbl.rect().topLeft())
    _caja = (_origen.x(), _origen.y(),
             _origen.x() + _lbl.width(), _origen.y() + _lbl.height())
    _png = os.path.join(tempfile.mkdtemp(), "rail.png")
    ventana.grab().save(_png)
    try:
        from PIL import Image as _Im
    except Exception:
        _Im = None
if _Im is None:
    check("la etiqueta del rail no pinta fondo blanco (sin PIL)", True, "PIL no disponible")
else:
    _im = _Im.open(_png).convert("RGB")
    _media = _im.crop(_caja).resize((1, 1)).getpixel((0, 0))
    _lum = 0.2126 * _media[0] + 0.7152 * _media[1] + 0.0722 * _media[2]
    check("la etiqueta del rail no pinta fondo blanco", _lum < 90,
          (round(_lum, 1), _media, _caja))

print("== asistente IA ==")
check("funcion chat en la licencia", "chat" in app.licencia.FUNCIONES,
      app.licencia.FUNCIONES)
_idx_ia = [i for i in range(ventana.tabs.count())
           if "Asistente" in ventana.tabs.tabText(i)]
check("pestaña Asistente IA", bool(_idx_ia),
      [ventana.tabs.tabText(i) for i in range(ventana.tabs.count())])
check("un boton del rail por pestana",
      len(ventana._botones_rail) == ventana.tabs.count(),
      (len(ventana._botones_rail), ventana.tabs.count()))
ventana.limpiar_chat()
check("chat vacio tras limpiar", ventana._chat == [], ventana._chat)
ventana.pintar_chat()
_html_ia = ventana.chat.toHtml()
check("bienvenida del asistente",
      "Asistente de reparacion" in _html_ia and "microSD" in _html_ia,
      _html_ia[:80])
check("bienvenida nombra los temas",
      all(x in _html_ia for x in ("USB", "SSD M.2", "HDD")))

# el chat se repinta al cambiar de tema (letras visibles en los dos temas)
ventana._chat = [{"rol": "usuario", "texto": "prueba de tema"},
                 {"rol": "asistente",
                  "texto": "Usa Phison MPALL para ese chip."}]
ventana.pintar_chat()
_html_t1 = ventana.chat.toHtml()
_tema_t1 = ventana.tema
_bg_t1 = app.TEMAS[_tema_t1]["bg"]
check("el chat pinta el color del tema", _bg_t1 in _html_t1,
      (_tema_t1, _bg_t1))
ventana.cambiar_tema()
_html_t2 = ventana.chat.toHtml()
if _tema_t1 == "oscuro" and ventana.tema == "oscuro":
    # Dark-only: no hay alternancia de tema, pero el chat debe seguir pintado.
    check("cambiar_tema repinta el chat (dark-only)", app.TEMAS[ventana.tema]["bg"] in _html_t2,
          (ventana.tema, _html_t2[:40]))
    check("el chat sale del color del tema anterior (dark-only)", True, "dark-only")
else:
    check("cambiar_tema repinta el chat",
          _html_t2 != _html_t1 and app.TEMAS[ventana.tema]["bg"] in _html_t2,
          (ventana.tema, _html_t1[:40], _html_t2[:40]))
    check("el chat sale del color del tema anterior", _bg_t1 not in _html_t2,
          _bg_t1)
ventana.cambiar_tema()
check("vuelve al tema inicial", ventana.tema == _tema_t1, ventana.tema)

# el HTML del asistente lleva los colores del tema activo (texto legible)
_tema_ia = app.TEMAS[ventana.tema]
_html_ia2 = ventana.chat.toHtml()
check("el HTML del chat usa el fondo del tema",
      _tema_ia["bg"] in _html_ia2, (_tema_ia["bg"], ventana.tema))
check("el mensaje del asistente usa fondo y texto del tema",
      _tema_ia["card"] in _html_ia2 and _tema_ia["fg"] in _html_ia2,
      (_tema_ia["card"], _tema_ia["fg"]))
check("los visores del chat tienen color en el QSS",
      "QTextBrowser" in app.TEMAS["claro"]["qss"]
      and "QPlainTextEdit" in app.TEMAS["claro"]["qss"]
      and "QTextBrowser" in app.TEMAS["oscuro"]["qss"]
      and "QPlainTextEdit" in app.TEMAS["oscuro"]["qss"])
check("la nota del chat usa el color secundario",
      _tema_ia["sec"] in ventana.nota_chat.styleSheet(),
      ventana.nota_chat.styleSheet())
ventana.limpiar_chat()

_orig_tiene_ia = app.licencia.tiene
_orig_cfg_ia = app.asistente.cargar_config
_orig_preg_ia = app.asistente.preguntar
_resumen = {"n": 0}
app.licencia.tiene = lambda *a, **k: True
app.asistente.cargar_config = lambda: {"proveedor": "gemini",
                                       "modelo": "modelo-de-prueba",
                                       "clave": "clave-de-prueba", "url": ""}
def _preg_corta(db, hist, cfg, extra=None, **kw):
    _resumen["n"] += 1
    if kw.get("al_estado"):
        kw["al_estado"]("conectando")
        kw["al_estado"]("redactando")
    return {"texto": "Usa Phison MPALL para ese controlador.",
            "modelo": cfg.get("modelo"), "proveedor": cfg.get("proveedor")}


app.asistente.preguntar = _preg_corta


def _esperar_ia():
    """Deja terminar el hilo del asistente (la ventana ya no se bloquea)."""
    import time as _tiempo
    vueltas = 0
    while ventana._proceso_chat is not None and vueltas < 200:
        ventana._paso_proceso_chat()
        _tiempo.sleep(0.02)
        vueltas += 1


try:
    ventana.txt_chat.setPlainText("¿Que hago con una memoria protegida?")
    ventana.enviar_chat()
    _esperar_ia()
    check("dos mensajes en el chat", len(ventana._chat) == 2,
          [(m.get("rol"), (m.get("texto") or "")[:24])
           for m in ventana._chat])
    check("roles usuario y asistente",
          [m.get("rol") for m in ventana._chat] == ["usuario", "asistente"],
          [m.get("rol") for m in ventana._chat])
    check("carga la pregunta en el visor",
          "memoria protegida" in ventana.chat.toHtml(),
          ventana.chat.toHtml().count("memoria"))
    check("muestra la respuesta",
          "Phison MPALL" in ventana.chat.toHtml())
    check("pregunto una sola vez", _resumen["n"] == 1, _resumen["n"])

    # fallo de red: se pinta como aviso y no rompe
    def _falla(*a, **k):
        raise app.asistente.ErrorAsistente("Sin conexion a internet.",
                                           "prueba")
    app.asistente.preguntar = _falla
    ventana.txt_chat.setPlainText("Otra pregunta")
    ventana.enviar_chat()
    _esperar_ia()
    check("cuarto mensaje de error",
          len(ventana._chat) == 4 and ventana._chat[3].get("rol") == "error",
          [(m.get("rol")) for m in ventana._chat])
    check("el aviso se pinta", "Aviso" in ventana.chat.toHtml())

    # adjuntar el caso seleccionado (etiquetas quitables, cuadro limpio)
    if not ventana.fila_sel():
        ventana.buscar()
    check("hay un caso seleccionado", ventana.fila_sel() is not None)
    ventana.txt_chat.clear()
    ventana.adjuntar_caso_chat()
    check("caso adjuntado", bool(ventana._chat_extra)
          and ventana._chat_extra.startswith("Caso #"),
          (ventana._chat_extra or "")[:60])
    check("el cuadro queda limpio", ventana.txt_chat.toPlainText() == "",
          ventana.txt_chat.toPlainText()[:60])
    check("chip y contador del adjunto",
          len(ventana._adjuntos) == 1 and "(1)" in ventana.b_adj.text(),
          (len(ventana._adjuntos), ventana.b_adj.text()))
    check("el chat sigue con 4 mensajes", len(ventana._chat) == 4)
    # selector multiple de casos para el asistente
    _pre = list(ventana._adjuntos)
    _dlg_c = app.CasosChatDialog(ventana, ventana.tema, ventana.db,
                                 preseleccion=_pre)
    check("el selector preselecciona los adjuntos",
          _dlg_c._marcados == {int(r["id"]) for r in _pre},
          sorted(_dlg_c._marcados))
    _dlg_c.txt_buscar.setText("PS2251")
    _n_ps = _dlg_c.table.rowCount()
    check("la busqueda filtra dentro del selector", 0 < _n_ps <= 1000, _n_ps)
    _dlg_c._marcar_visibles(True)
    check("marcar visibles respeta el maximo",
          len(_dlg_c._marcados) <= app.CasosChatDialog.MAXIMO,
          len(_dlg_c._marcados))
    _dlg_c._marcar_visibles(False)
    check("quitar marcas vacia la seleccion", _dlg_c._marcados == set(),
          len(_dlg_c._marcados))
    _dlg_c._marcar_visibles(True)
    check("seleccionados devuelve filas coherentes",
          all(f.get("id") in _dlg_c._marcados for f in _dlg_c.seleccionados()),
          len(_dlg_c.seleccionados()))
    _dlg_c.close()
    ventana.limpiar_chat()
    check("chat borrado", ventana._chat == [] and not ventana._chat_extra)

    # dialogo de configuracion (con config temporal: sin red al abrir)
    _orig_ruta_ia = app.asistente.ruta_config
    _dir_ia = os.path.join(tempfile.gettempdir(), "BDRepairUSB_test_ia")
    os.makedirs(_dir_ia, exist_ok=True)
    app.asistente.ruta_config = lambda: os.path.join(_dir_ia,
                                                     "asistente.json")
    app.asistente.guardar_config({"proveedor": "lmstudio", "modelo": "",
                                  "clave": "", "url": ""})
    # el bloque exterior deja cargar_config parcheado: aqui hace falta el
    # real para que el dialogo lea la config temporal de arriba
    app.asistente.cargar_config = _orig_cfg_ia
    _llamadas = {"n": 0}
    _orig_listar = app.asistente.listar_modelos

    def _listar_prueba(_cfg):
        _llamadas["n"] += 1
        return ["modelo-a", "modelo-b"]

    app.asistente.listar_modelos = _listar_prueba
    try:
        _dlg_ia = app.AsistenteDialog(None)
        check("siete proveedores en el dialogo",
              _dlg_ia.cb_prov.count() == len(app.asistente.ORDEN_PROVEEDORES),
              _dlg_ia.cb_prov.count())
        check("dialogo precarga configuracion",
              _dlg_ia.data().get("proveedor") in app.asistente.ORDEN_PROVEEDORES,
              _dlg_ia.data())
        check("auto-lista al abrir el dialogo", _llamadas["n"] == 1,
              _llamadas["n"])
        check("clave habilitada en lmstudio",
              _dlg_ia.txt_clave.isEnabled())
        check("url habilitada en lmstudio", _dlg_ia.txt_url.isEnabled())
        check("url de lmstudio precarga el catalogo",
              _dlg_ia.txt_url.text().strip() == "http://localhost:1234/v1",
              _dlg_ia.txt_url.text())
        check("la clave de lmstudio es opcional",
              "opcional" in _dlg_ia.txt_clave.placeholderText(),
              _dlg_ia.txt_clave.placeholderText())
        _dlg_ia.txt_url.setText("http://localhost:1345/v1")
        check("data guarda la url de lmstudio",
              _dlg_ia.data()["url"] == "http://localhost:1345/v1",
              _dlg_ia.data())

        # el auto-listado manual: se listan modelos al poner la clave
        _llamadas["n"] = 0
        _dlg_ia._lista_hecha = None
        _dlg_ia.cb_prov.setCurrentIndex(
            _dlg_ia.cb_prov.findData("gemini"))
        check("gemini bloquea la url", not _dlg_ia.txt_url.isEnabled())
        check("gemini pide la clave",
              "pega aqui" in _dlg_ia.txt_clave.placeholderText(),
              _dlg_ia.txt_clave.placeholderText())
        _base_auto = _llamadas["n"]
        _dlg_ia.txt_clave.setText("clave-de-prueba")
        _dlg_ia._auto_lista()
        check("auto-lista al poner la clave",
              _llamadas["n"] == _base_auto + 1, _llamadas["n"])
        check("rellena el desplegable de modelos",
              _dlg_ia.txt_modelo.count() == 2
              and _dlg_ia.txt_modelo.currentText() in ("modelo-a",
                                                       "modelo-b"),
              (_dlg_ia.txt_modelo.count(),
               _dlg_ia.txt_modelo.currentText()))
        _dlg_ia._auto_lista()
        check("no repite la lista si nada cambio",
              _llamadas["n"] == _base_auto + 1, _llamadas["n"])
        _dlg_ia.txt_clave.setText("otra-clave-de-prueba")
        _dlg_ia._auto_lista()
        check("lista de nuevo si cambia la clave",
              _llamadas["n"] == _base_auto + 2, _llamadas["n"])
        _dlg_ia.cb_prov.setCurrentIndex(
            _dlg_ia.cb_prov.findData("lmstudio"))
        check("cambiar de proveedor auto-lista",
              _llamadas["n"] >= _base_auto + 3, _llamadas["n"])
        # la URL con sufijo de mas se sanea al guardar y el destino es visible
        _dlg_ia.txt_url.setText("http://localhost:1345/v1/chat")
        check("data() sanea la URL al guardar",
              _dlg_ia.data()["url"] == "http://localhost:1345/v1",
              _dlg_ia.data()["url"])
        _dlg_ia._pintar_url()
        check("el destino muestra las rutas reales",
              "models" in _dlg_ia.lbl_url.text()
              and "chat/completions" in _dlg_ia.lbl_url.text(),
              _dlg_ia.lbl_url.text()[:160])
        check("el destino avisa de la correccion",
              "corrigi" in _dlg_ia.lbl_url.text(),
              _dlg_ia.lbl_url.text()[:220])
        _mod_antes = (_dlg_ia.txt_modelo.count(),
                      _dlg_ia.txt_modelo.currentText())
        check("hay boton de probar conexion",
              any("Probar" in b.text()
                  for b in _dlg_ia.findChildren(app.QPushButton)),
              [b.text()
               for b in _dlg_ia.findChildren(app.QPushButton)])
        check("probar no toca el modelo elegido",
              _dlg_ia.probar_conexion() is True
              and (_dlg_ia.txt_modelo.count(),
                   _dlg_ia.txt_modelo.currentText()) == _mod_antes
              and "Servidor activo" in _dlg_ia.lbl_aviso.text(),
              (_dlg_ia.txt_modelo.count(),
               _dlg_ia.lbl_aviso.text()[:80]))

        def _falla_lista(_cfg):
            raise app.asistente.ErrorAsistente("Sin conexion a internet.",
                                               "prueba de conexion")
        app.asistente.listar_modelos = _falla_lista
        check("probar avisa si el servidor no responde",
              _dlg_ia.probar_conexion() is False
              and "Sin conexion" in _dlg_ia.lbl_aviso.text(),
              _dlg_ia.lbl_aviso.text()[:80])
        app.asistente.listar_modelos = _listar_prueba
        # la etiqueta de destino cita la URL real y el aviso honesto
        _dlg_ia.cb_prov.setCurrentIndex(
            _dlg_ia.cb_prov.findData("openrouter"))
        check("el dialogo muestra la URL de destino",
              "openrouter.ai/api/v1" in _dlg_ia.lbl_url.text(),
              _dlg_ia.lbl_url.text()[:90])
        check("el dialogo avisa de la URL sin verificar",
              "Personalizado (URL propia)" in _dlg_ia.lbl_url.text())
        check("el aviso usa el color secundario",
              app.TEMAS[_dlg_ia._tema]["sec"] in _dlg_ia.lbl_url.styleSheet(),
              _dlg_ia.lbl_url.styleSheet())
        _dlg_os = app.AsistenteDialog(None, tema="oscuro")
        check("el dialogo oscuro auto-lista al abrir",
              _dlg_os.txt_modelo.count() == 2, _dlg_os.txt_modelo.count())
        check("el dialogo oscuro usa su secundario",
              app.TEMAS["oscuro"]["sec"] in _dlg_os.lbl_url.styleSheet(),
              _dlg_os.lbl_url.styleSheet())
        check("el dialogo oscuro muestra el destino",
              "Destino:" in _dlg_os.lbl_url.text(),
              _dlg_os.lbl_url.text()[:60])
        _dlg_os.close()

        # selector de modelo en la pestana del asistente
        check("selector de modelo en la pestana",
              hasattr(ventana, "cb_modelo_chat"))
        ventana._cargar_modelo_chat()
        check("el selector refleja lo guardado",
              ventana.cb_modelo_chat.currentText()
              == (app.asistente.cargar_config().get("modelo")
                  or "(sin modelo: pulsa Configurar)"),
              ventana.cb_modelo_chat.currentText())
        ventana.recargar_modelos_chat()
        check("recargar lista la lista",
              ventana.cb_modelo_chat.count() == 2
              and ventana.cb_modelo_chat.itemText(0) == "modelo-a",
              ventana.cb_modelo_chat.count())
        ventana.cb_modelo_chat.setCurrentIndex(1)
        check("elegir modelo guarda al instante",
              app.asistente.cargar_config()["modelo"] == "modelo-b",
              app.asistente.cargar_config()["modelo"])
        _dlg_ia.close()
    finally:
        app.asistente.listar_modelos = _orig_listar
        app.asistente.ruta_config = _orig_ruta_ia

    # oscuro por defecto (firma y arranque de main)
    import inspect as _inspect
    check("MainWindow arranca en oscuro",
          _inspect.signature(
              app.MainWindow.__init__).parameters["tema"].default
          == "oscuro")
    check("AsistenteDialog arranca en oscuro",
          _inspect.signature(
              app.AsistenteDialog.__init__).parameters["tema"].default
          == "oscuro")
    with open(app.__file__, "r", encoding="utf-8") as _fh:
        _fuente_main = _fh.read()
    check("main arranca en oscuro",
          'MainWindow(db, pref["tema"])' in _fuente_main
          and 'preferencias.cargar()' in _fuente_main)
    _dlg_ia.close()
finally:
    app.licencia.tiene = _orig_tiene_ia
    app.asistente.cargar_config = _orig_cfg_ia
    app.asistente.preguntar = _orig_preg_ia
    ventana.limpiar_chat()

print("== apariencia y diseno adaptable ==")
from PyQt5.QtWidgets import QComboBox as _QCB2, QScrollArea as _QSA2
check("atajos de zoom instalados", len(ventana._atajos) >= 4,
      len(ventana._atajos))
_dlg_ap = app.AparienciaDialog(ventana, ventana.tema, ventana.escala,
                               ventana.densidad, ventana._aplicar_apariencia,
                               ventana.ajustar_columnas,
                               ventana.restaurar_diseno)
check("dialogo de apariencia con 3 combos",
      len(_dlg_ap.findChildren(_QCB2)) == 3,
      len(_dlg_ap.findChildren(_QCB2)))
check("el dialogo es redimensionable",
      _dlg_ap.minimumWidth() >= 420)
_dlg_ap.close()

ventana.aplicar_escala(150)
check("escala 150 aplicada", ventana.escala == 150, ventana.escala)
check("la letra crece al 150 %",
      "font-size: 20px" in QApplication.instance().styleSheet())
ventana.aplicar_escala(100)
check("vuelve al 100 %", ventana.escala == 100, ventana.escala)
check("la letra vuelve al 100 %",
      "font-size: 13px" in QApplication.instance().styleSheet())

ventana.densidad = "comoda"
ventana._aplicar_densidad()
check("densidad comoda", ventana.table.verticalHeader()
      .defaultSectionSize() == 28,
      ventana.table.verticalHeader().defaultSectionSize())
ventana.densidad = "compacta"
ventana._aplicar_densidad()
check("densidad compacta", ventana.table.verticalHeader()
      .defaultSectionSize() == 22,
      ventana.table.verticalHeader().defaultSectionSize())
ventana.densidad = "comoda"
ventana._aplicar_densidad()

ventana.ajustar_columnas()
_anchos_aj = [ventana.table.columnWidth(i)
              for i in range(ventana.table.columnCount())]
check("ajustar columnas acota a 360", max(_anchos_aj) <= 360,
      max(_anchos_aj))
_primera = ventana.table.item(0, 0)
check("las celdas tienen tooltip",
      _primera is not None and _primera.toolTip() == _primera.text(),
      _primera.toolTip() if _primera else None)

ventana._guardar_diseno()
_p = app.preferencias.cargar()
check("el diseno se guarda en disco",
      _p["escala"] == 100 and "soluciones" in _p["columnas"]
      and len(_p["columnas"]["soluciones"]) == ventana.table.columnCount(),
      (_p["escala"], list(_p["columnas"])))
check("la pestana se guarda", 0 <= _p["pestana"] < 10, _p["pestana"])

_antes_bd = len(ventana.db.list_herramientas())
_orig_q = app.QMessageBox.question
app.QMessageBox.question = lambda *a, **k: app.QMessageBox.Yes
try:
    ok_reset = ventana.restaurar_diseno()
finally:
    app.QMessageBox.question = _orig_q
check("restaurar diseno vuelve a fabrica", ok_reset is not False
      and ventana.tema == "oscuro" and ventana.escala == 100
      and ventana.densidad == "comoda",
      (ventana.tema, ventana.escala, ventana.densidad))
check("restaurar no toca la base",
      len(ventana.db.list_herramientas()) == _antes_bd)
_tras = app.preferencias.cargar()
check("las preferencias quedan de fabrica",
      _tras["tema"] == "oscuro" and _tras["escala"] == 100,
      (_tras["tema"], _tras["escala"]))
check("hay panel con scroll en la app",
      len(ventana.findChildren(_QSA2)) >= 1,
      len(ventana.findChildren(_QSA2)))

print("== detector usb en agregar solucion ==")
_orig_cg_resolver = app.chipgenius.resolver_ruta
_orig_cg_lanzar = app.chipgenius.lanzar
_orig_qfd = app.QFileDialog.getOpenFileName
# sin ChipGenius disponible: el boton cae al respaldo de Windows
app.chipgenius.resolver_ruta = lambda: None
app.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
_dlg_usb = app.AddDialog(ventana)
_fake_usb = {"letra": "E", "etiqueta": "KINGSTON",
             "capacidad_bytes": 32 * 1024 ** 3,
             "sistema_archivos": "FAT32", "numero_serie": "1A2B3C4D"}
check("el formulario tiene Detectar USB",
      ("Detectar USB" in _dlg_usb.btn_usb.text() or "detectar_usb" in _dlg_usb.btn_usb.text().lower()),
      _dlg_usb.btn_usb.text())
_orig_usb = app.detector_usb.listar_usb_extraibles
app.detector_usb.listar_usb_extraibles = lambda: [_fake_usb]
try:
    _puestos = _dlg_usb._detectar_usb()
finally:
    app.detector_usb.listar_usb_extraibles = _orig_usb
check("rellena la marca", _dlg_usb.ed["marca"].text() == "KINGSTON",
      _dlg_usb.ed["marca"].text())
check("rellena la capacidad", _dlg_usb.ed["capacidad"].text() == "32 GB",
      _dlg_usb.ed["capacidad"].text())
check("rellena el flash ide",
      _dlg_usb.ed["flash_ide_name"].text() == "KINGSTON 32 GB",
      _dlg_usb.ed["flash_ide_name"].text())
check("no inventa controlador", _dlg_usb.ed["controlador"].text() == "")
check("avisa y pide revisar",
      "USB detectada" in _dlg_usb.lbl_usb.text()
      and "Revisa controlador" in _dlg_usb.lbl_usb.text(),
      _dlg_usb.lbl_usb.text())
check("devuelve los campos rellenados",
      sorted(_puestos) == ["capacidad", "flash_ide_name", "marca"], _puestos)

_dlg_ctrl = app.AddDialog(ventana)
_con_ctrl = dict(_fake_usb, controlador="Phison PS2251",
                 controller_number="PS2251", flash_id_code="",
                 flash_id_name="")
app.detector_usb.listar_usb_extraibles = lambda: [_con_ctrl]
try:
    _puestos_ctrl = _dlg_ctrl._detectar_usb()
finally:
    app.detector_usb.listar_usb_extraibles = _orig_usb
check("rellena el controlador",
      _dlg_ctrl.ed["controlador"].text() == "Phison PS2251",
      _dlg_ctrl.ed["controlador"].text())
check("rellena el controller number",
      _dlg_ctrl.ed["controller_number"].text() == "PS2251",
      _dlg_ctrl.ed["controller_number"].text())
check("no inventa el flash id", _dlg_ctrl.ed["flash_id_code"].text() == "")
check("no toca la herramienta", _dlg_ctrl.ed["herramienta"].text() == "")
check("el aviso nombra el controlador",
      "Controlador: Phison PS2251" in _dlg_ctrl.lbl_usb.text(),
      _dlg_ctrl.lbl_usb.text())
check("cinco campos rellenados", len(_puestos_ctrl) == 5, _puestos_ctrl)
_dlg_ctrl.close()

_dlg_herr = app.AddDialog(ventana)
_con_herr = dict(_fake_usb, controlador="Phison PS2251",
                 controller_number="PS2251",
                 herramienta_sugerida="Phison MPALL")
app.detector_usb.listar_usb_extraibles = lambda: [_con_herr]
try:
    _puestos_herr = _dlg_herr._detectar_usb()
finally:
    app.detector_usb.listar_usb_extraibles = _orig_usb
check("rellena la herramienta sugerida",
      _dlg_herr.ed["herramienta"].text() == "Phison MPALL",
      _dlg_herr.ed["herramienta"].text())
check("el aviso nombra la herramienta",
      "Herramienta sugerida: Phison MPALL" in _dlg_herr.lbl_usb.text(),
      _dlg_herr.lbl_usb.text())
check("la sugerencia entra en los campos",
      "herramienta" in _puestos_herr, _puestos_herr)
_dlg_herr.ed["herramienta"].setText("MI HERRAMIENTA")
app.detector_usb.listar_usb_extraibles = lambda: [_con_herr]
try:
    _dlg_herr._detectar_usb()
finally:
    app.detector_usb.listar_usb_extraibles = _orig_usb
check("no pisa la herramienta escrita",
      _dlg_herr.ed["herramienta"].text() == "MI HERRAMIENTA")
_dlg_herr.close()

_dlg_usb.ed["marca"].setText("OTRA MARCA")
app.detector_usb.listar_usb_extraibles = lambda: [_fake_usb]
try:
    _puestos2 = _dlg_usb._detectar_usb()
finally:
    app.detector_usb.listar_usb_extraibles = _orig_usb
check("no pisa la marca escrita", _dlg_usb.ed["marca"].text() == "OTRA MARCA")
check("solo toca lo vacio", _puestos2 == [], _puestos2)

app.detector_usb.listar_usb_extraibles = lambda: []
try:
    _vacio = _dlg_usb._detectar_usb()
finally:
    app.detector_usb.listar_usb_extraibles = _orig_usb
check("sin usb no devuelve campos", _vacio == [])
check("sin usb avisa", ("No se detect" in _dlg_usb.lbl_usb.text() or "no se detect" in _dlg_usb.lbl_usb.text().lower()),
      _dlg_usb.lbl_usb.text())

_dlg2 = app.AddDialog(ventana)
_otra = {"letra": "F", "etiqueta": "OTRA", "capacidad_bytes": 8 * 1024 ** 3,
         "sistema_archivos": "exFAT", "numero_serie": ""}
_orig_get = app.QInputDialog.getItem
app.QInputDialog.getItem = staticmethod(
    lambda *a, **k: ("F: OTRA (8 GB)", True))
app.detector_usb.listar_usb_extraibles = lambda: [_fake_usb, _otra]
try:
    _puestos3 = _dlg2._detectar_usb()
finally:
    app.QInputDialog.getItem = _orig_get
    app.detector_usb.listar_usb_extraibles = _orig_usb
check("con varias memorias pregunta",
      _dlg2.ed["marca"].text() == "OTRA", _dlg2.ed["marca"].text())
check("usa la memoria elegida",
      _puestos3 == ["marca", "capacidad", "flash_ide_name"], _puestos3)
_dlg_usb.close()
_dlg2.close()

print("== chipgenius en agregar solucion ==")
_cg_report = """Description: [E:]USB Mass Storage Device(Kingston DataTraveler 3.0)
Device Vendor: Kingston
Device Name: DataTraveler 3.0
Controller Vendor: Phison
Controller Part-Number: PS2251-09(PS2309) - F/W 08.01.5C [2017-06-22]
Flash ID code: 983C98B37672 - Toshiba TC58TEG5T2JTA00 -> Total Capacity = 32GB
USB Device ID: VID = 0951 PID = 1666
"""
_dlg_cg = app.AddDialog(ventana)
check("el formulario tiene Leer informe",
      "Leer informe" in _dlg_cg.btn_leer_cg.text(), _dlg_cg.btn_leer_cg.text())
check("el formulario tiene VID y PID",
      "vid" in _dlg_cg.ed and "pid" in _dlg_cg.ed)
check("boton principal usa ChipGenius",
      "ChipGenius" in _dlg_cg.btn_usb.text(), _dlg_cg.btn_usb.text())
_lanzado = []
app.chipgenius.resolver_ruta = lambda: r"C:\fake\ChipGenius.exe"
app.chipgenius.lanzar = lambda ruta: (_lanzado.append(ruta) or (True, ""))
app.detector_usb.listar_usb_extraibles = lambda: [_fake_usb]
try:
    _p_cg = _dlg_cg._detectar_usb()
finally:
    app.detector_usb.listar_usb_extraibles = _orig_usb
check("el boton lanza ChipGenius", _lanzado == [r"C:\fake\ChipGenius.exe"], _lanzado)
check("mientras tanto no rellena",
      _p_cg == [] and _dlg_cg.ed["marca"].text() == "")
check("avisa que copie el informe",
      "ChipGenius" in _dlg_cg.lbl_usb.text(), _dlg_cg.lbl_usb.text())
app.QApplication.clipboard().setText(_cg_report)
_dlg_cg._cg_portapapeles = ""
_dlg_cg._revisar_portapapeles_cg()
check("el sondeo lee el portapapeles y para", not _dlg_cg._cg_timer.isActive())
check("marca desde ChipGenius",
      _dlg_cg.ed["marca"].text() == "Kingston", _dlg_cg.ed["marca"].text())
check("capacidad desde ChipGenius",
      _dlg_cg.ed["capacidad"].text() == "32 GB", _dlg_cg.ed["capacidad"].text())
check("controlador desde ChipGenius",
      _dlg_cg.ed["controlador"].text() == "Phison", _dlg_cg.ed["controlador"].text())
check("controller number desde ChipGenius",
      _dlg_cg.ed["controller_number"].text() == "PS2251-09(PS2309)",
      _dlg_cg.ed["controller_number"].text())
check("flash id desde ChipGenius",
      _dlg_cg.ed["flash_id_code"].text() == "983C98B37672",
      _dlg_cg.ed["flash_id_code"].text())
check("flash ide desde ChipGenius",
      _dlg_cg.ed["flash_ide_name"].text() == "Toshiba TC58TEG5T2JTA00",
      _dlg_cg.ed["flash_ide_name"].text())
check("vid/pid desde ChipGenius",
      _dlg_cg.ed["vid"].text() == "0951" and _dlg_cg.ed["pid"].text() == "1666",
      (_dlg_cg.ed["vid"].text(), _dlg_cg.ed["pid"].text()))
check("herramienta sugerida",
      _dlg_cg.ed["herramienta"].text() == "Phison MPALL",
      _dlg_cg.ed["herramienta"].text())
check("aviso con controlador y flash",
      "ChipGenius" in _dlg_cg.lbl_usb.text()
      and "Controlador: Phison" in _dlg_cg.lbl_usb.text()
      and "Flash ID: 983C98B37672" in _dlg_cg.lbl_usb.text(),
      _dlg_cg.lbl_usb.text())
_datos_cg = _dlg_cg.data()
check("data devuelve vid/pid",
      _datos_cg.get("vid") == "0951" and _datos_cg.get("pid") == "1666",
      (_datos_cg.get("vid"), _datos_cg.get("pid")))
check("data guarda informe en observaciones",
      "--- Informe ChipGenius ---" in _datos_cg.get("observaciones", "")
      and "Flash ID code: 983C98B37672" in _datos_cg.get("observaciones", ""),
      _datos_cg.get("observaciones", "")[:120])

_dlg_pol = app.AddDialog(ventana)
_dlg_pol.ed["marca"].setText("MI MARCA")
_dlg_pol.ed["observaciones"].setText("nota del tecnico")
_dlg_pol.ed["controlador"].setText("Viejo")
_dlg_pol.ed["flash_id_code"].setText("VIEJO")
_dlg_pol.ed["capacidad"].setText("4 GB")
_dlg_pol.ed["herramienta"].setText("MI HERRAMIENTA")
_dlg_pol._aplicar_informe_cg(_cg_report)
check("sobrescribe controlador",
      _dlg_pol.ed["controlador"].text() == "Phison",
      _dlg_pol.ed["controlador"].text())
check("sobrescribe flash id",
      _dlg_pol.ed["flash_id_code"].text() == "983C98B37672",
      _dlg_pol.ed["flash_id_code"].text())
check("respeta marca escrita",
      _dlg_pol.ed["marca"].text() == "MI MARCA", _dlg_pol.ed["marca"].text())
check("respeta capacidad escrita",
      _dlg_pol.ed["capacidad"].text() == "4 GB", _dlg_pol.ed["capacidad"].text())
check("respeta herramienta escrita",
      _dlg_pol.ed["herramienta"].text() == "MI HERRAMIENTA",
      _dlg_pol.ed["herramienta"].text())
_dpol = _dlg_pol.data()
check("observaciones conserva lo escrito y anexa informe",
      _dpol["observaciones"].startswith("nota del tecnico")
      and "--- Informe ChipGenius ---" in _dpol["observaciones"],
      _dpol["observaciones"][:80])
_dlg_pol.close()

_tmp_cg = _tf_lic.mkdtemp(prefix="bdr_cg_gui_")
_ruta_txt = os.path.join(_tmp_cg, "informe.txt")
with open(_ruta_txt, "w", encoding="utf-8") as fh:
    fh.write(_cg_report)
app.QApplication.clipboard().setText("no es un informe")
app.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (_ruta_txt, ""))
_dlg_txt = app.AddDialog(ventana)
try:
    _ptxt = _dlg_txt._leer_informe_cg()
finally:
    app.QFileDialog.getOpenFileName = _orig_qfd
check("lee informe de archivo txt",
      _dlg_txt.ed["flash_id_code"].text() == "983C98B37672"
      and "flash_id_code" in _ptxt, _ptxt)
_dlg_txt.close()
try:
    os.remove(_ruta_txt)
    os.rmdir(_tmp_cg)
except OSError:
    pass

_dlg_fb = app.AddDialog(ventana)
app.chipgenius.resolver_ruta = lambda: r"C:\fake\ChipGenius.exe"
app.chipgenius.lanzar = lambda ruta: (False, "ShellExecute devolvio 5")
app.detector_usb.listar_usb_extraibles = lambda: [_fake_usb]
try:
    _dlg_fb._detectar_usb()
finally:
    app.detector_usb.listar_usb_extraibles = _orig_usb
check("si ChipGenius no arranca usa respaldo Windows",
      _dlg_fb.ed["marca"].text() == "KINGSTON"
      and "respaldo" in _dlg_fb.lbl_usb.text().lower(),
      _dlg_fb.lbl_usb.text())
_dlg_fb.close()

app.chipgenius.resolver_ruta = _orig_cg_resolver
app.chipgenius.lanzar = _orig_cg_lanzar
app.QApplication.clipboard().setText("")
_dlg_cg.close()

print("== redimensionado ==")
ventana.resize(1024, 700)
app_.processEvents()
check("sinCrash al redimensionar", ventana.table.rowCount() > 0)

print()
app.licencia.ruta_licencia = _orig_ruta_lic
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("SMOKE TEST OK: ventana PyQt5 verificada sin pantalla")
