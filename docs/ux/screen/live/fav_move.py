# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside Blender: Coloured glass, The street and Milled in motion.  blender -b --factory-startup -P fav_move.py -- FOLDER SHAPES.json [glass street street_snow milled milled_silver]
    FPS, SAMPLES, ONLY as in solid_move.py. In eight seconds: the minute changes at 1.6, Caps Lock is on from 4.0 to 5.6, the minute goes back at 6.1."""
import base64
import json
import os
here = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(here, "solid.py"), encoding="utf-8").read().split("\nSEE = {")[0])
J = json.load(open(FONT)); G.update(J["G"])
T, FPS = 8., int(os.environ.get("FPS", 30)); TAU, exp = 2 * pi, math.exp
CHANGE, BACK, CAPS_ON, CAPS_OFF = 1.6, 6.1, 4.0, 5.6


def ease(x): x = min(1, max(0, x)); return x * x * x * (x * (6 * x - 15) + 10)
def caps(t): return ease((t - CAPS_ON) / .25) * (1 - ease((t - CAPS_OFF) / .35))
def new_minute(t): return CHANGE < t < BACK


# ---------------------------------------------------------------- figures of real glass
def glass():
    table = Mat("#efe9dc", rough=.5, bump=.004, scale=6); cube(-80, -40, -1, 80, 120, 0, table); line = Mat("#cfc4ae", rough=.6)
    for i in range(-16, 17): cube(i * 1.9 - .035, -14, 0, i * 1.9 + .035, 30, .006, line)
    for i in range(-7, 15): cube(-32, i * 1.9 - .035, 0, 32, i * 1.9 + .035, .006, line)
    glow = []; LIT = float(os.environ.get("LIT", .4))
    def pane(c):
        m = bpy.data.materials.new("g"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); o, gl, tr, mx, lp, ab, em, ad = (t.nodes.new("ShaderNode" + n) for n in ("OutputMaterial", "BsdfGlass", "BsdfTransparent", "MixShader", "LightPath", "VolumeAbsorption", "Emission", "AddShader"))
        gl.inputs["Color"].default_value = (1, 1, 1, 1); gl.inputs["Roughness"].default_value = 0; gl.inputs["IOR"].default_value = 1.46; tr.inputs[0].default_value = tuple(.04 + .96 * v for v in rgb(c)[:3]) + (1,)
        ab.inputs["Color"].default_value = rgb(c); ab.inputs["Density"].default_value = float(os.environ.get("DEEP", 1.3)); em.inputs[0].default_value = rgb(c); em.inputs[1].default_value = 0; glow.append(em.inputs[1])
        t.links.new(gl.outputs[0], ad.inputs[0]); t.links.new(em.outputs[0], ad.inputs[1]); t.links.new(lp.outputs["Is Shadow Ray"], mx.inputs[0]); t.links.new(ad.outputs[0], mx.inputs[1]); t.links.new(tr.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], o.inputs[0]); t.links.new(ab.outputs[0], o.inputs[1]); return m
    w, gap, colon = 5.3, .55, 2.5; x = -(4 * w + 2 * gap + colon) / 2; xs = []
    for i in range(4): xs.append(x); x += w + (colon if i == 1 else gap)
    mats = [pane(c) for c in ("#ffab00", "#ff1f42", "#00b09c", "#1f5cff")]; dark = pane("#3a3d48"); figs = []
    for i, both in enumerate(("1", "0", "01", "90")): figs.append([group([shape(d, mats[i], 2.2, .24, True, (-w / 2, 0, 0))], (xs[i] + w / 2, 0, 0)) for d in both])
    shape("colon", dark, 2.2, .24, True, (-colon / 2, 0, 0))
    sky("#ffe9cf", "#a9c4dc", .55); wd = next(x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND"); sun = lamp("SUN", (31, 40, 25), 6.5, "#ffe6c4", .008, (0, 0, 0)); soft = lamp("AREA", (-10, -30, 24), 1500, "#ffffff", 20, (0, 0, 4)); panes = [card("#ffffff", 5, (-15 + 4.2 * i, -17, 15 + 5 * j), (3.7, 4.4), (-3, 0, 4)) for i in (0, 1) for j in (0, 1)]
    camera((0, -30, 15), (0, -2.6, 3.1), 36.5); suns = next(o for o in sc.objects if o.type == "LIGHT" and o.data.type == "SUN"); area = next(o for o in sc.objects if o.type == "LIGHT" and o.data.type == "AREA"); cardm = [p.data.materials[0].node_tree.nodes for p in panes]
    def drop(d):  # a figure set down on the table: it falls, bounces twice, rocks and is still -> height, lean
        if d < 0: return 14., 0.
        fall = .42
        if d < fall: return 13. * (1 - (d / fall) ** 2), .05
        e = d - fall; z = 0
        for start, long, high in ((0, .26, .75), (.26, .14, .18)):
            if start <= e < start + long: q = (e - start) / long; z = high * 4 * q * (1 - q)
        return z, .05 * exp(-e * 5) * cos(e * 19)
    def away(d): return 0 if d < 0 else 15 * (d / .5) ** 2.6 if d < .5 else 15
    def pose(t):
        k = caps(t); wd.inputs[1].default_value = .55 * (1 - .93 * k); suns.data.energy = 6.5 * (1 - .985 * k); area.data.energy = 1500 * (1 - .95 * k); a = TAU * t / T
        for g in glow: g.default_value = 1.05 * k + LIT * (1 - k)
        for n in cardm:
            for x in n:
                if x.type == "BSDF_PRINCIPLED": x.inputs["Emission Strength"].default_value = 5 * (1 - .9 * k)
        at = Vector((31 + 13 * sin(a), 40 - 3 * cos(a), 25 + 3 * cos(a))); suns.rotation_euler = (-at).to_track_quat("-Z", "Y").to_euler()
        for i in (2, 3):
            old, new = figs[i]; q = .22 * (3 - i)
            for one, out, come in ((old, CHANGE + q, BACK + q + .38), (new, BACK + q, CHANGE + q + .38)):
                if (t >= out and t < come) or (one is new and (t < come or t >= out)):
                    d = t - out; z = away(d) if 0 <= d else 15.; lean = -.05 * min(1, max(0, d) * 5)
                else: z, lean = drop(t - come) if t >= come else (0., 0.)
                one.location.z = z; one.rotation_euler = (0, lean, 0); one.children[0].hide_render = z > 13.5
    return pose


# ---------------------------------------------------------------- the house in the wet street
BITS = {"0": "111101101101111", "1": "010110010010111", "9": "111101111001111"}
def street(snow=False):
    global rnd
    src = open(os.path.join(here, "..", "clock", "places.py"), encoding="utf-8").read().replace("\r\n", "\n"); body = src[src.index("def scene_street():"):]; body = body[:body.index("\ndef ", 10)] if "\ndef " in body[10:] else body
    lit = {}
    for word in ("1009", "1010"):
        for d, c in zip(word, (0, 4, 10, 14)):
            for i, v in enumerate(BITS[d]): lit.setdefault("%d,%d" % (c + i % 3, i // 3), []).append(v == "1")
    # every window gets its own switch
    body = body.replace('Mat(c1, glow=c1, power=rnd.uniform(2.6, 3.8))', 'switch(c, r, Mat(c1, glow=c1, power=rnd.uniform(2.6, 3.8)))').replace('Mat("#e8d2a4", glow="#ffcf80", power=2.5)', 'switch(c, r, Mat("#e8d2a4", glow="#ffcf80", power=2.5))')
    body = body.replace('Mat("#ff5a36", glow="#ff3a1a", power=20)', 'SIGN').replace('lamp("AREA", (0, -1.5, top + 1.9), 900, "#ff3a1a", 6, (0, -4, 0), 2)', 'lamp("AREA", (0, -1.5, top + 1.9), 900, "#ff3a1a", 6, (0, -4, 0), 2); bpy.data.lights[-1].name = "sign"')
    sw = []
    def switch(c, r, m): b = m.b.inputs; sw.append((c, r, m, b["Emission Strength"].default_value, tuple(b["Base Color"].default_value))); return m
    sign = Mat("#46545f", rough=1, glow="#ff3a1a", power=0); space = dict(globals(), job=dict(lit={k: any(v) for k, v in lit.items()}, weather="none"), CAPS=True, switch=switch, SIGN=sign); before = set(bpy.data.lights)
    exec(body, space); space["scene_street"](); red = next(L for L in bpy.data.lights if L.type == "AREA" and L not in before and abs(L.energy - 900) < 1 and L.color[1] < .2)
    letters = [o for o in sc.objects if o.type == "CURVE" and sign.m in list(o.data.materials)]; assert letters
    pw = 1.42; W0, W1, top = -8.5 * pw, 8.5 * pw, 3.55 + 5 * 1.62 + .2; r0 = random.Random(5); when = {k: (r0.random(), r0.random()) for k in lit}
    # weather: four layers that fall at their own speed; each is there twice, one above the other, so that it never ends
    r = random.Random(9); drop, layers = Mat("#ffffff" if snow else "#cfe0ea", rough=.6 if snow else .2, glow="#ffffff" if snow else "#b8d0e0", power=.75 if snow else .55), []
    way = Vector((.10, 0, -1)) if snow else Vector((-.16, 0, -1)); H = 18.
    for n in ((1, 1, 2, 2) if snow else (5, 6, 6, 7)):
        v, f = [], []
        for _ in range(170 if snow else 135):
            x, y, z = r.uniform(-19, 19), r.uniform(-13, -1), r.uniform(0, H); q = r.uniform(.5, 1.0); s = r.uniform(.05, .11)
            for up_ in (0, 1):
                p = Vector((x, y, z)) - way * H * up_; k = len(v)
                if snow: v += [p + Vector(d) * s for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]; f += [(k, k + 2, k + 4), (k + 2, k + 1, k + 4), (k + 1, k + 3, k + 4), (k + 3, k, k + 4), (k + 2, k, k + 5), (k + 1, k + 2, k + 5), (k + 3, k + 1, k + 5), (k, k + 3, k + 5)]
                else: e = p + way * q; v += [p + Vector((-.013, 0, 0)), p + Vector((.013, 0, 0)), e + Vector((.013, 0, 0)), e + Vector((-.013, 0, 0))]; f.append((k, k + 1, k + 2, k + 3))
        layers.append((mesh("fall", v, f, drop), n))
    if snow:
        w = Mat("#eef3fa", rough=.95, bump=.05, scale=3); cube(-60, -2.6, .14, 60, -.2, .30, w); cube(-60, -40, 0, 60, -2.9, .05, Mat("#dfe7f2", rough=.8, bump=.05, scale=1.2)); cube(W0 - 1.0, -.42, top + .32, W1 + 1.0, 9.3, top + .52, w, .08); cube(W0 - .9, -.34, 3.38, W1 + .9, .1, 3.48, w, .04)
        for c in range(17):
            for q in range(5):
                if c not in (3, 7, 8, 9, 13): x, z = W0 + (c + .5) * pw, 3.55 + (4 - q + .5) * 1.62; cube(x - .60, -.32, z - .69, x + .60, 0, z - .60, w, .03)
        for x in (-9.6, -6.4, 9.2): cube(x - .14, 2.8, top + 2.3, x + 1.14, 4.1, top + 2.5, w, .05)
    # a car that comes by
    dk, gl = Mat("#0d1013", rough=.25, coat=1), Mat("#0a0f14", rough=.05, coat=1); L = [cube(-2.1, -.8, .30, 2.1, .8, .86, dk, .14), mesh("cab", [(-1.5, -.7, .84), (1.05, -.7, .84), (1.05, .7, .84), (-1.5, .7, .84), (-1.05, -.6, 1.42), (.45, -.6, 1.42), (.45, .6, 1.42), (-1.05, .6, 1.42)], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], gl), cube(-2.14, -.7, .58, -2.08, .7, .72, Mat("#ff2010", glow="#ff1808", power=16)), cube(2.08, -.7, .52, 2.14, .7, .68, Mat("#fff0d0", glow="#ffe8c0", power=30))]
    for x in (-1.3, 1.3): L.append(rod((x, -.84, .33), (x, .84, .33), .33, dk, 28))
    car = group(L, k=1.15); b = bpy.data.lights.new("beam", "SPOT"); b.energy, b.color, b.spot_size, b.spot_blend, b.shadow_soft_size = 5200, rgb("#ffe6c0")[:3], 1.0, .7, .15; bo = bpy.data.objects.new("beam", b); sc.collection.objects.link(bo); bo.parent = car; bo.location = (2.2, 0, .62); bo.rotation_euler = (pi / 2 - .10, 0, -pi / 2)
    def pose(t):
        for c, q, m, power, base in sw:
            s = lit["%d,%d" % (c, q)]; a, z = when["%d,%d" % (c, q)]; there = ease((t - CHANGE - 1.1 * a) / .10) * (1 - ease((t - BACK - 1.1 * z) / .10)); v = s[0] + (s[1] - s[0]) * there; i = m.b.inputs; i["Emission Strength"].default_value = power * v; k = .05 + .95 * v; i["Base Color"].default_value = tuple(x * k for x in base[:3]) + (1,)
        k = caps(t); d = t - CAPS_ON
        if 0 < d < .55: k *= 1 if (.05 < d < .13 or .22 < d < .30 or d > .40) else .12
        i = sign.b.inputs; i["Emission Strength"].default_value = 20 * k; i["Base Color"].default_value = tuple(x + (y - x) * k for x, y in zip(rgb("#46545f")[:3], rgb("#ff5a36")[:3])) + (1,); red.energy = 900 * k
        for o in letters: o.hide_render = k < .02   # unlit it would still read as CAPS
        for o, n in layers: o.location = way * (H * (n * t / T % 1)) + (Vector((.35 * sin(TAU * t / T * 2 + n), 0, 0)) if snow else Vector((0, 0, 0)))
        q = (t - 2.6) / 3.6; car.hide_render = not 0 < q < 1; car.location = (-24 + 48 * q, -5.6, 0)
        for o in list(car.children): o.hide_render = not 0 < q < 1
    return pose
def street_snow(): return street(True)


# ---------------------------------------------------------------- cut into metal with one cutter
def milled(silver=False):
    K = J["k"]; W_, H_ = 320, 172; w, h = W_ * K, H_ * K; sp = dict(np=np, math=math, h=h, w=w, K=K)
    src = open(os.path.join(here, "..", "clock", "light.py"), encoding="utf-8").read().replace("\r\n", "\n"); M = {n: np.frombuffer(base64.b64decode(b), np.uint8).reshape(h, w).astype(np.float32) / 255 for n, b in J["masks"].items()}; sp["M"] = M
    exec(src[src.index("def edt("):src.index("Y, X = np.mgrid")], sp); sdf, step, noise, col3, full, over = (sp[n] for n in ("sdf", "step", "noise", "rgb", "full", "over")); Y, X = np.mgrid[0:h, 0:w].astype(np.float32) / K
    z0 = noise(.45 * K, 1) * .030 + noise(30 * K, 2) * .05; col0 = np.broadcast_to(col3("#b9bdbd" if silver else "#3a3f42"), (h, w, 3)).copy(); me0, ro0 = full(1), full(.42)
    s = sdf("small", 12, 4); z0 = np.minimum(z0, -1.6 * step(-.4, .4, s)); a = step(-.35, .35, s); col0 = over(col0, col3("#17191a" if silver else "#dfe4e3"), a); me0 = over(me0, full(.2 if silver else .55), a); ro0 = over(ro0, full(.5), a)
    s = sdf("coin", 30, 4); z0 = np.where(s > -1.2, -1.6 * step(-1.2, -.3, s) + 2.6 * step(-.1, 1.6, s), z0); a = step(-.3, .3, s); col0 = over(col0, col3("#0f6b55" if silver else "#8fcfba"), a); me0 = over(me0, full(0), a); ro0 = over(ro0, full(.22), a); a = step(-.35, .35, sdf("coin_no", 6, 4)); old_no, new_no = a, step(-.35, .35, sdf("coin_new", 6, 4)); ro0 = over(ro0, full(.5), a); ink = col3("#f4f8f6" if silver else "#0b1f19"); call = col3("#2f86ff" if silver else "#ff5a30"); away_ = np.hypot(X + .5 / K - 283, Y + .5 / K - 38) - 21; face = step(-.3, .3, -away_)
    seam = sdf("seam", 12, 6); joint = .35 * np.exp(-(seam / .45) ** 2); groove = step(-.6, .6, seam); inside = step(-.3, .3, seam); shine = step(-.2, .8, seam)
    def cut(d, x0, share=1.):  # how far inside the cut each point is, when the cutter has gone `share` of its way -> distance, where the cutter is
        lines = [np.array(p) + (x0, 17) for p in J["way"][d]]; long = [np.hypot(*(p[1:] - p[:-1]).T).sum() for p in lines]; left = share * sum(long); out = np.full((h, w), 99., np.float32); tip = None
        i0, i1 = max(0, int((x0 - 6) * K)), min(w, int((x0 + 54) * K)); x, y = X[:, i0:i1] + .5 / K, Y[:, i0:i1] + .5 / K; best = np.full(x.shape, 99., np.float32)
        for p in lines:
            for a, b in zip(p[:-1], p[1:]):
                n = float(np.hypot(*(b - a)))
                if left <= 0 or n < 1e-6: continue
                e = a + (b - a) * min(1, left / n); left -= n; q = e - a; m = max(1e-9, float(q @ q)); u = np.clip(((x - a[0]) * q[0] + (y - a[1]) * q[1]) / m, 0, 1); best = np.minimum(best, np.hypot(x - a[0] - u * q[0], y - a[1] - u * q[1])); tip = e
        out[:, i0:i1] = best; return 6. - out, tip
    xs = (14, 71, 145, 202); full_ = {(d, i): cut(d, xs[i])[0] for d, i in (("1", 0), ("0", 1), ("0", 2), ("1", 2), ("9", 3), ("0", 3))}
    dots = np.maximum(*(7.5 * .7071 - (abs(X - 131.5) + abs(Y - 17 - 86 * q)) * .7071 for q in (.32, .68)))
    me = bpy.data.meshes.new("relief"); co = np.empty((h, w, 3), np.float32); co[..., 0], co[..., 1] = X + .5 / K - W_ / 2, H_ / 2 - Y - .5 / K; idx = np.arange(h * w, dtype=np.int32).reshape(h, w); q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1); n = q.size // 4
    me.vertices.add(h * w); me.loops.add(q.size); me.loops.foreach_set("vertex_index", q); me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype=np.int32)); co[..., 2] = 0; me.vertices.foreach_set("co", co.reshape(-1)); me.update(); me.polygons.foreach_set("use_smooth", np.ones(n, bool))
    ob = bpy.data.objects.new("relief", me); sc.collection.objects.link(ob); mat = bpy.data.materials.new("m"); mat.use_nodes = True; nt = mat.node_tree; bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"); me.materials.append(mat)
    for name, sock, o, kind in (("col", "Base Color", "Color", "FLOAT_COLOR"), ("metal", "Metallic", "Fac", "FLOAT"), ("rough", "Roughness", "Fac", "FLOAT"), ("glow", "Emission Strength", "Fac", "FLOAT"), ("glowc", "Emission Color", "Color", "FLOAT_COLOR")): a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_name = name; nt.links.new(a.outputs[o], bs.inputs[sock]); me.attributes.new(name, kind, "POINT")
    def give(name, a): t = me.attributes[name].data; t.foreach_set("color", np.concatenate([a, np.ones((h, w, 1), np.float32)], -1).astype(np.float32).reshape(-1)) if a.ndim == 3 else t.foreach_set("value", a.astype(np.float32).reshape(-1))
    cam = camera((0, 0, 900), (0, 0, 0), 36 * 900 / W_); cam.rotation_euler = (0, 0, 0); cam.data.clip_end = 5000; lamps = []
    for at, (sx, sy), power, c in (((-420, 420, 520), (300, 300), 5.2, "#fff6ea"), ((520, 160, 420), (160, 500), 1.6, "#dcebff"), ((0, 700, 260), (900, 60), 1.8, "#ffffff"), ((-600, 60, 300), (70, 500), 0, "#ffffff")): L = bpy.data.lights.new("l", "AREA"); L.shape, L.size, L.size_y, L.energy, L.color = "RECTANGLE", sx, sy, power * 1e6, rgb(c)[:3]; o = bpy.data.objects.new("l", L); sc.collection.objects.link(o); lamps.append((o, at))
    sky("#cfd6da", "#cfd6da", .55 if silver else .42); r = random.Random(6); steel = Mat("#f4f6f8", 1, .2); chips = []
    for k in range(64): a = r.uniform(0, TAU); o = cube(-.9, -.22, -.1, .9, .22, .1, steel); chips.append((o, a, r.uniform(26, 70), r.uniform(30, 62), r.uniform(-14, 14), k / 64))
    LONG = .95; jobs = [(3, "9", "0", CHANGE), (2, "0", "1", CHANGE + .28), (3, "0", "9", BACK - .1), (2, "1", "0", BACK + .18)]; tips = {}
    def share(d): q = min(1, max(0, d / LONG)); return .5 * q + .5 * ease(q)
    for j, (i, old, new, at) in enumerate(jobs): tips[j] = [cut(new, xs[i], share(k / 40 * LONG))[1] for k in range(1, 41)]
    last = [None]
    def message(t):  # a notification: three beats, each a quick light that fades and a wave that runs out over the metal
        out = []
        for i in range(3):
            d = t - .15 - .62 * i
            if 0 <= d < 1.15: out.append((min(1, d / .07) * exp(-max(0, d - .07) * 5.2) * (1 - .12 * i), d / 1.15))
        return out
    def pose(t):
        a = TAU * t / T
        for (o, at), swing in zip(lamps, (150, -60, 0, 0)): p = Vector((at[0] + swing * sin(a), at[1] + swing * .5 * cos(a), at[2])); o.location = p; o.rotation_euler = (-p).to_track_quat("-Z", "Y").to_euler()
        k = caps(t); state = []; hot = full(0); tipsnow = []
        now = {2: "0", 3: "9"}; close = {}; part = {}
        for i, old, new, at in jobs:
            d = t - at
            if d >= 0: now[i] = new; part[i] = min(1, max(0, (d - .30) / LONG)) * LONG; close[i] = (old, 1 - ease(d / .45))
        beats = message(t); number = ease((t - .19) / .05) * (1 - ease((t - 7.7) / .05)); key = (k, number, tuple(beats), tuple(sorted(part.items())), tuple(sorted(close.items())), tuple(now.items()))
        for j, (i, old, new, at) in enumerate(jobs):  # the chips fly from where the cutter is
            pass
        for o, ang, sp_, up_, spin, ph in chips:
            life = .42; best = None
            for j, (i, old, new, at) in enumerate(jobs):
                s0 = at + .30; q = (t - s0) - ph * LONG
                if 0 < q < life: best = (j, q)
            o.hide_render = best is None
            if best: j, q = best; e = tips[j][min(39, int(share(ph * LONG) and ph * 40))]; o.location = (e[0] - 160 + sp_ * q * cos(ang), 86 - e[1] + sp_ * q * sin(ang), 3 + up_ * q - 150 * q * q); o.rotation_euler = (spin * q, spin * .7 * q, ang + spin * q); f = 1 - (q / life) ** 3; o.scale = (f, f, f)
        if key == last[0]: return
        last[0] = key; z, col, metal, rough = z0.copy(), col0.copy(), me0.copy(), ro0.copy(); lightup = max([b[0] for b in beats] or [0]); col = over(col, call, face * .85 * lightup); col = over(col, ink, old_no * (1 - number) + new_no * number); z = z + face * 1.6 * lightup
        def pocket(s, deep):
            nonlocal z, col, metal, rough
            z = np.minimum(z, -7 * deep * step(-.8, .8, s)); z += np.where(s > 1.2, np.sin(s * TAU / 2.2) * .035 * deep, 0); m = step(-.4, .6, s) * min(1, deep * 1.6); col = over(col, col3("#15181a" if silver else "#f6f8f7"), m); metal = over(metal, full(.3 if silver else .9), m); rough = over(rough, full(.5 if silver else .34), m)
        pocket(full_["1", 0], 1); pocket(full_["0", 1], 1); pocket(dots, 1)
        for i in (2, 3):
            if i in close and close[i][1] > 0: pocket(full_[close[i][0], i], close[i][1])
            if i not in part: pocket(full_[now[i], i], 1)
            elif part[i] > 0:
                if part[i] >= LONG: pocket(full_[now[i], i], 1)
                else: s, e = cut(now[i], xs[i], share(part[i])); pocket(s, 1); hot = np.maximum(hot, np.exp(-(((X - e[0]) ** 2 + (Y - e[1]) ** 2) / 26)) * (s > -.5))
        z = np.minimum(z, -5 * k * groove) if k > 0 else z; z = z - joint * (1 - k); col = over(col, col3("#000000"), inside * k); metal = over(metal, full(0), inside * k); ring = full(0)
        for b, q in beats: ring += np.exp(-((away_ - 1.4) / 1.5) ** 2) * (2.2 if silver else 1.5) * b + np.where(away_ > 0, np.exp(-away_ / 9) * .42 * b, 0) + np.exp(-((away_ - 3 - 46 * q ** .8) / (2.2 + 4 * q)) ** 2) * .42 * (1 - q) ** 1.6
        gc = ((shine * 1.25 * k)[..., None] * col3("#58e6b0") + (hot * 2.2)[..., None] * col3("#ffb060") + ring[..., None] * call + (face * .35 * lightup * (1 - (old_no * (1 - number) + new_no * number)))[..., None] * call).astype(np.float32); glow = full(1)
        co[..., 2] = z; me.vertices.foreach_set("co", co.reshape(-1))
        for n_, a_ in (("col", col), ("metal", metal), ("rough", rough), ("glow", glow), ("glowc", gc)): give(n_, a_)
        me.update()
    return pose
def milled_silver(): return milled(True)


if __name__ == "__main__":
    still = os.environ.get("ONLY"); part, of = (int(x) for x in os.environ.get("PART", "0/1").split("/"))
    for name in ONLY or "glass street street_snow milled milled_silver".split():
        bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; rnd = random.Random(4); pose = globals()[name](); metal_ = name.startswith("milled")
        sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = os.environ.get("GPU", "HIP"); pr.get_devices()
        for d in pr.devices: d.use = d.type != "CPU" and "Graphics" not in d.name
        cy = sc.cycles; cy.device, cy.samples, cy.use_denoising, cy.max_bounces, cy.volume_bounces, cy.transparent_max_bounces, cy.sample_clamp_indirect, cy.seed, cy.denoising_use_gpu = "GPU", int(os.environ.get("SAMPLES", 48)), True, 6 if metal_ else 12, 0, 12, 0 if metal_ else 6, 1, True
        cy.transmission_bounces = 12; sc.render.use_persistent_data = True; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 640, 344, 100
        sc.view_settings.view_transform = "Standard" if metal_ else "AgX"; sc.view_settings.look = "None" if metal_ else "AgX - Medium High Contrast"; sc.render.image_settings.file_format, sc.render.image_settings.color_mode, sc.render.image_settings.compression = "PNG", "RGB", 15; os.makedirs(os.path.join(OUT, name), exist_ok=True); n = round(T * FPS)
        for i in ([round(float(x) * FPS) for x in still.split(",")] if still else range(n)):
            f = os.path.join(OUT, name, "%04d.png" % (i % n))
            if i % of != part or (not still and os.path.exists(f)): continue
            pose(i / FPS % T); sc.render.filepath = f; bpy.ops.render.render(write_still=True)
        print("DONE", name, flush=True)
