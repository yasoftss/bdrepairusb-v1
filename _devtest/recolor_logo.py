#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recolorea el logo de Yasoft a la gama azul de BDRepairUSB.

Entrada:  logo.png  (escudo YS / YASOFT, fondo transparente)
Salidas:  iconos/logo_<n>.png  (16, 24, 32, 48, 64, 96, 128)
          BDRepairUSB.ico      (multitamano, para la barra de titulo y el exe)

Uso:
    python _devtest\\recolor_logo.py [ruta_logo]
"""
import colorsys
import os
import sys

from PIL import Image

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRADA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "logo.png")
SALIDA = os.path.join(BASE, "iconos")
ICO = os.path.join(BASE, "BDRepairUSB.ico")
TAMANOS = (16, 24, 32, 48, 64, 96, 128)
HUE_META = 142.0 / 360.0          # verde de la app (#2f9e54 / #34d35f)


def recolorear(im):
    """Cambia todos los tonos saturados al azul de la app conservando luz."""
    im = im.convert("RGBA")
    px = im.load()
    ancho, alto = im.size
    for y in range(alto):
        for x in range(ancho):
            r, g, b, a = px[x, y]
            if a < 8:
                px[x, y] = (0, 0, 0, 0)
                continue
            h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
            if s < 0.10:
                # grises, blancos y negros: se dejan casi igual (texto/blanco)
                continue
            r2, g2, b2 = colorsys.hls_to_rgb(HUE_META, l, s)
            px[x, y] = (int(round(r2 * 255)), int(round(g2 * 255)),
                        int(round(b2 * 255)), a)
    return im


def main():
    if not os.path.exists(ENTRADA):
        print("No existe la entrada: %s" % ENTRADA)
        return 1
    os.makedirs(SALIDA, exist_ok=True)
    base = Image.open(ENTRADA).convert("RGBA")
    azul = recolorear(base)

    # version clara (para fondo oscuro) y version original recoloreada
    for tam in TAMANOS:
        img = azul.resize((tam, tam), Image.LANCZOS) if tam != azul.size else azul
        img.save(os.path.join(SALIDA, "logo_%d.png" % tam), "PNG")

    # .ico multitamano para la barra de titulo y el ejecutable
    grande = azul.resize((256, 256), Image.LANCZOS)
    icono = [azul.resize((t, t), Image.LANCZOS) for t in TAMANOS] + [grande]
    icono[-1].save(ICO, format="ICO",
                   sizes=[(t, t) for t in TAMANOS + (256,)])
    print("logo recoloreado -> %s (7 PNG)" % SALIDA)
    print("icono de ventana -> %s" % ICO)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
