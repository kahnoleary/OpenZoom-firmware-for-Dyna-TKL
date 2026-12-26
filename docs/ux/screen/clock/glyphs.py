# SPDX-License-Identifier: GPL-3.0-or-later
"""Figures and signs for the clock themes, all our own drawings: centre lines, drawn over with a pen."""
import math
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from make_options import (QPainterPath, QPainterPathStroker, QPointF, QRectF, Qt, QTransform, circle, poly, rounded, words, width)      # noqa: E402,F401

K = .5523                                          # a quarter circle as a curve


def pen(line, w, thin=None, angle=0, cap="round", join="round"):
    """A line drawn with a pen. thin = a flat nib, w wide and `thin` high, turned by angle: a circle seen through a skewed glass."""
    thin = thin or w
    t = QTransform(); t.rotate(angle); t.scale(w, thin)
    s = QPainterPathStroker(); s.setWidth(1); s.setCurveThreshold(.002)
    s.setCapStyle({"round": Qt.PenCapStyle.RoundCap, "flat": Qt.PenCapStyle.FlatCap}[cap])
    s.setJoinStyle({"round": Qt.PenJoinStyle.RoundJoin, "miter": Qt.PenJoinStyle.MiterJoin}[join])
    back, ok = t.inverted()
    big = QTransform.fromScale(100, 100)           # Qt simplifies better in large numbers
    s.setWidth(100)
    return (t * QTransform()).map(QTransform.fromScale(.01, .01).map(s.createStroke((back * big).map(line)).simplified()))


def oval(x0, y0, x1, y1, k=K):
    """An oval; k above .55 makes it squarer."""
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    p = QPainterPath(QPointF(cx, y0))
    p.cubicTo(cx + rx * k, y0, x1, cy - ry * k, x1, cy); p.cubicTo(x1, cy + ry * k, cx + rx * k, y1, cx, y1)
    p.cubicTo(cx - rx * k, y1, x0, cy + ry * k, x0, cy); p.cubicTo(x0, cy - ry * k, cx - rx * k, y0, cx, y0)
    p.closeSubpath()
    return p


def line(*pts):
    p = QPainterPath(QPointF(*pts[0]))
    for a in pts[1:]:
        p.lineTo(*a) if len(a) == 2 else p.cubicTo(*a)
    return p


def join(*ps):
    out = QPainterPath()
    for p in ps:
        out = out.united(p)
    return out


def moved(p, x, y, k=1):
    return QTransform(k, 0, 0, k, x, y).map(p)


# ------------------------------------------------------------ one cutter: every line one width, round ends (Milled)
def strokes(d, w, h, t, k=.72):
    """The way the cutter goes for each figure: one or two lines, drawn in this order."""
    a, b, c, e = t / 2, t / 2, w - t / 2, h - t / 2
    W, H, m = c - a, e - b, (a + c) / 2
    if d == "0": return [oval(a, b, c, e, k)]
    if d == "1":
        x = w * .62
        return [line((x - w * .40, b + h * .20), (x, b), (x, e))]
    if d == "2": return [line((a, b + H * .24), (a, b + H * .09, a + W * .20, b, m, b), (c - W * .18, b, c, b + H * .10, c, b + H * .25), (c, b + H * .47, a + W * .16, e - H * .32, a, e), (c, e))]
    if d == "3": return [line((a, b + H * .19), (a + W * .04, b + H * .07, a + W * .22, b, m, b), (c - W * .16, b, c - W * .03, b + H * .09, c - W * .03, b + H * .22), (c - W * .03, b + H * .37, c - W * .22, b + H * .46, m - W * .10, b + H * .46), (c - W * .14, b + H * .46, c, b + H * .57, c, b + H * .73), (c, e - H * .09, c - W * .20, e, m, e), (a + W * .20, e, a + W * .02, e - H * .08, a, e - H * .21))]
    if d == "4": return [line((a + W * .56, b), (a, e - H * .27), (c, e - H * .27)), line((a + W * .74, b + H * .44), (a + W * .74, e))]
    if d == "5": return [line((c - W * .06, b), (a + W * .10, b), (a + W * .04, b + H * .47), (a + W * .20, b + H * .38, a + W * .34, b + H * .355, m, b + H * .355), (c - W * .14, b + H * .355, c, b + H * .48, c, b + H * .67), (c, e - H * .12, c - W * .18, e, m - W * .02, e), (a + W * .20, e, a + W * .04, e - H * .06, a, e - H * .17))]
    if d == "7": return [line((a, b), (c, b), (c - W * .10, b + H * .24, a + W * .32, b + H * .55, a + W * .28, e))]
    if d == "8": return [oval(a + W * .06, b, c - W * .06, b + H * .45, .64), oval(a, b + H * .45, c, e, .64)]
    if d in "69":
        q = b + (e - b) * .60
        p = [oval(a, b, c, q, .64), line((c, (b + q) / 2), (c, e - (c - a) * .62), (c, e - (c - a) * .18, c - (c - a) * .25, e, (a + c) / 2, e), (a + (c - a) * .22, e, a + (c - a) * .08, e - h * .05, a + (c - a) * .02, e - h * .10))]
        return p if d == "9" else [QTransform(-1, 0, 0, -1, w, h).map(x) for x in p][::-1]
    raise ValueError(d)


def cutter(d, w, h, t, k=.72):
    return join(*(pen(p, t) for p in strokes(d, w, h, t, k)))


# ------------------------------------------------------------ a flat nib: small figures and capital figures (Lower case)
def bowl(x0, y0, x1, y1, w, thin):
    """An oval with thick sides and thin top and foot."""
    return oval(x0, y0, x1, y1, .57).subtracted(oval(x0 + w, y0 + thin, x1 - w, y1 - thin, .60))


def nib(d, x, capital, w, thin, big=1.5):
    """Baseline at 0, x = the height of small figures; the capitals are `big` times as high. -> (outline, advance)"""
    a, b = w / 2, thin / 2
    H = x * big if capital else x
    if d == "0":
        W = x * (1.02 if capital else 1.06)
        return bowl(0, -H, W, 0, w, thin), W
    if d == "1":
        W = x * .62
        c = W * .54
        stem = QPainterPath(); stem.addRect(QRectF(c - w * .46, -H + b, w * .92, H - b))
        foot = QPainterPath(); foot.addRect(QRectF(c - x * .27, -thin, x * .54, thin))
        flag = poly((c - w * .46, -H), (c + w * .46, -H), (c + w * .46, -H + thin), (c - w * .46, -H + x * .20), (c - x * .30, -H + x * .24), (c - x * .30, -H + x * .24 - thin * .8))
        return join(stem, foot, flag), W
    if d == "9":
        W = x * (1.0 if capital else .98)
        top, low = (-H + b, -H * .40) if capital else (-x + b, -x * .06)
        end = -b if capital else x * .46
        r = W - a
        tail = line((r, (top + low) / 2), (r, low + (end - low) * .45, W * .66, end - x * .10, W * .20, end))
        return join(bowl(0, top - b, W, low + b, w, thin), pen(tail, w, thin)), W
    if d == ":":
        W = x * .40
        r = w * .44
        return join(circle(W / 2, -r, r), circle(W / 2, -x + r, r)), W
    raise ValueError(d)


# ------------------------------------------------------------ cut with a knife and a compass (Overprint)
def block(d, w, h, t):
    if d == "0":
        o = rounded(0, 0, w, h, w / 2)
        return o.subtracted(rounded(t, t, w - 2 * t, h - 2 * t, (w - 2 * t) / 2))
    if d == "1":
        return poly((w * .5 - t * .1, 0), (w * .5 + t * .9, 0), (w * .5 + t * .9, h), (w * .5 - t * .1, h), (w * .5 - t * .1, t), (0, t), (0, t * .55))
    if d == "9":
        r = w / 2
        leg = poly((w - t, r), (w, r), (w, h), (w - t, h))
        return circle(r, r, r).subtracted(circle(r, r, r - t)).united(leg)
    r = w / 2
    box = QPainterPath(); box.addRect(QRectF(0, 0, w, h))
    if d == "6": return QTransform(-1, 0, 0, -1, w, h).map(block("9", w, h, t))
    if d == "7": return poly((0, 0), (w, 0), (w, t * .9), (w * .56, h), (w * .56 - t * 1.08, h), (w - t * 1.22, t), (0, t))
    if d == "4":
        x, y = w * .56, h * .62; k = (x - t * .1) / (y - t * .1)         # the stem, the bar, and how the sloping side leans
        out = poly((x - t * .1, 0), (x + t, 0), (x + t, y), (w, y), (w, y + t), (x + t, y + t), (x + t, h), (x, h), (x, y + t), (0, y + t), (0, y - t * .1))
        e = t * 1.07; return out.subtracted(poly((x, y - t * .1 - (x - e) / k), (x, y), (e - t * .1 * k, y)))
    if d == "2":                                                         # outer and inner bow, then the sloping bar that touches both
        def touch(k, px, py):                                            # where a line from (px, py) touches the circle of radius k on the right
            dx, dy = px - r, py - r; q = math.atan2(dy, dx) - math.acos(k / math.hypot(dx, dy)); return r + k * math.cos(q), r + k * math.sin(q)
        def bow(k, q0, q1): return [(r + k * math.cos(q0 + (q1 - q0) * i / 40), r + k * math.sin(q0 + (q1 - q0) * i / 40)) for i in range(41)]
        i, foot = r - t, h - t; a, b = touch(r, t * 1.36, foot), touch(i, 0, foot - t * .28); qa, qb = (math.atan2(y - r, x - r) for x, y in (a, b))
        return poly(*bow(r, -math.pi, qa), (t * 1.36, foot), (w, foot), (w, h), (0, h), (0, foot - t * .28), *bow(i, qb, -math.pi))
    def bowl(x, y, w, h): i = oval(x + t, y + t, x + w - t, y + h - t, .5523); return oval(x, y, x + w, y + h, .5523).subtracted(i)
    def arc(y0, y1, k, q0, q1):                                         # of the oval between y0 and y1, k inside it; degrees, clockwise from the right
        return [(r + (r - k) * math.cos(math.radians(q0 + (q1 - q0) * i / 48)), (y0 + y1) / 2 + ((y1 - y0) / 2 - k) * math.sin(math.radians(q0 + (q1 - q0) * i / 48))) for i in range(49)]
    half = (h + t) / 2
    if d == "3":
        low = h - half             # where the two bows meet on the right
        return poly(*arc(0, half, 0, -180, math.degrees(math.asin(1 - t / half))), *arc(low, h, 0, -math.degrees(math.asin(1 - t / half)), 180), *arc(low, h, t, 180, -90), *arc(0, half, t, 90, -180))
    if d == "8": return bowl(0, 0, w, half).united(bowl(0, h - half, w, half))
    if d == "5":
        y, x = h * .345, w * .05; return poly((x, 0), (w * .95, 0), (w * .95, t), (x + t, t), (x + t, y), *arc(y, h, 0, -90, 180), *arc(y, h, t, 180, -90), (x, y + t))
    raise ValueError(d)


# ------------------------------------------------------------ signs, in a box of 24 x 24
def bluetooth(t=2.6):
    return pen(line((5.5, 6.6), (18, 17.2), (12, 22.6), (12, 1.4), (18, 6.8), (5.5, 17.4)), t)


def cloud_sign(t=0):
    """A cloud with a flat foot, 30 x 20."""
    p = rounded(0, 8.6, 30, 11.4, 5.7).united(circle(11.4, 8.4, 7.4)).united(circle(20.8, 9.6, 5.6))
    if not t:
        return p
    s = QPainterPathStroker(); s.setWidth(t * 2)
    return p.subtracted(p.intersected(s.createStroke(p)))


def diamond(cx, cy, rx, ry=None):
    ry = ry or rx
    return poly((cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy))
