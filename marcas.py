# -*- coding: utf-8 -*-
"""Catálogo de marcas y normalización (Fase 4).

Mantiene un catálogo local (JSON-friendly) usado para enriquecer la pestaña
Marcas sin romper la BD existente. La BD sigue siendo la fuente de verdad.
"""

from __future__ import annotations

import json
import os
import unicodedata

# Catálogo base (puede crecer). Clave = nombre normalizado.
CATALOGO_BASE = [
    {"nombre": "Kingston", "tipo": "USB/SD/SSD", "pais": "Estados Unidos", "web": "https://www.kingston.com", "confianza": 4},
    {"nombre": "SanDisk", "tipo": "USB/SD/SSD", "pais": "Estados Unidos", "web": "https://www.westerndigital.com", "confianza": 4},
    {"nombre": "Samsung", "tipo": "USB/SD/SSD", "pais": "Corea del Sur", "web": "https://www.samsung.com", "confianza": 5},
    {"nombre": "ADATA", "tipo": "USB/SD/SSD", "pais": "Taiwán", "web": "https://www.adata.com", "confianza": 4},
    {"nombre": "Transcend", "tipo": "USB/SD/SSD", "pais": "Taiwán", "web": "https://www.transcend-info.com", "confianza": 4},
    {"nombre": "Corsair", "tipo": "USB/SSD", "pais": "Estados Unidos", "web": "https://www.corsair.com", "confianza": 4},
    {"nombre": "PNY", "tipo": "USB/SD", "pais": "Estados Unidos", "web": "https://www.pny.com", "confianza": 3},
    {"nombre": "Verbatim", "tipo": "USB/SD", "pais": "Japón/EE.UU.", "web": "https://www.verbatim.com", "confianza": 3},
    {"nombre": "Lexar", "tipo": "USB/SD/SSD", "pais": "Estados Unidos", "web": "https://www.lexar.com", "confianza": 4},
    {"nombre": "Toshiba/Kioxia", "tipo": "USB/SD/SSD", "pais": "Japón", "web": "https://www.kioxia.com", "confianza": 5},
    {"nombre": "Sony", "tipo": "USB/SD", "pais": "Japón", "web": "https://www.sony.com", "confianza": 4},
    {"nombre": "HP", "tipo": "USB", "pais": "Estados Unidos", "web": "https://www.hp.com", "confianza": 3},
    {"nombre": "Patriot", "tipo": "USB/SSD", "pais": "Estados Unidos", "web": "https://www.patriotmemory.com", "confianza": 3},
    {"nombre": "Silicon Power", "tipo": "USB/SD/SSD", "pais": "Taiwán", "web": "https://www.silicon-power.com", "confianza": 3},
    {"nombre": "TeamGroup", "tipo": "USB/SD/SSD", "pais": "Taiwán", "web": "https://www.teamgroupinc.com", "confianza": 4},
    {"nombre": "Goodram", "tipo": "USB/SSD", "pais": "Polonia", "web": "https://www.goodram.com", "confianza": 3},
    {"nombre": "Apacer", "tipo": "USB/SD/SSD", "pais": "Taiwán", "web": "https://www.apacer.com", "confianza": 3},
    {"nombre": "Strontium", "tipo": "USB/SD", "pais": "Singapur", "web": "https://www.strontium.biz", "confianza": 2},
    {"nombre": "Netac", "tipo": "USB/SSD", "pais": "China", "web": "https://www.netac.com", "confianza": 2},
    {"nombre": "Kioxia", "tipo": "USB/SD/SSD", "pais": "Japón", "web": "https://www.kioxia.com", "confianza": 5},
    {"nombre": "Intenso", "tipo": "USB/SD", "pais": "Alemania", "web": "https://www.intenso.de", "confianza": 2},
    {"nombre": "Generic/NoName", "tipo": "USB/SD", "pais": "-", "web": "", "confianza": 1},
]

_ALIASES = {
    "sandisk": "SanDisk", "sandisk cruzer": "SanDisk", "kingston": "Kingston",
    "kingston datatraveler": "Kingston", "adata": "ADATA", "adate": "ADATA",
    "samsung": "Samsung", "toshiba": "Toshiba/Kioxia", "kioxia": "Kioxia",
    "hp": "HP", "hewlett packard": "HP", "pny": "PNY", "lexar": "Lexar",
    "corsair": "Corsair", "transcend": "Transcend", "sony": "Sony",
    "verbatim": "Verbatim", "patriot": "Patriot", "silicon power": "Silicon Power",
    "sp": "Silicon Power", "team": "TeamGroup", "team group": "TeamGroup",
    "teamgroup": "TeamGroup", "goodram": "Goodram", "apacer": "Apacer",
    "netac": "Netac", "intenso": "Intenso", "generic": "Generic/NoName",
    "generica": "Generic/NoName", "sin marca": "Generic/NoName",
}


def _norm(texto):
    t = str(texto or "").strip().lower()
    t = unicodedata.normalize("NFKD", t)
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return " ".join(t.split())


def normalizar_nombre(nombre):
    n = _norm(nombre)
    if not n:
        return ""
    return _ALIASES.get(n, str(nombre).strip())


def catalogo():
    """Devuelve el catálogo base como lista de dicts."""
    return [dict(x) for x in CATALOGO_BASE]


def por_nombre(nombre):
    objetivo = _norm(normalizar_nombre(nombre))
    for item in CATALOGO_BASE:
        if _norm(item["nombre"]) == objetivo:
            return dict(item)
    return None


def enriquecer_marcas_bd(filas, incluir_catalogo=False):
    """Enriquece filas de BD (nombre,pais_origen,sitio_web,confiabilidad).

    No modifica la BD: solo devuelve filas listas para UI.
    Por defecto NO agrega marcas solo-catálogo (para no romper conteos de BD).
    """
    out = []
    vistos = set()
    for r in filas or []:
        nombre = str(r.get("nombre") or "").strip()
        if not nombre:
            continue
        clave = _norm(nombre)
        vistos.add(clave)
        cat = por_nombre(nombre)
        conf = r.get("confiabilidad")
        if conf is None or conf == "":
            conf = cat.get("confianza") if cat else 0
        try:
            conf = int(conf)
        except Exception:
            conf = 0
        out.append({
            "nombre": nombre,
            "pais_origen": r.get("pais_origen") or (cat.get("pais") if cat else ""),
            "sitio_web": r.get("sitio_web") or (cat.get("web") if cat else ""),
            "confiabilidad": conf,
            "tipo": (cat.get("tipo") if cat else ""),
            "en_catalogo": bool(cat),
            "solo_catalogo": False,
        })
    if incluir_catalogo:
        for item in CATALOGO_BASE:
            clave = _norm(item["nombre"])
            if clave in vistos:
                continue
            out.append({
                "nombre": item["nombre"],
                "pais_origen": item["pais"],
                "sitio_web": item["web"],
                "confiabilidad": item["confianza"],
                "tipo": item.get("tipo", ""),
                "en_catalogo": True,
                "solo_catalogo": True,
            })
    out.sort(key=lambda x: (_norm(x.get("nombre", ""))))
    return out


def filtrar_marcas(filas, texto=""):
    t = _norm(texto)
    if not t:
        return list(filas or [])
    res = []
    for r in filas or []:
        blob = " ".join([
            str(r.get("nombre") or ""),
            str(r.get("pais_origen") or ""),
            str(r.get("sitio_web") or ""),
            str(r.get("tipo") or ""),
        ])
        if t in _norm(blob):
            res.append(r)
    return res


def contar_por_estado(filas):
    total = len(filas or [])
    en_bd = sum(1 for r in (filas or []) if not r.get("solo_catalogo"))
    solo_cat = total - en_bd
    return {"total": total, "en_bd": en_bd, "solo_catalogo": solo_cat}
