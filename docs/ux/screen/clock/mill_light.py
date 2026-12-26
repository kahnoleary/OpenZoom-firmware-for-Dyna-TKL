# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside Blender: the sheets of mill_shapes.py as relief in gunmetal and silver, lit.   blender -b --factory-startup -P mill_light.py -- SHAPES.json FOLDER [metal ...]
Step 2 of 3. Writes FOLDER/<metal>/<sheet>.png, 640 x 344. Height, colour, metal and roughness of every point are worked out here from the outlines."""
import base64
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

SHAPES, OUT, *ONLY = sys.argv[sys.argv.index("--") + 1:]
here = os.path.dirname(os.path.abspath(__file__))
import random                                                                                     # noqa: E402
from mathutils import Euler                                                                      # noqa: E402,F401
read = lambda n: open(os.path.join(here, n), encoding="utf-8").read().replace("\r\n", "\n")
G, src = {}, read("worlds.py")
exec(src[src.index("def rgb("):src.index('exec(open(job["scenes"]')])                            # its materials, camera and sky
J = json.load(open(SHAPES))
K, W, H, TAU = J["k"], 320, 172, 2 * math.pi
w, h = W * K, H * K
M = {n: np.frombuffer(base64.b64decode(b), np.uint8).reshape(h, w).astype(np.float32) / 255 for n, b in J["masks"].items()}
sp = dict(np=np, math=math, h=h, w=w, K=K, M=M)
src = read("light.py")
exec(src[src.index("def edt("):src.index("Y, X = np.mgrid")], sp)                                # distances and noise
sdf, step, noise, col3, full, over = (sp[n] for n in ("sdf", "step", "noise", "rgb", "full", "over"))
Y, X = np.mgrid[0:h, 0:w].astype(np.float32) / K
F = J["figure"]
SDF = {n: sdf(n, 12, 6) for n in M}


def cut(d, x0):
    """How far inside the way of the cutter (12 pixels wide) each point lies."""
    x, y, best = X + .5 / K, Y + .5 / K, full(99.)
    for p in J["way"][d]:
        p = np.array(p) + (x0, F["y"])
        for a, b in zip(p[:-1], p[1:]):
            q = b - a; m = max(1e-9, float(q @ q)); u = np.clip(((x - a[0]) * q[0] + (y - a[1]) * q[1]) / m, 0, 1)
            best = np.minimum(best, np.hypot(x - a[0] - u * q[0], y - a[1] - u * q[1]))
    return F["t"] / 2 - best


dots = np.maximum(*(7.5 * .7071 - (abs(X - 131.5) + abs(Y - F["y"] - F["h"] * q)) * .7071 for q in (.32, .68)))


def surface(silver, s):
    z = noise(.45 * K, 1) * .030 + noise(30 * K, 2) * .05
    col, metal, rough = np.broadcast_to(col3("#b9bdbd" if silver else "#3a3f42"), (h, w, 3)).copy(), full(1), full(.42)
    if "small" in s:
        d = SDF[s["small"]]; a = step(-.35, .35, d)
        z = np.minimum(z, -1.6 * step(-.4, .4, d)); col, metal, rough = over(col, col3("#17191a" if silver else "#dfe4e3"), a), over(metal, full(.2 if silver else .55), a), over(rough, full(.5), a)
    if "coin" in s:
        d = SDF["coin"]; a = step(-.3, .3, d)
        z = np.where(d > -1.2, -1.6 * step(-1.2, -.3, d) + 2.6 * step(-.1, 1.6, d), z); col, metal, rough = over(col, col3("#0f6b55" if silver else "#8fcfba"), a), over(metal, full(0), a), over(rough, full(.22), a)
    pockets = [] if "plain" in s else [dots]
    pockets += [cut(d, x) for d, x in zip(s.get("digits", ""), F["xs"])]
    for d in pockets:
        z = np.minimum(z, -7 * step(-.8, .8, d)) + np.where(d > 1.2, np.sin(d * TAU / 2.2) * .035, 0); m = step(-.4, .6, d)
        col, metal, rough = over(col, col3("#15181a" if silver else "#f6f8f7"), m), over(metal, full(.3 if silver else .9), m), over(rough, full(.5 if silver else .34), m)
    k, d, glow = s.get("caps", 0), SDF["seam"], np.zeros((h, w, 3), np.float32)
    if "plain" not in s:
        inside = step(-.3, .3, d) * k
        z = np.minimum(z, -5 * step(-.6, .6, d)) if k else z - .35 * np.exp(-(d / .45) ** 2)
        col, metal, rough = over(col, col3("#000000"), inside), over(metal, full(0), inside), rough
        glow = (step(-.2, .8, d) * 1.25 * k)[..., None] * col3("#58e6b0")
    return z, col, metal, rough, glow.astype(np.float32)


for name in ONLY or ("gunmetal", "silver"):
    silver = name == "silver"
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; rnd = random.Random(4)
    me = bpy.data.meshes.new("relief"); co = np.empty((h, w, 3), np.float32); co[..., 0], co[..., 1], co[..., 2] = X + .5 / K - W / 2, H / 2 - Y - .5 / K, 0
    idx = np.arange(h * w, dtype=np.int32).reshape(h, w); q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1); n = q.size // 4
    me.vertices.add(h * w); me.loops.add(q.size); me.loops.foreach_set("vertex_index", q); me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype=np.int32))
    me.vertices.foreach_set("co", co.reshape(-1)); me.update(); me.polygons.foreach_set("use_smooth", np.ones(n, bool))
    ob = bpy.data.objects.new("relief", me); sc.collection.objects.link(ob); mat = bpy.data.materials.new("m"); mat.use_nodes = True; nt = mat.node_tree; bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"); me.materials.append(mat)
    for a, sock, o, kind in (("col", "Base Color", "Color", "FLOAT_COLOR"), ("metal", "Metallic", "Fac", "FLOAT"), ("rough", "Roughness", "Fac", "FLOAT"), ("glowc", "Emission Color", "Color", "FLOAT_COLOR")):
        x = nt.nodes.new("ShaderNodeAttribute"); x.attribute_name = a; nt.links.new(x.outputs[o], bs.inputs[sock]); me.attributes.new(a, kind, "POINT")
    bs.inputs["Emission Strength"].default_value = 1
    cam = camera((0, 0, 900), (0, 0, 0), 36 * 900 / W); cam.rotation_euler = (0, 0, 0); cam.data.clip_end = 5000
    for at, (sx, sy), power, c in (((-420, 420, 520), (300, 300), 5.2, "#fff6ea"), ((520, 160, 420), (160, 500), 1.6, "#dcebff"), ((0, 700, 260), (900, 60), 1.8, "#ffffff")):
        if at[0]: at = (at[0], at[1] + (75 if at[0] < 0 else -30), at[2])                         # where the moving preview has them at its beginning
        L = bpy.data.lights.new("l", "AREA"); L.shape, L.size, L.size_y, L.energy, L.color = "RECTANGLE", sx, sy, power * 1e6, rgb(c)[:3]
        o = bpy.data.objects.new("l", L); sc.collection.objects.link(o); o.location = at; o.rotation_euler = (-Vector(at)).to_track_quat("-Z", "Y").to_euler()
    sky("#cfd6da", "#cfd6da", .55 if silver else .42)
    sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = os.environ.get("GPU", "HIP"); pr.get_devices()
    for d in pr.devices: d.use = d.type != "CPU" and "Graphics" not in d.name
    cy = sc.cycles; cy.device, cy.samples, cy.use_denoising, cy.max_bounces, cy.seed, cy.denoising_use_gpu = "GPU", int(os.environ.get("SAMPLES", 256)), True, 6, 1, True
    r = sc.render; r.use_persistent_data = True; r.resolution_x, r.resolution_y, r.resolution_percentage = 640, 344, 100
    sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"; r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGB"; r.dither_intensity = 0
    os.makedirs(os.path.join(OUT, name), exist_ok=True)
    for sheet, s in J["sheets"].items():
        z, col, metal, rough, glow = surface(silver, s); co[..., 2] = z; me.vertices.foreach_set("co", co.reshape(-1)); one = np.ones((h, w, 1), np.float32)
        for a, v in (("col", col), ("metal", metal), ("rough", rough), ("glowc", glow)):
            t = me.attributes[a].data
            t.foreach_set("color", np.concatenate([v, one], -1).astype(np.float32).reshape(-1)) if v.ndim == 3 else t.foreach_set("value", v.astype(np.float32).reshape(-1))
        me.update(); r.filepath = os.path.join(OUT, name, sheet + ".png"); bpy.ops.render.render(write_still=True)
    print("DONE", name, flush=True)
