import os
from PIL import Image

base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(base, "iconos")
nombres = sorted({f.rsplit("_", 1)[0] for f in os.listdir(out) if f.endswith("_48.png")})
cell, pad = 72, 12
cols = 6
filas = (len(nombres) + cols - 1) // cols
img = Image.new("RGBA", (cols * cell, filas * cell), (245, 247, 250, 255))
for i, n in enumerate(nombres):
    ic = Image.open(os.path.join(out, n + "_48.png")).convert("RGBA")
    x = (i % cols) * cell + (cell - 48) // 2
    y = (i // cols) * cell + (cell - 48) // 2
    img.alpha_composite(ic, (x, y))
ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hoja_iconos.png")
img.convert("RGB").save(ruta, "PNG")
print(ruta, len(nombres))
