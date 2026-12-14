"""Draw candidate card rectangles (N pixels/cell grid) on the reference."""
import math
import sys

import cv2
import numpy as np

TW, TH = 1440, 3118
CW, CH = 40, 60  # x cell 40 px, y cell 60 px

# (col, row, wcells, hcells)  col*40 px, row*60 px
RECTS = {
    0: (0, 0, 9, 6),
    1: (10, 1, 15, 8),
    2: (28, 0, 7, 9),
    3: (0, 7, 8, 8),
    4: (8, 9, 8, 6),
    5: (17, 8, 10, 9),
    6: (27, 10, 9, 6),
    7: (0, 16, 8, 7),
    8: (8, 17, 8, 6),
    9: (17, 17, 9, 6),
    10: (27, 17, 9, 6),
    11: (0, 23, 8, 6),
    12: (9, 24, 9, 6),
    13: (19, 26, 8, 7),
    14: (28, 25, 9, 6),
    15: (0, 30, 8, 6),
    16: (8, 31, 8, 6),
    17: (17, 33, 8, 5),
    18: (27, 32, 9, 6),
    19: (0, 37, 8, 6),
    20: (9, 38, 9, 6),
    21: (20, 40, 8, 5),
    22: (28, 39, 9, 6),
}
img = cv2.imread("reference.jpg")
sel = [int(v) for v in sys.argv[1:] if v.isdigit()] or list(range(len(RECTS)))
for k in sel:
    cx, cy, wc, hc = RECTS[k]
    x0, y0 = cx * CW, cy * CH
    x1, y1 = x0 + wc * CW, y0 + hc * CH
    cv2.rectangle(img, (x0, y0), (x1, y1), (0, 255, 0), 3)
    cv2.putText(img, str(k), (x0 + 4, y0 + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                (0, 0, 255), 2)
cv2.imwrite("rect_overlay.jpg", img)
print("rect_overlay.jpg", len(sel), "rects")
for k in sel:
    print(k, RECTS[k], "px", RECTS[k][0] * CW, RECTS[k][1] * CH,
          RECTS[k][2] * CW, RECTS[k][3] * CH)
