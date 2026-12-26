# SPDX-License-Identifier: GPL-3.0-or-later
"""Live 3D objects over a film (format OZS1, docs/screen-scenes.md, firmware/screen/app/scene.h): writing the format and the checks the screen makes.

Here everything is as one sees it: x to the right, y up, z away from the viewer, in units; angles in degrees. The screen draws it as in a mirror, from the
right to the left, so build() turns the models and the numbers round."""
import struct
from dataclasses import dataclass, field

H1, H2, M1, M2, CAPS, COUNT, NEWS, LINK, BATTERY, SKY = range(10)                   # triggers, as in parts.py
X, Y, Z, SIZE, TURN, TILT, ROLL = range(7)                                         # what a movement moves
SWING, RUN, KICK, EASE, HAND = range(5)                                            # how
SECONDS, MINUTES, HOURS = range(3)
HEAD, PIC = 40, 2114
MAX, MOVES, CORNERS, FACES, FACES_ALL = 8, 96, 152, 127, 208
STEPS = 60                                                                         # a second
_MIRROR = (X, TURN, ROLL)


class SceneError(ValueError):
    pass


@dataclass
class Move:
    what: int
    kind: int
    much: float = 1.0               # units, a share of the size, or degrees; RUN: of them a second; HAND: 1 for clockwise, -1 for the other way round
    period: float = 0               # SWING, KICK: seconds from one swing to the next
    phase: float = 0                # SWING: where it begins, 0 to 1
    over: float = 1.0               # KICK, EASE: over after so many seconds
    trigger: int = 0
    values: tuple = ()              # KICK: when the trigger comes to one of them; EASE: while it has one of them
    bounce: bool = True             # EASE: a little too far first
    hand: int = SECONDS


@dataclass
class Object:
    model: bytes                    # OZM1, from tools/make_model.py
    at: tuple = (0, 0, 0)
    size: float = 1.0               # at most 1, movements included
    turn: float = 0                 # about its own upright axis first, then tilted towards the viewer, then rolled in the picture
    tilt: float = 0
    roll: float = 0
    part: int = 0                   # of the reflections: 0 all, 1 to 4 a quarter
    moves: list = field(default_factory=list)


def _bits(v, at, n):
    v = v >> at & (1 << n) - 1
    return v - (1 << n) if v >> n - 1 else v


def mirror(model):
    """The model as in a mirror: x the other way, and its faces the other way round."""
    head = struct.unpack_from("<4sIHHBBHIIII", model)
    if head[0] != b"OZM1" or head[1] != len(model):
        raise SceneError("not a model")
    corners, faces, flags, corner, face, normal = head[2], head[3], head[4], head[7], head[8], head[10]
    out = bytearray(model)
    for i in range(corners):
        a, = struct.unpack_from("<I", model, corner + 8 * i)
        n = _bits(a, 24, 8)
        struct.pack_into("<I", out, corner + 8 * i, a & 0xFFF000 | -_bits(a, 0, 12) & 0xFFF | ((n if flags & 2 else max(-127, -n)) & 255) << 24)
    three = [model[face + 8 * f + 2] == model[face + 8 * f + 3] for f in range(faces)]
    behind = lambda v: v if v == 255 or three[v >> 1] else v ^ 1
    for f in range(faces):
        a, b, c, d, ab, bc, cd, da = model[face + 8 * f:face + 8 * f + 8]
        out[face + 8 * f:face + 8 * f + 8] = bytes((a, c, b, b, behind(da), behind(bc), 255, behind(ab)) if three[f] else (a, d, c, b, behind(da), behind(cd), behind(bc), behind(ab)))
    for f in range(faces if normal else 0):
        out[normal + 4 * f] = -_bits(model[normal + 4 * f], 0, 8) & 255
    return bytes(out)


def _angle(deg):
    return round(deg * 65536 / 360)


def _move(m, scale):
    """scale: what one of `much` is in the file."""
    flip = -1 if m.what in _MIRROR else 1
    much, speed, phase = m.much * scale * flip, 0, 0
    if m.kind == RUN:
        much = much * 16 / STEPS
    elif m.kind == HAND:
        much, speed = (1 if m.what == ROLL else flip) * (1 if m.much >= 0 else -1), m.hand     # clockwise, as one sees it or (TURN) from above
    elif m.kind == SWING:
        speed, phase = round(65536 * 16 / STEPS / m.period), round(m.phase * 65536) & 0xFFFF
    elif m.kind == KICK:
        speed, phase = round(65536 / STEPS / m.period), round(m.over * STEPS)
    elif m.kind == EASE:
        speed, phase = int(m.bounce), round(m.over * STEPS)
    if not -32768 <= round(much) <= 32767 or not 0 <= speed <= 65535 or (m.kind in (KICK, EASE) and not 1 <= phase <= 1800):
        raise SceneError("a movement is too large, too fast or too long")
    return struct.pack("<BBhHHBBH", m.what, m.kind, round(much), speed, phase, m.trigger, 0, sum(1 << v for v in m.values))


def build(objects, sheet, centre=(160, 86), zoom=330, turn=0, tilt=0, moves=()):
    """sheet: the reflections (sheet()); centre: where on the display the middle of the scene is; zoom: pixels for one unit, 360 units away from the eye, times 360;
    moves: of the camera (SIZE: a share of the zoom, TURN, TILT)."""
    if not 1 <= len(objects) <= MAX:
        raise SceneError("1 to %d objects" % MAX)
    if len(sheet) != PIC:
        raise SceneError("no reflections")
    unit = {X: 16, Y: 16, Z: 16, SIZE: 256, TURN: 65536 / 360, TILT: 65536 / 360, ROLL: 65536 / 360}
    some = [_move(m, unit[m.what]) for m in moves]
    if any(m.what not in (SIZE, TURN, TILT) for m in moves):
        raise SceneError("the camera only turns, tilts and zooms")
    table, at, models = b"", HEAD + 24 * len(objects), {}
    first = len(some)
    for o in objects:
        some += [_move(m, unit[m.what]) for m in o.moves]
    if len(some) > MOVES:
        raise SceneError("at most %d movements" % MOVES)
    pic = at + 12 * len(some)
    end = pic + PIC + 2
    blobs = b""
    for o in objects:
        if o.model not in models:
            models[o.model] = end + len(blobs)
            blobs += mirror(o.model) + bytes(-len(o.model) % 4)
        x, y, z = (round(v * 16) for v in o.at)
        table += struct.pack("<IBBBBhhhHHHHH", models[o.model], o.part, first, len(o.moves), 0, -x, y, z, round(o.size * 256), -_angle(o.turn) & 0xFFFF, _angle(o.tilt) & 0xFFFF,
                             -_angle(o.roll) & 0xFFFF, 0)
        first += len(o.moves)
    data = struct.pack("<4sIBBHhhHHHHIIII", b"OZS1", end + len(blobs), len(objects), len(moves), len(some), 319 - centre[0], centre[1], zoom, -_angle(turn) & 0xFFFF, _angle(tilt) & 0xFFFF, 0,
                       HEAD, at, pic, 0) + table + b"".join(some) + sheet + bytes(2) + blobs
    if length(data) != len(data):
        raise SceneError("too many corners or faces for one scene (%d and %d at most), or a size above 1" % (CORNERS, FACES_ALL))
    return data


def _model_ok(data, at, room):
    """-> corners, faces of the model there, or None (r3_open in the firmware)."""
    if at & 3 or room < 32:
        return None
    magic, size, corners, faces, flags, log2, radius, corner, face, pic, normal = struct.unpack_from("<4sIHHBBHIIII", data, at)
    if magic != b"OZM1" or size > room or flags > 5 or log2 != 5 or not 1 <= corners <= CORNERS or not 1 <= faces <= FACES or (corner | face | pic) & 3:
        return None
    if corner + 8 * corners > size or face + 8 * faces > size or pic + PIC > size or (normal < 32 or normal & 3 or normal + 4 * faces > size if flags & 4 else normal):
        return None
    if any(v >= corners for f in range(faces) for v in data[at + face + 8 * f:at + face + 8 * f + 4]) or \
            any(v != 255 and v >= 2 * faces for f in range(faces) for v in data[at + face + 8 * f + 4:at + face + 8 * f + 8]):
        return None
    most = 0
    for i in range(corners):
        a, b = struct.unpack_from("<II", data, at + corner + 8 * i)
        most = max(most, _bits(a, 0, 12) ** 2 + _bits(a, 12, 12) ** 2 + _bits(b, 0, 12) ** 2)
    return (corners, faces) if most <= 80 * 80 * 256 and 1 <= radius <= 80 and radius * radius * 256 >= most else None


def length(data, at=0):
    """The bytes of the scene at data[at:], or 0 if it is not valid (sc_ok in the firmware)."""
    if at < 0 or len(data) - at < HEAD or data[at:at + 4] != b"OZS1":
        return 0
    size, n, cam, moves, _, _, zoom, _, _, _, ob, mv, pic, _ = struct.unpack_from("<IBBHhhHHHHIIII", data, at + 4)
    if size < HEAD or size > len(data) - at or not 1 <= n <= MAX or moves > MOVES or cam > moves or (size | ob | mv | pic) & 3 or not 100 <= zoom <= 500 or \
            ob + 24 * n > size or mv + 12 * moves > size or pic + PIC > size:
        return 0
    for i in range(moves):
        what, kind, _, speed, phase, trigger, _, _ = struct.unpack_from("<BBhHHBBH", data, at + mv + 12 * i)
        if what > ROLL or kind > HAND or trigger > SKY or kind == HAND and speed > 2 or kind in (KICK, EASE) and not 1 <= phase <= 1800:
            return 0
    corners = faces = 0
    for i in range(n):
        model, part, first, many, _, _, _, _, big = struct.unpack_from("<IBBBBhhhH", data, at + ob + 24 * i)
        got = None if part > 4 or first + many > moves or big > 256 or model > size else _model_ok(data, at + model, size - model)
        if not got:
            return 0
        corners += got[0]
        faces += got[1] + 15 & ~15
    return size if corners <= CORNERS and faces <= FACES_ALL else 0


def pack(colours, calm=50):
    """32 x 32 colours (three shares of 1 each) -> the reflections in the file, as in a mirror for a scene: use sheet()."""
    out = []
    for y in range(32):
        for x in range(32):
            c = colours[y * 32 + x]
            most = max(abs(c[k] - colours[j * 32 + i][k]) for j in range(max(0, y - 1), min(32, y + 2)) for i in range(max(0, x - 1), min(32, x + 2)) for k in range(3))
            g = max(0.0, min(1.0, c[1])) * 63
            g = 2 * int(g / 2) + 1 if most * 255 <= calm else 2 * int((g + 1) / 2)
            out.append(int(min(1, max(0, c[0])) * 31 + .5) << 11 | (62 if g > 63 else g) << 5 | int(min(1, max(0, c[2])) * 31 + .5))
    return struct.pack("<1057H", *(out + out[:32] + out[:1]))


def sheet(*balls):
    """One picture of a mirror ball with 32 x 32 colours, or up to four with 16 x 16 for objects with part 1 to 4."""
    if len(balls) == 1 and len(balls[0]) == 1024:
        return pack([balls[0][y * 32 + 31 - x] for y in range(32) for x in range(32)])
    if not 1 <= len(balls) <= 4 or any(len(b) != 256 for b in balls):
        raise SceneError("one ball of 32 x 32 or up to four of 16 x 16")
    balls = list(balls) + [balls[0]] * (4 - len(balls))
    return pack([balls[(y >> 4) * 2 + (x >> 4)][(y & 15) * 16 + 15 - (x & 15)] for y in range(32) for x in range(32)])
