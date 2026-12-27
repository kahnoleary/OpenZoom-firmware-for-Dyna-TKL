#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Plays a theme with live 3D objects (app/scene.h) in the finished firmware, in the simulator, and compares every picture with the PC's (test/scene_host.c).

    python simulate_scene.py openzoom_screen.elf THEME.ozt PICTURES.raw [how many]     PICTURES.raw: from `scene_host play THEME.ozt PICTURES.raw MS`

The theme has no other widgets than the film and the scene. The cycles are the simulator's forecast (m3sim.py): memory that never waits, so a lower bound for
what lies in the flash and the PSRAM."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m3sim import Sim  # noqa: E402

elf, theme, pics = sys.argv[1], open(sys.argv[2], "rb").read(), open(sys.argv[3], "rb").read()
some = int(sys.argv[4]) if len(sys.argv) > 4 else 4
s = Sim(elf, skip=(".low", ".mill", ".fwup"))
y, raw = s.sym, open(elf[:-4] + ".bin", "rb").read()
s.ram[:len(raw)] = raw
s.ram[y["__ram_start"] - s.base:y["__ram_end"] - s.base] = raw[y["__ram_load"] - s.base:][:y["__ram_end"] - y["__ram_start"]]
s.ram[y["__scene_start"] - s.base:0x1100E000 - s.base] = b"\xA5" * (0x1100E000 - y["__scene_start"])  # low_scene has to bring it
AT, PS = 0x106B0000, 0x22000000
s.ram[AT - s.base:AT - s.base + len(theme)] = theme
psram, regs = bytearray(b"\x5A" * 0x200000), {}


def io(a, v):
    if PS <= a < PS + len(psram):
        n = io.n
        if v is None:
            return int.from_bytes(psram[a - PS:a - PS + n], "little")
        psram[a - PS:a - PS + n] = (v & (1 << 8 * n) - 1).to_bytes(n, "little")
        return None
    if a == 0xE0001004:
        return s.now & 0xFFFFFFFF
    if v is None:
        return regs.get(a, 0)
    regs[a] = v
    return None


s.io = io
rd, wr = Sim.rd, Sim.wr


def sized(f):
    def g(self, a, *r):
        io.n = r[-1]
        return f(self, a, *r)
    return g


Sim.rd, Sim.wr = sized(rd), sized(wr)
lcd, now, strips = bytearray(2 * 320 * 172), [0], [0]


def send():
    p = s.R[0]
    lcd[344 * now[0]:344 * (now[0] + 4)] = s.ram[p - s.base:p - s.base + 1376]
    now[0] += 4
    strips[0] += 1


def line():
    now[0] = s.R[0]


def nothing():
    pass


for name, f in (("uart_rx_poll", nothing), ("tick_poll", nothing), ("fm_begin", nothing), ("fm_end", nothing), ("fm_pace", nothing), ("low_film", nothing), ("film_between", nothing), ("fm_line", line), ("fm_send", send)):
    s.hooks[y[name] & ~1] = f
for name, v, n in (("rest_ok", 1, 1), ("ble_psram_ok", 1, 1), ("clk_mhz", 96, 4), ("power_on", 1, 1), ("fast_mode", 7, 1), ("low_has", 3, 1)):
    s.wr(y[name], v, n)
if not s.call("th_valid", AT, len(theme), limit=10**9):
    sys.exit("the firmware refuses the theme")
s.call("th_use", AT, len(theme), limit=10**9)
refresh, bad = next(k for k in y if k.startswith("fm_refresh")), 0
for i in range(some + 1):
    strips[0] = 0
    s.call(refresh, 0, 1, 16633, 0, limit=10**9)     # the times of film_task.h: the compiler knows there are only two
    if i:  # the first one is not in the file
        far = min(sum(lcd[k:k + 2] != want[k:k + 2] for k in range(0, len(lcd), 2)) for want in (pics[j * len(lcd):(j + 1) * len(lcd)] for j in (i - 1, i)))  # its clock may be a step ahead
        bad += far
        print("picture %d: %d pixels differ, %d strips, %.2f ms" % (i, far, strips[0], s.cycles / 96000), flush=True)
sys.exit(bad > 0)
