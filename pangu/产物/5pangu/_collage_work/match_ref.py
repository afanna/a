"""Template match the reference against aspect-matched source crops to recover
each card's exact homography. Writes cards.json (quads) + order.json."""
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

REF = "reference.jpg"
TW, TH = 1440, 3118
ref = np.asarray(Image.open(REF).convert("RGB")[:, :, ::-1].copy() if False else
                 Image.open(REF).convert("RGB"))[:, :, ::-1].copy()
ref_gray = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY)

faces = json.loads(Path("faces_all.json").read_text(encoding="utf-8"))["photos"]

# candidate card sizes in reference pixels (width, height, angle) read off the ascii map
CARDS = [
    # cx, cy, w, h, ang (deg, ccw positive, 0 = upright)
    (720, 560, 860, 420, -3),
    (1000, 640, 900, 430, -2),
    (330, 470, 720, 520, 0),
    (560, 880, 760, 380, 0),
    (1050, 1150, 820, 470, 0),
    (300, 1310, 700, 420, 0),
    (760, 1600, 620, 900, 0),
    (1240, 1630, 620, 980, 0),
    (300, 1870, 700, 900, -2),
    (760, 1960, 700, 460, 0),
    (1150, 2010, 900, 460, 0),
    (300, 2330, 720, 460, 0),
    (760, 2270, 700, 480, 0),
    (250, 2640, 720, 520, 0),
    (700, 2580, 620, 480, 0),
    (1120, 2650, 760, 520, 0),
    (300, 2990, 720, 520, 0),
    (760, 2890, 620, 480, 0),
]

def make_card_w(h, w, ang):
    pts = np.float32([[-w/2, -h/2], [w/2, -h/2], [w/2, h/2], [-w/2, h/2]])
    r = np.deg2rad(ang)
    R = np.array([[np.cos(r), -np.sin(r)], [np.sin(r), np.cos(r)]])
    return pts @ R.T + [720, 1560]

def crop(ref, quad):
    W, H = int(np.ptp(quad[:, 0])), int(np.ptp(quad[:, 1]))
    M = cv2.getPerspectiveTransform(quad.astype(np.float32), np.float32(
        [[0, 0], [W, 0], [W, H], [0, H]]))
    return cv2.warpPerspective(ref, M, (W, H)), M, (W, H)

def try_match(ref, quad):
    W, H = max(40, int(np.ptp(quad[:, 0]))), max(40, int(np.ptp(quad[:, 1])))
    M = cv2.getPerspectiveTransform(quad.astype(np.float32),
                              np.float32([[0, 0], [W, 0], [W, H], [0, H]]))
    card = cv2.warpPerspective(ref, M, (W, H))
    best = {}
    for name, info in faces.items():
        if not info.get("primary"):
            continue
        b = info["primary"]
        im = cv2.imread(str(Path("photos") / name))
        if im is None:
            continue
        ih, iw = im.shape[:2]
        fx = (b[0] * iw, b[1] * ih, (b[2] - b[0]) * iw, (b[3] - b[1]) * ih)
        for scale in (4.0, 5.5, 7.0):
            fw, fh = fx[2] * scale, fx[3] * scale
            # crop region centred on the face with card aspect
            cx, cy = fx[0] + fx[2] / 2, fx[1] + fx[3] / 2
            x0 = max(0, min(iw - fw, cx - fw * 0.5))
            y0 = max(0, min(ih - fh, cy - fh * 0.5))
            x1, y1 = x0 + fw, y0 + fh
            if x0 <= 0 or y0 <= 0 or x1 >= iw or y1 >= ih:
                continue
            sub = im[int(y0):int(y1), int(x0):int(x1)]
            sift = cv2.SIFT_create(800)
            k1, d1 = sift.detectAndCompute(cv2.cvtColor(card, cv2.COLOR_BGR2GRAY), None)
            k2, d2 = sift.detectAndCompute(cv2.cvtColor(sub, cv2.COLOR_BGR2GRAY), None)
            if d1 is None or d2 is None or len(k1) < 20 or len(k2) < 20:
                continue
            fl = cv2.BFMatcher().knnMatch(d1, d2, k=2)
            good = [m for m, n in fl if m.distance < 0.75 * n.distance]
            if len(good) < 30:
                continue
            src = np.float32([k1[m.queryIdx].pt for m in good])
            dst = np.float32([k2[m.trainIdx].pt for m in good]) + [x0, y0]
            Hm, inl = cv2.estimateAffinePartial2D(
                src, dst, method=cv2.RANSAC,
                ransacReprojThreshold=3.0, maxIters=4000,
                confidence=0.995, refineIters=20)
            if Hm is None:
                continue
            ninl = int(inl.sum())
            if best.get("ninl", 0) < ninl:
                best = {"name": name, "ninl": ninl, "inliers": good.__len__(),
                        "scale": scale, "Hm": Hm.tolist()}
    return best

results = {}
for i, (cx, cy, w, h, ang) in enumerate(CARDS):
    quad = make_card_w(h, w, ang) + [cx - 720, cy - 1560]
    r = try_match(ref, quad)
    results[f"card{i}"] = {"quad": quad.round().tolist(), "w": w, "h": h,
                           "ang": ang, "center": [cx, cy], "match": r}
    print(i, w, h, "->", (r.get("name"), r.get("ninl")) if r else None)
Path("card_analysis.json").write_text(json.dumps(results, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
print("done")
