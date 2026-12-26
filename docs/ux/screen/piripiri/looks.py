#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Four looks for the theme Piri Piri: the 3D cat of cat.c on backgrounds drawn like those of a 16-bit game, with turning hearts and the clock.
    python looks.py CAT.exe FONTFOLDER OUTFOLDER [first last]      pictures 0 to 239 of each look: 8 seconds, 30 a second"""
import math
import os
import random
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool

from PIL import Image, ImageDraw, ImageFont

W, H, N, FPS = 320, 172, 240, 30
SCENES = ("nap", "sofa", "box", "loaf")
LINE = (53, 17, 15)
hexa = lambda c: tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def strokes(d, r, n, box, angle, length, colours, spread=.12, wide=1):
    x0, y0, x1, y1 = box
    for _ in range(n):
        x, y, a, k = r.uniform(x0, x1), r.uniform(y0, y1), angle + r.gauss(0, spread), r.uniform(.4, 1) * length
        d.line([x, y, x + math.cos(a) * k, y + math.sin(a) * k], fill=r.choice(colours), width=wide)


@lru_cache(None)
def blanket():
    im, r = Image.new("RGB", (W, H), "#5c6870"), random.Random(4)
    d = ImageDraw.Draw(im)
    d.polygon([(0, 0), (118, 0), (96, 40), (0, 66)], fill="#6d797f")
    d.polygon([(0, 66), (150, 58), (190, 108), (60, 128), (0, 108)], fill="#717e85")
    strokes(d, r, 120, (0, 66, 130, 112), -.16, 40, ["#87949a", "#87949a", "#66727a"], .05)
    strokes(d, r, 90, (150, 0, 320, 40), 2.3, 22, ["#6d797f", "#525d66"], .1)
    strokes(d, r, 60, (0, 0, 110, 40), 1.9, 16, ["#818d92", "#5f6b73"], .1)
    strokes(d, r, 34, (236, 60, 320, 172), 2.5, 24, ["#6d797f", "#525d66"], .08)
    d.polygon([(0, 112), (70, 128), (150, 160), (166, 172), (0, 172)], fill="#66737b")
    d.polygon([(0, 122), (66, 138), (120, 160), (112, 164), (50, 150), (0, 140)], fill="#48515f")
    d.line([(0, 111), (70, 127), (150, 159), (168, 172)], fill="#8d999e", width=2)
    d.polygon([(320, 112), (284, 146), (236, 172), (320, 172)], fill="#6f5f5b"); d.polygon([(320, 128), (300, 146), (292, 172), (320, 172)], fill="#87746b")
    d.line([(320, 111), (284, 145), (235, 172)], fill="#2c1a1c", width=1); d.line([(284, 146), (300, 172)], fill="#2c1a1c")
    d.line([(320, 100), (280, 136), (226, 166), (190, 172)], fill="#48515f")
    return im


@lru_cache(None)
def sofa():
    im, r = Image.new("RGB", (W, H), "#c9a988"), random.Random(2)
    d = ImageDraw.Draw(im)
    d.polygon([(40, 0), (150, 0), (90, 60), (0, 60), (0, 40)], fill="#dcc19b"); d.polygon([(190, 0), (240, 0), (180, 60), (130, 60)], fill="#dcc19b")
    for x0, x1, c, k in ((-40, 78, "#97725c", "#7d5b4b"), (78, 214, "#a07a61", "#86634f"), (214, 360, "#97725c", "#7d5b4b")):
        d.rounded_rectangle([x0, 34, x1, 150], 16, fill=c, outline=LINE)
        d.rounded_rectangle([x0 + 3, 37, x1 - 3, 60], 14, fill="#b08a6e"); d.rectangle([x0 + 3, 50, x1 - 3, 70], fill=c)
        d.rectangle([x0 + 1, 112, x1 - 1, 149], fill=k)
        strokes(d, r, 16, (x0 + 14, 60, x1 - 14, 104), 1.9, 16, ["#b08a6e", k], .15)
    d.rectangle([0, 138, W, H], fill="#86634f"); d.line([0, 137, W, 137], fill=LINE)
    d.ellipse([128, 138, 350, 196], fill="#cda784", outline=LINE); d.ellipse([140, 141, 336, 176], fill="#dcbb96")
    d.ellipse([176, 154, 288, 178], fill="#a07a61")
    return im


@lru_cache(None)
def shelf():
    im, r = Image.new("RGB", (W, H), "#3f4c66"), random.Random(5)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 96], fill="#8a6f6b"); d.polygon([(0, 0), (60, 0), (0, 70)], fill="#a08078"); d.polygon([(100, 0), (150, 0), (70, 96), (20, 96)], fill="#a08078")
    d.rectangle([232, -4, 312, 62], fill="#2e3a5c", outline=LINE, width=3); d.line([272, 0, 272, 60], fill=LINE, width=2)
    for _ in range(14):
        d.point((r.randrange(236, 309), r.randrange(0, 56)), fill="#e9e3c4")
    d.ellipse([246, 10, 260, 24], fill="#f3e6b4"); d.ellipse([250, 8, 264, 22], fill="#2e3a5c")
    d.rectangle([0, 96, W, H], fill="#a4643c"); d.line([0, 96, W, 96], fill=LINE)
    strokes(d, r, 110, (0, 100, W, H), 0, 50, ["#b87446", "#8c5231"], .01)
    return im


@lru_cache(None)
def bed():
    im, r = Image.new("RGB", (W, H), "#54748c"), random.Random(8)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 26], fill="#2f3b4c"); d.polygon([(0, 34), (90, 20), (190, 30), (320, 14), (320, 60), (0, 60)], fill="#6787a0")
    d.line([(0, 34), (90, 20), (190, 30), (320, 14)], fill=LINE)
    for x, y, a in [(i * 40 + (j % 2) * 20 - 10, 44 + j * 27, .5 + .35 * math.sin(i * 1.7 + j)) for j in range(6) for i in range(10)]:
        c = "#8fafc4" if (x + y) % 3 else "#a9c4d4"
        for k in range(-5, 6):
            cx, cy = x + math.cos(a) * k * 4, y + math.sin(a) * k * 4
            for s in (-1, 1):
                b = a + s * 1.0; n = 10 - abs(k)
                d.line([cx + math.cos(b) * 2, cy + math.sin(b) * 2, cx + math.cos(b - s * .15) * n, cy + math.sin(b - s * .15) * n], fill=c)
    for pts, c in (([(0, 96), (70, 108), (150, 98), (150, 104), (70, 118), (0, 106)], "#3f5a72"), ([(0, 150), (110, 160), (190, 150), (190, 156), (110, 170), (0, 162)], "#3f5a72"), ([(250, 60), (320, 50), (320, 58), (256, 68)], "#3f5a72")):
        d.polygon(pts, fill=c)
    d.ellipse([168, 132, 312, 170], fill="#33485e")
    return im


@lru_cache(None)
def heart(size, turn, tone):
    """A heart in 3D, turned about its upright axis. Four tones and a dark edge."""
    tones = [((255, 214, 220), (255, 158, 178), (236, 112, 142), (150, 50, 84)), ((255, 170, 170), (238, 84, 104), (200, 48, 78), (110, 20, 48)), ((255, 244, 190), (250, 212, 96), (222, 166, 58), (134, 84, 30))][tone]
    a, n = turn * math.pi / 16, size + 4
    ca, sa, out, solid = math.cos(a), math.sin(a), Image.new("RGBA", (n, n)), {}

    def f(x, y, z):
        q = x * x + 2.25 * z * z + y * y - 1
        return q * q * q - x * x * y ** 3 - .1125 * z * z * y ** 3
    for j in range(n):
        for i in range(n):
            u, v = (i + .5 - n / 2) / size * 2.5, -(j + .5 - n / 2) / size * 2.5 + .12
            for k in range(44):
                w = 1.3 - k * .06
                x, z = u * ca - w * sa, u * sa + w * ca
                if f(x, v, z) < 0:
                    e = .02
                    g = (f(x + e, v, z) - f(x - e, v, z), f(x, v + e, z) - f(x, v - e, z), f(x, v, z + e) - f(x, v, z - e))
                    l = math.sqrt(sum(c * c for c in g)) or 1
                    gu, gv, gw = (g[0] * ca + g[2] * sa) / l, g[1] / l, (-g[0] * sa + g[2] * ca) / l
                    b = -.5 * gu + .62 * gv + .6 * gw
                    solid[i, j] = tones[0] if b > .93 else tones[1] if b > .35 else tones[2]
                    break
    for (i, j), c in solid.items():
        edge = any((i + p, j + q) not in solid for p, q in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        out.putpixel((i, j), (tones[3] if edge and size > 9 else c) + (255,))
    return out


def sparkle(d, x, y, t, c):
    k = int(t * 8) % 8
    if k in (0, 4):
        d.point([(x, y)], fill=c)
    elif k in (1, 3):
        d.line([x - 2, y, x + 2, y], fill=c); d.line([x, y - 2, x, y + 2], fill=c); d.point([(x, y)], fill="#fffbe0")
    elif k == 2:
        d.line([x - 4, y, x + 4, y], fill=c); d.line([x, y - 4, x, y + 4], fill=c); d.rectangle([x - 1, y - 1, x + 1, y + 1], fill="#fffbe0")
    elif k == 5:
        for a, b in ((-3, 0), (3, 0), (0, -3), (0, 3)):
            d.point([(x + a, y + b)], fill=c)


def words(im, xy, text, font, fill, edge=1, anchor="ls", low=None):
    """Letters without grey steps, with a dark line round them; low: the colour of their lower half."""
    m = Image.new("1", im.size)
    dm = ImageDraw.Draw(m); dm.fontmode = "1"
    dm.text(xy, text, font=font, fill=1, anchor=anchor)
    x0, y0, x1, y1 = dm.textbbox(xy, text, font=font, anchor=anchor)
    for a in range(-edge, edge + 1):
        for b in range(-edge, edge + 2):
            if edge and abs(a) + abs(b) <= edge + 1:
                im.paste(LINE, (a, b, a + im.width, b + im.height), m)
    im.paste(hexa(fill), (0, 0), m)
    if low:
        q = Image.new("1", im.size); q.paste(m.crop((0, (y0 + y1) // 2 + 3, W, H)), (0, (y0 + y1) // 2 + 3)); im.paste(hexa(low), (0, 0), q)


BACK = dict(nap=blanket, sofa=sofa, box=shelf, loaf=bed)
#        x, sway, size, colour, seconds for a way up, start, from y, to y
RISE = dict(nap=[(28, 5, 15, 0, 8, .1, 92, -16), (62, 5, 12, 1, 8, .55, 92, -14), (84, 4, 10, 2, 8, .8, 88, -12), (168, 5, 15, 0, 8, .3, 176, 96), (302, 5, 13, 2, 8, .7, 74, -16), (284, 4, 10, 0, 8, .2, 40, -12), (182, 4, 9, 1, 8, .85, 178, 118)],
            sofa=[(170, 6, 16, 1, 8, .1, 90, 0), (182, 5, 12, 0, 8, .6, 60, -14), (268, 5, 15, 0, 8, .35, 70, -18), (296, 4, 13, 2, 8, .7, 90, 0), (158, 5, 12, 2, 8, .85, 60, -14), (280, 4, 10, 1, 8, .95, 50, -12)],
            box=[(84, 6, 17, 0, 8, .1, 80, -20), (52, 5, 13, 1, 8, .55, 70, -16), (232, 4, 12, 0, 8, .35, 70, -14), (270, 5, 16, 1, 8, .75, 70, -18), (24, 4, 12, 2, 8, .85, 60, -14)],
            loaf=[(158, 6, 16, 0, 8, .1, 80, -20), (300, 5, 13, 1, 8, .5, 60, -16), (134, 5, 12, 2, 8, .65, 50, -14), (164, 4, 10, 1, 8, .85, 60, -12), (306, 4, 11, 0, 8, .95, 60, -12)])
STARS = dict(nap=[(98, 24), (306, 40), (304, 152), (14, 70), (178, 156)], sofa=[(150, 40), (300, 40), (192, 14)], box=[(66, 30), (212, 26), (120, 66)], loaf=[(150, 60), (190, 24), (310, 90)])


def without_clock(exe, scene, t, raw, move=None):
    """The scene with cat, hearts and sparkles. move: the scene of cat.c, when it is another than the background's."""
    drawn = os.path.isdir(exe)                                              # a folder of pictures made elsewhere, 60 a second, with their own ground
    if drawn:
        raw = os.path.join(exe, "%04d.rgba" % round(t * 60))
    else:
        subprocess.run([exe, move or scene, "%.4f" % t, raw], check=True, env=dict(os.environ, OMP_NUM_THREADS="2"))
    with open(raw, "rb") as f:
        cat = Image.frombytes("RGBA", (W, H), f.read())
    if not drawn:
        os.remove(raw)
    a = cat.getchannel("A")
    im = Image.open(os.path.join(exe, "ground.png")).convert("RGB") if drawn else BACK[scene]().copy()
    im.paste((62, 70, 84), mask=a.point(lambda v: 255 if v == 2 else 0)); im.paste((80, 90, 100), mask=a.point(lambda v: 255 if v == 1 else 0))
    d = ImageDraw.Draw(im)
    for k, (x, sway, size, tone, sec, start, y0, y1) in enumerate(RISE[scene]):
        u = (t / sec + start) % 1
        s = round(size * min(1, u / .12, (1 - u) / .10))
        if s >= 5:
            h = heart(s, round(5 * math.sin(2 * math.pi * (t / 4 + k * .37))), tone)               # it swings: seen from the side a heart is no heart
            im.paste(h, (round(x + sway * math.sin(2 * math.pi * (u * 2 + k * .3)) - h.width / 2), round(y0 + (y1 - y0) * u - h.height / 2)), h)
    for k, (x, y) in enumerate(STARS[scene]):
        sparkle(d, x, y, t + k * .4 + (k % 2) * .5, "#f6dc6a")
    im.paste(cat.convert("RGB"), mask=a.point(lambda v: 255 if v >= 100 else 0))
    return im


def picture(job):
    exe, fonts, out, scene, i = job
    im = without_clock(exe, scene, i / FPS, os.path.join(out, "%s_%04d.raw" % (scene, i)))
    big, small = ImageFont.truetype(os.path.join(fonts, "Barlow-SemiBold.ttf"), 58 if scene != "box" else 56), ImageFont.truetype(os.path.join(fonts, "Barlow-SemiBold.ttf"), 17)
    cream, warm = "#fff6e0", "#ffd58a"
    badge = heart(26, 0, 1)
    if scene == "box":
        words(im, (160, 145), "10:09", big, "#5b3019", 0, "ms"); words(im, (60, 164), "THU 24 DEC", small, "#7d4b28", 0); words(im, (262, 164), "4°", small, "#7d4b28", 0, "rs")
        im.paste(badge, (276, 6), badge); words(im, (291, 25), "3", small, cream, 0, "ms")
    else:
        x, y = {"nap": (8, 142), "sofa": (10, 82), "loaf": (8, 100)}[scene]
        words(im, (x, y), "10:09", big, cream, 2, low=warm); words(im, (x + 2, y + 22), "THU 24 DEC", small, cream, 1); words(im, (x + 126, y + 22), "4°", small, warm, 1, "rs")
        bx, by = {"nap": (4, 4), "sofa": (8, 6), "loaf": (8, 28)}[scene]
        im.paste(badge, (bx, by), badge); words(im, (bx + 15, by + 19), "3", small, cream, 0, "ms")
    im.save(os.path.join(out, scene, "%04d.png" % i), compress_level=1)


if __name__ == "__main__":
    exe, fonts, out = sys.argv[1:4]
    a, b = (int(v) for v in sys.argv[4:6]) if len(sys.argv) > 5 else (0, N)
    for s in SCENES:
        os.makedirs(os.path.join(out, s), exist_ok=True)
    with Pool(10) as p:
        p.map(picture, [(exe, fonts, out, s, i) for s in SCENES for i in range(a, b)], 4)
