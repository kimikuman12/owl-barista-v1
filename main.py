#!/usr/bin/env python3
"""SLEEPY OWL - a tiny owl barista pours a crooked-heart first latte.

Stdlib-only deterministic renderer. Writes /output/entry.png (1024x1024).
Scene inventory (true counts, also claimed in the entry title):
72 coffee beans, 18 bunting flags, 36 shelf jars.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2  # supersample, then box-downsample for clean edges
BEANS = 72
FLAGS = 18
JARS = 36
rng = random.Random(20261217)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0)); x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(color) * n

    def rect(self, x, y, w, h, color, color2=None):
        x, y, w, h = int(x * SS), int(y * SS), int(w * SS), int(h * SS)
        for yy in range(y, y + h):
            c = lerp(color, color2, (yy - y) / max(1, h - 1)) if color2 else color
            self._span(yy, x, x + w - 1, c)

    def ellipse(self, cx, cy, rx, ry, color, color2=None):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry)
        for yy in range(y0, y1 + 1):
            t = (yy - cy) / ry if ry else 0
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(max(0.0, 1 - t * t))
            c = lerp(color, color2, (t + 1) / 2) if color2 else color
            self._span(yy, cx - dx, cx + dx, c)

    def ring(self, cx, cy, rx, ry, width, color, a0=0.0, a1=360.0):
        steps = max(24, int(abs(a1 - a0) * 1.5))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color)

    def polygon(self, pts, color, color2=None):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for yy in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = pts[i]; x2, y2p = pts[(i + 1) % n]
                if (y1p <= yy < y2p) or (y2p <= yy < y1p):
                    xs.append(x1 + (yy - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            c = lerp(color, color2, (yy - y0) / max(1, y1 - y0)) if color2 else color
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, xs[i], xs[i + 1], c)

    def polyline(self, pts, width, color):
        r = width / 2
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]; x2, y2 = pts[i + 1]
            dist = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(dist / max(1.0, r * 0.7)))
            for s in range(steps + 1):
                t = s / steps
                self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, color)

    def line(self, x1, y1, x2, y2, width, color):
        self.polyline([(x1, y1), (x2, y2)], width, color)

    def rrect(self, x, y, w, h, r, color, color2=None):
        self.rect(x + r, y, w - 2 * r, h, color, color2)
        self.rect(x, y + r, w, h - 2 * r, color, color2)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, color)


FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'W': ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    'Z': ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    '6': ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    '!': ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    ' ': ["00000"] * 7,
}


def text(cv, x, y, s, scale, color):
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[' '])
        for row, bits in enumerate(glyph):
            for col, bit in enumerate(bits):
                if bit == '1':
                    cv.rect(cx + col * scale, y + row * scale, scale, scale, color)
        cx += 6 * scale
    return cx


INK = (74, 44, 32)
CREAM = (255, 243, 214)


def draw():
    cv = Canvas(W * SS, H * SS)
    # --- bright morning wall: warm gradient, stripes, dot wallpaper ---
    cv.rect(0, 0, W, H, (255, 226, 168), (255, 196, 140))
    for x in range(0, W, 64):
        cv.rect(x, 0, 26, 760, (255, 214, 150))
    for row, y in enumerate(range(24, 740, 46)):
        for x in range(22 + (row % 2) * 23, W, 46):
            cv.ellipse(x, y, 5, 5, (244, 170, 110))
            cv.ellipse(x + 12, y + 14, 3, 3, (120, 190, 170))

    # --- window with sunrise (right), menu board (left) ---
    cv.rrect(692, 300, 292, 268, 18, (122, 78, 52))
    cv.rrect(708, 316, 260, 236, 12, (255, 214, 130), (150, 205, 235))
    cv.ellipse(872, 452, 58, 58, (255, 176, 66))
    cv.ellipse(872, 452, 42, 42, (255, 205, 92))
    for bx, by in ((752, 362), (806, 340), (918, 356)):
        cv.polyline([(bx - 16, by), (bx - 4, by - 9), (bx + 4, by), (bx + 16, by - 9)], 5, INK)
    cv.polygon([(708, 552), (800, 472), (880, 552)], (110, 176, 120))
    cv.polygon([(830, 552), (920, 482), (968, 552)], (84, 156, 104))
    cv.rect(832, 316, 10, 236, (122, 78, 52))
    cv.rect(708, 424, 260, 10, (122, 78, 52))
    cv.polygon([(692, 300), (748, 300), (726, 470), (692, 520)], (226, 92, 92))
    cv.polygon([(984, 300), (928, 300), (950, 470), (984, 520)], (226, 92, 92))
    for i in range(6):
        cv.line(706 + i * 6, 312, 700 + i * 5, 500, 4, (190, 64, 70))
        cv.line(970 - i * 6, 312, 976 - i * 5, 500, 4, (190, 64, 70))

    cv.rrect(18, 306, 158, 252, 14, (96, 62, 42))
    cv.rrect(30, 320, 134, 224, 10, (58, 92, 84), (44, 76, 70))
    text(cv, 42, 338, "MENU", 4, CREAM)
    cv.line(42, 380, 152, 380, 4, (255, 205, 120))
    for i, word in enumerate(("LATTE", "MOCHA", "OAT", "COCOA")):
        text(cv, 42, 398 + i * 38, word, 3, (255, 240, 205))
        cv.ellipse(150, 408 + i * 38, 6, 6, (255, 170, 90))

    # clock: 6-ish, far too early
    cv.ellipse(612, 352, 52, 52, (122, 78, 52))
    cv.ellipse(612, 352, 44, 44, CREAM)
    for a in range(0, 360, 30):
        cv.ellipse(612 + 36 * math.cos(math.radians(a)),
                   352 + 36 * math.sin(math.radians(a)), 3, 3, INK)
    cv.line(612, 352, 612, 322, 7, INK)
    cv.line(612, 352, 636, 364, 7, (214, 80, 70))
    cv.ellipse(612, 352, 6, 6, INK)

    # --- two long shelves: exactly 36 jars/cups ---
    jar_cols = [(226, 92, 92), (84, 168, 160), (246, 178, 82), (132, 170, 220),
                (176, 132, 204), (120, 190, 120), (244, 140, 170), (250, 220, 130)]
    idx = 0
    for shelf_y in (196, 292):
        cv.rect(28, shelf_y, 968, 14, (140, 90, 56))
        cv.rect(28, shelf_y + 14, 968, 6, (104, 64, 40))
        for i in range(18):
            x = 48 + i * 53
            col = jar_cols[(idx * 3 + i) % len(jar_cols)]
            hgt = 52 + (idx % 3) * 8
            cv.rrect(x, shelf_y - hgt, 36, hgt, 7, col,
                     lerp(col, (255, 255, 255), 0.35))
            cv.rect(x + 3, shelf_y - hgt - 10, 30, 12, (96, 62, 42))
            if idx % 3 == 0:
                cv.rrect(x + 7, shelf_y - hgt + 16, 22, 20, 4, CREAM)
                cv.ellipse(x + 18, shelf_y - hgt + 26, 6, 6, lerp(col, INK, 0.25))
            elif idx % 3 == 1:
                cv.line(x + 5, shelf_y - 18, x + 31, shelf_y - 18, 6, CREAM)
                cv.line(x + 5, shelf_y - 30, x + 31, shelf_y - 30, 4, CREAM)
            else:
                cv.ellipse(x + 18, shelf_y - hgt + 26, 9, 9, CREAM)
                cv.ellipse(x + 18, shelf_y - hgt + 26, 4, 4, lerp(col, INK, 0.3))
            cv.line(x + 31, shelf_y - hgt + 8, x + 31, shelf_y - 10, 3,
                    (255, 255, 255))
            idx += 1
    assert idx == JARS

    # --- bunting: exactly 18 flags on two swags ---
    flag_cols = [(226, 92, 92), (246, 178, 82), (84, 168, 160),
                 (132, 170, 220), (244, 140, 170), (120, 190, 120)]
    made = 0
    for swag, (x0, x1) in enumerate(((10, 512), (512, 1014))):
        pts = []
        for i in range(41):
            t = i / 40
            pts.append((x0 + (x1 - x0) * t, 14 + 62 * math.sin(math.pi * t)))
        cv.polyline(pts, 4, (120, 80, 54))
        for i in range(9):
            t = (i + 0.5) / 9
            fx = x0 + (x1 - x0) * t
            fy = 14 + 62 * math.sin(math.pi * t)
            col = flag_cols[(made) % len(flag_cols)]
            cv.polygon([(fx - 24, fy), (fx + 24, fy), (fx, fy + 52)], col,
                       lerp(col, (255, 255, 255), 0.3))
            cv.ellipse(fx, fy + 16, 6, 6, CREAM)
            made += 1
    assert made == FLAGS

    # hanging lamps + plant
    for lx in (150, 512, 874):
        cv.line(lx, 0, lx, 96, 5, INK)
        cv.polygon([(lx - 42, 140), (lx + 42, 140), (lx + 18, 94), (lx - 18, 94)],
                   (70, 140, 138), (110, 190, 180))
        cv.ellipse(lx, 146, 17, 13, (255, 214, 110))
        for a in (-50, -25, 0, 25, 50):
            cv.line(lx + 26 * math.sin(math.radians(a)), 158,
                    lx + 44 * math.sin(math.radians(a)), 188, 4, (255, 196, 92))
    cv.ellipse(330, 128, 34, 24, (196, 104, 72))
    for a in range(-160, -10, 18):
        ex = 330 + 58 * math.cos(math.radians(a))
        ey = 122 + 58 * math.sin(math.radians(a)) + 26
        cv.polyline([(330, 118), ((330 + ex) / 2, ey - 22), (ex, ey)], 6, (84, 156, 104))
        cv.ellipse(ex, ey, 13, 8, (110, 186, 120))

    # --- counter: wood top, colourful tile front ---
    cv.polygon([(0, 736), (1024, 736), (1024, 806), (0, 806)], (196, 132, 82),
               (164, 102, 62))
    for y in (752, 772, 792):
        cv.line(0, y, 1024, y, 3, (146, 92, 54))
    for i in range(26):
        x = rng.randrange(10, 1010); y = rng.randrange(742, 800)
        cv.line(x, y, x + rng.randrange(24, 70), y, 3, (222, 164, 104))
    tile_cols = [(120, 196, 186), (255, 214, 150), (244, 160, 140),
                 (160, 200, 230), (190, 220, 170), (250, 190, 210)]
    for row in range(4):
        for col in range(16):
            c = tile_cols[(row * 5 + col * 3) % len(tile_cols)]
            cv.rrect(4 + col * 64, 812 + row * 54, 56, 46, 8, c,
                     lerp(c, (255, 255, 255), 0.28))
            cv.ellipse(32 + col * 64, 835 + row * 54, 7, 7, (255, 250, 235))

    # croissant plate, sugar cubes, spoon (left of mug, on counter)
    cv.ellipse(112, 724, 92, 26, (250, 246, 236))
    cv.ellipse(112, 718, 76, 20, (226, 220, 205))
    for i, dx in enumerate((-44, -16, 14, 42)):
        cv.ellipse(112 + dx, 706 - (10 if i in (1, 2) else 0), 26, 17,
                   (222, 152, 74), (246, 190, 104))
        cv.ring(112 + dx, 706 - (10 if i in (1, 2) else 0), 15, 9, 4, (178, 108, 48),
                180, 360)
    for sx, sy in ((548, 742), (578, 750), (562, 726)):
        cv.rrect(sx, sy, 26, 24, 5, (255, 252, 244))
        cv.line(sx + 3, sy + 5, sx + 23, sy + 5, 3, (220, 214, 198))
    cv.line(486, 762, 556, 738, 8, (176, 188, 196))
    cv.ellipse(478, 766, 18, 11, (198, 210, 218))

    # ================= THE OWL =================
    ox, oy = 356, 548  # body centre; feet on the counter at y~772
    # tail + feet
    cv.polygon([(ox - 120, 700), (ox - 190, 782), (ox - 60, 786)], (120, 78, 52))
    for fx in (ox - 66, ox + 58):
        for toe in (-20, 0, 20):
            cv.line(fx, 756, fx + toe, 784, 13, (240, 156, 64))
    # body
    cv.ellipse(ox, oy, 196, 232, (150, 100, 66), (188, 136, 88))
    # ruffled ear tufts + stray feathers
    for sgn in (-1, 1):
        base = ox + sgn * 128
        cv.polygon([(base - sgn * 62, 398), (base - sgn * 6, 296),
                    (base + sgn * 26, 362), (base + sgn * 72, 316),
                    (base + sgn * 68, 402)], (120, 78, 52), (164, 112, 72))
    for fx, fy, ang in ((ox - 150, 330, -40), (ox + 142, 318, 35),
                        (ox - 30, 300, -12), (ox + 60, 296, 18)):
        ex = fx + 52 * math.sin(math.radians(ang))
        ey = fy - 52 * math.cos(math.radians(ang))
        cv.polyline([(fx, fy), ((fx + ex) / 2 + 12, (fy + ey) / 2), (ex, ey)], 11,
                    (120, 78, 52))
        cv.ellipse(ex, ey, 12, 8, (188, 136, 88))
    # belly scallops
    cv.ellipse(ox, oy + 92, 128, 138, (255, 238, 204), (248, 220, 178))
    for row in range(5):
        for col in range(5):
            cx = ox - 84 + col * 42 + (row % 2) * 20
            cy = oy + 22 + row * 38
            if ((cx - ox) / 118) ** 2 + ((cy - oy - 92) / 128) ** 2 < 0.92:
                cv.ring(cx, cy, 20, 15, 5, (232, 196, 150), 15, 165)
    # face discs
    cv.ellipse(ox - 74, 448, 88, 92, (255, 240, 210), (250, 224, 186))
    cv.ellipse(ox + 74, 448, 88, 92, (255, 240, 210), (250, 224, 186))
    # cheek ruffles
    for sgn in (-1, 1):
        for i in range(5):
            a = math.radians(120 + i * 34) if sgn < 0 else math.radians(-30 + i * 34)
            cx = ox + sgn * 74 + 86 * math.cos(a)
            cy = 448 + 90 * math.sin(a)
            cv.ellipse(cx, cy, 17, 12, (188, 136, 88))
    # eyes: left half-shut (sleepy), right wide, both glancing at the mug
    for ex, lid in ((ox - 74, 0.62), (ox + 74, 0.10)):
        cv.ellipse(ex, 448, 46, 50, (255, 252, 246))
        cv.ellipse(ex + 10, 456, 32, 36, (246, 166, 60), (214, 116, 40))
        cv.ellipse(ex + 16, 462, 17, 20, (52, 34, 28))
        cv.ellipse(ex + 9, 450, 7, 9, (255, 255, 255))
        cv.ellipse(ex + 24, 474, 4, 5, (255, 255, 255))
        # eyelid covering the top `lid` fraction
        lid_y = 448 - 50 + 100 * lid
        pts = []
        for i in range(21):
            a = math.pi + math.pi * i / 20
            pts.append((ex + 47 * math.cos(a), 448 + 51 * math.sin(a)))
        pts += [(ex + 47, lid_y + 10), (ex + 20, lid_y - 4),
                (ex - 18, lid_y + 6), (ex - 47, lid_y - 2)]
        cv.polygon(pts, (164, 112, 72), (188, 136, 88))
        cv.polyline([(ex - 47, lid_y - 2), (ex - 18, lid_y + 6),
                     (ex + 20, lid_y - 4), (ex + 47, lid_y + 10)], 7, INK)
    # droopy brows, blush, beak, concentrating tongue
    cv.polyline([(ox - 126, 398), (ox - 92, 384), (ox - 52, 380), (ox - 22, 390)], 10, (104, 66, 42))
    cv.polyline([(ox + 24, 388), (ox + 58, 376), (ox + 96, 378), (ox + 126, 392)], 10, (104, 66, 42))
    cv.ellipse(ox - 126, 512, 30, 17, (248, 150, 140))
    cv.ellipse(ox + 126, 512, 30, 17, (248, 150, 140))
    cv.polygon([(ox - 26, 500), (ox + 26, 500), (ox + 6, 540), (ox - 10, 540)],
               (246, 150, 58), (232, 116, 44))
    cv.polyline([(ox - 34, 552), (ox - 6, 562), (ox + 30, 550)], 6, INK)
    cv.ellipse(ox + 38, 556, 14, 9, (244, 130, 150))
    # apron: teal, striped bib, pocket with pencil + thermometer
    cv.polygon([(ox - 118, 584), (ox + 118, 584), (ox + 142, 776), (ox - 142, 776)],
               (64, 150, 146), (92, 182, 172))
    for i in range(7):
        x = ox - 108 + i * 36
        cv.line(x, 592, x + (i - 3) * 7, 770, 9, (255, 240, 205))
    cv.line(ox - 118, 584, ox + 118, 584, 10, (44, 116, 112))
    cv.polyline([(ox - 92, 584), (ox - 70, 516)], 13, (64, 150, 146))
    cv.polyline([(ox + 92, 584), (ox + 70, 516)], 13, (64, 150, 146))
    cv.rrect(ox - 52, 676, 104, 72, 10, (255, 240, 205))
    cv.rrect(ox - 52, 676, 104, 20, 8, (226, 92, 92))
    cv.line(ox + 30, 682, ox + 44, 636, 9, (246, 178, 82))   # pencil
    cv.polygon([(ox + 44, 636), (ox + 36, 650), (ox + 52, 652)], INK)
    cv.line(ox - 34, 684, ox - 44, 642, 9, (220, 228, 234))  # thermometer
    cv.ellipse(ox - 46, 636, 9, 9, (226, 92, 92))
    # name tag
    cv.rrect(ox + 62, 606, 74, 34, 7, CREAM)
    text(cv, ox + 74, 614, "OWL", 3, INK)
    # left wing drooping with a towel; right wing reaching to the pitcher
    cv.polygon([(ox - 168, 540), (ox - 238, 660), (ox - 196, 756), (ox - 128, 664)],
               (132, 88, 56), (172, 120, 76))
    for i in range(4):
        cv.line(ox - 196 + i * 8, 600 + i * 34, ox - 160 + i * 6, 640 + i * 34, 6,
                (104, 66, 42))
    cv.polygon([(ox - 222, 668), (ox - 168, 656), (ox - 158, 756), (ox - 210, 768)],
               (250, 246, 236))
    for i in range(3):
        cv.line(ox - 214 + i * 16, 672, ox - 204 + i * 16, 758, 5, (226, 92, 92))
    for i in range(4):
        cv.line(ox - 218, 690 + i * 20, ox - 164, 682 + i * 20, 5, (132, 190, 180))
    cv.polygon([(ox + 150, 560), (ox + 268, 486), (ox + 300, 526), (ox + 176, 632)],
               (132, 88, 56), (172, 120, 76))
    for i in range(4):
        cv.line(ox + 196 + i * 26, 560 - i * 18, ox + 214 + i * 24, 596 - i * 16, 6,
                (104, 66, 42))
    # Zzz drifting up-left
    cv.ellipse(118, 238, 86, 74, (255, 250, 238))
    cv.ellipse(178, 296, 26, 20, (255, 250, 238))
    cv.ellipse(212, 326, 14, 11, (255, 250, 238))
    for zx, zy, s in ((150, 262, 5), (112, 222, 7), (66, 176, 9)):
        text(cv, zx, zy, "Z", s, (96, 120, 190))

    # ================= PITCHER + MILK STREAM =================
    # steel pitcher, tilted, spout toward the mug
    cv.polygon([(586, 428), (676, 462), (652, 566), (566, 548)], (172, 190, 202),
               (128, 148, 164))
    cv.polygon([(586, 428), (676, 462), (668, 492), (580, 462)], (232, 240, 246))
    cv.polygon([(676, 462), (716, 486), (676, 500)], (176, 192, 204))  # spout
    cv.ring(576, 492, 34, 44, 13, (140, 158, 172), 70, 300)           # handle
    cv.line(600, 470, 592, 540, 8, (255, 255, 255))
    cv.line(626, 478, 620, 548, 6, (226, 236, 242))
    cv.ellipse(630, 452, 44, 13, (255, 252, 244))                     # milk surface
    for fy in (470, 496, 522):  # wing-tip feather lines over the handle
        cv.line(538, fy, 574, fy + 8, 7, (104, 66, 42))
    # wobbly milk stream into the mug
    stream = []
    for i in range(25):
        t = i / 24
        stream.append((706 + 26 * t + 9 * math.sin(t * 9), 492 + 196 * t))
    cv.polyline(stream, 19, (214, 168, 116))
    cv.polyline(stream, 13, (255, 252, 244))
    cv.polyline([(x - 3, y) for x, y in stream], 5, (255, 255, 255))
    for dx, dy, r in ((700, 540, 7), (726, 596, 6), (712, 648, 8), (742, 676, 6)):
        cv.ellipse(dx, dy, r, r + 4, (255, 252, 244))

    # ================= THE MUG + CROOKED HEART =================
    mx, my = 738, 700  # coffee surface centre
    cv.ellipse(mx, 948, 244, 32, (150, 96, 64))
    cv.ellipse(mx, 940, 246, 36, (250, 246, 236))       # saucer
    cv.ellipse(mx, 934, 200, 28, (226, 220, 205))
    cv.ring(mx + 196, 812, 74, 92, 34, (214, 84, 78), -72, 72)  # handle
    cv.polygon([(mx - 204, my), (mx + 204, my), (mx + 172, 928), (mx - 172, 928)],
               (226, 92, 92), (198, 66, 66))
    for row in range(3):
        for col in range(6):
            cx = mx - 150 + col * 60 + (row % 2) * 28
            cy = 772 + row * 58
            if abs(cx - mx) < 178 - row * 12:
                cv.ellipse(cx, cy, 15, 15, (255, 240, 205))
                cv.ellipse(cx, cy, 7, 7, (246, 178, 82))
    cv.line(mx - 178, 724, mx - 152, 906, 10, (255, 170, 150))
    # coffee surface
    cv.ellipse(mx, my, 208, 76, (122, 72, 44))
    cv.ellipse(mx, my, 192, 67, (150, 92, 54), (116, 66, 40))
    for i in range(14):  # crema bubbles around the rim
        a = i / 14 * 2 * math.pi
        cv.ellipse(mx + 172 * math.cos(a), my + 56 * math.sin(a),
                   9 + (i % 3) * 3, 5 + (i % 2) * 2, (196, 138, 88))
    # THE crooked heart: one huge lobe, one tiny lobe, tip bent sideways
    heart = []
    for i in range(121):
        t = i / 120 * 2 * math.pi
        hx = 16 * math.sin(t) ** 3
        hy = (13 * math.cos(t) - 5 * math.cos(2 * t)
              - 2 * math.cos(3 * t) - math.cos(4 * t))
        # lopsided: stretch the left lobe, squash the right, bend the tip
        sx = 6.6 if hx < 0 else 3.9
        bend = max(0.0, (-hy - 2) / 15) ** 2 * 46
        heart.append((mx - 14 + hx * sx + bend, my + 2 - hy * 3.9))
    cv.polygon([(x + 5, y + 6) for x, y in heart], (214, 168, 116))
    cv.polygon(heart, (255, 248, 230), (248, 232, 198))
    cv.polyline(heart + [heart[0]], 6, (214, 168, 116))
    cv.ellipse(mx - 78, my - 34, 24, 11, (255, 255, 255))  # shine on big lobe
    cv.ellipse(mx + 128, my + 30, 17, 8, (255, 248, 230))  # escaped foam blob
    cv.ellipse(mx + 152, my + 42, 9, 5, (255, 248, 230))
    # steam curls with a tiny heart puff
    for sx, phase in ((mx - 92, 0.0), (mx + 74, 2.1), (mx + 156, 4.0)):
        pts = [(sx + 18 * math.sin(phase + i / 4.2), my - 84 - i * 12)
               for i in range(8)]
        cv.polyline(pts, 8, (216, 232, 240))
    # spill puddle + drip on the counter
    cv.ellipse(mx - 196, 952, 74, 16, (255, 248, 230))
    cv.ellipse(mx - 140, 966, 34, 10, (255, 248, 230))

    # --- exactly 72 coffee beans scattered on the counter ---
    placed = 0
    while placed < BEANS:
        if placed < 36:      # spilled across the counter top, left of the mug
            bx = rng.randrange(24, 528); by = rng.randrange(744, 800)
        else:                # the rest spilled around the saucer
            bx = rng.randrange(442, 1004); by = rng.randrange(936, 1002)
            if 560 < bx < 920 and by < 946:
                continue     # not on the mug body
        ang = rng.uniform(0, math.pi)
        col = rng.choice([(110, 66, 40), (132, 80, 48), (92, 54, 34), (150, 96, 56)])
        cv.ellipse(bx, by, 13, 9, col)
        cv.line(bx - 10 * math.cos(ang), by - 6 * math.sin(ang),
                bx + 10 * math.cos(ang), by + 6 * math.sin(ang), 4, (70, 42, 28))
        placed += 1

    # wooden sign: the gag, labelled
    cv.rrect(44, 848, 368, 104, 14, (140, 90, 56))
    cv.rrect(58, 862, 340, 76, 10, (255, 240, 205))
    text(cv, 84, 884, "FIRST LATTE!", 6, (178, 70, 60))
    for nx, ny in ((70, 874), (386, 874), (70, 926), (386, 926)):
        cv.ellipse(nx, ny, 6, 6, (96, 62, 42))
    # sparkles of effort around the heart
    for sx, sy in ((500, 640), (540, 716), (958, 620), (930, 700), (664, 596)):
        cv.polyline([(sx, sy - 20), (sx, sy + 20)], 7, (255, 205, 92))
        cv.polyline([(sx - 20, sy), (sx + 20, sy)], 7, (255, 205, 92))
        cv.ellipse(sx, sy, 7, 7, (255, 240, 205))
    return cv


def finish(cv):
    """Box-downsample SS->1, then add smooth watercolour washes (many
    unique colours, still compressible) and a soft warm vignette."""
    src, sw = cv.px, cv.w
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i00 = ((2 * y) * sw + 2 * x) * 3
            i01 = i00 + 3
            i10 = i00 + sw * 3
            i11 = i10 + 3
            o = (y * W + x) * 3
            # smooth washes: low-frequency per-channel offsets, step-quantised
            wr = int(7 * math.sin(x / 41.0) + 5 * math.sin((x + y) / 67.0))
            wg = int(7 * math.sin(y / 47.0 + 1.7) + 6 * math.cos(x / 59.0))
            wb = int(7 * math.cos((x - y) / 53.0) + 4 * math.sin(y / 31.0))
            # 8px mottling cells for extra colour variety at thumbnail size
            hsh = ((x >> 3) * 73856093) ^ ((y >> 3) * 19349663)
            mottle = ((hsh >> 8) % 3 - 1) * 3
            vig = -int(26 * (((x - 512) / 720) ** 2 + ((y - 512) / 720) ** 2))
            for c, wash in enumerate((wr, wg, wb)):
                v = (src[i00 + c] + src[i01 + c] + src[i10 + c] + src[i11 + c]) // 4
                out[o + c] = max(0, min(255, v + wash + mottle + vig))
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = "/output" if os.path.isdir("/output") else "."
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, finish(draw()))
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
