#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Piri Piri themes: a cat in 3D, drawn like a 16-bit game. 32 seconds of a cat's life at 60 pictures a second.
SCENE: bed (on her blue bedding), box (she hides and peeks), nap (asleep on a blanket) or sofa (she yawns).
LOOKS: the folder docs/ux/screen/piripiri with looks.py; CAT: its cat.c, compiled; WORK: a folder for the pictures.
    python tools/scenes/make_piripiri.py LOOKS CAT.exe WORK OUT.ozt [SCENE]"""
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FONTS, P, T, W, H, make, runs, save, theme   # noqa: E402

SECONDS, FPS = 32, 60
EDGE, CREAM, WARM = (53, 17, 15), (255, 246, 224), (255, 213, 138)
SLOT, COLON = (21, 52, 103, 134), 77                                      # the middle of each figure
# scene of looks.py, scene of cat.c; how far the clock is moved to the right, the line it stands on, date, temperature and weather icon; badge, Caps Lock, link, battery
PLACES = dict(bed=("loaf", "bed", 0, 100, 10, 136, 141, (8, 28), (46, 33), (96, 34), (124, 37)), box=("box", "box32", 83, 145, 60, 245, 249, (276, 6), (8, 8), (58, 9), (86, 12)),
              nap=("nap", "nap32", 0, 142, 10, 136, 141, (8, 6), (46, 11), (92, 8), (120, 8)), sofa=("sofa", "sofa32", 0, 82, 10, 136, 141, (8, 6), (46, 11), (96, 12), (124, 15)))
PLACES["toes"] = ("loaf", "bed32") + PLACES["bed"][2:]                       # the bed, with toes on her paws
PRINT, INK = (91, 48, 25), "#7d4b28"                                       # on the cardboard: brown, without an edge
SETS = ("012", "0123456789", "012345", "0123456789")
c565 = lambda c: (c[0] * 31 + 127) // 255 << 11 | (c[1] * 63 + 127) // 255 << 5 | (c[2] * 31 + 127) // 255


# ---------------------------------------------------------------- movement: (height in pixels, lean, how much of it is there)
def hop(ms):
    """A new figure drops in, bounces twice, and stands."""
    s = ms / 1000
    if s < .20:
        return -30 * (1 - (s / .20) ** 2), 0, min(8, 2 + ms // 16)
    s -= .20
    for long, high in ((.24, 9), (.15, 3)):
        if s < long:
            return -high * 4 * (s / long) * (1 - s / long), 0, 8
        s -= long
    return 0, 0, 8


CURVES = [(10, [hop(10 * i) for i in range(62)]),                                                      # 0 comes
          (10, [(3 * math.sin(min(1, i / 6) * math.pi) - 18 * max(0, i / 20 - .3) ** 1.5, 0, 8 if i < 12 else max(0, 8 - (i - 11))) for i in range(21)]),  # 1 goes: a dip, then up and away
          (30, [(0, 0, 8)]), (30, [(0, 0, 0)]),                                                       # 2, 3 there, not there
          (10, [(-7 * abs(math.sin(math.pi * i / 45)) * (1 - i / 225), 0, 8) for i in range(225)] + [(0, 0, 0)]),   # 4 the heart beats: it hops
          (16, [(-34 * (i / 70) ** .8, .10 * math.sin(i / 7), 8 if i < 45 else max(0, 8 - (i - 45) // 3)) for i in range(71)]),     # 5 small hearts fly up
          (40, [(0, 0, i) for i in range(1, 9)]), (30, [(0, 0, 8 - i) for i in range(1, 9)])]       # 6, 7 printed on the box: it comes and goes like ink


# ---------------------------------------------------------------- drawing without grey steps
def edged(mask, paint, thick=1):
    """mask: a 1-bit picture. -> {(x, y): colour} with a dark line round it."""
    x0, y0, x1, y1 = mask.getbbox()
    m, out = mask.load(), {}
    for y in range(max(0, y0 - thick), min(H, y1 + thick + 1)):
        for x in range(max(0, x0 - thick), min(W, x1 + thick)):
            if m[x, y]:
                out[x, y] = c565(paint(x, y))
            elif any(0 <= x + a < W and 0 <= y + b < H and m[x + a, y + b] for a in range(-thick, thick + 1) for b in range(-thick - 1, thick + 1) if abs(a) + abs(b) <= thick + 1):
                out[x, y] = c565(EDGE)
    return out


def text(xy, t, size, anchor="ms", font="Barlow-SemiBold"):
    m = Image.new("1", (W, H)); d = ImageDraw.Draw(m); d.fontmode = "1"
    d.text(xy, t, font=ImageFont.truetype(os.path.join(FONTS, font + ".ttf"), size), fill=1, anchor=anchor)
    return m


def drawn(rows, x, y, palette):
    """A small picture written down in letters, with the dark line round it."""
    m, c = Image.new("1", (W, H)), {}
    for j, row in enumerate(rows):
        for i, k in enumerate(row):
            if k != ".":
                m.putpixel((x + i, y + j), 1); c[x + i, y + j] = palette[k]
    return edged(m, lambda a, b: c[a, b], 1)


def part(px):
    xs, ys = [p[0] for p in px], [p[1] for p in px]
    return runs(lambda x, y: px.get((x, y)), (min(xs), min(ys), max(xs) + 1, max(ys) + 1))


def sprite(im, x, y):
    return {(x + i, y + j): c565(im.getpixel((i, j))[:3]) for j in range(im.height) for i in range(im.width) if im.getpixel((i, j))[3]}


two_tone = lambda split: lambda x, y: WARM if y >= split else CREAM
SKY = dict(Y=(255, 214, 92), O=(240, 164, 52), W=(255, 250, 238), G=(196, 208, 222), D=(140, 156, 180), B=(120, 200, 255), M=(255, 240, 190), S=(255, 255, 255))
SUN = ["......Y......", ".Y....Y....Y.", "..Y.......Y..", "....YYYYY....", "...YYYYYYY...", "...YYYYYYY...", "YY.YYYYYYY.YY", "...YYYYYOO...", "...YYYYOOO...", "....YOOOO....", "..Y.......Y..", ".Y....Y....Y.", "......Y......"]
MOON = ["....MMMM.....", "..MMMM.......", ".MMMM........", ".MMM.........", "MMMM.........", "MMMM.........", "MMMMM........", "MMMMMM....M..", ".MMMMMMMMMM..", ".OMMMMMMMMO..", "..OOMMMMOO...", "....OOOO....."]
CLOUD = [".....WWWW......", "...WWWWWWWW....", "..WWWWWWWWWWW..", ".WWWWWWWWWWWWW.", "WWWWWWWWWWWWWGG", "WWWWWWWWWWWWGGG", ".GGGGGGGGGGGGG."]


def laid(under, dx, dy, over_, ex, ey, w=16, h=13):
    g = [["."] * w for _ in range(h)]
    for rows, ax, ay in ((under, dx, dy), (over_, ex, ey)):
        for j, r in enumerate(rows):
            for i, k in enumerate(r):
                if k != "." and 0 <= j + ay < h and 0 <= i + ax < w:
                    g[j + ay][i + ax] = k
    return ["".join(r) for r in g]


ICONS = {(1, 3): SUN, (2,): MOON, (4,): laid(SUN, 4, -1, CLOUD, 0, 6), (5,): laid(MOON, 5, -1, CLOUD, 0, 6), (6,): laid([], 0, 0, CLOUD, 0, 3),
         (7,): ["...............", ".GGGGGGGGGGG...", "...............", "..WWWWWWWWWWWWW", "...............", "GGGGGGGGGGGG...", "...............", "...WWWWWWWWWWW.", "...............", ".GGGGGGGGGG...."],
         (8, 9, 10): laid(["..B...B...B..", "..B...B...B..", ".B...B...B...", ".B...B...B..."], 1, 9, CLOUD, 0, 0), (11,): laid([".S...S...S...", "...S...S...S.", ".S...S...S...", "...S...S....."], 1, 9, CLOUD, 0, 0),
         (12,): laid(["....YYY...", "...YYY....", "..YYYYY...", "....YY....", "...YY.....", "...Y......"], 3, 7, CLOUD, 0, 0)}


def frame(job):
    folder, cat, work, i, scene = job
    out = os.path.join(work, "%04d.png" % i)
    if os.path.exists(out):
        return out
    sys.path.insert(0, folder)
    import looks
    im = looks.without_clock(cat, PLACES[scene][0], i / FPS, os.path.join(work, "%04d.raw" % i), PLACES[scene][1])
    for (x, y), c in colon(scene).items():
        im.putpixel((x, y), c)
    im.save(out, compress_level=1)
    return out


def figure(scene, x, t):
    dx, base = PLACES[scene][2:4]
    if scene == "box":
        m = text((round(160 + (x - COLON) * .845), base), t, 46)              # smaller: clear of her paws
        q = m.load()
        return {(i, j): c565(PRINT) for j in range(H) for i in range(W) if q[i, j]}
    return edged(text((x + dx, base), t, 58), two_tone(base - 17), 2)


def colon(scene="bed"):
    back = lambda v: ((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31)
    return {k: back(v) for k, v in figure(scene, COLON, ":").items()}


def hard(font):
    """Letters without grey steps, with room for the dark line round them."""
    font.glyphs = [(w, bytes((0xF0 if b >> 4 > 7 else 0) | (0x0F if b & 15 > 7 else 0) for b in d)) for w, d in font.glyphs]
    return T.padded(font, side=0)


def main(folder, cat, work, out, scene="bed"):
    _, _, _, base, x_date, x_temp, x_sky, (bx, by), (cx, cy), (lx, ly), (ex, ey) = PLACES[scene]
    t0 = time.time()
    folder, cat, work = (os.path.abspath(p) for p in (folder, cat, work))
    os.makedirs(work, exist_ok=True)
    sys.path.insert(0, folder)
    import looks
    n = SECONDS * FPS
    with ProcessPoolExecutor(6) as pool:
        paths = list(pool.map(frame, [(folder, cat, work, i, scene) for i in range(n)], chunksize=16))
    print("%.0f s for the pictures" % (time.time() - t0), flush=True)
    kept = os.path.join(work, "film.ozf")                                    # packing takes a minute and a half; delete it when the pictures change
    if not os.path.exists(kept):
        with open(kept, "wb") as f:
            f.write(make(paths, FPS, 60))
    with open(kept, "rb") as f:
        film = f.read()
    live = []
    for i, ds in enumerate(SETS):
        for d in ds:
            live.append(P.Part(i, (int(d),), part(figure(scene, SLOT[i], d)), 0, (6, 7) if scene == "box" else (0, 1), (150 + 110 * (3 - i), 110 * (3 - i))))
    heart = sprite(looks.heart(26, 0, 1), bx, by)
    bright = sprite(looks.heart(26, 0, 0), bx, by)
    live += [P.Part(P.COUNT, (1,), part(heart), 0, (2, 3)), P.Part(P.NEWS, (1,), part(bright), P.ONCE, (4, 4))]
    for k, (x, y, size, tone) in enumerate(((-6, -6, 10, 0), (24, -8, 12, 1), (8, -14, 11, 2), (32, 2, 9, 0))):                  # a new notification: small hearts fly up
        live.append(P.Part(P.NEWS, (1,), part({q: c for q, c in sprite(looks.heart(size, 0, tone), min(W - 14, bx + x), max(0, by + y)).items()}), P.ONCE, (5, 5), (90 * k, 0)))
    tag = Image.new("1", (W, H)); ImageDraw.Draw(tag).rounded_rectangle([cx, cy, cx + 40, cy + 16], 4, fill=1)
    word = text((cx + 20, cy + 13), "CAPS", 14).load()
    live.append(P.Part(P.CAPS, (1,), part(edged(tag, lambda x, y: EDGE if word[x, y] else (255, 214, 92) if y < cy + 11 else (240, 176, 62), 1)), 0, (0, 3)))
    blue = ["....B....", "....BB...", "B...B.B..", ".B..B..B.", "..B.B.B..", "...BBB...", "....B....", "...BBB...", "..B.B.B..", ".B..B..B.", "B...B.B..", "....BB...", "....B...."]
    for k in (1, 2, 3):
        px = drawn([r.replace("B", "W") for r in blue], lx, ly, SKY)
        px.update(edged(text((lx + 16, ly + 13), str(k), 15), lambda x, y: CREAM, 1))
        live.append(P.Part(P.LINK, (k,), part(px), 0, (0, 3)))
    wave = ["....WWWWWW....", "..WW......WW..", ".W..........W.", "W....WWWW....W", "...WW....WW...", "..W........W..", "......WW......", ".....WWWW.....", ".....WWWW.....", "......WW......"]
    live.append(P.Part(P.LINK, (4,), part(drawn(wave, lx, ly + 2, SKY)), 0, (0, 3)))
    cell = ["WWWWWWWWWWWWWWWW..", "W..............W..", "W.OOO..........WWW", "W.OOO..........W.W", "W.OOO..........W.W", "W.OOO..........WWW", "W..............W..", "WWWWWWWWWWWWWWWW.."]
    live.append(P.Part(P.BATTERY, (1,), part(drawn(cell, ex, ey, dict(SKY, O=(255, 90, 80)))), 0, (0, 3)))
    for sky, rows in ICONS.items():
        live.append(P.Part(P.SKY, sky, part(drawn(rows, x_sky, base + 8 - (2 if scene == "box" else 0), SKY)), 0, (0, 3)))
    fonts = []
    get = lambda a, b: T.font_from_file(os.path.join(FONTS, "Barlow-SemiBold.ttf"), 20, first=a, last=b, spacing=0)
    font = get(32, 90)
    font.glyphs += [(0, b"")] * (0xB0 - 91) + get(0xB0, 0xB0).glyphs
    fonts += [hard(font), hard(get(32, 57))]
    wide = lambda t: sum(T._glyph_width(fonts[0], 1, c) for c in t)
    cream, warm, y = T.hex565("#fff6e0"), T.hex565("#ffd58a"), base + 4 - (2 if scene == "box" else 0)
    day, heat = (T.hex565(INK),) * 2 if scene == "box" else (cream, warm)
    flags = T.F_TRANS | T.F_OUTLINE
    line = [T.Widget(T.T_WEEKDAY, x_date, y, 1, fg=day), T.Widget(T.T_DATE, x_date + wide("THU "), y, 1, fg=day, flags=3), T.Widget(T.T_VALUE, x_temp, y, 1, align=T.RIGHT, fg=heat, slot=24, text="\xb0"),
            T.Widget(T.T_VALUE, bx + 15, by + 1, 2, align=T.CENTRE, fg=cream, slot=30, flags=2)]
    for w in line:
        w.flags |= T.F_TRANS if scene == "box" and w.font == 1 else flags
    save(theme([(film, ())], (live, CURVES)) + line, fonts, out)
    print("%.0f s" % (time.time() - t0))


if __name__ == "__main__":
    main(*sys.argv[1:6])
