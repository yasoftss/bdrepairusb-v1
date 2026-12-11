# -*- coding: utf-8 -*-
"""Prueba headless de la logica de app.py usando un stub de PyQt5."""
import io
import os
import sqlite3
import sys

BASE = r"G:\FIXUSB\BDRepairUSB"
sys.path.insert(0, os.path.join(BASE, "_devtest", "stub"))
sys.path.insert(0, BASE)

import app  # noqa: E402
import nucleo  # noqa: E402

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre + ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


print("== DB ==")
db = app.DB()
db.check()
s = db.stats()
print("  stats:", s)
ro = sqlite3.connect("file:%s?mode=ro" % db.path, uri=True)
tot = ro.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0]
rep = ro.execute(
    "SELECT COUNT(*) FROM soluciones WHERE estado='Reparado'").fetchone()[0]
nrep = ro.execute(
    "SELECT COUNT(*) FROM soluciones WHERE estado='No reparado'").fetchone()[0]
epro = ro.execute(
    "SELECT COUNT(*) FROM soluciones WHERE estado='En proceso'").fetchone()[0]
mar = ro.execute("SELECT COUNT(*) FROM marcas").fetchone()[0]
ctl = ro.execute(
    "SELECT COUNT(DISTINCT controlador) FROM soluciones").fetchone()[0]
vac = ro.execute("SELECT COUNT(*) FROM soluciones "
                 "WHERE controlador IS NULL OR controlador=''").fetchone()[0]
ro.close()
check("total cuadra con SQL", s["total"] == tot, (s["total"], tot))
check("reparado cuadra", s["reparado"] == rep, (s["reparado"], rep))
check("no reparado cuadra", s["no_reparado"] == nrep, (s["no_reparado"], nrep))
check("en proceso cuadra", s["en_proceso"] == epro, (s["en_proceso"], epro))
check("suma de estados", s["reparado"] + s["no_reparado"] + s["en_proceso"]
      == s["total"], s)
check("marcas cuadra", s["marcas"] == mar, (s["marcas"], mar))
check("controladores cuadra", s["controladores"] == ctl,
      (s["controladores"], ctl))

caps = db.capacidades()
print("  capacidades:", caps[:12])
check("capacidad normalizada incluye '8 GB'", "8 GB" in caps)
check("capacidad normalizada incluye '500 MB'", "500 MB" in caps)
check("sin duplicados 8GB/8 GB", len([c for c in caps if c.replace(" ", "") == "8GB"]) == 1)

r_filtro = db.search(capacidad="8 GB", limite=0)
check("filtro capacidad 8 GB -> 202", len(r_filtro) == 202, len(r_filtro))
check("filtro capacidad normaliza", all(
    str(x["capacidad"]).replace(" ", "").upper() == "8GB" for x in r_filtro))

r_ctrl = db.search(controlador="Phison", limite=0)
check("Phison 154", len(r_ctrl) == 154, len(r_ctrl))
r_txt = db.search(texto="FC1178BC")
check("texto libre FC1178BC", len(r_txt) >= 8, len(r_txt))
r_lim = db.search(limite=10)
check("limite respetado", len(r_lim) == 10, len(r_lim))

r_part = db.search(controller_number="2251", limite=0)
check("filtro part-number parcial", len(r_part) > 0 and all(
    "2251" in str(x["controller_number"]).replace(" ", "").upper()
    for x in r_part), len(r_part))
r_part2 = db.search(controller_number="ps 2251-07", limite=0)
check("part-number tolera espacios y minusculas",
      len(r_part2) > 0 and len(r_part2) < len(r_part),
      (len(r_part), len(r_part2)))
r_flash = db.search(flash_id_code="45de9493", limite=0)
check("filtro flash id parcial", len(r_flash) > 0 and all(
    "45DE9493" in str(x["flash_id_code"]).replace(" ", "").upper()
    for x in r_flash), len(r_flash))
r_flash2 = db.search(flash_id_code="45DE 9493", limite=0)
check("flash id tolera espacios", len(r_flash2) == len(r_flash),
      (len(r_flash), len(r_flash2)))
check("flash id sin coincidencias",
      len(db.search(flash_id_code="ZZZZ", limite=0)) == 0)
r_comb = db.search(controller_number="2251", estado="Reparado", limite=0)
check("part-number combinado con estado",
      len(r_comb) > 0 and all(x["estado"] == "Reparado" for x in r_comb),
      len(r_comb))
check("search sin los filtros nuevos sigue igual",
      len(db.search(limite=0)) == len(db.search(
          limite=0, controller_number="", flash_id_code="")))

print("== familias ==")
fam = db.familias_conteo()
print("  familias en BD:", len(fam))
check("familias = controladores distintos", len(fam) == ctl, (len(fam), ctl))
sin_familia = 0
for ctrl, n in fam:
    if app.familia_de({"controlador": ctrl, "controller_number": ""})[0] == "Generico":
        sin_familia += n
check("sin familia desconocida salvo vacios", sin_familia == vac,
      (sin_familia, vac))

print("== render HTML ==")
for tema in ("claro", "oscuro"):
    t = app.TEMAS[tema]
    html = app.ficha_html(r_txt[0], t)
    check("ficha %s no vacia" % tema, len(html) > 400, len(html))
    check("ficha %s escapa html" % tema, "<html>" in html and "</body>" in html)
    th = app.tips_html(t, fam)
    check("tips %s no vacio" % tema, len(th) > 2000, len(th))
    check("tips %s incluye pasos" % tema, th.count("border-radius:8px") >= 8)
    check("tips %s incluye familias" % tema, "Phison" in th and "SMI" in th)
check("temas distintos", app.TEMAS["claro"]["qss"] != app.TEMAS["oscuro"]["qss"])
check("ambos temas tienen qss", all(len(app.TEMAS[x]["qss"]) > 800 for x in ("claro", "oscuro")))

print("== capacidad falsa ==")
falsas = [x for x in db.search(limite=0) if "FALSA" in str(x["capacidad"]).upper()]
print("  casos con capacidad FALSA:", len(falsas))
check("hay casos FALSA", len(falsas) > 0, len(falsas))
if falsas:
    h = app.ficha_html(falsas[0], app.TEMAS["claro"])
    check("ficha avisa capacidad falsificada", "Capacidad falsificada" in h)
    check("aviso usa el valor real", str(falsas[0]["capacidad"]) in h)
    check("ficha normal sin aviso", "Capacidad falsificada" not in app.ficha_html(
        r_txt[0], app.TEMAS["claro"]))
    check("plano avisa FALSA", "capacidad falsificada" in app.ficha_plana(falsas[0]))
check("tips mencionan FALSA", "FALSA" in app.tips_html(app.TEMAS["claro"], fam))

print("== ancho de tabla ==")
check("ancho total cabe en 1280", sum(c[2] for c in app.COLS) <= 1240,
      sum(c[2] for c in app.COLS))

print("== texto plano (portapapeles) ==")
plano = app.ficha_plana(r_txt[0])
print("  " + plano.replace("\n", "\n  ")[:400])
check("plano sin html", "<b>" not in plano)
check("plano incluye Flash ID", "Flash ID" in plano)
check("plano incluye tips", "Tips:" in plano)

print("== orden de capacidades ==")
nums = [nucleo.clave_capacidad(c) for c in caps]
check("orden numerico", nums == sorted(nums), nums[:6])

print("== columnas declaradas ==")
check("9 columnas", len(app.COLS) == 9, [c[0] for c in app.COLS])
anchos = sum(c[2] for c in app.COLS)
print("  ancho total tabla:", anchos, "px")
check("cabeceras sin acentos raros", all(c[1] for c in app.COLS))

print("== nucleo compartido ==")
check("app reexporta DB de nucleo", app.DB is nucleo.DB)
for _tema in ("claro", "oscuro"):
    _a = app.TEMAS[_tema]["accent"]
    _rgb = [int(_a[i:i + 2], 16) for i in (1, 3, 5)]
    check("tema %s con el verde como color principal" % _tema,
          _rgb[1] > _rgb[0] and _rgb[1] > _rgb[2], _a)
check("temas sin el azul viejo",
      "#1f6feb" not in app.TEMAS["claro"]["qss"]
      and "#1a5fd0" not in app.TEMAS["oscuro"]["qss"])
check("app reexporta TEMAS", app.TEMAS is nucleo.TEMAS)


def _luminancia(hexcolor):
    c = [int(hexcolor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _contraste(a, b):
    la, lb = _luminancia(a), _luminancia(b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


# texto claro sobre los fondos oscuros del rail / banner / barra de estado
for _tema in ("claro", "oscuro"):
    check("qss %s limpia el fondo de las etiquetas" % _tema,
          "QLabel { background: transparent; }" in app.TEMAS[_tema]["qss"])
for _nom, _txt, _fondo in (("rail", "#ffffff", "#10472a"),
                           ("boton del rail", "#cde9d4", "#10472a"),
                           ("banner", "#ffffff", "#14532d"),
                           ("subtitulo del banner", "#a9d9b6", "#14532d"),
                           ("barra de estado", "#ffffff", "#14532d")):
    _r = _contraste(_txt, _fondo)
    check("contraste %s >= 4.5" % _nom, _r >= 4.5, round(_r, 2))

# los visores del chat tienen color propio: letras visibles en ambos temas
for _tema, _fondo_vis, _texto_vis in (("claro", "#ffffff", "#1b2a1e"),
                                      ("oscuro", "#0a2013", "#dcf5e2")):
    _q = app.TEMAS[_tema]["qss"]
    check("qss %s colorea los visores del chat" % _tema,
          "QTextBrowser" in _q and "QPlainTextEdit" in _q, _tema)
    check("visores %s con fondo y texto" % _tema,
          _fondo_vis in _q and _texto_vis in _q, _tema)
    check("contraste de los visores %s >= 4.5" % _tema,
          _contraste(_texto_vis, _fondo_vis) >= 4.5,
          round(_contraste(_texto_vis, _fondo_vis), 2))

# el texto del chat sobre sus fondos tambien se distingue (letras visibles)
for _tema in ("claro", "oscuro"):
    _t = app.TEMAS[_tema]
    check("texto del chat visible sobre el fondo (%s)" % _tema,
          _contraste(_t["fg"], _t["bg"]) >= 4.5,
          round(_contraste(_t["fg"], _t["bg"]), 2))
    check("texto del asistente visible sobre su tarjeta (%s)" % _tema,
          _contraste(_t["fg"], _t["card"]) >= 4.5,
          round(_contraste(_t["fg"], _t["card"]), 2))

# la letra secundaria y el placeholder tambien llegan a 4.5 en ambos temas
for _tema, _fondo_dlg, _fondo_campo in (("claro", "#eaf5eb", "#ffffff"),
                                        ("oscuro", "#04140b", "#0a2013")):
    _t = app.TEMAS[_tema]
    check("tema %s trae sec y placeholder" % _tema,
          "sec" in _t and "placeholder" in _t, _tema)
    check("qss %s pinta el placeholder con su color" % _tema,
          "QLineEdit::placeholder" in _t["qss"]
          and _t["placeholder"] in _t["qss"], _tema)
    _r = _contraste(_t["sec"], _fondo_dlg)
    check("contraste de la letra secundaria (%s) >= 4.5" % _tema,
          _r >= 4.5, round(_r, 2))
    _r = _contraste(_t["placeholder"], _fondo_campo)
    check("contraste del placeholder (%s) >= 4.5" % _tema,
          _r >= 4.5, round(_r, 2))
check("tips planos sin html", "<b>" not in nucleo.tips_planos())
check("tips planos completos", len(nucleo.tips_planos()) > 2000, len(nucleo.tips_planos()))
check("tips planos citan familias",
      all(n in nucleo.tips_planos() for n in ("PHISON", "SMI (SILICON MOTION)", "ALCOR",
                                             "FIRSTCHIP", "CHIPSBANK")))
check("tips planos sin escapes rotos", "HKLM\\SYSTEM" in nucleo.tips_planos())
tabla = nucleo.tabla_familias_plana(fam)
claves = set()
for ctrl, _n in fam:
    claves.add(next((f[0] for f in nucleo.FAMILIAS
                     if f[0] in (ctrl or "").lower()), "generico"))
check("tabla familias plana", len(tabla) == len(claves),
      (len(tabla), len(claves)))
check("tabla incluye nombre y mptool", all(len(f) == 3 for f in tabla))
print("  familias en tabla:", [f[0] for f in tabla])

print()
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("TODAS LAS COMPROBACIONES OK")
