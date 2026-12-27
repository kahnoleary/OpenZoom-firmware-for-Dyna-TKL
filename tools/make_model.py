#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Turns a 3D model (.obj or .glb) into an OpenZoom model (.ozm) for the live 3D on the screen. The format: docs/screen-3d-model-format.md.

    python make_model.py ring.glb ring.ozm --look brass
    python make_model.py vase.obj vase.ozm --look ball.png        a square picture of a shiny ball in the room to be reflected
    python make_model.py dice.obj dice.ozm --paint dice.png       a picture laid on with the model's own texture coordinates, no reflection
    python make_model.py ring.glb ring.ozm --header ring.h        also as a C array

The renderer draws one object with one material, at most 127 faces (a face is a triangle or a pair of them) and 128 corners. Bigger models are made simpler
here. Files are only read, never run. Needs Pillow, only for pictures."""
import argparse
import heapq
import json
import math
import os
import struct
import sys

MAX_FACES, MAX_CORNERS, NONE = 127, 128, 255
RADIUS = 70.0  # units: fits into 160 pixels from every side
HEAD = struct.Struct("<4sIHHBBHIIII")
LOOKS = ("brass", "steel", "ice", "red", "ink", "porcelain")


class ModelError(Exception):
    pass


def add(a, b): return a[0] + b[0], a[1] + b[1], a[2] + b[2]
def sub(a, b): return a[0] - b[0], a[1] - b[1], a[2] - b[2]
def mul(a, k): return a[0] * k, a[1] * k, a[2] * k
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def norm(a):
    n = math.sqrt(dot(a, a))
    return mul(a, 1 / n) if n > 1e-12 else (0.0, 0.0, 0.0)


# ---------------------------------------------------------------- reading. -> triangles, each three (place, texture place or None, normal or None), counter-clockwise from outside
def read_obj(path):
    v, vt, vn, out = [], [], [], []
    with open(path, encoding="utf-8", errors="replace") as f:
        for number, line in enumerate(f, 1):
            w = line.split("#")[0].split()
            if not w:
                continue
            try:
                if w[0] == "v":
                    v.append(tuple(float(x) for x in w[1:4]))
                elif w[0] == "vt":
                    vt.append((float(w[1]), 1 - float(w[2]) if len(w) > 2 else 0.0))
                elif w[0] == "vn":
                    vn.append(norm(tuple(float(x) for x in w[1:4])))
                elif w[0] == "f":
                    c = []
                    for x in w[1:]:
                        p = x.split("/")
                        i, t = int(p[0]), int(p[1]) if len(p) > 1 and p[1] else 0
                        n = int(p[2]) if len(p) > 2 and p[2] else 0
                        if not i or abs(i) > len(v) or abs(t) > len(vt) or abs(n) > len(vn):
                            raise ValueError("there is no such corner")
                        c.append((v[i - 1 if i > 0 else i], vt[t - 1 if t > 0 else t] if t else None, vn[n - 1 if n > 0 else n] if n else None))
                    out += [(c[0], c[i], c[i + 1]) for i in range(1, len(c) - 1)]
            except (ValueError, IndexError) as e:
                raise ModelError("%s, line %d: %s" % (os.path.basename(path), number, e)) from None
    return out


def read_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    try:
        magic, version, total = struct.unpack_from("<4sII", data)
        if magic != b"glTF" or version != 2 or total > len(data):
            raise ModelError("this is not a .glb file of version 2")
        at, doc, blob = 12, None, b""
        while at + 8 <= total:
            n, kind = struct.unpack_from("<I4s", data, at)
            part = data[at + 8:at + 8 + n]
            if kind == b"JSON":
                doc = json.loads(part)
            elif kind == b"BIN\0" and not blob:
                blob = part
            at += 8 + n + (-n & 3)
        needs = doc.get("extensionsRequired", [])
        if needs:
            raise ModelError("the file needs %s: export it without compression" % ", ".join(needs))

        def values(i):
            a = doc["accessors"][i]
            if "sparse" in a or "bufferView" not in a:
                raise ModelError("sparse data is not supported: export the model again without it")
            view = doc["bufferViews"][a["bufferView"]]
            if view.get("buffer", 0) != 0 or "uri" in doc["buffers"][0]:
                raise ModelError("the data lies in another file: export it as one .glb")
            count = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
            code, top = {5120: ("b", 127), 5121: ("B", 255), 5122: ("h", 32767), 5123: ("H", 65535), 5125: ("I", 1), 5126: ("f", 1)}[a["componentType"]]
            s = struct.Struct("<%d%s" % (count, code))
            step, start = view.get("byteStride") or s.size, view.get("byteOffset", 0) + a.get("byteOffset", 0)
            k = 1 / top if a.get("normalized") else 1
            return [tuple(x * k for x in s.unpack_from(blob, start + step * j)) for j in range(a["count"])]

        def matrix(node):
            if "matrix" in node:
                m = node["matrix"]
                return [[m[c * 4 + r] for c in range(4)] for r in range(3)]
            t, (x, y, z, w), s = node.get("translation", (0, 0, 0)), node.get("rotation", (0, 0, 0, 1)), node.get("scale", (1, 1, 1))
            r = ((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)), (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
                 (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)))
            return [[r[i][j] * s[j] for j in range(3)] + [t[i]] for i in range(3)]

        def times(a, b):
            return [[sum(a[i][k] * b[k][j] for k in range(3)) + (a[i][3] if j == 3 else 0) for j in range(4)] for i in range(3)]
        out, scenes = [], doc.get("scenes")
        nodes = doc.get("nodes", [])
        todo = [(i, [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]], 0) for i in (scenes[doc.get("scene", 0)].get("nodes", []) if scenes else range(len(nodes)))]
        while todo:
            i, m, deep = todo.pop()
            if deep > 64:
                raise ModelError("the parts of the model contain each other")
            m = times(m, matrix(nodes[i]))
            todo += [(c, m, deep + 1) for c in nodes[i].get("children", [])]
            if "mesh" not in nodes[i]:
                continue
            a, b, c = (tuple(m[r][k] for r in range(3)) for k in range(3))
            turned = dot(cross(a, b), c) < 0
            for part in doc["meshes"][nodes[i]["mesh"]]["primitives"]:
                if part.get("mode", 4) != 4:
                    continue  # lines and points
                p = [tuple(sum(row[k] * q[k] for k in range(3)) + row[3] for row in m) for q in values(part["attributes"]["POSITION"])]
                uv = values(part["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in part["attributes"] else [None] * len(p)
                near = [None] * len(p)
                if "NORMAL" in part["attributes"]:  # by the matrix of the cofactors, which also suits uneven scales
                    f = (cross(b, c), cross(c, a), cross(a, b))
                    near = [norm(tuple((-1 if turned else 1) * sum(f[k][r] * q[k] for k in range(3)) for r in range(3))) for q in values(part["attributes"]["NORMAL"])]
                n = [int(q[0]) for q in values(part["indices"])] if "indices" in part else list(range(len(p)))
                for j in range(0, len(n) - 2, 3):
                    q = [(p[k], uv[k], near[k]) for k in n[j:j + 3]]
                    out.append((q[0], q[2], q[1]) if turned else tuple(q))
        return out
    except (struct.error, KeyError, IndexError, TypeError, ValueError, AttributeError) as e:
        raise ModelError("the file is damaged (%s: %s)" % (type(e).__name__, e)) from None


# ---------------------------------------------------------------- making it simpler: the edge whose loss moves the surface least goes first (Garland and Heckbert 1997)
def simplify(p, tri, want):
    """p: places, tri: lists of three numbers. Until `want` triangles are left. -> also, for each place, the numbers of those that went into it"""
    q = [[0.0] * 10 for _ in p]
    at = [set() for _ in p]

    def plane(n, d, k):
        a, b, c = n
        return [k * x for x in (a * a, a * b, a * c, a * d, b * b, b * c, b * d, c * c, c * d, d * d)]
    edges = {}
    for i, t in enumerate(tri):
        g = cross(sub(p[t[1]], p[t[0]]), sub(p[t[2]], p[t[0]]))
        n = norm(g)
        k = plane(n, -dot(n, p[t[0]]), math.sqrt(dot(g, g)) / 2)
        for j in range(3):
            at[t[j]].add(i)
            q[t[j]] = [x + y for x, y in zip(q[t[j]], k)]
            edges.setdefault((min(t[j], t[j - 1]), max(t[j], t[j - 1])), []).append(n)
    for (a, b), ns in edges.items():
        if len(ns) == 1:  # a rim: hold it with a wall standing on it
            n = norm(cross(sub(p[b], p[a]), ns[0]))
            k = plane(n, -dot(n, p[a]), 10 * dot(sub(p[b], p[a]), sub(p[b], p[a])))
            for j in (a, b):
                q[j] = [x + y for x, y in zip(q[j], k)]

    def cost(k, v):
        x, y, z = v
        return (k[0] * x * x + 2 * k[1] * x * y + 2 * k[2] * x * z + 2 * k[3] * x + k[4] * y * y + 2 * k[5] * y * z + 2 * k[6] * y + k[7] * z * z + 2 * k[8] * z + k[9])

    def best(a, b):
        k = [x + y for x, y in zip(q[a], q[b])]
        tries = [p[a], p[b], mul(add(p[a], p[b]), .5)]
        m = [[k[0], k[1], k[2]], [k[1], k[4], k[5]], [k[2], k[5], k[7]]]
        det = dot(m[0], cross(m[1], m[2]))
        size = (k[0] + k[4] + k[7]) / 3
        if abs(det) > 1e-4 * size ** 3:
            r = (-k[3], -k[6], -k[8])
            c = [cross(m[1], m[2]), cross(m[2], m[0]), cross(m[0], m[1])]
            v = tuple(sum(c[i][j] * r[i] for i in range(3)) / det for j in range(3))
            if dot(sub(v, tries[2]), sub(v, tries[2])) < 4 * dot(sub(p[a], p[b]), sub(p[a], p[b])):
                tries.append(v)
        v = min(tries, key=lambda v: cost(k, v))
        return cost(k, v) + 1e-9 * dot(sub(p[a], p[b]), sub(p[a], p[b])), v
    p, tri, age, own = list(p), [list(t) for t in tri], [0] * len(p), [[i] for i in range(len(p))]
    alive = len(tri)
    heap = [(*best(a, b), a, b, 0, 0) for a, b in edges]
    heapq.heapify(heap)
    while alive > want and heap:
        _, v, a, b, x, y = heapq.heappop(heap)
        if age[a] != x or age[b] != y:
            continue
        both = at[a] & at[b]
        near = [{k for i in at[c] for k in tri[i]} for c in (a, b)]
        if len(near[0] & near[1]) - 2 > len(both):  # would fold the surface together
            continue
        ok = True
        for c in (a, b):
            for i in at[c] - both:
                o = [p[k] for k in tri[i]]
                w = [v if k == c else p[k] for k in tri[i]]
                g, h = cross(sub(o[1], o[0]), sub(o[2], o[0])), cross(sub(w[1], w[0]), sub(w[2], w[0]))
                if dot(norm(g), norm(h)) < .2:
                    ok = False
        if not ok:
            continue
        for i in both:
            for k in tri[i]:
                at[k].discard(i)
            tri[i] = None
            alive -= 1
        for i in at[b]:
            tri[i] = [a if k == b else k for k in tri[i]]
        at[a] |= at[b]
        at[b] = set()
        own[a] += own[b]
        p[a], q[a] = v, [s + t for s, t in zip(q[a], q[b])]
        age[a] += 1
        age[b] = -1
        for c in {k for i in at[a] for k in tri[i]} - {a}:
            heapq.heappush(heap, (*best(a, c), a, c, age[a], age[c]))
    return p, [t for t in tri if t], own


# ---------------------------------------------------------------- corners and faces
def twelve(x):
    return max(-2047, min(2047, round(x * 16)))


def normals(tri, crease):
    """Fills in the normals a file does not have: faces that meet at less than the crease are one round surface."""
    at, unit, key = {}, [], lambda q: tuple(round(x, 3) for x in q)
    for i, t in enumerate(tri):
        unit.append(norm(cross(sub(t[1][0], t[0][0]), sub(t[2][0], t[0][0]))))
        for j in range(3):
            at.setdefault(key(t[j][0]), []).append((i, j))
    for i, t in enumerate(tri):
        out = []
        for q, uv, n in t:
            if not n or not any(n):
                n = (0.0, 0.0, 0.0)
                for k, j in at[key(q)]:
                    if dot(unit[k], unit[i]) >= crease:  # each face by its angle here
                        a, b = norm(sub(tri[k][j - 1][0], q)), norm(sub(tri[k][(j + 1) % 3][0], q))
                        n = add(n, mul(unit[k], math.acos(max(-1.0, min(1.0, dot(a, b))))))
                n = norm(n) if any(n) else unit[i]
            out.append((q, uv, n))
        yield out


def carry(p, tri, own, places, given):
    """The normals of a simpler model: from the corners of the full one that went into each of its corners, those that suit the face, near ones first."""
    out, kinds = [], {}
    for t in tri:
        u = norm(cross(sub(p[t[1]], p[t[0]]), sub(p[t[2]], p[t[0]])))
        c = []
        for k in t:
            n = (0.0, 0.0, 0.0)
            for i in own[k]:
                w = 1 / (dot(sub(places[i], p[k]), sub(places[i], p[k])) + 1)
                for g in given[i]:
                    d = dot(g, u)
                    if d > .4:
                        n = add(n, mul(g, w * d))
            n = norm(n) if any(n) else u
            for g in kinds.setdefault(k, []):  # nearly the same: one corner for both faces
                if dot(g, n) > .85:
                    n = g
                    break
            else:
                kinds[k].append(n)
            c.append((p[k], None, n))
        out.append(c)
    return out


def build(tri, painted):
    """tri: triangles of (place, texture place, normal), y up, counter-clockwise from outside. -> corners, faces, convex, open edges. From here on z points away."""
    p, number, t3 = [], {}, []
    for t in tri:
        k = []
        for q, _, _ in t:
            key = twelve(q[0]), twelve(q[1]), -twelve(q[2])
            if key not in number:
                number[key] = len(p)
                p.append(tuple(x / 16 for x in key))
            k.append(number[key])
        if len(set(k)) == 3 and any(cross(sub(p[k[1]], p[k[0]]), sub(p[k[2]], p[k[0]]))):
            t3.append((k, t))
    unit = [mul(norm(cross(sub(p[k[1]], p[k[0]]), sub(p[k[2]], p[k[0]]))), -1) for k, _ in t3]  # mirrored, so the other way round
    corners, index = [], {}

    def corner(i, j):
        place = [round(x * 16) for x in p[t3[i][0][j]]]
        _, uv, n = t3[i][1][j]
        if painted:
            extra = [255 if x >= 1 and x == int(x) else int(x % 1 * 256) for x in uv] + [0]
        else:
            extra = [round(n[0] * 127) & 255, round(n[1] * 127) & 255, round(-n[2] * 127) & 255]
        key = tuple(place + extra)
        if key not in index:
            index[key] = len(corners)
            corners.append(key)
        return index[key]
    full = [[corner(i, j) for j in range(3)] for i in range(len(t3))]
    # Two triangles that share two corners make a face, the flattest pairs first.
    edge, pairs = {}, []
    for i, c in enumerate(full):
        for j in range(3):
            edge[c[j], c[(j + 1) % 3]] = i, j
    for i, c in enumerate(full):
        for j in range(3):
            o = edge.get((c[(j + 1) % 3], c[j]))
            if o and o[0] > i:
                a, b, d, e = corners[c[(j + 1) % 3]], corners[c[(j + 2) % 3]], corners[c[j]], corners[full[o[0]][(o[1] + 2) % 3]]
                n = norm(add(unit[i], unit[o[0]]))
                turn = [dot(cross(sub(x[:3], y[:3]), sub(z[:3], x[:3])), n) for x, y, z in ((a, e, b), (b, a, d), (d, b, e), (e, d, a))]
                pairs.append((min(-t for t in turn) <= 0, -dot(unit[i], unit[o[0]]), i, j, *o))  # one that points inwards costs the renderer more
    done, faces = set(), []
    for _, _, i, j, k, m in sorted(pairs):
        if i not in done and k not in done:
            done |= {i, k}
            faces.append([full[i][(j + 1) % 3], full[i][(j + 2) % 3], full[i][j], full[k][(m + 2) % 3]])
    faces += [[c[0], c[1], c[2], c[2]] for i, c in enumerate(full) if i not in done]
    # What lies behind each edge, by place: corners with several normals are one place.
    place, side = [c[:3] for c in corners], {}
    for i, f in enumerate(faces):
        for j in range(4):
            a, b = place[f[j]], place[f[(j + 1) % 4]]
            if a != b:
                side[a, b] = 2 * i + (1 if j > 1 and f[2] != f[3] else 0)
    out, gaps = [], 0
    for f in faces:
        n = []
        for j in range(4):
            a, b = place[f[j]], place[f[(j + 1) % 4]]
            n.append(side.get((b, a), NONE) if a != b else NONE)
            gaps += a != b and n[-1] == NONE
        out.append((f, n))
    convex = not gaps and all(dot(unit[i], sub(q, p[k[0]])) < .2 for i, (k, _) in enumerate(t3) for q in p)
    return corners, out, convex, gaps


# ---------------------------------------------------------------- the reflection: what a small mirror ball shows of the room, or a picture to lay on
def smooth(a, b, x):
    x = max(0.0, min(1.0, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


def room(d, look):
    """The colour from direction d (y up, z away from the viewer): a studio with two light panels, a horizon and a dark floor."""
    up, s = d[1], smooth(-.12, .10, d[1])
    c = [a * (1 - s) + b * s for a, b in zip((.05 + .10 * (1 + up), .04 + .08 * (1 + up), .06 + .10 * (1 + up)), (.62 - .42 * up, .70 - .36 * up, .86 - .26 * up))]
    one, two = smooth(.90, .955, dot(d, norm((-.62, .62, -.48)))), smooth(.90, .97, dot(d, norm((.85, .25, -.2)))) * .9
    return [x + a * one + b * two for x, a, b in zip(c, (1.25, 1.2, 1.1), (1.0, .55, .25))]


def shiny(look, size=32):
    tone = {"brass": ((1, .80, .52), (0, .15, .4), 1, (0, 0, 0)), "steel": ((.86, .90, .95), (.14, .1, .05), 1, (0, 0, 0)), "ice": ((.55, .80, 1), (.4, .2, 0), .62, (.03, .10, .17)),
            "red": ((.75, .12, .10), (.25, .8, .8), .9, (.05, 0, 0)), "porcelain": ((.92, .93, .90), (.08, .07, .10), .42, (.40, .41, .40)), "ink": ((.20, .22, .26), (.7, .7, .7), 1, (.01, .01, .02))}[look]
    out = []
    for y in range(size):
        for x in range(size):
            c = [0.0] * 3
            for k in range(16):
                a, b = 2 * (x + (k % 4 + .5) / 4 - size / 2) / (size * 28 / 32), -2 * (y + (k // 4 + .5) / 4 - size / 2) / (size * 28 / 32)
                q = a * a + b * b
                if q > .999:
                    a, b, q = a * math.sqrt(.999 / q), b * math.sqrt(.999 / q), .999
                w = 2 * math.sqrt(1 - q)
                d = norm((a * w, b * w, 2 * q - 1))
                f = (1 - min(1.0, abs(norm(add(d, (0, 0, -1)))[2]))) ** 3
                for i, r in enumerate(room(d, look)):
                    c[i] += min(1.0, r * (tone[0][i] + tone[1][i] * f) * tone[2] + tone[3][i]) / 16
            out.append(c)
    return out


def picture(path, ball):
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("RGB")
        if im.width != im.height:
            raise ModelError("the picture must be square")
        if ball:  # the ball fills the picture, 28 of the 32 texels; outside its rim is repeated
            small = im.resize((28 * 8, 28 * 8), Image.LANCZOS)
            big = Image.new("RGB", (256, 256))
            for y in range(256):
                for x in range(256):
                    a, b = x - 127.5, y - 127.5
                    r = math.hypot(a, b)
                    k = min(1.0, 111 / r) if r else 1
                    big.putpixel((x, y), small.getpixel((int(111.5 + a * k), int(111.5 + b * k))))
            im = big
        im = im.resize((32, 32), Image.BOX)
        return [[v / 255 for v in im.getpixel((x, y))] for y in range(32) for x in range(32)]


def pack(col, calm=50):
    """32 x 32 colours -> RGB565. The lowest bit of green says that a texel is like all its neighbours, which the renderer then does not mix."""
    out = []
    for y in range(32):
        for x in range(32):
            c = col[y * 32 + x]
            most = max(abs(c[k] - col[j * 32 + i][k]) for j in range(max(0, y - 1), min(32, y + 2)) for i in range(max(0, x - 1), min(32, x + 2)) for k in range(3))
            g = max(0.0, min(1.0, c[1])) * 63
            g = 2 * int(g / 2) + 1 if most * 255 <= calm else 2 * int((g + 1) / 2)
            out.append(int(min(1, max(0, c[0])) * 31 + .5) << 11 | (62 if g > 63 else g) << 5 | int(min(1, max(0, c[2])) * 31 + .5))
    return out + out[:32] + out[:1]  # the first row again and one more: the renderer mixes with the next row


def flatten(corners, faces):
    """Where every face is flat, its direction once for all of it, and each place once: a cube has 8 corners then, not 24, and they are most of the work of a
    small object. -> corners, faces, directions, or None: something is round."""
    index, out = {}, []
    for f, n in faces:
        if len({corners[i][3:] for i in f}) > 1:
            return None
        out.append(([index.setdefault(corners[i][:3], len(index)) for i in f], n, corners[f[0]][3:]))
    return [p + (0, 0, 0) for p in index], [(f, n) for f, n, _ in out], [d for _, _, d in out]


def fits(result, faces, painted=False):
    """Is it small enough as it will be written? Flat faces share their corners there."""
    corners, out = result[:2]
    return len(out) <= faces and (len(corners) <= MAX_CORNERS or not painted and len((flatten(corners, out) or result)[0]) <= MAX_CORNERS)


def write(corners, faces, convex, painted, pic):
    flat = None if painted else flatten(corners, faces)
    corners, faces, own = flat or (corners, faces, [])
    a = b"".join(struct.pack("<II", (x & 0xFFF) | (y & 0xFFF) << 12 | n << 24, (z & 0xFFF) | m << 12 | o << 24) for x, y, z, n, m, o in corners)
    b = b"".join(bytes(f + n) for f, n in faces)
    c = struct.pack("<%dH" % len(pic), *pic)
    c += bytes(-len(c) & 3)
    radius = math.ceil(max(math.sqrt(sum((v / 16) ** 2 for v in k[:3])) for k in corners))
    e = b"".join(struct.pack("<3Bx", *d) for d in own)
    at = [HEAD.size + sum(map(len, (a, b, c)[:k])) for k in range(4)]
    return HEAD.pack(b"OZM1", at[3] + len(e), len(corners), len(faces), (1 if convex else 0) | (2 if painted else 0) | (4 if own else 0), 5, radius, *at[:3], at[3] if own else 0) + a + b + c + e


def convert(path, look="brass", paint=None, faces=MAX_FACES, crease=50.0, radius=RADIUS, say=lambda s: None, pivot=None, scale=None):
    """pivot: the point of the file the model turns about, instead of its middle; scale: units for 1 in the file, instead of the size that gives `radius`."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".obj", ".glb"):
        raise ModelError("only .obj and .glb files can be read")
    tri = (read_obj if ext == ".obj" else read_glb)(path)
    if not tri:
        raise ModelError("there are no faces in this file")
    if any(not math.isfinite(x) for t in tri for q, _, _ in t for x in q):
        raise ModelError("the file is damaged: a corner is nowhere")
    if paint and any(uv is None for t in tri for _, uv, _ in t):
        raise ModelError("the model has no texture coordinates to lay a picture on")
    lo, hi = ([f(q[i] for t in tri for q, _, _ in t) for i in range(3)] for f in (min, max))
    mid = pivot or mul(add(lo, hi), .5)
    far = max(math.sqrt(dot(sub(q, mid), sub(q, mid))) for t in tri for q, _, _ in t)
    if far <= 0:
        raise ModelError("the model has no size")
    k = scale or radius / far
    if far * k > 79.5:
        raise ModelError("the model reaches %.0f units from the point it turns about, 79 at most" % (far * k))
    full = list(normals([[(mul(sub(q, mid), k), uv, n) for q, uv, n in t] for t in tri], math.cos(math.radians(crease))))
    result = build(full, paint) if len(full) <= 4 * MAX_FACES else None
    if not result or not fits(result, faces, paint):
        if paint:
            raise ModelError("a model with a picture on it can have %d faces and %d corners, this one has %d triangles: make it simpler first" % (faces, MAX_CORNERS, len(full)))
        if len(full) > 200000:
            raise ModelError("%d triangles are too many: make it simpler first" % len(full))
        number, places, given, t3 = {}, [], [], []
        for t in full:
            i = []
            for q, _, n in t:
                key = tuple(round(x, 3) for x in q)
                if key not in number:
                    number[key] = len(places)
                    places.append(q)
                    given.append([])
                i.append(number[key])
                if all(dot(n, g) < .99 for g in given[i[-1]]):
                    given[i[-1]].append(n)
            if len(set(i)) == 3:
                t3.append(i)
        want, angular = min(len(t3), 2 * faces), all(dot(t[0][2], t[k][2]) > .9999 for t in full for k in (1, 2))
        while True:
            p, left, own = simplify(places, t3, want)
            some = carry(p, left, own, places, given)
            if angular:                                       # it stays so: every face is flat
                some = [[(q, uv, norm(cross(sub(t[1][0], t[0][0]), sub(t[2][0], t[0][0])))) for q, uv, _ in t] for t in some]
            result = build(some, None)
            if fits(result, faces):
                break
            if want <= 8:
                raise ModelError("this model cannot be made simple enough")
            want -= max(2, want // 30)
        say("made simpler: %d triangles -> %d" % (len(full), len(left)))
    corners, out, convex, gaps = result
    if not out:
        raise ModelError("nothing is left of this model")
    if gaps:
        say("the surface has %d open edges: its inside is not drawn, so holes may show" % gaps)
    col = picture(paint, False) if paint else shiny(look) if look in LOOKS else picture(look, True)
    data = write(corners, out, convex, bool(paint), pack(col))
    head = HEAD.unpack_from(data)
    say("%d corners, %d faces%s%s" % (head[2], head[3], ", convex" if convex else "", ", flat" if head[4] & 4 else ""))
    return data


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("model")
    a.add_argument("out")
    a.add_argument("--look", default="brass", help="%s, or a square picture of a shiny ball" % ", ".join(LOOKS))
    a.add_argument("--paint", help="a square picture for the model's texture coordinates, instead of a reflection")
    a.add_argument("--faces", type=int, default=MAX_FACES, help="at most this many (up to %d); fewer are quicker" % MAX_FACES)
    a.add_argument("--crease", type=float, default=50, help="where the file has no normals: edges sharper than this many degrees stay edges, the others are rounded")
    a.add_argument("--header", help="also writes a C header")
    o = a.parse_args()
    try:
        if not 4 <= o.faces <= MAX_FACES:
            raise ModelError("--faces: 4 to %d" % MAX_FACES)
        data = convert(o.model, o.look, o.paint, o.faces, o.crease, say=print)
    except (ModelError, OSError) as e:
        sys.exit("make_model: %s" % e)
    with open(o.out, "wb") as f:
        f.write(data)
    if o.header:
        name = "".join(c if c.isalnum() else "_" for c in os.path.splitext(os.path.basename(o.header))[0])
        w = struct.unpack("<%dI" % (len(data) // 4), data)
        with open(o.header, "w", encoding="utf-8", newline="\n") as f:
            f.write("// Made by tools/make_model.py. Do not edit.\n#pragma once\n#include <stdint.h>\n#ifndef OZ_MODEL // where it goes: a section in the flash\n#define OZ_MODEL\n#endif\nstatic const uint32_t %s[%d] OZ_MODEL = {\n" % (name, len(w)))
            f.writelines("    %s,\n" % ", ".join("0x%08Xu" % x for x in w[i:i + 8]) for i in range(0, len(w), 8))
            f.write("};\n")
    print("%s: %d bytes" % (o.out, len(data)))


if __name__ == "__main__":
    main()
