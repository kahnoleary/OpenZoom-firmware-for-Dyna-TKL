# SPDX-License-Identifier: GPL-3.0-or-later
"""Two pictures of docs/ux-screen-menus.md: the menu tree, and the menu in both layouts as the firmware draws it, opening and turning.

    python make_menus.py tree                      # menu-tree.png
    python make_menus.py film MENU_HOST.exe        # filmstrip.png (firmware/screen/app/test/menu_host.c, compiled)"""
import os
import struct
import subprocess
import sys
import tempfile

from make_options import words, QColor, QImage, QPainter
from PIL import Image
from PySide6.QtCore import QRectF
from PySide6.QtGui import QPen

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "images", "ux", "screen-menus")
INK, SOFT, LINE, GREEN = "#1c1f22", "#5d666b", "#9aa3a7", "#2d7a62"

PAGES = (("Home", "the theme, or the built-in one"), ("Picture", "the picture you sent"), ("Theme page 2 to 8", "if the theme has them"),
         ("System info", "if switched on in the app"), ("Weather", "if switched on"), ("Notifications", "if switched on"), ("Now playing", "if switched on"), ("Timer", "if switched on"),
         ("Typing pet", "if switched on"), ("Spectrum", "if switched on"), ("Calendar", "if switched on"), ("Layers", "if switched on"), ("Connections", "if switched on"))


def tree():
    w, row, y0 = 1500, 40, 120
    h = y0 + len(PAGES) * row + 30
    q = QImage(w, h, QImage.Format.Format_RGB888)
    q.fill(QColor("#f3f4f4"))
    p = QPainter(q)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    def text(t, kind, cap, x, base, c=INK, align="left"):
        p.fillPath(words(t, kind, cap, x, base, align), QColor(c))

    def box(x, y, bw, name, note="", strong=False):
        p.setPen(QPen(QColor(GREEN if strong else LINE), 2 if strong else 1.2))
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(QRectF(x, y, bw, 34), 6, 6)
        text(name, "bold", 12, x + 12, y + 23)
        text(note, "barlow", 11, x + 178, y + 23, SOFT)

    def wire(x0, y0, x1, y1):
        p.setPen(QPen(QColor(LINE), 1.5))
        m = x1 - 22
        for a in ((x0, y0, m, y0), (m, y0, m, y1), (m, y1, x1, y1)):
            p.drawLine(*map(int, a))

    x, mid = (40, 460, 960), y0 + 17
    for t, a in zip(("Any page", "Page menu", "The page you chose"), x):
        text(t, "bold", 15, a, 44)
    text("Number: key presses. Turning the knob is not counted.", "barlow", 12, 40, 80, SOFT)
    for i in range(len(PAGES)):
        wire(x[1] + 290, mid, x[2], y0 + i * row + 17)
    wire(x[0] + 270, mid, x[1], mid)
    for i, (name, note) in enumerate(PAGES):
        box(x[2], y0 + i * row, 420, name, note)
        text("1", "bold", 13, x[2] + 446, y0 + i * row + 24, GREEN, "center")
    box(x[0], y0, 270, "Any page", strong=True)
    box(x[1], y0, 290, "Page menu", strong=True)
    text("0", "bold", 13, x[1] + 312, y0 + 14, GREEN, "center")
    for a, lines in ((x[0], ("Fn + knob, turned or pressed: opens the page menu", "Fn + knob held on: home at once")),
                     (x[1], ("Fn + knob turned: up and down the pages", "Pressed: opens the page", "Held: back to the page you came from", "30 s without a key: the same", "Held on: home at once"))):
        for k, t in enumerate(lines):
            text(t, "barlow", 12, a, y0 + 66 + 26 * k, SOFT)
    p.end()
    q.save(os.path.join(OUT, "menu-tree.png"))


FILM_KEYS = "1:3 700:2 780:2 860:2 940:2 1020:2 1900:1 2000:1"      # opens it, five down to Now playing, two up to Weather (0x39: 1 up, 2 down, 3 select)
FILM_AT = (0, 130, 690, 960, 1890, 99999)                           # ms: the page, on the way, open, the list rolls, chosen, chosen


def film(host):
    """Left the List, right the Knob, both with the signs of the start value (thin lines); every pixel of the screen twice as large."""
    size, gap = 8 + 320 * 172 * 2, 10
    im = Image.new("RGB", (2 * (640 + gap), len(FILM_AT) * (344 + gap)), "#555555")
    with tempfile.TemporaryDirectory() as d:
        for x, layout in enumerate("01"):
            raw = os.path.join(d, layout)
            subprocess.run([host, "-", "film", raw, FILM_KEYS], check=True, env=dict(os.environ, MN_LAYOUT=layout), stdout=subprocess.DEVNULL)
            with open(raw, "rb") as f:
                b = f.read()
            times = [struct.unpack_from("<I", b, i)[0] for i in range(0, len(b), size)]
            for y, ms in enumerate(FILM_AT):
                n = max([i for i, t in enumerate(times) if t <= ms] or [0])
                px = struct.unpack_from("<%dH" % (320 * 172), b, n * size + 8)
                pic = Image.new("RGB", (320, 172))
                pic.putdata([((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31) for c in px])
                im.paste(pic.resize((640, 344), Image.Resampling.NEAREST), (x * (640 + gap), y * (344 + gap)))
    im.save(os.path.join(OUT, "filmstrip.png"), optimize=True)


if __name__ == "__main__":
    film(sys.argv[2]) if sys.argv[1] == "film" else tree()
