# -*- coding: utf-8 -*-
"""Ranking de herramientas por controlador (Fase 5).

Reglas:
- Normaliza nombres de herramienta para agrupar variantes obvias.
- Denominador = Reparado + No reparado (excluye "En proceso").
- Wilson 95% (z=1.96) como score principal; mínimo 5 casos concluidos.
"""

from __future__ import annotations

import math
import re
import unicodedata

Z_95 = 1.96
MIN_CASOS = 5


def _norm(texto):
    t = str(texto or "").strip().lower()
    t = unicodedata.normalize("NFKD", t)
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = t.replace("  ", " ")
    return " ".join(t.split())


def normalizar_herramienta(nombre):
    """Normaliza nombre de herramienta para agrupar variantes."""
    n = _norm(nombre)
    if not n:
        return ""
    # quitar extensiones/comunes
    n = re.sub(r"\.(exe|zip|rar|7z)$", "", n)
    # normalizar separadores
    n = n.replace("_", " ").replace("-", " ")
    n = re.sub(r"\s+", " ", n).strip()
    # colapsar versiones simples tipo "v2 03" / "2.03" como sufijo separado
    # pero conservar base: "sm32x test v2 03.00.00" -> "sm32x test"
    # mantenemos tokenización suave: quitar "version" palabra
    n = re.sub(r"\bversion\b", " ", n)
    n = re.sub(r"\s+", " ", n).strip()

    # alias conocidos (base)
    alias = {
        "sm32xtest": "sm32xtest",
        "sm32x test": "sm32xtest",
        "sm2256 mp tool": "sm2256 mp tool",
        "sm2258 mp tool": "sm2258 mp tool",
        "sm2259aa mp tool": "sm2259aa mp tool",
        "smi mass production tool": "smi mass production tool",
        "chipsbank umptool": "chipsbank umptool",
        "chipsbank ap tool": "chipsbank ap tool",
        "phison mpall": "phison mpall",
        "alcor mp": "alcor mp",
        "alcor mass production": "alcor mp",
        "skymedi mp tool": "skymedi mp tool",
        "innostor is903 mp package": "innostor is903 mp package",
        "sandisk usb repair tool": "sandisk usb repair tool",
        "sd formatter": "sd formatter",
    }
    compact = n.replace(" ", "")
    if compact in alias:
        return alias[compact]
    if n in alias:
        return alias[n]

    # quitar sufijos de versión largos al final para agrupar
    base = re.sub(r"(\s+v?\d+(?:[ .]\d+){0,6})+$", "", n).strip()
    if base:
        # si queda muy corto, conservar original normalizado
        if len(base) < 4:
            base = n
    else:
        base = n
    base = re.sub(r"\s+", " ", base).strip()

    if base.replace(" ", "") in alias:
        return alias[base.replace(" ", "")]
    if base in alias:
        return alias[base]
    return base


def _wilson_lower_bound(ok, n, z=Z_95):
    """Límite inferior Wilson para proporción ok/n."""
    if n <= 0:
        return 0.0
    phat = ok / n
    z2 = z * z
    denom = 1 + (z2 / n)
    center = phat + (z2 / (2 * n))
    margin = z * math.sqrt((phat * (1 - phat) / n) + (z2 / (4 * n * n)))
    return max(0.0, (center - margin) / denom)


def _wilson_upper_bound(ok, n, z=Z_95):
    if n <= 0:
        return 0.0
    phat = ok / n
    z2 = z * z
    denom = 1 + (z2 / n)
    center = phat + (z2 / (2 * n))
    margin = z * math.sqrt((phat * (1 - phat) / n) + (z2 / (4 * n * n)))
    return min(1.0, (center + margin) / denom)


def resumir_filas(filas, minimo=MIN_CASOS):
    """Recibe filas con claves controlador,herramienta,estado.

    Devuelve dict por (controlador_norm, herramienta_norm) con conteos.
    """
    grupos = {}
    for r in filas or []:
        ctrl = str(r.get("controlador") or "").strip()
        herr = str(r.get("herramienta") or "").strip()
        estado = str(r.get("estado") or "").strip().lower()
        if not ctrl or not herr:
            continue
        ctrl_norm = _norm(ctrl)
        herr_norm = normalizar_herramienta(herr)
        if not herr_norm:
            herr_norm = _norm(herr)
        key = (ctrl_norm, herr_norm)
        g = grupos.setdefault(key, {
            "controlador": ctrl,
            "controlador_norm": ctrl_norm,
            "herramienta": herr,
            "herramienta_norm": herr_norm,
            "reparado": 0,
            "no_reparado": 0,
            "en_proceso": 0,
        })
        # conservar nombre más "bonito" (más largo / con mayúsculas)
        if len(herr) > len(g["herramienta"]):
            g["herramienta"] = herr
        if len(ctrl) > len(g["controlador"]):
            g["controlador"] = ctrl

        if estado == "reparado":
            g["reparado"] += 1
        elif estado == "no reparado":
            g["no_reparado"] += 1
        elif estado in ("en proceso", "en_proceso", "proceso"):
            g["en_proceso"] += 1
        else:
            # estado desconocido: no cuenta en denominador concluyente
            pass

    out = []
    for g in grupos.values():
        total_concluido = g["reparado"] + g["no_reparado"]
        total = total_concluido + g["en_proceso"]
        ok = g["reparado"]
        tasa = (ok / total_concluido) if total_concluido else 0.0
        wilson = _wilson_lower_bound(ok, total_concluido, Z_95) if total_concluido else 0.0
        wilson_hi = _wilson_upper_bound(ok, total_concluido, Z_95) if total_concluido else 0.0
        out.append({
            **g,
            "total": total,
            "total_concluido": total_concluido,
            "tasa_exito": tasa,
            "wilson": wilson,
            "wilson_hi": wilson_hi,
            "confianza": "alta" if total_concluido >= 20 else ("media" if total_concluido >= minimo else "baja"),
            "suficiente_muestra": total_concluido >= minimo,
        })
    return out


def ranking_global(filas, minimo=MIN_CASOS, limite=None):
    """Ranking global por herramienta (sin separar controlador)."""
    # reusar resumir_filas pero forzando controlador común
    filas2 = []
    for r in filas or []:
        x = dict(r)
        x["controlador"] = "__global__"
        filas2.append(x)
    items = resumir_filas(filas2, minimo=minimo)
    for it in items:
        it["controlador"] = ""
        it["controlador_norm"] = "__global__"
    items.sort(key=lambda x: (-x["wilson"], -x["total_concluido"], -x["tasa_exito"], x["herramienta_norm"]))
    if limite:
        items = items[:limite]
    return items


def ranking_por_controlador(filas, controlador=None, minimo=MIN_CASOS, limite=None):
    items = resumir_filas(filas, minimo=minimo)
    if controlador:
        c = _norm(controlador)
        items = [x for x in items if x["controlador_norm"] == c]
    # ordenar por controlador y luego score
    items.sort(key=lambda x: (x["controlador_norm"], -x["wilson"], -x["total_concluido"], -x["tasa_exito"], x["herramienta_norm"]))
    if limite:
        items = items[:limite]
    return items


def mejor_por_controlador(filas, minimo=MIN_CASOS):
    """Devuelve la mejor herramienta por controlador (si hay muestra suficiente)."""
    items = ranking_por_controlador(filas, minimo=minimo)
    best = {}
    for it in items:
        c = it["controlador_norm"]
        if c not in best:
            # priorizar suficiente muestra
            best[c] = it
            continue
        cur = best[c]
        # si el actual no tiene muestra suficiente pero este sí, reemplazar
        if (not cur["suficiente_muestra"]) and it["suficiente_muestra"]:
            best[c] = it
    # convertir a lista ordenada
    out = list(best.values())
    out.sort(key=lambda x: (x["controlador"].lower(), -x["suficiente_muestra"], -x["wilson"], -x["total_concluido"]))
    return out


def formato_pct(valor):
    return f"{valor * 100:.0f}%"
