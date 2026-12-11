# -*- coding: utf-8 -*-
"""Prueba headless de app_tk.py: construye App sin entrar en mainloop."""
import os
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import tkinter as tk                                          # noqa: E402

import app_tk                                                 # noqa: E402

# preferencias aisladas: la prueba arranca siempre de fabrica
_PREFS_TK = os.path.join(tempfile.gettempdir(), "bdrepair_prefs_test_tk.json")
os.environ["BDRUSB_PREFS"] = _PREFS_TK
try:
    os.remove(_PREFS_TK)
except OSError:
    pass
import preferencias                                           # noqa: E402
import tkinter.font as tkfont                                 # noqa: E402
from tkinter import ttk as _ttk                               # noqa: E402

# la prueba corre con la aplicacion licenciada; el gating se prueba en
# test_licencia.py
_tiene_real = app_tk.licencia.tiene
app_tk.licencia.tiene = lambda *a, **k: True
# los chequeos de "licencia real" deben ver un equipo SIN licencia aunque el
# PC del desarrollador tenga una activada: se apunta a una carpeta vacia
_dir_sin_lic = tempfile.mkdtemp(prefix="bdrp_sinlic_")
_orig_ruta_lic = app_tk.licencia.ruta_licencia
app_tk.licencia.ruta_licencia = lambda: os.path.join(_dir_sin_lic,
                                                     "licencia.dat")
# modo de importacion determinista: estricto, sin tocar los datos reales
_modo_tk_real = app_tk.modo_import_estricto
_guardar_tk_real = app_tk.guardar_modo_import
app_tk.modo_import_estricto = lambda: True
app_tk.guardar_modo_import = lambda e: True

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


db = app_tk.DB()
db.check()
N_SOL_TK = db.stats()["total"]
print("== construccion ==")
v = app_tk.App(db)
v.update()
check("tabla con filas", len(v.tree.get_children()) > 0,
      len(v.tree.get_children()))
check("chips de resumen",
      v.chips["total"].cget("text").endswith("%d casos" % N_SOL_TK),
      v.chips["total"].cget("text"))
check("barra de resumen", str(N_SOL_TK) in v.bar.cget("text"), v.bar.cget("text")[:60])
from tkinter import ttk as _ttk                                  # noqa: E402
_libros = [c for c in v.winfo_children() if isinstance(c, _ttk.Notebook)]
check("marca en el titulo de la ventana",
      app_tk.MARCA in v.title(), v.title())
check("icono de la ventana con el logo",
      "titulo" in v._iconos, list(v._iconos))
def _hay_boton(raiz, prefijo):
    for hijo in raiz.winfo_children():
        if isinstance(hijo, tk.Button) and str(hijo.cget("text")).startswith(prefijo):
            return True
        if _hay_boton(hijo, prefijo):
            return True
    return False


def _etiquetas_menu(m):
    _fin = m.index("end") or 0
    _out = []
    for _i in range(_fin + 1):
        try:
            _out.append(m.entrycget(_i, "label"))
        except tk.TclError:
            pass
    return _out


check("barra de menus con 5 cascadas",
      hasattr(v, "_menu_principal")
      and _etiquetas_menu(v._menu_principal) ==
      ["Sistema", "Datos", "Registrar", "Exportar", "Ayuda"],
      _etiquetas_menu(v._menu_principal))
_mp = v._menu_principal
# localiza el submenu Exportar por etiqueta (el orden del menu cambio)
_m_exp = None
for _i in range(_mp.index("end") or 0):
    try:
        if _mp.entrycget(_i, "label") == "Exportar":
            _m_exp = v.nametowidget(_mp.entrycget(_i, "menu"))
            break
    except tk.TclError:
        pass
check("el menu Exportar tiene copia y seguridad",
      _m_exp is not None
      and _etiquetas_menu(_m_exp) == ["Exportar CSV", "Copiar ficha",
                                      "Copia de seguridad"],
      _etiquetas_menu(_m_exp) if _m_exp else "Exportar no encontrado")
check("7 pestanas (con Clientes, Estadisticas e IA)",
      _libros and len(_libros[0].tabs()) == 7,
      None if not _libros else len(_libros[0].tabs()))
check("rail lateral con iconos", len(v._botones_rail) == 7,
      len(v._botones_rail))
v.nb.select(1)
v._sincronizar_rail()
check("rail marca la pestana activa",
      str(v._botones_rail[1].cget("bg")) == app_tk.RAIL_ON,
      [str(b.cget("bg")) for b in v._botones_rail])
v.nb.select(0)
v._sincronizar_rail()

print("== seleccion / detalle (regresion del typo) ==")
hijos = v.tree.get_children()
v.tree.selection_set(hijos[0])
v.detalle()
texto = v.det.get("1.0", "end")
check("detalle rellena sin AttributeError", texto.strip() != "",
      len(texto.strip()))
check("detalle contiene la ficha", "Flash ID" in texto or "Estado" in texto,
      texto[:70].replace("\n", " "))

print("== busqueda y orden ==")
v.txt.delete(0, "end")
v.txt.insert(0, "FC1178BC")
v.buscar()
n = len(v.tree.get_children())
check("busqueda texto libre", n > 0, n)
v.txt.delete(0, "end")
v.limpiar()
check("limpiar restaura", len(v.tree.get_children()) > 0,
      len(v.tree.get_children()))
v.cb_part.set("2251")
v.buscar()
_n_part_tk = len(v.tree.get_children())
check("tk filtro part-number", _n_part_tk > 0, _n_part_tk)
_vals_part_tk = {v.tree.item(i, "values")[4] for i in v.tree.get_children()}
check("tk part-number filtra de verdad",
      all("2251" in str(x).replace(" ", "").upper() for x in _vals_part_tk),
      sorted(_vals_part_tk)[:4])
v.limpiar()
v.cb_flash.set("45de9493")
v.buscar()
_n_flash_tk = len(v.tree.get_children())
_vals_flash_tk = {v.tree.item(i, "values")[5] for i in v.tree.get_children()}
check("tk filtro flash id", _n_flash_tk > 0, _n_flash_tk)
check("tk flash id filtra de verdad",
      all("45DE9493" in str(x).replace(" ", "").upper()
          for x in _vals_flash_tk), sorted(_vals_flash_tk)[:4])
v.limpiar()
check("tk limpiar deja vacios los filtros nuevos",
      v.cb_part.get() == "" and v.cb_flash.get() == "",
      (v.cb_part.get(), v.cb_flash.get()))
antes = v.tree.get_children()[0]
v.ordenar("id")
v.update()
check("ordenar no rompe", len(v.tree.get_children()) > 0)
v.orden_col = None
v.buscar()

print("== seleccion + copiar ==")
hijos = v.tree.get_children()
v.tree.selection_set(hijos[0])
v.detalle()
v.copiar()
check("copiar sin error", True)

print("== editar estado/observaciones via seleccion ==")
fila = v.seleccion()
check("seleccion devuelve fila", fila is not None and "id" in fila,
      None if fila is None else fila.get("id"))

print("== agregar ==")
antes_total = db.stats()["total"]
v.agregar()
v.update()
tops = [c for c in v.winfo_children() if isinstance(c, tk.Toplevel)]
check("dialogo agregar abierto", len(tops) == 1, len(tops))
for t in tops:
    t.destroy()
v.update()
check("BD intacta tras cancelar", db.stats()["total"] == antes_total,
      db.stats()["total"])

print("== importar TXT ==")
tmp = tempfile.mkdtemp(prefix="bdru_tk_")
ruta_txt = os.path.join(tmp, "altas.txt")
with open(ruta_txt, "w", encoding="utf-8") as fh:
    fh.write("marca = PruebaTk\ncontrolador = SMI\n"
             "controller_number = SM3271AC\nflash_id_code = 45DE0003\n"
             "herramienta = SMI SM32Xtool v2.5\nestado = Reparado\n")
v.importar_txt(ruta=ruta_txt)
v.update()
tops = [c for c in v.winfo_children() if isinstance(c, tk.Toplevel)]
check("dialogo import abierto", len(tops) == 1, len(tops))
if tops:
    texts = [c for c in tops[0].winfo_children() if isinstance(c, tk.Text)]
    check("resumen de import visible", len(texts) == 1,
          len(texts))
    if texts:
        contenido = texts[0].get("1.0", "end")
        check("resumen cita el formato",
              "Formato detectado" in contenido and "1 registro" in contenido,
              contenido.replace("\n", " ")[:90])
    tops[0].destroy()
    v.update()
check("sin importar al no confirmar", db.stats()["total"] == antes_total,
      db.stats()["total"])

print("== modo estricto/relajado ==")
ruta_modo = os.path.join(tmp, "modo.txt")
with open(ruta_modo, "w", encoding="utf-8") as fh:
    fh.write("marca = SoloTk\ncontrolador = SMI\n")
v.importar_txt(ruta=ruta_modo)
v.update()
tops_m = [c for c in v.winfo_children() if isinstance(c, tk.Toplevel)]
check("dialogo modo abierto", len(tops_m) == 1, len(tops_m))
if tops_m:
    top_m = tops_m[0]

    def _hijos(w):
        out = []
        for c in w.winfo_children():
            out.append(c)
            out.extend(_hijos(c))
        return out

    cbs = [c for c in _hijos(top_m)
           if isinstance(c, app_tk.ttk.Checkbutton)
           and "estricto" in str(c.cget("text"))]
    trees = [c for c in _hijos(top_m)
             if isinstance(c, app_tk.ttk.Treeview)]
    texts_m = [c for c in _hijos(top_m) if isinstance(c, tk.Text)]
    check("interruptor estricto presente", len(cbs) == 1, len(cbs))
    check("estricto: 0 registros",
          bool(trees) and len(trees[0].get_children()) == 0,
          len(trees[0].get_children()) if trees else "sin arbol")
    if cbs:
        cbs[0].invoke()
        v.update()
    check("relajado: 1 registro",
          bool(trees) and len(trees[0].get_children()) == 1,
          len(trees[0].get_children()) if trees else "sin arbol")
    contenido_m = texts_m[0].get("1.0", "end") if texts_m else ""
    check("resumen cita relajado", "relajado" in contenido_m,
          contenido_m.replace("\n", " ")[:90])
    if cbs:
        cbs[0].invoke()
        v.update()
    check("vuelve a estricto: 0 registros",
          bool(trees) and len(trees[0].get_children()) == 0,
          len(trees[0].get_children()) if trees else "sin arbol")
    top_m.destroy()
    v.update()

print("== error de formato ==")
ruta_mala = os.path.join(tmp, "mala.txt")
with open(ruta_mala, "w", encoding="utf-8") as fh:
    fh.write("nada\n")
registros, errores, formato = app_tk.leer_soluciones_txt(ruta_mala)
check("formato no reconocido devuelto", formato is None and registros == [],
      (formato, registros))
# sin formato -> aviso modal; se parchea el messagebox para no bloquear
_ll = []
_orig_warn = app_tk.messagebox.showwarning
app_tk.messagebox.showwarning = lambda *a, **k: _ll.append(a)
try:
    r_mala = v.importar_txt(ruta=ruta_mala)
finally:
    app_tk.messagebox.showwarning = _orig_warn
check("importar_txt de fichero vacio avisa sin romper",
      r_mala is None and len(_ll) == 1, (r_mala, _ll))

print("== clientes ==")
check("tabla de clientes vacia al inicio",
      "0 cliente(s)" in v.lbl_clientes.cget("text"),
      v.lbl_clientes.cget("text"))
check("marcas registradas para el combo",
      "SanDisk" in db.marcas_registradas(), len(db.marcas_registradas()))
reg, err = app_tk.validar_cliente(dict(nombre_apellidos="Cliente  Prueba Tk",
                                       carnet="99333444555",
                                       marca_memoria="SanDisk",
                                       celular="+53 52444444",
                                       solucion_id=None, notas="prueba"))
check("validar_cliente normaliza", err is None and reg["carnet"] == "99333444555",
      (err, reg))
check("celular con +53 aceptado", reg["celular"] == "52444444", reg["celular"])
nid = db.add_cliente(reg)
v.refrescar_clientes()
check("alta visible en la pestana",
      "1 cliente(s)" in v.lbl_clientes.cget("text"),
      v.lbl_clientes.cget("text"))
check("actualizar cliente", db.upd_cliente(nid, dict(celular="52555555")) == 1)
check("cliente_por_id", db.cliente_por_id(nid)["celular"] == "52555555")
dup = dict(reg)
try:
    db.add_cliente(dup)
    check("carnet duplicado rechazado", False, "sin excepcion")
except ValueError:
    check("carnet duplicado rechazado", True)
check("borrar cliente", db.del_cliente(nid) == 1)
import sqlite3 as _sq3_tk                                                # noqa: E402
_con_tk = _sq3_tk.connect(db.path)
_con_tk.execute("UPDATE sqlite_sequence SET seq=0 WHERE name='cliente'")
_con_tk.commit()
_con_tk.close()
v.refrescar_clientes()
check("baja reflejada", "0 cliente(s)" in v.lbl_clientes.cget("text"),
      v.lbl_clientes.cget("text"))

print("== estadisticas ==")
_stats = v._texto_estadisticas()
check("estadisticas con texto", len(_stats) > 500, len(_stats))
check("estadisticas citan controladores", "Controladores" in _stats)
check("estadisticas citan herramientas", "Herramientas" in _stats)
check("estadisticas sin separador roto", "\u00c2\u00b7" not in _stats)
check("el fuente no tiene el separador roto",
      "\u00c2\u00b7" not in open(app_tk.__file__, encoding="utf-8").read())
check("panel de estadisticas construido",
      len(v.panel_stats.winfo_children()) >= 4,
      len(v.panel_stats.winfo_children()))

print("== licencia (la prueba corre licenciada) ==")
check("tiene txt True con el parche", app_tk.licencia.tiene("txt") is True)
check("requiere txt False con el parche", app_tk.licencia.requiere("txt") is False)
check("la licencia real sigue sin activarse", _tiene_real("txt") is False,
      _tiene_real("txt"))

print("== acerca de ==")
_top_ac = v._acerca_de()
check("dialogo Acerca de abierto", _top_ac is not None and
      "Acerca de" in _top_ac.title(), _top_ac.title())
_top_ac.destroy()
check("dialogo Acerca de cerrado", True)

print("== ayuda y tips con casos reales ==")
etiquetas_ay = []
try:
    _mp = v._menu_principal
    _m_ayu = None
    _n = _mp.index("end")
    if _n is not None:
        for _i in range(_n + 1):
            try:
                if _mp.entrycget(_i, "label") == "Ayuda":
                    _m_ayu = v.nametowidget(_mp.entrycget(_i, "menu"))
                    break
            except tk.TclError:
                pass
    if _m_ayu is not None:
        _n2 = _m_ayu.index("end")
        if _n2 is not None:
            for _j in range(_n2 + 1):
                try:
                    if _m_ayu.type(_j) == "separator":
                        continue
                    etiquetas_ay.append(_m_ayu.entrycget(_j, "label"))
                except tk.TclError:
                    pass
except (AttributeError, tk.TclError):
    pass
if not etiquetas_ay:
    print("DEBUG etiquetas_ay vacias, menu principal:", end=" ")
    try:
        print([_mp.entrycget(i, "label") for i in range(_mp.index("end") + 1)])
    except Exception as e2:
        print("no accesible:", e2)
check("menu Ayuda de tkinter",
      any("Ayuda" in e for e in etiquetas_ay) and
      any("Primeros" in e for e in etiquetas_ay) and
      any("Acerca" in e for e in etiquetas_ay), etiquetas_ay)
# "Comprobar actualizaciones" se movio al menu Sistema (orden: Sistema primero)
etiquetas_sis = []
try:
    _mp = v._menu_principal
    _m_sis = None
    _n = _mp.index("end")
    if _n is not None:
        for _i in range(_n + 1):
            try:
                if _mp.entrycget(_i, "label") == "Sistema":
                    _m_sis = v.nametowidget(_mp.entrycget(_i, "menu"))
                    break
            except tk.TclError:
                pass
    if _m_sis is not None:
        _n2 = _m_sis.index("end")
        if _n2 is not None:
            for _j in range(_n2 + 1):
                try:
                    if _m_sis.type(_j) == "separator":
                        continue
                    etiquetas_sis.append(_m_sis.entrycget(_j, "label"))
                except tk.TclError:
                    pass
except (AttributeError, tk.TclError):
    pass
check("entrada de comprobacion de versiones en Sistema",
      sum(1 for e in etiquetas_sis if "Comprobar actualizaciones" in e) == 1,
      etiquetas_sis)
check("modulo fuentes importado en app_tk",
      hasattr(app_tk, "fuentes") and hasattr(app_tk.fuentes, "comprobar_todo"))
check("metodo de comprobacion definido",
      callable(getattr(v, "_comprobar_actualizaciones", None)))
top_ay = v._ayuda(inicial=True)
check("dialogo de primeros pasos", "Primeros" in top_ay.title(),
      top_ay.title())
top_ay.destroy()
top_ay2 = v._ayuda(inicial=False)
check("ayuda completa de tkinter", "Ayuda" in top_ay2.title(),
      top_ay2.title())
top_ay2.destroy()
texto_tips = v.tips.get("1.0", "end")
check("tips con casos reales", "[segun tu BD] 154 casos" in texto_tips)
check("aviso de familias sin reparar",
      "AVISO: en tus casos no se reparo ninguno" in texto_tips)
check("combo de tips poblado",
      len(v._tips_lista) > 50 and v.cb_tip.current() == 0,
      len(v._tips_lista))

print("== copia de la base (bd) ==")
import tempfile as _tf
destino_tk = os.path.join(_tf.mkdtemp(), "copia_tk.db")
check("metodo de copia definido", callable(getattr(v, "exportar_bd", None)))
check("salida guardada al cerrar", callable(getattr(v, "_salir", None))
      and v.db.guardar_oculto() is False)
_orig_gsf_tk = app_tk.filedialog.asksaveasfilename
_orig_tiene_tk = app_tk.licencia.tiene
_orig_info_tk = app_tk.messagebox.showinfo
_mensajes_tk = []
app_tk.filedialog.asksaveasfilename = lambda *a, **k: destino_tk
app_tk.licencia.tiene = lambda *a, **k: True
app_tk.messagebox.showinfo = lambda *a, **k: _mensajes_tk.append(a)
try:
    v.exportar_bd()
finally:
    app_tk.filedialog.asksaveasfilename = _orig_gsf_tk
    app_tk.licencia.tiene = _orig_tiene_tk
    app_tk.messagebox.showinfo = _orig_info_tk
check("copia tk escrita y valida",
      os.path.exists(destino_tk)
      and open(destino_tk, "rb").read(15) == b"SQLite format 3",
      os.path.exists(destino_tk))
check("aviso de la copia en tk", len(_mensajes_tk) == 1, len(_mensajes_tk))
check("funcion bd en la licencia", "bd" in app_tk.licencia.FUNCIONES,
      app_tk.licencia.FUNCIONES)

print("== asistente IA (tk) ==")
check("funcion chat en la licencia (tk)",
      "chat" in app_tk.licencia.FUNCIONES, app_tk.licencia.FUNCIONES)
_textos_tk = [v.nb.tab(i, "text") for i in range(len(v.nb.tabs()))]
check("pestaña Asistente IA en tk",
      any("Asistente" in t for t in _textos_tk), _textos_tk)
check("botones del rail (tk)", len(v._botones_rail) == len(v.nb.tabs()),
      (len(v._botones_rail), len(v.nb.tabs())))
v.limpiar_chat()
check("chat tk vacio", v._chat == [], v._chat)
v.pintar_chat()
_txt_ia = v.chat.get("1.0", "end")
check("bienvenida tk",
      "ASISTENTE DE REPARACION" in _txt_ia and "microSD" in _txt_ia,
      _txt_ia[:60])
check("bienvenida tk nombra los temas",
      all(x in _txt_ia for x in ("USB", "M.2", "HDD")))
check("visor del chat con texto visible (tk)",
      str(v.chat.cget("fg")) == "#1b2a1e", v.chat.cget("fg"))
check("visor del chat con fondo claro (tk)",
      str(v.chat.cget("bg")) == "#f3faf4", v.chat.cget("bg"))
check("caja de escribir con colores propios (tk)",
      str(v.txt_chat.cget("fg")) == "#1b2a1e"
      and str(v.txt_chat.cget("bg")) == "#ffffff",
      (v.txt_chat.cget("bg"), v.txt_chat.cget("fg")))
check("siete proveedores en tk",
      len(app_tk.asistente.ORDEN_PROVEEDORES) == 7,
      app_tk.asistente.ORDEN_PROVEEDORES)
check("selector de modelo en la pestana tk",
      hasattr(v, "cb_modelo_chat"))
v._cargar_modelo_chat()
check("el selector tk refleja lo guardado",
      v.cb_modelo_chat.get() == (app_tk.asistente.cargar_config().get("modelo")
                                 or "(sin modelo: pulsa Configurar)"),
      v.cb_modelo_chat.get())
check("secundario tk legible", app_tk.SEC == "#3f5a47", app_tk.SEC)
check("nota del chat tk con secundario",
      str(v.chat.tag_cget("nota", "foreground")) == app_tk.SEC,
      v.chat.tag_cget("nota", "foreground"))
check("cursor de la caja tk visible",
      str(v.txt_chat.cget("insertbackground")) == "#1b2a1e",
      v.txt_chat.cget("insertbackground"))

_o_tk = (app_tk.licencia.tiene, app_tk.asistente.cargar_config,
         app_tk.asistente.preguntar)
app_tk.licencia.tiene = lambda *a, **k: True
app_tk.asistente.cargar_config = lambda: {"proveedor": "gemini",
                                          "modelo": "modelo-de-prueba",
                                          "clave": "clave-de-prueba",
                                          "url": ""}
_n_tk = {"n": 0}


def _preg_tk(db, hist, cfg, extra=None, **kw):
    _n_tk["n"] += 1
    if kw.get("al_estado"):
        kw["al_estado"]("conectando")
        kw["al_estado"]("redactando")
    return {"texto": "Usa Phison MPALL para ese controlador.",
            "modelo": cfg.get("modelo"), "proveedor": cfg.get("proveedor")}


def _esperar_ia_tk():
    """Deja terminar el hilo del asistente en tk."""
    import time as _tiempo
    vueltas = 0
    while getattr(v, "_proceso_chat", None) is not None and vueltas < 200:
        v._paso_proceso_chat()
        _tiempo.sleep(0.02)
        vueltas += 1


app_tk.asistente.preguntar = _preg_tk
try:
    v.txt_chat.insert("1.0", "¿Que hago con una memoria protegida?")
    v.enviar_chat()
    _esperar_ia_tk()
    check("dos mensajes en chat tk", len(v._chat) == 2,
          [m.get("rol") for m in v._chat])
    check("roles tk", [m.get("rol") for m in v._chat] ==
          ["usuario", "asistente"], [m.get("rol") for m in v._chat])
    _txt_ia = v.chat.get("1.0", "end")
    check("pregunta en el visor tk", "memoria protegida" in _txt_ia)
    check("respuesta en el visor tk", "Phison MPALL" in _txt_ia)
    check("una sola llamada tk", _n_tk["n"] == 1, _n_tk["n"])

    def _falla_tk(*a, **k):
        raise app_tk.asistente.ErrorAsistente("Sin conexion a internet.",
                                              "prueba")
    app_tk.asistente.preguntar = _falla_tk
    v.txt_chat.insert("1.0", "Otra pregunta")
    v.enviar_chat()
    _esperar_ia_tk()
    check("mensaje de error tk",
          len(v._chat) == 4 and v._chat[3].get("rol") == "error",
          [m.get("rol") for m in v._chat])
    check("aviso pintado tk", "AVISO" in v.chat.get("1.0", "end"))

    if not v.seleccion():
        _hijos_tk = v.tree.get_children()
        if _hijos_tk:
            v.tree.selection_set(_hijos_tk[0])
    check("hay un caso seleccionado (tk)", v.seleccion() is not None)
    v.txt_chat.delete("1.0", "end")
    v.adjuntar_caso_chat()
    check("caso adjuntado tk", bool(v._chat_extra)
          and v._chat_extra.startswith("Caso #"),
          (v._chat_extra or "")[:60])
    check("el cuadro queda limpio (tk)",
          v.txt_chat.get("1.0", "end").strip() == "")
    check("chips tk y contador",
          len(v._adjuntos) == 1 and "(1)" in v.b_adj.cget("text"),
          (len(v._adjuntos), v.b_adj.cget("text")))
    check("maximo de adjuntos tk", app_tk.MAX_ADJ == 10, app_tk.MAX_ADJ)
    v._quitar_adjunto(0)
    check("chip quitado tk",
          v._adjuntos == [] and v._chat_extra is None
          and "Adjuntar casos" == v.b_adj.cget("text").strip(),
          v.b_adj.cget("text"))
    v.adjuntar_caso_chat()
    v.limpiar_chat()
    check("chat tk borrado", v._chat == [] and not v._chat_extra
          and v._adjuntos == [])
    check("dialogo de configuracion tk callable",
          callable(v.configurar_asistente) and callable(v._dialogo_config_ia))
    check("recargar y elegir tk callables",
          callable(v.recargar_modelos_chat)
          and callable(v._cargar_modelo_chat)
          and callable(v._elegir_modelo_chat))
    # recargar con red y guardado parcheados (sin abrir el dialogo)
    _o_cfg_tk = (app_tk.asistente.cargar_config,
                 app_tk.asistente.guardar_config,
                 app_tk.asistente.listar_modelos)
    _g_tk = {}
    app_tk.asistente.cargar_config = lambda: {"proveedor": "lmstudio",
                                              "modelo": _g_tk.get("modelo", ""),
                                              "clave": "",
                                              "url": "http://localhost:1345/v1"}
    app_tk.asistente.guardar_config = lambda c: _g_tk.update(
        modelo=c.get("modelo", ""))
    app_tk.asistente.listar_modelos = lambda _c: ["tk-uno", "tk-dos"]
    try:
        v.recargar_modelos_chat()
        check("recargar tk lista la lista",
              list(v.cb_modelo_chat.cget("values")) == ["tk-uno", "tk-dos"],
              v.cb_modelo_chat.cget("values"))
        v.cb_modelo_chat.set("tk-dos")
        v._elegir_modelo_chat()
        check("tk guarda el modelo al instante",
              _g_tk.get("modelo") == "tk-dos", _g_tk)
    finally:
        (app_tk.asistente.cargar_config, app_tk.asistente.guardar_config,
         app_tk.asistente.listar_modelos) = _o_cfg_tk
    _src_tk = open(app_tk.__file__, "r", encoding="utf-8").read()
    check("tk sanea la URL al guardar",
          "asistente.normaliza_url(txt_url.get())" in _src_tk)
    check("tk muestra las rutas reales en el destino",
          "%schat/completions" in _src_tk, "pintar_destino")
    check("tk tiene boton de probar conexion",
          "Probar conexi" in _src_tk and "def probar_conexion" in _src_tk,
          "dialogo config")
    check("tk avisa de la correccion de URL",
          "se corrigi" in _src_tk, "pintar_destino")
finally:
    app_tk.licencia.tiene, app_tk.asistente.cargar_config, \
        app_tk.asistente.preguntar = _o_tk
    v.limpiar_chat()

print("== interfaz organizada y herramientas nuevas ==")
_src_tk2 = open(app_tk.__file__, "r", encoding="utf-8").read()
check("tk agrupa el rail por secciones",
      "secciones_rail" in _src_tk2
      and "CATALOGO" in _src_tk2
      and "ANALISIS" in _src_tk2
      and "ASISTENTE" in _src_tk2, "rail")
check("tk pone encabezado en Herramientas",
      "Herramientas USB y MicroSD" in _src_tk2, "cabecera")
check("tk pone encabezado en Tips",
      "Tips contra la escritura protegida" in _src_tk2, "cabecera")


def _cuerpo_tk(nombre):
    """Texto de una funcion de app_tk hasta la siguiente de su nivel."""
    i = _src_tk2.find("    def %s(" % nombre)
    if i < 0:
        return ""
    j = _src_tk2.find("\n    def ", i + 5)
    return _src_tk2[i:j if j > 0 else len(_src_tk2)]


for _fn in ("configurar_asistente", "_elegir_modelo_chat",
            "recargar_modelos_chat"):
    check("tk pinta el estado de la IA en %s" % _fn,
          "_pintar_estado_ia()" in _cuerpo_tk(_fn), _fn)
check("tk comprueba herramientas nuevas", "fuentes.descubrir" in _src_tk2)
_cuerpo_nuevas = ""
_i_n = _src_tk2.find("        def ver_nuevas(")
if _i_n > 0:
    _j_n = _src_tk2.find("\n        def ", _i_n + 5)
    _cuerpo_nuevas = _src_tk2[_i_n:_j_n if _j_n > 0 else len(_src_tk2)]
check("tk usa Checkbutton en las nuevas",
      "Checkbutton" in _cuerpo_nuevas, len(_cuerpo_nuevas))
check("tk agrega con fuentes.agregar_nuevas",
      "agregar_nuevas" in _cuerpo_nuevas, "ver_nuevas")
check("tk confirma antes de agregar",
      "askyesno" in _cuerpo_nuevas, "ver_nuevas")

print("== procesamiento del asistente en tk ==")
import inspect as _ins_tk
check("botones detener y reintentar (tk)",
      hasattr(v, "b_detener") and hasattr(v, "b_reintentar")
      and hasattr(v, "lbl_proceso"))
_fuente_env_tk = _ins_tk.getsource(type(v).enviar_chat)
check("enviar_chat tk no bloquea",
      "asistente.preguntar" not in _fuente_env_tk
      and "_iniciar_proceso_chat" in _fuente_env_tk)
check("la pregunta tk va en un hilo",
      "threading.Thread" in _ins_tk.getsource(
          type(v)._iniciar_proceso_chat))
check("fases del indicador tk",
      "redactando" in _ins_tk.getsource(type(v)._actualizar_proceso_chat))

_chat_prev_tk = list(v._chat)
_razon_prev_tk = set(v._razon_visible)
try:
    v._chat = [{"rol": "asistente", "texto": "Prueba",
                "razon": "Pense en el chip."}]
    v._razon_visible = set()
    v.pintar_chat()
    _texto_tk = v.chat.get("1.0", "end")
    check("razonamiento colapsado (tk)",
          "Ver razonamiento" in _texto_tk
          and "Pense en el chip." not in _texto_tk)
    v._alterna_razon(None, 0)
    _texto_tk = v.chat.get("1.0", "end")
    check("razonamiento desplegado (tk)",
          "Pense en el chip." in _texto_tk and "Ocultar" in _texto_tk)
    v._alterna_razon(None, 0)
    check("razonamiento oculto otra vez (tk)",
          "Pense en el chip." not in v.chat.get("1.0", "end"))
    v._chat = [{"rol": "sistema", "texto": "Respuesta cancelada."}]
    v.pintar_chat()
    check("aviso de estado en tk", "ESTADO" in v.chat.get("1.0", "end"))
finally:
    v._chat = _chat_prev_tk
    v._razon_visible = _razon_prev_tk
    v.pintar_chat()

_asist_tk = app_tk.asistente
_prev_preg_tk = _asist_tk.preguntar
_cfg_tk8 = {"proveedor": "openai", "clave": "k", "modelo": "m", "url": ""}
try:
    def _preg_ok_tk(db, hist, cfg, extra=None, cancelar=None, al_estado=None):
        if al_estado:
            al_estado("conectando")
            al_estado("redactando")
        return {"texto": "Respuesta del hilo tk.", "razon": "Pense.",
                "modelo": "m", "proveedor": "openai", "segundos": 1.0,
                "intentos": 1, "tokens": None}

    _asist_tk.preguntar = _preg_ok_tk
    v._chat = []
    v._iniciar_proceso_chat(_cfg_tk8, None)
    check("detener visible mientras responde (tk)",
          v.b_detener.winfo_manager() == "pack"
          and str(v.b_enviar.cget("state")) == "disabled")
    _esperar_ia_tk()
    check("respuesta del hilo en tk",
          bool(v._chat) and v._chat[-1].get("texto")
          == "Respuesta del hilo tk.")
    check("envio rehabilitado en tk",
          str(v.b_enviar.cget("state")) == "normal"
          and v.b_detener.winfo_manager() == "")
    check("razonamiento guardado (tk)",
          v._chat[-1].get("razon") == "Pense.")

    def _preg_fallo_tk(db, hist, cfg, extra=None, cancelar=None,
                       al_estado=None):
        raise _asist_tk.ErrorAsistente("Sin conexion a internet.", "x")

    _asist_tk.preguntar = _preg_fallo_tk
    v._iniciar_proceso_chat(_cfg_tk8, None)
    _esperar_ia_tk()
    check("fallo con aviso y reintentar (tk)",
          v._chat[-1].get("rol") == "error"
          and v.b_reintentar.winfo_manager() == "pack")

    v._ultimo_envio = ("pregunta", None)
    _asist_tk.preguntar = _preg_ok_tk
    _cfg_prev_tk = v._config_chat
    _req_prev_tk = v._requiere
    v._config_chat = lambda: _cfg_tk8
    v._requiere = lambda *a, **k: True
    try:
        v.reintentar_chat()
        _esperar_ia_tk()
        check("reintentar en tk quita el aviso",
              not any(m.get("rol") == "error" for m in v._chat))
    finally:
        v._config_chat = _cfg_prev_tk
        v._requiere = _req_prev_tk

    def _preg_cancel_tk(db, hist, cfg, extra=None, cancelar=None,
                        al_estado=None):
        raise _asist_tk.ErrorAsistente("Peticion cancelada por el usuario.",
                                       "", "cancelado")

    _asist_tk.preguntar = _preg_cancel_tk
    v._iniciar_proceso_chat(_cfg_tk8, None)
    _esperar_ia_tk()
    check("cancelacion en tk sin error rojo",
          v._chat[-1].get("rol") == "sistema")
finally:
    _asist_tk.preguntar = _prev_preg_tk
    v._chat = []
    v._razon_visible = set()
    v.pintar_chat()

print("== apariencia y diseno ajustable ==")
check("arranca con la escala de fabrica", v.escala == 100, v.escala)
check("arranca con densidad comoda", v.densidad == "comoda", v.densidad)
check("hay fuentes registradas", len(v._base_fuentes) > 10,
      len(v._base_fuentes))
check("hay fuentes nombradas de Tk", len(v._base_nombrados) >= 6,
      len(v._base_nombrados))
# geometria: se descarta la que no cabe en la pantalla
_prev_geo = v.pref.get("geometria")
v.pref["geometria"] = ""
check("sin geometria usa 1280x800", v._geometria_inicial() == "1280x800")
v.pref["geometria"] = "9999x9000+0+0"
check("geometria imposible se descarta",
      v._geometria_inicial() == "1280x800", v._geometria_inicial())
v.pref["geometria"] = "1100x700+40+30"
check("geometria valida se respeta",
      v._geometria_inicial() == "1100x700+40+30", v._geometria_inicial())
v.pref["geometria"] = _prev_geo or ""

# zoom real de las fuentes
_base_defecto = tkfont.nametofont("TkDefaultFont").actual("size")
v.aplicar_escala(150)
_alto = tkfont.nametofont("TkDefaultFont").actual("size")
check("150 % agranda las fuentes", _alto > _base_defecto,
      (_base_defecto, _alto))
check("la escala queda en 150", v.escala == 150)
v.aplicar_escala(100)
check("100 % devuelve el tamano base",
      tkfont.nametofont("TkDefaultFont").actual("size") == _base_defecto)

# densidad de las tablas
v.densidad = "compacta"
v._aplicar_densidad()
check("densidad compacta = fila 22",
      int(_ttk.Style(v).lookup("Treeview", "rowheight")) == 22,
      _ttk.Style(v).lookup("Treeview", "rowheight"))
v.densidad = "comoda"
v._aplicar_densidad()
check("densidad comoda = fila 28",
      int(_ttk.Style(v).lookup("Treeview", "rowheight")) == 28)

# auto-ajuste de columnas
v.ajustar_columnas()
_anchos = v._anchos_arbol(v.tree)
check("autoajuste dentro de los topes",
      all(60 <= ancho <= 360 for ancho in _anchos), _anchos)
check("autoajuste escribe las preferencias",
      bool(preferencias.cargar()["columnas"].get("soluciones")))
_primera = v.tree["columns"][0]
v.tree.column(_primera, width=333)
v._guardar_diseno()
check("guarda el ancho de una columna",
      preferencias.cargar()["columnas"]["soluciones"][0] == 333,
      preferencias.cargar()["columnas"]["soluciones"][:3])
_sash = preferencias.cargar()["splitter"]
check("no guarda un divisor invalido", (not _sash) or _sash[0] >= 40, _sash)

# dialogo de apariencia
v._dialogo_apariencia()
_tops = [w for w in v.winfo_children() if isinstance(w, tk.Toplevel)]
check("abre el dialogo de apariencia", bool(_tops))
_combos = []
def _buscar_combos(w):
    for hijo in w.winfo_children():
        if isinstance(hijo, _ttk.Combobox):
            _combos.append(hijo)
        _buscar_combos(hijo)
_buscar_combos(_tops[-1])
check("el dialogo tiene escala y densidad", len(_combos) == 2, len(_combos))
_tops[-1].destroy()

# restaurar diseno
_ask_prev = app_tk.messagebox.askyesno
app_tk.messagebox.askyesno = lambda *a, **k: True
try:
    v.restaurar_diseno()
finally:
    app_tk.messagebox.askyesno = _ask_prev
check("restaurar vuelve a 100 % y comoda",
      v.escala == 100 and v.densidad == "comoda", (v.escala, v.densidad))
check("restaurar recupera el ancho de fabrica",
      v._anchos_arbol(v.tree)[0] == v._anchos_defecto["soluciones"][0],
      (v._anchos_arbol(v.tree)[0], v._anchos_defecto["soluciones"][0]))
check("restaurar deja la escala guardada",
      preferencias.cargar()["escala"] == 100)
check("restaurar no toca la base", v.db.stats()["total"] == N_SOL_TK)
check("atajos de zoom instalados",
      bool(v.bind_all("<Control-plus>"))
      and bool(v.bind_all("<Control-minus>"))
      and bool(v.bind_all("<Control-Key-0>")))

print("== detector usb en agregar solucion ==")
v.agregar()
_tops = [w for w in v.winfo_children() if isinstance(w, tk.Toplevel)]
_dlg_tk = _tops[-1]
check("el formulario tk tiene Detectar USB",
      hasattr(_dlg_tk, "_detectar_usb"))
_fake_tk = {"letra": "E", "etiqueta": "KINGSTON",
            "capacidad_bytes": 32 * 1024 ** 3,
            "sistema_archivos": "FAT32", "numero_serie": "1A2B3C4D"}
_orig_usb_tk = app_tk.detector_usb.listar_usb_extraibles
app_tk.detector_usb.listar_usb_extraibles = lambda: [_fake_tk]
try:
    _puestos_tk = _dlg_tk._detectar_usb()
finally:
    app_tk.detector_usb.listar_usb_extraibles = _orig_usb_tk
check("tk rellena la marca",
      _dlg_tk._entradas["marca"].get() == "KINGSTON",
      _dlg_tk._entradas["marca"].get())
check("tk rellena la capacidad",
      _dlg_tk._entradas["capacidad"].get() == "32 GB",
      _dlg_tk._entradas["capacidad"].get())
check("tk rellena el flash ide",
      _dlg_tk._entradas["flash_ide_name"].get() == "KINGSTON 32 GB")
check("tk no inventa controlador",
      _dlg_tk._entradas["controlador"].get() == "")
check("tk avisa de la deteccion",
      "USB detectada" in _dlg_tk._lbl_usb.cget("text"),
      _dlg_tk._lbl_usb.cget("text"))
check("tk devuelve los campos rellenados",
      sorted(_puestos_tk) == ["capacidad", "flash_ide_name", "marca"],
      _puestos_tk)

v.agregar()
_dlg_ctrl_tk = [w for w in v.winfo_children()
                if isinstance(w, tk.Toplevel)][-1]
_con_ctrl_tk = dict(_fake_tk, controlador="Phison PS2251",
                    controller_number="PS2251", flash_id_code="",
                    flash_id_name="")
app_tk.detector_usb.listar_usb_extraibles = lambda: [_con_ctrl_tk]
try:
    _puestos_ctrl_tk = _dlg_ctrl_tk._detectar_usb()
finally:
    app_tk.detector_usb.listar_usb_extraibles = _orig_usb_tk
check("tk rellena el controlador",
      _dlg_ctrl_tk._entradas["controlador"].get() == "Phison PS2251",
      _dlg_ctrl_tk._entradas["controlador"].get())
check("tk rellena el controller number",
      _dlg_ctrl_tk._entradas["controller_number"].get() == "PS2251")
check("tk no inventa el flash id",
      _dlg_ctrl_tk._entradas["flash_id_code"].get() == "")
check("tk no toca la herramienta",
      _dlg_ctrl_tk._entradas["herramienta"].get() == "")
check("tk aviso con el controlador",
      "Controlador: Phison PS2251" in _dlg_ctrl_tk._lbl_usb.cget("text"))
check("tk cinco campos rellenados", len(_puestos_ctrl_tk) == 5,
      _puestos_ctrl_tk)
_dlg_ctrl_tk.destroy()

v.agregar()
_dlg_herr_tk = [w for w in v.winfo_children()
                if isinstance(w, tk.Toplevel)][-1]
_con_herr_tk = dict(_fake_tk, controlador="Phison PS2251",
                    controller_number="PS2251",
                    herramienta_sugerida="Phison MPALL")
app_tk.detector_usb.listar_usb_extraibles = lambda: [_con_herr_tk]
try:
    _puestos_herr_tk = _dlg_herr_tk._detectar_usb()
finally:
    app_tk.detector_usb.listar_usb_extraibles = _orig_usb_tk
check("tk rellena la herramienta sugerida",
      _dlg_herr_tk._entradas["herramienta"].get() == "Phison MPALL",
      _dlg_herr_tk._entradas["herramienta"].get())
check("tk aviso con la herramienta",
      "Herramienta sugerida: Phison MPALL"
      in _dlg_herr_tk._lbl_usb.cget("text"),
      _dlg_herr_tk._lbl_usb.cget("text"))
check("tk la sugerencia entra en los campos",
      "herramienta" in _puestos_herr_tk, _puestos_herr_tk)
_dlg_herr_tk._entradas["herramienta"].delete(0, "end")
_dlg_herr_tk._entradas["herramienta"].insert(0, "MI HERRAMIENTA")
app_tk.detector_usb.listar_usb_extraibles = lambda: [_con_herr_tk]
try:
    _dlg_herr_tk._detectar_usb()
finally:
    app_tk.detector_usb.listar_usb_extraibles = _orig_usb_tk
check("tk no pisa la herramienta escrita",
      _dlg_herr_tk._entradas["herramienta"].get() == "MI HERRAMIENTA")
_dlg_herr_tk.destroy()

_dlg_tk._entradas["marca"].delete(0, "end")
_dlg_tk._entradas["marca"].insert(0, "OTRA MARCA")
app_tk.detector_usb.listar_usb_extraibles = lambda: [_fake_tk]
try:
    _puestos_tk2 = _dlg_tk._detectar_usb()
finally:
    app_tk.detector_usb.listar_usb_extraibles = _orig_usb_tk
check("tk no pisa la marca escrita",
      _dlg_tk._entradas["marca"].get() == "OTRA MARCA")
check("tk solo toca lo vacio", _puestos_tk2 == [], _puestos_tk2)

app_tk.detector_usb.listar_usb_extraibles = lambda: []
try:
    _vacio_tk = _dlg_tk._detectar_usb()
finally:
    app_tk.detector_usb.listar_usb_extraibles = _orig_usb_tk
check("tk sin usb no devuelve campos", _vacio_tk == [])
check("tk sin usb avisa",
      "No se detectó" in _dlg_tk._lbl_usb.cget("text"),
      _dlg_tk._lbl_usb.cget("text"))
_dlg_tk.destroy()

print("== cierre ==")
v.destroy()
print()
app_tk.licencia.ruta_licencia = _orig_ruta_lic
app_tk.modo_import_estricto = _modo_tk_real
app_tk.guardar_modo_import = _guardar_tk_real
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("SMOKE TEST TK OK: app_tk verificada sin mainloop")
