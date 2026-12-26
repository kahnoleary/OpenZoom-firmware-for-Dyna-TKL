#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the vase of the demo as an .obj file, for tools/make_model.py.   demo_vase.py OUT.obj"""
import math
import sys

PROFILE = ((.45, -1.2), (.5, -1.1), (.75, -.6), (.8, -.2), (.62, .3), (.35, .65), (.3, .9), (.42, 1.1), (.36, 1.1), (.24, .9), (.26, .6))  # radius, height
N = 24
with open(sys.argv[1], "w") as f:
    for r, y in PROFILE:
        for i in range(N):
            f.write("v %f %f %f\n" % (r * math.cos(2 * math.pi * i / N), y, r * math.sin(2 * math.pi * i / N)))
    f.write("v 0 -1.2 0\nv 0 0.5 0\n")
    for k in range(len(PROFILE) - 1):
        for i in range(N):
            a, b = k * N + i + 1, k * N + (i + 1) % N + 1
            f.write("f %d %d %d\nf %d %d %d\n" % (a, b + N, b, a, a + N, b + N))
    n, last = len(PROFILE) * N, (len(PROFILE) - 1) * N
    for i in range(N):
        f.write("f %d %d %d\nf %d %d %d\n" % (n + 1, i + 1, (i + 1) % N + 1, n + 2, last + (i + 1) % N + 1, last + i + 1))
