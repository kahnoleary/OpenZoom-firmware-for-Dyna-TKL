# SPDX-License-Identifier: GPL-3.0-or-later
"""The lit sheets of Milled as tables for the screen's firmware.   python mill_pack.py SHAPES.json LIT_FOLDER [millart.h]
Step 3 of 3 (mill_shapes.py, mill_light.py). Writes firmware/screen/app/millart.h, which mill.h reads.

A picture ("sprite") is kept as rows of runs, in 16-bit words: for each row where it begins (counted from the picture's first word), then for each row the number of
runs, and for each run: pixels to leave out | pixels << 8 | 0x8000 if they are mixed; the colours; if mixed, how many sixteenths of the ground shine through, four pixels
a word. A mixed pixel is ground * n / 16 + colour."""
import base64
import json
import math
import os
import sys

from PIL import Image

here = os.path.dirname(os.path.abspath(__file__))
J, LIT = json.load(open(sys.argv[1])), sys.argv[2]
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(here, "..", "..", "..", "..", "firmware", "screen", "app", "millart.h")
W, H, METALS = 320, 172, ("silver", "gunmetal")                       # in the order of the looks: Glass, Calm
BAYER = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
F = J["figure"]; XS, FY = F["xs"], F["y"]
M = 3                                                                   # a figure's box reaches this far beyond it
FW, FH = F["w"] + 2 * M, F["h"] + 2 * M


def lin(v): return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
def enc(v): v = min(1, max(0, v)); return v * 12.92 if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055
def hexa(s): return [int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)]


class Sheet:
    """A lit picture: .px 0 to 255, .q in the panel's 16 bits with its fixed pattern of dots."""
    def __init__(self, metal, name):
        im = Image.open(os.path.join(LIT, metal, name + ".png")).convert("RGB")
        im.paste(im.crop((2, 0, 4, 344)), (0, 0)); im.paste(im.crop((636, 0, 638, 344)), (638, 0)); im.paste(im.crop((0, 2, 640, 4)), (0, 0)); im.paste(im.crop((0, 340, 640, 342)), (0, 342))   # the rim of the model
        self.px = im.resize((W, H), Image.Resampling.BOX).load()
        self.q = [[self.dot(self.px[x, y], x, y) for x in range(W)] for y in range(H)]

    @staticmethod
    def dot(c, x, y):
        t = (BAYER[(y & 3) * 4 + (x & 3)] - 7.5) / 16.5
        return tuple(min(m, max(0, round(v * m / 255 + t))) for v, m in zip(c, (31, 63, 31)))


def word(c): return c[0] << 11 | c[1] << 5 | c[2]


def sprite(rows):
    """rows of None or (colour, sixteenths of the ground) -> words"""
    head, body = [], []
    for r in rows:
        runs, x = [], 0
        while x < len(r):
            a = x
            while x < len(r) and r[x] is None: x += 1
            if x == len(r): break
            skip, b, mixed = x - a, x, r[x][1] > 0
            while x < len(r) and r[x] is not None and (r[x][1] > 0) == mixed and x - b < 127: x += 1
            runs.append((skip, r[b:x], mixed))
        head.append(len(rows) + len(body)); body.append(len(runs))
        for skip, px, mixed in runs:
            body += [skip | len(px) << 8 | (0x8000 if mixed else 0)] + [word(c) for c, _ in px]
            if mixed: body += [sum(g << 4 * k for k, (_, g) in enumerate(px[i:i + 4])) for i in range(0, len(px), 4)]
    assert max(head) < 65536
    return head + body


class Ground: pass


def far(p, q): return max(abs(a - b) for a, b in zip(p, q))


def solid(sheet, plate, x0, y0, w, h, least=4):
    """What differs from the plate, for a picture that always stands in this place."""
    rows = [[(sheet.q[y][x], 0) if far(sheet.px[x, y], plate.px[x, y]) >= least else None for x in range(x0, x0 + w)] for y in range(y0, y0 + h)]
    for r in rows:                                                      # single pixels are noise, and short gaps cost more than they save
        for x in range(1, w - 1):
            if r[x] and not r[x - 1] and not r[x + 1]: r[x] = None
        x = 0
        while x < w:
            if r[x] is None:
                b = x
                while x < w and r[x] is None: x += 1
                if 0 < b and x < w and x - b < 3:
                    y = rows.index(r)
                    for k in range(b, x): r[k] = (sheet.q[y0 + y][x0 + k], 0)
            else: x += 1
    return sprite(rows)


def loose(sheet, plate, x0, y0, w, h):
    """The same for one that can stand anywhere: its edges let the ground through."""
    rows = []
    for y in range(y0, y0 + h):
        r = []
        for x in range(x0, x0 + w):
            g = 16 - round((far(sheet.px[x, y], plate.px[x, y]) - 4) * 16 / 26); g = min(16, max(0, g))
            r.append(None if g == 16 else (tuple(min(m, max(0, a - (b * g >> 4))) for a, b, m in zip(sheet.q[y][x], plate.q[y][x], (31, 63, 31))), g))
        rows.append(r)
    return sprite(rows)


art, sprites, names = [], [], {}
def put(words, ox, oy, w, h, adv=0):
    sprites.append((len(art), ox, oy, w, h, adv)); art.extend(words)


def tight(sheet, plate, x0, y0, x1, y1):
    xs = [x for y in range(y0, y1) for x in range(x0, x1) if far(sheet.px[x, y], plate.px[x, y]) >= 6]; ys = [y for y in range(y0, y1) if any(far(sheet.px[x, y], plate.px[x, y]) >= 6 for x in range(x0, x1))]
    return min(xs), ys[0], max(xs) + 1, ys[-1] + 1


number_px = {}
for size, q in J["coin_no"].items():
    n = J["k"]; number_px[size] = Image.frombytes("L", (W * n, H * n), base64.b64decode(q["mask"])).resize((W, H), Image.Resampling.BOX).load()

plates, first, tables = [], [], []
CX, CY, CR = J["coin"]
for m in METALS:
    first.append(len(sprites)); order = lambda n: names.setdefault(n, len(sprites) - first[-1])
    plate, words, signs = (Sheet(m, n) for n in ("plate", "words", "signs"))
    plates.append(len(art)); art += [word(c) for r in plate.q for c in r]
    figs = {d: Sheet(m, "figure_" + d) for d in "0123456789-"}
    order("FIG")
    for i, most in enumerate((3, 10, 6, 10)):
        for d in "0123456789"[:most] + "-":
            put(solid(figs[d], plate, XS[i] - M, FY - M, FW, FH), 0, 0, FW, FH)
    order("COIN"); c = Sheet(m, "coin"); put(solid(c, plate, CX - CR - 4, CY - CR - 4, 2 * CR + 8, 2 * CR + 8), CX - CR - 4, CY - CR - 4, 2 * CR + 8, 2 * CR + 8)
    order("CAPS"); c = Sheet(m, "caps"); put(solid(c, plate, 12, 108, 296, 16), 12, 108, 296, 16)

    order("LETTER"); E = J["at"]
    for kind, sheet in (("words", words), ("signs", signs)):
        for name, (x, y, adv) in E[kind].items():
            # The bare metal under this one: the plate, which has nothing else than the colon and the seam. There, the other engraved sheet, or if that has something
            # in the same place, what lies between the metal at the four corners.
            x0, y0, x1, y1 = max(0, x - 3), max(0, y - (27 if kind == "words" else 32)), min(W, x + adv + 3), min(H, y + 3)
            other = signs if kind == "words" else words
            full = any(bx - 4 < x1 and bx + ba + 4 > x0 and by - 32 < y1 and by + 3 > y0 for bx, by, ba in E["signs" if kind == "words" else "words"].values())
            cs = [[sum(sheet.px[min(W - 1, max(0, cx + i)), min(H - 1, max(0, cy + j))][k] for i in (0, 1) for j in (0, 1)) / 4 for k in range(3)] for cx, cy in ((x0, y0), (x1 - 2, y0), (x0, y1 - 2), (x1 - 2, y1 - 2))]
            g = Ground(); g.px, q = {}, [[None] * W for _ in range(H)]
            for yy in range(y0, y1):
                for xx in range(x0, x1):
                    u, v = (xx - x0) / (x1 - x0), (yy - y0) / (y1 - y0)
                    bare = not (119 < xx < 144 and 32 < yy < 88) and not (10 < xx < 310 and 106 < yy < 127)
                    g.px[xx, yy] = plate.px[xx, yy] if bare else other.px[xx, yy] if not full else tuple((cs[0][k] * (1 - u) + cs[1][k] * u) * (1 - v) + (cs[2][k] * (1 - u) + cs[3][k] * u) * v for k in range(3))
                    if far(sheet.px[xx, yy], g.px[xx, yy]) < 9: g.px[xx, yy] = sheet.px[xx, yy]   # its grain is not part of the sign
                    q[yy][xx] = Sheet.dot(g.px[xx, yy], xx, yy)
            g.q = q
            if name == "wx_" + J["wx"][0]: order("WEATHER")
            if name == "link_" + J["links"][0]: order("LINK")
            a, b, c, d = tight(sheet, g, x0, y0, x1, y1); put(loose(sheet, g, a, b, c - a, d - b), a - x, b - y, c - a, d - b, adv)
    ink = tuple(round(v * k) for v, k in zip(hexa("#f4f8f6" if m == "silver" else "#0b1f19"), (31, 63, 31)))
    for size in ("big", "two", "three"):
        order("NO_" + size.upper()); q = J["coin_no"][size]; px = number_px[size]
        for ch, (x, y, adv) in q["at"].items():
            box = [(xx, yy) for yy in range(y - 30, y + 6) for xx in range(x - 4, x + adv + 4) if px[xx, yy] > 8]
            a, b, c, d = min(p[0] for p in box), min(p[1] for p in box), max(p[0] for p in box) + 1, max(p[1] for p in box) + 1
            rows = [[None if (g := 16 - round(px[xx, yy] * 16 / 255)) == 16 else (tuple(round(v * (16 - g) / 16) for v in ink), g) for xx in range(a, c)] for yy in range(b, d)]
            put(sprite(rows), a - x, b - y, c - a, d - b, adv)
    # light on the metal: what a glow of n/32 adds to it, 0 to 255 (light adds up before the eye's curve, colours after it)
    near = [sum(plate.px[x, y][k] for x in range(255, 262) for y in range(8, 70, 4)) / 112 / 255 for k in range(3)]
    call = [lin(v) for v in hexa("#2f86ff" if m == "silver" else "#ff5a30")]
    add = [round(255 * (enc(lin(b) + c * n / 32) - b)) for n in range(112) for b, c in zip(near, call)]
    # the cutter's tip: hot metal, by the square of the distance
    floor = [lin(v) for v in hexa("#2a2d2f" if m == "silver" else "#c9cccc")]; amber = [lin(v) for v in hexa("#ffb060")]
    hot = [round(255 * (enc(b + c * 2.2 * math.exp(-n / 26)) - enc(b))) for n in range(128) for b, c in zip(floor, amber)]
    tables.append((add, hot))

way = J["way"]
def cutter(d):
    """When the cutter reaches each pixel of a figure's box (0 to 253, odd: its edge; 255: never), and where it is at 65 moments (half pixels from the box)."""
    pts, lines = [], [[(x + M, y + M) for x, y in p] for p in way[d]]
    total = sum(math.dist(a, b) for p in lines for a, b in zip(p, p[1:])); gone = 0
    for p in lines:
        for a, b in zip(p, p[1:]):
            n = math.dist(a, b); k = max(1, math.ceil(n / .35))
            pts += [((gone + n * i / k) / total, a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(k)]; gone += n
        pts.append((gone / total, *p[-1]))
    out = []
    for y in range(FH):
        for x in range(FW):
            ds = [math.hypot(x + .5 - px, y + .5 - py) for _, px, py in pts]; least = min(ds); reach = max(F["t"] / 2, least + .15)
            out.append(255 if least > F["t"] / 2 + 3.2 else 2 * round(126 * next(s for (s, _, _), q in zip(pts, ds) if q <= reach)) + (least > F["t"] / 2 + .2))
    tip = [min(pts, key=lambda q: abs(q[0] - i / 64)) for i in range(65)]
    return out, [v for _, x, y in tip for v in (round(2 * x), round(2 * y))]
cuts = [cutter(d) for d in "0123456789-"]

dist = [min(255, round(2 * math.hypot(x + .5, y + .5))) for y in range(70) for x in range(70)]
letters = "".join(k for k in J["at"]["words"] if len(k) == 1)
def table(kind, name, v, line=24): return ["static const %s %s[%d] TH_FAR = {" % (kind, name, len(v))] + [",".join(map(str, v[i:i + line])) + "," for i in range(0, len(v), line)] + ["};"]
o = ["// Generated by docs/ux/screen/clock/mill_pack.py. Do not edit.", "// The pictures of Milled, the built-in clock: our own drawing, lit with Blender; the letters are Barlow (Copyright 2017 The Barlow Project",
     "// Authors, https://github.com/jpt/barlow), under the SIL Open Font License 1.1 (licenses/Barlow-OFL.txt)."]
o += ["#define ML_%s %du" % (k, v) for k, v in names.items()] + ["#define ML_SPRITES %du" % (len(sprites) // 2), '#define ML_LETTERS "%s"' % letters, "#define ML_FW %d" % FW, "#define ML_FH %d" % FH, "#define ML_FY %d" % (FY - M),
      "static const uint16_t ml_fx[4] TH_FAR = {%s};" % ", ".join(str(x - M) for x in XS), "static const uint32_t ml_plate[2] TH_FAR = {%d, %d};" % tuple(plates),
      "typedef struct {\n    uint32_t at;     // its first word in ml_art\n    int16_t  ox, oy; // of its box, from where it stands\n    uint16_t w;\n    uint8_t  h, adv;\n} ml_spr;",
      "static const ml_spr ml_sprs[2][ML_SPRITES] TH_FAR = {"]
half = len(sprites) // 2; assert len(sprites) == 2 * half and first == [0, half]
for k in (0, 1): o += ["    {" + ", ".join("{%d, %d, %d, %d, %d, %d}" % s for s in sprites[k * half:(k + 1) * half]) + "},"]
o += ["};"] + table("uint16_t", "ml_art", art) + table("uint8_t", "ml_cut", [v for c, _ in cuts for v in c], 40) + table("uint8_t", "ml_tip", [v for _, t in cuts for v in t], 40) + table("uint8_t", "ml_dist", dist, 40)
for k, name in enumerate(("ml_add", "ml_hot")): o += table("uint8_t", name, tables[0][k] + tables[1][k], 40)
open(OUT, "w", newline="\n").write("\n".join(o) + "\n")
print("%d sprites a metal, %d KB of pictures, %d KB of the cutter's way; file %d KB" % (half, 2 * len(art) // 1024, sum(len(c) for c, _ in cuts) // 1024, os.path.getsize(OUT) // 1024), names)
