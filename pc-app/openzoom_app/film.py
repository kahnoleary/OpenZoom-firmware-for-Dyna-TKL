# SPDX-License-Identifier: GPL-3.0-or-later
"""Films as the background of a theme page (format OZF1, docs/screen-films.md): the checks and the unpacking the screen makes (firmware/screen/app/film.h),
for the preview. tools/film makes them."""
import struct
from array import array

W, H, STRIPS, BLOCKS, HEAD, BOOK, BITS, STILL = 320, 172, 80, 43, 32, 1024, 10, 2 * 320 * 172
FRAMES_MAX, TICKS = 9000, 60                      # TICKS: steps a second of what moves over a film
_FIRST = (0x00, 0x30, 0x60, 0x80, 0x90, 0xB0, 0xC0, 0xE0, 0xE8, 0xF0, 0xF8)
_KIND = [max(k for k in range(11) if h >= _FIRST[k]) for h in range(256)]
KEPT, STILLS, MOVED, PLAIN, NEWRAW, NEWCODE, OLDRAW, OLDCODE, OLDWIDE, HALVES, EXACT = range(11)
_MASK = 0x07E0F81F


def length(data, at=0) -> int:
    """The bytes of the film at data[at:], or 0 if it is not a valid one (fm_ok in the firmware)."""
    size = len(data) - at
    if at < 0 or size < HEAD or data[at:at + 4] != b"OZF1":
        return 0
    total, w, h, n, rate, _, still, book, table = struct.unpack_from("<IHHHBBIII", data, at + 4)
    if (total > size or total & 3 or w != W or h != H or not 1 <= n <= FRAMES_MAX or not 1 <= rate <= 60 or (still | book | table) & 3 or not HEAD <= still <= total - STILL
            or not HEAD <= book <= total - BOOK or table < HEAD or table > total or (total - table) // 4 < n + 2):
        return 0
    offs = (HEAD,) + struct.unpack_from("<%dI" % (n + 2), data, at + table)
    return total if all(a <= b <= total for a, b in zip(offs, offs[1:])) and all(b - a >= BITS for a, b in zip(offs[1:], offs[2:])) else 0


def frames_rate(film):
    return struct.unpack_from("<HB", film, 12)


def _four(a, b):
    p, q = (a | a << 16) & _MASK, (b | b << 16) & _MASK
    c, d = (p * 5 + q * 3) >> 3 & _MASK, (p * 3 + q * 5) >> 3 & _MASK
    return a, (c | c >> 16) & 0xFFFF, (d | d >> 16) & 0xFFFF, b


class Player:
    """The film's picture at any moment: px, 320 lines of the panel (line 0 is x = 319) of 172 colours (RGB565)."""

    def __init__(self, film: bytes):
        if not length(film):
            raise ValueError("not a film")
        self.film = bytes(film)
        self.frames, self.rate = frames_rate(film)
        still, book, table = struct.unpack_from("<III", film, 16)
        self.still = array("H", self.film[still:still + STILL])
        code = self.film[book:book + BOOK]
        self.book = [tuple(code[4 * i + l] >> 2 * k & 3 for l in range(4) for k in range(4)) for i in range(256)]
        self.at = struct.unpack_from("<%dI" % (self.frames + 2), film, table)
        self.frame = -1

    def seek(self, frame: int):
        frame %= self.frames
        if frame < self.frame or self.frame < 0:
            self.px, self.frame = array("H", bytes(STILL)), -1
        while self.frame != frame:
            self.frame += 1
            self._unpack(self.frame)
        return self

    def picture(self):
        """Row by row from the top left, as everything else in the preview."""
        out, px = [], self.px
        for y in range(H):
            out += px[y::H][::-1]
        return out

    def _unpack(self, i):
        d, p, end, px, book, pairs, np = self.film, self.at[i] + BITS, self.at[i + 1], self.px, self.book, [(0, 0, 0, 0)] * 256, 0
        bits = d[self.at[i]:self.at[i] + BITS]
        raw = lambda q: [d[q + l] >> 2 * k & 3 for l in range(4) for k in range(4)]
        for s in range(STRIPS):
            if not bits[s >> 3] >> (s & 7) & 1:
                continue
            base, k, new = s * 4 * H, 0, []
            while k < BLOCKS:
                h = d[p] if p < end else 0x2F
                p += p < end
                kind = _KIND[h]
                n = min(h - _FIRST[kind] + 1, BLOCKS - k)
                if kind <= MOVED:
                    if kind:
                        src, at = (self.still, base + 4 * k) if kind == STILLS else (px, base + 4 * k)
                        if kind == MOVED:
                            dl, dy = struct.unpack_from("<bb", d, p)
                            p += 2
                            if 0 <= 4 * s + dl <= W - 4 and 0 <= 4 * k + dy and 4 * (k + n) + dy <= H:
                                at += dl * H + dy
                        new += [(base + l * H + 4 * k, src[at + l * H:at + l * H + 4 * n]) for l in range(4)]
                    k += n
                    continue
                if kind == OLDWIDE:
                    n = min(n, (BLOCKS - k) // 2)
                    if not n:
                        k += 1
                for _ in range(n):
                    if kind == EXACT:
                        ink = struct.unpack_from("<16H", d, p)
                        p += 32
                    elif kind == PLAIN:
                        ink = struct.unpack_from("<H", d, p) * 16
                        p += 2
                    elif kind == HALVES:
                        a, b, c, e = struct.unpack_from("<4H", d, p)
                        ix, one, two = raw(p + 8), _four(a, b), _four(c, e)
                        ink = [one[v] for v in ix[:8]] + [two[v] for v in ix[8:]]
                        p += 12
                    else:
                        if kind in (NEWRAW, NEWCODE):
                            c = pairs[np & 255] = _four(*struct.unpack_from("<HH", d, p))
                            np += 1
                            p += 4
                        else:
                            c = pairs[d[p]]
                            p += 1
                        if kind in (NEWRAW, OLDRAW):
                            ix = raw(p)
                            p += 4
                        else:
                            ix = book[d[p]]
                            p += 1
                        ink = [c[v] for v in ix]
                        if kind == OLDWIDE:
                            new += [(base + l * H + 4 * k, array("H", ink[4 * l:4 * l + 4])) for l in range(4)]
                            k += 1
                            ink = [c[v] for v in book[d[p]]]
                            p += 1
                    new += [(base + l * H + 4 * k, array("H", ink[4 * l:4 * l + 4])) for l in range(4)]
                    k += 1
            for at, what in new:                  # only now: a moved run may come from these very lines
                px[at:at + len(what)] = what


_last = [None, None]


def at_time(film: bytes, ms: int):
    """The picture of a film at a time, for the preview (the last film is kept, so going on is quick)."""
    if _last[0] != film:
        _last[:] = [film, Player(film)]
    pl = _last[1]
    return pl.seek(ms * pl.rate // 1000).picture()
