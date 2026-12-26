#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The assembly against the C code, both as the module's compiler makes them, in random views: any turn, size and place, also half outside the picture, painted
models, parts of a picture. Every line and the state between the lines' events must be the same.      python compare.py sim.elf SEED VIEWS"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m3sim import Sim  # noqa: E402

s, rnd, bad, px, cut, dropped = Sim(sys.argv[1]), random.Random(int(sys.argv[2])), 0, 0, 0, 0
line, obj, ground = s.sym["sim_line"], s.sym["sh_obj"], b"\x82\x10" * 172


def draw(asm):
    global cut
    s.call("s_asm", asm, 1024)
    s.call("s_corners"), s.call("s_faces")
    r, out = s.call("s_range"), []
    for y in range(r & 65535, r >> 16):
        s.ram[line - s.base:line - s.base + 344] = ground
        s.call("s_line", y)
        out.append(bytes(s.ram[line - s.base:line - s.base + 344]))
    return r, out


for view in range(int(sys.argv[3])):
    what = rnd.choice((0, 1, 2, 2))
    s.call("s_set", what, rnd.randrange(4))
    painted = rnd.random() < .3
    for m in (0, 2, 3):  # models with directions at the corners
        s.wr(s.sym["r3d_model"] + 20 * m + 17, int(painted), 1)
    for o in range(5 if what == 2 else 1):
        at = obj + 40 * o
        a, b, c, d = (rnd.gauss(0, 1) for _ in range(4))  # any turn: a quaternion
        n = (a * a + b * b + c * c + d * d) ** .5
        a, b, c, d = a / n, b / n, c / n, d / n
        m = (1 - 2 * (c * c + d * d), 2 * (b * c - a * d), 2 * (b * d + a * c), 2 * (b * c + a * d), 1 - 2 * (b * b + d * d), 2 * (c * d - a * b), 2 * (b * d - a * c), 2 * (c * d + a * b), 1 - 2 * (b * b + c * c))
        for i, v in enumerate(m):
            s.wr(at + 8 + 2 * i, round(v * 16384) & 65535, 2)
        far = 40 if view & 1 else 0  # every second view: anywhere
        for i in range(3):
            v = s.rd(at + 26 + 2 * i, 2)
            s.wr(at + 26 + 2 * i, v + 16 * rnd.randint(-far, far) & 65535, 2)
        s.wr(at + 32, rnd.choice((256, 256, 100, 200, 300)), 2)
        s.wr(at + 34, rnd.randrange(5) if what == 2 else 0, 1)
    one, two = draw(0), draw(1)
    if one != two:
        bad += 1
        print("view %d differs: object %d, painted %d, lines %s" % (view, what, painted, [i for i, (p, q) in enumerate(zip(one[1], two[1])) if p != q][:8]))
    px += sum(v[i:i + 2] != b"\x82\x10" for v in two[1] for i in range(0, 344, 2))
print("%d views, %d pixels: %s" % (int(sys.argv[3]), px, "the assembly is the C code" if not bad else "%d WRONG" % bad))
sys.exit(bad > 0)
