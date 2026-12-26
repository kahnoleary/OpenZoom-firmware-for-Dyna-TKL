#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Three chosen clocks whose figures are the scene itself: Chrome figures, Number cubes, Stacked figures.
    python tools/scenes/make_clock_figures.py LIVE PARTS WORK OUT [chrome cubes stack]
PARTS: the pictures of docs/ux/screen/live/solid_parts.py and solid_turns.py. The rest as in make_clocks.py."""
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_clocks as M                                                                              # noqa: E402
from common import H, P, W, canvas, flat, make, pack565, rounded, runs, save, theme                  # noqa: E402
from make_clocks import FPS, SECONDS, cos, curve, exp, fade, look, pi, sin                           # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageFilter                                            # noqa: E402

SETS = ("012", "0123456789", "012345", "0123456789")
ROW = dict(date=(16, 0, 30), sky=(234, 13), temp=(304, 30), badge=(168, 21), link=(16, 146), caps=(40, 146), low=(64, 146))
LOOKS = {"chrome": look("#ffe9d0", "#ffe9d0", "#ff3f9a", "", "#14082e", None, 160, **ROW), "cubes": look("#22252b", "#22252b", "#d63a1e", "", "#f4efe6", None, 1, **ROW),
         "stack": look("#ffffff", "#ffffff", "#ff3a1c", "", "#0c0c0e", None, date=(16, 0, 162), sky=(234, 145), temp=(304, 162), badge=(168, 153), link=(188, 143), caps=(210, 143), low=(290, 4))}
NAMES = {"chrome": "Chrome figures", "cubes": "Number cubes", "stack": "Stacked figures"}


MOVES = {
    "stack": (lambda s: (9 * exp(-7 * s) * cos(24 * s), 0, fade(s, 0, .12)), .8, lambda s: (7 * fade(s, 0, .12), 0, 1 - fade(s, .04, .14)), .14),
}


def curves(name):
    c = M.curves("light"); a, la, b, lb = MOVES["stack"]
    c[0], c[1] = curve(a, la), curve(b, lb); c[0][1][-1] = (0, 0, 8)
    return c + [curve(lambda s: (0, 0, fade(s, 0, .4)), .42), (30, [(0, 0, 8)])]                     # 5 the depth of a stacked figure comes, 6 it is gone at once


def small(path): return Image.open(path).convert("RGBA").convert("RGBa").resize((W, H), Image.LANCZOS).tobytes()


def cut(path, seed, blank=None, k=1.):
    """A figure that was seen alone -> its runs, mixed with the film at its edge. blank: only where it differs from that picture, k: and how much of that is left."""
    im = small(path); under = small(blank) if blank else None

    def pixel(x, y):
        r, g, b, a = v = im[4 * (y * W + x):4 * (y * W + x) + 4]
        if a < 8: return None
        if under:
            u = under[4 * (y * W + x):4 * (y * W + x) + 4]
            if sum(abs(p - q) for p, q in zip(v, u)) * k < 24: return None
            r, g, b, a = (q + (p - q) * k for p, q in zip(v, u))
        c = (r * 31 / 255, g * 63 / 255, b * 31 / 255)
        if a > 247: return pack565(rounded(c, x, y, seed))
        n = min(31, round(32 * (1 - a / 255)))
        return pack565([max(0, min(t - (t * n >> 5), round(v))) for v, t in zip(c, (31, 63, 31))]), n
    return runs(pixel)


# ---------------------------------------------------------------- the grounds
def frame(job):
    live, name, work, i = job; t, T = i / FPS, SECONDS; out = os.path.join(work, name, "%04d.png" % i)
    if name == "stack":
        yy = [[0.] * W for _ in range(H)]; im = Image.new("RGB", (W, H)); px = im.load(); hull = Image.open(os.path.join(work, "stack_hull.png")).load(); base = STACK["base"]
        for y in range(H):
            for x in range(0, W):
                if not hull[x, y]: continue
                q = min(1, max(0, (y - base + STACK["cap"]) / (STACK["cap"] + STACK["dy"])))              # how deep, about
                u = min(1, (2 * t / T % 1) / .62); light = .80 + .70 * exp(-((.75 * x / W + .45 * q - (-.35 + 1.9 * u)) / .11) ** 2)      # a light that runs across; few strips change at a time
                w = min(1, max(0, 1.25 - 1.5 * q + .5 * (light - .80)))
                c = (225 + 30 * w, 42 + 200 * w, 24 + 206 * w); k = light * (1.05 - .45 * q); px[x, y] = tuple(int(min(255, v * k)) for v in c)
        im.save(out, compress_level=1); return out
    if "flat" not in sys.modules: sys.argv = ["x", work, work]; sys.path.insert(0, live)
    from flat import Page
    p = Page().grad("#14082e", "#ff6a3c", 0, 128); p.disc(160, 116, 58, "#ffd45e")
    for i in range(8):                                                       # the stripes of the sun sink and grow
        y = i + 2 * t / T % 1
        if y < 7: p.d.rectangle([90 * 4, (87 + y * 7) * 4, 230 * 4, (87 + y * 7 + .5 + y * .5) * 4], "#%02x%02x%02x" % tuple(int(a + (b - a) * min(1, (87 + y * 7) / 128)) for a, b in zip((0x14, 8, 0x2e), (0xff, 0x6a, 0x3c))))
    p.box(0, 128, 320, 172, "#12051f")
    for i in range(-14, 15): p.line([(160 + i * 9, 128), (160 + i * 42, 172)], "#ff3f9a", .8)
    s = 8 * t / T % 1
    for i in range(8): y = 129 + 1.25 * max(0, i + s - .5) ** 2; p.line([(0, y), (320, y)], "#ff3f9a", .5 + .06 * i)
    im = p.im.convert("RGB").resize((W, H), Image.Resampling.BOX); m = Image.new("L", (W, 1)); m.putdata([int(255 * min(1, max(0, (min(x, W - 1 - x) - 26) / 34))) for x in range(W)])
    a = Image.new("L", (W, H), 255); a.paste(m.resize((W, 44)), (0, 128)); o = Image.new("RGB", (W, H), "#12051f"); o.paste(im, (0, 0), a)      # the grid ends in the dark: what stands still costs nothing
    o.save(out, compress_level=1); return out


def film(live, work, name, pool):
    kept = os.path.join(work, name + ".ozf"); os.makedirs(os.path.join(work, name), exist_ok=True)
    if not os.path.exists(kept):
        paths = list(pool.map(frame, [(live, name, work, i) for i in range(FPS * SECONDS)], chunksize=8)); q = LOOKS[name]["q"]
        while len(f := make(paths, FPS, q)) > 9.1 * 2 ** 20: q *= 2.2
        open(kept, "wb").write(f)
    return open(kept, "rb").read()


STEP, IN, GO, ROLL = 17, 30, 18, 62                                          # as in solid_turns.py


def chrome(live, parts, work, pool):
    ground = film(live, work, "chrome", pool); figures = []; at = lambda n: os.path.join(parts, "chrome_turn", n + ".png")
    for i, ds in enumerate(SETS):
        for d in ds:                                                         # a figure turns in from its edge, and out again
            pics = list(pool.map(cut, [at("%d_%s_%03d" % (i, d, k)) for k in range(IN + GO)], [i + 1] * (IN + GO), chunksize=4))
            figures.append(P.Part(i, (int(d),), pics, P.FRAMES, (0, 0), (150 * (3 - i) + GO * STEP, 150 * (3 - i)), step=STEP, going=GO))
    return ground, [P.Part(P.COUNT, (0, 1), cut(os.path.join(parts, "chrome", "colon.png"), 3))] + figures


def cubes(live, parts, work, pool):
    get = lambda n: Image.open(os.path.join(parts, "cubes", n + ".png")).convert("RGB").resize((W, H), Image.LANCZOS); at = lambda n: os.path.join(parts, "cubes_turn", n + ".png")
    floor = get("ground"); g = floor
    for i in range(4):                                                       # the shadows of the four; under a cube, where nobody sees it, it is dark as well
        s = get("shade_%d" % i); a = Image.open(os.path.join(parts, "cubes", "%d_0.png" % i)).getchannel("A").resize((W, H), Image.LANCZOS); x0, y0, x1, y1 = a.getbbox()
        dark = Image.new("L", (W, H), 255); ImageDraw.Draw(dark).rounded_rectangle([x0 + 5, y1 - 13, x1 - 5, y1 - 3], 4, 120); dark = dark.filter(ImageFilter.GaussianBlur(3))
        hole = a.filter(ImageFilter.MaxFilter(3)); s = Image.composite(ImageChops.multiply(floor, Image.merge("RGB", [dark] * 3)), s, hole)
        g = ImageChops.darker(g, s)
    path = os.path.join(work, "cubes_ground.png"); g.save(path); bodies, figures = [], []
    for i, ds in enumerate(SETS):                                            # the cube rolls without a figure; the old one goes with it to the top and fades there, the new one comes up from below
        late = 190 * (3 - i); blank = [at("%d_%03d" % (i, k)) for k in range(ROLL)]
        bodies.append(P.Part(i, tuple(range(10)), list(pool.map(cut, blank, [i + 1] * ROLL, chunksize=4)), P.FRAMES | P.ONCE, (0, 0), (late, 0), step=STEP))
        for d in ds:
            new, old = ([(at("%d_%s_%s%03d" % (i, d, kind, k)), blank[k]) for k in range(ROLL)] for kind in "no")
            n = sum(os.path.exists(f) for f, _ in old); jobs = [(f, i + 1, u, 1.) if os.path.exists(f) else None for f, u in new] + [(f, i + 1, u, min(1., (n - 1 - k) / 6)) for k, (f, u) in enumerate(old[:n])]
            pics = [r.get() if r else {} for r in [pool_job(pool, j) if j else None for j in jobs]]
            pics.insert(ROLL, cut(os.path.join(parts, "cubes", "%d_%s.png" % (i, d)), i + 1))
            figures.append(P.Part(i, (int(d),), pics, P.FRAMES, (0, 0), (late, late), step=STEP, going=n))
    return make([path] * 2, 1, 1), bodies + figures


class pool_job:
    def __init__(self, pool, job): self.f = pool.submit(cut, *job)
    def get(self): return self.f.result()


STACK = dict(base=70, cap=62, px=88, dx=18, dy=58, n=22, slots=(38, 103, 200, 265), colon=157)


def layers(t, middle):
    """-> (the front, the lines behind it, all it covers) of a figure, 320 x 172, black or white."""
    S = STACK; hard = lambda m, v=127: m.resize((W, H), Image.BOX).point(lambda q: 255 if q > v else 0); lines, all_ = Image.new("L", (W, H)), Image.new("L", (W, H))
    for i in range(S["n"], -1, -1):
        q = i / S["n"]; g = M.glyph(t, middle + S["dx"] * q, S["base"] + S["dy"] * q, S["px"]); big = g.filter(ImageFilter.MaxFilter(9))
        lines.paste(0, (0, 0), hard(big)); lines.paste(255, (0, 0), hard(ImageChops.subtract(big, g), 110)); all_ = ImageChops.lighter(all_, hard(big, 40))
    lines.paste(0, (0, 0), hard(big)); return g, lines, all_


def stack(live, parts, work, pool):
    jobs = [(d, STACK["slots"][i]) for i, ds in enumerate(SETS) for d in ds] + [(":", STACK["colon"])]
    made = list(pool.map(layers, *zip(*jobs))); cover = {}
    for (d, x), (_, _, a) in zip(jobs, made): cover[x] = ImageChops.lighter(cover[x], a) if x in cover else a
    hull = Image.new("L", (W, H))
    for a in cover.values(): hull = ImageChops.lighter(hull, a)
    hull.save(os.path.join(work, "stack_hull.png")); ground = film(live, work, "stack", pool); depth, front = [], []; night = 0
    for (d, x), (g, l, _) in zip(jobs, made):
        c, l = cover[x].load(), l.load(); r = runs(lambda a, b: night if c[a, b] and not l[a, b] else None); f = flat(g, "#ffffff")
        if d == ":": depth.append(P.Part(P.COUNT, (0, 1), r)); front.append(P.Part(P.COUNT, (0, 1), f)); continue
        i = STACK["slots"].index(x); depth.append(P.Part(i, (int(d),), r, 0, (5, 6), (120 * (3 - i) + 90, 120 * (3 - i) + 600))); front.append(P.Part(i, (int(d),), f, 0, (0, 1), (120 * (3 - i) + 90, 120 * (3 - i))))
    return ground, depth + front


if __name__ == "__main__":
    live, parts, work, out = (os.path.abspath(p) for p in sys.argv[1:5]); os.makedirs(out, exist_ok=True); os.makedirs(work, exist_ok=True)
    with ProcessPoolExecutor(int(os.environ.get("JOBS", 12))) as pool:
        for name in sys.argv[5:] or NAMES:
            t0 = time.time(); L = LOOKS[name]; ground, figures = globals()[name](live, parts, work, pool); text, fonts = M.words(L, name); signs = M.extras(L)
            print(name, len(figures) + len(signs), "parts"); save(theme([(ground, ())], (figures + signs, curves(name))) + text, fonts, os.path.join(out, NAMES[name] + ".ozt")); print("%s: %.0f s" % (name, time.time() - t0), flush=True)
