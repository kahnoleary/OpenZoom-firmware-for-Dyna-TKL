# SPDX-License-Identifier: GPL-3.0-or-later
"""The app's preview of live 3D objects over a film (scene.py): the same whole-number steps as the firmware (scene.h, live3d/r3d.h), so the same pixels.

One thing is simpler here: the screen goes line by line and keeps the faces that cross a line in order of depth; here one face after the other is drawn, the
farthest first. Every pixel gets the same colours in the same order. What a trigger does is shown at rest, as for the live parts: the kicks are over."""
import functools
import struct

from . import parts
from .scene import EASE, HAND, PIC, RUN, STEPS, SWING, _bits

W, H = 320, 172
FAR_AWAY, NEAR, NEARBY, SEEN = 360, 200, 870000, 128                  # R3_ZC, R3_NEAR, R3_NEARBY, R3_MAXS
M32, WIDE = 0xFFFFFFFF, 0x07E0F81F
_SINE = (0, 402, 804, 1205, 1606, 2006, 2404, 2801, 3196, 3590, 3981, 4370, 4756, 5139, 5520, 5897, 6270, 6639, 7005, 7366, 7723, 8076, 8423, 8765, 9102, 9434,
         9760, 10080, 10394, 10702, 11003, 11297, 11585, 11866, 12140, 12406, 12665, 12916, 13160, 13395, 13623, 13842, 14053, 14256, 14449, 14635, 14811, 14978,
         15137, 15286, 15426, 15557, 15679, 15791, 15893, 15986, 16069, 16143, 16207, 16261, 16305, 16340, 16364, 16379, 16384)


def _int(v, bits=32):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> bits - 1 else v


def _div(a, b):                          # as C divides: towards zero
    return a // b if a >= 0 else -(-a // b)


def _sin(a):
    a &= 0xFFFF
    b = a & 0x7FFF
    b = 0x8000 - b if b > 0x4000 else b
    i = b >> 8
    v = _SINE[i] + ((_SINE[i + 1] - _SINE[i]) * (b & 255) + 128 >> 8 if i < 64 else 0)
    return -v if a & 0x8000 else v


def _way(d, steps, over):                # sc_way
    if d >= steps:
        return 256
    x = d * 256 // steps
    y = x - 256
    return 256 + ((y * y >> 8) * (_div(563 * y, 256) + 307) >> 8) if over else (x * x >> 8) * (768 - 2 * x) >> 8


def _moves(data, first, n, t, now, sod, second):
    """sc_moves -> how far each of X .. ROLL has gone. second: steps since the last full second."""
    v, at = [0] * 7, struct.unpack_from("<I", data, 28)[0]
    for i in range(first, first + n):
        what, kind, much, speed, phase, tag, _, mask = struct.unpack_from("<BBhHHBBH", data, at + 12 * i)
        if kind == SWING:
            v[what] += much * _sin(phase + ((t * speed & M32) >> 4)) >> 14
        elif kind == RUN:
            v[what] += _int(t * much) >> 4
        elif kind == EASE:
            v[what] += much * (mask >> now[tag] & 1) * 256 >> 8
        elif kind == HAND and sod >= 0:
            a = (sod + 43199) % 43200 * 256 + _way(second, 14, True)
            a = (a % 15360 * 64 // 15, a % 921600 * 16 // 225, a % 11059200 * 4 // 675)[min(speed, 2)]
            v[what] += -a if much < 0 else a
    return v


def _look(turn, tilt):                   # r3_look
    sy, cy, sx, cx = _sin(turn), _sin(turn + 0x4000), _sin(tilt), _sin(tilt + 0x4000)
    return cy, 0, sy, -(sx * sy) >> 14, cx, sx * cy >> 14, -(cx * sy) >> 14, -sx, cx * cy >> 14


def _put(cam, turn, tilt, roll):         # r3_put
    s1, c1, s2, c2, s3, c3 = (_sin(a) for a in (turn, turn + 0x4000, tilt, tilt + 0x4000, roll, roll + 0x4000))
    a, b = -(s2 * s1 >> 14), s2 * c1 >> 14
    own = (c3 * c1 - s3 * a >> 14, -s3 * c2 >> 14, c3 * s1 - s3 * b >> 14, s3 * c1 + c3 * a >> 14, c3 * c2 >> 14, s3 * s1 + c3 * b >> 14, -(c2 * s1 >> 14), -s2, c2 * c1 >> 14)
    return [cam[i] * own[k] + cam[i + 1] * own[k + 3] + cam[i + 2] * own[k + 6] >> 14 for i in (0, 3, 6) for k in range(3)]


@functools.lru_cache(32)
def _model(b):
    """-> corners (x, y, z, nx, ny, nz), faces (4 corners, what lies behind their 4 edges), the faces' own directions or None, painted."""
    _, _, nc, nf, flags, _, _, corner, face, _, normal = struct.unpack_from("<4sIHHBBHIIII", b)
    cs = []
    for i in range(nc):
        a, z = struct.unpack_from("<II", b, corner + 8 * i)
        cs.append((_bits(a, 0, 12), _bits(a, 12, 12), _bits(z, 0, 12), _bits(a, 24, 8), _bits(z, 12, 8), _bits(z, 24, 8)))
    fs = [(tuple(b[face + 8 * i:face + 8 * i + 4]), tuple(b[face + 8 * i + 4:face + 8 * i + 8])) for i in range(nf)]
    return cs, fs, [struct.unpack_from("<bbb", b, normal + 4 * i) for i in range(nf)] if normal else None, flags >> 1 & 1


class _Object:
    __slots__ = ("corners", "faces", "normals", "painted", "turn", "x", "y", "z", "size", "part", "xy", "deep", "uv", "seen")


def _corners(o, cx, cy, foc):
    """r3_corners: where they lie, in 1/16 pixel -> False: the object is left out."""
    k = [m * o.size + 128 >> 8 for m in o.turn]
    ox, oy, oz = o.x * 16, o.y * 16, (o.z + FAR_AWAY * 16) * 16
    if abs(o.x if abs(o.x) > abs(o.y) else o.y) * 64 > oz * 3 or oz < NEAR * 256:
        return False
    big, o.xy, o.deep, o.uv = foc * 16 << 18, [], [], [0] * len(o.corners)
    for x, y, z, _, _, _ in o.corners:
        X, Y, Z = k[0] * x + k[1] * y + k[2] * z >> 10, k[3] * x + k[4] * y + k[5] * z >> 10, k[6] * x + k[7] * y + k[8] * z >> 10
        r = big // (Z + oz)
        o.xy.append((cx - ((Y + oy) * r + 131072 >> 18), cy + ((X + ox) * r + 131072 >> 18)))
        o.deep.append(Z >> 8)
    return True


def _reflect(o, i, face, own, cx, cy, inv):
    """r3_reflect: the place in the reflections for corner i. own: the face's direction, turned (a list of one)."""
    if o.uv[i]:
        return o.uv[i]
    p, m = o.normals[face] if o.normals else o.corners[i][3:], o.turn
    mu, mv, half, less = 32768, 32768, 31744, 0
    if o.part:
        less, half, mu, mv = 1, 15360, 16384 if o.part & 1 else 49152, 16384 if o.part < 3 else 49152
    if o.painted:
        u, v = (p[0] & 255) - 128 << 8, (p[1] & 255) - 128 << 8
    else:
        if o.normals and own[0]:
            nx, ny, nz = own[0]
        else:
            nx, ny, nz = own[0] = [m[j] * p[0] + m[j + 1] * p[1] + m[j + 2] * p[2] >> 7 for j in (0, 3, 6)]
        if nz > 0:
            much = 16384 + (nz * nz >> 14)
        else:
            x, y = o.xy[i]
            k = inv // max(4096, -nz) * (o.deep[i] + (o.z >> 4) + FAR_AWAY) >> 10
            X, Y = ((y - (x < 0)) - cy) * k >> 10, (cx - x) * k >> 10
            much = 16384 - (X * nx + Y * ny >> 14)
            nx, ny = nx + X, ny + Y
        much = much * 7 >> 2
        u, v = nx * much >> 14, -(ny * much) >> 14
    u, v = max(-half, min(half - 1, u >> less)), max(-half, min(half - 1, v >> less))
    a = mv + v << 16 | mu + u
    if not o.normals:
        o.uv[i] = a
    return a


def _faces(objects):
    """r3_faces: the halves that are seen, the farthest first: [(object, face, which half: 0 both, 1, 2, its first line)]."""
    near, far = min(min(o.deep) + (o.z >> 4) for o in objects), max(max(o.deep) + (o.z >> 4) for o in objects)
    scale, todo = (255 << 14) // ((far - near) * 4 + 1), []
    for o in objects:
        away = far * 4 - (o.z >> 4) * 4
        o.seen = set()
        for i, ((a, b, c, d), _) in enumerate(o.faces):
            (ax, ay), (bx, by), (cx, cy), (dx, dy) = o.xy[a], o.xy[b], o.xy[c], o.xy[d]
            px, py = cx - ax, cy - ay
            one, two = (bx - ax) * py - px * (by - ay) > 0, px * (dy - ay) - (dx - ax) * py > 0
            if one:
                o.seen.add(2 * i)
            if two:
                o.seen.add(2 * i + 1)
            halves = ((0,) if one and two else (1,) if one else (2,) if two else ())
            if one and two:
                px, py = dx - bx, dy - by
                if (ax - bx) * py >= px * (ay - by) or (cx - bx) * py <= px * (cy - by):
                    halves = (1, 2)
            for h in halves:
                ys = [ay, cy] + ([by] if h != 2 else []) + ([dy] if h != 1 else [])
                t, e = max(0, min(ys) + 7 >> 4), min(W, max(ys) + 7 >> 4)
                if t < e and len(todo) < SEEN:
                    todo.append(((away - o.deep[a] - o.deep[b] - o.deep[c] - o.deep[d]) * scale >> 14, (o, i, 1 if h == 1 and c != d else 2 if h == 2 else 0, t)))
    return [f for _, f in sorted(todo, key=lambda f: f[0])]


def _edge(a, b, y):
    """r3_edge -> its place in the middle of line y, its step."""
    h = b[1] - a[1]
    d = _div(b[0] - a[0] << 16, h) if h > 0 else 0
    return (a[0] << 12) + 0x8000 + (d >> 4) * (y * 16 + 8 - a[1]), d


def _ramp(d):
    w = max(256, min(1536, (~d if d < 0 else d) >> 8))
    return 0x1FE000 // w << 19 | w >> 1


class _Sheet(dict):
    """The reflections: the colour at a short place (r3_place), each worked out once."""

    def __init__(self, data):
        super().__init__()
        self.pic = struct.unpack("<%dH" % (PIC // 2), data)

    def __missing__(self, at):
        pic = self.pic
        c = pic[(at & 0x3E0) + (at >> 27)]
        if not c & 0x20:
            q = at - 0x04000010 & M32
            i, fu, fv = (q & 0x3E0) + (q >> 27), q >> 22 & 31, q & 31
            w = fu + fv
            if w <= 32:
                w, corner = 32 - w, pic[i]
            else:
                w, fu, fv, corner = w - 32, 32 - fv, 32 - fu, pic[i + 33]
            a, b = pic[i + 1], pic[i + 32]
            c = ((corner | corner << 16) & WIDE) * w + ((a | a << 16) & WIDE) * fu + ((b | b << 16) & WIDE) * fv >> 5 & WIDE
            c = (c | c >> 16) & 0xFFFF
        self[at] = c
        return c


def _span(sheet, uv, uvx, step, p, n):
    """r3_span -> the n pixels from p on."""
    at = uv + p * uvx & M32
    at = (at << 16) + (at >> 22) & M32
    a, out = sheet[at], []
    if uvx & 1:
        while n > 1:
            at = at + step & M32
            b = sheet[at]
            m = (a & b) + ((a ^ b) >> 1 & 0x7BEF)
            out += (a, (a & m) + ((a ^ m) >> 1 & 0x7BEF), m, (b & m) + ((b ^ m) >> 1 & 0x7BEF))[:n]
            a, n = b, n - 4
    else:
        while n > 1:
            at = at + step & M32
            b = sheet[at]
            out += a, (a & b) + ((a ^ b) >> 1 & 0x7BEF)
            a, n = b, n - 2
    if n == 1:
        out.append(a)
    return out


def _keep(kept, line, p, to, part, step):
    """r3_keep: what lies under the ramp of an outline, until a pixel is covered: the sum runs over."""
    w = 0
    while part >= w:
        under = line[p] if 0 <= p < H else 0
        w = part & 0xFFFF0000 | under
        kept.append((p, under, w >> 27))
        part = w + step & M32
        p += to


def _face(lines, sheet, o, i, half, y, cx, cy, inv):
    """r3_start, r3_turn and r3_spans for one face, from its first line y to its last."""
    (a, b, c, d), (ab, bc, cd, da) = o.faces[i]
    if half == 2:
        b, c, d, ab, bc = c, d, d, 2 * i, cd
    elif half == 1:
        d, da = c, 2 * i + 1
    round_ = [a, b, c, d]
    out = [n == 255 or n not in o.seen for n in (ab, bc, cd, da)]
    own = [None]
    uva, uvb, uvc, uvd = (_reflect(o, k, i, own, cx, cy, inv) for k in round_)
    pt = [o.xy[k] for k in round_]
    (ax, ay), (bx, by), (cx_, cy_), (dx_, dy_) = pt
    px, py, qx, qy = cx_ - ax, cy_ - ay, dx_ - bx, dy_ - by
    area = px * qy - qx * py
    ux = uy = vx = vy = 0
    if area >= 128:
        r = M32 // area << 4
        up, uq = (uvc >> 16) - (uva >> 16), (uvd >> 16) - (uvb >> 16)
        vp, vq = (uvc & 0xFFFF) - (uva & 0xFFFF), (uvd & 0xFFFF) - (uvb & 0xFFFF)
        ux, uy, vx, vy = (up * qy - uq * py) * r >> 32, (uq * px - up * qx) * r >> 32, (vp * qy - vq * py) * r >> 32, (vq * px - vp * qx) * r >> 32
    uvx = (ux << 16) + vx & 0xFFFFFFFE | (-1024 < ux < 1024 and -1024 < vx < 1024)
    step = (uvx << 16) + (_int(uvx + 0x200000) >> 22) << (2 if uvx & 1 else 1) & M32
    uvy = (uy << 16) + vy & 0xFFFFFFFE
    dx, dy = 16 - ax - bx, y * 32 + 16 - ay - by
    u, v = _int(ux * dx + uy * dy) >> 5, _int(vx * dx + vy * dy) >> 5
    uv = (uva & uvb) + ((uva ^ uvb) >> 1 & 0x7FFF7FFF) + (u << 16) + v & M32
    top = min(range(4), key=lambda k: (pt[k][1] << 16) + pt[k][0])                  # the uppermost corner first
    pt, out = pt[top:] + pt[:top], out[top:] + out[:top]
    er = el = r = xl = xr = dxl = dxr = rl = rr = 0
    left = 3
    while y < W:
        if er <= y:
            while True:
                b = pt[r + 1 & 3]
                er = b[1] + 7 >> 4
                if er > y:
                    break
                r += 1
                if r == left:
                    return
            xr, dxr = _edge(pt[r], b, y)
            rr = _ramp(dxr) if out[r] else 0
        if el <= y:
            while True:
                b = pt[left]
                el = b[1] + 7 >> 4
                if el > y:
                    break
                left -= 1
                if left == r:
                    return
            xl, dxl = _edge(pt[left + 1 & 3], b, y)
            rl = _ramp(dxl) if out[left] else 0
        line, kept, p0, p1, soft = lines[y], [], xl >> 16, xr >> 16, 1 if rl or rr else 0
        if soft:
            a, b = xl - ((rl & 1023) << 8), xr + ((rr & 1023) << 8)
            p0, p1 = a >> 16, b >> 16
            if p0 < p1:
                if rl:
                    _keep(kept, line, p0, 1, (256 - (a >> 8 & 255)) * (rl >> 8) & M32, rl)
                if rr:
                    _keep(kept, line, p1 - 1, -1, (b >> 8 & 255) * (rr >> 8) & M32, rr)
        p0, p1 = max(0, p0), min(H, p1)
        if p0 < p1:
            line[p0:p1] = _span(sheet, uv, uvx, step, p0, p1 - p0)
        for p, under, part in reversed(kept):
            if 0 <= p < H:
                over = line[p]
                under, over = (under | under << 16) & WIDE, (over | over << 16) & WIDE
                under = under + ((over - under) * part >> 5) & WIDE
                line[p] = (under | under >> 16) & 0xFFFF
        xl, xr, uv, y = xl + dxl, xr + dxr, uv + uvy + soft & M32, y + 1      # the screen keeps `soft` in the lowest bit of uvy


def draw(picture, data, state, step=None, second=None):
    """The objects in front of a picture (rows from the top left, RGB565) -> the same with them. state: screentheme.State; step: in 1/60 s, else from its ms;
    second: steps since its time of day changed, else as if that ran along with its ms."""
    if step is None:
        step = state.ms * STEPS // 1000
    if second is None:
        second = step - state.ms // 1000 * STEPS
    n, cam = data[8], data[9]
    line, row, zoom, turn, tilt = struct.unpack_from("<hhHHH", data, 12)
    ob, _, pic = struct.unpack_from("<III", data, 24)
    now = parts.values(state)
    v = _moves(data, 0, cam, step, now, state.sod, second)
    foc = max(100, min(500, zoom * (256 + v[3]) >> 8))
    look, objects = _look(turn + v[4], tilt + v[5]), []
    cx, cy, inv, short = row * 16, line * 16, (65536 + foc // 2) // foc * NEARBY, lambda a: max(-32000, min(32000, a))
    for i in range(n):
        model, part, first, many, _, x, y, z, size, turn, tilt, roll, _ = struct.unpack_from("<IBBBBhhhHHHHH", data, ob + 24 * i)
        v = _moves(data, first, many, step, now, state.sod, second)
        o = _Object()
        o.size, o.part = min(256, size + v[3]), part
        if o.size < 8:
            continue
        o.corners, o.faces, o.normals, o.painted = _model(data[model:model + struct.unpack_from("<I", data, model + 4)[0]])
        p = short(x + v[0]), short(y + v[1]), short(z + v[2])
        o.turn = _put(look, turn + v[4], tilt + v[5], roll + v[6])
        o.x, o.y, o.z = (_int(look[k] * p[0] + look[k + 1] * p[1] + look[k + 2] * p[2] >> 14, 16) for k in (0, 3, 6))
        if _corners(o, cx, cy, foc):
            objects.append(o)
    if not objects:
        return picture
    todo = _faces(objects)
    if not todo:
        return picture
    px, sheet = list(picture), _sheet(data[pic:pic + PIC])
    lines = [px[W - 1 - k::W] for k in range(W)]                                    # the panel's lines: our columns, from the right to the left
    for o, i, half, y in todo:
        _face(lines, sheet, o, i, half, y, cx, cy, inv)
    for k in range(W):
        px[W - 1 - k::W] = lines[k]
    return px


_sheet = functools.lru_cache(4)(_Sheet)
