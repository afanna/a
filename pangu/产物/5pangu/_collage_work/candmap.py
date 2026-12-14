"""Render candidate card layouts to compare against the reference visually."""
import json
import sys

import cv2
import numpy as np

TW, TH = 1688, 3368
# (cx,cy,w,h,angle_deg_ccw)
CARDS = {
    "A": (420, 300, 640, 556, -2),
    "B": (1180, 420, 800, 470, -1.5),
    "C": (300, 930, 500, 420, 0),
    "D": (760, 1300, 620, 380, 0),
    "E": (1200, 980, 760, 420, 0),
    "F": (330, 1700, 560, 480, 0),
    "G": (940, 1800, 520, 760, 0),
    "H": (1320, 2050, 520, 800, 0),
    "I": (350, 2300, 560, 760, 0),
    "J": (840, 2350, 560, 420, 0),
    "K": (1280, 2560, 700, 420, 0),
    "L": (330, 2900, 560, 420, 0),
    "M": (880, 2850, 520, 420, 0),
    "N": (1400, 3200, 400, 300, 0),
    "O": (200, 3400, 400, 300, 0),
    "P": (700, 3200, 420, 300, 0),
    "Q": (1450, 3560, 400, 300, 0),
}
val = sys.argv[1] if len(sys.argv) > 1 else "A"
if val == "ALL":
    show = list(CARDS)
elif "," in val:
    show = val.split(",")
else:
    show = [val]
canvas = np.zeros((TH, TW, 3), np.uint8)
canvas[:] = (40, 44, 52)
col = (150, 150, 150)
for k in show:
    cx, cy, w, h, a = CARDS[k]
    box = cv2.boxPoints(((cx, cy), (w, h), a))
    box = box.astype(np.int32)
    cv2.fillPoly(canvas, [box], (40, 80, 160))
    cv2.polylines(canvas, [box], True, col, 2)
    # diagonal marks so the card content is readable
    cv2.line(canvas, tuple(box[0]), tuple(box[2]), (60, 110, 190), 1)
cv2.putText(canvas, " ".join(show), (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
out = "cand_%s.jpg" % ("all" if len(show) == len(CARDS) else "".join(show))
cv2.imwrite(out, canvas)
print(out)
for k in show:
    print(k, CARDS[k])
