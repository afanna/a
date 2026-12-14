"""Hough straight segments on the equalised reference: recover card borders."""
import numpy as np
import cv2

g = cv2.imread("reference.jpg", cv2.IMREAD_GRAYSCALE)
g = cv2.equalizeHist(g)
edges = cv2.Canny(g, 70, 180)
lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=55, minLineLength=130, maxLineGap=12)
segs = []
if lines is not None:
    for arr in lines.reshape(-1, 4):
        x1, y1, x2, y2 = (int(v) for v in arr[:4])
        ang = np.degrees(np.arctan2(y2 - y1, x2 - x1))
        seg = float(np.hypot(x2 - x1, y2 - y1))
        segs.append((seg, x1, y1, x2, y2, ang))
segs.sort(reverse=True)
for s in segs[:80]:
    print("%6.0f  (%4d,%4d)-(%4d,%4d) ang=%6.1f" % s)
print("n", len(segs))
