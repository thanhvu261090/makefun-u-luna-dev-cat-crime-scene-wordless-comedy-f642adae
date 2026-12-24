#!/usr/bin/env python3
"""Cat Crime Scene: Wordless Comedy.

Procedurally renders one wordless 1024x1024 comic illustration using only
the Python standard library: a proud, wide-eyed house cat sitting beside an
overturned flowerpot, with a trail of muddy pawprints leading straight to
its one dusty paw. No caption, no lettering, no speech bubbles, no text.

The scene is drawn on a 2x supersampled raster with hand-rolled shape
primitives (scanline polygon/ellipse fills, thick Bezier strokes), box
downsampled for antialiasing, and encoded with a hand-rolled PNG writer
(struct + zlib). Fully deterministic: the only pseudo-randomness comes
from a fixed-seed LCG used for soil speckles and pebbles.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2  # supersampling factor
W = SIZE * SS
H = SIZE * SS

# ---------------------------------------------------------------- palette
INK = (58, 40, 30)          # warm dark-brown outline
WALL_TOP = (250, 231, 199)
WALL_BOT = (243, 210, 164)
SKIRT = (252, 246, 232)
FLOOR_A = (176, 118, 72)
FLOOR_B = (164, 107, 64)
FLOOR_LINE = (128, 80, 46)
RUG = (64, 128, 128)
RUG_DARK = (46, 100, 102)
RUG_CREAM = (240, 222, 184)
CAT = (240, 156, 70)        # ginger
CAT_DARK = (205, 112, 42)   # tabby stripes
CAT_CREAM = (253, 238, 214)
PINK = (242, 140, 150)
NOSE = (226, 102, 116)
EYE_GREEN = (88, 168, 96)
TERRA = (196, 96, 58)
TERRA_DARK = (158, 70, 40)
TERRA_LIGHT = (216, 124, 82)
SOIL = (84, 56, 36)
SOIL_DARK = (62, 40, 24)
SOIL_LIGHT = (116, 82, 52)
MUD = (96, 66, 40)
LEAF = (86, 158, 82)
LEAF_DARK = (58, 122, 60)
FLOWER = (244, 130, 168)
FLOWER_CORE = (250, 196, 72)
PEBBLE = (150, 146, 140)
PEBBLE_DARK = (116, 112, 106)
WHITE = (255, 255, 255)
BLACK = (30, 24, 20)


class Canvas:
    """Supersampled RGB raster; all coordinates in 1024-space."""

    def __init__(self):
        self.px = bytearray(W * H * 3)

    # -- low level ------------------------------------------------------
    def _span(self, y, x0, x1, color, alpha=255):
        """Fill horizontal span on supersampled row y, x in SS pixels."""
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        base = y * W * 3
        if alpha >= 255:
            seg = bytes(color) * (x1 - x0 + 1)
            self.px[base + x0 * 3: base + (x1 + 1) * 3] = seg
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            r, g, b = color
            for x in range(x0, x1 + 1):
                i = base + x * 3
                self.px[i] = int(self.px[i] * ia + r * a)
                self.px[i + 1] = int(self.px[i + 1] * ia + g * a)
                self.px[i + 2] = int(self.px[i + 2] * ia + b * a)

    def set_px(self, x, y, color):
        """Set one supersampled pixel (x, y in SS pixels)."""
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.px[i:i + 3] = bytes(color)

    # -- shapes (1024-space coordinates) --------------------------------
    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self._span(y, int(x0 * SS), int(x1 * SS) - 1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        y0 = int((cy - ry) * SS)
        y1 = int((cy + ry) * SS)
        for y in range(y0, y1 + 1):
            fy = (y / SS - cy) / ry
            if abs(fy) > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - fy * fy)
            self._span(y, int((cx - dx) * SS), int((cx + dx) * SS), color, alpha)

    def ellipse_rot(self, cx, cy, rx, ry, deg, color, alpha=255):
        """Rotated ellipse, per-pixel over its bounding box (small shapes)."""
        th = math.radians(deg)
        ct, st = math.cos(th), math.sin(th)
        ext = math.sqrt((rx * ct) ** 2 + (ry * st) ** 2)
        exty = math.sqrt((rx * st) ** 2 + (ry * ct) ** 2)
        for y in range(int((cy - exty) * SS), int((cy + exty) * SS) + 1):
            for x in range(int((cx - ext) * SS), int((cx + ext) * SS) + 1):
                dx = x / SS - cx
                dy = y / SS - cy
                u = (dx * ct + dy * st) / rx
                v = (-dx * st + dy * ct) / ry
                if u * u + v * v <= 1.0:
                    if alpha >= 255:
                        self.set_px(x, y, color)
                    else:
                        self._span(y, x, x, color, alpha)

    def polygon(self, pts, color, alpha=255):
        """Scanline polygon fill; pts in 1024-space."""
        ys = [p[1] for p in pts]
        y0 = int(min(ys) * SS)
        y1 = int(max(ys) * SS)
        n = len(pts)
        for y in range(y0, y1 + 1):
            fy = y / SS
            xs = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if (y_a <= fy < y_b) or (y_b <= fy < y_a):
                    t = (fy - y_a) / (y_b - y_a)
                    xs.append(x_a + t * (x_b - x_a))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, int(xs[i] * SS), int(xs[i + 1] * SS), color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def thick_line(self, x0, y0, x1, y1, width, color, alpha=255):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist * SS / max(1.0, width * SS * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2.0, color, alpha)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=255):
        """Thick cubic Bezier stroke (stamped circles along the curve)."""
        approx = (math.hypot(p1[0] - p0[0], p1[1] - p0[1])
                  + math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                  + math.hypot(p3[0] - p2[0], p3[1] - p2[1]))
        steps = max(8, int(approx / max(1.5, width * 0.3)))
        for i in range(steps + 1):
            t = i / steps
            mt = 1.0 - t
            x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
            y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
            self.circle(x, y, width / 2.0, color, alpha)

    def outline_ellipse(self, cx, cy, rx, ry, fill, lw=5.0):
        self.ellipse(cx, cy, rx + lw / 2, ry + lw / 2, INK)
        self.ellipse(cx, cy, rx - lw / 2, ry - lw / 2, fill)

    def outline_polygon(self, pts, fill, lw=5.0):
        self.polygon(pts, fill)
        n = len(pts)
        for i in range(n):
            x_a, y_a = pts[i]
            x_b, y_b = pts[(i + 1) % n]
            self.thick_line(x_a, y_a, x_b, y_b, lw, INK)

    def leaf(self, cx, cy, length, width, deg, color):
        """Pointed leaf: two quadratic-ish edges via sampled polygon."""
        th = math.radians(deg)
        ct, st = math.cos(th), math.sin(th)
        pts = []
        for side in (1, -1):
            rng = range(13) if side == 1 else range(12, -1, -1)
            for i in rng:
                t = i / 12.0
                u = (t - 0.5) * length
                v = side * width * math.sin(math.pi * t) ** 0.8
                pts.append((cx + u * ct - v * st, cy + u * st + v * ct))
        self.polygon(pts, color)
        # centre vein
        tip = (cx + length / 2 * ct, cy + length / 2 * st)
        base = (cx - length / 2 * ct, cy - length / 2 * st)
        self.thick_line(base[0], base[1], tip[0], tip[1], 3.0, LEAF_DARK)


class Rng:
    """Tiny deterministic LCG so speckles never change between runs."""

    def __init__(self, seed=20261224):
        self.state = seed & 0x7FFFFFFF

    def next(self):
        self.state = (self.state * 1103515245 + 12345) & 0x7FFFFFFF
        return self.state / 0x7FFFFFFF

    def between(self, lo, hi):
        return lo + self.next() * (hi - lo)


# ------------------------------------------------------------------- scene
def draw_background(c):
    # warm wall, gentle vertical gradient
    for y in range(0, int(648 * SS)):
        t = y / (648 * SS)
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        c._span(y, 0, W - 1, col)
    # window, upper left, with soft daylight
    c.rect(84, 78, 356, 430, INK)
    c.rect(96, 90, 344, 418, (196, 228, 238))
    c.rect(96, 90, 344, 250, (214, 240, 246))
    c.circle(286, 150, 34, (252, 226, 140))          # sun
    c.ellipse(170, 168, 58, 20, WHITE)               # clouds
    c.ellipse(212, 152, 44, 17, WHITE)
    c.rect(96, 378, 344, 418, (150, 202, 144))       # distant hedge
    for hx in range(124, 326, 38):
        c.circle(hx, 380, 24, (150, 202, 144))
    for hx in range(143, 326, 38):
        c.circle(hx, 392, 20, (170, 214, 160))
    c.rect(212, 90, 228, 418, INK)                   # mullions
    c.rect(96, 244, 344, 260, INK)
    c.rect(72, 430, 368, 448, SKIRT)                 # sill
    c.rect(72, 430, 368, 436, INK)
    # picture frame on the wall, right side (abstract hills, no text)
    c.rect(438, 116, 572, 282, INK)
    c.rect(449, 127, 561, 271, (250, 240, 218))
    c.circle(524, 168, 18, (246, 196, 96))
    c.polygon([(449, 271), (498, 196), (532, 238), (561, 212), (561, 271)],
              (140, 186, 140))
    c.polygon([(449, 271), (484, 224), (518, 271)], (104, 158, 108))
    # skirting board
    c.rect(0, 608, SIZE, 652, SKIRT)
    c.rect(0, 608, SIZE, 615, INK)
    c.rect(0, 644, SIZE, 652, (222, 206, 182))
    # floorboards
    plank_h = 62
    y = 652
    row = 0
    while y < SIZE:
        col = FLOOR_A if row % 2 == 0 else FLOOR_B
        c.rect(0, y, SIZE, min(SIZE, y + plank_h), col)
        c.rect(0, y, SIZE, y + 4, FLOOR_LINE)
        seam = (row * 337) % SIZE
        c.rect(seam, y, seam + 4, min(SIZE, y + plank_h), FLOOR_LINE)
        seam2 = (seam + 512) % SIZE
        c.rect(seam2, y, seam2 + 4, min(SIZE, y + plank_h), FLOOR_LINE)
        y += plank_h
        row += 1
    # shaft of window light across the floor
    c.polygon([(120, 448), (360, 448), (700, 1024), (300, 1024)],
              (255, 240, 196), alpha=42)
    # rug: teal oval with cream rings, under cat + mess
    c.ellipse(512, 876, 478, 128, RUG_DARK)
    c.ellipse(512, 876, 462, 118, RUG)
    c.ellipse(512, 876, 424, 100, RUG_CREAM)
    c.ellipse(512, 876, 408, 92, RUG)
    for i in range(28):  # dotted pattern ring
        a = i / 28.0 * 2 * math.pi
        c.circle(512 + 443 * math.cos(a), 876 + 109 * math.sin(a), 6, RUG_CREAM)


def draw_mess(c, rng):
    """Overturned pot, spilled soil, uprooted plant, pebbles (left side)."""
    # soft shadow
    c.ellipse(268, 884, 238, 44, (70, 44, 26), alpha=70)
    # spilled soil fan spreading right from the pot mouth
    c.ellipse(330, 862, 196, 52, SOIL)
    c.ellipse(268, 838, 150, 48, SOIL)
    c.ellipse(392, 880, 128, 38, SOIL_DARK)
    c.ellipse(300, 820, 96, 36, SOIL_LIGHT)
    c.ellipse(438, 856, 74, 26, SOIL)
    # soil speckles + crumbs
    for _ in range(260):
        a = rng.next() * 2 * math.pi
        r = math.sqrt(rng.next())
        x = 330 + 210 * r * math.cos(a)
        y = 856 + 54 * r * math.sin(a)
        col = (SOIL_DARK, SOIL_LIGHT, SOIL)[int(rng.next() * 3) % 3]
        c.circle(x, y, rng.between(2.0, 5.5), col)
    for _ in range(46):  # stray crumbs flung further
        x = rng.between(120, 560)
        y = rng.between(812, 936)
        c.circle(x, y, rng.between(2.0, 4.5), SOIL_DARK)
    # pebbles scattered in and around the spill
    for (x, y, rx, ry, deg) in [(196, 884, 17, 11, -18), (286, 906, 20, 12, 12),
                                (402, 902, 15, 10, 30), (470, 876, 13, 9, -24),
                                (352, 828, 12, 8, 8), (150, 842, 13, 9, 20),
                                (508, 906, 11, 8, -10), (246, 812, 10, 7, 42)]:
        c.ellipse_rot(x, y, rx + 2.5, ry + 2.5, deg, INK)
        c.ellipse_rot(x, y, rx, ry, deg, PEBBLE)
        c.ellipse_rot(x - rx * 0.3, y - ry * 0.35, rx * 0.42, ry * 0.4, deg,
                      (196, 192, 184))

    # ---- overturned terracotta pot, lying on its side, mouth to the right
    # body: tapered quad from base (left, smaller) to mouth (right, wider)
    body = [(128, 742), (322, 706), (356, 846), (150, 862)]
    c.outline_polygon(body, TERRA, lw=6)
    # shading bands following the taper
    c.polygon([(128, 742), (322, 706), (330, 744), (136, 778)], TERRA_LIGHT)
    c.polygon([(146, 824), (350, 812), (356, 846), (150, 862)], TERRA_DARK)
    # base disc (left end)
    c.ellipse_rot(139, 802, 26, 62, -6, INK)
    c.ellipse_rot(139, 802, 21, 57, -6, TERRA_DARK)
    c.ellipse_rot(139, 802, 12, 38, -6, TERRA)
    # rim at the mouth (right end): thick lip ellipse, soil inside
    c.ellipse_rot(342, 776, 40, 84, -8, INK)
    c.ellipse_rot(342, 776, 35, 79, -8, TERRA_LIGHT)
    c.ellipse_rot(346, 776, 27, 68, -8, SOIL_DARK)
    c.ellipse_rot(352, 792, 20, 48, -8, SOIL)
    for _ in range(40):  # soil texture in the mouth
        x = rng.between(330, 368)
        y = rng.between(724, 830)
        c.circle(x, y, rng.between(2.0, 4.5), SOIL_LIGHT)
    # crack lines on the pot body
    c.bezier((196, 740), (222, 770), (210, 796), (238, 824), 3.5, TERRA_DARK)
    c.bezier((222, 770), (248, 782), (262, 776), (286, 792), 3.0, TERRA_DARK)

    # ---- uprooted plant sprawled out of the pot across the soil
    # roots: pale squiggles at the mouth
    for (x1, y1) in [(404, 742), (420, 776), (410, 812), (438, 796)]:
        c.bezier((362, 782), (384, 762), (392, 800), (x1, y1), 4.5,
                 (226, 204, 164))
    # stems trailing right and down
    c.bezier((368, 786), (440, 760), (500, 800), (548, 846), 7, LEAF_DARK)
    c.bezier((368, 800), (430, 828), (470, 812), (522, 868), 6, LEAF_DARK)
    c.bezier((366, 770), (420, 724), (478, 730), (516, 778), 6, LEAF_DARK)
    # leaves along the stems, drooping
    for (x, y, ln, wd, deg, col) in [
            (436, 762, 68, 21, -30, LEAF), (488, 792, 74, 22, 16, LEAF),
            (532, 830, 62, 19, 42, LEAF_DARK), (448, 822, 64, 20, 28, LEAF),
            (444, 720, 64, 20, -44, LEAF_DARK), (500, 748, 62, 19, -10, LEAF),
            (402, 800, 54, 17, 64, LEAF_DARK)]:
        c.leaf(x, y, ln, wd, deg, col)
    # one pink flower face-down in the mess, petals splayed
    fx, fy = 512, 876
    for i in range(6):
        a = i / 6.0 * 2 * math.pi + 0.4
        c.ellipse_rot(fx + 30 * math.cos(a), fy + 17 * math.sin(a),
                      26, 15, math.degrees(a), INK)
        c.ellipse_rot(fx + 30 * math.cos(a), fy + 17 * math.sin(a),
                      22, 12, math.degrees(a), FLOWER)
    c.circle(fx, fy, 17, INK)
    c.circle(fx, fy, 14, FLOWER_CORE)
    for (dx, dy) in [(-6, -4), (5, -6), (0, 5), (8, 4), (-8, 5)]:
        c.circle(fx + dx, fy + dy, 2.6, SOIL_DARK)
    # a couple of fallen petals
    c.ellipse_rot(566, 908, 19, 10, 24, FLOWER)
    c.ellipse_rot(486, 918, 17, 10, -30, FLOWER)


def pawprint(c, cx, cy, deg, scale=1.0, alpha=235):
    """One muddy pawprint: main pad + four toes, rotated by deg."""
    th = math.radians(deg)
    ct, st = math.cos(th), math.sin(th)

    def rot(dx, dy):
        return cx + (dx * ct - dy * st) * scale, cy + (dx * st + dy * ct) * scale

    x, y = rot(0, 6)
    c.ellipse_rot(x, y, 17 * scale, 13 * scale, deg, MUD, alpha=alpha)
    for dx, dy in [(-19, -10), (-7, -17), (7, -17), (19, -10)]:
        x, y = rot(dx, dy)
        c.ellipse_rot(x, y, 6.5 * scale, 8.5 * scale, deg + dx * 0.7,
                      MUD, alpha=alpha)


def draw_paw_trail(c):
    """Muddy prints wandering from the soil spill to the cat's front paws."""
    prints = [
        (458, 908, 98, 1.15), (534, 944, 80, 1.2), (606, 920, 102, 1.2),
    ]
    for (x, y, deg, s) in prints:
        pawprint(c, x, y, deg, s)


def draw_cat(c):
    """Proud ginger cat sitting upright at right, staring at the viewer.

    Centre x ~ 726. Lifted chin, chest out, tail curled neatly around
    the front, huge innocent eyes, one front paw caked in mud.
    """
    cx = 726
    # soft shadow
    c.ellipse(cx + 6, 922, 196, 36, (70, 44, 26), alpha=70)

    # ---- haunches + body: proud upright sit, chest pushed out
    c.outline_ellipse(cx, 792, 158, 138, CAT, lw=6)          # haunches
    body = [(cx - 104, 856), (cx - 118, 640), (cx - 92, 496),
            (cx + 92, 496), (cx + 118, 640), (cx + 104, 856)]
    c.outline_polygon(body, CAT, lw=6)
    # cream chest bib
    c.ellipse(cx, 668, 66, 128, CAT_CREAM)
    c.ellipse(cx, 560, 52, 58, CAT_CREAM)
    # side stripes
    for s in (-1, 1):
        for (dy, ln) in [(600, 40), (656, 48), (716, 44)]:
            c.bezier((cx + s * 108, dy), (cx + s * 88, dy + 8),
                     (cx + s * (108 - ln), dy + 12), (cx + s * (104 - ln), dy + 26),
                     11, CAT_DARK)
        # haunch stripes
        c.bezier((cx + s * 146, 764), (cx + s * 120, 780),
                 (cx + s * 104, 776), (cx + s * 92, 796), 11, CAT_DARK)

    # ---- hind paws splayed at the sides
    for s in (-1, 1):
        c.outline_ellipse(cx + s * 138, 896, 52, 30, CAT, lw=6)
        for t in (-1, 0, 1):  # toe separations
            c.thick_line(cx + s * 138 + t * 24, 876,
                         cx + s * 138 + t * 24, 892, 4, INK)

    # ---- tail: curled neatly around the base, tip resting at front-left
    c.bezier((cx + 148, 812), (cx + 208, 884), (cx + 128, 948), (cx + 14, 940),
             48, INK)
    c.bezier((cx + 148, 812), (cx + 208, 884), (cx + 128, 948), (cx + 14, 940),
             38, CAT)
    # tail stripes
    for (x, y, deg) in [(cx + 184, 874, 64), (cx + 148, 920, 34),
                        (cx + 76, 942, 4)]:
        c.ellipse_rot(x, y, 9, 20, deg, CAT_DARK)
    c.circle(cx + 6, 938, 21, INK)        # tail tip, neat at the front
    c.circle(cx + 6, 938, 16, CAT_CREAM)


    # ---- front legs: straight, prim, side by side
    for s, muddy in [(-1, True), (1, False)]:
        lx = cx + s * 44
        c.outline_polygon([(lx - 27, 700), (lx + 27, 700),
                           (lx + 29, 884), (lx - 29, 884)], CAT, lw=6)
        # leg stripes
        for dy in (742, 786):
            c.thick_line(lx - 24, dy, lx + 24, dy + 6, 9, CAT_DARK)
        # paw
        paw_col = MUD if muddy else CAT_CREAM
        c.outline_ellipse(lx, 898, 36, 26, paw_col, lw=6)
        for t in (-1, 1):
            c.thick_line(lx + t * 13, 882, lx + t * 13, 898, 4, INK)
        if muddy:
            # mud caked up the leg + splatters: the punchline
            c.ellipse(lx, 862, 27, 34, MUD, alpha=215)
            c.ellipse(lx - 12, 826, 15, 20, MUD, alpha=190)
            c.ellipse(lx + 14, 842, 12, 16, SOIL_DARK, alpha=190)
            for (dx, dy, r) in [(-20, 800, 6), (18, 812, 5), (-6, 776, 4),
                                (22, 880, 7), (-24, 884, 6)]:
                c.circle(lx + dx, dy, r, MUD, alpha=220)
            # muddy toe beans showing through
            for t in (-1, 0, 1):
                c.ellipse(lx + t * 16, 906, 7, 5.5, SOIL_DARK)

    # ---- head: big, round, chin lifted
    hy = 392
    # ears first (behind head), tall and alert
    for s in (-1, 1):
        ear = [(cx + s * 118, hy - 78), (cx + s * 142, hy - 196),
               (cx + s * 34, hy - 132)]
        c.outline_polygon(ear, CAT, lw=6)
        inner = [(cx + s * 104, hy - 96), (cx + s * 122, hy - 168),
                 (cx + s * 56, hy - 126)]
        c.polygon(inner, PINK)
        # ear tuft stripes
        c.thick_line(cx + s * 128, hy - 150, cx + s * 96, hy - 128, 7, CAT_DARK)
    c.outline_ellipse(cx, hy, 152, 132, CAT, lw=6)
    # forehead tabby stripes (the classic M)
    for dx, ln in [(-56, 44), (-20, 56), (20, 56), (56, 44)]:
        c.bezier((cx + dx, hy - 122), (cx + dx * 0.92, hy - 96),
                 (cx + dx * 0.88, hy - 122 + ln), (cx + dx * 0.86, hy - 118 + ln),
                 10, CAT_DARK)
    # cheek stripes
    for s in (-1, 1):
        c.bezier((cx + s * 146, hy + 6), (cx + s * 118, hy + 14),
                 (cx + s * 104, hy + 10), (cx + s * 92, hy + 22), 9, CAT_DARK)
        c.bezier((cx + s * 142, hy + 44), (cx + s * 116, hy + 50),
                 (cx + s * 104, hy + 46), (cx + s * 94, hy + 56), 9, CAT_DARK)
    # cream muzzle
    c.ellipse(cx - 38, hy + 66, 46, 36, CAT_CREAM)
    c.ellipse(cx + 38, hy + 66, 46, 36, CAT_CREAM)
    c.ellipse(cx, hy + 92, 34, 24, CAT_CREAM)

    # ---- huge innocent eyes, straight at the viewer
    for s in (-1, 1):
        ex = cx + s * 62
        ey = hy - 6
        c.outline_ellipse(ex, ey, 37, 44, WHITE, lw=5)
        c.ellipse(ex, ey + 2, 27, 35, EYE_GREEN)
        c.ellipse(ex, ey + 2, 15, 27, BLACK)          # wide round pupil
        c.circle(ex - 9, ey - 14, 9, WHITE)           # big highlight
        c.circle(ex + 10, ey + 14, 4.5, WHITE)        # small highlight
        # raised innocent brows
        c.bezier((ex - 30, ey - 58), (ex - 10, ey - 70),
                 (ex + 16, ey - 70), (ex + 32, ey - 56), 6, INK)
    # nose + tiny prim mouth
    c.outline_polygon([(cx - 17, hy + 44), (cx + 17, hy + 44), (cx, hy + 64)],
                      NOSE, lw=4)
    c.thick_line(cx, hy + 64, cx, hy + 76, 4.5, INK)
    c.bezier((cx, hy + 76), (cx - 14, hy + 90), (cx - 30, hy + 88),
             (cx - 36, hy + 76), 4.5, INK)
    c.bezier((cx, hy + 76), (cx + 14, hy + 90), (cx + 30, hy + 88),
             (cx + 36, hy + 76), 4.5, INK)
    # whiskers, fanned wide and unbothered
    for s in (-1, 1):
        for (dy, tilt) in [(-6, -26), (10, 2), (26, 30)]:
            c.bezier((cx + s * 52, hy + 56 + dy * 0.5),
                     (cx + s * 120, hy + 48 + dy + tilt * 0.4),
                     (cx + s * 168, hy + 44 + dy + tilt),
                     (cx + s * 196, hy + 40 + dy + tilt * 1.25),
                     3.5, (120, 96, 78))
    # one incriminating soil crumb stuck on the cheek
    c.circle(cx - 104, hy + 52, 6, SOIL_DARK)
    c.circle(cx - 92, hy + 66, 4, MUD)


def render():
    c = Canvas()
    rng = Rng()
    draw_background(c)
    draw_mess(c, rng)
    draw_paw_trail(c)
    draw_cat(c)
    # final muddy print right at the muddy paw, sealing the trail
    pawprint(c, 726 - 52, 956, 14, 1.15)
    return downsample(c)


def downsample(c):
    """Box-downsample the supersampled raster to 1024x1024 RGB bytes."""
    src = c.px
    out = bytearray(SIZE * SIZE * 3)
    row = W * 3
    for y in range(SIZE):
        r0 = (2 * y) * row
        r1 = r0 + row
        ob = y * SIZE * 3
        for x in range(SIZE):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            o = ob + x * 3
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)  # filter: none
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, render())
    print("wrote %s (%d bytes, %dx%d)" % (path, size, SIZE, SIZE))


if __name__ == "__main__":
    main()
