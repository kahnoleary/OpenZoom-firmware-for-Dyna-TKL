#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Crashes the finished firmware in the simulator, and looks at what it does then (app/crash.h, docs/screen-restart.md).

    python simulate_crash.py openzoom_screen.elf"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m3sim import Sim  # noqa: E402

elf = sys.argv[1]
s = Sim(elf, skip=(".low", ".mill", ".fwup", ".scene"))
y, raw = s.sym, open(elf[:-4] + ".bin", "rb").read()
NOTE, WHY, AT, PC, CALLER = 0x1100E000 - 20, 0x8200, 0x364CA69D, 0x11001E38, 0x10012345
did, state = [], {"masked": 0, "lr": None}


class Restart(Exception):
    pass


def put(to, end, frm):
    s.ram[y[to] - s.base:y[end] - s.base] = raw[y[frm] - s.base:][:y[end] - y[to]]


def io(a, v):
    if a == 0xE000ED0C and v is not None:
        did.append("restart" if v == 0x05FA0004 else "WRONG %08x" % v)
        raise Restart
    if a == 0xE0001004:
        s.now += 4800000  # the cycle counter: 100 ms at every look
        return s.now & 0xFFFFFFFF
    return {0xE000ED28: WHY, 0xE000ED38: AT, 0xE000ED0C: 0}.get(a, 0xFFFFFFFF) if v is None else None


make0, wait = s.make, next(a for a in sorted(s.text) if a > y["fault_stop"] & ~1 and s.text[a][1] == "subs")


def make(at):
    f, meta, nxt = make0(at)
    if s.text[at][1] == "mrs":
        def f():
            s.R[3] = state["masked"]
            s.R[14] = s.R[14] if state["lr"] is None else state["lr"]
            return nxt
    if at == wait:
        def f():
            did.append("waits %.1f s" % (3 * s.R[1] / 48e6))  # 3 cycles a turn, at 48 MHz
            s.R[1], s.F["Z"] = 0, 1
            return nxt
    return f, meta, nxt


s.io, s.make = io, make
for n in ("clk_normal", "fl_switch"):
    s.hooks[y[n] & ~1] = lambda n=n: did.append(n)
s.hooks[y["delay_ms"] & ~1] = lambda: did.append(s.R[0])


def crash(ran=5000, before=0, sp=0x11007E00, masked=0, flash=0, fast=0, lr=None):
    """-> what it did, and the note: number, pc, why, address (None: no note)"""
    s.ram[:len(raw)] = raw
    put("__ram_start", "__ram_end", "__ram_load")
    s.ram[NOTE - s.base:NOTE - s.base + 20] = bytes(20)
    for name, v, n in (("fl_mode", fast, 1), ("bhk_flash", flash, 1), ("clk_mhz", 48, 4), ("ms_now", ran, 4), ("crash", before, 4)):
        s.wr(y[name], v, n)
    if 0x11000000 <= sp < 0x1100DF00:
        s.wr(sp + 24, PC, 4)  # the frame of the exception: where it was
    state.update(masked=masked, lr=lr)
    did.clear()
    try:
        s.call("fault_stop", 0, 0, 0, 0, sp=sp, limit=10**7)
    except Restart:
        pass
    long = sum(d for d in did if isinstance(d, int))
    w = [s.rd(NOTE + 4 * i, 4) for i in range(5)]
    return [d for d in did if isinstance(d, str)] + ["%d s" % (long // 1000)] * (long > 0), (w[0] & 255, *w[1:4]) if w[0] >> 8 == 0x435253 else None


bad = 0
for what, how, want in (
        ("a fault while drawing", dict(fast=1), (["clk_normal", "fl_switch", "restart"], (1, PC, WHY, AT))),
        ("the third in a row", dict(before=2), (["clk_normal", "restart"], (3, PC, WHY, AT))),
        ("after an hour", dict(before=2, ran=3600000), (["clk_normal", "restart"], (1, PC, WHY, AT))),
        ("the sixth", dict(before=5), (["clk_normal", "restart", "30 s"], (6, PC, WHY, AT))),
        ("with the stack gone", dict(sp=0x36000000), (["clk_normal", "restart"], (1, 0xFFFFFFFF, WHY, AT))),
        ("called, not a fault", dict(lr=CALLER), (["clk_normal", "restart"], (1, CALLER, WHY, AT))),
        ("while the flash is written", dict(flash=1, fast=1), (["waits 2.1 s", "restart"], None)),
        ("with the interrupts off", dict(masked=1), (["waits 2.1 s", "restart"], None))):
    got = crash(**how)
    ok = got == want
    bad += not ok
    print("%-28s %s %s" % (what, "right" if ok else "WRONG", "" if ok else "%s, not %s" % (got, want)))
used = []
s.hooks[y["th_use"] & ~1] = lambda: used.append(s.R[0])
for n, want in ((0, 0x106B0000), (2, 0x106B0000), (3, 0), (200, 0)):  # the stored theme, or none
    s.hooks[y["th_valid"] & ~1] = lambda: s.R.__setitem__(0, 1)
    s.wr(y["crash"], n, 4)
    used.clear()
    s.call("load_theme")
    ok = used == [want]
    bad += not ok
    print("%-28s %s" % ("a start after %d" % n, "right" if ok else "WRONG %s" % used))
sys.exit(bad != 0)
