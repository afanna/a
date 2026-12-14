"""Shared card geometry: upright local content and PIL counter-clockwise angles."""
import math

import cv2
import numpy as np

ANGLE_CONVENTION = "pil_ccw_upright_v2"


def upright_rect(w, h, angle):
    """Convert an OpenCV clockwise rectangle to upright, PIL-angle content."""
    if abs(math.cos(math.radians(angle))) < abs(math.sin(math.radians(angle))):
        w, h = h, w
        angle += 90
    return float(w), float(h), float(angle)


def normalize_card(card, convention=None):
    out = dict(card)
    if convention != ANGLE_CONVENTION:
        out["w"], out["h"], out["ang"] = upright_rect(
            out["w"], out["h"], out["ang"])
    return out


def card_from_points(points):
    (cx, cy), (w, h), angle = cv2.minAreaRect(points)
    w, h, angle = upright_rect(w, h, angle)
    return {"cx": float(cx), "cy": float(cy), "w": w, "h": h, "ang": angle}


def quad(card):
    a = math.radians(card["ang"])
    local = np.array([[-card["w"] / 2, -card["h"] / 2],
                      [card["w"] / 2, -card["h"] / 2],
                      [card["w"] / 2, card["h"] / 2],
                      [-card["w"] / 2, card["h"] / 2]], np.float32)
    rot = np.array([[math.cos(a), math.sin(a)],
                    [-math.sin(a), math.cos(a)]], np.float32)
    return local @ rot + np.array([card["cx"], card["cy"]], np.float32)


def display_to_raw_point(x, y, orientation):
    if orientation == 2:
        return 1 - x, y
    if orientation == 3:
        return 1 - x, 1 - y
    if orientation == 4:
        return x, 1 - y
    if orientation == 5:
        return y, x
    if orientation == 6:
        return y, 1 - x
    if orientation == 7:
        return 1 - y, 1 - x
    if orientation == 8:
        return 1 - y, x
    return x, y


def raw_to_display_point(x, y, orientation):
    if orientation == 2:
        return 1 - x, y
    if orientation == 3:
        return 1 - x, 1 - y
    if orientation == 4:
        return x, 1 - y
    if orientation == 5:
        return y, x
    if orientation == 6:
        return 1 - y, x
    if orientation == 7:
        return 1 - y, 1 - x
    if orientation == 8:
        return y, 1 - x
    return x, y


def convert_box(box, transform, orientation):
    points = [transform(x, y, orientation)
              for x, y in ((box[0], box[1]), (box[2], box[1]),
                           (box[2], box[3]), (box[0], box[3]))]
    xs, ys = zip(*points)
    return [min(xs), min(ys), max(xs), max(ys)]


def normalize_angle(angle):
    return (angle + 180) % 360 - 180


def assignment_score(slot_aspect, photo_aspect, face_aspect):
    mismatch = (slot_aspect >= 1) != (photo_aspect >= 1)
    return (abs(math.log(max(1e-4, photo_aspect / slot_aspect)))
            + 1.0 * mismatch
            + 0.10 * abs(math.log(max(1e-4, face_aspect / 0.75))))
