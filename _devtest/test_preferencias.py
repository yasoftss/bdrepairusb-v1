# -*- coding: utf-8 -*-
"""Prueba de preferencias.py: lectura tolerante, escritura atomica y zoom."""
import json
import os
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import preferencias                                            # noqa: E402

fallos = []
total = 0


def check(nombre, cond, extra=""):
    global total
    total += 1
    print(("  OK   " if cond else "  FAIL ") + nombre +
          ((" -> " + str(extra)) if extra else ""))
    if not cond:
        fallos.append(nombre)


carpeta = tempfile.mkdtemp(prefix="bdrp_prefs_")
os.environ["BDRUSB_PREFS"] = os.path.join(carpeta, "sub", "preferencias.json")
RUTA = preferencias.ruta()

print("== valores de fabrica ==")
base = preferencias.cargar()
check("ruta respeta BDRUSB_PREFS", RUTA == os.environ["BDRUSB_PREFS"], RUTA)
check("tema oscuro por defecto", base["tema"] == "oscuro")
check("escala 100 por defecto", base["escala"] == 100)
check("densidad comoda por defecto", base["densidad"] == "comoda")
check("sin geometria al empezar", base["geometria"] == "")
check("sin columnas al empezar", base["columnas"] == {})
check("trae todas las claves", set(base) == set(preferencias.DEFECTO),
      sorted(base))

print("== guardar y leer ==")
datos = dict(preferencias.DEFECTO)
datos.update({"geometria": "1100x700+40+30", "maximizado": True,
              "tema": "claro", "escala": 125, "densidad": "compacta",
              "pestana": 3, "splitter": [420, 280],
              "columnas": {"soluciones": [50, 120, 90],
                           "herramientas": [200, 80]}})
check("guardar devuelve True", preferencias.guardar(datos) is True)
check("el fichero existe", os.path.exists(RUTA))
check("no quedan temporales", not os.path.exists(RUTA + ".tmp"))
leido = preferencias.cargar()
check("geometria conservada", leido["geometria"] == "1100x700+40+30")
check("maximizado conservado", leido["maximizado"] is True)
check("tema conservado", leido["tema"] == "claro")
check("escala conservada", leido["escala"] == 125)
check("densidad conservada", leido["densidad"] == "compacta")
check("pestana conservada", leido["pestana"] == 3)
check("splitter conservado", leido["splitter"] == [420, 280])
check("columnas conservadas", leido["columnas"]["soluciones"] == [50, 120, 90])
with open(RUTA, "r", encoding="utf-8") as fh:
    crudo = json.load(fh)
check("el JSON es legible", crudo["escala"] == 125)

print("== datos raros ==")
with open(RUTA, "w", encoding="utf-8") as fh:
    fh.write("{esto no es json")
check("JSON roto devuelve fabrica", preferencias.cargar()["escala"] == 100)
with open(RUTA, "w", encoding="utf-8") as fh:
    json.dump([1, 2, 3], fh)
check("JSON que no es objeto devuelve fabrica",
      preferencias.cargar()["tema"] == "oscuro")
preferencias.guardar({"tema": "rosa", "escala": 999, "densidad": "rara",
                      "pestana": -5, "splitter": ["x", 300, 4.5],
                      "columnas": {"soluciones": ["a", 5000, 30], "": [1],
                                   "otra": "no"}})
raro = preferencias.cargar()
check("tema invalido cae en oscuro", raro["tema"] == "oscuro")
check("escala fuera de rango se recorta", raro["escala"] == 150)
check("densidad invalida cae en comoda", raro["densidad"] == "comoda")
check("pestana negativa cae en 0", raro["pestana"] == 0)
check("splitter sin basura", raro["splitter"] == [300], raro["splitter"])
check("columnas acotadas", raro["columnas"]["soluciones"] == [80, 1200, 30],
      raro["columnas"])
check("columnas sin clave vacia", "" not in raro["columnas"])

print("== reiniciar ==")
check("reiniciar devuelve fabrica", preferencias.reiniciar()["escala"] == 100)
check("reiniciar borra el fichero", not os.path.exists(RUTA))

print("== zoom de la hoja de estilos ==")
qss = "QLabel { font-size: 13px; } QPushButton { font-size: 9px; }"
check("100 % no cambia nada",
      preferencias.qss_escala(qss, 100) == qss)
c125 = preferencias.qss_escala(qss, 125)
check("125 % sube 13 a 16", "font-size: 16px" in c125, c125)
check("125 % sube 9 a 11", "font-size: 11px" in c125, c125)
c150 = preferencias.qss_escala(qss, 150)
check("150 % sube 13 a 20", "font-size: 20px" in c150, c150)
check("150 % no baja de 10 px",
      "font-size: 10px" in preferencias.qss_escala(
          "QLabel { font-size: 4px; }", 150))
check("escala invalida cae en 100",
      preferencias.qss_escala(qss, "x") == qss)
check("qss vacio no falla", preferencias.qss_escala(None, 150) == "")

print("== escalas cercanas ==")
check("94 % -> 90", preferencias.escalas_cercanas(94) == 90)
check("96 % -> 100", preferencias.escalas_cercanas(96) == 100)
check("140 % -> 150", preferencias.escalas_cercanas(140) == 150)
check("texto -> 100", preferencias.escalas_cercanas("x") == 100)
check("999 % -> 150", preferencias.escalas_cercanas(999) == 150)
check("las escalas son las cinco", preferencias.ESCALAS == (90, 100, 110, 125, 150))

print("== integracion con las dos interfaces ==")
for archivo, etiqueta in (("app.py", "Qt"), ("app_tk.py", "tk")):
    ruta_app = os.path.join(RAIZ, archivo)
    with open(ruta_app, "r", encoding="utf-8") as fh:
        fuente = fh.read()
    check("%s usa preferencias" % etiqueta, "import preferencias" in fuente)
    check("%s guarda el diseno" % etiqueta, "_guardar_diseno" in fuente)
    check("%s aplica la escala" % etiqueta,
          "aplicar_escala" in fuente and "ESCALAS" in fuente)

print()
if fallos:
    print("FALLOS: %d -> %s" % (len(fallos), fallos))
    sys.exit(1)
print("TEST PREFERENCIAS OK (%d comprobaciones)" % total)
