"""Recover the reference collage card grid from Hough line segments.

Card borders show up as long straight lines; grouped by axis direction they
give vertical and horizontal edge x/y positions. Scanline intersections turn
those into rectangles, which are written as layout.json.
"""
import json
import math

import cv2
import numpy as np

g = cv2.equalizeHist(cv2.imread("reference.jpg", cv2.IMREAD_GRAYSCALE))
edges = cv2.Canny(g, 70, 180)
lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=45, minLineLength=150, maxLineGap=14)
segs = []
for arr in lines.reshape(-1, 4):
    x1, y1, x2, y2 = (int(v) for v in arr[:4])
    ang = math.degrees(math.atan2(y2 - y1, x1 - x1))
    angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
    L = float(np.hypot(x2 - x1, y2 - y1))
    segs.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2, "len": L,
                 "ang": angle, "cx": (x1 + x2) / 2, "cy": (y1 + y2) / 2})
print("segments", len(segs))

horiz = [s for s in segs if abs(s["ang"] - 6.8) < 3 or abs(s["ang"] + 6.8) < 3]
vert = [s for s in segs if abs(abs(s["ang"]) - 79.5) < 4 or abs(abs(s["ang"]) - 89.0) < 4]
card_h = [s for s in segs if 8 < abs(s["ang"]) < 16]
print("vert", len(vert), "horiz", len(horiz), "card-tilt", len(card_h))

for s in sorted(card_h, key=lambda d: -d["len"])[:12]:
    print("card-edge len=%.0f cx=%.0f cy=%.0f ang=%.1f" % (s["len"], s["cx"], s["cy"], s["ang"]))
for s in sorted(vert, key=lambda d: -d["len"])[:14]:
    print("v len=%.0f x=%.0f cy=%.0f" % (s["len"], (s["x1"] + s["x2"]) / 2, s["cy"]))
