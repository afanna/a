"""Detect every face (>=5% of each side) per photo with YuNet -> faces_all.json."""
import sys
import json
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, r"C:\Users\afan\AppData\Roaming\xiaoyiWorkDebug\users\0da15bd2dffe198c\xiaoyiwork\agent\workspace\skills\harmonyos-theme-lockscreen-win\scripts\collage")
from detect_faces import read_photo, eye_angle, oriented_box, detector_model_path  # noqa: E402

src = Path("photos")
model = Path("models/face_detection_yunet_2023mar.onnx")
det = cv2.FaceDetectorYN_create(str(detector_model_path(model)), "", (320, 320), 0.6, 0.3, 5000)
out = {"photos": {}}
for p in sorted(src.iterdir()):
    if p.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
        continue
    im, orient = read_photo(p)
    bgr = np.array(im)[:, :, ::-1].copy()
    h, w = bgr.shape[:2]
    det.setInputSize((w, h))
    _, faces = det.detect(bgr)
    items = []
    if faces is not None and len(faces):
        for f in faces:
            x, y, fw, fh = (float(v) for v in f[:4])
            if fw < 0.05 * w or fh < 0.05 * h:
                continue
            sc = float(f[-1])
            if sc < 0.55:
                continue
            box = (max(0.0, x / w), max(0.0, y / h), min(1.0, (x + fw) / w), min(1.0, (y + fh) / h))
            box = oriented_box(box, orient)
            ea = eye_angle(det, bgr, box)
            items.append({"box": [round(v, 4) for v in box],
                          "score": round(sc, 3),
                          "eye_angle": round(float(ea), 2) if ea is not None else None,
                          "size": round(fw * fh / (w * h), 5)})
    items.sort(key=lambda d: -d["size"])
    out["photos"][p.name] = {"orient": orient, "faces": items,
                             "primary": items[0]["box"] if items else None}
    if items:
        print(f"{p.name} n={len(items)} primary={items[0]['box']} size={items[0]['size']:.2f}"
              f" score={items[0]['score']} angle={items[0]['eye_angle']}")
    else:
        print(f"{p.name} NOFACE")
Path("faces_all.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print("written faces_all.json")
