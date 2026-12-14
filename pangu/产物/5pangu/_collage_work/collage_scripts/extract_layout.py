"""Turn an AI-generated collage template image into layout.json.

The template is a set of solid mid-grey rounded cards on a darker background.
Cards are segmented by a grey band plus morphological opening, measured with
minAreaRect, and their mutual occlusion yields a paint order and a visible
fraction per card. Output is the only interface between the model and the
renderer: {w, h, cards[], order[], vis{}}.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from collage_geometry import ANGLE_CONVENTION, card_from_points, quad


def segment(gray, low, high, open_size):
    mask = ((gray > low) & (gray < high)).astype(np.uint8) * 255
    if open_size > 1:
        kernel = np.ones((open_size, open_size), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    h, w = gray.shape
    parts = []
    for i in range(1, n):
        x, y, cw, ch, area = stats[i]
        if area < w * h * 0.004:
            continue
        parts.append((labels == i).astype(np.uint8))
    return parts


def measure(parts, shape):
    h, w = shape
    cards = []
    for part in parts:
        contours, _ = cv2.findContours(part, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        cnt = max(contours, key=cv2.contourArea)
        card = card_from_points(cnt)
        if min(card["w"], card["h"]) < 12:
            continue
        card["area"] = float(cv2.contourArea(cnt))
        cards.append(card)
    cards.sort(key=lambda c: -c["area"])
    for i, c in enumerate(cards):
        c["idx"] = i
    return cards


def order_and_visibility(cards, shape):
    h, w = shape
    area_order = sorted(range(len(cards)), key=lambda k: -cards[k]["area"])
    masks = {}
    for k in range(len(cards)):
        m = np.zeros((h, w), np.uint8)
        cv2.fillPoly(m, [quad(cards[k]).astype(np.int32)], 1)
        masks[k] = m.astype(bool)

    order, remaining = [], list(area_order)
    while remaining:
        pick = remaining[0]
        best_overlap = -1.0
        for k in remaining:
            later = [j for j in remaining if j != k]
            overlap = sum(float((masks[k] & masks[j]).sum()) for j in later)
            if overlap > best_overlap:
                best_overlap, pick = overlap, k
        order.append(pick)
        remaining.remove(pick)

    labels = np.full((h, w), -1, np.int16)
    for step, k in enumerate(order):
        labels[masks[k]] = step
    vis = {}
    for step, k in enumerate(order):
        own = masks[k].sum()
        vis[k] = float(((labels == step) & masks[k]).sum() / max(1, own))
    return order, vis


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--template", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--low", type=int, default=112)
    ap.add_argument("--high", type=int, default=200)
    ap.add_argument("--open", type=int, default=5)
    ap.add_argument("--overlay", type=Path, help="optional QA image with card outlines")
    args = ap.parse_args()

    im = Image.open(args.template).convert("RGB")
    gray = np.array(im.convert("L"))
    parts = segment(gray, args.low, args.high, args.open)
    cards = measure(parts, gray.shape)
    if len(cards) < 2:
        raise SystemExit(f"Only {len(cards)} cards found. Adjust --low/--high/--open; "
                         "a plain global threshold often merges neighbouring cards.")
    order, vis = order_and_visibility(cards, gray.shape)
    doc = {"angle_convention": ANGLE_CONVENTION, "w": im.width, "h": im.height,
           "cards": cards, "order": order, "vis": vis}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(f"LAYOUT {args.out} cards={len(cards)}")
    print("visible fractions:", ", ".join(f"{k}:{vis[k]:.2f}" for k in order))

    if args.overlay:
        canvas = np.array(im)[:, :, ::-1].copy()
        for step, k in enumerate(order):
            c = cards[k]
            cv2.polylines(canvas, [quad(c).astype(np.int32)], True, (0, 255, 255), 2)
            cv2.putText(canvas, f"{step}:{vis[k]:.2f}", (int(c["cx"]) - 30, int(c["cy"])),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        Image.fromarray(canvas[:, :, ::-1]).save(args.overlay, quality=92)
        print(f"OVERLAY {args.overlay}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
