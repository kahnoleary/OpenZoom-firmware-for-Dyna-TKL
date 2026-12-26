# SPDX-License-Identifier: GPL-3.0-or-later
"""Is this screen firmware fit for a release? python tools/check_screen_image.py openzoom_screen.bin

The size and the mark the PC app asks for, no radio words of any module in it, and every part a release promises."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app"))
WORDS = slice(0x2FF00, 0x30000)                    # radiowords.py: empty in a release, the PC app fills it from the user's own module
PARTS = {"the progress of an update": b"Installing firmware\0", "the new pages": b"Words a minute\0", "films": b"OZF1"}


def problems(data):
    from openzoom_app import radiowords, screenflash, updater
    out = []
    try:
        screenflash.check_image(data)
    except updater.UpdateError as e:
        out.append(str(e))
    if data[WORDS] != b"\xff" * 256:
        out.append("the block of the radio words is not empty")
    if data.count(radiowords.MAGIC + bytes([radiowords.VERSION, len(radiowords.RADIO_INDICES)])):
        out.append("there are radio words in it")
    return out + ["missing: " + what for what, mark in PARTS.items() if mark not in data]


if __name__ == "__main__":
    image = open(sys.argv[1], "rb").read()
    bad = problems(image)
    print("\n".join(bad) if bad else "%d bytes: fit for a release" % len(image))
    sys.exit(bool(bad))
