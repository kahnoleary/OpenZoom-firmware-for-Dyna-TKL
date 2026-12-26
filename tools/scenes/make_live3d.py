#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Three themes with live 3D objects over a drawn ground (docs/screen-scenes.md): Orbits, Crane and Ring.

    python tools/scenes/make_live3d.py OUT [orbits crane ring]       writes OUT/Orbits.ozt and so on

Needs Pillow and a C compiler. Everything is drawn here, nothing comes from elsewhere."""
import math
import os
import random
import sys
import tempfile

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..")]
import common as C                                            # noqa: E402
import make_model as M                                        # noqa: E402
from openzoom_app import scene as S, screentheme as T         # noqa: E402

W, H, Z = 320, 172, 4


def solid(corners, faces, look="brass", **how):
    """A model out of corners and faces (clockwise or not: they are turned outwards by the converter's file order, counter-clockwise from outside)."""
    with tempfile.NamedTemporaryFile("w", suffix=".obj", delete=False) as f:
        f.write("".join("v %f %f %f\n" % p for p in corners) + "".join("f " + " ".join(str(i + 1) for i in q) + "\n" for q in faces))
    try:
        return M.convert(f.name, look, **how)
    finally:
        os.remove(f.name)


def torus(big, small, n, m):
    """Lying in the picture."""
    c = [((big + small * math.cos(b)) * math.cos(a), (big + small * math.cos(b)) * math.sin(a), small * math.sin(b)) for a in (math.tau * i / n for i in range(n)) for b in (math.tau * (j + .5) / m for j in range(m))]
    return c, [(i * m + j, (i + 1) % n * m + j, (i + 1) % n * m + (j + 1) % m, i * m + (j + 1) % m) for i in range(n) for j in range(m)]


def ball(r, n, m, at=(0, 0, 0)):
    c = [(0, r, 0)] + [(r * math.sin(b) * math.cos(a), r * math.cos(b), r * math.sin(b) * math.sin(a)) for b in (math.pi * j / m for j in range(1, m)) for a in (math.tau * i / n for i in range(n))] + [(0, -r, 0)]
    f = [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)] + [(1 + j * n + i, 1 + j * n + (i + 1) % n, 1 + (j + 1) * n + (i + 1) % n, 1 + (j + 1) * n + i) for j in range(m - 2) for i in range(n)]
    f += [(len(c) - 1, 1 + (m - 2) * n + i, 1 + (m - 2) * n + (i + 1) % n) for i in range(n)]
    return [tuple(a + b for a, b in zip(p, at)) for p in c], f


def sheet_of_paper(*faces):
    """Thin paper: each face seen from both sides, with corners of its own so that it stays flat."""
    c, f = [], []
    for q in faces:
        for side in (q, q[::-1]):
            f.append(tuple(range(len(c), len(c) + len(side))))
            c += side
    return c, f


def ground(draw):
    """A drawn ground -> a film that stands still."""
    im = Image.new("RGB", (W * Z, H * Z))
    draw(im, ImageDraw.Draw(im))
    d = tempfile.mkdtemp()
    p = os.path.join(d, "g.png")
    im.resize((W, H), Image.LANCZOS).save(p)
    film = C.make([p, p], 60, 20)
    os.remove(p), os.rmdir(d)
    return film


def clock(fonts, x, y, cap, colour, align=T.LEFT, name="Barlow-SemiBold"):
    fonts.append(C.letters(name, cap, 58))
    w = T.Widget(T.T_TIME, x, y, len(fonts), align=align, fg=T.hex565(colour))
    w.flags |= T.F_TRANS
    return w


def small(fonts, x, y, cap, colour, kind, align=T.LEFT, **more):
    if not any(getattr(f, "_small", 0) == cap for f in fonts):
        fonts.append(C.letters("BarlowSemiCondensed-Medium", cap))
        fonts[-1]._small = cap
    w = T.Widget(kind, x, y, 1 + next(i for i, f in enumerate(fonts) if getattr(f, "_small", 0) == cap), align=align, fg=T.hex565(colour), **more)
    w.flags |= T.F_TRANS
    return w


def orbits():
    """A clock as a planetarium: three planets go round a brass sun, the inner one with the hours, the next with the minutes, the small one with the seconds."""
    ink, gold = "#0b1020", "#b8935a"
    centre, zoom, tilt = (106, 84), 415, 38
    rounds = (31, 53, 74)

    def project(x, z):                                        # as r3_corners, for a point of the plane the planets move in
        s, c = math.sin(math.radians(tilt)), math.cos(math.radians(tilt))
        r = zoom / (z * c + 360)
        return (centre[0] + x * r) * Z, (centre[1] - z * s * r) * Z

    def draw(im, d):
        d.rectangle([0, 0, W * Z, H * Z], fill=ink)
        rnd = random.Random(8)
        for _ in range(90):
            x, y, r = rnd.randrange(W * Z), rnd.randrange(H * Z), rnd.choice((2, 2, 3))
            d.ellipse([x - r, y - r, x + r, y + r], fill=rnd.choice(("#30384c", "#4a5264", "#6d6a60")))
        for r, n in zip(rounds, (12, 60, 60)):
            line = [project(r * math.sin(a), r * math.cos(a)) for a in (math.tau * i / 180 for i in range(181))]
            d.line(line, fill="#6b5738", width=4, joint="curve")
            for k in range(n):
                a, long = math.tau * k / n, 4.5 if n == 12 or k % 5 == 0 else 2
                d.line([project((r + 1) * math.sin(a), (r + 1) * math.cos(a)), project((r + long) * math.sin(a), (r + long) * math.cos(a))], fill=gold if long > 4 else "#5a4a32", width=4)
        d.line([(218 * Z, 104 * Z), (304 * Z, 104 * Z)], fill="#6b5738", width=3)
    planet = lambda r, far, n, m: solid(*ball(r, n, m, (0, 0, far)), crease=100, pivot=(0, 0, 0), scale=1)
    hand = lambda k, what: S.Object(k, turn=180, moves=[S.Move(S.TURN, S.HAND, 1, hand=what)])
    some = [S.Object(solid(*ball(15, 10, 6), crease=100, pivot=(0, 0, 0), scale=1), part=1, moves=[S.Move(S.TURN, S.RUN, 9), S.Move(S.SIZE, S.KICK, -.16, .5, over=1.6, trigger=S.NEWS)]),
            hand(planet(8.5, rounds[0], 8, 5), S.HOURS), hand(planet(6.5, rounds[1], 7, 4), S.MINUTES), hand(planet(4.6, rounds[2], 6, 4), S.SECONDS)]
    for o, part in zip(some, (1, 2, 3, 4)):
        o.part = part
    live = S.build(some, S.sheet(*(M.shiny(k, 16) for k in ("brass", "ice", "red", "steel"))), centre, zoom, tilt=tilt)
    fonts = []
    words = [clock(fonts, 304, 56, 26, "#f0e4cc", T.RIGHT), small(fonts, 304, 112, 9, gold, T.T_DATE, T.RIGHT, flags=3), small(fonts, 218, 112, 9, gold, T.T_WEEKDAY),
             small(fonts, 304, 130, 9, "#8fa6c8", T.T_VALUE, T.RIGHT, slot=24, text="\xb0")]
    return ground(draw), live, words, fonts


def crane():
    """A paper crane over the sea, before a red sun. Its wings beat slowly and it rises and sinks with them, a little later."""
    def draw(im, d):
        d.rectangle([0, 0, W * Z, H * Z], fill="#efe6d4")
        d.ellipse([(196 - 58) * Z, (74 - 58) * Z, (196 + 58) * Z, (74 + 58) * Z], fill="#c8321f")
        r = 17 * Z
        for row in range(5):                                  # seigaiha, the waves of blue and paper
            y = (128 + 11 * row) * Z
            for k in range(-1, 12):
                x = (k * 34 + (17 if row % 2 else 0)) * Z
                for i, q in enumerate((1, .78, .56, .34)):
                    d.ellipse([x - r * q, y - r * q, x + r * q, y + r * q], fill=("#efe6d4", "#1c3a5e")[i % 2 == 0])
                    d.ellipse([x - r * q + 5, y - r * q + 5, x + r * q - 5, y + r * q - 5], fill=("#1c3a5e", "#efe6d4")[i % 2 == 0])
    # Along z, its head away from us; x to the right, y up. The hinge of each wing is at its root.
    body = sheet_of_paper([(0, 7, 0), (-6, -1, 16), (0, -7, 0), (0, -1, -16)][::1], [(0, 7, 0), (6, -1, 16), (0, -7, 0), (0, -1, -16)],
                          [(0, 0, -12), (-2.6, -4, -6), (0, 22, -38)], [(0, 0, -12), (2.6, -4, -6), (0, 22, -38)], [(0, 22, -38), (-1.6, 19, -36), (0, 15, -50)], [(0, 22, -38), (1.6, 19, -36), (0, 15, -50)],
                          [(0, 1, 10), (-3, -4, 6), (0, 20, 46)], [(0, 1, 10), (3, -4, 6), (0, 20, 46)])
    def wing(k):
        return sheet_of_paper([(0, 0, -13), (0, 0, 13), (k * 34, 3, 12), (k * 30, 3, -9)], [(k * 32.5, 3, 12), (k * 28.5, 3, -9), (k * 70, -3, 9)])  # the outer half begins under the inner one: no seam
    paper = dict(crease=5, pivot=(0, 0, 0), scale=1)
    beat, rise = 2.6, [S.Move(S.Y, S.SWING, 5, 2.6, .52), S.Move(S.X, S.SWING, 9, 11, .1), S.Move(S.SIZE, S.KICK, .1, .7, over=1.4, trigger=S.NEWS)]
    flap = lambda k: [S.Move(S.ROLL, S.SWING, 27 * k, beat), S.Move(S.ROLL, S.SWING, 5 * k, beat / 2, .2)]
    some = [S.Object(solid(*body, **paper), (0, 0, 0), .9, part=1, moves=rise)] + [S.Object(solid(*wing(k), **paper), (2 * k, 4, 0), .9, roll=12 * k, part=1, moves=rise + flap(k)) for k in (-1, 1)]
    pale = [[min(1, v * .70 + a) for v, a in zip(c, (.34, .31, .27))] for c in M.shiny("porcelain", 16)]
    live = S.build(some, S.sheet(pale), (196, 78), 430, turn=52, tilt=16, moves=[S.Move(S.TURN, S.SWING, 13, 17), S.Move(S.TILT, S.SWING, 5, 7.3)])
    fonts = []
    words = [clock(fonts, 18, 18, 30, "#16233a"), small(fonts, 20, 66, 10, "#c8321f", T.T_WEEKDAY), small(fonts, 48, 66, 10, "#16233a", T.T_DATE, flags=3),
             small(fonts, 20, 84, 10, "#16233a", T.T_VALUE, slot=24, text="\xb0")]
    return ground(draw), live, words, fonts


def ring():
    """A poster: a steel ring that tumbles slowly, and a red ball that goes through and round it."""
    def draw(im, d):
        d.rectangle([0, 0, W * Z, H * Z], fill="#e4e4e0")
        d.rectangle([172 * Z, 0, W * Z, H * Z], fill="#ff5a1f")
        for k in range(12):
            d.line([(12 * Z, (118 + k * 4) * Z), ((12 + 148) * Z, (118 + k * 4) * Z)], fill="#101010", width=(k + 1) * Z // 4)
        for x in (180, 312):
            for y in (8, 164):
                d.line([((x - 4) * Z, y * Z), ((x + 4) * Z, y * Z)], fill="#101010", width=4)
                d.line([(x * Z, (y - 4) * Z), (x * Z, (y + 4) * Z)], fill="#101010", width=4)
    some = [S.Object(solid(*torus(1, .25, 20, 5), radius=74, crease=80), size=.9, part=1, moves=[S.Move(S.TURN, S.RUN, 24), S.Move(S.TILT, S.SWING, 24, 9), S.Move(S.ROLL, S.KICK, 30, .8, over=2, trigger=S.NEWS)]),
            S.Object(solid(*ball(15, 9, 6), crease=100, pivot=(0, 0, 0), scale=1), part=2, moves=[S.Move(S.Y, S.SWING, 46, 4.5), S.Move(S.Z, S.SWING, 62, 4.5, .25), S.Move(S.TURN, S.RUN, 70)])]
    live = S.build(some, S.sheet(M.shiny("steel", 16), M.shiny("red", 16)), (246, 86), 330, tilt=10)
    fonts = []
    words = [clock(fonts, 11, 10, 44, "#101010"), small(fonts, 13, 84, 11, "#101010", T.T_WEEKDAY), small(fonts, 44, 84, 11, "#101010", T.T_DATE, flags=3),
             small(fonts, 160, 84, 11, "#d63a00", T.T_VALUE, T.RIGHT, slot=24, text="\xb0")]
    return ground(draw), live, words, fonts


def main(out, *names):
    for name in names or ("orbits", "crane", "ring"):
        film, live, words, fonts = globals()[name]()
        C.save([T.Widget(T.T_BACKDROP, flags=T.B_FILM, pic=film), T.Widget(T.T_SCENE, pic=live)] + words, fonts, os.path.join(out, name.capitalize() + ".ozt"))


if __name__ == "__main__":
    main(*sys.argv[1:])
