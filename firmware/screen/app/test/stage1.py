#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Asks the measuring build where a step of a moving theme spends its time, and how fast the module's memories are (perf.h, probe.h). Over the keyboard's
cable; close the PC app first.

    python firmware/screen/app/test/stage1.py                    the theme that is on the screen, then the memories
    python firmware/screen/app/test/stage1.py --theme Cataclysm  sends this built-in theme first (it takes the place of yours), no memories
    python firmware/screen/app/test/stage1.py --compare          the drawing's improvements one by one (perf.h, TH_OPT), on the theme that is there
    python firmware/screen/app/test/stage1.py --stack            with the menu firmware: the most stack used, with menu, Bluetooth and upload

Options: --seconds N for each measurement (12), --no-bluetooth, --save FILE (all numbers as JSON; no names, keys or texts in it).
"""
import argparse
import asyncio
import json
import os
import sys
import threading
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..")
sys.path[:0] = [os.path.join(ROOT, "pc-app"), os.path.join(ROOT, "tools")]

WAYS = (("flash", 0x70, "fast", 1), ("RAM", 0x71, "fast", 1), ("flash", 0x70, "slow", 0), ("RAM", 0x71, "slow", 0))
PROBES = (  # what, KB, name
    (0x00, 64, "CPU reads PSRAM, 8 words at a time"), (0x01, 64, "CPU reads PSRAM, word by word"), (0x02, 64, "CPU reads PSRAM, pixel by pixel"),
    (0x03, 32, "CPU reads PSRAM, byte by byte"), (0x07, 64, "CPU reads the same KB of PSRAM 64 times"), (0x04, 64, "CPU writes PSRAM, 8 words at a time"),
    (0x05, 64, "CPU writes PSRAM, word by word"), (0x06, 64, "CPU writes PSRAM, pixel by pixel"), (0x08, 64, "CPU writes our rows into a picture kept in panel order"),
    (0x09, 64, "CPU reads our rows from such a picture"), (0x0A, 64, "CPU reads flash, 8 words at a time, cache empty"),
    (0x10, 64, "DMA PSRAM to RAM"), (0x11, 64, "DMA RAM to PSRAM"))
SHOWS = (("nothing else", 0), ("CPU reads PSRAM, 8 words at a time", 1), ("CPU writes PSRAM, word by word", 2), ("CPU writes our rows, in panel order", 3),
         ("CPU reads flash", 4), ("CPU reads RAM", 5), ("a second DMA reads PSRAM", 6))
STATUS = {1: "refused", 2: "did not finish", 3: "bus error", 4: "wrong data"}


class Screen:
    def __init__(self):
        from openzoom_app import hid, oza
        self.oza = oza
        path = hid.find_raw_path()
        if not path:
            raise SystemExit("Keyboard not found (USB cable).")
        self.t = hid.Transport(path)
        self.link = oza.UsbLink(self.t)
        if not oza.is_openzoom_screen(self.link):
            raise SystemExit("The screen does not answer as OpenZoom firmware. Is the PC app closed?")

    def raw(self, *payload, tries=4):
        for _ in range(tries):
            try:
                st = self.oza._status(self.link.request(self.oza.CMD_FAST, bytes((0,) + payload), timeout=2.0))
            except self.oza.LinkTrouble:
                self.link.settle()
                continue
            if st:
                return st
        return None

    def ask(self, *payload):
        st = self.raw(*payload)
        if st is None:
            raise SystemExit("The screen did not answer.")
        return st[1] if st[0] == 0 else None

    def key(self, n):  # as the knob: 1 and 2 turn, 3 press, 4 back, 5 home
        self.link.send(self.oza.screen_frame(0x39, bytes((0, n))))


class Radio:
    """One Bluetooth connection to the screen, kept busy a little (a question a second), on a thread of its own."""

    def __init__(self):
        from openzoom_app import ble_link as B, ble_provision as P
        self.B, self.key, self.link = B, P.KeyStore().load_active(), None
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
        for n in range(3):
            try:
                self.link = self.run(go())
                return None
            except Exception as e:
                why = "%s: %s" % (type(e).__name__, e)
                time.sleep(3)
        return why

    def ping(self):
        try:
            self.run(self.link.ping(b"x" * 100), 10)
            return True
        except Exception:
            return False

    def close(self):
        if self.link:
            try:
                self.run(self.link.close(), 10)
            except Exception:
                pass
            self.link = None


def measure(s, secs, radio=None):
    s.ask(0xF3, 0xFF)
    end, pings = time.monotonic() + secs, 0
    while time.monotonic() < end:
        time.sleep(1.0)
        if radio:
            pings += radio.ping()
    s.ask(0xF3, 0xFE)
    get = lambda n: s.ask(0xF3, n) or 0
    n, total, flush, wait, poll, worst = (get(i) for i in range(6))
    idle, busy = get(0x40), get(0x41)
    parts = [get(0x60 + i) for i in range(4)]
    served = [get(0x68 + i) for i in range(6)]
    d = max(n, 1) * 1000.0
    return {"steps": n, "a_second": 1000.0 * n / max(idle + busy, 1), "step": total / d, "slowest": worst / 1e3, "compose": (total - flush - poll) / d,
            "send": flush / d, "poll": poll / d, "search": parts[0] / d, "collect": parts[1] / d, "mix": parts[2] / d, "text": parts[3] / d,
            "awake": 100.0 * busy / max(idle + busy, 1), "service_calls": served[0], "service_mean_us": served[1] / max(served[0], 1), "service_max_us": served[2],
            "service_over_half_ms": served[3], "service_over_1_ms": served[4], "service_gap_us": served[5], "stack": get(0x43) & 0xFFFF, "link": get(0x47),
            "path": get(0x72), "pings": pings}


def line(name, m):
    return "  %-26s step %6.2f, slowest %6.2f ms, %4.1f a second, awake %5.1f %% | search %5.2f, collect %5.2f, mix %5.2f, text %5.2f, rest %5.2f, send %5.2f, link+radio %5.2f" % (
        name, m["step"], m["slowest"], m["a_second"], m["awake"], m["search"], m["collect"], m["mix"], m["text"],
        m["compose"] - m["search"] - m["collect"] - m["mix"] - m["text"], m["send"], m["poll"])


def service(m):
    return "  radio service: %d calls, mean %.0f us, longest %d us (%d over 0.5 ms, %d over 1 ms), longest wait between two %.1f ms; connected: %s" % (
        m["service_calls"], m["service_mean_us"], m["service_max_us"], m["service_over_half_ms"], m["service_over_1_ms"], m["service_gap_us"] / 1e3,
        ("no", "yes", "no", "yes, session open")[m["link"] & 3])


def theme(s, a, out):
    for path, cmd, speed, fast in WAYS:
        s.ask(0xF4, 6, fast)
        s.ask(0xF3, cmd)
        time.sleep(0.5)
        m = measure(s, a.seconds)
        out["%s, %s flash" % (path, speed)] = m
        print(line("code in %s, %s flash" % (path, speed), m), flush=True)
        if speed == "fast":
            whole = [s.ask(0xF4, what, 0) for what in (3, 4)]
            m["backdrop_us"], m["whole_us"] = whole
            if None not in whole:
                print("  %-26s whole screen: backdrop %.2f ms, backdrop and what moves %.2f ms" % ("", whole[0] / 1e3, whole[1] / 1e3))
    s.ask(0xF4, 6, 1)
    s.ask(0xF3, 0x71)
    print(service(out["RAM, fast flash"]))
    if a.bluetooth:
        r = Radio()
        why = r.open()
        if why:
            print("  With Bluetooth: not measured (%s)." % why)
        else:
            for path, cmd, speed, fast in WAYS[:2]:
                s.ask(0xF3, cmd)
                m = measure(s, a.seconds, r)
                out["%s, Bluetooth" % path] = m
                print(line("code in %s, Bluetooth" % path, m), flush=True)
            print(service(m))
            r.close()
    print("  stack: at most %d of 8192 bytes" % (s.ask(0xF3, 0x43) & 0xFFFF))


IMPROVEMENTS = (("as before", 0, 32), ("only what changed", 1, 32), ("photo not read under solid", 2, 32), ("both", 3, 32),
                ("both, windows cost 16", 3, 16), ("both, windows cost 8", 3, 8), ("both, again", 3, 32))


def compare(s, a, out):
    s.ask(0xF4, 6, 1)
    s.ask(0xF3, 0x71)
    for name, opt, cost in IMPROVEMENTS:
        s.ask(0xF3, 0x80 | opt)
        s.ask(0xF3, 0x90 | cost // 4)
        time.sleep(7 if name == "only what changed" else 0.5)  # once round, so that what is kept is there
        out[name] = m = measure(s, a.seconds)
        print(line(name, m), flush=True)
    print("  stack: at most %d of 8192 bytes" % (s.ask(0xF3, 0x43) & 0xFFFF))


def probe(s, what, kb):
    got = [s.raw(0xF1, what, kb) for _ in range(3)]
    if None in got:
        return None, "no answer"
    bad = next((g[0] for g in got if g[0]), 0)
    return sorted(g[1] for g in got)[1], STATUS.get(bad, str(bad)) if bad else ""


def memories(s, out):
    print("\nThe memories (CPU at %d MHz):" % s.ask(0xF3, 0x46))
    for what, kb, name in PROBES:
        us, bad = probe(s, what, kb)
        out["%02x" % what] = [us, kb, bad]
        print("  %-58s %s" % (name, bad or "%6d us for %d KB = %5.1f MB/s" % (us, kb, kb * 1024 / max(us, 1))), flush=True)
    for base, source in ((0x20, "PSRAM"), (0x28, "RAM")):
        for name, kind in SHOWS:
            v, bad = probe(s, base + kind, 0)
            us, kb = (v or 0) & 0xFFFF, (v or 0) >> 16
            out["%02x" % (base + kind)] = [us, kb, bad]
            print("  whole screen by DMA from %-5s + %-37s %s" % (source, name, bad or "%6d us%s" % (us, ", %d KB beside it = %.1f MB/s" % (kb, kb * 1024 / max(us, 1)) if kb else "")), flush=True)
    for what, name in ((0x30, "64 windows of 2 pixels, new row and column each"), (0x31, "64 windows of 2 pixels, new column each")):
        us, bad = probe(s, what, 0)
        out["%02x" % what] = [us, 0, bad]
        print("  %-58s %s" % (name, bad or "%6d us = %.1f us each" % (us, us / 64)), flush=True)
    print("\nLast, whether DMA can read the flash. Nobody has tried it on this module. If the screen stops for good here, everything above is measured;\n"
          "unplug the keyboard and switch it off and on again.", flush=True)
    time.sleep(2)
    for what, name in ((0x12, "DMA flash to RAM"), (0x13, "DMA flash to PSRAM")):
        us, bad = probe(s, what, 64)
        out["%02x" % what] = [us, 64, bad]
        print("  %-58s %s" % (name, bad or "%6d us for 64 KB = %5.1f MB/s, data right" % (us, 65536 / max(us, 1))), flush=True)


def build_theme(name):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import design_preview
    from openzoom_app import screentheme as T
    return T.theme_from_options(T.options(name, page_system=True, **design_preview.CASES[0])).build()


def send_theme(s, image, name):
    print("Sending %s, %d KB, about %d minutes ..." % (name, len(image) // 1024, max(1, round(len(image) / 1e4 / 60))), flush=True)
    s.oza.upload(s.link, image, target=1, log=lambda *_: None)
    time.sleep(3)


def stack(s, a, out):
    mark = lambda n: (lambda v: "unknown" if v is None else "%d of %d bytes" % (v & 0xFFFF, v >> 16))(s.ask(0xF2, n))

    def say(what):
        v = s.ask(0xF2, 0xE0)
        if v is None or v >> 16 != 0x2000:
            raise SystemExit("This firmware has no answer about its stack (not the image menu_test13).")
        out[what] = v & 0xFFFF
        print("  %-52s stack %s, radio memory %s" % (what, mark(0xE0), mark(0xE1)), flush=True)

    def menu(n=12):
        s.key(5)
        time.sleep(1)
        s.key(3)
        time.sleep(0.8)
        for i in range(n):
            s.key(1 if i < n // 2 else 2)
            time.sleep(0.15)
        s.key(4)
        time.sleep(0.8)
        for k in (1, 2):
            s.key(k)
            time.sleep(1.0)
    print("The most stack used since the start:")
    say("before")
    menu()
    say("after the menu and a page change")
    small = build_theme(a.theme or "Event Horizon")  # moves, 104 KB
    r = Radio()
    why = r.open() if a.bluetooth else "left out"
    if why:
        print("  Bluetooth: not done (%s)" % why)
    else:
        say("with a Bluetooth session")
        menu()
        say("the menu with Bluetooth")
        try:
            r.run(r.link.upload_theme(small), 600)
            say("a theme sent over Bluetooth")
        except Exception as e:
            print("  Theme over Bluetooth: %s: %s" % (type(e).__name__, e))
            r.close()
            r.open()
    send_theme(s, small, a.theme or "Event Horizon")
    say("a theme sent over the cable%s" % ("" if why else ", Bluetooth connected"))
    menu()
    say("the menu again")
    r.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--theme")
    ap.add_argument("--stack", action="store_true")
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--seconds", type=float, default=12.0)
    ap.add_argument("--no-bluetooth", dest="bluetooth", action="store_false")
    ap.add_argument("--save")
    a = ap.parse_args()
    s, out = Screen(), {}
    try:
        if a.stack:
            stack(s, a, out)
        else:
            if not s.ask(0xF3, 0x73):
                raise SystemExit("This is not the measuring firmware.")
            print("The drawing path: %d bytes, now in the %s." % (s.ask(0xF3, 0x73), "RAM" if s.ask(0xF3, 0x72) else "flash"))
            if a.theme:
                send_theme(s, build_theme(a.theme), a.theme)
            print("%s:" % (a.theme or "The theme on the screen"))
            (compare if a.compare else theme)(s, a, out)
            if not a.theme and not a.compare:
                memories(s, out)
    finally:
        s.t.close()
        if a.save:
            with open(a.save, "w", encoding="utf-8") as f:
                json.dump(out, f, indent=1)
            print("Numbers saved to %s" % a.save)


if __name__ == "__main__":
    main()
