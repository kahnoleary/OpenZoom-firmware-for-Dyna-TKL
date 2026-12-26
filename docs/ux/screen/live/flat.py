# SPDX-License-Identifier: GPL-3.0-or-later
"""The clock ideas with a live object: drawn grounds, words, sheets.   python flat.py FOLDER_WITH_SOLID_PNGS OUT"""
import math
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

IN, OUT = sys.argv[1:3]
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
FONTS = os.path.join(ROOT, "pc-app", "openzoom_qt", "qml", "bench", "fonts")
K, W, H = 4, 320, 172
pi, sin, cos = math.pi, math.sin, math.cos


def font(px, face="Barlow-SemiBold"): return ImageFont.truetype(os.path.join(FONTS, face + ".ttf"), int(px * K))
def new(c="#000000"): return Image.new("RGBA", (W * K, H * K), c)
def hexed(c): return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
def mix(a, b, t): return tuple(int(x + (y - x) * t) for x, y in zip(a, b))
def up(*p): return [tuple(K * v for v in q) for q in p]


class Page:
    def __init__(self, c="#000000"): self.im = new(c); self.d = ImageDraw.Draw(self.im)
    def grad(self, a, b, y0=0, y1=H):
        a, b = (hexed(c) for c in (a, b)); q = Image.new("RGB", (1, H * K)); q.putdata([mix(a, b, min(1, max(0, (y / K - y0) / (y1 - y0)))) for y in range(H * K)])
        self.im = q.resize((W * K, H * K), Image.Resampling.NEAREST).convert("RGBA"); self.d = ImageDraw.Draw(self.im); return self
    def disc(self, x, y, r, c=None, line=None, w=1): self.d.ellipse([K * (x - r), K * (y - r), K * (x + r), K * (y + r)], c, line, int(w * K)); return self
    def poly(self, p, c): self.d.polygon(up(*p), c); return self
    def line(self, p, c, w=1): self.d.line(up(*p), c, max(1, int(w * K)), "curve"); return self
    def box(self, x0, y0, x1, y1, c=None, line=None, w=1): self.d.rectangle([K * x0, K * y0, K * x1, K * y1], c, line, int(w * K)); return self
    def text(self, s, x, y, px, c, at="ls", face="Barlow-SemiBold", glow=None, dark=None):
        f = font(px, face)
        for col, r, n in ((dark, 3, 2), (glow, 6, 2)):
            if col:
                q = Image.new("L", self.im.size); ImageDraw.Draw(q).text((x * K, y * K), s, 255, f, at); q = q.filter(ImageFilter.GaussianBlur(r * K))
                for _ in range(n): self.im.paste(col, (0, 0), q)
                self.d = ImageDraw.Draw(self.im)
        self.d.text((x * K, y * K), s, c, f, at); return self
    def solid(self, name, dx=0, dy=0): a = Image.open(os.path.join(IN, name + ".png")).convert("RGBA"); q = Image.new("RGBA", a.size); q.paste(a, (dx * K, dy * K)); self.im.alpha_composite(q); self.d = ImageDraw.Draw(self.im); return self
    def add(self, layer): self.im = ImageChops.add(self.im.convert("RGB"), layer.convert("RGB")).convert("RGBA"); self.d = ImageDraw.Draw(self.im); return self
    def time(self, c, x=14, y=94, px=76, **k): return self.text("10:09", x, y, px, c, face=k.pop("face", "BarlowSemiCondensed-Medium"), **k)
    def day(self, c, x=16, y=152, px=25, s="THU 24 DEC", **k): return self.text(s, x, y, px, c, **k)
    def temp(self, c, x=304, y=34, px=25, at="rs", **k): return self.text("4°", x, y, px, c, at, **k)


def seigaiha(p, y0, r, inks, ground):
    for j in range(int((H - y0) / (r / 2)) + 3):
        for i in range(-1, int(W / (2 * r)) + 2):
            x, y = i * 2 * r + (j & 1) * r, y0 + j * r / 2
            for k, q in enumerate((1, .78, .56, .34)): p.disc(x, y + r, r * q, ground if k & 1 else inks[k // 2 % len(inks)])


def asanoha(p, s, c, w=.8, box=(0, 0, W, H)):
    h = s * math.sqrt(3) / 2
    for j in range(-1, int(H / h) + 2):
        for i in range(-1, int(W / s) + 2):
            x, y = i * s + (j & 1) * s / 2, j * h
            for tri in (((x, y), (x + s, y), (x + s / 2, y + h)), ((x, y), (x + s / 2, y + h), (x - s / 2, y + h))):
                g = (sum(q[0] for q in tri) / 3, sum(q[1] for q in tri) / 3)
                for k in range(3): p.line([tri[k], g], c, w); p.line([tri[k], tri[(k + 1) % 3]], c, w)


# ------------------------------------------------------------------------------------------------ the pages
def crane():
    p = Page("#efe6d2").disc(232, 80, 62, "#d8331c"); seigaiha(p, 138, 13, ["#1f2f63", "#1f2f63"], "#efe6d2"); p.solid("crane").time("#1f2f63", y=88); return p.text("THU 24 DEC", 16, 118, 25, "#1f2f63").temp("#1f2f63", 306, 30)
def boat():
    p = Page("#16264f").disc(236, 52, 34, "#f1e7cf"); seigaiha(p, 96, 17, ["#24407f"], "#16264f"); p.solid("boat", 0, -4); q = Page("#00000000"); seigaiha(q, 116, 17, ["#3b62ab"], "#1b2f63"); p.im.alpha_composite(q.im); p.d = ImageDraw.Draw(p.im); return p.time("#f1e7cf", y=80).day("#f1e7cf", y=160, dark="#16264f").temp("#f1e7cf", y=160)
def fan():
    p = Page("#b3261a")
    for x, y, w in ((-10, 30, 120), (30, 41, 100), (230, 18, 120), (200, 29, 90), (-20, 158, 130), (30, 169, 110)): p.d.rounded_rectangle([K * x, K * (y - 5), K * (x + w), K * (y + 5)], 5 * K, "#d9a441")
    return p.solid("fan", 8, 0).time("#fbf0dc", y=104, px=76).text("THU 24", 16, 134, 25, "#fbf0dc")
def lanterns(): return Page().solid("lanterns").day("#ffd9a8", y=162).temp("#ffd9a8", y=162)
def koi():
    p = Page().grad("#0c1c3c", "#17386a")
    for x, y, n in ((236, 74, 7), (52, 146, 4), (120, 20, 3)):
        for i in range(n): p.disc(x, y, 14 + 15 * i, None, "#%02x%02x%02x" % tuple(int(a + (b - a) * i / n) for a, b in ((0x4d, 0x17), (0x7f, 0x34), (0xc0, 0x64))), 1.2)
    return p.solid("koi").time("#f8f4ea", y=86).text("THU 24 DEC", 100, 154, 25, "#f8f4ea")
def furin():
    p = Page("#dbe9f4"); asanoha(p, 32, "#b9d3e8", .9); p.solid("furin"); return p.time("#1f2f63", y=92, px=76).text("THURSDAY", 16, 132, 25, "#1f2f63").text("4°", 16, 160, 25, "#d8331c")
def top(): return Page().solid("top").time("#ffe9cf", y=76).day("#ffe9cf")
def bearing():
    p = Page("#f2d21b"); p.poly([(180, 0), (320, 0), (320, 172), (132, 172)], "#101113")
    for i in range(16): p.line([(186 + i * 9, 172), (200 + i * 9, 150)], "#f2d21b", 1.6)
    for r in (76, 58): p.disc(238, 84, r, None, "#e0301a" if r == 58 else "#3a3c40", 1.4)
    p.poly([(0, 0), (70, 0), (58, 9), (0, 9)], "#e0301a"); p.solid("bearing", -5, -2); return p.text("10", 14, 82, 84, "#101113", face="BarlowSemiCondensed-Medium").text("09", 14, 152, 84, "#101113", face="BarlowSemiCondensed-Medium").text("24", 98, 82, 25, "#101113").text("4°", 98, 152, 25, "#101113")
def city(): return Page().solid("city").time("#e9fff8", x=304, y=66, px=70, at="rs", dark="#04120f").text("THU 24", 304, 160, 25, "#22ffc0", "rs", dark="#04120f")
def marker():
    p = Page("#f2d21b")
    for i in range(9):
        for j in range(6): p.disc(196 + i * 14, 12 + j * 14, 1.6, "#c9a800")
    p.poly([(0, 118), (150, 118), (166, 134), (166, 172), (0, 172)], "#101113").box(306, 0, 320, 172, "#d63a1e"); p.solid("marker", -4, 4); return p.time("#101113", y=92, px=76).text("THU 24 DEC", 14, 154, 25, "#f2d21b")
def gyro(): return Page().solid("gyro").time("#f3e3c0", y=92).day("#d9b46a")
def orrery(): return Page().solid("orrery").time("#ffe7c0", y=70, px=66, dark="#050409").day("#d9b46a", y=160, dark="#050409")
def ice(): return Page().solid("ice").day("#e8f8ff", y=32, dark="#04131f").temp("#e8f8ff", dark="#04131f")
def chrome():
    p = Page().grad("#14082e", "#ff6a3c", 0, 128); p.disc(160, 116, 58, "#ffd45e")
    for i in range(6): p.box(90, 92 + i * 7, 230, 92 + i * 7 + 1 + i * .5, "#d9554a")
    p.box(0, 128, 320, 172, "#12051f")
    for i in range(-14, 15): p.line([(160 + i * 9, 128), (160 + i * 42, 172)], "#ff3f9a", .8)
    for i in range(6): p.line([(0, 128 + 1.4 * i * i + 1), (320, 128 + 1.4 * i * i + 1)], "#ff3f9a", .8)
    p.solid("chrome", 0, -4); return p.day("#ffe9d0", y=30, dark="#14082e").temp("#ffe9d0", dark="#14082e")
def hourglass(): return Page().solid("hourglass").time("#ffe3bd", y=92).day("#e8a860")
def cubes(): return Page().solid("cubes").day("#22252b", y=34).temp("#d63a1e")
def tourbillon(): return Page().solid("tourbillon").time("#f3ead6", y=92, dark="#07090d").day("#d9b46a", dark="#07090d")
def cradle(): return Page().solid("cradle").time("#ffffff", x=160, y=166, px=62, at="ms", dark="#101624").text("24", 14, 160, 25, "#dfe8f5", dark="#101624").temp("#dfe8f5", y=160, dark="#101624")
def gauge(): return Page().solid("gauge").time("#ffffff", y=92).day("#ff5a3c")
def lighthouse():
    p, cx, cy, a = Page().solid("lighthouse"), 252, 38, []
    for y in range(H):
        for x in range(W):
            q = math.hypot(x - cx, y - cy); t = math.atan2(y - cy, x - cx); v = sum(math.exp(-(math.remainder(t - g, 2 * pi) / .075) ** 2 * 1.6) for g in (pi * .955, -.13)) * max(0, 1 - q / 330) * min(1, q / 8); a.append((int(205 * v), int(180 * v), int(120 * v)))
    q = Image.new("RGB", (W, H)); q.putdata(a); p.add(q.resize((W * K, H * K), Image.Resampling.BICUBIC))
    return p.time("#fff1cf", y=112, dark="#0a1024").day("#c9d6f5", dark="#0a1024")
def island(): return Page().solid("island").time("#ffffff", y=92, dark="#2a6aa0").day("#ffffff", dark="#2a6aa0").text("12 km/h", 304, 30, 22, "#ffffff", "rs", dark="#2a6aa0")
def station():
    p = Page().solid("station"); r = random.Random(4)
    for _ in range(80):
        x, y = r.randrange(W), r.randrange(110)
        if sum(p.im.getpixel((x * K, y * K))[:3]) < 24: p.disc(x, y, r.choice((.35, .5, .8)), "#cfd8ea")
    return p.time("#ffffff", y=86, dark="#000004").text("THU 24 DEC", 16, 158, 25, "#ffffff", dark="#0a2a50")
def balloons(): return Page().solid("balloons").time("#7a2a1e", y=62, px=62, x=12).text("THU 24 DEC", 14, 160, 25, "#7a2a1e")
def submarine(): return Page().solid("submarine").time("#eafcff", y=84, dark="#04303c").day("#bdf2f7", dark="#04303c").text("87%", 304, 152, 25, "#ffd45e", "rs", dark="#04303c")
def cat():
    p = Page().grad("#0b1436", "#2b3f86", 0, 130); r = random.Random(3)
    for _ in range(46): p.disc(r.randrange(320), r.randrange(110), r.choice((.4, .6, .9)), "#cdd8ff")
    p.disc(252, 62, 56, "#f4ecd2"); p.box(0, 122, 320, 172, "#0a0e20"); p.solid("cat"); return p.time("#f4ecd2", y=92).day("#c6d0f2", y=160)
def keyboard(): return Page().solid("keyboard").time("#ffffff", x=14, y=50, px=60, dark="#0b0f16").text("THU 24", 304, 40, 25, "#ff7a4a", "rs", dark="#0b0f16")
def globe(): return Page().solid("globe").time("#eaf2ff", y=92).day("#9fc0ef").text("–2°", 16, 124, 25, "#eaf2ff")


# ---- made of characters and lines; these are calculated here, as the screen would
SMALL = ImageFont.load_default(8.5 * K)
def cells(p, lum, col, chars=".:-=+*#%@", cw=5, ch=7):
    for j in range(H // ch + 1):
        for i in range(W // cw):
            v = min(1, lum.get((j, i), 0))
            if v > .04: p.d.text(((i + .5) * cw * K, (j + .5) * ch * K), chars[min(len(chars) - 1, int(v * len(chars)))], col(v, i, j), SMALL, "mm")


def cell_torus():
    p = Page("#050607"); w, h = W // 5, H // 7 + 1; z, lum, a, b = {}, {}, .95, .5
    def turn(x, y, d): y, d = cos(a) * y - sin(a) * d, sin(a) * y + cos(a) * d; return cos(b) * x + sin(b) * d, y, -sin(b) * x + cos(b) * d
    for i in range(260):
        for k in range(120):
            u, v = 2 * pi * i / 260, 2 * pi * k / 120; q = 1.55 + .72 * cos(v); P = turn(q * cos(u), q * sin(u), .72 * sin(v)); N = turn(cos(v) * cos(u), cos(v) * sin(u), sin(v)); g = (int((84 - P[1] * 35) / 7), int((240 + P[0] * 35) / 5))
            if P[2] > z.get(g, -9): z[g] = P[2]; lum[g] = max(0, -.5 * N[0] + .55 * N[1] + .67 * N[2]) ** .7 * .8 + .2
    cells(p, lum, lambda v, i, j: mix((0, 150, 175), (255, 150, 110), v ** 1.4)); return p.time("#ffffff", y=92).day("#35d0e0")


def cell_jelly():
    p = Page("#04060a"); w, h, lum = W // 5, H // 7 + 1, {}
    for j in range(h):
        for i in range(w):
            x, y = ((i + .5) * 5 - 244) / 56, ((j + .5) * 7 - 70) / 56; q = x * x + (y * 1.25) ** 2
            if q < 1 and y < .28 + .06 * sin(x * 14): d = math.sqrt(1 - q); lum[j, i] = .38 + .75 * max(0, (1 - d) ** 1.4) + .4 * max(0, -.5 * x - .6 * y) + (.2 if abs(sin(x * 7 / (d + .4))) > .93 else 0)
    for k in range(9):
        x = 200 + k * 11
        for t in range(16): yy = 88 + t * 5.4; xx = x + 9 * sin(t * .5 + k * 1.3) * (t / 9); g = int(yy / 7), int(xx / 5); lum[g] = max(lum.get(g, 0), .9 - t * .035)
    cells(p, lum, lambda v, i, j: mix((95, 70, 235), (255, 190, 225), v), " .'`:;|ilxXO0"); return p.time("#ffe6f3", y=92).day("#b58cff")


def dots():
    p = Page("#0a0a0c"); n = 900; q = []
    for i in range(n):
        y = 1 - 2 * (i + .5) / n; r = math.sqrt(1 - y * y); a = i * pi * (3 - math.sqrt(5)); x, z = r * cos(a), r * sin(a); k = 1 + .16 * max(0, sin(4 * a + 6 * y)) * r + .1 * sin(9 * y); q.append((z * k, x * k, y * k, k))
    for z, x, y, k in sorted(q):
        t = (z + 1) / 2; c = mix((235, 235, 240), (255, 70, 40), max(0, min(1, (k - .92) * 4))); p.disc(236 + 64 * x, 86 + 64 * y, .5 + 1.5 * t, tuple(int(v * (.12 + .88 * t * t)) for v in c))
    return p.time("#ffffff", y=92).day("#ff5a38")


def tunnel():
    p = Page("#0b0b0c")
    for i in range(26, 0, -1):
        r = 230 / (i * .42 + .55); a = .11 * i + .1; q = [(160 + 1.5 * r * cos(a + pi / 4 + k * pi / 2) + i * 1.2, 86 + r * sin(a + pi / 4 + k * pi / 2)) for k in range(4)]; f = min(1, 5 / i + .12); red = i % 6 == 0
        p.line(q + q[:2], tuple(int(v * f) for v in ((255, 50, 30) if red else (242, 210, 27))), max(.7, 5 / (i * .3 + 1)))
    return p.time("#ffffff", x=160, y=112, px=84, at="ms", dark="#0b0b0c").text("THU 24 DEC", 160, 144, 25, "#ffffff", "ms", dark="#0b0b0c")


def ribbon():
    p = Page("#07070a"); n = 44
    for k in range(n):
        v = k / (n - 1) - .5; pts = []
        for i in range(161):
            t = i / 160; tw = 1.6 * pi * t * 1.5 + .5; r = 46 * (.55 + .45 * sin(pi * t)); pts.append((-6 + 332 * t, 92 + 26 * sin(2 * pi * t * .9 + .6) + 2 * v * r * cos(tw) * .9 + 10 * v * sin(tw)))
        for i in range(160): t = i / 160; p.line(pts[i:i + 2], tuple(int(a + (b - a) * t) for a, b in ((110, 255), (205, 120), (255, 190))), .55)
    return p.time("#ffffff", x=14, y=76, px=76, dark="#07070a").day("#ffffff", x=304, y=160, at="rs", dark="#07070a")


def stack():
    p = Page("#0c0c0e"); f = font(104, "BarlowSemiCondensed-Medium")
    for i in range(30, -1, -1):
        t = i / 30; c = tuple(int(a + (b - a) * t ** .7) for a, b in ((255, 200), (255, 30), (255, 16))); x, y = 14 + 46 * t ** 1.2, 104 + 44 * t; q = Image.new("L", p.im.size); ImageDraw.Draw(q).text((x * K, y * K), "10:09", 255, f, "ls")
        edge = ImageChops.subtract(q.filter(ImageFilter.MaxFilter(5)), q); p.im.paste("#0c0c0e", (0, 0), q); p.im.paste(c, (0, 0), edge)
    p.d = ImageDraw.Draw(p.im); p.text("10:09", 14, 104, 104, "#ffffff", face="BarlowSemiCondensed-Medium"); return p.text("THU", 306, 30, 25, "#ffffff", "rs").text("24", 306, 56, 25, "#e0301a", "rs")


def ridges():
    p = Page("#c8321c")
    for j in range(34):
        t, q = j / 33, []
        for x in range(-2, W + 3, 1):
            amp = (10 + 46 * t) * math.exp(-((x - 205 + 40 * t) / (72 + 40 * t)) ** 2) + 3 + 5 * t; z = sum(sin(x * (.016 + .021 * k) * (1.3 - .6 * t) + j * .11 * (k + 1) + k) / (k + 1) for k in range(7)); q.append((x, 74 + 102 * t ** 1.35 - amp * max(0, min(1.4, z * .5 + .45))))
        p.poly(q + [(W, H), (0, H)], "#c8321c"); p.line(q, "#fff3e2", .55 + .8 * t)
    return p.time("#fff3e2", x=14, y=66, px=74).text("THU 24", 306, 32, 25, "#fff3e2", "rs")


IDEAS = [  # name, title, what is live
    ("crane", "Paper crane", "beats its wings while you type"), ("boat", "Paper boat", "rides the waves, higher in real wind"), ("fan", "Fan", "opens a little more every hour"), ("lanterns", "Lanterns", "swing; a new minute lights up"),
    ("koi", "Koi", "swim to a new notification"), ("furin", "Wind chime", "swings with the real wind"), ("top", "Spinning top", "spins while you type, wobbles when you stop"), ("cat", "Cat at the window", "the tail swings the seconds"),
    ("bearing", "Machine poster", "the part turns and comes apart"), ("marker", "Mirror cube", "turns, one side for each notification"), ("city", "Sound city", "towers follow the music"), ("tunnel", "Line tunnel", "flies faster the faster you type"),
    ("ribbon", "Ribbon of lines", "twists with the music"), ("stack", "Stacked figures", "the stack turns when the minute changes"), ("ridges", "Line mountains", "you fly slowly over them"), ("dots", "Dot ball", "bulges with every key"),
    ("cell_torus", "Ring of characters", "turns, made of letters"), ("cell_jelly", "Jellyfish of characters", "pulses with the music"), ("gauge", "Rev counter", "shows your typing speed"), ("keyboard", "Your keyboard", "keys go down as you press them"),
    ("gyro", "Gyroscope", "three rings: hour, minute, second"), ("orrery", "Planet clock", "planets go round as hands"), ("tourbillon", "Tourbillon", "turns once a minute"), ("cradle", "Swinging balls", "tick the seconds"),
    ("hourglass", "Hourglass", "runs out in one hour, then turns over"), ("ice", "Ice block", "melts with the day, turns slowly"), ("chrome", "Chrome figures", "turn over when the time changes"),
    ("cubes", "Number cubes", "roll to the next number"), ("globe", "Snow globe", "the real weather is inside"), ("lighthouse", "Lighthouse", "the beam goes round, seconds"), ("island", "Windmill island", "turns with the real wind"),
    ("station", "Space station", "a ship docks with each notification"), ("balloons", "Balloons", "one for each notification"), ("submarine", "Submarine", "dives deeper as the battery empties")]


def shown(im):  # as the display has it: 320 x 172, 16-bit colours, dithered
    q = im.convert("RGB").resize((W, H), Image.Resampling.BOX); m = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5); out = []
    for i, c in enumerate(q.getdata()):
        t = (m[(i // W & 3) * 4 + (i % W & 3)] / 16 - .47) * .9; out.append(tuple(max(0, min(255, round(round(v / u + t) * u))) for v, u in zip(c, (255 / 31, 255 / 63, 255 / 31))))
    q.putdata(out); return q


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); small = {}
    for name, _, _ in IDEAS: small[name] = shown(globals()[name]().im); small[name].save(os.path.join(OUT, name + ".png"))
    per, cols = 6, 2
    for s in range(0, len(IDEAS), per):
        part = IDEAS[s:s + per]; rows = (len(part) + 1) // 2; im = Image.new("RGB", (cols * 664 + 24, rows * 412 + 20), "#15171b"); d = ImageDraw.Draw(im); f, g = (ImageFont.truetype(os.path.join(FONTS, n), z) for n, z in (("Barlow-SemiBold.ttf", 28), ("Barlow-Regular.ttf", 23)))
        for i, (name, title, live) in enumerate(part):
            x, y = 24 + i % 2 * 664, 20 + i // 2 * 412; im.paste(small[name].resize((640, 344), Image.Resampling.NEAREST), (x, y)); head = "%d  %s" % (s + i + 1, title); d.text((x, y + 372), head, "#ffffff", f, "lm"); d.text((x + d.textlength(head, f) + 14, y + 373), live, "#aab2bd", g, "lm")
        im.save(os.path.join(OUT, "sheet%d.png" % (s // per + 1)))
