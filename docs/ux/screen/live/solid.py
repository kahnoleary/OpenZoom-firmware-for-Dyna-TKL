# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside Blender: the solid parts of the clock ideas with a live object.  blender -b --factory-startup -P solid.py -- FOLDER FONT [name ...]
Everything is modelled here, nothing is loaded. In the plane y = 0 one unit is 20 pixels of the 320 x 172, the middle is 0, 0."""
import math
import os
import random
import sys

import bpy
from mathutils import Euler, Vector

OUT, FONT, *ONLY = sys.argv[sys.argv.index("--") + 1:]
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, "..", "clock", "worlds.py"), encoding="utf-8").read().replace("\r\n", "\n")
head = src[src.index("def rgb("):src.index('exec(open(job["scenes"]')]  # its materials, shapes and lamps
import numpy as np  # noqa: E402
G = {}
pi, sin, cos = math.pi, math.sin, math.cos
exec(head)


def look(z=0., d=20., x=0., to=0., focus=None, stop=2.):
    return camera((x, -d, z), (0, 0, to), 45, focus, stop)


def studio(power=1., c="#ffffff", low="#101418", high="#59636e", rim="#ffffff"):
    sky(low, high, .5)
    lamp("AREA", (-7, -9, 9), 1500 * power, c, 5, (0, 0, 0)); lamp("AREA", (9, -5, 4), 500 * power, c, 3, (0, 0, 0)); lamp("AREA", (0, 8, 8), 1500 * power, rim, 6, (0, 0, 0))


def words(s, x, z, size, m, y=0., deep=.12, bevel=.02, align="CENTER", turn=(pi / 2, 0, 0)):
    cu = bpy.data.curves.new("t", "FONT"); cu.body, cu.font, cu.size, cu.align_x, cu.extrude, cu.bevel_depth = s, bpy.data.fonts.load(FONT, check_existing=True), size, align, deep, bevel
    o = bpy.data.objects.new("t", cu); sc.collection.objects.link(o); o.location, o.rotation_euler = (x, y, z), turn; cu.materials.append(m.m)
    return o


def ring(r, t, m, at=(0, 0, 0), turn=(0, 0, 0), n=96, k=16):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=t, major_segments=n, minor_segments=k, location=at, rotation=turn); o = bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.append(m.m)
    return o


def band(r, w, t, m, at=(0, 0, 0), turn=(0, 0, 0), n=128):
    """A flat hoop: r outside, w wide along its axis, t thick."""
    v, f = [], []
    for i in range(n):
        a = 2 * pi * i / n
        for q, h in ((r, -w / 2), (r, w / 2), (r - t, w / 2), (r - t, -w / 2)): v.append((q * cos(a), q * sin(a), h))
        for j in range(4): f.append((4 * i + j, 4 * ((i + 1) % n) + j, 4 * ((i + 1) % n) + (j + 1) % 4, 4 * i + (j + 1) % 4))
    o = mesh("band", v, f, m); o.location, o.rotation_euler = at, turn
    b = o.modifiers.new("b", "BEVEL"); b.width, b.segments, b.limit_method = .025, 2, "ANGLE"
    return o


def lathe(p, m, at=(0, 0, 0), turn=(0, 0, 0), n=64, smooth=True):
    """Turned on a lathe: p = (radius, height) from below."""
    v = [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), h) for r, h in p for i in range(n)]
    f = [(n * j + i, n * j + (i + 1) % n, n * (j + 1) + (i + 1) % n, n * (j + 1) + i) for j in range(len(p) - 1) for i in range(n)]
    o = mesh("lathe", v, f, m, smooth); o.location, o.rotation_euler = at, turn
    if smooth: e = o.modifiers.new("e", "EDGE_SPLIT"); e.split_angle = .7
    return o


def cog(r, teeth, w, m, at, turn=(0, 0, 0), spokes=5, depth=.12):
    out = []
    for i in range(teeth):
        for a, q in ((0, r - depth * r), (.18, r), (.42, r), (.6, r - depth * r)): b = 2 * pi * (i + a) / teeth; out.append((q * cos(b), q * sin(b)))
    rings, a0, a1 = [out], r * .22, r * .68
    for i in range(spokes):
        s = 2 * pi * i / spokes; e = 2 * pi / spokes
        rings.append([(a1 * cos(s + .12 + (e - .24) * k / 12), a1 * sin(s + .12 + (e - .24) * k / 12)) for k in range(13)] + [(a0 * cos(s + e - .3 - (e - .6) * k / 6), a0 * sin(s + e - .3 - (e - .6) * k / 6)) for k in range(7)])
    o = shape(rings, m, w, .02, at=at); o.rotation_euler = turn
    return o


def group(objs, at=(0, 0, 0), turn=(0, 0, 0), k=1.):
    e = bpy.data.objects.new("g", None); sc.collection.objects.link(e)
    for o in objs: o.parent = e
    e.location, e.rotation_euler, e.scale = at, turn, (k, k, k)
    return e


def card(c, power, at, size, to=(0, 0, 0)):
    """A light that is seen in mirrors and glass, not by the camera."""
    m = Mat("#000000", glow=c, power=power); bpy.ops.mesh.primitive_plane_add(size=1, location=at); o = bpy.context.object; o.scale = (size[0], size[1], 1)
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("Z", "Y").to_euler(); o.data.materials.append(m.m); o.visible_camera = False
    return o


BRASS = dict(c="#d9a441", metal=1, rough=.22)
CHROME = dict(c="#e8edf2", metal=1, rough=.06)
STEEL = dict(c="#aab2bb", metal=1, rough=.28)


# ---------------------------------------------------------------- Japanese pattern
def crane():
    look(); sky("#fff6e6", "#ffffff", .55); lamp("AREA", (-6, -9, 9), 900, "#fff2dd", 3, (4, 0, 0))
    m = Mat("#fbfaf5", rough=.8); m2 = Mat("#2b3f7f", rough=.8)
    A, B, T, U = (-1.25, 0, .1), (1.25, 0, .1), (0, 0, .75), (0, 0, -.95)
    def leaf(name, *p, m=m): return mesh(name, p, [tuple(range(len(p)))], m)
    L = [leaf("b", A, U, (0, -.3, 0)), leaf("b", U, B, (0, -.3, 0)), leaf("b", A, (0, -.3, 0), T), leaf("b", (0, -.3, 0), B, T), leaf("n", (.1, -.14, -.85), (-1.2, -.14, .25), (-2.7, 0, 2.2), (-2.3, 0, 1.75)), leaf("n", (-2.7, 0, 2.2), (-2.3, -.05, 1.7), (-3.5, 0, 1.35)),
         leaf("t", (-.1, -.14, -.85), (1.2, -.14, .25), (3.1, 0, 2.2))]
    L += [leaf("w", (-1.05, -.1, .1), (0, -.2, .1), (.5, -3.3, 1.9)), leaf("w", (0, -.2, .1), (1.05, -.1, .1), (.5, -3.3, 1.9)), leaf("v", (-1.05, .1, .1), (0, .2, .3), (.5, 3.3, 2.6), m=m2), leaf("v", (0, .2, .3), (1.05, .1, .1), (.5, 3.3, 2.6), m=m2)]
    group(L, (3.75, 0, -.75), (.42, -.1, .42), 1.05)


def boat():
    look(z=2, to=0); sky("#33508e", "#cfe0f2", .6); lamp("AREA", (6, -8, 9), 1100, "#fff0d8", 3, (0, 0, 0))
    m = Mat("#fdfbf4", rough=.75)
    v = [(-2.4, 0, .75), (2.4, 0, .75), (-1.2, .8, -.55), (1.2, .8, -.55), (-1.2, -.8, -.55), (1.2, -.8, -.55), (0, 0, 1.9), (-1.15, -.1, .1), (1.15, -.1, .1), (0, -.95, .45), (0, .95, .45), (-.0, -.8, -.55)]
    f = [(0, 4, 9), (4, 5, 9), (9, 5, 1), (0, 10, 2), (2, 10, 3), (10, 1, 3), (7, 8, 6), (4, 2, 3, 5), (0, 2, 4), (1, 5, 3)]
    group([mesh("b", v, f, m)], (3.6, 0, -.7), (.08, .2, .35), 1.05)


def fan():
    look(z=1, to=.2); sky("#6b1f12", "#ffd9a0", .5); lamp("AREA", (-7, -9, 9), 1300, "#ffe9c8", 3, (0, 0, 0))
    gold, red, rib = Mat("#d9a441", 1, .35, bump=.004, scale=40), Mat("#1f2f63", rough=.75), Mat("#2a1710", rough=.4, coat=.4)
    n, a0, a1 = 24, pi * .97, pi * .16; pv = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n; y = -.16 if i & 1 else .16
        pv += [(2.6 * cos(a), y, 2.6 * sin(a)), (5.7 * cos(a), y, 5.7 * sin(a)), (4.7 * cos(a), y, 4.7 * sin(a))]
    fs, fg = [], []
    for i in range(n): b = 3 * i; fs.append((b, b + 2, b + 5, b + 3)); fg.append((b + 2, b + 1, b + 4, b + 5))
    objs = [mesh("f", pv, fs, red), mesh("g", pv, fg, gold)]
    for i in range(0, n + 1, 2):
        a = a0 + (a1 - a0) * i / n; objs.append(rod((0, .1, 0), (2.7 * cos(a), .16, 2.7 * sin(a)), .09, rib, 8))
    objs.append(ball(0, 0, 0, .24, gold))
    group(objs, (2.7, 0, -3.1), (-.12, 0, -.22), .93)


def lanterns():
    look(focus=None); sky("#070b1c", "#16224d", .6)
    lamp("AREA", (0, -9, 9), 160, "#8fa8ff", 6, (0, 0, 0))
    ink, cap = Mat("#1a0d08", rough=.7), Mat("#17110f", rough=.4)
    for i, (x, z, r) in enumerate(((-5.6, .55, -.07), (-1.95, .05, .05), (1.95, .1, -.03), (5.6, .6, .08))):
        m = Mat("#ffb25a", rough=.8, glow="#ff8a2a" if i < 3 else "#ffc061", power=1.5 if i < 3 else 2.6)
        p = [(1.62 * (1 - abs(t) ** 2.6 * .5) * (1 + .018 * cos(t * 9 * pi * 2)), 1.75 * t) for t in [k / 60 - 1 for k in range(121)]]
        L = [lathe(p, m), lathe([(.0, 1.7), (.95, 1.7), (.95, 1.95), (0, 1.95)], cap), lathe([(0, -1.95), (.95, -1.95), (.95, -1.7), (0, -1.7)], cap), words("1009"[i], 0, -.98, 2.75, ink, y=-1.68, deep=.01, bevel=0), rod((0, 0, 1.9), (0, 0, 6), .03, cap, 8)]
        group(L, (x, 0, z), (0, r, 0)); lamp("POINT", (x, -3.2, z), 60, "#ff9a3c", 1)


def koi():
    look(); sky("#10264f", "#a9cbe8", .7); lamp("AREA", (-5, -10, 8), 1500, "#fff6e8", 3, (3, 0, 0))
    def fish(at, turn, k, body, spot, bend):
        n, sect = 110, 56; v, f, mats = [], [], []
        def mid(t): return Vector((sin(t * 3.2 + .5) * bend * t, 0, 2.6 - 5.2 * t))
        for i in range(n + 1):
            t = i / n; w = .78 * (sin(pi * min(1, (t * .93 + .07)) ** .62) ** .8) + .03; c = mid(t)
            for j in range(sect): a = 2 * pi * j / sect; v.append((c.x + w * cos(a), -.55 * w * sin(a), c.z))
        for i in range(n):
            for j in range(sect): f.append((sect * i + j, sect * i + (j + 1) % sect, sect * (i + 1) + (j + 1) % sect, sect * (i + 1) + j))
        o = mesh("k", v, f, Mat(body, rough=.25, coat=.6), True); o.data.materials.append(Mat(spot, rough=.25, coat=.6).m)
        for p in o.data.polygons:
            t = (p.index // sect) / n; w = 2 * pi * (p.index % sect) / sect; q = sin(t * 14 + 1.3 * sin(w)) + .45 * sin(3 * w + 9 * t) + .3 * sin(31 * t + 2 * w)
            p.material_index = int(q > .25 and t > .05)
        fin = Mat(body, rough=.4); e = mid(1); L = [o]
        L.append(mesh("tail", [(e.x, 0, e.z + .3), (e.x - .9, 0, e.z - 1.3), (e.x + .05, .05, e.z - .8), (e.x + 1.0, 0, e.z - 1.5)], [(0, 1, 2), (0, 2, 3)], fin))
        for s in (-1, 1): L.append(mesh("fin", [(s * .55, 0, 1.55), (s * 1.75, .1, .95), (s * 1.35, .1, .45), (s * .6, 0, 1.0)], [(0, 1, 2, 3)], fin))
        eye = Mat("#0a0a0a", rough=.1); L += [ball(s * .4, -.28, 2.2, .09, eye, 12) for s in (-1, 1)]
        group(L, at, turn, k)
    fish((4.6, 0, .5), (0, .75, 0), .92, "#f8f4ea", "#e2401c", .55); fish((-5.6, 1, -2.0), (0, -1.9, 0), .5, "#f0a21e", "#f8f0dc", -.6)


def furin():
    look(); sky("#dcecf7", "#ffffff", .8); lamp("AREA", (-7, -8, 9), 900, "#ffffff", 3, (4, 0, 1)); card("#ffffff", 5, (-3, -9, 5), (2, 5), (4, 0, 1)); card("#5d8fd0", 3, (12, -4, 2), (3, 8), (4, 0, 1))
    p = [(1.75 * sin(t), 1.7 * cos(t)) for t in [2.25 - 2.2 * k / 40 for k in range(41)]]; q = [(r * .94, h * .94) for r, h in p[::-1]]
    g = Mat("#d7ecff", rough=.0, glass=1, ior=1.35); red = Mat("#e2401c", rough=.35, coat=.5); cord = Mat("#c0331a", rough=.8)
    L = [lathe(p + q, g), rod((0, 0, 1.65), (0, 0, 5), .045, cord, 8), rod((0, 0, 1.6), (0, 0, -2.0), .03, cord, 8), ball(0, 0, -.55, .3, Mat("#f4f4f4", rough=.1, glass=.6))]
    for a, h in ((-.5, .1), (.55, -.35), (.05, .75)):  # goldfish painted on the glass
        x, z = 1.62 * sin(a), h; y = -math.sqrt(max(0, 1.72 ** 2 - x * x - z * z)) - .03
        L.append(mesh("p", [(x - .35, y, z), (x - .05, y - .03, z + .17), (x + .25, y, z), (x - .05, y - .03, z - .17), (x + .52, y + .03, z + .2), (x + .52, y + .03, z - .2)], [(0, 1, 2, 3), (2, 4, 5)], red))
    strip = [mesh("s", [(-.75, 0, 0), (.75, 0, 0), (.75, 0, -2.6), (-.75, 0, -2.6)], [(0, 1, 2, 3)], Mat("#fffdf6", rough=.8)), words("24", 0, -1.15, 1.25, Mat("#1f2f63", rough=.8), y=-.03, deep=0, bevel=0), words("DEC", 0, -2.15, .72, Mat("#e2401c", rough=.8), y=-.03, deep=0, bevel=0)]
    group(strip, (4.62, 0, -.62), (0, -.24, .35)); group(L, (4.4, 0, 1.6), (0, -.1, 0))


def top():
    look(z=5, to=-.3, focus=(3.6, 0, 0), stop=.9); sky("#200806", "#ffd7b0", .35); lamp("AREA", (-6, -7, 9), 1500, "#ffe6c8", 2.5, (2, 0, 0)); card("#ffffff", 6, (6, 6, 8), (6, 3))
    cube(-30, -30, -2.7, 30, 30, -2.5, Mat("#8e1208", rough=.12, coat=1))
    cs = ("#f3ead7", "#1f2f63", "#d9a441", "#c22a12", "#f3ead7", "#1f2f63"); L, rs = [], [.35, .9, 1.25, 1.75, 2.0, 2.35, 2.6]
    for c, a, b in zip(cs, rs, rs[1:]): h = lambda r: .95 - .55 * (r / 2.6) ** 2; L.append(lathe([(a, h(a)), (b, h(b))], Mat(c, rough=.2, coat=.8)))
    L += [lathe([(.05, -1.85), (.28, -1.4), (1.2, -.75), (2.5, -.1), (2.65, .15), (2.6, .4)], Mat("#c22a12", rough=.2, coat=.8)), lathe([(.35, .9), (.3, 1.2), (.2, 1.5), (.24, 2.3), (0, 2.35)], Mat("#1a0d08", rough=.3, coat=.8))]
    group(L, (3.7, 0, -.62), (.1, .2, 0))


# ---------------------------------------------------------------- poster
def bearing():
    look(focus=None); studio(2.2, low="#6b7580", high="#dfe6ee"); card("#ff3a1c", 9, (-9, -3, -2), (3, 8)); card("#ffffff", 8, (5, -9, 6), (6, 2)); card("#ffffff", 5, (-6, -9, 5), (2, 6))
    st, dk, red = Mat(**CHROME), Mat("#15171a", 1, .35), Mat("#e0301a", rough=.35, coat=.6)
    L = [lathe([(2.3, -.55), (3.0, -.55), (3.0, .55), (2.3, .55), (2.3, .3), (2.2, 0), (2.3, -.3), (2.3, -.55)], st, (0, 0, -1.7)), lathe([(1.0, -.55), (1.6, -.55), (1.6, -.3), (1.7, 0), (1.6, .3), (1.6, .55), (1.0, .55), (1.0, -.55)], st, (0, 0, 1.75)), band(2.15, .28, .4, red, (0, 0, .15)), lathe([(0, -3.6), (.62, -3.6), (.62, 3.2), (.5, 3.4), (0, 3.4)], dk)]
    L += [ball(1.95 * cos(2 * pi * i / 9), 1.95 * sin(2 * pi * i / 9), .15, .5, st, 32) for i in range(9)]
    group(L, (4.1, 0, 0), (.62, .9, .2), .86)


def city():
    camera((9, -17, 13), (.6, 0, 1.6), 44); sky("#04120f", "#0c2b26", .5); lamp("AREA", (8, -10, 12), 2600, "#bfffe8", 5, (0, 0, 0))
    rnd2 = random.Random(3); body = Mat("#0b1f1c", .3, .35)
    cube(-14, -14, -1.3, 14, 14, -1.2, Mat("#06110f", .2, .3))
    for i in range(10):
        for j in range(3):
            h = .5 + 4.2 * abs(sin(i * .75 + .8)) ** 1.6 * (.45 + .28 * j) + .5 * rnd2.random(); x, y = (i - 4.5) * 1.12, (j - 1) * 1.25; c = "#22ffc0" if i < 6 else "#f2e41b" if i < 9 else "#ff4a1c"
            cube(x - .42, y - .5, -1.2, x + .42, y + .5, -1.2 + h, Mat("#0b1f1c", .2, .4, glow=c, power=.09)); cube(x - .42, y - .5, -1.2 + h, x + .42, y + .5, -1.08 + h, Mat("#000000", glow=c, power=1.5))


def marker():
    """The poster with a mirror cube."""
    look(); studio(1.6, low="#3a3200", high="#ffffff"); card("#ffffff", 5, (9, -9, 7), (4, 4)); card("#f2d21b", 7, (0, -14, -5), (16, 6)); card("#ffffff", 7, (-6, -8, 7), (3, 6)); card("#111111", 0, (9, -6, 2), (4, 8))
    o = cube(-1.7, -1.7, -1.7, 1.7, 1.7, 1.7, Mat("#f4f4f4", 1, .04), .07); o.location = (4.0, 0, 0); o.rotation_euler = (.6, .62, .5)


# ---------------------------------------------------------------- real things
def gyro():
    look(z=1.5, focus=(0, 0, 0), stop=1.4); studio(1.1, "#fff2dc", "#04100d", "#1d4038"); card("#ffe2b0", 7, (-7, -9, 5), (2, 7)); card("#6fd8c0", 3, (9, -5, 0), (2, 7))
    b, s, d = Mat(**BRASS), Mat(**STEEL), Mat("#0f2d27", rough=.5)
    cube(-40, 9, -20, 40, 9.2, 20, d)
    c = (4.1, 0, .15); band(3.5, .5, .28, b, c, (pi / 2 - .15, 0, .45)); band(2.95, .42, .24, s, c, (.35, .55, .2)); band(2.42, .36, .22, b, c, (1.1, -.75, .2))
    group([lathe([(0, -.22), (1.5, -.22), (1.75, -.38), (1.9, -.38), (1.9, .38), (1.75, .38), (1.5, .22), (0, .22)], b), lathe([(0, -2.2), (.12, -2.1), (.16, 0), (.12, 2.1), (0, 2.2)], s)], c, (.45, .35, 0))
    lathe([(0, -4.6), (1.6, -4.6), (1.5, -4.2), (.35, -3.95), (.25, -3.4), (0, -3.4)], b, (4.1, 0, 0))


def orrery():
    look(z=6, to=-.2, focus=(0, 0, 0), stop=1.); studio(.7, "#ffe9cc", "#07060c", "#262038"); card("#ffdca8", 5, (-6, -9, 6), (2, 6))
    b, d = Mat(**BRASS), Mat("#0c0a14", rough=.25, coat=.5); cube(-40, -40, -2.9, 40, 40, -2.7, d)
    ball(0, 0, .3, .95, Mat("#000000", glow="#ffb040", power=9)); lamp("POINT", (0, 0, .3), 900, "#ffb45e", .9); lathe([(1.4, -2.7), (1.2, -2.4), (.2, -2.1), (.16, -.5), (0, -.5)], b)
    for r, a, k, c, h in ((2.7, -.5, .42, "#d86a3a", -.3), (4.6, 2.35, .62, "#3f7fd8", -.05), (6.6, .45, .85, "#d8b98a", .15)):
        x, y = r * cos(a), r * sin(a); ring(r, .03, b, (0, 0, h - .9)); rod((0, 0, h - .9), (x, y, h - .9), .05, b, 12); rod((x, y, h - .9), (x, y, h), .045, b, 12); ball(x, y, h, k, Mat(c, rough=.35, speck=.35, scale=2.5, coat=.4))
    sc.camera.data.shift_x = -.2; band(1.35, .09, .32, b, (6.6 * cos(.45), 6.6 * sin(.45), .15), (.4, .2, 0))


def ice():
    look(z=2.4, to=.1); sky("#04131f", "#7fc8ea", .5); lamp("AREA", (-3, 7, 5), 3000, "#5fd0ff", 4, (0, 0, 0)); lamp("AREA", (-7, -8, 7), 700, "#e8f8ff", 2, (0, 0, 0)); card("#d8f4ff", 6, (4, -9, 7), (6, 2))
    cube(-40, -40, -2.9, 40, 40, -2.6, Mat("#0a2a3e", rough=.12, bump=.02, scale=1.5))
    o = cube(-6.0, -1.25, -2.0, 6.0, 1.25, 2.1, Mat("#dff5ff", rough=.03, glass=1, ior=1.2, bump=.05, scale=1.1, detail=2), .25); o.rotation_euler = (0, 0, -.13); o.location = (0, 0, -.4)
    t = words("10:09", 0, -1.95, 4.9, Mat("#ffffff", rough=.4, glow="#c8f4ff", power=2.2), deep=.3, bevel=.04); t.rotation_euler = (pi / 2, 0, -.13)
    r = random.Random(5)
    for _ in range(26): ball(r.uniform(-5.6, 5.6), r.uniform(-.9, .9), r.uniform(-2.2, 1.4), r.uniform(.03, .09), Mat("#ffffff", rough=.0, glass=1, ior=1.05), 12)


def chrome():
    look(); sky("#16061f", "#ff7a4a", .8); card("#ff2f7a", 9, (-9, -7, 2), (3, 9)); card("#35c8ff", 9, (9, -7, -1), (3, 9)); card("#ffe07a", 7, (0, -10, 9), (12, 2)); card("#ffffff", 9, (2, -14, 1), (1, 9))
    m = Mat("#ffffff", 1, .05)
    for s, x, a in (("1", -5.0, .3), ("0", -2.1, .12), ("0", 2.1, -.12), ("9", 5.05, -.85)):
        o = words(s, x, -1.95, 5.6, m, deep=.42, bevel=.13); o.data.bevel_resolution = 5; o.rotation_euler = (pi / 2, 0, a)
    for z in (-.9, .9): ball(0, 0, z, .42, m)


def hourglass():
    look(focus=None); studio(.8, "#fff0da", "#0d0705", "#4a2a18"); card("#ffe0b0", 7, (-3, -9, 4), (1.2, 8), (4.2, 0, 0)); card("#ff9a50", 4, (11, -3, 0), (3, 8), (4.2, 0, 0))
    b, at = Mat(**BRASS), (4.2, 0, 0); f = lambda t: .13 + 1.75 * (1 - (1 - abs(t)) ** 2) ** 1.05 if abs(t) < 1 else 1.88
    p = [(f(t) * (1 - max(0, abs(t) - .9) * 1.2), 3.0 * t) for t in [k / 40 - 1 for k in range(81)]]
    lathe(p + [(r * .95, h) for r, h in p[::-1]], Mat("#ffffff", rough=0, glass=1, ior=1.3), at)
    sand = Mat("#ffb347", rough=.7, glow="#ff8a1c", power=2.6, speck=.3, scale=30)
    lathe([(f(t) * .9, 3.0 * t) for t in [.03 + k / 40 for k in range(18)]] + [(1.0, 1.32), (.05, 1.05)], sand, at); lathe([(0, -2.95), (1.65, -2.95), (1.68, -2.2), (.9, -1.75), (.04, -1.25)], sand, at); rod((4.2, 0, .1), (4.2, 0, -1.4), .035, sand, 8)
    for z in (-3.25, 3.25): lathe([(0, z - .22), (2.35, z - .22), (2.45, z), (2.35, z + .22), (0, z + .22)], b, at)
    for i in range(3): a = 2 * pi * i / 3 + .4; rod((4.2 + 2.15 * cos(a), 2.15 * sin(a), -3.2), (4.2 + 2.15 * cos(a), 2.15 * sin(a), 3.2), .09, b)


def cubes():
    look(z=3.4, to=-.1); sky("#d8d2c8", "#ffffff", .75); lamp("AREA", (-7, -7, 10), 1500, "#fff6ea", 2.5, (0, 0, 0)); cube(-60, -60, -2.4, 60, 60, -2.2, Mat("#d9d2c6", rough=.75))
    ink = Mat("#f4efe6", rough=.6)
    for i, (x, c, r) in enumerate(((-5.55, "#1b1e24", (0, 0, .1)), (-1.95, "#1b1e24", (0, 0, -.05)), (1.95, "#1b1e24", (0, 0, .06)), (5.55, "#d63a1e", (.5, 0, -.12)))):
        k = 1.55; L = [cube(-k, -k, -k, k, k, k, Mat(c, rough=.45, coat=.3), .22), words("1009"[i], 0, -1.02, 2.9, ink, y=-k - .005, deep=.0, bevel=0), words("1008"[i], 0, -k - .002 - .0, 2.9, ink, deep=0, bevel=0, turn=(0, 0, 0))]
        L[2].location = (0, -1.02, k + .005); group(L, (x, 0, -.64 + (.45 if i == 3 else 0)), r)


def tourbillon():
    look(focus=(4, 0, 0), stop=1.2); studio(1.2, "#fff4e2", "#07090d", "#3a4250"); card("#ffffff", 7, (-4, -10, 6), (2, 7)); card("#7fb0ff", 4, (10, -6, -4), (3, 6))
    b, s, blue, ruby = Mat(**BRASS), Mat(**STEEL), Mat("#1838c8", 1, .2), Mat("#ff1840", rough=.02, glass=.7); at = (pi / 2, 0, 0)
    cube(-40, 1.6, -20, 40, 1.8, 20, Mat("#11151c", 1, .42, bump=.004, scale=3))
    cog(3.7, 60, .22, b, (4, .9, 0), at, 5, .05); cog(1.3, 18, .25, s, (.1, .5, -2.6), at, 5); cog(2.0, 28, .2, Mat("#c8765a", 1, .25), (7.9, .7, 3.1), at, 5, .08)
    band(2.2, .16, .3, b, (4, 0, 0), at)
    for i in range(14): a = 2 * pi * i / 14; rod((4 + 2.18 * cos(a), 0, 2.18 * sin(a)), (4 + 2.42 * cos(a), 0, 2.42 * sin(a)), .1, b, 12)
    pts = [(4 + (.3 + .1 * t) * cos(t * 1.9), -.12, (.3 + .1 * t) * sin(t * 1.9)) for t in [k / 12 for k in range(150)]]
    for a, c in zip(pts, pts[1:]): rod(a, c, .025, blue, 6)
    for i in range(3):
        a = 2 * pi * i / 3 + .3; q = [(cos(a) * .3 - sin(a) * .16, sin(a) * .3 + cos(a) * .16), (cos(a) * 2.9 - sin(a) * .12, sin(a) * 2.9 + cos(a) * .12), (cos(a) * 2.9 + sin(a) * .12, sin(a) * 2.9 - cos(a) * .12), (cos(a) * .3 + sin(a) * .16, sin(a) * .3 - cos(a) * .16)]
        shape([q], s, .16, .03, True, (4, -.55, 0)); rod((4 + 2.75 * cos(a), -.7, 2.75 * sin(a)), (4 + 2.75 * cos(a), .9, 2.75 * sin(a)), .12, blue, 16)
    ball(4, -.75, 0, .24, ruby); lathe([(0, 0), (.42, 0), (.42, .16), (.24, .2), (0, .2)], b, (4, -.55, 0), at); ball(.1, .2, -2.6, .17, ruby); ball(7.9, .45, 3.1, .2, ruby)


def cradle():
    look(z=1.2, to=-.1, focus=(0, 0, 0), stop=1.5); sky("#1a2436", "#aebfd6", .9); card("#ffffff", 8, (-6, -9, 6), (3, 5)); card("#ffb070", 5, (9, -5, 1), (2, 8)); lamp("AREA", (0, -6, 10), 900, "#ffffff", 3, (0, 0, 0))
    cube(-40, -40, -3.8, 40, 40, -3.6, Mat("#12151b", rough=.1, coat=1)); m, t = Mat(**CHROME), Mat("#cfd6de", 1, .3)
    for y in (-1.6, 1.6):
        for a, c in (((-6.2, y, -3.6), (-6.2, y, 3.6)), ((-6.2, y, 3.6), (6.2, y, 3.6)), ((6.2, y, 3.6), (6.2, y, -3.6))): rod(a, c, .11, m, 20)
    for i in range(5):
        x, a = (i - 2) * 1.72, (0, 0, 0, 0, -.62)[i]; L = 5.0; bx, bz = x - L * sin(a), 3.6 - L * cos(a); ball(bx, 0, bz, .85, m, 64)
        for y in (-1.6, 1.6): rod((x, y, 3.6), (bx, 0, bz + .8), .018, t, 6)


def gauge():
    look(z=-1.2, to=.0, focus=None); sky("#08090b", "#2b3038", .5); lamp("AREA", (-6, -9, 9), 900, "#ffffff", 3, (0, 0, 0)); card("#ffffff", 5, (0, -10, 8), (10, 1.2))
    f, w, red, ch = Mat("#0c0d10", rough=.55), Mat("#ffffff", rough=.5, glow="#f4f8ff", power=1.6), Mat("#ff2a12", rough=.4, glow="#ff2010", power=3), Mat(**CHROME); c = (3.9, 0, 0); at = (pi / 2, 0, 0)
    lathe([(0, 0), (3.6, 0), (3.75, .7), (4.0, .7), (4.05, 0)], f, c, at); band(4.0, .5, .22, ch, (3.9, -.45, 0), at)
    for i in range(41):
        a = pi * 1.25 - i / 40 * pi * 1.5; big = i % 5 == 0; r0 = 2.75 if big else 3.05; m = red if i >= 33 else w
        rod((3.9 + r0 * cos(a), -.06, r0 * sin(a)), (3.9 + 3.35 * cos(a), -.06, 3.35 * sin(a)), .055 if big else .025, m, 6)
        if big: words(str(i // 5), 3.9 + 2.25 * cos(a), 2.25 * sin(a) - .24, .75, m, y=-.05, deep=.01, bevel=0)
    a = pi * 1.25 - .66 * pi * 1.5; shape([[(-.5 * cos(a) - .13 * sin(a), -.5 * sin(a) + .13 * cos(a)), (3.0 * cos(a) - .03 * sin(a), 3.0 * sin(a) + .03 * cos(a)), (3.0 * cos(a) + .03 * sin(a), 3.0 * sin(a) - .03 * cos(a)), (-.5 * cos(a) + .13 * sin(a), -.5 * sin(a) - .13 * cos(a))]], red, .16, .03, True, (3.9, -.55, 0))
    lathe([(0, 0), (.62, 0), (.55, .45), (.4, .55), (0, .55)], Mat("#15171b", rough=.3, coat=.5), (3.9, -.3, 0), at)


# ---------------------------------------------------------------- small worlds
def lighthouse():
    look(z=1.4, to=.6); sky("#1c2f5c", "#0a1024", 1.3, "#3b5590", .5); fog(.012, "#b8ccff", (80, 60, 40), (0, 10, 10), .5); lamp("SUN", (-5, -8, 9), 2.4, "#9db6f5", .1, (4, 0, 0))
    h = waves(3, 5, .06, True); land(-40, 40, -14, 60, 220, lambda X, Y: -2.6 + .32 * h(X, Y), Mat("#0a1c33", .1, .08))
    r = np.random.default_rng(2); rk = waves(8, 6, .12, True); land(1.0, 8.4, -2.6, 4.6, 120, lambda X, Y: -4.2 + 2.7 * np.exp(-(((X - 4.7) / 2.2) ** 2 + ((Y - 1) / 2.2) ** 2) ** 1.3) + .55 * rk(X, Y), Mat("#1a1f2a", rough=.85, bump=.08, scale=3))
    w, rd = Mat("#e8e6e0", rough=.6), Mat("#c22a18", rough=.5); q = lambda z: .85 - .055 * (z + 1.8)
    for i in range(5): z = -1.8 + i * .92; lathe([(q(z), z), (q(z + .92), z + .92)], rd if i & 1 else w, (4.7, 1, 0))
    d = Mat("#14161c", rough=.4); lathe([(0, 2.8), (.95, 2.8), (.95, 2.95), (0, 2.95)], d, (4.7, 1, 0)); lathe([(.62, 3.75), (.35, 4.05), (0, 4.2)], d, (4.7, 1, 0)); ball(4.7, 1, 3.35, .36, Mat("#000000", glow="#ffe9b0", power=40))
    for a in range(6): rod((4.7 + .52 * cos(a), 1 + .52 * sin(a), 2.9), (4.7 + .52 * cos(a), 1 + .52 * sin(a), 3.8), .035, d, 6)
    for to in ((-9, -3, 3.9), (18, 5, 2.8)): lamp("SPOT", (4.7, .9, 3.35), 60000, "#ffe6a8", .05, to, spot=.17)


def island():
    look(z=2.8, to=.1); sky("#a9dbf0", "#2f7fc4", 1., "#ffffff", .4, 1.6); lamp("SUN", (-6, -8, 7), 4, "#ffe2ba", .05, (0, 0, 0))
    r = np.random.default_rng(4); n = waves(5, 5, .16, True); gx = Mat("#6f9a3e", rough=.9, speck=.35, scale=5); rock = Mat("#8a7260", rough=.9, bump=.1, scale=3); c = (4.0, 0, -.9)
    L = [lathe([(0, .35), (1.2, .34), (2.3, .15), (2.9, -.05), (3.0, -.2)], gx, n=18, smooth=False)]
    v, f = [], []; N = 18; hs = (-.2, -.9, -1.7, -2.6, -3.3)
    for j, hh in enumerate(hs):
        for i in range(N): a = 2 * pi * i / N; q = (3.0, 2.5, 1.7, .9, .15)[j] * (1 + .22 * r.uniform(-1, 1) * (j > 0)); v.append((q * cos(a), q * sin(a), hh + .3 * r.uniform(-1, 1) * (j > 0)))
    for j in range(4):
        for i in range(N): f.append((N * j + i, N * (j + 1) + i, N * (j + 1) + (i + 1) % N, N * j + (i + 1) % N))
    L.append(mesh("rock", v, f, rock)); wh, br, rf = Mat("#f4efe6", rough=.8), Mat("#5a3a26", rough=.8), Mat("#b8452a", rough=.7)
    L += [lathe([(.72, .2), (.45, 2.2)], wh, (.2, .3, 0), n=8, smooth=False), lathe([(.62, 2.15), (0, 2.95)], rf, (.2, .3, 0), n=8, smooth=False), rod((.2, .3, 2.25), (.2, -.55, 2.3), .06, br, 8)]
    for i in range(4):
        a = .35 + i * pi / 2; u, w = Vector((cos(a), 0, sin(a))), Vector((-sin(a), 0, cos(a))); o = Vector((.2, -.5, 2.3)); p = [o + u * .25, o + u * 1.85, o + u * 1.85 + w * .42, o + u * .45 + w * .42]; L.append(mesh("sail", p, [(0, 1, 2, 3)], Mat("#fffaf0", rough=.8))); L.append(rod(o, o + u * 1.9, .035, br, 6))
    for x, y, k in ((-1.7, -.4, .8), (-1.2, .6, 1.), (1.7, -.5, .7), (1.5, .8, .9), (-.9, -1.2, .55)): L += [rod((x, y, .1), (x, y, .5 * k + .1), .07, br, 6), lathe([(.42 * k, .4 * k + .1), (.0, 1.5 * k + .1)], Mat("#3f7434", rough=.9), (x, y, 0), n=7, smooth=False)]
    group(L, c, (.1, -.03, .3), 1.05)


def station():
    look(focus=None); sky("#000004", "#02030a", .2); lamp("SUN", (-9, -7, 5), 5, "#fff4e2", .01, (0, 0, 0))
    m = Mat("#16406e", rough=.45); n = m.noise(2.2, 12, stretch=(1, 1, 2.4)); q = m.ramp([(.42, rgb("#0f3566")), (.52, rgb("#2f7fb8")), (.6, rgb("#e8f2fa"))]); m.t.links.new(n.outputs[0], q.inputs[0]); m.t.links.new(q.outputs[0], m.b.inputs["Base Color"])
    p = ball(0, 0, 0, 1, m, 128); p.scale = (15, 15, 15); p.location = (-3, 12, -17.6); h = ball(0, 0, 0, 1, Mat("#000000"), 96); h.scale = (15.35, 15.35, 15.35); h.location = p.location
    g = bpy.data.materials.new("air"); g.use_nodes = True; t = g.node_tree; t.nodes.clear(); o, e, tr, mx, lw = (t.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeEmission", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader", "ShaderNodeLayerWeight")); e.inputs[0].default_value = rgb("#5fb4ff"); e.inputs[1].default_value = 1.4; lw.inputs[0].default_value = .25
    pw = t.nodes.new("ShaderNodeMath"); pw.operation = "MULTIPLY"; pw.inputs[1].default_value = .35; t.links.new(lw.outputs[1], pw.inputs[0]); t.links.new(pw.outputs[0], mx.inputs[0]); t.links.new(tr.outputs[0], mx.inputs[1]); t.links.new(e.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], o.inputs[0]); h.data.materials[0] = g
    w, d, lt = Mat("#d8dde2", .4, .4), Mat("#3a4048", .6, .4), Mat("#000000", glow="#ffd890", power=9)
    L = [ring(2.75, .3, w, n=64), band(2.35, .7, .12, d), lathe([(0, -1.0), (.55, -.95), (.62, .6), (.3, 1.0), (0, 1.1)], w)]
    L += [rod((.5 * cos(a), .5 * sin(a), 0), (2.6 * cos(a), 2.6 * sin(a), 0), .12, d, 12) for a in (0, pi / 2, pi, 1.5 * pi)] + [ball(2.98 * cos(a), 2.98 * sin(a), .14, .055, lt, 8) for a in [2 * pi * i / 36 for i in range(36)]]
    L += [cube(-1.0 + s * 2.1, -.03, -1.65, 1.0 + s * 2.1, .03, -.95, Mat("#1b2f78", .5, .25)) for s in (-.75, .75)] + [rod((-2.6, 0, -1.3), (2.6, 0, -1.3), .05, w, 8), rod((0, 0, -1), (0, 0, -1.6), .14, d, 10)]
    group(L, (3.9, 0, 1.0), (.95, .38, .3), .95)
    s = [lathe([(0, 0), (.16, .12), (.2, .7), (.05, 1.15), (0, 1.2)], w, n=16), lathe([(.17, -.12), (.12, 0)], d, n=12), ball(0, 0, -.14, .1, Mat("#000000", glow="#7fc8ff", power=20), 12)]; group(s, (-.6, -1, .3), (0, 1.15, 0), .9)


def balloons():
    look(z=.6, to=.4); sky("#ffd9b8", "#6f8fc8", 1., "#fff0e0", .45, 1.4); lamp("SUN", (-9, -5, 3), 4.5, "#ffc890", .05, (0, 0, 0))
    h = waves(6, 6, .05); land(-60, 60, 2, 110, 260, lambda X, Y: -4.4 + .8 * h(X, Y) - .0004 * Y * Y, Mat("#fff2e6", rough=1))
    def bal(at, k, a, b):
        n = 16; p = [(1.9 * (sin(t) ** .9) * (1 if t < 1.7 else 1 - .22 * ((t - 1.7) / .95) ** 1.5), 1.9 * cos(t) * (1 if t < 1.57 else 1.35)) for t in [.02 + 2.63 * i / 24 for i in range(25)]]
        o = lathe(p[::-1], Mat(a, rough=.65), n=n * 4); o.data.materials.append(Mat(b, rough=.65).m)
        for q in o.data.polygons: q.material_index = (q.index % (n * 4)) // 4 % 2
        z = p[-1][1]; r = p[-1][0]; L = [o, cube(-.36, -.36, z - 1.35, .36, .36, z - .8, Mat("#6a4426", rough=.8), .05)] + [rod((sx * r * .8, sy * r * .8, z), (sx * .33, sy * .33, z - .8), .018, Mat("#3a2a1c"), 5) for sx in (-.7, .7) for sy in (-.7, .7)]
        group(L, at, (.0, .05, .3), k)
    bal((4.5, 0, 1.0), 1.12, "#d8391f", "#fbf0dc"); bal((-1.2, 14, 2.6), 1.2, "#1f3f86", "#f2c14a"); bal((-9.5, 30, .6), 1.4, "#e88a2a", "#fbf0dc")


def submarine():
    look(focus=None); sky("#021019", "#0a5a6e", .7); fog(.03, "#3fb8c8", (60, 50, 30), (0, 8, 0), .5); lamp("AREA", (0, 4, 14), 5000, "#7fe8f0", 9, (0, 0, 0)); lamp("AREA", (4, -10, 6), 1300, "#fff4d8", 4, (3, 0, 0))
    h = waves(4, 6, .06, True); land(-30, 30, -4, 40, 200, lambda X, Y: -4.3 + .9 * h(X, Y) + .03 * np.maximum(0, Y - 6) ** 1.3, Mat("#0c2c33", rough=.95, bump=.1, scale=2))
    y, d, gl = Mat("#f0b01c", rough=.3, coat=.6), Mat("#20262a", .5, .4), Mat("#000000", glow="#fff0b8", power=12)
    p = [(1.15 * math.sqrt(max(0, 1 - abs(t) ** 2.6)), 2.9 * t) for t in [k / 24 - 1 for k in range(49)]]
    L = [lathe(p, y, turn=(0, pi / 2, 0)), band(1.2, .16, .1, d, (.9, 0, 0), (0, pi / 2, 0)), band(1.17, .16, .1, d, (-.9, 0, 0), (0, pi / 2, 0)), cube(-.7, -.35, .9, .55, .35, 1.75, y, .2), rod((.1, 0, 1.7), (.1, 0, 2.4), .07, d), rod((.1, 0, 2.4), (-.3, 0, 2.4), .07, d)]
    for x in (-1.5, -.45, .6): L += [ring(.32, .07, d, (x, -1.08, .12), (pi / 2, 0, 0), 32), ball(x, -.98, .12, .27, gl, 20)]
    L += [mesh("fin", [(2.2, 0, 0), (3.3, 0, 1.0), (3.3, 0, -1.0)], [(0, 1, 2)], d)] + [mesh("pr", [(3.2, 0, 0), (3.25, .1 + .6 * cos(a), .6 * sin(a)), (3.3, .6 * cos(a + .5), .6 * sin(a + .5))], [(0, 1, 2)], Mat(**BRASS)) for a in (0, 2.1, 4.2)]
    g = group(L, (3.9, 0, .5), (0, .1, .2), .95); ball(1.15, -.55, .05, .2, gl, 16); lamp("SPOT", (1.0, -.6, 0), 9000, "#fff2c0", .1, (-9, -3, -3), spot=.42)
    r = random.Random(2); b = Mat("#ffffff", rough=0, glass=1, ior=1.1)
    for i in range(14): ball(7.2 + r.uniform(-.4, .5), 0, -.2 + i * .3, r.uniform(.04, .13), b, 10)


def cat():
    look(); sky("#0a1230", "#1f2f6b", .8); lamp("AREA", (3, 9, 6), 1400, "#cfdcff", 3, (4, 0, 0))
    k = Mat("#07080d", rough=.7); sill = Mat("#0b0d16", rough=.6); cube(-9, -1.5, -2.35, 9, 1.5, -1.8, sill)
    L = [ball(0, 0, 0, 1, k), ball(0, 0, 1.75, .8, k)]; L[0].scale = (1.28, .95, 1.75); L[0].location = (0, 0, -.1); L[1].scale = (1.05, .95, .92)
    nk = ball(0, 0, 1.0, .8, k); nk.scale = (.95, .8, 1.0); L.append(nk)
    for s in (-1, 1): L.append(mesh("ear", [(s * .78, 0, 2.0), (s * .16, 0, 2.42), (s * .66, 0, 3.05), (s * .45, .3, 2.1)], [(0, 1, 2), (1, 3, 2), (3, 0, 2)], k)); q = ball(s * .85, 0, -1.25, .75, k); q.scale = (.95, 1, .75); L.append(q)
    group(L, (4.6, 0, -.05), (0, 0, 0), .95)
    p = [Vector((4.6 + .95 * sin(t * 1.25) * t * .9, -1.75, -1.75 - 1.6 * t + (.42 * max(0, t - .75) ** 2 * 6))) for t in [i / 24 for i in range(25)]]
    for i, (a, b) in enumerate(zip(p, p[1:])): rod(a, b, .17 - .003 * i, k, 12); ball(*b, .168 - .003 * i, k, 12)


def keyboard():
    camera((0, -15, 12.5), (0, .3, .1), 50, (0, 0, 0), 1.6); studio(.9, "#ffffff", "#0b0f16", "#4a5a72"); cube(-60, -60, -1.5, 60, 60, -1.3, Mat("#0d1118", rough=.35)); card("#ff7a3a", 4, (-10, 6, 5), (4, 6))
    al, a, b, r = Mat("#9aa3ad", 1, .3), Mat("#e9ecef", rough=.55), Mat("#39424f", rough=.55), Mat("#ff5a1e", rough=.5, glow="#ff4a10", power=3)
    u = .62; L = [cube(-6.1, -2.35, -.6, 5.6, 2.45, -.1, al, .2)]
    rows = [(2.0, [1, .0, 1, 1, 1, 1, -.4, 1, 1, 1, 1, -.4, 1, 1, 1, 1]), (1.2, [1] * 13 + [2]), (.58, [1.5] + [1] * 12 + [1.5]), (-.04, [1.75] + [1] * 11 + [2.25]), (-.66, [2.25] + [1] * 10 + [2.75]), (-1.28, [1.25, 1.25, 1.25, 6.25, 1.25, 1.25, 1.25, 1.25])]
    down = {(3, 2), (2, 5)}
    for j, (y, ws) in enumerate(rows):
        x = -5.75
        for i, w in enumerate(ws):
            if w <= 0: x += abs(w) * u or .3; continue
            hot = (j, i) in down; z = -.2 if hot else 0; m = r if hot else b if (w > 1 and w < 5) or j == 0 and i else a
            L.append(cube(x + .03, y - .28, z - .1, x + w * u - .03, y + .28, z + .28, m, .07)); x += w * u
    for y, n in ((1.2, 3), (.58, 3), (-1.28, 3), (-.66, 1)):
        for i in range(n): q = 3.45 + (i + (n == 1)) * u; L.append(cube(q + .03, y - .28, -.1, q + u - .03, y + .28, .28, b, .07))
    L.append(cube(3.45, 1.72, -.1, 5.3, 2.3, .06, Mat("#05070a", rough=.1, glow="#2ad0ff", power=.6), .03))
    group(L, (.2, .7, .5), (.12, .05, .1), .8); sc.camera.data.shift_y = .085


def globe():
    look(focus=None); studio(.7, "#eaf4ff", "#0a1020", "#33486a"); card("#ffffff", 7, (-5, -8, 7), (2, 4), (4, 0, 0)); card("#7fb4ff", 3, (11, -4, 2), (2, 7), (4, 0, 0))
    ball(4.1, 0, .55, 2.75, Mat("#ffffff", rough=0, glass=1, ior=1.06), 96); wd = Mat("#3a2016", rough=.35, coat=.6); lathe([(0, -3.9), (2.5, -3.9), (2.45, -3.4), (2.0, -2.6), (1.75, -1.75), (0, -1.75)], wd, (4.1, 0, 0)); band(2.12, .16, .15, Mat(**BRASS), (4.1, 0, -2.55))
    sn = Mat("#f2f7ff", rough=.9); lathe([(0, -1.2), (.9, -1.25), (1.7, -1.45), (2.0, -1.75)], sn, (4.1, 0, 0))
    w, rf, lit, g = Mat("#a8623c", rough=.8), Mat("#eef4ff", rough=.9), Mat("#000000", glow="#ffc060", power=7), Mat("#24523c", rough=.9)
    L = [cube(-.6, -.5, 0, .6, .5, .75, w), mesh("roof", [(-.78, -.68, .7), (.78, -.68, .7), (.78, .68, .7), (-.78, .68, .7), (-.78, 0, 1.45), (.78, 0, 1.45)], [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5)], rf), cube(.25, -.1, 1.0, .45, .1, 1.6, w), cube(-.42, -.52, .25, -.12, -.49, .55, lit), cube(.12, -.52, .25, .42, -.49, .55, lit)]
    group(L, (3.75, -.2, -1.35), (0, 0, .35), 1.15); lamp("POINT", (3.6, -1.4, -.8), 14, "#ffb050", .2)
    for x, y, k in ((5.35, .1, 1.), (2.75, .7, .8), (5.0, -.9, .6)):
        for i in range(3): lathe([(.62 * k * (1 - .25 * i), (.2 + .5 * i) * k), (0, (1.0 + .5 * i) * k)], g, (x, y, -1.4), n=9, smooth=False)
    r = random.Random(7)
    for _ in range(90):
        q = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized() * 2.5 * r.random() ** .4
        if q.z > -1.4: ball(4.1 + q.x, q.y, .55 + q.z, r.uniform(.03, .06), Mat("#ffffff", rough=.6, glow="#ffffff", power=.5), 8)


SEE = {"crane", "boat", "fan", "koi", "furin", "bearing", "marker", "cat", "chrome"}  # these stand before a drawn ground
ALL = "crane boat fan lanterns koi furin top bearing city marker gyro orrery ice chrome hourglass cubes tourbillon cradle gauge lighthouse island station balloons submarine cat keyboard globe".split()
for name in ONLY or ALL:
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; rnd = random.Random(4)
    globals()[name]()
    sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = os.environ.get("GPU", "HIP"); pr.get_devices()
    for d in pr.devices: d.use = d.type != "CPU" and "Graphics" not in d.name
    cy = sc.cycles; cy.device, cy.samples, cy.use_denoising, cy.max_bounces, cy.volume_bounces, cy.transparent_max_bounces, cy.sample_clamp_indirect = "GPU", int(os.environ.get("SAMPLES", 160)), True, 12, 1, 16, 6
    cy.transmission_bounces = 12
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1280, 688, 100
    sc.render.film_transparent = name in SEE
    sc.view_settings.view_transform = "Standard" if name in ("crane", "boat", "fan", "koi", "furin", "cat") else "AgX"; sc.view_settings.look = "None" if sc.view_settings.view_transform == "Standard" else "AgX - Medium High Contrast"
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode, sc.render.filepath = "PNG", "RGBA", os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True); print("DONE", name, flush=True)
