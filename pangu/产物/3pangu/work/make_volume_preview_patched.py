"""Generate the volume preview from a phone HWT.

The skill's `volume_theme.read_volume_colors` looks up the pattern.json
resource id in a dict keyed by field ids, so it always returns nothing.
We patch that reader here and reuse `make_volume_preview` for rendering.
"""
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(
    0,
    r"C:\Users\afan\AppData\Roaming\xiaoyiWorkDebug\users\0da15bd2dffe198c"
    r"\xiaoyiwork\agent\workspace\skills\harmonyos-theme-lockscreen-win\scripts",
)

import make_volume_preview as m
import volume_theme as volume_theme

HWT = Path(r"D:\小艺Work工作空间\20261214102457\几何派对主题\pkg\build\pkg.hwt")
OUT = Path(r"D:\小艺Work工作空间\20261214102457\几何派对主题\preview_work\panels\volume.png")

# pattern.json resource id (p-skin-voice-*) -> preview field id (volume_*)
BY_RESOURCE = {rid: field for field, rid in volume_theme.VOLUME_FIELDS.items()}


def read_volume_colors(root, *, allow_empty=False):
    colors = {"light": {}, "dark": {}}
    for mode, relative in volume_theme.PATTERN_PATHS.items():
        path = root / relative
        if not path.is_file():
            continue
        pattern = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(pattern, dict) or not isinstance(pattern.get("color"), list):
            continue
        for entry in pattern["color"]:
            if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                continue
            field = BY_RESOURCE.get(entry["name"])
            if field is None:
                continue
            value = entry.get("value")
            if not isinstance(value, str):
                continue
            argb = value.lstrip("#")
            if len(argb) == 6:
                argb = "FF" + argb
            colors[mode][field] = "#" + argb
    return colors


m.read_volume_colors = read_volume_colors
volume_theme.read_volume_colors = read_volume_colors

with zipfile.ZipFile(HWT) as package:
    m.render(zipfile.Path(package), OUT, None)
print("VOLUME_PREVIEW", OUT)
