# SPDX-License-Identifier: GPL-3.0-or-later
"""The clocks in motion: the drawn ones, and the grounds and words round the solid ones (solid_move.py).
    python flat_move.py FOLDER_WITH_SOLID_FRAMES OUT [name ...]        FPS=30 (any rate: everything is worked out from the time), ONLY=second,second for stills
A loop is T seconds. What moves is a function of the time, never of the picture number."""
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor

SOLID, OUT = sys.argv[1:3]
sys.argv[1:3] = [SOLID, OUT]
import flat                                                                   # noqa: E402
from flat import Page, W, H, asanoha, cells, font, hexed, mix, shown          # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont          # noqa: E402

flat.K = K = 3
flat.SMALL = ImageFont.load_default(8.5 * K)
T, FPS = 8., int(os.environ.get("FPS", 30))
pi, sin, cos, exp = math.pi, math.sin, math.cos, math.exp
TAU = 2 * pi


def ease(x): x = min(1, max(0, x)); return x * x * x * (x * (6 * x - 15) + 10)
def back(x, k=1.4): x = min(1, max(0, x)); return 1 + (k + 1) * (x - 1) ** 3 + k * (x - 1) ** 2      # goes a little too far and settles
def since(t, at): return (t - at) % T
def spring(d, f=2.2, damp=3.2): return exp(-damp * d) * cos(TAU * f * d)
def lit(c, f): return tuple(int(min(255, v * f)) for v in c)
def gust(t): return 1 + .55 * exp(-((t - 4.6) / 1.3) ** 2)            # the wind that comes up for a moment
BEATS = [i * .5 for i in range(16)]
def beat(t, sharp=6., every=1): return max(exp(-sharp * since(t, b)) * min(1, since(t, b) / .03) for b in BEATS[::every])

def swell(t, every=1): return sum(ease(since(t, b) / .20) * exp(-3.4 * max(0, since(t, b) - .20)) for b in BEATS[::every] if since(t, b) < 2.5) / 1.12      # a beat for things with some weight


def waves(p, y0, r, inks, ground, dx=0., dy=0.):
    dx %= 2 * r
    for j in range(int((H - y0) / (r / 2)) + 4):
        for i in range(-2, int(W / (2 * r)) + 2):
            x, y = i * 2 * r + (j & 1) * r + dx, y0 + dy + j * r / 2
            for k, q in enumerate((1, .78, .56, .34)): p.disc(x, y + r, r * q, ground if k & 1 else inks[k // 2 % len(inks)])


def over(p, name, t, dx=0, dy=0):
    a = Image.open(os.path.join(SOLID, name, "%04d.png" % (round(t * FPS) % round(T * FPS)))).convert("RGBA").resize((W * K, H * K), Image.Resampling.LANCZOS)
    q = Image.new("RGBA", a.size); q.paste(a, (round(dx * K), round(dy * K))); p.im.alpha_composite(q); p.d = ImageDraw.Draw(p.im); return p


# ---------------------------------------------------------------- lines, dots, characters
def tunnel(t):
    p = Page("#0b0b0c"); go = 24 * t / T + 3 * sin(TAU * t / T - 1.2); f0 = go % 1; n0 = int(math.floor(go)); sway = TAU * t / T
    for j in range(27, -1, -1):
        i = j + 1 - f0 - .55
        if i < .02: continue
        r = 230 / (i * .42 + .55); a = .11 * i + .1 + .22 * sin(sway) * min(1, i / 14); cx = 160 + i * 1.6 * cos(sway); cy = 86 + i * .7 * sin(2 * sway)
        q = [(cx + 1.5 * r * cos(a + pi / 4 + k * pi / 2), cy + r * sin(a + pi / 4 + k * pi / 2)) for k in range(4)]; f = min(1, 5 / i + .12) * min(1, (27.5 - i) / 5); red = (j + n0) % 6 == 0
        p.line(q + q[:2], lit((255, 50, 30) if red else (242, 210, 27), f), max(.7, 5 / (i * .3 + 1)))
    return p.time("#ffffff", x=160, y=112, px=84, at="ms", dark="#0b0b0c").text("THU 24 DEC", 160, 144, 25, "#ffffff", "ms", dark="#0b0b0c")


def ribbon(t):
    p = Page("#07070a"); n = 44; w = TAU * t / T; loud = .78 + .42 * swell(t, 2) + .10 * swell(t + .12)
    for k in range(n):
        v = k / (n - 1) - .5; pts = []
        for i in range(161):
            s = i / 160; tw = 1.6 * pi * s * 1.5 + .5 + w + .5 * sin(w + 5 * s); r = 46 * (.55 + .45 * sin(pi * s)) * loud; pts.append((-6 + 332 * s, 92 + 24 * sin(TAU * s * .9 + .6 - w) + 1.8 * v * r * cos(tw) + 10 * v * sin(tw)))
        for i in range(0, 160, 2): s = i / 160; p.line(pts[i:i + 3], mix((110, 205, 255), (255, 120, 190), s), .55)
    return p.time("#ffffff", x=14, y=76, px=76, dark="#07070a").day("#ffffff", x=304, y=160, at="rs", dark="#07070a")


def stack(t):
    """The minute changes at 2.5 s. The front turns first and every layer behind it follows a little later, like a pack of cards."""
    p = Page("#0c0c0e"); f = font(104, "BarlowSemiCondensed-Medium"); n = 30
    def way(s):                                                            # where the pack points: down right, once round over the left, and back at the end of the loop
        return .76 + (pi - 1.52) * (back((s - 2.3) / 1.1) - back((s - 6.6) / 1.1))
    def word(s): return "10:10" if 2.75 <= s < 7.05 else "10:09"
    for i in range(n, 0, -1):
        q, s = i / n, t - .022 * i; s = s if t > .8 else max(0, s); a = way(s); L = 64 * q ** 1.05; x, y = 28 + L * cos(a) * .9, 100 + L * sin(a) * .85; c = mix((255, 255, 255), (200, 30, 16), q ** .7)
        m = Image.new("L", p.im.size); ImageDraw.Draw(m).text((x * K, y * K), word(s), 255, f, "ls"); edge = ImageChops.subtract(m.filter(ImageFilter.MaxFilter(3)), m); p.im.paste("#0c0c0e", (0, 0), m); p.im.paste(c, (0, 0), edge)
    p.d = ImageDraw.Draw(p.im); p.text(word(t), 28, 100, 104, "#ffffff", face="BarlowSemiCondensed-Medium"); return p.text("THU", 308, 28, 25, "#ffffff", "rs").text("24", 308, 54, 25, "#e0301a", "rs")


def ridges(t):
    p = Page("#c8321c"); go = 24 * t / T; f0 = go % 1; n0 = int(go)
    for j in range(-1, 35):
        s = (j + f0) / 33; q = []; s1 = max(0, s); w = j - n0
        for x in range(-2, W + 3, 2):
            amp = (10 + 46 * s1) * exp(-((x - 205 + 40 * s1) / (72 + 40 * s1)) ** 2) + 3 + 5 * s1; z = sum(sin(x * (.016 + .021 * k) * (1.3 - .6 * s1) + w * TAU / 24 * (k + 1) * .5 * 2 / (1 + (k > 2)) * (1 if k <= 2 else (2 if (k + 1) % 2 else 1)) + k) / (k + 1) for k in range(7)); q.append((x, 74 + 102 * s1 ** 1.35 - amp * max(0, min(1.4, z * .5 + .45))))
        p.poly(q + [(W, H), (0, H)], "#c8321c"); p.line(q, mix((200, 50, 28), (255, 243, 226), min(1, max(0, s * 9 + .15))), .55 + .8 * s1)
    return p.time("#fff3e2", x=14, y=66, px=74, dark="#c8321c").text("THU 24", 306, 32, 25, "#fff3e2", "rs", dark="#c8321c")


HITS = [(.5, 0.4, .3), (.8, 2.4, -.4), (1.25, 5.0, .5), (1.5, 1.2, -.2), (2.1, 3.6, .1), (2.35, .2, -.6), (3.2, 4.4, .4), (4.5, 1.8, .0), (4.72, 5.6, -.4), (5.0, 3.0, .6), (5.4, .8, .2), (6.6, 2.2, -.1)]
def dots(t):
    p = Page("#0a0a0c"); n = 900; q = []; turn = TAU * t / T; hits = []
    for at, a, y in HITS:
        d = since(t, at)
        if d < 1.6: r = math.sqrt(1 - y * y); hits.append((r * cos(a - TAU * at / T), r * sin(a - TAU * at / T), y, .62 * min(1, d / .05) * spring(max(0, d - .05), 2.4, 4)))
    for i in range(n):
        y = 1 - 2 * (i + .5) / n; r = math.sqrt(1 - y * y); a = i * pi * (3 - math.sqrt(5)); x, z = r * cos(a), r * sin(a); k = 1 + .07 * sin(4 * a + 6 * y + turn) * r + .05 * sin(9 * y - 2 * turn)
        for hx, hz, hy, s in hits: k += s * exp(-((x - hx) ** 2 + (z - hz) ** 2 + (y - hy) ** 2) * 3.6)
        X, Z = x * cos(turn) - z * sin(turn), x * sin(turn) + z * cos(turn); q.append((Z * k, X * k, y * k, k))
    for z, x, y, k in sorted(q):
        s = min(1, max(0, (z + 1) / 2)); c = mix((235, 235, 240), (255, 70, 40), max(0, min(1, (k - .97) * 5))); p.disc(243 + 56 * x, 84 + 56 * y, .5 + 1.5 * s, lit(c, .12 + .88 * s * s))
    return p.time("#ffffff", y=92, dark="#0a0a0c").day("#ff5a38", dark="#0a0a0c")


def cell_torus(t):
    p = Page("#050607"); z, lum, a, b = {}, {}, .95 + TAU * t / T, .5 + TAU * t / T
    def turn(x, y, d): y, d = cos(a) * y - sin(a) * d, sin(a) * y + cos(a) * d; return cos(b) * x + sin(b) * d, y, -sin(b) * x + cos(b) * d
    for i in range(230):
        for k in range(100):
            u, v = TAU * i / 230, TAU * k / 100; q = 1.55 + .72 * cos(v); P = turn(q * cos(u), q * sin(u), .72 * sin(v)); g = (int((86 - P[1] * 31) / 7), int((248 + P[0] * 31) / 5))
            if P[2] > z.get(g, -9): N = turn(cos(v) * cos(u), cos(v) * sin(u), sin(v)); z[g] = P[2]; lum[g] = max(0, -.5 * N[0] + .55 * N[1] + .67 * N[2]) ** .7 * .8 + .2
    cells(p, lum, lambda v, i, j: mix((0, 150, 175), (255, 150, 110), v ** 1.4)); return p.time("#ffffff", y=92, dark="#050607").day("#35d0e0", dark="#050607")


def cell_jelly(t):
    """One stroke in two seconds: a quick squeeze that lifts it, a long opening in which it sinks. The arms trail behind."""
    p = Page("#04060a"); w, h, lum = W // 5, H // 7 + 1, {}
    def squeeze(s): s = (s / 2) % 1; return ease(s / .22) if s < .22 else 1 - ease((s - .22) / .78)
    def lift(s): return 7 * squeeze(s - .16) + 3 * sin(TAU * s / T)
    q = squeeze(t); cx, cy = 246 + 5 * sin(TAU * t / T), 66 - lift(t); rx, ry = 58 - 13 * q, 44 + 9 * q
    for j in range(h):
        for i in range(w):
            x, y = ((i + .5) * 5 - cx) / rx, ((j + .5) * 7 - cy) / ry; d2 = x * x + y * y
            if d2 < 1 and y < .30 + .07 * sin(x * 14 + 3 * t * pi): d = math.sqrt(1 - d2); lum[j, i] = .36 + .75 * max(0, (1 - d) ** 1.4) + .4 * max(0, -.5 * x - .6 * y) + (.2 if abs(sin(x * 7 / (d + .4))) > .93 else 0) + .12 * q
    for k in range(9):
        for s in range(19):
            late = t - .07 * s; n = (k - 4) * (11 - 2.6 * squeeze(late)) * (1 - .012 * s); yy = cy - lift(late) + lift(t) + 17 + s * (5.1 + .5 * squeeze(late)); xx = cx + n + 9 * sin(pi * late + k * 1.3) * (s / 11)
            g = int(yy / 7), int(xx / 5); lum[g] = max(lum.get(g, 0), .92 - s * .036)
    cells(p, lum, lambda v, i, j: mix((95, 70, 235), (255, 190, 225), min(1, v)), " .'`:;|ilxXO0"); return p.time("#ffe6f3", y=92, dark="#04060a").day("#b58cff", dark="#04060a")


# ---------------------------------------------------------------- round the solid ones
def crane(t):
    p = Page("#efe6d2").disc(240, 80, 62, "#d8331c"); waves(p, 138, 13, ["#1f2f63", "#1f2f63"], "#efe6d2", -26 * 3 * t / T, 1.5 * sin(TAU * 2 * t / T)); over(p, "crane", t); return p.time("#1f2f63", y=88).text("THU 24 DEC", 16, 118, 25, "#1f2f63").temp("#1f2f63", 306, 30)
def boat(t):
    a = TAU * 2 * t / T; b = gust(t); p = Page("#16264f").disc(236, 52, 34, "#f1e7cf"); waves(p, 96, 17, ["#24407f"], "#16264f", 34 * t / T, 2 * b * sin(a + 2)); over(p, "boat", t, 0, -4); q = Page("#00000000"); waves(q, 118, 17, ["#3b62ab"], "#1b2f63", -34 * 2 * t / T, 3.4 * b * sin(a - .5)); p.im.alpha_composite(q.im); p.d = ImageDraw.Draw(p.im)
    return p.time("#f1e7cf", y=80).day("#f1e7cf", y=160, dark="#16264f").temp("#f1e7cf", y=160, dark="#16264f")
RINGS = [(.2, 262, 40, 1), (1.6, 214, 128, .8), (2.9, 300, 96, .7), (4.2, 208, 52, 1), (5.5, 268, 138, .9), (6.8, 60, 146, .7)]
def koi(t):
    p = Page().grad("#0c1c3c", "#17386a"); g = Image.new("L", p.im.size); d = ImageDraw.Draw(g)
    for at, x, y, k in RINGS:
        s = since(t, at)
        for i in range(4):
            r = 30 * (s - .32 * i)
            if r > 0:
                v = int(150 * k * max(0, 1 - s / 4.2) * (1 - .18 * i)); R = r * K
                if v > 4: m = Image.new("L", g.size); ImageDraw.Draw(m).ellipse([x * K - R, y * K - R, x * K + R, y * K + R], None, v, int(1.3 * K)); g = ImageChops.lighter(g, m)
    p.im.paste("#6fa6e6", (0, 0), g); p.d = ImageDraw.Draw(p.im)
    sh = Image.open(os.path.join(SOLID, "koi", "%04d.png" % (round(t * FPS) % round(T * FPS)))).convert("RGBA").resize((W * K, H * K)).getchannel("A").filter(ImageFilter.GaussianBlur(4 * K)).point(lambda v: v * 0.55)
    q = Image.new("L", sh.size); q.paste(sh, (5 * K, 9 * K)); p.im.paste("#040a18", (0, 0), q); over(p, "koi", t); return p.time("#f8f4ea", y=86).day("#f8f4ea", y=154)
def furin(t):
    p = Page("#dbe9f4"); asanoha(p, 32, "#b9d3e8", .9); over(p, "furin", t); return p.time("#1f2f63", y=92, px=76).text("THURSDAY", 16, 132, 25, "#1f2f63").text("4°", 16, 160, 25, "#d8331c")
def bearing(t):
    p = Page("#f2d21b"); p.poly([(180, 0), (320, 0), (320, 172), (132, 172)], "#101113"); w = TAU * t / T; s = 9 * 6 * t / T % 9
    for i in range(-2, 17): p.line([(186 + i * 9 + s, 172), (200 + i * 9 + s, 150)], "#f2d21b", 1.6)
    p.poly([(120, 150), (190, 150), (178, 172), (110, 172)], "#101113"); p.poly([(120, 0), (180, 0), (132, 172), (100, 172)], "#f2d21b")
    for r, c, a, n in ((76, "#4a4d52", -w, 3), (58, "#e0301a", 2 * w, 2)):
        for i in range(n): b = math.degrees(a) + i * 360 / n; p.d.arc([K * (238 - r), K * (84 - r), K * (238 + r), K * (84 + r)], b, b + 360 / n - 28, c, int(1.6 * K))
    p.poly([(0, 0), (70, 0), (58, 9), (0, 9)], "#e0301a"); over(p, "bearing", t, -5, -2); big = "BarlowSemiCondensed-Medium"; return p.text("10", 14, 82, 84, "#101113", face=big).text("09", 14, 152, 84, "#101113", face=big).text("24", 98, 82, 25, "#101113").text("4°", 98, 152, 25, "#101113")
def chrome(t):
    p = Page().grad("#14082e", "#ff6a3c", 0, 128); p.disc(160, 116, 58, "#ffd45e")
    for i in range(6): p.box(90, 92 + i * 7, 230, 92 + i * 7 + 1 + i * .5, "#d9554a")
    p.box(0, 128, 320, 172, "#12051f")
    for i in range(-14, 15): p.line([(160 + i * 9, 128), (160 + i * 42, 172)], "#ff3f9a", .8)
    s = 8 * t / T % 1
    for i in range(8): y = 129 + 1.25 * (i + s - .5) ** 2; p.line([(0, y), (320, y)], "#ff3f9a", .5 + .06 * i)
    over(p, "chrome", t, 0, -4); return p.day("#ffe9d0", y=30, dark="#14082e").temp("#ffe9d0", dark="#14082e")
def full(name, t): return over(Page(), name, t)
def top(t): return full("top", t).time("#ffe9cf", y=76).day("#ffe9cf")
def city(t): return full("city", t).time("#e9fff8", x=304, y=62, px=68, at="rs", dark="#04120f").text("THU 24", 16, 34, 25, "#22ffc0", dark="#04120f")
def cubes(t): return full("cubes", t).day("#22252b", y=34).temp("#d63a1e")
def globe(t): return full("globe", t).time("#eaf2ff", y=92).day("#9fc0ef").text("–2°", 16, 124, 25, "#eaf2ff")

def glass(t):
    k = ease((t - 4.) / .25) * (1 - ease((t - 5.6) / .35)); ink = "#%02x%02x%02x" % mix((32, 36, 42), (255, 240, 220), k); p = full("glass", t)
    m = Image.new("L", p.im.size); ImageDraw.Draw(m).text((16 * K, 160 * K), "THU 24 DEC", 255, font(25), "ls"); ImageDraw.Draw(m).text((226 * K, 160 * K), "4°", 255, font(25), "ls"); m = m.filter(ImageFilter.GaussianBlur(4 * K)).point(lambda v: int(min(255, v * 1.6) * (1 - .4 * k)))
    p.im.paste("#%02x%02x%02x" % mix((250, 244, 232), (20, 14, 12), k), (0, 0), m); p.d = ImageDraw.Draw(p.im); return p.day(ink, y=160).text("4°", 226, 160, 25, ink).disc(290, 151, 16, ink).text("3", 290, 160, 25, "#201c1a" if k > .5 else "#ffffff", "ms")
def street(t, name="street"): return full(name, t).day("#ffe2ae", y=162, dark="#080604").text("%s4°" % ("–" if "snow" in name else ""), 218, 162, 25, "#ffe2ae", dark="#080604").text("3", 304, 162, 25, "#ffc050", "rs", dark="#080604")
def street_snow(t): return street(t, "street_snow")
def milled(t): return full("milled", t)
def milled_silver(t): return full("milled_silver", t)


DRAWN = "tunnel ribbon stack ridges dots cell_torus cell_jelly".split()
AROUND = "crane boat koi furin top bearing city chrome cubes globe".split()


def one(a):
    name, i, t = a; d = os.path.join(OUT, name); os.makedirs(d, exist_ok=True); shown(globals()[name](t).im).save(os.path.join(d, "%04d.png" % i))


if __name__ == "__main__":
    names = sys.argv[3:] or DRAWN; still = os.environ.get("ONLY")
    times = [(i, float(s)) for i, s in enumerate(still.split(","))] if still else [(i, i / FPS) for i in range(round(T * FPS))]
    with ProcessPoolExecutor(int(os.environ.get("JOBS", 12))) as ex: list(ex.map(one, [(n, i, t) for n in names for i, t in times], chunksize=4))
    print("done", *names)
