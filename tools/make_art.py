#!/usr/bin/env python3
"""Renders the profile name as shaded, extruded ASCII art -> banner.txt

Usage: make_art.py [TEXT] [OUT]   (needs: pip install pillow numpy)
"""
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

TEXT = sys.argv[1] if len(sys.argv) > 1 else "BOXDELTA"
OUT = sys.argv[2] if len(sys.argv) > 2 else "banner.txt"
FONT = "DejaVuSans-Bold.ttf"

COLS, ROWS = 150, 25
CX, CY = 8, 16                      # hi-res pixels per character cell (1:2, so pixels are square)
W, H = COLS * CX, ROWS * CY

# --- front face mask --------------------------------------------------------
font = ImageFont.truetype(FONT, 400)
tracking = 40
widths = [font.getbbox(c)[2] - font.getbbox(c)[0] for c in TEXT]
tw = sum(widths) + tracking * (len(TEXT) - 1)
big = Image.new("L", (tw + 80, 700), 0)
d = ImageDraw.Draw(big)
x = 40
for c, w in zip(TEXT, widths):
    bx = font.getbbox(c)[0]
    d.text((x - bx, 40), c, font=font, fill=255)
    x += w + tracking
big = big.crop(big.getbbox())

depth = 40                          # extrusion depth in hi-res px
fw, fh = W - depth - 16 * CX // 4, H - depth - 2 * CY - 8
front = big.resize((fw, fh), Image.LANCZOS)
F = Image.new("L", (W, H), 0)
F.paste(front, (CX, CY))
Fa = np.asarray(F, dtype=np.float32) / 255.0

# --- extrusion (down-right), darker the farther back ------------------------
ext = np.zeros_like(Fa)
steps = depth
for k in range(steps, 0, -1):
    shifted = np.roll(np.roll(Fa, k, axis=0), k, axis=1)
    val = 0.36 - 0.24 * (k / steps)           # near the face brighter, far end darker
    ext = np.where(shifted > 0.5, val, ext)

# --- front face: rounded bevel lighting ------------------------------------
height = np.asarray(F.filter(ImageFilter.GaussianBlur(10)), dtype=np.float32) / 255.0
gy, gx = np.gradient(height)
s = 9.0
nx, ny, nz = -gx * s, -gy * s, np.ones_like(height)
nl = np.sqrt(nx * nx + ny * ny + nz * nz)
nx, ny, nz = nx / nl, ny / nl, nz / nl
L = np.array([-0.55, -0.65, 0.52])
L /= np.linalg.norm(L)
lam = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
face = 0.74 + 1.1 * (lam - lam[Fa > 0.9].mean()) if (Fa > 0.9).any() else lam
face = np.clip(face, 0.50, 1.0)
# fine highlight on lit edges
rim = np.clip(-(gx + gy) * 14, 0, 1) * Fa
face = np.clip(face + 0.35 * rim, 0, 1)

B = np.where(Fa > 0.5, face, ext)
# soften the face edge so characters change smoothly around it
edge = np.clip((Fa - 0.2) / 0.6, 0, 1)
B = np.where(Fa > 0.5, B, np.where(Fa > 0.02, ext * (1 - edge) + face * edge, ext))

# ambient halo
halo = np.asarray(F.filter(ImageFilter.GaussianBlur(26)), dtype=np.float32) / 255.0
B = np.maximum(B, halo * 0.06)

# --- down-sample to cells, ordered-dither onto a clean density ramp ----------
RAMP = " .:-=+*#%@"
cells = B.reshape(ROWS, CY, COLS, CX).mean(axis=(1, 3))
bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0
lines, levels = [], []
n = len(RAMP) - 1
for r in range(ROWS):
    row, lv = [], []
    for c in range(COLS):
        v = min(1.0, float(cells[r, c])) ** 0.85
        if v < 0.04:
            row.append(" "); lv.append(0); continue
        q = int(np.floor(v * n + (bayer[r % 4, c % 4] - 0.5) * 0.4 + 0.5))
        q = max(1, min(n, q))
        row.append(RAMP[q]); lv.append(q)
    lines.append("".join(row)); levels.append("".join(str(x) for x in lv))

while lines and not lines[0].strip():
    lines.pop(0); levels.pop(0)
while lines and not lines[-1].strip():
    lines.pop(); levels.pop()
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
with open(OUT.replace(".txt", ".lv"), "w", encoding="utf-8") as f:
    f.write("\n".join(levels) + "\n")
Image.fromarray((np.clip(cells, 0, 1) * 255).astype("uint8")).resize((COLS * 6, ROWS * 12)).save("art_preview.png")
print(len(lines), "rows x", COLS, "cols")
