#!/usr/bin/env python3
"""One Image: Rain Starts the Second the Laundry Goes Out.

A single-frame visual gag drawn by a deterministic, stdlib-only
program: the rain starts the instant the last shirt is pegged up, so
the owner holds the big umbrella over the laundry and takes the
downpour herself, deadpan, while the sun still shines on the other
half of the yard.

No network, no random, no clock, no model call, no Pillow: a small
scanline rasteriser renders at 2x and box-downscales, and a zlib
PNG writer emits the result. Writes /output/entry.png by default;
an optional argv[1] (or $MAKEFUN_OUTPUT_DIR) redirects it for local
testing only.
"""
import math
import os
import struct
import sys
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """RGB framebuffer with scanline-span shape fills (1024-space)."""

    def __init__(self, colour):
        self.px = bytearray(bytes(colour) * (W * H))

    def span(self, y, x0, x1, colour):
        y = int(round(y * SS))
        if y < 0 or y >= H:
            return
        x0 = max(0, int(round(x0 * SS)))
        x1 = min(W - 1, int(round(x1 * SS)))
        if x1 < x0:
            return
        row = y * W * 3
        self.px[row + x0 * 3:row + (x1 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, colour):
        for yy in range(int(y), int(y + h)):
            self.span(yy, x, x + w, colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, cx - dx, cx + dx, colour)

    def circle(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def poly(self, pts, colour):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i], nodes[i + 1], colour)

    def line(self, x1, y1, x2, y2, width, colour):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                        width / 2, colour)

    def drop(self, cx, cy, r, colour):
        """One fat first raindrop: round belly, pointed top."""
        self.circle(cx, cy, r, colour)
        self.poly([(cx - r * 0.82, cy - r * 0.35),
                   (cx + r * 0.82, cy - r * 0.35),
                   (cx + r * 0.18, cy - r * 2.1)], colour)
        self.circle(cx - r * 0.35, cy - r * 0.25, max(2, r * 0.28),
                    (235, 248, 255))

    def splash(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r * 0.3, colour)
        self.ellipse(cx, cy - 2, r * 0.62, r * 0.18, (140, 196, 236))


def downscale(canvas):
    out = bytearray(SIZE * SIZE * 3)
    src = canvas.px
    for y in range(SIZE):
        for x in range(SIZE):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * W + x * SS) * 3
                for dx in range(SS):
                    o = base + dx * 3
                    acc[0] += src[o]
                    acc[1] += src[o + 1]
                    acc[2] += src[o + 2]
            o = (y * SIZE + x) * 3
            n = SS * SS
            out[o] = acc[0] // n
            out[o + 1] = acc[1] // n
            out[o + 2] = acc[2] // n
    return bytes(out)


def write_png(path, rgb):
    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + rgb[y * SIZE * 3:(y + 1) * SIZE * 3]
                   for y in range(SIZE))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


INK = (38, 42, 58)
DROP = (86, 164, 226)


def canopy(c, cx, cy, rx, ry, colour):
    pts = []
    for i in range(41):
        a = math.pi - math.pi * i / 40
        pts.append((cx + rx * math.cos(a), cy - ry * math.sin(a)))
    c.poly(pts, colour)
    for i in range(7):  # scalloped rim
        x = cx - rx + (2 * rx) * (i + 0.5) / 7
        c.circle(x, cy, rx / 7.4, colour)


def draw_scene(c):
    # --- sky: grey-blue left, sun still shining on the right half ---
    for y in range(0, 770, 8):
        c.rect(0, y, SIZE, 8, mix((72, 124, 180), (168, 205, 232), y / 770))
    c.poly([(700, 0), (1024, 0), (1024, 770), (860, 770)], (250, 222, 140))
    c.poly([(770, 0), (1024, 0), (1024, 770), (940, 770)], (252, 236, 175))
    for a in range(0, 360, 30):  # sun rays
        r1, r2 = 78, 108
        c.line(912 + r1 * math.cos(math.radians(a)),
               118 + r1 * math.sin(math.radians(a)),
               912 + r2 * math.cos(math.radians(a)),
               118 + r2 * math.sin(math.radians(a)), 10, (250, 190, 60))
    c.circle(912, 118, 64, (252, 205, 80))
    c.circle(912, 118, 52, (253, 220, 110))

    # --- one dark cloud, parked exactly over the washing line ---
    for cx, cy, rx, ry in ((180, 128, 150, 78), (330, 96, 185, 92),
                           (490, 126, 150, 76), (330, 150, 265, 70)):
        c.ellipse(cx, cy, rx, ry, (52, 66, 92))
    for cx, cy, rx, ry in ((200, 112, 130, 62), (345, 82, 160, 76),
                           (480, 110, 125, 60)):
        c.ellipse(cx, cy, rx, ry, (78, 96, 128))

    # --- ground, sunny right / wet left ---
    c.rect(0, 762, SIZE, 262, (62, 152, 78))
    c.poly([(860, 762), (1024, 762), (1024, 1024), (940, 1024)], (96, 186, 92))
    c.rect(0, 762, SIZE, 14, (46, 124, 62))
    for cx, cy, rx in ((180, 930, 130), (470, 972, 160), (770, 940, 120)):
        c.ellipse(cx, cy, rx, 26, (120, 178, 214))  # fresh puddles
        c.ellipse(cx, cy - 4, rx * 0.7, 16, (160, 205, 232))
    for x, y in ((950, 830), (985, 880), (925, 905), (975, 790)):
        c.circle(x, y, 26, (74, 156, 84))  # dry-side bush
    for x, y in ((940, 815), (972, 862), (918, 892)):
        c.circle(x, y, 9, (244, 120, 140))

    # --- washing line and poles ---
    c.rect(58, 330, 16, 470, (110, 78, 52))
    c.rect(638, 330, 16, 470, (110, 78, 52))
    c.circle(66, 328, 14, (110, 78, 52))
    c.circle(646, 328, 14, (110, 78, 52))
    sag = [(66 + 580 * i / 24, 345 + 26 * math.sin(math.pi * i / 24))
           for i in range(25)]
    for (x1, y1), (x2, y2) in zip(sag, sag[1:]):
        c.line(x1, y1, x2, y2, 5, INK)

    # --- laundry: trousers, the white shirt, towel, socks ---
    c.poly([(108, 352), (192, 352), (186, 560), (158, 560), (150, 440),
            (142, 560), (114, 560)], INK)
    c.poly([(116, 360), (184, 360), (179, 548), (160, 548), (150, 446),
            (140, 548), (121, 548)], (64, 102, 178))
    shirt = [(248, 362), (212, 392), (238, 448), (262, 430), (262, 586),
             (368, 586), (368, 430), (392, 448), (418, 392), (382, 362),
             (348, 348), (282, 348)]
    c.poly([(x, y + 7) for x, y in shirt], INK)
    c.poly(shirt, (250, 250, 246))
    c.ellipse(315, 356, 34, 14, (214, 222, 228))  # collar shadow
    for cx, cy, r in ((300, 452, 17), (342, 505, 13), (282, 535, 10)):
        c.circle(cx, cy, r, (168, 196, 220))  # already spotted!
    c.rect(428, 358, 92, 196, INK)
    c.rect(436, 366, 76, 180, (244, 244, 238))
    for i, col in enumerate(((226, 84, 84), (250, 190, 60), (84, 170, 120))):
        c.rect(436, 392 + i * 52, 76, 26, col)
    for x, col in ((542, (250, 190, 60)), (592, (226, 120, 160))):
        c.poly([(x, 362), (x + 38, 362), (x + 38, 452), (x + 58, 486),
                (x + 44, 516), (x, 500)], INK)
        c.poly([(x + 6, 368), (x + 32, 368), (x + 32, 450), (x + 50, 482),
                (x + 40, 506), (x + 6, 492)], col)
    for x in (122, 168, 262, 356, 444, 496, 548, 598):  # pegs
        c.rect(x, 336, 13, 34, (250, 205, 70))
        c.rect(x, 336, 13, 9, (226, 160, 40))

    # --- the umbrella: held over the laundry, not the owner ---
    canopy(c, 442, 302, 348, 186, INK)
    canopy(c, 442, 294, 336, 178, (222, 44, 56))
    for t in (-0.66, -0.33, 0.0, 0.33, 0.66):  # panel seams
        c.line(442, 128, 442 + 328 * t, 288, 6, (176, 28, 42))
    c.line(442, 116, 442, 82, 9, INK)  # tip
    c.circle(442, 78, 10, (250, 205, 70))
    c.line(442, 288, 664, 502, 11, INK)  # shaft to her hand

    # --- owner: outside her own umbrella, taking the rain ---
    c.poly([(748, 800), (792, 800), (788, 948), (752, 948)], (52, 62, 96))
    c.poly([(822, 800), (866, 800), (872, 948), (828, 948)], (52, 62, 96))
    c.ellipse(764, 958, 42, 17, (38, 42, 58))  # shoes in the puddle
    c.ellipse(856, 958, 42, 17, (38, 42, 58))
    c.ellipse(810, 700, 108, 138, INK)  # torso outline
    c.ellipse(810, 694, 100, 130, (36, 148, 150))
    for cx, cy, rx, ry in ((772, 640, 34, 52), (848, 706, 30, 58),
                           (800, 770, 44, 34)):  # soaked patches
        c.ellipse(cx, cy, rx, ry, (28, 116, 122))
    c.line(742, 612, 664, 502, 44, (36, 148, 150))  # raised arm
    c.circle(664, 502, 24, (244, 196, 160))  # hand gripping shaft
    c.line(884, 630, 922, 742, 42, (36, 148, 150))  # lowered arm
    c.circle(924, 752, 23, (244, 196, 160))
    c.rect(916, 752, 13, 36, (250, 205, 70))  # one peg left over
    c.circle(810, 472, 100, INK)  # head outline
    c.circle(810, 466, 93, (244, 196, 160))
    c.ellipse(810, 392, 96, 50, (74, 48, 36))  # wet hair cap
    for x in (726, 744, 876, 894):  # dripping strands
        c.line(x, 408, x + (6 if x < 810 else -6), 500, 17, (74, 48, 36))
        c.drop(x + (8 if x < 810 else -8), 522, 8, DROP)
    for cx in (768, 852):  # eyes, glaring up at the cloud
        c.ellipse(cx, 482, 21, 25, (255, 255, 255))
        c.circle(cx - 7, 472, 10, INK)
        c.circle(cx - 10, 468, 3, (255, 255, 255))
    c.line(740, 440, 792, 450, 10, INK)  # one brow up...
    c.line(826, 454, 878, 446, 10, INK)  # ...one brow flat
    c.line(812, 494, 804, 518, 7, (214, 150, 110))  # nose
    c.drop(802, 534, 10, DROP)  # the drop on her nose
    c.line(780, 548, 840, 548, 9, INK)  # deadpan mouth, inside the chin
    c.line(780, 548, 772, 540, 8, INK)
    c.line(840, 548, 848, 540, 8, INK)
    c.ellipse(742, 528, 17, 11, (240, 150, 140))
    c.ellipse(880, 528, 17, 11, (240, 150, 140))

    # --- empty basket at her feet, one sock escaped ---
    c.poly([(540, 856), (680, 856), (656, 952), (564, 952)], (196, 148, 88))
    for i in range(4):
        c.line(552 + i * 8, 880 + i * 20, 668 - i * 8, 880 + i * 20,
               6, (160, 112, 60))
    c.ellipse(610, 856, 72, 16, (222, 178, 116))
    c.poly([(596, 830), (634, 830), (634, 884), (656, 908), (640, 932),
            (596, 916)], (250, 190, 60))

    # --- first fat drops: on the umbrella, on her, nowhere sunny ---
    for cx, cy, r in ((84, 300, 13), (128, 420, 11), (700, 330, 14),
                      (742, 252, 11), (700, 452, 10), (676, 600, 11),
                      (640, 700, 9), (806, 300, 12), (884, 368, 11)):
        c.drop(cx, cy, r, DROP)
    for x, y in ((120, 520), (205, 640), (700, 560), (760, 300),
                 (300, 700), (660, 760), (880, 620)):
        c.line(x, y, x - 16, y + 52, 7, (140, 196, 236))  # streaks
    for cx, cy in ((250, 190), (442, 132), (600, 210), (180, 930),
                   (470, 972), (770, 940)):
        c.splash(cx, cy, 22, (210, 238, 255))


def main():
    out = None
    if len(sys.argv) > 1:
        out = sys.argv[1]
    elif os.environ.get("MAKEFUN_OUTPUT_DIR"):
        out = os.path.join(os.environ["MAKEFUN_OUTPUT_DIR"], "entry.png")
    else:
        out = "/output/entry.png"
    canvas = Canvas((140, 185, 220))
    draw_scene(canvas)
    write_png(out, downscale(canvas))


if __name__ == "__main__":
    main()
