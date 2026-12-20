# -*- coding: utf-8 -*-
r"""
Repositorio de firmware (Fase 6 - T6).

Anclaje del repositorio local de herramientas de reparación
(`H:/FIXUSB/Firmware por Marcas/` o similar) sin depender de la letra de unidad:

* Anclaje por Volume GUID de Windows + ruta relativa desde la raíz.
* Marcador `.bdsolutions_root` en la raíz del repositorio.
* Índice de herramientas y mapeos de familias de controlador en JSON.
* Staging por caso (`staging/<caso>\`) con checklist y SHA-256 al preparar.
* SOLO lectura/preparación: nunca ejecuta, flashea, eleva privilegios ni envía clics.

Los ficheros de estado viven en %LOCALAPPDATA%\BDSolutionsUSB\.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
from dataclasses import dataclass, asdict
from typing import Optional

APP_NAME = "BDSolutionsUSB"
MARCADOR_ROOT = ".bdsolutions_root"

# Extensiones de herramienta reconocidas en el repositorio
EXTENSIONES_HERRAMIENTA = (".exe", ".msi", ".bat", ".cmd", ".rar", ".zip", ".7z")

# Nombres de carpetas que indican familia de controlador (heurística de ruta)
FAMILIAS_POR_CARPETA = {
    "alcor": "Alcor",
    "phison": "Phison",
    "chipsbank": "Chipsbank",
    "cbm": "Chipsbank",
    "silicon": "Silicon Motion",
    "s motion": "Silicon Motion",
    "innostor": "Innostor",
    "realtek": "Realtek",
    "firstchip": "FirstChip",
    "fc": "FirstChip",
    "norelsys": "Norelsys",
    "initio": "Initio",
}


# --------------------------------------------------------------------------- rutas de estado

def _dir_datos_usuario() -> str:
    """Carpeta de estado de la app en %LOCALAPPDATA%\\BDSolutionsUSB."""
    base = os.environ.get("LOCALAPPDATA") or os.path.dirname(os.path.abspath(__file__))
    carpeta = os.path.join(base, APP_NAME)
    try:
        os.makedirs(carpeta, exist_ok=True)
    except OSError:
        pass
    return carpeta


def ruta_estado(nombre: str = "") -> str:
    """Ruta absoluta de un fichero de estado dentro de %LOCALAPPDATA%\\BDSolutionsUSB."""
    return os.path.join(_dir_datos_usuario(), nombre)


RUTA_REPOSITORIO = ruta_estado("repositorio.json")
RUTA_INDICE = ruta_estado("indice_herramientas.json")
RUTA_MAPEOS = ruta_estado("mapeos.json")
RUTA_REPARACIONES = ruta_estado("reparaciones.jsonl")
CARPETA_STAGING = ruta_estado("staging")


# --------------------------------------------------------------------------- utilidades JSON atómicas

def _leer_json(ruta: str, defecto):
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return defecto


def _escribir_json(ruta: str, datos) -> None:
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
    os.replace(tmp, ruta)


def _append_jsonl(ruta: str, registro: dict) -> None:
    with open(ruta, "a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")


# --------------------------------------------------------------------------- Volume GUID (Windows)

kernel32 = ctypes.windll.kernel32


def _obtener_volume_guid(ruta_raiz: str) -> Optional[str]:
    """Devuelve el Volume GUID Path de una ruta raíz (ej. \\\\?\\Volume{GUID}\\) o None."""
    try:
        buf = ctypes.create_unicode_buffer(260)
        # ruta_raiz debe terminar en backslash (ej. "H:\\")
        if not ruta_raiz.endswith("\\"):
            ruta_raiz += "\\"
        ok = kernel32.GetVolumeNameForVolumeMountPointW(ruta_raiz, buf, 260)
        if ok:
            return buf.value
    except Exception:
        pass
    return None


def _obtener_letra_desde_guid(volume_guid: str) -> Optional[str]:
    """Intenta recuperar la letra de unidad de un Volume GUID Path."""
    try:
        buf = ctypes.create_unicode_buffer(260)
        ok = kernel32.GetVolumePathNamesForVolumeNameW(volume_guid, buf, 260)
        if ok:
            for nombre in buf.value.split("\x00"):
                if nombre and len(nombre) >= 2 and nombre[1] == ":":
                    return nombre
    except Exception:
        pass
    return None


# --------------------------------------------------------------------------- modelo de datos

@dataclass
class RepoAnclado:
    """Estado del repositorio anclado."""
    anclado: bool = False
    ruta: str = ""
    ruta_relativa: str = ""
    volume_guid: str = ""
    letra: str = ""
    marcador: bool = False
    ultima_comprobacion: str = ""

    def a_dict(self) -> dict:
        return asdict(self)


@dataclass
class HerramientaIndex:
    """Entrada del índice de herramientas."""
    nombre: str = ""
    archivo: str = ""           # nombre de fichero
    ruta_relativa: str = ""     # ruta relativa desde la raíz del repo
    ruta_absoluta: str = ""     # ruta absoluta actual (puede cambiar si cambia letra)
    extension: str = ""
    tamano: int = 0
    sha256: str = ""
    familia: str = ""
    carpeta: str = ""

    def a_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------------------------- anclaje del repositorio

def detectar_repo(ruta_candidata: str) -> RepoAnclado:
    """Comprueba si una ruta es la raíz del repositorio (busca .bdsolutions_root).

    Devuelve un RepoAnclado con los datos de anclaje si encuentra el marcador.
    """
    resultado = RepoAnclado()
    if not ruta_candidata or not os.path.isdir(ruta_candidata):
        return resultado

    marcador = os.path.join(ruta_candidata, MARCADOR_ROOT)
    if not os.path.exists(marcador):
        return resultado

    drive = os.path.splitdrive(ruta_candidata)[0]
    volume_guid = _obtener_volume_guid(drive + "\\") if drive else None
    letra = _obtener_letra_desde_guid(volume_guid) if volume_guid else drive

    resultado.anclado = True
    resultado.ruta = os.path.abspath(ruta_candidata)
    resultado.ruta_relativa = ""
    resultado.volume_guid = volume_guid or ""
    resultado.letra = letra or drive
    resultado.marcador = True
    import datetime
    resultado.ultima_comprobacion = datetime.datetime.now().isoformat()
    return resultado


def anclar_repo(ruta: str, guardar: bool = True) -> RepoAnclado:
    """Ancla un repositorio y opcionalmente persiste repositorio.json.

    Lanza ValueError si la ruta no es válida o no contiene el marcador
    .bdsolutions_root (ya no falla en silencio).
    """
    info = detectar_repo(ruta)
    if not info.anclado:
        raise ValueError(
            "No se encontró el repositorio en '%s': falta el marcador %s"
            % (ruta, MARCADOR_ROOT)
        )
    if guardar:
        _escribir_json(RUTA_REPOSITORIO, info.a_dict())
    return info


def cargar_repo_anclado() -> RepoAnclado:
    """Carga el anclaje desde repositorio.json y verifica que siga accesible."""
    datos = _leer_json(RUTA_REPOSITORIO, {})
    if not datos.get("anclado"):
        return RepoAnclado()

    info = RepoAnclado(
        anclado=True,
        ruta=datos.get("ruta", ""),
        ruta_relativa=datos.get("ruta_relativa", ""),
        volume_guid=datos.get("volume_guid", ""),
        letra=datos.get("letra", ""),
        marcador=datos.get("marcador", False),
        ultima_comprobacion=datos.get("ultima_comprobacion", ""),
    )

    # Re-verificar accesibilidad (la letra puede haber cambiado)
    if info.ruta and os.path.isdir(info.ruta):
        return info
    # Intentar recuperar por volume GUID si la ruta directa falló
    if info.volume_guid:
        letra = _obtener_letra_desde_guid(info.volume_guid)
        if letra:
            try:
                nueva_ruta = os.path.join(letra, os.path.relpath(info.ruta, info.letra or letra))
            except ValueError:
                # Unidades de distinto volumen: no se puede calcular relpath.
                nueva_ruta = os.path.join(letra, os.path.basename(info.ruta)) if info.ruta else ""
            if nueva_ruta and os.path.isdir(nueva_ruta):
                info.ruta = nueva_ruta
                info.letra = letra
                return info
    return RepoAnclado()


def ruta_relativa_desde_repo(ruta_absoluta: str, repo: RepoAnclado) -> str:
    """Devuelve la ruta relativa de un fichero respecto a la raíz del repo."""
    if not repo.anclado or not repo.ruta:
        return ruta_absoluta
    try:
        return os.path.relpath(os.path.abspath(ruta_absoluta), repo.ruta)
    except ValueError:
        return ruta_absoluta


# --------------------------------------------------------------------------- SHA-256

def sha256_fichero(ruta: str) -> str:
    """Calcula el SHA-256 de un fichero (lee por bloques para no cargar todo en RAM)."""
    h = hashlib.sha256()
    try:
        with open(ruta, "rb") as f:
            for bloque in iter(lambda: f.read(1024 * 1024), b""):
                h.update(bloque)
    except OSError:
        return ""
    return h.hexdigest()


# --------------------------------------------------------------------------- staging por caso


def obtener_estado_repositorio() -> dict:
    """Estado amigable del repositorio anclado para mostrar en UI."""
    repo = cargar_repo_anclado()
    if not repo.anclado:
        return {
            "anclado": False,
            "ruta": "",
            "mensaje": "Sin repositorio anclado. Ve a la pestaña Firmware y pulsa 'Seleccionar carpeta del repositorio' (la carpeta raíz debe contener .bdsolutions_root).",
        }
    ruta = repo.ruta
    existe = bool(ruta and os.path.isdir(ruta))
    guid = repo.volume_guid or "—"
    rel = repo.ruta_relativa or "—"
    msg = "Repositorio anclado y disponible." if existe else "Repositorio anclado pero no disponible (conecta la unidad)."
    return {
        "anclado": True,
        "disponible": existe,
        "ruta": ruta,
        "volume_guid": guid,
        "ruta_relativa": rel,
        "mensaje": msg,
    }

def ruta_staging(caso_id: str) -> str:
    """Ruta de la carpeta de staging de un caso (%LOCALAPPDATA%\\BDSolutionsUSB\\staging\\<caso>)."""
    return os.path.join(CARPETA_STAGING, caso_id)


def preparar_staging(caso_id: str, archivos: list,
                     hashes: Optional[dict] = None) -> dict:
    """Copia archivos al staging de un caso y obtiene su SHA-256.

    `archivos` es una lista de rutas absolutas a ficheros del repositorio.
    `hashes` es un mapa opcional {ruta_origen: sha256} (normalmente tomado del
    índice de herramientas): si contiene un hash válido para el origen, se reusa
    en lugar de volver a leer el archivo copiado en staging.
    Devuelve un resumen con las rutas de staging y sus hashes, incluyendo
    los archivos omitidos por colisión (ya existen en staging).
    """
    carpeta = ruta_staging(caso_id)
    os.makedirs(carpeta, exist_ok=True)
    hashes = hashes or {}

    preparado = []
    omitidos = []
    for origen in archivos:
        origen_abs = os.path.abspath(origen) if origen else origen
        if not origen_abs or not os.path.isfile(origen_abs):
            continue
        nombre = os.path.basename(origen_abs)
        destino = os.path.join(carpeta, nombre)
        # Evitar sobrescritura silenciosa: si ya existe, se omite (colisión).
        if os.path.exists(destino):
            omitidos.append({
                "nombre": nombre,
                "origen": origen_abs,
                "motivo": "ya_existe_en_staging",
            })
            continue
        try:
            shutil.copy2(origen_abs, destino)
        except (OSError, shutil.Error):
            continue
        # Reusar el SHA-256 del índice si lo tenemos; si no, calcularlo del destino.
        sha = hashes.get(origen_abs) or hashes.get(origen) or ""
        if not sha:
            sha = sha256_fichero(destino)
        preparado.append({
            "nombre": nombre,
            "origen": origen_abs,
            "destino": destino,
            "sha256": sha,
            "tamano": os.path.getsize(destino),
        })

    registro = {
        "caso_id": caso_id,
        "carpeta": carpeta,
        "archivos": preparado,
        "omitidos": omitidos,
        "preparado_en": __import__("datetime").datetime.now().isoformat(),
    }
    _append_jsonl(RUTA_REPARACIONES, {"tipo": "staging_preparado", **registro})
    return registro


def listar_staging() -> list:
    """Lista todas las carpetas de staging existentes."""
    if not os.path.isdir(CARPETA_STAGING):
        return []
    casos = []
    for nombre in sorted(os.listdir(CARPETA_STAGING)):
        ruta = os.path.join(CARPETA_STAGING, nombre)
        if os.path.isdir(ruta):
            casos.append({"caso_id": nombre, "ruta": ruta})
    return casos


# --------------------------------------------------------------------------- abrir carpeta / lanzar con cwd

def abrir_carpeta(ruta: str) -> bool:
    """Abre una carpeta en el Explorador de Windows (solo lectura, sin ejecutar)."""
    try:
        os.startfile(ruta)  # type: ignore[attr-defined]
        return True
    except Exception:
        return False


def lanzar_con_cwd(ruta_ejecutable: str, cwd: str, args: Optional[list] = None) -> bool:
    """Lanza un .exe con cwd correcto sin elevar privilegios ni enviar clics.

    Devuelve True si se pudo iniciar el proceso (no espera su finalización).
    """
    import subprocess
    try:
        if args is None:
            args = []
        subprocess.Popen([ruta_ejecutable] + args, cwd=cwd,
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
        return True
    except Exception:
        return False
