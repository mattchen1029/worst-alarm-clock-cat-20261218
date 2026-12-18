#!/usr/bin/env python3
"""World's worst alarm clock vs. an impossibly sleepy orange cat.

Pure-stdlib raster illustration: shapes are drawn into an RGB buffer with
anti-aliased edges and encoded as a 1024x1024 PNG. No text anywhere.
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)
INK = (74, 42, 32)


def _blend(x, y, color, a):
    if a <= 0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    i = (y * W + x) * 3
    if a >= 1:
        buf[i], buf[i + 1], buf[i + 2] = color
    else:
        buf[i] = int(buf[i] * (1 - a) + color[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + color[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + color[2] * a)


def gradient(top, bottom, y0=0, y1=H):
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0 - 1)
        c = bytes(int(top[k] * (1 - t) + bottom[k] * t) for k in range(3))
        row = c * W
        buf[y * W * 3:(y + 1) * W * 3] = row


def rect(x0, y0, x1, y1, color):
    x0, y0 = max(0, int(x0)), max(0, int(y0))
    x1, y1 = min(W, int(x1)), min(H, int(y1))
    seg = bytes(color) * (x1 - x0)
    for y in range(y0, y1):
        i = (y * W + x0) * 3
        buf[i:i + len(seg)] = seg


def ellipse(cx, cy, rx, ry, color, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.hypot(rx, ry) + 2
    for y in range(max(0, int(cy - ext)), min(H, int(cy + ext) + 1)):
        for x in range(max(0, int(cx - ext)), min(W, int(cx + ext) + 1)):
            dx, dy = x - cx, y - cy
            u = (dx * cr + dy * sr) / rx
            v = (-dx * sr + dy * cr) / ry
            d = math.sqrt(u * u + v * v)
            # convert normalised distance to approx pixels for the AA band
            a = min(1.0, max(0.0, (1.0 - d) * min(rx, ry) / 1.6 + 0.5))
            if a:
                _blend(x, y, color, a)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def capsule(x1, y1, x2, y2, width, color):
    r = width / 2.0
    vx, vy = x2 - x1, y2 - y1
    length2 = vx * vx + vy * vy or 1.0
    for y in range(max(0, int(min(y1, y2) - r - 2)), min(H, int(max(y1, y2) + r) + 3)):
        for x in range(max(0, int(min(x1, x2) - r - 2)), min(W, int(max(x1, x2) + r) + 3)):
            t = max(0.0, min(1.0, ((x - x1) * vx + (y - y1) * vy) / length2))
            d = math.hypot(x - (x1 + t * vx), y - (y1 + t * vy))
            a = min(1.0, max(0.0, (r - d) / 1.6 + 0.5))
            if a:
                _blend(x, y, color, a)


def poly(points, color):
    ys = [p[1] for p in points]
    n = len(points)
    for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        nodes = []
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) / (y2 - y1) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            rect(nodes[i], y, nodes[i + 1] + 1, y + 1, color)


def poly_outlined(points, color, width=9):
    poly(points, color)
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        capsule(x1, y1, x2, y2, width, INK)


def arc(cx, cy, r, a0, a1, width, color, ry=None):
    ry = r if ry is None else ry
    steps = max(8, int(abs(a1 - a0) * max(r, ry) / 6))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + ry * math.sin(a))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], width, color)
        prev = p


def rrect(cx, cy, w, h, r, color):
    rect(cx - w / 2 + r, cy - h / 2, cx + w / 2 - r, cy + h / 2, color)
    rect(cx - w / 2, cy - h / 2 + r, cx + w / 2, cy + h / 2 - r, color)
    for sx in (-1, 1):
        for sy in (-1, 1):
            circle(cx + sx * (w / 2 - r), cy + sy * (h / 2 - r), r, color)


def drop(cx, cy, s, color, rot=0.0):
    ellipse(cx, cy + s * 0.35, s * 0.62, s * 0.75, color, rot)
    poly([(cx - s * 0.55, cy + s * 0.25), (cx + s * 0.55, cy + s * 0.25),
          (cx, cy - s * 1.15)], color)
    circle(cx - s * 0.2, cy + s * 0.35, s * 0.16, (255, 255, 255))


def draw():
    # ---- room: warm dawn wall, floor, rising sun in an arched window ----
    gradient((255, 214, 150), (255, 178, 128), 0, 770)
    gradient((176, 96, 70), (140, 70, 54), 770, H)
    for x in range(-80, W, 170):  # floor boards
        capsule(x, 1024, x + 90, 770, 5, (120, 58, 44))
    # simple rectangular dawn window behind the clock, sun already up
    rrect(238, 252, 400, 392, 26, INK)
    rrect(238, 252, 384, 376, 20, (255, 240, 205))
    circle(150, 176, 62, (255, 196, 64))           # sun
    circle(150, 176, 50, (255, 214, 92))
    for deg in range(0, 360, 45):                  # sun rays
        a = math.radians(deg)
        capsule(150 + 74 * math.cos(a), 176 + 74 * math.sin(a),
                150 + 96 * math.cos(a), 176 + 96 * math.sin(a), 9, (255, 180, 70))
    capsule(238, 66, 238, 438, 10, (214, 150, 96))  # window cross
    capsule(48, 252, 428, 252, 10, (214, 150, 96))

    # ---- rug the cat owns ----
    ellipse(690, 862, 345, 128, INK)
    ellipse(690, 856, 338, 122, (38, 139, 143))
    ellipse(690, 856, 272, 92, (52, 160, 162))
    ellipse(690, 856, 205, 64, (38, 139, 143))
    for i in range(14):  # rug dots
        a = i / 14 * math.tau
        circle(690 + 300 * math.cos(a), 856 + 104 * math.sin(a), 9, (255, 214, 120))

    # ================= THE CAT (blissfully asleep) =================
    ORANGE, DARK_OR, CREAM = (246, 150, 52), (214, 106, 28), (255, 232, 196)
    # tail curling around the front, striped
    arc(700, 760, 285, math.radians(8), math.radians(168), 58, INK, ry=150)
    arc(700, 760, 285, math.radians(8), math.radians(168), 44, ORANGE, ry=150)
    for deg in (35, 62, 90, 118, 145):
        a = math.radians(deg)
        x, y = 700 + 285 * math.cos(a), 760 + 150 * math.sin(a)
        capsule(x - 14, y - 18, x + 14, y + 18, 13, DARK_OR)
    # body loaf
    ellipse(715, 705, 292, 196, INK)
    ellipse(715, 700, 283, 188, ORANGE)
    ellipse(725, 772, 205, 108, CREAM)             # belly
    for i, deg in enumerate((-38, -14, 12, 38)):   # back stripes
        a = math.radians(deg - 90)
        x, y = 760 + 215 * math.cos(a), 700 + 150 * math.sin(a)
        capsule(x, y, x + 26, y + 52, 17, DARK_OR)
    # blanket tucked over the lower body, dotted (kept low so the cat reads)
    ellipse(810, 828, 196, 84, INK)
    ellipse(810, 823, 188, 78, (96, 92, 178))
    for dx, dy in ((-120, -18), (-40, 22), (45, -26), (120, 12), (-80, 44), (30, 46), (140, -38)):
        circle(810 + dx, 823 + dy, 12, (255, 214, 120))
    capsule(632, 778, 988, 778, 10, (74, 70, 150))
    # head resting toward the clock
    poly_outlined([(478, 470), (452, 348), (566, 408)], ORANGE)   # left ear
    poly_outlined([(640, 408), (724, 322), (736, 462)], ORANGE)   # right ear
    poly([(486, 446), (472, 378), (536, 414)], (255, 170, 170))
    poly([(654, 414), (708, 358), (714, 440)], (255, 170, 170))
    circle(598, 548, 158, INK)
    circle(598, 543, 150, ORANGE)
    for dx in (-52, 0, 52):                        # forehead stripes
        capsule(598 + dx, 402, 598 + dx, 448, 15, DARK_OR)
    ellipse(598, 622, 92, 62, CREAM)               # muzzle
    ellipse(535, 590, 34, 22, (255, 176, 150))     # blush
    ellipse(662, 590, 34, 22, (255, 176, 150))
    # closed, contented eyes (downward curves)
    arc(532, 528, 34, math.radians(15), math.radians(165), 11, INK, ry=24)
    arc(664, 528, 34, math.radians(15), math.radians(165), 11, INK, ry=24)
    poly([(582, 596), (614, 596), (598, 614)], (238, 110, 130))  # nose
    arc(580, 612, 20, math.radians(10), math.radians(150), 8, INK, ry=15)
    arc(616, 612, 20, math.radians(30), math.radians(170), 8, INK, ry=15)
    for sx, sy, ex, ey in ((500, 600, 408, 582), (500, 626, 412, 634),
                           (696, 600, 788, 582), (696, 626, 784, 634)):
        capsule(sx, sy, ex, ey, 6, (255, 250, 240))
    # one paw pressed over its far ear: blocking the noise, still asleep.
    # Kept outside the face silhouette so the blissful expression stays clear.
    capsule(800, 690, 838, 586, 62, INK)           # bent elbow, out to the side
    capsule(800, 690, 838, 586, 48, ORANGE)
    capsule(838, 586, 748, 486, 62, INK)
    capsule(838, 586, 748, 486, 48, ORANGE)
    ellipse(738, 452, 54, 66, INK, rot=0.35)
    ellipse(738, 452, 46, 58, ORANGE, rot=0.35)
    for dy in (-30, 0, 30):
        capsule(716, 452 + dy, 742, 452 + dy, 8, DARK_OR)
    # front paw stretched out, toe beans up
    ellipse(492, 828, 96, 50, INK, rot=-0.15)
    ellipse(492, 823, 88, 43, ORANGE, rot=-0.15)
    for dx in (-44, -15, 15, 44):
        ellipse(492 + dx, 812, 13, 17, (255, 170, 170))
    # sleep bubbles drifting from the nose (no letters, just bubbles)
    for cx, cy, r in ((806, 486, 24), (862, 404, 36), (928, 300, 50)):
        circle(cx, cy, r, (196, 228, 255))
        circle(cx - r * 0.35, cy - r * 0.35, r * 0.28, (255, 255, 255))
        arc(cx, cy, r - 3, 0, math.tau, 5, (130, 180, 230))

    # ================= THE CLOCK (trying everything) =================
    RED, GOLD = (216, 54, 54), (250, 190, 60)
    # legs: one planted, one slipping out from under it
    capsule(205, 700, 185, 812, 26, INK)
    capsule(330, 700, 408, 776, 26, INK)
    ellipse(168, 826, 52, 24, INK)
    ellipse(426, 786, 54, 24, INK, rot=0.35)
    ellipse(168, 820, 46, 19, (60, 60, 90))
    ellipse(426, 780, 48, 19, (60, 60, 90), rot=0.35)
    # bells, hammer mid-ring
    ellipse(128, 330, 86, 58, INK, rot=-0.6)
    ellipse(128, 330, 78, 51, GOLD, rot=-0.6)
    ellipse(392, 318, 86, 58, INK, rot=0.6)
    ellipse(392, 318, 78, 51, GOLD, rot=0.6)
    capsule(260, 392, 260, 322, 16, INK)
    circle(260, 306, 26, INK)
    circle(260, 306, 20, RED)
    for r in (52, 88, 124):  # ringing arcs off both bells
        arc(110, 300, r, math.radians(150), math.radians(235), 10, (120, 70, 40))
        arc(414, 288, r, math.radians(-55), math.radians(30), 10, (120, 70, 40))
    # body leaning toward the cat
    circle(262, 548, 184, INK)
    circle(262, 548, 175, RED)
    circle(262, 548, 148, (255, 248, 230))
    for i in range(12):  # tick marks only -- no numerals, no text
        a = i / 12 * math.tau
        big = i % 3 == 0
        r1 = 118 if big else 128
        capsule(262 + r1 * math.cos(a), 548 + r1 * math.sin(a),
                262 + 140 * math.cos(a), 548 + 140 * math.sin(a),
                11 if big else 6, INK)
    # drooping, exhausted hands, kept clear of the shouting mouth
    capsule(262, 548, 176, 600, 15, INK)
    capsule(262, 548, 348, 612, 11, INK)
    # squeezed-shut shouting face on the dial, brows straining upward
    capsule(188, 462, 236, 478, 11, INK)
    capsule(336, 462, 288, 478, 11, INK)
    capsule(196, 486, 232, 510, 12, INK)
    capsule(196, 510, 232, 486, 12, INK)
    capsule(292, 486, 328, 510, 12, INK)
    capsule(292, 510, 328, 486, 12, INK)
    ellipse(262, 592, 34, 44, INK)                 # open shouting mouth
    ellipse(262, 592, 27, 37, (120, 30, 40))
    ellipse(262, 614, 18, 14, (240, 120, 130))     # tongue
    ellipse(180, 556, 26, 17, (255, 160, 150))
    ellipse(344, 556, 26, 17, (255, 160, 150))
    circle(262, 548, 13, GOLD)
    # sweat flying off in every direction
    for cx, cy, s in ((92, 470, 26), (66, 580, 21), (438, 452, 24),
                      (452, 566, 19), (150, 252, 20), (382, 238, 22)):
        drop(cx, cy, s, (110, 190, 245))
    # left arm banging a cymbal with a drumstick
    capsule(110, 600, 52, 690, 30, INK)
    capsule(110, 600, 52, 690, 20, RED)
    circle(46, 700, 30, INK)
    circle(46, 700, 24, (255, 248, 230))
    ellipse(96, 762, 74, 26, INK, rot=0.25)
    ellipse(96, 758, 68, 21, GOLD, rot=0.25)
    capsule(46, 700, 92, 748, 10, (160, 105, 60))
    circle(92, 748, 13, (255, 248, 230))
    # right arm thrusting a megaphone at the cat's near ear, held high so
    # the cat's sleeping face underneath stays fully visible
    capsule(416, 520, 462, 430, 32, INK)
    capsule(416, 520, 462, 430, 22, RED)
    poly_outlined([(448, 392), (448, 472), (566, 518), (566, 346)], (255, 248, 230))
    poly([(518, 362), (518, 502), (566, 518), (566, 346)], RED)
    ellipse(566, 432, 17, 86, INK)
    ellipse(566, 432, 11, 77, (90, 30, 36))
    capsule(470, 472, 470, 514, 15, INK)           # megaphone handle
    for r in (30, 56, 82):  # sound blasts that accomplish nothing
        arc(582, 432, r, math.radians(-40), math.radians(40), 10, (216, 54, 54))
    # spent props on the floor: tipped bucket, puddle, lone feather
    ellipse(300, 940, 130, 30, (120, 190, 235))
    ellipse(300, 934, 104, 22, (160, 215, 250))
    poly_outlined([(176, 872), (268, 872), (248, 952), (196, 952)], (70, 130, 200))
    arc(222, 872, 46, math.radians(180), math.radians(360), 9, INK, ry=34)
    capsule(120, 966, 196, 928, 7, (255, 250, 240))
    ellipse(128, 962, 44, 17, (255, 250, 240), rot=-0.45)


def save(path):
    raw = b"".join(b"\x00" + bytes(buf[y * W * 3:(y + 1) * W * 3]) for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


if __name__ == "__main__":
    draw()
    try:
        save("/output/entry.png")
    except OSError:
        save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "entry.png"))
