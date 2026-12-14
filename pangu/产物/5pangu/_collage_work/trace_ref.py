"""Extract card quads from the reference collage via saturation/edge masks.

Writes layout.json in the shape build_collage.py expects, but the cards are
traced from the reference's own composited photographs so the reference's
overlap order is preserved.
"""
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

REF = "reference.jpg"
TW, TH = 1440, 3118
GW, GH = 144, 312  # 10 px cells

img = Image.open(REF).convert("RGB").resize((TW, TH), Image.LANCZOS)
a = np.asarray(img).astype(np.float32)
hsv = cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
lum = a.mean(axis=2)

# coarse glow estimate: heavy blur of the same image
small = cv2.resize(lum, (12, 26), interpolation=cv2.INTER_AREA)
glow = cv2.resize(small, (TW, TH), interpolation=cv2.INTER_CUBIC)

d = cv2.absdiff(lum, glow)
mask = ((d > 14) | (hsv[:, :, 1] > 40)).astype(np.uint8) * 255
mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))

n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
parts = []
for i in range(1, n):
    x, y, cw, ch, area = stats[i]
    if area < TW * TH * 0.008:
        continue
    parts.append((labels == i).astype(np.uint8) * 255)
print("components", len(parts))

cards = []
for idx, part in enumerate(parts):
    contours, _ = cv2.findContours(part, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cnt = max(contours, key=cv2.contourArea)
    (cx, cy), (rw, rh), ang = cv2.minAreaRect(cnt)
    rect = (min(abs(rw), TW), min(abs(rh), TH))
    if rect[0] < 120 or rect[1] < 120:
        print("skip small", rect)
        continue
    # keep the upright angle convention: w is the longer side
    box = cv2.boxPoints(((cx, cy), rect, ang))
    order = np.argsort(box[:, 0])
    quad_pts = box[order]
    # four corners in order: left-top, left-bottom, right-bottom, right-top
    lt = box[np.argmin(box[:, 0] + box[:, 1])]
    rb = box[np.argmax(box[:, 0] + box[:, 1])]
    lb = box[np.argmax(box[:, 1] - box[:, 0])]
    rt = box[np.argmax(box[:, 0] - box[:, 1])]
    poly = np.float32([lt, rt, rb, lb])
    cards.append({"idx": idx, "pts": poly, "area": float(cv2.contourArea(cnt)),
                  "rect": rect, "center": (float(cx), float(cy)), "angle": float(ang)})
print("cards", len(cards))
cards.sort(key=lambda c: -c["area"])
big = cards[0]
print("largest", big["rect"], big["center"])
for c in cards:
    print(c["idx"], [round(v) for v in c["rect"]], [round(v) for v in c["center"]], round(c["area"]))
np.save("_cards.npy", np.array([c["pts"].tolist() for c in cards], dtype=np.float32))
json.dump({"cards": [{k: (v.tolist() if isinstance(v, np.ndarray) else v)
                      for k, v in c.items() if k != "pts"}
                     for c in cards]}, open("_cards_raw.json", "w"), indent=1)
print("wrote _cards.npy")
