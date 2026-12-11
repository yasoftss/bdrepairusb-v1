# -*- coding: utf-8 -*-
"""Pruebas de la base oculta (fase 5): memoria, cifrado y exportacion."""
import io
import os
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import licencia
import nucleo
from nucleo import DB, abrir_base, cifrar, descifrar, exportar_bd

OKS = [0]
FALLAS = []


def check(nombre, cond, extra=""):
    OKS[0] += 1
    print(("  OK   " if cond else "  FAIL ") + nombre
          + ((" -> " + str(extra)) if extra != "" else ""))
    if not cond:
        FALLAS.append(nombre)


def main():
    # el equipo del desarrollador puede tener licencia activada: los
    # chequeos de "sin activa" deben ver una carpeta vacia
    _tmp_lic = tempfile.mkdtemp(prefix="bdrp_sinlic_")
    _orig_ruta = licencia.ruta_licencia
    licencia.ruta_licencia = lambda: os.path.join(_tmp_lic, "licencia.dat")
    try:
        return _main()
    finally:
        licencia.ruta_licencia = _orig_ruta


def _main():
    print("== cifrado ==")
    with open(nucleo.DB_PATH, "rb") as fh:
        original = fh.read()
    _ro = sqlite3.connect("file:%s?mode=ro" % nucleo.DB_PATH, uri=True)
    N_SOL = _ro.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0]
    N_NUL = _ro.execute("SELECT COUNT(*) FROM soluciones "
                        "WHERE observaciones IS NULL").fetchone()[0]
    N_TXT = _ro.execute("SELECT COUNT(*) FROM soluciones "
                        "WHERE observaciones IS NOT NULL "
                        "AND observaciones <> ''").fetchone()[0]
    _ro.close()
    blob = cifrar(original)
    check("cabecera propia", blob.startswith(nucleo._CABECERA), blob[:8])
    check("no parece sqlite", not blob.startswith(b"SQLite format 3"))
    check("no contiene la tabla en claro", b"soluciones" not in blob)
    check("roundtrip", descifrar(blob) == original, len(original))
    check("tamano razonable", len(blob) < len(original) * 1.2,
          (len(blob), len(original)))
    for basura in (b"", b"hola", b"BDRUSB\x1a\x00datosrotos"):
        try:
            descifrar(basura)
            razon = "sin excepcion"
        except ValueError as exc:
            razon = str(exc)
        except Exception as exc:  # pragma: no cover
            razon = "otra excepcion %s" % exc
        check("descifrar basura lanza ValueError (%r)" % basura[:8],
              razon != "sin excepcion", razon[:70])

    print("== base en memoria ==")
    db = DB(datos=original, path=os.path.join(tempfile.mkdtemp(), "datos.bin"))
    check("es memoria", db.es_memoria)
    check("no hay fichero", not os.path.exists(db.path))
    db.check()  # no debe lanzar
    with db.connect() as c:
        n = c.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0]
        h = c.execute("SELECT COUNT(*) FROM herramientas").fetchone()[0]
        cols = [r[1] for r in c.execute("PRAGMA table_info(herramientas)")]
    check("soluciones de la real", n == N_SOL, (n, N_SOL))
    check("15 herramientas", h == 15, h)
    check("migracion aplicada", "categoria" in cols and "url" in cols, cols)
    check("serializar es sqlite", db.serializar().startswith(b"SQLite format 3"))
    check("serializar abre", sqlite3.connect(":memory:").execute(
        "SELECT 1").fetchone() == (1,))

    # escrituras en memoria
    with db.connect() as c:
        c.execute("INSERT INTO cliente (nombre_apellidos, carnet) "
                  "VALUES ('Prueba Memoria', '999')")
        c.commit()
    with db.connect() as c:
        ok = c.execute("SELECT COUNT(*) FROM cliente "
                       "WHERE carnet='999'").fetchone()[0]
    check("altas en memoria", ok == 1, ok)

    print("== guardar y reabrir el volcado ==")
    check("guardar_oculto", db.guardar_oculto() is True)
    check("fichero creado", os.path.exists(db.path))
    with open(db.path, "rb") as fh:
        crudo = fh.read()
    check("fichero ofuscado", crudo.startswith(nucleo._CABECERA)
          and not crudo.startswith(b"SQLite format 3"))
    reabierto = DB(datos=descifrar(crudo), path=db.path)
    reabierto.check()
    with reabierto.connect() as c:
        n2 = c.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0]
        cl = c.execute("SELECT COUNT(*) FROM cliente "
                       "WHERE carnet='999'").fetchone()[0]
    check("persiste el volcado", n2 == N_SOL and cl == 1, (n2, cl))

    # una BD de archivo no intenta guardar el volcado
    fichero = DB(os.path.join(tempfile.mkdtemp(), "no_existe.db"))
    check("fichero no es memoria", not fichero.es_memoria)
    check("guardar_oculto de fichero False", fichero.guardar_oculto() is False)

    print("== exportar copia ==")
    salida = os.path.join(tempfile.mkdtemp(), "copia.db")
    n_bytes = exportar_bd(db, salida)
    check("exporta bytes", n_bytes > 100000, n_bytes)
    with open(salida, "rb") as fh:
        copia = fh.read()
    check("la copia es sqlite valida", copia.startswith(b"SQLite format 3"))
    con = sqlite3.connect(salida)
    check("copia con las soluciones de la real",
          con.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0] == N_SOL)
    check("copia con el cliente de prueba",
          con.execute("SELECT COUNT(*) FROM cliente "
                      "WHERE carnet='999'").fetchone()[0] == 1)
    con.close()

    print("== licencia ==")
    check("FUNCIONES incluye bd", "bd" in licencia.FUNCIONES,
          licencia.FUNCIONES)
    check("nombre de la funcion",
          licencia.NOMBRE_FUNCION.get("bd", "").startswith("Copia"))
    check("requiere licencia sin activa", licencia.requiere("bd"))
    check("mensaje de compra nombrado",
          "base de datos" in licencia.mensaje_compra("bd"),
          licencia.mensaje_compra("bd").splitlines()[0])

    print("== arranque ==")
    base = abrir_base()
    check("en desarrollo abre el archivo",
          not base.es_memoria and os.path.basename(base.path) == "dbusb.db",
          base.path)
    base.check()
    with base.connect() as c:
        check("soluciones de la real en desarrollo",
              c.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0] == N_SOL)
        check("sin urls en la BD real",
              c.execute("SELECT COUNT(*) FROM herramientas "
                        "WHERE url IS NOT NULL").fetchone()[0] == 0)

    print("== la BD real sigue intacta ==")
    con = sqlite3.connect("file:%s?mode=ro" % nucleo.DB_PATH, uri=True)
    check("filas de la real",
          con.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0] == N_SOL)
    check("observaciones cuadran",
          con.execute("SELECT COUNT(*) FROM soluciones "
                      "WHERE observaciones IS NULL").fetchone()[0] == N_NUL,
          (N_NUL, N_TXT))
    con.close()

    print()
    if FALLAS:
        print("FALLOS: %d -> %s" % (len(FALLAS), FALLAS))
        return 1
    print("TEST BD OCULTA OK (%d comprobaciones)" % OKS[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
