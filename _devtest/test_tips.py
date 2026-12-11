# -*- coding: utf-8 -*-
"""Prueba de los tips con casos reales de la BD y de la ayuda (nucleo.py)."""
import os
import sys

BASE = r"G:\FIXUSB\BDRepairUSB"
sys.path.insert(0, BASE)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import licencia   # noqa: E402
import nucleo     # noqa: E402

fallos = []


def check(nombre, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


db = nucleo.DB()
db.check()
fam = db.familias_conteo()

print("== stats_familia ==")
s = nucleo.stats_familia(db, "phison")
print("  phison:", s and {k: s[k] for k in
                          ("casos", "reparados", "no_reparados",
                           "en_proceso", "efectividad")})
check("phison 154 casos", s and s["casos"] == 154, s and s["casos"])
check("phison 98 reparados", s and s["reparados"] == 98, s and s["reparados"])
check("phison 64%", s and s["efectividad"] == 64, s and s["efectividad"])
check("phison lista de herramientas", s and len(s["herramientas"]) == 5,
      s and len(s["herramientas"]))
check("phison mejor con >=2 casos", s and s["mejor"] and s["mejor"][1] >= 2,
      s and s["mejor"])

todas = db.search(limite=0)
esp_a = [r for r in todas
         if "alcor" in ((r["controlador"] or "") + " " +
                        (r["controller_number"] or "")).lower()]
esp_a_rep = sum(1 for r in esp_a if (r["estado"] or "") == "Reparado")
a = nucleo.stats_familia(db, "alcor")
check("alcor casos", a and a["casos"] == len(esp_a), (a and a["casos"], len(esp_a)))
check("alcor reparados", a and a["reparados"] == esp_a_rep,
      (a and a["reparados"], esp_a_rep))

t = nucleo.stats_familia(db, "toshiba")
check("toshiba 11 de 11", t and t["casos"] == 11 and t["reparados"] == 11, t)

g = nucleo.stats_familia(db, "generico")
check("generico = total", g and g["casos"] == len(todas),
      (g and g["casos"], len(todas)))
check("generico suma de estados",
      g and g["reparados"] + g["no_reparados"] + g["en_proceso"] == len(todas), g)

check("sin base devuelve None", nucleo.stats_familia(None, "phison") is None)
check("clave vacia devuelve None", nucleo.stats_familia(db, "") is None)
v = nucleo.stats_familia(db, "zzzznoexiste")
check("clave sin casos", v and v["casos"] == 0 and v["herramientas"] == [] and
      v["mejor"] is None, v)

print("== bloques de texto ==")
bl = nucleo.bloque_stats(s, nucleo.html.escape)
check("bloque con casos", "154 casos" in bl and "64%" in bl, bl[:80])
check("bloque con mejor herramienta", "Mejor en tus casos" in bl, bl[:80])
check("bloque plano", any("154 casos" in l for l in
                          nucleo.bloque_stats_plano(s)),
      nucleo.bloque_stats_plano(s))
check("bloque plano sin casos",
      "todavia no hay casos" in " ".join(nucleo.bloque_stats_plano(v)),
      nucleo.bloque_stats_plano(v))
check("bloque nulo", nucleo.bloque_stats(None, str) == "" and
      "todavia no hay casos" in " ".join(nucleo.bloque_stats_plano(None)),
      nucleo.bloque_stats_plano(None))

print("== tips_html con casos reales ==")
h = nucleo.tips_html(nucleo.TEMAS["claro"], fam, db)
check("4a columna citada", "tu propia base de datos" in h)
check("cuenta phison", "154 casos" in h, h.count("154 casos"))
check("aviso de alcor", "no se reparó ninguno" in h)
check("mejor herramienta", "Mejor en tus casos" in h)
check("sin marcados ** sueltos", "**" not in h)
check("tips html sin db sigue funcionando",
      len(nucleo.tips_html(nucleo.TEMAS["claro"], fam)) > 3000)
h0 = nucleo.tips_html(nucleo.TEMAS["claro"], fam, None)
check("tips html db=None igual que sin db", h0 == nucleo.tips_html(
    nucleo.TEMAS["claro"], fam))

print("== tips_planos con casos reales ==")
p = nucleo.tips_planos(db)
check("bloque planco phison",
      any("[segun tu BD] 154 casos" in l for l in p.splitlines()),
      [l for l in p.splitlines() if "154 casos" in l][:1])
check("aviso planco alcor",
      "AVISO: en tus casos no se reparo ninguno" in p)
check("mejor herramienta planco", "mejor herramienta:" in p)
check("sin etiquetas html", "<b>" not in p and "<div" not in p)
check("tips planos sin db valido", len(nucleo.tips_planos()) > 2000)

print("== ayuda ==")
info = dict(estado="Sin licencia activa", precio=licencia.PRECIO,
            tarjeta=licencia.TARJETA, telefono=licencia.TELEFONO)
ha = nucleo.ayuda_html(nucleo.TEMAS["claro"], info)
ta = nucleo.ayuda_texto(info)
check("html con secciones", "Primeros pasos" in ha and
      "Atajos de teclado" in ha and "Las seis pestanas" in ha)
check("html con datos de licencia",
      licencia.PRECIO in ha and licencia.TARJETA in ha and
      licencia.TELEFONO in ha, licencia.PRECIO)
check("html sin ** ni backticks", "**" not in ha and "`" not in ha)
check("texto con secciones", "=== Primeros pasos ===" in ta)
check("texto con atajos", "Ctrl+F" in ta and "F1" in ta)
check("texto sin etiquetas", "<b>" not in ta and "<div" not in ta)
check("texto sin **", "**" not in ta)
check("ambos dicen lo mismo de los pasos",
      "Identifica la memoria" in ta and "Identifica la memoria" in ha)
check("seccion del asistente en html",
      "El asistente con inteligencia artificial" in ha and
      "Gemini de Google" in ha)
check("seccion del asistente en texto",
      "=== El asistente con inteligencia artificial ===" in ta)
check("el asistente explica la clave del usuario",
      "clave de IA es tuya" in ha and "carpeta de datos" in ha)
check("el asistente habla de la base de datos y de los temas",
      all(x in ha for x in ("lee tu base de datos", "USB", "microSD",
                             "SSD M.2", "HDD")))
check("la ayuda cita los proveedores nuevos",
      "OpenRouter" in ha and "Personalizado (URL propia)" in ha)
check("la ayuda avisa de las URL sin verificar",
      "sin internet" in ha and "Personalizado" in ha)
check("el asistente pide licencia",
      "Se activa una vez pagada la licencia" in ha and
      "inteligencia artificial" in ha)
check("el asistente no sustituye a la identificacion del chip",
      "no sustituye a la identificacion del chip" in ha and
      "no sustituye a la identificacion del chip" in ta)
check("la licencia lista el asistente como funcion",
      "asistente con inteligencia artificial" in ha)

print("== marcadores de primer arranque ==")
prueba = "_test_tips_marcador.dat"
if os.path.exists(os.path.join(nucleo._dir_datos(), prueba)):
    os.remove(os.path.join(nucleo._dir_datos(), prueba))
check("sin marcar no visto", nucleo.visto(prueba) is False)
check("marcar_visto", nucleo.marcar_visto(prueba) is True)
check("visto tras marcar", nucleo.visto(prueba) is True)
try:
    os.remove(os.path.join(nucleo._dir_datos(), prueba))
except OSError:
    pass

print()
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("TEST TIPS Y AYUDA OK")
