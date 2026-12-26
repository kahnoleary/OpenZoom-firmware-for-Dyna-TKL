# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside Blender: the pictures the themes Coloured glass and The street are put together from (tools/parts/, docs/screen-parts.md).
    blender -b --factory-startup --python-exit-code 3 -P fav_parts.py -- FOLDER SHAPES.json glass|glass_day|street_still|street_rows|rain|snow|cloudy|clear
SHAPES.json: DIGITS=0123456789 python fav_shapes.py. PART=0/2 renders every second picture. The scenes are those of fav_move.py."""
import os
import re
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "fav_move.py"), encoding="utf-8").read().replace("\r\n", "\n").split('\nif __name__ == "__main__":')[0]
SETS = ("012", "0123456789", "012345", "0123456789")
src = src.replace('enumerate(("1", "0", "01", "90"))', "enumerate(SETS)").replace('    shape("colon", dark, 2.2, .24, True, (-colon / 2, 0, 0))', '    COLON = shape("colon", dark, 2.2, .24, True, (-colon / 2, 0, 0))')
cut = src.index("def street("); g, s = src[:cut], src[cut:]
g = g.replace("old, new = figs[i];", "old, new = figs[i][:2];").replace("    return pose\n", "    return pose, figs, glow, COLON\n"); e = s.index("    return pose\n"); s = s[:e] + "    return pose, sw, layers, car, letters\n" + s[e + len("    return pose\n"):]
exec(compile(g + s, "fav_move.py", "exec"))
what = ONLY[0]; part, of = (int(x) for x in os.environ.get("PART", "0/1").split("/")); SKY = None


def set_up(samples):
    r = sc.render; r.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = os.environ.get("GPU", "HIP"); pr.get_devices()
    for d in pr.devices: d.use = d.type != "CPU" and "Graphics" not in d.name
    cy = sc.cycles; cy.device, cy.samples, cy.use_denoising, cy.max_bounces, cy.volume_bounces, cy.transparent_max_bounces, cy.sample_clamp_indirect, cy.seed, cy.denoising_use_gpu, cy.transmission_bounces = "GPU", int(os.environ.get("SAMPLES", samples)), True, 12, 0, 12, 6, 1, True, 12
    if os.environ.get("CPU"): cy.device, cy.denoising_use_gpu = "CPU", False
    r.use_persistent_data = not what.startswith("glass"); r.resolution_x, r.resolution_y, r.resolution_percentage = 640, 344, 100; r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.compression = "PNG", "RGB", 15
    look()


def look(plain=False): sc.view_settings.view_transform, sc.view_settings.look = ("Raw", "None") if plain else ("AgX", "AgX - Medium High Contrast")


count = 0
def shot(name):
    global count
    f = os.path.join(OUT, what, name + ".png"); count += 1
    if (count - 1) % of == part and not os.path.exists(f): sc.render.filepath = f; bpy.ops.render.render(write_still=True)


def tree(o): return [o] + [x for c in o.children for x in tree(c)]


def glass_parts(day):
    pose, figs, glow, colon = glass(); set_up(256); pose(0. if day else 5.)
    for fs in figs:
        for f in fs: f.location.z = 0; f.rotation_euler = (0, 0, 0)
    every = [tree(f) for fs in figs for f in fs]; white = bpy.data.materials.new("w"); white.use_nodes = True; t = white.node_tree; t.nodes.clear()
    em, o = t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeOutputMaterial"); em.inputs[1].default_value = 1; t.links.new(em.outputs[0], o.inputs[0])
    def show(only, seen=True):
        for f in every:
            for x in f: x.hide_render = x not in only; x.visible_camera = seen
        for x in colon_: x.visible_camera = seen or x not in only
    colon_ = tree(colon); lights = [x for x in sc.objects if x.type == "LIGHT"]; rest = [x for x in sc.objects if x.type == "MESH" and x not in colon_ and all(x not in f for f in every)]; world = next(x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND").inputs[1]
    def three(name, objs):                                              # the figure, its light alone, and how much of each pixel it covers
        show(objs); shot(name); show(objs, False); shot(name + "_light"); show(objs)
        keep, power = [(x, x.hide_render) for x in rest + colon_ + lights], world.default_value
        for x, _ in keep: x.hide_render = x not in objs
        world.default_value = 0; bpy.context.view_layer.material_override = white; look(True); sc.cycles.use_denoising = False; shot(name + "_cover"); sc.cycles.use_denoising = True; look(); bpy.context.view_layer.material_override = None; world.default_value = power
        for x, h in keep: x.hide_render = h
    show([]); shot("base")
    for x in colon_: x.hide_render = True
    shot("bare")
    for x in colon_: x.hide_render = False
    for i, fs in enumerate(SETS):
        for k, d in enumerate(fs): three("%d%s" % (i, d), tree(figs[i][k]))
    node = next(n for n in (colon.data.materials[0] if colon.type != "EMPTY" else colon_[1].data.materials[0]).node_tree.nodes if n.type == "EMISSION")
    for name, c in (("caps", "#d8fff0"), ("news", "#ff5a30")): node.inputs[0].default_value = rgb(c); node.inputs[1].default_value = 1.5; three(name, colon_)
    # all together, to compare with
    node.inputs[0].default_value = rgb("#3a3d48"); node.inputs[1].default_value = glow[0].default_value; show([x for i, d in enumerate("1024") for x in tree(figs[i][SETS[i].index(d)])]); shot("whole_1024")


def street_parts():
    global CAPS_ON, CAPS_K
    CAPS_ON, CAPS_K = -99., 0.; globals()["caps"] = lambda t: CAPS_K; BITS.update({k: "1" * 15 for k in BITS}); still = what in ("street_still", "street_rows")
    if what == "clear":                                                 # another sky over the same house
        real = globals()["sky"]; globals()["sky"] = lambda *a, **k: real("#1d3554", "#070f1e", .9)
    pose, sw, layers, car, letters = street(what == "snow"); set_up(256 if still else 64)
    if still or what in ("clear", "cloudy"):
        for o, _ in layers: o.hide_render = True
    def at(t, windows):
        pose(t)
        for c, r, m, power, base in sw: i = m.b.inputs; i["Emission Strength"].default_value = power * windows; k = .05 + .95 * windows; i["Base Color"].default_value = tuple(x * k for x in base[:3]) + (1,)
    if what == "street_rows":                                           # the lit windows apart: a floor at a time, every second column
        for k in range(10):
            at(0, 0.)
            for c, r, m, power, base in sw:
                if r == k // 2 and c % 2 == k % 2: i = m.b.inputs; i["Emission Strength"].default_value = power; i["Base Color"].default_value = tuple(base[:3]) + (1,)
            shot("rows_%d_%d" % (k // 2, k % 2))
        return
    if still:
        at(0, 0.); shot("off"); at(0, 1.); shot("windows"); CAPS_K = 1.; at(0, 0.); shot("caps"); return
    dry = what in ("clear", "cloudy"); n = 960 if dry else 480
    for i in range(n):
        t = i / 60.; home = t >= 8
        if dry and not 2.6 < t % 8 < 6.2 and i != 0: continue            # nothing moves: the packer repeats picture 0
        at(t % 8, 0.)
        if home:                                                        # the car comes back on the other side of the street
            q = (t % 8 - 2.6) / 3.6; car.location = (24 - 48 * q, -8.2, 0); car.rotation_euler = (0, 0, pi)
        else: car.rotation_euler = (0, 0, 0)
        if dry or i % 2 == 0: shot("%04d" % i)                           # rain and snow go at 30 pictures a second


bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; rnd = random.Random(4); os.makedirs(os.path.join(OUT, what), exist_ok=True)
glass_parts(what == "glass_day") if what.startswith("glass") else street_parts()
print("DONE", what, count, flush=True)
