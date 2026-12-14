"""Fill an extracted collage layout with source photos and audit their primary faces.

Model output never becomes the wallpaper. The template only supplies geometry;
this script owns every real pixel, the face-protection search and the final
audit. Each source photo is used at most once.

Inputs: layout.json from extract_layout.py, a photo directory, faces.json from
detect_faces.py. Outputs: lock/unlock/home wallpapers plus audit.json.
"""
import argparse
import json
import math
import random
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from collage_geometry import (ANGLE_CONVENTION, assignment_score, card_from_points,
                              convert_box, display_to_raw_point, normalize_angle, normalize_card, quad,
                              raw_to_display_point)
from detect_faces import detector_model_path

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".bmp"}


class FaceVerifier:
    def __init__(self, model_path):
        self.detector = (cv2.FaceDetectorYN_create(str(detector_model_path(model_path)), "", (320, 320),
                                                   0.5, 0.3, 5000)
                         if model_path else None)

    def angle(self, im, raw_box, orientation):
        if self.detector is None:
            return None
        quarter_turn = orientation in (5, 6, 7, 8)
        if quarter_turn:
            im = im.rotate(-90, expand=True)
        bgr = np.array(im)[:, :, ::-1].copy()
        h, w = bgr.shape[:2]
        self.detector.setInputSize((w, h))
        _, faces = self.detector.detect(bgr)
        if faces is None:
            return None
        cx = (raw_box[0] + raw_box[2]) * w / 2
        cy = (raw_box[1] + raw_box[3]) * h / 2
        face = min(faces, key=lambda f: ((f[0] + f[2] / 2 - cx) ** 2
                                         + (f[1] + f[3] / 2 - cy) ** 2))
        angle = math.degrees(math.atan2(float(face[7] - face[5]),
                                       float(face[6] - face[4])))
        return normalize_angle(angle - (90 if quarter_turn else 0))


class Collage:
    def __init__(self, args):
        self.args = args
        self.W, self.H = args.width, args.height
        self.layout = json.loads(args.layout.read_text(encoding="utf-8"))
        self.src = args.src
        self.faces_doc = json.loads(args.faces.read_text(encoding="utf-8"))
        self.face_meta = self.faces_doc["faces"]
        excluded = set(self.faces_doc.get("excluded", []))
        self.photos = sorted(p.name for p in self.src.iterdir()
                             if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES
                             and p.name not in excluded)
        if not self.photos:
            raise SystemExit("No source images found.")
        self.faces = {name: self.face_meta[name]["box"] for name in self.photos
                      if name in self.face_meta}
        no_face = set(self.faces_doc.get("no_face", []))
        unresolved = set(self.photos) - self.faces.keys() - no_face
        if unresolved:
            raise SystemExit("Unreviewed face detection: " + ", ".join(sorted(unresolved)))
        self.photo_info = {}
        for name in self.photos:
            with Image.open(self.src / name) as im:
                orientation = im.getexif().get(274, 1)
                w, h = ImageOps.exif_transpose(im).size
                self.photo_info[name] = (orientation, w / h)
                if (name in self.faces and self.faces_doc.get("box_space") == "raw_pixels"
                        and self.face_meta[name].get("box_space") != "displayed_pixels"):
                    self.faces[name] = convert_box(self.faces[name], raw_to_display_point,
                                                   orientation)
        self.verifier = FaceVerifier(args.yunet_model) if args.yunet_model else None
        self.face_angles = {}
        for name in list(self.faces):
            if self.face_meta[name].get("manual", False):
                continue
            if self.verifier is not None:
                with Image.open(self.src / name) as im:
                    orientation = im.getexif().get(274, 1)
                    display = ImageOps.exif_transpose(im).convert("RGB")
                raw_box = convert_box(self.faces[name], display_to_raw_point, orientation)
                if orientation not in (1, 2, 3, 4):
                    raw_box = convert_box(raw_box, lambda x, y, _: (1 - y, x), 1)
                angle = self.verifier.angle(display, raw_box, orientation)
                if angle is not None:
                    self.face_meta[name]["eye_angle"] = round(angle, 2)
        self.scale = args.mask_scale

    # ---------- geometry ----------
    def load_slots(self):
        cards = [normalize_card(c, self.layout.get("angle_convention"))
                 for c in self.layout["cards"]]
        vis = {int(k): v for k, v in self.layout["vis"].items()}
        order = [k for k in self.layout["order"] if k in vis]
        tw, th = self.layout["w"], self.layout["h"]
        if tw <= 0 or th <= 0 or sorted(order) != list(range(len(cards))):
            raise SystemExit("Invalid layout dimensions or card order.")
        want = len(self.photos)
        if len(cards) < want:
            raise SystemExit(f"Not enough layout cards: {len(cards)} cards for {want} images.")
        drop_n = max(0, len(cards) - want)
        drop = sorted(vis, key=lambda k: vis[k])[:drop_n]
        keep = [k for k in range(len(cards)) if k not in drop]
        for k in drop:
            best, best_ov = None, -1
            for j in keep:
                ov = cv2.intersectConvexConvex(quad(cards[k]), quad(cards[j]))[0]
                if ov > best_ov:
                    best, best_ov = j, ov
            if best is not None:
                cards[best].update(card_from_points(np.vstack([quad(cards[k]),
                                                               quad(cards[best])])))
        sx, sy = self.W / tw, self.H / th
        slots = [dict(src=k, cx=cards[k]["cx"] * sx, cy=cards[k]["cy"] * sy,
                      w=cards[k]["w"] * sx, h=cards[k]["h"] * sy,
                      ang=cards[k]["ang"])
                 for k in keep]
        bounds = [np.ptp(quad(s), axis=0) for s in slots]
        top = min(s["cy"] - b[1] / 2 for s, b in zip(slots, bounds))
        bot = max(s["cy"] + b[1] / 2 for s, b in zip(slots, bounds))
        band = self.args.band
        ky = (band[1] - band[0]) / max(1.0, bot - top)
        for s in slots:
            s["cy"] = band[0] + (s["cy"] - top) * ky
            s["w"] *= ky
            s["h"] *= ky
        slots.sort(key=lambda s: order.index(s["src"]))
        return slots

    def coverage(self, slots):
        m = np.zeros((self.H // self.scale, self.W // self.scale), np.uint8)
        for s in slots:
            cv2.fillPoly(m, [(quad(s) / self.scale).astype(np.int32)], 1)
        y0, y1 = self.args.band[0] // self.scale, self.args.band[1] // self.scale
        return float(m[y0:y1].mean())

    def close_gaps(self, slots):
        lo, hi = 1.0, 2.4
        for _ in range(24):
            g = (lo + hi) / 2
            trial = [self._clamped(c, g) for c in slots]
            if self.coverage(trial) < self.args.target_cover:
                lo = g
            else:
                hi = g
        out = [self._clamped(c, hi) for c in slots]
        print(f"gap close grow={hi:.3f} coverage={self.coverage(out)*100:.1f}%")
        return out

    def _clamped(self, c, g):
        w, h = c["w"] * g, c["h"] * g
        return dict(cx=min(max(c["cx"], w * 0.30), self.W - w * 0.30),
                    cy=min(max(c["cy"], h * 0.30), self.H - h * 0.30),
                    w=w, h=h, ang=c["ang"])

    # ---------- photo handling ----------
    def load_photo(self, name):
        with Image.open(self.src / name) as im:
            return ImageOps.exif_transpose(im).convert("RGB")

    def crop_card(self, im, box, cw, ch, tx, ty, rnd, zoom=1.0):
        """zoom enlarges the crop window, so a larger zoom makes the face smaller."""
        iw, ih = im.size
        fx0, fy0, fx1, fy1 = box[0] * iw, box[1] * ih, box[2] * iw, box[3] * ih
        fcx, fcy = (fx0 + fx1) / 2, (fy0 + fy1) / 2
        fh = max(8.0, fy1 - fy0)
        aspect = cw / ch
        crop_h = fh * rnd.uniform(1.9, 2.4) * zoom
        crop_w = crop_h * aspect
        if crop_w > iw * 1.7:
            crop_w = iw * 1.7
            crop_h = crop_w / aspect
        crop_h = min(crop_h, ih * 1.7)
        crop_w = crop_h * aspect
        left = max(-crop_w * 0.2, min(fcx - tx * crop_w, iw - crop_w * 0.8))
        top = max(-crop_h * 0.2, min(fcy - ty * crop_h, ih - crop_h * 0.8))
        cw_i, ch_i = int(round(cw)), int(round(ch))
        pad = 600
        canvas = Image.new("RGB", (int(crop_w) + pad * 2, int(crop_h) + pad * 2), (0, 0, 0))
        canvas.paste(im, (pad - int(round(left)), pad - int(round(top))))
        out = canvas.crop((pad, pad, pad + int(round(crop_w)), pad + int(round(crop_h))))
        out = out.resize((cw_i, ch_i), Image.LANCZOS)
        frect = ((fx0 - left) / crop_w * cw_i, (fy0 - top) / crop_h * ch_i,
                 (fx1 - left) / crop_w * cw_i, (fy1 - top) / crop_h * ch_i)
        return out, frect

    def card_to_canvas(self, s, lx, ly):
        a = math.radians(s["ang"])
        dx, dy = lx - s["w"] / 2, ly - s["h"] / 2
        return (s["cx"] + dx * math.cos(a) - dy * math.sin(a),
                s["cy"] + dx * math.sin(a) + dy * math.cos(a))

    def face_poly(self, s, frect, grow=0.10):
        x0, y0, x1, y1 = frect
        w, h = x1 - x0, y1 - y0
        x0, y0 = x0 - w * grow, y0 - h * grow * 1.7
        x1, y1 = x1 + w * grow, y1 + h * grow
        return np.array([self.card_to_canvas(s, x, y)
                         for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], np.float32)

    def mask_of(self, poly):
        m = np.zeros((self.H // self.scale, self.W // self.scale), np.uint8)
        cv2.fillPoly(m, [(poly / self.scale).astype(np.int32)], 1)
        return m.astype(bool)

    def covered_by_later(self, slots, order, k):
        covered = np.zeros((self.H // self.scale, self.W // self.scale), bool)
        for later in order[order.index(k) + 1:]:
            covered |= self.mask_of(quad(slots[later]))
        return covered

    def free_fraction(self, slots, order):
        out = {}
        for k in range(len(slots)):
            own = self.mask_of(quad(slots[k]))
            out[k] = 1.0 - (own & self.covered_by_later(slots, order, k)).sum() / max(1, own.sum())
        return out

    def visible_centroid(self, slots, order, k):
        own = self.mask_of(quad(slots[k]))
        free = own & ~self.covered_by_later(slots, order, k)
        if free.sum() < 40:
            free = own
        ys, xs = np.nonzero(free)
        cx, cy = xs.mean() * self.scale, ys.mean() * self.scale
        s = slots[k]
        a = math.radians(-s["ang"])
        dx, dy = cx - s["cx"], cy - s["cy"]
        return (0.5 + (dx * math.cos(a) - dy * math.sin(a)) / s["w"],
                0.5 + (dx * math.sin(a) + dy * math.cos(a)) / s["h"])

    # ---------- assignment ----------
    def assign(self, slots):
        rnd = random.Random(self.args.seed)
        free = list(self.photos)
        rnd.shuffle(free)
        place = {}
        for k in sorted(range(len(slots)), key=lambda k: -slots[k]["w"] * slots[k]["h"]):
            aspect = slots[k]["w"] / slots[k]["h"]
            best, best_s = None, 1e9
            for name in free:
                b = self.faces.get(name)
                fa = (b[2] - b[0]) / max(1e-3, b[3] - b[1]) if b else 0.75
                score = assignment_score(aspect, self.photo_info[name][1], fa)
                if score < best_s:
                    best, best_s = name, score
            place[k] = best
            free.remove(best)
        return place

    def improve_assignment(self, slots, place, order):
        free_frac = self.free_fraction(slots, order)

        def face_share(name):
            b = self.faces.get(name)
            return (b[2] - b[0]) * (b[3] - b[1]) if b else 0.0

        for _ in range(60):
            worst = min(free_frac, key=lambda k: free_frac[k])
            if free_frac[worst] > self.args.swap_threshold:
                break
            cur = face_share(place[worst])
            cand, gain_best = None, 0.0
            for j in range(len(slots)):
                if j == worst or free_frac[j] <= free_frac[worst]:
                    continue
                gain = cur - face_share(place[j])
                if gain > gain_best:
                    cand, gain_best = j, gain
            if cand is None:
                break
            place[worst], place[cand] = place[cand], place[worst]
        return place

    # ---------- render ----------
    def render(self):
        slots = self.close_gaps(self.load_slots())
        order = list(range(len(slots)))
        place = self.improve_assignment(slots, self.assign(slots), order)
        crops, items = {}, []
        for k, s in enumerate(slots):
            name = place[k]
            box = self.faces.get(name)
            im = self.load_photo(name)
            s["photo"] = name
            if box is None:
                crops[k] = ImageOps.pad(im, (round(s["w"]), round(s["h"])),
                                        method=Image.LANCZOS, color=(16, 13, 14))
                items.append((s, None))
                continue
            cx0, cy0 = self.visible_centroid(slots, order, k)
            covered = self.covered_by_later(slots, order, k)
            own = self.mask_of(quad(s))
            best, best_cost = None, 1e9
            for zoom in (1.0, 1.3, 1.6, 1.95):
                for dx in (-0.22, -0.16, -0.10, -0.05, 0.0, 0.05, 0.10, 0.16, 0.22):
                    for dy in (-0.22, -0.16, -0.10, -0.05, 0.0, 0.05, 0.10, 0.16, 0.22):
                        tx = min(0.84, max(0.16, cx0 + dx))
                        ty = min(0.82, max(0.16, cy0 + dy))
                        frect = self.crop_card(im, box, s["w"], s["h"], tx, ty,
                                               random.Random(self.args.seed), zoom)[1]
                        fm = self.mask_of(self.face_poly(s, frect))
                        if not fm.sum():
                            continue
                        buried = (fm & covered).sum() / fm.sum()
                        clipped = (fm & ~own).sum() / fm.sum()
                        cost = (buried * 3.0 + clipped * 3.0
                                + 0.05 * (abs(dx) + abs(dy)) + 0.06 * (zoom - 1.0))
                        if cost < best_cost:
                            best, best_cost = (tx, ty, zoom), cost
            if best is None:
                raise SystemExit(f"Cannot place primary face for {name}; adjust the collage layout.")
            tx, ty, zoom = best
            img, frect = self.crop_card(im, box, s["w"], s["h"], tx, ty,
                                        random.Random(self.args.seed), zoom)
            eye_angle = self.face_meta[name].get("eye_angle")
            final_angle = (None if eye_angle is None
                           else normalize_angle(eye_angle + s["ang"]))
            self.face_angles[name] = {
                "source_eye_angle": eye_angle,
                "final_eye_angle": final_angle,
                "status": ("unverified" if final_angle is None else
                           "pass" if abs(final_angle) <= self.args.max_face_angle else "warn"),
            }
            crops[k] = img
            items.append((s, frect))
        self.last_items = items
        return slots, crops, order, self.audit(items, order)

    def audit(self, items, order):
        labels = np.full((self.H // self.scale, self.W // self.scale), -1, np.int16)
        for step, k in enumerate(order):
            labels[self.mask_of(quad(items[k][0]))] = step
        report = []
        frame = np.array([[0, 0], [self.W, 0], [self.W, self.H], [0, self.H]], np.float32)
        for step, k in enumerate(order):
            s, frect = items[k]
            if frect is None:
                continue
            polygon = self.face_poly(s, frect, grow=0)
            _, within_card = cv2.intersectConvexConvex(polygon, quad(s))
            visible_area = (cv2.intersectConvexConvex(within_card, frame)[0]
                            if within_card is not None else 0)
            area = cv2.contourArea(polygon)
            clipped = max(0.0, min(1.0, 1 - visible_area / area)) if area else 1.0
            fm = self.mask_of(polygon) & self.mask_of(quad(s))
            if fm.sum():
                buried = float((labels[fm] > step).sum() / fm.sum())
            else:
                buried = 0.0
            report.append({"photo": s["photo"], "buried": round(buried, 4),
                           "clipped": round(clipped, 4)})
        report.sort(key=lambda r: -r["buried"])
        return report

    def final_audit(self, slots, items, base, lock, shadow_masks, order):
        raw = np.array(base)
        locked = np.array(lock.convert("RGB"))
        buried_by_photo = {r["photo"]: r["buried"] for r in self.audit(items, order)}
        out = []
        for step, k in enumerate(order):
            s, frect = items[k]
            if frect is None:
                continue
            fm = self.mask_of(self.face_poly(s, frect, grow=0)) & self.mask_of(quad(s))
            fm &= ~self.covered_by_later(slots, order, k)
            if not fm.any():
                continue
            y, x = np.nonzero(fm)
            x *= self.scale
            y *= self.scale
            x = np.minimum(x, self.W - 1)
            y = np.minimum(y, self.H - 1)
            raw_lum = raw[y, x] @ np.array([0.2126, 0.7152, 0.0722])
            lock_lum = locked[y, x] @ np.array([0.2126, 0.7152, 0.0722])
            shadow_loss = 0.0
            for alpha in shadow_masks[step + 1:]:
                a = alpha[y, x].astype(float) / 255
                shadow_loss = 1 - (1 - shadow_loss) * (1 - a)
            mean_shadow = float(np.mean(raw_lum * shadow_loss))
            source = self.faces[s["photo"]]
            src_im = self.load_photo(s["photo"])
            src_box = [source[0] * src_im.width, source[1] * src_im.height,
                       source[2] * src_im.width, source[3] * src_im.height]
            source_lum = float(np.array(src_im.convert("L").crop(src_box)).mean())
            out.append({
                "photo": s["photo"],
                "buried": buried_by_photo[s["photo"]],
                "source_luma": round(source_lum, 2),
                "base_face_luma": round(float(raw_lum.mean()), 2),
                "lock_face_luma": round(float(lock_lum.mean()), 2),
                "shadow_luma_loss": round(mean_shadow, 2),
                "shadow_loss_ratio": round(mean_shadow / max(1, source_lum), 4),
                **self.face_angles[s["photo"]],
            })
        return out

    def backdrop(self, slots, crops):
        small = Image.new("RGB", (self.W // 3, self.H // 3), (16, 13, 14))
        for k, s in enumerate(slots):
            img = crops[k].resize((max(8, int(s["w"] * 1.9 / 3)),
                                   max(8, int(s["h"] * 1.9 / 3))), Image.LANCZOS)
            small.paste(img, (int(s["cx"] / 3 - img.width / 2), int(s["cy"] / 3 - img.height / 2)))
        small = small.filter(ImageFilter.GaussianBlur(13))
        small = Image.eval(small, lambda v: int(v * 0.80))
        return small.resize((self.W, self.H), Image.LANCZOS)

    def compose(self, slots, crops, order, collect_shadows=False):
        canvas = self.backdrop(slots, crops).convert("RGBA")
        shadow_masks = []
        for k in order:
            s = slots[k]
            img = crops[k]
            cw, ch = img.size
            mask = Image.new("L", (cw + 4, ch + 4), 0)
            ImageDraw.Draw(mask).rounded_rectangle((2, 2, cw + 2, ch + 2), 9, fill=255)
            card = Image.new("RGBA", mask.size, (0, 0, 0, 0))
            card.paste(img, (2, 2))
            card.putalpha(mask)
            shadow_card = Image.new("RGBA", mask.size, (0, 0, 0, 0))
            shadow_card.putalpha(mask.point(lambda v: int(v * 0.38)))
            card = card.rotate(-s["ang"], resample=Image.BICUBIC, expand=True)
            shadow_card = shadow_card.rotate(-s["ang"], resample=Image.BICUBIC, expand=True)
            px, py = int(s["cx"] - card.width / 2), int(s["cy"] - card.height / 2)
            shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            shadow.alpha_composite(shadow_card, (px, py + 3))
            canvas = Image.alpha_composite(canvas, shadow.filter(ImageFilter.GaussianBlur(16)))
            if collect_shadows:
                shadow_masks.append(np.array(shadow.filter(ImageFilter.GaussianBlur(16)),
                                             dtype=np.uint8)[:, :, 3])
            canvas.alpha_composite(card, (px, py))
        if collect_shadows:
            return canvas.convert("RGB"), shadow_masks
        return canvas.convert("RGB")


def scrim(im, stops):
    """Scale vertical alpha ramps from the reference 3120 px canvas."""
    alpha = np.zeros(im.height, dtype=np.uint8)
    for start, end, a0, a1 in stops:
        y0, y1 = (round(v * im.height / 3120) for v in (start, end))
        alpha[y0:y1] = np.linspace(a0, a1, y1 - y0, endpoint=False).astype(np.uint8)
    overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    overlay.putalpha(Image.fromarray(alpha[:, None]).resize(im.size, Image.NEAREST))
    return Image.alpha_composite(im.convert("RGBA"), overlay)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--layout", required=True, type=Path)
    ap.add_argument("--src", required=True, type=Path)
    ap.add_argument("--faces", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=3120)
    ap.add_argument("--band", type=int, nargs=2,
                    help="vertical span the collage occupies")
    ap.add_argument("--target-cover", type=float, default=0.90,
                    help="union coverage of the band; higher values hide more faces")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--swap-threshold", type=float, default=0.55,
                    help="reassign photos when a card's visible fraction is below this")
    ap.add_argument("--mask-scale", type=int, default=4)
    ap.add_argument("--yunet-model", type=Path,
                    help="optional YuNet model for post-crop face orientation verification")
    ap.add_argument("--max-face-angle", type=float, default=30.0)
    ap.add_argument("--max-shadow-loss", type=float, default=0.12,
                    help="maximum mean luminance loss in a face caused by later shadows")
    ap.add_argument("--min-face-luma", type=float, default=0.0,
                    help="optional warning for final lock face luminance; clock scrims dim the top")
    args = ap.parse_args()
    if args.band is None:
        args.band = [round(args.height * f / 3120) for f in (215, 2765)]
    if (args.mask_scale < 1 or args.width < max(3, args.mask_scale)
            or not 0 <= args.band[0] < args.band[1] <= args.height
            or args.band[0] // args.mask_scale == args.band[1] // args.mask_scale):
        ap.error("invalid canvas size, collage band or mask scale")

    c = Collage(args)
    slots, crops, order, report = c.render()
    args.out.mkdir(parents=True, exist_ok=True)

    base, shadow_masks = c.compose(slots, crops, order, collect_shadows=True)
    lock = scrim(base, [(0, 620, 160, 58), (620, 880, 58, 0),
                        (2720, 2870, 0, 64), (2870, 3120, 64, 112)])
    lock.convert("RGB").save(args.out / "lock_wallpaper_0.jpg", quality=94)
    unl = Image.eval(base, lambda v: int(v * 0.92))
    scrim(unl, [(0, 700, 96, 0), (2600, 3120, 0, 108)]).convert("RGB").save(
        args.out / "unlock_wallpaper_0.jpg", quality=92)
    home = base.filter(ImageFilter.GaussianBlur(13))
    scrim(home, [(0, 700, 100, 64), (700, 2100, 64, 48),
                 (2100, 3120, 48, 100)]).convert("RGB").save(
        args.out / "home_wallpaper_0.jpg", quality=93)

    face_quality = c.final_audit(slots, c.last_items, base, lock, shadow_masks, order)
    warnings = [{"photo": r["photo"], "issues": issues} for r in face_quality
                if (issues := ([f"face_angle:{r['final_eye_angle']}"]
                               if r["status"] == "warn" else [])
                + (["face_angle_unverified"] if r["status"] == "unverified" else [])
                + ([f"shadow_loss:{r['shadow_loss_ratio']}"]
                   if r["shadow_loss_ratio"] > args.max_shadow_loss else [])
                + ([f"lock_luma:{r['lock_face_luma']}"]
                   if 0 < args.min_face_luma and r["lock_face_luma"] < args.min_face_luma else []))]
    (args.out / "audit.json").write_text(json.dumps({
        "angle_convention": ANGLE_CONVENTION,
        "coverage": c.coverage(slots),
        "photos_expected": c.photos,
        "photos_used": [s["photo"] for s in slots],
        "no_face": [name for name in c.photos if name not in c.faces],
        "unique_photos": len({s["photo"] for s in slots}),
        "face_burial": report,
        "worst_burial": report[0]["buried"] if report else 0.0,
        "worst_clipping": max((r["clipped"] for r in report), default=0.0),
        "face_quality": face_quality,
        "quality_warnings": warnings,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("face buried worst:", ", ".join(f"{r['photo']}:{r['buried']*100:.1f}%" for r in report[:5]))
    print(f"QUALITY warnings={len(warnings)}; inspect audit.json before delivery")
    print(f"WALLPAPERS {args.out} coverage={c.coverage(slots)*100:.1f}% "
          f"unique={len({s['photo'] for s in slots})}/{len(c.photos)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
