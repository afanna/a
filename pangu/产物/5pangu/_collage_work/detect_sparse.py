"""Lower the YuNet detection threshold and record every box; write faces_deep.json."""
import sys
import json
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, r"C:\Users\afan\AppData\Roaming\xiaoyiWorkDebug\users\0da15bd2dffe198c\xiaoyiwork\agent\workspace\skills\harmonyos-theme-lockscreen-win\scripts\collage")
from detect_faces import read_photo, oriented_box, detector_model_path  # noqa: E402

src = Path("photos")
det = cv2.FaceDetectorYN_create(str(detector_model_path(Path("models/face_detection_yunet_2023mar.onnx"))),
                                "", (320, 320), 0.3, 0.3, 8000)
out = {}
for name in ("10.png", "6.png"):
    im, orient = read_photo(src / name)
    bgr = np.array(im)[:, :, ::-1].copy()
    h, w = bgr.shape[:2]
    best = None
    for size in ((w, h), (320, 320), (160, 160)):
        if size != (w, h):
            small = cv2.resize(bgr, size, interpolation=cv2.INTER_AREA)
        else:
            small = bgr
        det.setInputSize(size)
        _, faces = det.detect(small)
        cands = []
        if faces is not None and len(faces):
            sx, sy = w / size[0], h / size[1]
            for f in faces:
                x, y, fw, fh = (float(v) for v in f[:4])
                x, y, fw, fh = x * sx, y * sy, fw * sx, fh * sy
                cands.append({"box": [round(x / w, 4), round(y / h, 4),
                                      round((x + fw) / w, 4), round((y + fh) / h, 4)],
                              "score": round(float(f[-1]), 3),
                              "frac": round(fw * fh / (w * h), 4), "set": size})
        cands.sort(key=lambda d: -d["score"])
        print(name, "set", size, "->", cands[:3])
        if cands and (best is None or cands[0]["score"] > best["score"]):
            best = cands[0]
    if best:
        box = oriented_box(tuple(best["box"]), orient)
        out[name] = {"box": [round(v, 4) for v in box], "score": best["score"],
                     "orient": orient, "frac": best["frac"]}
    else:
        out[name] = {"box": None, "score": None, "orient": orient, "frac": None}
print(json.dumps(out, ensure_ascii=False, indent=2))
Path("faces_sparse.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
