# SPDX-License-Identifier: GPL-3.0-or-later
"""Milled, the built-in clock: every outline its pictures are made of.   python mill_shapes.py OUT.json
Step 1 of 3 (mill_light.py lights them in Blender, mill_pack.py writes firmware/screen/app/millart.h).

A sheet is one picture to be lit: `small` is engraved, `pockets` are the big figures as the cutter's way, `coin` the enamel disc. `at` says what stands where:
name -> pen position x, base line y, advance."""
import base64
import json
import os
import sys

out = sys.argv[1]
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.argv = ["x", os.path.dirname(os.path.abspath(out))]
import faces                                                                                                          # noqa: E402
from faces import CAP, H, W, QPainterPath, bluetooth, circle, cloud_sign, diamond, join, line, mask, moved, pen, rounded     # noqa: E402
from glyphs import strokes                                                                                             # noqa: E402
from make_options import QPointF, QTransform, font, width                                                             # noqa: E402

faces.KK = K = 3
LETTERS = "ABCDEFGHIJLMNOPRSTUVWY0123456789-+"               # what weekdays, months, the date and the number need
FIGURE = dict(w=47, h=86, t=12, xs=(14, 71, 145, 202), y=17)


def letter(c, kind="narrow", cap=CAP):
    f, k = font(kind, cap); p = QPainterPath()
    p.addText(QPointF(0, 0), f, c.replace("-", "\u2212"))
    return QTransform(k, 0, 0, k, 0, 0).map(p), width(c.replace("-", "\u2212"), kind, cap)


def degree():
    return circle(5.2, -CAP + 4.9, 4.9).subtracted(circle(5.2, -CAP + 4.9, 2.2)), 11


# ------------------------------------------------------------ signs, solid like the letters; the weather in 32 x 26, its foot on the base line
def cloud(x, y, k=1.0): return moved(cloud_sign(), x, y, k)
def sun(cx, cy, r, n=8, gap=2.6, long=4.2, t=2.6, only=None):
    import math
    ray = [pen(line((cx + (r + gap) * math.cos(a), cy + (r + gap) * math.sin(a)), (cx + (r + gap + long) * math.cos(a), cy + (r + gap + long) * math.sin(a))), t)
           for a in (2 * math.pi * i / n for i in (only or range(n)))]
    return join(circle(cx, cy, r), *ray)
def moon(cx, cy, r): return circle(cx, cy, r).subtracted(circle(cx + r * .52, cy - r * .36, r * .86))
def edge(p, q, gap):                                         # p with a gap round q, and q
    from make_options import QPainterPathStroker
    s = QPainterPathStroker(); s.setWidth(2 * gap)
    return p.subtracted(q.united(s.createStroke(q))).united(q)
def fall(xs, y0, y1, dx, t=2.6): return join(*(pen(line((x, y0), (x - dx, y1)), t) for x in xs))
def flakes(at, r=2.1): return join(*(circle(x, y, r) for x, y in at))


def weather(name):
    c = cloud(1, 6)                                          # 30 x 20, foot at y = 26
    high = cloud(3, 0, .86)                                  # 25.8 x 17.2
    if name == "clear": return sun(16, 13, 6.2)
    if name == "clear_night": return moon(16, 13, 11.5)
    if name == "mostly_clear": return edge(sun(19, 11, 5.6, only=(4, 5, 6, 7, 0, 1)), cloud(1, 13.4, .63), 1.8)
    if name == "partly": return edge(sun(21.5, 9, 5, only=(5, 6, 7, 0)), cloud(1, 9.4, .83), 1.8)
    if name == "partly_night": return edge(moon(22, 9, 8), cloud(1, 9.4, .83), 1.8)
    if name == "overcast": return c
    if name == "fog": return join(cloud(4, 0, .78), pen(line((3, 20), (24, 20)), 2.6), pen(line((8, 24.7), (29, 24.7)), 2.6))
    if name == "rain": return join(high, fall((9, 15.5, 22, 28), 21, 25, 1.6))
    if name == "showers": return join(edge(sun(22, 7.4, 4, only=(5, 6, 7, 0), long=2.6, gap=2.2, t=2.3), cloud(2, 5.4, .70), 1.6), fall((8.5, 14.5, 20.5), 22.6, 25.4, 1.2))
    if name == "showers_night": return join(edge(moon(22, 7, 6.6), cloud(2, 5.4, .70), 1.6), fall((8.5, 14.5, 20.5), 22.6, 25.4, 1.2))
    if name == "snow": return join(high, flakes(((8.4, 21.2), (16, 24.2), (23.6, 21.2))))
    if name == "thunder": return edge(high, pen(line((17.6, 10.5), (13.6, 17.6), (18.6, 17.6), (14.4, 24.6)), 2.8), 1.5)
    raise KeyError(name)


def plug():                                                  # the cable: a USB plug, upright
    return join(rounded(6.2, 9.4, 12.4, 9.6, 2.2), rounded(8.4, 1.4, 8.2, 9, 1).subtracted(join(rounded(10, 3.6, 1.8, 2.6, .3), rounded(13.2, 3.6, 1.8, 2.6, .3))), pen(line((12.4, 18), (12.4, 22.8)), 2.8))


def receiver():                                              # 2.4 GHz: the small receiver, and its waves
    import math
    def arc(r, a0=-142, a1=-38, n=16):
        q = [(12.4 + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), 15.4 + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
        return pen(line(*q), 2.5)
    return join(circle(12.4, 14.6, 2.5), arc(7.2), arc(12.2), rounded(8.1, 18.6, 8.6, 5, 1.2))


def battery():                                               # nearly empty
    b = rounded(3, 6.6, 17.4, 11.6, 3).subtracted(rounded(5.5, 9.1, 12.4, 6.6, 1))
    return join(b, rounded(21, 10, 2.4, 4.8, 1), rounded(6.8, 10.4, 2.6, 4, .6))


WX = ("clear", "clear_night", "mostly_clear", "partly", "partly_night", "overcast", "fog", "rain", "showers", "showers_night", "snow", "thunder")   # screentheme.WX_ICONS
LINKS = dict(bt=lambda: bluetooth(3), usb=plug, radio=receiver, low=battery)


# ------------------------------------------------------------ sheets
def words_sheet():
    x, y, at, parts = 10, 40, {}, []
    for name in list(LETTERS) + ["degree"]:
        p, adv = degree() if name == "degree" else letter(name)
        if x + adv + 8 > W - 8: x, y = 10, y + 34
        parts.append(moved(p, x, y)); at[name] = (x, y, round(adv)); x += round(adv) + 8
    return dict(small=join(*parts)), at


def signs_sheet():
    at, parts = {}, []
    for i, name in enumerate(WX):
        x, y = 12 + 50 * (i % 6), 20 + 44 * (i // 6)
        parts.append(moved(weather(name), x, y)); at["wx_" + name] = (x, y + 26, 32)
    for i, (name, f) in enumerate(LINKS.items()):
        x, y = 12 + 50 * i, 112
        parts.append(moved(f(), x, y)); at["link_" + name] = (x, y + 24, 25)
    return dict(small=join(*parts)), at


def points(p, n=90): return [(p.pointAtPercent(i / n).x(), p.pointAtPercent(i / n).y()) for i in range(n + 1)]
f = FIGURE
ways = {d: [points(p) for p in strokes(d, f["w"], f["h"], f["t"])] for d in "0123456789"}
ways["-"] = [points(line((f["w"] * .22, f["h"] / 2), (f["w"] * .78, f["h"] / 2)))]
seam, coin = rounded(16, 112, 288, 9, 4.5), circle(283, 38, 21)
(words, w_at), (signs, s_at) = words_sheet(), signs_sheet()
sheets = dict(plate=dict(), caps=dict(caps=1), coin=dict(coin=1), words=dict(small="words", plain=1), signs=dict(small="signs", plain=1))
sheets.update({"figure_" + d: dict(digits=d * 4) for d in ways})
number = {k: letter(k, "barlow" if n == 1 else "narrow", CAP if n == 1 else 19) for n in (1,) for k in "0123456789"}
b64 = lambda p: base64.b64encode(mask(p)).decode()
# the number in the coin is flat paint: only how much of each pixel it covers, one wide figure or two or three narrow ones
coin_no = {}
for size, (kind, cap) in dict(big=("barlow", 24), two=("narrow", 21), three=("narrow", 16)).items():
    x, parts, at = 6, [], {}
    for c in "0123456789+":
        p, adv = letter(c, kind, cap); parts.append(moved(p, x, 60)); at[c] = (x, 60, round(adv)); x += round(adv) + 8
    coin_no[size] = dict(mask=b64(join(*parts)), at=at, cap=cap)
json.dump(dict(k=K, figure=f, way=ways, sheets=sheets, masks=dict(words=b64(words["small"]), signs=b64(signs["small"]), seam=b64(seam), coin=b64(coin)), at=dict(words=w_at, signs=s_at), coin_no=coin_no,
               coin=(283, 38, 21), wx=WX, links=list(LINKS)), open(out, "w"))
if os.environ.get("SHOW"):
    from PIL import Image
    im = Image.new("L", (W * K, 2 * H * K)); [im.paste(Image.frombytes("L", (W * K, H * K), mask(p["small"])), (0, i * H * K)) for i, p in enumerate((words, signs))]; im.save(os.environ["SHOW"])
