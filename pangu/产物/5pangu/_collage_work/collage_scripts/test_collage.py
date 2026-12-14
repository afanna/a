"""Small synthetic regression tests; no source photos are bundled with the skill."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import cv2
from PIL import Image

from collage_geometry import (ANGLE_CONVENTION, assignment_score, card_from_points,
                              convert_box, display_to_raw_point, normalize_card, quad,
                              raw_to_display_point)
from extract_layout import measure
from build_collage import Collage


class GeometryTests(unittest.TestCase):
    def test_card_normalization_preserves_polygon_and_upright_content(self):
        points = np.array([[80, 40], [210, 70], [190, 320], [60, 290]], np.float32)
        card = card_from_points(points)
        old = {"cx": 135, "cy": 180, "w": 260, "h": 135, "ang": -78}
        normalized = normalize_card(old)
        self.assertLess(abs(normalized["ang"]), 45)
        old_quad = cv2.boxPoints(((old["cx"], old["cy"]),
                                  (old["w"], old["h"]), old["ang"]))
        intersection = cv2.intersectConvexConvex(quad(normalized), old_quad)[0]
        self.assertAlmostEqual(intersection / cv2.contourArea(old_quad), 1, delta=0.01)
        self.assertEqual(card["ang"], normalize_card(card, ANGLE_CONVENTION)["ang"])

    def test_measure_uses_shared_geometry(self):
        card = {"cx": 160, "cy": 160, "w": 80, "h": 220, "ang": 12}
        mask = np.zeros((320, 320), np.uint8)
        points = quad(card).astype(np.int32)
        import cv2
        cv2.fillPoly(mask, [points], 1)
        result = measure([mask], mask.shape)[0]
        self.assertGreater(result["h"], result["w"])
        self.assertAlmostEqual(result["ang"], 12, delta=1)

    def test_all_exif_box_transforms_round_trip(self):
        box = [0.13, 0.21, 0.62, 0.77]
        for orientation in range(1, 9):
            displayed = convert_box(box, raw_to_display_point, orientation)
            restored = convert_box(displayed, display_to_raw_point, orientation)
            self.assertTrue(np.allclose(box, restored), (orientation, restored))

    def test_orientation_matching_prefers_same_aspect(self):
        self.assertLess(assignment_score(0.6, 0.7, 0.75),
                        assignment_score(0.6, 1.7, 0.75))


class RenderTests(unittest.TestCase):
    def make_collage(self):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        (root / "src").mkdir()
        image = Image.new("RGB", (160, 220), (160, 160, 160))
        image.save(root / "src" / "sample.png")
        layout = {"angle_convention": ANGLE_CONVENTION, "w": 360, "h": 780,
                  "cards": [{"cx": 180, "cy": 390, "w": 120, "h": 250, "ang": 0}],
                  "order": [0], "vis": {"0": 1.0}}
        (root / "layout.json").write_text(json.dumps(layout))
        faces = {"faces": {"sample.png": {"box": [0.2, 0.1, 0.8, 0.55], "score": 1}}}
        (root / "faces.json").write_text(json.dumps(faces))
        import argparse
        args = argparse.Namespace(layout=root / "layout.json", faces=root / "faces.json",
                                  src=root / "src", width=360, height=780,
                                  band=[30, 740], target_cover=0.5, seed=1,
                                  swap_threshold=0.5, mask_scale=1,
                                  yunet_model=None, max_face_angle=30)
        return tmp, Collage(args)

    def test_no_face_photo_requires_review_and_enough_slots(self):
        tmp, collage = self.make_collage()
        with tmp:
            Image.new("RGB", (100, 200)).save(collage.src / "cover.png")
            with self.assertRaisesRegex(SystemExit, "Unreviewed.*cover.png"):
                Collage(collage.args)
            collage.faces_doc["no_face"] = ["cover.png"]
            collage.args.faces.write_text(json.dumps(collage.faces_doc))
            mixed = Collage(collage.args)
            self.assertEqual(mixed.photos, ["cover.png", "sample.png"])
            with self.assertRaisesRegex(SystemExit, "1 cards for 2 images"):
                mixed.load_slots()

    def test_face_luma_uses_canvas_rows_and_columns(self):
        tmp, collage = self.make_collage()
        with tmp:
            slots, crops, order, _ = collage.render()
            s, frect = collage.last_items[0]
            polygon = collage.face_poly(s, frect, grow=0)
            mask = collage.mask_of(polygon) & collage.mask_of(quad(s))
            pixels = np.zeros((collage.H, collage.W, 3), dtype=np.uint8)
            pixels[mask] = 200
            frame = Image.fromarray(pixels)
            audit = collage.final_audit(slots, collage.last_items, frame, frame, [], order)
            self.assertEqual(audit[0]["lock_face_luma"], 200.0)

    def test_crop_and_shadow_follow_card_geometry(self):
        tmp, collage = self.make_collage()
        with tmp:
            slots = collage.close_gaps(collage.load_slots())
            crops = {0: Image.new("RGB", (int(slots[0]["w"]), int(slots[0]["h"])),
                                  (180, 180, 180))}
            image = collage.compose(slots, crops, [0])
            x, y = int(slots[0]["cx"]), int(slots[0]["cy"])
            self.assertEqual(image.getpixel((x, y)), (180, 180, 180))
            self.assertTrue(np.allclose(collage.card_to_canvas(slots[0], 0, 0),
                                        quad(slots[0])[0], atol=1))
            frect = (20, 30, 70, 90)
            polygon = collage.face_poly(slots[0], frect, grow=0)
            expected = np.array([collage.card_to_canvas(slots[0], x, y)
                                 for x, y in ((20, 30), (70, 30), (70, 90), (20, 90))])
            self.assertTrue(np.allclose(polygon, expected))


if __name__ == "__main__":
    unittest.main()
