# -*- coding: utf-8 -*-
"""Genera BDRepairUSB.ico (varios tamanos) a partir de un dibujo simple."""
import os
from PIL import Image, ImageDraw

S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# tarjeta de fondo con esquinas redondas
d.rounded_rectangle([6, 6, 250, 250], radius=46, fill=(31, 106, 235, 255),
                    outline=(18, 52, 110, 255), width=8)

# conector USB (metal)
d.rounded_rectangle([102, 30, 154, 74], radius=6, fill=(214, 222, 234, 255),
                    outline=(120, 132, 152, 255), width=3)
# cuerpo del pendrive
d.rounded_rectangle([84, 74, 172, 226], radius=18, fill=(245, 248, 252, 255),
                    outline=(120, 132, 152, 255), width=4)
# ranura
d.rounded_rectangle([104, 88, 152, 106], radius=6, fill=(31, 58, 95, 255))

# candado = proteccion contra escritura (cuerpo)
d.rounded_rectangle([112, 148, 144, 184], radius=6, fill=(220, 38, 38, 255),
                    outline=(140, 24, 24, 255), width=2)
# shackle
d.arc([116, 124, 140, 156], start=180, end=360, fill=(245, 248, 252, 255), width=7)
# ojo de la llave
d.ellipse([125, 160, 131, 166], fill=(255, 255, 255, 255))

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "BDRepairUSB.ico")
img.save(out, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                                   (64, 64), (128, 128), (256, 256)])
print("ICO ->", out, os.path.getsize(out), "bytes")
