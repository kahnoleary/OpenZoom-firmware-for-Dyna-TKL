#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Six themes with a film behind and a live 3D object in front (docs/screen-scenes.md): Sword, Night Drive, Stone, Weather Vane, Planet of Signs, Lantern.

    python tools/scenes/make_film3d.py OUT [sword drive stone vane planet lantern]       writes OUT/Sword.ozt and so on

Needs Pillow and a C compiler. Everything is drawn here, nothing comes from elsewhere. Every film goes round without a jump: whatever moves in it does so a
whole number of times. Nothing in a film has to keep step with an object, since the two clocks may drift apart when a picture is late."""
import functools
import math
import os
import random
import re
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import common as C                                                    # noqa: E402
import make_live3d as L                                               # noqa: E402
from make_live3d import S, T, ball, solid                             # noqa: E402

W, H, Z = 320, 172, 4
sin, cos, tau = math.sin, math.cos, math.tau


# ---- models: x to the right, y up, z away
def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def toon(*steps):
    """Flat paint in a few steps, lit from the upper left: ((from how light, colour), ...), the lightest first."""
    out = []
    for y in range(16):
        for x in range(16):
            a, b = (x - 7.5) / 7, -(y - 7.5) / 7
            q = min(1, a * a + b * b)
            v = -.45 * a + .68 * b + .58 * math.sqrt(1 - q)
            out.append(rgb(next((c for k, c in steps if v >= k), steps[-1][1])))
    return out


def join(*pieces):
    c, f = [], []
    for pc, pf in pieces:
        f += [tuple(i + len(c) for i in q) for q in pf]
        c += pc
    return c, f


def outward(piece):
    """A piece without dents: every face turned to look away from its middle."""
    c, f = piece
    mid = [sum(p[i] for p in c) / len(c) for i in range(3)]
    out = []
    for q in f:
        a, b, d = (c[i] for i in q[:3])
        u, v = [b[i] - a[i] for i in range(3)], [d[i] - a[i] for i in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        out.append(q if sum(n[i] * (a[i] - mid[i]) for i in range(3)) > 0 else q[::-1])
    return c, out


def rings(*rows):
    """Rows of the same number of corners, one after the other, closed at both ends (up to 4 corners a cap face)."""
    n, c, f = len(rows[0]), [p for r in rows for p in r], []
    for k in range(len(rows) - 1):
        f += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for i in range(n)]
    for base in (0, (len(rows) - 1) * n):
        f += [(base, base + i, base + i + 1, base + min(i + 2, n - 1)) if i + 2 < n else (base, base + i, base + i + 1) for i in range(1, n - 1, 2)]
    return c, f


def box(x0, x1, y0, y1, z0, z1):
    return outward(rings([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]))


def lathe(n, *rows):
    return outward(rings(*[[(r * cos(tau * i / n), y, r * sin(tau * i / n)) for i in range(n)] for r, y in rows]))


def cut_out(points, thick):
    """A flat shape (x, y, against the clock) as a plate."""
    n, left, tri = len(points), list(range(len(points))), []
    side = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    while len(left) > 3:
        for k in range(len(left)):
            i, j, m = left[k - 1], left[k], left[(k + 1) % len(left)]
            a, b, c = points[i], points[j], points[m]
            if side(a, b, c) > 0 and not any(side(a, b, points[q]) >= 0 and side(b, c, points[q]) >= 0 and side(c, a, points[q]) >= 0 for q in left if q not in (i, j, m)):
                tri.append((i, j, m))
                del left[k]
                break
        else:
            raise ValueError("the outline crosses itself")
    tri.append(tuple(left))
    c = [(x, y, z) for z in (-thick, thick) for x, y in points]
    return c, [t[::-1] for t in tri] + [tuple(i + n for i in t) for t in tri] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]


def thing(piece, crease=.02):
    c, f = piece                                               # a model file has z towards us
    return solid([(x, y, -z) for x, y, z in c], [q[::-1] for q in f], crease=crease, pivot=(0, 0, 0), scale=1)


def quiet(x, y):
    """Where the clock is nothing drifts by."""
    return x < 146 and y < 98


# ---- drawing behind
def new(colour):
    im = Image.new("RGB", (W * Z, H * Z), colour)
    return im, ImageDraw.Draw(im)


def disc(d, x, y, r, **k):
    d.ellipse([(x - r) * Z, (y - r) * Z, (x + r) * Z, (y + r) * Z], **k)


def bars(d, x, y, colour, rows=((0, 46), (10, 70), (-8, 38)), high=7):
    """A cloud as in old prints: bars with round ends, one on the other."""
    for k, (dx, long) in enumerate(rows):
        d.rounded_rectangle([(x + dx) * Z, (y + k * high) * Z, (x + dx + long) * Z, (y + k * high + high - 1.6) * Z], radius=high / 2 * Z, fill=colour)


def hemp(d, x0, y0, x1, y1, size, colour, width=3):
    """The hemp leaf pattern."""
    h = size * math.sqrt(3) / 2
    for r in range(int((y1 - y0) / h) + 3):
        for c in range(int((x1 - x0) / size) + 3):
            x, y = x0 + (c - 1) * size + (size / 2 if r % 2 else 0), y0 + (r - 1) * h
            for a, b, e in (((x, y), (x + size, y), (x + size / 2, y + h)), ((x + size, y), (x + size / 2, y + h), (x + 1.5 * size, y + h))):
                m = (a[0] + b[0] + e[0]) / 3, (a[1] + b[1] + e[1]) / 3
                for p, q in ((a, b), (b, e), (e, a), (a, m), (b, m), (e, m)):
                    d.line([p[0] * Z, p[1] * Z, q[0] * Z, q[1] * Z], fill=colour, width=width)


def drifting(rnd, n, loop, high=190, sway=8, turns=(1, 2)):
    """Things that fall and sway: for each, a function of the time -> (x, y, how near, an angle)."""
    some = []
    for _ in range(n):
        x0, p0, k, r, w, near = rnd.uniform(0, W + 50), rnd.random(), rnd.choice(turns), rnd.uniform(0, tau), rnd.choice((2, 3, 4)), rnd.uniform(.55, 1)
        def at(t, x0=x0, p0=p0, k=k, r=r, w=w, near=near):
            p = (p0 + k * t / loop) % 1
            return x0 - 55 * p + sway * sin(tau * w * t / loop + r), high * p - 9, near, r + tau * w * t / loop
        some.append(at)
    return some


# ---- A: a sword before the sun
def blade():
    rows = []
    for k in range(8):
        u = k / 7
        y, x, w = -34 + 104 * u, -9 * u * u + 3 * u, 5.4 - 1.2 * u
        rows.append([(x - w * .8, y, 0), (x + .6, y, -1.7), (x + w, y, 0), (x + .6, y, 1.7)])
    x = rows[-1][0][0]
    rows.append([(x - .4, 78, 0), (x - .1, 77.8, -.1), (x + .2, 77, 0), (x - .1, 77.8, .1)])
    steel = S.Object(thing(outward_rows(rows)), part=1)
    guard = S.Object(thing(lathe(8, (12, -36.5), (12, -34))), part=2)
    grip = S.Object(thing(join(lathe(6, (3.6, -76), (3.9, -66), (3.3, -56), (3.9, -46), (3.6, -36)), lathe(6, (4.6, -78), (4.6, -74)))), part=3)
    for o in (steel, guard, grip):
        o.roll, o.moves = 38, [S.Move(S.TURN, S.RUN, 40), S.Move(S.ROLL, S.SWING, 3, 9), S.Move(S.Y, S.SWING, 3, 6), S.Move(S.TURN, S.KICK, 90, 1.6, over=3, trigger=S.NEWS)]
    return S.build([steel, guard, grip], S.sheet(toon((.86, "#ffffff"), (.52, "#cfd8df"), (.2, "#8fa0b0"), (-9, "#43546b")), toon((.7, "#f2c879"), (.3, "#c08a3c"), (-9, "#6d4a1c")),
                                                 toon((.75, "#3f5580"), (.35, "#22355c"), (-9, "#101c36"))), (228, 86), 400, tilt=8)


def outward_rows(rows):
    """Bent pieces: each stretch between two rows is without dents, the whole is not."""
    c, f = [p for r in rows for p in r], []
    n = len(rows[0])
    for k in range(len(rows) - 1):
        two = rows[k] + rows[k + 1]
        some = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        _, some = outward((two, some))
        f += [tuple(i + k * n for i in q) for q in some]
    ends = outward((rows[0] + [(0, rows[1][0][1], 0)], [(0, 1, 2, 3)]))[1]
    return c, f + ends


def a_ground(t, loop, _):
    im, d = new("#ead9bb")
    disc(d, 228, 84, 66, fill="#d13a22")
    for x, y, v in ((12, 112, 12), (178, 24, 9)):
        bars(d, x + v * sin(tau * t / loop), y, "#f7eedd")
    band, b = new("#1d3358")
    hemp(b, 0, 148, W, H, 17, "#53719c")
    im.paste(band.crop((0, 146 * Z, W * Z, H * Z)), (0, 146 * Z))
    d.line([0, 146 * Z, W * Z, 146 * Z], fill="#c9a25a", width=6)
    for at in drifting(random.Random(4), 26, loop, turns=(1, 1, 2)):
        x, y, near, a = at(t)
        if quiet(x, y):
            continue
        thin = abs(cos(a * 1.0)) * .7 + .3
        p = [(x + near * (4 * cos(q) * cos(a) - 2.4 * thin * sin(q) * sin(a)), y + near * (4 * cos(q) * sin(a) + 2.4 * thin * sin(q) * cos(a))) for q in (tau * i / 12 for i in range(12))]
        d.polygon([(u * Z, s * Z) for u, s in p], fill="#f0a8a0" if near > .8 else "#e58d86")
    return im


# ---- B: a car at night
def quads(z, *rows):
    """Flat pieces that look towards us: (x0, x1, y0, y1)."""
    c, f = [], []
    for x0, x1, y0, y1 in rows:
        n = len(c); c += [(x0, y0, z), (x0, y1, z), (x1, y1, z), (x1, y0, z)]; f.append((n, n + 1, n + 2, n + 3))
    return c, f


def car():
    def ring(z, w, low, mid, top, shoulder):                    # six corners: sill, widest line, shoulder
        return [(-w * .94, low, z), (w * .94, low, z), (w, mid, z), (w * shoulder, top, z), (-w * shoulder, top, z), (-w, mid, z)]
    rows = [ring(-38, 19.5, 5, 12, 17, .86), ring(-22, 21, 4, 12, 17.5, .84), ring(-4, 18.5, 4, 11, 15.5, .88), ring(20, 20.5, 4, 10, 14, .8), ring(42, 15.5, 4, 7, 8.5, .8)]
    c, f = outward(rings(*rows))
    tail = {0, 1, 2, 3, 4, 5}
    f = [q for q in f if not set(q) <= tail]                    # the tail is laid out below
    shell = (c, f)
    lip = quads(-38, (-16.8, 16.8, 14.6, 17), (-18.4, -6, 5, 9.4), (6, 18.4, 5, 9.4), (-6, 6, 8.4, 9.4))
    roof = outward(rings([(-10.8, 25.3, -13), (10.8, 25.3, -13), (9.6, 27, -9), (-9.6, 27, -9)], [(-10.8, 25, 4), (10.8, 25, 4), (9.6, 26.6, 0), (-9.6, 26.6, 0)]))
    wing = box(-20, 20, 22.4, 23.8, -42, -35)
    glass = outward(rings([(-15.5, 16.8, -27), (15.5, 16.8, -27), (15.5, 15, 16), (-15.5, 15, 16)], [(-10.4, 25.4, -12), (10.4, 25.4, -12), (10.4, 25, 3), (-10.4, 25, 3)]))
    glass = (glass[0], [q for q in glass[1] if not set(q) <= {4, 5, 6, 7}])    # the roof is its lid
    dark = quads(-38, (-19, -16, 9.4, 14.6), (-6.5, 6.5, 9.4, 14.6), (16, 19, 9.4, 14.6), (-6, 6, 3.4, 8.4))
    legs = quads(-37, (-12.6, -10.9, 16, 22.4), (10.9, 12.6, 16, 22.4))
    lamp = quads(-38, (-16, -6.5, 9.4, 14.6), (6.5, 16, 9.4, 14.6))
    def wheel(x, z, r, n):
        s = 3 if x > 0 else -3
        return outward(rings(*[[(x + k, r - .5 + r * sin(tau * (i + .5) / n), z + r * cos(tau * (i + .5) / n)) for i in range(n)] for k in (-s, s)]))
    tyres = join(wheel(-18, -25, 7, 7), wheel(18, -25, 7, 7), wheel(-17.5, 25, 6, 6), wheel(17.5, 25, 6, 6))
    parts = [S.Object(thing(join(shell, lip, roof, wing)), part=1), S.Object(thing(join(glass, dark, legs)), part=2), S.Object(thing(lamp), part=3), S.Object(thing(tyres), part=4)]
    for o in parts:
        o.at, o.size = (0, -20, -40), 1
        o.moves = [S.Move(S.X, S.SWING, 26, 7), S.Move(S.TURN, S.SWING, 13, 7, .25), S.Move(S.ROLL, S.SWING, -4, 7, .25), S.Move(S.Y, S.SWING, .5, .31), S.Move(S.Z, S.KICK, 40, 2, over=2, trigger=S.NEWS)]
    return S.build(parts, S.sheet(toon((.86, "#fff8b0"), (.72, "#fff04a"), (.5, "#ffd91a"), (.2, "#e0a800"), (-.15, "#9a6a00"), (-9, "#3a2800")),
                                  toon((.88, "#9fb4c8"), (.74, "#4c5a6c"), (.6, "#222833"), (-9, "#0a0b0e")),
                                  toon((.2, "#ff4a30"), (-9, "#c01810")),
                                  toon((.8, "#4a4d55"), (.45, "#24262b"), (-9, "#08080a"))), (206, 108), 429, tilt=13)


def b_town(d, x0, y0):
    """Stars, a second row of houses far away and the town before it. Low behind the words and before the sun."""
    rnd = random.Random(5)
    for _ in range(60):
        x, y = rnd.uniform(0, W), rnd.uniform(2, 60)
        if not (x < 118 and y > 8 or math.hypot(x - x0, y - 74) < 58):
            disc(d, x, y, rnd.choice((.35, .5, .7)), fill=rnd.choice(("#5a5d68", "#8a8d98", "#c9b24a")))
    yield                                                      # the sun is drawn here, behind the houses
    rnd = random.Random(21)
    roof = lambda x: 9 if x < 128 else 12 if abs(x - x0) < 56 else 60
    x = -6
    while x < W:
        w, m = rnd.randrange(9, 20), roof(x) * 1.15 if x > 128 else 10
        h = rnd.uniform(m * .5, m)
        if x + w < x0 - 52 or x > x0 + 52:                     # none cuts into the sun
            d.rectangle([x * Z, (y0 - h) * Z, (x + w) * Z, y0 * Z], fill="#15161b")
        x += w - 2
    x = -8
    while x < W + 8:
        w = rnd.randrange(11, 22)
        m = roof(x + w / 2)
        h = rnd.uniform(m * .45, m)
        cut = min(4, h / 3)
        p = [(x, y0), (x, y0 - h + cut), (x + cut, y0 - h), (x + w, y0 - h), (x + w, y0)]
        d.polygon([(a * Z, b * Z) for a, b in p], fill="#1b1c22", outline="#e8342a" if rnd.random() < .35 else "#3a3c44", width=3)
        for v in range(int((h - 4) / 3.2)):                    # windows
            for u in range(int((w - 3) / 3)):
                if rnd.random() < .42:
                    px, py = x + 2.2 + u * 3, y0 - h + 3.2 + v * 3.2
                    d.rectangle([px * Z, py * Z, (px + 1.5) * Z, (py + 1.3) * Z], fill=rnd.choice(("#ffd91a", "#c79a1a", "#7a6224", "#4b4e58", "#e8342a")))
        if h > 24 and rnd.random() < .7:                       # a mast with a red light
            d.line([(x + w / 2) * Z, (y0 - h) * Z, (x + w / 2) * Z, (y0 - h - 8) * Z], fill="#4b4e58", width=3)
            disc(d, x + w / 2, y0 - h - 8, .9, fill="#ff4a30")
        x += w + rnd.randrange(0, 3)


def b_ground(t, loop, _):                                     # 7/3 s: 14 pieces of road and one stripe of the sun
    im, d = new("#0b0b0d")
    x0, y0 = 206, 80
    town = b_town(d, x0, y0)
    next(town)
    disc(d, x0, y0 - 6, 50, fill="#ffd91a")
    for a, colour in ((52, "#ffc21a"), (66, "#ff9a1f")):       # two flat steps towards the ground
        for y in range(a * Z, y0 * Z):
            h = math.sqrt(max(0, 50 ** 2 - (y / Z - (y0 - 6)) ** 2))
            d.line([(x0 - h) * Z, y, (x0 + h) * Z, y], fill=colour)
    for k in range(7):
        y = y0 - 34 + k * 7 + (t * 3 % 7)
        d.rectangle([(x0 - 60) * Z, y * Z, (x0 + 60) * Z, (y + 1 + (y - 44) * .09) * Z], fill="#0b0b0d")
    next(town, None)
    for x, y, w in ((150, 47, 44), (226, 38, 46), (240, 42, 30)):    # thin clouds before the sun
        d.rounded_rectangle([x * Z, y * Z, (x + w) * Z, (y + 1.8) * Z], radius=4, fill="#2a2320")
    d.rectangle([0, y0 * Z, W * Z, H * Z], fill="#101114")
    pt = lambda x, z: ((x0 + x / z) * Z, (y0 + 92 / z) * Z)    # a place on the road: to the side, away from us
    for k in range(-9, 10):
        if abs(k) > 3:
            d.line([x0 * Z, y0 * Z, (x0 + k * 74) * Z, (y0 + 110) * Z], fill="#22242a", width=3)
    far, near = 60, .8
    d.polygon([pt(-186, far), pt(186, far), pt(186, near), pt(-186, near)], fill="#17181d")
    for s in (-1, 1):                                          # the edge of the road and a rail outside
        d.polygon([pt(s * 180, far), pt(s * 188, far), pt(s * 188, near), pt(s * 180, near)], fill="#e8342a")
        for y, colour, width in ((60, "#4b4e58", 5), (70, "#2c2e35", 4)):
            d.line([x0 * Z, y0 * Z, (x0 + s * 300 / near) * Z, (y0 + y / near) * Z], fill=colour, width=width)
    for k in range(22):                                        # joints between the lanes only: what changes over the whole width is too much for the screen
        z = k + 1 - (t * 6) % 1
        if y0 + 92 / z < H:
            d.line([*pt(-74, z), *pt(74, z)], fill="#24262d", width=max(2, int(7 / z)))
    for k in range(9):
        z, e = max(2 * k + 1 - (t * 6) % 2, .5), max(2 * k + 1.9 - (t * 6) % 2, .5)
        if e > .5:
            for s in (-1, 1):
                d.polygon([pt(s * 74, z), pt(s * 82, z), pt(s * 82, e), pt(s * 74, e)], fill="#ffd91a")
    d.line([0, y0 * Z, W * Z, y0 * Z], fill="#e8342a", width=5)
    for k in range(8):                                         # a hatched label under the clock
        d.polygon([((14 + k * 9 + a) * Z, b * Z) for a, b in ((4, 62), (9, 62), (5, 67), (0, 67))], fill="#ffd91a")
    return im


# ---- C: a stone over a sea of lines
def stone():
    c, f = ball(26, 7, 5)
    rnd = random.Random(3)
    c = [tuple(v * rnd.uniform(.9, 1.08) for v in p) for p in c]
    o = S.Object(thing((c, f)), (0, 34, 0), part=1, moves=[S.Move(S.X, S.SWING, 5, 11), S.Move(S.Y, S.SWING, 5, 4.6), S.Move(S.TURN, S.RUN, 30), S.Move(S.TILT, S.SWING, 25, 9),
                                                               S.Move(S.Y, S.KICK, 16, 1.4, over=2.6, trigger=S.NEWS)])
    return S.build([o], S.sheet(toon((.86, "#ff8a5c"), (.6, "#f04a24"), (.3, "#cf2f14"), (0, "#96200e"), (-9, "#5e150b"))), (214, 100), 360, tilt=24)


def c_ground(t, loop, _):
    im, d = new("#eff0e6")
    st, ct = sin(math.radians(24)), cos(math.radians(24))
    for k in range(16):
        z = 150 - k * 16.5
        line = []
        for q in range(-10, 331, 5):
            r = 360 / (z * ct + 360)
            x = (q - 214) / r
            hill = math.exp(-(x * x + z * z) / 1100)              # it stands still under the stone, the waves run past it
            go = tau * t / loop
            wave = lambda go: 3.4 * sin(x / 26 + go + z / 40) + 2.4 * sin(x / 41 - go + z / 23)
            out = min(1, max(0, (q - 118) / 70))                  # under the clock the sea is still: less for the screen to do
            out *= out * (3 - 2 * out)
            swell = 26 * hill + (1 - hill) * (wave(0) + out * (wave(go) - wave(0)))
            line.append((q * Z, (100 - (z * st + (swell - 24) * ct) * r) * Z))
        d.polygon(line + [(W * Z + 60, H * Z + 60), (-60, H * Z + 60)], fill="#eff0e6")
        near = math.exp(-(z / 30) ** 2)
        d.line(line, fill=tuple(int(a + (b - a) * near) for a, b in zip((38, 38, 44), (214, 52, 24))), width=4 if near < .5 else 6, joint="curve")
    return im


# ---- D: a weather vane, the sky is the weather
CAT = [(-13, 0), (15, 0), (18, 1.5), (17, 4), (12.5, 5), (12.5, 15), (15, 21), (20, 23.5), (21, 27), (18.5, 31), (18, 39), (13, 34.5), (8, 34.5), (3.5, 39), (3.5, 29), (0, 24), (-7, 18), (-12.5, 10), (-15, 5),
       (-20, 6), (-24, 12), (-23, 20), (-25, 24), (-29, 19), (-28, 9), (-22, 1)]


def vane():
    turn = [S.Move(S.TURN, S.SWING, 38, 13), S.Move(S.TURN, S.SWING, 15, 4.7, .3), S.Move(S.TURN, S.KICK, 120, 2.2, over=5, trigger=S.NEWS)]
    cat = S.Object(thing(cut_out([(x, y + 8) for x, y in CAT], 2.6)), part=1, moves=turn)
    arrow = S.Object(thing(join(box(-46, 46, 4, 7, -1.5, 1.5), cut_out([(44, -3), (60, 5.5), (44, 14)], 1.6), cut_out([(-60, -4), (-46, -1), (-42, 5.5), (-46, 12), (-60, 15), (-54, 5.5)], 1.6))), part=2, moves=turn)
    pole = S.Object(thing(join(box(-1.6, 1.6, -60, 4, -1.6, 1.6), box(-26, 26, -22, -19.6, -1.2, 1.2), box(-1.2, 1.2, -22, -19.6, -26, 26), lathe(6, (3.6, -4), (5, 0), (3.6, 4)))), part=2, turn=28)
    return S.build([cat, arrow, pole], S.sheet(toon((.55, "#fff6e4"), (.25, "#f0dcb8"), (-9, "#b99a6c")), toon((.7, "#ffd08a"), (.3, "#e0913a"), (-9, "#8a4d18"))), (222, 90), 340, tilt=9)


# back, clouds, sun or moon, roof tiles; the numbers of the weather (screentheme.WX_ICONS, from 1)
SKIES = {"sun": ("#2f8d92", "#f6efdf", "#f2742c", (1, 3, 4)), "night": ("#17213f", "#33446e", "#f3e7c4", (2, 5)), "grey": ("#5d7480", "#a9b8bd", None, (6, 7)),
         "rain": ("#38546b", "#8ea3b0", None, (8, 9, 10)), "thunder": ("#2a3350", "#66708f", None, (12,)), "snow": ("#6d93aa", "#f4f7f8", "#f7e9d0", (11,))}


def d_ground(t, loop, sky):
    back, cloud, sun, _ = SKIES[sky]
    im, d = new(back)
    if sky == "night":
        rnd = random.Random(3)
        for _ in range(40):
            x, y, r, p, k = rnd.uniform(0, W), rnd.uniform(0, 150), rnd.uniform(.4, .8), rnd.uniform(0, tau), rnd.choice((1, 2, 3))
            if not quiet(x, y):
                v = .55 + .45 * sin(tau * k * t / loop + p)
                disc(d, x, y, r, fill=tuple(int(a + (b - a) * v) for a, b in zip((40, 52, 88), (226, 230, 240))))
    if sun:
        disc(d, 268, 46, 24, fill=sun)
        if sky == "night":
            disc(d, 258, 41, 21, fill=back)
        if sky == "sun":
            for k in range(24):
                a = tau * (k + 2 * t / loop) / 24
                d.line([(268 + 29 * cos(a)) * Z, (46 + 29 * sin(a)) * Z, (268 + (35 if k % 2 else 40) * cos(a)) * Z, (46 + (35 if k % 2 else 40) * sin(a)) * Z], fill=sun, width=5)
    for x, y, v, w in ((40, 108, 14, 1), (226, 104, 10, .9), (12, 134, 9, .8)) + (((176, 16, 12, 1.1), (262, 44, 9, 1)) if sky in ("grey", "rain", "thunder") else ()):
        bars(d, x + v * sin(tau * t / loop + y), y, cloud, [(a * w, b * w) for a, b in ((0, 46), (10, 70), (-8, 38))])
    if sky == "thunder":
        q = t / loop
        if .30 < q < .315 or .335 < q < .36:
            d.line([(x * Z, y * Z) for x, y in ((286, 62), (276, 84), (285, 84), (270, 112))], fill="#ffe9a0", width=11, joint="curve")
    if sky in ("rain", "thunder"):
        rnd = random.Random(9)
        for _ in range(46):
            x, p, near = rnd.uniform(0, 340), rnd.random(), rnd.uniform(.5, 1)
            y = 190 * ((p + round(loop * (.7 + near)) * t / loop) % 1) - 10
            if not quiet(x, y):
                d.line([(x + 3 * near) * Z, y * Z, x * Z, (y + 11 * near) * Z], fill="#b9cbd6" if near > .75 else "#6f8a9c", width=4)
    if sky == "snow":
        for at in drifting(random.Random(9), 46, loop):
            x, y, near, _ = at(t)
            if not quiet(x, y):
                disc(d, x, y, 2.2 * near, fill="#ffffff")
    roof = [(a * Z, b * Z) for a, b in ((60, 172), (222, 138), (380, 172))]
    d.polygon(roof, fill="#17263c" if sky != "night" else "#0c1426")               # rows of round tiles
    for row in range(4):
        y = 146 + row * 9
        for k in range(-2, 40):
            x = k * 11 + (5.5 if row % 2 else 0)
            if y - 3 > 138 + abs(x - 222) * (.21 if x < 222 else .215):
                d.pieslice([(x - 5.5) * Z, (y - 5) * Z, (x + 5.5) * Z, (y + 6) * Z], 0, 180, fill="#c8d6df" if sky == "snow" else "#22385a" if sky != "night" else "#14213c", outline="#4f6d94" if sky != "night" else "#2e4468", width=2)
    d.line(roof, fill="#ffffff" if sky == "snow" else "#4f6d94" if sky != "night" else "#2e4468", width=14 if sky == "snow" else 6, joint="curve")
    return im


# ---- E: a planet made of signs
def ship():
    hull = outward_rows([[(-3, 0, -26), (0, -2.6, -26), (3, 0, -26), (0, 3.4, -26)], [(-6, 0, -12), (0, -4, -12), (6, 0, -12), (0, 7, -12)], [(-4.4, 0, 10), (0, -2.6, 10), (4.4, 0, 10), (0, 4, 10)], [(-.3, 0, 38), (0, -.3, 38), (.3, 0, 38), (0, .3, 38)]])
    wing = lambda k: outward(rings([(k * 4, 1, -16), (k * 4, -1, -16), (k * 4, -1, 8), (k * 4, 1, 8)], [(k * 30, -4.4, -24), (k * 30, -5.2, -24), (k * 30, -5.2, -13), (k * 30, -4.4, -13)]))
    fin = lambda k: outward(rings([(k * 5 - .7, 2, -22), (k * 5 + .7, 2, -22), (k * 5 + .7, 2, -10), (k * 5 - .7, 2, -10)], [(k * 10 - .4, 14, -29), (k * 10 + .4, 14, -29), (k * 10 + .4, 14, -23), (k * 10 - .4, 14, -23)]))
    parts = [S.Object(thing(join(hull, wing(-1), wing(1)), 12), part=1), S.Object(thing(join(fin(-1), fin(1), lathe(6, (0.1, -1), (2.6, 0), (.1, 1))), 12), part=2), S.Object(thing(box(-2, 2, -1.2, 2, -28.5, -26)), part=3)]
    way = [S.Move(S.X, S.SWING, 58, 10), S.Move(S.Y, S.SWING, 20, 5, .1), S.Move(S.Z, S.SWING, 46, 10, .2), S.Move(S.TURN, S.SWING, 62, 10, .25), S.Move(S.ROLL, S.SWING, -38, 10, .25), S.Move(S.TILT, S.SWING, -10, 5, .35),
           S.Move(S.ROLL, S.KICK, 180, 3, over=3, trigger=S.NEWS)]
    for o in parts:
        o.at, o.moves = (0, 2, -70), way
    return S.build(parts, S.sheet(toon((.75, "#ffffff"), (.4, "#c4ced8"), (.1, "#76879a"), (-9, "#2c3a4c")), toon((.5, "#ff8a6a"), (-9, "#c93a2a")), toon((-9, "#9ff6ff"))), (214, 84), 340, tilt=12)


@functools.lru_cache(1)
def signs():
    text = open(os.path.join(C.ROOT, "firmware", "screen", "app", "font5x7.h"), encoding="utf-8").read()
    rows = re.findall(r"\{((?:0x[0-9A-Fa-f]{2}, ){6}0x[0-9A-Fa-f]{2})\}, // '(.)'", text)
    return {c: [int(v, 16) for v in r.split(",")] for r, c in rows}


@functools.lru_cache(1)
def land():
    rnd = random.Random(21)
    return [([rnd.gauss(0, 1) for _ in range(3)], rnd.uniform(0, tau), rnd.uniform(1.6, 4.2)) for _ in range(14)]


def e_ground(t, loop, _):
    im = Image.new("RGB", (W, H), "#05070c")                   # signs of 5 x 7 points are sharp: no smaller picture of a larger one
    px, font, cx, cy, r = im.load(), signs(), 214, 88, 78
    rnd = random.Random(2)
    for _ in range(70):
        x, y, p = rnd.randrange(W), rnd.randrange(H), rnd.uniform(0, tau)
        v = int(60 + 50 * sin(tau * 8 * t / loop + p))
        px[x, y] = (v, v, v + 20)
    dark, line = " .:-;", "-=+*%X0#@@"
    turn = tau * t / loop
    for row in range(22):
        for col in range(54):
            x0, y0 = col * 6 - 2, row * 8 - 2
            a, b = (x0 + 2.5 - cx) / r, (y0 + 3.5 - cy) / r
            q = a * a + b * b
            if q > 1:
                continue
            c = math.sqrt(1 - q)
            u, w = a * cos(turn) + c * sin(turn), c * cos(turn) - a * sin(turn)
            v = sum(sin(k[0] * u * f + k[1] * b * f + k[2] * w * f + p) / f for k, p, f in land())
            light = max(0, min(1, .32 + .85 * (-.55 * a - .45 * b + .7 * c)))
            if v > .1:
                ch, colour = line[min(9, int(light * 10))], (255, 150, 96) if v > 1.05 else (98, 240, 214)
            else:
                ch, colour = dark[1 + min(3, int(light * 4))], (84, 132, 255)
            colour = tuple(int(k * (.4 + .6 * light)) for k in colour)
            for j, bits in enumerate(font[ch]):
                for i in range(5):
                    if bits << i & 16 and 0 <= x0 + i < W and 0 <= y0 + j < H:
                        px[x0 + i, y0 + j] = colour
    return im


# ---- F: lanterns
def lantern():
    paper = lathe(10, (7, -24), (15, -28), (20.5, -36), (21.5, -44), (20.5, -52), (15, -60), (7, -64))
    trim = join(lathe(8, (8, -25), (8, -21)), lathe(8, (8, -67), (8, -63)), box(-.5, .5, -21, 0, -.5, .5), box(-1.3, 1.3, -78, -67, -1.3, 1.3))
    swing = lambda p: [S.Move(S.ROLL, S.SWING, 7, 5.2, p), S.Move(S.TILT, S.SWING, 5, 4.1, p + .2), S.Move(S.TURN, S.SWING, 70, 17, p), S.Move(S.ROLL, S.KICK, 13, 2.6, over=5, trigger=S.NEWS)]
    some = [S.Object(thing(paper), part=1, moves=swing(0)), S.Object(thing(trim), part=2, moves=swing(0))]
    glow = toon((.7, "#fff0c2"), (.42, "#ffd488"), (.1, "#ffb152"), (-.25, "#f0822f"), (-9, "#a83a1a"))
    return S.build(some, S.sheet(glow, toon((.6, "#6b5a78"), (.2, "#2b2440"), (-9, "#120f22"))), (236, -3), 500)


def f_ground(t, loop, _):
    im, d = new("#15244a")
    hemp(d, 0, 0, W, H, 30, "#1b2e5a")
    for r, c in ((72, "#1d3264"), (54, "#294076"), (40, "#3b4f84")):       # the light round the lantern stands still: it swings within it
        disc(d, 236, 58, r, fill=c)
    disc(d, 84, 146, 44, fill="#e9e4d2")
    for x, y, v, c in ((-14, 118, 12, "#2d4a80"), (190, 128, 14, "#24407a"), (66, 138, 16, "#3d5f98"), (240, 152, 10, "#2d4a80")):
        bars(d, x + v * sin(tau * t / loop + x), y, c, ((0, 80), (24, 100), (-10, 64)), 8)
    for at in drifting(random.Random(5), 34, loop, sway=10):
        x, y, near, _ = at(t)
        if not quiet(x, y):
            disc(d, x, y, 1.9 * near, fill="#f3f1ea" if near > .7 else "#7f93bf")
    return im


# ---- the themes: name, objects, film, seconds, quality, words: (clock: x, foot, height, colour), then (what, x, foot, height, colour, which side)
DAY, DATE, TEMP = range(3)
THEMES = {
    "sword": ("Sword", blade, a_ground, 12, 40, (16, 54, 32, "#1d3358"), ((DAY, 18, 72, 10, "#c0321c", "l"), (DATE, 0, 72, 10, "#1d3358", "l"), (TEMP, 18, 90, 10, "#1d3358", "l"))),
    "drive": ("Night Drive", car, b_ground, 7 / 3, 110, (13, 44, 30, "#ffffff"), ((DAY, 14, 58, 9, "#ffd91a", "l"), (DATE, 0, 58, 9, "#ffd91a", "l"), (TEMP, 102, 58, 9, "#ff5a48", "r"))),
    "stone": ("Stone", stone, c_ground, 6, 130, (14, 50, 34, "#1c1c22"), ((DAY, 16, 66, 10, "#d63418", "l"), (DATE, 0, 66, 10, "#1c1c22", "l"), (TEMP, 126, 66, 10, "#1c1c22", "r"))),
    "vane": ("Weather Vane", vane, d_ground, 12, 40, (15, 51, 34, "#ffffff"), ((DAY, 17, 69, 10, "#ffffff", "l"), (DATE, 0, 69, 10, "#ffffff", "l"), (TEMP, 127, 69, 10, "#ffd9a0", "r"))),
    "planet": ("Planet of Signs", ship, e_ground, 40, 20, (13, 46, 30, "#ffffff"), ((DAY, 14, 62, 9, "#62f0d6", "l"), (DATE, 0, 62, 9, "#62f0d6", "l"), (TEMP, 14, 77, 9, "#ff9660", "l"))),
    "lantern": ("Lantern", lantern, f_ground, 12, 40, (15, 50, 34, "#f6f1e2"), ((DAY, 17, 68, 10, "#ffc46a", "l"), (DATE, 0, 68, 10, "#f6f1e2", "l"), (TEMP, 127, 68, 10, "#ffc46a", "r")))}


# Every colour becomes one the screen has. Between two of them a plain ground would get faint patches that come and go.
LEVELS = [round(round(v * top / 255) * 255 / top) for top in (31, 63, 31) for v in range(256)]


def _picture(job):
    key, sky, first, last, loop, out = job
    for i in range(first, last):
        im = THEMES[key][2](i / 60, loop, sky)
        im = im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS)
        im.point(LEVELS).save(os.path.join(out, "%s%s%05d.png" % (key, sky, i)), compress_level=1)


def text(clock, lines):
    fonts, foot = [], lambda y, cap: y - round(cap / .7)
    out, x = [L.clock(fonts, clock[0], foot(clock[1], clock[2]), clock[2], clock[3])], 0
    for what, at, y, cap, colour, side in lines:
        side = T.RIGHT if side == "r" else T.LEFT
        more = {DATE: dict(flags=3), TEMP: dict(slot=24, text="\xb0")}.get(what, {})
        out.append(L.small(fonts, at if what != DATE else x, foot(y, cap), cap, colour, (T.T_WEEKDAY, T.T_DATE, T.T_VALUE)[what], side, **more))
        if what == DAY:                                       # the date does not move from day to day
            font = fonts[out[-1].font - 1]
            x = at + max(sum(T._glyph_width(font, 1, c) for c in day) for day in ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")) + 4
    return out, fonts


def main(out, *names):
    os.makedirs(out, exist_ok=True)
    names = names or tuple(THEMES)
    front = {k: (T.Widget(T.T_SCENE, pic=THEMES[k][1]()), *text(*THEMES[k][5:])) for k in names}
    for live, words, _ in front.values():                     # before the slow part
        [w.pack(0) for w in words]
    with tempfile.TemporaryDirectory() as d, ProcessPoolExecutor(int(os.environ.get("JOBS", min(16, os.cpu_count() or 4)))) as pool:
        jobs = [(k, sky, i, min(i + 20, round(THEMES[k][3] * 60)), THEMES[k][3], d) for k in names for sky in (SKIES if k == "vane" else ("",)) for i in range(0, round(THEMES[k][3] * 60), 20)]
        list(pool.map(_picture, jobs))
        for k in names:
            name, _, _, loop, quality = THEMES[k][:5]
            films = [(C.make([os.path.join(d, "%s%s%05d.png" % (k, sky, i)) for i in range(round(loop * 60))], 60, quality), SKIES[sky][3] if sky and sky != "sun" else ()) for sky in (SKIES if k == "vane" else ("",))]
            back = [T.Widget(T.T_BACKDROP, flags=T.B_FILM, pic=f, alt=sum(1 << v for v in sky) & 0xFFFF, alt2=sum(1 << v for v in sky) >> 16) for f, sky in films]
            C.save(back + [front[k][0]] + front[k][1], front[k][2], os.path.join(out, name + ".ozt"))


if __name__ == "__main__":
    main(*sys.argv[1:])
