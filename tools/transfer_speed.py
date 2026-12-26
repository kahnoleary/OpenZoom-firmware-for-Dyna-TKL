"""How fast data gets to the screen: KB/s, repeated frames and the slowest gap (docs/screen-transfer-speed.md).

    python tools/transfer_speed.py link              the way alone. Nothing is stored: the screen refuses data outside an upload, and says so
    python tools/transfer_speed.py theme FILE.ozt    a real upload. It replaces the theme on the screen; take the one that is on it

--old sends as the app did before, to compare. Close the app first: one program at a time on the keyboard."""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app"))
from openzoom_app import hid, hid_guard, oza  # noqa: E402

FRAMES, NO_SESSION = 300, 5


def measure_link(link, frames=FRAMES):
    """-> (KB/s, frames without an answer, slowest gap in s, the way)."""
    clock, quiet = oza.time.monotonic, link._quiet is not False and oza.sends_ahead(link)
    speed = oza.set_speed(link, 2, print)
    done = sent = lost = 0
    slowest, start = 0.0, clock()
    last = start
    link.replies.clear()
    try:
        while done + lost < frames:
            while sent - done - lost < (oza.WINDOW if quiet else 1) and sent < frames:
                frame = oza.screen_frame(oza.CMD_WRITE, b"\0" + struct.pack("<I", 8) + bytes((sent + i) & 0xFF for i in range(oza.CHUNK)))
                (link.send_quiet if quiet else link.send)(frame)
                sent += 1
            a = oza._status(link.wait(oza.CMD_WRITE, 0.5) or b"")
            if a is None:
                lost = sent - done
                continue
            if a[0] in (0, 3):
                raise SystemExit("The screen is in the middle of an upload. Stopped.")
            done += 1
            slowest, last = max(slowest, clock() - last), clock()
        seconds = clock() - start
    finally:
        if speed:
            oza.set_speed(link, 0, lambda m: None)
    return done * oza.CHUNK / 1024 / seconds, lost, slowest, "fast" if quiet else "slow"


def main(argv=None, transport=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("link", "theme"))
    ap.add_argument("file", nargs="?")
    ap.add_argument("--old", action="store_true", help="as the app did it before")
    a = ap.parse_args(argv)
    if (a.what == "theme") != bool(a.file):
        ap.error("theme needs a file, link takes none")
    img = b""
    if a.file:
        with open(a.file, "rb") as f:
            img = f.read()
        if img[:4] != b"OZT1":
            ap.error("not a theme for the screen (.ozt)")
    path = None if transport else hid.find_raw_path()
    if not (transport or path):
        print("Keyboard not found (USB cable).")
        return 1
    t = transport or hid_guard.open_transport(path)
    try:
        link = oza.UsbLink(t)
        if a.old:
            t.write_many, link._quiet = None, False
        if not oza.is_openzoom_screen(link):
            print("The screen does not run the OpenZoom screen firmware.")
            return 1
        if a.what == "link":
            print("%.1f KB/s, %d frames without an answer, slowest gap %.3f s (%s way)" % measure_link(link))
            return 0
        counts = {}
        oza.upload(link, img, target=1, counts=counts)
        print("%.1f s, %.1f KB/s, %d frames repeated, slowest gap %.3f s (%s way)" % (
            counts["seconds"], len(img) / 1024 / counts["seconds"], counts["again"], counts["slowest"], counts["way"]))
        return 0
    finally:
        if not transport:
            hid_guard.close_transport(t)


if __name__ == "__main__":
    sys.exit(main())
