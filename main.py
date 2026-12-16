# SPDX-License-Identifier: MIT
"""The Tideglass Conservatory — an imagined floating city above a sea of clouds.

Pure-stdlib procedural painting: value-noise skies, soft-edged shapes,
layered atmosphere. Writes a 1024x1024 PNG to /output/entry.png
(or $MAKEFUN_OUTPUT_DIR/entry.png).
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
rng = random.Random(20261216)
buf = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def blend(x, y, col, a):
    if a <= 0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if a > 1:
        a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    buf[i] = clamp(buf[i] * ia + col[0] * a)
    buf[i + 1] = clamp(buf[i + 1] * ia + col[1] * a)
    buf[i + 2] = clamp(buf[i + 2] * ia + col[2] * a)


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return (lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t))


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ---- value noise -----------------------------------------------------------
class Noise:
    def __init__(self, cells, seed):
        r = random.Random(seed)
        self.n = cells
        self.g = [r.random() for _ in range((cells + 1) * (cells + 1))]

    def at(self, x, y):
        n = self.n
        xi = int(x) % n
        yi = int(y) % n
        xf = x - int(x)
        yf = y - int(y)
        u = xf * xf * (3 - 2 * xf)
        v = yf * yf * (3 - 2 * yf)
        g = self.g
        a = g[yi * (n + 1) + xi]
        b = g[yi * (n + 1) + xi + 1]
        c = g[(yi + 1) * (n + 1) + xi]
        d = g[(yi + 1) * (n + 1) + xi + 1]
        return lerp(lerp(a, b, u), lerp(c, d, u), v)


N1 = Noise(16, 11)
N2 = Noise(32, 23)
N3 = Noise(64, 37)
N4 = Noise(8, 53)


def fbm(x, y):
    return (0.45 * N4.at(x * 0.5, y * 0.5) + 0.3 * N1.at(x, y)
            + 0.17 * N2.at(x * 2, y * 2) + 0.08 * N3.at(x * 4, y * 4))


# ---- shapes ----------------------------------------------------------------
def ellipse(cx, cy, rx, ry, col, alpha=1.0, soft=2.0, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)
    R = max(rx, ry) + soft + 2
    x0, x1 = max(0, int(cx - R)), min(W - 1, int(cx + R))
    y0, y1 = max(0, int(cy - R)), min(H - 1, int(cy + R))
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = (dx * cr + dy * sr) / rx
            v = (-dx * sr + dy * cr) / ry
            d = math.sqrt(u * u + v * v)
            a = alpha * smooth((1.0 - d) * min(rx, ry) / soft + 0.5)
            if a > 0.003:
                blend(x, y, col, a)


def circle(cx, cy, r, col, alpha=1.0, soft=2.0):
    ellipse(cx, cy, r, r, col, alpha, soft)


def glow(cx, cy, r, col, alpha):
    x0, x1 = max(0, int(cx - r)), min(W - 1, int(cx + r))
    y0, y1 = max(0, int(cy - r)), min(H - 1, int(cy + r))
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            d = math.hypot(x - cx, dy) / r
            if d < 1:
                blend(x, y, col, alpha * (1 - d) ** 2)


def polygon(pts, col, alpha=1.0):
    ys = [p[1] for p in pts]
    y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            for x in range(max(0, int(xs[i])), min(W - 1, int(xs[i + 1])) + 1):
                blend(x, y, col, alpha)


def line(x1, y1, x2, y2, col, width=2.0, alpha=1.0):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * 1.5))
    r = width / 2
    for s in range(steps + 1):
        t = s / steps
        circle(lerp(x1, x2, t), lerp(y1, y2, t), r, col, alpha, soft=1.2)


def curve(pts, col, width=2.0, alpha=1.0):
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], col, width, alpha)


def rect(x0, y0, x1, y1, col, alpha=1.0):
    for y in range(max(0, int(y0)), min(H - 1, int(y1)) + 1):
        for x in range(max(0, int(x0)), min(W - 1, int(x1)) + 1):
            blend(x, y, col, alpha)


# ---- sky -------------------------------------------------------------------
STOPS = [(0.0, (16, 14, 52)), (0.28, (52, 38, 102)), (0.5, (116, 66, 132)),
         (0.66, (196, 96, 128)), (0.78, (246, 150, 118)), (0.9, (252, 196, 140)),
         (1.0, (250, 214, 168))]


def sky_col(t):
    for i in range(len(STOPS) - 1):
        t0, c0 = STOPS[i]
        t1, c1 = STOPS[i + 1]
        if t0 <= t <= t1:
            return mix(c0, c1, (t - t0) / (t1 - t0))
    return STOPS[-1][1]


def paint_sky():
    for y in range(H):
        t = y / H
        base = sky_col(t)
        for x in range(W):
            n = fbm(x / 170.0, y / 170.0)
            m = fbm(x / 90.0 + 7.3, y / 90.0 + 2.1)
            # nebula wisps, stronger up top; warm haze near horizon
            neb = max(0.0, n - 0.52) * 1.6 * (1 - t * 0.75)
            col = mix(base, (88, 120, 205), neb * 0.55)
            col = mix(col, (255, 170, 150), max(0.0, m - 0.58) * 0.9 * t)
            glowd = math.hypot(x - 512, y - 700) / 720.0
            col = mix(col, (255, 214, 160), max(0.0, 1 - glowd) ** 2 * 0.35)
            i = (y * W + x) * 3
            buf[i], buf[i + 1], buf[i + 2] = clamp(col[0]), clamp(col[1]), clamp(col[2])
    # stars, fading toward horizon
    for _ in range(900):
        x = rng.uniform(0, W)
        y = rng.uniform(0, 640)
        a = rng.uniform(0.25, 1.0) * (1 - y / 760)
        r = rng.choice([0.7, 0.9, 1.2, 1.7])
        circle(x, y, r, (255, 246, 225), a, soft=1.0)
        if r > 1.5:
            line(x - 6, y, x + 6, y, (255, 240, 210), 1.0, a * 0.35)
            line(x, y - 6, x, y + 6, (255, 240, 210), 1.0, a * 0.35)


def paint_planet():
    # aurora ribbons sweeping the upper sky
    for band, (col, base_y, amp, alpha) in enumerate([
            ((110, 235, 205), 120, 42, 0.07), ((170, 140, 255), 168, 52, 0.06),
            ((255, 160, 200), 84, 34, 0.05)]):
        for x in range(0, W, 4):
            yc = base_y + math.sin(x / 210.0 + band * 1.7) * amp + x * 0.05
            for dy in range(-40, 41, 5):
                a = alpha * math.exp(-(dy / 30.0) ** 2) * (0.6 + 0.4 * math.sin(x / 37.0 + band))
                ellipse(x, yc + dy, 7, 5, col, a, soft=5)
    cx, cy, r = 758, 188, 108
    glow(cx, cy, 260, (190, 170, 255), 0.20)
    # ring behind
    for k in range(26):
        rr = 1.45 + k * 0.022
        a = 0.30 * (1 - k / 30) * (0.6 + 0.4 * math.sin(k * 1.7))
        ellipse(cx, cy, r * rr, r * rr * 0.30, (232, 205, 235), a * 0.55, soft=3, rot=-0.32)
    # body with banding + terminator shading, pixel loop
    for y in range(int(cy - r), int(cy + r) + 1):
        for x in range(int(cx - r), int(cx + r) + 1):
            dx, dy = (x - cx) / r, (y - cy) / r
            d2 = dx * dx + dy * dy
            if d2 > 1:
                continue
            band = 0.5 + 0.5 * math.sin(dy * 11 + fbm(x / 70.0, y / 70.0) * 4.2)
            col = mix((168, 138, 218), (252, 224, 200), band)
            col = mix(col, (240, 160, 180), max(0.0, band - 0.78) * 1.4)
            col = mix(col, (150, 140, 210), max(0.0, dy) * 0.35)
            light = 0.45 + 0.55 * max(0.0, (-dx * 0.6 - dy * 0.55 + 0.75))
            col = (col[0] * light + 28, col[1] * light + 22, col[2] * light + 34)
            edge = smooth((1 - math.sqrt(d2)) * r / 2.5 + 0.5)
            blend(x, y, col, edge)
    # ring front arc (lower half, drawn over body)
    for k in range(26):
        rr = 1.45 + k * 0.022
        a = 0.34 * (1 - k / 30) * (0.6 + 0.4 * math.sin(k * 1.7))
        for s in range(241):
            th = math.pi * (0.04 + 0.92 * s / 240)
            ex, ey = math.cos(th) * r * rr, math.sin(th) * r * rr * 0.30
            rot = -0.32
            px = cx + ex * math.cos(rot) - ey * math.sin(rot)
            py = cy + ex * math.sin(rot) + ey * math.cos(rot)
            circle(px, py, 3.4, (240, 216, 238), a * 0.55, soft=3.0)
    # small moon
    glow(168, 150, 90, (200, 210, 255), 0.18)
    circle(168, 150, 34, (226, 228, 244), 1, soft=2)
    circle(156, 140, 7, (196, 198, 220), 0.7, soft=3)
    circle(180, 162, 5, (196, 198, 220), 0.6, soft=3)
    circle(184, 138, 4, (200, 202, 224), 0.6, soft=3)
    ellipse(190, 150, 26, 33, (70, 60, 120), 0.38, soft=14)


# ---- islands & city --------------------------------------------------------
ROCK_D = (58, 44, 82)
ROCK_L = (128, 92, 118)
CREAM = (250, 232, 204)
GOLD = (232, 176, 92)
TEAL = (64, 168, 166)
PINK = (244, 150, 170)


def island(cx, top_y, half_w, depth, tone=1.0, seed=1):
    """Floating island: grassy plateau + inverted rocky cone with strata."""
    r = random.Random(seed)
    # cone silhouette with jagged sides
    pts = []
    steps = 14
    for s in range(steps + 1):
        t = s / steps
        wdt = half_w * (1 - t) ** 0.82 * (1 + 0.10 * math.sin(t * 9 + seed))
        pts.append((cx - wdt + r.uniform(-6, 6) * (1 - t), top_y + depth * t))
    pts.append((cx + r.uniform(-8, 8), top_y + depth + 14))
    for s in range(steps, -1, -1):
        t = s / steps
        wdt = half_w * (1 - t) ** 0.82 * (1 + 0.10 * math.cos(t * 8 + seed))
        pts.append((cx + wdt + r.uniform(-6, 6) * (1 - t), top_y + depth * t))
    dark = tuple(c * tone for c in ROCK_D)
    light = tuple(c * tone for c in ROCK_L)
    polygon(pts, dark, 1.0)
    # strata + lit facets + texture inside cone (scan rows)
    for y in range(int(top_y), int(top_y + depth) + 1):
        t = (y - top_y) / depth
        wdt = half_w * (1 - t) ** 0.82
        for x in range(int(cx - wdt), int(cx + wdt) + 1):
            if not (0 <= x < W):
                continue
            side = (x - cx) / max(1.0, wdt)          # -1..1, sun from left-below
            n = fbm(x / 55.0 + seed * 3, y / 55.0)
            strata = 0.5 + 0.5 * math.sin(y / 13.0 + n * 4)
            col = mix(dark, light, 0.12 + 0.62 * strata)
            facet = fbm(x / 34.0 + seed, y / 34.0)
            col = mix(col, (170, 128, 150), max(0.0, facet - 0.62) * 0.9)
            col = mix(col, (246, 178, 140), max(0.0, -side) * 0.34 * (1 - t))
            col = mix(col, (40, 30, 66), max(0.0, side) * 0.35)
            col = mix(col, (255, 205, 170), max(0.0, n - 0.68) * 0.7)
            blend(x, y, col, 0.92)
    # glowing crystal veins
    for _ in range(int(half_w / 26)):
        x = cx + r.uniform(-0.6, 0.6) * half_w
        y = top_y + r.uniform(0.15, 0.8) * depth
        ln = r.uniform(12, 30)
        line(x, y, x + r.uniform(-7, 7), y + ln, (150, 235, 220), 1.8, 0.38)
        glow(x, y + ln / 2, 13, (120, 235, 220), 0.14)
    # plateau: layered grass ellipse
    ellipse(cx, top_y, half_w, half_w * 0.115, tuple(c * tone for c in (46, 88, 78)), 1, soft=3)
    ellipse(cx, top_y - half_w * 0.035, half_w * 0.97, half_w * 0.10,
            tuple(c * tone for c in (78, 146, 112)), 1, soft=3)
    ellipse(cx - half_w * 0.25, top_y - half_w * 0.055, half_w * 0.62, half_w * 0.065,
            tuple(c * tone for c in (132, 200, 142)), 0.9, soft=6)
    # grass texture speckles + tiny flowers on the plateau
    rr = random.Random(seed * 31 + 7)
    for _ in range(int(half_w * 1.6)):
        gx = cx + rr.uniform(-0.94, 0.94) * half_w
        gy = top_y - half_w * 0.04 + rr.uniform(-0.5, 0.5) * half_w * 0.09 * (1 - abs(gx - cx) / half_w)
        c = rr.choice([(170, 225, 160), (255, 200, 215), (255, 236, 170), (120, 200, 150)])
        circle(gx, gy, rr.uniform(1.0, 2.2), tuple(v * tone for v in c), 0.8, soft=1.2)
    # rim light on plateau edge
    for s in range(81):
        th = math.pi * (0.55 + 0.9 * s / 80)
        px = cx + math.cos(th) * half_w * 0.99
        py = top_y + math.sin(th) * half_w * 0.11
        circle(px, py, 2.4, (255, 214, 160), 0.5, soft=2)


def waterfall(x, y0, y1, wdt=10):
    for y in range(int(y0), int(y1)):
        t = (y - y0) / (y1 - y0)
        sway = math.sin(y / 46.0) * 5 * t
        ww = wdt * (0.7 + 0.6 * t)
        for dx in range(-int(ww), int(ww) + 1):
            a = 0.5 * (1 - abs(dx) / ww) * (1 - t * 0.45)
            a *= 0.75 + 0.25 * math.sin(y / 7.0 + dx)
            blend(int(x + sway + dx), y, (196, 238, 248), a)
    glow(x, y1, 46, (220, 245, 250), 0.30)
    for _ in range(26):
        circle(x + rng.uniform(-30, 30), y1 + rng.uniform(-8, 16),
               rng.uniform(3, 9), (240, 250, 252), 0.35, soft=4)


def tree(x, y, s=1.0, hue=0):
    cols = [((46, 130, 110), (110, 205, 160)), ((196, 96, 128), (250, 170, 190)),
            ((70, 150, 150), (150, 225, 205)), ((150, 90, 160), (215, 165, 225))]
    dark, lite = cols[hue % len(cols)]
    line(x, y, x + 3 * s, y - 26 * s, (74, 48, 58), 4.5 * s, 1)
    line(x + 2 * s, y - 16 * s, x - 12 * s, y - 30 * s, (74, 48, 58), 2.6 * s, 1)
    line(x + 3 * s, y - 20 * s, x + 15 * s, y - 34 * s, (74, 48, 58), 2.6 * s, 1)
    r = random.Random(int(x * 7 + y))
    for _ in range(15):
        ang = r.uniform(0, 6.28)
        rad = r.uniform(0, 20) * s
        px = x + math.cos(ang) * rad * 1.25
        py = y - 40 * s + math.sin(ang) * rad * 0.72
        circle(px, py, r.uniform(8, 15) * s, dark, 0.92, soft=4)
    for _ in range(9):
        ang = r.uniform(3.4, 6.0)
        rad = r.uniform(4, 20) * s
        px = x + math.cos(ang) * rad * 1.25
        py = y - 44 * s + math.sin(ang) * rad * 0.72
        circle(px, py, r.uniform(5, 9) * s, lite, 0.85, soft=4)
    for _ in range(7):  # blossom / fruit sparkle
        circle(x + r.uniform(-24, 24) * s, y - r.uniform(26, 56) * s,
               1.8 * s, (255, 226, 170), 0.9, soft=1.2)


def tower(x, base_y, wdt, hgt, roof=(198, 84, 96), wall=CREAM):
    rect(x - wdt / 2, base_y - hgt, x + wdt / 2, base_y, wall, 1)
    rect(x + wdt * 0.18, base_y - hgt, x + wdt / 2, base_y, (196, 158, 140), 0.55)
    rect(x - wdt / 2, base_y - hgt, x - wdt / 2 + 3, base_y, (255, 246, 226), 0.8)
    # conical / onion roof
    polygon([(x - wdt * 0.68, base_y - hgt), (x + wdt * 0.68, base_y - hgt),
             (x, base_y - hgt - wdt * 1.15)], roof, 1)
    polygon([(x, base_y - hgt - wdt * 1.15), (x + wdt * 0.68, base_y - hgt),
             (x, base_y - hgt)], tuple(c * 0.72 for c in roof), 0.8)
    circle(x, base_y - hgt - wdt * 1.18, 3.2, GOLD, 1, soft=1.5)
    line(x, base_y - hgt - wdt * 1.18, x, base_y - hgt - wdt * 1.5, GOLD, 1.6, 1)
    polygon([(x, base_y - hgt - wdt * 1.5), (x + 13, base_y - hgt - wdt * 1.42),
             (x, base_y - hgt - wdt * 1.34)], (244, 140, 120), 1)
    # lit windows
    r = random.Random(int(x * 3 + base_y))
    rows = max(2, int(hgt / 26))
    for i in range(rows):
        wy = base_y - 16 - i * 24
        for wx in (x - wdt * 0.22, x + wdt * 0.22):
            if r.random() < 0.82:
                glow(wx, wy, 9, (255, 196, 110), 0.35)
                rect(wx - 2.6, wy - 5, wx + 2.6, wy + 5, (255, 214, 140), 1)
                ellipse(wx, wy - 5, 2.6, 2.6, (255, 214, 140), 1, soft=1)


def dome_building(cx, base_y, wdt, hgt, dome_col=TEAL):
    rect(cx - wdt / 2, base_y - hgt, cx + wdt / 2, base_y, CREAM, 1)
    rect(cx + wdt * 0.2, base_y - hgt, cx + wdt / 2, base_y, (198, 160, 142), 0.5)
    # colonnade arches
    n = max(3, int(wdt / 26))
    for i in range(n):
        ax = cx - wdt / 2 + (i + 0.5) * wdt / n
        rect(ax - 5, base_y - hgt * 0.62, ax + 5, base_y - 4, (120, 84, 96), 0.9)
        ellipse(ax, base_y - hgt * 0.62, 5, 6, (120, 84, 96), 0.9, soft=1.5)
        glow(ax, base_y - hgt * 0.4, 12, (255, 200, 120), 0.30)
        rect(ax - 3, base_y - hgt * 0.58, ax + 3, base_y - 8, (255, 216, 150), 0.95)
    rect(cx - wdt / 2 - 5, base_y - hgt - 7, cx + wdt / 2 + 5, base_y - hgt, GOLD, 1)
    # glass dome: half-ellipse with ribs + highlight
    drx, dry = wdt * 0.44, wdt * 0.40
    cy = base_y - hgt - 7
    for y in range(int(cy - dry), int(cy) + 1):
        for x in range(int(cx - drx), int(cx + drx) + 1):
            u, v = (x - cx) / drx, (y - cy) / dry
            if u * u + v * v <= 1:
                t = -v
                col = mix(dome_col, (190, 245, 235), t * 0.55)
                col = mix(col, (255, 220, 180), max(0.0, -u - 0.25) * 0.5)
                rib = abs(math.sin(math.atan2(u, max(0.05, t)) * 7))
                if rib < 0.10:
                    col = mix(col, GOLD, 0.75)
                blend(x, y, col, 0.97)
    ellipse(cx - drx * 0.38, cy - dry * 0.55, drx * 0.20, dry * 0.30,
            (255, 255, 250), 0.5, soft=8, rot=0.5)
    # spire + orb
    line(cx, cy - dry, cx, cy - dry - 30, GOLD, 3, 1)
    glow(cx, cy - dry - 40, 30, (255, 220, 150), 0.55)
    circle(cx, cy - dry - 40, 8, (255, 232, 170), 1, soft=2)


def bridge(x1, y1, x2, y2, sag=46):
    pts = []
    for s in range(41):
        t = s / 40
        pts.append((lerp(x1, x2, t), lerp(y1, y2, t) + sag * 4 * t * (1 - t)))
    # deck + arch ribs below
    for off, col, wd, a in [(16, (96, 70, 96), 5, 0.9), (7, (150, 110, 110), 4, 1),
                            (0, (238, 210, 175), 5, 1)]:
        curve([(p[0], p[1] + off) for p in pts], col, wd, a)
    for i in range(0, 41, 4):
        p = pts[i]
        line(p[0], p[1], p[0], p[1] + 16, (120, 88, 100), 2, 0.9)
    # lantern rail
    for i in range(2, 40, 3):
        p = pts[i]
        line(p[0], p[1] - 2, p[0], p[1] - 13, (90, 64, 80), 1.6, 1)
        glow(p[0], p[1] - 17, 15, (255, 200, 120), 0.5)
        circle(p[0], p[1] - 17, 3.6, (255, 224, 160), 1, soft=1.5)


def lantern_string(x1, y1, x2, y2, sag=38, n=11):
    pts = []
    for s in range(41):
        t = s / 40
        pts.append((lerp(x1, x2, t), lerp(y1, y2, t) + sag * 4 * t * (1 - t)))
    curve(pts, (60, 44, 74), 1.4, 0.8)
    cols = [(255, 196, 110), (255, 150, 150), (150, 235, 220), (255, 226, 150)]
    for i in range(n):
        t = (i + 0.5) / n
        px = lerp(x1, x2, t)
        py = lerp(y1, y2, t) + sag * 4 * t * (1 - t)
        c = cols[i % len(cols)]
        line(px, py, px, py + 7, (60, 44, 74), 1.2, 0.9)
        glow(px, py + 13, 17, c, 0.45)
        ellipse(px, py + 13, 5.5, 7, c, 1, soft=1.6)
        ellipse(px, py + 10, 3.4, 3.6, (255, 250, 235), 0.85, soft=1.6)


def distant_isle(cx, cy, s, tone):
    island(cx, cy, 62 * s, 95 * s, tone=tone, seed=int(cx))
    tower(cx - 16 * s, cy - 4 * s, 20 * s, 44 * s, roof=(150, 92, 140),
          wall=tuple(c * tone for c in CREAM))
    tree(cx + 26 * s, cy - 2 * s, 0.55 * s, hue=int(cx) % 4)
    waterfall(cx + 30 * s, cy + 8 * s, cy + 150 * s, 5 * s)


def clouds(y_base, col_dark, col_lite, alpha, seed_off, amp=46):
    for y in range(int(y_base - amp), H):
        t = (y - y_base) / max(1, H - y_base)
        for x in range(W):
            n = fbm(x / 150.0 + seed_off, y / 150.0)
            edge = y_base + (n - 0.5) * amp * 2
            if y < edge:
                continue
            m = fbm(x / 70.0 + seed_off * 2, y / 70.0)
            col = mix(col_lite, col_dark, min(1, t * 1.15 + (0.5 - m) * 0.55))
            col = mix(col, (255, 226, 196), max(0.0, m - 0.62) * 1.1 * (1 - t))
            a = alpha * smooth((y - edge) / 26)
            blend(x, y, col, a)


def bird(x, y, s, col=(44, 34, 70)):
    pts = [(x - 13 * s, y - 4 * s), (x - 6 * s, y + 2 * s), (x, y),
           (x + 6 * s, y + 2 * s), (x + 13 * s, y - 4 * s)]
    curve(pts, col, 2.2 * s, 0.9)


def paint():
    paint_sky()
    paint_planet()
    # sun glow low centre behind city
    glow(512, 688, 360, (255, 196, 140), 0.5)
    glow(512, 688, 150, (255, 226, 175), 0.55)
    # distant isles
    distant_isle(128, 452, 0.8, 0.72)
    distant_isle(905, 470, 0.95, 0.78)
    distant_isle(300, 392, 0.5, 0.62)
    distant_isle(700, 368, 0.45, 0.6)
    clouds(742, (150, 116, 168), (250, 205, 190), 0.85, 3.1, amp=34)
    # side islands (behind bridges, in front of far clouds)
    island(130, 638, 102, 205, tone=0.92, seed=5)
    island(894, 626, 104, 220, tone=0.94, seed=9)
    tower(104, 632, 34, 100, roof=(198, 84, 96))
    tower(168, 636, 26, 68, roof=TEAL)
    tree(58, 640, 0.9, hue=1)
    tree(204, 644, 0.7, hue=0)
    dome_building(880, 622, 104, 52, dome_col=(150, 110, 205))
    tower(962, 628, 28, 82, roof=(198, 84, 96))
    tree(812, 632, 0.8, hue=2)
    tree(966, 640, 0.6, hue=3)
    waterfall(196, 654, 844, 8)
    waterfall(830, 646, 858, 8)
    # main island
    island(512, 648, 238, 302, tone=1.0, seed=3)
    # terraces
    ellipse(512, 642, 212, 26, (96, 168, 128), 1, soft=3)
    ellipse(512, 632, 176, 22, (116, 188, 140), 1, soft=3)
    ellipse(512, 624, 138, 18, (140, 206, 152), 1, soft=3)
    # path of light down the terraces
    for s in range(26):
        t = s / 25
        px = 512 + math.sin(t * 5.2) * 26 * t
        py = 612 + t * 52
        ellipse(px, py, 13 - t * 4, 4.5, (255, 232, 190), 0.85, soft=2)
    # city: back towers, grand dome, front houses
    tower(368, 628, 40, 142, roof=(198, 84, 96))
    tower(656, 628, 40, 154, roof=(120, 90, 190))
    tower(424, 622, 30, 98, roof=TEAL)
    tower(604, 622, 30, 106, roof=(226, 140, 84))
    dome_building(512, 624, 190, 92, dome_col=TEAL)
    tower(314, 642, 30, 76, roof=(226, 140, 84))
    tower(710, 642, 30, 84, roof=TEAL)
    dome_building(406, 646, 90, 44, dome_col=(244, 150, 170))
    dome_building(622, 646, 90, 44, dome_col=(150, 110, 205))
    tree(292, 648, 0.95, hue=1)
    tree(734, 648, 0.95, hue=2)
    tree(458, 652, 0.75, hue=0)
    tree(570, 652, 0.75, hue=3)
    tree(346, 658, 0.65, hue=2)
    tree(682, 658, 0.65, hue=1)
    # bridges to side isles, spanning the gaps
    bridge(224, 636, 292, 644, sag=13)
    bridge(732, 644, 798, 630, sag=13)
    # lantern strings across the city
    lantern_string(368, 516, 512, 462, sag=42, n=13)
    lantern_string(512, 462, 656, 504, sag=42, n=13)
    lantern_string(314, 588, 710, 588, sag=54, n=19)
    # main waterfall from plateau front
    waterfall(512, 668, 958, 13)
    waterfall(330, 656, 880, 7)
    waterfall(694, 656, 880, 7)
    # mist wisps drifting across island bases
    for (mx, my, mw) in [(250, 806, 190), (770, 796, 200), (512, 884, 260), (130, 742, 130), (900, 736, 140)]:
        ellipse(mx, my, mw, 26, (252, 222, 210), 0.30, soft=26)
        ellipse(mx - mw * 0.3, my - 12, mw * 0.55, 20, (255, 236, 220), 0.28, soft=22)
    # foreground cloud sea
    clouds(856, (104, 84, 150), (252, 214, 198), 0.96, 8.7, amp=40)
    # billowing puff tops lit by the sunset
    rp = random.Random(4242)
    for _ in range(64):
        px = rp.uniform(-40, W + 40)
        py = rp.uniform(838, 962)
        pr = rp.uniform(34, 96)
        ellipse(px, py, pr, pr * 0.36, (255, 224, 205), rp.uniform(0.16, 0.34), soft=pr * 0.5)
        ellipse(px - pr * 0.25, py - pr * 0.14, pr * 0.55, pr * 0.2,
                (255, 242, 228), rp.uniform(0.14, 0.3), soft=pr * 0.4)
    # floating lanterns rising
    r = random.Random(99)
    for _ in range(42):
        x = r.uniform(60, 964)
        y = r.uniform(560, 940)
        s = r.uniform(0.5, 1.25) * (0.6 + y / 1400)
        c = r.choice([(255, 196, 110), (255, 160, 150), (170, 240, 225)])
        glow(x, y, 20 * s, c, 0.4)
        ellipse(x, y, 6 * s, 7.5 * s, c, 0.95, soft=1.6)
        ellipse(x, y - 2.5 * s, 3.6 * s, 3.6 * s, (255, 250, 235), 0.9, soft=1.4)
    # birds
    for (x, y, s) in [(238, 300, 1.1), (292, 332, 0.85), (196, 348, 0.7),
                      (806, 402, 0.9), (856, 368, 0.65), (430, 252, 0.75),
                      (620, 300, 0.6), (150, 250, 0.8)]:
        bird(x, y, s)
    # fireflies / sparkles in foreground
    for _ in range(160):
        x, y = r.uniform(0, W), r.uniform(520, H)
        circle(x, y, r.uniform(0.8, 1.9), (255, 236, 190), r.uniform(0.3, 0.9), soft=1.2)
    # framing foliage: dark leaves top corners + bottom corners
    for (cx, cy, flip) in [(0, 0, 1), (W, 0, -1), (0, H, 1), (W, H, -1)]:
        for _ in range(40):
            ang = r.uniform(0, 1.5)
            rad = r.uniform(6, 150) ** 1.12 / 2.2
            px = cx + flip * math.cos(ang) * rad
            py = cy + (1 if cy == 0 else -1) * math.sin(ang) * rad * 0.75
            ellipse(px, py, r.uniform(12, 28), r.uniform(5, 10),
                    (30, 26, 62), r.uniform(0.45, 0.88), soft=5, rot=flip * ang)
            if r.random() < 0.4:
                ellipse(px, py, r.uniform(8, 18), r.uniform(3, 7),
                        (64, 58, 112), 0.5, soft=5, rot=flip * ang)
    # hanging vines from top
    for vx in (70, 130, 890, 952):
        pts = [(vx + math.sin(t / 9.0 + vx) * 7, t) for t in range(0, 150, 12)]
        curve(pts, (36, 32, 70), 2.4, 0.85)
        for t in range(18, 150, 26):
            ellipse(vx + math.sin(t / 9.0 + vx) * 7 + (10 if t % 52 else -10), t,
                    13, 5.5, (42, 38, 80), 0.9, soft=3, rot=0.6)
    grade()


def grade():
    r = random.Random(7)
    for y in range(H):
        for x in range(W):
            i = (y * W + x) * 3
            d = math.hypot(x - 512, y - 500) / 760.0
            vig = 1 - 0.30 * smooth((d - 0.55) / 0.6)
            g = r.uniform(-1.0, 1.0)
            for k in range(3):
                buf[i + k] = clamp(buf[i + k] * vig + g)


def write_png(path):
    # gentle 2-step quantisation (invisible, far more compressible)
    for i in range(len(buf)):
        buf[i] = min(254, buf[i] + 1) & 0xFE
    stride = W * 3
    raw = bytearray()
    prev = bytearray(stride)
    for y in range(H):
        row = buf[y * stride:(y + 1) * stride]
        # try Sub / Up / Paeth, keep the row with smallest signed-byte sum
        best = None
        for ftype in (1, 2, 4):
            out = bytearray(stride)
            score = 0
            for i in range(stride):
                a = row[i - 3] if i >= 3 else 0
                b = prev[i]
                c = prev[i - 3] if i >= 3 else 0
                if ftype == 1:
                    pred = a
                elif ftype == 2:
                    pred = b
                else:
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                v = (row[i] - pred) & 0xFF
                out[i] = v
                score += v if v < 128 else 256 - v
            if best is None or score < best[0]:
                best = (score, ftype, out)
        raw.append(best[1])
        raw += best[2]
        prev = bytearray(row)
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", comp)
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    paint()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        size = write_png(path)
    except OSError:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
        size = write_png(path)
    print(f"wrote {path} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
