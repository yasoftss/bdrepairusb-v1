# -*- coding: utf-8 -*-
"""Componentes de shell (interfaz) de BDSolutionsUSB v2.1.

- Rail: barra lateral de 240 px con logo, 6 destinos y pie.
- TopBar: barra superior de 56 px con titulo, busqueda global (Ctrl+K),
  chip de repositorio y chip de USB.
- PaletaComandos: dialogo de busqueda de comandos (Ctrl+K).

Todos los componentes usan QSS de `ui_tema.py` y se integran en `app.py`.
"""

from __future__ import annotations

from PyQt5.QtCore import Qt, QSize, QTimer, pyqtSignal
from PyQt5.QtGui import QKeySequence, QIcon, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton, QToolButton, QVBoxLayout, QWidget,
    QSizePolicy,
)

import idioma
import preferencias
from nucleo import MARCA, APP_VERSION, ruta_icono
from ui_tema import qss, TEMAS


def icono(nombre, tam=48):
    """Icono PNG del directorio iconos/ (con fallback a SVG)."""
    from PyQt5.QtGui import QIcon
    ruta = ruta_icono(nombre, tam)
    if ruta:
        return QIcon(ruta)
    # Fallback SVG: nombre.svg o menu_nombre.svg
    for cand in (nombre, "menu_" + str(nombre)):
        rsvg = ruta_icono_svg(cand)
        if rsvg:
            return QIcon(rsvg)
    return QIcon()


def ruta_icono_svg(nombre):
    """Ruta a un icono SVG en iconos/ (acepta nombre con o sin .svg)."""
    import os
    if not nombre:
        return None
    base = os.path.dirname(os.path.abspath(__file__))
    nombre = nombre if nombre.lower().endswith('.svg') else nombre + '.svg'
    ruta = os.path.join(base, 'iconos', nombre)
    return ruta if os.path.exists(ruta) else None


# ------------------------------------------------------------- TopBar
class TopBar(QFrame):
    """Barra superior: menús por iconos a la izquierda, búsqueda y estado a la derecha."""

    busca_global = pyqtSignal(str)

    def __init__(self, parent=None, tema="oscuro", escala=100):
        super().__init__(parent)
        self.setObjectName("topbar")
        self.setFixedHeight(60)
        self.tema = tema
        self.escala = escala
        self.menu_buttons = {}
        self._construir_ui()
        self._aplicar_qss()

    def _construir_ui(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 16, 0)
        lay.setSpacing(8)

        # Menús superiores por iconos (gestión a la izquierda)
        self.menu_wrap = QWidget()
        self.menu_wrap.setObjectName("topbar_menu_wrap")
        menu_lay = QHBoxLayout(self.menu_wrap)
        menu_lay.setContentsMargins(0, 0, 0, 0)
        menu_lay.setSpacing(4)
        for clave, tooltip, svg in [
            ("inicio", "Inicio", "menu_inicio.svg"),
            ("reparar", "Reparar", "menu_reparar.svg"),
            ("base_datos", "Base de datos", "menu_bd.svg"),
            ("firmware", "Firmware", "menu_firmware.svg"),
            ("informes", "Informes", "menu_informes.svg"),
            ("ajustes", "Ajustes", "menu_ajustes.svg"),
            ("ayuda", "Ayuda", "menu_ayuda.svg"),
        ]:
            b = QToolButton(self.menu_wrap)
            b.setObjectName("topbar_menu_btn")
            b.setToolTip(tooltip)
            b.setCursor(Qt.PointingHandCursor)
            b.setAutoRaise(True)
            b.setIconSize(QSize(20, 20))
            b.setFixedSize(38, 38)
            ruta = ruta_icono_svg(svg)
            if ruta:
                b.setIcon(QIcon(ruta))
            b.setProperty("menu_key", clave)
            menu_lay.addWidget(b)
            self.menu_buttons[clave] = b
        lay.addWidget(self.menu_wrap)

        sep = QFrame()
        sep.setObjectName("topbar_sep")
        sep.setFrameShape(QFrame.VLine)
        sep.setFixedHeight(28)
        lay.addWidget(sep)

        # Título compacto
        self.lbl_titulo = QLabel("BDSolutionsUSB")
        self.lbl_titulo.setObjectName("topbar_titulo")
        lay.addWidget(self.lbl_titulo)

        lay.addStretch(1)

        # Chip de repositorio
        self.chip_repo = QLabel("Repositorio: no configurado")
        self.chip_repo.setObjectName("topbar_chip")
        lay.addWidget(self.chip_repo)

        # Chip de USB
        self.chip_usb = QLabel("USB: sin detectar")
        self.chip_usb.setObjectName("topbar_chip")
        lay.addWidget(self.chip_usb)

        # Campo de busqueda global (Ctrl+K)
        self.entrada = QLineEdit()
        self.entrada.setPlaceholderText("Buscar (Ctrl+K)")
        self.entrada.setClearButtonEnabled(True)
        self.entrada.setFixedWidth(260)
        self.entrada.textChanged.connect(self.busca_global.emit)
        lay.addWidget(self.entrada)

    def _aplicar_qss(self):
        self.setStyleSheet(qss(self.tema, self.escala))

    def set_tema(self, tema, escala):
        self.tema = tema
        self.escala = escala
        self._aplicar_qss()

    def set_repo(self, texto):
        self.chip_repo.setText("Repositorio: " + texto)

    def set_usb(self, texto):
        self.chip_usb.setText("USB: " + texto)

    def set_busqueda(self, texto):
        self.entrada.setText(texto)


# ------------------------------------------------------------- Rail
class Rail(QFrame):
    """Barra lateral de 240 px con logo, 6 destinos y pie.

    `destinos` es una lista de tuplas (clave, texto, icono_nombre, slot).
    """

    destino_seleccionado = pyqtSignal(str)

    def __init__(self, parent=None, tema="oscuro", escala=100, destinos=None):
        super().__init__(parent)
        self.setObjectName("rail")
        self.tema = tema
        self.escala = escala
        self.destinos = destinos or []
        self._botones = []
        self._activo = None
        self._construir_ui()
        self._aplicar_qss()

    def _construir_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 16, 10, 14)
        lay.setSpacing(5)

        # Logo Yasoft (sin marcador emoji)
        logo_wrap = QHBoxLayout()
        logo_wrap.setContentsMargins(4, 0, 4, 0)
        logo_wrap.setSpacing(10)
        self.lbl_logo_img = QLabel()
        self.lbl_logo_img.setObjectName("rail_logo_img")
        self.lbl_logo_img.setFixedSize(40, 40)
        self.lbl_logo_img.setAlignment(Qt.AlignCenter)
        ruta_logo = ruta_icono("logo", 96)
        if ruta_logo:
            pm = QPixmap(ruta_logo)
            self.lbl_logo_img.setPixmap(pm.scaled(40, 40, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo_wrap.addWidget(self.lbl_logo_img)
        logo_txt = QVBoxLayout()
        logo_txt.setSpacing(0)
        self.lbl_logo = QLabel("Yasoft")
        self.lbl_logo.setObjectName("rail_logo")
        self.lbl_logo_sub = QLabel("Soluciones Seguras")
        self.lbl_logo_sub.setObjectName("rail_logo_sub")
        self.lbl_logo_sub.setWordWrap(True)
        logo_txt.addWidget(self.lbl_logo)
        logo_txt.addWidget(self.lbl_logo_sub)
        logo_wrap.addLayout(logo_txt, 1)
        lay.addLayout(logo_wrap)

        # Destinos agrupados por seccion.
        # Cada entrada: (seccion, clave, texto, icono_nombre, slot)
        seccion_actual = None
        for item in self.destinos:
            if len(item) == 5:
                seccion, clave, texto, ico_nombre, _slot = item
            else:
                clave, texto, ico_nombre, _slot = item
                seccion = clave.upper()
            if seccion != seccion_actual:
                seclab = QLabel(seccion)
                seclab.setObjectName("rail_seccion")
                lay.addWidget(seclab)
                seccion_actual = seccion

            b = QPushButton("  " + texto)
            b.setObjectName("rail_boton")
            b.setCheckable(True)
            b.setProperty("rail_ico", clave)
            b.setIcon(icono(ico_nombre, 48))
            b.setIconSize(QSize(26, 26))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _v, k=clave: self._seleccionar(k))
            lay.addWidget(b)
            self._botones.append(b)

        lay.addStretch(1)

    def _aplicar_qss(self):
        self.setStyleSheet(qss(self.tema, self.escala))

    def set_tema(self, tema, escala):
        self.tema = tema
        self.escala = escala
        self._aplicar_qss()

    def _seleccionar(self, clave):
        self._activo = clave
        for b in self._botones:
            b.setChecked(b.property("rail_ico") == clave)
        # ejecutar slot asociado si existe
        for item in self.destinos:
            if len(item) == 5:
                _sec, k, _t, _i, slot = item
            else:
                k, _t, _i, slot = item
            if k == clave and callable(slot):
                slot()
                break
        self.destino_seleccionado.emit(clave)

    def set_activo(self, clave):
        self._seleccionar(clave)


# ------------------------------------------------------------- PaletaComandos
class PaletaComandos(QDialog):
    """Dialogo de busqueda de comandos (estilo Ctrl+K / Command Palette).

    `comandos` es una lista de tuplas (titulo, descripcion, slot).
    """

    def __init__(self, parent=None, tema="oscuro", escala=100, comandos=None):
        super().__init__(parent, Qt.Window | Qt.FramelessWindowHint)
        self.setObjectName("paleta")
        self.setModal(True)
        self.setMinimumWidth(520)
        self.setMinimumHeight(340)
        self.tema = tema
        self.escala = escala
        self.comandos = comandos or []
        self._slot_por_item = {}
        self._construir_ui()
        self._aplicar_qss()
        self._centrar()

    def _construir_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)

        self.entrada = QLineEdit()
        self.entrada.setObjectName("paleta_entrada")
        self.entrada.setPlaceholderText("Escribe un comando…")
        self.entrada.textChanged.connect(self._filtrar)
        lay.addWidget(self.entrada)

        self.lista = QListWidget()
        self.lista.setObjectName("paleta_lista")
        self.lista.itemActivated.connect(self._ejecutar)
        lay.addWidget(self.lista)

        self._rellenar(self.comandos)

    def _aplicar_qss(self):
        self.setStyleSheet(qss(self.tema, self.escala))

    def _centrar(self):
        if self.parent():
            pg = self.parent().geometry()
            self.move(
                pg.x() + (pg.width() - self.width()) // 2,
                pg.y() + (pg.height() - self.height()) // 2,
            )

    def _rellenar(self, comandos):
        self.lista.clear()
        self._slot_por_item = {}
        for titulo, desc, slot in comandos:
            item = QListWidgetItem(titulo)
            item.setData(Qt.ToolTipRole, desc or "")
            item.setData(Qt.UserRole, slot)
            self.lista.addItem(item)

    def _filtrar(self, texto):
        texto = texto.strip().lower()
        for i in range(self.lista.count()):
            item = self.lista.item(i)
            coincide = texto in item.text().lower()
            item.setHidden(not coincide)
        if not texto:
            self.lista.setCurrentRow(0)

    def _ejecutar(self, item):
        slot = item.data(Qt.UserRole)
        if slot:
            slot()
        self.accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
        else:
            super().keyPressEvent(event)


# ------------------------------------------------------------- Integracion en app.py
def instalar_en_ventana(ventana, tema="oscuro", escala=100):
    """Instala TopBar, Rail y PaletaComandos en la ventana principal.

    Requiere que `ventana` tenga:
      - `setCentralWidget`, `menuBar()`, `statusBar()`
      - `t`(clave) para traducciones
      - `aplicar_tema`, `aplicar_escala`
      - metodos de navegacion: ir_inicio, ir_reparar, ir_bd, ir_firmware,
        ir_informes, ir_ajustes, ir_ayuda
    """
    ventana.tema = tema
    ventana.escala = escala

    # TopBar
    topbar = TopBar(ventana, tema=tema, escala=escala)
    ventana.topbar = topbar

    # Rail con 6 destinos (mapeados a metodos de la ventana)
    destinos = [
        ("inicio", ventana.t("tab.inicio"), "soluciones",
         lambda: ventana.ir_inicio()),
        ("reparar", ventana.t("tab.reparar"), "flash",
         lambda: ventana.ir_reparar()),
        ("base de datos", ventana.t("tab.soluciones"), "soluciones",
         lambda: ventana.ir_bd()),
        ("firmware", ventana.t("tab.firmware"), "herramientas",
         lambda: ventana.ir_firmware()),
        ("informes", ventana.t("tab.informes"), "estadisticas",
         lambda: ventana.ir_informes()),
        ("ajustes", ventana.t("tab.ajustes"), "tema",
         lambda: ventana.ir_ajustes()),
    ]
    rail = Rail(ventana, tema=tema, escala=escala, destinos=destinos)
    rail.destino_seleccionado.connect(
        lambda k: _dispatch_rail(ventana, k))
    ventana.rail = rail

    # Paleta de comandos (Ctrl+K)
    paleta = PaletaComandos(ventana, tema=tema, escala=escala,
                            comandos=_comandos_paleta(ventana))
    ventana.paleta = paleta

    # Atajo Ctrl+K para abrir la paleta
    atajo = ventana.findChild(QApplication)  # placeholder, no se usa
    from PyQt5.QtWidgets import QShortcut
    sc = QShortcut(QKeySequence("Ctrl+K"), ventana)
    sc.activated.connect(lambda: ventana.paleta.exec_())
    ventana._atajos_paleta = sc

    return topbar, rail, paleta


def _dispatch_rail(ventana, clave):
    mapa = {
        "inicio": "ir_inicio",
        "reparar": "ir_reparar",
        "base de datos": "ir_bd",
        "firmware": "ir_firmware",
        "informes": "ir_informes",
        "ajustes": "ir_ajustes",
    }
    metodo = getattr(ventana, mapa.get(clave, "ir_bd"), None)
    if metodo:
        metodo()


def _comandos_paleta(ventana):
    """Lista de comandos para la paleta (titulo, descripcion, slot)."""
    cmds = [
        (ventana.t("paleta.buscar"), ventana.t("paleta.desc_buscar"),
         getattr(ventana, "buscar", None)),
        (ventana.t("paleta.nuevo_caso"), ventana.t("paleta.desc_nuevo_caso"),
         getattr(ventana, "agregar", None)),
        (ventana.t("paleta.editar"), ventana.t("paleta.desc_editar"),
         getattr(ventana, "editar", None)),
        (ventana.t("paleta.importar"), ventana.t("paleta.desc_importar"),
         getattr(ventana, "importar_txt", None)),
        (ventana.t("paleta.exportar"), ventana.t("paleta.desc_exportar"),
         getattr(ventana, "exportar", None)),
        (ventana.t("paleta.licencia"), ventana.t("paleta.desc_licencia"),
         getattr(ventana, "gestionar_licencia", None)),
        (ventana.t("paleta.apariencia"), ventana.t("paleta.desc_apariencia"),
         getattr(ventana, "apariencia", None)),
        (ventana.t("paleta.ayuda"), ventana.t("paleta.desc_ayuda"),
         getattr(ventana, "ayuda", None)),
    ]
    return [(t, d, s) for t, d, s in cmds if s is not None]
