"""Overlay detected face boxes on thumbnails for visual verification."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

data = json.loads(Path("faces_all.json").read_text(encoding="utf-8"))
missing = json.loads(Path("faces_sparse.json").read_text(encoding="utf-8"))
rows, cols = 5, 4
tile = 300
out = Image.new("RGB", (cols * tile, rows * (tile + 18)), (18, 18, 20))
dr = ImageDraw.Draw(out)
for i, name in enumerate(sorted(data["photos"])):
    info = data["photos"][name]
    im = Image.open(Path("photos") / name).convert("RGB")
    W, H = im.size
    s = min(tile / W, tile / H)
    im = im.resize((max(1, int(W * s)), max(1, int(H * s))), Image.LANCZOS)
    cx, cy = (i % cols) * tile, (i // cols) * (tile + 18)
    out.paste(im, (cx + (tile - im.width) // 2, cy + 18 + (tile - im.height) // 2))
    boxes = info["faces"]
    if not boxes and name in missing and missing[name].get("box"):
        boxes = [{"box": missing[name]["box"], "score": "sparse"}]
    for bi, b in enumerate(boxes):
        x0, y0, x1, y1 = b["box"]
        col = (0, 255, 120) if bi == 0 else (255, 200, 0)
        dr.rectangle([cx + (tile - im.width) // 2 + x0 * im.width,
                      cy + 18 + (tile - im.height) // 2 + y0 * im.height,
                      cx + (tile - im.width) // 2 + x1 * im.width,
                      cy + 18 + (tile - im.height) // 2 + y1 * im.height],
                     outline=col, width=2)
    dr.text((cx + 6, cy + 3), f"{name} {'OK' if boxes else 'MISS'}", fill=(255, 255, 255))
out.save("faces_check.jpg", quality=90)
print("faces_check.jpg", out.size)
