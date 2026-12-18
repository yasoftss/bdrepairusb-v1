# -*- coding: utf-8 -*-
"""Regresión: licencias emitidas con el prefijo legado BDRepairUSB-1- deben seguir válidas.

Cubre la regresión de renombre donde PREFIJO cambió a BDSolutionsUSB-1- y
PREFIJO_LEGADO quedó definido pero sin usarse en validar_texto/_firma, y donde
dir_licencia() dejó de leer %LOCALAPPDATA%\\BDRepairUSB\\licencia.dat.
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import licencia  # noqa: E402

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


def _b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _firmar_con_prefijo(datos, prefijo):
    """Firma un payload con un prefijo dado (reproduce licencias ya emitidas)."""
    datos = dict(datos)
    funciones = datos.get("funciones", list(licencia.FUNCIONES))
    if not isinstance(funciones, (list, tuple)):
        funciones = list(funciones)
    datos["funciones"] = list(funciones)
    json_txt = json.dumps(datos, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"))
    blob = _b64(json_txt.encode("utf-8"))
    mac = hmac.new(
        licencia._SECRETO,
        (prefijo + blob).encode("ascii", "ignore"),
        hashlib.sha256,
    ).hexdigest()[:32].upper()
    return prefijo + blob + "." + mac


print("== prefijos declarados ==")
check("prefijo actual definido", licencia.PREFIJO == "BDSolutionsUSB-1-", licencia.PREFIJO)
check("prefijo legado definido", licencia.PREFIJO_LEGADO == "BDRepairUSB-1-", licencia.PREFIJO_LEGADO)

print("== licencia legada valida (misma maquina, no caducada) ==")
datos_legacy = {
    "v": 1,
    "titular": "Yasser Perez",
    "ci": "00000000000",
    "tarjeta": "7335",
    "emitida": "2025-10-05",
    "caduca": time.strftime("%Y-%m-%d", time.localtime(time.time() + 300 * 86400)),
    "dias": 365,
    "maquina": licencia.huella_equipo(),
    "funciones": list(licencia.FUNCIONES),
}
texto_legacy = _firmar_con_prefijo(datos_legacy, licencia.PREFIJO_LEGADO)
check("empieza por prefijo legado", texto_legacy.startswith("BDRepairUSB-1-"), texto_legacy[:20])
datos, motivo = licencia.validar_texto(texto_legacy)
check("validar_texto acepta prefijo legado", datos is not None, motivo)
check("titular conservado", datos and datos.get("titular") == "Yasser Perez", datos)
check("funciones conservadas", datos and datos.get("funciones") == list(licencia.FUNCIONES), datos)
est = licencia.estado(texto_legacy)
check("estado activa con licencia legada", est["activa"] is True, est["motivo"])
check("estado sin error de equipo", est["equipo_correcto"] is True, est["motivo"])

print("== licencia nueva sigue valida ==")
texto_nuevo = licencia.generar("Cliente Nuevo", "11111111111", dias=30)
datos_n, motivo_n = licencia.validar_texto(texto_nuevo)
check("validar_texto acepta prefijo nuevo", datos_n is not None, motivo_n)
check("estado activa con prefijo nuevo", licencia.estado(texto_nuevo)["activa"] is True)

print("== lectura desde ruta legada (%LOCALAPPDATA%\\BDRepairUSB) ==")
with tempfile.TemporaryDirectory(prefix="lic_legacy_") as tmp:
    base = os.path.join(tmp, "AppData", "Local")
    dir_nueva = os.path.join(base, "BDSolutionsUSB")
    dir_vieja = os.path.join(base, "BDRepairUSB")
    os.makedirs(dir_vieja, exist_ok=True)
    # Solo existe el .dat legado (caso post-renombre de un usuario ya licenciado).
    ruta_vieja = os.path.join(dir_vieja, "licencia.dat")
    with open(ruta_vieja, "w", encoding="utf-8") as fh:
        fh.write(texto_legacy + "\n")

    orig_env = os.environ.get("LOCALAPPDATA")
    os.environ["LOCALAPPDATA"] = base
    try:
        leido = licencia.leer()
        check("leer() encuentra licencia en carpeta legada", leido.strip() == texto_legacy.strip(), leido[:24] if leido else leido)
        est_leido = licencia.estado()
        check("estado() la reconoce como activa desde carpeta legada", est_leido["activa"] is True, est_leido["motivo"])
        # El almacenamiento nuevo debe ser la carpeta BDSolutionsUSB.
        ruta_nueva_esperada = os.path.join(dir_nueva, "licencia.dat")
        check("ruta_licencia() apunta a BDSolutionsUSB", licencia.ruta_licencia() == ruta_nueva_esperada, licencia.ruta_licencia())
    finally:
        if orig_env is None:
            del os.environ["LOCALAPPDATA"]
        else:
            os.environ["LOCALAPPDATA"] = orig_env

print()
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("TODAS LAS COMPROBACIONES DE LICENCIA LEGADA OK")
