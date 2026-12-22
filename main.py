#!/usr/bin/env python3
"""One Image: a cat working the night shift at a convenience store.

Pure standard library only: a tiny software rasterizer draws the scene
into an RGB framebuffer and a hand-rolled PNG encoder (zlib + struct)
writes a 1024x1024 PNG. No third-party packages, no font files, no
asset reads, no network -- it runs anywhere Python 3 does.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
BUF = bytearray(W * H * 3)


def C(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


WALL, WALL_D, FLOOR = C("#17424d"), C("#0f323d"), C("#12333c")
CREAM, INK = C("#fdf3d8"), C("#1d2b33")
TEAL, TEAL_D = C("#1fa8a0"), C("#147a78")
CORAL, YELLOW = C("#ff6b57"), C("#ffc94d")
ORANGE, ORANGE_D, ORANGE_L = C("#f49b45"), C("#d97c2b"), C("#ffcf9e")
PINK, NIGHT, MOON = C("#ffb3a7"), C("#101d3d"), C("#ffe9a8")
DARK = C("#0a252e")


def _row(y, x0, x1, col, alpha=255):
    """Fill one horizontal span, alpha-blending when needed."""
    if y < 0 or y >= H:
        return
    x0 = max(0, int(round(x0)))
    x1 = min(W - 1, int(round(x1)))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        BUF[i:i + n * 3] = bytes(col) * n
    else:
        a = alpha / 255.0
        r, g, b = col
        for j in range(i, i + n * 3, 3):
            BUF[j] = int(BUF[j] * (1 - a) + r * a)
            BUF[j + 1] = int(BUF[j + 1] * (1 - a) + g * a)
            BUF[j + 2] = int(BUF[j + 2] * (1 - a) + b * a)


def rect(x0, y0, x1, y1, col, alpha=255):
    for y in range(int(y0), int(y1) + 1):
        _row(y, x0, x1, col, alpha)


def rrect(x0, y0, x1, y1, rad, col, alpha=255):
    rad = min(rad, (x1 - x0) / 2, (y1 - y0) / 2)
    for y in range(int(y0), int(y1) + 1):
        dy = 0
        if y < y0 + rad:
            dy = y0 + rad - y
        elif y > y1 - rad:
            dy = y - (y1 - rad)
        inset = rad - math.sqrt(max(0.0, rad * rad - dy * dy)) if dy else 0
        _row(y, x0 + inset, x1 - inset, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=255):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry if ry else 0
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _row(y, cx - dx, cx + dx, col, alpha)


def ring(cx, cy, rx, ry, width, col, alpha=255):
    steps = max(48, int(2 * math.pi * max(rx, ry)))
    for k in range(steps + 1):
        a = 2 * math.pi * k / steps
        ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                width / 2, width / 2, col, alpha)


def poly(pts, col, alpha=255):
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _row(y, xs[i], xs[i + 1], col, alpha)


def line(x1, y1, x2, y2, width, col, alpha=255):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist * 1.5))
    r = width / 2
    for k in range(steps + 1):
        t = k / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, col, alpha)


def polyline(pts, width, col, alpha=255):
    for a, b in zip(pts, pts[1:]):
        line(a[0], a[1], b[0], b[1], width, col, alpha)


def arc(cx, cy, rx, ry, start_deg, end_deg, width, col, alpha=255):
    steps = max(12, int(abs(end_deg - start_deg) * 1.2))
    prev = None
    for k in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * k / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], width, col, alpha)
        prev = p


def glow(cx, cy, radius, col, alpha=46):
    for i in range(10, 0, -1):
        ellipse(cx, cy, radius * i / 10, radius * i / 10, col,
                max(2, alpha // 10))


# 5x7 bitmap font (only the glyphs this scene needs)
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    " ": ["....."] * 7,
}


def text(cx, cy, s, scale, col, alpha=255):
    """Draw centred bitmap text; scale = pixels per font cell."""
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    y = cy - 7 * scale / 2
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, cell in enumerate(row):
                if cell == "#":
                    rect(x + gx * scale, y + gy * scale,
                         x + (gx + 1) * scale - 1, y + (gy + 1) * scale - 1,
                         col, alpha)
        x += 6 * scale


def background():
    rect(0, 0, W - 1, 760, WALL)
    rect(0, 0, W - 1, 120, WALL_D)
    rect(0, 760, W - 1, H - 1, FLOOR)
    for i in range(-4, 14):
        line(i * 110, 1024, i * 110 + 190, 760, 3, C("#1b4550"))
    line(0, 760, 1024, 760, 6, DARK)
    glow(512, 90, 430, C("#bff3ec"), 60)
    for x in (150, 512, 874):
        line(x - 90, 52, x - 90, 18, 5, INK)
        line(x + 90, 52, x + 90, 18, 5, INK)
        rrect(x - 130, 52, x + 130, 78, 13, C("#eafffb"))
        rrect(x - 130, 52, x + 130, 66, 7, (255, 255, 255))


def window():
    rrect(46, 140, 330, 520, 18, NIGHT)
    ring(188, 330, 142, 190, 2, NIGHT)  # keep corners tidy under frame
    rng = random.Random(3)
    for _ in range(46):
        x, y = rng.uniform(66, 312), rng.uniform(160, 470)
        r = rng.uniform(1.5, 3.5)
        ellipse(x, y, r, r, (255, 255, 255), 190)
    ellipse(273, 203, 35, 35, MOON)              # crescent moon
    ellipse(293, 193, 31, 31, NIGHT)
    poly([(56, 510), (56, 440), (130, 440), (130, 470), (205, 470),
          (205, 425), (320, 425), (320, 510)], C("#0a1430"))
    for x, y in [(82, 462), (105, 485), (160, 488), (238, 452), (282, 478)]:
        rect(x, y, x + 13, y + 16, YELLOW, 220)
    line(188, 140, 188, 520, 9, DARK)            # mullions
    line(46, 330, 330, 330, 9, DARK)
    rrect(46, 140, 330, 152, 6, DARK)
    rrect(46, 508, 330, 520, 6, DARK)
    rrect(46, 140, 58, 520, 6, DARK)
    rrect(318, 140, 330, 520, 6, DARK)
    glow(188, 282, 105, CORAL, 70)               # neon OPEN sign
    line(128, 246, 140, 214, 4, INK)
    line(248, 246, 236, 214, 4, INK)
    rrect(100, 244, 276, 320, 18, CORAL)          # neon tube border
    rrect(106, 250, 270, 314, 14, C("#141028"))
    rrect(112, 256, 264, 308, 10, CORAL, 90)     # inner neon glow
    rrect(116, 260, 260, 304, 8, C("#141028"))
    text(188, 284, "OPEN", 6, C("#ffd9d2"))


def shelves():
    rrect(668, 150, 982, 560, 14, C("#0d2c36"))
    rect(668, 150, 982, 162, DARK)
    rect(668, 548, 982, 560, DARK)
    rng = random.Random(11)
    colors = [CORAL, YELLOW, TEAL, C("#7ec8e3"), C("#b388eb"),
              C("#8fd14f"), C("#ff9ecb")]
    for row, y in enumerate((196, 308, 420)):
        rect(682, y + 78, 968, y + 92, C("#e8dcc0"))
        x = 692
        while x < 930:
            w = rng.choice([34, 40, 46])
            h = rng.choice([58, 66, 72])
            col = colors[rng.randrange(len(colors))]
            if row == 1 and x % 3 == 0:          # bottles
                rrect(x + 6, y + 78 - h, x + w - 6, y + 78, 8, col)
                rect(x + w // 2 - 6, y + 66 - h, x + w // 2 + 6,
                     y + 80 - h, INK)
                rect(x + 10, y + 40, x + w - 10, y + 58, CREAM)
            else:                                # snack packets
                rrect(x, y + 78 - h, x + w, y + 78, 6, col)
                rect(x + 3, y + 82 - h, x + w - 3, y + 90 - h,
                     (0, 0, 0), 45)
                poly([(x + 4, y + 62), (x + w - 4, y + 40),
                      (x + w - 4, y + 56), (x + 4, y + 78)],
                     (255, 255, 255), 150)
                ellipse(x + w / 2, y + 86 - h, 8, 8, (255, 255, 255), 210)
            x += w + 9
    text(825, 176, "SNACKS", 4, CREAM)


def clock():
    cx, cy, r = 512, 148, 46
    ellipse(cx, cy, r, r, CREAM)
    ring(cx, cy, r - 4, r - 4, 8, INK)
    for k in range(12):
        a = math.radians(k * 30)
        line(cx + 32 * math.sin(a), cy - 32 * math.cos(a),
             cx + 39 * math.sin(a), cy - 39 * math.cos(a),
             5 if k % 3 == 0 else 3, INK)
    line(cx, cy, cx + 27, cy, 8, INK)            # 3:00 -- deep in the shift
    line(cx, cy, cx, cy - 34, 6, CORAL)
    ellipse(cx, cy, 7, 7, INK)


def cat():
    """The cashier: an orange tabby, awake out of professional pride."""
    cx = 430
    polyline([(cx + 140, 720), (cx + 205, 655), (cx + 222, 565),
              (cx + 205, 490)], 30, ORANGE)      # striped tail
    line(cx + 218, 590, cx + 214, 545, 32, ORANGE_D)
    line(cx + 210, 520, cx + 205, 490, 30, ORANGE_L)
    ellipse(cx, 630, 165, 160, ORANGE)           # body in a teal vest
    poly([(cx - 165, 560), (cx + 165, 560), (cx + 150, 790),
          (cx - 150, 790)], TEAL)
    ellipse(cx, 575, 165, 55, TEAL)              # rounded shoulders
    poly([(cx - 48, 545), (cx + 48, 545), (cx, 665)], CREAM)
    polyline([(cx - 48, 545), (cx, 665), (cx + 48, 545)], 8, TEAL_D)
    ellipse(cx, 587, 9, 9, CORAL)                # one heroic button
    for sgn in (-1, 1):                          # ears
        ex = cx + sgn * 118
        poly([(ex - 62, 330), (ex + sgn * 6, 196), (ex + 66, 322)], ORANGE)
        poly([(ex - 34, 322), (ex + sgn * 4, 238), (ex + 40, 314)], PINK)
    ellipse(cx, 424, 168, 156, ORANGE)           # head
    for dx in (-64, 0, 64):                      # forehead stripes
        line(cx + dx, 288, cx + dx, 338, 13, ORANGE_D)
    for sgn in (-1, 1):                          # cheek stripes
        line(cx + sgn * 150, 420, cx + sgn * 112, 436, 11, ORANGE_D)
        line(cx + sgn * 152, 468, cx + sgn * 114, 474, 11, ORANGE_D)
    ellipse(cx, 507, 88, 55, ORANGE_L)           # muzzle
    for sgn in (-1, 1):                          # sleepy half-lidded eyes
        ex = cx + sgn * 72
        ellipse(ex, 428, 34, 30, C("#2c2118"))
        ellipse(ex, 414, 36, 22, ORANGE)         # drooping lid
        arc(ex, 419, 36, 27, 15, 165, 7, ORANGE_D)
        ellipse(ex + 12, 444, 6, 6, (255, 255, 255), 235)
        arc(ex, 470, 30, 18, 25, 155, 5, ORANGE_D)   # veteran eye bags
    poly([(cx - 17, 478), (cx + 17, 478), (cx, 498)], C("#e56b7a"))
    line(cx, 498, cx, 512, 5, INK)               # flat, unimpressed mouth
    arc(cx - 21, 514, 21, 18, 20, 130, 6, INK)
    arc(cx + 21, 514, 21, 18, 50, 160, 6, INK)
    for sgn in (-1, 1):                          # drooping whiskers
        for dy, droop in ((-14, 6), (4, 16), (22, 28)):
            line(cx + sgn * 70, 492 + dy, cx + sgn * 196,
                 492 + dy + droop, 5, (255, 255, 255), 200)
    poly([(cx - 128, 300), (cx + 118, 272), (cx + 96, 214),
          (cx - 92, 238)], TEAL_D)               # tired-angle work cap
    rrect(cx - 150, 288, cx + 150, 322, 16, TEAL)
    ellipse(cx, 260, 24, 22, YELLOW)
    text(cx, 261, "24", 4, INK)
    rrect(cx + 62, 560, cx + 162, 602, 8, CREAM)  # name tag, clear of arms
    text(cx + 112, 582, "MISO", 4, INK)
    line(cx - 140, 625, cx + 28, 712, 50, ORANGE)  # arm to the coffee


def counter_and_till():
    rect(0, 742, W - 1, H - 1, C("#e8dcc0"))     # checkout counter
    rect(0, 742, W - 1, 786, TEAL_D)
    rect(0, 786, W - 1, 800, C("#cbb98f"))
    for x in range(60, 1024, 150):
        rrect(x, 838, x + 108, 968, 12, C("#dccdaa"))
    ellipse(512, 888, 60, 60, TEAL)              # paw-print medallion
    ring(512, 888, 56, 56, 6, TEAL_D)
    ellipse(512, 906, 24, 20, CREAM)
    for dx, dy in ((-38, -22), (-13, -36), (13, -36), (38, -22)):
        ellipse(512 + dx, 888 + dy, 11, 14, CREAM)
    rrect(846, 840, 886, 880, 7, YELLOW)         # basket, bottom right
    rrect(894, 834, 926, 880, 7, TEAL)
    arc(884, 840, 46, 44, 180, 360, 9, INK)
    poly([(796, 884), (972, 884), (946, 1006), (822, 1006)], CORAL)
    rrect(786, 862, 982, 892, 10, C("#e0523f"))
    for x in range(830, 950, 30):
        line(x, 898, x - 8, 992, 7, (0, 0, 0), 55)
    rrect(36, 700, 392, 762, 14, C("#26343c"))   # conveyor belt
    for x in range(56, 380, 36):
        line(x, 706, x, 756, 5, C("#3a4c56"))
    rrect(86, 648, 168, 706, 10, C("#7ec8e3"))   # tin of fish
    ellipse(127, 676, 23, 14, CREAM)
    poly([(150, 676), (166, 662), (166, 690)], CREAM)
    ellipse(116, 674, 4, 4, INK)
    poly([(196, 706), (196, 632), (222, 606), (262, 632), (262, 706)],
         CREAM)                                  # milk carton
    rect(196, 652, 262, 706, C("#ff9ecb"))
    ellipse(230, 682, 14, 14, (255, 255, 255), 220)
    poly([(288, 706), (326, 634), (364, 706)], CREAM)  # onigiri
    rect(310, 670, 342, 706, C("#22303a"))
    poly([(438, 646), (502, 646), (492, 742), (448, 742)], CREAM)
    rrect(432, 628, 508, 650, 8, CORAL)          # the cashier's coffee
    rect(442, 682, 498, 708, CORAL)
    ellipse(470, 695, 12, 9, (255, 255, 255), 220)
    for dx in (-18, 12):                         # steam curls
        arc(468 + dx, 598, 16, 22, 200, 340, 6, (255, 255, 255), 200)
    ellipse(462, 726, 38, 26, ORANGE)            # paw wrapped round it
    for dx in (-20, 4):
        line(462 + dx, 716, 462 + dx, 736, 6, ORANGE_D)
    rrect(596, 706, 736, 762, 12, C("#26343c"))  # scanner, laser on
    rrect(622, 716, 710, 748, 8, C("#5a1f24"))
    glow(666, 730, 60, CORAL, 90)
    for dx in (-26, 0, 26):
        line(666 + dx, 718, 666 + dx, 746, 5, C("#ff4d4d"))
    line(560, 630, 648, 706, 54, ORANGE)         # paw planted on scanner
    ellipse(659, 715, 47, 33, ORANGE)
    for dx in (-26, 0, 26):
        line(659 + dx, 706, 659 + dx, 728, 6, ORANGE_D)
    rrect(748, 586, 972, 762, 16, C("#31424d"))  # till
    rrect(772, 478, 948, 600, 14, C("#26343c"))
    rrect(788, 494, 932, 584, 10, C("#bff3ec"))
    text(860, 522, "TOTAL", 4, TEAL_D)
    text(860, 558, "3.00", 6, INK)
    for r in range(3):                           # keypad
        for c in range(5):
            col = [CREAM, YELLOW, TEAL, CORAL][(r + c) % 4]
            rrect(772 + c * 38, 612 + r * 34, 800 + c * 38,
                  638 + r * 34, 6, col)
    rrect(772, 718, 948, 748, 8, C("#1b2830"))   # cash drawer slit
    pts = [(938 + 22 * math.sin(t / 13.0), 492 + t * 2.45)
           for t in range(0, 101, 4)]            # absurdly long receipt
    polyline(pts, 34, CREAM)
    for t in range(10, 98, 13):
        x = 938 + 22 * math.sin(t / 13.0)
        line(x - 10, 492 + t * 2.45, x + 10, 492 + t * 2.45, 4,
             C("#9aa7ad"))


def finishing():
    text(622, 330, "Z", 5, C("#bfe8e2"), 220)     # sleepy Zzz
    text(652, 278, "Z", 7, C("#bfe8e2"), 220)
    for i in range(28):                          # soft vignette edges
        a = int(90 * (1 - i / 28) ** 2)
        rect(0, i, W - 1, i, C("#06181f"), a)
        rect(0, H - 1 - i, W - 1, H - 1 - i, C("#06181f"), a)
        rect(i, 0, i, H - 1, C("#06181f"), a)
        rect(W - 1 - i, 0, W - 1 - i, H - 1, C("#06181f"), a)


def png_bytes():
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)                            # filter: none
        raw += BUF[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)  # 8-bit RGB
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    background()
    window()
    shelves()
    clock()
    cat()
    counter_and_till()
    finishing()
    data = png_bytes()
    candidates = []
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if out_dir:
        candidates.append(os.path.join(out_dir, "entry.png"))
    candidates.append("/output/entry.png")
    candidates.append("entry.png")
    last_err = None
    for path in candidates:
        try:
            parent = os.path.dirname(path)
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
            print("wrote %s: %dx%d, %d bytes" % (path, W, H, len(data)))
            return
        except OSError as err:
            last_err = err
    raise last_err


if __name__ == "__main__":
    main()
