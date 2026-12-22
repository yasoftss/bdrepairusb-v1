# -*- coding: utf-8 -*-
"""
Módulo de Asistente / Wizard Guiado de Reparación (Fase 7 - T7).
Flujo paso a paso con checklist de seguridad, respaldo previo obligatorio de datos.bin,
staging de herramientas y registro opcional en reparaciones.jsonl.
"""

import os
import json
import time

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QWidget, QCheckBox, QMessageBox, QTextEdit,
    QProgressBar, QFrame, QSizePolicy, QInputDialog
)

import nucleo
import repositorio
import indice


def _safe_text(v, fallback="No disponible"):
    v = ("" if v is None else str(v)).strip()
    return v if v else fallback


class AsistenteReparacionDialog(QDialog):
    """Wizard de 5 pasos para guiar al técnico en una reparación segura."""

    def __init__(self, parent=None, datos_caso=None):
        super().__init__(parent)
        self.setWindowTitle("Asistente guiado de reparación USB")
        self.resize(760, 560)
        self.setMinimumWidth(680)
        self.datos_caso = datos_caso or {}
        self.paso_actual = 0
        self._ruta_staging = ""

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(14)

        # Header
        head = QFrame()
        head.setObjectName("wizard_card")
        hl = QVBoxLayout(head)
        hl.setContentsMargins(18, 16, 18, 16)
        hl.setSpacing(6)
        self.lbl_paso = QLabel("PASO 1 DE 5")
        self.lbl_paso.setObjectName("wizard_step")
        self.lbl_titulo = QLabel("Verificación de respaldo y seguridad")
        self.lbl_titulo.setObjectName("wizard_title")
        self.lbl_sub = QLabel("Modo seguro: la app prepara la herramienta, pero no flashea ni ejecuta procesos automáticos.")
        self.lbl_sub.setObjectName("wizard_body")
        self.lbl_sub.setWordWrap(True)
        hl.addWidget(self.lbl_paso)
        hl.addWidget(self.lbl_titulo)
        hl.addWidget(self.lbl_sub)
        lay.addWidget(head)

        self.progress = QProgressBar()
        self.progress.setRange(1, 5)
        self.progress.setValue(1)
        self.progress.setTextVisible(True)
        self.progress.setFormat("%v / %m")
        lay.addWidget(self.progress)

        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)

        self.stack.addWidget(self._crear_paso_1())
        self.stack.addWidget(self._crear_paso_2())
        self.stack.addWidget(self._crear_paso_3())
        self.stack.addWidget(self._crear_paso_4())
        self.stack.addWidget(self._crear_paso_5())

        # Footer botones
        b_layout = QHBoxLayout()
        b_layout.setSpacing(10)
        self.b_ant = QPushButton("← Anterior")
        self.b_ant.clicked.connect(self.ir_anterior)
        self.b_ant.setEnabled(False)
        b_layout.addWidget(self.b_ant)

        b_layout.addStretch(1)

        self.b_cancel = QPushButton("Cancelar")
        self.b_cancel.clicked.connect(self.reject)
        b_layout.addWidget(self.b_cancel)

        self.b_sig = QPushButton("Siguiente →")
        self.b_sig.setObjectName("btn_principal")
        self.b_sig.setDefault(True)
        self.b_sig.clicked.connect(self.ir_siguiente)
        b_layout.addWidget(self.b_sig)

        lay.addLayout(b_layout)
        self._actualizar_botones()

    def _card(self, titulo, cuerpo_widget):
        w = QFrame()
        w.setObjectName("wizard_card")
        l = QVBoxLayout(w)
        l.setContentsMargins(18, 16, 18, 16)
        l.setSpacing(12)
        t = QLabel(titulo)
        t.setObjectName("section_title")
        t.setWordWrap(True)
        l.addWidget(t)
        if isinstance(cuerpo_widget, list):
            for it in cuerpo_widget:
                l.addWidget(it)
        else:
            l.addWidget(cuerpo_widget)
        l.addStretch(1)
        return w

    def _label(self, text, obj="wizard_body"):
        lb = QLabel(text)
        lb.setObjectName(obj)
        lb.setWordWrap(True)
        lb.setTextFormat(Qt.RichText)
        return lb

    def _crear_paso_1(self):
        info = self._label(
            "Antes de cualquier intervención, confirma el respaldo. "
            "Esto evita pérdida de datos si el proceso de recuperación falla."
        )
        box = self._label(
            "<b>Qué respaldar:</b><br>"
            "• <code>datos.bin</code> (base principal)<br>"
            "• Preferencias y registros de <code>%LOCALAPPDATA%/BDSolutionsUSB</code><br>"
            "• Evidencia del caso (captura ChipGenius / foto del dispositivo)"
        , "wizard_info")
        self.chk_respaldo = QCheckBox("Confirmo que realicé el respaldo de datos.bin y del estado actual.")
        self.chk_respaldo.setChecked(False)
        self.chk_respaldo.stateChanged.connect(self._actualizar_botones)
        nota = self._label("El respaldo es obligatorio para continuar.", "muted")
        return self._card("1. Respaldo obligatorio", [info, box, self.chk_respaldo, nota])

    def _crear_paso_2(self):
        marca = _safe_text(self.datos_caso.get("marca"))
        ctrl = _safe_text(self.datos_caso.get("controlador") or self.datos_caso.get("controller"))
        vid = _safe_text(self.datos_caso.get("vid"), "—")
        pid = _safe_text(self.datos_caso.get("pid"), "—")
        flash = _safe_text(self.datos_caso.get("flash_id_code") or self.datos_caso.get("flash_id"))
        herr = _safe_text(self.datos_caso.get("herramienta") or self.datos_caso.get("nombre"))
        caso = _safe_text(self.datos_caso.get("id"), "—")

        info = self._label("Revisa que el caso seleccionado coincida con la memoria conectada (ChipGenius / inspección física).")
        box = self._label(
            f"<b>Datos del caso</b><br>"
            f"• Caso/ID: {caso}<br>"
            f"• Marca/modelo: {marca}<br>"
            f"• Controlador: {ctrl}<br>"
            f"• VID:PID: {vid}:{pid}<br>"
            f"• Flash ID: {flash}<br>"
            f"• Herramienta sugerida: <b>{herr}</b>"
        , "wizard_info")
        aviso = self._label(
            "Si el controlador o el Flash ID no coincide, no apliques la herramienta. "
            "Busca otra solución por VID/PID o por Flash ID.", "muted")
        return self._card("2. Diagnóstico y selección", [info, box, aviso])

    def _herramientas_candidatas(self):
        # prioridad: ruta explícita, luego coincidencia por nombre en índice
        rutas = []
        self._hash_por_ruta = {}
        ruta_directa = (self.datos_caso.get("ruta_absoluta") or self.datos_caso.get("ruta") or "").strip()
        if ruta_directa and os.path.isfile(ruta_directa):
            rutas.append(ruta_directa)
        nombre = (self.datos_caso.get("herramienta") or self.datos_caso.get("nombre") or "").strip().lower()
        familia = (self.datos_caso.get("familia_controlador") or self.datos_caso.get("controlador") or self.datos_caso.get("controller") or "").strip().lower()
        if nombre or familia:
            try:
                # Usar el índice persistido/caché en proceso sin volver a escanear el
                # repositorio desde el hilo de la interfaz (la caché lo hace instantáneo).
                repo = repositorio.cargar_repo_anclado()
                repo_ruta = repo.ruta if (repo and repo.anclado) else None
                herramientas, _mapeos = indice.cargar_indice_en_memoria(repo_ruta)
                if not herramientas:
                    QMessageBox.information(
                        self, "Índice de herramientas vacío",
                        "El índice de herramientas está vacío. "
                        "Ve a la pestaña Firmware, selecciona la carpeta del repositorio y pulsa "
                        "'Reescanear / Actualizar índice' para que el asistente pueda sugerir herramientas."
                    )
                for h in (herramientas or []):
                    n = (h.get("nombre") or "").strip().lower()
                    f = (h.get("familia") or "").strip().lower()
                    ra = h.get("ruta_absoluta") or ""
                    if not (ra and os.path.isfile(ra)):
                        continue
                    match = False
                    if nombre and (nombre == n or nombre in n or n in nombre):
                        match = True
                    if familia and f and (familia in f or f in familia):
                        match = True
                    if match and ra not in rutas:
                        rutas.append(ra)
                        sha = h.get("sha256") or ""
                        if sha:
                            self._hash_por_ruta[os.path.abspath(ra)] = sha
                    if len(rutas) >= 6:
                        break
            except Exception as exc:
                QMessageBox.warning(
                    self, "Error al leer índice",
                    f"No se pudo cargar el índice de herramientas:\n{exc}"
                )
        return rutas

    def _crear_paso_3(self):
        info = self._label(
            "El modo seguro prepara una copia de trabajo en staging y calcula SHA-256. "
            "No modifica el repositorio original ni ejecuta la herramienta."
        )
        self.lbl_staging_info = self._label(
            "Aún no se ha preparado staging para este caso.", "wizard_info")
        self.b_stage = QPushButton("Preparar staging y calcular SHA-256")
        self.b_stage.clicked.connect(self._ejecutar_staging)
        self.b_abrir_staging = QPushButton("Abrir carpeta de staging")
        self.b_abrir_staging.clicked.connect(self._abrir_staging)
        self.b_abrir_staging.setEnabled(False)
        row = QHBoxLayout()
        row.addWidget(self.b_stage)
        row.addWidget(self.b_abrir_staging)
        row.addStretch(1)
        rw = QWidget(); rw.setLayout(row)
        nota = self._label("Si no se encuentra la herramienta en el índice, puedes abrir la carpeta de staging y copiarla manualmente.", "muted")
        return self._card("3. Preparación segura (staging)", [info, self.lbl_staging_info, rw, nota])

    def _crear_paso_4(self):
        info = self._label(
            "Ejecuta la herramienta del fabricante manualmente. BDSolutionsUSB no envía clics ni eleva privilegios."
        )
        pasos = self._label(
            "<b>Checklist de ejecución manual:</b><br>"
            "1. Conecta solo la memoria objetivo (evita confundir unidades).<br>"
            "2. Abre la herramienta desde la carpeta de staging.<br>"
            "3. Verifica VID/PID/capacidad antes de iniciar.<br>"
            "4. No desconectes la USB durante el proceso.<br>"
            "5. Al terminar, desconecta de forma segura y vuelve a conectar para comprobar."
        , "wizard_info")
        self.b_abrir = QPushButton("Abrir carpeta de staging")
        self.b_abrir.clicked.connect(self._abrir_staging)
        # Bug 8: usar lanzar_con_cwd para abrir la herramienta desde staging
        self.b_lanzar = QPushButton("Lanzar herramienta desde staging")
        self.b_lanzar.clicked.connect(self._lanzar_herramienta_staging)
        self.b_lanzar.setEnabled(False)
        row = QHBoxLayout(); row.addWidget(self.b_abrir); row.addWidget(self.b_lanzar); row.addStretch(1); rw = QWidget(); rw.setLayout(row)
        return self._card("4. Ejecución manual guiada", [info, pasos, rw])

    def _crear_paso_5(self):
        info = self._label("Registra el resultado para mejorar el ranking y el historial del caso.")
        self.chk_reparado = QCheckBox("La memoria USB fue reparada con éxito")
        self.chk_reparado.setChecked(False)
        self.chk_no_reparado = QCheckBox("No se pudo reparar (queda como no reparado)")
        self.chk_no_reparado.setChecked(False)
        # exclusión simple
        self.chk_reparado.stateChanged.connect(lambda s: self.chk_no_reparado.setChecked(False) if s == Qt.Checked else None)
        self.chk_no_reparado.stateChanged.connect(lambda s: self.chk_reparado.setChecked(False) if s == Qt.Checked else None)

        lbl_obs = self._label("Observaciones (opcional):", "muted")
        self.txt_obs = QTextEdit()
        self.txt_obs.setPlaceholderText("Ej.: Revivió con MPAll tras identificar PS2251-07. Se formateó y verificó capacidad real.")
        self.txt_obs.setMinimumHeight(120)
        return self._card("5. Resultado y registro", [info, self.chk_reparado, self.chk_no_reparado, lbl_obs, self.txt_obs])

    def _ejecutar_staging(self):
        # Bug 4: validar que el repositorio esté anclado antes de hacer staging
        repo = repositorio.cargar_repo_anclado()
        if not repo.anclado:
            QMessageBox.warning(
                self, "Repositorio no anclado",
                "No hay un repositorio de firmware anclado.\n\n"
                "Ve a la pestaña Firmware y pulsa 'Seleccionar carpeta del repositorio' "
                "(la carpeta raíz debe contener el archivo .bdsolutions_root) antes de preparar el staging."
            )
            return
        try:
            rutas = self._herramientas_candidatas()
            caso_id = "caso_" + time.strftime("%Y%m%d_%H%M%S") + f"_{int(time.time() * 1_000_000) % 1_000_000:06d}"
            registro = repositorio.preparar_staging(
                caso_id, rutas, hashes=getattr(self, "_hash_por_ruta", None))
            self._ruta_staging = registro.get("carpeta") or repositorio.ruta_staging(caso_id)
            archivos = registro.get("archivos") or []
            omitidos = registro.get("omitidos") or []
            if archivos:
                nombres = "<br>".join("• " + a.get("nombre","") + f" <span style='color:#7FA893'>(SHA-256: { (a.get('sha256') or '')[:16] }…)</span>" for a in archivos[:8])
                msg = f"<b>Staging preparado.</b><br>Carpeta: <code>{self._ruta_staging}</code><br><br>{nombres}"
            else:
                msg = (f"<b>Carpeta de staging creada.</b><br><code>{self._ruta_staging}</code><br><br>"
                       "No se encontró un archivo de herramienta en el índice para copiar automáticamente. "
                       "Puedes copiar la herramienta manualmente a esta carpeta.")
            if omitidos:
                nombres_omit = "<br>".join("• " + o.get("nombre","") for o in omitidos[:8])
                msg += f"<br><br><b>Omitidos por colisión (ya existían en staging):</b><br>{nombres_omit}"
            self.lbl_staging_info.setText(msg)
            self.b_abrir_staging.setEnabled(True)
            try:
                ejecutables = [n for n in os.listdir(self._ruta_staging) if n.lower().endswith((".exe", ".msi", ".bat", ".cmd"))]
            except OSError:
                ejecutables = []
            self.b_lanzar.setEnabled(bool(ejecutables))
            if hasattr(self, 'b_abrir'):
                self.b_abrir.setEnabled(True)
            QMessageBox.information(self, "Staging preparado", "La carpeta de staging quedó lista.\n\n" + self._ruta_staging)
        except Exception as exc:
            QMessageBox.warning(self, "Staging", f"No se pudo preparar staging: {exc}")

    def _abrir_staging(self):
        try:
            carpeta = self._ruta_staging
            if not carpeta:
                base = nucleo.dir_datos_usuario()
                carpeta = os.path.join(base, "staging")
                os.makedirs(carpeta, exist_ok=True)
            if not os.path.isdir(carpeta):
                os.makedirs(carpeta, exist_ok=True)
            os.startfile(carpeta)
            # M2: rescanear ejecutables por si el usuario copió uno manualmente
            ejecutables = [
                n for n in os.listdir(carpeta)
                if n.lower().endswith((".exe", ".msi", ".bat", ".cmd"))
            ]
            self.b_lanzar.setEnabled(bool(ejecutables) and bool(self._ruta_staging))
        except Exception as exc:
            QMessageBox.warning(self, "Abrir carpeta", str(exc))

    def _lanzar_herramienta_staging(self):
        """Lanza el ejecutable de staging con cwd correcto (Bug 8).

        Si hay varios ejecutables, deja que el usuario elija en lugar de
        tomar siempre el primero alfabeticamente.
        """
        if not self._ruta_staging or not os.path.isdir(self._ruta_staging):
            QMessageBox.warning(self, "Staging vacío", "No hay carpeta de staging preparada.")
            return
        ejecutables = []
        for nombre in sorted(os.listdir(self._ruta_staging)):
            if nombre.lower().endswith((".exe", ".msi", ".bat", ".cmd")):
                ejecutables.append(os.path.join(self._ruta_staging, nombre))
        if not ejecutables:
            QMessageBox.information(self, "Sin ejecutable",
                                    "No se encontró un ejecutable en la carpeta de staging.")
            return
        if len(ejecutables) == 1:
            exe = ejecutables[0]
        else:
            nombres = [os.path.basename(e) for e in ejecutables]
            elegido, ok = QInputDialog.getItem(
                self, "Elegir herramienta",
                "Hay varios ejecutables en staging. Selecciona uno:",
                nombres, 0, False)
            if not ok:
                return
            exe = ejecutables[nombres.index(elegido)]
        try:
            ok = repositorio.lanzar_con_cwd(exe, self._ruta_staging)
            if not ok:
                QMessageBox.warning(self, "Error", "No se pudo lanzar la herramienta.")
        except Exception as exc:
            QMessageBox.warning(self, "Error al lanzar", str(exc))

    def ir_siguiente(self):
        if self.paso_actual == 0 and not self.chk_respaldo.isChecked():
            QMessageBox.warning(self, "Respaldo requerido", "Debes confirmar el respaldo antes de continuar.")
            return
        # Bug 7: no permitir saltar el paso de staging (paso 3, índice 2)
        if self.paso_actual == 2 and not self._ruta_staging:
            QMessageBox.warning(
                self, "Paso requerido",
                "Debes preparar el staging (Paso 3) antes de continuar. "
                "Haz clic en 'Preparar staging y calcular SHA-256'."
            )
            return
        if self.paso_actual < 4:
            self.paso_actual += 1
            self.stack.setCurrentIndex(self.paso_actual)
            self.progress.setValue(self.paso_actual + 1)
            self._actualizar_botones()
        else:
            self.accept()

    def ir_anterior(self):
        if self.paso_actual > 0:
            self.paso_actual -= 1
            self.stack.setCurrentIndex(self.paso_actual)
            self.progress.setValue(self.paso_actual + 1)
            self._actualizar_botones()

    def _actualizar_botones(self):
        self.b_ant.setEnabled(self.paso_actual > 0)
        en_ultimo = self.paso_actual == 4
        self.b_sig.setText("Finalizar y guardar" if en_ultimo else "Siguiente →")
        self.b_sig.setEnabled(not (self.paso_actual == 0 and not self.chk_respaldo.isChecked()))
        titulos = [
            "Verificación de respaldo y seguridad",
            "Diagnóstico y solución sugerida",
            "Preparación en staging (SHA-256)",
            "Ejecución manual guiada",
            "Resultado y registro",
        ]
        self.lbl_paso.setText(f"PASO {self.paso_actual + 1} DE 5")
        self.lbl_titulo.setText(titulos[self.paso_actual])

    def accept(self):
        if self.paso_actual < 4:
            self.ir_siguiente()
            return
        # A1: validar que al menos un checkbox de resultado esté marcado
        if not self.chk_reparado.isChecked() and not self.chk_no_reparado.isChecked():
            QMessageBox.warning(
                self, "Resultado requerido",
                "Debes indicar si la memoria USB fue reparada o no antes de continuar."
            )
            return
        try:
            res = "reparado" if self.chk_reparado.isChecked() else "no_reparado"
            obs = self.txt_obs.toPlainText().strip()
            reg = {
                "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
                "resultado": res,
                "observaciones": obs,
                "staging": self._ruta_staging,
                "caso": self.datos_caso,
            }
            dir_user = nucleo.dir_datos_usuario()
            os.makedirs(dir_user, exist_ok=True)
            log_path = os.path.join(dir_user, "reparaciones.jsonl")
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(reg, ensure_ascii=False) + "\n")
            # A2: solo cerrar el diálogo si el registro se guardó correctamente
            super().accept()
        except Exception as exc:
            QMessageBox.warning(
                self, "Error al guardar registro",
                f"No se pudo escribir el registro de reparación:\n{exc}"
            )
