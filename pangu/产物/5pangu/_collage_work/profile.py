"""Vertical/horizontal line energy profiles: find card borders as straight runs."""
import numpy as np
from PIL import Image

im = np.asarray(Image.open("reference.jpg").convert("RGB")).astype(np.float32)
g = im.mean(2)
gx = np.abs(np.diff(g, axis=1, prepend=0))
gy = np.abs(np.diff(g, axis=0, prepend=0))

def peaks(profile, thresh, min_gap, n):
    idx = np.where(profile > thresh)[0]
    if not len(idx):
        return []
    groups = np.split(idx, np.where(np.diff(idx) > min_gap)[0] + 1)
    out = [int(gr[np.argmax(profile[gr])]) for gr in groups if len(gr) > 3]
    out.sort(key=lambda i: -profile[i])
    return out[:n]

# vertical borders: already binarized columns, count strong vertical-gradient pixels
for y0, y1 in ((160, 420), (560, 860), (1050, 350), (1550, 2050), (2450, 2950)):
    if y1 <= y0:
        continue
    col = (gx[y0:y1] > 40).sum(0)
    print(y0, y1, "vx", sorted(peaks(col, 3, 12, 12)))
for x0, x1 in ((0, 500), (400, 1000), (1000, 1440)):
    row = (gy[:, x0:x1] > 40).sum(1)
    print(x0, x1, "hy", sorted(peaks(row, 3, 12, 10)))
print("---- full-image v-borders", sorted(peaks((gx > 45).sum(0), 6, 15, 20)))
print("---- full-image h-borders", sorted(peaks((gy > 45).sum(1), 6, 15, 20)))
