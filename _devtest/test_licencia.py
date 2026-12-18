# -*- coding: utf-8 -*-
"""Pruebas del modulo de licencia (firma, equipo, caducidad y funciones)."""
import os
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import licencia                                            # noqa: E402

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


print("== constantes de compra ==")
check("precio 500 CUP", licencia.PRECIO == "500 CUP", licencia.PRECIO)
check("tarjeta del usuario", licencia.TARJETA == "9238-1299-7843-7335",
      licencia.TARJETA)
check("telefono de confirmacion", licencia.TELEFONO == "52980404",
      licencia.TELEFONO)
check("dias admitidos", licencia.DIAS_VALIDOS == (30, 90, 365),
      licencia.DIAS_VALIDOS)

print("== huella de equipo ==")
h1, h2 = licencia.huella_equipo(), licencia.huella_equipo()
check("huella estable", h1 == h2, h1)
check("huella de 24 hex", len(h1) == 24 and all(
    c in "0123456789ABCDEF" for c in h1), h1)

print("== firma y validacion ==")
texto = licencia.generar("Pedro Perez", "99111222333", dias=30)
check("prefijo correcto", texto.startswith(licencia.PREFIJO), texto[:20])
datos, motivo = licencia.validar_texto(texto)
check("valida completa", datos is not None, motivo)
check("titular conservado", datos and datos["titular"] == "Pedro Perez",
      datos and datos["titular"])
check("funciones por defecto", datos and datos["funciones"] ==
      list(licencia.FUNCIONES), datos and datos["funciones"])
check("sin espacios ni saltos", texto == texto.strip() and "\n" not in texto)

# manipulaciones deben rechazarse
mala1 = texto[:-4] + ("AAAA" if not texto.endswith("AAAA") else "BBBB")
check("payload alterado rechazado", licencia.validar_texto(mala1)[0] is None,
      licencia.validar_texto(mala1)[1])
check("texto random rechazado", licencia.validar_texto("hola que tal")[0] is None)
check("otro prefijo rechazado", licencia.validar_texto("OTRAAPP-1-xxx")[0] is None)
check("vacio rechazado", licencia.validar_texto("")[0] is None)

print("== caducidad ==")
check("generar con 90 dias no falla", licencia.generar("Ana", dias=90).startswith(
      licencia.PREFIJO))
try:
    licencia.generar("Ana", dias=7)
    check("dias fuera de rango rechazados", False, "sin excepcion")
except ValueError:
    check("dias fuera de rango rechazados", True)
check("dias_restantes positivo", (licencia.dias_restantes(
    time.strftime("%Y-%m-%d", time.localtime(time.time() + 5 * 86400))) or 0) > 0)
check("dias_restantes negativo si paso", licencia.dias_restantes(
    "2020-01-01") < 0, licencia.dias_restantes("2020-01-01"))

# licencia caducada
caducada = dict(datos or {})
if datos:
    caducada["caduca"] = "2020-01-01"
    est = licencia.estado(licencia.firmar(caducada))
    check("caducada no activa", est["activa"] is False, est["motivo"])
    check("motivo cita la fecha", "caducada" in est["motivo"], est["motivo"])

print("== equipo ==")
if datos:
    otra = dict(datos)
    otra["maquina"] = "OTROEQUIPO000000000000"
    est = licencia.estado(licencia.firmar(otra))
    check("equipo distinto no activa", est["activa"] is False, est["motivo"])
    check("avisa de otro equipo", "otro equipo" in est["motivo"], est["motivo"])
    check("firma valida aunque falle el equipo",
          est["equipo_correcto"] is False)

print("== funciones por licencia ==")
solo_csv = licencia.generar("Maria", dias=365, funciones=["csv"])
d2, _ = licencia.validar_texto(solo_csv)
check("funciones acotadas", d2 and d2["funciones"] == ["csv"], d2)

_carpeta = tempfile.mkdtemp(prefix="lic_test_")
_ruta = os.path.join(_carpeta, "licencia.dat")
_orig_ruta = licencia.ruta_licencia
licencia.ruta_licencia = lambda: _ruta
try:
    check("tiene sin licencia", licencia.tiene("txt") is False)
    check("requiere sin licencia", licencia.requiere("txt") is True)
    licencia.guardar(solo_csv)
    check("guardar crea el fichero", os.path.exists(_ruta), _ruta)
    check("leer devuelve la clave", licencia.leer() == solo_csv)
    check("tiene csv con licencia", licencia.tiene("csv") is True)
    check("no tiene xlsx con licencia de solo csv",
          licencia.tiene("xlsx") is False)
    check("requiere xlsx", licencia.requiere("xlsx") is True)
    est = licencia.estado()
    check("estado activo con fichero", est["activa"] is True, est["motivo"])
    check("estado recoge el titular", est["titular"] == "Maria",
          est["titular"])
    check("borrar licencia", licencia.borrar() is True)
    check("tras borrar ya no tiene", licencia.tiene("csv") is False)
finally:
    licencia.ruta_licencia = _orig_ruta

print("== mensaje de compra ==")
msg = licencia.mensaje_compra("txt")
check("cita el precio", "500 CUP" in msg, msg[:40])
check("cita la tarjeta", licencia.TARJETA in msg)
check("cita el telefono", licencia.TELEFONO in msg)
check("cita el prefijo de clave", "BDSolutionsUSB-1-" in msg)
check("cita la huella", licencia.huella_equipo() in msg)
check("nombre de la funcion", licencia.NOMBRE_FUNCION["txt"] in msg)

print("== generador (CLI) ==")
with tempfile.TemporaryDirectory() as tmp:
    salida = os.path.join(tmp, "demo.lic")
    cmd = [sys.executable, os.path.join(RAIZ, "generar_licencia.py"),
           "--titular", "Prueba", "--ci", "99000111222", "--dias", "90",
           "--maquina", licencia.huella_equipo(), "--salida", salida]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=RAIZ, timeout=60)
    check("CLI genera sin error", r.returncode == 0,
          (r.returncode, (r.stderr or "")[:200]))
    check("CLI crea el fichero", os.path.exists(salida))
    r2 = subprocess.run([sys.executable,
                         os.path.join(RAIZ, "generar_licencia.py"),
                         "--verificar", salida],
                        capture_output=True, text=True, encoding="utf-8",
                        errors="replace", cwd=RAIZ, timeout=60)
    ok = "OK" in (r2.stdout or "").upper() or r2.returncode == 0
    check("CLI verifica la licencia emitida", ok,
          (r2.returncode, (r2.stdout or "")[:200]))

print()
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("TODAS LAS COMPROBACIONES DE LICENCIA OK")
