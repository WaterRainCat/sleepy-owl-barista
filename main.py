#!/usr/bin/env python3
"""Sleepy Owl Barista -- a tiny storybook illustration rendered with the
Python standard library only (hand-written PNG encoder, SDF-ish shapes
with anti-aliased edges). Writes a 1024x1024 PNG to /output/entry.png
(or $OUTPUT_PATH).
"""
import math
import os
import struct
import zlib

W = H = 1024
px = bytearray(W * H * 3)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def blend(x, y, color, a):
    if a <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if a > 1.0:
        a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    px[i] = int(px[i] * ia + color[0] * a)
    px[i + 1] = int(px[i + 1] * ia + color[1] * a)
    px[i + 2] = int(px[i + 2] * ia + color[2] * a)


def mix(c1, c2, t):
    return tuple(c1[i] + (c2[i] - c1[i]) * t for i in range(3))


# ---------------------------------------------------------------- shapes
def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
    """Filled ellipse with a soft 1.5px anti-aliased rim."""
    cr, sr = math.cos(rot), math.sin(rot)
    ext = max(rx, ry) + 3
    x0, x1 = int(cx - ext), int(cx + ext) + 1
    y0, y1 = int(cy - ext), int(cy + ext) + 1
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            u = (dx * cr + dy * sr) / rx
            v = (-dx * sr + dy * cr) / ry
            d = math.sqrt(u * u + v * v)
            # approximate pixel distance to the rim
            dist = (1.0 - d) * min(rx, ry)
            blend(x, y, color, alpha * clamp(dist / 1.6 + 0.5))


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)


def _seg_dist(px_, py_, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    wx, wy = px_ - ax, py_ - ay
    L2 = vx * vx + vy * vy
    t = 0.0 if L2 == 0 else clamp((wx * vx + wy * vy) / L2)
    dx, dy = wx - t * vx, wy - t * vy
    return math.hypot(dx, dy)


def poly(points, color, alpha=1.0):
    """Filled polygon, AA from distance to the nearest edge."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x0, x1 = int(min(xs)) - 2, int(max(xs)) + 3
    y0, y1 = int(min(ys)) - 2, int(max(ys)) + 3
    n = len(points)
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            cxp, cyp = x + 0.5, y + 0.5
            inside = False
            dmin = 1e9
            for i in range(n):
                ax, ay = points[i]
                bx, by = points[(i + 1) % n]
                if (ay > cyp) != (by > cyp):
                    if cxp < (bx - ax) * (cyp - ay) / (by - ay) + ax:
                        inside = not inside
                d = _seg_dist(cxp, cyp, ax, ay, bx, by)
                if d < dmin:
                    dmin = d
            a = clamp(dmin / 1.6 + 0.5) if inside else clamp(0.5 - dmin / 1.6)
            blend(x, y, color, alpha * a)


def rrect(x0, y0, x1, y1, r, color, alpha=1.0):
    for y in range(max(0, int(y0) - 2), min(H, int(y1) + 3)):
        for x in range(max(0, int(x0) - 2), min(W, int(x1) + 3)):
            cxp = clamp(x + 0.5, x0 + r, x1 - r)
            cyp = clamp(y + 0.5, y0 + r, y1 - r)
            d = r - math.hypot(x + 0.5 - cxp, y + 0.5 - cyp)
            blend(x, y, color, alpha * clamp(d / 1.6 + 0.5))


def stamp(cx, cy, r, color, alpha=1.0):
    """One soft disc, used to stroke curves."""
    x0, x1 = int(cx - r - 2), int(cx + r + 3)
    y0, y1 = int(cy - r - 2), int(cy + r + 3)
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            d = r - math.hypot(x + 0.5 - cx, y + 0.5 - cy)
            blend(x, y, color, alpha * clamp(d / 1.6 + 0.5))


def stroke(points, width, color, alpha=1.0, taper=0.0):
    """Stroke a polyline by stamping discs along it."""
    r0 = width / 2.0
    total = 0.0
    segs = []
    for i in range(len(points) - 1):
        L = math.hypot(points[i + 1][0] - points[i][0],
                       points[i + 1][1] - points[i][1])
        segs.append(L)
        total += L
    done = 0.0
    for i, L in enumerate(segs):
        steps = max(1, int(L / 2.0))
        for s in range(steps + 1):
            t = s / steps
            x = points[i][0] + (points[i + 1][0] - points[i][0]) * t
            y = points[i][1] + (points[i + 1][1] - points[i][1]) * t
            frac = (done + L * t) / total if total else 0.0
            r = r0 * (1.0 - taper * frac)
            if r > 0.4:
                stamp(x, y, r, color, alpha)
        done += L


def bez(p0, p1, p2, p3, n=48):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def arc(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def crooked_heart(cx, cy, w, h, color):
    """A latte-art heart that went hilariously wrong: one lobe huge, the
    other a shy bump, the whole thing sheared and its tip bent sideways.
    Implicit heart curve, supersampled 3x3 for clean edges."""
    x0, x1 = int(cx - w * 0.75), int(cx + w * 0.75)
    y0, y1 = int(cy - h * 0.75), int(cy + h * 0.85)
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            hits = 0
            for sy in (-0.33, 0.0, 0.33):
                for sx in (-0.33, 0.0, 0.33):
                    # normalise, tilt the whole heart, then skew it:
                    # one lobe balloons, the other barely shows up
                    u = (x + 0.5 + sx - cx) / (w / 2.0)
                    v = -(y + 0.5 + sy - cy) / (h / 2.0)
                    ca, sa = math.cos(0.17), math.sin(0.17)
                    u, v = u * ca - v * sa, u * sa + v * ca
                    u = u - 0.16 * v          # lean the top over
                    if u < 0:
                        u *= 0.80             # left lobe balloons out
                    else:
                        u *= 1.38             # right lobe is a shy bump
                    v = v + 0.16 * u * u      # tip curls off to one side
                    f = (u * u + v * v - 1.0) ** 3 - u * u * v ** 3
                    if f < 0:
                        hits += 1
            if hits:
                blend(x, y, color, hits / 9.0)


def tiny_heart(cx, cy, s, color, alpha=1.0):
    circle(cx - s * 0.45, cy - s * 0.25, s * 0.55, color, alpha)
    circle(cx + s * 0.45, cy - s * 0.25, s * 0.55, color, alpha)
    poly([(cx - s * 0.95, cy), (cx + s * 0.95, cy), (cx, cy + s * 1.15)],
         color, alpha)


# ---------------------------------------------------------------- palette
INK = (84, 50, 30)          # warm outline brown
CREAM = (250, 238, 214)
FACE = (248, 230, 198)
BODY = (158, 103, 63)
BODY_D = (128, 80, 46)
WING = (140, 89, 52)
APRON = (43, 124, 114)
APRON_D = (31, 96, 88)
CORAL = (217, 92, 70)
CORAL_D = (183, 70, 52)
COFFEE = (74, 42, 24)
FOAM = (255, 246, 232)
STEEL = (201, 209, 214)
STEEL_D = (146, 158, 166)
WOOD = (124, 74, 45)
WOOD_L = (164, 108, 66)
BLUSH = (242, 150, 130)
BEAK = (240, 150, 60)


def background():
    top, bot = (252, 231, 196), (240, 196, 148)
    for y in range(H):
        c = mix(top, bot, y / H)
        row = y * W * 3
        for x in range(W):
            # gentle morning glow from the upper left
            glow = max(0.0, 1.0 - math.hypot(x - 200, y - 220) / 780.0)
            i = row + x * 3
            px[i] = min(255, int(c[0] + glow * 14))
            px[i + 1] = min(255, int(c[1] + glow * 12))
            px[i + 2] = min(255, int(c[2] + glow * 6))

    # arched window, left, with the morning sun
    poly([(78, 500), (78, 240), (118, 140), (200, 96), (282, 140),
          (322, 240), (322, 500)], INK)
    poly([(92, 500), (92, 244), (128, 156), (200, 114), (272, 156),
          (308, 244), (308, 500)], (255, 243, 208))
    circle(200, 250, 62, (255, 205, 105))
    circle(200, 250, 48, (255, 222, 140))
    # soft hills / rooftops outside
    ellipse(140, 505, 130, 62, (244, 190, 140))
    ellipse(280, 515, 120, 70, (236, 172, 124))
    stroke([(200, 114), (200, 500)], 9, INK)
    stroke([(92, 330), (308, 330)], 9, INK)
    rrect(66, 494, 334, 520, 8, WOOD)
    # little plant on the sill
    poly([(128, 494), (142, 452), (176, 452), (188, 494)], CORAL)
    for dx, dy, r in ((-16, -58, 20), (2, -74, 24), (20, -56, 19)):
        circle(158 + dx, 452 + dy + 40, r, (92, 148, 92))
    # sunbeams slanting in
    poly([(322, 200), (700, 470), (700, 600), (322, 420)], (255, 240, 200), 0.16)
    poly([(322, 430), (640, 700), (560, 760), (322, 540)], (255, 240, 200), 0.12)

    # shelf with cups and jars, upper right (kept quiet)
    rrect(688, 238, 968, 258, 6, WOOD)
    rrect(688, 368, 968, 388, 6, WOOD)
    for i, c in enumerate([(217, 92, 70), (43, 124, 114), (240, 180, 84),
                           (150, 110, 170)]):
        x = 716 + i * 62
        rrect(x, 196, x + 44, 238, 7, c)
        stroke(arc(x + 50, 217, 11, 13, -1.2, 1.2), 6, c)
    for i, c in enumerate([(240, 180, 84), (217, 92, 70), (43, 124, 114)]):
        x = 724 + i * 82
        rrect(x, 296, x + 56, 368, 10, (250, 240, 222))
        rrect(x, 296, x + 56, 318, 10, c)
        ellipse(x + 28, 342, 15, 12, (120, 76, 44))

    # hanging lamps
    for lx in (470, 838):
        stroke([(lx, 0), (lx, 92)], 6, INK)
        poly([(lx - 52, 150), (lx - 20, 92), (lx + 20, 92), (lx + 52, 150)], APRON_D)
        circle(lx, 158, 17, (255, 214, 120))
        circle(lx, 158, 44, (255, 224, 150), 0.25)

    # bunting across the top
    cols = [CORAL, (240, 180, 84), APRON, (150, 110, 170), CORAL, APRON]
    pts = bez((-10, 30), (300, 120), (720, 120), (1034, 26), 60)
    stroke(pts, 4, INK, 0.55)
    for i in range(6):
        t = 0.10 + i * 0.16
        j = int(t * 60)
        x, y = pts[j]
        poly([(x - 26, y), (x + 26, y), (x, y + 46)], cols[i], 0.9)


def counter():
    # counter top the owl stands behind, front face below
    poly([(0, 796), (1024, 796), (1024, 1024), (0, 1024)], WOOD)
    poly([(0, 758), (1024, 758), (1024, 806), (0, 806)], WOOD_L)
    stroke([(0, 758), (1024, 758)], 6, INK)
    for i in range(5):  # front planks
        x = 90 + i * 200
        stroke([(x, 830), (x, 1000)], 5, (100, 58, 34), 0.7)
    # scattered coffee beans
    for bx, by, rot in ((120, 786, 0.4), (168, 794, -0.5), (560, 788, 0.9),
                        (610, 796, 0.1), (972, 790, -0.8)):
        ellipse(bx, by, 15, 10, (96, 58, 34), rot=rot)
        stroke([(bx - 10 * math.cos(rot), by - 10 * math.sin(rot)),
                (bx + 10 * math.cos(rot), by + 10 * math.sin(rot))],
               3.5, (60, 36, 20))
    # a folded cloth under the mug
    ellipse(798, 972, 215, 34, (250, 240, 222))
    ellipse(798, 966, 215, 34, (43, 124, 114), 0.35)


def owl():
    cx = 428
    # tail feathers peeking behind, left
    for ang in (-0.5, -0.15, 0.2):
        ex = cx - 205 + 40 * math.sin(ang)
        ellipse(ex, 720, 34, 92, BODY_D, rot=ang)
    # ear tufts, ruffled: jagged spikes
    poly([(268, 300), (232, 178), (300, 238), (286, 150), (348, 228),
          (330, 300)], INK)
    poly([(276, 296), (248, 196), (304, 244), (296, 176), (342, 234),
          (328, 296)], BODY)
    poly([(588, 300), (624, 178), (556, 238), (570, 150), (508, 228),
          (526, 300)], INK)
    poly([(580, 296), (608, 196), (552, 244), (560, 176), (514, 234),
          (528, 296)], BODY)
    # round body
    ellipse(cx, 548, 238, 282, INK)
    ellipse(cx, 544, 230, 274, BODY)
    # belly scallops peeking at the sides of the apron
    for i in range(3):
        for sx in (-1, 1):
            ellipse(cx + sx * 172, 648 + i * 60, 34, 21, FACE, 0.45)
    # cream face disc
    ellipse(cx, 428, 182, 162, INK)
    ellipse(cx, 424, 174, 154, FACE)
    # brow arcs: one sleepy, one concentrating hard
    stroke(arc(352, 372, 52, 30, math.pi * 1.08, math.pi * 1.85), 11, BODY_D)
    stroke(bez((468, 356), (505, 338), (548, 342), (572, 366)), 11, BODY_D)

    # ---- eyes: left half-shut, right wide open and staring at the mug
    for ex in (352, 508):
        circle(ex, 438, 47, INK)
        circle(ex, 438, 41, (255, 252, 244))
    # right eye: pupil low and to the right, locked on the pour
    circle(524, 456, 25, (46, 28, 18))
    circle(533, 446, 9, (255, 255, 255))
    circle(515, 466, 4.5, (255, 255, 255))
    # left eye: heavy lid dragged halfway down, lashes drooping
    ellipse(352, 408, 45, 29, (233, 201, 161))
    stroke(arc(352, 428, 44, 30, math.pi * 0.08, math.pi * 0.92), 8, INK)
    for lx, ly in ((318, 452), (352, 462), (386, 452)):
        stroke([(lx, ly), (lx - 4, ly + 15)], 6, INK)
    circle(366, 462, 13, (46, 28, 18))          # a sliver of pupil escapes
    circle(371, 456, 4.5, (255, 255, 255))
    # sleepy eye-bags
    stroke(arc(352, 462, 40, 22, math.pi * 0.15, math.pi * 0.85), 5,
           (214, 176, 140))
    stroke(arc(508, 470, 40, 22, math.pi * 0.15, math.pi * 0.85), 5,
           (214, 176, 140))

    # tiny beak, slightly open with effort
    poly([(404, 492), (452, 492), (428, 528)], INK)
    poly([(409, 494), (447, 494), (428, 521)], BEAK)
    ellipse(428, 536, 13, 8, (150, 74, 52))
    # blush
    ellipse(300, 506, 34, 19, BLUSH, 0.75)
    ellipse(556, 506, 34, 19, BLUSH, 0.75)
    # ruffled cowlicks on top, sticking up every which way
    stroke(bez((400, 272), (382, 214), (340, 196), (306, 214)), 13, BODY_D,
           taper=0.55)
    stroke(bez((436, 264), (440, 202), (478, 178), (512, 192)), 13, BODY_D,
           taper=0.55)
    stroke(bez((418, 266), (404, 216), (372, 200), (348, 206)), 9, BODY,
           taper=0.5)
    # one earnest sweat drop
    poly([(618, 392), (600, 430), (636, 430)], (150, 205, 235))
    circle(618, 432, 18, (150, 205, 235))
    circle(611, 426, 6, (225, 245, 255))

    # ---- apron
    stroke(bez((358, 592), (396, 548), (460, 548), (498, 592)), 15, APRON_D)
    poly([(338, 572), (518, 572), (552, 828), (304, 828)], INK)
    poly([(346, 580), (510, 580), (542, 820), (314, 820)], APRON)
    # apron stripes + bib top
    rrect(346, 580, 510, 616, 10, APRON_D)
    for i in range(4):
        x = 366 + i * 40
        stroke([(x, 626), (x - 8, 812)], 7, (255, 246, 232), 0.35)
    # pocket with a tiny spoon and a heart pin
    rrect(386, 700, 472, 786, 14, APRON_D)
    rrect(394, 708, 464, 778, 12, (36, 108, 100))
    stroke([(452, 716), (466, 664)], 9, STEEL_D)
    ellipse(468, 654, 13, 18, STEEL, rot=0.25)
    tiny_heart(428, 652, 17, CORAL)
    # waist ties bow on the apron front corner
    ellipse(356, 642, 26, 15, CORAL, rot=0.6)
    ellipse(356, 674, 26, 15, CORAL, rot=-0.6)
    circle(368, 658, 11, CORAL_D)

    # left wing hanging limp and sleepy
    ellipse(216, 640, 56, 138, INK, rot=0.22)
    ellipse(220, 636, 48, 130, WING, rot=0.22)
    for i in range(3):
        stroke(bez((196 + i * 22, 560), (186 + i * 22, 650),
                   (196 + i * 22, 720), (214 + i * 20, 752)), 6, BODY_D, 0.8)


def pitcher_and_wing():
    # right wing reaching out, gripping the milk pitcher
    stroke(bez((596, 616), (648, 566), (676, 548), (706, 548)), 92, INK)
    stroke(bez((596, 612), (648, 562), (676, 544), (706, 544)), 80, WING)
    for i in range(3):  # feather grooves
        stroke(bez((606, 600 - i * 16), (650, 556 - i * 14),
                   (678, 540 - i * 12), (700, 538 - i * 12)), 6, BODY_D, 0.75)

    # steel pitcher, tipped toward the mug
    poly([(688, 470), (806, 452), (838, 540), (812, 624), (716, 632),
          (676, 556)], INK)
    poly([(694, 478), (800, 461), (829, 540), (805, 615), (721, 622),
          (684, 554)], STEEL)
    # milk surface inside the rim
    ellipse(750, 472, 56, 15, FOAM, rot=-0.12)
    ellipse(750, 472, 56, 15, STEEL_D, 0.0, rot=-0.12)
    # spout lip pointing down-right
    poly([(800, 461), (862, 512), (838, 548), (806, 512)], INK)
    poly([(802, 470), (850, 514), (836, 538), (808, 510)], STEEL)
    # handle behind, wing tips wrapped over it
    stroke(arc(688, 548, 40, 58, math.pi * 0.55, math.pi * 1.5), 17, STEEL_D)
    for i in range(3):
        ellipse(700 + i * 6, 516 + i * 30, 17, 26, WING, rot=0.5)
        stroke(bez((692 + i * 6, 498 + i * 30), (706 + i * 6, 516 + i * 30),
                   (706 + i * 6, 534 + i * 30), (694 + i * 6, 546 + i * 30)),
               4.5, BODY_D, 0.8)
    # shine
    stroke(bez((722, 506), (714, 552), (718, 592), (732, 608)), 9,
           (255, 255, 255), 0.55)
    ellipse(788, 586, 20, 34, STEEL_D, 0.45, rot=0.2)


def mug_and_latte():
    cx, top = 792, 724
    # handle first (behind body edge)
    stroke(arc(952, 842, 58, 84, -1.25, 1.25), 34, INK)
    stroke(arc(952, 842, 58, 84, -1.25, 1.25), 22, CORAL)
    # body: big friendly ceramic mug
    poly([(618, top), (966, top), (940, 952), (644, 952)], INK)
    poly([(628, top), (956, top), (932, 942), (652, 942)], CORAL)
    ellipse(cx, 942, 140, 26, CORAL)
    # polka dots + a sleepy moon decal
    for dx, dy in ((-104, 120), (-40, 176), (66, 150), (118, 96), (10, 96)):
        circle(cx + dx, top + dy, 13, (255, 240, 220), 0.85)
    circle(cx - 58, top + 138, 30, (255, 214, 120))
    circle(cx - 42, top + 128, 26, CORAL)
    # rim + coffee surface
    ellipse(cx, top, 176, 80, INK)
    ellipse(cx, top, 168, 73, (255, 240, 220))
    ellipse(cx, top + 3, 154, 64, COFFEE)
    ellipse(cx - 58, top - 22, 56, 17, (122, 78, 48), 0.8, rot=-0.15)

    # THE crooked heart: big, lopsided, tilted -- the whole joke
    crooked_heart(cx - 14, top + 4, 192, 118, FOAM)
    # foam splashes where the stream lands + stray dots
    for dx, dy, r in ((64, -34, 10), (96, -12, 7), (-118, 22, 8),
                      (-92, -30, 6), (122, 26, 6)):
        circle(cx + dx, top + dy, r, FOAM, 0.95)
    # a wobbly foam trail from landing point toward the heart
    stroke(bez((cx + 58, top - 34), (cx + 48, top - 16),
               (cx + 68, top - 4), (cx + 52, top + 10)), 7, FOAM, 0.85)

    # the milk stream: a wobbling white ribbon from spout to coffee
    stream = bez((846, 532), (838, 600), (872, 656), (850, 700))
    stroke(stream, 17, (255, 252, 246))
    stroke(stream, 8, (255, 255, 255))
    circle(850, 702, 15, FOAM)
    for dx, dy, r in ((-24, -8, 6), (20, -16, 5), (30, 4, 4)):
        circle(850 + dx, 700 + dy, r, FOAM)

    # steam curls, sleepy and slow, clear of the pitcher and stream
    for sx, ph in ((912, 1.4), (958, 3.0)):
        pts = [(sx + 18 * math.sin(ph + t * 4.2), 656 - t * 104)
               for t in (i / 40 for i in range(41))]
        stroke(pts, 10, (255, 252, 246), 0.5, taper=0.45)


def zzz():
    # floating Z's drifting from the half-shut eye
    def z(x, y, s, a):
        stroke([(x, y), (x + s, y), (x, y + s), (x + s, y + s)],
               max(5.0, s * 0.20), (110, 84, 140), a)
    z(238, 330, 34, 0.95)
    z(196, 268, 46, 0.8)
    z(138, 188, 60, 0.62)


def finish():
    # warm vignette + a whisper of paper grain (deterministic)
    seed = 1234567
    for y in range(H):
        for x in range(W):
            d = math.hypot(x - 512, y - 500) / 760.0
            v = clamp((d - 0.72) * 0.55) * 0.30
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            g = ((seed >> 16) % 3) - 1
            i = (y * W + x) * 3
            px[i] = max(0, min(255, int(px[i] * (1 - v)) + g))
            px[i + 1] = max(0, min(255, int(px[i + 1] * (1 - v)) + g))
            px[i + 2] = max(0, min(255, int(px[i + 2] * (1 - v)) + g))


def write_png(path):
    raw = bytearray()
    prev = bytes(W * 3)
    for y in range(H):
        row = bytes(px[y * W * 3:(y + 1) * W * 3])
        # pick the cheapest of None / Sub / Up for this row
        sub = bytearray(row)
        for i in range(len(row) - 1, 2, -1):
            sub[i] = (row[i] - row[i - 3]) & 0xFF
        up = bytes((row[i] - prev[i]) & 0xFF for i in range(len(row)))
        cands = [(0, row), (1, bytes(sub)), (2, up)]
        ftype, data = min(
            cands, key=lambda c: sum(b if b < 128 else 256 - b for b in c[1]))
        raw.append(ftype)
        raw += data
        prev = row

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def main():
    background()
    counter()
    owl()
    pitcher_and_wing()
    mug_and_latte()
    zzz()
    finish()
    write_png(os.environ.get("OUTPUT_PATH", "/output/entry.png"))


if __name__ == "__main__":
    main()
