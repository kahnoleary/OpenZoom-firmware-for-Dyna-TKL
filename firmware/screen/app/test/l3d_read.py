#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Asks the tournament build (../../live3d/l3d.h) to run its tests on the module and prints the results. Over the keyboard's cable; close the PC app first.
It writes nothing to the module.

    python firmware/screen/app/test/l3d_read.py               pictures, then ring, crystal, scene and a model file on the display. About a minute; --loops adds the inner loops
    python firmware/screen/app/test/l3d_read.py --bluetooth   pictures and display once more with a Bluetooth connection from this PC
    python firmware/screen/app/test/l3d_read.py --show        only the display
    python firmware/screen/app/test/l3d_read.py --play        all four in turn until --stop

Options: --save FILE (all numbers as JSON; no names, keys or texts in it)."""
import argparse
import asyncio
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "pc-app"))

LOOPS = "empty c c4 pair jump short_c short short2 short_pair short_eight b_c b b_word".split()
LENGTHS = (1, 3, 6, 12, 31)
BANKS = ("everything in one RAM", "reflection in the other RAM", "line in the other RAM", "reflection and line there")
WHAT = ("ring", "crystal", "scene")
# Pixels covered in each pose (live3d/host/simulate.py)
PIXELS = (7999, 7604, 8287, 9084, 6170, 6074, 6380, 6456, 8493, 6538, 9173, 8677)
SHOW = ((0x80, "ring, 30 a second"), (0x82, "scene, 30 a second"), (0x84, "ring, 60 a second"), (0x85, "crystal, 60 a second"), (0x86, "scene, 60 a second"), (0x87, "vase from a file, 60"))
STATUS = {1: "refused", 4: "WRONG PIXELS"}


class Screen:
    def __init__(self):
        from openzoom_app import hid, oza
        self.oza = oza
        path = hid.find_raw_path()
        if not path:
            raise SystemExit("Keyboard not found (USB cable).")
        self.link = oza.UsbLink(hid.Transport(path))
        if not oza.is_openzoom_screen(self.link):
            raise SystemExit("The screen does not answer as OpenZoom firmware. Is the PC app closed?")

    def ask(self, *payload):  # -> status, value
        for _ in range(5):
            try:
                st = self.oza._status(self.link.request(self.oza.CMD_FAST, bytes((0, 0xF1) + payload), timeout=3.0))
            except self.oza.LinkTrouble:
                self.link.settle()
                continue
            if st:
                return st
        raise SystemExit("The screen did not answer.")

    def out(self, n):
        return [self.ask(0xC0 + i)[1] for i in range(n)]


class Radio:
    """One Bluetooth connection to the screen, a question a second, on a thread of its own."""

    def __init__(self):
        from openzoom_app import ble_link as B, ble_provision as P
        self.B, self.key, self.link, self.on, self.pings = B, P.KeyStore().load_active(), None, True, 0
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()

    def run(self, job, timeout=60):
        return asyncio.run_coroutine_threadsafe(job, self.loop).result(timeout)

    def open(self):
        if self.key is None:
            return "this PC is not paired with the screen"

        async def go():
            link = self.B.BleLink(self.B.BleakTransport(self.B.DEFAULT_NAME, None), self.key)
            await link.connect()
            await link.negotiate()
            return link
        why = None
        for _ in range(3):
            try:
                self.link = self.run(go())
                threading.Thread(target=self.busy, daemon=True).start()
                return None
            except Exception as e:
                why = type(e).__name__
                time.sleep(3)
        return why

    def busy(self):
        while self.on:
            try:
                self.run(self.link.ping(b"x" * 100), 10)
                self.pings += 1
            except Exception:
                pass
            time.sleep(1)

    def close(self):
        self.on = False
        if self.link:
            try:
                self.run(self.link.close(), 10)
            except Exception:
                pass


def loops(s, res):
    for bank, where in enumerate(BANKS):
        print("\nInner loops, cycles, middle of 15 (slowest), %s, code in the 8 KB" % where)
        print("  %-12s %s   a pixel, 12 to 31" % ("", " ".join("%10s" % ("%d px" % n) for n in LENGTHS)))
        base = None
        for k, name in enumerate(LOOPS):
            st, _ = s.ask(bank << 4 | k)
            if st == 1:
                raise SystemExit("Refused: is the screen on, and is this the tournament firmware?")
            v = s.out(10)
            base = base or v[0]  # the empty loop: the call and the clock
            v = [x - base for x in v]
            res["loops"].append({"loop": name, "bank": bank, "status": st, "middle": v[:5], "slowest": v[5:]})
            print("  %-12s %s   %5.2f  %s" % (name, " ".join("%4d (%3d)" % (v[i], v[5 + i]) for i in range(5)), (v[4] - v[3]) / 19, STATUS.get(st, "")), flush=True)


def pictures(s, res, radio):
    print("\nWhole pictures, cycles, middle of 15 (slowest)%s" % (", Bluetooth connected" if radio else ""))
    ways = (("fourth where enlarged", 1), ("every second pixel", 0), ("every fourth pixel", 2), ("as the first, DMA on", 3))
    for pose in range(12):
        name = "%s %d" % (WHAT[pose >> 2], pose & 3)
        s.ask(0x90 | pose)
        start = s.out(6)[4]
        for way, w in ways:
            st, _ = s.ask(0x40 | w << 4 | pose)
            v = s.out(6)
            res["pictures"].append({"pose": name, "way": way, "status": st, "bluetooth": bool(radio), "total": v[0], "slowest": v[1], "corners": v[2], "faces": v[3], "lines": v[4],
                                    "starts": start, "right": v[5], "pixels": PIXELS[pose]})
            print("  %-10s %-24s %7d (%7d) = %5.1f a pixel | corners %5d, faces %5d, starting faces %5d, spans %6d  %s" % (
                name, way, v[0], v[1], v[0] / PIXELS[pose], v[2], v[3], start, v[4] - start, STATUS.get(st, "")), flush=True)


def show(s, res, radio, what=SHOW):
    print("\nOn the whole display, 320 x 172, 512 pictures each%s. Please watch." % (", Bluetooth connected" if radio else ""))
    for n, name in what:
        st, _ = s.ask(n)
        if st:
            print("  %s: refused" % name)
            continue
        t0 = time.monotonic()
        while s.ask(0xFF)[1]:
            time.sleep(1)
            if time.monotonic() - t0 > 60:
                raise SystemExit("The pictures do not end.")
        v = s.out(12)
        d = max(v[0], 1) * 1000.0
        res["show"].append({"what": name, "bluetooth": bool(radio), "pictures": v[0], "draw_us": v[1], "draw_max_us": v[2], "send_us": v[3], "send_max_us": v[4],
                            "wait_backdrop_us": v[5], "wait_display_us": v[6], "no_signal": v[7], "gap_max_us": v[8], "dropped": v[9], "missed": v[10], "other_max_us": v[11]})
        print("  %-22s %d pictures, %d REFRESHES MISSED, other work up to %.1f ms | drawing %5.2f ms (longest %5.2f), first to last line %5.2f (%5.2f), of it waiting: backdrop %5.2f, display %5.2f | longest time between two pictures %.1f ms%s" % (
            name, v[0], v[10], v[11] / 1e3, v[1] / d, v[2] / 1e3, v[3] / d, v[4] / 1e3, v[5] / d, v[6] / d, v[8] / 1e3, (", no refresh signal %d times" % v[7] if v[7] else "") + (", DROPPED %d" % v[9] if v[9] else "")), flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--bluetooth", action="store_true")
    a.add_argument("--show", action="store_true")
    a.add_argument("--loops", action="store_true")
    a.add_argument("--play", action="store_true")
    a.add_argument("--stop", action="store_true")
    a.add_argument("--save")
    a = a.parse_args()
    s, res, radio = Screen(), {"loops": [], "pictures": [], "show": []}, None
    if a.play or a.stop:
        st, _ = s.ask(0x8E if a.play else 0x8F)
        time.sleep(2)
        left, n = s.ask(0xFF)[1], s.ask(0xC0)[1]
        time.sleep(1)
        print("Status %d, %s, %d pictures in the last second." % (st, "playing" if left else "stopped", s.ask(0xC0)[1] - n))
        return
    try:
        if a.bluetooth:
            radio = Radio()
            why = radio.open()
            if why:
                raise SystemExit("No Bluetooth connection: %s" % why)
        elif a.loops:
            loops(s, res)
        if not a.show:
            pictures(s, res, radio)
        show(s, res, radio)
        if radio:
            print("Bluetooth questions answered meanwhile: %d" % radio.pings)
    finally:
        if radio:
            radio.close()
        if a.save:
            with open(a.save, "w") as f:
                json.dump(res, f, indent=1)
    bad = [r for k in res for r in res[k] if r.get("status")]
    print("\nAll pixels are those of the PC." if not bad else "\n%d tests drew something else." % len(bad))


if __name__ == "__main__":
    main()
