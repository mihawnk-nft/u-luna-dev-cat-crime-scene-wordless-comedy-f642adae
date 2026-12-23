#!/usr/bin/env python3
"""Cat Crime Scene: Wordless Comedy.

A pure-stdlib procedural illustration.  An orange tabby sits like a statue
beside the evidence -- an overturned flowerpot, a spilled coffee cup, a
trail of muddy paw prints that leads straight to its own dirty paw -- chin
lifted, eyes darted away, crooked halo overhead, pretending nothing happened.

Everything is drawn with a small supersampling rasterizer written for this
entry (scanline polygons, rotated ellipses, stamped bezier strokes), then
box-downsampled and written as a PNG with zlib.  No assets, no network,
no third-party code.
"""

import math
import os
import struct
import sys
import zlib

W = 1024
SS = 2                      # supersampling factor for anti-aliasing
S = W * SS                  # internal canvas size

# ---------------------------------------------------------------- palette
INK      = (59, 42, 32)     # warm dark-brown outline
WALL_TOP = (253, 231, 199)
WALL_BOT = (247, 205, 160)
ARCH     = (255, 244, 214)
FLOOR    = (196, 138, 92)
FLOOR_D  = (172, 114, 72)
RUG      = (43, 122, 118)
RUG_D    = (32, 96, 94)
RUG_RING = (240, 199, 120)
CAT      = (244, 150, 58)   # orange tabby
CAT_D    = (214, 110, 34)   # stripes / shading
CAT_L    = (255, 183, 102)
CREAM    = (255, 240, 214)
PINK     = (244, 140, 150)
NOSE     = (226, 92, 104)
TERRA    = (198, 96, 58)
TERRA_D  = (160, 70, 40)
TERRA_L  = (224, 128, 82)
SOIL     = (96, 64, 42)
SOIL_D   = (70, 45, 28)
LEAF     = (66, 160, 84)
LEAF_D   = (42, 122, 60)
COFFEE   = (92, 52, 30)
COFFEE_L = (140, 92, 54)
CUP      = (250, 248, 244)
CUP_BAND = (64, 140, 180)
CONE     = (245, 116, 40)
GOLD     = (250, 198, 66)
WHITE    = (255, 255, 255)


class Canvas:
    def __init__(self):
        self.px = bytearray(S * S * 3)

    # -- low level -----------------------------------------------------
    def span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= S:
            return
        x0 = max(0, x0)
        x1 = min(S - 1, x1)
        if x1 < x0:
            return
        i = (y * S + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[i:i + n * 3] = bytes(color) * n
        else:
            a = alpha / 255.0
            r, g, b = color
            for k in range(i, i + n * 3, 3):
                self.px[k] = int(self.px[k] * (1 - a) + r * a)
                self.px[k + 1] = int(self.px[k + 1] * (1 - a) + g * a)
                self.px[k + 2] = int(self.px[k + 2] * (1 - a) + b * a)

    def gradient_wall(self, y1, top, bot):
        y1 = int(y1 * SS)
        for y in range(y1):
            t = y / max(1, y1 - 1)
            c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            self.span(y, 0, S - 1, c)

    # -- shapes (all coordinates in 1024-space) ------------------------
    def rect(self, x, y, w, h, color, alpha=255):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, int(x * SS), int((x + w) * SS) - 1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0, alpha=255):
        """Filled (optionally rotated) ellipse, rot in radians."""
        r = max(rx, ry)
        cosr, sinr = math.cos(rot), math.sin(rot)
        y_lo, y_hi = int((cy - r) * SS), int((cy + r) * SS)
        for yy in range(y_lo, y_hi + 1):
            dy = yy / SS - cy
            # scan the row's x-extent by sampling the quadratic form
            # A x^2 + B x + C <= 1  in rotated coordinates
            # u =  dx*cosr + dy*sinr ; v = -dx*sinr + dy*cosr
            A = (cosr / rx) ** 2 + (sinr / ry) ** 2
            B = 2 * dy * (cosr * sinr / rx ** 2 - sinr * cosr / ry ** 2)
            C = (dy * sinr / rx) ** 2 + (dy * cosr / ry) ** 2 - 1
            disc = B * B - 4 * A * C
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            x0 = cx + (-B - sq) / (2 * A)
            x1 = cx + (-B + sq) / (2 * A)
            self.span(yy, int(x0 * SS), int(x1 * SS), color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, 0.0, alpha)

    def polygon(self, pts, color, alpha=255):
        """Scanline even-odd fill. pts in 1024-space."""
        ys = [p[1] for p in pts]
        y_lo, y_hi = int(min(ys) * SS), int(max(ys) * SS)
        n = len(pts)
        for yy in range(y_lo, y_hi + 1):
            y = yy / SS
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), color, alpha)

    def stamp_line(self, pts, width, color, alpha=255):
        """Thick polyline with round joins/caps, stamped circles."""
        r = width / 2.0
        step = max(1.5, r * 0.45)
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            d = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(d / step))
            for k in range(steps + 1):
                t = k / steps
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color, alpha)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=255):
        pts = []
        for k in range(41):
            t = k / 40.0
            mt = 1 - t
            x = mt**3 * p0[0] + 3 * mt*mt*t * p1[0] + 3 * mt*t*t * p2[0] + t**3 * p3[0]
            y = mt**3 * p0[1] + 3 * mt*mt*t * p1[1] + 3 * mt*t*t * p2[1] + t**3 * p3[1]
            pts.append((x, y))
        self.stamp_line(pts, width, color, alpha)
        return pts

    def outline(self, pts, width, color=INK, closed=True):
        p = list(pts) + ([pts[0]] if closed else [])
        self.stamp_line(p, width, color)

    def ellipse_outline(self, cx, cy, rx, ry, width, color=INK, rot=0.0,
                        a0=0.0, a1=2 * math.pi):
        pts = []
        steps = max(24, int(abs(a1 - a0) * max(rx, ry) / 3))
        cosr, sinr = math.cos(rot), math.sin(rot)
        for k in range(steps + 1):
            a = a0 + (a1 - a0) * k / steps
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * cosr - ey * sinr, cy + ex * sinr + ey * cosr))
        self.stamp_line(pts, width, color)


def smooth(pts, iterations=2):
    """Chaikin corner-cutting for organic closed shapes."""
    for _ in range(iterations):
        out = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            out.append((x1 * 0.75 + x2 * 0.25, y1 * 0.75 + y2 * 0.25))
            out.append((x1 * 0.25 + x2 * 0.75, y1 * 0.25 + y2 * 0.75))
        pts = out
    return pts


def leaf(cv, x, y, length, width, angle, color=LEAF):
    """One pointed leaf from (x, y) heading along angle (radians)."""
    dx, dy = math.cos(angle), math.sin(angle)
    nx, ny = -dy, dx
    tip = (x + dx * length, y + dy * length)
    pts = []
    for k in range(13):
        t = k / 12.0
        wdt = math.sin(t * math.pi) * width
        pts.append((x + dx * length * t + nx * wdt,
                    y + dy * length * t + ny * wdt))
    for k in range(11, -1, -1):
        t = k / 12.0
        wdt = math.sin(t * math.pi) * width
        pts.append((x + dx * length * t - nx * wdt,
                    y + dy * length * t - ny * wdt))
    cv.polygon(pts, color)
    cv.outline(pts, 5)
    cv.stamp_line([(x, y), tip], 4, LEAF_D)


def paw_print(cv, x, y, size, angle, color=SOIL_D, alpha=235):
    """Muddy paw print: main pad + four toes, rotated by angle."""
    ca, sa = math.cos(angle), math.sin(angle)

    def rot(dx, dy):
        return (x + dx * ca - dy * sa, y + dx * sa + dy * ca)

    px, py = rot(0, size * 0.35)
    cv.ellipse(px, py, size * 0.62, size * 0.5, color, angle, alpha)
    for dx, dy in ((-0.72, -0.42), (-0.26, -0.72), (0.26, -0.72), (0.72, -0.42)):
        tx, ty = rot(dx * size, dy * size)
        cv.ellipse(tx, ty, size * 0.26, size * 0.34, color, angle, alpha)


def cone(cv, x, y, h=92):
    """Little orange evidence cone standing at (x, y) base centre."""
    w = h * 0.42
    body = [(x - w, y), (x - h * 0.10, y - h), (x + h * 0.10, y - h), (x + w, y)]
    cv.polygon(body, CONE)
    cv.outline(body, 6)
    stripe = [(x - w * 0.66, y - h * 0.34), (x + w * 0.66, y - h * 0.34),
              (x + w * 0.50, y - h * 0.58), (x - w * 0.50, y - h * 0.58)]
    cv.polygon(stripe, WHITE)
    cv.outline(stripe, 4)
    base = [(x - w * 1.35, y), (x + w * 1.35, y),
            (x + w * 1.35, y + 14), (x - w * 1.35, y + 14)]
    cv.polygon(base, CONE)
    cv.outline(base, 6)


# ---------------------------------------------------------------- scene
def draw():
    cv = Canvas()

    # ---- room ---------------------------------------------------------
    cv.gradient_wall(700, WALL_TOP, WALL_BOT)
    # spotlight arch behind the suspect
    cv.ellipse(452, 470, 352, 400, ARCH, alpha=200)
    cv.ellipse_outline(452, 470, 352, 400, 5, (238, 196, 140))
    # faint wall dots
    for gx in range(70, 1024, 118):
        for gy in range(66, 640, 118):
            if math.hypot(gx - 452, (gy - 470) * 0.88) > 360:
                cv.circle(gx, gy, 7, (244, 202, 152))
    # crooked picture frame: another casualty, top right
    fx, fy, fa = 828, 168, 0.16
    ca, sa = math.cos(fa), math.sin(fa)

    def fpt(dx, dy):
        return (fx + dx * ca - dy * sa, fy + dx * sa + dy * ca)

    frame = [fpt(-108, -80), fpt(108, -80), fpt(108, 80), fpt(-108, 80)]
    cv.polygon(frame, (146, 96, 58))
    cv.outline(frame, 7)
    inner = [fpt(-88, -60), fpt(88, -60), fpt(88, 60), fpt(-88, 60)]
    cv.polygon(inner, (206, 232, 238))
    cv.outline(inner, 4)
    # fish silhouette inside the crooked frame
    fish = smooth([fpt(-52, 0), fpt(-18, -26), fpt(28, -18), fpt(52, -34),
                   fpt(46, 0), fpt(52, 34), fpt(28, 18), fpt(-18, 26)], 2)
    cv.polygon(fish, (96, 156, 190))
    ex, ey = fpt(-34, -6)
    cv.circle(ex, ey, 6, INK)

    # shelf with the one plant that survived, top left
    cv.rect(66, 300, 196, 14, (146, 96, 58))
    cv.outline([(66, 300), (262, 300), (262, 314), (66, 314)], 5)
    shelf_pot = [(128, 238), (202, 238), (192, 300), (138, 300)]
    cv.polygon(shelf_pot, TERRA)
    cv.outline(shelf_pot, 6)
    cv.rect(122, 224, 86, 18, TERRA_L)
    cv.outline([(122, 224), (208, 224), (208, 242), (122, 242)], 5)
    leaf(cv, 165, 228, 84, 24, -1.85)
    leaf(cv, 165, 228, 92, 26, -1.35, LEAF_D)
    leaf(cv, 165, 228, 76, 22, -0.85)

    # floor + planks
    cv.rect(0, 700, W, 324, FLOOR)
    for i, yy in enumerate(range(700, 1024, 54)):
        cv.rect(0, yy, W, 5, FLOOR_D)
        for xx in range((i * 173) % 340, 1024, 340):
            cv.rect(xx, yy, 5, 54, FLOOR_D)
    cv.rect(0, 688, W, 16, (255, 244, 222))          # baseboard
    cv.rect(0, 688, W, 5, (222, 186, 140))

    # rug
    cv.ellipse(512, 872, 478, 132, RUG_D)
    cv.ellipse(512, 864, 478, 132, RUG)
    cv.ellipse_outline(512, 864, 438, 112, 7, RUG_RING)
    cv.ellipse_outline(512, 864, 372, 88, 5, RUG_RING)

    # soft shadows
    cv.ellipse(452, 892, 238, 44, (30, 60, 58), alpha=90)
    cv.ellipse(792, 878, 196, 40, (30, 60, 58), alpha=80)
    cv.ellipse(168, 894, 150, 34, (30, 60, 58), alpha=80)

    # ---- coffee spill (left) ------------------------------------------
    puddle = smooth([(58, 884), (130, 852), (238, 850), (322, 876),
                     (330, 908), (252, 934), (128, 938), (52, 916)], 3)
    cv.polygon(puddle, COFFEE)
    cv.outline(puddle, 6, SOIL_D)
    drip = smooth([(300, 902), (368, 894), (404, 908), (372, 924), (308, 922)], 2)
    cv.polygon(drip, COFFEE)
    cv.circle(428, 916, 11, COFFEE)
    cv.circle(452, 902, 7, COFFEE)
    cv.ellipse(168, 884, 74, 15, COFFEE_L, rot=-0.06, alpha=170)
    cv.ellipse(258, 906, 40, 9, COFFEE_L, rot=0.1, alpha=140)

    # spilled cup on its side, mouth toward the puddle
    cup = [(78, 780), (202, 752), (226, 842), (100, 868)]
    cv.polygon(cup, CUP)
    cv.outline(cup, 7)
    band = [(88, 812), (214, 788), (220, 814), (94, 842)]
    cv.polygon(band, CUP_BAND)
    cv.ellipse(214, 797, 19, 48, (70, 44, 28), rot=0.28)       # coffee inside rim
    cv.ellipse_outline(214, 797, 19, 48, 7, INK, rot=0.28)
    cv.ellipse(90, 824, 17, 45, (232, 228, 220), rot=0.28)    # cup bottom
    cv.ellipse_outline(90, 824, 17, 45, 7, INK, rot=0.28)
    # handle sticking up
    cv.bezier((96, 788), (34, 796), (30, 852), (98, 856), 16, INK)
    cv.bezier((96, 788), (34, 796), (30, 852), (98, 856), 9, CUP)
    # steam curls still rising from the crime
    for sx, ph in ((138, 0.0), (188, 1.4)):
        pts = [(sx + 16 * math.sin(ph + k * 0.55), 722 - k * 17) for k in range(7)]
        cv.stamp_line(pts, 7, (255, 255, 255), alpha=190)

    # ---- overturned flowerpot (right) ---------------------------------
    # soil spill first, spreading toward the cat
    soil = smooth([(618, 892), (676, 838), (792, 824), (900, 848),
                   (946, 892), (884, 928), (724, 934), (632, 922)], 3)
    cv.polygon(soil, SOIL)
    cv.outline(soil, 6, SOIL_D)
    for sx, sy, sr in ((668, 884, 17), (724, 862, 13), (806, 896, 19),
                       (874, 872, 14), (646, 908, 11), (910, 904, 10),
                       (762, 914, 12), (700, 902, 9)):
        cv.circle(sx, sy, sr, SOIL_D)
        cv.circle(sx - sr * 0.3, sy - sr * 0.35, sr * 0.45, (128, 92, 60))
    cv.circle(596, 904, 10, SOIL)
    cv.circle(570, 920, 7, SOIL)

    # fallen plant sprawling out of the pot mouth
    cv.bezier((812, 806), (884, 760), (936, 788), (962, 742), 13, LEAF_D)
    cv.bezier((806, 826), (872, 842), (922, 824), (968, 852), 11, LEAF_D)
    leaf(cv, 862, 792, 104, 30, -0.55)
    leaf(cv, 876, 822, 96, 27, 0.12, LEAF_D)
    leaf(cv, 856, 844, 88, 25, 0.62)
    leaf(cv, 908, 762, 76, 22, -1.05)
    leaf(cv, 836, 786, 82, 24, -1.25, LEAF_D)
    # one sad flower, face-down in the soil
    for k in range(6):
        a = k * math.pi / 3 + 0.4
        cv.ellipse(898 + 26 * math.cos(a), 902 + 15 * math.sin(a),
                   24, 13, (244, 130, 170), rot=a)
    cv.circle(898, 902, 14, GOLD)
    cv.ellipse_outline(898, 902, 14, 14, 4)

    for rx, ry in ((838, 776), (848, 806), (836, 838)):
        cv.bezier((822, 805), (rx, ry - 14), (rx + 26, ry + 6),
                  (rx + 44, ry - 8), 6, (222, 196, 150))
    # pot body lying on its side, mouth facing right-down
    pot = [(648, 716), (806, 752), (828, 858), (676, 856)]
    cv.polygon(pot, TERRA)
    cv.outline(pot, 8)
    cv.polygon([(648, 716), (806, 752), (812, 788), (656, 756)], TERRA_L)
    cv.polygon([(676, 856), (828, 858), (822, 826), (670, 826)], TERRA_D)
    # rim + dark mouth full of soil
    cv.ellipse(818, 805, 34, 62, TERRA_L, rot=0.18)
    cv.ellipse_outline(818, 805, 34, 62, 8, INK, rot=0.18)
    cv.ellipse(822, 805, 23, 50, SOIL_D, rot=0.18)
    for sx, sy, sr in ((814, 772, 9), (828, 800, 11), (816, 832, 8)):
        cv.circle(sx, sy, sr, SOIL)
    # pot base (left end) + crack
    cv.ellipse(662, 786, 20, 70, TERRA_D, rot=0.06)
    cv.ellipse_outline(662, 786, 20, 70, 7, INK, rot=0.06)
    cv.stamp_line([(706, 742), (726, 778), (712, 806), (734, 838)], 5, TERRA_D)
    # broken shard in the soil
    shard = [(612, 852), (656, 838), (664, 868), (624, 878)]
    cv.polygon(shard, TERRA_L)
    cv.outline(shard, 6)
    shard2 = [(880, 928), (918, 918), (924, 942), (892, 950)]
    cv.polygon(shard2, TERRA)
    cv.outline(shard2, 6)


    # ---- THE CAT --------------------------------------------------------
    # tail curling around the front, tip flicking up at the evidence
    tail = cv.bezier((596, 830), (700, 884), (640, 946), (486, 940), 52, INK)
    cv.bezier((596, 830), (700, 884), (640, 946), (486, 940), 38, CAT)
    for t in (0.30, 0.48, 0.66, 0.84):
        k = int(t * 40)
        x, y = tail[k]
        x2, y2 = tail[min(40, k + 2)]
        ang = math.atan2(y2 - y, x2 - x) + math.pi / 2
        cv.stamp_line([(x - 15 * math.cos(ang), y - 15 * math.sin(ang)),
                       (x + 15 * math.cos(ang), y + 15 * math.sin(ang))],
                      11, CAT_D)

    # haunches + proud pear-shaped body
    body = smooth([(452, 468), (556, 512), (612, 630), (620, 780),
                   (580, 878), (452, 902), (324, 878), (286, 780),
                   (294, 630), (350, 512)], 3)
    cv.polygon(body, CAT)
    cv.outline(body, 9)
    # side shading + back stripes
    cv.ellipse(566, 700, 30, 140, CAT_D, rot=0.10, alpha=80)
    for sx, sy, ln in ((330, 640, 44), (322, 706, 48), (336, 772, 42),
                       (578, 640, 44), (586, 706, 48), (572, 772, 42)):
        cv.bezier((sx, sy), (sx + (ln if sx < 452 else -ln) * 0.6, sy + 8),
                  (sx + (ln if sx < 452 else -ln), sy + 22),
                  (sx + (ln if sx < 452 else -ln) * 0.9, sy + 34), 13, CAT_D)
    # front legs: two straight pillars of innocence
    for lx in (390, 514):
        cv.stamp_line([(lx, 668), (lx, 856)], 62, INK)
        cv.stamp_line([(lx, 668), (lx, 856)], 48, CAT)
        cv.ellipse(lx, 868, 40, 24, CAT)
        cv.ellipse_outline(lx, 868, 40, 24, 8)
        for tx in (-16, 14):
            cv.stamp_line([(lx + tx, 852), (lx + tx, 872)], 5, CAT_D)
    # THE dirty paw: soil smeared all over the right front paw
    cv.ellipse(514, 870, 36, 20, SOIL, alpha=200)
    for sx, sy, sr in ((502, 858, 10), (526, 870, 12), (512, 882, 9),
                       (536, 856, 7), (492, 874, 7)):
        cv.circle(sx, sy, sr, SOIL_D, alpha=225)

    # cream chest, puffed out
    chest = smooth([(452, 536), (492, 596), (496, 736), (480, 838),
                    (452, 856), (424, 838), (408, 736), (412, 596)], 3)
    cv.polygon(chest, CREAM)
    cv.outline(chest, 5, (226, 170, 110))

    # hind paws peeking out at the base
    for px in (314, 590):
        cv.ellipse(px, 896, 62, 30, CAT)
        cv.ellipse_outline(px, 896, 62, 30, 8)
        for tx in (-24, 0, 24):
            cv.stamp_line([(px + tx, 878), (px + tx, 898)], 5, CAT_D)

    # ears
    for sgn in (-1, 1):
        ear = [(452 + sgn * 62, 278), (452 + sgn * 152, 128),
                (452 + sgn * 176, 296)]
        ear = smooth(ear, 1)
        cv.polygon(ear, CAT)
        cv.outline(ear, 9)
        inner_ear = [(452 + sgn * 92, 270), (452 + sgn * 144, 172),
                     (452 + sgn * 154, 278)]
        cv.polygon(smooth(inner_ear, 1), PINK)

    # head, chin lifted high
    cv.ellipse(452, 350, 168, 146, CAT)
    cv.ellipse_outline(452, 350, 168, 146, 9)
    # forehead tabby stripes
    for dx, ln in ((-58, 44), (-20, 56), (20, 56), (58, 44)):
        cv.bezier((452 + dx, 216), (452 + dx * 1.05, 240),
                  (452 + dx * 1.1, 260), (452 + dx * 1.12, 216 + ln), 12, CAT_D)
    # muzzle
    cv.ellipse(416, 426, 52, 38, CREAM)
    cv.ellipse(488, 426, 52, 38, CREAM)
    cv.ellipse(452, 448, 34, 24, CREAM)
    # nose + smug flat mouth
    nose = smooth([(434, 402), (470, 402), (452, 424)], 1)
    cv.polygon(nose, NOSE)
    cv.outline(nose, 5)
    cv.stamp_line([(452, 424), (452, 438)], 6, INK)
    cv.bezier((452, 438), (430, 452), (410, 450), (398, 436), 6, INK)
    cv.bezier((452, 438), (474, 452), (494, 450), (506, 436), 6, INK)
    # blush of pure innocence
    cv.ellipse(344, 418, 30, 16, PINK, alpha=110)
    cv.ellipse(560, 418, 30, 16, PINK, alpha=110)

    # eyes: wide, innocent, darted hard away from the mess (to the left)
    for ex in (384, 520):
        cv.ellipse(ex, 348, 41, 48, WHITE)
        cv.ellipse_outline(ex, 348, 41, 48, 7)
        cv.circle(ex - 18, 340, 22, (52, 96, 64))          # iris, looking away
        cv.circle(ex - 18, 340, 12, INK)                    # pupil
        cv.circle(ex - 25, 332, 6, WHITE)                   # glint
        # proud upper lash line, chin-up smugness without the sleepiness
        cv.bezier((ex - 43, 334), (ex - 10, 306), (ex + 30, 308),
                  (ex + 43, 330), 9, INK)
    # raised innocent eyebrows
    cv.bezier((346, 282), (384, 262), (420, 278), (424, 282), 8, CAT_D)
    cv.bezier((482, 282), (486, 278), (522, 262), (558, 282), 8, CAT_D)
    # whiskers
    for sgn in (-1, 1):
        for wy, tilt in ((406, -16), (426, 0), (446, 16)):
            cv.bezier((452 + sgn * 66, wy),
                      (452 + sgn * 150, wy + tilt * 0.4),
                      (452 + sgn * 210, wy + tilt),
                      (452 + sgn * 252, wy + tilt * 1.5), 5, (166, 116, 78))

    # evidence leaf stuck on the head, between the ears
    leaf(cv, 452, 216, 74, 24, -1.85)
    # crooked halo of innocence
    cv.ellipse_outline(452, 104, 92, 26, 15, (214, 158, 40), rot=-0.13)
    cv.ellipse_outline(452, 104, 92, 26, 8, GOLD, rot=-0.13)
    for sx, sy in ((338, 84), (572, 68), (452, 42)):
        cv.stamp_line([(sx - 13, sy), (sx + 13, sy)], 6, GOLD)
        cv.stamp_line([(sx, sy - 13), (sx, sy + 13)], 6, GOLD)

    # ---- evidence cones framing the scene ------------------------------
    cone(cv, 262, 922, 86)
    # muddy paw-print trail in the foreground: pot -> the cat's own paw,
    # coffee prints from the other side, same destination
    paw_print(cv, 722, 946, 29, -1.2)
    paw_print(cv, 638, 976, 30, -1.4)
    paw_print(cv, 562, 952, 29, -1.25)
    paw_print(cv, 292, 962, 27, 1.3, COFFEE)
    paw_print(cv, 374, 984, 28, 1.1, COFFEE)
    paw_print(cv, 450, 964, 27, 1.35, COFFEE)
    cone(cv, 972, 952, 70)


    return cv


# ---------------------------------------------------------------- output
def to_png(cv):
    """Box-downsample SSx and encode a PNG with stdlib zlib."""
    raw = bytearray()
    px = cv.px
    stride = S * 3
    for y in range(W):
        raw.append(0)
        row0 = (y * SS) * stride
        row1 = row0 + stride
        for x in range(W):
            i = row0 + x * SS * 3
            j = row1 + x * SS * 3
            raw.append((px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2)
            raw.append((px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4]) >> 2)
            raw.append((px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5]) >> 2)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    png = to_png(draw())
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        with open(out, "wb") as f:
            f.write(png)
    except OSError:
        out = os.path.join(os.getcwd(), "entry.png")
        with open(out, "wb") as f:
            f.write(png)
    print(f"wrote {out} ({len(png)} bytes, {W}x{W})")


if __name__ == "__main__":
    sys.exit(main())
