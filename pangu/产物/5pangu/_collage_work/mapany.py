"""ASCII map of an image at a custom grid."""
import sys
import numpy as np
from PIL import Image

src = sys.argv[1]
gw = int(sys.argv[2])
gh = int(sys.argv[3])
im = Image.open(src).convert("RGB").resize((gw, gh), Image.BOX)
a = np.asarray(im).astype(np.float32)
g = a.mean(2)
H, W = Image.open(src).size
CH = " .:-=+*#%@"
print("%s %dx%d grid %dx%d" % (src, W, H, gw, gh))
for y in range(gh):
    row = ""
    for x in range(gw):
        row += CH[min(9, int(g[y, x]) // 26)]
    print("%5d|%s" % (y * H // gh, row))
