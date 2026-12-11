#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BDRepairUSB - Aplicacion de escritorio para consultar dbusb.db (SQLite).

Tablas de la BD:
- soluciones(id, marca, capacidad, controlador, controller_number,
             flash_id_code, flash_ide_name, herramienta,
             fecha_agregado, observaciones, estado)
- marcas(id, nombre, pais_origen, sitio_web, confiabilidad)
- herramientas(id, nombre, version, descripcion, sistema_operativo,
  categoria, url)

Uso:
    pip install -r requirements.txt
    python app.py

Archivos:
    app.py     esta ventana (PyQt5)
    nucleo.py  datos y tips compartidos, sin Qt
    app_tk.py  version equivalente con tkinter (sin instalar nada)

Atajos: Ctrl+F buscar | Ctrl+N agregar | Ctrl+E exportar | F5 cambiar tema
"""

import csv
import html
import os
import atexit
import sys
import queue
import threading
import time
import traceback

from PyQt5.QtCore import QRectF, QSize, Qt, QT_VERSION_STR, QTimer
from PyQt5.QtGui import (
    QColor, QFont, QKeySequence, QPainter, QPalette, QPdfWriter, QPen, QIcon,
    QPixmap, QTextDocument,
)
from PyQt5.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog,
    QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
    QGroupBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
    QShortcut, QSplitter, QStatusBar, QTableWidget, QTableWidgetItem,
    QTabWidget, QTextBrowser, QTextEdit, QToolBar, QToolButton,
    QVBoxLayout, QWidget,
)

import fuentes
import asistente
import idioma
import licencia
import preferencias
import detector_usb
from nucleo import (
    APP_VERSION, BASE_DIR, COLS, COLS_CLIENTE, COLUMNAS_TXT, ESTADO_STYLE,
    ESTADOS, FAMILIAS, GENERIC, HERR_CATEGORIAS, LOG_PATH, MARCA, MARCA_LARGA,
    SOLO_LECTURA, TEMAS, DB, ayuda_html, clave_capacidad, doc_html,
    familia_de, ficha_adjunta, ficha_html, ficha_plana, fichas_adjuntas,
    guardar_modo_import,
    leer_soluciones_txt, marcar_visto, mensaje_html, modo_import_estricto,
    normaliza_estado, abrir_base, exportar_bd as copiar_bd,
    registrar_excepcion, relacion_memoria,
    relacion_tipos_completos, resumen_import, ruta_icono, sin_html, tips_html,
    ultima_excepcion, validar_cliente, visto,
)


def icono(nombre, tam=48):
    """Icono PNG del directorio iconos/ (ver _devtest/gen_iconos.py)."""
    ruta = ruta_icono(nombre, tam)
    return QIcon(ruta) if ruta else QIcon()


# ------------------------------------------------- Respaldo de datos.bin
_AVISO_RESPALDO = (
    "Antes de hacer cualquier cambio en la base de datos, guarda una copia "
    "de seguridad del archivo cifrado 'datos.bin'.\n\n"
    "Si algo sale mal, podrás restaurar esa copia."
)


def _ruta_datos_bin():
    """Ruta del fichero de datos cifrado (datos del usuario o desarrollo)."""
    if getattr(sys, "frozen", False):
        from nucleo import dir_datos_usuario, OCULTO
        return os.path.join(dir_datos_usuario(), OCULTO)
    return os.path.join(BASE_DIR, "datos.bin")


def respaldar_datos_bin(parent=None, forzar=False):
    """Crea una copia de datos.bin antes de modificar la base.

    Devuelve True si el respaldo se hizo (o no hay datos.bin que respaldar),
    False si el usuario canceló o falló el respaldo.
    """
    import datetime
    import shutil

    origen = _ruta_datos_bin()
    if not os.path.exists(origen):
        return True

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    destino = origen + ".bak." + timestamp
    aviso = (
        _AVISO_RESPALDO
        + "\n\nSe creará automáticamente esta copia:\n"
        + destino
    )
    if parent is not None:
        resp = QMessageBox.question(
            parent,
            "Respaldar base de datos antes de cambiar",
            aviso + "\n\n¿Crear la copia y continuar?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if resp != QMessageBox.Yes:
            return False
    try:
        shutil.copy2(origen, destino)
        return True
    except OSError as exc:
        if parent is not None:
            QMessageBox.critical(
                parent,
                "No se pudo hacer el respaldo",
                "No se pudo copiar la base de datos cifrada.\n\n"
                "Origen: %s\nDestino: %s\nError: %s\n\n"
                "Copia manualmente datos.bin antes de continuar."
                % (origen, destino, exc),
            )
        return False


# Tema activo para las pistas de los dialogos (se actualiza al cambiar tema).
TEMA_ACTUAL = ["oscuro"]


def color_pista():
    """Color de las pistas segun el tema activo (nada de grises fijos)."""
    return TEMAS.get(TEMA_ACTUAL[0], TEMAS["oscuro"]).get("muted", "#5f7a63")

# ------------------------------------------------- Dialogo de ayuda

def info_licencia():
    """Datos de la licencia para el pie de la ayuda."""
    est = licencia.estado()
    return dict(estado=est["motivo"], precio=licencia.PRECIO,
                tarjeta=licencia.TARJETA, telefono=licencia.TELEFONO)


class AyudaDialog(QDialog):
    """Ayuda completa o pantalla de primeros pasos."""

    def __init__(self, tema, lic=None, parent=None, inicial=False):
        super().__init__(parent)
        self.inicial = inicial
        self.setWindowTitle("Primeros pasos" if inicial
                            else "Ayuda de BDRepairUSB")
        self.resize(840, 680)
        self.setMinimumSize(560, 420)
        lay = QVBoxLayout(self)
        cab = QLabel("Primeros pasos" if inicial
                     else "Como funciona esta aplicacion")
        cab.setStyleSheet("font-size:16px; font-weight:bold;")
        lay.addWidget(cab)

        self.visor = QTextBrowser()
        self.visor.setOpenExternalLinks(True)
        self.visor.setHtml(ayuda_html(tema, lic))
        self.visor.setStyleSheet(
            "QTextBrowser { border:1px solid %s; border-radius:8px;"
            " background:%s; padding:4px; }"
            % (tema.get("line", "#cfe6d3"), tema.get("bg", "#ffffff")))
        lay.addWidget(self.visor, 1)

        bot = QDialogButtonBox()
        if inicial:
            b_ayuda = bot.addButton("Ver la ayuda completa",
                                    QDialogButtonBox.AcceptRole)
            b_ayuda.clicked.connect(self.accept)
        b_cerrar = bot.addButton("Cerrar", QDialogButtonBox.RejectRole)
        b_cerrar.clicked.connect(self.reject)
        lay.addWidget(bot)


# ------------------------------------ Dialogo de actualizaciones de versiones

class ActualizacionesDialog(QDialog):
    """Informe de la comprobacion contra usbdev.ru y flashboot.ru.

    El boton «Reintentar» cierra el dialogo con Accepted para que el
    llamante vuelva a consultar; «Cerrar» lo cierra sin mas.
    """

    def __init__(self, tema, resultados, parent=None, db=None,
                 nuevas=None, al_aplicar=None):
        super().__init__(parent)
        self.resultados = resultados
        self.db = db
        self.nuevas = list(nuevas or [])
        self._al_aplicar = al_aplicar
        self._nuevas_casillas = []
        self.setWindowTitle("Actualizaciones de herramientas")
        self.resize(900, 620)
        self.setMinimumSize(560, 400)
        lay = QVBoxLayout(self)
        cab = QLabel("Comprobacion de versiones")
        cab.setStyleSheet("font-size:16px; font-weight:bold;")
        lay.addWidget(cab)

        self.visor = QTextBrowser()
        self.visor.setOpenExternalLinks(True)
        self.visor.setHtml(fuentes.informe_html(resultados, tema))
        self.visor.setStyleSheet(
            "QTextBrowser { border:1px solid %s; border-radius:8px;"
            " background:%s; padding:4px; }"
            % (tema.get("line", "#cfe6d3"), tema.get("bg", "#ffffff")))
        lay.addWidget(self.visor, 1)

        # --- herramientas detectadas que no estan en la base
        self._casillas_nuevas = []
        if nuevas:
            grupo = QGroupBox("Herramientas nuevas detectadas (%d)"
                              % len(nuevas))
            gv = QVBoxLayout(grupo)
            nota = QLabel("Marcadas por defecto. Son los nombres y versiones "
                          "que aparecen en la web; el sistema operativo queda "
                          "por confirmar.")
            nota.setWordWrap(True)
            nota.setStyleSheet("color:%s;" % tema.get("muted", "#64748b"))
            gv.addWidget(nota)
            self._nuevas_casillas = []
            for c in nuevas[:40]:
                chk = QCheckBox("%s  %s   ·   %s"
                                % (c["nombre"], c["version"],
                                   c["fuente"]))
                chk.setChecked(True)
                gv.addWidget(chk)
                self._nuevas_casillas.append((chk, c))
            lay.addWidget(grupo)

        bot = QDialogButtonBox()
        b_altas = bot.addButton("  Agregar seleccionadas",
                                QDialogButtonBox.ActionRole)
        b_altas.clicked.connect(self._agregar_nuevas)
        b_altas.setEnabled(bool(nuevas) and db is not None)
        b_ap = bot.addButton("  Aplicar versiones",
                             QDialogButtonBox.ActionRole)
        b_ap.clicked.connect(self._aplicar)
        if db is None:
            b_ap.setEnabled(False)
        b_re = bot.addButton("  Reintentar", QDialogButtonBox.AcceptRole)
        b_re.clicked.connect(self.accept)
        b_cache = bot.addButton("Limpiar cache web",
                                QDialogButtonBox.DestructiveRole)
        b_cache.clicked.connect(self._limpiar_cache)
        b_cerrar = bot.addButton("Cerrar", QDialogButtonBox.RejectRole)
        b_cerrar.clicked.connect(self.reject)
        lay.addWidget(bot)

    def _limpiar_cache(self):
        n = fuentes.limpiar_cache()
        self.setWindowTitle("Actualizaciones de herramientas  "
                            "(cache borrada: %d paginas)" % n)

    def _aplicar(self):
        """Vista previa, confirmacion y guardado de las versiones nuevas."""
        cambios = fuentes.cambios_pendientes(self.resultados)
        if not cambios:
            QMessageBox.information(
                self, "Aplicar versiones",
                "No hay versiones nuevas que aplicar: todo esta "
                "actualizado o por verificar.")
            return
        lista = "\n".join("• %s: %s → %s" % (
            c["nombre"], c["vieja"] or "?", c["nueva"]) for c in cambios)
        if QMessageBox.question(
                self, "Aplicar versiones",
                "Se actualizaran %d herramientas:\n\n%s\n\n¿Aplicar "
                "los cambios?" % (len(cambios), lista),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No) != QMessageBox.Yes:
            return
        if not respaldar_datos_bin(self):
            return
        aplicados = fuentes.aplicar_actualizaciones(self.db, self.resultados)
        QMessageBox.information(
            self, "Aplicar versiones",
            "%d de %d herramientas actualizadas en la tabla.\n\n"
            "Se vuelve a comprobar para mostrar el resultado."
            % (len(aplicados), len(cambios)))
        # Accepted = el llamante repite la comprobacion (usa la cache web)
        self.accept()

    def _agregar_nuevas(self):
        """Da de alta las marcadas en el cuadro de herramientas nuevas."""
        elegidas = [c for chk, c in self._nuevas_casillas if chk.isChecked()]
        if not elegidas:
            QMessageBox.information(
                self, "Herramientas nuevas",
                "Marca primero las herramientas que quieras agregar.")
            return
        lista = "\n".join("• %s  %s   (%s)"
                          % (c["nombre"], c["version"], c["categoria"])
                          for c in elegidas)
        if QMessageBox.question(
                self, "Herramientas nuevas",
                "Se agregaran %d herramientas:\n\n%s\n\n¿Continuar?"
                % (len(elegidas), lista),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes) != QMessageBox.Yes:
            return
        if not respaldar_datos_bin(self):
            return
        agregadas = fuentes.agregar_nuevas(self.db, elegidas)
        if self._al_aplicar:
            try:
                self._al_aplicar()
            except Exception:
                pass
        QMessageBox.information(
            self, "Herramientas nuevas",
            "%d herramientas agregadas a la tabla Herramientas."
            % len(agregadas))


# ------------------------------------------------- Dialogo configurar IA

class AsistenteDialog(QDialog):
    """Clave de IA del usuario (BYOK) + proveedor + modelo."""

    def __init__(self, parent=None, tema="oscuro"):
        super().__init__(parent)
        self._iniciando = True
        self._tema = tema if tema in TEMAS else "claro"
        t = TEMAS[self._tema]
        self._col_sec = t["sec"]
        self._col_mal = "#92400e" if self._tema != "oscuro" else "#fcd34d"
        self._col_bien = "#15803d" if self._tema != "oscuro" else "#4ade80"
        self.setWindowTitle("Configurar asistente con IA")
        self.resize(640, 480)
        lay = QVBoxLayout(self)
        lay.setSpacing(9)

        cab = QLabel("Asistente con inteligencia artificial")
        cab.setStyleSheet("font-size:15px; font-weight:bold;")
        lay.addWidget(cab)

        nota = QLabel(
            "La clave es tuya (BYOK): se guarda SOLO en este equipo, en "
            "%s, y viaja unicamente al proveedor que elijas. Esta "
            "aplicacion no trae ninguna clave incluida." % asistente.ruta_config())
        nota.setWordWrap(True)
        nota.setStyleSheet("color:%s;" % self._col_sec)
        lay.addWidget(nota)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(9)

        self.cb_prov = QComboBox()
        for clave in asistente.ORDEN_PROVEEDORES:
            self.cb_prov.addItem(asistente.PROVEEDORES[clave]["etiqueta"], clave)
        self.cb_prov.currentIndexChanged.connect(self._cambio_proveedor)
        form.addRow("Proveedor:", self.cb_prov)

        self.txt_url = QLineEdit()
        self.txt_url.setPlaceholderText(
            "ej.: http://localhost:1345/v1 (LM Studio)"
            " o https://... (personalizado)")
        self.txt_url.textChanged.connect(lambda _t: self._pintar_url())
        form.addRow("URL base:", self.txt_url)

        self.lbl_url = QLabel()
        self.lbl_url.setWordWrap(True)
        self.lbl_url.setStyleSheet("color:%s;" % self._col_sec)
        form.addRow("", self.lbl_url)

        self.txt_modelo = QComboBox()
        self.txt_modelo.setEditable(True)
        self.txt_modelo.setMinimumWidth(320)
        form.addRow("Modelo:", self.txt_modelo)

        fila_modelo = QHBoxLayout()
        b_modelos = QPushButton("  Buscar modelos")
        b_modelos.setIcon(icono("buscar", 24))
        b_modelos.clicked.connect(self.buscar_modelos)
        fila_modelo.addWidget(b_modelos)
        b_probar = QPushButton("  Probar conexión")
        b_probar.setIcon(icono("flash", 24))
        b_probar.clicked.connect(self.probar_conexion)
        fila_modelo.addWidget(b_probar)
        self.lbl_aviso = QLabel("Pulsa «Buscar modelos» con tu clave para "
                                "ver la lista real de tu proveedor.")
        self.lbl_aviso.setWordWrap(True)
        self.lbl_aviso.setStyleSheet("color:%s;" % self._col_sec)
        fila_modelo.addWidget(self.lbl_aviso, 1)
        form.addRow("", fila_modelo)

        self.txt_clave = QLineEdit()
        self.txt_clave.setEchoMode(QLineEdit.Password)
        self.txt_clave.setPlaceholderText("pega aqui tu clave de API")
        form.addRow("Clave de API:", self.txt_clave)

        self.txt_clave.editingFinished.connect(self._auto_lista)
        lay.addLayout(form)

        ayuda = QLabel("Sin clave ni modelo no hay chat; con la licencia de "
                       "500 CUP activada se desbloquea la funcion «Asistente "
                       "con inteligencia artificial».")
        ayuda.setWordWrap(True)
        ayuda.setStyleSheet("color:%s;" % self._col_sec)
        lay.addWidget(ayuda)
        lay.addStretch(1)

        bot = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bot.accepted.connect(self._guardar)
        bot.rejected.connect(self.reject)
        lay.addWidget(bot)

        # precarga con lo ya guardado
        cfg = asistente.cargar_config()
        idx = self.cb_prov.findData(cfg["proveedor"])
        self.cb_prov.setCurrentIndex(idx if idx >= 0 else 0)
        self.txt_url.setText(cfg.get("url") or "")
        self.txt_clave.setText(cfg.get("clave") or "")
        if cfg.get("modelo"):
            self.txt_modelo.setCurrentText(cfg["modelo"])
        self._cambio_proveedor()
        self._iniciando = False
        # auto-listado al abrir: si ya hay clave (o es LM Studio local),
        # la lista se pide sola sin pulsar el boton
        self._auto_lista()

    def _auto_lista(self, *_args):
        """Al soltar el campo de la clave (o al cambiar de proveedor) se
        piden los modelos solos; el boton manual sigue disponible."""
        cfg = self.data()
        if asistente.requiere_clave(cfg) and not cfg["clave"]:
            return
        cache = (cfg["proveedor"], cfg["clave"], cfg["url"])
        if getattr(self, "_lista_hecha", None) == cache:
            return
        if self.buscar_modelos():
            self._lista_hecha = cache

    def _cambio_proveedor(self, _i=None):
        proveedor = self.cb_prov.currentData() or "gemini"
        datos = asistente.PROVEEDORES.get(proveedor, {})
        con_url = proveedor in ("personalizado", "lmstudio")
        self.txt_url.setEnabled(con_url)
        if con_url and not self.txt_url.text().strip():
            self.txt_url.setText(datos.get("url") or "")
        elif not con_url:
            self.txt_url.clear()
        self.txt_clave.setEnabled(True)
        self.txt_clave.setPlaceholderText(
            "opcional: solo si tu servidor exige clave"
            if proveedor == "lmstudio" else "pega aqui tu clave de API")
        self.lbl_aviso.setText(datos.get("ayuda", ""))
        self._pintar_url()
        if _i is not None and not getattr(self, "_iniciando", False):
            self._auto_lista()

    def _pintar_url(self):
        """Muestra la URL base real a la que viajara la clave."""
        if not hasattr(self, "lbl_url"):
            return
        cfg = self.data()
        try:
            base = asistente.url_base(cfg)
        except asistente.ErrorAsistente:
            base = ""
        nota = ""
        if cfg["proveedor"] in ("personalizado", "lmstudio"):
            cruda = self.txt_url.text().strip().rstrip("/")
            sana = asistente.normaliza_url(cruda)
            if cruda and sana and cruda != sana:
                nota = (" (tu dirección se corrigió sola a %s: el final "
                        "lo añade la app)" % sana)
        if base:
            extra = ("  (URL oficial; sin internet aqui no se puede "
                     "verificar: si falla usa «Personalizado (URL propia)».)"
                     if cfg["proveedor"] in ("openrouter", "deepseek", "groq")
                     else "")
            if asistente._tipo(cfg) == "gemini":
                rutas = "modelos en %smodels" % base
            else:
                rutas = ("modelos en %smodels · chat en %schat/completions"
                         % (base, base))
            self.lbl_url.setText("Destino: %s%s%s" % (rutas, extra, nota))
        else:
            self.lbl_url.setText(
                "Destino: escribe la URL base de tu proveedor.")

    def data(self):
        prov = self.cb_prov.currentData() or "gemini"
        return {"proveedor": prov,
                "modelo": self.txt_modelo.currentText().strip(),
                "clave": self.txt_clave.text().strip(),
                "url": (asistente.normaliza_url(self.txt_url.text())
                        if prov in ("personalizado", "lmstudio") else "")}

    def buscar_modelos(self):
        """Rellena el desplegable de modelos; devuelve True si tuvo exito."""
        cfg = self.data()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            modelos = asistente.listar_modelos(cfg)
        except asistente.ErrorAsistente as exc:
            self.lbl_aviso.setStyleSheet("color:%s;" % self._col_mal)
            self.lbl_aviso.setText(asistente.resumen_error(exc))
            return False
        except Exception as exc:
            self.lbl_aviso.setStyleSheet("color:%s;" % self._col_mal)
            self.lbl_aviso.setText("No se pudo consultar: %s" % exc)
            return False
        finally:
            QApplication.restoreOverrideCursor()
        try:
            base = asistente.url_base(cfg)
        except asistente.ErrorAsistente:
            base = ""
        self.lbl_aviso.setStyleSheet("color:%s;" % self._col_bien)
        self.lbl_aviso.setText("%d modelos disponibles%s." % (
            len(modelos), (" en " + base) if base else ""))
        actual = self.txt_modelo.currentText().strip()
        self.txt_modelo.clear()
        self.txt_modelo.addItems(modelos)
        if actual and actual in modelos:
            self.txt_modelo.setCurrentText(actual)
        elif modelos:
            self.txt_modelo.setCurrentIndex(0)
        return True

    def probar_conexion(self):
        """Comprueba el servidor sin tocar el modelo elegido."""
        cfg = self.data()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            modelos = asistente.listar_modelos(cfg)
        except asistente.ErrorAsistente as exc:
            self.lbl_aviso.setStyleSheet("color:%s;" % self._col_mal)
            self.lbl_aviso.setText(asistente.resumen_error(exc))
            return False
        except Exception as exc:
            self.lbl_aviso.setStyleSheet("color:%s;" % self._col_mal)
            self.lbl_aviso.setText("No se pudo contactar: %s" % exc)
            return False
        finally:
            QApplication.restoreOverrideCursor()
        try:
            base = asistente.url_base(cfg)
        except asistente.ErrorAsistente:
            base = ""
        self.lbl_aviso.setStyleSheet("color:%s;" % self._col_bien)
        self.lbl_aviso.setText("Servidor activo%s: %d modelos "
                               "disponibles." % (
                                   (" en " + base) if base else "",
                                   len(modelos)))
        return True

    def _guardar(self):
        cfg = self.data()
        if asistente.requiere_clave(cfg) and not cfg["clave"]:
            self.lbl_aviso.setStyleSheet("color:%s;" % self._col_mal)
            self.lbl_aviso.setText("Falta la clave de API.")
            return
        if not cfg["modelo"]:
            self.lbl_aviso.setStyleSheet("color:%s;" % self._col_mal)
            self.lbl_aviso.setText(
                "Falta el modelo: busca los modelos y elige uno.")
            return
        if cfg["proveedor"] == "personalizado" and not cfg["url"]:
            self.lbl_aviso.setStyleSheet("color:%s;" % self._col_mal)
            self.lbl_aviso.setText("Falta la URL del proveedor personalizado.")
            return
        asistente.guardar_config(cfg)
        self.accept()


# ------------------------------------------------- Dialogo agregar

class AddDialog(QDialog):
    CAMPOS = [
        ("marca", "Marca comercial *", "SanDisk"),
        ("capacidad", "Capacidad", "32 GB"),
        ("controlador", "Controlador *", "Phison"),
        ("controller_number", "Controller number", "PS2251-07"),
        ("flash_id_code", "Flash ID code", "45DE9493"),
        ("flash_ide_name", "Flash IDE name", "SanDisk SDTNRGAMA-008G"),
        ("herramienta", "Herramienta *", "Phison MPALL"),
        ("observaciones", "Observaciones / tip", ""),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Nuevo caso")
        self.setMinimumWidth(500)
        lay = QVBoxLayout(self)
        titulo = QLabel("Nueva solucion de reparacion")
        titulo.setStyleSheet("font-size:16px; font-weight:bold;")
        lay.addWidget(titulo)
        form = QFormLayout()
        self.ed = {}
        for key, label, ejemplo in self.CAMPOS:
            w = QLineEdit()
            w.setPlaceholderText(ejemplo)
            self.ed[key] = w
            form.addRow(label, w)
        self.cb_estado = QComboBox()
        self.cb_estado.addItems(["Reparado", "En proceso", "No reparado"])
        self.cb_estado.setCurrentText("En proceso")
        form.addRow("Estado", self.cb_estado)
        lay.addLayout(form)

        fila_usb = QHBoxLayout()
        self.btn_usb = QPushButton(icono("flash", 18), " Detectar USB")
        self.btn_usb.setToolTip(
            "Detecta la memoria y rellena solo los campos vacios: marca, "
            "capacidad, controlador, part-number y herramienta sugerida. "
            "El Flash ID se lee con ChipGenius.")
        self.btn_usb.clicked.connect(self._detectar_usb)
        fila_usb.addWidget(self.btn_usb)
        fila_usb.addStretch(1)
        lay.addLayout(fila_usb)
        self.lbl_usb = QLabel(
            "Conecta la memoria y pulsa Detectar USB. Rellena solo los "
            "campos vacios con lo que Windows expone; el Flash ID se lee "
            "con ChipGenius.")
        self.lbl_usb.setWordWrap(True)
        self.lbl_usb.setStyleSheet("color:%s;" % color_pista())
        lay.addWidget(self.lbl_usb)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText("Guardar")
        btns.button(QDialogButtonBox.Cancel).setText("Cancelar")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def data(self):
        d = {k: w.text().strip() for k, w in self.ed.items()}
        d["estado"] = self.cb_estado.currentText()
        return d

    # ---------- detector de memorias USB
    def _aviso_usb(self, texto, error=False):
        self.lbl_usb.setText(texto)
        self.lbl_usb.setStyleSheet(
            "color:%s;" % ("#b91c1c" if error else "#16a34a"))
        return []

    def _elegir_usb(self, detecciones):
        """Una unidad se usa directa; con varias se pregunta cual."""
        if len(detecciones) == 1:
            return detecciones[0]
        opciones = [detector_usb.describir(u) for u in detecciones]
        elegido, ok = QInputDialog.getItem(
            self, "Elegir memoria",
            "Hay varias memorias conectadas:", opciones, 0, False)
        if not ok or elegido not in opciones:
            return None
        return detecciones[opciones.index(elegido)]

    def _aplicar_usb(self, usb):
        """Rellena solo los campos vacios y devuelve las claves tocadas."""
        datos = detector_usb.datos_para_formulario(usb)
        puestos = []
        for clave, valor in datos.items():
            if clave not in self.ed:
                continue
            valor = (valor or "").strip()
            if valor and not self.ed[clave].text().strip():
                self.ed[clave].setText(valor)
                puestos.append(clave)
        texto = detector_usb.mensaje_detectada(usb)
        if not puestos:
            texto += " Los campos ya tenian datos: no se cambio nada."
        elif len(puestos) < len(datos):
            texto += " Solo se rellenaron los campos vacios."
        self._aviso_usb(texto)
        return puestos

    def _detectar_usb(self):
        try:
            detecciones = detector_usb.listar_usb_extraibles()
        except Exception as exc:
            return self._aviso_usb(
                "No se pudieron leer las unidades: %s" % exc, error=True)
        if not detecciones:
            return self._aviso_usb(
                "No se detectó ninguna memoria USB extraíble.", error=True)
        usb = self._elegir_usb(detecciones)
        if usb is None:
            return []
        return self._aplicar_usb(usb)


# ------------------------------------------------- Dialogo editar caso

class EditDialog(QDialog):
    """Doble clic o F2 sobre una fila: cambia estado y observaciones."""

    def __init__(self, row, parent=None):
        super().__init__(parent)
        self.row = row
        self.setWindowTitle("Editar caso #%s" % (row.get("id") or ""))
        self.setMinimumWidth(620)
        lay = QVBoxLayout(self)
        titulo = QLabel("Caso %s  \u2022  %s %s" % (
            row.get("id"), row.get("marca"), row.get("capacidad") or ""))
        titulo.setStyleSheet("font-size:15px; font-weight:bold;")
        lay.addWidget(titulo)
        resumen = QLabel(
            "Controlador: %s / %s\nFlash ID: %s  \u2022  %s\nHerramienta: %s"
            % (row.get("controlador"), row.get("controller_number") or "-",
               row.get("flash_id_code") or "-", row.get("flash_ide_name") or "-",
               row.get("herramienta")))
        resumen.setStyleSheet("color:%s;" % color_pista())
        resumen.setWordWrap(True)
        lay.addWidget(resumen)

        form = QFormLayout()
        self.cb_estado = QComboBox()
        self.cb_estado.addItems(list(ESTADOS))
        actual = row.get("estado")
        self.cb_estado.setCurrentText(actual if actual in ESTADOS else ESTADOS[0])
        form.addRow("Estado", self.cb_estado)
        self.ed_fecha = QLineEdit(row.get("fecha_agregado") or "")
        self.ed_fecha.setPlaceholderText("dd/mm/aaaa")
        form.addRow("Fecha agregado", self.ed_fecha)
        lay.addLayout(form)

        lay.addWidget(QLabel("Observaciones / notas del tecnico"))
        self.txt_obs = QPlainTextEdit()
        self.txt_obs.setPlainText(row.get("observaciones") or "")
        self.txt_obs.setPlaceholderText(
            "Aqui se guarda lo que se hizo en este caso. "
            "Ahora mismo la BD lo tiene vacio en la mayoria de los registros.")
        self.txt_obs.setMinimumHeight(140)
        lay.addWidget(self.txt_obs)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText("Guardar cambios")
        btns.button(QDialogButtonBox.Cancel).setText("Cancelar")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def data(self):
        return dict(estado=self.cb_estado.currentText(),
                    fecha_agregado=self.ed_fecha.text().strip(),
                    observaciones=self.txt_obs.toPlainText().strip())


# ------------------------------------------------- Dialogo registrar cliente

class HerrDialog(QDialog):
    """Alta y edicion de una herramienta USB o microSD."""

    CAMPOS = [
        ("nombre", "Nombre *", "ChipGenius"),
        ("version", "Version", "v4.21"),
        ("sistema_operativo", "Sistema operativo", "Windows 10 / 11"),
        ("url", "Pagina web", "https://..."),
        ("descripcion", "Descripcion", "Lee el controlador y el flash id"),
    ]

    def __init__(self, parent=None, fila=None):
        super().__init__(parent)
        self.setWindowTitle("Editar herramienta" if fila
                            else "Agregar herramienta")
        self.setMinimumWidth(540)
        lay = QVBoxLayout(self)
        titulo = QLabel("Editar herramienta" if fila
                        else "Nueva herramienta")
        titulo.setStyleSheet("font-size:16px; font-weight:bold;")
        lay.addWidget(titulo)
        form = QFormLayout()
        self.ed = {}
        for key, label, ejemplo in self.CAMPOS:
            w = QLineEdit()
            w.setPlaceholderText(ejemplo)
            self.ed[key] = w
            form.addRow(label, w)
        self.cb_cat = QComboBox()
        self.cb_cat.addItem("")
        self.cb_cat.addItems(list(HERR_CATEGORIAS))
        form.addRow("Categoria", self.cb_cat)
        lay.addLayout(form)
        if fila:
            for key in self.ed:
                self.ed[key].setText(str(fila.get(key) or ""))
            cat = str(fila.get("categoria") or "")
            if cat:
                self.cb_cat.setCurrentText(cat)
        ayuda = QLabel("Los campos obligatorios llevan asterisco. Deja la "
                       "web vacia si no conoces la pagina oficial.")
        ayuda.setWordWrap(True)
        ayuda.setStyleSheet("color:%s;" % color_pista())
        lay.addWidget(ayuda)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText("Guardar")
        btns.button(QDialogButtonBox.Cancel).setText("Cancelar")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def data(self):
        d = {k: w.text().strip() for k, w in self.ed.items()}
        d["categoria"] = self.cb_cat.currentText().strip()
        return d


class ClienteDialog(QDialog):
    """Alta y edicion de un cliente que trae una memoria a reparar."""

    def __init__(self, marcas, casos, fila=None, parent=None):
        super().__init__(parent)
        self.fila = fila or {}
        self.setWindowTitle("Editar cliente" if fila else "Registrar cliente")
        self.setMinimumWidth(540)
        lay = QVBoxLayout(self)

        titulo = QLabel("Editar cliente" if fila else "Nuevo cliente")
        titulo.setStyleSheet("font-size:16px; font-weight:bold;")
        lay.addWidget(titulo)

        pista = QLabel("La marca de la memoria se toma de las registradas en la base de datos.")
        pista.setStyleSheet("color:%s;" % color_pista())
        pista.setWordWrap(True)
        lay.addWidget(pista)

        form = QFormLayout()
        self.ed_nombre = QLineEdit(self.fila.get("nombre_apellidos") or "")
        self.ed_nombre.setPlaceholderText("Juan Perez Perez")
        form.addRow("Nombre y apellidos *", self.ed_nombre)

        self.ed_carnet = QLineEdit(self.fila.get("carnet") or "")
        self.ed_carnet.setPlaceholderText("8 a 12 digitos")
        form.addRow("Carnet de identidad *", self.ed_carnet)

        self.cb_marca = QComboBox()
        self.cb_marca.setEditable(True)
        self.cb_marca.addItems(list(marcas))
        actual = self.fila.get("marca_memoria") or ""
        if actual:
            self.cb_marca.setCurrentText(actual)
        self.cb_marca.setPlaceholderText("Marca de la memoria")
        self.cb_marca.setMinimumWidth(220)
        form.addRow("Marca de la memoria", self.cb_marca)

        self.ed_celular = QLineEdit(self.fila.get("celular") or "")
        self.ed_celular.setPlaceholderText("8 digitos (acepta +53)")
        form.addRow("Celular", self.ed_celular)

        self.cb_caso = QComboBox()
        self.cb_caso.addItem("— Sin caso atendido —", None)
        actual_id = self.fila.get("solucion_id")
        for cid, texto in casos:
            self.cb_caso.addItem(texto, cid)
            if actual_id is not None and cid == actual_id:
                self.cb_caso.setCurrentIndex(self.cb_caso.count() - 1)
        self.cb_caso.setMinimumWidth(300)
        form.addRow("Caso atendido", self.cb_caso)
        lay.addLayout(form)

        lay.addWidget(QLabel("Notas"))
        self.txt_notas = QPlainTextEdit()
        self.txt_notas.setPlainText(self.fila.get("notas") or "")
        self.txt_notas.setPlaceholderText("Detalle del servicio, fecha de entrega, importe…")
        self.txt_notas.setMinimumHeight(90)
        lay.addWidget(self.txt_notas)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText("Guardar")
        btns.button(QDialogButtonBox.Cancel).setText("Cancelar")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def data(self):
        return dict(
            nombre_apellidos=self.ed_nombre.text().strip(),
            carnet=self.ed_carnet.text().strip(),
            marca_memoria=self.cb_marca.currentText().strip(),
            celular=self.ed_celular.text().strip(),
            solucion_id=self.cb_caso.currentData(),
            notas=self.txt_notas.toPlainText().strip(),
        )


# ------------------------------------------------- Dialogo de licencia

class LicenciaDialog(QDialog):
    """Estado de la licencia, activacion y datos de compra."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Licencia de BDRepairUSB")
        self.setMinimumWidth(680)
        lay = QVBoxLayout(self)

        titulo = QLabel("Licencia de la aplicacion")
        titulo.setStyleSheet("font-size:16px; font-weight:bold;")
        lay.addWidget(titulo)

        self.lbl_estado = QLabel()
        self.lbl_estado.setObjectName("licCard")
        self.lbl_estado.setWordWrap(True)
        self.lbl_estado.setTextFormat(Qt.RichText)
        self.lbl_estado.setMinimumHeight(96)
        self.lbl_estado.setContentsMargins(12, 10, 12, 10)
        lay.addWidget(self.lbl_estado)

        fila = QHBoxLayout()
        self.ed_clave = QLineEdit()
        self.ed_clave.setPlaceholderText(
            "Pega aqui la clave recibida (empieza por BDRepairUSB-1-)")
        self.ed_clave.returnPressed.connect(self.activar)
        b_act = QPushButton("Activar")
        b_act.setObjectName("success")
        b_act.clicked.connect(self.activar)
        b_fic = QPushButton("Elegir fichero .lic")
        b_fic.clicked.connect(self.elegir_fichero)
        fila.addWidget(self.ed_clave, 1)
        fila.addWidget(b_act)
        fila.addWidget(b_fic)
        lay.addLayout(fila)

        fila2 = QHBoxLayout()
        b_huella = QPushButton("Copiar huella de este equipo")
        b_huella.clicked.connect(self.copiar_huella)
        b_quitar = QPushButton("Quitar licencia")
        b_quitar.clicked.connect(self.quitar)
        fila2.addWidget(b_huella)
        fila2.addWidget(b_quitar)
        fila2.addStretch(1)
        lay.addLayout(fila2)

        lay.addWidget(QLabel("Datos de compra"))
        self.txt_compra = QTextEdit()
        self.txt_compra.setReadOnly(True)
        self.txt_compra.setPlainText(licencia.mensaje_compra())
        self.txt_compra.setMinimumHeight(170)
        lay.addWidget(self.txt_compra, 1)

        cerrar = QDialogButtonBox(QDialogButtonBox.Close)
        cerrar.button(QDialogButtonBox.Close).setText("Cerrar")
        cerrar.rejected.connect(self.reject)
        cerrar.accepted.connect(self.accept)
        lay.addWidget(cerrar)

        self.recargar()

    # ---------------- acciones
    def recargar(self):
        est = licencia.estado()
        if est["activa"]:
            color, marca = "#16a34a", "LICENCIA ACTIVA"
        elif est["motivo"].startswith("Sin licencia"):
            color, marca = "#d97706", "SIN LICENCIA"
        else:
            color, marca = "#dc2626", "LICENCIA NO VALIDA"
        funcs = ", ".join(licencia.NOMBRE_FUNCION.get(f, f)
                          for f in (est["funciones"] or [])) or "—"
        cuerpo = (
            "<div style='font-size:15px; font-weight:bold; color:%s;'>%s</div>"
            "<div style='margin-top:6px;'>%s</div>"
            "<div style='margin-top:6px; color:#475569;'>"
            "<b>Titular:</b> %s &nbsp;•&nbsp; <b>Carnet:</b> %s<br>"
            "<b>Emitida:</b> %s &nbsp;•&nbsp; <b>Caduca:</b> %s"
            " &nbsp;•&nbsp; <b>Restan:</b> %s<br>"
            "<b>Funciones:</b> %s<br>"
            "<b>Equipo:</b> <span style='font-family:Consolas;'>%s</span>"
            " (%s)<br>"
            "<b>Fichero:</b> <span style='font-family:Consolas;'>%s</span>"
            "</div>"
        ) % (
            color, marca, est["motivo"],
            est["titular"] or "—", est["ci"] or "—",
            est["emitida"] or "—", est["caduca"] or "—",
            ("%s dia(s)" % est["dias"]) if est["dias"] is not None else "—",
            funcs, est["equipo"] or "—",
            "coincide" if est["equipo_correcto"] else "no coincide",
            est["ruta"],
        )
        self.lbl_estado.setText(cuerpo)

    def _guardar(self, texto):
        try:
            licencia.guardar(texto)
        except OSError as exc:
            QMessageBox.critical(self, "No se pudo guardar",
                                 "No se pudo escribir la licencia:\n%s" % exc)
            return False
        return True

    def activar(self):
        texto = self.ed_clave.text().strip()
        if not texto:
            QMessageBox.warning(self, "Clave vacia",
                                "Pega la clave de licencia que recibiste.")
            return
        datos, motivo = licencia.validar_texto(texto)
        if not datos:
            QMessageBox.warning(self, "Clave no valida",
                                "La clave no es valida:\n%s" % motivo)
            return
        if self._guardar(texto):
            self.ed_clave.clear()
            self.recargar()
            QMessageBox.information(
                self, "Licencia activada",
                "Licencia activada para %s." % (datos.get("titular") or "este equipo"))

    def elegir_fichero(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Elegir fichero de licencia", BASE_DIR,
            "Licencias (*.lic *.txt);;Todos (*)")
        if not ruta:
            return
        try:
            with open(ruta, "r", encoding="utf-8") as fh:
                texto = fh.read().strip()
        except (OSError, UnicodeDecodeError) as exc:
            QMessageBox.critical(self, "Error al leer", str(exc))
            return
        datos, motivo = licencia.validar_texto(texto)
        if not datos:
            QMessageBox.warning(self, "Fichero no valido",
                                "El fichero no contiene una licencia valida:\n%s" % motivo)
            return
        if self._guardar(texto):
            self.recargar()
            QMessageBox.information(self, "Licencia activada",
                                    "Licencia del fichero activada.")

    def copiar_huella(self):
        QApplication.clipboard().setText(licencia.huella_equipo())
        QMessageBox.information(
            self, "Huella copiada",
            "Huella de este equipo copiada al portapapeles.\n\n"
            "Enviala con tu nombre y carnet al comprar la licencia:\n\n"
            "%s" % licencia.huella_equipo())

    def quitar(self):
        if licencia.borrar():
            self.recargar()
            QMessageBox.information(self, "Licencia eliminada",
                                    "Se elimino la licencia de este equipo.")
        else:
            QMessageBox.information(self, "Nada que eliminar",
                                    "Este equipo no tiene licencia guardada.")


# ------------------------------------------------- Dialogo importar TXT

class ImportDialog(QDialog):
    """Vista previa de un TXT de soluciones antes de escribir en la BD."""

    def __init__(self, ruta, parent=None, db=None):
        super().__init__(parent)
        self.setWindowTitle("Importar soluciones desde TXT")
        self.resize(980, 640)
        self.setMinimumSize(680, 440)
        self.ruta = ruta
        self.db = db
        self.estricto = modo_import_estricto()
        self.registros, self.errores, self.formato = [], [], None
        self.relacion = []
        lay = QVBoxLayout(self)

        cab = QLabel("Importar soluciones desde TXT")
        cab.setStyleSheet("font-size:15px; font-weight:bold;")
        lay.addWidget(cab)
        ruta_lbl = QLabel(ruta)
        ruta_lbl.setStyleSheet("color:%s;" % color_pista())
        ruta_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(ruta_lbl)

        self.cb_estricto = QCheckBox(
            "Modo estricto: exigir marca, controlador, controller "
            "part-number, Flash ID y herramienta")
        self.cb_estricto.setChecked(self.estricto)
        self.cb_estricto.setToolTip(
            "Apagado = modo relajado: basta con el controlador o el Flash ID.")
        self.cb_estricto.toggled.connect(self._cambiar_modo)
        lay.addWidget(self.cb_estricto)

        self.lbl_resumen = QLabel()
        self.lbl_resumen.setWordWrap(True)
        self.lbl_resumen.setStyleSheet("font-weight:bold;")
        lay.addWidget(self.lbl_resumen)

        cols = [c for c in COLUMNAS_TXT] + ["relacionado"]
        self.prev = QTableWidget(0, len(cols))
        self.prev.setHorizontalHeaderLabels(
            [c.replace("_", " ").title() for c in cols[:-1]] + ["Relacionado"])
        self.prev.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.prev.horizontalHeader().setStretchLastSection(True)
        self.prev.verticalHeader().setVisible(False)
        self.prev.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.prev.setAlternatingRowColors(True)
        self.prev.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.prev.setWordWrap(False)
        lay.addWidget(self.prev, 1)

        self.lbl_err = QLabel("Líneas con error (no se importarán):")
        self.lbl_err.setStyleSheet("color:#dc2626; font-weight:bold;")
        lay.addWidget(self.lbl_err)
        self.err = QTextEdit()
        self.err.setReadOnly(True)
        self.err.setMaximumHeight(130)
        self.err.setStyleSheet("background:#fff5f5; border:1px solid #fca5a5;")
        lay.addWidget(self.err)

        self.cb_dup = QCheckBox("Omitir registros duplicados "
                                "(mismo Flash ID + herramienta + fecha)")
        self.cb_dup.setChecked(True)
        lay.addWidget(self.cb_dup)
        self.cb_aux = QCheckBox("Registrar también marcas y herramientas nuevas")
        self.cb_aux.setChecked(True)
        lay.addWidget(self.cb_aux)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText("Importar")
        btns.button(QDialogButtonBox.Cancel).setText("Cancelar")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)
        self.btns = btns
        self._cargar()

    def _cambiar_modo(self, estricto):
        """El usuario cambio el interruptor estricto/relajado: releer."""
        self.estricto = bool(estricto)
        guardar_modo_import(self.estricto)
        self._cargar()

    def _cargar(self):
        """(Re)lee el fichero con el modo actual y repinta la vista previa."""
        self.registros, self.errores, self.formato = leer_soluciones_txt(
            self.ruta, self.estricto)
        # relacion con los casos existentes (Flash ID / controlador / tip)
        self.relacion = []
        if self.db is not None:
            try:
                self.relacion = [relacion_memoria(self.db, r)
                                 for r in self.registros]
            except Exception:
                self.relacion = [""] * len(self.registros)
        else:
            self.relacion = [""] * len(self.registros)
        muestra = self.registros[:30]
        self.prev.setRowCount(len(muestra))
        for i, reg in enumerate(muestra):
            for j, c in enumerate(COLUMNAS_TXT):
                self.prev.setItem(i, j, QTableWidgetItem(str(reg.get(c) or "")))
            rel = self.relacion[i] if i < len(self.relacion) else ""
            item = QTableWidgetItem(rel)
            item.setToolTip(relacion_tipos_completos(reg)
                            if (reg.get("controlador") or reg.get("flash_id_code"))
                            else "")
            self.prev.setItem(i, self.prev.columnCount() - 1, item)
        self.lbl_err.setVisible(bool(self.errores))
        self.err.setVisible(bool(self.errores))
        self.err.setPlainText("\n".join("  línea %d: %s" % (n, m)
                                        for n, m in self.errores))
        self.cb_dup.setEnabled(bool(self.registros))
        self.btns.button(QDialogButtonBox.Ok).setText("Importar %d registro(s)"
                                                      % len(self.registros))
        self.btns.button(QDialogButtonBox.Ok).setEnabled(bool(self.registros))
        self._pintar_resumen()

    def _pintar_resumen(self):
        base = resumen_import(self.registros, self.errores, self.formato,
                              self.estricto)
        regs = self.registros
        n_flash = sum(1 for r in regs if (r.get("flash_id_code") or "").strip())
        n_ctrl = sum(1 for r in regs if (r.get("controlador") or "").strip())
        n_tip = sum(1 for r in regs if (r.get("observaciones") or "").strip())
        if regs:
            base += ("\nFlash ID en %d de %d registro(s) · controlador en %d · "
                     "tips en %d · en la base: %d con casos relacionados"
                     % (n_flash, len(regs), n_ctrl, n_tip,
                        sum(1 for r in self.relacion[:30] if r.startswith("Flash ID") and
                            "caso(s) existentes" in r)))
        self.lbl_resumen.setText(base)

    def opciones(self):
        return dict(omitir_duplicados=self.cb_dup.isChecked(),
                    registrar_auxiliares=self.cb_aux.isChecked())


# ------------------------------------------------- Busqueda por Flash ID

class FlashDialog(QDialog):
    """Agrupa los casos que comparten el mismo NAND (Flash ID)."""

    def __init__(self, db, tema, parent=None):
        super().__init__(parent)
        self.db = db
        self.tema = tema
        self.prefijo_sel = ""
        self.setWindowTitle("Busqueda por Flash ID")
        self.resize(1000, 560)
        self.setMinimumSize(720, 400)
        lay = QVBoxLayout(self)

        cab = QLabel("Identificar casos por el mismo NAND")
        cab.setStyleSheet("font-size:15px; font-weight:bold;")
        lay.addWidget(cab)
        pista = QLabel("Pega el Flash ID que devuelve ChipGenius (con o sin "
                       "espacios) y verás qué controlador y herramienta "
                       "funcionaron en ese mismo NAND.")
        pista.setWordWrap(True)
        pista.setStyleSheet("color:%s;" % color_pista())
        lay.addWidget(pista)

        fila = QHBoxLayout()
        self.ed = QLineEdit()
        self.ed.setPlaceholderText("Flash ID, p. ej. 45DE9493 7657")
        self.ed.returnPressed.connect(self.buscar)
        btn = QPushButton("\U0001f50d  Buscar")
        btn.setObjectName("primary")
        btn.clicked.connect(self.buscar)
        self.btn_ver = QPushButton("\U0001f4c4  Ver en Soluciones")
        self.btn_ver.setEnabled(False)
        self.btn_ver.clicked.connect(self.ver_en_soluciones)
        fila.addWidget(self.ed, 1)
        fila.addWidget(btn)
        fila.addWidget(self.btn_ver)
        lay.addLayout(fila)

        self.lbl = QLabel("Introduce un Flash ID para empezar.")
        self.lbl.setWordWrap(True)
        lay.addWidget(self.lbl)

        self.tabla = QTableWidget(0, len(COLS))
        self.tabla.setHorizontalHeaderLabels([c[1] for c in COLS])
        h = self.tabla.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.setStretchLastSection(True)
        for i, (_, _, ancho) in enumerate(COLS):
            self.tabla.setColumnWidth(i, ancho)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.setWordWrap(False)
        lay.addWidget(self.tabla, 1)
        btns = QDialogButtonBox(QDialogButtonBox.Close)
        btns.button(QDialogButtonBox.Close).setText("Cerrar")
        btns.rejected.connect(self.reject)
        btns.accepted.connect(self.accept)
        lay.addWidget(btns)

    def buscar(self):
        pref = self.ed.text().strip()
        self.prefijo_sel = pref
        if not pref:
            self.lbl.setText("Introduce un Flash ID para empezar.")
            self.tabla.setRowCount(0)
            self.btn_ver.setEnabled(False)
            return
        filas = self.db.buscar_flash_id(pref)
        self.tabla.setRowCount(len(filas))
        negrita = QFont("Segoe UI", 9, QFont.Bold)
        ctrl, herr, ok = set(), {}, 0
        for i, r in enumerate(filas):
            ctrl.add(r.get("controlador") or "?")
            herr[r.get("herramienta") or "-"] = herr.get(r.get("herramienta") or "-", 0)
            if r.get("estado") == "Reparado":
                ok += 1
                herr[r.get("herramienta") or "-"] += 1
            for j, (col, _, _) in enumerate(COLS):
                it = QTableWidgetItem(str(r.get(col) or ""))
                if col == "estado":
                    est = ESTADO_STYLE.get(r.get("estado"))
                    if est:
                        it.setBackground(QColor(est[0]))
                        it.setForeground(QColor(est[1]))
                        it.setFont(negrita)
                        it.setTextAlignment(Qt.AlignCenter)
                self.tabla.setItem(i, j, it)
        top = sorted(herr.items(), key=lambda kv: -kv[1])[:3]
        self.lbl.setText(
            "Prefijo «%s»: %d caso(s) \u2022 %d reparado(s) \u2022 "
            "controladores: %s\nHerramientas con más aciertos: %s"
            % (pref.upper().replace(" ", ""), len(filas), ok,
               ", ".join(sorted(ctrl)) or "-",
               ", ".join("%s (%d)" % (k, v) for k, v in top) or "-"))
        self.btn_ver.setEnabled(bool(filas))

    def ver_en_soluciones(self):
        if self.prefijo_sel:
            self.accept()


# ------------------------------------------------- Grafica de barras

class TarjetaKPI(QFrame):
    """Cifra grande con su etiqueta: resumen de un vistazo, sin grafico."""

    def __init__(self, etiqueta, color, compacta=False, parent=None):
        super().__init__(parent)
        self.setObjectName("tarjeta_kpi")
        self._color = color
        self._compacta = compacta
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(0)
        self.lbl_valor = QLabel("0")
        self.lbl_nota = QLabel(etiqueta)
        self.lbl_nota.setWordWrap(True)
        lay.addWidget(self.lbl_valor)
        lay.addWidget(self.lbl_nota)
        self.aplicar_tema(TEMAS["claro"])

    def aplicar_tema(self, t):
        self.setStyleSheet(
            "QFrame#tarjeta_kpi { background:%s; border:1px solid %s;"
            " border-top:3px solid %s; border-radius:8px; }"
            % (t["card"], t["line"], self._color))
        self.lbl_valor.setStyleSheet(
            "font-size:%dpx; font-weight:bold; color:%s; background:transparent;"
            % (16 if self._compacta else 24, self._color))
        self.lbl_nota.setStyleSheet(
            "font-size:11px; color:%s; background:transparent;" % t["muted"])

    def set_valor(self, valor, nota=None):
        self.lbl_valor.setText(str(valor))
        if nota is not None:
            self.lbl_nota.setText(nota)


class GraficaBarras(QWidget):
    """Barras horizontales dibujadas con QPainter: sin matplotlib ni canvas."""

    def __init__(self, titulo, datos, tema, parent=None):
        super().__init__(parent)
        self.titulo = titulo
        self.datos = datos or []
        self.tema = tema
        self.sufijo = ""       # por ejemplo "%" en efectividad
        self.maximo = None     # tope fijo de la barra (100 en porcentajes)
        self.setMouseTracking(False)
        self._medir()

    def set_datos(self, datos):
        self.datos = datos or []
        self.setToolTip("\n".join("%s: %s%s" % (e, v, self.sufijo)
                                  for e, v, _c in self.datos) if self.datos else "")
        self._medir()
        self.update()

    def set_tema(self, tema):
        self.tema = tema
        self.update()

    def _medir(self):
        self.setMinimumHeight(46 + 26 * max(1, len(self.datos)))

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        try:
            t = self.tema
            w, h = float(self.width()), float(self.height())
            p.setPen(QPen(QColor(t["line"]), 1))
            p.setBrush(QColor(t["card"]))
            p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 8.0, 8.0)
            p.setFont(QFont("Segoe UI", 11, QFont.Bold))
            p.setPen(QColor(t["fg"]))
            p.drawText(QRectF(14.0, 6.0, w - 28.0, 24.0),
                       int(Qt.AlignLeft | Qt.AlignVCenter), self.titulo)
            if not self.datos:
                p.setPen(QColor(t["muted"]))
                p.setFont(QFont("Segoe UI", 9))
                p.drawText(QRectF(14.0, 30.0, w - 28.0, 24.0),
                           int(Qt.AlignLeft | Qt.AlignVCenter), "Sin datos")
                return
            eti = min(240.0, w * 0.34)
            x0 = eti + 18.0
            maxv = (float(self.maximo) if self.maximo
                    else max([float(v) for _, v, _ in self.datos] + [1.0]))
            y = 34.0
            p.setFont(QFont("Segoe UI", 9))
            for etiqueta, valor, color in self.datos:
                if y + 24.0 > h:
                    break
                p.setPen(QColor(t["fg"]))
                p.drawText(QRectF(12.0, y, eti - 14.0, 24.0),
                           int(Qt.AlignRight | Qt.AlignVCenter), str(etiqueta))
                largo = max(4.0, (w - x0 - 76.0) * float(valor) / maxv)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(color))
                p.drawRoundedRect(QRectF(x0, y + 5.0, largo, 14.0), 4.0, 4.0)
                p.setPen(QColor(t["fg"]))
                p.drawText(QRectF(x0 + largo + 6.0, y, 70.0, 24.0),
                           int(Qt.AlignLeft | Qt.AlignVCenter),
                           str(valor) + self.sufijo)
                y += 26.0
        finally:
            p.end()


# ------------------------------------------------- Ventana principal

def chip(texto, bg, fg="#ffffff"):
    lbl = QLabel(texto)
    lbl.setStyleSheet("background:%s; color:%s; font-weight:bold; border-radius:11px;"
                      " padding:5px 14px;" % (bg, fg))
    return lbl


# ------------------------------------------------- Dialogo "Acerca de"

class AcercaDialog(QDialog):
    """Quien hizo el programa, versiones y estado de la licencia."""

    def __init__(self, parent=None, db=None, tema="oscuro"):
        super().__init__(parent)
        self.setWindowTitle("Acerca de BDRepairUSB")
        self.setMinimumWidth(540)
        lay = QVBoxLayout(self)

        cab = QHBoxLayout()
        img = QLabel()
        ruta_logo = ruta_icono("logo", 128)
        if ruta_logo:
            pm = QPixmap(ruta_logo)
            img.setPixmap(pm.scaled(96, 96, Qt.KeepAspectRatio,
                                    Qt.SmoothTransformation))
        else:
            img.setFixedSize(96, 96)
        cab.addWidget(img)
        cab.addSpacing(10)
        tit = QLabel(
            "<span style='font-size:18px; font-weight:bold;'>%s</span>"
            "<br><span style='color:%s;'>Controladores, marcas y "
            "proteccion contra escritura de memorias USB</span>"
            % (MARCA, TEMAS.get(tema, TEMAS["oscuro"])["sec"]))
        tit.setTextFormat(Qt.RichText)
        cab.addWidget(tit, 1)
        lay.addLayout(cab)

        est = licencia.estado()
        funciones = ", ".join(licencia.NOMBRE_FUNCION.get(f, f)
                              for f in (est["funciones"] or [])) or "—"
        filas = (
            ("Desarrollado por", "<b>%s</b>" % MARCA),
            ("Copyright", "© %s %s" % (time.strftime("%Y"), MARCA)),
            ("Version", APP_VERSION),
            ("Python", sys.version.split()[0]),
            ("Qt", QT_VERSION_STR),
            ("Base de datos", db.path if db is not None else BASE_DIR),
            ("Licencia", "%s · %s" % (est["motivo"], funciones)),
        )
        form = QFormLayout()
        for etiqueta, valor in filas:
            lbl = QLabel(valor)
            lbl.setTextFormat(Qt.RichText)
            lbl.setWordWrap(True)
            lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            form.addRow(etiqueta, lbl)
        lay.addLayout(form)

        if not est["activa"]:
            try:
                primera = licencia.mensaje_compra("txt").splitlines()[0].strip()
            except IndexError:
                primera = ""
            aviso = ("<span style='color:#b45309;'>%s. %s</span>"
                     % (est["motivo"], primera))
            aviso_lbl = QLabel(aviso)
            aviso_lbl.setWordWrap(True)
            lay.addWidget(aviso_lbl)

        pie = QLabel(MARCA_LARGA + " · software protegido por licencia")
        pie.setStyleSheet("color:%s;" % color_pista())
        pie.setWordWrap(True)
        lay.addWidget(pie)

        botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Help)
        botones.button(QDialogButtonBox.Ok).setText("Cerrar")
        botones.button(QDialogButtonBox.Help).setText("Licencia…")
        botones.accepted.connect(self.accept)
        botones.helpRequested.connect(self._licencia)
        lay.addWidget(botones)

    def _licencia(self):
        dlg = LicenciaDialog(self)
        dlg.exec_()


class AparienciaDialog(QDialog):
    """Ajustes visuales: tema, tamano de letra y densidad de las tablas."""

    def __init__(self, parent=None, tema="oscuro", escala=100,
                 densidad="comoda", idioma_actual="es",
                 al_aplicar=None, al_idioma=None, al_columnas=None,
                 al_reset=None):
        super().__init__(parent)
        self.al_aplicar = al_aplicar
        self.al_idioma = al_idioma
        self.al_columnas = al_columnas
        self.al_reset = al_reset
        self.idioma_actual_str = idioma_actual
        idioma.registrar_cambiador(self._aplicar_idioma_dialogo)
        self.setWindowTitle(idioma.t("btn.apariencia"))
        self.setMinimumWidth(480)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 14)
        lay.setSpacing(10)

        self.cab = QLabel("\U0001f3a8  " + idioma.t("btn.apariencia"))
        self.cab.setStyleSheet("font-size:15px; font-weight:bold;")
        lay.addWidget(self.cab)
        self.nota = QLabel(idioma.t("msg.sin_cambios")) # o texto genérico
        self.nota.setWordWrap(True)
        self.nota.setStyleSheet("color:%s;" % color_pista())
        lay.addWidget(self.nota)

        form = QFormLayout()
        self.lbl_tema = QLabel(idioma.t("pref.tema") + ":")
        self.cb_tema = QComboBox()
        self.cb_tema.addItem(idioma.t("pref.tema_oscuro"), "oscuro")
        self.cb_tema.addItem(idioma.t("pref.tema_claro"), "claro")
        self.cb_tema.setCurrentIndex(1 if tema == "claro" else 0)
        form.addRow(self.lbl_tema, self.cb_tema)

        self.lbl_idioma = QLabel(idioma.t("pref.idioma") + ":")
        self.cb_idioma = QComboBox()
        for codigo, nombre in idioma.IDIOMAS_SOPORTADOS.items():
            self.cb_idioma.addItem(nombre, codigo)
        self.cb_idioma.setCurrentIndex(
            list(idioma.IDIOMAS_SOPORTADOS.keys()).index(idioma_actual)
            if idioma_actual in idioma.IDIOMAS_SOPORTADOS else 0)
        form.addRow(self.lbl_idioma, self.cb_idioma)

        self.lbl_escala = QLabel(idioma.t("pref.escala") + ":")
        self.cb_escala = QComboBox()
        for valor in preferencias.ESCALAS:
            self.cb_escala.addItem("%d %%" % valor, valor)
        self.cb_escala.setCurrentIndex(
            preferencias.ESCALAS.index(preferencias.escalas_cercanas(escala)))
        form.addRow(self.lbl_escala, self.cb_escala)

        self.lbl_densidad = QLabel(idioma.t("pref.densidad") + ":")
        self.cb_densidad = QComboBox()
        self.cb_densidad.addItem(idioma.t("pref.densidad_comoda"), "comoda")
        self.cb_densidad.addItem(idioma.t("pref.densidad_compacta"), "compacta")
        self.cb_densidad.setCurrentIndex(1 if densidad == "compacta" else 0)
        form.addRow(self.lbl_densidad, self.cb_densidad)
        lay.addLayout(form)

        self.pista = QLabel(idioma.t("atajo.ctrl_f"))
        self.pista.setWordWrap(True)
        self.pista.setStyleSheet("color:%s;" % color_pista())
        lay.addWidget(self.pista)

        fila = QHBoxLayout()
        self.b_col = QPushButton(idioma.t("btn.apariencia"))
        self.b_col.clicked.connect(self._columnas)
        fila.addWidget(self.b_col)
        self.b_reset = QPushButton(idioma.t("btn.cerrar"))
        self.b_reset.clicked.connect(self._reset)
        fila.addWidget(self.b_reset)
        fila.addStretch(1)
        self.b_cerrar = QPushButton(idioma.t("btn.cerrar"))
        self.b_cerrar.clicked.connect(self.accept)
        fila.addWidget(self.b_cerrar)
        lay.addLayout(fila)

        for combo in (self.cb_tema, self.cb_escala, self.cb_densidad):
            combo.currentIndexChanged.connect(self._aplicar)
        self.cb_idioma.currentIndexChanged.connect(self._cambio_idioma)

    def _aplicar_idioma_dialogo(self, codigo):
        self.setWindowTitle(idioma.t("btn.apariencia"))
        self.cab.setText("\U0001f3a8  " + idioma.t("btn.apariencia"))
        self.lbl_tema.setText(idioma.t("pref.tema") + ":")
        self.lbl_idioma.setText(idioma.t("pref.idioma") + ":")
        self.lbl_escala.setText(idioma.t("pref.escala") + ":")
        self.lbl_densidad.setText(idioma.t("pref.densidad") + ":")
        self.cb_tema.setItemText(0, idioma.t("pref.tema_oscuro"))
        self.cb_tema.setItemText(1, idioma.t("pref.tema_claro"))
        self.cb_densidad.setItemText(0, idioma.t("pref.densidad_comoda"))
        self.cb_densidad.setItemText(1, idioma.t("pref.densidad_compacta"))
        self.b_cerrar.setText(idioma.t("btn.cerrar"))

    def _cambio_idioma(self, _indice=None):
        codigo = self.cb_idioma.currentData()
        if self.al_idioma:
            self.al_idioma(codigo)

    def _valores(self):
        return (self.cb_tema.currentData(),
                int(self.cb_escala.currentData()),
                self.cb_densidad.currentData(),
                self.cb_idioma.currentData())

    def _aplicar(self, _indice=None):
        if self.al_aplicar:
            self.al_aplicar(*self._valores())

    def _columnas(self):
        if self.al_columnas:
            self.al_columnas()

    def _reset(self):
        if not self.al_reset or not self.al_reset():
            return
        for combo, valor in ((self.cb_tema, "oscuro"),
                             (self.cb_escala, 100),
                             (self.cb_densidad, "comoda"),
                             (self.cb_idioma, "es")):
            indice = combo.findData(valor)
            if indice >= 0:
                combo.setCurrentIndex(indice)


class CasosChatDialog(QDialog):
    """Elige varios casos de la base para adjuntarlos al asistente."""

    MAXIMO = 10

    def __init__(self, parent=None, tema="oscuro", db=None,
                 preseleccion=None):
        super().__init__(parent)
        self.setWindowTitle("Adjuntar casos al asistente")
        self.resize(940, 580)
        self._t = TEMAS.get(tema, TEMAS["oscuro"])
        self._db = db
        self._filas = {}
        self._marcados = set()
        self._aviso = ""
        for r in (preseleccion or []):
            if not r or r.get("id") is None:
                continue
            try:
                rid = int(r["id"])
            except (TypeError, ValueError):
                continue
            self._marcados.add(rid)
            self._filas[rid] = r
        self._construir()
        self._cargar("")

    # ---------- construccion
    def _construir(self):
        t = self._t
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        tit = QLabel("Casos que quieres dar al asistente")
        tit.setStyleSheet("font-size:16px; font-weight:bold;")
        lay.addWidget(tit)
        pista = QLabel(
            "Marca los casos que quieres que tenga en cuenta. Puedes marcar "
            "hasta %d; el asistente los compara y los cita por su numero."
            % self.MAXIMO)
        pista.setWordWrap(True)
        pista.setStyleSheet("color:%s;" % t.get("muted", "#5f7a63"))
        lay.addWidget(pista)

        fila = QHBoxLayout()
        self.txt_buscar = QLineEdit()
        self.txt_buscar.setPlaceholderText(
            "Buscar: marca, controlador, Part-Number, Flash ID, "
            "herramienta...")
        self.txt_buscar.textChanged.connect(self._cargar)
        fila.addWidget(self.txt_buscar, 1)
        b_ver = QPushButton("  Marcar visibles")
        b_ver.clicked.connect(lambda: self._marcar_visibles(True))
        fila.addWidget(b_ver)
        b_quitar = QPushButton("  Quitar marcas")
        b_quitar.clicked.connect(lambda: self._marcar_visibles(False))
        fila.addWidget(b_quitar)
        lay.addLayout(fila)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["", "ID", "Marca", "Capacidad", "Controller N\u00ba", "Flash ID",
             "Herramienta", "Estado"])
        cab = self.table.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.Interactive)
        cab.setStretchLastSection(True)
        for i, ancho in enumerate((30, 46, 130, 90, 150, 160, 190, 100)):
            self.table.setColumnWidth(i, ancho)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setWordWrap(False)
        self.table.itemChanged.connect(self._cambio)
        self.table.cellClicked.connect(self._clic)
        lay.addWidget(self.table, 1)

        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        self.lbl.setStyleSheet("color:%s;" % t.get("muted", "#5f7a63"))
        lay.addWidget(self.lbl)

        pie = QHBoxLayout()
        pie.addStretch(1)
        self.botones = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.botones.button(QDialogButtonBox.Ok).setText("Adjuntar")
        self.botones.accepted.connect(self._aceptar)
        self.botones.rejected.connect(self.reject)
        pie.addWidget(self.botones)
        lay.addLayout(pie)

    # ---------- datos
    def _cargar(self, texto=""):
        """Rellena la tabla con los casos que coinciden con la busqueda."""
        if self._db is None:
            filas = []
        else:
            try:
                filas = self._db.search(texto=(texto or "").strip(),
                                        limite=1000)
            except Exception:
                filas = []
        self.table.blockSignals(True)
        try:
            self.table.setRowCount(len(filas))
            for i, r in enumerate(filas):
                rid = r.get("id")
                try:
                    rid = int(rid) if rid is not None else None
                except (TypeError, ValueError):
                    rid = None
                if rid is not None:
                    self._filas[rid] = r
                chk = QTableWidgetItem("")
                chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
                chk.setData(Qt.UserRole, rid)
                chk.setCheckState(
                    Qt.Checked if rid in self._marcados else Qt.Unchecked)
                self.table.setItem(i, 0, chk)
                valores = ("" if rid is None else str(rid),
                           r.get("marca") or "", r.get("capacidad") or "",
                           r.get("controller_number") or "",
                           r.get("flash_id_code") or "",
                           r.get("herramienta") or "", r.get("estado") or "")
                for j, valor in enumerate(valores, 1):
                    self.table.setItem(i, j, QTableWidgetItem(str(valor)))
        finally:
            self.table.blockSignals(False)
        self._actualizar()

    def _cambio(self, item):
        if item is None or item.column() != 0:
            return
        rid = item.data(Qt.UserRole)
        if rid is None:
            return
        rid = int(rid)
        if item.checkState() == Qt.Checked:
            if rid not in self._marcados and len(self._marcados) >= self.MAXIMO:
                self.table.blockSignals(True)
                item.setCheckState(Qt.Unchecked)
                self.table.blockSignals(False)
                self._aviso = "Maximo %d casos por pregunta." % self.MAXIMO
            else:
                self._marcados.add(rid)
                self._aviso = ""
        else:
            self._marcados.discard(rid)
            self._aviso = ""
        self._actualizar()

    def _clic(self, fila, columna):
        """Un clic en cualquier celda de la fila marca o desmarca el caso."""
        if columna == 0:
            return      # la casilla ya cambia sola
        item = self.table.item(fila, 0)
        if item is None:
            return
        item.setCheckState(Qt.Unchecked if item.checkState() == Qt.Checked
                           else Qt.Checked)

    def _marcar_visibles(self, marcar):
        self.table.blockSignals(True)
        try:
            for fila in range(self.table.rowCount()):
                item = self.table.item(fila, 0)
                if item is None or item.data(Qt.UserRole) is None:
                    continue
                if marcar:
                    if len(self._marcados) >= self.MAXIMO:
                        self._aviso = "Maximo %d casos por pregunta." % self.MAXIMO
                        break
                    item.setCheckState(Qt.Checked)
                    self._marcados.add(int(item.data(Qt.UserRole)))
                else:
                    item.setCheckState(Qt.Unchecked)
        finally:
            self.table.blockSignals(False)
        if not marcar:
            self._marcados.clear()
            self._aviso = ""
        self._actualizar()

    def _actualizar(self):
        n = len(self._marcados)
        texto = "%d de %d casos marcados" % (n, self.MAXIMO)
        if self._aviso:
            texto += "  ·  " + self._aviso
        self.lbl.setText(texto)
        boton = self.botones.button(QDialogButtonBox.Ok)
        boton.setText("Adjuntar %d caso%s" % (n, "" if n == 1 else "s")
                      if n else "Adjuntar")
        boton.setEnabled(n > 0)

    def _aceptar(self):
        if not self._marcados:
            return
        self.accept()

    def seleccionados(self):
        """Casos marcados, ordenados por id, con todos sus datos."""
        return [self._filas[rid] for rid in sorted(self._marcados)
                if rid in self._filas]


class MainWindow(QMainWindow):
    SUGERENCIAS = (
        "Mi USB no deja escribir: que reviso primero?",
        "Tengo un PS2251-07 con escritura protegida: que herramienta uso?",
        "Que casos parecidos tengo guardados?",
    )

    def __init__(self, db, tema="oscuro"):
        super().__init__()
        self.db = db
        self.rows = []
        self.pref = preferencias.cargar()
        self.tema = tema
        TEMA_ACTUAL[0] = self.tema
        self.escala = self.pref["escala"]
        self.densidad = self.pref["densidad"]
        self.idioma = self.pref.get("idioma", "es")
        idioma.establecer_idioma(self.idioma, guardar=False)
        idioma.registrar_cambiador(self._aplicar_idioma)
        self.orden_col = None
        self.orden_dir = 1
        self.setWindowTitle("BDRepairUSB - Controladores, marcas y proteccion "
                            "contra escritura - " + MARCA)
        self.resize(1280, 800)
        self.setMinimumSize(980, 620)
        # icono de la barra de titulo (logo de Yasoft recoloreado)
        ico_tit = icono("logo", 48)
        if ico_tit.isNull():
            _ruta_ico = os.path.join(BASE_DIR, "BDRepairUSB.ico")
            ico_tit = QIcon(_ruta_ico) if os.path.exists(_ruta_ico) else QIcon()
        self.setWindowIcon(ico_tit)

        # ---------- barra de menus + botones principales
        tb = QToolBar("Acciones")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        tb.setIconSize(QSize(16, 16))
        self.addToolBar(tb)

        for nombre in ("buscar", "limpiar", "add", "edit", "import", "flash",
                       "copiar", "export", "xlsx", "pdf", "bd", "lic",
                       "acerca", "apariencia"):
            setattr(self, "btn_" + nombre, QToolButton(self))
        self.btn_add.setObjectName("okTool")
        self.btn_buscar.setObjectName("accentTool")
        self._acciones = {}

        def _preparar(btn, texto, ico, consejo=""):
            btn.setText(texto)
            btn.setIcon(icono(ico, 16))
            btn.setIconSize(QSize(16, 16))
            btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            if consejo:
                btn.setToolTip(consejo)
            return btn

        # 5 accesos a la vista, sempre con su texto (nada se corta a 980)
        for btn, texto, ico, slot, consejo in (
            (self.btn_buscar, self.t("btn.buscar"), "buscar", self.buscar,
             self.t("atajo.ctrl_f")),
            (self.btn_add, self.t("btn.nuevo_caso"), "agregar", self.agregar,
             self.t("atajo.ctrl_n")),
            (self.btn_edit, self.t("btn.editar"), "editar", self.editar,
             "Editar caso (F2)"),
            (self.btn_import, self.t("btn.importar"), "importar",
             self.importar_txt, "Importar TXT (Ctrl+I)"),
            (self.btn_export, self.t("btn.exportar"), "csv", self.exportar,
             "Exportar CSV (Ctrl+E)"),
        ):
            _preparar(btn, texto, ico, consejo)
            btn.clicked.connect(slot)
            tb.addWidget(btn)

        self._construir_menus()

        # ---------- pestañas
        self.tab_marcas = QTableWidget()
        self.tab_herr = QTableWidget()
        self.tab_clientes = QTableWidget()
        self.tabs = QTabWidget()
        self.tabs.tabBar().hide()

        # rail lateral con iconos + area de pestañas
        central = QWidget()
        cl = QHBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        rail = QWidget()
        rail.setObjectName("rail")
        rl = QVBoxLayout(rail)
        rl.setContentsMargins(10, 16, 10, 14)
        rl.setSpacing(5)
        rail.setFixedWidth(212)
        cab = QLabel(MARCA)
        cab.setWordWrap(True)
        cab.setStyleSheet("background:transparent; color:#ffffff; font-size:13px;"
                          " font-weight:bold; padding:2px 6px 12px 6px;")
        rl.addWidget(cab)

        # secciones del rail: encabezado encima de la primera de cada bloque
        SECCIONES_RAIL = {"soluciones": "TRABAJO",
                          "marcas": "CATÁLOGO",
                          "tips": "ANÁLISIS",
                          "flash": "ASISTENTE"}

        contenidos = (
            ("soluciones", self.t("tab.soluciones"), self._tab_soluciones()),
            ("clientes", self.t("tab.clientes"), self._tab_clientes()),
            ("marcas", self.t("tab.herramientas"), self._tab_lista(
                self.tab_marcas,
                [self.t("tab.marca"), self.t("tab.pais"), self.t("tab.sitio"), self.t("tab.confiabilidad")])),
            ("herramientas", self.t("tab.herramientas"), self._tab_herramientas()),
            ("tips", self.t("tab.tips"), self._tab_tips()),
            ("estadisticas", self.t("tab.estadisticas"), self._tab_estadisticas()),
            ("flash", self.t("tab.asistente"), self._tab_asistente()),
        )
        self._botones_rail = []
        self._idx_tabs = {}
        self._chaves_rail = {}
        for ico, texto, widget in contenidos:
            seccion = SECCIONES_RAIL.get(ico)
            if seccion:
                if self._botones_rail:
                    rl.addSpacing(8)
                lab = QLabel(seccion)
                lab.setStyleSheet("background:transparent; color:#7fbf92;"
                                  " font-size:10px; font-weight:bold;"
                                  " letter-spacing:1px; padding:2px 8px 0 8px;")
                rl.addWidget(lab)
            idx = self.tabs.addTab(widget, texto)
            self._idx_tabs[ico] = idx
            self._chaves_rail[ico] = texto  # texto já traduzido; chave armazenada abaixo
            b = QPushButton("  " + texto)
            b.setCheckable(True)
            b.setObjectName("rail")
            b.setProperty("rail_ico", ico)
            b.setIcon(icono(ico, 48))
            b.setIconSize(QSize(26, 26))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _v, i=idx: self.tabs.setCurrentIndex(i))
            rl.addWidget(b)
            self._botones_rail.append(b)
        rl.addStretch(1)
        cl.addWidget(rail)
        cl.addWidget(self.tabs, 1)
        self.setCentralWidget(central)
        self.tabs.currentChanged.connect(self._sincronizar_rail)
        self._sincronizar_rail(self.tabs.currentIndex())

        self.status = QStatusBar()
        self.setStatusBar(self.status)

        self.btn_copiar.setEnabled(False)
        self._accion_copiar.setEnabled(False)
        self.btn_edit.setEnabled(False)
        for cb in (self.cb_marca, self.cb_ctrl, self.cb_cap, self.cb_herr,
                   self.cb_part, self.cb_flash):
            cb.currentTextChanged.connect(self.buscar)
        self.cb_estado.currentTextChanged.connect(self.buscar)
        self.txt.textChanged.connect(self.buscar)

        self.cargar_filtros()
        self.cargar_tablas_aux()
        self.cargar_estadisticas()
        self.buscar()
        self.actualizar_resumen()
        aviso = "  Listo. Escribe un filtro y pulsa Buscar (o Enter)."
        if os.path.exists(_ruta_datos_bin()):
            aviso += "  |  AVISO: antes de cambiar datos se pedirá respaldo de datos.bin."
        self.status.showMessage(aviso, 12000)

        # atajos de zoom (se guardan para que no los recoja el recolector)
        self._atajos = []
        for secuencia, paso in (("Ctrl++", 10), ("Ctrl+=", 10),
                                ("Ctrl+-", -10)):
            atajo = QShortcut(QKeySequence(secuencia), self)
            atajo.activated.connect(
                lambda p=paso: self.aplicar_escala(self.escala + p))
            self._atajos.append(atajo)
        atajo = QShortcut(QKeySequence("Ctrl+0"), self)
        atajo.activated.connect(lambda: self.aplicar_escala(100))
        self._atajos.append(atajo)

        self._aplicar_preferencias()

    def mostrar_tour(self):
        """Pantalla de bienvenida para usuarios nuevos (solo primera vez)."""
        dlg = QDialog(self)
        dlg.setWindowTitle(self.t("tour.titulo"))
        dlg.setMinimumWidth(600)
        dlg.setMinimumHeight(420)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(24, 24, 24, 20)
        lay.setSpacing(16)

        # Pasos del tour asistido
        pasos_tour = [
            (self.t("tour.paso1.titulo"), self.t("tour.paso1.texto")),
            (self.t("tour.paso2.titulo"), self.t("tour.paso2.texto")),
            (self.t("tour.paso3.titulo"), self.t("tour.paso3.texto")),
            (self.t("tour.paso4.titulo"), self.t("tour.paso4.texto")),
            (self.t("tour.paso5.titulo"), self.t("tour.paso5.texto")),
        ]
        total = len(pasos_tour)

        # Índice del paso actual (mutable para los callbacks)
        estado = {"i": 0}

        cab = QLabel()
        cab.setStyleSheet("font-size:17px; font-weight:bold;")
        lay.addWidget(cab)

        lbl_num = QLabel()
        lbl_num.setStyleSheet("color:#10b981; font-weight:bold;")
        lay.addWidget(lbl_num)

        txt = QLabel()
        txt.setWordWrap(True)
        txt.setStyleSheet("color:#64748b; font-size:13px; line-height:1.5;")
        lay.addWidget(txt)

        lay.addStretch(1)

        def refrescar():
            titu, cuerpo = pasos_tour[estado["i"]]
            cab.setText(titu)
            lbl_num.setText("Paso %d de %d" % (estado["i"] + 1, total))
            txt.setText(cuerpo)
            b_ant.setEnabled(estado["i"] > 0)
            b_sig.setText(self.t("btn.cerrar") if estado["i"] == total - 1
                          else self.t("tour.siguiente"))

        def siguiente():
            if estado["i"] < total - 1:
                estado["i"] += 1
                refrescar()
            else:
                dlg.accept()

        def anterior():
            if estado["i"] > 0:
                estado["i"] -= 1
                refrescar()

        btns = QHBoxLayout()
        b_ant = QPushButton(self.t("tour.anterior"))
        b_ant.clicked.connect(anterior)
        b_ant.setEnabled(False)
        btns.addWidget(b_ant)
        btns.addStretch(1)
        b_sig = QPushButton()
        b_sig.setDefault(True)
        b_sig.clicked.connect(siguiente)
        btns.addWidget(b_sig)
        lay.addLayout(btns)

        refrescar()
        dlg.exec_()

    # ---------- idioma: reetiquetar UI ao vivo
    def _aplicar_idioma(self, codigo):
        """Reetiqueta toda a interface quando o idioma muda."""
        self.idioma = codigo
        try:
            from nucleo import MARCA
        except Exception:
            MARCA = "Yasoft"
        self.setWindowTitle(
            t("app.titulo") + " - " + MARCA)
        # toolbar
        if hasattr(self, "btn_buscar"):
            self.btn_buscar.setText(t("btn.buscar"))
            self.btn_buscar.setToolTip(t("atajo.ctrl_f"))
        if hasattr(self, "btn_add"):
            self.btn_add.setText(t("btn.nuevo_caso"))
            self.btn_add.setToolTip(t("atajo.ctrl_n"))
        if hasattr(self, "btn_edit"):
            self.btn_edit.setText(t("btn.editar"))
            self.btn_edit.setToolTip(t("atajo.f2") if False else "Editar caso (F2)")
        if hasattr(self, "btn_import"):
            self.btn_import.setText(t("btn.importar"))
            self.btn_import.setToolTip(t("btn.importar") + " (Ctrl+I)")
        if hasattr(self, "btn_export"):
            self.btn_export.setText(t("btn.exportar"))
            self.btn_export.setToolTip(t("btn.exportar") + " (Ctrl+E)")
        # menus
        self._construir_menus()
        # aviso de respaldo
        if hasattr(self, "lbl_aviso"):
            self.lbl_aviso.setText(t("msg.respaldo_obligatorio"))
        # reetiquetar abas do rail se existirem
        if hasattr(self, "_botones_rail"):
            mapa_chaves = {
                "soluciones": "tab.soluciones",
                "clientes": "tab.clientes",
                "marcas": "tab.herramientas",
                "herramientas": "tab.herramientas",
                "tips": "tab.tips",
                "estadisticas": "tab.estadisticas",
                "flash": "tab.asistente",
            }
            for b in self._botones_rail:
                ico = b.property("rail_ico")
                chave = mapa_chaves.get(ico) if ico else None
                if chave:
                    b.setText("  " + self.t(clave))
        # notificar telas abertas
        for dlg in getattr(self, "_abertos", []):
            try:
                dlg._aplicar_idioma(codigo)
            except Exception:
                pass
        self._aplicar_preferencias()

    def t(self, chave, **kwargs):
        return idioma.t(chave, **kwargs)

    # ---------- construir UI
    def _tab_soluciones(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setSpacing(10)
        lay.setContentsMargins(12, 12, 12, 12)

        # banner con resumen
        banner = QFrame()
        banner.setObjectName("banner")
        bl = QHBoxLayout(banner)
        bl.setContentsMargins(18, 12, 18, 12)
        textos = QVBoxLayout()
        tit = QLabel("\U0001f527  Soluciones por controlador")
        tit.setStyleSheet("background:transparent; color:#ffffff;"
                          " font-size:22px; font-weight:bold;")
        sub = QLabel("Controladores \u2022 Marcas comerciales \u2022 "
                     "Proteccion contra escritura")
        sub.setStyleSheet("background:transparent; color:#a9d9b6; font-size:12px;")
        textos.addWidget(tit)
        textos.addWidget(sub)
        bl.addLayout(textos)
        bl.addStretch(1)
        self.chips = {}
        for key, bg, prefijo in (("total", "#1f6feb", "\U0001f4e6"),
                                 ("reparado", "#16a34a", "\u2713"),
                                 ("no_reparado", "#dc2626", "\u2717"),
                                 ("en_proceso", "#d97706", "\u2026")):
            lbl = chip(prefijo + " \u2026", bg)
            lbl.setMinimumWidth(120)
            lbl.setAlignment(Qt.AlignCenter)
            self.chips[key] = lbl
            bl.addWidget(lbl)
        lay.addWidget(banner)

        # filtros: los cuatro principales a la vista, el resto plegado
        box = QGroupBox("\U0001f50d  Filtros de busqueda")
        caja = QVBoxLayout(box)
        caja.setSpacing(6)
        cab_f = QHBoxLayout()
        self.b_filtros = QToolButton()
        self.b_filtros.setText("Mas filtros")
        self.b_filtros.setCheckable(True)
        self.b_filtros.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.b_filtros.setIcon(icono("buscar", 24))
        self.b_filtros.setIconSize(QSize(16, 16))
        self.b_filtros.setToolTip(
            "Marca, controlador, capacidad y herramienta")
        self.b_filtros.toggled.connect(self._alternar_filtros)
        cab_f.addWidget(self.b_filtros)
        cab_f.addStretch(1)
        self.lbl_res = QLabel("")
        self.lbl_res.setStyleSheet(
            "color:%s;" % TEMAS[self.tema].get("muted", "#5f7a63"))
        cab_f.addWidget(self.lbl_res)
        caja.addLayout(cab_f)
        grid = QGridLayout()
        grid.setVerticalSpacing(8)
        caja.addLayout(grid)
        self.cb_marca = QComboBox(); self.cb_marca.setEditable(True)
        self.cb_marca.setMinimumWidth(150)
        self.cb_ctrl = QComboBox(); self.cb_ctrl.setEditable(True)
        self.cb_ctrl.setMinimumWidth(140)
        self.cb_cap = QComboBox(); self.cb_cap.setEditable(True)
        self.cb_cap.setMinimumWidth(90)
        self.cb_herr = QComboBox(); self.cb_herr.setEditable(True)
        self.cb_herr.setMinimumWidth(150)
        self.cb_part = QComboBox(); self.cb_part.setEditable(True)
        self.cb_part.setMinimumWidth(150)
        self.cb_part.setPlaceholderText("PS2251-07")
        self.cb_part.setToolTip("Controller Part-Number. Coincidencia parcial: "
                                "2251 encuentra PS2251-07.")
        self.cb_flash = QComboBox(); self.cb_flash.setEditable(True)
        self.cb_flash.setMinimumWidth(150)
        self.cb_flash.setPlaceholderText("45DE9493 7657")
        self.cb_flash.setToolTip("Flash ID code. Coincidencia parcial: "
                                 "45DE9493 encuentra 45DE9493 7657.")
        self.cb_estado = QComboBox()
        self.cb_estado.addItems(["", "Reparado", "En proceso", "No reparado"])
        self.cb_estado.setMinimumWidth(110)
        self.cb_limite = QComboBox()
        self.cb_limite.addItems(["100", "250", "500", "1000", "Todas"])
        self.cb_limite.setCurrentText("500")
        self.cb_limite.setMinimumWidth(80)

        avanzados = [("Marca:", self.cb_marca),
                     ("Controlador:", self.cb_ctrl),
                     ("Capacidad:", self.cb_cap),
                     ("Herramienta:", self.cb_herr)]
        principales = [("Part-Number:", self.cb_part),
                       ("Flash ID:", self.cb_flash),
                       ("Estado:", self.cb_estado),
                       ("Limite:", self.cb_limite)]
        self._filtros_avanzados = []
        for fila, grupo in enumerate((avanzados, principales)):
            for col, (txt, w) in enumerate(grupo):
                lab = QLabel(txt)
                lab.setStyleSheet("font-weight:bold;")
                grid.addWidget(lab, fila * 2, col * 2)
                grid.addWidget(w, fila * 2 + 1, col * 2)
                if fila == 0:
                    self._filtros_avanzados.extend([lab, w])
        self._alternar_filtros(False)
        lay.addWidget(box)

        self.txt = QLineEdit()
        self.txt.setPlaceholderText("\u2328  Texto libre: chip, flash IDE name, "
                                    "observaciones, herramienta\u2026  (Enter para buscar)")
        self.txt.returnPressed.connect(self.buscar)
        lay.addWidget(self.txt)

        # tabla + detalle
        self.split = QSplitter(Qt.Vertical)
        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels([c[1] for c in COLS])
        head = self.table.horizontalHeader()
        head.setSectionResizeMode(QHeaderView.Interactive)
        head.setStretchLastSection(True)
        head.setHighlightSections(False)
        for i, (_, _, ancho) in enumerate(COLS):
            self.table.setColumnWidth(i, ancho)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setWordWrap(False)
        self.table.setSortingEnabled(False)
        self.table.itemSelectionChanged.connect(self.seleccion_cambio)
        self.table.itemDoubleClicked.connect(lambda _it: self.editar())
        head.sectionClicked.connect(self.ordenar)
        self.split.addWidget(self.table)

        det = QWidget()
        dl = QVBoxLayout(det)
        dl.setContentsMargins(0, 4, 0, 0)
        dl.setSpacing(4)
        barra_det = QHBoxLayout()
        et = QLabel("\U0001f4cb  Ficha del caso + tip de proteccion contra escritura")
        et.setStyleSheet("font-weight:bold; font-size:14px;")
        barra_det.addWidget(et)
        barra_det.addStretch(1)
        b_copy = QPushButton("\U0001f4cb  Copiar")
        b_copy.clicked.connect(self.copiar_ficha)
        barra_det.addWidget(b_copy)
        b_adj = QPushButton("  Adjuntar al asistente")
        b_adj.setIcon(icono("flash", 24))
        b_adj.setToolTip("Lleva este caso al asistente IA")
        b_adj.clicked.connect(self.adjuntar_al_asistente)
        barra_det.addWidget(b_adj)
        b_tips = QPushButton("  Ver tips")
        b_tips.setIcon(icono("tips", 24))
        b_tips.clicked.connect(
            lambda: self.tabs.setCurrentIndex(self._idx_tabs.get("tips", 4)))
        barra_det.addWidget(b_tips)
        dl.addLayout(barra_det)
        self.detail = QTextEdit()
        self.detail.setReadOnly(True)
        dl.addWidget(self.detail, 1)
        self.split.addWidget(det)
        self.split.setSizes([440, 280])
        lay.addWidget(self.split, 1)
        return tab

    def _tab_lista(self, tabla, cabeceras):
        tabla.setColumnCount(len(cabeceras))
        tabla.setHorizontalHeaderLabels(cabeceras)
        tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tabla.verticalHeader().setVisible(False)
        tabla.setAlternatingRowColors(True)
        tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
        tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tabla.setWordWrap(True)
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.addWidget(tabla)
        return w

    def _tab_herramientas(self):
        """Listado CRUD de herramientas USB y microSD."""
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        titulo = QLabel("\U0001f6e0  Herramientas USB y MicroSD")
        titulo.setStyleSheet("font-size:18px; font-weight:bold;")
        lay.addWidget(titulo)
        pista = QLabel("MPTools, utilidades de diagnostico y de gestion. En el "
                       "menu Ayuda puedes comprobar sus versiones contra la web "
                       "y agregar las que falten.")
        pista.setWordWrap(True)
        pista.setStyleSheet("color:%s;" % TEMAS[self.tema].get("muted", "#5f7a63"))
        lay.addWidget(pista)

        barra = QHBoxLayout()
        self.b_herr_add = QPushButton("  Agregar")
        self.b_herr_add.setIcon(icono("agregar", 24))
        self.b_herr_add.clicked.connect(self.herr_agregar)
        self.b_herr_edit = QPushButton("  Editar")
        self.b_herr_edit.setIcon(icono("editar", 24))
        self.b_herr_edit.clicked.connect(self.herr_editar)
        self.b_herr_del = QPushButton("  Borrar")
        self.b_herr_del.clicked.connect(self.herr_borrar)
        for b in (self.b_herr_add, self.b_herr_edit, self.b_herr_del):
            barra.addWidget(b)
        barra.addStretch(1)
        barra.addWidget(QLabel("Buscar:"))
        self.txt_herr = QLineEdit()
        self.txt_herr.setPlaceholderText("nombre, version, categoria, SO...")
        self.txt_herr.setMaximumWidth(320)
        self.txt_herr.textChanged.connect(self.pintar_herr)
        barra.addWidget(self.txt_herr)
        lay.addLayout(barra)

        self.tab_herr.setColumnCount(6)
        self.tab_herr.setHorizontalHeaderLabels(
            ["Herramienta", "Version", "Categoria", "Descripcion", "SO", "Web"])
        cab = self.tab_herr.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.Interactive)
        cab.setStretchLastSection(True)
        for i, ancho in enumerate((220, 90, 110, 420, 90, 170)):
            self.tab_herr.setColumnWidth(i, ancho)
        self.tab_herr.verticalHeader().setVisible(False)
        self.tab_herr.setAlternatingRowColors(True)
        self.tab_herr.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tab_herr.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tab_herr.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tab_herr.setWordWrap(False)
        self.tab_herr.itemDoubleClicked.connect(
            lambda _it: self.herr_editar())
        self._herr_ids = []
        self._herr_filas = []
        lay.addWidget(self.tab_herr, 1)

        nota = QLabel("El doble clic edita la herramienta seleccionada. "
                      "La categoria y la web sirven para agruparlas y para "
                      "comprobar sus versiones.")
        nota.setWordWrap(True)
        nota.setStyleSheet("color:%s;" % color_pista())
        lay.addWidget(nota)
        return w

    def herr_ids(self):
        """Ids de las filas del listado de herramientas (según el filtro)."""
        return list(getattr(self, "_herr_ids", []))

    def pintar_herr(self, _txt=None):
        """Repinta la tabla de herramientas aplicando el filtro de busqueda."""
        texto = ""
        if getattr(self, "txt_herr", None) is not None:
            texto = self.txt_herr.text().strip().lower()
        filas = getattr(self, "_herr_filas", [])
        visibles = []
        for r in filas:
            blob = " ".join(str(r.get(k) or "") for k in
                            ("nombre", "version", "categoria",
                             "descripcion", "sistema_operativo", "url"))
            if texto and texto not in blob.lower():
                continue
            visibles.append(r)
        self.tab_herr.setRowCount(len(visibles))
        self._herr_ids = [r["id"] for r in visibles]
        for i, r in enumerate(visibles):
            self._llenar_fila(self.tab_herr, i, [
                r["nombre"], r.get("version") or "",
                r.get("categoria") or "", r.get("descripcion") or "",
                r.get("sistema_operativo") or "", r.get("url") or ""])

    def _herr_fila_actual(self):
        fila = self.tab_herr.currentRow()
        if fila < 0 or fila >= len(self._herr_ids):
            return None
        return self._herr_ids[fila]

    def herr_agregar(self):
        dlg = HerrDialog(self)
        if dlg.exec_() != QDialog.Accepted:
            return
        if not respaldar_datos_bin(self):
            return
        try:
            self.db.add_herramienta(dlg.data())
        except Exception as exc:
            QMessageBox.critical(self, "Herramienta", str(exc))
            return
        self.cargar_tablas_aux()
        QMessageBox.information(self, "Herramienta",
                                "Herramienta agregada a la base de datos.")

    def herr_editar(self):
        rid = self._herr_fila_actual()
        if rid is None:
            QMessageBox.information(
                self, "Sin seleccion",
                "Selecciona primero una herramienta de la lista.")
            return
        fila = next((r for r in self._herr_filas if r["id"] == rid), None)
        if fila is None:
            return
        dlg = HerrDialog(self, fila)
        if dlg.exec_() != QDialog.Accepted:
            return
        if not respaldar_datos_bin(self):
            return
        try:
            self.db.upd_herramienta(rid, dlg.data())
        except Exception as exc:
            QMessageBox.critical(self, "Herramienta", str(exc))
            return
        self.cargar_tablas_aux()

    def herr_borrar(self):
        rid = self._herr_fila_actual()
        if rid is None:
            QMessageBox.information(
                self, "Sin seleccion",
                "Selecciona primero una herramienta de la lista.")
            return
        fila = next((r for r in self._herr_filas if r["id"] == rid), None)
        nombre = fila["nombre"] if fila else ""
        resp = QMessageBox.question(
            self, "Borrar herramienta",
            "¿Borrar «%s» de la base de datos?\n\nLos casos guardados no "
            "se modifican: solo desaparece el listado de herramientas."
            % nombre,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if resp != QMessageBox.Yes:
            return
        if not respaldar_datos_bin(self):
            return
        self.db.del_herramienta(rid)
        self.cargar_tablas_aux()

    def _tab_asistente(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        cab = QHBoxLayout()
        tit = QLabel("Asistente de reparacion: USB, microSD, SSD, M.2 y HDD")
        tit.setStyleSheet("font-size:15px; font-weight:bold;")
        cab.addWidget(tit)
        cab.addStretch(1)
        b_adj = QPushButton("  Adjuntar casos")
        b_adj.setIcon(icono("agregar", 24))
        b_adj.setToolTip("Elige uno o varios casos de la base de datos")
        b_adj.clicked.connect(self.elegir_casos_chat)
        cab.addWidget(b_adj)
        self.b_adj = b_adj
        b_cfg = QPushButton("  Configurar")
        b_cfg.setIcon(icono("licencia", 24))
        b_cfg.clicked.connect(self.configurar_asistente)
        cab.addWidget(b_cfg)
        b_clr = QPushButton("  Limpiar")
        b_clr.setIcon(icono("limpiar", 24))
        b_clr.clicked.connect(self.limpiar_chat)
        cab.addWidget(b_clr)
        lay.addLayout(cab)

        fila_mod = QHBoxLayout()
        fila_mod.addWidget(QLabel("Modelo:"))
        self.cb_modelo_chat = QComboBox()
        self.cb_modelo_chat.setMinimumWidth(280)
        self.cb_modelo_chat.setEditable(False)
        self.cb_modelo_chat.currentIndexChanged.connect(
            self._elegir_modelo_chat)
        fila_mod.addWidget(self.cb_modelo_chat, 1)
        b_rec = QPushButton("  Recargar lista")
        b_rec.setIcon(icono("buscar", 24))
        b_rec.clicked.connect(self.recargar_modelos_chat)
        fila_mod.addWidget(b_rec)
        lay.addLayout(fila_mod)
        self._cargar_modelo_chat()

        self.lbl_estado_ia = QLabel()
        lay.addWidget(self.lbl_estado_ia)
        self._pintar_estado_ia()

        nota = QLabel(
            "Responde con <b>tu propia clave de IA</b> y con los datos reales "
            "de tu base de datos (casos, familias de controladores y "
            "herramientas). Requiere licencia. No inventa versiones: si algo "
            "esta sin confirmar lo dira «por verificar».")
        nota.setWordWrap(True)
        self.nota_chat = nota
        self._pintar_nota_chat()
        lay.addWidget(nota)

        self.chat = QTextBrowser()
        self.chat.setOpenExternalLinks(False)
        self.chat.anchorClicked.connect(self._clic_chat)
        self.chat.setMinimumHeight(240)
        self._chat = []
        self._chat_extra = None
        self._adjuntos = []
        self._razon_visible = set()
        self._proceso_chat = None
        self._cancelacion = None
        self._ultimo_envio = None
        self.pintar_chat()
        lay.addWidget(self.chat, 1)

        self.lbl_proceso = QLabel("")
        self.lbl_proceso.setWordWrap(True)
        lay.addWidget(self.lbl_proceso)
        self.lbl_proceso.hide()

        # etiquetas de los casos adjuntos (quitables una a una)
        self.fila_adjuntos = QWidget()
        self._lay_adjuntos = QHBoxLayout(self.fila_adjuntos)
        self._lay_adjuntos.setContentsMargins(0, 0, 0, 0)
        self._lay_adjuntos.setSpacing(6)
        lay.addWidget(self.fila_adjuntos)
        self.fila_adjuntos.hide()

        fila = QHBoxLayout()
        self.txt_chat = QPlainTextEdit()
        self.txt_chat.setPlaceholderText(
            "Escribe tu pregunta sobre memorias, controladores o herramientas...")
        self.txt_chat.setFixedHeight(88)
        self._pintar_caja_chat()
        fila.addWidget(self.txt_chat, 1)
        b_send = QPushButton("  Enviar")
        b_send.setIcon(icono("flash", 24))
        b_send.clicked.connect(self.enviar_chat)
        self.b_send = b_send
        fila.addWidget(b_send)
        self.b_detener = QPushButton("  Detener")
        self.b_detener.setIcon(icono("limpiar", 24))
        self.b_detener.clicked.connect(self.detener_chat)
        fila.addWidget(self.b_detener)
        self.b_detener.hide()
        self.b_reintentar = QPushButton("  Reintentar")
        self.b_reintentar.setIcon(icono("buscar", 24))
        self.b_reintentar.clicked.connect(self.reintentar_chat)
        fila.addWidget(self.b_reintentar)
        self.b_reintentar.hide()
        lay.addLayout(fila)
        return w

    # ---------- chat
    def _pintar_nota_chat(self):
        if hasattr(self, "nota_chat"):
            self.nota_chat.setStyleSheet(
                "color:%s;" % TEMAS[self.tema]["sec"])

    def _pintar_caja_chat(self):
        if hasattr(self, "txt_chat"):
            pal = self.txt_chat.palette()
            pal.setColor(QPalette.PlaceholderText,
                         QColor(TEMAS[self.tema]["placeholder"]))
            self.txt_chat.setPalette(pal)

    def pintar_chat(self):
        t = TEMAS[self.tema]
        e = html.escape
        if not getattr(self, "_chat", None):
            enlaces = "".join(
                '<a href="sug:%d" style="color:%s; text-decoration:none;">'
                "\u25b8 %s</a><br/>" % (i, t.get("accent", "#2f9e54"), e(s))
                for i, s in enumerate(self.SUGERENCIAS))
            cuerpo = (
                '<div style="padding:18px 18px 0 18px; color:%s; '
                'line-height:1.5;">'
                "<b>Asistente de reparacion.</b><br/><br/>"
                "Pregunta lo que necesites sobre memorias <b>USB, microSD, "
                "SSD, SSD M.2 y HDD</b>: controladores, herramientas, tips de "
                "escritura protegida y casos parecidos a los tuyos.</div>"
                '<div style="padding:12px 18px 0 18px; color:%s;">'
                "<b>Prueba con:</b></div>"
                '<div style="padding:2px 18px 0 18px; line-height:1.9;">%s</div>'
                '<div style="padding:12px 18px 18px 18px; color:%s; '
                'line-height:1.5;">'
                "La primera vez pulsa <b>Configurar</b> para poner tu clave de "
                "IA y elegir el modelo, y ten la <b>licencia</b> activada. "
                "Con <b>Adjuntar casos</b> puedes darle hasta 10 casos a la "
                "vez.</div>"
                % (t["fg"], t["sec"], enlaces, t["sec"]))
            self.chat.setHtml(doc_html(t, cuerpo))
            return
        claro = self.tema != "oscuro"
        visibles = getattr(self, "_razon_visible", set())
        partes = []
        for i, m in enumerate(self._chat):
            rol = m.get("rol")
            texto = e(str(m.get("texto") or "")).replace("\n", "<br/>")
            if rol == "usuario":
                bg, borde, tono, col, etiqueta = (
                    t.get("accent"), t.get("accent"), "#ffffff",
                    "#ffffff", "Tu")
            elif rol == "error":
                bg = "#fdecec" if claro else "#3a1518"
                col = "#b91c1c" if claro else "#fca5a5"
                tono = col
                borde = "#dc2626"
                etiqueta = "Aviso"
            elif rol == "sistema":
                bg = "#f4f4f5" if claro else "#26262b"
                col = "#52525b" if claro else "#a1a1aa"
                tono = col
                borde = "#a1a1aa"
                etiqueta = "Estado"
            else:
                bg, col, tono, etiqueta = (t["card"], t["fg"], t["muted"],
                                           "Asistente")
                borde = t.get("accent", "#2f9e54")
            pieza = ""
            razon = str(m.get("razon") or "")
            if razon and rol not in ("usuario", "error", "sistema"):
                if i in visibles:
                    pieza = (
                        '<div style="margin-top:8px; padding:6px 9px;'
                        ' background:%s; border-left:3px solid %s;'
                        ' border-radius:4px; font-size:12px; color:%s;">'
                        "<b>Razonamiento del modelo</b><br/>%s<br/>"
                        '<a href="razon:%d" style="color:%s;">Ocultar</a></div>'
                        % ("#eeeeef" if claro else "#1d1d22", tono, tono,
                           e(razon).replace("\n", "<br/>"), i, tono))
                else:
                    pieza = (
                        '<div style="margin-top:6px; font-size:12px;">'
                        '<a href="razon:%d" style="color:%s;">'
                        "\U0001f9e0 Ver razonamiento</a></div>" % (i, tono))
            partes.append(
                '<div style="margin:7px 0; padding:8px 12px; background:%s;'
                ' border-left:4px solid %s; border-radius:6px;">'
                '<div style="font-size:11px; font-weight:bold; color:%s;'
                ' letter-spacing:1px;">%s</div>'
                '<div style="color:%s; margin-top:4px; line-height:1.5;">%s</div>'
                "%s</div>"
                % (bg, borde, tono, etiqueta, col, texto, pieza))
        self.chat.setHtml(doc_html(
            t, '<div style="padding:4px 6px;">%s</div>' % "".join(partes)))
        try:
            self.chat.verticalScrollBar().setValue(
                self.chat.verticalScrollBar().maximum())
        except Exception:
            pass

    def limpiar_chat(self):
        if self._proceso_chat is not None:
            self.detener_chat()
        self._chat = []
        self._ultimo_envio = None
        self._razon_visible = set()
        self._poner_adjuntos([])
        self.b_reintentar.hide()
        self.pintar_chat()
        self.status.showMessage("  Conversacion borrada.", 4000)

    def adjuntar_caso_chat(self):
        """Adjunta el caso marcado en Soluciones (sin abrir el selector)."""
        row = self.fila_sel()
        if not row:
            QMessageBox.information(
                self, "Sin caso seleccionado",
                "Selecciona primero una solucion en la pestana Soluciones.")
            return
        adjuntos = list(getattr(self, "_adjuntos", []))
        clave = int(row.get("id") or 0)
        if all(int(r.get("id") or 0) != clave for r in adjuntos):
            adjuntos.append(row)
        self._poner_adjuntos(adjuntos)

    def elegir_casos_chat(self):
        """Selector multiple: elige que casos se dan al asistente."""
        previos = list(getattr(self, "_adjuntos", []))
        actual = self.fila_sel()
        if actual and all(int(r.get("id") or 0) != int(actual.get("id") or 0)
                          for r in previos):
            previos.append(actual)
        dlg = CasosChatDialog(self, self.tema, self.db,
                              preseleccion=previos)
        if dlg.exec_() == QDialog.Accepted:
            self._poner_adjuntos(dlg.seleccionados())

    def _poner_adjuntos(self, rows):
        """Fija los casos adjuntos y repinta sus etiquetas."""
        self._adjuntos = [r for r in (rows or []) if r]
        self._chat_extra = fichas_adjuntas(self._adjuntos) or None
        self._pintar_adjuntos()
        if hasattr(self, "b_adj"):
            n = len(self._adjuntos)
            self.b_adj.setText("  Adjuntar casos" + (" (%d)" % n if n else ""))
        n = len(self._adjuntos)
        if n:
            self.status.showMessage(
                "  %d caso%s adjuntado%s a la proxima pregunta."
                % (n, "" if n == 1 else "s", "" if n == 1 else "s"), 5000)

    def _pintar_adjuntos(self):
        """Etiquetas quitables con los casos adjuntos."""
        lay = getattr(self, "_lay_adjuntos", None)
        if lay is None:
            return
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()
        t = TEMAS[self.tema]
        if not self._adjuntos:
            self.fila_adjuntos.hide()
            return
        et = QLabel("Adjuntos:")
        et.setStyleSheet("color:%s; font-weight:bold;" % t.get("muted"))
        lay.addWidget(et)
        for i, r in enumerate(self._adjuntos):
            caja = QFrame()
            caja.setStyleSheet(
                "QFrame{background:%s; border:1px solid %s; border-radius:10px;}"
                "QLabel{background:transparent; color:%s;}"
                % (t.get("card"), t.get("accent"), t.get("fg")))
            cl = QHBoxLayout(caja)
            cl.setContentsMargins(9, 2, 4, 2)
            cl.setSpacing(4)
            control = (r.get("controller_number") or r.get("controlador") or "")
            lab = QLabel(("#%s %s" % (r.get("id"), control[:18])).strip())
            lab.setToolTip(ficha_plana(r))
            cl.addWidget(lab)
            x = QToolButton()
            x.setText("\u2715")
            x.setAutoRaise(True)
            x.setToolTip("Quitar este caso")
            x.clicked.connect(lambda _v=False, k=i: self._quitar_adjunto(k))
            cl.addWidget(x)
            lay.addWidget(caja)
        lay.addStretch(1)
        self.fila_adjuntos.show()

    def _quitar_adjunto(self, indice):
        if 0 <= indice < len(self._adjuntos):
            self._poner_adjuntos(
                self._adjuntos[:indice] + self._adjuntos[indice + 1:])

    def configurar_asistente(self):
        dlg = AsistenteDialog(self, self.tema)
        if dlg.exec_() == QDialog.Accepted:
            self._cargar_modelo_chat()
            self._pintar_estado_ia()
            self.status.showMessage(
                "  Configuracion del asistente guardada en este equipo.", 6000)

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
        self.lbl_estado_ia.setText(
            '<span style="color:%s; font-size:15px;">●</span>  %s'
            % (color, html.escape(texto)))

    def _cargar_modelo_chat(self):
        """Desplegable de la pestana con lo guardado (sin usar la red)."""
        if not hasattr(self, "cb_modelo_chat"):
            return
        cfg = asistente.cargar_config()
        self.cb_modelo_chat.blockSignals(True)
        try:
            self.cb_modelo_chat.clear()
            modelo = (cfg.get("modelo") or "").strip()
            if modelo:
                self.cb_modelo_chat.addItem(modelo)
            else:
                self.cb_modelo_chat.addItem("(sin modelo: pulsa Configurar)")
            self.cb_modelo_chat.setCurrentIndex(0)
        finally:
            self.cb_modelo_chat.blockSignals(False)

    def _elegir_modelo_chat(self, _i=None):
        """Al elegir un modelo en la pestana se guarda al instante."""
        if not hasattr(self, "cb_modelo_chat"):
            return
        texto = self.cb_modelo_chat.currentText().strip()
        if not texto or texto.startswith("(sin modelo"):
            return
        cfg = asistente.cargar_config()
        if cfg.get("modelo") != texto:
            cfg["modelo"] = texto
            asistente.guardar_config(cfg)
            self._pintar_estado_ia()
            self.status.showMessage("  Modelo del asistente: %s" % texto,
                                    4000)

    def recargar_modelos_chat(self):
        """Pide la lista real al proveedor y la deja elegible (usa la red)."""
        cfg = asistente.cargar_config()
        if asistente.requiere_clave(cfg) and not cfg.get("clave"):
            self.status.showMessage("  Falta la clave: pulsa Configurar.",
                                    6000)
            self.configurar_asistente()
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            modelos = asistente.listar_modelos(cfg)
        except asistente.ErrorAsistente as exc:
            self._chat.append({"rol": "error",
                               "texto": asistente.resumen_error(exc)})
            self.pintar_chat()
            return
        except Exception as exc:
            self._chat.append({"rol": "error",
                               "texto": "No se pudo consultar: %s" % exc})
            self.pintar_chat()
            return
        finally:
            QApplication.restoreOverrideCursor()
        actual = (cfg.get("modelo") or "").strip()
        self.cb_modelo_chat.blockSignals(True)
        try:
            self.cb_modelo_chat.clear()
            self.cb_modelo_chat.addItems(modelos)
            if actual in modelos:
                self.cb_modelo_chat.setCurrentText(actual)
            elif modelos:
                cfg["modelo"] = modelos[0]
                asistente.guardar_config(cfg)
        finally:
            self.cb_modelo_chat.blockSignals(False)
        self._pintar_estado_ia()
        self.status.showMessage("  %d modelos disponibles." % len(modelos),
                                5000)

    def enviar_chat(self):
        texto = self.txt_chat.toPlainText().strip()
        if not texto:
            return
        if not self._requiere("chat"):
            return
        if self._proceso_chat is not None:
            self.status.showMessage(
                "  Espera a que termine la respuesta o pulsa Detener.", 4000)
            return
        cfg = self._config_chat()
        if cfg is None:
            return
        extra = self._chat_extra
        self._chat.append({"rol": "usuario", "texto": texto})
        self.txt_chat.clear()
        self._poner_adjuntos([])
        self._ultimo_envio = (texto, extra)
        self._razon_visible = set()
        self.pintar_chat()
        self._iniciar_proceso_chat(cfg, extra)

    def _config_chat(self):
        """Configuracion del asistente; pide configurarla si falta algo."""
        cfg = asistente.cargar_config()
        if (asistente.requiere_clave(cfg) and not cfg.get("clave")) \
                or not cfg.get("modelo"):
            self.status.showMessage(
                "  Falta configurar el asistente.", 6000)
            self.configurar_asistente()
            cfg = asistente.cargar_config()
            if (asistente.requiere_clave(cfg) and not cfg.get("clave")) \
                    or not cfg.get("modelo"):
                return None
        return cfg

    def _iniciar_proceso_chat(self, cfg, extra):
        """Lanza la pregunta en segundo plano y anima el indicador."""
        self._proceso_chat = {"fase": "conectando", "inicio": time.time(),
                              "ciclo": 0, "cfg": cfg, "extra": extra}
        self._cancelacion = asistente.Cancelacion()
        cola = queue.Queue()
        self._cola_chat = cola
        historial = list(self._chat)
        cancelacion = self._cancelacion
        db = self.db

        def trabajador():
            try:
                resp = asistente.preguntar(
                    db, historial, cfg, extra=extra,
                    cancelar=cancelacion,
                    al_estado=lambda fase: cola.put(("fase", fase)))
                cola.put(("fin", resp))
            except asistente.ErrorAsistente as exc:
                cola.put(("error", exc))
            except Exception as exc:
                registrar_excepcion(traceback.format_exc())
                cola.put(("inesperado", exc))

        self.b_send.setEnabled(False)
        self.b_reintentar.hide()
        self.b_detener.setEnabled(True)
        self.b_detener.show()
        self.lbl_proceso.show()
        self._actualizar_proceso_chat()
        self._tempo_proceso = QTimer(self)
        self._tempo_proceso.setInterval(300)
        self._tempo_proceso.timeout.connect(self._paso_proceso_chat)
        self._tempo_proceso.start()
        threading.Thread(target=trabajador, daemon=True).start()

    def _paso_proceso_chat(self):
        est = self._proceso_chat
        if est is None:
            self._parar_tempo_proceso()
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

    def _parar_tempo_proceso(self):
        tempo = getattr(self, "_tempo_proceso", None)
        if tempo is not None:
            try:
                tempo.stop()
            except Exception:
                pass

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
        self.lbl_proceso.setText(
            '<span style="color:%s;">%s %s ... %d s</span>'
            % (TEMAS[self.tema]["sec"], girando, frase, seg))
        self.status.showMessage("  %s ... %d s" % (frase, seg))

    def _fin_proceso_chat(self, resp):
        self._parar_tempo_proceso()
        self._proceso_chat = None
        self._cancelacion = None
        self.b_send.setEnabled(True)
        self.b_detener.hide()
        self.b_reintentar.hide()
        self.lbl_proceso.hide()
        self._chat.append({
            "rol": "asistente",
            "texto": resp.get("texto") or "",
            "razon": resp.get("razon") or ""})
        self._razon_visible = set()
        self.pintar_chat()
        seg = resp.get("segundos")
        modelo = resp.get("modelo") or ""
        aviso = "  Listo en %s s" % seg if seg is not None else "  Listo."
        if modelo:
            aviso += " \u00b7 " + modelo
        tokens = resp.get("tokens") or {}
        if tokens.get("salida"):
            aviso += " \u00b7 %s tokens de salida" % tokens["salida"]
        self.status.showMessage(aviso, 8000)

    def _error_proceso_chat(self, exc):
        self._parar_tempo_proceso()
        self._proceso_chat = None
        self._cancelacion = None
        self.b_send.setEnabled(True)
        self.b_detener.hide()
        self.lbl_proceso.hide()
        self.b_reintentar.show()
        if isinstance(exc, asistente.ErrorAsistente) \
                and getattr(exc, "estado", "") == "cancelado":
            self._chat.append({
                "rol": "sistema",
                "texto": "\u23f9 Respuesta cancelada. Puedes reintentar "
                         "cuando quieras."})
            self.status.showMessage("  Respuesta cancelada.", 5000)
        elif isinstance(exc, asistente.ErrorAsistente):
            self._chat.append({"rol": "error",
                               "texto": asistente.resumen_error(exc)})
            self.status.showMessage("  El asistente no pudo responder.", 5000)
        else:
            self._chat.append({"rol": "error",
                               "texto": "Fallo inesperado: %s" % exc})
            self.status.showMessage("  Fallo inesperado.", 5000)
        self.pintar_chat()

    def detener_chat(self):
        if self._proceso_chat is None:
            return
        self._proceso_chat["fase"] = "cancelando"
        self._actualizar_proceso_chat()
        self.b_detener.setEnabled(False)
        if self._cancelacion is not None:
            self._cancelacion.set()

    def reintentar_chat(self):
        """Repite la ultima pregunta sin volver a escribirla."""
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

    def _clic_chat(self, url):
        """Enlaces del chat: razonamiento (interno) o web (externo)."""
        destino = url.toString() if hasattr(url, "toString") else str(url)
        if destino.startswith("sug:"):
            try:
                texto = self.SUGERENCIAS[int(destino.split(":", 1)[1])]
            except (ValueError, IndexError):
                return
            self.txt_chat.setPlainText(texto)
            self.txt_chat.setFocus()
            return
        if destino.startswith("razon:"):
            try:
                indice = int(destino.split(":", 1)[1])
            except ValueError:
                return
            if indice in self._razon_visible:
                self._razon_visible.discard(indice)
            else:
                self._razon_visible.add(indice)
            self.pintar_chat()
            return
        try:
            from PyQt5.QtGui import QDesktopServices
            QDesktopServices.openUrl(url)
        except Exception:
            pass

    def _tab_tips(self):
        self.tips = QTextEdit()
        self.tips.setReadOnly(True)
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        titulo = QLabel("\U0001f4a1  Tips contra la escritura protegida")
        titulo.setStyleSheet("font-size:18px; font-weight:bold;")
        lay.addWidget(titulo)
        pista = QLabel("Guia por familia de controlador con los casos reales de "
                       "tu base de datos: efectividad y herramienta que mas te "
                       "ha funcionado.")
        pista.setWordWrap(True)
        pista.setStyleSheet("color:%s;" % TEMAS[self.tema].get("muted", "#5f7a63"))
        lay.addWidget(pista)

        barra = QHBoxLayout()
        barra.addWidget(QLabel("Guardar un tip en el caso seleccionado:"))
        self.cb_tip = QComboBox()
        self.cb_tip.setMinimumWidth(340)
        self._tips_lista = []
        for nombre, _mptool, consejos in [f[1:] for f in FAMILIAS] + [GENERIC]:
            for consejo in consejos:
                resumen = sin_html(consejo)
                if len(resumen) > 78:
                    resumen = resumen[:78] + "…"
                self._tips_lista.append((nombre, consejo))
                self.cb_tip.addItem("%s — %s" % (nombre, resumen))
        self.cb_tip.setCurrentIndex(0)
        barra.addWidget(self.cb_tip, 1)
        b_tip = QPushButton("  Aplicar al caso seleccionado")
        b_tip.setIcon(icono("editar", 24))
        b_tip.clicked.connect(self.aplicar_tip)
        barra.addWidget(b_tip)
        lay.addLayout(barra)

        pista = QLabel("El tip se guarda en las observaciones de la solucion "
                       "elegida en la pestana Soluciones.")
        pista.setStyleSheet("color:%s;" % color_pista())
        lay.addWidget(pista)
        lay.addWidget(self.tips, 1)
        return w

    def aplicar_tip(self):
        row = self.fila_sel()
        if not row:
            QMessageBox.information(
                self, "Sin caso seleccionado",
                "Selecciona primero una solucion en la pestana Soluciones "
                "y vuelve a intentarlo.")
            return
        idx = self.cb_tip.currentIndex()
        if not (0 <= idx < len(self._tips_lista)):
            return
        familia, consejo = self._tips_lista[idx]
        nota = "Tip (%s): %s" % (familia, sin_html(consejo))
        if not respaldar_datos_bin(self):
            return
        try:
            actual = (row.get("observaciones") or "").strip()
            nuevo = (actual + "\n" if actual else "") + nota
            self.db.actualizar_solucion(row["id"],
                                        {"observaciones": nuevo})
        except Exception as exc:
            QMessageBox.critical(self, "No se guardo el tip", str(exc))
            return
        self.buscar()
        QMessageBox.information(
            self, "Tip guardado",
            "Tip guardado en el caso #%s (%s).\n\nBusca de nuevo el caso "
            "para verlo en la ficha." % (row.get("id"),
                                         row.get("marca") or ""))

    def _tab_estadisticas(self):
        """Tarjetas de cifras y graficas QPainter (sin dependencias)."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        cont = QWidget()
        lay = QVBoxLayout(cont)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)
        cab = QLabel("\U0001f4ca  Estadisticas de la base de datos")
        cab.setStyleSheet("font-size:16px; font-weight:bold;")
        lay.addWidget(cab)
        nota = QLabel("Datos calculados en vivo desde dbusb.db. "
                      "La efectividad es el porcentaje de casos de esa "
                      "herramienta con estado «Reparado».")
        nota.setWordWrap(True)
        nota.setStyleSheet("color:%s;" % color_pista())
        lay.addWidget(nota)

        # Lo primero que mira el usuario: las cifras del negocio.
        self.tarjetas = {}
        fila1 = QHBoxLayout()
        fila1.setSpacing(10)
        for key, etiqueta, color in (
                ("total", "Casos registrados", "#1f6feb"),
                ("reparado", "Reparados", "#16a34a"),
                ("proceso", "En proceso", "#d97706"),
                ("efectividad", "Efectividad global", "#0e7490")):
            tarjeta = TarjetaKPI(etiqueta, color)
            fila1.addWidget(tarjeta)
            self.tarjetas[key] = tarjeta
        lay.addLayout(fila1)

        fila2 = QHBoxLayout()
        fila2.setSpacing(10)
        for key, etiqueta, color in (
                ("controladores", "Controladores", "#7c3aed"),
                ("marcas", "Marcas", "#0891b2"),
                ("herramientas", "Herramientas", "#be185d"),
                ("clientes", "Clientes", "#65a30d")):
            tarjeta = TarjetaKPI(etiqueta, color, compacta=True)
            fila2.addWidget(tarjeta)
            self.tarjetas[key] = tarjeta
        lay.addLayout(fila2)

        grid = QGridLayout()
        grid.setSpacing(10)
        self.graficas = {}
        specs = (("estado", "Casos por estado", 0, 0),
                 ("controlador", "Controladores mas frecuentes", 0, 1),
                 ("herramienta", "Efectividad por herramienta", 1, 0),
                 ("capacidad", "Capacidades mas frecuentes", 1, 1),
                 ("mes", "Casos por mes (ultimos 12)", 2, 0))
        for key, titulo, f, c in specs:
            g = GraficaBarras(titulo, [], TEMAS[self.tema])
            if key == "herramienta":
                g.sufijo = "%"
                g.maximo = 100
            if key == "mes":
                grid.addWidget(g, f, c, 1, 2)
            else:
                grid.addWidget(g, f, c)
            self.graficas[key] = g
        lay.addLayout(grid)
        lay.addStretch(1)
        scroll.setWidget(cont)
        return scroll

    # ---------- datos
    def cargar_filtros(self):
        def fill(cb, vals):
            actual = cb.currentText().strip()
            cb.clear()
            cb.addItem("")
            cb.addItems(vals)
            cb.setCurrentText(actual)
        try:
            fill(self.cb_marca, self.db.distinct("soluciones", "marca"))
            fill(self.cb_ctrl, self.db.distinct("soluciones", "controlador"))
            fill(self.cb_cap, self.db.capacidades())
            fill(self.cb_herr, self.db.distinct("soluciones", "herramienta"))
            fill(self.cb_part, self.db.distinct("soluciones", "controller_number"))
            fill(self.cb_flash, self.db.distinct("soluciones", "flash_id_code"))
        except Exception as exc:
            QMessageBox.warning(self, "Base de datos", str(exc))

    def cargar_tablas_aux(self):
        try:
            marcas = self.db.list_marcas()
            self.tab_marcas.setRowCount(len(marcas))
            for i, r in enumerate(marcas):
                conf = r["confiabilidad"] or 0
                vals = [r["nombre"], r["pais_origen"] or "", r["sitio_web"] or "",
                        "\u2605" * conf + "\u2606" * (5 - conf)]
                self._llenar_fila(self.tab_marcas, i, vals)
            self._herr_filas = self.db.list_herramientas()
            self.pintar_herr()
        except Exception as exc:
            QMessageBox.warning(self, "Base de datos", str(exc))

    def _llenar_fila(self, tabla, i, vals):
        for j, v in enumerate(vals):
            item = QTableWidgetItem(str(v))
            if j == 0:
                item.setFont(QFont("Segoe UI", 10, QFont.Bold))
            tabla.setItem(i, j, item)

    def limite_actual(self):
        txt = self.cb_limite.currentText()
        return 0 if txt == "Todas" else int(txt)

    def cargar_estadisticas(self):
        """Rellena tarjetas y graficas del panel con datos en vivo."""
        g = getattr(self, "graficas", None)
        if not g:
            return
        try:
            colores = ["#1f6feb", "#16a34a", "#d97706", "#dc2626", "#7c3aed",
                       "#0891b2", "#be185d", "#65a30d", "#ea580c", "#475569"]
            s = self.db.stats()
            total = s["total"] or 0
            pct = int(round(100.0 * s["reparado"] / total)) if total else 0
            tarjetas = getattr(self, "tarjetas", None)
            if tarjetas:
                tarjetas["total"].set_valor(total, "Casos registrados")
                tarjetas["reparado"].set_valor(
                    s["reparado"], "Reparados (%d%%)" % pct)
                tarjetas["proceso"].set_valor(s["en_proceso"], "En proceso")
                tarjetas["efectividad"].set_valor(
                    "%d%%" % pct, "Efectividad global")
                tarjetas["controladores"].set_valor(
                    s["controladores"], "Controladores")
                tarjetas["marcas"].set_valor(s["marcas"], "Marcas")
                tarjetas["herramientas"].set_valor(
                    s["herramientas"], "Herramientas")
                try:
                    clientes = self.db.clientes_conteo()
                except Exception:
                    clientes = 0
                tarjetas["clientes"].set_valor(clientes, "Clientes")
            g["estado"].set_datos(self.db.por_estado())
            ctrl = self.db.familias_conteo()[:10]
            g["controlador"].set_datos(
                [(c or "-", n, colores[i % len(colores)])
                 for i, (c, n) in enumerate(ctrl)])
            herr = self.db.por_herramienta()[:10]
            g["herramienta"].set_datos([
                (str(h[0])[:36], h[3],
                 "#16a34a" if h[3] >= 60 else "#d97706" if h[3] >= 30 else "#dc2626")
                for h in herr])
            g["capacidad"].set_datos(
                [(str(c)[:36], n, "#7c3aed") for c, n in self.db.por_capacidad(10)])
            g["mes"].set_datos([(m, n, "#0891b2")
                                for m, n in self.db.por_mes()[-12:]])
        except Exception as exc:
            QMessageBox.warning(self, "Estadisticas", str(exc))

    def ordenar(self, col):
        clave = COLS[col][0]
        self.orden_dir = -1 if (self.orden_col == clave) else 1
        self.orden_col = clave
        self.pintar_tabla()
        self.status.showMessage("  Ordenado por %s (%s)" % (
            COLS[col][1], "ascendente" if self.orden_dir > 0 else "descendente"))

    def pintar_tabla(self):
        if self.orden_col:
            clave = self.orden_col
            if clave == "id":
                # el id es numerico: "100" no debe ir antes que "595"
                def k(r):
                    v = r.get("id")
                    return (0, int(v)) if isinstance(v, int) else (1, 0)
            elif clave == "capacidad":
                def k(r):
                    return (0,) + clave_capacidad(str(r.get("capacidad") or ""))
            else:
                def k(r):
                    return (0, str(r.get(clave) or "").lower())
            self.rows.sort(key=lambda r: (k(r), r.get("id") or 0),
                           reverse=self.orden_dir < 0)
        t = self.table
        t.setSortingEnabled(False)
        t.setRowCount(len(self.rows))
        negrita = QFont("Segoe UI", 9, QFont.Bold)
        centro = Qt.AlignCenter
        for i, r in enumerate(self.rows):
            for j, (col, _, _) in enumerate(COLS):
                item = QTableWidgetItem(str(r.get(col) or ""))
                if col == "estado":
                    estilo = ESTADO_STYLE.get(r.get("estado"))
                    if estilo:
                        item.setBackground(QColor(estilo[0]))
                        item.setForeground(QColor(estilo[1]))
                        item.setFont(negrita)
                        item.setTextAlignment(centro)
                elif col == "id":
                    item.setTextAlignment(centro)
                elif col == "capacidad" and "FALSA" in str(r.get(col) or "").upper():
                    item.setForeground(QColor("#dc2626"))
                    item.setFont(negrita)
                elif col in ("flash_id_code", "controller_number"):
                    item.setFont(QFont("Consolas", 9))
                t.setItem(i, j, item)
        if self.rows:
            t.selectRow(0)
        else:
            self.btn_copiar.setEnabled(False)
            self.detail.setHtml(mensaje_html(
                TEMAS[self.tema],
                "No hay resultados con estos filtros. Ajusta el filtro de "
                "capacidad, el texto libre o pulsa Limpiar filtros."))

    def buscar(self):
        try:
            self.rows = self.db.search(
                marca=self.cb_marca.currentText().strip(),
                controlador=self.cb_ctrl.currentText().strip(),
                capacidad=self.cb_cap.currentText().strip(),
                herramienta=self.cb_herr.currentText().strip(),
                estado=self.cb_estado.currentText().strip(),
                texto=self.txt.text().strip(),
                limite=self.limite_actual(),
                controller_number=self.cb_part.currentText().strip(),
                flash_id_code=self.cb_flash.currentText().strip())
        except Exception as exc:
            QMessageBox.critical(self, "Error de base de datos", str(exc))
            return
        self.pintar_tabla()
        self._actualizar_contador()
        limite = self.limite_actual()
        if not self.rows:
            self.status.showMessage("  Sin resultados para los filtros indicados")
        elif limite and len(self.rows) >= limite:
            try:
                total = self.db.stats()["total"]
            except Exception:
                total = "?"
            self.status.showMessage(
                "  Mostrando %d de los %s casos (limite del filtro: %d). "
                "Cambia «Limite» a Todas para verlos todos."
                % (len(self.rows), total, limite))

    def limpiar(self):
        for cb in (self.cb_marca, self.cb_ctrl, self.cb_cap, self.cb_herr,
                   self.cb_part, self.cb_flash, self.cb_estado):
            cb.setCurrentText("")
        self.txt.clear()
        self.orden_col = None
        self.buscar()

    def _filtros_avanzados_activos(self):
        n = 0
        for cb in (getattr(self, "cb_marca", None),
                   getattr(self, "cb_ctrl", None),
                   getattr(self, "cb_cap", None),
                   getattr(self, "cb_herr", None)):
            if cb is not None and cb.currentText().strip():
                n += 1
        return n

    def _alternar_filtros(self, ver):
        """Muestra u oculta los filtros secundarios."""
        for w in getattr(self, "_filtros_avanzados", []):
            w.setVisible(bool(ver))
        btn = getattr(self, "b_filtros", None)
        if btn is not None:
            n = self._filtros_avanzados_activos()
            if ver:
                btn.setText("Menos filtros")
            else:
                btn.setText("Mas filtros (%d)" % n if n else "Mas filtros")

    def _actualizar_contador(self):
        lbl = getattr(self, "lbl_res", None)
        if lbl is None:
            return
        n = len(self.rows)
        lbl.setText(("%d caso%s" % (n, "" if n == 1 else "s")) if n
                    else "Sin resultados")
        if hasattr(self, "b_filtros"):
            self._alternar_filtros(self.b_filtros.isChecked())

    def adjuntar_al_asistente(self):
        """Lleva el caso seleccionado al asistente (con su ficha)."""
        row = self.fila_sel()
        if not row:
            QMessageBox.information(self, "Sin caso seleccionado",
                                    "Selecciona primero una solucion.")
            return
        adjuntos = getattr(self, "_adjuntos", [])
        clave = int(row.get("id") or 0)
        if all(int(r.get("id") or 0) != clave for r in adjuntos):
            self._poner_adjuntos(list(adjuntos) + [row])
        self.tabs.setCurrentIndex(
            self._idx_tabs.get("flash", self.tabs.count() - 1))
        self.status.showMessage(
            "  Caso #%s adjuntado al asistente." % row.get("id"), 5000)

    def seleccion_cambio(self):
        row = self.fila_sel()
        self.btn_copiar.setEnabled(bool(row))
        self._accion_copiar.setEnabled(bool(row))
        self.btn_edit.setEnabled(bool(row))
        if row:
            self.detail.setHtml(ficha_html(row, TEMAS[self.tema]))

    def fila_sel(self):
        i = self.table.currentRow()
        return self.rows[i] if 0 <= i < len(self.rows) else None

    def copiar_ficha(self):
        row = self.fila_sel()
        if not row:
            return
        QApplication.clipboard().setText(ficha_plana(row))
        self.status.showMessage("  Ficha copiada al portapapeles", 4000)

    # ---------- acciones nuevas (bloques 1-4)
    def editar(self):
        row = self.fila_sel()
        if not row:
            QMessageBox.information(self, "Editar caso",
                                    "Selecciona primero una fila de la tabla.")
            return
        dlg = EditDialog(row, self)
        if dlg.exec_() != QDialog.Accepted:
            return
        d = dlg.data()
        if d["estado"] not in ESTADOS:
            QMessageBox.warning(self, "Estado no valido",
                                "Usa: %s" % ", ".join(ESTADOS))
            return
        if not respaldar_datos_bin(self):
            return
        try:
            self.db.actualizar_solucion(row["id"], d)
        except Exception as exc:
            QMessageBox.critical(self, "Error al guardar", str(exc))
            return
        self.buscar()
        self.actualizar_resumen()
        self.cargar_estadisticas()
        self.status.showMessage("  Caso #%s actualizado" % row.get("id"), 4000)

    # ---------- rail lateral / licencia
    def _sincronizar_rail(self, idx):
        for i, b in enumerate(getattr(self, "_botones_rail", [])):
            b.setChecked(i == idx)

    def _requiere(self, funcion):
        """True si la funcion esta libre; si no, abre el dialogo de compra."""
        if licencia.tiene(funcion):
            return True
        dlg = LicenciaDialog(self)
        dlg.setWindowTitle("Se necesita licencia: %s"
                           % licencia.NOMBRE_FUNCION.get(funcion, funcion))
        dlg.exec_()
        self._pintar_licencia()
        if licencia.tiene(funcion):
            return True
        self.status.showMessage(
            "  Funcion bloqueada: %s  ·  Licencia %s · Tarjeta %s · Info al %s"
            % (licencia.NOMBRE_FUNCION.get(funcion, funcion),
               licencia.PRECIO, licencia.TARJETA, licencia.TELEFONO), 9000)
        return False

    def gestionar_licencia(self):
        dlg = LicenciaDialog(self)
        dlg.exec_()
        self._pintar_licencia()
        self.actualizar_resumen()

    def acerca_de(self):
        AcercaDialog(self, self.db, tema=self.tema).exec_()

    # ---------- ayuda (menun Ayuda + F1)
    def _construir_menus(self):
        """Barra de menus: todo al alcance, con atajos y separadores."""
        barra = self.menuBar()

        def _accion(menu, texto, ico, slot, atajo=None):
            acc = menu.addAction(icono(ico, 16), texto)
            acc.triggered.connect(slot)
            if atajo:
                acc.setShortcut(QKeySequence(atajo))
            self._acciones[texto] = acc
            return acc

        m_sis = barra.addMenu("&Sistema")
        _accion(m_sis, "Licencia...", "licencia", self.gestionar_licencia)
        _accion(m_sis, "Apariencia y tamano...", "tema", self.apariencia)
        _accion(m_sis, "Cambiar tema", "tema", self.cambiar_tema, "F5")
        _accion(m_sis, "Comprobar actualizaciones de herramientas",
                "herramientas", self.comprobar_actualizaciones)
        m_sis.addSeparator()
        _accion(m_sis, "Salir", None, self.close, "Ctrl+Q")

        m_datos = barra.addMenu("&Datos")
        _accion(m_datos, "Buscar", "buscar", self.buscar, "Ctrl+F")
        _accion(m_datos, "Limpiar filtros", "limpiar", self.limpiar, "Ctrl+L")
        _accion(m_datos, "Buscar por Flash ID", "flash", self.buscar_flash,
                "Ctrl+D")

        m_reg = barra.addMenu("&Registrar")
        _accion(m_reg, "Nuevo caso", "agregar", self.agregar, "Ctrl+N")
        _accion(m_reg, "Editar caso", "editar", self.editar, "F2")
        _accion(m_reg, "Importar TXT", "importar", self.importar_txt, "Ctrl+I")

        m_exp = barra.addMenu("&Exportar")
        _accion(m_exp, "Exportar CSV", "csv", self.exportar, "Ctrl+E")
        _accion(m_exp, "Exportar a Excel", "xlsx", self.exportar_xlsx,
                "Ctrl+Shift+E")
        _accion(m_exp, "Informe PDF", "pdf", self.informe_pdf, "Ctrl+P")
        m_exp.addSeparator()
        _accion(m_exp, "Copiar ficha", "copiar", self.copiar_ficha)
        _accion(m_exp, "Copia de seguridad", "bd", self.exportar_bd)

        m_ayuda = barra.addMenu("&Ayuda")
        _accion(m_ayuda, "Tour guiado", "tips", self.mostrar_tour)
        _accion(m_ayuda, "Ayuda", "tips", self.ayuda, "F1")
        m_ayuda.addSeparator()
        _accion(m_ayuda, "Acerca de...", "logo", self.acerca_de)

        self._accion_copiar = self._acciones["Copiar ficha"]

    def ayuda(self, inicial=False):
        datos = info_licencia()
        dlg = AyudaDialog(TEMAS[self.tema], datos, self, inicial=inicial)
        if inicial and dlg.exec_() == QDialog.Accepted:
            AyudaDialog(TEMAS[self.tema], datos, self,
                        inicial=False).exec_()
        elif not inicial:
            dlg.exec_()

    def primeros_pasos(self):
        """Se llama solo en el primer arranque desde main()."""
        marcar_visto("primeros_pasos.dat")
        self.ayuda(inicial=True)

    def comprobar_actualizaciones(self):
        """Consulta usbdev.ru y flashboot.ru y muestra el informe.

        «Reintentar» en el dialogo vuelve a consultar; «Cerrar» sale.
        """
        while True:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            self.status.showMessage(
                "  Consultando usbdev.ru y flashboot.ru ...")
            try:
                res = fuentes.comprobar_todo(
                    self.db,
                    progreso=lambda i, tot, nom: self.status.showMessage(
                        "  %d/%d  %s" % (i, tot, nom)))
            except Exception as exc:
                QMessageBox.critical(self, "Comprobacion de versiones",
                                     str(exc))
                res = []
            finally:
                QApplication.restoreOverrideCursor()
                try:
                    self.cargar_tablas_aux()
                except Exception:
                    pass
            if not res:
                self.status.showMessage(
                    "  No se pudo comprobar ninguna herramienta.", 8000)
                return
            cuenta = fuentes.resumen(res)
            # herramientas que aparecen en la web y no estan en la base
            try:
                nuevas = fuentes.descubrir(
                    self.db,
                    progreso=lambda i, tot, nom: self.status.showMessage(
                        "  Buscando herramientas nuevas: %d/%d" % (i, tot)))
            except Exception:
                nuevas = []
            self.status.showMessage(
                "  Comprobacion terminada: %d actualizadas, %d desactualizadas,"
                " %d por revisar, %d sin internet, %d nuevas."
                % (cuenta.get("actualizada", 0),
                   cuenta.get("desactualizada", 0),
                   cuenta.get("por verificar", 0),
                   cuenta.get("sin internet", 0),
                   len(nuevas)), 15000)
            dlg = ActualizacionesDialog(TEMAS[self.tema], res, self,
                                        db=self.db, nuevas=nuevas,
                                        al_aplicar=self.cargar_tablas_aux)
            if dlg.exec_() != QDialog.Accepted:
                return

    def exportar_bd(self):
        """Copia completa de la base (funcion de licencia)."""
        if not self._requiere("bd"):
            return
        ruta, _filtro = QFileDialog.getSaveFileName(
            self, "Exportar copia completa de la base de datos",
            os.path.join(BASE_DIR, "dbusb_copia.db"),
            "Base de datos SQLite (*.db)")
        if not ruta:
            return
        try:
            n = copiar_bd(self.db, ruta)
        except OSError as exc:
            QMessageBox.critical(self, "No se pudo exportar", str(exc))
            return
        QMessageBox.information(
            self, "Copia de la base",
            "Copia guardada:\n%s\n\n%d bytes.\n\nEs una base sqlite valida: "
            "se abre con cualquier visor de bases de datos. En el ejecutable "
            "la base que usa la aplicacion no es un fichero .db, asi que esta "
            "copia solo existe si tu decides crearla." % (ruta, n))

    def closeEvent(self, evento):
        """Al salir se guarda el diseno y se vuelca la base al fichero."""
        self._guardar_diseno()
        try:
            self.db.guardar_oculto()
        except Exception:
            registrar_excepcion(ultima_excepcion())
        super().closeEvent(evento)

    def _pintar_licencia(self):
        mapa = ((self.btn_import, "txt", "Importar"),
                (self.btn_export, "csv", "Exportar"),
                (self.btn_xlsx, "xlsx", "Exportar a Excel"),
                (self.btn_pdf, "pdf", "Informe PDF"),
                (self.btn_bd, "bd", "Copia de seguridad"))
        for b, funcion, texto in mapa:
            b.setText(("\U0001f512  " + texto) if licencia.requiere(funcion) else texto)

    # ---------- clientes
    def _tab_clientes(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        titulo = QLabel("\U0001f464  Clientes que traen memorias a reparar")
        titulo.setStyleSheet("font-size:18px; font-weight:bold;")
        lay.addWidget(titulo)
        pista = QLabel("La marca de la memoria se toma de las marcas registradas en la "
                       "base de datos; el caso atendido se enlaza con la tabla soluciones.")
        pista.setStyleSheet("color:%s;" % color_pista())
        pista.setWordWrap(True)
        lay.addWidget(pista)

        fila = QHBoxLayout()
        self.txt_cliente = QLineEdit()
        self.txt_cliente.setPlaceholderText(
            "Buscar por nombre, carnet, celular o marca de memoria…")
        self.txt_cliente.setClearButtonEnabled(True)
        self.txt_cliente.textChanged.connect(self.refrescar_clientes)
        fila.addWidget(self.txt_cliente, 1)

        self.btn_cliente_add = QPushButton("  Nuevo")
        self.btn_cliente_add.setIcon(icono("agregar", 24))
        self.btn_cliente_add.setObjectName("success")
        self.btn_cliente_add.clicked.connect(self.agregar_cliente)
        self.btn_cliente_edit = QPushButton("  Editar")
        self.btn_cliente_edit.setIcon(icono("editar", 24))
        self.btn_cliente_edit.clicked.connect(self.editar_cliente)
        self.btn_cliente_del = QPushButton("  Eliminar")
        self.btn_cliente_del.setIcon(icono("limpiar", 24))
        self.btn_cliente_del.clicked.connect(self.eliminar_cliente)
        for b in (self.btn_cliente_add, self.btn_cliente_edit, self.btn_cliente_del):
            fila.addWidget(b)
        self.btn_cliente_edit.setEnabled(False)
        self.btn_cliente_del.setEnabled(False)
        lay.addLayout(fila)

        t = self.tab_clientes
        t.setColumnCount(len(COLS_CLIENTE))
        t.setHorizontalHeaderLabels([c[1] for c in COLS_CLIENTE])
        head = t.horizontalHeader()
        head.setSectionResizeMode(QHeaderView.Interactive)
        head.setStretchLastSection(True)
        head.setHighlightSections(False)
        for i, (_, _, ancho) in enumerate(COLS_CLIENTE):
            t.setColumnWidth(i, ancho)
        t.verticalHeader().setVisible(False)
        t.setAlternatingRowColors(True)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setWordWrap(False)
        t.itemSelectionChanged.connect(self.seleccion_cliente_cambio)
        t.itemDoubleClicked.connect(lambda _it: self.editar_cliente())
        lay.addWidget(t, 1)

        self.lbl_clientes = QLabel()
        self.lbl_clientes.setStyleSheet("color:%s;" % color_pista())
        lay.addWidget(self.lbl_clientes)
        self.refrescar_clientes()
        return tab

    def refrescar_clientes(self):
        try:
            filas = self.db.list_clientes(self.txt_cliente.text().strip())
        except Exception as exc:
            QMessageBox.critical(self, "Error BD", str(exc))
            return
        self._clientes = filas
        t = self.tab_clientes
        t.setRowCount(len(filas))
        for i, reg in enumerate(filas):
            for j, (clave, _titulo, _ancho) in enumerate(COLS_CLIENTE):
                t.setItem(i, j, QTableWidgetItem(str(reg.get(clave) or "")))
        if t.currentRow() >= len(filas):
            t.clearSelection()
        if hasattr(self, "lbl_clientes"):
            self.lbl_clientes.setText(
                "%d cliente(s) · total en la base: %d"
                % (len(filas), self.db.clientes_conteo()))

    def seleccion_cliente_cambio(self):
        hay = self.tab_clientes.currentRow() >= 0
        self.btn_cliente_edit.setEnabled(hay)
        self.btn_cliente_del.setEnabled(hay)

    def cliente_sel(self):
        r = self.tab_clientes.currentRow()
        if r < 0 or r >= len(getattr(self, "_clientes", [])):
            return None
        return self._clientes[r]

    def agregar_cliente(self):
        dlg = ClienteDialog(self.db.marcas_registradas(), self.db.list_casos(),
                            None, self)
        if dlg.exec_() != QDialog.Accepted:
            return
        if not respaldar_datos_bin(self):
            return
        try:
            nid = self.db.add_cliente(dlg.data())
        except ValueError as exc:
            QMessageBox.warning(self, "No se guardo", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return
        QMessageBox.information(self, "Guardado", "Cliente guardado con ID %d" % nid)
        self.refrescar_clientes()

    def editar_cliente(self):
        fila = self.cliente_sel()
        if not fila:
            return
        datos = self.db.cliente_por_id(fila["id"])
        if not datos:
            QMessageBox.warning(self, "No encontrado",
                                "Ese cliente ya no existe en la base de datos.")
            self.refrescar_clientes()
            return
        dlg = ClienteDialog(self.db.marcas_registradas(), self.db.list_casos(),
                            datos, self)
        if dlg.exec_() != QDialog.Accepted:
            return
        if not respaldar_datos_bin(self):
            return
        try:
            self.db.upd_cliente(datos["id"], dlg.data())
        except ValueError as exc:
            QMessageBox.warning(self, "No se guardo", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return
        self.refrescar_clientes()

    def eliminar_cliente(self):
        fila = self.cliente_sel()
        if not fila:
            return
        resp = QMessageBox.question(
            self, "Eliminar cliente",
            "Eliminar a %s (%s)?" % (fila.get("nombre_apellidos"), fila.get("carnet")),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if resp != QMessageBox.Yes:
            return
        if not respaldar_datos_bin(self):
            return
        try:
            self.db.del_cliente(fila["id"])
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return
        self.refrescar_clientes()

    def importar_txt(self):
        if not self._requiere("txt"):
            return
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Importar soluciones desde TXT", BASE_DIR,
            "Ficheros de texto (*.txt *.csv *.tsv);;Todos los ficheros (*)")
        if not ruta:
            return
        if not respaldar_datos_bin(self):
            return
        try:
            dlg = ImportDialog(ruta, self, db=self.db)
        except OSError as exc:
            QMessageBox.critical(self, "No se pudo leer el fichero", str(exc))
            return
        if dlg.formato is None:
            QMessageBox.warning(self, "Nada que importar",
                                resumen_import(dlg.registros, dlg.errores,
                                               dlg.formato, dlg.estricto))
            return
        if dlg.exec_() != QDialog.Accepted:
            return
        res = self.db.importar_soluciones(dlg.registros, **dlg.opciones())
        if res["errores"]:
            QMessageBox.warning(self, "Importacion con errores",
                                "\n".join(res["errores"][:12]))
        QMessageBox.information(
            self, "Importacion terminada",
            "Importados: %d\nDuplicados omitidos: %d\nLineas con error: %d\n"
            "Confirmada: %s"
            % (res["importados"], res["saltados"], len(dlg.errores),
               "si" if res["confirmado"] else "no"))
        self.cargar_filtros()
        self.cargar_tablas_aux()
        self.cargar_estadisticas()
        self.buscar()
        self.actualizar_resumen()

    def buscar_flash(self):
        dlg = FlashDialog(self.db, TEMAS[self.tema], self)
        dlg.ed.setText(self.txt.text().strip())
        if dlg.exec_() == QDialog.Accepted and dlg.prefijo_sel:
            self.tabs.setCurrentIndex(0)
            self.txt.setText(dlg.prefijo_sel.strip())
            self.status.showMessage(
                "  Casos con el Flash ID %s" % dlg.prefijo_sel.upper(), 5000)

    def exportar_xlsx(self):
        if not self._requiere("xlsx"):
            return
        if not self.rows:
            QMessageBox.information(self, "Exportar", "No hay resultados que exportar.")
            return
        destino = os.path.join(BASE_DIR, "soluciones_filtradas.xlsx")
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar XLSX", destino,
                                              "Excel (*.xlsx)")
        if not ruta:
            return
        try:
            exportar_xlsx_ruta(self.rows, ruta)
        except Exception as exc:
            QMessageBox.critical(self, "Error al exportar a XLSX", str(exc))
            return
        self.status.showMessage("  Exportado a XLSX: %s" % ruta, 6000)

    def informe_pdf(self):
        if not self._requiere("pdf"):
            return
        row = self.fila_sel()
        if not row:
            QMessageBox.information(self, "Informe PDF",
                                    "Selecciona primero un caso en la tabla.")
            return
        destino = os.path.join(BASE_DIR, "informe_caso_%s.pdf" % row.get("id"))
        ruta, _ = QFileDialog.getSaveFileName(self, "Informe PDF", destino,
                                              "PDF (*.pdf)")
        if not ruta:
            return
        try:
            generar_informe_pdf(row, ruta, TEMAS[self.tema])
        except Exception as exc:
            QMessageBox.critical(self, "Error al generar el PDF", str(exc))
            return
        self.status.showMessage("  Informe generado: %s" % ruta, 6000)


    def agregar(self):
        if not respaldar_datos_bin(self):
            return
        dlg = AddDialog(self)
        if dlg.exec_() != QDialog.Accepted:
            return
        d = dlg.data()
        faltan = [k for k in ("marca", "controlador", "herramienta") if not d.get(k)]
        if faltan:
            QMessageBox.warning(self, "Faltan datos",
                                "Campos obligatorios: %s" % ", ".join(faltan))
            return
        try:
            nid = self.db.add_solucion(d)
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))
            return
        QMessageBox.information(self, "Guardado", "Solucion guardada con ID %d" % nid)
        self.cargar_filtros()
        self.buscar()
        self.actualizar_resumen()

    def exportar(self):
        if not self._requiere("csv"):
            return
        if not self.rows:
            QMessageBox.information(self, "Exportar", "No hay resultados para exportar.")
            return
        destino = os.path.join(BASE_DIR, "soluciones_filtradas.csv")
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar CSV", destino,
                                              "CSV (*.csv)")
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
            QMessageBox.critical(self, "Error", str(exc))
            return
        self.status.showMessage("  Exportado: %s" % ruta, 6000)

    # ---------- tema y resumen
    def _hoja_estilos(self):
        return preferencias.qss_escala(TEMAS[self.tema]["qss"], self.escala)

    def aplicar_tema(self, nombre=None):
        """Aplica un tema concreto y repinta lo que no usa la hoja global."""
        self.tema = "claro" if nombre == "claro" else "oscuro"
        TEMA_ACTUAL[0] = self.tema
        QApplication.instance().setStyleSheet(self._hoja_estilos())
        row = self.fila_sel()
        if row:
            self.detail.setHtml(ficha_html(row, TEMAS[self.tema]))
        self.tips.setHtml(tips_html(TEMAS[self.tema], self._conteo_familias, self.db))
        for g in getattr(self, "graficas", {}).values():
            g.set_tema(TEMAS[self.tema])
        for tarjeta in getattr(self, "tarjetas", {}).values():
            tarjeta.aplicar_tema(TEMAS[self.tema])
        self._pintar_nota_chat()
        self._pintar_caja_chat()
        self.pintar_chat()
        if hasattr(self, "lbl_res"):
            self.lbl_res.setStyleSheet(
                "color:%s;" % TEMAS[self.tema].get("muted"))
        self._pintar_adjuntos()

    def cambiar_tema(self):
        self.aplicar_tema("claro" if self.tema == "oscuro" else "oscuro")
        self._guardar_diseno()
        self.status.showMessage("  Tema %s" % self.tema, 2500)

    # ---------- apariencia: escala, densidad, columnas y diseno guardado
    def aplicar_escala(self, escala=None):
        try:
            numero = int(escala if escala is not None else self.escala)
        except (TypeError, ValueError):
            numero = 100
        self.escala = max(90, min(150, numero))
        QApplication.instance().setStyleSheet(self._hoja_estilos())
        self._aplicar_densidad()
        for g in getattr(self, "graficas", {}).values():
            g.set_tema(TEMAS[self.tema])
        self.pintar_chat()
        self.status.showMessage("  Letra al %d %%" % self.escala, 2500)

    def _aplicar_densidad(self):
        alto = 22 if self.densidad == "compacta" else 28
        for tabla in (getattr(self, "table", None),
                      getattr(self, "tab_herr", None),
                      getattr(self, "tab_marcas", None),
                      getattr(self, "tab_clientes", None)):
            if tabla is not None:
                tabla.verticalHeader().setDefaultSectionSize(alto)

    def _poner_tooltips(self):
        for tabla in (getattr(self, "table", None),
                      getattr(self, "tab_herr", None)):
            if tabla is None:
                continue
            for fila in range(tabla.rowCount()):
                for col in range(tabla.columnCount()):
                    item = tabla.item(fila, col)
                    if item is not None:
                        item.setToolTip(item.text())

    def ajustar_columnas(self):
        for tabla in (getattr(self, "table", None),
                      getattr(self, "tab_herr", None)):
            if tabla is None:
                continue
            tabla.resizeColumnsToContents()
            for col in range(tabla.columnCount()):
                if tabla.columnWidth(col) > 360:
                    tabla.setColumnWidth(col, 360)
        self._poner_tooltips()
        self.status.showMessage("  Columnas ajustadas al contenido.", 3000)

    def _anchos_actuales(self):
        anchos = {}
        for clave, tabla in (("soluciones", getattr(self, "table", None)),
                             ("herramientas", getattr(self, "tab_herr", None))):
            if tabla is not None and tabla.columnCount():
                anchos[clave] = [tabla.columnWidth(i)
                                 for i in range(tabla.columnCount())]
        return anchos

    def _aplicar_preferencias(self):
        self._anchos_defecto = self._anchos_actuales()
        for clave, tabla in (("soluciones", self.table),
                             ("herramientas", self.tab_herr)):
            anchos = self.pref["columnas"].get(clave) or []
            if len(anchos) == tabla.columnCount():
                for col, ancho in enumerate(anchos):
                    tabla.setColumnWidth(col, ancho)
        if hasattr(self, "split") and len(self.pref["splitter"]) == 2:
            try:
                self.split.setSizes([int(v) for v in self.pref["splitter"]])
            except (TypeError, ValueError):
                pass
        if 0 <= self.pref["pestana"] < self.tabs.count():
            self.tabs.setCurrentIndex(self.pref["pestana"])
        self.aplicar_tema(self.tema)
        self.aplicar_escala(self.pref["escala"])
        self._aplicar_densidad()
        geo = self.pref["geometria"]
        if geo:
            try:
                partes = [int(v) for v in geo.replace(" ", "").split(",")]
            except ValueError:
                partes = []
            if len(partes) == 4 and partes[2] >= 900 and partes[3] >= 600:
                pantalla = QApplication.primaryScreen().availableGeometry()
                x, y, ancho, alto = partes
                if (pantalla.left() - 80 <= x <= pantalla.right() - 120
                        and pantalla.top() - 40 <= y <= pantalla.bottom() - 80):
                    self.setGeometry(x, y, ancho, alto)

    def _guardar_diseno(self):
        try:
            geo = self.geometry()
            preferencias.guardar({
                "geometria": "%d,%d,%d,%d" % (geo.x(), geo.y(),
                                              geo.width(), geo.height()),
                "maximizado": bool(self.isMaximized()),
                "tema": self.tema,
                "escala": self.escala,
                "densidad": self.densidad,
                "pestana": self.tabs.currentIndex(),
                "splitter": (list(self.split.sizes())
                             if hasattr(self, "split") else []),
                "columnas": self._anchos_actuales(),
            })
        except Exception:
            registrar_excepcion(ultima_excepcion())

    def apariencia(self):
        dialogo = AparienciaDialog(
            self, self.tema, self.escala, self.densidad, self.idioma,
            al_aplicar=self._aplicar_apariencia,
            al_idioma=self._aplicar_idioma_dialogo,
            al_columnas=self.ajustar_columnas,
            al_reset=self.restaurar_diseno)
        dialogo.exec_()

    def _aplicar_idioma_dialogo(self, codigo):
        idioma.establecer_idioma(codigo)

    def _aplicar_apariencia(self, tema, escala, densidad, idioma_codigo):
        self.densidad = densidad if densidad in ("comoda", "compacta") else "comoda"
        if idioma_codigo != self.idioma:
            idioma.establecer_idioma(idioma_codigo)
        if tema != self.tema:
            self.aplicar_tema(tema)
        self.aplicar_escala(escala)
        self._guardar_diseno()

    def restaurar_diseno(self):
        if QMessageBox.question(
                self, "Restaurar diseno",
                "Se volveran a poner el tamano, el tema y las columnas de "
                "fabrica.\nLa base de datos no se toca. ¿Continuar?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No) != QMessageBox.Yes:
            return False
        preferencias.reiniciar()
        self.densidad = "comoda"
        self.aplicar_tema("oscuro")
        self.aplicar_escala(100)
        self._aplicar_densidad()
        for clave, tabla in (("soluciones", self.table),
                             ("herramientas", self.tab_herr)):
            for col, ancho in enumerate(self._anchos_defecto.get(clave, [])):
                if col < tabla.columnCount():
                    tabla.setColumnWidth(col, ancho)
        if hasattr(self, "split"):
            self.split.setSizes([440, 280])
        self.tabs.setCurrentIndex(0)
        self.showNormal()
        self.resize(1280, 800)
        self._guardar_diseno()
        self.status.showMessage("  Diseno restaurado.", 4000)
        return True

    def actualizar_resumen(self):
        try:
            s = self.db.stats()
            self.chips["total"].setText("\U0001f4e6 %d casos" % s["total"])
            self.chips["reparado"].setText("\u2713 %d reparados" % s["reparado"])
            self.chips["no_reparado"].setText("\u2717 %d no reparados" % s["no_reparado"])
            self.chips["en_proceso"].setText("\u2026 %d en proceso" % s["en_proceso"])
            est = licencia.estado()
            candado = "\U0001f513" if est["activa"] else "\U0001f512"
            self.status.showMessage(
                "  %s  Soluciones: %d   Marcas: %d   Herramientas: %d   "
                "Controladores: %d   |   %s   |   %s"
                % (candado, s["total"], s["marcas"], s["herramientas"],
                   s["controladores"], self.db.path, est["motivo"]))
            self._conteo_familias = self.db.familias_conteo()
            self.tips.setHtml(tips_html(TEMAS[self.tema], self._conteo_familias, self.db))
        except Exception:
            self._conteo_familias = []
        self._pintar_licencia()


_error_en_curso = [False]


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
    # marca del fabricante a la derecha de la tabla (no altera max_row)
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


def generar_informe_pdf(row, ruta, tema):
    """Genera el PDF con la ficha completa y el tip del caso. Devuelve la ruta."""
    doc = QTextDocument()
    # pie de marca con el logo de Yasoft
    pedazo = ""
    ruta_logo = ruta_icono("logo", 96)
    if ruta_logo:
        pedazo += ("<p style='text-align:center; margin-bottom:2px;'>"
                   "<img src='%s' width='56'></p>"
                   % ruta_logo.replace("\\", "/"))
    pedazo += ("<div style='border-top:1px solid %s; margin-top:6px; "
               "padding-top:6px; text-align:center; font-size:11px; "
               "color:%s;'>%s · version %s</div>"
               % (tema.get("line", "#cfe6d3"),
                  tema.get("muted", "#5f7a63"), MARCA_LARGA, APP_VERSION))
    html = ficha_html(row, tema)
    html = (html.replace("</body>", pedazo + "</body>", 1)
            if "</body>" in html else html + pedazo)
    doc.setHtml(html)
    writer = QPdfWriter(ruta)
    writer.setResolution(90)
    writer.setTitle("Caso %s" % (row.get("id") or ""))
    try:
        writer.setCreator(MARCA)
    except AttributeError:
        pass
    try:
        writer.setPageSize(QPdfWriter.A4)
    except AttributeError:
        pass
    doc.print_(writer)
    return ruta

def excepthook(tipo, valor, tb):
    """Guarda la excepcion en BDRepairUSB.log y avisa en pantalla.

    Sin esta funcion PyQt5 aborta el proceso (0xC0000409) y, en la version
    empaquetada con --windowed, el usuario no ve nada.
    """
    texto = "".join(traceback.format_exception(tipo, valor, tb))
    ruta = registrar_excepcion(texto)
    if _error_en_curso[0]:
        return
    _error_en_curso[0] = True
    try:
        if QApplication.instance() is not None:
            QMessageBox.critical(
                None, "Error inesperado",
                "La aplicacion ha encontrado un error.\n"
                "El detalle completo se ha guardado en:\n%s\n\n%s"
                % (ruta or "(sin log)", texto[-1500:]))
    except Exception:
        pass
    finally:
        _error_en_curso[0] = False


class Aplicacion(QApplication):
    """QApplication que no muere si un slot lanza una excepcion."""

    def notify(self, obj, event):
        try:
            return super().notify(obj, event)
        except Exception:
            sys.excepthook(*sys.exc_info())
            return True


def main():
    sys.excepthook = excepthook
    app = Aplicacion(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    db = None
    try:
        db = abrir_base()
        db.check()
    except Exception as exc:
        registrar_excepcion(ultima_excepcion())
        QMessageBox.critical(
            None, "Base de datos",
            "%s\n\nRuta buscada: %s\nRuta del log: %s"
            % (exc, db.path if db is not None else "en memoria", LOG_PATH))
        return 1
    pref = preferencias.cargar()
    app.setStyleSheet(preferencias.qss_escala(
        TEMAS[pref["tema"]]["qss"], pref["escala"]))
    w = MainWindow(db, pref["tema"])
    atexit.register(db.guardar_oculto)
    if w.pref["maximizado"]:
        w.showMaximized()
    else:
        w.show()
    if not visto("primeros_pasos.dat"):
        QTimer.singleShot(700, w.primeros_pasos)
    if SOLO_LECTURA:
        w.status.showMessage(
            "  Aviso: la base de datos esta en modo solo lectura; "
            "no se guardaran altas ni cambios.", 12000)
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())

