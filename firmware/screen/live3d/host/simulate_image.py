#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs the tournament's own commands (l3d.h) from the finished firmware in the simulator: do they find their code, do the sums agree, what is to be expected?

    python simulate_image.py screen_l3d_local.elf loops          all inner loops
    python simulate_image.py screen_l3d_local.elf 50 58          pictures, by the command's number (hexadecimal)
    python simulate_image.py screen_l3d_local.elf show 2 FILE [N]   picture N, or the first, of 0 to 3 (ring, crystal, scene, model file) as it goes to the display, to FILE (ppm)
    python simulate_image.py screen_l3d_local.elf refresh 0 2 11 pictures with so many ms of other work before each: is a refresh missed, does the display's reading cross the writing?"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m3sim import Sim  # noqa: E402

elf, what = sys.argv[1], sys.argv[2:]
group = ".l3b" if what[0] == "loops" else ".l3a"
s = Sim(elf, skip=(group,))
y = s.sym
raw = open(elf[:-4] + ".bin", "rb").read()  # as it lies in the flash, both groups
s.ram[:len(raw)] = raw
n = y["__ram_end"] - y["__ram_start"]
s.ram[y["__ram_start"] - s.base:y["__ram_end"] - s.base] = raw[y["__ram_load"] - s.base:][:n]
regs, sent, fixed = {}, [], {}
src_c = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "app", "screen.c")).read()


def const(name):
    v = re.search(r"#define %s \(?([^/\n]*?)\)?\s*(?://.*)?$" % name, src_c, re.M)[1]
    return sum(int(p.strip().rstrip("UL"), 0) if re.match(r"\s*0?x?[0-9]", p) else const(p.strip()) for p in v.split("+"))


DMA, CHEN, PINS = const("DMA_BASE"), const("DMA_CHEN"), const("GPIO_BASE")
CH0, CH1 = const("DMA_CH0"), DMA + 0x58
fixed[const("SSI_SR")] = 6
REFRESH = 1597440  # cycles, 16.64 ms at 96 MHz
started = []  # when each line of a picture went out
BUS = 3030  # cycles the display's bus takes for a line: 10.1 ms for all 320, measured with an object that is drawn quickly


def io(a, v):
    if a == 0xE0001004:
        return s.now & 0xFFFFFFFF
    if v is None and a in fixed:
        return fixed[a]
    if v is not None:
        regs[a] = v
        if a == CHEN and v == 0x202:
            src, dst, words = (regs[CH1 + k] for k in (0, 8, 0x1C))
            for i in range(words):
                s.wr(dst + 4 * i, s.rd(src + 4 * i, 4), 4)
        elif a == CHEN and v == 0x101:
            src, words = regs[CH0], regs[CH0 + 0x1C]
            sent.extend(s.rd(src + 2 * i, 2) for i in range(2 * words))
            started.append(s.now)
            regs["busy"] = s.now + BUS
        return None
    if a == PINS:
        return 8 if s.now % REFRESH < 30000 else 0
    if a == CHEN:
        return int(s.now < regs.get("busy", 0))
    return regs.get(a, 0)


s.io = io
for name in ("uart_rx_poll", "tick_poll"):
    s.hooks[y[name] & ~1] = lambda: None
for name, v in (("rest_ok", 1), ("ble_psram_ok", 1), ("clk_mhz", 96), ("power_on", 1)):
    s.wr(y[name], v, 4 if name == "clk_mhz" else 1)
name = next(k for k in y if k.startswith("l3_command"))
NAMES = "empty c c4 pair jump short_c short short2 short_pair short_eight b_c b b_word".split()
bad = 0


def edge():  # l3_edge_of_refresh, without going through all the waiting
    s.now += REFRESH - s.now % REFRESH
    s.R[0] = 1


s.hooks[y["l3_edge_of_refresh"] & ~1] = edge
OB = int(os.environ.get("OBJECT", 2))
if what[0] == "refresh":  # `refresh MS [MS ..]`: pictures with so much other work before each. Is one late, does the display's reading cross the writing?
    bad = s.call(name, 0x84 | OB, 0x1103E000, limit=100000000)
    step, shown = next(k for k in y if k.startswith("l3_step")), []
    for ms in what[1:]:
        s.now += int(float(ms) * 96000)
        started.clear()
        s.call(step, limit=60000000)
        a = started[0] // REFRESH
        # which line the display reads while line i is written: once it is ahead it must stay ahead until the next reading begins, and that one must stay behind
        cross = sum(1 for i, t in enumerate(started) if ((t - a * REFRESH) * 320 // REFRESH <= i if t // REFRESH == a else (t % REFRESH) * 320 // REFRESH >= i))
        shown.append(a)
        bad += cross
        print("%5s ms of other work: starts %.2f ms after signal %d, ends after %.2f, crossed on %d lines" % (ms, started[0] % REFRESH / 96000, a, (started[-1] - a * REFRESH) / 96000, cross), flush=True)
    print("refreshes missed: %d by the firmware's count, longest other work %d us" % (s.rd(y["l3_out"] + 40, 4), s.rd(y["l3_out"] + 44, 4)))
    sys.exit(bad > 0)
if what[0] == "show":
    ob = int(what[1])
    bad = s.call(name, 0x84 | ob, 0x1103E000, limit=100000000)
    if len(what) > 3:
        s.wr(y["l3_ms"], 17 * (int(what[3]) - 1), 4)
    s.call(next(k for k in y if k.startswith("l3_step")), limit=60000000)
    print("status %d, %d pixels sent, left %d, drawing %d us, dropped %d" % (bad, len(sent), s.rd(y["l3_left"], 2), s.rd(y["l3_out"] + 4, 4), s.rd(y["l3_out"] + 36, 4)))
    rgb = bytearray()
    for v in (sent[172 * x + r] for r in range(172) for x in range(320)):  # a line of the panel is a column
        rgb += bytes((v >> 11 << 3, (v >> 5 & 63) << 2, (v & 31) << 3))
    open(what[2], "wb").write(b"P6 320 172 255\n" + rgb)
    sys.exit(bad or len(sent) != 320 * 172)
for t in [k | b << 4 for b in (0, 3) for k in range(13)] if what[0] == "loops" else [int(w, 16) for w in what]:
    st = s.call(name, t, 0x1103E000, limit=60000000)
    out = [s.rd(y["l3_out"] + 4 * i, 4) for i in range(12)]
    bad += st != 0
    if t < 0x40:
        print("%02X %-12s status %d, cycles for 1, 3, 6, 12, 31 pixels: %s" % (t, NAMES[t & 15], st, " ".join("%4d" % v for v in out[:5])), flush=True)
    else:
        print("%02X status %d, %d cycles (corners %d, faces %d, lines %d), right %d of 15" % (t, st, out[0], out[2], out[3], out[4], out[5]), flush=True)
sys.exit(bad > 0)
