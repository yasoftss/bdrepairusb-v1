#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Genera los PNG del rail lateral y del toolbar de BDRepairUSB.

Sin emoji (evitamos fuentes de color) y sin dependencias fuera de Pillow:
tarjetas redondeadas de colores con un glifo blanco dibujado con primitivas.
Salida: iconos/<nombre>_48.png e iconos/<nombre>_24.png
"""
import math
import os
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "iconos")
BLANCO = (255, 255, 255, 255)

# nombre -> (color de tarjeta, glifo)
ICONOS = {
    # pestañas / rail
    "soluciones":   ("#1f6feb", "lista"),
    "clientes":     ("#0d9488", "persona"),
    "marcas":       ("#4f46e5", "etiqueta"),
    "herramientas": ("#d97706", "engranaje"),
    "tips":         ("#ca8a04", "bombilla"),
    "estadisticas": ("#7c3aed", "barras"),
    # acciones del toolbar
    "buscar":       ("#2563eb", "lupa"),
    "limpiar":      ("#64748b", "cruz"),
    "editar":       ("#0ea5e9", "lapiz"),
    "agregar":      ("#16a34a", "mas"),
    "importar":     ("#0891b2", "bajar"),
    "csv":          ("#15803d", "doc:CSV"),
    "xlsx":         ("#107c41", "doc:XLS"),
    "pdf":          ("#dc2626", "doc:PDF"),
    "flash":        ("#f59e0b", "chip"),
    "tema":         ("#6366f1", "dia"),
    "licencia":     ("#b45309", "candado"),
    "copiar":       ("#475569", "copias"),
}


def _hex(rgb):
    rgb = rgb.lstrip("#")
    return tuple(int(rgb[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def _fuente(px):
    for ruta in (os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arialbd.ttf"),
                 os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segoeuib.ttf"),
                 os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segoeui.ttf")):
        if os.path.exists(ruta):
            try:
                return ImageFont.truetype(ruta, px)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size=px)
    except TypeError:
        return ImageFont.load_default()


def _centrar(d, caja, texto, fuente, color):
    x0, y0, x1, y1 = caja
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    try:
        d.text((cx, cy), texto, font=fuente, fill=color, anchor="mm")
    except Exception:
        b = d.textbbox((0, 0), texto, font=fuente)
        d.text((cx - (b[2] - b[0]) / 2.0, cy - (b[3] - b[1]) / 2.0 - b[1]),
               texto, font=fuente, fill=color)


def _glifo(d, glifo, tam, color_fondo):
    """Dibuja el glifo blanco (o con texto del color de tarjeta) a escala."""
    u = tam / 48.0

    def L(*v):
        return [c * u for c in v]

    gros = max(2, int(round(5 * u)))
    if glifo == "lista":
        for y in (15, 24, 33):
            d.rounded_rectangle(L(13, y - 2, 35, y + 2), radius=2 * u, fill=BLANCO)
    elif glifo == "persona":
        d.ellipse(L(17, 10, 31, 24), fill=BLANCO)
        d.pieslice(L(11, 26, 37, 52), 180, 360, fill=BLANCO)
    elif glifo == "etiqueta":
        d.polygon(L(12, 12, 30, 12, 38, 22, 22, 38, 12, 28), fill=BLANCO)
        d.ellipse(L(17, 16, 23, 22), fill=color_fondo)
    elif glifo == "engranaje":
        cx = cy = 24 * u
        radio = 12 * u
        # dientes
        for k in range(8):
            a = math.radians(k * 45)
            d.line([cx + (radio - 2 * u) * math.cos(a), cy + (radio - 2 * u) * math.sin(a),
                    cx + (radio + 6 * u) * math.cos(a), cy + (radio + 6 * u) * math.sin(a)],
                   fill=BLANCO, width=max(2, int(round(6 * u))))
        d.ellipse([cx - radio, cy - radio, cx + radio, cy + radio], fill=BLANCO)
        hueco = radio * 0.45
        d.ellipse([cx - hueco, cy - hueco, cx + hueco, cy + hueco], fill=color_fondo)
    elif glifo == "bombilla":
        d.ellipse(L(15, 9, 33, 27), fill=BLANCO)
        d.polygon(L(20, 26, 28, 26, 27, 32, 21, 32), fill=BLANCO)
        d.rounded_rectangle(L(20, 33, 28, 37), radius=1.5 * u, fill=BLANCO)
        d.rounded_rectangle(L(21, 39, 27, 42), radius=1.5 * u, fill=BLANCO)
    elif glifo == "barras":
        for x, h in ((14, 14), (23, 22), (32, 30)):
            d.rounded_rectangle(L(x, 39 - h, x + 6, 39), radius=2 * u, fill=BLANCO)
    elif glifo == "lupa":
        d.ellipse(L(12, 12, 31, 31), outline=BLANCO, width=max(2, int(round(4 * u))))
        d.line(L(29, 29, 38, 38), fill=BLANCO, width=gros + 1)
    elif glifo == "cruz":
        d.line(L(14, 14, 34, 34), fill=BLANCO, width=gros)
        d.line(L(34, 14, 14, 34), fill=BLANCO, width=gros)
    elif glifo == "lapiz":
        d.polygon(L(10, 38, 15, 31, 32, 14, 36, 18, 19, 35), fill=BLANCO)
        d.polygon(L(8, 42, 13, 32, 19, 37), fill=BLANCO)
    elif glifo == "mas":
        d.rounded_rectangle(L(13, 21, 35, 27), radius=3 * u, fill=BLANCO)
        d.rounded_rectangle(L(21, 13, 27, 35), radius=3 * u, fill=BLANCO)
    elif glifo == "bajar":
        d.rounded_rectangle(L(21.5, 9, 26.5, 28), radius=2 * u, fill=BLANCO)
        d.polygon(L(15, 25, 33, 25, 24, 37), fill=BLANCO)
        d.rounded_rectangle(L(12, 39, 36, 43), radius=2 * u, fill=BLANCO)
    elif glifo.startswith("doc:"):
        etiqueta = glifo.split(":", 1)[1]
        d.rounded_rectangle(L(11, 7, 37, 41), radius=4 * u, fill=BLANCO)
        d.polygon(L(29, 7, 37, 15, 29, 15), fill=color_fondo)
        f = _fuente(max(7, int(round(tam * 0.27))))
        _centrar(d, L(11, 17, 37, 41), etiqueta, f, color_fondo)
    elif glifo == "chip":
        d.rounded_rectangle(L(14, 14, 34, 34), radius=3 * u, outline=BLANCO,
                            width=max(2, int(round(3 * u))))
        d.rounded_rectangle(L(20, 20, 28, 28), radius=2 * u, fill=BLANCO)
        for x in (19, 24, 29):
            d.line(L(x, 8, x, 14), fill=BLANCO, width=max(2, int(round(3 * u))))
            d.line(L(x, 34, x, 40), fill=BLANCO, width=max(2, int(round(3 * u))))
            d.line(L(8, x, 14, x), fill=BLANCO, width=max(2, int(round(3 * u))))
            d.line(L(34, x, 40, x), fill=BLANCO, width=max(2, int(round(3 * u))))
    elif glifo == "dia":
        d.ellipse(L(11, 11, 35, 35), fill=BLANCO)
        d.ellipse(L(19, 5, 45, 31), fill=color_fondo)
        d.ellipse(L(8, 34, 14, 40), fill=BLANCO)
        d.ellipse(L(36, 36, 41, 41), fill=BLANCO)
    elif glifo == "candado":
        d.arc(L(16, 8, 32, 30), 180, 360, fill=BLANCO,
              width=max(2, int(round(4 * u))))
        d.rounded_rectangle(L(12, 21, 36, 41), radius=4 * u, fill=BLANCO)
        d.ellipse(L(21, 26, 27, 32), fill=color_fondo)
        d.rounded_rectangle(L(22.5, 30, 25.5, 35), radius=1 * u, fill=color_fondo)
    elif glifo == "copias":
        d.rounded_rectangle(L(19, 8, 39, 28), radius=3 * u, outline=BLANCO,
                            width=max(2, int(round(3 * u))))
        d.rounded_rectangle(L(9, 17, 31, 40), radius=3 * u, fill=BLANCO)
        d.rounded_rectangle(L(14, 24, 26, 27), radius=1.5 * u, fill=color_fondo)
        d.rounded_rectangle(L(14, 31, 22, 34), radius=1.5 * u, fill=color_fondo)
    else:
        f = _fuente(int(tam * 0.5))
        _centrar(d, (0, 0, tam, tam), "?", f, BLANCO)


def generar(nombre, color, glifo, tam):
    color_fondo = _hex(color)
    img = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, tam - 1, tam - 1],
                        radius=max(3, int(round(tam * 0.24))), fill=color_fondo)
    _glifo(d, glifo, tam, color_fondo)
    ruta = os.path.join(OUT, "%s_%d.png" % (nombre, tam))
    img.save(ruta, "PNG")
    return ruta


def main():
    os.makedirs(OUT, exist_ok=True)
    n = 0
    for nombre, (color, glifo) in ICONOS.items():
        for tam in (48, 24):
            generar(nombre, color, glifo, tam)
            n += 1
    print("iconos generados: %d en %s" % (n, OUT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
