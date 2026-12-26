# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside Blender: the solid clocks in motion.  blender -b --factory-startup -P solid_move.py -- FOLDER FONT [name ...]
    BLANK=1: no date on the wind chime. FPS=30 (any rate), SAMPLES=48, ONLY=second,second for stills, PART=0/2 to share the pictures between two runs
Shapes and lamps come from solid.py. Each scene gives back pose(t); a loop is T seconds and everything follows the time, never the picture number."""
import os
here = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(here, "solid.py"), encoding="utf-8").read().split("\nSEE = {")[0])
T, FPS = 8., int(os.environ.get("FPS", 30))
TAU, exp = 2 * pi, math.exp


def ease(x): x = min(1, max(0, x)); return x * x * x * (x * (6 * x - 15) + 10)
def heavy(x, a=.09, k=.055):
    """0 to 1 with weight: leans back first, goes over by a little, settles."""
    if x <= 0: return 0.
    if x < .22: return -a * sin(pi / 2 * ease(x / .22))
    if x < .72: return -a + (1 + a + k) * ease((x - .22) / .5)
    return 1 + k * exp(-(x - .72) * 9) * cos((x - .72) * 15)
def gust(t): return 1 + .55 * exp(-((t - 4.6) / 1.3) ** 2)
def put(o, v): o.data.vertices.foreach_set("co", [float(c) for p in v for c in p]); o.data.update()


def crane():
    look(); sky("#fff6e6", "#ffffff", .55); lamp("AREA", (-6, -9, 9), 900, "#fff2dd", 3, (4, 0, 0))
    m, m2 = Mat("#fbfaf5", rough=.8), Mat("#2b3f7f", rough=.8); A, B, U = (-1.25, 0, .1), (1.25, 0, .1), (0, 0, -.95); faces = {}
    def leaf(n, k, m=m): faces[n] = mesh(n, [(0, 0, i) for i in range(k)], [tuple(range(k))], m); return faces[n]
    L = [leaf("b%d" % i, 3) for i in range(4)] + [leaf("n0", 4), leaf("n1", 3), leaf("t", 3)]
    for w, c in (("near", m), ("far", m2)):
        faces[w] = mesh(w, [(0, 0, i) for i in range(7)], [(0, 1, 4, 3), (1, 2, 5, 4), (3, 4, 6), (4, 5, 6)], c); L.append(faces[w])
    g = group(L, (3.75, 0, -.75), (.42, -.1, .42), 1.05)
    def go(t):  # how hard it works: it beats while keys go down, then glides
        return ease((t - .2) / .5) * (1 - ease((t - 5.0) / .9))
    def beat(t):  # quick push down, slower lift
        s = (t % T - .2) * 1.6; q = s % 1; w = q / .42 if q < .42 else 1 + (q - .42) / .58; return cos(pi * w) * go(t % T)
    def pose(t):
        a, late, body, soft = beat(t), beat(t - .10), beat(t - .06), beat(t - .17); rest = .60 + .05 * sin(TAU * t / T * 2)
        for w, s in (("near", -1), ("far", 1)):
            i, o = rest + .16 * (s > 0) + .52 * a, rest + .16 * (s > 0) + .68 * late; r = 1.95; base = [(-1.05, s * .1, .1), (0, s * .2, .1 + .2 * (s > 0)), (1.05, s * .1, .1)]
            mid = [(x * .5 + .25, y * .5 + s * r * cos(i), .1 + r * sin(i)) for x, y, z in base]; tip = (.5, s * r * (cos(i) + cos(o)), .1 + r * (sin(i) + sin(o))); put(faces[w], base + mid + [tip])
        lift = .30 * -body; top = (0, 0, .75 + .06 * body)
        for i, p in enumerate(((A, U, (0, -.3, 0)), (U, B, (0, -.3, 0)), (A, (0, -.3, 0), top), ((0, -.3, 0), B, top))): put(faces["b%d" % i], p)
        n, h = .16 * soft, .22 * soft; nx, nz = -2.7 + n, 2.2 - h
        put(faces["n0"], [(.1, -.14, -.85), (-1.2, -.14, .25), (nx, 0, nz), (nx + .4, 0, nz - .45)]); put(faces["n1"], [(nx, 0, nz), (nx + .4, -.05, nz - .5), (nx - .8, 0, nz - .85 + .12 * soft)]); put(faces["t"], [(-.1, -.14, -.85), (1.2, -.14, .25), (3.1, 0, 2.2 + .30 * soft)])
        g.location = (4.15 + .10 * sin(TAU * t / T), 0, -.85 + lift + .12 * sin(TAU * t / T * 2)); g.rotation_euler = (.42, -.1 + .07 * body + .03 * sin(TAU * t / T), .42)
    return pose


def boat():
    look(z=2, to=0); sky("#33508e", "#cfe0f2", .6); lamp("AREA", (6, -8, 9), 1100, "#fff0d8", 3, (0, 0, 0))
    v = [(-2.4, 0, .75), (2.4, 0, .75), (-1.2, .8, -.55), (1.2, .8, -.55), (-1.2, -.8, -.55), (1.2, -.8, -.55), (0, 0, 1.9), (-1.15, -.1, .1), (1.15, -.1, .1), (0, -.95, .45), (0, .95, .45), (-.0, -.8, -.55)]
    f = [(0, 4, 9), (4, 5, 9), (9, 5, 1), (0, 10, 2), (2, 10, 3), (10, 1, 3), (7, 8, 6), (4, 2, 3, 5), (0, 2, 4), (1, 5, 3)]
    g = group([mesh("b", v, f, Mat("#fdfbf4", rough=.75))], (3.6, 0, -.7), (.08, .2, .35), 1.05)
    def pose(t):
        a = TAU * 2 * t / T; b = gust(t); g.location = (3.6 + .22 * b * sin(a - 1.3), 0, -.62 - .19 * b * sin(a - .7)); g.rotation_euler = (.08 + .07 * b * sin(a + .4), .02 + .17 * b * cos(a - .9) + .03 * sin(2 * a), .35 + .12 * sin(a / 2 + 1))
    return pose


def koi():
    """Two fish that follow each other. The spine lies on the way the head has gone, and a wave runs down it to the tail."""
    look(); sky("#10264f", "#a9cbe8", .7); lamp("AREA", (-5, -10, 8), 1500, "#fff6e8", 3, (3, 0, 0)); n, sect = 90, 40; fish = []
    def way(s): a = TAU * s; return 4.45 + 2.15 * cos(a) + .2 * cos(2 * a + 1), 2.3 * sin(a) + .2 * sin(2 * a)
    for at, k, body, spot, seed in ((0., .66, "#f8f4ea", "#e2401c", 0), (.5, .56, "#f08a1e", "#f8f0dc", 2.2)):
        f = [(sect * i + j, sect * i + (j + 1) % sect, sect * (i + 1) + (j + 1) % sect, sect * (i + 1) + j) for i in range(n) for j in range(sect)]
        o = mesh("k", [(0, 0, 0)] * (sect * (n + 1)), f, Mat(body, rough=.25, coat=.6), True); o.data.materials.append(Mat(spot, rough=.25, coat=.6).m)
        for p in o.data.polygons:
            s = (p.index // sect) / n; w = TAU * (p.index % sect) / sect; q = sin(s * 14 + 1.3 * sin(w) + seed) + .45 * sin(3 * w + 9 * s + seed) + .3 * sin(31 * s + 2 * w); p.material_index = int(q > .25 and s > .05)
        fin = Mat(body, rough=.4); tail = mesh("tail", [(0, 0, 0)] * 6, [(0, 1, 2), (0, 2, 3), (1, 4, 2), (2, 5, 3)], fin); fins = [mesh("fin", [(0, 0, 0)] * 4, [(0, 1, 2, 3)], fin) for _ in (0, 1)]; eyes = [ball(0, 0, 0, .09 * k, Mat("#0a0a0a", rough=.1), 12) for _ in (0, 1)]
        fish.append((at, k, o, tail, fins, eyes))
    def pose(t):
        for at, k, o, tail, fins, eyes in fish:
            head = t / T + at + .012 * sin(TAU * 4 * t / T); long = 5.2 * k / 15.3
            def spine(s):
                x, z = way(head - long * s); x2, z2 = way(head - long * s + .004); d = math.hypot(x2 - x, z2 - z); ax, az = (x2 - x) / d, (z2 - z) / d; q = k * (.05 + .42 * max(0, s) ** 1.7) * sin(TAU * (8 * t / T - .85 * s) + 9 * at); return x - az * q, z + ax * q
            def frame(s):
                x, z = spine(s); a, b = spine(s - .02), spine(s + .02); d = math.hypot(a[0] - b[0], a[1] - b[1]); return x, z, (a[0] - b[0]) / d, (a[1] - b[1]) / d
            v = []
            for i in range(n + 1):
                s = i / n; w = k * (.78 * (sin(pi * min(1, (s * .93 + .07)) ** .62) ** .8) + .03); x, z, ax, az = frame(s)
                for j in range(sect): c = TAU * j / sect; v.append((x - az * w * cos(c), -.55 * w * sin(c), z + ax * w * cos(c)))
            put(o, v)
            def at_(s, side, back=0., y=0.): x, z, ax, az = frame(s); return x - az * side * k - ax * back * k, y * k, z + ax * side * k - az * back * k
            put(tail, [at_(.97, 0), at_(1.10, -.55), at_(1.09, 0), at_(1.10, .55), at_(1.27, -.85, 0, .05), at_(1.27, .85, 0, .05)])
            for f, sd in zip(fins, (-1, 1)): r = .18 * sin(TAU * 4 * t / T + sd * .7 + 5 * at); put(f, [at_(.2, sd * .55), at_(.32 + .05 * r, sd * (1.6 + r), 0, .1), at_(.42, sd * (1.25 + r), 0, .1), at_(.31, sd * .6)])
            for e, sd in zip(eyes, (-1, 1)): e.location = at_(.07, sd * .4, 0, -.24)
    return pose


def furin():
    look(); sky("#dcecf7", "#ffffff", .8); lamp("AREA", (-7, -8, 9), 900, "#ffffff", 3, (4, 0, 1)); card("#ffffff", 5, (-3, -9, 5), (2, 5), (4, 0, 1)); card("#5d8fd0", 3, (12, -4, 2), (3, 8), (4, 0, 1))
    p = [(1.75 * sin(a), 1.7 * cos(a)) for a in [2.25 - 2.2 * k / 40 for k in range(41)]]; q = [(r * .94, h * .94) for r, h in p[::-1]]
    red, cord = Mat("#e2401c", rough=.35, coat=.5), Mat("#c0331a", rough=.8); up = 5.
    L = [lathe(p + q, Mat("#d7ecff", rough=.0, glass=1, ior=1.35)), rod((0, 0, 1.65), (0, 0, up), .045, cord, 8)]
    for a, h in ((-.5, .1), (.55, -.35), (.05, .75)):
        x, z = 1.62 * sin(a), h; y = -math.sqrt(max(0, 1.72 ** 2 - x * x - z * z)) - .03; L.append(mesh("p", [(x - .35, y, z), (x - .05, y - .03, z + .17), (x + .25, y, z), (x - .05, y - .03, z - .17), (x + .52, y + .03, z + .2), (x + .52, y + .03, z - .2)], [(0, 1, 2, 3), (2, 4, 5)], red))
    for o in L: o.location.z -= up
    bell = group(L, (4.6, 0, 1.75 + up)); inner = [rod((0, 0, 0), (0, 0, -2.6), .03, cord, 8), ball(0, 0, -2.15, .3, Mat("#f4f4f4", rough=.1, glass=.6))]; clap = group(inner, (0, 0, 1.6 - up)); clap.parent = bell
    paper = group([mesh("s", [(-.75, 0, 0), (.75, 0, 0), (.75, 0, -2.6), (-.75, 0, -2.6)], [(0, 1, 2, 3)], Mat("#d8331c" if os.environ.get("BLANK") else "#fffdf6", rough=.8)), *((words("24", 0, -1.15, 1.25, Mat("#1f2f63", rough=.8), y=-.03, deep=0, bevel=0), words("DEC", 0, -2.15, .72, Mat("#e2401c", rough=.8), y=-.03, deep=0, bevel=0)) if not os.environ.get("BLANK") else [mesh("sun", [(.40 * cos(TAU * i / 40), -.03, -.95 + .40 * sin(TAU * i / 40)) for i in range(40)], [tuple(range(40))], Mat("#fff3dc", rough=.8))] + [mesh("sea", [(-.75 + 1.5 * i / 30, -.03, z + w + .09 * sin(TAU * i / 15)) for w in (0, .10) for i in range(31)], [(i, i + 1, i + 32, i + 31) for i in range(30)], Mat("#fff3dc", rough=.8)) for z in (-1.75, -2.02, -2.29)])], (0, 0, -2.6)); paper.parent = clap
    # three hanging things, one on the other, pushed by a wind that repeats; after a few rounds the swing repeats as well
    N = 1920; dt = T / N; A = [0.] * 3; V = [0.] * 3; keep = []; w2 = (3.2, 13., 17.); drag = (.9, 1.0, 1.7); push = (.12, .9, 3.4); spin = [0., 0.]
    for i in range(N * 6):
        t = i % N * dt; wind = .25 + 1.35 * exp(-((t - 1.3) / .55) ** 2) + .9 * exp(-((t - 2.7) / .5) ** 2) + 1.1 * exp(-((t - 5.6) / .7) ** 2) + .12 * sin(TAU * 3 * t / T)
        ac = [-w2[0] * A[0] - drag[0] * V[0] + push[0] * wind, 0, 0]; ac[1] = -w2[1] * A[1] - drag[1] * (V[1] - .4 * V[0]) + push[1] * wind - .35 * ac[0]; ac[2] = -w2[2] * (A[2] - .15 * A[1]) - drag[2] * (V[2] - .3 * V[1]) + push[2] * wind - .45 * ac[1]
        for k in range(3): V[k] += ac[k] * dt; A[k] += V[k] * dt
        spin[1] += (-9 * (spin[0] - .30) - 1.1 * spin[1] + 4.5 * (wind - .5) * sin(2.6 * t + 1)) * dt; spin[0] += spin[1] * dt
        if i >= N * 5: keep.append((A[0], A[1], A[2], spin[0]))
    def pose(t): a, b, c, s = keep[int(t / dt) % N]; bell.rotation_euler = (0, -a, -.1); clap.rotation_euler = (0, -b, 0); paper.rotation_euler = (0, -c, s)
    return pose


def top():
    look(z=5, to=-.3, focus=(3.6, 0, 0), stop=1.4); sky("#200806", "#ffd7b0", .35); lamp("AREA", (-6, -7, 9), 1500, "#ffe6c8", 2.5, (2, 0, 0)); card("#ffffff", 6, (6, 6, 8), (6, 3)); cube(-30, -30, -2.7, 30, 30, -2.5, Mat("#8e1208", rough=.12, coat=1))
    cs = ("#f3ead7", "#1f2f63", "#d9a441", "#c22a12", "#f3ead7", "#1f2f63"); L, rs = [], [.35, .9, 1.25, 1.75, 2.0, 2.35, 2.6]
    for c, a, b in zip(cs, rs, rs[1:]):
        h = lambda r: .95 - .55 * (r / 2.6) ** 2; o = lathe([(a, h(a)), (b, h(b))], Mat(c, rough=.2, coat=.8), n=96); L.append(o); other = {.35: "#d9a441", 1.25: "#c22a12", 2.35: "#f3ead7"}.get(a)
        if other:
            o.data.materials.append(Mat(other, rough=.2, coat=.8).m); parts = {.35: 5, 1.25: 8, 2.35: 12}[a]
            for q in o.data.polygons: q.material_index = int(q.index % 96 * parts / 96 % 1 < .42)
    L += [lathe([(.05, -1.85), (.28, -1.4), (1.2, -.75), (2.5, -.1), (2.65, .15), (2.6, .4)], Mat("#c22a12", rough=.2, coat=.8)), lathe([(.35, .9), (.3, 1.2), (.2, 1.5), (.24, 2.3), (0, 2.35)], Mat("#1a0d08", rough=.3, coat=.8))]
    for o in L: o.location.z += 1.85
    own = group(L, k=.94); lean = group([own]); way = group([lean]); foot = Vector((3.75, 0, -2.49)); way.location = foot
    N = 1600; dt = T / N; speed, turn, angle, prec, tab = [], 0., [], 0., []
    for i in range(N):  # keys until 4.2 s; then it runs down, leans over and wanders, until the next key throws it up again
        t = i * dt; s = 1 - .82 * ease((t - 4.0) / 2.6) * (1 - ease((t - 7.2) / .7)); lo = 1 - s; turn += TAU * 2.6 * s * dt; prec += TAU * (.35 + .75 * lo) * dt; tab.append((turn, .045 + .30 * lo ** 1.35, prec, lo))
    kt, kp = round(turn / TAU) * TAU / turn, max(1, round(prec / TAU)) * TAU / prec
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = .5; frames = round(T * FPS)
    for i in range(-1, frames + 2):
        r = tab[int(i / FPS / dt) % N]; whole = i // frames; own.rotation_euler = (0, 0, r[0] * kt - r[2] * kp + whole * TAU * 0); own["z"] = 0; lean.rotation_euler = (r[1], 0, 0); way.rotation_euler = (0, 0, r[2] * kp); way.location = foot + Vector((.35 * r[3] * sin(r[2] * kp), .3 * r[3] * cos(r[2] * kp), 0))
        if whole: own.rotation_euler.z += whole * (round(turn * kt / TAU) - round(prec * kp / TAU)) * TAU; way.rotation_euler.z += whole * round(prec * kp / TAU) * TAU
        for o, w in ((own, "rotation_euler"), (lean, "rotation_euler"), (way, "rotation_euler"), (way, "location")): o.keyframe_insert(w, frame=i)
    return None


def bearing():
    look(focus=None); studio(2.2, low="#6b7580", high="#dfe6ee"); card("#ff3a1c", 9, (-9, -3, -2), (3, 8)); card("#ffffff", 8, (5, -9, 6), (6, 2)); card("#ffffff", 5, (-6, -9, 5), (2, 6))
    st, dk, red = Mat(**CHROME), Mat("#15171a", 1, .35), Mat("#e0301a", rough=.35, coat=.6)
    def marks(n, r, h, m, size=.10): return [lathe([(0, h), (size, h)], m, (r * cos(TAU * i / n), r * sin(TAU * i / n), 0), n=20) for i in range(n)]
    outer = group([lathe([(2.3, -.55), (3.0, -.55), (3.0, .55), (2.3, .55), (2.3, .3), (2.2, 0), (2.3, -.3), (2.3, -.55)], st)] + marks(4, 2.65, .556, dk) + marks(4, 2.65, -.556, dk))
    inner = group([lathe([(1.0, -.55), (1.6, -.55), (1.6, -.3), (1.7, 0), (1.6, .3), (1.6, .55), (1.0, .55), (1.0, -.55)], st)] + marks(3, 1.3, .556, red, .13) + marks(3, 1.3, -.556, red, .13))
    cage = group([band(2.15, .28, .4, red)] + [ball(1.95 * cos(TAU * i / 9), 1.95 * sin(TAU * i / 9), 0, .5, st, 32) for i in range(9)]); shaft = group([lathe([(0, -3.6), (.62, -3.6), (.62, 3.2), (.5, 3.4), (0, 3.4)], dk), cube(-.08, -.66, 2.3, .08, -.5, 3.1, red), cube(-.45, -.07, 3.38, .45, .07, 3.415, red)])
    whole = group([outer, inner, cage, shaft], (4.1, 0, 0), (.62, .9, .2), .86)
    def pose(t):
        def out(at, back): return heavy((t - at) / 1.5, .05, .06) - heavy((t - back) / 1.5, .05, .03)
        w = TAU * t / T; outer.location.z = -1.75 * out(1.3, 5.6); inner.location.z = 1.8 * out(1.55, 5.3); cage.location.z = .15 * out(1.4, 5.45); shaft.location.z = .35 * out(1.75, 5.2)
        inner.rotation_euler.z = shaft.rotation_euler.z = 2 * w; cage.rotation_euler.z = w * 8 / 9; outer.rotation_euler.z = -w / 4; whole.rotation_euler = (.62 + .10 * sin(w), .9 + .16 * sin(w - .8), .2)
    return pose


def city():
    cam = camera((9, -17, 13), (.6, 0, 1.6), 44); sky("#04120f", "#0c2b26", .5); lamp("AREA", (8, -10, 12), 2600, "#bfffe8", 5, (0, 0, 0)); cube(-14, -14, -1.3, 14, 14, -1.2, Mat("#06110f", .2, .3)); r, tow = random.Random(3), []
    for i in range(10):
        for j in range(3):
            c = "#22ffc0" if i < 6 else "#f2e41b" if i < 9 else "#ff4a1c"; x, y = (i - 4.5) * 1.12, (j - 1) * 1.25; a, b = cube(-.42, -.5, 0, .42, .5, 1, Mat("#0b1f1c", .2, .4, glow=c, power=.09)), cube(-.42, -.5, 0, .42, .5, .12, Mat("#000000", glow=c, power=1.5)); a.location = b.location = (x, y, -1.2); tow.append((i, j, a, b, r.random(), r.random()))
    def hit(d, up, down): return ease(d / up) if d < up else exp(-(d - up) / down)
    def level(i, j, q, t):  # drums low on the left, a tune in the middle, small quick ones on the right
        s = 0
        if i < 4: s = max((1.0 if b % 2 == 0 else .62) * hit((t - b * .5) % T, .11, .22) for b in range(16)) * (1 - .16 * i)
        if 2 <= i < 8:
            for b, n in enumerate((3, 5, 4, 6, 3, 7, 5, 4, 2, 5, 6, 4, 7, 5, 3, 6)): s = max(s, exp(-((i - n) / .95) ** 2) * .95 * hit((t - b * .5 - .25 * (b % 3 == 1)) % T, .09, .30))
        if i >= 6: s = max(s, max((.35 + .4 * ((b * 7 + i * 3) % 5) / 4) * hit((t - b * .25) % T, .07, .12) for b in range(32)))
        return s
    def pose(t):
        for i, j, a, b, q, q2 in tow:
            h = .30 + .25 * q + (3.9 + .02 * i) * level(i, j, q, t - .07 * (2 - j)) * (.62 + .19 * j); cap = max(.30 + .25 * q + (3.9 + .02 * i) * level(i, j, q, t - .07 * (2 - j) - .03 * k) * (.62 + .19 * j) - 7 * (.03 * k) ** 1.7 for k in range(16)); a.scale.z = h; b.location.z = -1.2 + max(h, cap) + .015
        w = TAU * t / T; at = Vector((9 + .9 * sin(w), -17 + .5 * cos(w), 13)); cam.location = at; cam.rotation_euler = (Vector((.6, 0, 1.6)) - at).to_track_quat("-Z", "Y").to_euler()
    return pose


def chrome():
    look(); sky("#16061f", "#ff7a4a", .8); card("#ff2f7a", 9, (-9, -7, 2), (3, 9)); card("#35c8ff", 9, (9, -7, -1), (3, 9)); card("#ffe07a", 7, (0, -10, 9), (12, 2)); card("#ffffff", 9, (2, -14, 1), (1, 9)); m = Mat("#ffffff", 1, .05); figs = []
    for s, x in (("1", -5.0), ("0", -2.1), ("01", 2.1), ("90", 5.05)):
        g = [words(c, 0, -1.95, 5.6, m, deep=.42, bevel=.13) for c in s]
        for o in g: o.data.bevel_resolution = 5
        figs.append((group(g, (x, 0, 0)), g, x))
    dots_ = [ball(0, 0, z, .42, m) for z in (-.9, .9)]
    def pose(t):
        w = TAU * t / T; new = False
        for i, (g, two, x) in enumerate(figs):
            sway = .20 * sin(w - .45 * i) + .07 * sin(2 * w - .3 * i); go = 0.
            if len(two) > 1:
                first, second = 2.0 + .22 * (3 - i), 5.7 + .22 * (3 - i); a, b = heavy((t - first) / 1.7, .05, .03), heavy((t - second) / 1.7, .05, .03); go = (a + b) * TAU; new = a > .25 and b < .25
                for o, on in zip(two, (not new, new)): o.hide_render = not on
            g.rotation_euler.z = sway + go; hop = abs(sin(go / 2)) if go % TAU > 1e-6 else 0; g.location.z = .16 * hop
        for i, d in enumerate(dots_): d.location.x = .05 * sin(w + i)
    return pose


def cubes():
    look(z=3.4, to=-.1); sky("#d8d2c8", "#ffffff", .75); lamp("AREA", (-7, -7, 10), 1500, "#fff6ea", 2.5, (0, 0, 0)); cube(-60, -60, -2.4, 60, 60, -2.2, Mat("#d9d2c6", rough=.75)); ink = Mat("#f4efe6", rough=.6); L, k = [], 1.55
    for i, (x, c, r, s) in enumerate(((-5.55, "#1b1e24", .1, "11"), (-1.95, "#1b1e24", -.05, "00"), (1.95, "#1b1e24", .06, "01"), (5.55, "#d63a1e", -.12, "90"))):
        parts = [cube(-k, -k, -k, k, k, k, Mat(c, rough=.45, coat=.3), .22)]
        for f, turn in enumerate((pi / 2, 0, -pi / 2, -pi)):  # front, top, back, floor: it always rolls the same way
            o = words(s[f % 2], 0, 0, 2.9, ink, deep=0, bevel=0, turn=(turn, 0, 0)); up = Vector((0, cos(turn), sin(turn))); n = Vector((0, -sin(turn), cos(turn))); o.location = n * (k + .006) - up * 1.02; parts.append(o)
        roll = group(parts); L.append((group([roll], (x, 0, -.64)), roll, x, r))
    def jump(d):  # crouch, up, over, down, a small bounce -> height, turn
        up, air = .28, .62
        if d <= 0: return 0., 0., 0.
        if d < up: return 0., -.10 * ease(d / up), -.05 * sin(pi * d / up)
        q = (d - up) / air
        if q < 1: return 1.35 * 4 * q * (1 - q), -.10 + (pi / 2 + .10) * ease(q * 1.02), .04 * sin(pi * q)
        e = d - up - air; b = .30
        return (.16 * 4 * (e / b) * (1 - e / b) if e < b else 0.), pi / 2, -.07 * exp(-e * 11) * cos(e * 26)
    def pose(t):
        land = []
        for i, (g, roll, x, r) in enumerate(L):
            z = turn = sq = 0.
            if i > 1:
                for at in (1.9 + .30 * (3 - i), 5.7 + .30 * (3 - i)): a, b, c = jump(t - at); z += a; turn += b; sq += c; land.append((at + .9, i))
            g.location.z = -.64 + z + k * sq; g.scale = (1 - sq * .5, 1 - sq * .5, 1 + sq); roll.rotation_euler.x = turn; g.rotation_euler.z = r + (.05 * sin(turn * 2) if i > 1 else 0)
        for i, (g, roll, x, r) in enumerate(L):  # the others feel it land
            s = sum(exp(-(t - at) * 9) * sin((t - at) * 30) / (1 + abs(i - j)) for at, j in land if t > at and j != i); g.location.x = x; g.rotation_euler.y = .012 * s; g.location.z += .02 * abs(s)
    return pose


def globe():
    look(focus=None); studio(.7, "#eaf4ff", "#0a1020", "#33486a"); card("#ffffff", 7, (-5, -8, 7), (2, 4), (4, 0, 0)); card("#7fb4ff", 3, (11, -4, 2), (2, 7), (4, 0, 0))
    ball(4.1, 0, .55, 2.75, Mat("#ffffff", rough=0, glass=1, ior=1.06), 96); lathe([(0, -3.9), (2.5, -3.9), (2.45, -3.4), (2.0, -2.6), (1.75, -1.75), (0, -1.75)], Mat("#3a2016", rough=.35, coat=.6), (4.1, 0, 0)); band(2.12, .16, .15, Mat(**BRASS), (4.1, 0, -2.55)); lathe([(0, -1.2), (.9, -1.25), (1.7, -1.45), (2.0, -1.75)], Mat("#f2f7ff", rough=.9), (4.1, 0, 0))
    w, rf, lit, g = Mat("#a8623c", rough=.8), Mat("#eef4ff", rough=.9), Mat("#000000", glow="#ffc060", power=7), Mat("#24523c", rough=.9)
    group([cube(-.6, -.5, 0, .6, .5, .75, w), mesh("roof", [(-.78, -.68, .7), (.78, -.68, .7), (.78, .68, .7), (-.78, .68, .7), (-.78, 0, 1.45), (.78, 0, 1.45)], [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5)], rf), cube(.25, -.1, 1.0, .45, .1, 1.6, w), cube(-.42, -.52, .25, -.12, -.49, .55, lit), cube(.12, -.52, .25, .42, -.49, .55, lit)], (3.75, -.2, -1.35), (0, 0, .35), 1.15)
    fire = lamp("POINT", (3.6, -1.4, -.8), 14, "#ffb050", .2); trees = []
    for x, y, k in ((5.35, .1, 1.), (2.75, .7, .8), (5.0, -.9, .6)): trees.append(group([lathe([(.62 * k * (1 - .25 * i), (.2 + .5 * i) * k), (0, (1.0 + .5 * i) * k)], g, n=9, smooth=False) for i in range(3)], (x, y, -1.4)))
    r = random.Random(7); white = Mat("#ffffff", rough=.6, glow="#ffffff", power=.5); flakes = [(ball(0, 0, 0, r.uniform(.03, .062), white, 8), 2.5 * math.sqrt(r.random()), TAU * r.random(), r.random(), r.choice((1, 1, 2)), r.uniform(.05, .22), TAU * r.random()) for _ in range(230)]
    def blow(t): return 1.2 * ease((t - 1.0) / 2.2) + .0 * t   # a gust carries them round
    def pose(t):
        a = TAU * t / T; wind = 1.1 * exp(-((t - 2.6) / 1.1) ** 2)
        for o, rad, ang, z0, n, sw, ph in flakes:
            z = 1 - (z0 + n * t / T) % 1; q = ang + a + .5 * wind * sin(ph) + sw * sin(3 * a + ph); d = rad * (1 - .12 * wind) + sw * sin(2 * a + ph); p = Vector((d * cos(q), d * sin(q), -1.75 + 4.3 * z + .5 * wind * sin(ph + a))); room = 2.52 - p.length; o.location = Vector((4.1, 0, .55)) + p; k = min(1, max(0, room * 7)) * min(1, max(0, (p.z + 1.85) * 6)); o.scale = (k, k, k)
        for i, o in enumerate(trees): o.rotation_euler = (0, .02 * sin(2 * a + i) + .07 * wind * (1 + .4 * sin(7 * a + i)), 0)
        lit.b.inputs["Emission Strength"].default_value = 7 + 1.2 * sin(5 * a) * sin(3 * a + 1)
    return pose


SEE = {"crane", "boat", "koi", "furin", "bearing", "chrome"}  # these stand before a drawn ground
if __name__ == "__main__":
    part, of = (int(x) for x in os.environ.get("PART", "0/1").split("/")); still = os.environ.get("ONLY")
    for name in ONLY or "crane boat koi furin top bearing city chrome cubes globe".split():
        bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; rnd = random.Random(4); sc.render.fps = FPS; pose = globals()[name]()
        sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = os.environ.get("GPU", "HIP"); pr.get_devices()
        for d in pr.devices: d.use = d.type != "CPU" and "Graphics" not in d.name
        cy = sc.cycles; cy.device, cy.samples, cy.use_denoising, cy.max_bounces, cy.volume_bounces, cy.transparent_max_bounces, cy.sample_clamp_indirect = "GPU", int(os.environ.get("SAMPLES", 48)), True, 8, 0, 8, 6
        cy.transmission_bounces, cy.seed, cy.denoising_use_gpu = 8, 1, True; sc.render.use_persistent_data = True; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 640, 344, 100; sc.render.film_transparent = name in SEE
        sc.view_settings.view_transform = "Standard" if name in ("crane", "boat", "koi", "furin") else "AgX"; sc.view_settings.look = "None" if sc.view_settings.view_transform == "Standard" else "AgX - Medium High Contrast"
        sc.render.image_settings.file_format, sc.render.image_settings.color_mode, sc.render.image_settings.compression = "PNG", "RGBA", 15; os.makedirs(os.path.join(OUT, name), exist_ok=True)
        n = round(T * FPS); frames = [round(float(x) * FPS) for x in still.split(",")] if still else range(n)
        for i in frames:
            f = os.path.join(OUT, name, "%04d.png" % (i % n))
            if i % of != part or (not still and os.path.exists(f)): continue
            sc.frame_set(i)
            if pose: pose(i / FPS % T)
            sc.render.filepath = f; bpy.ops.render.render(write_still=True)
        print("DONE", name, flush=True)
