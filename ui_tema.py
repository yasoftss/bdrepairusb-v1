# -*- coding: utf-8 -*-
"""Design system de BDSolutionsUSB v2.1 (estilo 2026).

Tokens de color, tipografia, radios y espaciado para la app oscura por
defecto, con equivalente claro.  Genera la QSS completa aplicada a la
ventana principal y a sus hijas.

Colores (oscuro):
  bg         #0B110D   fondo principal
  surface    #111A14   superficies elevadas (tarjetas, paneles)
  elevated   #16221A   superficies mas elevadas (inputs activos, hover)
  border     #233528   bordes sutiles
  text       #E9F2EC   texto primario
  muted      #9AB0A2   texto secundario / pistas
  accent     #35C46B   accion principal (verde reparacion)
  accent_hover #46D97D
  success    #35C46B
  warning    #E0A438
  error      #E05D5D
  info       #5AA9E6

Radios: 6 / 10 / 14 / 18
Espaciado: 4 / 8 / 12 / 16 / 24 / 32
Tipografia: Segoe UI Variable (28 / 20 / 16 / 13 / 12), Consolas para codigos
"""

from __future__ import annotations

# -------------------------------------------------------------- Paleta oscura
TEMA_OSCURO = {
    "nombre": "oscuro",
    "bg": "#0B110D",
    "surface": "#111A14",
    "elevated": "#16221A",
    "border": "#233528",
    "text": "#E9F2EC",
    "muted": "#9AB0A2",
    "accent": "#35C46B",
    "accent_hover": "#46D97D",
    "success": "#35C46B",
    "warning": "#E0A438",
    "error": "#E05D5D",
    "info": "#5AA9E6",
}

# -------------------------------------------------------------- Paleta clara
TEMA_CLARO = {
    "nombre": "claro",
    "bg": "#F4F7F5",
    "surface": "#FFFFFF",
    "elevated": "#EEF3F0",
    "border": "#C9D6CD",
    "text": "#1B2A22",
    "muted": "#5F7A63",
    "accent": "#1E7A46",
    "accent_hover": "#2A9A5A",
    "success": "#1E7A46",
    "warning": "#B87A1E",
    "error": "#C0392B",
    "info": "#2E6DA4",
}

TEMAS = {"oscuro": TEMA_OSCURO, "claro": TEMA_CLARO}

# Tema vigente (lo fija qss()); los helpers de popups lo usan por defecto.
_TEMA_ACTUAL = ["oscuro"]

# -------------------------------------------------------------- Tipografia / radios / espaciado
FUENTE_TITULO = "Segoe UI Variable, 28px"
FUENTE_SUBTITULO = "Segoe UI Variable, 20px"
FUENTE_CUERPO = "Segoe UI Variable, 13px"
FUENTE_PEQUENA = "Segoe UI Variable, 12px"
FUENTE_CODIGO = "Consolas, 12px"

RADIO_SMALL = 6
RADIO_MEDIUM = 10
RADIO_LARGE = 14
RADIO_XLARGE = 18

ESPACIO_4 = 4
ESPACIO_8 = 8
ESPACIO_12 = 12
ESPACIO_16 = 16
ESPACIO_24 = 24
ESPACIO_32 = 32


def _color(tema: dict, clave: str) -> str:
    return tema.get(clave, "#000000")


def qss(tema_nombre: str = "oscuro", escala: int = 100) -> str:
    """Hoja de estilos completa para la aplicacion.

    `escala` es un porcentaje (90..150) que escala los font-size px.
    """
    tema = TEMAS.get(tema_nombre, TEMA_OSCURO)
    _TEMA_ACTUAL[0] = tema_nombre if tema_nombre in TEMAS else "oscuro"
    factor = max(70, min(150, escala)) / 100.0

    def px(valor: int) -> int:
        return max(10, int(round(valor * factor)))

    bg = _color(tema, "bg")
    surface = _color(tema, "surface")
    elevated = _color(tema, "elevated")
    border = _color(tema, "border")
    text = _color(tema, "text")
    fg = text
    muted = _color(tema, "muted")
    accent = _color(tema, "accent")
    accent_hover = _color(tema, "accent_hover")
    success = _color(tema, "success")
    warning = _color(tema, "warning")
    error = _color(tema, "error")
    info = _color(tema, "info")

    # Derivados usados por componentes modernos
    panel = tema.get("panel", elevated)
    panel_alt = tema.get("panel_alt", elevated)
    surface2 = tema.get("surface2", elevated)
    border_strong = tema.get("border_strong", border)
    accent_pressed = tema.get("accent_pressed", accent)

    r_small = RADIO_SMALL
    r_medium = RADIO_MEDIUM
    r_large = RADIO_LARGE
    r_xlarge = RADIO_XLARGE

    return f"""
/* ================= Base ================= */
QMainWindow, QWidget {{
    background: {bg};
    color: {text};
    font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;
    font-size: {px(13)}px;
    selection-background-color: {accent};
    selection-color: #ffffff;
}}
QMainWindow::item, QWidget::item {{ padding: 0; margin: 0; }}

/* ================= TopBar ================= */
QFrame#topbar {{
    background: {surface};
    border-bottom: 1px solid {border};
    min-height: {px(56)}px;
    max-height: {px(56)}px;
}}
QWidget#topbar_menu_wrap {{
    background: transparent;
}}
QToolButton#topbar_menu_btn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 6px;
    color: {text};
}}
QToolButton#topbar_menu_btn:hover {{
    background: {elevated};
    border-color: {border};
}}
QToolButton#topbar_menu_btn:pressed {{
    background: {panel_alt};
}}
QToolButton#topbar_menu_btn::menu-indicator {{
    image: none;
    width: 0px;
}}
QFrame#topbar_sep {{
    color: {border};
    background: {border};
    max-width: 1px;
    min-width: 1px;
    border: none;
}}
QToolBar {{
    background: {panel};
    border: none;
    border-bottom: 1px solid {border};
    spacing: 6px;
    padding: 6px 10px;
}}
QToolBar QToolButton {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 6px;
    color: {text};
}}
QToolBar QToolButton:hover {{
    background: {elevated};
    border-color: {border};
}}
QToolBar QToolButton:pressed {{
    background: {panel_alt};
}}
QLabel#about_logo {{
    background: #132219;
    border: 1px solid {border};
    border-radius: 14px;
    padding: 6px;
}}

QLabel#topbar_titulo {{
    background: transparent;
    color: {text};
    font-size: {px(20)}px;
    font-weight: bold;
    padding: 0 {px(16)}px;
}}
QLabel#topbar_chip {{
    background: {elevated};
    color: {muted};
    border: 1px solid {border};
    border-radius: {r_medium}px;
    padding: 2px {px(10)}px;
    font-size: {px(12)}px;
    min-height: {px(24)}px;
}}

/* ================= Rail lateral ================= */
QFrame#rail {{
    background: {surface};
    border-right: 1px solid {border};
    min-width: {px(240)}px;
    max-width: {px(240)}px;
}}
QLabel#rail_logo {{
    background: transparent;
    color: {text};
    font-size: {px(16)}px;
    font-weight: 800;
    padding: 0;
}}
QLabel#rail_logo_sub {{
    background: transparent;
    color: {muted};
    font-size: {px(10)}px;
    font-weight: 600;
    padding: 0;
}}
QLabel#rail_logo_img {{
    background: #132219;
    border: 1px solid {border};
    border-radius: 10px;
    padding: 4px;
}}
QLabel#rail_seccion {{
    background: transparent;
    color: {muted};
    font-size: {px(10)}px;
    font-weight: bold;
    letter-spacing: 1px;
    padding: 4px {px(12)}px 0 {px(12)}px;
}}
QPushButton#rail_boton {{
    background: transparent;
    color: {text};
    border: none;
    border-radius: {r_medium}px;
    text-align: left;
    padding: {px(10)}px {px(16)}px;
    font-size: {px(13)}px;
    font-weight: 500;
    min-height: {px(44)}px;
    icon-size: {px(26)}px;
    spacing: {px(8)}px;
}}
QPushButton#rail_boton:hover {{
    background: {elevated};
}}
QPushButton#rail_boton:checked {{
    background: {accent};
    color: #ffffff;
}}
QPushButton#rail_boton:checked:hover {{
    background: {accent_hover};
}}

/* Footer del rail */
QFrame#rail_footer {{
    background: transparent;
    border-top: 1px solid {border};
    padding-top: {px(12)}px;
}}
QLabel#rail_footer_texto {{
    background: transparent;
    color: {muted};
    font-size: {px(11)}px;
    padding: 0 {px(12)}px {px(12)}px {px(12)}px;
    word-wrap: true;
}}

/* ================= Paleta de comandos (Ctrl+K) ================= */
QDialog#paleta {{
    background: {surface};
    border: 1px solid {border};
    border-radius: {r_large}px;
}}
QLineEdit#paleta_entrada {{
    background: {elevated};
    color: {text};
    border: 1px solid {border};
    border-radius: {r_medium}px;
    padding: {px(8)}px {px(12)}px;
    font-size: {px(14)}px;
}}
QListWidget#paleta_lista {{
    background: {surface};
    color: {text};
    border: none;
    border-radius: {r_medium}px;
    outline: none;
    font-size: {px(13)}px;
}}
QListWidget#paleta_lista::item {{
    padding: {px(10)}px {px(14)}px;
    border-bottom: 1px solid {border};
}}
QListWidget#paleta_lista::item:selected {{
    background: {accent};
    color: #ffffff;
}}
QListWidget#paleta_lista::item:hover:!selected {{
    background: {elevated};
}}

/* ================= Botones ================= */
QPushButton {{
    background: {surface};
    color: {text};
    border: 1px solid {border};
    border-radius: {r_medium}px;
    padding: {px(8)}px {px(16)}px;
    font-size: {px(13)}px;
    min-height: {px(36)}px;
}}
QPushButton:hover {{
    background: {elevated};
    border-color: {muted};
}}
QPushButton:pressed {{
    background: {border};
}}
QPushButton#btn_principal, QPushButton.okTool {{
    background: {accent};
    color: #ffffff;
    border: none;
}}
QPushButton#btn_principal:hover, QPushButton.okTool:hover {{
    background: {accent_hover};
}}
QPushButton#btn_acerca {{
    background: transparent;
    border: none;
    padding: 4px;
}}
QToolButton {{
    background: transparent;
    color: {text};
    border: none;
    border-radius: {r_small}px;
    padding: {px(6)}px;
    font-size: {px(12)}px;
}}
QToolButton:hover {{
    background: {elevated};
}}

/* ================= Tablas ================= */
QTableWidget {{
    background: {surface};
    alternate-background-color: {panel};
    color: {text};
    border: 1px solid {border};
    border-radius: {r_medium}px;
    gridline-color: {border};
    font-size: {px(12)}px;
}}
QTableWidget::item {{
    padding: {px(6)}px {px(10)}px;
    border-bottom: 1px solid {border};
}}
QTableWidget::item:selected {{
    background: {accent};
    color: #ffffff;
}}
QHeaderView::section {{
    background: {elevated};
    color: {muted};
    border: none;
    border-bottom: 1px solid {border};
    padding: {px(6)}px {px(10)}px;
    font-size: {px(12)}px;
    font-weight: bold;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}
QHeaderView::section:checked {{
    background: {accent};
    color: #ffffff;
}}

/* ================= Inputs ================= */
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{
    background: {elevated};
    color: {text};
    border: 1px solid {border};
    border-radius: {r_medium}px;
    padding: {px(7)}px {px(12)}px;
    font-size: {px(13)}px;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{
    border-color: {accent};
}}
QComboBox::drop-down {{
    border: none;
    width: {px(24)}px;
}}
QComboBox::down-arrow {{
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 5px solid {muted};
    margin-right: {px(6)}px;
}}

/* ================= Dialogos ================= */
QDialog {{
    background: {surface};
}}
QDialog QLabel {{
    color: {text};
    font-size: {px(13)}px;
}}
QDialog QLabel#dialog_titulo {{
    font-size: {px(17)}px;
    font-weight: bold;
    color: {text};
}}
QDialog QLabel#dialog_nota {{
    color: {muted};
    font-size: {px(12)}px;
}}
QDialogButtonBox QPushButton {{
    min-width: {px(90)}px;
}}

/* ================= StatusBar ================= */
QStatusBar {{
    background: {surface};
    color: {muted};
    border-top: 1px solid {border};
    font-size: {px(12)}px;
    padding: 2px {px(12)}px;
}}

/* ================= Barras de menu ================= */
QMenuBar {{
    background: transparent;
    color: {text};
    font-size: {px(13)}px;
    padding: 4px {px(12)}px;
}}
QMenuBar::item {{
    background: transparent;
    padding: {px(8)}px {px(14)}px;
    border-radius: {r_small}px;
    margin: 2px;
}}
QMenuBar::item:selected {{
    background: {elevated};
    color: {accent};
}}
QMenu {{
    background: {surface};
    border: 1px solid {border};
    border-radius: {r_medium}px;
    padding: 4px;
    font-size: {px(13)}px;
}}
QMenu::item {{
    padding: {px(8)}px {px(16)}px;
    border-radius: {r_small}px;
    margin: 2px 4px;
}}
QMenu::item:selected {{
    background: {accent};
    color: #ffffff;
}}
QMenu::separator {{
    height: 1px;
    background: {border};
    margin: 4px 8px;
}}

/* ================= Tarjetas ================= */
QFrame#tarjeta {{
    background: {surface};
    border: 1px solid {border};
    border-radius: {r_large}px;
    padding: {px(16)}px;
}}
QLabel#tarjeta_valor {{
    color: {accent};
    font-size: {px(28)}px;
    font-weight: bold;
}}
QLabel#tarjeta_etiqueta {{
    color: {muted};
    font-size: {px(13)}px;
}}

/* ================= Banner hero (Soluciones) ================= */
QFrame#banner {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 {panel_alt}, stop:1 {surface2});
    border: 1px solid {border_strong};
    border-radius: 14px;
}}
QFrame#banner QLabel {{
    background: transparent;
}}
QLabel#banner_titulo {{
    color: {fg};
    font-size: {px(22)}px;
    font-weight: 800;
    background: transparent;
}}
QLabel#banner_sub {{
    color: {muted};
    font-size: {px(12)}px;
    background: transparent;
}}
QPushButton#btn_banner {{
    background: {accent};
    color: #ffffff;
    border: none;
    border-radius: 10px;
    padding: 9px 16px;
    font-weight: 700;
    min-height: 20px;
}}
QPushButton#btn_banner:hover {{
    background: {accent_hover};
}}
QPushButton#btn_banner:pressed {{
    background: {accent_pressed};
}}


/* ================= Scrollbars (moderno) ================= */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {border_strong};
    min-height: 28px;
    border-radius: 5px;
}}
QScrollBar::handle:vertical:hover {{ background: {accent}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {border_strong};
    min-width: 28px;
    border-radius: 5px;
}}
QScrollBar::handle:horizontal:hover {{ background: {accent}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}

/* ================= Progress / Check / Tooltip ================= */
QProgressBar {{
    border: 1px solid {border};
    border-radius: 8px;
    background: {surface2};
    text-align: center;
    color: {muted};
    min-height: 14px;
}}
QProgressBar::chunk {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {accent}, stop:1 #7EE2A3);
    border-radius: 7px;
}}
QCheckBox {{
    spacing: 8px;
    color: {fg};
}}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid {border_strong};
    background: {surface2};
}}
QCheckBox::indicator:hover {{ border-color: {accent}; }}
QCheckBox::indicator:checked {{
    background: {accent};
    border-color: {accent};
    image: none;
}}
QToolTip {{
    background: {panel};
    color: {fg};
    border: 1px solid {border_strong};
    padding: 6px 8px;
    border-radius: 6px;
}}

/* ================= Wizard / tarjetas de paso ================= */
QFrame#wizard_card {{
    background: {surface2};
    border: 1px solid {border};
    border-radius: 14px;
}}
QLabel#wizard_step {{
    color: {accent};
    font-size: {px(13)}px;
    font-weight: 800;
}}
QLabel#wizard_title {{
    color: {fg};
    font-size: {px(20)}px;
    font-weight: 800;
}}
QLabel#wizard_body {{
    color: {muted};
    font-size: {px(13)}px;
}}
QLabel#wizard_info {{
    background: {panel_alt};
    border: 1px solid {border};
    border-radius: 10px;
    padding: 10px 12px;
    color: {fg};
}}
QFrame#info_box {{
    background: {panel_alt};
    border: 1px solid {border};
    border-radius: 10px;
}}
QLabel#muted {{ color: {muted}; }}
QLabel#section_title {{
    color: {fg};
    font-size: {px(18)}px;
    font-weight: 800;
}}
QLabel#section_sub {{
    color: {muted};
    font-size: {px(12)}px;
}}
/* ================= Mensajes de estado ================= */
QLabel#msg_exito {{ color: {success}; font-weight: bold; }}
QLabel#msg_advertencia {{ color: {warning}; font-weight: bold; }}
QLabel#msg_error {{ color: {error}; font-weight: bold; }}
QLabel#msg_info {{ color: {info}; font-weight: bold; }}

/* ================= Pestañas (ocultas/visibles) ================= */
QTabWidget::pane {{
    border: 1px solid {border};
    border-radius: {r_medium}px;
    background: {surface};
    top: -1px;
}}
QTabBar::tab {{
    background: {panel};
    color: {muted};
    padding: {px(8)}px {px(16)}px;
    margin-right: 2px;
    border: 1px solid {border};
    border-bottom: none;
    border-top-left-radius: {r_small}px;
    border-top-right-radius: {r_small}px;
}}
QTabBar::tab:hover {{
    background: {elevated};
    color: {text};
}}
QTabBar::tab:selected {{
    background: {surface};
    color: {accent};
    font-weight: 700;
    border-color: {accent};
}}

/* ================= GroupBox ================= */
QGroupBox {{
    border: 1px solid {border};
    border-radius: {r_medium}px;
    margin-top: 14px;
    padding: 14px 10px 10px 10px;
    background: {surface};
    color: {text};
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    color: {accent};
    background: {surface};
}}

/* ================= Listas / vistas / popups ================= */
QListWidget, QListView, QTreeView {{
    background: {panel};
    alternate-background-color: {surface};
    color: {text};
    border: 1px solid {border};
    border-radius: {r_medium}px;
    outline: none;
}}
QListWidget::item, QListView::item, QTreeView::item {{
    padding: 6px 8px;
    color: {text};
}}
QListWidget::item:selected, QListView::item:selected, QTreeView::item:selected {{
    background: {accent};
    color: #ffffff;
}}
QListWidget::item:hover, QListView::item:hover, QTreeView::item:hover {{
    background: {elevated};
}}
QComboBox QAbstractItemView {{
    background: {panel};
    color: {text};
    border: 1px solid {border};
    selection-background-color: {accent};
    selection-color: #ffffff;
    outline: none;
}}
QComboBox QAbstractItemView::item {{
    color: {text};
    padding: {px(4)}px {px(8)}px;
    min-height: {px(22)}px;
}}
QComboBox QAbstractItemView::item:selected {{
    background: {accent};
    color: #ffffff;
}}

/* ================= Text browser / message box ================= */
QTextBrowser {{
    background: {panel};
    color: {text};
    border: 1px solid {border};
    border-radius: {r_medium}px;
}}
QMessageBox {{
    background: {surface};
}}
QMessageBox QLabel {{
    color: {text};
    background: transparent;
}}

/* ================= Progress bar ================= */
QProgressBar {{
    background: {panel};
    color: {text};
    border: 1px solid {border};
    border-radius: {r_small}px;
    text-align: center;
    min-height: 18px;
}}
QProgressBar::chunk {{
    background: {accent};
    border-radius: {r_small}px;
}}
/* ================= Menus / popups / tooltips (refuerzo legibilidad dark) ================= */
QMenu {{
    background-color: {panel};
    color: {text};
    border: 1px solid {border};
    border-radius: {r_medium}px;
    padding: {px(6)}px;
}}
QMenu::item {{
    padding: {px(7)}px {px(16)}px;
    border-radius: {r_small}px;
    margin: {px(2)}px;
    color: {text};
    background: transparent;
}}
QMenu::item:selected {{
    background: {accent};
    color: #ffffff;
}}
QMenu::item:disabled {{
    color: {muted};
}}
QMenu::separator {{
    height: 1px;
    background: {border};
    margin: {px(6)}px {px(10)}px;
}}
QListView, QListWidget, QTreeView {{
    color: {text};
    background: {panel};
    outline: none;
}}
QListView::item, QListWidget::item, QTreeView::item {{
    color: {text};
    padding: {px(4)}px {px(8)}px;
}}
QListView::item:selected, QListWidget::item:selected, QTreeView::item:selected {{
    background: {accent};
    color: #ffffff;
}}
QListView::item:hover, QListView::item:hover, QTreeView::item:hover {{
    background: {elevated};
}}
QToolTip {{
    background: {panel};
    color: {text};
    border: 1px solid {border};
    padding: {px(4)}px {px(8)}px;
}}

"""

# ------------------------------------------------- Popups de QComboBox (tema)

_FILTRO_POPUPS = {}
_DELEGADO_COMBO = []


def _tema_actual_dict(tema_nombre=None):
    nombre = tema_nombre if tema_nombre in TEMAS else _TEMA_ACTUAL[0]
    return TEMAS.get(nombre, TEMA_OSCURO)


def _clase_delegado_combo():
    if not _DELEGADO_COMBO:
        from PyQt5.QtCore import QSize
        from PyQt5.QtWidgets import QStyledItemDelegate, QStyle
        from PyQt5.QtGui import QColor, QPalette

        class _DelegadoCombo(QStyledItemDelegate):
            def __init__(self, tema, parent=None):
                super().__init__(parent)
                self._tema = tema

            def initStyleOption(self, option, index):
                super().initStyleOption(option, index)
                color = QColor(self._tema.get("text", "#E9F2EC"))
                option.palette.setColor(QPalette.Text, color)
                option.palette.setColor(QPalette.WindowText, color)
                if option.state & QStyle.State_Selected:
                    option.palette.setColor(
                        QPalette.Highlight,
                        QColor(self._tema.get("accent", "#35C46B")))
                    option.palette.setColor(QPalette.HighlightedText,
                                            QColor("#ffffff"))

            def sizeHint(self, option, index):
                base = super().sizeHint(option, index)
                return base.expandedTo(QSize(0, 26))

        _DELEGADO_COMBO.append(_DelegadoCombo)
    return _DELEGADO_COMBO[0]


def estilizar_popup_combo(combo, tema_nombre=None):
    """Viste el desplegable de un QComboBox con la paleta de la app.

    En Windows/Qt el popup de un QComboBox no hereda bien el QSS global:
    la lista sale vacia o sin contraste. Aqui se fija explicitamente la
    paleta y la hoja de estilos de la vista del popup, el fondo del
    contenedor y un delegado de items con color garantizado.
    """
    try:
        from PyQt5.QtCore import Qt
        from PyQt5.QtGui import QColor, QPalette
        from PyQt5.QtWidgets import QComboBox
    except Exception:
        return
    if not isinstance(combo, QComboBox):
        return
    nombre = tema_nombre if tema_nombre in TEMAS else _TEMA_ACTUAL[0]
    if getattr(combo, "_bd_popup_tema", None) == nombre:
        return
    t = _tema_actual_dict(nombre)
    panel = t.get("elevated", "#16221A")
    surface = t.get("surface", "#111A14")
    text = t.get("text", "#E9F2EC")
    accent = t.get("accent", "#35C46B")
    border = t.get("border", "#233528")
    try:
        view = combo.view()
        if view is None:
            return
        view.setStyleSheet(
            "QListView { background: %s; color: %s; border: 1px solid %s;"
            " selection-background-color: %s; selection-color: #ffffff;"
            " outline: none; }"
            " QListView::item { color: %s; padding: 6px 10px; }"
            " QListView::item:selected { background: %s; color: #ffffff; }"
            " QListView::item:hover { background: %s; }"
            % (panel, text, border, accent, text, accent, surface))
        pal = view.palette()
        pal.setColor(QPalette.Base, QColor(panel))
        pal.setColor(QPalette.AlternateBase, QColor(surface))
        pal.setColor(QPalette.Text, QColor(text))
        pal.setColor(QPalette.Window, QColor(surface))
        pal.setColor(QPalette.WindowText, QColor(text))
        pal.setColor(QPalette.Highlight, QColor(accent))
        pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
        view.setPalette(pal)
        port = view.viewport()
        if port is not None:
            port.setPalette(pal)
        popup = view.window()
        if popup is not None and popup is not combo:
            popup.setAttribute(Qt.WA_TranslucentBackground, False)
            popup.setAutoFillBackground(True)
            ppal = popup.palette()
            ppal.setColor(QPalette.Window, QColor(surface))
            ppal.setColor(QPalette.WindowText, QColor(text))
            ppal.setColor(QPalette.Base, QColor(panel))
            ppal.setColor(QPalette.Text, QColor(text))
            ppal.setColor(QPalette.Highlight, QColor(accent))
            ppal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
            popup.setPalette(ppal)
        delegado = _clase_delegado_combo()
        if not isinstance(combo.itemDelegate(), delegado):
            combo.setItemDelegate(delegado(t, combo))
        combo.setMaxVisibleItems(max(combo.maxVisibleItems(), 12))
        combo._bd_popup_tema = nombre
        view.update()
    except Exception:
        pass


def instalar_popups_combo(app=None):
    """Instala en la QApplication el filtro que viste los popups de QComboBox.

    Cubre todos los desplegables de la app (dialogos, filtros, asistente...)
    tambien los creados despues de arrancar.
    """
    try:
        from PyQt5.QtCore import QEvent, QObject
        from PyQt5.QtWidgets import QAbstractItemView, QApplication, QComboBox
    except Exception:
        return None
    app = app or QApplication.instance()
    if app is None:
        return None
    if _FILTRO_POPUPS.get("app") is app and _FILTRO_POPUPS.get("filtro") is not None:
        return _FILTRO_POPUPS["filtro"]

    class _FiltroPopupsCombo(QObject):
        def eventFilter(self, obj, event):
            try:
                if event.type() == QEvent.Show:
                    if isinstance(obj, QComboBox):
                        estilizar_popup_combo(obj)
                    elif isinstance(obj, QAbstractItemView):
                        padre = obj.parentWidget()
                        while padre is not None:
                            if isinstance(padre, QComboBox):
                                estilizar_popup_combo(padre)
                                break
                            padre = padre.parentWidget()
            except Exception:
                pass
            return False

    filtro = _FiltroPopupsCombo(app)
    app.installEventFilter(filtro)
    _FILTRO_POPUPS["app"] = app
    _FILTRO_POPUPS["filtro"] = filtro
    return filtro

