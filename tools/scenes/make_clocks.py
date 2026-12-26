#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The chosen clocks as themes: the moving pictures of docs/ux/screen/live become a film, and the figures, the weather and the signs live on it.
    python tools/scenes/make_clocks.py LIVE RENDERS WORK OUT name [name ...]
LIVE: docs/ux/screen/live. RENDERS: the pictures of solid_move.py, 60 a second. WORK: kept films; delete NAME.ozf there when its pictures change.
Guide: docs/screen-parts.md. The three clocks whose figures are part of the scene (stack, chrome, cubes) have makers of their own."""
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FONTS, H, P, T, W, battery, canvas, flat, letters, make, save, signs, theme   # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont                              # noqa: E402

FPS, SECONDS = 60, 8
sin, cos, exp, pi = math.sin, math.cos, math.exp, math.pi
FACE = "BarlowSemiCondensed-Medium"


# ---------------------------------------------------------------- how a figure comes and goes: seconds -> (pixels down, lean, how much of it is there: 0 to 1)
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def fade(s, a, b): return ease((s - a) / (b - a))
def bounce(s, fall=.24, high=(9, 3), long=(.26, .16), start=-34):
    if s < fall: return start * (1 - (s / fall) ** 2)
    s -= fall
    for h, d in zip(high, long):
        if s < d: return -h * 4 * (s / d) * (1 - s / d)
        s -= d
    return 0


MOVES = {   # name: (comes, how long, goes, how long)
    "paper": (lambda s: (24 * (1 - ease(s / 1.1)), .07 * exp(-1.6 * s) * sin(5.2 * s), fade(s, 0, .35)), 2.2, lambda s: (-26 * (s / .6) ** 1.7, .05 * sin(5 * s), 1 - fade(s, .2, .6)), .6),
    "float": (lambda s: (20 * exp(-1.5 * s) * cos(5.4 * s), .09 * exp(-1.3 * s) * sin(5.4 * s), fade(s, 0, .25)), 3.4, lambda s: (24 * (s / .5) ** 2, .05 * s, 1 - fade(s, .15, .5)), .5),
    "water": (lambda s: (5 * (1 - ease(s / .9)), .025 * exp(-2 * s) * sin(7 * s), fade(s, 0, .7)), 1.8, lambda s: (-3 * s, 0, 1 - fade(s, 0, .5)), .5),
    "swing": (lambda s: (0, .17 * exp(-1.25 * s) * cos(6.6 * s), fade(s, 0, .3)), 3.6, lambda s: (0, -.10 * ease(s / .4), 1 - fade(s, .05, .4)), .4),
    "spin": (lambda s: (bounce(s, .22, (6, 2)), .13 * exp(-2.6 * s) * sin(19 * s), fade(s, 0, .12)), 2.0, lambda s: (-30 * (s / .3) ** 2, .12 * s, 1 - fade(s, .1, .3)), .3),
    "press": (lambda s: (-26 * (1 - ease(s / .16)) + 3.2 * exp(-11 * s) * sin(38 * s), 0, fade(s, 0, .08)), .7, lambda s: (14 * ease(s / .14), 0, 1 - fade(s, .02, .14)), .14),
    "beat": (lambda s: (-bounce(s, .16, (13, 5), (.34, .2), 30), 0, fade(s, 0, .1)), 1.0, lambda s: (28 * (s / .18) ** 2, 0, 1 - fade(s, .06, .18)), .18),
    "light": (lambda s: (0, 0, .5 * (s < .05) + fade(s, .10, .5)), .6, lambda s: (0, 0, 1 - fade(s, 0, .3)), .3),
    "wave": (lambda s: (15 * exp(-1.8 * s) * sin(7.5 * s + 1.2), .10 * exp(-1.8 * s) * cos(7.5 * s + 1.2), fade(s, 0, .25)), 2.6, lambda s: (-12 * sin(pi / 2 * min(1, s / .4)), -.1 * s, 1 - fade(s, .1, .4)), .4),
    "rise": (lambda s: (34 * (1 - ease(s / .55)) ** 1.5 - 3 * exp(-5 * max(0, s - .5)) * sin(12 * max(0, s - .5)), 0, fade(s, .05, .35)), 1.3, lambda s: (30 * (s / .4) ** 2, 0, 1 - fade(s, .1, .4)), .4),
    "type": (lambda s: (0, 0, (0, .4, 0, 1, .3, 1, .7, 1)[min(7, int(s / .045))]), .37, lambda s: (0, 0, (1, .4, .8, .2, 0)[min(4, int(s / .045))]), .23),
    "drift": (lambda s: (18 * exp(-1.7 * s) * cos(2.8 * s), 0, fade(s, 0, .5)), 2.4, lambda s: (-16 * ease(s / .6), 0, 1 - fade(s, .1, .6)), .6),
    "snow": (lambda s: (-30 * (1 - min(1, s / 1.3)) ** 1.6, .06 * (1 - min(1, s / 1.3)) * sin(6 * s), fade(s, 0, .4)), 1.3, lambda s: (12 * ease(s / .5), 0, 1 - fade(s, 0, .5)), .5),
}


def curve(f, long):
    n = max(2, round(long * 1000 / 16) + 1)
    out = []
    for i in range(n):
        y, lean, k = f(i * .016)
        out.append((y, max(-.12, min(.12, lean)), max(0, min(8, round(8 * k)))))
    return 16, out


def curves(move):
    come, a, go, b = MOVES[move]
    c = [curve(come, a), curve(go, b), (60, [(0, 0, i) for i in range(1, 9)]), (40, [(0, 0, 8 - i) for i in range(1, 9)]),      # 2, 3 signs come and go
         (45, [(0, 0, round(8 * max(0, sin(pi * (i % 14) / 13)) ** 1.4)) for i in range(14 * 4)])]                                # 4 a new notification: four pulses
    c[0][1][-1] = (0, 0, 8)
    return c


# ---------------------------------------------------------------- the weather, in thin lines, 24 x 20 from (x, y)
def weather(x, y, ink):
    at = lambda *q: [((x + a) * 4, (y + b) * 4) for a, b in q]
    w = 7

    def ring(d, cx, cy, r, fill=None): d.ellipse([at((cx - r, cy - r))[0], at((cx + r, cy + r))[0]], fill=fill, outline=255, width=w)

    def rays(d, cx, cy, a, b):
        for i in range(8): d.line(at((cx + a * cos(i * pi / 4), cy + a * sin(i * pi / 4)), (cx + b * cos(i * pi / 4), cy + b * sin(i * pi / 4))), fill=255, width=w)

    def solid(kind, dx=0, dy=0, k=1.):
        m, d = canvas()
        if kind == "cloud":
            for cx, cy, r in ((6, 11.6, 4.6), (12, 8, 6), (17.6, 11.2, 5)): d.ellipse([at((dx + k * (cx - r), dy + k * (cy - r)))[0], at((dx + k * (cx + r), dy + k * (cy + r)))[0]], fill=255)
            d.rectangle([at((dx + k * 6, dy + k * 10))[0], at((dx + k * 17.6, dy + k * 16.2))[0]], fill=255)
        else:
            d.ellipse([at((dx + 3, dy + 1.6))[0], at((dx + 20, dy + 18.6))[0]], fill=255)
            d.ellipse([at((dx + 8.6, dy - 1.2))[0], at((dx + 23.6, dy + 13.8))[0]], fill=0)
        return m

    def edge(m): return ImageChops.subtract(m, m.filter(ImageFilter.MinFilter(13)))

    def join(*q):
        o = q[0]
        for m in q[1:]: o = ImageChops.lighter(o, m)
        return o

    def behind(m, front): return ImageChops.subtract(m, front.filter(ImageFilter.MaxFilter(13)))
    sun, d = canvas(); ring(d, 12, 10, 4.4); rays(d, 12, 10, 7, 9.4)
    half, d = canvas(); ring(d, 16.6, 6.4, 3.8); rays(d, 16.6, 6.4, 5.9, 7.8)
    moon = edge(solid("moon"))
    low = solid("cloud", 0, 4.4, .88)
    high = solid("cloud", 1.4, -1.6, .86)
    small = solid("moon", 5, -3)
    small = edge(small.resize(small.size))
    fog, d = canvas()
    for i, (a, b) in enumerate(((5, 17), (2, 20), (6, 22), (3, 15))): d.line(at((a, 3 + 4.6 * i), (b, 3 + 4.6 * i)), fill=255, width=w)
    def below(draw): m, q = canvas(); draw(q); return join(edge(high), m)
    drops = below(lambda q: [q.line(at((a + 1.6, 14.6), (a, 19)), fill=255, width=w) for a in (6, 11, 16)])
    flakes = below(lambda q: [q.ellipse([at((a - 1.2, b - 1.2))[0], at((a + 1.2, b + 1.2))[0]], fill=255) for a, b in ((7, 15.4), (12, 17.6), (17, 15.4), (7.6, 19.6), (17, 19.6))])
    bolt = below(lambda q: q.line(at((13.4, 13.6), (10, 17), (13.6, 17), (10.4, 20.6)), fill=255, width=w, joint="curve"))
    back = solid("cloud", 6, -1.4, .74)
    grey = join(edge(low), behind(edge(back), low))
    kinds = {(1,): sun, (2,): moon, (3, 4): join(edge(low), behind(half, low)), (5,): join(edge(low), behind(small, low)), (6,): grey, (7,): fog, (8, 9, 10): drops, (11,): flakes, (12,): bolt}
    return [P.Part(P.SKY, k, flat(m, ink), 0, (2, 3), (320, 0)) for k, m in kinds.items()]


def capslock(x, y, ink):
    im, d = canvas(); at = lambda *q: [((x + a) * 4, (y + b) * 4) for a, b in q]
    d.line(at((10, 2.4), (17.4, 9.8), (13.4, 9.8), (13.4, 13.6), (6.6, 13.6), (6.6, 9.8), (2.6, 9.8), (10, 2.4), (17.4, 9.8)), fill=255, width=7, joint="curve")
    d.line(at((6, 17.4), (14, 17.4)), fill=255, width=7)
    return P.Part(P.CAPS, (1,), flat(im, ink), 0, (2, 3))


# ---------------------------------------------------------------- the clocks
NAMES = {"crane": "Paper crane", "boat": "Paper boat", "koi": "Koi", "furin": "Wind chime", "top": "Spinning top", "bearing": "Machine poster", "city": "Sound city", "tunnel": "Line tunnel",
         "ribbon": "Ribbon of lines", "ridges": "Line mountains", "dots": "Dot ball", "cell_torus": "Ring of characters", "cell_jelly": "Jellyfish of characters", "globe": "Snow globe"}
# places: time (x, base), sky (x, y of its corner), temp (right edge, base), date (weekday x, date x, base), badge (middle), link, caps, low (corners)
LEFT = dict(time=(13, 92), sky=(14, 11), temp=(84, 28), date=(16, 0, 152), badge=(166, 143), link=(94, 10), caps=(118, 10), low=(142, 10))


def look(ink, soft, news, move, paper="#0b0d12", halo=None, q=60, px=72, **places):
    return {**LEFT, **dict(ink=ink, soft=soft, news=news, move=move, paper=paper, halo=halo, q=q, px=px), **places}


LOOKS = {
    "crane": look("#1f2f63", "#1f2f63", "#d8331c", "paper", "#efe6d2", time=(13, 88), date=(16, 0, 119), badge=(161, 110)),
    "boat": look("#f1e7cf", "#f1e7cf", "#e8623c", "float", "#16264f", "#16264f", time=(13, 89), date=(16, 0, 160), badge=(168, 151), sky=(14, 9), temp=(84, 26), link=(94, 8), caps=(118, 8), low=(142, 8)),
    "koi": look("#f8f4ea", "#f8f4ea", "#f0602c", "water", "#102448", None),
    "furin": look("#1f2f63", "#1f2f63", "#e2401c", "swing", "#eef5fb", "#dbe9f4"),
    "top": look("#ffe9cf", "#ffe9cf", "#ffb23c", "spin", "#3a0d06", None),
    "bearing": look("#101113", "#101113", "#e0301a", "press", "#f2d21b", None, px=84, time=None, sky=(100, 14), temp=(142, 58), date=(98, 98, 0), badge=(110, 141), link=(146, 12), caps=(146, 36), low=(293, 4)),
    "city": look("#e9fff8", "#22ffc0", "#ff5a2c", "beat", "#04120f", "#04120f", px=68, time=(155, 62), date=(16, 0, 60), sky=(14, 11), temp=(84, 28), badge=(296, 146), link=(252, 136), caps=(252, 112), low=(284, 112)),
    "tunnel": look("#ffffff", "#ffffff", "#ff3a20", "light", "#0b0b0c", "#000000", px=80, time=(66, 113), date=(92, 0, 145), sky=(12, 9), temp=(82, 26), badge=(298, 18), link=(254, 8), caps=(230, 8), low=(204, 8)),
    "ribbon": look("#ffffff", "#ffffff", "#ff78be", "wave", "#07070a", "#000000", time=(13, 76), date=(174, 0, 160), sky=(234, 11), temp=(304, 28), badge=(28, 151), link=(50, 142), caps=(74, 142), low=(98, 142)),
    "ridges": look("#fff3e2", "#fff3e2", "#2a0a06", "rise", "#c8321c", "#c8321c", px=70, time=(12, 66), date=(None, 304, 30), sky=(236, 40), temp=(304, 57), badge=(194, 21), link=(184, 39), caps=(208, 39), low=(209, 11)),
    "dots": look("#ffffff", "#ff5a38", "#ff5a38", "spin", "#0a0a0c", None, 200),
    "cell_torus": look("#ffffff", "#35d0e0", "#ff966e", "type", "#050607", "#000000", 40),
    "cell_jelly": look("#ffe6f3", "#b58cff", "#ff78be", "drift", "#04060a", "#000000", 30),
    "globe": look("#eaf2ff", "#9fc0ef", "#ffb050", "snow", "#0a1428", None),
}


NIGHTS = "tunnel ribbon dots cell_torus cell_jelly".split()


def slots(name):
    """-> for the four figures and the colon: (middle, base)."""
    L = LOOKS[name]
    if name == "bearing":
        return [(33, 82), (73, 82), (33, 152), (73, 152)], None
    k = L["px"] / 72
    x, y = L["time"]
    return [(x + k * v, y) for v in (17.5, 53, 106, 141.5)], (x + k * 79.8, y)


def face(px, name=FACE): return ImageFont.truetype(os.path.join(FONTS, name + ".ttf"), round(px * 4))


def glyph(t, middle, base, px, im=None):
    if im is None: im, _ = canvas()
    f = face(px); a, _, b, _ = f.getbbox(t, anchor="ls")
    ImageDraw.Draw(im).text((middle * 4 - (a + b) / 2, base * 4), t, 255, f, "ls")
    return im


# ---------------------------------------------------------------- the film
def frame(job):
    live, renders, work, name, i = job
    out = os.path.join(work, name, "%04d.png" % i)
    if os.path.exists(out): return out
    if "flat_move" not in sys.modules:
        os.environ["FPS"] = str(FPS); sys.argv = ["x", renders, work]; sys.path.insert(0, live)
        import flat as drawn, flat_move
        drawn.Page.text = lambda self, *a, **k: self                      # the words live on the film, not in it
    import flat_move
    im = getattr(flat_move, name)(i / FPS).im.convert("RGB").resize((W, H), Image.Resampling.BOX)
    if name in NIGHTS: im = im.point(lambda v: max(0, round((v - 12) * 255 / 243)))      # black is black, and costs nothing
    if LOOKS[name]["halo"]: im.paste(LOOKS[name]["halo"], (0, 0), Image.open(os.path.join(work, name + "_halo.png")))
    im.save(out, compress_level=1)
    return out


def halo(name):
    """Round the figures and the words the ground is calmer, whatever they say."""
    L = LOOKS[name]; at, colon = slots(name); im, d = canvas(); f = face(25, "Barlow-SemiBold")
    for x, y in at: glyph("8", x, y, L["px"], im)
    if colon: glyph(":", *colon, L["px"], im)
    a, b, y = L["date"]
    if y: d.text(((a or 224) * 4, y * 4), "WED 28 MAY" if a else "WED 28", 255, f, "ls")
    d.rectangle([L["sky"][0] * 4, L["sky"][1] * 4, L["temp"][0] * 4, L["temp"][1] * 4], fill=255)
    q = im.resize((W, H), Image.BOX); o = Image.new("L", (W, H))
    for r, k in ((2.2, 3.2), (6, 1.5)):
        m = q.filter(ImageFilter.GaussianBlur(r)).point(lambda v: min(255, int(v * k))); o = ImageChops.lighter(o, m)
    return o.point(lambda v: int(v * (.6 if name == "ribbon" else .92)))


def words(L, name):
    fonts = [letters(FACE if name != "bearing" else FACE, 17.5), letters("Barlow-SemiBold", 17.5, 57)]
    up = round(17.5 / .7); ink, soft = T.hex565(L["ink"]), T.hex565(L["soft"]); out = []
    wide = lambda t: sum(T._glyph_width(fonts[0], 1, c) for c in t)
    a, b, y = L["date"]
    if name == "bearing": out += [T.Widget(T.T_WEEKDAY, 98, 92 - up, 1, fg=soft), T.Widget(T.T_DATE, 98, 118 - up, 1, fg=soft, flags=4)]
    elif a is None: out += [T.Widget(T.T_DATE, b, y - up, 1, align=T.RIGHT, fg=soft, flags=4), T.Widget(T.T_WEEKDAY, b - wide("28 "), y - up, 1, align=T.RIGHT, fg=soft)]
    else: day = wide("THU "); out += [T.Widget(T.T_WEEKDAY, a + day - wide(" "), y - up, 1, align=T.RIGHT, fg=soft), T.Widget(T.T_DATE, a + day, y - up, 1, fg=soft, flags=3)]
    out += [T.Widget(T.T_VALUE, L["temp"][0], L["temp"][1] - up, 1, align=T.RIGHT, fg=ink, slot=24, text="\xb0"), T.Widget(T.T_VALUE, L["badge"][0], L["badge"][1] + 9 - up, 2, align=T.CENTRE, fg=T.hex565(L["paper"]), slot=30, flags=2)]
    for w in out: w.flags |= T.F_TRANS
    return out, fonts


def extras(L):
    """The weather, the notifications and the small signs."""
    ink = L["ink"]; bx, by = L["badge"]; out = weather(*L["sky"], ink)
    im, d = canvas(); d.ellipse([(bx - 14) * 4, (by - 14) * 4, (bx + 14) * 4, (by + 14) * 4], fill=255)
    wide, d = canvas(); d.ellipse([(bx - 16.5) * 4, (by - 16.5) * 4, (bx + 16.5) * 4, (by + 16.5) * 4], fill=255)
    out += [P.Part(P.NEWS, (1,), flat(wide, L["news"]), P.ONCE, (4, 4)), P.Part(P.COUNT, (1,), flat(im, L["soft"]), 0, (2, 3)), P.Part(P.NEWS, (1,), flat(im, L["news"]), P.ONCE, (4, 4))]
    for p in signs(*L["link"], ink): p.curves = (2, 3); out.append(p)
    low = battery(*L["low"], L["news"] if L["news"] != "#2a0a06" else ink); low.curves = (2, 3)
    return out + [capslock(*L["caps"], ink), low]


def one(live, renders, work, out, name, pool):
    t0 = time.time(); L = LOOKS[name]; os.makedirs(os.path.join(work, name), exist_ok=True); kept = os.path.join(work, name + ".ozf")
    if L["halo"]: halo(name).save(os.path.join(work, name + "_halo.png"))
    if not os.path.exists(kept):
        paths = list(pool.map(frame, [(live, renders, work, name, i) for i in range(FPS * SECONDS)], chunksize=8))
        q = L["q"]
        while len(film := make(paths, FPS, q)) > 9.1 * 2 ** 20: q *= 2.2      # it has to fit, with the figures
        with open(kept, "wb") as f: f.write(film)
    film = open(kept, "rb").read(); at, colon = slots(name); parts = []
    for i, ds in enumerate(("012", "0123456789", "012345", "0123456789")):
        for d in ds: parts.append(P.Part(i, (int(d),), flat(glyph(d, *at[i], L["px"]), L["ink"]), 0, (0, 1), (180 + 110 * (3 - i), 110 * (3 - i)), round(at[i][0])))
    if colon: parts.append(P.Part(P.COUNT, (0, 1), flat(glyph(":", *colon, L["px"]), L["ink"])))
    text, fonts = words(L, name)
    save(theme([(film, ())], (parts + extras(L), curves(L["move"]))) + text, fonts, os.path.join(out, NAMES[name] + ".ozt"))
    print("%s: %.0f s" % (name, time.time() - t0), flush=True)


if __name__ == "__main__":
    live, renders, work, out = (os.path.abspath(p) for p in sys.argv[1:5])
    os.makedirs(out, exist_ok=True)
    with ProcessPoolExecutor(int(os.environ.get("JOBS", 12))) as pool:
        for name in sys.argv[5:] or LOOKS: one(live, renders, work, out, name, pool)
