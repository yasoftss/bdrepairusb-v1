# -*- coding: utf-8 -*-
"""
Índice de herramientas del repositorio (Fase 6 - T6).

Escanea el repositorio de firmware en busca de herramientas (.exe, .zip, .rar, ...)
y genera:

* indice_herramientas.json: catálogo de herramientas con ruta relativa, tamaño,
  SHA-256, familia de controlador y huella (mtime_ns, size) para escaneo incremental.
* mapeos.json: familias de controlador -> lista de herramientas disponibles.

Todo es de solo lectura sobre el repositorio: nunca se ejecuta ni se modifica nada
allí.

Rendimiento
-----------
* Escaneo incremental: solo se recalcula el SHA-256 de los archivos nuevos o
  modificados; el resto reutiliza el hash persistido. La detección de cambios es
  barata (os.stat: mtime_ns + size) y no lee el contenido.
* Caché en proceso (_INDICE_CACHE): evita repetir el recorrido y la lectura del
  JSON dentro de la misma sesión.
* Caché del JSON persistido (_JSON_CACHE): evita reparsear el JSON si no cambió.
"""

from __future__ import annotations

import os
from typing import Callable, Optional

from repositorio import (
    CARPETA_STAGING,
    RUTA_INDICE,
    RUTA_MAPEOS,
    FAMILIAS_POR_CARPETA,
    EXTENSIONES_HERRAMIENTA,
    _escribir_json,
    _leer_json,
    RepoAnclado,
    detectar_repo,
    sha256_fichero,
    ruta_relativa_desde_repo,
)

# Claves internas de huella. Se persisten en el JSON para detectar cambios sin
# leer el contenido; se ocultan a los consumidores externos.
_MTIME_KEY = "_mtime_ns"
_SIZE_KEY = "_size"

# Caché en proceso: ruta absoluta del repo -> (herramientas, mapeos).
_INDICE_CACHE: dict[str, tuple[list, dict]] = {}

# Caché de lectura del JSON persistido: (huella de ficheros, herramientas, mapeos).
_JSON_CACHE: list = []

# Claves de familia en minúsculas, precomputadas para no repetir lower() en cada
# segmento de ruta de cada archivo.
_FAMILIAS_KEYS = tuple((k.lower(), v) for k, v in FAMILIAS_POR_CARPETA.items())


def _inferir_familia(ruta_relativa: str) -> str:
    """Infere la familia de controlador a partir de cualquier parte de la ruta.

    Revisa cada segmento de la ruta relativa (no solo la primera carpeta) para
    encontrar palabras clave de familia (Phison, Alcor, Silicon Motion, etc.).
    Esto permite detectar la familia incluso cuando la herramienta esta dentro
    de carpetas genéricas como "Controladores mas populares", "raros" o "viejos".
    """
    partes = ruta_relativa.replace("\\", "/").split("/")
    if not partes:
        return ""
    for parte in partes:
        p = parte.lower()
        for clave, familia in _FAMILIAS_KEYS:
            if clave in p:
                return familia
    # Si el archivo está en la raíz no hay carpeta de la que inferir familia;
    # devolver el propio nombre de archivo contaminaría los mapeos.
    if len(partes) < 2:
        return ""
    return partes[0]


def _fingerprint(ruta_abs: str) -> Optional[tuple[int, int]]:
    """Devuelve (mtime_ns, size) de un archivo, o None si no es accesible."""
    try:
        st = os.stat(ruta_abs)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _limpiar_herramienta(h: dict) -> dict:
    """Devuelve una copia de la herramienta sin campos internos de huella."""
    return {k: v for k, v in h.items() if not k.startswith("_")}


def _escanear_interno(repo_ruta: str, previo_por_rel: dict, persistir: bool,
                      cancelar: Optional[Callable[[], bool]] = None) -> tuple[list, dict]:
    """Recorre el repositorio y reutiliza hashes de los archivos sin cambios.

    `cancelar` es una función opcional que, si devuelve True, aborta el escaneo
    sin persistir resultados parciales (devuelve (None, {})).
    Devuelve (herramientas_con_huella, mapeos).
    """
    herramientas: list[dict] = []
    mapeos: dict[str, list] = {}
    rehasheados = 0
    adoptadas = 0

    for raiz, dirs, archivos in os.walk(repo_ruta):
        if cancelar is not None and cancelar():
            return None, {}
        # Poda en el propio walk: no descender en carpetas ocultas (.git, etc.).
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))

        # Saltar carpetas ocultas (.git, etc.) pero NO la raiz ("."),
        # cuya ruta relativa es exactamente "." y nunca debe omitirse.
        partes_rel = os.path.relpath(raiz, repo_ruta).replace("\\", "/")
        if partes_rel != "." and partes_rel.startswith("."):
            continue

        for nombre_archivo in sorted(archivos):
            if cancelar is not None and cancelar():
                return None, {}
            if nombre_archivo.startswith("."):
                continue
            _, ext = os.path.splitext(nombre_archivo)
            if ext.lower() not in EXTENSIONES_HERRAMIENTA:
                continue

            ruta_abs = os.path.join(raiz, nombre_archivo)
            ruta_rel = os.path.relpath(ruta_abs, repo_ruta).replace("\\", "/")

            fp = _fingerprint(ruta_abs)
            if fp is None:
                continue
            mtime_ns, size = fp

            prev = previo_por_rel.get(ruta_rel)
            sin_cambios = (
                prev is not None
                and prev.get(_MTIME_KEY) == mtime_ns
                and prev.get(_SIZE_KEY) == size
                and bool(prev.get("sha256"))
            )
            # Migración desde el índice antiguo (sin huella): si el tamaño coincide
            # se conserva el SHA-256 ya calculado y se le adjunta la huella actual,
            # evitando releer varios GB en el primer arranque tras actualizar.
            migrable = (
                prev is not None
                and not sin_cambios
                and _MTIME_KEY not in prev
                and bool(prev.get("sha256"))
                and int(prev.get("tamano") or 0) == size
            )
            if sin_cambios or migrable:
                # Reusar hash y metadatos sin abrir el archivo.
                herramienta = dict(prev)
                herramienta["ruta_absoluta"] = ruta_abs
                herramienta["tamano"] = size
                herramienta["ruta_relativa"] = ruta_rel
                herramienta[_MTIME_KEY] = mtime_ns
                herramienta[_SIZE_KEY] = size
                if migrable:
                    adoptadas += 1
            else:
                # Archivo nuevo o modificado: único caso en que se calcula SHA-256.
                familia = _inferir_familia(ruta_rel)
                herramienta = {
                    "nombre": nombre_archivo,
                    "archivo": nombre_archivo,
                    "ruta_relativa": ruta_rel,
                    "ruta_absoluta": ruta_abs,
                    "extension": ext.lower(),
                    "tamano": size,
                    "sha256": sha256_fichero(ruta_abs),
                    "familia": familia,
                    "carpeta": os.path.basename(raiz),
                    _MTIME_KEY: mtime_ns,
                    _SIZE_KEY: size,
                }
                rehasheados += 1

            herramientas.append(herramienta)

            familia = herramienta.get("familia")
            if familia:
                mapeos.setdefault(familia, []).append({
                    "nombre": herramienta["nombre"],
                    "archivo": herramienta["archivo"],
                    "ruta_relativa": herramienta["ruta_relativa"],
                    "sha256": herramienta["sha256"],
                })

    publicas = [_limpiar_herramienta(h) for h in herramientas]

    # Persistir solo si hubo algo que actualizar: archivos rehasheados, altas/bajas
    # respecto al índice previo o índice inexistente en disco.
    rutas_previas = set(previo_por_rel)
    rutas_actuales = {h["ruta_relativa"] for h in publicas}
    hubo_cambios = bool(rehasheados) or bool(adoptadas) or rutas_previas != rutas_actuales
    if persistir and (hubo_cambios or not os.path.exists(RUTA_INDICE)):
        # Se persiste CON la huella (_mtime_ns/_size) para que el próximo
        # arranque pueda hacer escaneo incremental sin re-hashear.
        _escribir_json(RUTA_INDICE, herramientas)
        _escribir_json(RUTA_MAPEOS, mapeos)
        _JSON_CACHE.clear()

    return publicas, mapeos


def escanear_repositorio(repo_ruta: str, forzar: bool = False,
                         persistir: bool = True,
                         cancelar: Optional[Callable[[], bool]] = None) -> tuple[list, dict]:
    """Escanea el repositorio y devuelve (lista de herramientas, mapeos).

    El escaneo es **incremental**: compara la huella (mtime_ns, size) de cada
    archivo contra el índice persistido y solo recalcula SHA-256 de los archivos
    nuevos o modificados.

    * `forzar=False`: usa la caché en proceso si existe; si no, escaneo incremental.
    * `forzar=True`: ignora caché e índice previo y recalcula todos los SHA-256.
    * `persistir=True`: guarda el índice actualizado si hubo cambios.

    `repo_ruta` es la ruta absoluta anclada del repositorio.
    """
    if not repo_ruta or not os.path.isdir(repo_ruta):
        return [], {}

    cache_key = os.path.abspath(repo_ruta)
    if not forzar and cache_key in _INDICE_CACHE:
        herramientas_cached, mapeos_cached = _INDICE_CACHE[cache_key]
        return list(herramientas_cached), mapeos_cached

    previo_por_rel: dict[str, dict] = {}
    if not forzar:
        previas, _mapeos_previos = _leer_indice_desde_disco()
        for h in previas:
            # Normalizar a "/" para casar con las rutas nuevas y con índices
            # antiguos guardados con "\".
            rel = (h.get("ruta_relativa") or "").replace("\\", "/")
            if rel:
                previo_por_rel[rel] = h

    publicas, mapeos = _escanear_interno(repo_ruta, previo_por_rel, persistir,
                                         cancelar=cancelar)
    if publicas is None:
        return [], {}
    _INDICE_CACHE[cache_key] = (publicas, mapeos)
    return list(publicas), mapeos


def refrescar_indice(repo_ruta: str, persistir: bool = True,
                     cancelar: Optional[Callable[[], bool]] = None) -> tuple[list, dict]:
    """Escaneo incremental ignorando la caché en proceso.

    Pensado para el botón "Reescanear / Actualizar índice": detecta archivos
    nuevos, borrados o modificados sin re-hashear los que no cambiaron.
    """
    invalidar_cache(repo_ruta)
    return escanear_repositorio(repo_ruta, forzar=False, persistir=persistir,
                                cancelar=cancelar)


def _leer_indice_desde_disco() -> tuple[list, dict]:
    """Lee índice y mapeos del JSON persistido, con caché por huella del fichero."""
    try:
        st_i = os.stat(RUTA_INDICE)
        huella = (st_i.st_mtime_ns, st_i.st_size)
    except OSError:
        huella = None
    if huella is not None and _JSON_CACHE and _JSON_CACHE[0] == huella:
        return _JSON_CACHE[1], _JSON_CACHE[2]

    herramientas = _leer_json(RUTA_INDICE, [])
    mapeos = _leer_json(RUTA_MAPEOS, {})
    _JSON_CACHE[:] = [huella, herramientas, mapeos]
    return herramientas, mapeos


def cargar_indice_persistido() -> tuple[list, dict]:
    """Devuelve el índice persistido sin tocar el repositorio (lectura rápida)."""
    herramientas, mapeos = _leer_indice_desde_disco()
    return [_limpiar_herramienta(h) for h in herramientas], mapeos


def cargar_indice(repo_ruta: Optional[str] = None) -> tuple[list, dict]:
    """Carga el índice y mapeos.

    Si se pasa `repo_ruta` y la carpeta existe, usa el escaneo incremental con
    caché en proceso (si ya se escaneó en esta sesión es instantáneo). Si no se
    pasa ruta, devuelve el índice persistido sin tocar el repositorio.
    """
    if repo_ruta and os.path.isdir(repo_ruta):
        return escanear_repositorio(repo_ruta, forzar=False)
    return cargar_indice_persistido()


def cargar_indice_en_memoria(repo_ruta: Optional[str] = None) -> tuple[list, dict]:
    """Devuelve el índice sin escanear el repositorio.

    Usa la caché en proceso si el repo ya fue escaneado en esta sesión; si no,
    devuelve el índice persistido. Nunca bloquea con un recorrido de disco.
    """
    if repo_ruta:
        clave = os.path.abspath(repo_ruta)
        if clave in _INDICE_CACHE:
            herramientas_cached, mapeos_cached = _INDICE_CACHE[clave]
            return list(herramientas_cached), mapeos_cached
    return cargar_indice_persistido()


def invalidar_cache(repo_ruta: Optional[str] = None) -> None:
    """Invalida la caché en proceso. Si se pasa repo_ruta, solo esa entrada."""
    if repo_ruta is None:
        _INDICE_CACHE.clear()
    else:
        _INDICE_CACHE.pop(os.path.abspath(repo_ruta), None)


def guardar_indice(herramientas: list, mapeos: dict) -> None:
    """Persiste indice_herramientas.json y mapeos.json (forzando escritura)."""
    _escribir_json(RUTA_INDICE, herramientas)
    _escribir_json(RUTA_MAPEOS, mapeos)
    _JSON_CACHE.clear()
    _INDICE_CACHE.clear()


def indice_por_controlador(herramientas: list, controlador: str) -> list:
    """Filtra herramientas cuyo nombre o familia coincide con un controlador."""
    if not controlador:
        return herramientas
    ctl = controlador.lower()
    resultado = []
    for h in herramientas:
        hay = (
            ctl in h.get("nombre", "").lower()
            or ctl in h.get("familia", "").lower()
            or ctl in h.get("carpeta", "").lower()
        )
        if hay:
            resultado.append(h)
    return resultado


def buscar_herramientas(herramientas: list, texto: str) -> list:
    """Búsqueda libre por nombre, familia o carpeta."""
    if not texto:
        return herramientas
    t = texto.lower()
    return [
        h for h in herramientas
        if t in h.get("nombre", "").lower()
        or t in h.get("familia", "").lower()
        or t in h.get("carpeta", "").lower()
        or t in h.get("ruta_relativa", "").lower()
    ]
