"""Tile-wise colour/edge snapshot of the reference to locate card bodies."""
import sys

import numpy as np
from PIL import Image

src = sys.argv[1] if len(sys.argv) > 1 else "reference.jpg"
gw = int(sys.argv[2]) if len(sys.argv) > 2 else 36
gh = int(sys.argv[3]) if len(sys.argv) > 3 else 52
im = Image.open(src).convert("RGB")
W, H = im.size
small = np.asarray(im.resize((gw, gh), Image.BOX)).astype(np.float32)
g = small.mean(2)
mx = small.max(2)
mn = small.min(2)
sat = (mx - mn) / np.maximum(mx, 1)
print(src, W, H)
print("legend: o=lum<34, -=34-55, :=55-80, +=80-110, *=110-150, #=>150")
for y in range(gh):
    r = ""
    for x in range(gw):
        v = g[y, x]
        ch = "o" if v < 34 else "-" if v < 55 else ":" if v < 80 else "+" if v < 110 else "*" if v < 150 else "#"
        r += ch
    print("%5d|%s" % (y * H // gh, r))
print("saturation map (digits = round(sat*9))")
for y in range(gh):
    r = ""
    for x in range(gw):
        r += str(min(9, int(sat[y, x] * 10)))
    print("%5d|%s" % (y * H // gh, r))
