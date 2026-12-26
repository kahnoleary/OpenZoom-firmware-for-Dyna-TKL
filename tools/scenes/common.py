# SPDX-License-Identifier: GPL-3.0-or-later
"""What the scene themes share (docs/screen-parts.md): from rendered pictures to films, live parts and text. Needs Pillow."""
import math
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path[:0] = [os.path.join(ROOT, "pc-app"), os.path.join(ROOT, "tools", "film")]
from openzoom_app import film, parts as P, screentheme as T   # noqa: E402,F401
import make_film                                              # noqa: E402

W, H = 320, 172
TOP = (31, 63, 31)
FONTS = os.path.join(ROOT, "pc-app", "openzoom_qt", "qml", "bench", "fonts")
BAYER = [[0]]
for _ in range(3):
    BAYER = [[4 * v for v in r] + [4 * v + 2 for v in r] for r in BAYER] + [[4 * v + 3 for v in r] + [4 * v + 1 for v in r] for r in BAYER]


def picture(path):
    """-> rows of (r, g, b) as levels of the screen (0 to 31, 63, 31), not rounded."""
    with Image.open(path) as im:
        im = im.convert("RGB").resize((W, H), Image.LANCZOS)
    d = im.tobytes()
    return [[(d[i] * 31 / 255, d[i + 1] * 63 / 255, d[i + 2] * 31 / 255) for i in range(3 * y * W, 3 * (y + 1) * W, 3)] for y in range(H)]


def shade(raw, foot):
    """A picture with its foot darkened, where the words are."""
    if not foot:
        return raw
    im = Image.frombytes("RGB", (W, H), raw)
    m = Image.new("L", (1, H))
    m.putdata([round(255 * (1 - foot * min(1, max(0, (y - 126) / 20)) ** 1.5)) for y in range(H)])
    return Image.composite(im, Image.new("RGB", (W, H)), m.resize((W, H))).tobytes()


def make(paths, fps, quality, foot=0.):
    """A film of rendered pictures -> its bytes. foot: how much darker the words' place is."""
    d = tempfile.mkdtemp()
    raw, out = os.path.join(d, "in.rgb"), os.path.join(d, "out.ozf")
    had = {}
    with open(raw, "wb") as f:
        for p in paths:
            if p not in had:
                had = {p: shade(make_film.picture(p), foot), **({paths[0]: had[paths[0]]} if paths[0] in had else {})}
            f.write(had[p])
    print(" ", make_film.pack(raw, out, fps, quality).split(": ", 1)[1], flush=True)
    data = open(out, "rb").read()
    os.remove(raw), os.remove(out), os.rmdir(d)
    return data


def levels(px):
    """A picture of the film -> rows of (r, g, b) levels."""
    return [[(v >> 11, v >> 5 & 63, v & 31) for v in px[y * W:(y + 1) * W]] for y in range(H)]


def pack565(c):
    return c[0] << 11 | c[1] << 5 | c[2]


def rounded(c, x, y, seed):
    t = (BAYER[(y + seed * 3) & 7][(x + seed * 5) & 7] + .5) / 64
    return tuple(max(0, min(top, math.floor(v + t))) for v, top in zip(c, TOP))


def over(ground, wanted, x, y, seed, most=None):
    """How to make the wanted colour out of the ground: (colour, share). most: the brightest the ground ever gets there."""
    share = 31
    for g, w, top, m in zip(ground, wanted, TOP, most or ground):
        if w < g - .5:                                            # darker: less of the ground comes through
            share = min(share, math.floor(32 * max(0., w) / g))
        if m > g and top - w < m - g:                             # never brighter than there is
            share = min(share, math.floor(32 * max(0., top - w) / (m - g)))
    out = []
    for c, g, top, m in zip(rounded(wanted, x, y, seed), ground, TOP, most or ground):
        out.append(max(0, min(c - (int(g) * share >> 5), top - (int(m) * share >> 5))))
    return pack565(out), share


def runs(pixel, box=(0, 0, W, H)):
    """pixel(x, y) -> None, a colour or (colour, share), for a box -> the lines of a part."""
    x0, y0, x1, y1 = box
    out = {}
    for x in range(x0, x1):
        line = [None] * y0 + [pixel(x, y) for y in range(y0, y1)] + [None] * (H - y1)
        if any(p is not None for p in line):
            out[W - 1 - x] = P.line(line)
    return out


def flat(shape, colour, share=1.):
    """Paint: shape = an L picture at 4 times the size, laid over whatever is there."""
    m, c = shape.resize((W, H), Image.BOX).tobytes(), tuple(int(colour[i:i + 2], 16) * t / 255 for i, t in zip((1, 3, 5), TOP))

    def pixel(x, y):
        a = m[y * W + x] / 255 * share
        if a < .03:
            return None
        k = max(0, min(31, round(32 * (1 - a))))
        return pack565([round(v * a) for v in c]) if a > .985 else (pack565([min(round(v * a), t - (t * k >> 5)) for v, t in zip(c, TOP)]), k)
    b = shape.getbbox()
    return runs(pixel, (b[0] // 4, b[1] // 4, min(W, b[2] // 4 + 1), min(H, b[3] // 4 + 1)))


def canvas():
    im = Image.new("L", (W * 4, H * 4), 0)
    return im, ImageDraw.Draw(im)


def letters(name, cap, last=90):
    """Space to `last`, and the degree sign."""
    get = lambda a, b: T.font_from_file(os.path.join(FONTS, name + ".ttf"), round(cap / .7 * 1.2), first=a, last=b, spacing=0)
    font = get(32, last)
    if last > 57:
        font.glyphs += [(0, b"")] * (0xB0 - last - 1) + get(0xB0, 0xB0).glyphs
    return font


def words(theme_fonts, base, colour, x_date, x_temp, x_count, count_colour, cap):
    """The line at the foot: weekday, date, temperature, the number of notifications."""
    narrow, bold = letters("BarlowSemiCondensed-Medium", cap), letters("Barlow-SemiBold", cap, 57)
    theme_fonts += [narrow, bold]
    y = base - round(cap / .7 * 1.0)
    day = sum(T._glyph_width(narrow, 1, c) for c in "THU ") + 2        # the date does not move
    c = T.hex565(colour)
    line = [T.Widget(T.T_WEEKDAY, x_date + day - T._glyph_width(narrow, 1, " "), y, 1, align=T.RIGHT, fg=c), T.Widget(T.T_DATE, x_date + day, y, 1, fg=c, flags=3),
            T.Widget(T.T_VALUE, x_temp, y, 1, align=T.RIGHT, fg=c, slot=24, text="\xb0"), T.Widget(T.T_VALUE, x_count, y, 2, align=T.CENTRE, fg=T.hex565(count_colour), slot=30, flags=2)]
    for w in line:
        w.flags |= T.F_TRANS
    return line


def signs(x, y, colour, k=1.):
    """The small signs of the link and the battery, 20 x 20 from (x, y): Bluetooth and which one, 2.4 GHz, low battery. On the cable there is none."""
    from PIL import ImageFont
    out = []
    def at(*q): return [((x + a * k) * 4, (y + b * k) * 4) for a, b in q]
    font = ImageFont.truetype(os.path.join(FONTS, "Barlow-SemiBold.ttf"), round(15 * k * 4))
    for n in (1, 2, 3):
        im, d = canvas()
        d.line(at((1, 5.4), (9, 14), (5, 18.4), (5, 1.6), (9, 6), (1, 14.6)), fill=255, width=round(8 * k), joint="curve")
        d.text(((x + 12 * k) * 4, (y + 15.2 * k) * 4), str(n), font=font, fill=255, anchor="ls")
        out.append(P.Part(P.LINK, (n,), flat(im, colour)))
    im, d = canvas()
    for r in (5.4, 9.4):                                          # the small receiver and its waves
        d.arc([at((10 - r, 11.5 - r))[0], at((10 + r, 11.5 + r))[0]], 218, 322, fill=255, width=round(7.5 * k))
    d.ellipse([at((8.2, 9))[0], at((11.8, 12.6))[0]], fill=255)
    d.rounded_rectangle([at((6.4, 14.2))[0], at((13.6, 18.6))[0]], 4 * k, fill=255)
    out.append(P.Part(P.LINK, (4,), flat(im, colour)))
    return out


def battery(x, y, colour, k=1.):
    im, d = canvas()
    def at(a, b): return ((x + a * k) * 4, (y + b * k) * 4)
    d.rounded_rectangle([at(0, 5), at(18, 15.5)], 10 * k, outline=255, width=round(7 * k))
    d.rectangle([at(19.2, 8.2), at(21, 12.4)], fill=255)
    d.rectangle([at(3.2, 8), at(5.8, 12.6)], fill=255)
    return P.Part(P.BATTERY, (1,), flat(im, colour))


def theme(films, live, half=False):
    """films: [(bytes, weather numbers)], the first is there in any other weather; live: (parts, curves)."""
    ws = [T.Widget(T.T_BACKDROP, flags=T.B_FILM, pic=f, alt=sum(1 << v for v in sky) & 0xFFFF, alt2=sum(1 << v for v in sky) >> 16) for f, sky in films]
    return ws + [T.Widget(T.T_PARTS, pic=P.build(*live, half=half))]


def save(ws, fonts, path):
    blob = T.Theme(T.hex565("#05060a"), 0, ws, fonts).build()
    T.parse(blob)
    with open(path, "wb") as f:
        f.write(blob)
    print("%s: %d KB of %d" % (path, len(blob) // 1024, T.MAX_IMAGE // 1024), flush=True)
    return blob
