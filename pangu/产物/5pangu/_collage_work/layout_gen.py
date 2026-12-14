"""Second pass at card rectangles from the 44x64 ascii map, then a 96x208 map
mid-run for a sanity check; writes layout.json for build_collage.py."""
import json

# coordinates in reference pixels (1440 x 3118), each (cx, cy, w, h, ang)
CARDS = [
    (300, 200, 460, 420, -1),
    (840, 160, 560, 340, 0),
    (1320, 250, 460, 380, 0),
    (230, 560, 400, 340, 0),
    (660, 470, 360, 260, 0),
    (1180, 560, 320, 260, 0),
    (1030, 860, 380, 340, 0),
    (1400, 900, 300, 300, 0),
    (560, 900, 300, 260, 0),
    (210, 1180, 380, 320, 0),
    (820, 1180, 420, 300, 0),
    (1200, 1250, 420, 300, 0),
    (300, 1500, 420, 300, 0),
    (760, 1520, 460, 320, 0),
    (1180, 1600, 420, 300, 0),
    (200, 1800, 400, 300, 0),
    (640, 1830, 420, 300, 0),
    (1140, 1930, 420, 300, 0),
    (330, 2080, 420, 340, 0),
    (760, 2130, 460, 320, 0),
    (1200, 2230, 420, 300, 0),
    (230, 2350, 420, 300, 0),
    (640, 2400, 400, 280, 0),
    (1050, 2530, 420, 300, 0),
    (330, 2700, 420, 300, 0),
    (800, 2760, 460, 320, 0),
    (1210, 2900, 420, 300, 0),
    (250, 3000, 380, 300, 0),
]
cards = [{"cx": c[0], "cy": c[1], "w": c[2], "h": c[3], "ang": float(c[4])} for c in CARDS]
order = list(range(len(cards)))
doc = {"w": 1440, "h": 3118, "angle_convention": "pil_ccw_upright_v2",
       "cards": cards, "order": order,
       "vis": {k: 0.5 for k in order}}
open("layout.json", "w", encoding="utf-8").write(json.dumps(doc, indent=1))
print("layout.json cards", len(cards))
