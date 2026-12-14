"""Segment the reference collage into card rectangles.

Strategy: card borders are strong straight gradients. Threshold the gradient
magnitude, close it into a line network, find contours, and keep only
axis-aligned (near-upright) rectangles in a plausible size range.
"""
import json

import cv2
import numpy as np

TW, TH = 1440, 3118
src = cv2.imread("reference.jpg")
scale = TW / src.shape[1]
ref = cv2.resize(src, (TW, TH), interpolation=cv2.INTER_AREA)
gray = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY).astype(np.float32)
gray_u8 = gray.astype(np.uint8)

gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
mag = cv2.magnitude(gx, gy)
print("grad p50 %.1f p95 %.1f" % (np.median(mag), np.percentile(mag, 95)))

line_mask = (mag > 26.0).astype(np.uint8) * 255
# close gaps so card borders become contiguous
k = np.ones((3, 3), np.uint8)
line_mask = cv2.dilate(line_mask, k, iterations=1)
line_mask = cv2.morphologyEx(line_mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
cv2.imwrite("lines.jpg", line_mask)

contours, _ = cv2.findContours(line_mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
cards = []
for c in contours:
    area = cv2.contourArea(c)
    if area < 40000:
        continue
    peri = cv2.arcLength(c, True)
    approx = cv2.approxPolyDP(c, 0.02 * peri, True)
    if len(approx) < 4:
        continue
    rect = cv2.minAreaRect(approx)
    (cx, cy), (rw, rh), ang = rect
    rw, rh = float(rw), float(rh)
    if rw < rh:
        rw, rh = rh, rw
        ang += 90
    ang = (ang + 180) % 180
    # cards are upright; allow small tilts
    da = min(abs(ang), abs(ang - 180), abs(ang - 90))
    if da > 25:
        continue
    # area must be reasonably rectangular: contour area / rect area
    if area < 0.42 * rw * rh:
        continue
    if rw < 260 or rh < 200:
        continue
    if area > 0.75 * TW * TH:
        continue
    ratio = area / (rw * rh)
    cards.append({"c": [round(cx, 1), round(cy, 1)], "w": round(rw, 1),
                  "h": round(rh, 1), "a": round(ang, 2), "area": int(area),
                  "fill": round(ratio, 3)})
cards.sort(key=lambda d: -d["area"])
print("cards", len(cards))
for d in cards:
    print(d)
Path_out = "cards_raw.json"
json.dump(cards, open(Path_out, "w"), indent=1)
print("wrote", Path_out)
