#!/usr/bin/env python3
"""Deterministic generation of the built-in ConfBook flag assets (T016).

Simplified national flags drawn with Pillow for the conference book: a fixed
list of countries (kept in sync with ``confbook.book.flags.COUNTRIES``),
fixed drawing recipes, no randomness and no external data (research R11 —
generation stays deterministic; constitution VI — the assets are bundled
project data).

These are *simplified reference assets* (150x100 PNG): emblems that need
fine detail (script text, complex crests) are abstracted or omitted. The
committed PNGs are the source of truth at generation time; this script
exists so the assets are reproducible and reviewable (constitution VIII).

Regenerate with (repo root):

    python src/confbook/book/flag_assets/generate.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

W, H = 150, 100
OUT_DIR = Path(__file__).resolve().parent

# --- palette (approximations of the standard flag colours) -------------------
RED = (196, 24, 46)
DARK_RED = (160, 12, 36)
GREEN = (0, 122, 61)
BLUE = (0, 56, 147)
SKY = (116, 179, 226)
GOLD = (240, 190, 40)
YELLOW = (252, 209, 22)
ORANGE = (236, 126, 34)
SAFFRON = (255, 153, 51)
NAVY = (0, 0, 128)
WHITE = (255, 255, 255)
BLACK = (24, 24, 24)
TAEGUK_RED = (201, 38, 46)
TAEGUK_BLUE = (0, 66, 136)


# --- drawing helpers ----------------------------------------------------------
def _bands(axis: str, colors: list[tuple[int, int, int]],
           weights: list[float] | None = None) -> Image.Image:
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    weights = weights or [1.0] * len(colors)
    total = sum(weights)
    length = H if axis == "h" else W
    acc = 0.0
    for color, w in zip(colors, weights):
        start = round(acc * length / total)
        acc += w
        end = round(acc * length / total)
        box = [0, start, W - 1, end - 1] if axis == "h" else [start, 0, end - 1, H - 1]
        d.rectangle(box, fill=color)
    return img


def h_bands(colors, weights=None):
    return _bands("h", colors, weights)


def v_bands(colors, weights=None):
    return _bands("v", colors, weights)


def _star_points(cx, cy, r_out, r_in, points=5, rot=-90.0):
    pts = []
    for i in range(2 * points):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(rot + i * 180.0 / points)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def star(d, cx, cy, r, color, points=5, rot=-90.0, inner=0.45):
    d.polygon(_star_points(cx, cy, r, r * inner, points, rot), fill=color)


def star_outline(d, cx, cy, r, color, width=4, points=5, rot=-90.0, inner=0.45):
    d.polygon(_star_points(cx, cy, r, r * inner, points, rot),
              outline=color, width=width)


def disc(d, cx, cy, r, color):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)


def crescent(d, cx, cy, r, color, field, dx=0.34, dr=0.84):
    disc(d, cx, cy, r, color)
    disc(d, cx + r * dx, cy, r * dr, field)


def nordic_cross(img, field, cross, inner=None, vpos=0.40, thick=0.24):
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W - 1, H - 1], fill=field)
    t = round(H * thick)
    vxc = round(W * vpos)
    d.rectangle([vxc - t // 2, 0, vxc + t // 2 - 1, H - 1], fill=cross)
    d.rectangle([0, H // 2 - t // 2, W - 1, H // 2 + t // 2 - 1], fill=cross)
    if inner is not None:
        t2 = round(t * 0.55)
        d.rectangle([vxc - t2 // 2, 0, vxc + t2 // 2 - 1, H - 1], fill=inner)
        d.rectangle([0, H // 2 - t2 // 2, W - 1, H // 2 + t2 // 2 - 1], fill=inner)


def centered_cross(d, color, t_frac=0.20, l_frac=0.66):
    t = round(H * t_frac)
    L = round(H * l_frac)
    cx, cy = W // 2, H // 2
    d.rectangle([cx - t // 2, cy - L // 2, cx + t // 2 - 1, cy + L // 2 - 1], fill=color)
    d.rectangle([cx - L // 2, cy - t // 2, cx + L // 2 - 1, cy + t // 2 - 1], fill=color)


def union_jack(img):
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W - 1, H - 1], fill=BLUE)
    d.line([0, 0, W - 1, H - 1], fill=WHITE, width=22)
    d.line([W - 1, 0, 0, H - 1], fill=WHITE, width=22)
    d.line([0, 0, W - 1, H - 1], fill=RED, width=9)
    d.line([W - 1, 0, 0, H - 1], fill=RED, width=9)
    d.rectangle([W // 2 - 17, 0, W // 2 + 16, H - 1], fill=WHITE)
    d.rectangle([0, H // 2 - 17, W - 1, H // 2 + 16], fill=WHITE)
    d.rectangle([W // 2 - 10, 0, W // 2 + 9, H - 1], fill=RED)
    d.rectangle([0, H // 2 - 10, W - 1, H // 2 + 9], fill=RED)


# Stylised maple leaf, normalised coords (y down), scaled by s.
MAPLE = (
    (0, -1.0), (-0.12, -0.60), (-0.40, -0.72), (-0.30, -0.38),
    (-0.74, -0.50), (-0.62, -0.20), (-0.96, -0.08), (-0.54, 0.20),
    (-0.66, 0.44), (-0.20, 0.34), (-0.09, 0.56), (-0.05, 1.0),
    (0.05, 1.0), (0.09, 0.56), (0.20, 0.34), (0.66, 0.44),
    (0.54, 0.20), (0.96, -0.08), (0.62, -0.20), (0.74, -0.50),
    (0.30, -0.38), (0.40, -0.72), (0.12, -0.60),
)


def maple(d, cx, cy, s, color):
    d.polygon([(cx + x * s, cy + y * s) for x, y in MAPLE], fill=color)


def taegeuk(d, cx, cy, r):
    d.pieslice([cx - r, cy - r, cx + r, cy + r], 180, 360, fill=TAEGUK_RED)
    d.pieslice([cx - r, cy - r, cx + r, cy + r], 0, 180, fill=TAEGUK_BLUE)
    disc(d, cx - r // 2, cy, r // 2, TAEGUK_RED)
    disc(d, cx + r // 2, cy, r // 2, TAEGUK_BLUE)


def trigrams(d, color=BLACK):
    bw, bh, gap = 24, 4, 3
    for gx, gy in ((W * 0.17, H * 0.20), (W * 0.83, H * 0.20),
                   (W * 0.17, H * 0.80), (W * 0.83, H * 0.80)):
        for row in (-1, 0, 1):
            y = gy + row * (bh + gap) - bh // 2
            d.rectangle([gx - bw // 2, y, gx + bw // 2 - 1, y + bh - 1], fill=color)


# --- per-country recipes -------------------------------------------------------
def _fr():
    return v_bands([BLUE, WHITE, RED])


def _de():
    return h_bands([BLACK, RED, GOLD])


def _it():
    return v_bands([GREEN, WHITE, RED])


def _es():
    return h_bands([RED, GOLD, RED], [1, 2, 1])


def _pt():
    img = v_bands([GREEN, RED], [2, 3])
    d = ImageDraw.Draw(img)
    disc(d, round(W * 0.4), H // 2, round(H * 0.15), GOLD)
    disc(d, round(W * 0.4), H // 2, round(H * 0.09), RED)
    return img


def _nl():
    return h_bands([RED, WHITE, BLUE])


def _be():
    return v_bands([BLACK, GOLD, RED])


def _ch():
    img = Image.new("RGB", (W, H), RED)
    centered_cross(ImageDraw.Draw(img), WHITE)
    return img


def _at():
    return h_bands([RED, WHITE, RED])


def _pl():
    return h_bands([WHITE, RED])


def _cz():
    img = h_bands([WHITE, RED])
    ImageDraw.Draw(img).polygon([(0, 0), (0, H - 1), (round(W * 0.45), H // 2)], fill=BLUE)
    return img


def _hu():
    return h_bands([RED, WHITE, GREEN])


def _ro():
    return v_bands([BLUE, GOLD, RED])


def _gr():
    img = h_bands([BLUE, WHITE] * 4 + [BLUE])  # 9 stripes
    d = ImageDraw.Draw(img)
    side = round(H * 0.44)
    d.rectangle([0, 0, side - 1, side - 1], fill=BLUE)
    centered_cross_at(d, side / 2, side / 2, side * 0.62, side * 0.18, WHITE)
    return img


def centered_cross_at(d, cx, cy, L, t, color):
    d.rectangle([cx - t / 2, cy - L / 2, cx + t / 2 - 1, cy + L / 2 - 1], fill=color)
    d.rectangle([cx - L / 2, cy - t / 2, cx + L / 2 - 1, cy + t / 2 - 1], fill=color)


def _ru():
    return h_bands([WHITE, BLUE, RED])


def _ua():
    return h_bands([BLUE, GOLD])


def _gb():
    img = Image.new("RGB", (W, H), BLUE)
    union_jack(img)
    return img


def _ie():
    return v_bands([GREEN, WHITE, ORANGE])


def _dk():
    img = Image.new("RGB", (W, H), RED)
    nordic_cross(img, RED, WHITE)
    return img


def _no():
    img = Image.new("RGB", (W, H), RED)
    nordic_cross(img, RED, WHITE, inner=BLUE)
    return img


def _se():
    img = Image.new("RGB", (W, H), BLUE)
    nordic_cross(img, BLUE, GOLD)
    return img


def _fi():
    img = Image.new("RGB", (W, H), WHITE)
    nordic_cross(img, WHITE, BLUE)
    return img


def _is():
    img = Image.new("RGB", (W, H), BLUE)
    nordic_cross(img, BLUE, WHITE, inner=RED)
    return img


def _tr():
    img = Image.new("RGB", (W, H), RED)
    d = ImageDraw.Draw(img)
    crescent(d, W * 0.38, H / 2, H * 0.28, WHITE, RED)
    star(d, W * 0.58, H / 2, H * 0.11, WHITE, rot=-90 + 18)
    return img


def _eg():
    return h_bands([RED, WHITE, BLACK])


def _ma():
    img = Image.new("RGB", (W, H), RED)
    star_outline(ImageDraw.Draw(img), W / 2, H / 2, H * 0.26, GREEN, width=4)
    return img


def _sa():
    img = Image.new("RGB", (W, H), GREEN)
    d = ImageDraw.Draw(img)
    d.rectangle([round(W * 0.14), round(H * 0.60), round(W * 0.86), round(H * 0.70)],
                fill=WHITE)
    return img


def _ae():
    img = h_bands([GREEN, WHITE, BLACK])
    ImageDraw.Draw(img).rectangle([0, 0, round(W * 0.28), H - 1], fill=RED)
    return img


def _il():
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, round(H * 0.14), W - 1, round(H * 0.24)], fill=BLUE)
    d.rectangle([0, round(H * 0.76), W - 1, round(H * 0.86)], fill=BLUE)
    r = H * 0.22
    star_outline(d, W / 2, H / 2, r, BLUE, width=4, rot=-90)
    star_outline(d, W / 2, H / 2, r, BLUE, width=4, rot=90)
    return img


def _in():
    img = h_bands([SAFFRON, WHITE, GREEN])
    d = ImageDraw.Draw(img)
    r = H * 0.16
    d.ellipse([W / 2 - r, H / 2 - r, W / 2 + r, H / 2 + r], outline=NAVY, width=4)
    disc(d, W / 2, H / 2, 2.5, NAVY)
    return img


def _cn():
    img = Image.new("RGB", (W, H), RED)
    d = ImageDraw.Draw(img)
    star(d, W * 0.17, H * 0.28, H * 0.13, YELLOW)
    for sx, sy in ((0.34, 0.10), (0.40, 0.22), (0.40, 0.36), (0.34, 0.48)):
        star(d, W * sx, H * sy, H * 0.045, YELLOW)
    return img


def _jp():
    img = Image.new("RGB", (W, H), WHITE)
    disc(ImageDraw.Draw(img), W / 2, H / 2, H * 0.30, RED)
    return img


def _kr():
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    taegeuk(d, W / 2, H / 2, H * 0.24)
    trigrams(d)
    return img


def _th():
    return h_bands([RED, WHITE, BLUE, WHITE, RED], [1, 1, 2, 1, 1])


def _vn():
    img = Image.new("RGB", (W, H), RED)
    star(ImageDraw.Draw(img), W / 2, H / 2, H * 0.24, YELLOW)
    return img


def _id():
    return h_bands([RED, WHITE])


def _my():
    img = h_bands([RED, WHITE] * 7)
    d = ImageDraw.Draw(img)
    canton_h = round(4 * H / 7)
    d.rectangle([0, 0, round(W * 0.45), canton_h - 1], fill=BLUE)
    crescent(d, W * 0.18, canton_h / 2, canton_h * 0.30, YELLOW, BLUE)
    star(d, W * 0.32, canton_h / 2, canton_h * 0.18, YELLOW)
    return img


def _ph():
    img = h_bands([BLUE, RED])
    d = ImageDraw.Draw(img)
    d.polygon([(0, 0), (0, H - 1), (round(W * 0.42), H // 2)], fill=WHITE)
    disc(d, W * 0.13, H / 2, H * 0.09, YELLOW)
    for sx, sy in ((0.055, 0.10), (0.055, 0.90), (0.31, 0.50)):
        star(d, W * sx, H * sy, 3.4, YELLOW)
    return img


def _sg():
    img = h_bands([RED, WHITE])
    d = ImageDraw.Draw(img)
    crescent(d, W * 0.20, H * 0.27, H * 0.17, WHITE, RED)
    for sx, sy in ((0.33, 0.15), (0.40, 0.27), (0.33, 0.39)):
        star(d, W * sx, H * sy, 3.0, WHITE)
    return img


def _au():
    img = Image.new("RGB", (W, H), BLUE)
    union_jack(img)
    d = ImageDraw.Draw(img)
    star(d, W * 0.24, H * 0.76, H * 0.13, WHITE, points=7)
    for sx, sy, r in ((0.72, 0.18, 6), (0.88, 0.34, 5), (0.76, 0.56, 6),
                      (0.92, 0.70, 4), (0.82, 0.86, 4)):
        star(d, W * sx, H * sy, r, WHITE, points=7)
    return img


def _nz():
    img = Image.new("RGB", (W, H), BLUE)
    union_jack(img)
    d = ImageDraw.Draw(img)
    for sx, sy in ((0.70, 0.20), (0.87, 0.34), (0.74, 0.60), (0.90, 0.76)):
        star(d, W * sx, H * sy, 7.5, WHITE)
        star(d, W * sx, H * sy, 5.5, RED)
    return img


def _ca():
    img = v_bands([RED, WHITE, RED], [1, 2, 1])
    maple(ImageDraw.Draw(img), W / 2, H / 2, H * 0.24, RED)
    return img


def _mx():
    return v_bands([GREEN, WHITE, RED])


def _br():
    img = Image.new("RGB", (W, H), GREEN)
    d = ImageDraw.Draw(img)
    d.polygon([(W / 2, H * 0.08), (W * 0.92, H / 2), (W / 2, H * 0.92), (W * 0.08, H / 2)],
              fill=GOLD)
    disc(d, W / 2, H / 2, H * 0.22, BLUE)
    return img


def _ar():
    img = h_bands([SKY, WHITE, SKY])
    disc(ImageDraw.Draw(img), W / 2, H / 2, H * 0.09, GOLD)
    return img


def _cl():
    img = h_bands([WHITE, RED])
    d = ImageDraw.Draw(img)
    side = H // 2
    d.rectangle([0, 0, side - 1, side - 1], fill=BLUE)
    star(d, side / 2, side / 2, side * 0.32, WHITE)
    return img


def _co():
    return h_bands([GOLD, BLUE, RED], [2, 1, 1])


def _za():
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W - 1, H // 2 - 1], fill=RED)
    d.rectangle([0, H // 2, W - 1, H - 1], fill=BLUE)
    d.line([0, 0, W * 0.42, H // 2], fill=GREEN, width=13)
    d.line([0, H - 1, W * 0.42, H // 2], fill=GREEN, width=13)
    d.line([W * 0.42, H // 2, W - 1, H // 2], fill=GREEN, width=13)
    d.polygon([(0, 0), (0, H - 1), (W * 0.30, H // 2)], fill=BLACK)
    return img


def _ng():
    return v_bands([GREEN, WHITE, GREEN])


def _us():
    stripes = [RED, WHITE] * 6 + [RED]
    img = h_bands(stripes)
    d = ImageDraw.Draw(img)
    canton_w = round(W * 0.42)
    canton_h = round(7 * H / 13)
    d.rectangle([0, 0, canton_w - 1, canton_h - 1], fill=BLUE)
    for row in range(5):
        for col in range(6):
            x = round(canton_w * (col + 0.5) / 6)
            y = round(canton_h * (row + 0.5) / 5)
            star(d, x, y, 2.3, WHITE)
    return img


#: code -> recipe (kept in sync with ``confbook.book.flags.COUNTRIES``).
RECIPES = {
    "ae": _ae, "at": _at, "au": _au, "be": _be, "br": _br, "ca": _ca,
    "ch": _ch, "cl": _cl, "cn": _cn, "co": _co, "cz": _cz, "de": _de,
    "dk": _dk, "eg": _eg, "es": _es, "fi": _fi, "fr": _fr, "gb": _gb,
    "gr": _gr, "hu": _hu, "ie": _ie, "il": _il, "in": _in, "is": _is,
    "it": _it, "jp": _jp, "kr": _kr, "ma": _ma, "mx": _mx, "my": _my,
    "ng": _ng, "nl": _nl, "no": _no, "nz": _nz, "ph": _ph, "pl": _pl,
    "pt": _pt, "ro": _ro, "ru": _ru, "sa": _sa, "se": _se, "sg": _sg,
    "th": _th, "tr": _tr, "ua": _ua, "us": _us, "vn": _vn, "za": _za,
}


def main() -> int:
    # Sync check against the recognition list (drift fails loudly).
    src = Path(__file__).resolve().parents[3]
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    try:
        from confbook.book.flags import COUNTRIES
    except ImportError:  # running without the package importable
        COUNTRIES = ()
    if COUNTRIES:
        codes = {c.code for c in COUNTRIES}
        missing = codes - set(RECIPES)
        extra = set(RECIPES) - codes
        if missing or extra:
            print(f"recipe/list drift: missing={sorted(missing)} extra={sorted(extra)}",
                  file=sys.stderr)
            return 1

    for code, recipe in sorted(RECIPES.items()):
        img = recipe()
        assert img.size == (W, H), f"{code}: unexpected size {img.size}"
        img.save(OUT_DIR / f"{code}.png", format="PNG", optimize=True)
    print(f"wrote {len(RECIPES)} flag assets to {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())