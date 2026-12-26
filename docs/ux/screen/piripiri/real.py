# SPDX-License-Identifier: GPL-3.0-or-later
"""Piri Piri with real proportions and real fur, for Blender.
    blender -b --factory-startup -P real.py -- OUT.png [key=value ...]      size=640 samples=64 cpu=1 hair=1.0 view=scene|head time=0 blink=0
Lengths: 1 is half the width of the head. x to the right, y up, z towards us; the head's origin lies between the eyes. Measured from photographs."""
import math
import os
import sys

import bpy
import numpy as np
import openvdb as vdb

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = ARGS[0]
OPT = dict(size="640", samples="64", cpu="", hair="1.0", view="scene", time="0", blink="0", pose="", frames="", mood="evening", tone="#cf1f45")
OPT.update(a.split("=", 1) for a in ARGS[1:])
RNG = np.random.default_rng(7)
f32 = np.float32


# ---------------------------------------------------------------- shapes: distances to a surface, on a grid of points
def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * .25


def egg(p, c, r):
    x, y, z = ((p[i] - c[i]) / r[i] for i in range(3))
    k0 = np.sqrt(x * x + y * y + z * z)
    k1 = np.sqrt((x / r[0]) ** 2 + (y / r[1]) ** 2 + (z / r[2]) ** 2) + 1e-6
    return k0 * (k0 - 1) / k1


def cone(p, a, b, r1, r2):
    a, b = np.array(a, f32), np.array(b, f32)
    d = b - a
    t = np.clip(sum((p[i] - a[i]) * d[i] for i in range(3)) / float(d @ d), 0, 1)
    return np.sqrt(sum((p[i] - a[i] - d[i] * t) ** 2 for i in range(3))) - (r1 + (r2 - r1) * t)


def unit(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


EYE = np.array([.440, 0, .175])
EYE_R = .245
LOOK = [0., 0.]


def eye_axes(s):
    f = unit([s * .13, .02, 1])                    # where it looks
    u = unit(np.array([s * 1., .20, 0]) - f * (np.array([s * 1., .20, 0]) @ f))   # from the inner to the outer corner: a little upwards
    return u, np.cross(f, u) * s, f


def almond(p, s, close=0.):
    """Below 0 inside the opening of the eyelids."""
    c = EYE * [s, 1, 1]
    u, v, f = eye_axes(s)
    q = [p[i] - c[i] for i in range(3)]
    a, b, d = (sum(q[i] * ax[i] for i in range(3)) for ax in (u, v, f))
    e = np.maximum(0, 1 - (a / .205) ** 2)
    up, low = .140 * (1 - close) * e ** .60, .165 * e ** .62
    mid = -.05 * close
    return np.where(b > mid, b - mid - up, -(b - mid) - low * (1 - .75 * close)) + np.maximum(0, np.abs(a) - .200), d


EARS = {s: dict(base=np.array([s * .62, .52, -.34]), axis=unit([s * .42, 1, -.06]), front=unit([s * .50, .02, 1]), long=.94, wide=.43) for s in (-1, 1)}


def ear_local(p, s, flick=0.):
    e = EARS[s]
    a = unit(e["axis"] + np.array([s * .5, -.1, -.2]) * flick)
    f = unit(e["front"] - a * (e["front"] @ a))
    x = np.cross(a, f)
    q = [p[i] - e["base"][i] for i in range(3)]
    return [sum(q[i] * ax[i] for i in range(3)) for ax in (x, a, f)] + [(x, a, f)]


def ear_width(t, wide):
    return wide * np.where(t < 0, 1 - .3 * t, np.maximum(0, 1 - np.clip(t, 0, 1) ** 1.35) ** .80) + .012


def ear(p, s):
    x, y, z, _ = ear_local(p, s)
    e = EARS[s]
    t = y / e["long"]
    w = ear_width(t, e["wide"])
    z = z + .10 * np.clip(t, 0, 1) ** 2 + .35 * x * x                        # the shell bends back at its edges
    outer = (np.sqrt((x / w) ** 2 + (z / (.62 * w)) ** 2) - 1) * .62 * w
    outer = np.maximum(outer, np.maximum(y - e["long"], -.45 - y))
    wi = w - .045
    inner = (np.sqrt((x / wi) ** 2 + ((z - .13) / (.66 * w)) ** 2) - 1) * .62 * w
    return np.maximum(outer, -np.maximum(inner, -.02 - y))


def head_shape(p, close=0.):
    d = egg(p, (0, .08, -.44), (.90, .80, .92))
    for c, r, k in (((-.40, -.26, -.12), (.42, .42, .50), .3), ((.40, -.26, -.12), (.42, .42, .50), .3), ((0, -.62, -.10), (.44, .34, .52), .3),
                    ((-.34, .27, .08), (.34, .24, .30), .2), ((.34, .27, .08), (.34, .24, .30), .2),
                    ((-.140, -.70, .47), (.185, .145, .200), .14), ((.140, -.70, .47), (.185, .145, .200), .14), ((0, -.885, .37), (.165, .10, .17), .10)):
        d = smin(d, egg(p, c, r), k)
    d = smin(d, cone(p, (0, .22, .20), (0, -.50, .52), .27, .165), .22)
    for s in (-1, 1):
        d = smin(d, ear(p, s), .12)
        c = EYE * [s, 1, 1]
        d = smin(d, np.sqrt(sum((p[i] - c[i]) ** 2 for i in range(3))) - EYE_R - .034, .10)
    for s in (-1, 1):
        a, depth = almond(p, s, close)
        d = np.maximum(d, -np.maximum(a, .02 - depth))
    x = np.abs(p[0])                                                          # the mouth: a cut along two arcs, and the line up to the nose
    d = np.maximum(d, -np.maximum(np.maximum(np.abs(p[1] - mouth_y(x)) - .013, x - .235), .36 - p[2]))
    return np.maximum(d, -np.maximum(np.maximum(x - .010, np.abs(p[1] + .70) - .09), .50 - p[2]))


def mouth_y(x):
    return -.785 - .055 * np.sin(np.clip(x / .17, 0, 1.5) * math.pi) - .10 * np.maximum(0, x - .17)


def nose_shape(p):
    d = egg(p, (0, -.545, .680), (.118, .064, .080))
    d = smin(d, egg(p, (0, -.61, .682), (.045, .075, .062)), .08)
    for s in (-1, 1):
        d = smin(d, egg(p, (s * .070, -.566, .668), (.052, .050, .066)), .05)
        d = np.maximum(d, -egg(p, (s * .066, -.588, .742), (.027, .018, .06)))
    return d


def body_shape(p):
    d = egg(p, (.02, -1.62, -.62), (1.10, 1.00, .92))                           # chest
    d = smin(d, cone(p, (0, -.75, -.60), (0, -1.2, -.65), .70, .92), .4)        # neck
    d = smin(d, egg(p, (.10, -1.50, -2.0), (1.32, 1.08, 1.7)), .6)
    d = smin(d, egg(p, (.12, -1.55, -3.1), (1.34, 1.02, 1.1)), .6)
    for s in (-1, 1):
        d = smin(d, egg(p, (.1 + s * 1.05, -1.88, -2.5), (.50, .70, .95)), .3)  # haunches
        d = smin(d, egg(p, (.1 + s * 1.18, -2.42, -1.75), (.27, .17, .50)), .15)
        d = smin(d, egg(p, (s * .88, -1.75, -.85), (.42, .72, .55)), .35)       # shoulders
        d = smin(d, cone(p, (s * .40, -1.75, -.10), (s * .37, -2.28, .30), .32, .215), .30)
        d = smin(d, egg(p, (s * .37, -2.38, .44), (.245, .165, .30)), .10)
        for i in range(4):
            d = smin(d, egg(p, (s * .37 + (i - 1.5) * .112, -2.40 - .012 * abs(i - 1.5), .67 - .05 * abs(i - 1.5) ** 1.5), (.071, .112, .110)), .035)
    return np.maximum(d, -2.54 - p[1])


def surface(shape, lo, hi, voxel):
    """-> vertices, faces (four corners each), normals"""
    n = [int(math.ceil((b - a) / voxel)) for a, b in zip(lo, hi)]
    out = np.empty(n, f32)
    x, y = (np.arange(k, dtype=f32) * voxel + a for k, a in zip(n[:2], lo[:2]))
    for i in range(0, n[2], 32):
        z = np.arange(i, min(n[2], i + 32), dtype=f32) * voxel + lo[2]
        out[:, :, i:i + 32] = shape(np.meshgrid(x, y, z, indexing="ij"))
    g = vdb.FloatGrid(1.)
    g.copyFromArray(np.clip(out / voxel, -6, 6))
    v, q = g.convertToQuads(0.)
    v, q = np.array(v, float) * voxel + np.array(lo), np.array(q, np.int64)[:, ::-1]
    nf = np.cross(v[q[:, 2]] - v[q[:, 0]], v[q[:, 3]] - v[q[:, 1]])
    nv = np.zeros_like(v)
    for k in range(4):
        np.add.at(nv, q[:, k], nf)
    nv /= np.linalg.norm(nv, axis=1, keepdims=True) + 1e-12
    mid = v + nv * voxel                                                      # which way is out?
    if np.mean(shape([mid[:4000, i].astype(f32) for i in range(3)]) > 0) < .5:
        nv, q = -nv, q[:, ::-1]
    return v, q, nv


# ---------------------------------------------------------------- the coat
def lattice(p, seed=0):
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    s = 0
    for k in range(8):
        c = [k & 1, k >> 1 & 1, k >> 2 & 1]
        h = ((i[:, 0] + c[0]) * 374761393 + (i[:, 1] + c[1]) * 668265263 + (i[:, 2] + c[2]) * 1274126177 + seed * 7919) & 0xFFFFFFFF
        h = ((h ^ h >> 13) * 1103515245) & 0xFFFFFFFF
        w = 1
        for a in range(3):
            w = w * (f[:, a] if c[a] else 1 - f[:, a])
        s = s + w * ((h ^ h >> 16) & 0xFFFF) / 65535.
    return s


def srgb(c):
    c = np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c < .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


WHITE, ORANGE, DARK, PALE, SKIN = (srgb(c) for c in ("#fbf4ec", "#dd9049", "#91522a", "#eec39a", "#e6aa9c"))
step = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1)


def mix(a, b, t):
    t = np.asarray(t, float)
    return a + (b - a) * (t[:, None] if t.ndim else t)


def head_coat(p):
    n = lattice(p * 7) - .5
    x, y = p[:, 0] + .07 * n, p[:, 1] + .10 * (lattice(p * 9, 3) - .5)
    ys = np.array([-1.5, -.52, -.42, -.30, -.15, 0, .20, .42, .56, .66, 2])
    left = np.interp(y, ys, [-2, -1.3, -.74, -.50, -.27, -.15, -.03, .05, .09, .14, .14])
    right = np.interp(y, ys, [2, 1.3, .98, .86, .60, .40, .31, .23, .19, .14, .14])
    w = np.minimum(step(x, left - .03, left + .03), 1 - step(x, right - .03, right + .03))
    w = np.maximum(w * step(p[:, 2], -.75, -.55), 1 - step(y, -.62, -.50))
    streak = step(np.sin(p[:, 0] * 40 + 6 * lattice(p * 4, 5)), -.3, .5)
    m = step(y, .10, .25) * (1 - step(np.abs(x + .15), .14, .27)) * (.45 + .55 * streak)       # the darker mark over the left eye
    m = np.maximum(m, .45 * step(np.abs(p[:, 0]), .55, .75) * (.5 + .5 * np.sin(p[:, 1] * 26 + 6 * lattice(p * 3, 6))))
    o = mix(mix(ORANGE, DARK, .95 * m), PALE, .35 * step(lattice(p * 5, 8), .45, .9))
    return mix(o, WHITE, w)


def body_coat(p):
    n = lattice(p * 4.5, 11) - .5
    x, y, z = p[:, 0], p[:, 1] + .22 * n, p[:, 2] + .40 * n
    edge = -.98 - .25 * step(y, -1.2, -2.0)
    o = (1 - step(z, edge - .05, edge + .05)) * step(y, -2.16, -2.02)
    stripe = (1 - step(np.abs(z + 1.55 + .25 * (y + 1.6)), .05, .11)) * (1 - step(y, -1.35, -1.2))   # white behind the shoulder
    o = o * (1 - stripe)
    band = .5 + .5 * np.sin(p[:, 2] * 7 + 3 * lattice(p * 2.2, 13))
    c = mix(mix(ORANGE, DARK, .40 * band * step(lattice(p * 3, 14), .3, .7)), PALE, .3 * step(lattice(p * 5, 15), .5, .9))
    return mix(np.broadcast_to(WHITE, p.shape), c, o)


def roots(v, q, nv, n, keep=None):
    """n places on a surface -> place, normal"""
    t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    a, b, c = (v[t[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if keep is not None:
        area = area * keep((a + b + c) / 3)
    k = np.searchsorted(np.cumsum(area) / area.sum(), RNG.random(n))
    k = np.minimum(k, len(t) - 1)
    r1, r2 = np.sqrt(RNG.random(n)), RNG.random(n)
    w = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)[:, :, None]
    normal = (nv[t[k]] * w).sum(1)
    return (v[t[k]] * w).sum(1), normal / np.linalg.norm(normal, axis=1, keepdims=True)


def comb(p, n, flow, long, lift, clump=.45, cell=.09, bend=.35, points=5):
    """Hairs: they start along the normal, lie down along the flow, and stick together in tufts. -> points (hair, point, 3)"""
    flow = flow - n * (flow * n).sum(1, keepdims=True)
    flow /= np.linalg.norm(flow, axis=1, keepdims=True) + 1e-9
    lift = np.broadcast_to(lift, len(p))
    d = flow + n * lift[:, None] + RNG.normal(0, .10, p.shape)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    long = np.broadcast_to(long, len(p)) * RNG.uniform(.72, 1.12, len(p))
    key = np.floor(p / cell + .35 * RNG.normal(size=p.shape)).astype(np.int64)
    key = key[:, 0] * 73856093 ^ key[:, 1] * 19349663 ^ key[:, 2] * 83492791
    _, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    tip = p + d * long[:, None]
    mid = np.stack([np.bincount(inv, tip[:, i]) for i in range(3)], 1) / cnt[:, None]
    out = np.empty((len(p), points, 3))
    for i in range(points):
        s = i / (points - 1)
        q = p + (d * s + (flow - d) * bend * s * s) * long[:, None]
        out[:, i] = q + (mid[inv] - tip) * (clump * s ** 1.6)
    return out


# ---------------------------------------------------------------- into Blender (its z is up, its y goes away from us)
def there(p):
    p = np.asarray(p, float)
    return np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1)


def mesh(name, v, q, colour, material):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v)); me.vertices.foreach_set("co", there(v).astype(f32).ravel())
    k = q.shape[1]
    me.loops.add(q.size); me.loops.foreach_set("vertex_index", q.ravel().astype(np.int32))
    me.polygons.add(len(q)); me.polygons.foreach_set("loop_start", np.arange(0, q.size, k, dtype=np.int32))
    me.update(calc_edges=True)
    a = me.attributes.new("col", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.concatenate([np.broadcast_to(colour, v.shape), np.ones((len(v), 1))], 1).astype(f32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(q), bool))
    o = bpy.data.objects.new(name, me); me.materials.append(material)
    REST[o.name] = v
    bpy.context.scene.collection.objects.link(o)
    return o


def hairs(name, pts, colour, thick, material):
    n, k = pts.shape[:2]
    c = bpy.data.hair_curves.new(name)
    c.add_curves([k] * n)
    c.position_data.foreach_set("vector", there(pts).astype(f32).ravel())
    r = c.attributes.get("radius") or c.attributes.new("radius", "FLOAT", "POINT")
    s = np.linspace(0, 1, k)
    r.data.foreach_set("value", (np.broadcast_to(thick, n)[:, None] * (1 - .85 * s ** 1.5)[None]).astype(f32).ravel())
    a = c.attributes.new("col", "FLOAT_COLOR", "CURVE")
    a.data.foreach_set("color", np.concatenate([colour, np.ones((n, 1))], 1).astype(f32).ravel())
    c.materials.append(material)
    o = bpy.data.objects.new(name, c)
    REST[o.name] = pts
    bpy.context.scene.collection.objects.link(o)
    return o


REST = {}


def put(o, p):
    """New places for the points of an object."""
    p = there(p).astype(f32).ravel()
    if o.type == "MESH":
        o.data.vertices.foreach_set("co", p); o.data.update()
    else:
        o.data.position_data.foreach_set("vector", p)
    o.data.update_tag()


def keys(t, k):
    """From one key to the next, quick in the middle, calm at the ends."""
    for (t0, a), (t1, b) in zip(k, k[1:]):
        if t0 <= t < t1:
            u = (t - t0) / (t1 - t0)
            return a + (b - a) * u * u * (3 - 2 * u)
    return k[0][1] if t < k[0][0] else k[-1][1]


def spin(p, at, axis, a):
    axis, q = unit(axis), p - at
    return at + q * np.cos(a)[..., None] + np.cross(axis, q) * np.sin(a)[..., None] + axis * (q @ axis)[..., None] * (1 - np.cos(a))[..., None]


LOOP = 16


def act(t):
    """Sixteen seconds of a calm cat, then from the start again: it looks at us, at the clock, blinks slowly, follows a heart upwards, tilts its head.
    -> head turn, nod, tilt; eyes; lids; ears"""
    turn = keys(t, [(0, -4), (2.3, -4), (2.55, -2.5), (3.15, -29), (3.5, -26), (4.7, -26), (5.35, -2), (5.8, -4), (8.9, -4), (9.1, -5.5), (9.9, 17), (10.3, 15), (11.6, 11), (12.3, -5.5), (12.7, -4), (16, -4)])
    nod = keys(t, [(0, 2), (2.3, 2), (2.8, 5), (3.3, 0), (4.7, 0), (5.1, 4), (5.6, 1.4), (6.6, 4), (8, 2), (8.9, 2), (9.2, 5), (10.0, -3), (11.6, -12), (12.35, 4.5), (12.9, 2), (16, 2)]) + .5 * math.sin(2 * math.pi * t / 4)
    tilt = keys(t, [(0, 5), (2.4, 5), (3.3, -1), (3.9, -1), (4.4, 1), (4.8, 1), (5.7, 6), (8, 5), (9.0, 5), (10, 0), (11.6, 1), (12.5, 5), (13.0, 5), (13.15, 6), (13.7, -9.5), (14.0, -8), (15.0, -8), (15.7, 5.8), (16, 5)])
    eyes = keys(t, [(0, 0), (2.2, 0), (2.36, -.30), (2.75, -.22), (3.3, 0), (4.55, 0), (4.7, .26), (5.1, .15), (5.5, 0), (8.8, 0), (8.95, .30), (9.5, .18), (10.2, .04), (11.7, 0), (11.85, -.22), (12.5, 0), (16, 0)])
    lid = max(keys(t, [(c - .10, 0), (c, 1), (c + .05, 1), (c + .24, 0)]) for c in (1.2, 2.52, 4.75, 8.95, 11.9, 13.35)) + max(keys(t, [(a, 0), (a + .5, .86), (a + .85, .86), (a + 1.5, 0)]) for a in (6.1, 14.0))
    ear = [keys(t, [(3.7, 0), (3.78, 1), (3.88, -.25), (3.98, .7), (4.15, -.1), (4.3, 0)]) + .35 * keys(t, [(2.3, 0), (2.6, 1), (3.3, 0)]) + keys(t, [(13.2, 0), (13.28, .8), (13.4, -.2), (13.55, 0)]),
           keys(t, [(.5, 0), (.58, 1), (.70, -.2), (.86, 0)]) + .35 * keys(t, [(4.6, 0), (4.9, 1), (5.5, 0)]) + keys(t, [(7.6, 0), (7.68, .9), (7.8, -.2), (7.9, .5), (8.05, 0)])]
    return (turn, nod, tilt), eyes, lid, ear


def flicked(p, ear):
    for s, a in zip((-1, 1), ear):
        if abs(a) > 1e-3:
            e = EARS[s]
            k = step((p - e["base"]) @ e["axis"], .05, .5) * step(s * p[..., 0], .15, .35)
            p = spin(p, e["base"], e["axis"], s * a * .42 * k)
            p = spin(p, e["base"], e["front"], -s * a * .22 * k)
    return p


def breathed(p, t):
    c, b = np.array([.05, -2.3, -1.2]), math.sin(2 * math.pi * t / 4)
    k = step(p[..., 1], -2.45, -1.7)[..., None] * np.array([.014, .016, .012])
    return c + (p - c) * (1 + b * k)


def lids_(skin, fur, density):
    """Upper eyelids: pieces of a ball with short fur that roll down over the eye."""
    out = []
    for s in (-1, 1):
        u_, v_, f_ = eye_axes(s)
        c, rr = EYE * [s, 1, 1], EYE_R + .014

        def ball(a, b):                                                       # a round the corner-to-corner axis from the edge of the lid up, b along it
            return c + rr * (np.cos(b)[:, None] * (np.cos(a)[:, None] * f_ + np.sin(a)[:, None] * v_) + np.sin(b)[:, None] * u_)
        A, B = np.meshgrid(np.linspace(0, 1.9, 26), np.linspace(-1.25, 1.25, 40), indexing="ij")
        i, j = np.meshgrid(np.arange(25), np.arange(39), indexing="ij")
        q = np.stack([i * 40 + j, i * 40 + j + 1, (i + 1) * 40 + j + 1, (i + 1) * 40 + j], -1).reshape(-1, 4)
        v = ball(A.ravel(), B.ravel())
        col = mix(head_coat(v) * .75, srgb("#4a2a24"), 1 - step(A.ravel(), .10, .20))
        out.append((mesh("lid", v, q, col, skin), c, u_))
        n = int(5200 * density)
        g = np.random.default_rng(5)
        a, b = g.uniform(.15, 1.9, n), g.uniform(-1.2, 1.2, n)
        p = ball(a, b); nn = (p - c) / rr
        out.append((hairs("lid fur", comb(p, nn, np.broadcast_to(v_ + .4 * s * u_ * s, p.shape), .05, .25, .3, .05), vary(head_coat(p), .12), .0036, fur), c, u_))
    return out


def material(name, kind="skin", **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True
    t = m.node_tree; b = t.nodes["Principled BSDF"]
    a = t.nodes.new("ShaderNodeAttribute"); a.attribute_name = "col"
    if kind == "hair":
        h = t.nodes.new("ShaderNodeBsdfHairPrincipled"); h.parametrization = "COLOR"
        h.inputs["Roughness"].default_value, h.inputs["Radial Roughness"].default_value = .42, .55
        h.inputs["Random Roughness"].default_value = .2
        t.links.new(a.outputs["Color"], h.inputs["Color"])
        t.links.new(h.outputs[0], t.nodes["Material Output"].inputs["Surface"])
        return m
    t.links.new(a.outputs["Color"], b.inputs["Base Color"])
    for k, v in kw.items():
        b.inputs[k].default_value = v
    return m


def vary(c, amount=.16):
    return np.clip(c * RNG.normal(1, amount, (len(c), 1)).clip(.5, 1.5), 0, 1)


def head(skin, fur, wet, eye_m, density, close):
    v, q, nv = surface(lambda p: head_shape(p, close), (-1.25, -1.15, -1.45), (1.25, 1.85, .85), .0165)
    pv = [v[:, i] for i in range(3)]
    lids = np.minimum(*(np.where(np.linalg.norm(v - EYE * [s, 1, 1], axis=1) < .36, almond(pv, s, close)[0], 9) for s in (-1, 1)))
    col = head_coat(v) * .75
    inside = np.zeros(len(v))
    for s in (-1, 1):
        x, y, z, ax = ear_local(pv, s)
        t = y / EARS[s]["long"]
        w = ear_width(t, EARS[s]["wide"])
        inside = np.maximum(inside, (np.abs(x) < w * .93) * (t > .02) * (nv @ ax[2] > .1) * (np.abs(z) < .5) * step(t, .02, .12))
    col = mix(mix(col, SKIN * [1.0, .95, .92], inside), srgb("#4a2a24"), 1 - step(lids, .012, .034))
    m = (np.abs(v[:, 1] - mouth_y(np.abs(v[:, 0]))) < .030) * (np.abs(v[:, 0]) < .245) * (v[:, 2] > .34)
    col = mix(col, srgb("#7a4038"), m * 1.)
    mesh("head", v, q, col, skin)
    vn, qn, _ = surface(nose_shape, (-.26, -.76, .50), (.26, -.40, .86), .006)
    mesh("nose", vn, qn, mix(np.broadcast_to(srgb("#cf8f84"), vn.shape), srgb("#9c5553"), step(-vn[:, 1], .58, .66) * .4), wet)
    # its fur
    p, n = roots(v, q, nv, int(230000 * density))
    pp = [p[:, i] for i in range(3)]
    lids = np.minimum(*(np.where(np.linalg.norm(p - EYE * [s, 1, 1], axis=1) < .36, almond(pp, s, close)[0], 9) for s in (-1, 1)))
    nose = np.linalg.norm((p - [0, -.565, .69]) / [.135, .095, .13], axis=1)
    ok = (lids > .026) & (nose > 1) & ~((np.abs(p[:, 1] - mouth_y(np.abs(p[:, 0]))) < .026) & (np.abs(p[:, 0]) < .24) & (p[:, 2] > .36))
    flow = p - np.array([0, -.42, .95])
    flow = flow / np.linalg.norm(flow, axis=1, keepdims=True) + [0, 0, -.55]
    flow[:, 1] -= 1.1 * step(-p[:, 1], .35, .8)                                  # cheeks and chin: down
    long = .10 + .10 * step(np.abs(p[:, 0]), .45, .85) + .10 * step(-p[:, 2], .1, .7) + .05 * step(p[:, 1], .2, .6)
    long = long * (.50 + .50 * step(nose, 1.2, 3.2)) * (.45 + .55 * step(lids, .03, .16))
    long = long + .12 * step(-p[:, 1], .55, .9) * step(-p[:, 2], -.35, .1)
    lift, colour, ears_in = np.full(len(p), .30), head_coat(p), np.zeros(len(p), bool)
    for s in (-1, 1):
        x, y, z, ax = ear_local(pp, s)
        t = y / EARS[s]["long"]
        w = ear_width(t, EARS[s]["wide"])
        on = (t > .10) & (np.abs(x) < w * 1.25) & (np.abs(z) < .6)
        inner = on & (np.abs(x) < w * .93) & (n @ ax[2] > .1)
        rim = on & (np.abs(x) > w * .72)
        flow[on] = ax[1] + ax[0] * (np.sign(x[on]) * .15)[:, None]
        long[on] = .065 - .02 * t[on]
        colour[on] = mix(np.broadcast_to(ORANGE, p.shape)[on], PALE, .45 * step(t[on], .2, .9))
        few = inner & ~rim
        ok &= ~(few & (RNG.random(len(p)) > .07 * (1 - .6 * step(t, .35, .8)) + .16 * (x * s < -w * .45) * (t < .7)))
        long[inner] = (.07 + .22 * (1 - step(t[inner], .10, .60))) * RNG.uniform(.5, 1, inner.sum())
        flow[inner] = ax[1] * .9 + ax[0] * (s * .75) + ax[2] * .5
        colour[inner] = mix(np.broadcast_to(WHITE, p.shape)[inner], PALE, .2)
        lift[inner] = .8
        ears_in |= inner
    p, n, flow, long, lift, colour = (a[ok] for a in (p, n, flow, long, lift, colour))
    hairs("head fur", comb(p, n, flow, long, lift, .40, .055), vary(colour, .13), .0042, fur)
    # whiskers, on the cheeks and over the eyes
    w = []
    for s in (-1, 1):
        for i in range(9):
            a = np.array([s * RNG.uniform(.16, .29), RNG.uniform(-.77, -.65), .56 - .08 * (i % 3)])
            d = unit([s * 1, RNG.uniform(-.42, .16), RNG.uniform(-.05, .30)]); l = RNG.uniform(.7, 1.35)
            w.append([a + d * l * k / 7 + np.array([0, -.16, -.22]) * l * (k / 7) ** 2 for k in range(8)])
        for i in range(3):
            a = np.array([s * (.36 + .06 * i), .27, .36]); d = unit([s * .45, 1, .3])
            w.append([a + d * .65 * k / 7 + np.array([s * .2, -.05, -.25]) * (k / 7) ** 2 for k in range(8)])
    hairs("whiskers", np.array(w), np.ones((len(w), 3)) * .92, .0046, fur)
    # the eyes: gold with a green ring, the pupil a wide upright oval
    for s in (-1, 1):
        u_, v_, f_ = eye_axes(s)
        a, b = np.meshgrid(np.linspace(0, math.pi * .62, 90), np.linspace(0, 2 * math.pi, 160, endpoint=False), indexing="ij")
        look = unit(f_ + [-s * .035 + LOOK[0], -.02 + LOOK[1], 0])
        lu = unit(u_ - look * (u_ @ look)); lv = np.cross(look, lu) * s
        d = np.cos(a)[..., None] * look + (np.sin(a) * np.cos(b))[..., None] * lu + (np.sin(a) * np.sin(b))[..., None] * lv
        vv = (EYE * [s, 1, 1] + d * EYE_R).reshape(-1, 3)
        r = (np.sin(a) * (a < 1.57) + 1.0 * (a >= 1.57)).ravel(); th = b.ravel()
        px_, py_ = r * np.cos(th), r * np.sin(th)
        pupil = np.sqrt((px_ / .33) ** 2 + (py_ / .44) ** 2)
        fibre = .5 + .5 * np.sin(th * 46 + 4 * np.sin(th * 7))
        gold = mix(mix(np.broadcast_to(srgb("#d9a93a"), vv.shape), srgb("#a8761c"), .5 * fibre), srgb("#8d8a35"), .8 * step(r, .55, .9))
        c = mix(gold, srgb("#080506"), 1 - step(pupil, .93, 1.05))
        c = mix(c, srgb("#1a0f0c"), step(r, .90, .97))
        i, j = np.meshgrid(np.arange(89), np.arange(160), indexing="ij")
        idx = lambda i, j: (i * 160 + j % 160)
        qq = np.stack([idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)], -1).reshape(-1, 4)
        mesh("eye", vv, qq if s > 0 else qq[:, ::-1], c, eye_m)


def body(skin, fur, density):
    v, q, nv = surface(body_shape, (-1.75, -2.62, -4.4), (1.85, .2, .95), .030)
    mesh("body", v, q, body_coat(v) * .75, skin)
    front = lambda c: np.where(c[:, 2] > -1.2, 1.6, 1.0) * (c[:, 2] > -3.6)
    p, n = roots(v, q, nv, int(330000 * density), front)
    ok = p[:, 1] > -2.50
    p, n = p[ok], n[ok]
    paw = step(-p[:, 1], 2.12, 2.30) * step(p[:, 2], -.25, .05)
    chest = step(p[:, 2], -1.1, -.5) * step(p[:, 1], -2.2, -1.9)
    flow = np.stack([.25 * p[:, 0], np.full(len(p), -.75), np.full(len(p), -.55)], 1)
    flow = flow * (1 - chest[:, None]) + chest[:, None] * np.stack([.55 * p[:, 0], np.full(len(p), -1.), np.full(len(p), .1)], 1)
    flow = flow * (1 - paw[:, None]) + paw[:, None] * np.array([0, -.25, 1.])
    long = (.24 + .20 * chest) * (1 - paw) + .055 * paw
    hairs("body fur", comb(p, n, flow, long, .34 - .12 * paw, .38, .10, .45), vary(body_coat(p), .12), np.where(paw > .5, .0045, .0062), fur)


def tail(skin, fur, density, t):
    RNG = np.random.default_rng(3)
    globals()["RNG"], keep = RNG, globals()["RNG"]
    a = .10 * math.sin(t * 2 * math.pi / 4) + .55 * keys(t, [(.9, 0), (1.25, 1), (1.7, -.12), (2.1, 0), (5.6, 0), (5.9, .7), (6.35, 0), (10.0, 0), (10.35, .9), (10.8, -.15), (11.2, .8), (11.7, 0), (15.1, 0), (15.4, .6), (15.8, 0)])
    k = np.array([(1.0, -1.9, -3.6), (1.75, -2.2, -2.9), (2.05, -2.33, -1.8), (1.86, -2.36, -.75), (1.42, -2.37 + max(0, a), .02), (.92 - a, -2.37 + max(0, a), .36)])
    k = np.concatenate([[2 * k[0] - k[1]], k, [2 * k[-1] - k[-2]]])

    def at(u):
        f = np.clip(u, 0, 1) * (len(k) - 3); i = np.minimum(f.astype(int), len(k) - 4); f = (f - i)[:, None]
        p0, p1, p2, p3 = (k[i + j] for j in range(4))
        return .5 * (2 * p1 + (p2 - p0) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (3 * p1 - p0 - 3 * p2 + p3) * f ** 3)
    thick = lambda u: .150 - .045 * u - .06 * step(u, .95, 1.0)

    def ring(u, th):
        c, d = at(u), at(np.minimum(u + .01, 1)) - at(np.maximum(u - .01, 0))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        s = np.cross(d, [0, 1., 0]); s /= np.linalg.norm(s, axis=1, keepdims=True)
        n = np.cos(th)[:, None] * s + np.sin(th)[:, None] * np.cross(s, d)
        return c + n * thick(u)[:, None], n, d

    def coat(u, th):
        w = u + .012 * np.sin(th * 2 + 9 * u)
        r = step(np.sin((w - .30) * 2 * math.pi * 6.2), -.1, .45) * step(w, .28, .38)
        c = mix(np.broadcast_to(mix(ORANGE[None], PALE, np.array([.22])), (len(u), 3)), DARK, .85 * r)
        return mix(c, DARK, .8 * step(w, .93, .97))
    U, T = np.meshgrid(np.linspace(0, 1, 120), np.linspace(0, 2 * math.pi, 24, endpoint=False), indexing="ij")
    v, _, _ = ring(U.ravel(), T.ravel())
    i, j = np.meshgrid(np.arange(119), np.arange(24), indexing="ij")
    idx = lambda i, j: i * 24 + j % 24
    mesh("tail", v, np.stack([idx(i, j), idx(i, j + 1), idx(i + 1, j + 1), idx(i + 1, j)], -1).reshape(-1, 4), coat(U.ravel(), T.ravel()) * .75, skin)
    m = int(70000 * density)
    u, th = RNG.random(m), RNG.uniform(0, 2 * math.pi, m)
    p, n, d = ring(u, th)
    hairs("tail fur", comb(p, n, d, .17, .50, .5, .08), vary(coat(u, th), .12), .0055, fur)
    globals()["RNG"] = keep


def cloth():
    n = 420
    x, z = np.meshgrid(np.linspace(-9, 9, n), np.linspace(3.2, -9, n), indexing="ij")
    p = np.stack([x.ravel(), 0 * x.ravel(), z.ravel()], 1)
    far = np.clip(np.hypot((p[:, 0] - .1) / 2.4, (p[:, 2] + 1.4) / 2.9) - .75, 0, 1)
    ridge = lambda a, f, s: (1 - np.abs(2 * lattice(np.stack([(p[:, 0] * math.cos(a) + p[:, 2] * math.sin(a)) * f, (p[:, 2] * math.cos(a) - p[:, 0] * math.sin(a)) * f * .28, 0 * p[:, 0]], 1), s) - 1)) ** 2
    y = -2.56 + far * (.62 * ridge(.5, .55, 21) + .28 * ridge(-.4, 1.1, 22) - .15) + 1.3 * step(-p[:, 2], 4.2, 8) ** 1.5
    p[:, 1] = y
    u, w = p[:, 0] + .5 * ridge(.5, .55, 21), p[:, 2]
    gx, gz = np.floor(u / 1.15 + .5 * (np.floor(w / 1.25) % 2)), np.floor(w / 1.25)       # one leaf in each cell of a brick pattern
    lx, lz = (u / 1.15 + .5 * (gz % 2) - gx - .5) * 1.15, (w / 1.25 - gz - .5) * 1.25
    a = .6 + 1.2 * lattice(np.stack([gx + .5, gz + .5, 0 * gx], 1), 30)
    s, t = lx * np.cos(a) + lz * np.sin(a), -lx * np.sin(a) + lz * np.cos(a)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij")
    q = np.stack([i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j], -1).reshape(-1, 4)
    o = mesh("bed", p, q, np.stack([s, t, 0 * s], 1), leaf())
    return o


def leaf():
    """White strokes that run out from the middle of each leaf; worked out for every point of the picture."""
    m = bpy.data.materials.new("bed"); m.use_nodes = True
    t = m.node_tree; b = t.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .9
    N = lambda kind, op=None, *v: _node(t, kind, op, v)
    a = t.nodes.new("ShaderNodeAttribute"); a.attribute_name = "col"
    sep = t.nodes.new("ShaderNodeSeparateXYZ"); t.links.new(a.outputs["Vector"], sep.inputs[0])
    s, w = sep.outputs[0], sep.outputs[1]
    aw = N("m", "ABSOLUTE", w)
    wave = N("m", "SINE", N("m", "MULTIPLY", N("m", "SUBTRACT", s, N("m", "MULTIPLY", N("m", "SQRT", aw), .42)), 58.))
    line = N("m", "GREATER_THAN", wave, .72)
    leaf_ = N("m", "LESS_THAN", N("m", "ADD", N("m", "MULTIPLY", N("m", "POWER", N("m", "MULTIPLY", s, 1.9), 2.), 1.), N("m", "POWER", N("m", "MULTIPLY", aw, 2.7), 2.)), 1.)
    gap = N("m", "GREATER_THAN", aw, .022)
    k = N("m", "MULTIPLY", N("m", "MULTIPLY", line, leaf_), gap)
    mixn = t.nodes.new("ShaderNodeMix"); mixn.data_type = "RGBA"
    t.links.new(k, mixn.inputs[0])
    mixn.inputs[6].default_value, mixn.inputs[7].default_value = (*srgb("#5b7f98"), 1), (*srgb("#cfdde4"), 1)
    t.links.new(mixn.outputs[2], b.inputs["Base Color"])
    return m


def _node(t, kind, op, v):
    n = t.nodes.new("ShaderNodeMath"); n.operation = op
    for i, x in enumerate(v):
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            t.links.new(x, n.inputs[i])
    return n.outputs[0]


def badge(tone):
    def shape(p):
        x, y, z = p
        q = x * x + 2.25 * z * z + y * y - 1
        return .25 * (q ** 3 - x * x * y ** 3 - .1125 * z * z * y ** 3)
    v, q, _ = surface(shape, (-1.35, -1.25, -.85), (1.35, 1.4, .85), .025)
    mesh("heart", v * .9, q, srgb(tone), HEART)


def hearts(t):
    """Puffy hearts that rise and turn a little: always more front than side."""
    def shape(p):
        x, y, z = p
        q = x * x + 2.25 * z * z + y * y - 1
        return .25 * (q ** 3 - x * x * y ** 3 - .1125 * z * z * y ** 3)
    v, q, _ = surface(shape, (-1.35, -1.25, -.85), (1.35, 1.4, .85), .035)
    for k, (x, z, size, tone, start) in enumerate(((-1.42, .3, .19, 0, .42), (1.85, -.6, .16, 1, .62), (-1.55, -1.0, .15, 1, .86), (-1.50, -1.4, .12, 2, .66), (1.75, -1.2, .12, 2, .30), (1.55, -1.6, .13, 0, .95))):
        u = (t / 8 + start) % 1
        a, s = .55 * math.sin(2 * math.pi * (t / 4 + k * .37)), size * min(1, u / .1, (1 - u) / .1)
        w = np.stack([v[:, 0] * math.cos(a) + v[:, 2] * math.sin(a), v[:, 1], v[:, 2] * math.cos(a) - v[:, 0] * math.sin(a)], 1) * s
        mesh("heart", w + [x + .16 * math.sin(2 * math.pi * (2 * u + k * .3)), -2.2 + 4.6 * u, z], q, srgb(("#e8628c", "#cf1f45", "#eab23a")[tone]), HEART)


def wall():
    """Behind it a dark wall and, out of focus, a chain of small lights."""
    def plain(name, colour, glow=0.):
        m = bpy.data.materials.new(name); m.use_nodes = True; e = m.node_tree.nodes["Principled BSDF"].inputs
        e["Base Color"].default_value, e["Roughness"].default_value = (*srgb(colour), 1), .9
        if glow:
            e["Emission Color"].default_value, e["Emission Strength"].default_value = (*srgb(colour), 1), glow
        return m
    c = np.array([(-30., -9, -11), (30, -9, -11), (30, 20, -11), (-30, 20, -11)])
    mesh("wall", c, np.array([[0, 1, 2, 3]]), np.zeros(3), plain("wall", "#3a4358"))
    m, th = plain("glow", "#ffbf73", 26.), np.linspace(0, 2 * math.pi, 16, endpoint=False)
    for i in range(12):
        x = -9.0 + i * 1.1
        c = np.array([x, 3.4 - .55 * abs(math.sin(i * .78 + .4)) + .12 * math.sin(i * 5.1), -10.5])
        v = np.concatenate([c[None], c + .075 * np.stack([np.cos(th), np.sin(th), 0 * th], 1)])
        mesh("glow", v, np.array([[0, 1 + j, 1 + (j + 1) % 16] for j in range(16)]), np.zeros(3), m)


def light(name, at, to, size, power, colour, spread=180):
    from mathutils import Vector
    l = bpy.data.lights.new(name, "AREA"); l.size, l.energy, l.color, l.spread = size, power, colour, math.radians(spread)
    o = bpy.data.objects.new(name, l); o.location = there(at)
    o.rotation_euler = (Vector(there(to)) - Vector(there(at))).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)


def main():
    from mathutils import Matrix, Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (*srgb("#b4b4bc"), 1); w.node_tree.nodes["Background"].inputs[1].default_value = .62
    skin = material("skin", Roughness=.8)
    fur = material("fur", "hair")
    wet = material("wet", Roughness=.38); wet.node_tree.nodes["Principled BSDF"].inputs["Subsurface Weight"].default_value = .25
    eye_m = material("eye", Roughness=.35); e = eye_m.node_tree.nodes["Principled BSDF"].inputs; e["Coat Weight"].default_value, e["Coat Roughness"].default_value = 1, .015
    k = float(OPT["hair"])
    head(skin, fur, wet, eye_m, k, float(OPT["blink"]))
    lid = lids_(skin, fur, k)
    head_ = list(sc.collection.objects)
    if OPT["view"] != "head":
        body(skin, fur, k); tail(skin, fur, k, float(OPT["time"])); cloth()
        body_ = [o for o in sc.collection.objects if o.name.startswith("body")]
        global HEART
        HEART = material("heart", Roughness=.22); HEART.node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = .6
        hearts(float(OPT["time"])); wall()
    if OPT["view"] == "heart":
        for o in list(sc.collection.objects):
            bpy.data.objects.remove(o)
        r_ = sc.render; r_.film_transparent = True
        badge(OPT["tone"])
    evening = OPT["mood"] == "evening" and OPT["view"] != "head"
    if evening:
        w.node_tree.nodes["Background"].inputs[0].default_value, w.node_tree.nodes["Background"].inputs[1].default_value = (*srgb("#7f8fb4"), 1), .34
        light("lamp", (-2.6, 5.2, 5.5), (.35, -.9, .2), 1.6, 330, (1, .88, .72), 70)
        light("back", (4.5, 4.2, -5.0), (0, -.3, -.8), 2.0, 420, (1, .72, .45), 90)
        light("fill", (5, .5, 7), (0, -.8, 0), 5, 120, (.80, .86, 1))
    else:
      light("window", (-5.5, 5.0, 6.0), (0, -.6, 0), 3.2, 1250, (1, .95, .88))
      light("back", (5.5, 4.0, -6.0), (0, -.4, -1), 2.5, 700, (1, .86, .70))
      light("fill", (6, 1.0, 6), (0, -.8, 0), 5, 300, (1, .93, .88))
    cam = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", cam); sc.collection.objects.link(o); sc.camera = o
    if OPT["view"] == "heart":
        at, to, cam.lens = (0, .1, 12.), (0, .06, 0), 150
    elif OPT["view"] == "head":
        at, to, cam.lens = (-.3, .35, 12.), (0, .24, 0), 76
    else:
        at, to, cam.lens = (-.5, 1.5, 15.), (0, -.77, -.4), 74
        cam.shift_x = -.21
        cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = True, 14.6, .28
    o.location = there(at); o.rotation_euler = (Vector(there(to)) - Vector(there(at))).to_track_quat("-Z", "Y").to_euler()
    r = sc.render; r.engine = "CYCLES"; cy = sc.cycles
    size = int(OPT["size"]); r.resolution_x, r.resolution_y = size, size * 43 // 80; r.resolution_percentage = 100
    cy.samples, cy.use_denoising, cy.max_bounces, cy.transparent_max_bounces = int(OPT["samples"]), True, 10, 12
    if OPT["cpu"]:
        cy.device = "CPU"
    else:
        pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "HIP"; pr.get_devices()
        for d in pr.devices:
            d.use = d.type != "CPU" and "Graphics" not in d.name
        cy.device = "GPU"
    sc.render.hair_type = "STRIP"
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    r.image_settings.file_format = "PNG"
    pivot = Vector(there((0, -.55, -.60)))

    def pose(t):
        turn_nod_tilt, eyes, close, ear = act(t % LOOP)
        for o in head_:
            if o.name.startswith("head"):
                put(o, flicked(REST[o.name], ear))
            elif o.name.startswith("eye"):
                c = EYE * [1 if REST[o.name][:, 0].mean() > 0 else -1, 1, 1]
                put(o, spin(REST[o.name], c, (0, 1, 0), np.full(len(REST[o.name]), -eyes)))
        for o, c, axis in lid:                                                # open: rolled up under the brow
            s_ = 1 if c[0] > 0 else -1
            down = .60 - 1.22 * min(1, close)
            put(o, spin(REST[o.name], c, axis, np.full(REST[o.name].shape[:-1], -down * s_)))
        if OPT["view"] == "head":
            return
        turn, nod, tilt = (math.radians(a) for a in (turn_nod_tilt if not OPT["pose"] else map(float, OPT["pose"].split(","))))
        m = Matrix.Translation(pivot + Vector(there((.04, -.42 + .012 * math.sin(2 * math.pi * t / 4), .05)))) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(nod, 4, "X") @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Translation(-pivot)
        for o in head_:
            o.matrix_world = m
        for o in body_:
            put(o, breathed(REST[o.name], t))
        for o in [o for o in sc.collection.objects if o.name.startswith(("tail", "heart"))]:
            d = o.data; REST.pop(o.name, None); bpy.data.objects.remove(o)
            (bpy.data.meshes if isinstance(d, bpy.types.Mesh) else bpy.data.hair_curves).remove(d)
        tail(skin, fur, k, t % LOOP); hearts(t % 8)

    if OPT["frames"]:                                                         # first:last:step:pictures a second, into the folder OUT
        first, last, every, fps = (int(a) for a in OPT["frames"].split(":"))
        os.makedirs(OUT, exist_ok=True)
        for i in range(first, last, every):
            f = os.path.join(os.path.abspath(OUT), "%04d.png" % i)
            if not os.path.exists(f):
                pose(i / fps); r.filepath = f; bpy.ops.render.render(write_still=True)
        print("DONE", OUT, first, last)
        return
    if OPT["view"] != "heart":
        pose(float(OPT["time"]))
    r.filepath = os.path.abspath(OUT)
    bpy.ops.render.render(write_still=True)
    print("DONE", OUT)


main()
