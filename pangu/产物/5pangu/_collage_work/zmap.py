"""ASCII luminance map of an image, for reading collage layout geometry."""
import sys
import numpy as np
import cv2

src = sys.argv[1] if len(sys.argv) > 1 else "reference.jpg"
im = np.array(cv2.imdecode(np.fromfile(src, dtype=np.uint8), cv2.IMREAD_COLOR))
if im is None:
    raise SystemExit("cannot read " + src)
gray = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY)
H, W = gray.shape
small = cv2.resize(gray, (110, 120), interpolation=cv2.INTER_AREA).astype(np.int32)
chars = " .:-=+*#%@"
print(src, H, "x", W)
for y in range(small.shape[1]):
    row = ""
    for x in range(small.shape[0]):
        row += chars[min(9, small[x, y] * 10 // 256)]
    print("%4d|%s" % (H * y // 120, row))
