#!/usr/bin/env python3
"""One wordless picture: Santa's reindeer caught napping on Christmas Eve.

Pure-stdlib raster painter. Writes a 1024x1024 PNG to /output/entry.png
(or to a path given as argv[1], for local preview).
"""
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024
buf = bytearray(W * H * 3)


def put(x, y, color, alpha=1.0):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if alpha >= 1.0:
            buf[i] = color[0]
            buf[i + 1] = color[1]
            buf[i + 2] = color[2]
        else:
            buf[i] = int(buf[i] * (1 - alpha) + color[0] * alpha)
            buf[i + 1] = int(buf[i + 1] * (1 - alpha) + color[1] * alpha)
            buf[i + 2] = int(buf[i + 2] * (1 - alpha) + color[2] * alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
    c = math.cos(rot)
    s = math.sin(rot)
    ext = int(math.hypot(rx, ry)) + 2
    for y in range(int(cy - ext), int(cy + ext) + 1):
        for x in range(int(cx - ext), int(cx + ext) + 1):
            dx = x - cx
            dy = y - cy
            u = (dx * c + dy * s) / rx
            v = (-dx * s + dy * c) / ry
            if u * u + v * v <= 1.0:
                put(x, y, color, alpha)


def ring(cx, cy, rx, ry, color, width=6, alpha=1.0, rot=0.0):
    ellipse(cx, cy, rx, ry, color, alpha, rot)
    # punch the middle back out by repainting is impossible, so instead
    # this helper is only used where the interior is repainted afterwards.


def polygon(points, color, alpha=1.0):
    ys = [p[1] for p in points]
    y0 = max(0, int(min(ys)))
    y1 = min(H - 1, int(max(ys)) + 1)
    n = len(points)
    for y in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                nodes.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        nodes.sort()
        for k in range(0, len(nodes) - 1, 2):
            xa = max(0, int(nodes[k]))
            xb = min(W - 1, int(nodes[k + 1]))
            for x in range(xa, xb + 1):
                put(x, y, color, alpha)


def capsule(x1, y1, x2, y2, width, color, alpha=1.0):
    r = width / 2.0
    xlo = int(min(x1, x2) - r - 1)
    xhi = int(max(x1, x2) + r + 1)
    ylo = int(min(y1, y2) - r - 1)
    yhi = int(max(y1, y2) + r + 1)
    dx = x2 - x1
    dy = y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for y in range(ylo, yhi + 1):
        for x in range(xlo, xhi + 1):
            t = ((x - x1) * dx + (y - y1) * dy) / length2
            t = max(0.0, min(1.0, t))
            px = x1 + t * dx
            py = y1 + t * dy
            if (x - px) * (x - px) + (y - py) * (y - py) <= r * r:
                put(x, y, color, alpha)


def polyline(points, width, color, alpha=1.0, close=False):
    pts = list(points)
    if close:
        pts.append(pts[0])
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                width, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, color, alpha=1.0, steps=40):
    pts = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, width, color, alpha)


def bezier(p0, p1, p2, steps=36):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t) * (1 - t) * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) * (1 - t) * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def rect(x, y, w, h, color, alpha=1.0):
    polygon([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], color, alpha)


# palette
INK = (43, 32, 54)
NAVY_TOP = (16, 24, 64)
NAVY_BOT = (58, 74, 138)
MOON = (250, 238, 196)
SNOW = (238, 244, 255)
SNOW_SH = (196, 212, 242)
BROWN = (176, 116, 72)
BROWN_D = (140, 86, 50)
CREAM = (246, 226, 196)
RED = (205, 44, 52)
RED_D = (160, 28, 40)
GOLD = (246, 190, 74)
GREEN = (38, 110, 78)
GREEN_D = (26, 82, 60)
PINK = (244, 160, 150)


def sky():
    for y in range(H):
        t = y / H
        col = tuple(int(NAVY_TOP[i] * (1 - t) + NAVY_BOT[i] * t)
                    for i in range(3))
        base = y * W * 3
        row = bytes(col) * W
        buf[base:base + W * 3] = row
    # aurora ribbons
    for band, (col, alpha, off) in enumerate(
            [((90, 230, 180), 0.16, 0), ((120, 200, 255), 0.13, 46),
             ((190, 140, 255), 0.10, 92)]):
        pts_top = []
        pts_bot = []
        for x in range(-40, W + 41, 40):
            y = 120 + off + 55 * math.sin(x / 210.0 + band * 1.3)
            pts_top.append((x, y))
            pts_bot.append((x, y + 64 + 22 * math.sin(x / 160.0 + band)))
        polygon(pts_top + pts_bot[::-1], col, alpha)
    # stars (deterministic LCG)
    seed = 20261224
    for _ in range(260):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % W
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % 620
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        r = 1 + seed % 3
        ellipse(x, y, r, r, (255, 250, 220), 0.85)
    # moon with sleepy crescent shadow
    ellipse(150, 150, 74, 74, MOON)
    ellipse(150, 150, 74, 74, (255, 248, 214), 0.35)
    ellipse(186, 130, 60, 60, (24, 33, 82))
    ellipse(128, 168, 9, 9, (232, 214, 160), 0.7)
    ellipse(112, 128, 6, 6, (232, 214, 160), 0.7)
    # a sagging string of coloured bulbs across the top of the scene
    bulb_cols = [(255, 120, 110), (255, 205, 92), (120, 230, 170),
                 (130, 190, 255), (220, 150, 255)]
    for strand, (ybase, sag) in enumerate([(64, 120), (150, 96)]):
        wire = bezier((-20, ybase), (512, ybase + 2 * sag), (1044, ybase - 18))
        polyline(wire, 4, (30, 34, 66), 0.9)
        for i in range(1, 14):
            px, py = wire[i * 2 + strand]
            col = bulb_cols[(i + strand * 2) % len(bulb_cols)]
            capsule(px, py, px, py + 14, 5, (30, 34, 66))
            ellipse(px, py + 30, 21, 21, col, 0.28)
            ellipse(px, py + 30, 11, 13, col)
            ellipse(px - 4, py + 25, 4, 5, (255, 255, 255), 0.85)


def pine(x, base, h, col):
    rect(x - 7, base - 26, 14, 30, (92, 60, 40))
    for i, frac in enumerate((1.0, 0.74, 0.48)):
        wdt = h * 0.42 * frac
        top = base - h + i * h * 0.26
        bot = top + h * 0.44
        polygon([(x - wdt / 2, bot), (x + wdt / 2, bot), (x, top)], col)
        polygon([(x - wdt / 2, bot), (x, bot), (x, top)], SNOW, 0.25)


def background():
    # distant hills
    ellipse(180, 760, 460, 190, (92, 112, 178))
    ellipse(880, 780, 480, 210, (80, 100, 166))
    # cozy house, warm windows, far left
    rect(52, 560, 150, 120, (96, 62, 74))
    polygon([(36, 566), (218, 566), (127, 492)], (70, 44, 66))
    polygon([(36, 566), (218, 566), (127, 492)], SNOW, 0.55)
    rect(78, 592, 34, 40, (255, 196, 92))
    rect(140, 592, 34, 40, (255, 196, 92))
    polyline([(95, 592), (95, 632)], 4, (96, 62, 74))
    polyline([(157, 592), (157, 632)], 4, (96, 62, 74))
    rect(168, 500, 22, 44, (84, 54, 64))
    for i in range(4):
        ellipse(182 + i * 9, 486 - i * 22, 13 + i * 5, 11 + i * 4,
                (230, 236, 250), 0.5)
    pine(262, 700, 210, GREEN_D)
    pine(316, 712, 150, GREEN)
    pine(952, 706, 190, GREEN_D)
    pine(52, 726, 160, GREEN)
    # snow ground
    ellipse(512, 1080, 760, 360, SNOW)
    ellipse(240, 830, 330, 70, SNOW_SH, 0.55)
    ellipse(820, 856, 300, 64, SNOW_SH, 0.45)


def gift(x, y, w, h, body, ribbon, rot=0.0):
    c = math.cos(rot)
    s = math.sin(rot)

    def tr(px, py):
        return (x + px * c - py * s, y + px * s + py * c)

    corners = [tr(-w / 2, -h / 2), tr(w / 2, -h / 2),
               tr(w / 2, h / 2), tr(-w / 2, h / 2)]
    polygon(corners, body)
    polyline(corners, 5, INK, 0.55, close=True)
    polyline([tr(0, -h / 2), tr(0, h / 2)], max(8, w // 7), ribbon)
    polyline([tr(-w / 2, 0), tr(w / 2, 0)], max(8, h // 6), ribbon)
    ellipse(x, y - h / 2 - 4, w * 0.16, h * 0.18, ribbon, rot=rot - 0.5)
    ellipse(x, y - h / 2 - 4, w * 0.16, h * 0.18, ribbon, rot=rot + 0.5)


def sleigh():
    # parked up the snow slope behind the reindeer, front curl showing
    polyline(bezier((636, 664), (790, 696), (946, 660)), 12, GOLD)
    polyline(bezier((636, 664), (600, 652), (608, 602)), 12, GOLD)
    capsule(742, 678, 748, 620, 10, GOLD)
    capsule(884, 668, 876, 612, 10, GOLD)
    # gift sack first, so the hull overlaps its bottom and it sits IN the sleigh
    ellipse(836, 508, 88, 76, (122, 82, 58))
    ellipse(836, 508, 88, 76, (150, 104, 72), 0.45)
    gift(788, 428, 80, 66, (52, 140, 110), GOLD, rot=-0.16)
    gift(870, 420, 70, 58, (96, 90, 190), (250, 220, 130), rot=0.2)
    gift(830, 464, 58, 48, RED, CREAM, rot=0.05)
    # body: boat-shaped red hull, low scroll front, tall curled back
    hull = [(628, 556), (676, 606), (780, 628), (886, 610), (936, 556),
            (952, 492), (916, 486), (892, 542), (800, 566), (706, 558),
            (652, 528)]
    polygon(hull, RED)
    polyline(hull, 6, INK, 0.6, close=True)
    polyline(bezier((652, 528), (800, 578), (916, 492)), 13, GOLD)
    arc(634, 540, 30, 30, 1.2, 5.6, 12, GOLD)
    ellipse(634, 540, 11, 11, RED_D)
    # lantern hanging from the front scroll, still lit and waiting
    capsule(620, 556, 600, 590, 6, INK)
    ellipse(594, 616, 30, 30, (255, 214, 110), 0.35)
    rect(578, 594, 32, 42, (70, 52, 44))
    rect(584, 600, 20, 30, (255, 204, 96))
    ellipse(594, 615, 6, 10, (255, 244, 190))


def santa():
    # standing by the sleigh, arms crossed, pocket watch dangling
    x = 918
    # boots, one tapping (motion ticks)
    capsule(x - 6, 830, x - 26, 872, 22, INK)
    capsule(x + 22, 830, x + 44, 866, 22, INK)
    ellipse(x - 34, 878, 24, 11, INK)
    ellipse(x + 54, 872, 24, 11, INK)
    arc(x + 66, 850, 30, 30, -0.7, 0.7, 5, (120, 140, 200), 0.8)
    arc(x + 74, 850, 44, 44, -0.6, 0.6, 5, (120, 140, 200), 0.55)
    # coat
    ellipse(x, 742, 62, 104, RED)
    ellipse(x, 742, 62, 104, RED_D, 0.35)
    rect(x - 60, 742, 120, 26, INK)
    rect(x - 20, 740, 40, 30, GOLD)
    rect(x - 10, 747, 20, 16, INK)
    polyline([(x, 646), (x, 742)], 14, SNOW)
    # crossed arms
    capsule(x - 52, 700, x + 40, 738, 30, RED_D)
    capsule(x + 52, 700, x - 40, 738, 30, RED)
    ellipse(x - 46, 740, 15, 13, SNOW)
    ellipse(x + 46, 740, 15, 13, SNOW)
    # beard and face
    ellipse(x, 612, 56, 66, SNOW)
    ellipse(x, 580, 42, 38, (246, 198, 164))
    ellipse(x - 15, 578, 5, 7, INK)
    ellipse(x + 15, 578, 5, 7, INK)
    capsule(x - 26, 562, x - 6, 568, 6, SNOW)   # raised brow
    capsule(x + 26, 562, x + 6, 568, 6, SNOW)
    ellipse(x, 596, 10, 8, PINK)
    capsule(x - 13, 622, x + 13, 622, 6, (190, 150, 140))  # flat unimpressed mouth
    # hat
    polygon([(x - 46, 552), (x + 46, 552), (x + 8, 478)], RED)
    rect(x - 50, 540, 100, 24, SNOW)
    ellipse(x + 12, 474, 17, 17, SNOW)
    # pocket watch on a chain, held out toward the reindeer
    polyline(bezier((x - 52, 724), (x - 100, 746), (x - 108, 792)), 5, GOLD)
    ellipse(x - 108, 818, 31, 31, GOLD)
    ellipse(x - 108, 818, 22, 22, (255, 250, 235))
    capsule(x - 108, 818, x - 108, 801, 5, INK)
    capsule(x - 108, 818, x - 94, 824, 5, INK)
    ellipse(x - 108, 818, 4, 4, RED)


def antler(x, y, flip, scale=1.0):
    col = (112, 76, 48)
    main = [(x, y), (x + flip * 26 * scale, y - 74 * scale),
            (x + flip * 66 * scale, y - 128 * scale),
            (x + flip * 118 * scale, y - 156 * scale)]
    polyline(main, int(15 * scale), col)
    polyline([(x + flip * 20 * scale, y - 56 * scale),
              (x + flip * 4 * scale, y - 112 * scale)], int(11 * scale), col)
    polyline([(x + flip * 52 * scale, y - 106 * scale),
              (x + flip * 46 * scale, y - 166 * scale)], int(11 * scale), col)
    polyline([(x + flip * 88 * scale, y - 140 * scale),
              (x + flip * 96 * scale, y - 192 * scale)], int(10 * scale), col)


def reindeer():
    # soft shadow in the snow
    ellipse(430, 856, 330, 52, SNOW_SH, 0.8)
    # folded legs first (behind body)
    capsule(560, 796, 660, 826, 44, BROWN_D)
    ellipse(676, 830, 30, 20, INK)
    capsule(392, 812, 300, 844, 42, BROWN_D)
    ellipse(282, 848, 30, 20, INK)
    # tail poking out at the rear
    ellipse(700, 700, 42, 28, CREAM, rot=0.7)
    # body sprawled on its side
    ellipse(468, 712, 238, 138, BROWN, rot=-0.06)
    ellipse(468, 712, 238, 138, BROWN_D, 0.28, rot=-0.06)
    ellipse(486, 752, 196, 96, CREAM, rot=-0.05)
    arc(468, 712, 238, 138, 2.6, 5.9, 7, INK, 0.5)
    # one front leg flopped over the belly, hoof twitching in a dream
    capsule(398, 742, 486, 800, 46, BROWN)
    ellipse(504, 806, 32, 21, INK, rot=0.4)
    arc(548, 786, 30, 30, -0.8, 0.8, 5, (120, 140, 200), 0.75)
    # gift-box pillow under the head
    gift(216, 782, 190, 116, (52, 140, 110), GOLD, rot=-0.05)
    # neck and head resting sideways on the pillow
    capsule(320, 676, 252, 700, 104, BROWN)
    ellipse(238, 676, 118, 92, BROWN, rot=0.24)
    ellipse(238, 676, 118, 92, BROWN_D, 0.22, rot=0.24)
    # muzzle
    ellipse(152, 712, 72, 54, CREAM, rot=0.3)
    ellipse(96, 730, 30, 24, RED, rot=0.3)          # the famous nose, dimmed
    ellipse(88, 722, 10, 8, (255, 170, 160))
    arc(150, 742, 34, 22, 0.15, 2.4, 7, INK, 0.8)   # contented smile
    ellipse(196, 724, 24, 15, PINK, 0.75)           # blush
    # closed eye: a happy downward curve with lashes
    arc(222, 664, 30, 20, 0.15, 3.0, 9, INK)
    capsule(196, 676, 184, 688, 6, INK)
    capsule(222, 684, 218, 698, 6, INK)
    capsule(248, 676, 258, 688, 6, INK)
    # drooping ear
    ellipse(306, 622, 54, 26, BROWN_D, rot=0.85)
    ellipse(306, 622, 34, 14, PINK, rot=0.85)
    # antlers, one tangled with tinsel and a bauble from an earlier stop
    antler(268, 606, 1, 1.0)
    antler(214, 600, -1, 0.88)
    polyline(bezier((300, 540), (352, 566), (392, 508)), 6, GOLD)
    polyline(bezier((330, 492), (378, 520), (420, 466)), 6, (120, 220, 190))
    ellipse(394, 528, 17, 17, RED)
    ellipse(388, 522, 6, 6, (255, 190, 180))
    ellipse(424, 486, 14, 14, (96, 90, 190))
    ellipse(419, 481, 5, 5, (210, 205, 255))
    # Santa hat slipped down over the forehead
    polygon([(196, 612), (322, 580), (366, 650), (286, 664)], RED)
    capsule(196, 618, 300, 664, 30, SNOW)
    ellipse(370, 656, 22, 22, SNOW)
    # ---- the harness, half on ----
    # chest strap buckled on
    arc(372, 706, 128, 128, -1.25, 1.5, 30, RED)
    arc(372, 706, 128, 128, -1.25, 1.5, 30, RED_D, 0.35)
    rect(452, 776, 44, 36, GOLD)                     # buckle
    rect(462, 785, 24, 18, RED_D)
    # second strap unbuckled, hanging loose with its bells
    polyline(bezier((430, 610), (520, 700), (512, 812)), 26, RED)
    polyline(bezier((512, 812), (560, 856), (636, 850)), 22, RED_D)
    for bx, by in [(470, 664), (504, 730), (516, 796), (566, 844)]:
        ellipse(bx, by, 19, 19, GOLD)
        ellipse(bx - 6, by - 6, 6, 6, (255, 240, 190))
        capsule(bx - 10, by + 8, bx + 10, by + 8, 5, INK, 0.7)
    # collar with one bell still on
    arc(300, 688, 86, 86, -0.9, 1.7, 24, RED_D)
    ellipse(352, 758, 20, 20, GOLD)
    ellipse(345, 751, 6, 6, (255, 240, 190))
    # slack reins trailing from the collar to the waiting sleigh
    polyline(bezier((356, 742), (520, 872), (662, 606)), 9, (112, 76, 48))
    polyline(bezier((356, 756), (540, 896), (664, 630)), 9, (140, 98, 62))
    # sleep bubbles drifting from the nose
    for bx, by, br in [(66, 676, 13), (44, 626, 19), (58, 562, 27),
                       (104, 492, 37)]:
        ellipse(bx, by, br, br, (200, 226, 255), 0.4)
        ellipse(bx - br // 3, by - br // 3, max(3, br // 4),
                max(3, br // 4), (255, 255, 255), 0.8)


def alarm_clock():
    # ringing its bells off in the snow; nobody wakes
    x, y = 118, 872
    ellipse(x, y + 52, 76, 16, SNOW_SH, 0.8)
    capsule(x - 34, y + 34, x - 48, y + 58, 10, INK)
    capsule(x + 34, y + 34, x + 48, y + 58, 10, INK)
    ellipse(x - 44, y - 48, 26, 20, GOLD, rot=-0.6)
    ellipse(x + 44, y - 48, 26, 20, GOLD, rot=0.6)
    capsule(x - 30, y - 34, x, y - 52, 8, INK)
    capsule(x + 30, y - 34, x, y - 52, 8, INK)
    ellipse(x, y, 56, 56, RED)
    ellipse(x, y, 45, 45, (255, 250, 235))
    for k in range(12):
        a = k * math.pi / 6
        ellipse(x + 36 * math.cos(a), y + 36 * math.sin(a), 3, 3, INK)
    capsule(x, y, x, y - 30, 7, INK)
    capsule(x, y, x + 24, y + 12, 7, INK)
    ellipse(x, y, 6, 6, RED)
    arc(x, y, 84, 84, -2.6, -1.9, 6, (120, 140, 200), 0.85)
    arc(x, y, 104, 104, -2.6, -1.9, 6, (120, 140, 200), 0.55)
    arc(x, y, 84, 84, -1.25, -0.55, 6, (120, 140, 200), 0.85)
    arc(x, y, 104, 104, -1.25, -0.55, 6, (120, 140, 200), 0.55)


def foreground():
    seed = 987654
    for _ in range(150):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % W
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % H
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        r = 2 + seed % 4
        ellipse(x, y, r, r, (255, 255, 255), 0.75)
    # sparkles near the lantern and bells
    for sx, sy in [(606, 700), (352, 716), (512, 752)]:
        capsule(sx - 16, sy, sx + 16, sy, 5, (255, 240, 190), 0.9)
        capsule(sx, sy - 16, sx, sy + 16, 5, (255, 240, 190), 0.9)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(buf[y * stride:(y + 1) * stride])

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        return out

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    sky()
    background()
    sleigh()
    santa()
    reindeer()
    alarm_clock()
    foreground()
    if len(sys.argv) > 1:
        out = sys.argv[1]
    elif os.path.isdir("/output") or os.access("/", os.W_OK):
        out = "/output/entry.png"
    else:
        out = "entry.png"
    size = write_png(out)
    print("wrote %s (%d bytes, %dx%d)" % (out, size, W, H))


if __name__ == "__main__":
    main()
