"""ASCII luminance map + colour grid, for reading collage geometry."""
import sys
import numpy as np
from PIL import Image

src = sys.argv[1] if len(sys.argv) > 1 else "reference.jpg"
gw = int(sys.argv[2]) if len(sys.argv) > 2 else 72
gh = int(sys.argv[3]) if len(sys.argv) > 3 else 58
im = Image.open(src).convert("RGB")
W, H = im.size
im = im.resize((W // W * gw + gw * (W // gw) - (W // gw) * gw + 0 or gw, gh), Image.BILINEAR)
im = Image.open(src).convert("RGB").resize((gw, gh), Image.BILINEAR)
a = np.asarray(im).astype(np.float32)
g = a.mean(axis=2)
chars = " .:-=+*#%@"
print(src, W, H, "grid", gw, "x", gh)
for y in range(gh):
    row = ""
    for x in range(gw):
        row += chars[min(9, int(g[y, x]) // 26)]
    print("%4d|%s" % (W * 0 + y * H // gh, row))
