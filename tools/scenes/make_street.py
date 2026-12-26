#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The theme The street: a house in a wet street at night, its lit windows are the time, and the sky is the weather outside.
RENDERS: docs/ux/screen/live/fav_parts.py, the sets street_still, street_rows, clear, cloudy, rain, snow.
    python tools/scenes/make_street.py RENDERS OUT.ozt"""
import os
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageChops

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import P, T, W, H, battery, canvas, flat, make, over, pack565, picture, rounded, runs, save, signs, theme, words   # noqa: E402

FIGURES = {0: "111101101101111", 1: "010110010010111", 2: "111001111100111", 3: "111001111001111", 4: "101101111001001",
           5: "111100111001111", 6: "111100111101111", 7: "111001001001001", 8: "111101111101111", 9: "111101111001111"}
COLUMN = (0, 4, 10, 14)                                                  # of the house's 17, where each figure begins
SETS = ("012", "0123456789", "012345", "0123456789")
SKIES = {"clear": (1, 2, 3), "cloudy": (4, 5, 6, 7), "rain": (8, 9, 10, 12), "snow": (11,)}      # screentheme.WX_ICONS, from 1
QUALITY = {"clear": 60, "cloudy": 60, "rain": 260, "snow": 260}
FOOT = {"clear": .3, "cloudy": .3, "rain": .3, "snow": .55}
INK, AMBER = "#ffe3a6", "#ffc050"
CURVES = [(40, [(0, 0, 4)]), (60, [(0, 0, v) for v in (8, 8, 0, 0, 5, 0, 8, 8, 8, 3, 8, 6)]), (75, [(0, 0, v) for _ in range(3) for v in (2, 5, 5, 8, 8, 8, 8, 5, 5, 5, 2, 2, 2, 0, 0, 0)])]


SOLID = 14


def flat_colour(want, x, y, seed):
    return pack565([max(0, min(t, c)) for t, c in zip((31, 63, 31), rounded(want, x, y, seed))])


def film_of(job):
    folder, sky = job
    d = os.path.join(folder, sky)
    have = sorted(os.listdir(d))
    if sky in ("clear", "cloudy"):                                       # only the car moves: every other moment is picture 0
        return make([os.path.join(d, "%04d.png" % i if "%04d.png" % i in have else "0000.png") for i in range(960)], 60, QUALITY[sky], FOOT[sky])
    return make([os.path.join(d, "%04d.png" % i) for i in range(0, 480, 2)], 30, QUALITY[sky], FOOT[sky])


def brightest(folder):
    """The most light each pixel ever gets, in any weather."""
    most = None
    for sky in SKIES:
        d = os.path.join(folder, sky)
        for f in sorted(os.listdir(d))[::2]:
            with Image.open(os.path.join(d, f)) as im:
                im = im.convert("RGB").resize((W, H), Image.LANCZOS)
            most = ImageChops.lighter(most, im) if most else im
    t = tempfile_png(most)
    p = picture(t)
    os.remove(t)
    return [[tuple(min(k, v + m) for v, k, m in zip(q, (31, 63, 31), (2, 4, 2))) for q in row] for row in p]


def tempfile_png(im):
    import tempfile
    fd, name = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    im.save(name)
    return name


def added(off, on, most, seed, box, faint=1.):
    """What a light adds, in a box."""
    def pixel(x, y):
        g = off[y][x]
        d = [b - a for a, b in zip(g, on[y][x])]
        k = min(1., (max(d[0], d[1] / 2, d[2]) - faint) / 1.2)
        if k < .15:
            return None
        got = over(g, [a + v * k for a, v in zip(g, d)], x, y, seed, most[y][x])
        if got[1] <= SOLID:                                              # a bright pane: rain in front of it would not be seen, and a solid pixel costs a third
            return flat_colour([a + v * k for a, v in zip(g, d)], x, y, seed)
        return got
    return runs(pixel, box)


def columns(rows, off):
    """The middle of each column of windows, from the light of the ground floor's row up."""
    sums = [0.] * W
    for on in rows:
        for y in range(H // 5, H * 3 // 5):
            for x in range(W):
                sums[x] += max(0., on[y][x][0] - off[y][x][0])
    lit, spans = [s > max(sums) * .25 for s in sums], []
    for x in range(1, W):
        if lit[x] and not lit[x - 1]:
            a = x
        if lit[x - 1] and not lit[x]:
            spans.append((a + x - 1) / 2)
    return spans


def main(folder, out):
    t0 = time.time()
    with ProcessPoolExecutor(4) as ex:
        films = ex.map(film_of, [(folder, s) for s in SKIES])
        most = ex.submit(brightest, folder).result()
        still = lambda n: picture(os.path.join(folder, n + ".png"))
        off, caps = still("street_still/off"), still("street_still/caps")
        rows = {(r, c): still("street_rows/rows_%d_%d" % (r, c)) for r in range(5) for c in (0, 1)}
        mids = {c: columns([rows[r, c] for r in range(5)], off) for c in (0, 1)}
        want = [c for c in range(17) if any(a <= c < a + 3 for a in COLUMN)]
        assert [len(mids[k]) for k in (0, 1)] == [sum(c % 2 == k for c in want) for k in (0, 1)], mids
        middle = {c: mids[c % 2][[w for w in want if w % 2 == c % 2].index(c)] for c in want}
        pitch = (middle[16] - middle[0]) / 16
        rnd, live, count = random.Random(5), [], []
        for i, a in enumerate(COLUMN):
            for cell in range(15):
                c, r = a + cell % 3, cell // 3
                lit = tuple(int(d) for d in SETS[i] if FIGURES[int(d)][cell] == "1")
                when = rnd.randrange(40, 1050)
                box = (max(0, round(middle[c] - pitch)), 0, min(W, round(middle[c] + pitch)), H)
                live.append(P.Part(i, lit, added(off, rows[r, c % 2], most, cell + i, box, 1.4), 0, (0, 0), (when, when)))
                count.append(sum(len(v) for v in live[-1].runs.values()))
        films = [(f, SKIES[s]) for f, s in zip(films, SKIES)]
    # the red light also falls on lit windows, which are nearly white already
    lit = [[tuple(min(k, m + sum(max(0, on[y][x][i] - off[y][x][i]) for on in rows.values())) for i, (m, k) in enumerate(zip(most[y][x], (31, 63, 31)))) for x in range(W)] for y in range(H)]
    live.append(P.Part(P.CAPS, (1,), added(off, caps, lit, 3, (0, 0, W, H), 2.2), 0, (1, 0)))
    im, d = canvas()
    d.ellipse([(298 - 15) * 4, (152 - 15) * 4, (298 + 15) * 4, (152 + 15) * 4], fill=255)
    live.append(P.Part(P.NEWS, (1,), flat(im, "#d04a18"), P.ONCE, (2, 2)))
    live += signs(188, 142, INK) + [battery(160, 142, "#ff7a50")]
    kinds = [0, 0, 0, 0]
    for part in live[:-6]:
        for v in part.runs.values():
            j = 0
            while j < len(v):
                n, kind = v[j] >> 8 & 255, v[j] >> 16
                kinds[kind] += n
                j += 1 + (1 if kind == 1 else n if kind == 2 else (n + 1) // 2)
    print("pixels in all windows and the sign: %d solid, %d mixed" % (kinds[1] + kinds[3], kinds[2]))
    print("windows: %d words, the largest %d" % (sum(count), max(count)))
    fonts = []
    text = words(fonts, 161, INK, 17, 241, 298, AMBER, 17.5)
    save(theme(films, (live, CURVES)) + text, fonts, out)
    print("%.0f s" % (time.time() - t0))


if __name__ == "__main__":
    main(*sys.argv[1:3])
