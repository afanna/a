"""Detect one face per source photo with YuNet and write faces.json.

Reads every image in a directory with PIL (source files often carry a .png
extension while really being WebP/AVIF), detects faces, and stores the largest
face as a normalised (x0, y0, x1, y1) box. Missed photos are listed so the
caller can supply boxes by hand instead of silently using wrong geometry.
"""
import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from collage_geometry import convert_box, display_to_raw_point

DEFAULT_MODEL_URL = ("https://media.githubusercontent.com/media/opencv/opencv_zoo/"
                     "main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".bmp"}


def load_bgr(path):
    with Image.open(path) as im:
        return np.array(ImageOps.exif_transpose(im).convert("RGB"))[:, :, ::-1].copy()


def oriented_box(box, orientation):
    return convert_box(box, display_to_raw_point, orientation)


def read_photo(path):
    with Image.open(path) as im:
        orientation = im.getexif().get(274, 1)
        return ImageOps.exif_transpose(im).convert("RGB"), orientation


def eye_angle(detector, bgr, box):
    h, w = bgr.shape[:2]
    detector.setInputSize((w, h))
    _, faces = detector.detect(bgr)
    if faces is None:
        return None
    cx = (box[0] + box[2]) * w / 2
    cy = (box[1] + box[3]) * h / 2
    best = min(faces, key=lambda f: (f[0] + f[2] / 2 - cx) ** 2 + (f[1] + f[3] / 2 - cy) ** 2)
    return math.degrees(math.atan2(float(best[7] - best[5]), float(best[6] - best[4])))


def detect_file(detector, path, min_score):
    image, orientation = read_photo(path)
    bgr = np.array(image)[:, :, ::-1].copy()
    h, w = bgr.shape[:2]
    detector.setInputSize((w, h))
    _, faces = detector.detect(bgr)
    if faces is None or not len(faces):
        return None
    best = max(faces, key=lambda f: float(f[2]) * float(f[3]))
    score = float(best[-1])
    if score < min_score:
        return None
    x, y, fw, fh = (float(v) for v in best[:4])
    box = (max(0.0, x / w), max(0.0, y / h),
           min(1.0, (x + fw) / w), min(1.0, (y + fh) / h))
    return {"box": [round(v, 4) for v in oriented_box(box, orientation)],
            "exif_orientation": orientation,
            "eye_angle": round(eye_angle(detector, bgr, box), 2),
            "score": round(score, 4)}


def detector_model_path(path):
    """OpenCV ONNX loading on Windows can fail for non-ASCII paths."""
    try:
        str(path).encode("ascii")
        return path
    except UnicodeEncodeError:
        import tempfile
        dst = Path(tempfile.gettempdir()) / "ai_collage_yunet.onnx"
        dst.write_bytes(path.read_bytes())
        return dst


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", required=True, type=Path, help="directory of source photos")
    ap.add_argument("--model", required=True, type=Path, help="YuNet .onnx model file")
    ap.add_argument("--out", required=True, type=Path, help="output faces.json")
    ap.add_argument("--exclude", nargs="*", default=[], help="non-source image names to exclude")
    ap.add_argument("--min-score", type=float, default=0.5)
    ap.add_argument("--max-eye-angle", type=float, default=30.0,
                    help="warn when the eye-line tilt exceeds this many degrees")
    args = ap.parse_args()

    if not args.model.is_file():
        raise SystemExit(f"YuNet model not found: {args.model}\n"
                         f"Download it from:\n  {DEFAULT_MODEL_URL}")

    detector = cv2.FaceDetectorYN_create(str(detector_model_path(args.model)), "", (320, 320),
                                         args.min_score, 0.3, 5000)
    result, missed, tilted = {}, [], []
    files = sorted(p for p in args.src.iterdir()
                   if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES
                   and p.name not in set(args.exclude))
    for path in files:
        found = detect_file(detector, path, args.min_score)
        if found is None:
            missed.append(path.name)
            print(f"MISS {path.name}")
        else:
            result[path.name] = found
            if abs(found["eye_angle"]) > args.max_eye_angle:
                tilted.append(path.name)
            print(f"FACE {path.name} {found['box']} score={found['score']} "
                  f"eye_angle={found['eye_angle']}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"box_space": "raw_pixels", "faces": result,
                                    "missed": missed, "tilted": tilted,
                                    "excluded": args.exclude},
                                   ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"FACES_WRITTEN {args.out} detected={len(result)} missed={len(missed)}")
    if missed:
        print("Add hand-measured boxes for the missed names into the 'faces' map; "
              "do not guess from a downscaled preview.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
