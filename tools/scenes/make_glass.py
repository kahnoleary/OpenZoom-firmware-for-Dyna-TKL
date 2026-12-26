#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The theme Coloured glass: four thick glass figures that glow on a dark table. RENDERS: docs/ux/screen/live/fav_parts.py, set "glass".
    python tools/scenes/make_glass.py RENDERS OUT.ozt"""
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import P, T, W, H, TOP, battery, canvas, film, flat, levels, make, over, pack565, picture, rounded, runs, save, signs, theme, words   # noqa: E402

SETS, UNIT = ("012", "0123456789", "012345", "0123456789"), 10.4          # a unit of the scene is 10.4 pixels at the figures
INK, NIGHT = "#fff0dc", "#1a1a20"
PLACE = (58, 127, 200, 270)                                               # the middle of each figure
FALL, STAGGER, REST = .42, 220, 380
FAINT = 1.0


# ---------------------------------------------------------------- how a figure moves (the same as in the moving preview, fav_move.py)
def drop(d):
    if d < FALL:
        return 13. * (1 - (d / FALL) ** 2), .05
    e, z = d - FALL, 0
    for start, long, high in ((0, .26, .75), (.26, .14, .18)):
        if start <= e < start + long:
            q = (e - start) / long
            z = high * 4 * q * (1 - q)
    return z, .05 * math.exp(-e * 5) * math.cos(e * 19)


CURVES = [(10, [(-drop(i / 100)[0] * UNIT, drop(i / 100)[1], 8) for i in range(140)]),                 # 0 it falls, bounces twice, rocks
          (10, [(-15 * UNIT * (i / 50) ** 2.6, -.05 * min(1, i / 20), 8) for i in range(50)]),         # 1 it is lifted out
          (70, [(0, 0, 4)]), (70, [(0, 0, 0)]),                  # 2, 3 its light comes and goes
          (80, [(0, 0, 4)]), (80, [(0, 0, 4)]),                # 4, 5 the colon
          (75, [(0, 0, v) for _ in range(3) for v in (2, 5, 5, 8, 8, 8, 8, 5, 5, 5, 2, 2, 2, 0, 0, 0)])]     # 6 three slow pulses


def gain(folder, name):
    base, lit = picture(os.path.join(folder, "base.png" if name[0].isdigit() else "bare.png")), picture(os.path.join(folder, name + "_light.png"))
    return [[tuple(b - a for a, b in zip(p, q)) for p, q in zip(*rows)] for rows in zip(base, lit)]


def light(add, before, ground, seed, reach=0):
    """What a part's light adds to the table. reach: it ends that far from the colon (0: anywhere). before: the most that the lights of the figures before it may have added."""

    def pixel(x, y):
        d = add[y][x]
        k = min(1., (max(abs(d[0]), abs(d[1]) / 2, abs(d[2])) - FAINT) / 1.6, 3 - 3 * abs(x - 160) / reach if reach else 1)          # its far end fades out sooner: every pixel of light costs time
        if k < .12:
            return None
        d = [v * k for v in d]
        got = over(ground[y][x], [g + v for g, v in zip(ground[y][x], d)], x, y, seed, [min(t, g + v + 2) for t, g, v in zip(TOP, ground[y][x], before[y][x])])
        return got if got != (0, 31) else None
    return runs(pixel)


def body(folder, name, seed):
    """The glass itself: opaque, mixed with what is behind it at its edge."""
    seen, lit, cover = (picture(os.path.join(folder, name + e + ".png")) for e in ("", "_light", "_cover"))

    def pixel(x, y):
        a = cover[y][x][1] / 63
        if a < .03:
            return None
        if a > .97:
            return pack565(rounded(seen[y][x], x, y, seed))
        k = min(31, round(32 * (1 - a)))
        return pack565([max(0, min(t - (t * k >> 5), round(s - u * k / 32))) for s, u, t in zip(seen[y][x], lit[y][x], (31, 63, 31))]), k
    return runs(pixel)


def one(job):
    folder, name, ground, seed, add, before = job
    return light(add, before, ground, seed, 0 if name[0].isdigit() else 58), body(folder, name, seed)


def dim(x, y):                                                            # the foot of the picture, for the words
    a = .42 * min(1, max(0, (y - 128) / 22)) ** 1.5
    return (0, round(32 * (1 - a))) if a > .035 else None


def main(folder, out):
    t0 = time.time()
    base = make([os.path.join(folder, "base.png")] * 2, 1, 1)
    ground = levels(film.at_time(base, 0))
    names = ["%d%s" % (i, d) for i, ds in enumerate(SETS) for d in ds] + ["caps", "news"]
    with ProcessPoolExecutor(12) as ex:
        adds = dict(zip(names, ex.map(gain, [folder] * len(names), names)))
        before, sums = {}, [[(0, 0, 0)] * W for _ in range(H)]
        for i in range(5):                                                # one figure in each place, then the colon
            here = [n for n in names if n[0] == str(i)] if i < 4 else ["caps", "news"]
            before.update({n: sums for n in here})
            sums = [[tuple(s + max(0, *(q[c] for q in p)) for c, s in enumerate(o)) for o, *p in zip(*rows)] for rows in zip(sums, *(adds[n] for n in here))]
        made = dict(zip(names, ex.map(one, [(folder, n, ground, i % 7 + 1, adds[n], before[n]) for i, n in enumerate(names)])))
    lights, bodies = [], []
    for i, ds in enumerate(SETS):
        for d in ds:
            lit, seen = made["%d%s" % (i, d)]
            q = STAGGER * (3 - i)
            lights.append(P.Part(i, (int(d),), lit, P.BAKED | P.SPREAD, (2, 3), (q + REST + 360, q + 30), PLACE[i], 8))
            bodies.append(P.Part(i, (int(d),), seen, 0, (0, 1), (q + REST, q), PLACE[i]))
    lights += [P.Part(P.CAPS, (1,), made["caps"][0], P.BAKED | P.SPREAD, (4, 5), (0, 0), 160, 6), P.Part(P.NEWS, (1,), made["news"][0], P.BAKED | P.SPREAD | P.ONCE, (6, 6), (0, 0), 160, 6)]
    lights.append(P.Part(P.COUNT, (0, 1), runs(dim), P.BAKED))
    bodies += [P.Part(P.CAPS, (1,), made["caps"][1], 0, (4, 5)), P.Part(P.NEWS, (1,), made["news"][1], P.ONCE, (6, 6))]
    im, d = canvas()
    d.ellipse([(290 - 16) * 4, (151 - 16) * 4, (290 + 16) * 4, (151 + 16) * 4], fill=255)
    badge = [P.Part(P.COUNT, (1,), flat(im, INK)), P.Part(P.NEWS, (1,), flat(im, "#ff6a3c"), P.ONCE, (6, 6))]
    extra = signs(186, 141, INK) + [battery(158, 141, "#ff6a5a")]
    fonts = []
    text = words(fonts, 160, INK, 17, 250, 290, NIGHT, 17.5)
    ws = theme([(base, ())], (lights + bodies + badge + extra, CURVES)) + text
    save(ws, fonts, out)
    print("pixels of light:", sorted(sum((r[0] >> 8 & 255) if len(r) else 0 for r in p.runs.values()) for p in lights))
    print("%.0f s" % (time.time() - t0))


if __name__ == "__main__":
    main(*sys.argv[1:3])
