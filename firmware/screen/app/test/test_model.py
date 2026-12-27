# SPDX-License-Identifier: GPL-3.0-or-later
"""The converter (tools/make_model.py), the C reader of its files and the camera. Models are made here. Needs a PC gcc (HOSTCC)."""
import math
import os
import struct
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../../../tools"))
import make_model as mm  # noqa: E402

CHECK = r"""
#include <stdio.h>
#include <stdlib.h>
#include "r3d_model.h"
#include "r3d_camera.h"
int main(int ac, char **av) {
    static uint32_t blob[1 << 14]; struct r3_model o; const uint16_t *pic; struct r3_camera c; int16_t m[9];
    for (int i = 1; i < ac; i++) {
        FILE *f = fopen(av[i], "rb"); struct r3_object b = {0}; uint32_t n = (uint32_t)fread(blob, 1, sizeof blob, f), r = r3_open(&o, &pic, blob, n), bad = 0; fclose(f);
        int32_t lo = 1 << 20, hi = -(1 << 20);
        for (int k = 0; r && k < 4000; k++) { // everywhere the camera can go: nothing outside the window, the turn stays a turn
            if (!k) r3_camera_new(&c, r, 80);
            if (!(k % 7)) { r3_camera_orbit(&c, rand() % 60000 - 30000, rand() % 20000 - 10000); r3_camera_zoom(&c, rand() % 300 - 100); }
            r3_camera_step(&c, (uint32_t)(5 + rand() % 60), m);
            for (int a = 0; a < 3; a++) for (int b = a; b < 3; b++) {
                int32_t d = (m[a * 3] * m[b * 3] + m[a * 3 + 1] * m[b * 3 + 1] + m[a * 3 + 2] * m[b * 3 + 2]) >> 14;
                bad += abs(d - (a == b ? 16384 : 0)) > 12;
            }
            b.model = &o; b.pic = pic; b.size = 256; for (int a = 0; a < 9; a++) b.turn[a] = m[a];
            r3_corners(&b, 1, 80 * 16, 80 * 16); if (r3.dropped) bad += 1000;
            for (int j = 0; j < o.corners; j++) { int x = R3_X(R3_XY(j)), y = R3_Y(R3_XY(j)); x = x < y ? x : y; lo = x < lo ? x : lo; x = R3_X(R3_XY(j)) > R3_Y(R3_XY(j)) ? R3_X(R3_XY(j)) : R3_Y(R3_XY(j)); hi = x > hi ? x : hi; }
        }
        printf("%u %u %d %d\n", r, bad, (int)lo, (int)hi);
    }
    // the same movement at 30 and at 60 pictures a second
    int32_t end[2];
    for (int s = 0; s < 2; s++) { r3_camera_new(&c, 70, 80); c.idle = 0; r3_camera_orbit(&c, 16384, 0); for (int k = 0; k < 15 << s; k++) r3_camera_step(&c, 33u >> s, m); end[s] = c.turn >> 8; }
    printf("%d %d\n", (int)end[0], (int)end[1]);
    return 0;
}
"""


def ring(n, m):
    v = [((1 + .4 * math.cos(b)) * math.cos(a), (1 + .4 * math.cos(b)) * math.sin(a), .4 * math.sin(b)) for a in (2 * math.pi * i / n for i in range(n)) for b in (2 * math.pi * j / m for j in range(m))]
    f = []
    for i in range(n):
        for j in range(m):
            a, b, c, d = i * m + j, (i + 1) % n * m + j, (i + 1) % n * m + (j + 1) % m, i * m + (j + 1) % m
            f += [(a, b, c), (a, c, d)]
    return v, f


def obj(v, f):
    return "".join("v %f %f %f\n" % x for x in v) + "".join("f %d %d %d\n" % tuple(i + 1 for i in t) for t in f)


def glb(v, f, node):
    import json
    a, b = b"".join(struct.pack("<3f", *x) for x in v), b"".join(struct.pack("<3H", *t) for t in f)
    b += bytes(-len(b) & 3)
    j = json.dumps({"scenes": [{"nodes": [0]}], "nodes": [dict(node, mesh=0)], "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}], "buffers": [{"byteLength": len(a + b)}],
                    "bufferViews": [{"buffer": 0, "byteLength": len(a)}, {"buffer": 0, "byteOffset": len(a), "byteLength": len(b)}],
                    "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(v), "type": "VEC3"}, {"bufferView": 1, "componentType": 5123, "count": 3 * len(f), "type": "SCALAR"}]}).encode()
    j += b" " * (-len(j) & 3)
    return struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(a + b)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(a + b), b"BIN\0") + a + b


CUBE = "".join("v %d %d %d\n" % (x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)) + "vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\n" + "".join(
    "f " + " ".join("%d/%d" % (k, i + 1) for i, k in enumerate(t)) + "\n" for t in ((1, 2, 4, 3), (5, 7, 8, 6), (1, 5, 6, 2), (3, 4, 8, 7), (1, 3, 7, 5), (2, 6, 8, 4)))


def outward(data):
    """Volume by the faces, in units^3: above 0 when every face looks outwards (z away, so the order on the display is turned)."""
    h = mm.HEAD.unpack_from(data)
    s = lambda x, n: x - (1 << n) if x >> n - 1 else x  # noqa: E731
    p = []
    for i in range(h[2]):
        a, b = struct.unpack_from("<II", data, h[7] + 8 * i)
        p.append((s(a & 4095, 12) / 16, s(a >> 12 & 4095, 12) / 16, s(b & 4095, 12) / 16))
    total = 0
    for i in range(h[3]):
        c = data[h[8] + 8 * i:h[8] + 8 * i + 4]
        for t in ((0, 1, 2), (0, 2, 3)):
            q = [p[c[k]] for k in t]
            total -= mm.dot(q[0], mm.cross(q[1], q[2])) / 6
    return total


@pytest.fixture(scope="module")
def models(tmp_path_factory):
    d = tmp_path_factory.mktemp("m")
    files = {"ring.obj": obj(*ring(15, 8)).encode(), "big.obj": obj(*ring(48, 24)).encode(), "cube.obj": CUBE.encode(),
             "ring.glb": glb(*ring(15, 8), {"translation": [5, 6, 7], "scale": [2, 2, 2]}), "mirror.glb": glb(*ring(15, 8), {"scale": [-1, 1, 1]})}
    out = {}
    for name, data in files.items():
        (d / name).write_bytes(data)
        out[name] = mm.convert(str(d / name))
        (d / (name + ".ozm")).write_bytes(out[name])
    return d, out


def test_format(models):
    for name, data in models[1].items():
        magic, size, corners, faces, flags, log2, radius, a, b, c, own = mm.HEAD.unpack_from(data)
        assert magic == b"OZM1" and size == len(data) and not size & 3 and not (a | b | c | own) & 3 and log2 == 5
        assert 0 < corners <= 128 and 0 < faces <= 127 and radius <= 71
        assert c + 2 * (33 * 32 + 1) <= size
        assert flags == (5 if name == "cube.obj" else 0) and (own + 4 * faces == size if flags & 4 else own == 0), name
        for i in range(faces):  # closed: something lies behind every edge; a single triangle has no fourth one
            c, n = data[b + 8 * i:b + 8 * i + 4], data[b + 8 * i + 4:b + 8 * i + 8]
            assert [k for k in range(4) if n[k] == mm.NONE] == ([2] if c[2] == c[3] else []), name
        assert outward(data) > 0, name
    cube = mm.HEAD.unpack_from(models[1]["cube.obj"])
    assert (cube[2], cube[3]) == (8, 6) and abs(outward(models[1]["cube.obj"]) - (2 * 70 / 3 ** .5) ** 3) < 4000


def test_same_model_both_ways(models):
    m = models[1]
    a, b = mm.HEAD.unpack_from(m["ring.obj"]), mm.HEAD.unpack_from(m["ring.glb"])
    assert a[2:4] == b[2:4] == (120, 120)
    va, vb = outward(m["ring.obj"]), outward(m["ring.glb"])
    assert abs(va - vb) < va / 100
    assert abs(outward(m["big.obj"]) / (2 * math.pi ** 2 * 50 * 20 ** 2) - 1) < .1  # a tenth of the ring's true volume


def boxes(n):
    """n blocks side by side, each a little higher than the one before."""
    v, f = [], []
    for i in range(n):
        k, h = len(v), 1 + .2 * i
        v += [(2 * i + x, y * h, z) for x in (0, 1) for y in (0, 1) for z in (0, 2)]
        f += [tuple(k + j for j in t) for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)) for t in (q[:3], (q[0], q[2], q[3]))]
    return v, f


def test_flat_faces_share_corners(tmp_path):
    """An angular model that fits is not made simpler, and one that is too large keeps as many faces as there is room for."""
    head = {}
    for name, model in (("ring", ring(15, 8)), ("fits", boxes(12)), ("large", boxes(24))):
        (tmp_path / (name + ".obj")).write_text(obj(*model))
        said = []
        head[name] = mm.HEAD.unpack_from(mm.convert(str(tmp_path / (name + ".obj")), crease=.02, say=said.append))
        assert any("simpler" in s for s in said) == (name == "large"), said
    assert head["ring"][2:5] == (120, 120, 4)
    assert head["fits"][2:4] == (96, 72) and head["fits"][4] & 4
    assert head["large"][4] & 4 and head["large"][2] <= 128 and head["large"][3] > 60, head["large"]


def test_bad_files(tmp_path):
    good = glb(*ring(6, 4), {})
    bad = {"a.obj": b"v 0 0 0\nf 1 2 3\n", "b.obj": b"", "c.obj": b"v 0 0 0\nv 0 0 0\nv 0 0 0\nf 1 2 3\n", "d.glb": b"glTF", "e.glb": good[:200], "f.glb": good.replace(b'"count": 24', b'"count": 99'),
           "g.stl": b"solid", "h.obj": b"v nan 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n"}
    for name, data in bad.items():
        (tmp_path / name).write_bytes(data)
        with pytest.raises(mm.ModelError):
            mm.convert(str(tmp_path / name))
    (tmp_path / "ring.obj").write_text(obj(*ring(6, 4)))
    with pytest.raises(mm.ModelError):  # no texture coordinates
        mm.convert(str(tmp_path / "ring.obj"), paint="x.png")


def test_reader_and_camera(models):
    d, out = models
    (d / "check.c").write_text(CHECK)
    exe = str(d / "check.exe")
    subprocess.run([os.environ.get("HOSTCC", "gcc"), "-O2", "-w", "-I", os.path.join(HERE, "../../live3d"), "-o", exe, str(d / "check.c")], check=True)
    good = [str(d / (n + ".ozm")) for n in out]
    data, broken = bytearray(out["ring.obj"]), []
    face = mm.HEAD.unpack_from(data)[8]
    for i, (at, v) in enumerate(((0, 0), (4, 255), (8, 200), (10, 200), (12, 4), (13, 6), (14, 81), (14, 20), (16, 2), (17, 255), (23, 255), (24, 1), (face, 120), (face + 4, 240), (28, 4), (12, 4), (33, 0x07))):
        b = bytearray(data)
        b[at] = v
        (d / ("bad%d" % i)).write_bytes(b)
        broken.append(str(d / ("bad%d" % i)))
    for n in (0, 31, 32, len(data) - 1):
        (d / ("short%d" % n)).write_bytes(data[:n])
        broken.append(str(d / ("short%d" % n)))
    flat = out["cube.obj"]
    for i, (at, v) in enumerate(((12, 1), (28, 1), (29, 255), (28, flat[28] + 4 & 255))):
        b = bytearray(flat)
        b[at] = v
        (d / ("flat%d" % i)).write_bytes(b)
        broken.append(str(d / ("flat%d" % i)))
    lines = [[int(x) for x in s.split()] for s in subprocess.run([exe] + good + broken, check=True, capture_output=True, text=True).stdout.splitlines()]
    for name, (radius, bad, lo, hi) in zip(out, lines):
        assert radius and not bad and lo >= 2 * 16 and hi <= 158 * 16, (name, radius, bad, lo, hi)
    for name, v in zip(broken, lines[len(good):-1]):
        assert v[0] == 0, name
    assert abs(lines[-1][0] - lines[-1][1]) < 16384 / 50  # within 2 % of the way
