#!/usr/bin/env python3
"""One Image: a cat working the night shift at a convenience store.

Procedurally draws a 1024x1024 PNG with Pillow only (no external assets,
no fonts from disk, no network) and writes it to /output/entry.png.
The scene is rendered at 2x and downscaled for smooth edges.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2  # supersampling factor; all coordinates below are in 1024-space


def C(hexcolor):
    h = hexcolor.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# palette: fluorescent teal store against a deep-blue night
WALL = C("#17424d")
WALL_D = C("#0f323d")
FLOOR = C("#12333c")
CREAM = C("#fdf3d8")
INK = C("#1d2b33")
TEAL = C("#1fa8a0")
TEAL_D = C("#147a78")
CORAL = C("#ff6b57")
YELLOW = C("#ffc94d")
ORANGE = C("#f49b45")
ORANGE_D = C("#d97c2b")
ORANGE_L = C("#ffcf9e")
PINK = C("#ffb3a7")
NIGHT = C("#101d3d")
MOON = C("#ffe9a8")


class Canvas:
    def __init__(self):
        self.img = Image.new("RGB", (1024 * S, 1024 * S), WALL)
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def box(self, b):
        return [v * S for v in b]

    def rect(self, b, fill, outline=None, width=1):
        self.d.rectangle(self.box(b), fill=fill,
                         outline=outline, width=width * S)

    def rr(self, b, radius, fill, outline=None, width=1):
        self.d.rounded_rectangle(self.box(b), radius=radius * S, fill=fill,
                                 outline=outline, width=width * S)

    def ell(self, b, fill, outline=None, width=1):
        self.d.ellipse(self.box(b), fill=fill,
                       outline=outline, width=width * S)

    def poly(self, pts, fill, outline=None):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=fill,
                       outline=outline)

    def line(self, pts, fill, width=4):
        self.d.line([(x * S, y * S) for x, y in pts], fill=fill,
                    width=width * S, joint="curve")

    def arc(self, b, start, end, fill, width=4):
        self.d.arc(self.box(b), start, end, fill=fill, width=width * S)

    def text(self, xy, s, size, fill, anchor="mm"):
        try:
            font = ImageFont.load_default(size=size * S)
        except TypeError:
            font = ImageFont.load_default()
        self.d.text((xy[0] * S, xy[1] * S), s, font=font, fill=fill,
                    anchor=anchor)


def glow(cv, center, radius, color, alpha=70):
    """Soft radial glow pasted under the sharp drawing."""
    layer = Image.new("RGBA", cv.img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    cx, cy = center[0] * S, center[1] * S
    r = radius * S
    ld.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(60 * S))
    cv.img.paste(Image.alpha_composite(cv.img.convert("RGBA"), layer),
                 (0, 0))
    cv.d = ImageDraw.Draw(cv.img, "RGBA")


def background(cv):
    # wall with a subtle vertical gradient feel: two bands
    cv.rect([0, 0, 1024, 760], WALL)
    cv.rect([0, 0, 1024, 120], WALL_D)
    # floor
    cv.rect([0, 760, 1024, 1024], FLOOR)
    for i in range(-4, 14):
        cv.line([(i * 110, 1024), (i * 110 + 190, 760)], C("#1b4550"), 3)
    cv.line([(0, 760), (1024, 760)], C("#0a252e"), 6)
    # fluorescent tubes + glow
    glow(cv, (512, 90), 430, C("#bff3ec"), 55)
    for x in (150, 512, 874):
        cv.rr([x - 130, 52, x + 130, 78], 13, C("#eafffb"))
        cv.rr([x - 130, 52, x + 130, 66], 13, C("#ffffff"))
        cv.line([(x - 90, 52), (x - 90, 18)], INK, 5)
        cv.line([(x + 90, 52), (x + 90, 18)], INK, 5)


def window(cv):
    # left window onto the night street
    cv.rr([46, 140, 330, 520], 18, NIGHT, outline=C("#0a252e"), width=10)
    rng = random.Random(3)
    for _ in range(46):
        x, y = rng.uniform(66, 312), rng.uniform(160, 470)
        r = rng.uniform(1.5, 3.5)
        cv.ell([x - r, y - r, x + r, y + r], (255, 255, 255, 190))
    # crescent moon
    cv.ell([238, 168, 308, 238], MOON)
    cv.ell([262, 158, 324, 228], NIGHT)
    # distant rooftops
    cv.poly([(56, 510), (56, 440), (130, 440), (130, 470), (205, 470),
             (205, 425), (320, 425), (320, 510)], C("#0a1430"))
    for x, y in [(82, 462), (105, 485), (160, 488), (238, 452), (282, 478)]:
        cv.rect([x, y, x + 13, y + 16], (255, 201, 77, 220))
    # mullions
    cv.line([(188, 140), (188, 520)], C("#0a252e"), 9)
    cv.line([(46, 330), (330, 330)], C("#0a252e"), 9)
    # neon OPEN sign hanging in the window
    glow(cv, (188, 282), 105, CORAL, 60)
    cv.rr([104, 246, 272, 318], 16, (20, 16, 40, 235),
          outline=CORAL, width=5)
    cv.text((188, 284), "OPEN", 46, C("#ffd9d2"))
    cv.line([(128, 246), (140, 214)], INK, 4)
    cv.line([(248, 246), (236, 214)], INK, 4)


def shelves(cv):
    # right-hand snack shelves
    cv.rr([668, 150, 982, 560], 14, C("#0d2c36"), outline=C("#0a252e"),
          width=8)
    rng = random.Random(11)
    packet_colors = [CORAL, YELLOW, TEAL, C("#7ec8e3"), C("#b388eb"),
                     C("#8fd14f"), C("#ff9ecb")]
    for row, y in enumerate((196, 308, 420)):
        # shelf board
        cv.rect([682, y + 78, 968, y + 92], C("#e8dcc0"))
        x = 692
        while x < 930:
            w = rng.choice([34, 40, 46])
            h = rng.choice([58, 66, 72])
            col = packet_colors[rng.randrange(len(packet_colors))]
            if row == 1 and x % 3 == 0:  # bottles on the middle shelf
                cv.rr([x + 6, y + 78 - h, x + w - 6, y + 78], 8, col)
                cv.rect([x + w // 2 - 6, y + 66 - h, x + w // 2 + 6,
                         y + 80 - h], INK)
                cv.rect([x + 10, y + 40, x + w - 10, y + 58], CREAM)
            else:  # snack packets / boxes with a crimped top and a stripe
                cv.rr([x, y + 78 - h, x + w, y + 78], 6, col)
                cv.rect([x + 3, y + 82 - h, x + w - 3, y + 90 - h],
                        (0, 0, 0, 45))
                cv.poly([(x + 4, y + 62), (x + w - 4, y + 40),
                         (x + w - 4, y + 56), (x + 4, y + 78)],
                        (255, 255, 255, 150))
                cv.ell([x + w / 2 - 8, y + 78 - h + 16,
                        x + w / 2 + 8, y + 78 - h + 32], (255, 255, 255, 210))
            x += w + 9
    cv.text((825, 176), "SNACKS", 30, CREAM)


def clock(cv):
    cx, cy, r = 512, 148, 46
    cv.ell([cx - r, cy - r, cx + r, cy + r], CREAM, outline=INK, width=8)
    for k in range(12):
        a = math.radians(k * 30)
        x1, y1 = cx + 32 * math.sin(a), cy - 32 * math.cos(a)
        x2, y2 = cx + 39 * math.sin(a), cy - 39 * math.cos(a)
        cv.line([(x1, y1), (x2, y2)], INK, 5 if k % 3 == 0 else 3)
    # 3:00 exactly -- deep into the shift
    cv.line([(cx, cy), (cx + 27, cy)], INK, 8)          # hour hand on 3
    cv.line([(cx, cy), (cx, cy - 34)], CORAL, 6)        # minute hand on 12
    cv.ell([cx - 7, cy - 7, cx + 7, cy + 7], INK)


def cat(cv):
    """The cashier: an orange tabby, awake out of professional pride."""
    cx = 430  # centre of the cat
    # tail curling up beside the till, striped, tip twitching
    tail = [(cx + 140, 720), (cx + 205, 655), (cx + 222, 565),
            (cx + 205, 490)]
    cv.line(tail, ORANGE, 30)
    cv.line([(cx + 218, 590), (cx + 214, 545)], ORANGE_D, 32)
    cv.line([(cx + 210, 520), (cx + 205, 490)], ORANGE_L, 30)
    # body in a teal uniform vest
    cv.ell([cx - 165, 470, cx + 165, 790], ORANGE)
    cv.poly([(cx - 165, 560), (cx + 165, 560), (cx + 150, 790),
             (cx - 150, 790)], TEAL)
    cv.poly([(cx - 48, 545), (cx + 48, 545), (cx, 665)], CREAM)  # shirt V
    cv.line([(cx - 48, 545), (cx, 665), (cx + 48, 545)], TEAL_D, 8)
    cv.ell([cx - 9, 578, cx + 9, 596], CORAL)  # one heroic button
    # ears
    for sgn in (-1, 1):
        ex = cx + sgn * 118
        cv.poly([(ex - 62, 330), (ex + sgn * 6, 196), (ex + 66, 322)], ORANGE)
        cv.poly([(ex - 34, 322), (ex + sgn * 4, 238), (ex + 40, 314)], PINK)
    # head
    cv.ell([cx - 168, 268, cx + 168, 580], ORANGE)
    # tabby stripes on the forehead and cheeks
    for dx in (-64, 0, 64):
        cv.line([(cx + dx, 288), (cx + dx, 338)], ORANGE_D, 13)
    for sgn in (-1, 1):
        cv.line([(cx + sgn * 150, 420), (cx + sgn * 112, 436)], ORANGE_D, 11)
        cv.line([(cx + sgn * 152, 468), (cx + sgn * 114, 474)], ORANGE_D, 11)
    # muzzle
    cv.ell([cx - 88, 452, cx + 88, 562], ORANGE_L)
    # sleepy half-lidded eyes: heavy lids, tiny shine
    for sgn in (-1, 1):
        ex = cx + sgn * 72
        cv.ell([ex - 34, 398, ex + 34, 458], C("#2c2118"))
        cv.ell([ex - 36, 392, ex + 36, 436], ORANGE)       # drooping lid
        cv.arc([ex - 36, 392, ex + 36, 446], 15, 165, ORANGE_D, 7)
        cv.ell([ex + 6, 438, ex + 18, 450], (255, 255, 255, 235))
        # eye bags of a veteran
        cv.arc([ex - 30, 452, ex + 30, 488], 25, 155, ORANGE_D, 5)
    # nose + flat, unimpressed mouth
    cv.poly([(cx - 17, 478), (cx + 17, 478), (cx, 498)], C("#e56b7a"))
    cv.line([(cx, 498), (cx, 512)], INK, 5)
    cv.arc([cx - 42, 496, cx, 532], 20, 130, INK, 6)
    cv.arc([cx, 496, cx + 42, 532], 50, 160, INK, 6)
    # whiskers, drooping with fatigue
    for sgn in (-1, 1):
        for dy, droop in ((-14, 6), (4, 16), (22, 28)):
            cv.line([(cx + sgn * 70, 492 + dy),
                     (cx + sgn * 196, 492 + dy + droop)], (255, 255, 255, 200), 5)
    # little work cap, worn at a tired angle
    cv.poly([(cx - 128, 300), (cx + 118, 272), (cx + 96, 214),
             (cx - 92, 238)], TEAL_D)
    cv.rr([cx - 150, 288, cx + 150, 322], 16, TEAL)
    cv.ell([cx - 24, 238, cx + 24, 282], YELLOW)  # cap badge
    cv.text((cx, 261), "24", 26, INK)
    # name tag: the joke in miniature
    cv.rr([cx + 58, 596, cx + 152, 640], 8, CREAM, outline=INK, width=4)
    cv.text((cx + 105, 619), "MISO", 28, INK)
    # left arm reaching to the coffee cup on the counter -- fuel
    cv.line([(cx - 140, 625), (cx + 28, 712)], ORANGE, 50)


def counter_and_till(cv):
    # checkout counter across the foreground
    cv.rect([0, 742, 1024, 1024], C("#e8dcc0"))
    cv.rect([0, 742, 1024, 786], TEAL_D)
    cv.rect([0, 786, 1024, 800], C("#cbb98f"))
    for x in range(60, 1024, 150):  # counter front panels
        cv.rr([x, 838, x + 108, 968], 12, C("#dccdaa"))
    # paw-print logo medallion on the counter front
    cv.ell([452, 828, 572, 948], TEAL, outline=TEAL_D, width=6)
    cv.ell([488, 886, 536, 926], CREAM)
    for dx, dy in ((-38, -22), (-13, -36), (13, -36), (38, -22)):
        cv.ell([512 + dx - 11, 888 + dy - 14, 512 + dx + 11, 888 + dy + 14],
               CREAM)
    # shopping basket waiting in the foreground, bottom right
    cv.poly([(796, 884), (972, 884), (946, 1006), (822, 1006)], CORAL)
    cv.rr([786, 862, 982, 892], 10, C("#e0523f"))
    for x in range(830, 950, 30):
        cv.line([(x, 898), (x - 8, 992)], (0, 0, 0, 55), 7)
    cv.arc([838, 796, 930, 884], 180, 360, INK, 9)  # basket handle
    cv.rr([846, 840, 886, 880], 7, YELLOW)          # something already in it
    cv.rr([894, 834, 926, 880], 7, TEAL)
    # conveyor belt on the left with tonight's shopping
    cv.rr([36, 700, 392, 762], 14, C("#26343c"))
    for x in range(56, 380, 36):
        cv.line([(x, 706), (x, 756)], C("#3a4c56"), 5)
    # a tin of fish, a milk carton, an onigiri
    cv.rr([86, 648, 168, 706], 10, C("#7ec8e3"), outline=INK, width=4)
    cv.ell([104, 662, 150, 690], CREAM)
    cv.poly([(150, 676), (166, 662), (166, 690)], CREAM)
    cv.ell([112, 670, 120, 678], INK)
    cv.poly([(196, 706), (196, 632), (222, 606), (262, 632), (262, 706)],
            CREAM, outline=INK)
    cv.rect([196, 652, 262, 706], C("#ff9ecb"))
    cv.ell([216, 668, 244, 696], (255, 255, 255, 220))
    cv.poly([(288, 706), (326, 634), (364, 706)], CREAM, outline=INK)
    cv.rect([310, 670, 342, 706], C("#22303a"))
    # the cashier's coffee, steaming on the counter, paw wrapped round it
    cv.poly([(438, 646), (502, 646), (492, 742), (448, 742)], CREAM,
            outline=INK)
    cv.rr([432, 628, 508, 650], 8, CORAL)
    cv.rect([442, 682, 498, 708], CORAL)
    cv.ell([458, 686, 482, 704], (255, 255, 255, 220))
    for dx in (-18, 12):  # steam curls rising off the lid
        cv.arc([452 + dx, 576, 484 + dx, 620], 200, 340,
               (255, 255, 255, 200), 6)
    cv.ell([424, 700, 500, 752], ORANGE)  # paw over the cup
    for dx in (-20, 4):
        cv.line([(462 + dx, 716), (462 + dx, 736)], ORANGE_D, 6)
    # scanner plate the cat's paw rests on, laser on
    cv.rr([596, 706, 736, 762], 12, C("#26343c"))
    cv.rr([622, 716, 710, 748], 8, C("#5a1f24"))
    glow(cv, (666, 730), 60, CORAL, 80)
    for dx in (-26, 0, 26):
        cv.line([(666 + dx, 718), (666 + dx, 746)], C("#ff4d4d"), 5)
    # the cat's right paw, planted on the scanner like a professional
    cv.line([(560, 630), (648, 706)], ORANGE, 54)
    cv.ell([612, 682, 706, 748], ORANGE)
    for dx in (-26, 0, 26):  # toe beans
        cv.line([(659 + dx, 706), (659 + dx, 728)], ORANGE_D, 6)
    # till / register on the right
    cv.rr([748, 586, 972, 762], 16, C("#31424d"), outline=INK, width=5)
    cv.rr([772, 478, 948, 600], 14, C("#26343c"), outline=INK, width=5)
    cv.rr([788, 494, 932, 584], 10, C("#bff3ec"))
    cv.text((860, 528), "TOTAL", 30, TEAL_D)
    cv.text((860, 562), "3.00", 44, INK)
    for r in range(3):  # keypad
        for c in range(5):
            col = [CREAM, YELLOW, TEAL, CORAL][(r + c) % 4]
            cv.rr([772 + c * 38, 612 + r * 34, 800 + c * 38, 638 + r * 34],
                  6, col)
    cv.rr([772, 718, 948, 748], 8, C("#1b2830"))  # cash drawer slit
    # an absurdly long receipt draping down the front of the till
    pts = []
    for t in range(0, 101, 4):
        x = 938 + 22 * math.sin(t / 13.0)
        y = 492 + t * 2.45
        pts.append((x, y))
    cv.line(pts, CREAM, 34)
    for t in range(10, 98, 13):
        x = 938 + 22 * math.sin(t / 13.0)
        y = 492 + t * 2.45
        cv.line([(x - 10, y), (x + 10, y)], C("#9aa7ad"), 4)


def finishing(cv):
    # sleepy Zzz drifting from the cap
    for (x, y, size) in [(622, 330, 32), (648, 282, 44)]:
        cv.text((x, y), "Z", size, (191, 232, 226, 220))
    # soft vignette so the fluorescent centre pops
    vig = Image.new("L", cv.img.size, 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-260 * S, -200 * S, 1284 * S, 1224 * S], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(180 * S))
    dark = Image.new("RGB", cv.img.size, C("#06181f"))
    cv.img = Image.composite(cv.img, dark, vig)
    cv.d = ImageDraw.Draw(cv.img, "RGBA")


def main():
    cv = Canvas()
    background(cv)
    window(cv)
    shelves(cv)
    clock(cv)
    cat(cv)
    counter_and_till(cv)
    finishing(cv)
    out = cv.img.resize((1024, 1024), Image.LANCZOS)
    path = "/output/entry.png"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        out.save(path, optimize=True)
    except OSError:
        out.save("entry.png", optimize=True)
        path = "entry.png"
    print(f"wrote {path}: 1024x1024, {os.path.getsize(path)} bytes")


if __name__ == "__main__":
    main()
