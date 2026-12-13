#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BDRepairUSB (tkinter) - version equivalente a app.py que no necesita instalar nada.

    python app_tk.py

Comparte con app.py la logica de datos y los tips, que viven en nucleo.py.
"""

import atexit
import csv
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import traceback
from tkinter import filedialog, messagebox, ttk

import fuentes
import asistente
import idioma
import preferencias
import licencia
import detector_usb
from nucleo import (
    APP_VERSION, BASE_DIR, COLS, COLS_CLIENTE, ESTADO_STYLE, DB, FAMILIAS,
    GENERIC, HERR_CATEGORIAS, MARCA, MARCA_LARGA, ayuda_texto,
    clave_capacidad, ficha_adjunta, fichas_adjuntas, ficha_plana, familia_de,
    guardar_modo_import, leer_soluciones_txt, marcar_visto, abrir_base,
    exportar_bd as copiar_bd, modo_import_estricto,
    registrar_excepcion, relacion_memoria,
    resumen_import, ruta_icono, sin_html, tabla_familias_plana, tips_planos,
    validar_cliente, visto,
)

BG = "#eaf5eb"
CABECERA = "#14532d"
AZUL = "#2f9e54"
RAIL_BG = "#10472a"
RAIL_ON = "#2f9e54"
RAIL_FG = "#cde9d4"
SEC = "#3f5a47"     # texto secundario legible (contraste >= 4.5 sobre claro)
MAL = "#92400e"     # avisos de error legibles
BIEN = "#15803d"    # avisos de exito legibles
MAX_ADJ = 10        # maximo de casos adjuntos por pregunta

# tamano base de las fuentes nombradas de Tk (se captura una sola vez
# por proceso para que varias ventanas no se escalen en cadena)
_FUENTES_GLOBALES = {}


def _tag_estado(estado):
    return "estado_" + str(estado).replace(" ", "_")


_AVISO_RESPALDO = (
    "Antes de hacer cualquier cambio en la base de datos, guarda una copia "
    "de seguridad del archivo cifrado 'datos.bin'.\n\n"
    "Si algo sale mal, podrás restaurar esa copia."
)


def _ruta_datos_bin_tk():
    if getattr(sys, "frozen", False):
        from nucleo import dir_datos_usuario, OCULTO
        return os.path.join(dir_datos_usuario(), OCULTO)
    return os.path.join(BASE_DIR, "datos.bin")


def respaldar_datos_bin_tk(parent=None):
    """Crea una copia de datos.bin antes de modificar la base.

    Devuelve True si el respaldo se hizo o no había datos.bin; False si el
    usuario canceló o falló la copia.
    """
    import datetime
    import shutil

    origen = _ruta_datos_bin_tk()
    if not os.path.exists(origen):
        return True
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    destino = origen + ".bak." + timestamp
    aviso = (
        _AVISO_RESPALDO
        + "\n\nSe creará automáticamente esta copia:\n"
        + destino
        + "\n\n¿Crear la copia y continuar?"
    )
    if not messagebox.askyesno("Respaldar base de datos antes de cambiar",
                               aviso, parent=parent):
        return False
    try:
        shutil.copy2(origen, destino)
        return True
    except OSError as exc:
        messagebox.showerror(
            "No se pudo hacer el respaldo",
            "No se pudo copiar la base de datos cifrada.\n\n"
            "Origen: %s\nDestino: %s\nError: %s\n\n"
            "Copia manualmente datos.bin antes de continuar."
            % (origen, destino, exc),
            parent=parent,
        )
        return False


class Tooltip:
    """Tooltip con el atajo de teclado de un boton o control."""

    def __init__(self, widget, texto, atajo=None):
        self.widget = widget
        self.texto = texto
        self.atajo = atajo
        self.tip = None
        widget.bind("<Enter>", self._entrar)
        widget.bind("<Leave>", self._salir)

    def _texto_completo(self):
        if self.atajo:
            return self.texto + "   (" + self.atajo + ")"
        return self.texto

    def _entrar(self, _event=None):
        if self.tip is not None:
            return
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_attributes("-topmost", True)
        self.tip.wm_geometry("+%d+%d" % (x, y))
        lbl = tk.Label(
            self.tip,
            text=self._texto_completo(),
            justify=tk.LEFT,
            bg="#ffffe0",
            fg="#333333",
            relief=tk.SOLID,
            borderwidth=1,
            font=("Segoe UI", 9),
        )
        lbl.pack(ipadx=4, ipady=2)

    def _salir(self, _event=None):
        if self.tip is not None:
            self.tip.destroy()
            self.tip = None


class App(tk.Tk):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.rows = []
        self._adjuntos = []
        self.orden_col = None
        self.orden_dir = 1
        self.pref = preferencias.cargar()
        try:
            self.escala = int(self.pref.get("escala") or 100)
        except (TypeError, ValueError):
            self.escala = 100
        self.densidad = self.pref.get("densidad") or "comoda"
        self.idioma = self.pref.get("idioma") or "es"
        idioma.establecer_idioma(self.idioma, guardar=False)
        idioma.registrar_cambiador(self._aplicar_idioma_tk)
        self.title(idioma.t("app.titulo"))
        self.geometry(self._geometria_inicial())
        self.minsize(980, 620)
        self.configure(bg=BG)
        self._iconos = {}
        self.title(self.title() + " - " + MARCA)
        # icono de la barra de titulo (logo de Yasoft recoloreado)
        try:
            _ruta_logo = ruta_icono("logo", 48)
            if _ruta_logo:
                self._iconos["titulo"] = tk.PhotoImage(file=_ruta_logo)
                self.iconphoto(self, self._iconos["titulo"])
        except tk.TclError:
            pass

        estilo = ttk.Style(self)
        try:
            estilo.theme_use("vista")
        except tk.TclError:
            pass

        # ---------------- barra de menus + botones principales
        barra = tk.Frame(self, bg=CABECERA)
        barra.pack(side="top", fill="x")
        tk.Label(barra, text="\U0001f527  " + idioma.t("app.subtitulo"),
                 bg=CABECERA, fg="white",
                 font=("Segoe UI", 16, "bold")).pack(side="left", padx=14, pady=8)
        tk.Label(barra, text=idioma.t("app.subtitulo"),
                 bg=CABECERA, fg="#a9d9b6", font=("Segoe UI", 9)).pack(side="left")
        def _bar(texto, ico, color, accion, activo=None, atajo=None):
            btn = tk.Button(barra, text=texto, image=self._icono(ico, 24),
                            compound="left", bg=color, fg="white",
                            activebackground=activo or color,
                            activeforeground="white", relief="flat", bd=0,
                            font=("Segoe UI", 9, "bold"), padx=12, pady=6,
                            cursor="hand2", command=accion)
            Tooltip(btn, texto, atajo)
            return btn

        # 4 acciones principales visibles (siempre con su texto)
        _bar("\U0001f50d  " + idioma.t("btn.buscar"), "buscar", AZUL, self.buscar,
             "#268545", "Ctrl+F").pack(side="right", padx=(6, 0), pady=6)
        _bar(idioma.t("btn.nuevo_caso"), "agregar", "#16a34a", self.agregar,
             atajo="Ctrl+N").pack(side="right", pady=6)
        _bar("\U0001f517  " + idioma.t("btn.importar"), "importar", "#1f6b3a", self.importar_txt,
             "#2f8f4d", "Ctrl+I").pack(side="right", padx=6, pady=6)
        _bar("\U0001f4e4  " + idioma.t("btn.exportar"), "csv", "#1f6b3a", self.exportar,
             "#2f8f4d", "Ctrl+E").pack(side="right", padx=6, pady=6)

        # ---------------- barra de menus completa
        self._menu_principal = tk.Menu(self, bd=0, tearoff=0)
        def _submenu():
            return tk.Menu(self._menu_principal, tearoff=0,
                           bg="#0f2b18", fg="#dcf5e2",
                           activebackground="#2f8f4d",
                           activeforeground="white", bd=0,
                           font=("Segoe UI", 9))
        def _item(m, texto, accion, atajo=None):
            m.add_command(label=texto, command=accion,
                          accelerator=atajo or "")

        m_sis = _submenu()
        _item(m_sis, idioma.t("btn.licencia") + "...", self.gestionar_licencia)
        _item(m_sis, idioma.t("btn.apariencia") + "...", self._dialogo_apariencia)
        _item(m_sis, idioma.t("menu.actualizaciones"),
              self._comprobar_actualizaciones)
        m_sis.add_separator()
        _item(m_sis, idioma.t("btn.cerrar"), self._salir, "Ctrl+Q")
        self._menu_principal.add_cascade(label=idioma.t("menu.sistema"), menu=m_sis)

        m_datos = _submenu()
        _item(m_datos, idioma.t("btn.buscar"), self.buscar, "Ctrl+F")
        _item(m_datos, idioma.t("label.limpiar_filtros"), self.limpiar, "Ctrl+L")
        _item(m_datos, idioma.t("label.buscar_flash"), self.buscar_flash, "Ctrl+D")
        self._menu_principal.add_cascade(label=idioma.t("menu.datos"), menu=m_datos)

        m_reg = _submenu()
        _item(m_reg, idioma.t("btn.nuevo_caso"), self.agregar, "Ctrl+N")
        _item(m_reg, idioma.t("btn.editar"), self.editar, "Ctrl+Shift+E")
        _item(m_reg, idioma.t("btn.importar") + " TXT", self.importar_txt, "Ctrl+I")
        self._menu_principal.add_cascade(label=idioma.t("menu.registrar"), menu=m_reg)

        m_exp = _submenu()
        _item(m_exp, idioma.t("btn.exportar") + " CSV", self.exportar, "Ctrl+E")
        _item(m_exp, idioma.t("btn.exportar") + " Excel", self.exportar_xlsx)
        _item(m_exp, idioma.t("btn.copiar") + " ficha", self.copiar)
        _item(m_exp, idioma.t("btn.copia_bd"), self.exportar_bd)
        self._menu_principal.add_cascade(label=idioma.t("menu.exportar"), menu=m_exp)

        m_ayu = _submenu()
        _item(m_ayu, idioma.t("tour.titulo"), self.mostrar_tour_tk)
        _item(m_ayu, idioma.t("btn.acerca"), self._ayuda, "F1")
        m_ayu.add_separator()
        _item(m_ayu, idioma.t("btn.acerca") + "...", self._acerca_de)
        self._menu_principal.add_cascade(label=idioma.t("menu.ayuda"), menu=m_ayu)
        self.config(menu=self._menu_principal)

        # atajos de teclado (en el menu solo se ven escritos)
        for secuencia, accion in (
            ("<Control-f>", lambda _e: self.buscar()),
            ("<Control-l>", lambda _e: self.limpiar()),
            ("<Control-d>", lambda _e: self.buscar_flash()),
            ("<Control-n>", lambda _e: self.agregar()),
            ("<Control-Shift-e>", lambda _e: self.editar()),
            ("<Control-i>", lambda _e: self.importar_txt()),
            ("<Control-e>", lambda _e: self.exportar()),
            ("<F1>", lambda _e: self._ayuda()),
            ("<Control-q>", lambda _e: self._salir()),
        ):
            self.bind_all(secuencia, accion)

# ---------------- resumen
        resumen = tk.Frame(self, bg=BG)
        resumen.pack(side="top", fill="x", padx=12, pady=(10, 0))
        self.chips = {}
        for clave, prefijo, color in (("total", "\U0001f4e6", AZUL),
                                      ("reparado", "\u2713", "#16a34a"),
                                      ("no_reparado", "\u2717", "#dc2626"),
                                      ("en_proceso", "\u2026", "#d97706")):
            lbl = tk.Label(resumen, text=prefijo + " \u2026", bg=color, fg="white",
                           font=("Segoe UI", 9, "bold"), padx=14, pady=5)
            lbl.pack(side="left", padx=(0, 8))
            self.chips[clave] = lbl

        # ---------------- rail lateral con iconos
        rail = tk.Frame(self, bg=RAIL_BG, width=214)
        rail.pack(side="left", fill="y")
        rail.pack_propagate(False)
        tk.Label(rail, text=MARCA, bg=RAIL_BG, fg="white", justify="left",
                 wraplength=168,
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=14,
                                                     pady=(18, 14))
        self._rail_frame = rail

        nb = ttk.Notebook(self)
        self.nb = nb
        self._tab_soluciones(nb)
        self.tab_clientes = self._tab_clientes(nb)
        self.tab_marcas = self._tab_aux(nb, idioma.t("tab.marcas"),
                                        ("nombre", "pais_origen", "sitio_web",
                                         "confiabilidad"),
                                        (idioma.t("tab.marca"), idioma.t("tab.pais"),
                                         idioma.t("tab.sitio"), idioma.t("tab.confiabilidad")))
        self.tab_herr = self._tab_herramientas(nb)
        self._tab_tips(nb)
        self._tab_estadisticas(nb)
        self._tab_asistente(nb)
        nb.pack(side="left", fill="both", expand=True, padx=12, pady=10)

        self._botones_rail = []
        secciones_rail = {idioma.t("tab.soluciones"): "TRABAJO",
                          idioma.t("tab.clientes"): "CATALOGO",
                          idioma.t("tab.tips"): "ANALISIS",
                          idioma.t("tab.asistente"): "ASISTENTE"}
        for i, (ico, texto) in enumerate((
                ("soluciones", idioma.t("tab.soluciones")),
                ("clientes", idioma.t("tab.clientes")),
                ("marcas", idioma.t("tab.marcas")),
                ("herramientas", idioma.t("tab.herramientas")),
                ("tips", idioma.t("tab.tips")),
                ("estadisticas", idioma.t("tab.estadisticas")),
                ("flash", idioma.t("tab.asistente")))):
            seccion = secciones_rail.get(texto)
            if seccion:
                if self._botones_rail:
                    tk.Frame(rail, bg="#3f7a55", height=1).pack(
                        fill="x", padx=14, pady=(8, 6))
                tk.Label(rail, text=seccion, bg=RAIL_BG, fg="#7fbf92",
                         font=("Segoe UI", 8, "bold"), anchor="w").pack(
                    anchor="w", padx=16, pady=(0, 2))
            b = tk.Button(rail, text="  " + texto, image=self._icono(ico, 48),
                          compound="left", bg=RAIL_BG, fg=RAIL_FG,
                          activebackground="#1c6b3f", activeforeground="white",
                          relief="flat", bd=0, anchor="w", padx=12, pady=12,
                          font=("Segoe UI", 10), cursor="hand2",
                          command=lambda i=i: self._ir_a(i))
            b.pack(fill="x", padx=10, pady=2)
            self._botones_rail.append(b)
        nb.bind("<<NotebookTabChanged>>", self._sincronizar_rail)
        self._sincronizar_rail()

        # atajos/ventana
        self.bind("<F1>", self._atajo_ayuda)
        self.protocol("WM_DELETE_WINDOW", self._salir)

        self.bar = tk.Label(self, anchor="w", bg=CABECERA, fg="white",
                            font=("Segoe UI", 9), padx=10, pady=5)
        self.bar.pack(side="bottom", fill="x")
        if os.path.exists(_ruta_datos_bin_tk()):
            self.bar.config(
                text="  " + idioma.t("msg.respaldo_obligatorio"))

        self.cargar_filtros()
        self.cargar_tablas_aux()
        self.buscar()
        self.actualizar_resumen()

        self._anchos_defecto = {"soluciones": [c[2] for c in COLS],
                                "herramientas": [200, 80, 110, 380, 100, 170]}
        self._base_fuentes = {}
        self._base_tags = {}
        self._escalados = set()
        self._base_nombrados = {}
        for _nombre in ("TkDefaultFont", "TkTextFont", "TkHeadingFont",
                        "TkMenuFont", "TkFixedFont", "TkCaptionFont",
                        "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont"):
            try:
                _actual = tkfont.nametofont(_nombre).actual("size")
            except Exception:
                continue
            self._base_nombrados[_nombre] = _FUENTES_GLOBALES.setdefault(
                _nombre, _actual)
        self._registrar_fuentes(self)
        self.aplicar_escala(self.escala)
        self._restaurar_columnas()
        try:
            self.nb.select(int(self.pref.get("pestana") or 0))
        except Exception:
            pass
        self.after(200, self._restaurar_sash)
        self.bind_all("<Map>", self._mapa_escala, add="+")
        self.bind_all("<Control-plus>", lambda _e: self._zoom(1))
        self.bind_all("<Control-equal>", lambda _e: self._zoom(1))
        self.bind_all("<Control-minus>", lambda _e: self._zoom(-1))
        self.bind_all("<Control-Key-0>",
                      lambda _e: (self.aplicar_escala(100, guardar=True),
                                  "break")[1])

    def _aplicar_idioma_tk(self, codigo):
        """Reetiqueta a UI do tkinter quando o idioma muda."""
        self.idioma = codigo
        try:
            self.title(idioma.t("app.titulo") + " - " + MARCA)
        except Exception:
            pass
        # reetiquetar barra superior
        try:
            # busca o frame da barra (primeiro filho)
            for w in self.winfo_children():
                if isinstance(w, tk.Frame):
                    break
            else:
                w = None
        except Exception:
            w = None
        # reetiquetar janela principal e dialogos abertos
        for dlg in getattr(self, "_abertos", []):
            try:
                dlg._aplicar_idioma(codigo)
            except Exception:
                pass

    def mostrar_tour_tk(self):
        """Tour guiado paso a paso para usuarios nuevos (tkinter)."""
        dlg = tk.Toplevel(self)
        dlg.title(idioma.t("tour.titulo"))
        dlg.transient(self)
        dlg.grab_set()
        dlg.geometry("600x420")
        frm = tk.Frame(dlg, bg="#ffffff")
        frm.pack(fill="both", expand=True, padx=24, pady=20)

        lbl_tit = tk.Label(frm, bg="#ffffff", font=("Segoe UI", 14, "bold"))
        lbl_tit.pack(anchor="w")
        lbl_num = tk.Label(frm, bg="#ffffff", fg="#10b981",
                           font=("Segoe UI", 10, "bold"))
        lbl_num.pack(anchor="w", pady=(4, 10))
        txt = tk.Label(frm, bg="#ffffff", fg="#64748b",
                       wraplength=540, justify="left", font=("Segoe UI", 11))
        txt.pack(anchor="w", pady=(0, 20))
        txt.pack_configure(expand=True)

        pasos_tour = [
            (idioma.t("tour.paso1.titulo"), idioma.t("tour.paso1.texto")),
            (idioma.t("tour.paso2.titulo"), idioma.t("tour.paso2.texto")),
            (idioma.t("tour.paso3.titulo"), idioma.t("tour.paso3.texto")),
            (idioma.t("tour.paso4.titulo"), idioma.t("tour.paso4.texto")),
            (idioma.t("tour.paso5.titulo"), idioma.t("tour.paso5.texto")),
        ]
        total = len(pasos_tour)
        estado = {"i": 0}

        def refrescar():
            titu, cuerpo = pasos_tour[estado["i"]]
            lbl_tit.config(text=titu)
            lbl_num.config(text="Paso %d de %d" % (estado["i"] + 1, total))
            txt.config(text=cuerpo)
            b_ant.config(state="normal" if estado["i"] > 0 else "disabled")
            if estado["i"] == total - 1:
                b_sig.config(text=idioma.t("btn.cerrar"))
            else:
                b_sig.config(text=idioma.t("tour.siguiente"))

        def siguiente():
            if estado["i"] < total - 1:
                estado["i"] += 1
                refrescar()
            else:
                dlg.destroy()

        def anterior():
            if estado["i"] > 0:
                estado["i"] -= 1
                refrescar()

        btnf = tk.Frame(frm, bg="#ffffff")
        btnf.pack(anchor="e", pady=(16, 0))
        b_ant = tk.Button(btnf, text=idioma.t("tour.anterior"),
                          command=anterior, bg="#f1f5f9", fg="#334155",
                          relief="flat", padx=16, pady=4)
        b_ant.pack(side="left", padx=(0, 8))
        b_ant.config(state="disabled")
        b_sig = tk.Button(btnf, text=idioma.t("tour.siguiente"),
                          command=siguiente, bg="#10b981", fg="white",
                          relief="flat", padx=16, pady=4)
        b_sig.pack(side="left")

        refrescar()

    # ---------------- apariencia, zoom y persistencia del diseno
    def _geometria_inicial(self):
        geo = str(self.pref.get("geometria") or "")
        m = re.match(r"^(\d+)x(\d+)\+(-?\d+)\+(-?\d+)$", geo)
        if m:
            ancho, alto, x, y = (int(v) for v in m.groups())
            pant_w = self.winfo_screenwidth()
            pant_h = self.winfo_screenheight()
            if (800 <= ancho <= pant_w and 560 <= alto <= pant_h
                    and -50 <= x <= pant_w - 200
                    and -20 <= y <= pant_h - 200):
                return "%dx%d+%d+%d" % (ancho, alto, x, y)
        return "1280x800"

    def _parse_fuente(self, spec):
        try:
            datos = tkfont.Font(root=self, font=spec).actual()
        except Exception:
            return None
        return (datos["family"], datos["size"], datos["weight"],
                datos["slant"], datos["underline"], datos["overstrike"])

    def _registrar_fuentes(self, raiz):
        pila = [raiz]
        while pila:
            w = pila.pop()
            try:
                pila.extend(w.winfo_children())
            except Exception:
                pass
            clave = str(w)
            try:
                spec = w.cget("font")
            except Exception:
                spec = ""
            if spec and any(ch.isdigit() for ch in str(spec)):
                if clave not in self._base_fuentes:
                    base = self._parse_fuente(spec)
                    if base:
                        self._base_fuentes[clave] = base
            if isinstance(w, tk.Text):
                for tag in w.tag_names():
                    if (clave, tag) in self._base_tags:
                        continue
                    try:
                        spec = w.tag_cget(tag, "font")
                    except Exception:
                        spec = ""
                    if spec:
                        base = self._parse_fuente(spec)
                        if base:
                            self._base_tags[(clave, tag)] = base

    def _tupla_fuente(self, base):
        familia, tam, peso, slant, sub, over = base
        if tam and tam > 0:
            tam = max(7, int(round(tam * self.escala / 100.0)))
        est = []
        if peso and peso != "normal":
            est.append(peso)
        if slant and slant != "roman":
            est.append(slant)
        if sub:
            est.append("underline")
        if over:
            est.append("overstrike")
        return (familia, tam, " ".join(est)) if est else (familia, tam)

    def _aplicar_fuentes(self):
        for nombre, base in list(self._base_nombrados.items()):
            try:
                tkfont.nametofont(nombre).configure(
                    size=max(7, int(round(base * self.escala / 100.0))))
            except Exception:
                pass
        for clave, base in list(self._base_fuentes.items()):
            try:
                w = self.nametowidget(clave)
                if w.winfo_exists():
                    w.configure(font=self._tupla_fuente(base))
            except Exception:
                pass
        for (clave, tag), base in list(self._base_tags.items()):
            try:
                w = self.nametowidget(clave)
                if w.winfo_exists():
                    w.tag_configure(tag, font=self._tupla_fuente(base))
            except Exception:
                pass

    def aplicar_escala(self, escala, guardar=False):
        escala = int(escala)
        if escala not in preferencias.ESCALAS:
            escala = min(preferencias.ESCALAS,
                         key=lambda e: abs(e - escala))
        self.escala = escala
        self._aplicar_fuentes()
        self._aplicar_densidad()
        if guardar:
            self._guardar_diseno()

    def _aplicar_densidad(self):
        alto = 22 if self.densidad == "compacta" else 28
        relleno = (8, 3) if self.densidad == "compacta" else (12, 6)
        try:
            estilo = ttk.Style(self)
            estilo.configure("Treeview", rowheight=alto)
            estilo.configure("TNotebook.Tab", padding=relleno)
        except tk.TclError:
            pass

    def _mapa_escala(self, evento):
        try:
            top = evento.widget.winfo_toplevel()
        except Exception:
            return
        if top is self:
            return
        clave = str(top)
        if clave in self._escalados:
            return
        self._escalados.add(clave)
        self.after(40, lambda t=top: self._escalar_ventana(t))

    def _escalar_ventana(self, top):
        try:
            if top.winfo_exists():
                self._registrar_fuentes(top)
                self._aplicar_fuentes()
        except Exception:
            pass

    def _tam(self, base):
        return max(7, int(round(base * self.escala / 100.0)))

    def _autoajustar_arbol(self, arbol, tope=360):
        fuente = tkfont.Font(root=self, font=("Segoe UI", self._tam(9)))
        for col in arbol["columns"]:
            ancho = fuente.measure(str(arbol.heading(col)["text"]))
            for iid in arbol.get_children():
                ancho = max(ancho, fuente.measure(str(arbol.set(iid, col))))
            arbol.column(col, width=min(tope, max(60, ancho + 24)))

    def ajustar_columnas(self):
        self._autoajustar_arbol(self.tree)
        if getattr(self, "tab_herr", None) is not None:
            self._autoajustar_arbol(self.tab_herr)
        self._guardar_diseno()
        try:
            self.bar.configure(text="  Columnas ajustadas al contenido.")
        except Exception:
            pass

    def _doble_cabecera(self, evento):
        if self.tree.identify_region(evento.x, evento.y) == "separator":
            self._autoajustar_arbol(self.tree)
            self._guardar_diseno()
            return "break"

    def _doble_herr(self, evento):
        if self.tab_herr.identify_region(evento.x, evento.y) == "separator":
            self._autoajustar_arbol(self.tab_herr)
            self._guardar_diseno()
            return "break"
        self.herr_editar()

    def _anchos_arbol(self, arbol):
        return [int(arbol.column(c, "width")) for c in arbol["columns"]]

    def _columnas_actuales(self):
        datos = {}
        for clave, arbol in (("soluciones", getattr(self, "tree", None)),
                             ("herramientas", getattr(self, "tab_herr", None))):
            if arbol is not None:
                try:
                    datos[clave] = self._anchos_arbol(arbol)
                except tk.TclError:
                    pass
        return datos

    def _restaurar_columnas(self):
        guardadas = self.pref.get("columnas") or {}
        for clave, arbol in (("soluciones", getattr(self, "tree", None)),
                             ("herramientas", getattr(self, "tab_herr", None))):
            if arbol is None:
                continue
            anchos = guardadas.get(clave) or []
            if len(anchos) != len(arbol["columns"]):
                continue
            for col, ancho in zip(arbol["columns"], anchos):
                try:
                    arbol.column(col, width=int(ancho))
                except (tk.TclError, ValueError):
                    pass

    def _restaurar_sash(self):
        valores = self.pref.get("splitter") or []
        if len(valores) == 1:
            try:
                alto = self.pan.winfo_height()
                pos = int(valores[0])
                if alto >= 200 and 40 <= pos <= alto - 40:
                    self.pan.sashpos(0, pos)
            except Exception:
                pass

    def _guardar_diseno(self):
        try:
            datos = preferencias.cargar()
            try:
                estado = self.state()
            except Exception:
                estado = "normal"
            datos["maximizado"] = estado == "zoomed"
            if estado == "normal":
                datos["geometria"] = self.geometry()
            datos["escala"] = self.escala
            datos["densidad"] = self.densidad
            try:
                datos["pestana"] = self.nb.index(self.nb.select())
            except Exception:
                pass
            datos["columnas"] = self._columnas_actuales()
            try:
                alto = self.pan.winfo_height()
                pos = int(self.pan.sashpos(0))
                if alto >= 200 and 40 <= pos <= alto - 40:
                    datos["splitter"] = [pos]
            except Exception:
                pass
            preferencias.guardar(datos)
        except Exception:
            pass

    def _zoom(self, paso):
        escalas = preferencias.ESCALAS
        actual = min(range(len(escalas)),
                     key=lambda i: abs(escalas[i] - self.escala))
        self.aplicar_escala(escalas[max(0, min(len(escalas) - 1,
                                               actual + paso))], guardar=True)
        return "break"

    def _dialogo_apariencia(self):
        top = tk.Toplevel(self)
        top.title(idioma.t("btn.apariencia") + " - " + MARCA)
        top.transient(self)
        top.geometry("520x330")
        marco = ttk.Frame(top, padding=16)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text=idioma.t("pref.escala"),
                  font=("Segoe UI", 10, "bold")).pack(anchor="w")
        cb = ttk.Combobox(marco, state="readonly", width=12,
                          values=[str(e) + " %" for e in preferencias.ESCALAS])
        cb.set(str(self.escala) + " %")
        cb.pack(anchor="w", pady=(2, 10))
        ttk.Label(marco, text=idioma.t("pref.densidad"),
                  font=("Segoe UI", 10, "bold")).pack(anchor="w")
        cd = ttk.Combobox(marco, state="readonly", width=12,
                          values=("Comoda", "Compacta"))
        cd.set("Compacta" if self.densidad == "compacta" else "Comoda")
        cd.pack(anchor="w", pady=(2, 10))

        ttk.Label(marco, text="Idioma",
                  font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ci = ttk.Combobox(marco, state="readonly", width=12,
                          values=list(idioma.IDIOMAS_SOPORTADOS.values()))
        ci.set(idioma.IDIOMAS_SOPORTADOS.get(self.idioma, "Español"))
        ci.pack(anchor="w", pady=(2, 10))

        def cambiar_idioma(_evento=None):
            nombre = ci.get()
            codigo = next((k for k, v in idioma.IDIOMAS_SOPORTADOS.items()
                           if v == nombre), "es")
            if codigo != self.idioma:
                idioma.establecer_idioma(codigo)

        ci.bind("<<ComboboxSelected>>", cambiar_idioma)

        def cambiar(_evento=None):
            self.densidad = ("compacta" if cd.get().lower().startswith("compact")
                             else "comoda")
            self.aplicar_escala(int(cb.get().split()[0]), guardar=True)

        cb.bind("<<ComboboxSelected>>", cambiar)
        cd.bind("<<ComboboxSelected>>", cambiar)
        fila = ttk.Frame(marco)
        fila.pack(fill="x", pady=(6, 0))
        ttk.Button(fila, text=idioma.t("btn.ajustar_columnas"),
                   command=self.ajustar_columnas).pack(side="left")
        ttk.Button(fila, text=idioma.t("btn.restaurar_diseno"),
                   command=lambda: (self.restaurar_diseno(),
                                    top.destroy())).pack(side="left", padx=6)
        ttk.Button(fila, text="Cerrar",
                   command=top.destroy).pack(side="right")
        ttk.Label(marco, text=idioma.t("msg.diseno_recordado"),
                  foreground=SEC, wraplength=460,
                  justify="left").pack(anchor="w", pady=(14, 0))

    def restaurar_diseno(self):
        if not messagebox.askyesno("Restaurar diseno",
                                   "Se restablecen la ventana, el tamano de "
                                   "letra, la densidad y las columnas.\n\n"
                                   "Los datos de la base no se tocan. "
                                   "¿Continuar?"):
            return
        preferencias.reiniciar()
        self.escala = 100
        self.densidad = "comoda"
        self.aplicar_escala(100)
        defecto = self._anchos_defecto
        for clave, arbol in (("soluciones", getattr(self, "tree", None)),
                             ("herramientas", getattr(self, "tab_herr", None))):
            anchos = defecto.get(clave) or []
            if arbol is not None and len(anchos) == len(arbol["columns"]):
                for col, ancho in zip(arbol["columns"], anchos):
                    arbol.column(col, width=int(ancho))
        try:
            self.pan.sashpos(0, 420)
        except Exception:
            pass
        try:
            self.nb.select(0)
        except Exception:
            pass
        self.geometry("1280x800")
        self._guardar_diseno()
        try:
            self.bar.configure(text="  Diseno restaurado.")
        except Exception:
            pass

    def _salir(self):
        """Al salir se guarda el diseno y se vuelca la base."""
        self._guardar_diseno()
        try:
            self.db.guardar_oculto()
        except Exception:
            registrar_excepcion(traceback.format_exc())
        self.destroy()

    # ---------------- construccion
    def _tab_soluciones(self, nb):
        tab = ttk.Frame(nb)
        nb.add(tab, text=idioma.t("tab.soluciones"))

        filtros = ttk.LabelFrame(tab, text=idioma.t("label.filtros_busqueda"),
                                 padding=8)
        filtros.pack(fill="x", padx=8, pady=8)
        fila1 = ttk.Frame(filtros)
        fila1.pack(fill="x")
        self.cb_marca = self._combo(fila1, idioma.t("label.marca"), 18)
        self.cb_ctrl = self._combo(fila1, idioma.t("label.controlador"), 18)
        self.cb_part = self._combo(fila1, idioma.t("label.part_number"), 18)
        self.cb_flash = self._combo(fila1, idioma.t("label.flash_id"), 18)

        # boton para mostrar/ocultar filtros secundarios
        self.b_mas_filtros = ttk.Button(
            filtros, text=idioma.t("label.mas_filtros"), command=self._alternar_filtros_tk)
        self.b_mas_filtros.pack(anchor="w", pady=(4, 0))

        # fila2 plegable (Capacidad, Herramienta, Estado, Limite)
        self.fila2 = ttk.Frame(filtros)
        self.cb_cap = self._combo(self.fila2, idioma.t("label.capacidad"), 12)
        self.cb_herr = self._combo(self.fila2, idioma.t("label.herramienta"), 20)
        self.cb_estado = self._combo(self.fila2, idioma.t("label.estado"), 14)
        self.cb_estado["values"] = ("", "Reparado", "En proceso", "No reparado")
        self.cb_limite = self._combo(self.fila2, idioma.t("label.limite"), 8)
        self.cb_limite["values"] = ("100", "250", "500", "1000", "Todas")
        self.cb_limite.set("500")
        for cb in (self.cb_cap, self.cb_herr, self.cb_estado, self.cb_limite):
            cb.bind("<<ComboboxSelected>>", lambda e: self.buscar())
        self._filtros_avanzados = [self.cb_cap, self.cb_herr,
                                   self.cb_estado, self.cb_limite]
        self.fila2.pack_forget()  # oculta por defecto

        for cb in (self.cb_marca, self.cb_ctrl, self.cb_cap, self.cb_herr,
                   self.cb_part, self.cb_flash):
            cb.bind("<<ComboboxSelected>>", lambda e: self.buscar())

        marco_txt = ttk.Frame(tab)
        marco_txt.pack(fill="x", padx=8)
        ttk.Label(marco_txt, text=idioma.t("label.texto_libre")).pack(side="left", padx=(0, 4))
        self.txt = ttk.Entry(marco_txt)
        self.txt.pack(side="left", fill="x", expand=True)
        self.txt.bind("<Return>", lambda e: self.buscar())

        pan = ttk.Panedwindow(tab, orient="vertical")
        pan.pack(fill="both", expand=True, padx=8, pady=8)
        self.pan = pan

        columnas = tuple(c[0] for c in COLS)
        marco_arbol = ttk.Frame(pan)
        self.tree = ttk.Treeview(marco_arbol, columns=columnas,
                                 show="headings", height=16,
                                 selectmode="browse")
        for col, _, ancho in COLS:
            self.tree.heading(col, text=idioma.t("tabla.columna." + col),
                              command=lambda c=col: self.ordenar(c))
            self.tree.column(col, width=ancho, anchor="w", stretch=False)
        for estado, (bg, fg) in ESTADO_STYLE.items():
            self.tree.tag_configure(_tag_estado(estado), background=bg,
                                    foreground=fg, font=("Segoe UI", 9, "bold"))
        self.tree.tag_configure("falsa", foreground="#b91c1c",
                                font=("Segoe UI", 9, "bold"))
        self.tree.tag_configure("par", font=("Segoe UI", 9))
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.detalle())
        self.tree.bind("<Double-1>", self._doble_cabecera, add="+")
        scr_y = ttk.Scrollbar(marco_arbol, orient="vertical",
                              command=self.tree.yview)
        scr_x = ttk.Scrollbar(marco_arbol, orient="horizontal",
                              command=self.tree.xview)
        self.tree.configure(yscrollcommand=scr_y.set,
                            xscrollcommand=scr_x.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scr_y.grid(row=0, column=1, sticky="ns")
        scr_x.grid(row=1, column=0, sticky="ew")
        marco_arbol.rowconfigure(0, weight=1)
        marco_arbol.columnconfigure(0, weight=1)
        pan.add(marco_arbol, weight=3)

        bajo = ttk.Frame(pan)
        pan.add(bajo, weight=2)
        tk.Label(bajo, text="\U0001f4cb  " + idioma.t("msg.ficha_caso"), bg=BG,
                 fg=CABECERA, anchor="w", font=("Segoe UI", 10, "bold")).pack(fill="x")
        botones = ttk.Frame(bajo)
        botones.pack(fill="x")
        ttk.Button(botones, text="\U0001f4cb  " + idioma.t("btn.copiar"), width=14,
                   command=self.copiar).pack(side="left")
        ttk.Button(botones, text="\U0001f9f9  " + idioma.t("label.limpiar_filtros"), width=16,
                   command=self.limpiar).pack(side="left", padx=6)
        self.det = tk.Text(bajo, wrap="word", bg="#fbfffb", bd=1,
                           relief="solid", font=("Segoe UI", 10))
        self.det.pack(fill="both", expand=True, pady=(4, 0))
        self.det.tag_configure("titulo", font=("Segoe UI", 12, "bold"),
                               foreground=CABECERA)
        self.det.tag_configure("campo", foreground="#475569")
        self.det.tag_configure("aviso", foreground="#b91c1c",
                               font=("Segoe UI", 10, "bold"))
        self.det.tag_configure("tip", font=("Segoe UI", 10))

    def _combo(self, padre, etiqueta, ancho):
        marco = ttk.Frame(padre)
        marco.pack(side="left", padx=(0, 10))
        ttk.Label(marco, text=etiqueta, font=("Segoe UI", 9, "bold")).pack(
            side="left", padx=(0, 4))
        cb = ttk.Combobox(marco, width=ancho)
        cb.pack(side="left")
        return cb

    def _tab_aux(self, nb, titulo, campos, cabeceras):
        tab = ttk.Frame(nb)
        nb.add(tab, text=titulo)
        arbol = ttk.Treeview(tab, columns=campos, show="headings")
        for campo, cab in zip(campos, cabeceras):
            arbol.heading(campo, text=cab)
            arbol.column(campo, width=110 if campo == "confiabilidad" else 200,
                         stretch=(campo in ("descripcion", "sitio_web")))
        arbol.tag_configure("negrita", font=("Segoe UI", 10, "bold"))
        arbol.pack(fill="both", expand=True, padx=8, pady=8)
        return arbol

    # ---------------- pestana de herramientas (CRUD)
    def _tab_herramientas(self, nb):
        tab = ttk.Frame(nb)
        nb.add(tab, text=idioma.t("tab.herramientas"))
        ttk.Label(tab, text="  Herramientas USB y MicroSD",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=8,
                                                       pady=(8, 0))
        ttk.Label(tab, text="MPTools, utilidades de diagnostico y de gestion. "
                            "En el menu Ayuda puedes comprobar sus versiones "
                            "contra la web y agregar las que falten.",
                  foreground=SEC).pack(anchor="w", padx=8, pady=(0, 2))

        barra = ttk.Frame(tab)
        barra.pack(fill="x", padx=8, pady=(8, 4))
        self.b_herr_add = ttk.Button(barra, text=idioma.t("btn.agregar"),
                                     command=self.herr_agregar)
        self.b_herr_add.pack(side="left", padx=(0, 4))
        self.b_herr_edit = ttk.Button(barra, text=idioma.t("btn.editar"),
                                      command=self.herr_editar)
        self.b_herr_edit.pack(side="left", padx=4)
        self.b_herr_del = ttk.Button(barra, text=idioma.t("btn.borrar"),
                                     command=self.herr_borrar)
        self.b_herr_del.pack(side="left", padx=4)
        ttk.Label(barra, text=idioma.t("label.buscar")).pack(side="left", padx=(16, 4))
        self.txt_herr = ttk.Entry(barra, width=34)
        self.txt_herr.pack(side="left")
        self.txt_herr.bind("<KeyRelease>", lambda _e: self.pintar_herr())

        marco = ttk.Frame(tab)
        marco.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        cols = ("nombre", "version", "categoria", "descripcion",
                "sistema_operativo", "url")
        anchos = (200, 80, 110, 380, 100, 170)
        self.tab_herr = ttk.Treeview(marco, columns=cols, show="headings",
                                     height=14, selectmode="browse")
        for c, a in zip(cols, anchos):
            self.tab_herr.heading(c, text=c.replace("sistema_operativo", "SO")
                                  .replace("nombre", "Herramienta")
                                  .replace("categoria", "Categoria")
                                  .replace("url", "Web"))
            self.tab_herr.column(c, width=a, anchor="w")
        scr_y = ttk.Scrollbar(marco, orient="vertical",
                              command=self.tab_herr.yview)
        scr_x = ttk.Scrollbar(marco, orient="horizontal",
                              command=self.tab_herr.xview)
        self.tab_herr.configure(yscrollcommand=scr_y.set,
                                xscrollcommand=scr_x.set)
        scr_x.pack(side="bottom", fill="x")
        scr_y.pack(side="right", fill="y")
        self.tab_herr.pack(side="left", fill="both", expand=True)
        self.tab_herr.bind("<Double-1>", self._doble_herr)
        self._herr_filas = []
        self._herr_iids = {}
        return self.tab_herr

    def pintar_herr(self, *_args):
        """Repinta el listado de herramientas aplicando el filtro."""
        texto = ""
        if getattr(self, "txt_herr", None) is not None:
            texto = self.txt_herr.get().strip().lower()
        visibles = []
        for r in getattr(self, "_herr_filas", []):
            blob = " ".join(str(r.get(k) or "") for k in
                            ("nombre", "version", "categoria", "descripcion",
                             "sistema_operativo", "url"))
            if texto and texto not in blob.lower():
                continue
            visibles.append(r)
        for iid in self.tab_herr.get_children():
            self.tab_herr.delete(iid)
        self._herr_iids = {}
        for r in visibles:
            iid = self.tab_herr.insert("", "end", values=(
                r["nombre"], r.get("version") or "",
                r.get("categoria") or "", r.get("descripcion") or "",
                r.get("sistema_operativo") or "", r.get("url") or ""),
                tags=("negrita",))
            self._herr_iids[iid] = r

    def _herr_fila_actual(self):
        sel = self.tab_herr.selection()
        if not sel:
            return None
        return self._herr_iids.get(sel[0])

    def _herr_dialogo(self, fila=None):
        """Formulario modal; devuelve el diccionario o None si se cancela."""
        top = tk.Toplevel(self)
        top.title("Editar herramienta" if fila else "Agregar herramienta")
        top.transient(self)
        top.grab_set()
        marco = ttk.Frame(top, padding=12)
        marco.pack(fill="both", expand=True)
        campos = (("nombre", "Nombre *"), ("version", "Version"),
                  ("categoria", "Categoria"),
                  ("sistema_operativo", "Sistema operativo"),
                  ("url", "Pagina web"), ("descripcion", "Descripcion"))
        ed = {}
        for i, (k, label) in enumerate(campos):
            ttk.Label(marco, text=label).grid(row=i, column=0, sticky="w",
                                              pady=3)
            if k == "categoria":
                w = ttk.Combobox(marco, values=("",) + HERR_CATEGORIAS,
                                 width=42, state="readonly")
            else:
                w = ttk.Entry(marco, width=54)
            ed[k] = w
            w.grid(row=i, column=1, sticky="we", pady=3, padx=(10, 0))
        marco.columnconfigure(1, weight=1)
        if fila:
            for k, w in ed.items():
                valor = str(fila.get(k) or "")
                if isinstance(w, ttk.Combobox):
                    w.set(valor)
                else:
                    w.delete(0, "end")
                    w.insert(0, valor)
        resultado = {}

        def guardar():
            datos = {k: w.get().strip() for k, w in ed.items()}
            if not datos["nombre"]:
                messagebox.showwarning("Falta el nombre",
                                       "El nombre no puede quedar vacio.",
                                       parent=top)
                return
            resultado.update(datos)
            top.destroy()

        pie = ttk.Frame(marco)
        pie.grid(row=len(campos), column=0, columnspan=2, sticky="we",
                 pady=(12, 0))
        ttk.Button(pie, text="Guardar", command=guardar).pack(side="right")
        ttk.Button(pie, text="Cancelar", command=top.destroy).pack(
            side="right", padx=6)
        top.bind("<Return>", lambda _e: guardar())
        top.bind("<Escape>", lambda _e: top.destroy())
        top.wait_window(top)
        return resultado or None

    def herr_agregar(self):
        datos = self._herr_dialogo()
        if not datos:
            return
        if not respaldar_datos_bin_tk(self):
            return
        try:
            self.db.add_herramienta(datos)
        except Exception as exc:
            messagebox.showerror("Herramienta", str(exc))
            return
        self.cargar_tablas_aux()

    def herr_editar(self):
        fila = self._herr_fila_actual()
        if not fila:
            messagebox.showinfo("Sin seleccion",
                                "Selecciona primero una herramienta.")
            return
        datos = self._herr_dialogo(fila)
        if not datos:
            return
        if not respaldar_datos_bin_tk(self):
            return
        try:
            self.db.upd_herramienta(fila["id"], datos)
        except Exception as exc:
            messagebox.showerror("Herramienta", str(exc))
            return
        self.cargar_tablas_aux()

    def herr_borrar(self):
        fila = self._herr_fila_actual()
        if not fila:
            messagebox.showinfo("Sin seleccion",
                                "Selecciona primero una herramienta.")
            return
        if not messagebox.askyesno(
                "Borrar herramienta",
                "¿Borrar «%s» de la base de datos?\n\nLos casos guardados no "
                "se modifican: solo desaparece el listado." % fila["nombre"]):
            return
        if not respaldar_datos_bin_tk(self):
            return
        self.db.del_herramienta(fila["id"])
        self.cargar_tablas_aux()

    # ---------------- asistente IA
    def _tab_asistente(self, nb):
        tab = ttk.Frame(nb)
        nb.add(tab, text=idioma.t("tab.asistente"))

        cab = ttk.Frame(tab)
        cab.pack(fill="x", padx=8, pady=(8, 2))
        ttk.Label(cab, text=idioma.t("msg.asistente_titulo"),
                  font=("Segoe UI", 11, "bold")).pack(side="left")
        self.b_adj = ttk.Button(cab, text=idioma.t("btn.adjuntar_casos"),
                                command=self.elegir_casos_chat)
        self.b_adj.pack(side="right", padx=2)
        ttk.Button(cab, text=idioma.t("btn.limpiar"),
                   command=self.limpiar_chat).pack(side="right", padx=2)
        ttk.Button(cab, text=idioma.t("btn.configurar"),
                   command=self.configurar_asistente).pack(side="right", padx=2)

        fila_mod = ttk.Frame(tab)
        fila_mod.pack(fill="x", padx=8, pady=(0, 4))
        ttk.Label(fila_mod, text=idioma.t("modelo.label")).pack(side="left")
        self.cb_modelo_chat = ttk.Combobox(fila_mod, width=50,
                                           state="readonly")
        self.cb_modelo_chat.pack(side="left", padx=6)
        self.cb_modelo_chat.bind("<<ComboboxSelected>>",
                                 self._elegir_modelo_chat)
        ttk.Button(fila_mod, text=idioma.t("btn.recargar_lista"),
                   command=self.recargar_modelos_chat).pack(side="left")
        self._cargar_modelo_chat()

        self.lbl_estado_ia = ttk.Label(tab, text="", font=("Segoe UI", 9))
        self.lbl_estado_ia.pack(anchor="w", padx=8)
        self._pintar_estado_ia()

        ttk.Label(tab, text=idioma.t("msg.asistente_descripcion"),
                  foreground=SEC).pack(anchor="w", padx=8, pady=(0, 4))

        marco = ttk.Frame(tab)
        marco.pack(fill="both", expand=True, padx=8)
        self.chat = tk.Text(marco, wrap="word", bd=1, relief="solid",
                            bg="#f3faf4", fg="#1b2a1e",
                            insertbackground="#1b2a1e",
                            font=("Segoe UI", 10), state="disabled")
        scr = ttk.Scrollbar(marco, orient="vertical", command=self.chat.yview)
        self.chat.configure(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y")
        self.chat.pack(side="left", fill="both", expand=True)
        for tag, fondo, texto in (("usuario", "#2f9e54", "white"),
                                  ("asistente", "#e9f5ea", "#1b2a1e"),
                                  ("aviso", "#fdecec", "#b91c1c"),
                                  ("cab", None, "#14532d"),
                                  ("nota", None, SEC)):
            if fondo:
                self.chat.tag_configure(tag, background=fondo, foreground=texto,
                                        lmargin1=8, lmargin2=8, rmargin=8,
                                        spacing3=4)
            else:
                self.chat.tag_configure(tag, foreground=texto,
                                        lmargin1=8, lmargin2=8, rmargin=8,
                                        spacing3=4)
        self.chat.tag_configure("titulo", font=("Segoe UI", 9, "bold"))
        self._chat = []
        self._chat_extra = None
        self._razon_visible = set()
        self._proceso_chat = None
        self._cancelacion = None
        self._ultimo_envio = None
        self.pintar_chat()

        # Etiquetas quitables de casos adjuntos (encima del cuadro de escribir)
        self.fila_adjuntos = ttk.Frame(tab)
        self.fila_adjuntos.pack(fill="x", padx=8, pady=(2, 0))
        self.fila_adjuntos.pack_forget()
        self._lay_adjuntos = self.fila_adjuntos

        self.lbl_proceso = ttk.Label(tab, text="", foreground=SEC)
        self.lbl_proceso.pack(fill="x", padx=10)

        pie = ttk.Frame(tab)
        pie.pack(fill="x", padx=8, pady=(6, 8))
        self.txt_chat = tk.Text(pie, height=3, wrap="word", bd=1,
                                relief="solid", bg="#ffffff", fg="#1b2a1e",
                                insertbackground="#1b2a1e",
                                font=("Segoe UI", 10))
        self.txt_chat.pack(side="left", fill="both", expand=True, padx=(0, 6))
        self.txt_chat.bind("<Control-Return>", self._enviar_atajo)
        self.b_enviar = ttk.Button(pie, text="Enviar",
                                   command=self.enviar_chat)
        self.b_enviar.pack(side="right", fill="y")
        self.b_detener = ttk.Button(pie, text="Detener",
                                    command=self.detener_chat)
        self.b_reintentar = ttk.Button(pie, text="Reintentar",
                                       command=self.reintentar_chat)
        return tab

    def pintar_chat(self):
        if not hasattr(self, "chat"):
            return
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.tag_configure("sistema", foreground=SEC, lmargin1=8,
                                lmargin2=8, rmargin=8, spacing3=4)
        visibles = getattr(self, "_razon_visible", set())
        if not self._chat:
            self.chat.insert("end", "ASISTENTE DE REPARACION\n", "cab titulo")
            self.chat.insert(
                "end", "Pregunta sobre memorias USB, microSD, SSD, M.2 y "
                       "HDD: controladores, herramientas, tips y casos "
                       "parecidos a los tuyos.\n\n", "nota")
            self.chat.insert(
                "end", "La primera vez pulsa «Configurar» para poner tu "
                       "clave de IA y elegir el modelo, y ten la licencia "
                       "activada.\n", "nota")
        else:
            for i, m in enumerate(self._chat):
                rol = m.get("rol")
                texto = str(m.get("texto") or "")
                if rol == "usuario":
                    etiqueta, tag = "TU", "usuario"
                elif rol == "error":
                    etiqueta, tag = "AVISO", "aviso"
                elif rol == "sistema":
                    etiqueta, tag = "ESTADO", "sistema"
                else:
                    etiqueta, tag = "ASISTENTE", "asistente"
                self.chat.insert("end", etiqueta + "\n", tag + " titulo")
                self.chat.insert("end", texto + "\n", tag)
                razon = str(m.get("razon") or "")
                if razon and rol not in ("usuario", "error", "sistema"):
                    enlace = "razonlink%d" % i
                    self.chat.tag_configure(enlace, foreground=SEC,
                                            underline=True)
                    self.chat.tag_bind(
                        enlace, "<Button-1>",
                        lambda ev, k=i: self._alterna_razon(ev, k))
                    if i in visibles:
                        self.chat.insert("end", "RAZONAMIENTO DEL MODELO\n",
                                         "nota")
                        self.chat.insert("end", razon + "\n", "nota")
                        self.chat.insert("end", "Ocultar razonamiento\n\n",
                                         enlace)
                    else:
                        self.chat.insert(
                            "end", "\U0001f9e0 Ver razonamiento\n\n", enlace)
                else:
                    self.chat.insert("end", "\n", tag)
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def limpiar_chat(self):
        if getattr(self, "_proceso_chat", None) is not None:
            self.detener_chat()
        self._chat = []
        self._chat_extra = None
        self._ultimo_envio = None
        self._razon_visible = set()
        self._poner_adjuntos([])
        if hasattr(self, "b_reintentar"):
            self.b_reintentar.pack_forget()
        self.pintar_chat()
        self.bar.configure(text="  " + idioma.t("msg.conversacion_borrada"))
        self.after(4000, self.actualizar_resumen)

    # ---------------- casos adjuntos del asistente (tkinter)
    def _poner_adjuntos(self, filas):
        """Fija la lista de casos adjuntos y repinta chips y boton."""
        self._adjuntos = list(filas or [])
        self._chat_extra = (fichas_adjuntas(self._adjuntos)
                            if self._adjuntos else None)
        self._pintar_adjuntos()

    def _pintar_adjuntos(self):
        if not hasattr(self, "fila_adjuntos"):
            return
        for w in self.fila_adjuntos.winfo_children():
            w.destroy()
        n = len(getattr(self, "_adjuntos", []))
        if not n:
            self.fila_adjuntos.pack_forget()
            if hasattr(self, "b_adj"):
                self.b_adj.config(text=idioma.t("btn.adjuntar_casos"))
            return
        try:
            antes = self.lbl_proceso.pack_info()
        except (tk.TclError, AttributeError):
            antes = None
        if antes is not None:
            self.fila_adjuntos.pack(fill="x", padx=8, pady=(2, 0),
                                    before=self.lbl_proceso)
        else:
            # lbl_proceso no esta en pantalla: se coloca tras el chat
            try:
                self.fila_adjuntos.pack(fill="x", padx=8, pady=(2, 0),
                                        after=self.chat)
            except tk.TclError:
                self.fila_adjuntos.pack(fill="x", padx=8, pady=(2, 0))
        tk.Label(self.fila_adjuntos, text=idioma.t("label.adjuntos") % n, bg=BG,
                 fg=SEC, font=("Segoe UI", 9, "bold")).pack(side="left")
        for i, fila in enumerate(self._adjuntos):
            chip = tk.Label(self.fila_adjuntos,
                            text="#%s ✕" % fila.get("id"),
                            bg="#dff0e2", fg=CABECERA, padx=8, pady=2,
                            cursor="hand2", font=("Segoe UI", 9))
            chip.pack(side="left", padx=(4, 0))
            chip.bind("<Button-1>",
                      lambda e, k=i: self._quitar_adjunto(k))
        if hasattr(self, "b_adj"):
            self.b_adj.config(text=idioma.t("btn.adjuntar_casos_con") % n)

    def _quitar_adjunto(self, i):
        filas = [f for j, f in enumerate(getattr(self, "_adjuntos", []))
                 if j != i]
        self._poner_adjuntos(filas)

    def adjuntar_caso_chat(self):
        """Adjunta el caso seleccionado en Soluciones a la lista."""
        fila = self.seleccion()
        if not fila:
            messagebox.showinfo("Sin caso seleccionado",
                                "Selecciona primero una solucion en la "
                                "pestana Soluciones.")
            return
        if any(f.get("id") == fila.get("id") for f in self._adjuntos):
            self.bar.configure(text="  El caso #%s ya esta adjunto."
                               % fila.get("id"))
            self.after(4000, self.actualizar_resumen)
            return
        if len(self._adjuntos) >= MAX_ADJ:
            messagebox.showinfo(
                "Maximo de casos",
                "Puedes adjuntar hasta %d casos por pregunta." % MAX_ADJ)
            return
        self._poner_adjuntos(self._adjuntos + [fila])
        self.bar.configure(text="  Caso #%s adjuntado a la proxima pregunta."
                           % fila.get("id"))
        self.after(5000, self.actualizar_resumen)

    def elegir_casos_chat(self):
        """Ventana para elegir varios casos y adjuntarlos al asistente."""
        dlg = tk.Toplevel(self)
        dlg.title("Adjuntar casos al asistente")
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.grab_set()
        marco = ttk.Frame(dlg, padding=10)
        marco.pack(fill="both", expand=True)

        arriba = ttk.Frame(marco)
        arriba.pack(fill="x", pady=(0, 6))
        ttk.Label(arriba, text="Buscar:").pack(side="left")
        var_bus = tk.StringVar()
        ttk.Entry(arriba, textvariable=var_bus, width=40).pack(
            side="left", padx=6)
        ttk.Label(arriba, text="marca, controlador, Part-Number, "
                               "Flash ID...").pack(side="left")

        cols = ("sel", "id", "marca", "capacidad", "controlador", "flash",
                "herr", "estado")
        tree = ttk.Treeview(marco, columns=cols, show="headings", height=14)
        for c, cab, ancho in zip(
                cols, ("✓", "ID", "Marca", "Capacidad", "Controlador",
                       "Flash ID", "Herramienta", "Estado"),
                (34, 46, 130, 80, 120, 150, 130, 90)):
            tree.heading(c, text=cab)
            tree.column(c, width=ancho, anchor="w",
                        stretch=(c in ("controlador", "flash")))
        scr = ttk.Scrollbar(marco, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scr.set)
        tree.pack(side="left", fill="both", expand=True)
        scr.pack(side="left", fill="y")

        marcados = dict((str(f.get("id")), f)
                        for f in getattr(self, "_adjuntos", []))
        filas_por_id = {}

        def refrescar():
            filas = self.db.search(texto=var_bus.get().strip(), limite=300)
            tree.delete(*tree.get_children())
            filas_por_id.clear()
            for r in filas:
                rid = str(r.get("id"))
                filas_por_id[rid] = r
                tree.insert("", "end", iid=rid, values=(
                    "☑" if rid in marcados else "☐", rid,
                    r.get("marca") or "", r.get("capacidad") or "",
                    r.get("controlador") or "",
                    r.get("flash_id_code") or "",
                    r.get("herramienta") or "", r.get("estado") or ""))

        def _contador():
            lbl_cont.config(text="%d de %d casos marcados"
                            % (len(marcados), MAX_ADJ))
            b_ok.config(text="Adjuntar %d casos" % len(marcados))

        def alternar(event):
            rid = tree.identify_row(event.y)
            fila = filas_por_id.get(rid or "")
            if fila is None:
                return
            if rid in marcados:
                del marcados[rid]
            elif len(marcados) >= MAX_ADJ:
                messagebox.showinfo(
                    "Maximo de casos",
                    "Puedes marcar hasta %d casos." % MAX_ADJ, parent=dlg)
                return
            else:
                marcados[rid] = fila
            valores = list(tree.item(rid, "values"))
            valores[0] = "☑" if rid in marcados else "☐"
            tree.item(rid, values=valores)
            _contador()

        tree.bind("<Button-1>", alternar, add="+")
        var_bus.trace_add("write", lambda *a: refrescar())

        abajo = ttk.Frame(marco)
        abajo.pack(fill="x", pady=(8, 0))
        lbl_cont = ttk.Label(abajo, text="%d de %d casos marcados"
                             % (len(marcados), MAX_ADJ))
        lbl_cont.pack(side="left")
        botones = ttk.Frame(abajo)
        botones.pack(side="right")

        def marcar_visibles(valor):
            for rid in tree.get_children():
                fila = filas_por_id.get(rid)
                if fila is None:
                    continue
                if valor:
                    if rid in marcados:
                        continue
                    if len(marcados) >= MAX_ADJ:
                        messagebox.showinfo(
                            "Maximo de casos",
                            "Puedes marcar hasta %d casos." % MAX_ADJ,
                            parent=dlg)
                        break
                    marcados[rid] = fila
                elif rid in marcados:
                    del marcados[rid]
                valores = list(tree.item(rid, "values"))
                valores[0] = "☑" if rid in marcados else "☐"
                tree.item(rid, values=valores)
            _contador()

        ttk.Button(botones, text="Marcar visibles",
                   command=lambda: marcar_visibles(True)).pack(side="left",
                                                               padx=2)
        ttk.Button(botones, text="Quitar marcas",
                   command=lambda: marcar_visibles(False)).pack(side="left",
                                                                padx=2)
        ttk.Button(botones, text="Cancelar",
                   command=dlg.destroy).pack(side="left", padx=2)

        def aceptar():
            self._poner_adjuntos(list(marcados.values()))
            dlg.destroy()
            self.bar.configure(text="  %d casos adjuntados a la proxima "
                                    "pregunta." % len(self._adjuntos))
            self.after(5000, self.actualizar_resumen)

        b_ok = ttk.Button(botones, text="Adjuntar %d casos" % len(marcados),
                          command=aceptar)
        b_ok.pack(side="left", padx=(8, 0))
        refrescar()

    def configurar_asistente(self):
        self._dialogo_config_ia()
        self._cargar_modelo_chat()
        self._pintar_estado_ia()

    def _pintar_estado_ia(self):
        """Pastilla con proveedor, modelo y punto verde/rojo."""
        if not hasattr(self, "lbl_estado_ia"):
            return
        cfg = asistente.cargar_config()
        etiqueta = asistente.PROVEEDORES.get(
            cfg.get("proveedor"), {}).get("etiqueta",
                                          cfg.get("proveedor") or "—")
        modelo = (cfg.get("modelo") or "").strip()
        if (asistente.requiere_clave(cfg) and not cfg.get("clave")) \
                or not modelo:
            color, texto = "#dc2626", "sin configurar"
        else:
            color, texto = "#16a34a", "%s · %s" % (etiqueta, modelo)
        self.lbl_estado_ia.configure(text="●  " + texto, foreground=color)

    def _cargar_modelo_chat(self):
        """Desplegable de la pestana con lo guardado (sin usar la red)."""
        if not hasattr(self, "cb_modelo_chat"):
            return
        cfg = asistente.cargar_config()
        modelo = (cfg.get("modelo") or "").strip()
        if modelo:
            self.cb_modelo_chat.configure(values=[modelo])
            self.cb_modelo_chat.set(modelo)
        else:
            self.cb_modelo_chat.configure(
                values=["(sin modelo: pulsa Configurar)"])
            self.cb_modelo_chat.set("(sin modelo: pulsa Configurar)")

    def _elegir_modelo_chat(self, _e=None):
        """Al elegir un modelo en la pestana se guarda al instante."""
        texto = self.cb_modelo_chat.get().strip()
        if not texto or texto.startswith("(sin modelo"):
            return
        cfg = asistente.cargar_config()
        if cfg.get("modelo") != texto:
            cfg["modelo"] = texto
            asistente.guardar_config(cfg)
            self._pintar_estado_ia()
            self.bar.configure(text="  Modelo del asistente: %s" % texto)

    def recargar_modelos_chat(self):
        """Pide la lista real al proveedor y la deja elegible (usa la red)."""
        cfg = asistente.cargar_config()
        if asistente.requiere_clave(cfg) and not cfg.get("clave"):
            self.bar.configure(text="  Falta la clave: pulsa Configurar.")
            self._dialogo_config_ia()
            return
        self.bar.configure(text="  Buscando modelos ...")
        self.update_idletasks()
        try:
            modelos = asistente.listar_modelos(cfg)
        except asistente.ErrorAsistente as exc:
            self._chat.append({"rol": "error",
                               "texto": asistente.resumen_error(exc)})
            self.pintar_chat()
            self.bar.configure(text="  No se pudo listar.")
            return
        except Exception as exc:
            self._chat.append({"rol": "error",
                               "texto": "No se pudo consultar: %s" % exc})
            self.pintar_chat()
            self.bar.configure(text="  No se pudo listar.")
            return
        actual = (cfg.get("modelo") or "").strip()
        self.cb_modelo_chat.configure(values=modelos)
        if actual in modelos:
            self.cb_modelo_chat.set(actual)
        elif modelos:
            self.cb_modelo_chat.set(modelos[0])
            cfg["modelo"] = modelos[0]
            asistente.guardar_config(cfg)
        self._pintar_estado_ia()
        self.bar.configure(text="  %d modelos disponibles." % len(modelos))

    def _dialogo_config_ia(self):
        top = tk.Toplevel(self)
        top.title("Configurar asistente con IA")
        top.transient(self)
        top.grab_set()
        top.resizable(False, False)
        res = {"cfg": None}
        marco = ttk.Frame(top, padding=12)
        marco.pack(fill="both", expand=True)

        ttk.Label(marco, text="Asistente con inteligencia artificial",
                  font=("Segoe UI", 12, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Label(marco, text="La clave es tuya (BYOK): se guarda SOLO en "
                              "este equipo, en %s, y viaja unicamente al "
                              "proveedor que elijas. La aplicacion no trae "
                              "ninguna clave." % asistente.ruta_config(),
                  foreground=SEC, wraplength=460,
                  justify="left").grid(row=1, column=0, columnspan=3,
                                       sticky="w", pady=(0, 10))

        ttk.Label(marco, text="Proveedor:").grid(row=2, column=0, sticky="w")
        etiquetas = [asistente.PROVEEDORES[c]["etiqueta"]
                     for c in asistente.ORDEN_PROVEEDORES]
        cb_prov = ttk.Combobox(marco, values=etiquetas, width=38,
                               state="readonly")

        ttk.Label(marco, text="URL base:").grid(row=3, column=0, sticky="w")
        txt_url = ttk.Entry(marco, width=42)
        ttk.Label(marco, text="Modelo:").grid(row=4, column=0, sticky="w")
        cb_modelo = ttk.Combobox(marco, width=42)
        ttk.Label(marco, text="Clave de API:").grid(row=5, column=0, sticky="w")
        txt_clave = ttk.Entry(marco, width=42, show="*")
        aviso = ttk.Label(marco, text="", foreground=SEC,
                          wraplength=460, justify="left")

        def proveedor_actual():
            i = cb_prov.current()
            if i < 0:
                i = 0
            return asistente.ORDEN_PROVEEDORES[i]

        def datos():
            prov = proveedor_actual()
            return {"proveedor": prov,
                    "modelo": cb_modelo.get().strip(),
                    "clave": txt_clave.get().strip(),
                    "url": (asistente.normaliza_url(txt_url.get())
                            if prov in ("personalizado", "lmstudio") else "")}

        def cambio(_e=None):
            p = proveedor_actual()
            con_url = p in ("personalizado", "lmstudio")
            txt_url.configure(state="normal" if con_url else "disabled")
            if con_url and not txt_url.get().strip():
                txt_url.insert(0, asistente.PROVEEDORES[p]["url"])
            elif not con_url:
                txt_url.delete(0, "end")
            txt_clave.configure(state="normal")
            aviso.configure(text=asistente.PROVEEDORES[p]["ayuda"],
                            foreground=SEC)
            pintar_destino()
            if _e is not None:
                auto_lista()

        def buscar_modelos():
            """Rellena el desplegable de modelos; True si tuvo exito."""
            cfg = datos()
            aviso.configure(text="Buscando modelos ...",
                            foreground=SEC)
            top.config(cursor="watch")
            top.update_idletasks()
            try:
                modelos = asistente.listar_modelos(cfg)
            except asistente.ErrorAsistente as exc:
                aviso.configure(text=asistente.resumen_error(exc),
                                foreground=MAL)
                return False
            except Exception as exc:
                aviso.configure(text="No se pudo consultar: %s" % exc,
                                foreground=MAL)
                return False
            finally:
                try:
                    top.config(cursor="")
                except tk.TclError:
                    pass
            actual = cb_modelo.get().strip()
            cb_modelo.configure(values=modelos)
            if actual in modelos:
                cb_modelo.set(actual)
            elif modelos:
                cb_modelo.set(modelos[0])
            try:
                base = asistente.url_base(datos())
            except asistente.ErrorAsistente:
                base = ""
            aviso.configure(text="%d modelos disponibles%s." % (
                len(modelos), (" en " + base) if base else ""),
                            foreground=BIEN)
            return True

        def probar_conexion():
            """Comprueba el servidor sin tocar el modelo elegido."""
            cfg = datos()
            aviso.configure(text="Probando la conexión ...",
                            foreground=SEC)
            top.config(cursor="watch")
            top.update_idletasks()
            try:
                modelos = asistente.listar_modelos(cfg)
            except asistente.ErrorAsistente as exc:
                aviso.configure(text=asistente.resumen_error(exc),
                                foreground=MAL)
                return False
            except Exception as exc:
                aviso.configure(text="No se pudo contactar: %s" % exc,
                                foreground=MAL)
                return False
            finally:
                try:
                    top.config(cursor="")
                except tk.TclError:
                    pass
            try:
                base = asistente.url_base(datos())
            except asistente.ErrorAsistente:
                base = ""
            aviso.configure(text="Servidor activo%s: %d modelos "
                                 "disponibles." % (
                                     (" en " + base) if base else "",
                                     len(modelos)),
                            foreground=BIEN)
            return True

        ultima_lista = {"cfg": None}

        def auto_lista(_e=None):
            """Al soltar el campo de la clave se listan los modelos solos."""
            try:
                cfg = datos()
                if asistente.requiere_clave(cfg) and not cfg["clave"]:
                    return
                marca = (cfg["proveedor"], cfg["clave"], cfg["url"])
                if ultima_lista["cfg"] == marca:
                    return
                if buscar_modelos():
                    ultima_lista["cfg"] = marca
            except tk.TclError:
                return

        def guardar():
            cfg = datos()
            if asistente.requiere_clave(cfg) and not cfg["clave"]:
                aviso.configure(text="Falta la clave de API.",
                                foreground=MAL)
                return
            if not cfg["modelo"]:
                aviso.configure(text="Falta el modelo: busca los modelos y "
                                     "elige uno.", foreground=MAL)
                return
            if cfg["proveedor"] == "personalizado" and not cfg["url"]:
                aviso.configure(text="Falta la URL del proveedor personalizado.",
                                foreground=MAL)
                return
            asistente.guardar_config(cfg)
            res["cfg"] = cfg
            top.destroy()

        def cancelar():
            top.destroy()

        cb_prov.grid(row=2, column=1, columnspan=2, sticky="w", pady=2)
        txt_url.grid(row=3, column=1, columnspan=2, sticky="w", pady=2)
        cb_modelo.grid(row=4, column=1, sticky="w", pady=2)
        txt_clave.grid(row=5, column=1, sticky="w", pady=2)
        ttk.Button(marco, text="Buscar modelos",
                   command=buscar_modelos).grid(row=4, column=2, padx=6)
        ttk.Button(marco, text="Probar conexión",
                   command=probar_conexion).grid(row=5, column=2, padx=6)
        aviso.grid(row=6, column=0, columnspan=3, sticky="w", pady=(8, 4))
        destino = ttk.Label(marco, text="", foreground=SEC,
                            wraplength=460, justify="left")
        destino.grid(row=7, column=0, columnspan=3, sticky="w", pady=(0, 4))

        def pintar_destino():
            """Muestra la URL base real a la que viajara la clave."""
            cfg = datos()
            try:
                base = asistente.url_base(cfg)
            except asistente.ErrorAsistente:
                base = ""
            nota = ""
            if cfg["proveedor"] in ("personalizado", "lmstudio"):
                cruda = txt_url.get().strip().rstrip("/")
                sana = asistente.normaliza_url(cruda)
                if cruda and sana and cruda != sana:
                    nota = (" (tu dirección se corrigió sola a %s: el final "
                            "lo añade la app)" % sana)
            if base:
                extra = ("  (URL oficial; sin internet aqui no se puede "
                         "verificar: si falla usa «Personalizado (URL "
                         "propia)».)"
                         if cfg["proveedor"] in ("openrouter", "deepseek",
                                                 "groq") else "")
                if asistente._tipo(cfg) == "gemini":
                    rutas = "modelos en %smodels" % base
                else:
                    rutas = ("modelos en %smodels · chat en "
                             "%schat/completions" % (base, base))
                destino.configure(text="Destino: %s%s%s" % (rutas, extra,
                                                             nota))
            else:
                destino.configure(
                    text="Destino: escribe la URL base de tu proveedor.")
        pie = ttk.Frame(marco)
        pie.grid(row=8, column=0, columnspan=3, sticky="e", pady=(10, 0))
        ttk.Button(pie, text="Guardar", command=guardar).pack(side="left",
                                                              padx=4)
        ttk.Button(pie, text="Cancelar", command=cancelar).pack(side="left")

        cfg = asistente.cargar_config()
        i = asistente.ORDEN_PROVEEDORES.index(cfg["proveedor"])
        cb_prov.current(i)
        if cfg.get("url"):
            txt_url.insert(0, cfg["url"])
        if cfg.get("clave"):
            txt_clave.insert(0, cfg["clave"])
        if cfg.get("modelo"):
            cb_modelo.set(cfg["modelo"])
        cb_prov.bind("<<ComboboxSelected>>", cambio)
        txt_clave.bind("<FocusOut>", auto_lista)
        txt_url.bind("<KeyRelease>", lambda _e: pintar_destino())
        cambio()
        # auto-listado al abrir: si ya hay clave (o es LM Studio local),
        # la lista se pide sola sin pulsar el boton
        auto_lista()
        top.wait_window()
        return res["cfg"]

    def _enviar_atajo(self, _evento=None):
        self.enviar_chat()
        return "break"

    def enviar_chat(self):
        texto = self.txt_chat.get("1.0", "end").strip()
        if not texto:
            return
        if not self._requiere("chat"):
            return
        if self._proceso_chat is not None:
            self.bar.configure(
                text="  Espera a que termine o pulsa Detener.")
            return
        cfg = self._config_chat()
        if cfg is None:
            return
        extra = self._chat_extra
        self._chat.append({"rol": "usuario", "texto": texto})
        self.txt_chat.delete("1.0", "end")
        self._poner_adjuntos([])
        self._ultimo_envio = (texto, extra)
        self._razon_visible = set()
        self.pintar_chat()
        self._iniciar_proceso_chat(cfg, extra)

    def _config_chat(self):
        cfg = asistente.cargar_config()
        if (asistente.requiere_clave(cfg) and not cfg.get("clave")) \
                or not cfg.get("modelo"):
            self.bar.configure(text="  Falta configurar el asistente.")
            self._dialogo_config_ia()
            cfg = asistente.cargar_config()
            if (asistente.requiere_clave(cfg) and not cfg.get("clave")) \
                    or not cfg.get("modelo"):
                return None
        return cfg

    def _iniciar_proceso_chat(self, cfg, extra):
        self._proceso_chat = {"fase": "conectando", "inicio": time.time(),
                              "ciclo": 0, "cfg": cfg, "extra": extra}
        self._cancelacion = asistente.Cancelacion()
        self._cola_chat = queue.Queue()
        cola = self._cola_chat
        cancelacion = self._cancelacion
        historial = list(self._chat)

        def trabajador():
            try:
                resp = asistente.preguntar(
                    self.db, historial, cfg, extra=extra,
                    cancelar=cancelacion,
                    al_estado=lambda fase: cola.put(("fase", fase)))
                cola.put(("fin", resp))
            except asistente.ErrorAsistente as exc:
                cola.put(("error", exc))
            except Exception as exc:
                registrar_excepcion(traceback.format_exc())
                cola.put(("inesperado", exc))

        self.b_enviar.configure(state="disabled")
        self.b_reintentar.pack_forget()
        self.b_detener.configure(state="normal")
        self.b_detener.pack(side="right", fill="y", padx=(6, 0))
        self.lbl_proceso.pack(fill="x", padx=10)
        self._actualizar_proceso_chat()
        threading.Thread(target=trabajador, daemon=True).start()
        self._tempo_proceso = self.after(300, self._paso_proceso_chat)

    def _paso_proceso_chat(self):
        est = self._proceso_chat
        if est is None:
            return
        while True:
            try:
                clase, dato = self._cola_chat.get_nowait()
            except queue.Empty:
                break
            if clase == "fase":
                est["fase"] = dato
            elif clase == "fin":
                self._fin_proceso_chat(dato)
                return
            else:
                self._error_proceso_chat(dato)
                return
        est["ciclo"] += 1
        self._actualizar_proceso_chat()
        self._tempo_proceso = self.after(300, self._paso_proceso_chat)

    def _parar_tempo_proceso(self):
        tempo = getattr(self, "_tempo_proceso", None)
        if tempo is not None:
            try:
                self.after_cancel(tempo)
            except Exception:
                pass
            self._tempo_proceso = None

    def _actualizar_proceso_chat(self):
        est = self._proceso_chat
        if est is None:
            return
        seg = int(time.time() - est["inicio"])
        cuadro = "\u280b\u2819\u2839\u2838\u283c\u2834\u2826\u2827\u2807\u280f"
        modelo = (est["cfg"].get("modelo") or "").strip() or "el modelo"
        fase = est.get("fase") or "conectando"
        if fase == "redactando":
            frase = "El modelo esta redactando con %s" % modelo
        elif fase == "reintento":
            frase = "Reintentando con mas presupuesto (%s)" % modelo
        elif fase == "cancelando":
            frase = "Cancelando la peticion"
        else:
            frase = "Conectando con %s" % modelo
        girando = cuadro[est["ciclo"] % len(cuadro)]
        self.lbl_proceso.configure(
            text="%s %s ... %d s" % (girando, frase, seg))
        self.bar.configure(text="  %s ... %d s" % (frase, seg))

    def _fin_proceso_chat(self, resp):
        self._parar_tempo_proceso()
        self._proceso_chat = None
        self._cancelacion = None
        self.b_enviar.configure(state="normal")
        self.b_detener.pack_forget()
        self.b_reintentar.pack_forget()
        self.lbl_proceso.pack_forget()
        self._chat.append({"rol": "asistente",
                           "texto": resp.get("texto") or "",
                           "razon": resp.get("razon") or ""})
        self._razon_visible = set()
        self.pintar_chat()
        seg = resp.get("segundos")
        aviso = "  Listo en %s s" % seg if seg is not None else "  Listo."
        modelo = resp.get("modelo") or ""
        if modelo:
            aviso += " \u00b7 " + modelo
        tokens = resp.get("tokens") or {}
        if tokens.get("salida"):
            aviso += " \u00b7 %s tokens de salida" % tokens["salida"]
        self.bar.configure(text=aviso)
        self.after(5000, self.actualizar_resumen)

    def _error_proceso_chat(self, exc):
        self._parar_tempo_proceso()
        self._proceso_chat = None
        self._cancelacion = None
        self.b_enviar.configure(state="normal")
        self.b_detener.pack_forget()
        self.lbl_proceso.pack_forget()
        if getattr(exc, "estado", "") == "cancelado":
            self._chat.append({
                "rol": "sistema",
                "texto": "\u23f9 Respuesta cancelada. Puedes reintentar "
                         "cuando quieras."})
            self.bar.configure(text="  Respuesta cancelada.")
        elif isinstance(exc, asistente.ErrorAsistente):
            self._chat.append({"rol": "error",
                               "texto": asistente.resumen_error(exc)})
            self.bar.configure(text="  El asistente no pudo responder.")
        else:
            self._chat.append({"rol": "error",
                               "texto": "Fallo inesperado: %s" % exc})
            self.bar.configure(text="  Fallo inesperado.")
        self.b_reintentar.pack(side="right", fill="y", padx=(0, 6))
        self.pintar_chat()
        self.after(4000, self.actualizar_resumen)

    def detener_chat(self):
        if self._proceso_chat is None:
            return
        self._proceso_chat["fase"] = "cancelando"
        self._actualizar_proceso_chat()
        self.b_detener.configure(state="disabled")
        if self._cancelacion is not None:
            self._cancelacion.set()

    def reintentar_chat(self):
        if self._proceso_chat is not None:
            return
        if not self._requiere("chat"):
            return
        if not self._ultimo_envio:
            return
        cfg = self._config_chat()
        if cfg is None:
            return
        while self._chat and self._chat[-1].get("rol") in ("error", "sistema"):
            self._chat.pop()
        self._razon_visible = set()
        self.pintar_chat()
        self._iniciar_proceso_chat(cfg, self._ultimo_envio[1])

    def _alterna_razon(self, _evento, indice):
        if indice in self._razon_visible:
            self._razon_visible.discard(indice)
        else:
            self._razon_visible.add(indice)
        self.pintar_chat()
        return "break"

    def _tab_tips(self, nb):
        tab = ttk.Frame(nb)
        nb.add(tab, text="\U0001f4a1  Tips escritura protegida")
        ttk.Label(tab, text="\U0001f4a1  Tips contra la escritura protegida",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=8,
                                                       pady=(8, 0))
        ttk.Label(tab, text="Guia por familia de controlador con los casos "
                            "reales de tu base de datos.",
                  foreground=SEC).pack(anchor="w", padx=8, pady=(0, 2))

        barra = ttk.Frame(tab)
        barra.pack(fill="x", padx=8, pady=(8, 2))
        ttk.Label(barra, text="Guardar un tip en el caso seleccionado:").pack(
            side="left")
        self._tips_lista = []
        textos = []
        for nombre, _mptool, consejos in [f[1:] for f in FAMILIAS] + [GENERIC]:
            for consejo in consejos:
                resumen = sin_html(consejo)
                if len(resumen) > 78:
                    resumen = resumen[:78] + "â€¦"
                self._tips_lista.append((nombre, consejo))
                textos.append("%s â€” %s" % (nombre, resumen))
        self.cb_tip = ttk.Combobox(barra, values=textos, width=70,
                                   state="readonly")
        if textos:
            self.cb_tip.current(0)
        self.cb_tip.pack(side="left", padx=8)
        ttk.Button(barra, text="Aplicar al caso seleccionado",
                   command=self._aplicar_tip).pack(side="right")
        ttk.Label(tab, text="El tip se guarda en las observaciones de la "
                            "solucion elegida en la pestana Soluciones.",
                  foreground="#5f7a63").pack(anchor="w", padx=8)

        self.tips = tk.Text(tab, wrap="word", bg="#f3faf4", bd=1, relief="solid",
                            font=("Consolas", 10))
        self.tips.pack(fill="both", expand=True, padx=8, pady=8)
        self.tips.tag_configure("titulo", font=("Segoe UI", 12, "bold"),
                                foreground=CABECERA)
        self.tips.tag_configure("sub", font=("Segoe UI", 10, "bold"),
                                foreground=AZUL)
        self._pintar_tips()

    def _aplicar_tip(self):
        fila = self.seleccion()
        if not fila:
            messagebox.showinfo(
                "Sin caso seleccionado",
                "Selecciona primero una solucion en la pestana Soluciones.")
            return
        idx = self.cb_tip.current()
        if not (0 <= idx < len(self._tips_lista)):
            return
        familia, consejo = self._tips_lista[idx]
        nota = "Tip (%s): %s" % (familia, sin_html(consejo))
        if not respaldar_datos_bin_tk(self):
            return
        try:
            actual = (fila.get("observaciones") or "").strip()
            nuevo = (actual + "\n" if actual else "") + nota
            self.db.actualizar_solucion(fila["id"],
                                        {"observaciones": nuevo})
        except Exception as exc:
            messagebox.showerror("No se guardo el tip", str(exc))
            return
        self.buscar()
        messagebox.showinfo("Tip guardado",
                            "Tip guardado en el caso #%s." % fila.get("id"))

    # ---------------- datos
    # ---------------- iconos y rail
    def _icono(self, nombre, tam=48):
        clave = "%s_%d" % (nombre, tam)
        img = self._iconos.get(clave)
        if img is None:
            ruta = ruta_icono(nombre, tam)
            if not ruta:
                return None
            try:
                img = tk.PhotoImage(file=ruta)
            except tk.TclError:
                return None
            self._iconos[clave] = img
        return img

    def _ir_a(self, indice):
        self.nb.select(indice)

    def _sincronizar_rail(self, _evt=None):
        try:
            actual = self.nb.index("current")
        except tk.TclError:
            actual = 0
        for i, b in enumerate(getattr(self, "_botones_rail", [])):
            activo = (i == actual)
            b.configure(bg=RAIL_ON if activo else RAIL_BG,
                        fg="white" if activo else RAIL_FG,
                        font=("Segoe UI", 10, "bold" if activo else "normal"))

    # ---------------- pestana de clientes
    def _tab_clientes(self, nb):
        tab = ttk.Frame(nb)
        nb.add(tab, text="  Clientes")

        marco = ttk.Frame(tab)
        marco.pack(fill="x", padx=8, pady=8)
        ttk.Label(marco, text="Buscar:").pack(side="left")
        self.txt_cliente = ttk.Entry(marco, width=34)
        self.txt_cliente.pack(side="left", padx=6)
        self.txt_cliente.bind("<KeyRelease>", lambda _e: self.refrescar_clientes())
        ttk.Button(marco, text="Nuevo cliente",
                   command=self.agregar_cliente).pack(side="right", padx=4)
        self.btn_cl_del = ttk.Button(marco, text="Eliminar",
                                     command=self.eliminar_cliente,
                                     state="disabled")
        self.btn_cl_del.pack(side="right", padx=4)
        self.btn_cl_edit = ttk.Button(marco, text="Editar",
                                      command=self.editar_cliente,
                                      state="disabled")
        self.btn_cl_edit.pack(side="right", padx=4)

        cols = [c[0] for c in COLS_CLIENTE]
        cuerpo = ttk.Frame(tab)
        cuerpo.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        arbol = ttk.Treeview(cuerpo, columns=cols, show="headings", height=14)
        for clave, titulo, ancho in COLS_CLIENTE:
            arbol.heading(clave, text=titulo)
            arbol.column(clave, width=ancho, anchor="w")
        scroll = ttk.Scrollbar(cuerpo, orient="vertical", command=arbol.yview)
        arbol.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        arbol.pack(side="left", fill="both", expand=True)
        arbol.bind("<<TreeviewSelect>>", self._sel_cliente)
        arbol.bind("<Double-1>", lambda _e: self.editar_cliente())
        self.tree_clientes = arbol
        self._clientes = []

        self.lbl_clientes = tk.Label(tab, text="", anchor="w", bg=BG,
                                     fg="#5f7a63")
        self.lbl_clientes.pack(fill="x", padx=8, pady=(0, 8))
        self.refrescar_clientes()
        return arbol

    def refrescar_clientes(self):
        try:
            filas = self.db.list_clientes(self.txt_cliente.get().strip())
        except Exception as exc:
            messagebox.showerror("Error BD", str(exc))
            return
        self._clientes = filas
        arbol = self.tree_clientes
        arbol.delete(*arbol.get_children())
        for reg in filas:
            arbol.insert("", "end",
                         values=[reg.get(c[0]) or "" for c in COLS_CLIENTE])
        self.lbl_clientes.configure(
            text="%d cliente(s) · total en la base: %d"
                 % (len(filas), self.db.clientes_conteo()))
        self._sel_cliente()

    def _sel_cliente(self, _evt=None):
        hay = bool(self.tree_clientes.selection())
        self.btn_cl_edit.configure(state="normal" if hay else "disabled")
        self.btn_cl_del.configure(state="normal" if hay else "disabled")

    def cliente_sel(self):
        sel = self.tree_clientes.selection()
        if not sel:
            return None
        cid = self.tree_clientes.item(sel[0], "values")[0]
        for reg in self._clientes:
            if str(reg.get("id")) == str(cid):
                return reg
        return None

    def cliente_dialogo(self, fila=None):
        top = tk.Toplevel(self)
        top.title("Editar cliente" if fila else "Registrar cliente")
        top.transient(self)
        try:
            top.grab_set()
        except tk.TclError:
            pass
        top.geometry("560x420")
        campos = {}
        filas_form = [
            ("nombre_apellidos", "Nombre y apellidos *"),
            ("carnet", "Carnet de identidad *"),
            ("celular", "Celular"),
        ]
        marco = ttk.Frame(top, padding=12)
        marco.pack(fill="both", expand=True)
        for i, (clave, texto) in enumerate(filas_form):
            ttk.Label(marco, text=texto).grid(row=i, column=0, sticky="w",
                                              pady=5, padx=4)
            ed = ttk.Entry(marco, width=42)
            ed.insert(0, (fila or {}).get(clave) or "")
            ed.grid(row=i, column=1, sticky="we", pady=5, padx=4)
            campos[clave] = ed

        ttk.Label(marco, text="Marca de la memoria").grid(
            row=3, column=0, sticky="w", pady=5, padx=4)
        cb_marca = ttk.Combobox(marco, width=39, values=self._marcas_cliente())
        cb_marca.set((fila or {}).get("marca_memoria") or "")
        cb_marca.grid(row=3, column=1, sticky="we", pady=5, padx=4)
        campos["marca_memoria"] = cb_marca

        ttk.Label(marco, text="Caso atendido").grid(
            row=4, column=0, sticky="w", pady=5, padx=4)
        casos = self.db.list_casos()
        cb_caso = ttk.Combobox(marco, width=39,
                               values=["â€” Sin caso atendido â€”"] + [t for _i, t in casos])
        actual_id = (fila or {}).get("solucion_id")
        elegido = "â€” Sin caso atendido â€”"
        for cid, texto in casos:
            if actual_id is not None and cid == actual_id:
                elegido = texto
        cb_caso.set(elegido)
        cb_caso.grid(row=4, column=1, sticky="we", pady=5, padx=4)

        ttk.Label(marco, text="Notas").grid(row=5, column=0, sticky="nw",
                                            pady=5, padx=4)
        notas = tk.Text(marco, width=42, height=5, wrap="word")
        notas.insert("1.0", (fila or {}).get("notas") or "")
        notas.grid(row=5, column=1, sticky="we", pady=5, padx=4)
        marco.columnconfigure(1, weight=1)

        def guardar():
            caso_txt = cb_caso.get()
            solucion_id = None
            for cid, texto in casos:
                if texto == caso_txt:
                    solucion_id = cid
                    break
            datos = dict(nombre_apellidos=campos["nombre_apellidos"].get(),
                         carnet=campos["carnet"].get(),
                         marca_memoria=campos["marca_memoria"].get(),
                         celular=campos["celular"].get(),
                         solucion_id=solucion_id,
                         notas=notas.get("1.0", "end").strip())
            if not respaldar_datos_bin_tk(top):
                return
            try:
                if fila:
                    self.db.upd_cliente(fila["id"], datos)
                else:
                    self.db.add_cliente(datos)
            except ValueError as exc:
                messagebox.showwarning("No se guardo", str(exc), parent=top)
                return
            except Exception as exc:
                messagebox.showerror("Error", str(exc), parent=top)
                return
            top.destroy()
            self.refrescar_clientes()

        bot = ttk.Frame(marco)
        bot.grid(row=6, column=0, columnspan=2, sticky="e", pady=12)
        ttk.Button(bot, text="Guardar", command=guardar).pack(side="right")
        ttk.Button(bot, text="Cancelar",
                   command=top.destroy).pack(side="right", padx=8)
        return top

    def _marcas_cliente(self):
        try:
            return list(self.db.marcas_registradas())
        except Exception:
            return []

    def agregar_cliente(self):
        self.cliente_dialogo(None)

    def editar_cliente(self):
        fila = self.cliente_sel()
        if not fila:
            messagebox.showinfo("Clientes", "Selecciona primero un cliente.")
            return
        datos = self.db.cliente_por_id(fila["id"])
        if not datos:
            messagebox.showwarning("No encontrado",
                                   "Ese cliente ya no existe.")
            self.refrescar_clientes()
            return
        self.cliente_dialogo(datos)

    def eliminar_cliente(self):
        fila = self.cliente_sel()
        if not fila:
            return
        if not messagebox.askyesno(
                "Eliminar cliente",
                "Eliminar a %s (%s)?" % (fila.get("nombre_apellidos"),
                                         fila.get("carnet"))):
            return
        if not respaldar_datos_bin_tk(self):
            return
        try:
            self.db.del_cliente(fila["id"])
        except Exception as exc:
            messagebox.showerror("Error", str(exc))
            return
        self.refrescar_clientes()

    # ---------------- pestana de estadisticas (tarjetas y barras)
    def _tab_estadisticas(self, nb):
        tab = ttk.Frame(nb)
        nb.add(tab, text="  Estadisticas")
        cab = ttk.Frame(tab)
        cab.pack(fill="x", padx=10, pady=(8, 0))
        ttk.Label(cab, text="\U0001f4ca  Estadisticas de la base de datos",
                  font=("Segoe UI", 12, "bold"),
                  foreground=CABECERA).pack(side="left")
        ttk.Button(cab, text="Copiar resumen",
                   command=self._copiar_estadisticas).pack(side="right")
        ttk.Label(tab, text="Datos calculados en vivo desde dbusb.db. La "
                            "efectividad es el porcentaje de casos de esa "
                            "herramienta con estado «Reparado».",
                  foreground=SEC, wraplength=900).pack(
            fill="x", padx=10, pady=(2, 6))
        marco = ttk.Frame(tab)
        marco.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        lienzo = tk.Canvas(marco, highlightthickness=0, bg="#f2f9f3")
        scr = ttk.Scrollbar(marco, orient="vertical", command=lienzo.yview)
        lienzo.configure(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y")
        lienzo.pack(side="left", fill="both", expand=True)
        dentro = ttk.Frame(lienzo)
        ventana = lienzo.create_window((0, 0), window=dentro, anchor="nw")
        dentro.bind("<Configure>",
                    lambda e: lienzo.configure(scrollregion=lienzo.bbox("all")))
        lienzo.bind("<Configure>",
                    lambda e: lienzo.itemconfigure(ventana, width=e.width))
        self.panel_stats = dentro
        self.lienzo_stats = lienzo
        self._pintar_estadisticas()
        return tab

    def _texto_estadisticas(self):
        """Resumen en texto (pruebas y boton Copiar resumen)."""
        lineas = []
        try:
            s = self.db.stats()
            total = s["total"] or 0
            pct = int(round(100.0 * s["reparado"] / total)) if total else 0
            lineas.append("Resumen")
            lineas.append("Soluciones %d | Reparadas %d (%d%%) | No reparadas "
                          "%d | En proceso %d"
                          % (total, s["reparado"], pct, s["no_reparado"],
                             s["en_proceso"]))
            lineas.append("Marcas %d | Herramientas %d | Controladores %d | "
                          "Clientes %d" % (s["marcas"], s["herramientas"],
                                           s["controladores"],
                                           self.db.clientes_conteo()))
            lineas.append("Por estado")
            for fila in self.db.por_estado():
                lineas.append("  %-16s %d" % (fila[0], fila[1]))
            lineas.append("Controladores")
            for fila in self.db.familias_conteo():
                lineas.append("  %-26s %d" % (fila[0], fila[1]))
            lineas.append("Herramientas (efectividad)")
            for fila in self.db.por_herramienta():
                lineas.append("  %-36s %3d casos · %3d ok · %3d%%"
                              % (fila[0], fila[1], fila[2], fila[3]))
            lineas.append("Capacidades")
            for fila in self.db.por_capacidad():
                lineas.append("  %-16s %d" % (fila[0], fila[1]))
            lineas.append("Ultimos meses")
            for fila in self.db.por_mes():
                lineas.append("  %s  %d" % (fila[0], fila[1]))
        except Exception as exc:
            lineas.append("No se pudieron calcular las estadisticas: %s" % exc)
        return "\n".join(lineas)

    def _copiar_estadisticas(self):
        try:
            self.clipboard_clear()
            self.clipboard_append(self._texto_estadisticas())
            self.bar.configure(text="  Resumen de estadisticas copiado.")
        except Exception:
            pass
        self.after(3000, self.actualizar_resumen)

    def _tarjeta_stats(self, padre, valor, etiqueta, color, col,
                       compacta=False):
        caja = tk.Frame(padre, bg="#ffffff")
        caja.grid(row=0, column=col, sticky="nsew", padx=(0, 8), pady=4)
        tk.Frame(caja, bg=color, height=4).pack(fill="x")
        tk.Label(caja, text=str(valor), bg="#ffffff", fg=color,
                 font=("Segoe UI", 16 if compacta else 20, "bold")).pack(
            pady=(4, 0))
        tk.Label(caja, text=etiqueta, bg="#ffffff", fg=SEC,
                 font=("Segoe UI", 9), wraplength=170).pack(pady=(0, 6))

    def _seccion_stats(self, padre, titulo):
        ttk.Label(padre, text=titulo, font=("Segoe UI", 10, "bold"),
                  foreground=CABECERA).pack(anchor="w", pady=(10, 4))

    def _barras_stats(self, padre, datos, sufijo="", maximo=None,
                      color="#1f6feb"):
        """Filas con etiqueta, barra y valor, sin dependencias externas."""
        datos = list(datos or [])
        if not datos:
            ttk.Label(padre, text="Sin datos", foreground=SEC).pack(anchor="w")
            return
        maxv = float(maximo or max([float(f[1]) for f in datos] + [1.0]))
        for fila_datos in datos:
            etiqueta, valor = fila_datos[0], fila_datos[1]
            tono = fila_datos[2] if len(fila_datos) > 2 else color
            fila = tk.Frame(padre, bg="#f2f9f3")
            fila.pack(fill="x", pady=1)
            tk.Label(fila, text=str(etiqueta)[:34], bg="#f2f9f3", fg="#1b2a1e",
                     width=34, anchor="w", font=("Segoe UI", 9)).pack(side="left")
            barra = tk.Canvas(fila, height=14, bg="#e6efe8",
                              highlightthickness=0)
            barra.pack(side="left", fill="x", expand=True, padx=(4, 6))

            def _dibuja(ev=None, c=barra, v=valor, m=maxv, t=tono):
                c.delete("all")
                ancho = max(1, c.winfo_width())
                largo = max(3, int((ancho - 4) * (float(v) / m)))
                c.create_rectangle(2, 2, 2 + largo, 12, fill=t, outline="")

            barra.bind("<Configure>", _dibuja)
            tk.Label(fila, text="%s%s" % (valor, sufijo), bg="#f2f9f3",
                     fg="#1b2a1e", width=7, anchor="e",
                     font=("Segoe UI", 9, "bold")).pack(side="right")

    def _pintar_estadisticas(self):
        panel = getattr(self, "panel_stats", None)
        if panel is None:
            return
        for hijo in panel.winfo_children():
            hijo.destroy()
        try:
            s = self.db.stats()
            total = s["total"] or 0
            pct = int(round(100.0 * s["reparado"] / total)) if total else 0
            try:
                clientes = self.db.clientes_conteo()
            except Exception:
                clientes = 0
            cifras = tk.Frame(panel, bg="#f2f9f3")
            cifras.pack(fill="x", pady=(2, 2))
            for i, (valor, etiqueta, color) in enumerate((
                    (total, "Casos registrados", "#1f6feb"),
                    ("%d%%" % pct, "Efectividad global", "#0e7490"),
                    (clientes, "Clientes", "#65a30d"),
                    (s["controladores"], "Controladores", "#7c3aed"))):
                cifras.columnconfigure(i, weight=1, uniform="kpi")
                self._tarjeta_stats(cifras, valor, etiqueta, color, i)
            mini = tk.Frame(panel, bg="#f2f9f3")
            mini.pack(fill="x", pady=(2, 6))
            for i, (valor, etiqueta, color) in enumerate((
                    (s["reparado"], "Reparados", "#16a34a"),
                    (s["en_proceso"], "En proceso", "#d97706"),
                    (s["marcas"], "Marcas", "#0891b2"),
                    (s["herramientas"], "Herramientas", "#be185d"))):
                mini.columnconfigure(i, weight=1, uniform="kpi2")
                self._tarjeta_stats(mini, valor, etiqueta, color, i,
                                    compacta=True)
            self._seccion_stats(panel, "Casos por estado")
            self._barras_stats(panel, self.db.por_estado())
            self._seccion_stats(panel, "Controladores mas frecuentes")
            self._barras_stats(panel, self.db.familias_conteo()[:10])
            self._seccion_stats(panel, "Efectividad por herramienta")
            self._barras_stats(
                panel,
                [(str(f[0])[:36], f[3]) for f in self.db.por_herramienta()[:10]],
                sufijo="%", maximo=100, color="#16a34a")
            self._seccion_stats(panel, "Capacidades mas frecuentes")
            self._barras_stats(
                panel, [(str(c), n) for c, n in self.db.por_capacidad(10)],
                color="#7c3aed")
            self._seccion_stats(panel, "Casos por mes (ultimos 12)")
            self._barras_stats(panel, self.db.por_mes()[-12:], color="#0891b2")
        except Exception as exc:
            ttk.Label(panel, text="No se pudieron calcular las estadisticas: %s"
                      % exc).pack(anchor="w", pady=6)

    # ---------------- acerca de
    def _acerca_de(self):
        top = tk.Toplevel(self)
        top.title("Acerca de BDRepairUSB")
        top.transient(self)
        top.geometry("520x400")
        marco = ttk.Frame(top, padding=14)
        marco.pack(fill="both", expand=True)

        cab = ttk.Frame(marco)
        cab.pack(fill="x")
        logo = self._icono("logo", 128)
        if logo:
            ttk.Label(cab, image=logo).pack(side="left", padx=(0, 12))
        ttk.Label(cab, text=MARCA,
                  font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(cab, text="Version %s" % APP_VERSION,
                  font=("Segoe UI", 11)).pack(anchor="w")
        ttk.Label(cab, text="Controladores, marcas y proteccion contra "
                            "escritura de memorias USB",
                  foreground="#5f7a63").pack(anchor="w")

        est = licencia.estado()
        funciones = ", ".join(licencia.NOMBRE_FUNCION.get(f, f)
                              for f in (est["funciones"] or [])) or "â€”"
        texto = ("\n  Version: %s\n  Python: %s\n  Tk: %s\n"
                 "  Base de datos: %s\n"
                 "  Licencia: %s (%s)\n\n  %s\n  © %s %s\n"
                 "  Software protegido por licencia.\n"
                 % (APP_VERSION, sys.version.split()[0], tk.TkVersion,
                    self.db.path, est["motivo"], funciones, MARCA_LARGA,
                    time.strftime("%Y"), MARCA))
        caja = tk.Text(marco, height=13, wrap="word", relief="flat",
                       bg="#f2f9f3", highlightthickness=1,
                       highlightcolor="#c7e0cd")
        caja.insert("1.0", texto)
        caja.configure(state="disabled")
        caja.pack(fill="both", expand=True, pady=(12, 8))

        fila = ttk.Frame(marco)
        fila.pack(fill="x")
        ttk.Button(fila, text="Licenciaâ€¦",
                   command=lambda: (top.destroy(), self.gestionar_licencia())
                   ).pack(side="right")
        ttk.Button(fila, text="Cerrar",
                   command=top.destroy).pack(side="right", padx=8)
        return top

    # ---------------- licencia
    # ---------------- ayuda (menu Ayuda + F1)
    def _atajo_ayuda(self, _evento=None):
        self._ayuda(inicial=False)
        return "break"

    def _info_licencia(self):
        est = licencia.estado()
        return dict(estado=est["motivo"], precio=licencia.PRECIO,
                    tarjeta=licencia.TARJETA, telefono=licencia.TELEFONO)

    def _ayuda(self, inicial=False):
        top = tk.Toplevel(self)
        top.title("Primeros pasos" if inicial else "Ayuda de BDRepairUSB")
        top.transient(self)
        top.geometry("780x620")
        marco = ttk.Frame(top, padding=10)
        marco.pack(fill="both", expand=True)

        cab = ttk.Frame(marco)
        cab.pack(fill="x")
        ttk.Label(cab,
                  text=("Primeros pasos" if inicial
                        else "Como funciona esta aplicacion"),
                  font=("Segoe UI", 12, "bold")).pack(anchor="w")

        cuerpo = ttk.Frame(marco)
        cuerpo.pack(fill="both", expand=True, pady=(6, 8))
        txt = tk.Text(cuerpo, wrap="word", relief="flat", bg="#f2f9f3",
                      font=("Consolas", 10))
        scr = ttk.Scrollbar(cuerpo, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        txt.insert("1.0", ayuda_texto(self._info_licencia()))
        txt.configure(state="disabled")

        pie = ttk.Frame(marco)
        pie.pack(fill="x")
        if inicial:
            def completa():
                top.destroy()
                self._ayuda(inicial=False)
            ttk.Button(pie, text="Ver la ayuda completa",
                       command=completa).pack(side="left")
        ttk.Button(fila, text=idioma.t("btn.cerrar"),
                   command=top.destroy).pack(side="right")
        return top

    def primeros_pasos(self):
        """Primer arranque: muestra la pantalla de bienvenida una vez."""
        marcar_visto("primeros_pasos.dat")
        self._ayuda(inicial=True)

    def _comprobar_actualizaciones(self):
        """Consulta usbdev.ru y flashboot.ru y muestra el informe."""
        top = tk.Toplevel(self)
        top.title("Actualizaciones de herramientas")
        top.transient(self)
        top.geometry("880x620")
        marco = ttk.Frame(top, padding=10)
        marco.pack(fill="both", expand=True)

        cab = ttk.Frame(marco)
        cab.pack(fill="x")
        ttk.Label(cab, text="Comprobacion de versiones",
                  font=("Segoe UI", 12, "bold")).pack(anchor="w")
        etiqueta = ttk.Label(cab,
                             text="Consultando usbdev.ru y flashboot.ru ...")
        etiqueta.pack(anchor="w")

        cuerpo = ttk.Frame(marco)
        cuerpo.pack(fill="both", expand=True, pady=(8, 8))
        txt = tk.Text(cuerpo, wrap="word", relief="flat", bg="#f2f9f3",
                      font=("Consolas", 9))
        scr = ttk.Scrollbar(cuerpo, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=scr.set)
        scr.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        top.update()

        def avance(i, total, nombre):
            etiqueta.config(text="%d/%d  %s" % (i, total, nombre))
            try:
                top.update()
            except tk.TclError:
                pass

        try:
            res = fuentes.comprobar_todo(self.db, progreso=avance)
        except Exception as exc:
            res = []
            etiqueta.config(text="Error: %s" % exc)

        nuevas = []
        if res:
            etiqueta.config(text="Buscando herramientas nuevas ...")
            try:
                nuevas = fuentes.descubrir(self.db, progreso=avance)
            except Exception:
                nuevas = []

        if res:
            txt.insert("1.0", fuentes.informe_texto(res))
            cuenta = fuentes.resumen(res)
            etiqueta.config(
                text="Terminado: %d actualizadas, %d desactualizadas, "
                     "%d por revisar, %d sin internet, %d nuevas."
                     % (cuenta.get("actualizada", 0),
                        cuenta.get("desactualizada", 0),
                        cuenta.get("por verificar", 0),
                        cuenta.get("sin internet", 0),
                        len(nuevas)))
            try:
                self.cargar_tablas_aux()
            except Exception:
                pass
        else:
            txt.insert("1.0",
                       "No se pudo comprobar ninguna herramienta.\n"
                       "Comprueba tu conexion a internet y vuelve a "
                       "intentarlo.")
        txt.configure(state="disabled")

        pie = ttk.Frame(marco)
        pie.pack(fill="x")
        ttk.Button(pie, text="Abrir usbdev.ru",
                   command=lambda: fuentes.abrir(
                       "https://usbdev.ru/files/")).pack(side="left")
        ttk.Button(pie, text="Abrir flashboot.ru",
                   command=lambda: fuentes.abrir(
                       "https://flashboot.ru/files/")).pack(side="left",
                                                            padx=6)
        ttk.Button(pie, text="Limpiar cache web",
                   command=lambda: etiqueta.config(
                       text="Cache borrada: %d paginas"
                            % fuentes.limpiar_cache())).pack(side="left")

        def aplicar():
            cambios = fuentes.cambios_pendientes(res)
            if not cambios:
                messagebox.showinfo(
                    "Aplicar versiones",
                    "No hay versiones nuevas que aplicar: todo esta "
                    "actualizado o por verificar.")
                return
            lista = "\n".join("• %s: %s → %s" % (
                c["nombre"], c["vieja"] or "?", c["nueva"])
                for c in cambios)
            if not messagebox.askyesno(
                    "Aplicar versiones",
                    "Se actualizaran %d herramientas:\n\n%s\n\n¿Aplicar "
                    "los cambios?" % (len(cambios), lista)):
                return
            if not respaldar_datos_bin_tk(top):
                return
            aplicados = fuentes.aplicar_actualizaciones(self.db, res)
            messagebox.showinfo(
                "Aplicar versiones",
                "%d de %d herramientas actualizadas en la tabla.\n\n"
                "Se vuelve a comprobar para mostrar el resultado."
                % (len(aplicados), len(cambios)))
            top.destroy()
            self._comprobar_actualizaciones()

        ttk.Button(pie, text="Aplicar versiones…",
                   command=aplicar).pack(side="left", padx=6)

        def ver_nuevas():
            """Lista las herramientas detectadas con casillas para agregar."""
            if not nuevas:
                messagebox.showinfo("Herramientas nuevas",
                                    "No se detectaron herramientas nuevas.")
                return
            topn = tk.Toplevel(top)
            topn.title("Herramientas nuevas detectadas")
            topn.transient(top)
            topn.geometry("560x420")
            mn = ttk.Frame(topn, padding=10)
            mn.pack(fill="both", expand=True)
            ttk.Label(mn, text="Marcadas por defecto. Las versiones son las "
                               "que aparecen en la web; el sistema "
                               "operativo queda por confirmar.",
                      foreground=SEC, wraplength=520).pack(anchor="w")
            caja = ttk.Frame(mn)
            caja.pack(fill="both", expand=True, pady=(8, 8))
            scra = ttk.Scrollbar(caja, orient="vertical")
            scra.pack(side="right", fill="y")
            cajon = tk.Canvas(caja, highlightthickness=0,
                              yscrollcommand=scra.set)
            cajon.pack(side="left", fill="both", expand=True)
            scra.config(command=cajon.yview)
            marco_c = ttk.Frame(cajon)
            cajon.create_window((0, 0), window=marco_c, anchor="nw")
            marco_c.bind("<Configure>",
                         lambda e: cajon.configure(
                             scrollregion=cajon.bbox("all")))

            seleccion = {}
            for c in nuevas[:40]:
                var = tk.BooleanVar(value=True)
                ttk.Checkbutton(
                    marco_c,
                    text="%s  %s   ·   %s   ·   %s"
                         % (c["nombre"], c["version"], c["categoria"],
                            c["fuente"]),
                    variable=var).pack(anchor="w", pady=1)
                seleccion[c["nombre"]] = (var, c)

            def alta():
                elegidas = [c for var, c in seleccion.values() if var.get()]
                if not elegidas:
                    messagebox.showinfo("Herramientas nuevas",
                                        "Marca primero alguna herramienta.")
                    return
                lista = "\n".join("• %s %s" % (c["nombre"], c["version"])
                                  for c in elegidas)
                if not messagebox.askyesno(
                        "Herramientas nuevas",
                        "Se agregaran %d herramientas:\n\n%s\n\n¿Continuar?"
                        % (len(elegidas), lista)):
                    return
                if not respaldar_datos_bin_tk(topn):
                    return
                agregadas = fuentes.agregar_nuevas(self.db, elegidas)
                try:
                    self.cargar_tablas_aux()
                except Exception:
                    pass
                messagebox.showinfo(
                    "Herramientas nuevas",
                    "%d herramientas agregadas a la tabla Herramientas."
                    % len(agregadas))
                topn.destroy()

            pie2 = ttk.Frame(mn)
            pie2.pack(fill="x")
            ttk.Button(pie2, text="Agregar seleccionadas",
                       command=alta).pack(side="right")
            ttk.Button(pie2, text="Cerrar",
                       command=topn.destroy).pack(side="right", padx=6)

        ttk.Button(pie, text="Herramientas nuevas (%d)" % len(nuevas),
                   command=ver_nuevas).pack(side="left")
        ttk.Button(pie, text="Reintentar",
                   command=lambda: (top.destroy(),
                                    self._comprobar_actualizaciones())
                   ).pack(side="right")
        ttk.Button(pie, text="Cerrar",
                   command=top.destroy).pack(side="right", padx=6)
        return top

    def _requiere(self, funcion):
        if licencia.tiene(funcion):
            return True
        self.gestionar_licencia(funcion)
        if licencia.tiene(funcion):
            return True
        self.bar.configure(text="  Funcion bloqueada: %s · Licencia %s · "
                                "Tarjeta %s · Info al %s"
                           % (licencia.NOMBRE_FUNCION.get(funcion, funcion),
                              licencia.PRECIO, licencia.TARJETA,
                              licencia.TELEFONO))
        return False

    def gestionar_licencia(self, funcion=None):
        top = tk.Toplevel(self)
        top.title("Licencia de BDRepairUSB")
        top.transient(self)
        top.geometry("720x560")
        marco = ttk.Frame(top, padding=12)
        marco.pack(fill="both", expand=True)

        estado = licencia.estado()
        color = "#16a34a" if estado["activa"] else "#d97706"
        ttk.Label(marco, text="Estado de la licencia",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        caja = tk.Frame(marco, bg="#f2f9f3", highlightthickness=1,
                        highlightbackground="#c7e0cd")
        caja.pack(fill="x", pady=(4, 10))
        funcs = ", ".join(licencia.NOMBRE_FUNCION.get(f, f)
                          for f in (estado["funciones"] or [])) or "â€”"
        cuerpo = ("  %s\n  %s\n  Titular: %s   Carnet: %s\n"
                  "  Emitida: %s   Caduca: %s   Restan: %s\n"
                  "  Funciones: %s\n  Equipo: %s (%s)"
                  % ("LICENCIA ACTIVA" if estado["activa"] else estado["motivo"].upper(),
                     estado["motivo"], estado["titular"] or "â€”",
                     estado["ci"] or "â€”", estado["emitida"] or "â€”",
                     estado["caduca"] or "â€”",
                     ("%s dias" % estado["dias"]) if estado["dias"] is not None else "â€”",
                     funcs, estado["equipo"] or "â€”",
                     "coincide" if estado["equipo_correcto"] else "no coincide"))
        tk.Label(caja, text=cuerpo, justify="left", anchor="w", bg="#f2f9f3",
                 fg=color, font=("Segoe UI", 9, "bold")).pack(fill="x", padx=8,
                                                              pady=8)

        fila = ttk.Frame(marco)
        fila.pack(fill="x", pady=4)
        ttk.Label(fila, text="Clave:").pack(side="left")
        ed = ttk.Entry(fila, width=56)
        ed.pack(side="left", padx=6, fill="x", expand=True)

        def activar():
            texto = ed.get().strip()
            if not texto:
                messagebox.showwarning("Clave vacia",
                                       "Pega la clave de licencia.", parent=top)
                return
            datos, motivo = licencia.validar_texto(texto)
            if not datos:
                messagebox.showwarning("Clave no valida", motivo, parent=top)
                return
            try:
                licencia.guardar(texto)
            except OSError as exc:
                messagebox.showerror("No se pudo guardar", str(exc), parent=top)
                return
            ed.delete(0, "end")
            messagebox.showinfo("Licencia activada", "Licencia guardada.",
                                parent=top)
            top.destroy()
            self._pintar_licencia()

        ttk.Button(fila, text="Activar",
                   command=activar).pack(side="left", padx=(6, 0))

        def elegir():
            ruta = filedialog.askopenfilename(
                title="Elegir fichero de licencia", initialdir=BASE_DIR,
                filetypes=[("Licencias", "*.lic *.txt"), ("Todos", "*.*")],
                parent=top)
            if not ruta:
                return
            try:
                with open(ruta, "r", encoding="utf-8") as fh:
                    texto = fh.read().strip()
            except (OSError, UnicodeDecodeError) as exc:
                messagebox.showerror("Error al leer", str(exc), parent=top)
                return
            datos, motivo = licencia.validar_texto(texto)
            if not datos:
                messagebox.showwarning("Fichero no valido", motivo, parent=top)
                return
            licencia.guardar(texto)
            top.destroy()
            self._pintar_licencia()

        ttk.Button(marco, text="Elegir fichero .lic",
                   command=elegir).pack(anchor="w", pady=4)
        ttk.Button(marco, text="Copiar huella de este equipo",
                   command=lambda: (self.clipboard_clear(),
                                    self.clipboard_append(
                                        licencia.huella_equipo()),
                                    messagebox.showinfo(
                                        "Huella copiada",
                                        "Huella copiada:\n%s"
                                        % licencia.huella_equipo(),
                                        parent=top))
                   ).pack(anchor="w", pady=4)
        ttk.Button(marco, text="Quitar licencia",
                   command=lambda: (licencia.borrar(), top.destroy(),
                                    self._pintar_licencia())
                   ).pack(anchor="w", pady=4)

        ttk.Label(marco, text="Datos de compra",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(10, 2))
        compra = tk.Text(marco, height=12, wrap="word", relief="flat",
                         bg="#f2f9f3")
        compra.insert("1.0", licencia.mensaje_compra(funcion))
        compra.configure(state="disabled")
        compra.pack(fill="both", expand=True, pady=(0, 8))
        return top

    def _pintar_licencia(self):
        """Vuelve a pintar el resumen tras cambiar la licencia."""
        self.actualizar_resumen()

    def cargar_filtros(self):
        self.cb_marca["values"] = ("",) + tuple(self.db.distinct("soluciones", "marca"))
        self.cb_ctrl["values"] = ("",) + tuple(
            self.db.distinct("soluciones", "controlador"))
        self.cb_cap["values"] = ("",) + tuple(self.db.capacidades())
        self.cb_herr["values"] = ("",) + tuple(
            self.db.distinct("soluciones", "herramienta"))
        self.cb_part["values"] = ("",) + tuple(
            self.db.distinct("soluciones", "controller_number"))
        self.cb_flash["values"] = ("",) + tuple(
            self.db.distinct("soluciones", "flash_id_code"))

    def cargar_tablas_aux(self):
        self.tab_marcas.delete(*self.tab_marcas.get_children())
        for fila in self.db.list_marcas():
            conf = fila["confiabilidad"] or 0
            self.tab_marcas.insert("", "end", values=(
                fila["nombre"], fila["pais_origen"] or "", fila["sitio_web"] or "",
                "\u2605" * conf + "\u2606" * (5 - conf)), tags=("negrita",))
        self._herr_filas = self.db.list_herramientas()
        self.pintar_herr()

    def _pintar_tips(self):
        self.tips.config(state="normal")
        self.tips.delete("1.0", "end")
        self.tips.insert("end", "MEMORIA PROTEGIDA CONTRA ESCRITURA\n", "titulo")
        self.tips.insert("end", "Herramienta por familia de controlador, segun los "
                                "casos registrados en la BD:\n\n", "sub")
        for nombre, mptool, ctrl in tabla_familias_plana(self.db.familias_conteo()):
            self.tips.insert("end", "%s\n" % nombre, "sub")
            self.tips.insert("end", "   MPTool: %s\n" % mptool)
            self.tips.insert("end", "   En la BD: %s\n\n" % ", ".join(ctrl))
        self.tips.insert("end", tips_planos(self.db))
        self.tips.config(state="disabled")

    def actualizar_resumen(self):
        try:
            s = self.db.stats()
            self.chips["total"].config(text="\U0001f4e6 %d casos" % s["total"])
            self.chips["reparado"].config(text="\u2713 %d reparados" % s["reparado"])
            self.chips["no_reparado"].config(text="\u2717 %d no reparados"
                                             % s["no_reparado"])
            self.chips["en_proceso"].config(text="\u2026 %d en proceso"
                                            % s["en_proceso"])
            est = licencia.estado()
            candado = "\U0001f513" if est["activa"] else "\U0001f512"
            self.bar.config(text="  %s  Soluciones: %d   Marcas: %d   "
                                 "Herramientas: %d   Controladores: %d   |   %s   |   %s"
                           % (candado, s["total"], s["marcas"], s["herramientas"],
                              s["controladores"], self.db.path, est["motivo"]))
        except Exception:
            pass
        try:
            self._pintar_estadisticas()
        except Exception:
            pass

    def clave_orden(self, r):
        col = self.orden_col
        if col == "id":
            v = r.get("id")
            return (0, int(v)) if isinstance(v, int) else (1, 0)
        if col == "capacidad":
            return (0,) + clave_capacidad(str(r.get("capacidad") or ""))
        return (0, str(r.get(col) or "").lower())

    def ordenar(self, col):
        self.orden_dir = -1 if self.orden_col == col else 1
        self.orden_col = col
        self.pintar()
        titulo = dict((c[0], c[1]) for c in COLS)[col]
        self.bar.config(text="  Ordenado por %s (%s)   |   %s"
                        % (titulo, "ascendente" if self.orden_dir > 0
                           else "descendente", self.db.path))

    def pintar(self):
        if self.orden_col:
            self.rows.sort(key=lambda r: (self.clave_orden(r), r.get("id") or 0),
                           reverse=self.orden_dir < 0)
        self.tree.delete(*self.tree.get_children())
        for r in self.rows:
            tags = ["par"]
            if r.get("estado") in ESTADO_STYLE:
                tags.insert(0, _tag_estado(r["estado"]))
            if "FALSA" in str(r.get("capacidad") or "").upper():
                tags.insert(0, "falsa")
            self.tree.insert("", "end", iid=str(r["id"]),
                             values=[r.get(c[0]) or "" for c in COLS],
                             tags=tuple(tags))
        kids = self.tree.get_children()
        if kids:
            self.tree.selection_set(kids[0])
            self.tree.see(kids[0])
        else:
            self.detalle_vacio("No hay resultados con estos filtros.")

    def buscar(self):
        limite = self.cb_limite.get()
        try:
            self.rows = self.db.search(
                marca=self.cb_marca.get().strip(),
                controlador=self.cb_ctrl.get().strip(),
                capacidad=self.cb_cap.get().strip(),
                herramienta=self.cb_herr.get().strip(),
                estado=self.cb_estado.get().strip(),
                texto=self.txt.get().strip(),
                limite=0 if limite == "Todas" else int(limite),
                controller_number=self.cb_part.get().strip(),
                flash_id_code=self.cb_flash.get().strip())
        except Exception as exc:
            messagebox.showerror("Error de base de datos", exc)
            return
        self.pintar()
        if not self.rows:
            self.bar.config(text="  Sin resultados para los filtros indicados")
        else:
            self.bar.config(text="  %d resultados" % len(self.rows))

    def _alternar_filtros_tk(self):
        """Muestra u oculta los filtros secundarios (fila2)."""
        abierto = getattr(self, "_filtros_abiertos", False)
        if abierto:
            self.fila2.pack_forget()
            self.b_mas_filtros.config(text="Mas filtros \u25bc")
        else:
            self.fila2.pack(fill="x", pady=(6, 0))
            self.b_mas_filtros.config(text="Menos filtros \u25be")
        self._filtros_abiertos = not abierto

    def limpiar(self):
        for cb in (self.cb_marca, self.cb_ctrl, self.cb_cap, self.cb_herr,
                   self.cb_part, self.cb_flash, self.cb_estado):
            cb.set("")
        self.txt.delete(0, "end")
        self.orden_col = None
        self.buscar()

    def buscar_flash(self):
        """Filtra por Flash ID y muestra el diálogo de casos relacionados."""
        pref = self.cb_flash.get().strip() or self.txt.get().strip()
        top = tk.Toplevel(self)
        top.title("Busqueda por Flash ID")
        top.transient(self)
        top.geometry("980x520")
        marco = ttk.Frame(top, padding=10)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="Identificar casos por el mismo NAND",
                  font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(marco, text="Pega el Flash ID que devuelve ChipGenius (con o sin espacios).",
                  foreground=SEC).pack(anchor="w", pady=(0, 6))
        fila = ttk.Frame(marco)
        fila.pack(fill="x", pady=(0, 6))
        ed = ttk.Entry(fila)
        ed.pack(side="left", fill="x", expand=True)
        ed.insert(0, pref)
        lbl = ttk.Label(marco, text="Introduce un Flash ID para empezar.",
                        foreground=SEC)
        lbl.pack(anchor="w")
        cols = tuple(c[0] for c in COLS)
        tabla = ttk.Treeview(marco, columns=cols, show="headings", height=14)
        for col, titulo, ancho in COLS:
            tabla.heading(col, text=titulo)
            tabla.column(col, width=ancho, anchor="w")
        sy = ttk.Scrollbar(marco, orient="vertical", command=tabla.yview)
        tabla.configure(yscrollcommand=sy.set)
        tabla.pack(side="left", fill="both", expand=True, pady=(6, 0))
        sy.pack(side="left", fill="y", pady=(6, 0))

        def buscar():
            p = ed.get().strip()
            tabla.delete(*tabla.get_children())
            if not p:
                lbl.config(text="Introduce un Flash ID para empezar.")
                return
            filas = self.db.buscar_flash_id(p)
            for r in filas:
                tabla.insert("", "end", values=[r.get(c[0]) or "" for c in COLS])
            if filas:
                lbl.config(text="%d caso(s) con Flash ID que empieza por %s."
                                % (len(filas), p.upper()))
            else:
                lbl.config(text="No hay casos con ese prefijo de Flash ID.")
            self.cb_flash.set(p)
            self.txt.delete(0, "end")
            self.txt.insert(0, p)
            try:
                self.nb.select(0)
            except Exception:
                pass
            self.buscar()

        ttk.Button(fila, text="Buscar", command=buscar).pack(side="left", padx=6)
        ttk.Button(fila, text=idioma.t("btn.cerrar"),
                   command=top.destroy).pack(side="right", padx=6)
        ed.bind("<Return>", lambda _e: buscar())
        if pref:
            buscar()

    def seleccion(self):
        sel = self.tree.selection()
        if not sel:
            return None
        return next((r for r in self.rows if str(r["id"]) == sel[0]), None)

    def detalle_vacio(self, texto):
        self.det.config(state="normal")
        self.det.delete("1.0", "end")
        self.det.insert("1.0", texto)
        self.det.config(state="disabled")

    def detalle(self):
        r = self.seleccion()
        if not r:
            return
        nombre, mptool, consejos = familia_de(r)
        self.det.tag_config("seccion", foreground=CABECERA,
                            font=("Segoe UI", 10, "bold"))
        self.det.tag_config("estado_res", foreground=AZUL,
                            font=("Segoe UI", 9, "bold"))
        self.det.config(state="normal")
        self.det.delete("1.0", "end")
        # Encabezado principal: marca + capacidad
        self.det.insert("end", "%s  %s\n" % (r.get("marca") or "",
                                             r.get("capacidad") or ""), "titulo")
        # ID y Flash ID resaltados (seccion superior)
        id_valor = r.get("id") or r.get("numero_serie") or "-"
        flash_valor = r.get("flash_id_code") or "-"
        estado_valor = r.get("estado") or "-"
        self.det.insert("end", "ID: %s   Flash ID: %s\n" % (id_valor, flash_valor),
                        "seccion")
        # Estado resaltado con color
        self.det.insert("end", "Estado: ", "campo")
        self.det.insert("end", estado_valor + "\n", "estado_res")
        if "FALSA" in str(r.get("capacidad") or "").upper():
            self.det.insert("end", "AVISO: capacidad falsificada. Fija el User Area "
                                   "Size real del NAND en el MPTool.\n", "aviso")
        self.det.insert("end", "\n", "campo")
        # Datos tecnicos (seccion)
        self.det.insert("end", "DATOS TECNICOS\n", "seccion")
        for etiqueta, campo in (("Controlador", "controlador"),
                                ("Controller N\u00ba", "controller_number"),
                                ("Flash IDE name", "flash_ide_name"),
                                ("Herramienta", "herramienta"),
                                ("Fecha", "fecha_agregado")):
            valor = r.get(campo)
            self.det.insert("end", "%-18s %s\n"
                            % (etiqueta + ":", valor if valor else "-"), "campo")
        self.det.insert("end", "\n", "campo")
        # Observaciones (seccion)
        self.det.insert("end", "OBSERVACIONES\n", "seccion")
        self.det.insert("end", "%s\n" % (r.get("observaciones") or "-"), "campo")
        self.det.insert("end", "\n", "campo")
        # Tip de proteccion contra escritura
        self.det.insert("end", "Tip de proteccion contra escritura - %s\n" % nombre,
                        "titulo")
        self.det.insert("end", "Herramienta sugerida: %s\n"
                        % (r.get("herramienta") or mptool), "campo")
        for consejo in consejos:
            self.det.insert("end", "  - %s\n" % sin_html(consejo), "tip")
        self.det.config(state="disabled")

    def copiar(self):
        r = self.seleccion()
        if r:
            self.clipboard_clear()
            self.clipboard_append(ficha_plana(r))
            self.bar.config(text="  Ficha copiada al portapapeles")

    def exportar(self):
        if not self._requiere("csv"):
            return
        if not self.rows:
            messagebox.showinfo("Exportar", "No hay resultados para exportar.")
            return
        ruta = filedialog.asksaveasfilename(
            parent=self, title="Exportar CSV",
            initialfile=os.path.join(BASE_DIR, "soluciones_filtradas.csv"),
            defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not ruta:
            return
        try:
            with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
                fh.write("# %s\n" % MARCA_LARGA)
                w = csv.writer(fh)
                w.writerow([c[1] for c in COLS] + ["Fecha agregado", "Observaciones"])
                for r in self.rows:
                    w.writerow([r.get(c[0]) or "" for c in COLS]
                               + [r.get("fecha_agregado") or "",
                                  r.get("observaciones") or ""])
        except OSError as exc:
            messagebox.showerror("Error", exc)
            return
        self.bar.config(text="  Exportado: %s" % ruta)

    def exportar_xlsx(self):
        """Exporta los resultados filtrados a Excel (.xlsx)."""
        if not self._requiere("xlsx"):
            return
        if not self.rows:
            messagebox.showinfo("Exportar", "No hay resultados para exportar.")
            return
        try:
            from openpyxl import Workbook
        except ImportError:
            messagebox.showerror(
                "Error", "openpyxl no esta instalado. No se puede "
                "exportar a Excel.")
            return
        ruta = filedialog.asksaveasfilename(
            parent=self, title="Exportar a Excel",
            initialfile=os.path.join(BASE_DIR, "soluciones_filtradas.xlsx"),
            defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")])
        if not ruta:
            return
        try:
            exportar_xlsx_ruta(self.rows, ruta)
        except Exception as exc:
            messagebox.showerror("Error al exportar a XLSX", str(exc))
            return
        self.bar.config(text="  Exportado a Excel: %s" % ruta)

    def exportar_bd(self):
        """Copia completa de la base (funcion de licencia)."""
        if not self._requiere("bd"):
            return
        ruta = filedialog.asksaveasfilename(
            parent=self, title="Exportar copia completa de la base",
            initialfile=os.path.join(BASE_DIR, "dbusb_copia.db"),
            defaultextension=".db", filetypes=[("Base de datos SQLite", "*.db")])
        if not ruta:
            return
        try:
            n = copiar_bd(self.db, ruta)
        except OSError as exc:
            messagebox.showerror("No se pudo exportar", str(exc))
            return
        messagebox.showinfo(
            "Copia de la base",
            "Copia guardada:\n%s\n\n%d bytes.\n\nEs una base sqlite valida y "
            "se abre con cualquier visor; en el ejecutable la base que usa la "
            "aplicacion no es un fichero .db, asi que esta copia solo existe "
            "si tu decides crearla." % (ruta, n))

    def agregar(self):
        top = tk.Toplevel(self)
        top.title("Nuevo caso")
        top.transient(self)
        campos = [("marca", "Marca comercial *"), ("capacidad", "Capacidad"),
                  ("controlador", "Controlador *"),
                  ("controller_number", "Controller number"),
                  ("flash_id_code", "Flash ID code"),
                  ("flash_ide_name", "Flash IDE name"),
                  ("herramienta", "Herramienta *"),
                  ("observaciones", "Observaciones / tip")]
        entradas = {}
        for i, (clave, etiqueta) in enumerate(campos):
            ttk.Label(top, text=etiqueta).grid(row=i, column=0, sticky="w",
                                                padx=8, pady=3)
            e = ttk.Entry(top, width=46)
            e.grid(row=i, column=1, padx=8, pady=3)
            entradas[clave] = e
        ttk.Label(top, text="Estado").grid(row=len(campos), column=0, sticky="w",
                                            padx=8, pady=3)
        estado = ttk.Combobox(top, values=("Reparado", "En proceso", "No reparado"),
                              width=43)
        estado.set("En proceso")
        estado.grid(row=len(campos), column=1, padx=8, pady=3)

        fondo = top.cget("bg")
        fila_usb = tk.Frame(top, bg=fondo)
        fila_usb.grid(row=len(campos) + 1, column=0, columnspan=2,
                      sticky="w", padx=8, pady=(8, 0))
        lbl_usb = tk.Label(
            top, text="Conecta la memoria y pulsa Detectar USB. Rellena "
                      "solo los campos vacios con lo que Windows expone; "
                      "el Flash ID se lee con ChipGenius.", fg=SEC, bg=fondo,
            wraplength=440, justify="left", anchor="w")
        lbl_usb.grid(row=len(campos) + 2, column=0, columnspan=2,
                     sticky="w", padx=8)

        def aplicar_usb(usb):
            """Rellena solo los campos vacios y devuelve las claves tocadas."""
            datos = detector_usb.datos_para_formulario(usb)
            puestos = []
            for clave, valor in datos.items():
                if clave not in entradas:
                    continue
                valor = (valor or "").strip()
                if valor and not entradas[clave].get().strip():
                    entradas[clave].insert(0, valor)
                    puestos.append(clave)
            texto = detector_usb.mensaje_detectada(usb)
            if not puestos:
                texto += " Los campos ya tenian datos: no se cambio nada."
            elif len(puestos) < len(datos):
                texto += " Solo se rellenaron los campos vacios."
            lbl_usb.configure(text=texto, fg="#16a34a")
            return puestos

        def elegir_usb(detecciones):
            """Con una sola memoria no pregunta; con varias abre selector."""
            if len(detecciones) == 1:
                return detecciones[0]
            sel = tk.Toplevel(top)
            sel.title("Elegir memoria")
            sel.transient(top)
            tk.Label(sel, text="Hay varias memorias conectadas:",
                     bg=fondo, fg="#1b2a1e").pack(anchor="w", padx=10,
                                                  pady=(10, 4))
            lista = tk.Listbox(sel, width=40,
                               height=min(6, len(detecciones)),
                               exportselection=False)
            for unidad in detecciones:
                lista.insert("end", detector_usb.describir(unidad))
            lista.pack(fill="both", expand=True, padx=10)
            lista.selection_set(0)
            elegido = {"valor": None}

            def aceptar():
                indice = lista.curselection()
                if indice:
                    elegido["valor"] = detecciones[indice[0]]
                sel.destroy()

            botones_sel = tk.Frame(sel, bg=fondo)
            botones_sel.pack(fill="x", padx=10, pady=8)
            ttk.Button(botones_sel, text="Usar esta",
                       command=aceptar).pack(side="right")
            ttk.Button(botones_sel, text="Cancelar",
                       command=sel.destroy).pack(side="right", padx=6)
            lista.bind("<Double-Button-1>", lambda e: aceptar())
            sel.grab_set()
            top.wait_window(sel)
            return elegido["valor"]

        def detectar_usb():
            try:
                detecciones = detector_usb.listar_usb_extraibles()
            except Exception as exc:
                lbl_usb.configure(
                    text="No se pudieron leer las unidades: %s" % exc,
                    fg="#b91c1c")
                return []
            if not detecciones:
                lbl_usb.configure(
                    text="No se detectó ninguna memoria USB extraíble.",
                    fg="#b91c1c")
                return []
            usb = elegir_usb(detecciones)
            if usb is None:
                return []
            return aplicar_usb(usb)

        ttk.Button(fila_usb, text="\U0001f50c  Detectar USB",
                   command=detectar_usb).pack(side="left")
        top._entradas = entradas
        top._lbl_usb = lbl_usb
        top._aplicar_usb = aplicar_usb
        top._detectar_usb = detectar_usb
        top._estado = estado

        def guardar():
            datos = {k: e.get().strip() for k, e in entradas.items()}
            datos["estado"] = estado.get()
            faltan = [k for k in ("marca", "controlador", "herramienta")
                      if not datos.get(k)]
            if faltan:
                messagebox.showwarning(
                    "Faltan datos", "Campos obligatorios: %s" % ", ".join(faltan))
                return
            if not respaldar_datos_bin_tk(top):
                return
            try:
                nid = self.db.add_solucion(datos)
            except Exception as exc:
                messagebox.showerror("Error", exc)
                return
            messagebox.showinfo("Guardado", "Solucion guardada con ID %d" % nid)
            top.destroy()
            self.cargar_filtros()
            self.buscar()
            self.actualizar_resumen()

        ttk.Button(top, text="Guardar", command=guardar).grid(
            row=len(campos) + 3, column=1, sticky="e", padx=8, pady=10)

    # ---------------- editar caso existente
    def editar(self):
        r = self.seleccion()
        if not r:
            messagebox.showinfo(
                "Editar caso", "Selecciona primero una fila de la tabla.")
            return
        top = tk.Toplevel(self)
        top.title("Editar caso #%s" % r.get("id"))
        top.transient(self)
        campos = [("marca", "Marca comercial *"), ("capacidad", "Capacidad"),
                  ("controlador", "Controlador *"),
                  ("controller_number", "Controller number"),
                  ("flash_id_code", "Flash ID code"),
                  ("flash_ide_name", "Flash IDE name"),
                  ("herramienta", "Herramienta *"),
                  ("observaciones", "Observaciones / tip")]
        entradas = {}
        for i, (clave, etiqueta) in enumerate(campos):
            ttk.Label(top, text=etiqueta).grid(row=i, column=0, sticky="w",
                                                padx=8, pady=3)
            e = ttk.Entry(top, width=46)
            e.grid(row=i, column=1, padx=8, pady=3)
            e.insert(0, r.get(clave) or "")
            entradas[clave] = e
        ttk.Label(top, text="Estado").grid(row=len(campos), column=0,
                                            sticky="w", padx=8, pady=3)
        estado = ttk.Combobox(top, values=("Reparado", "En proceso",
                                           "No reparado"), width=43)
        estado.set(r.get("estado") or "En proceso")
        estado.grid(row=len(campos), column=1, padx=8, pady=3)

        fondo = top.cget("bg")
        lbl_usb = tk.Label(
            top, text="Edita los campos que necesites. Los cambios se "
                      "guardan en la base de datos cifrada.", fg=SEC, bg=fondo,
            wraplength=440, justify="left", anchor="w")
        lbl_usb.grid(row=len(campos) + 1, column=0, columnspan=2,
                     sticky="w", padx=8)

        def guardar():
            datos = {k: e.get().strip() for k, e in entradas.items()}
            datos["estado"] = estado.get()
            faltan = [k for k in ("marca", "controlador", "herramienta")
                      if not datos.get(k)]
            if faltan:
                messagebox.showwarning(
                    "Faltan datos", "Campos obligatorios: %s"
                    % ", ".join(faltan))
                return
            if not respaldar_datos_bin_tk(top):
                return
            try:
                self.db.actualizar_solucion(r["id"], datos)
            except Exception as exc:
                messagebox.showerror("Error al guardar", str(exc))
                return
            messagebox.showinfo(
                "Guardado", "Caso #%s actualizado." % r.get("id"))
            top.destroy()
            self.cargar_filtros()
            self.buscar()
            self.actualizar_resumen()

        ttk.Button(top, text="Guardar", command=guardar).grid(
            row=len(campos) + 2, column=1, sticky="e", padx=8, pady=10)

    # ---------------- importar soluciones desde TXT
    def importar_txt(self, ruta=None):
        if not self._requiere("txt"):
            return
        if not ruta:
            ruta = filedialog.askopenfilename(
                title="Importar soluciones desde TXT",
                initialdir=BASE_DIR,
                filetypes=[("Ficheros de texto", "*.txt *.csv *.tsv"),
                           ("Todos los ficheros", "*.*")])
        if not ruta:
            return
        estado = {"regs": [], "errs": [], "fmt": None}
        try:
            _regs0, _errs0, _fmt0 = leer_soluciones_txt(
                ruta, modo_import_estricto())
        except OSError as exc:
            messagebox.showerror("No se pudo leer el fichero", str(exc))
            return
        if _fmt0 is None:
            messagebox.showwarning("Nada que importar",
                                   resumen_import(_regs0, _errs0, _fmt0,
                                                  modo_import_estricto()))
            return

        top = tk.Toplevel(self)
        top.title("Importar soluciones desde TXT")
        top.transient(self)
        top.geometry("880x540")

        ttk.Label(top, text=os.path.basename(ruta),
                  font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=10,
                                                      pady=(10, 0))
        res = tk.Text(top, height=7, wrap="word", relief="flat", bg="#f2f9f3",
                      highlightthickness=1, highlightcolor="#c7e0cd")
        res.pack(fill="x", padx=10, pady=6)

        cols = ("marca", "capacidad", "controlador", "herramienta", "estado",
                "relacionado")
        marco = ttk.Frame(top)
        marco.pack(fill="both", expand=True, padx=10)
        arbol = ttk.Treeview(marco, columns=cols, show="headings", height=12)
        anchos = {"marca": 130, "capacidad": 90, "controlador": 120,
                  "herramienta": 170, "estado": 100, "relacionado": 340}
        for c in cols:
            arbol.heading(c, text="Relacionado" if c == "relacionado"
                                 else c.title())
            arbol.column(c, width=anchos[c], anchor="w")
        def cargar():
            """(Re)lee el fichero con el modo elegido y repinta la vista."""
            estricto = bool(var_modo.get())
            guardar_modo_import(estricto)
            try:
                regs, errs, fmt = leer_soluciones_txt(ruta, estricto)
            except OSError as exc:
                messagebox.showerror("No se pudo leer el fichero", str(exc))
                top.destroy()
                return
            estado["regs"], estado["errs"], estado["fmt"] = regs, errs, fmt
            res.configure(state="normal")
            res.delete("1.0", "end")
            res.insert("1.0", resumen_import(regs, errs, fmt, estricto))
            relacionados = 0
            arbol.delete(*arbol.get_children())
            for reg in regs[:30]:
                rel = ""
                try:
                    rel = relacion_memoria(self.db, reg)
                except Exception:
                    rel = ""
                if rel.startswith("Flash ID") and "caso(s) existentes" in rel:
                    relacionados += 1
                arbol.insert("", "end",
                             values=[reg.get(c, "") if c != "relacionado" else rel
                                     for c in cols])
            if relacionados:
                res.insert("end", "\n%d de las %d filas mostradas tienen casos "
                                  "relacionados en la base de datos."
                           % (relacionados, min(30, len(regs))))
            res.configure(state="disabled")
            btn_imp.configure(text="Importar %d registro(s)" % len(regs))

        scroll = ttk.Scrollbar(marco, orient="vertical", command=arbol.yview)
        arbol.configure(yscrollcommand=scroll.set)
        arbol.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        opc = tk.Frame(top)
        opc.pack(fill="x", padx=10, pady=6)
        var_dup = tk.BooleanVar(value=True)
        var_aux = tk.BooleanVar(value=True)
        var_modo = tk.BooleanVar(value=modo_import_estricto())
        ttk.Checkbutton(opc, text="Modo estricto (5 datos elementales)",
                        variable=var_modo, command=cargar).pack(side="left")
        ttk.Checkbutton(opc, text="Omitir duplicados",
                        variable=var_dup).pack(side="left")
        ttk.Checkbutton(opc, text="Registrar marcas y herramientas nuevas",
                        variable=var_aux).pack(side="left", padx=14)

        botones = tk.Frame(top)
        botones.pack(fill="x", padx=10, pady=(0, 10))

        def confirmar():
            if not respaldar_datos_bin_tk(top):
                return
            r = self.db.importar_soluciones(
                estado["regs"], omitir_duplicados=var_dup.get(),
                registrar_auxiliares=var_aux.get())
            if r["errores"]:
                messagebox.showerror("Error al importar",
                                     "\n".join(r["errores"][:10]))
            messagebox.showinfo(
                "Importacion terminada",
                "Importados: %d\nDuplicados omitidos: %d\n"
                "Lineas con error: %d\nConfirmada: %s"
                % (r["importados"], r["saltados"], len(estado["errs"]),
                   "si" if r["confirmado"] else "no"))
            top.destroy()
            self.cargar_filtros()
            self.cargar_tablas_aux()
            self.buscar()
            self.actualizar_resumen()

        btn_imp = ttk.Button(botones, text="Importar", command=confirmar)
        btn_imp.pack(side="right")
        ttk.Button(botones, text="Cancelar",
                   command=top.destroy).pack(side="right", padx=8)
        cargar()


def _excepthook(tipo, valor, tb):
    """Guarda la excepcion en el log y la muestra en pantalla."""
    texto = "".join(traceback.format_exception(tipo, valor, tb))
    ruta = registrar_excepcion(texto)
    try:
        messagebox.showerror("Error inesperado",
                             "Detalle guardado en:\n%s\n\n%s"
                             % (ruta or "(sin log)", texto[-1500:]))
    except Exception:
        pass


# ------------------------------------------------- Exportaciones (sin dialogs)

def exportar_xlsx_ruta(rows, ruta):
    """Escribe las filas indicadas en un .xlsx con estilo. Devuelve la ruta."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    ws = wb.active
    ws.title = "Soluciones"
    cab = [c[1] for c in COLS] + ["Fecha agregado", "Observaciones"]
    ws.append(cab)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="14532D")
    relleno = {"Reparado": "C6EFCE", "No reparado": "FFC7CE",
               "En proceso": "FFEB9C"}
    col_estado = len(COLS)
    for i, r in enumerate(rows, start=2):
        ws.append([r.get(c[0]) for c in COLS]
                  + [r.get("fecha_agregado"), r.get("observaciones")])
        color = relleno.get(r.get("estado"))
        if color:
            ws.cell(row=i, column=col_estado).fill = PatternFill(
                "solid", fgColor=color)
    for j, ancho in enumerate([c[2] for c in COLS] + [16, 46], start=1):
        ws.column_dimensions[get_column_letter(j)].width = max(9, ancho // 7)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    col_marca = len(cab) + 2
    a = ws.cell(row=1, column=col_marca, value=MARCA_LARGA)
    a.font = Font(bold=True, color="14532D")
    b = ws.cell(row=2, column=col_marca,
                value="Version %s · %s"
                      % (APP_VERSION, time.strftime("%d/%m/%Y")))
    b.font = Font(italic=True, color="5F7A63")
    ws.column_dimensions[get_column_letter(col_marca)].width = 34
    wb.properties.creator = MARCA
    wb.properties.lastModifiedBy = MARCA
    wb.properties.title = "Soluciones %s" % APP_VERSION
    wb.properties.description = MARCA_LARGA
    wb.save(ruta)
    return ruta


def main():
    sys.excepthook = _excepthook
    db = None
    try:
        db = abrir_base()
        db.check()
    except Exception as exc:
        registrar_excepcion(traceback.format_exc())
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Base de datos",
                             "%s\n\nRuta buscada: %s" % (exc, db.path if db is not None else "en memoria"))
        return 1
    v = App(db)
    atexit.register(db.guardar_oculto)
    atexit.register(v._guardar_diseno)
    if v.pref.get("maximizado"):
        try:
            v.state("zoomed")
        except tk.TclError:
            pass
    if not visto("primeros_pasos.dat"):
        v.after(700, v.primeros_pasos)
    v.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())

