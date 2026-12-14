"""Overlay one candidate rectangle at a time on the reference for verification."""
import json
import sys

from PIL import Image, ImageDraw

d = json.loads(open("layout.json", encoding="utf-8").read())
which = [int(v) for v in sys.argv[1:]] or list(range(len(d["cards"])))
img = Image.open("reference.jpg").convert("RGB")
for i in which:
    c = d["cards"][i]
    dr = ImageDraw.Draw(img)
    x0, y0 = c["cx"] - c["w"] / 2, c["cy"] - c["h"] / 2
    x1, y1 = x0 + c["w"], y0 + c["h"]
    dr.rectangle([x0 - 3, y0 - 3, x1 + 3, y1 + 3], outline=(0, 255, 0), width=4)
    dr.rectangle([x0, y0, x0 + 90, y0 + 40], fill=(0, 0, 0))
    dr.text((x0 + 6, y0 + 10), str(i), fill=(255, 255, 0))
img.save("overlay_one.jpg", quality=90)
print("overlay_one.jpg", which)
