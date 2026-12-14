"""Measure the reference collage: card segmentation via colour saturation edges."""
import numpy as np
from PIL import Image

im = Image.open("reference.jpg").convert("RGB")
W, H = im.size
gw, gh = 144, 62
s = im.resize((gw, gh), Image.BILINEAR)
a = np.asarray(s).astype(np.float32)
mx = a.max(axis=2)
mn = a.min(axis=2)
sat = (mx - mn) / np.maximum(mx, 1)
lum = a.mean(axis=2)
print("sat mean %.2f p50 %.2f p90 %.2f" % (sat.mean(), np.median(sat), np.percentile(sat, 90)))
print("lum mean %.1f" % lum.mean())
CH = " .:-=+*#%@"
SH = " .:-=+*#%@"
for y in range(gh):
    r1 = ""
    r2 = ""
    for x in range(gw):
        r1 += CH[min(9, int(lum[y, x]) // 26)]
        r2 += SH[min(9, int(sat[y, x] * 10 // 100))]
    print("%4d|%s |%s" % (y * H // gh, r1, r2))
