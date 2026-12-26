#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs the module's machine code (sim_main.c) in m3sim.py: are the pixels right, and how many cycles does ARM's manual give for it?

    python simulate.py sim.elf expected.bin [--loops | --frames N]"""
import os
import random
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m3sim import Sim  # noqa: E402

NAMES = "empty c c4 pair jump short_c short short2 short_pair short_eight b_c b b_word".split()
LENGTHS = (1, 2, 3, 5, 7, 12, 20, 32, 45)


def want(name, n, uv, a, b, pic, src):
    if name.startswith("b"):
        return [pic[src[i]] for i in range(n)]
    out = []
    if name.startswith("short"):
        st = lambda s: ((s << 16) + (((s + 0x200000 & 0xFFFFFFFF) ^ 0x80000000) - 0x80000000 >> 22)) & 0xFFFFFFFF
        l, a, b = ((uv << 16) + (uv >> 22)) & 0xFFFFFFFF, st(a), st(b)
        for _ in range(n):
            out.append(pic[(l & 0x3E0) + (l >> 27)])
            l, a, b = l + a & 0xFFFFFFFF, b, a
        return out
    for _ in range(n):
        out.append(pic[(uv >> 27) << 5 | uv >> 11 & 31])
        uv, a, b = uv + a & 0xFFFFFFFF, b, a
    return out


def loops(s):
    rnd, bad = random.Random(5), 0
    pic = [rnd.getrandbits(16) for _ in range(1024)]
    at, line, src = s.sym["sim_pic"], s.sym["sim_line"], 0x11030000
    for i, v in enumerate(pic):
        s.wr(at + 2 * i, v, 2)
    nums = [rnd.randrange(1024) for _ in range(64)]
    for i, v in enumerate(nums):
        s.wr(src + 2 * i, v, 2)
    print("%-12s %7s %s   cycles a pixel, long spans (bus)" % ("loop", "bytes", " ".join("%5d" % n for n in LENGTHS)))
    order = sorted((v, k) for k, v in s.sym.items() if k.startswith("lp_"))
    size = {k: (order[i + 1][0] if i + 1 < len(order) else v) - v for i, (v, k) in enumerate(order)}
    base = {}
    for name in NAMES:
        row = {}
        for n in LENGTHS:
            tries = 6
            for t in range(tries):
                odd = 0 if name in ("b", "b_word") else t & 1
                uv, a, b = rnd.getrandbits(32), rnd.getrandbits(32), rnd.getrandbits(32)
                for i in range(-2, n + 6):
                    s.wr(line + 2 * (4 + i + odd), 0xDEAD, 2)
                s.call("lp_" + name, line + 2 * (4 + odd), n, src if name[0] == "b" else uv, a, b, at)
                got = [s.rd(line + 2 * (4 + i + odd), 2) for i in range(-2, n + 6)]
                if name != "empty" and got != [0xDEAD] * 2 + want(name, n, uv, a, b, pic, nums) + [0xDEAD] * 6:
                    bad += 1
                row[n] = row.get(n, 0) + s.cycles / tries
                bus = s.bus
        base = base or row
        print("%-12s %7d %s   %.2f (%.2f)" % (name, size["lp_" + name], " ".join("%5.0f" % (row[n] - base[n]) for n in LENGTHS), (row[45] - row[12]) / 33 if name in ("c", "short_c", "b_c") else
              (row[32] - row[12]) / 20, bus / 45))
    print("every loop gives the right pixels and writes nothing else" if not bad else "WRONG: %d" % bad)
    return bad


def frames(s, exp, count):
    return sum(_frames(s, exp, count, *way) for way in ((0, 0), (1, 0), (1, 1), (1, 2)))


def _frames(s, exp, count, asm, four):
    data, bad, W, H = open(exp, "rb").read(), 0, 172, 320
    one, ground = 4 + W * H * 2, b"\x82\x10" * W
    s.call("s_asm", asm, (1024, 1, 32768)[four])
    print("== %s, every fourth pixel %s" % (("all in C", "with r3_walk")[asm], ("where enlarged", "nowhere", "everywhere")[four]))
    for k in range(count):
        o, q = k % 3, (k % 3 + k // 3) % 4  # 12 are all of them
        d = data[(12 * four + 4 * o + q) * one:][:one]
        y0, y1 = struct.unpack("<2H", d[:4])
        s.call("s_set", o, q)
        s.hits.clear()
        t = {}
        ports = []
        s.call("s_corners"), t.update(corners=s.cycles), ports.append(s.port)
        s.call("s_faces"), t.update(faces=s.cycles), ports.append(s.port)
        r = s.call("s_range")
        if (r & 65535, r >> 16) != (y0, y1):
            bad += 1
        total, drawn, line = 0, 0, s.sym["sim_line"] - s.base
        for y in range(y0, y1):
            s.ram[line:line + 2 * W] = ground
            s.call("s_line", y)
            total += s.cycles
            ports.append(s.port)
            got, w = bytes(s.ram[line:line + 2 * W]), d[4 + 2 * W * y:][:2 * W]
            bad += got != w
            drawn += sum(w[i:i + 2] != b"\x82\x10" for i in range(0, 2 * W, 2))
        t["lines"] = total
        port = sum(ports)
        fn, part = sorted((v, k) for k, v in s.sym.items() if k.startswith(("r3_", "s_", "lp_"))), {}
        for a, c_ in s.hits.items():
            name = ([k for v, k in fn if v <= a] or ["?"])[-1].split(".")[0]
            part[name] = part.get(name, 0) + c_
        all_ = sum(t.values())
        print("%s, pose %d: %d pixels, %d cycles = %.1f a pixel, on the module about %.1f | %s" % (("ring", "crystal", "scene")[o], q, drawn, all_, all_ / drawn, port / drawn, ", ".join("%s %d (%.1f)" % (k, v, v / drawn) for k, v in sorted(part.items(), key=lambda z: -z[1]) if v > 99)))
    print("the lines are those of the PC" if not bad else "WRONG: %d lines" % bad)
    return bad


if __name__ == "__main__":
    sim = Sim(sys.argv[1])
    n = int(sys.argv[sys.argv.index("--frames") + 1]) if "--frames" in sys.argv else 0
    sys.exit(bool(frames(sim, sys.argv[2], n) if n else loops(sim)))
