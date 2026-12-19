# -*- coding: utf-8 -*-
"""
Índice de herramientas del repositorio (Fase 6 - T6).

Escanea el repositorio de firmware en busca de herramientas (.exe, .zip, .rar, ...)
y genera:

* indice_herramientas.json: catálogo de herramientas con ruta relativa, tamaño,
  SHA-256 y familia de controlador inferida de la carpeta contenedora.
* mapeos.json: familias de controlador -> lista de herramientas disponibles.

Todo es de solo lectura sobre el repositorio: nunca se ejecuta ni se modifica nada
allí.
"""

from __future__ import annotations

import json
import os
from typing import Optional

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
        for clave, familia in FAMILIAS_POR_CARPETA.items():
            if clave in p:
                return familia
    # Si el archivo está en la raíz no hay carpeta de la que inferir familia;
    # devolver el propio nombre de archivo contaminaría los mapeos.
    if len(partes) < 2:
        return ""
    return partes[0]


def escanear_repositorio(repo_ruta: str) -> tuple[list, dict]:
    """Escanea el repositorio y devuelve (lista de herramientas, mapeos).

    `repo_ruta` es la ruta absoluta anclada del repositorio.
    """
    herramientas = []
    mapeos = {}

    if not repo_ruta or not os.path.isdir(repo_ruta):
        return herramientas, mapeos

    for raiz, _dirs, archivos in os.walk(repo_ruta):
        # Saltar carpetas ocultas (.git, etc.) pero NO la raiz ("."),
        # cuya ruta relativa es exactamente "." y nunca debe omitirse.
        partes_rel = os.path.relpath(raiz, repo_ruta).replace("\\", "/")
        if partes_rel != "." and partes_rel.startswith("."):
            continue

        for nombre_archivo in sorted(archivos):
            if nombre_archivo.startswith("."):
                continue
            _, ext = os.path.splitext(nombre_archivo)
            if ext.lower() not in EXTENSIONES_HERRAMIENTA:
                continue

            ruta_abs = os.path.join(raiz, nombre_archivo)
            ruta_rel = ruta_relativa_desde_repo(ruta_abs,
                                                RepoAnclado(anclado=True, ruta=repo_ruta))
            familia = _inferir_familia(ruta_rel)

            try:
                tamano = os.path.getsize(ruta_abs)
            except OSError:
                tamano = 0

            herramienta = {
                "nombre": nombre_archivo,
                "archivo": nombre_archivo,
                "ruta_relativa": ruta_rel,
                "ruta_absoluta": ruta_abs,
                "extension": ext.lower(),
                "tamano": tamano,
                "sha256": sha256_fichero(ruta_abs),
                "familia": familia,
                "carpeta": os.path.basename(raiz),
            }
            herramientas.append(herramienta)

            if familia:
                mapeos.setdefault(familia, []).append({
                    "nombre": nombre_archivo,
                    "archivo": nombre_archivo,
                    "ruta_relativa": ruta_rel,
                    "sha256": herramienta["sha256"],
                })

    return herramientas, mapeos


def guardar_indice(herramientas: list, mapeos: dict) -> None:
    """Persiste indice_herramientas.json y mapeos.json."""
    _escribir_json(RUTA_INDICE, herramientas)
    _escribir_json(RUTA_MAPEOS, mapeos)


def cargar_indice() -> tuple[list, dict]:
    """Carga el índice y mapeos desde JSON (devuelve listas vacías si no existen)."""
    herramientas = _leer_json(RUTA_INDICE, [])
    mapeos = _leer_json(RUTA_MAPEOS, {})
    return herramientas, mapeos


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
