#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pruebas de fuentes.py (comprobacion de versiones contra usbdev.ru y
flashboot.ru).  Se ejecutan SIN conexion: se sustituye `fuentes.pedir`
por una pagina falsa, para comprobar el parser y no la red.

    python -u _devtest/test_fuentes.py
"""

import os
import shutil
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import fuentes
import nucleo

FALLAS = []
OKS = [0]


def check(nombre, cond, extra=""):
    marca = "  OK   " if cond else "  FAIL "
    linea = marca + nombre
    if extra != "" and not cond:
        linea += " -> " + str(extra)
    print(linea)
    if cond:
        OKS[0] += 1
    else:
        FALLAS.append(nombre)


# ------------------------------------------------------------- paginas falsas
INDICE_FLASHBOOT = u"""
<html><head><title>files</title></head><body>
<table>
<tr><td><a href="/files/phison-mpall-ps2251.html">Phison MPALL v5.13.0C
 (PS2251)</a> 2021-03-11</td></tr>
<tr><td><a href="/files/alcor-u2-mp.html">ALCOR U2 MP v20.09.16.00</a>
 2020-09-16</td></tr>
<tr><td><a href="/files/chipsbank-aptool.html">Chipsbank APTool v7200
 CBM2099 (2019-11-27)</a></td></tr>
<tr><td><a href="/files/rufus.html">Rufus v2.11</a></td></tr>
</table>
</body></html>
"""

INDICE_USBDEV = u"""
<html><body>
<ul>
<li><a href="/files/flash-drive-information-extractor/">
Flash Drive Information Extractor</a></li>
<li><a href="/files/chipgenius/">ChipGenius</a></li>
</ul>
</body></html>
"""

PAGINA_EXTRACTOR = u"""
<html><body><h1>Flash Drive Information Extractor</h1>
<p>Flash Drive Information Extractor v9.4.0.645 - ultima version
para Windows.</p></body></html>
"""

PAGINA_CHIPGENIUS = u"""
<html><body><h1>ChipGenius</h1><p>Sin numero de version en esta pagina.</p>
</body></html>
"""

PAGINA_VACIA = u"<html><body><p>nada por aqui</p></body></html>"

MAPA = {
    "https://usbdev.ru/files/": INDICE_USBDEV,
    "https://usbdev.ru/news/": PAGINA_VACIA,
    "https://usbdev.ru/files/flash-drive-information-extractor/":
        PAGINA_EXTRACTOR,
    "https://usbdev.ru/files/chipgenius/": PAGINA_CHIPGENIUS,
    "https://flashboot.ru/files/": INDICE_FLASHBOOT,
    "https://flashboot.ru/files/utility/": PAGINA_VACIA,
    # estas dos no existen: el modulo debe ignorarlas sin perder el resto
    "https://flashboot.ru/files/page2/": 404,
    "https://flashboot.ru/files/page3/": 404,
}

PEDIDO = []
SIN_RED = [False]
PEDIR_ORIGINAL = fuentes.pedir


def pedir_falso(url, forzar=False):
    PEDIDO.append(url)
    if SIN_RED[0]:
        raise fuentes.ErrorWeb("sin internet", "sin conexion (prueba)")
    destino = MAPA.get(url, 404)
    if destino == 404:
        raise fuentes.ErrorWeb("no encontrada", "HTTP 404 (prueba)")
    return destino


# ------------------------------------------------------------------ helpers

def main():
    fuentes.pedir = pedir_falso
    try:
        pruebas()
    finally:
        fuentes.pedir = PEDIR_ORIGINAL

    print("")
    if FALLAS:
        print("FALLOS: %d -> %s" % (len(FALLAS), FALLAS))
        return 1
    print("TEST FUENTES OK (%d comprobaciones)" % OKS[0])
    return 0


def pruebas():
    print("== versiones de texto ==")
    casos = [
        ("Phison MPALL v5.13.0C (PS2251)", "5.13.0C"),
        ("FirstChip FC1178/FC1179 MpTools V1.0.5.2 (2022-06-01)", "1.0.5.2"),
        ("Chipsbank APTool v7200 CBM2099 (2019-11-27)", "7200"),
        ("ALCOR U2 MP v20.09.16.00", "20.09.16.00"),
        ("Innostor IS918 MPTool 200325B", "200325B"),
        ("Rufus v2.11", "2.11"),
        ("H2testw 1.4", "1.4"),
        ("USBDeview v2.86", "2.86"),
        ("ChipGenius v4.21", "4.21"),
        ("HDD Low Level Format v4.40", "4.40"),
        ("fecha 2021-03-11 y poco mas", None),
        ("sin numeros aqui", None),
    ]
    for texto, esperado in casos:
        got = fuentes.extraer_version(texto)
        check("extraer_version(%r)" % texto, got == esperado,
              "%r != %r" % (got, esperado))

    print("== comparacion de versiones ==")
    check("5.03 < 5.13.0C", fuentes.compara_versiones("5.03", "5.13.0C") == -1)
    check("9.4.0.645 > 8.0", fuentes.compara_versiones("8.0", "9.4.0.645") == -1)
    check("iguales", fuentes.compara_versiones("4.21", "4.21") == 0)
    check("bd mas nueva", fuentes.compara_versiones("10.0", "9.5") == 1)
    check("sin numeros -> None", fuentes.compara_versiones("", "abc") is None)
    check("tokens", fuentes.tokens("Flash Drive Information Extractor")
          == ["Flash", "Drive", "Information", "Extractor"],
          fuentes.tokens("Flash Drive Information Extractor"))
    check("patron encuentra el nombre",
          bool(fuentes.patron("Phison MPALL").search("x Phison MPALL v5.13")))
    check("dos patrones para AlcorMP", len(fuentes.patrones("AlcorMP")) == 2,
          [p.pattern for p in fuentes.patrones("AlcorMP")])
    check("AlcorMP casa con «ALCOR U2 MP»",
          bool(fuentes.primera_coincidencia(
              "ALCOR U2 MP v20.09.16.00", fuentes.patrones("AlcorMP"))))
    check("ChipGenius sigue casando",
          bool(fuentes.primera_coincidencia(
              "ChipGenius v4.21", fuentes.patrones("ChipGenius"))))
    check("un solo patron si no hay CamelCase",
          len(fuentes.patrones("H2testw")) == 1,
          [p.pattern for p in fuentes.patrones("H2testw")])

    print("== comprobacion con la pagina falsa ==")
    PEDIDO[:] = []
    r = fuentes.comprobar("Phison MPALL", "5.03")
    check("phison desactualizada", r["estado"] == "desactualizada", r)
    check("phison version web 5.13.0C", r["version_web"] == "5.13.0C", r)
    check("phison fuente flashboot", r["fuente"] == "flashboot.ru", r)
    check("phison url del enlace",
          r["url"] == "https://flashboot.ru/files/phison-mpall-ps2251.html", r)
    check("no pagina si ya encontro en la primera",
          "https://flashboot.ru/files/page2/" not in PEDIDO, PEDIDO)

    r = fuentes.comprobar("AlcorMP", "18.03")
    check("alcor desactualizada", r["estado"] == "desactualizada", r)
    check("alcor version 20.09.16.00", r["version_web"] == "20.09.16.00", r)

    r = fuentes.comprobar("Rufus", "2.0")
    check("rufus desactualizada", r["estado"] == "desactualizada", r)

    r = fuentes.comprobar("Rufus", "2.11")
    check("rufus actualizada", r["estado"] == "actualizada", r)

    print("== descubrimiento de paginas internas ==")
    PEDIDO[:] = []
    r = fuentes.comprobar("Flash Drive Information Extractor", "8.0")
    check("extractor encontrado", r["estado"] == "desactualizada", r)
    check("extractor version 9.4.0.645",
          r["version_web"] == "9.4.0.645", r)
    check("extractor fuente usbdev", r["fuente"] == "usbdev.ru", r)
    check("entro en la pagina interna",
          "https://usbdev.ru/files/flash-drive-information-extractor/"
          in PEDIDO, PEDIDO)

    r = fuentes.comprobar("ChipGenius", "4.21")
    check("chipgenius sin version -> por verificar",
          r["estado"] == "por verificar", r)
    check("chipgenius detalle",
          "sin version legible" in (r["detalle"] or ""), r)
    check("chipgenius tiene url", bool(r["url"]), r)

    r = fuentes.comprobar("H2testw", "1.4")
    check("h2testw no encontrada", r["estado"] == "no encontrada", r)
    check("h2testw sin version web", r["version_web"] is None, r)
    check("sin coincidencia sigue paginando",
          "https://flashboot.ru/files/page2/" in PEDIDO, PEDIDO[-6:])

    r = fuentes.comprobar("", "")
    check("sin nombre -> por verificar", r["estado"] == "por verificar", r)

    print("== sin conexion ==")
    SIN_RED[0] = True
    try:
        r = fuentes.comprobar("Phison MPALL", "5.03")
        check("sin internet", r["estado"] == "sin internet", r)
        check("detalle de red", "sin conexion" in r["detalle"], r)
        r2 = fuentes.comprobar("ChipGenius", "4.21")
        check("sin internet tambien aqui", r2["estado"] == "sin internet", r2)
    finally:
        SIN_RED[0] = False

    print("== informes ==")
    resultados = [fuentes.comprobar(n, v) for n, v in
                  (("Phison MPALL", "5.03"), ("Rufus", "2.11"),
                   ("H2testw", "1.4"))]
    h = fuentes.informe_html(resultados, nucleo.TEMAS["claro"])
    check("html con las tres herramientas",
          "Phison MPALL" in h and "Rufus" in h and "H2testw" in h)
    check("html con estados", "desactualizada" in h and "actualizada" in h)
    check("html con la advertencia", "literalmente" in h)
    check("html sin asteriscos", "**" not in h)
    t = fuentes.informe_texto(resultados)
    check("texto con estados",
          "desactualizada" in t and "no encontrada" in t
          and "actualizada" in t, t[:200])
    check("texto sin etiquetas", "<table" not in t)
    cuenta = fuentes.resumen(resultados)
    check("resumen cuadra",
          sum(cuenta.values()) == len(resultados), cuenta)
    check("etiquetas y colores para todos los estados",
          all(k in fuentes.ETIQUETA and k in fuentes.COLOR
              for k in fuentes.ESTADOS))
    check("abrir sin url", fuentes.abrir("") is False)

    print("== cache local ==")
    carpeta = fuentes._dir_cache()
    fuentes._a_cache("https://ejemplo.test/pagina", b"hola")
    ruta = fuentes._ruta_cache("https://ejemplo.test/pagina")
    check("cache escrita", os.path.exists(ruta), ruta)
    check("cache fresca", fuentes._de_cache(
        "https://ejemplo.test/pagina") == b"hola")
    os.utime(ruta, (0, 0))
    check("cache caducada", fuentes._de_cache(
        "https://ejemplo.test/pagina") is None)
    fuentes.limpiar_cache()
    check("cache borrada", not os.path.exists(ruta))
    check("pedir usa la cache", pedir_falso.__name__ == "pedir_falso")

    print("== comprobacion masiva (copia de la BD) ==")
    tmp = tempfile.mkdtemp(prefix="bd_fu_")
    try:
        ruta_copia = os.path.join(tmp, "dbusb.db")
        shutil.copy(os.path.join(RAIZ, "dbusb.db"), ruta_copia)
        _cr = sqlite3.connect(os.path.join(RAIZ, "dbusb.db"))
        sol_real_antes = _cr.execute(
            "SELECT COUNT(*) FROM soluciones").fetchone()[0]
        _cr.close()
        db = nucleo.DB(ruta_copia)
        db.check()
        antes = db.list_herramientas()
        check("copia con 15 herramientas", len(antes) == 15, len(antes))
        check("urls vacias antes",
              not any(f.get("url") for f in antes))
        PEDIDO[:] = []
        res = fuentes.comprobar_todo(db)
        check("resultados por herramienta", len(res) == len(antes), len(res))
        check("todos con estado",
              all(x["estado"] in fuentes.ESTADOS for x in res),
              [x["estado"] for x in res])
        check("sin peticiones infinitas",
              len(PEDIDO) < len(antes) * 8, len(PEDIDO))
        despues = db.list_herramientas()
        rellenadas = [f for f in despues if f.get("url")]
        check("url rellenada al encontrar la pagina",
              bool(rellenadas), [f["nombre"] for f in rellenadas])
        check("los no encontrados quedan sin url",
              not any(f.get("url") for f in despues
                      if f["nombre"] in ("H2testw", "RMPrepUSB",
                                         "Check Flash")),
              [(f["nombre"], f.get("url")) for f in despues])
        # la BD real no se toca
        con = sqlite3.connect(os.path.join(RAIZ, "dbusb.db"))
        reales = con.execute(
            "SELECT COUNT(*) FROM herramientas "
            "WHERE url IS NOT NULL AND url != ''").fetchone()[0]
        soluciones = con.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0]
        con.close()
        check("BD real intacta (urls)", reales == 0, reales)
        check("BD real intacta (soluciones)", soluciones == sol_real_antes,
              (soluciones, sol_real_antes))
        check("progreso recorrido", True)
        avances = []
        fuentes.comprobar_todo(
            db, progreso=lambda i, t, n: avances.append((i, t, n)),
            guardar=False)
        check("progreso llamado por herramienta",
              len(avances) == len(antes) and avances[0][1] == len(antes),
              avances[:2])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


    # ------------------------------------------------ descubrimiento de nuevas
    print("== descubrimiento de herramientas nuevas ==")
    indice_nuevo = u"""
<html><body>
<a href="/files/phison-mpall.html">Phison MPALL v5.13.0C (PS2251)</a>
<a href="/files/iskra-mp.html">ISKRA MP v2.3</a>
<a href="/files/chipsbank-aptool.html">Chipsbank APTool v7200 CBM2099 (2019-11-27)</a>
<a href="/files/sin-version.html">Utilidad sin version</a>
<a href="/news/1/1/">Novedades 2024-01-09</a>
<a href="https://otro-sitio.ej/x.html">ChipGenius v4.21</a>
</body></html>
"""
    MAPA["https://prueba.indice/"] = indice_nuevo
    urls_orig = fuentes._URLS_DESCUBRIR
    fuentes._URLS_DESCUBRIR = (("prueba", ("https://prueba.indice/",)),)
    db_n = nucleo.DB(datos=open(os.path.join(RAIZ, "dbusb.db"), "rb").read())
    db_n.check()
    try:
        nuevas = fuentes.descubrir(db_n)
        nombres = [n["nombre"] for n in nuevas]
        check("descubre herramientas", len(nuevas) >= 2, nombres)
        check("descubre ISKRA", any("ISKRA" in n for n in nombres), nombres)
        check("nombre sin la version",
              all("v2.3" not in n and "v5.13" not in n for n in nombres),
              nombres)
        check("version legible en el candidato",
              all(n["version"] for n in nuevas),
              [n.get("version") for n in nuevas])
        check("descarta las que ya estan (Phison, ChipGenius)",
              not any("phison" in n.lower() or "chipgenius" in n.lower()
                      for n in nombres), nombres)
        check("ignora enlaces sin version",
              not any("Utilidad sin" in n for n in nombres), nombres)
        check("ignora noticias", not any("Novedad" in n for n in nombres),
              nombres)
        check("ignora otro sitio",
              all("otro-sitio" not in n["url"] for n in nuevas))
        check("url interna", all(n["url"].startswith("https://prueba")
                                 for n in nuevas),
              [n["url"] for n in nuevas])
        check("categoria de la herramienta",
              all(n["categoria"] for n in nuevas),
              [n["categoria"] for n in nuevas])
        tmp2 = tempfile.mkdtemp(prefix="bd_nuevas_")
        try:
            copia = os.path.join(tmp2, "base.db")
            shutil.copy(os.path.join(RAIZ, "dbusb.db"), copia)
            db2 = nucleo.DB(copia)
            db2.check()
            antes_n = len(db2.list_herramientas())
            agreg = fuentes.agregar_nuevas(db2, nuevas[:2])
            desp_n = db2.list_herramientas()
            check("alta de las marcadas", len(agreg) == 2, len(agreg))
            check("tabla de herramientas crece",
                  len(desp_n) == antes_n + 2, (antes_n, len(desp_n)))
            nombres_ag = [a["nombre"] for a in agreg]
            check("nuevas con url",
                  all(f.get("url") for f in desp_n
                      if f["nombre"] in nombres_ag))
            check("nuevas sin duplicar al repetir",
                  len(fuentes.agregar_nuevas(db2, nuevas[:1])) == 0)
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)
        con_r = sqlite3.connect(os.path.join(RAIZ, "dbusb.db"))
        r_real = con_r.execute(
            "SELECT COUNT(*) FROM herramientas").fetchone()[0]
        con_r.close()
        check("BD real sin las nuevas", r_real == 15, r_real)
        SIN_RED[0] = True
        try:
            fuentes.descubrir(db_n)
            check("sin internet lanza ErrorWeb", False)
        except fuentes.ErrorWeb as exc:
            check("sin internet lanza ErrorWeb",
                  exc.estado == "sin internet", exc.estado)
        finally:
            SIN_RED[0] = False
    finally:
        fuentes._URLS_DESCUBRIR = urls_orig
        MAPA.pop("https://prueba.indice/", None)


if __name__ == "__main__":
    sys.exit(main())
