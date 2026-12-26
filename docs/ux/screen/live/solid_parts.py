# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside Blender: single figures of the solid clocks, for the themes.  blender -b --factory-startup -P solid_parts.py -- FOLDER FONT chrome cubes
Gives FOLDER/NAME/: 0_1.png is figure 1 in the first place, seen alone; ground.png is the scene without any; shade_0.png the shadow a cube throws."""
import os
here = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(here, "solid_move.py"), encoding="utf-8").read().split("\nSEE = {")[0])
SETS = ("012", "0123456789", "012345", "0123456789")


def shoot(name, what, clear=True):
    sc.render.film_transparent = clear; sc.render.filepath = os.path.join(OUT, name, what + ".png"); bpy.ops.render.render(write_still=True)


def chrome_parts():
    look(); sky("#16061f", "#ff7a4a", .8); card("#ff2f7a", 9, (-9, -7, 2), (3, 9)); card("#35c8ff", 9, (9, -7, -1), (3, 9)); card("#ffe07a", 7, (0, -10, 9), (12, 2)); card("#ffffff", 9, (2, -14, 1), (1, 9)); m = Mat("#ffffff", 1, .05)
    turn = (.16, .07, .11, -.16); ready(); all_ = []
    for i, x in enumerate((-5.0, -2.1, 2.1, 5.05)):
        for c in SETS[i]:
            o = words(c, 0, -1.95, 5.6, m, deep=.42, bevel=.13); o.data.bevel_resolution = 5; o.hide_render = True; all_.append((("%d_%s" % (i, c)), group([o], (x, 0, 0), (0, 0, turn[i])), o))
    for n, g, o in all_: o.hide_render = False; shoot("chrome", n); o.hide_render = True
    [ball(0, 0, z, .42, m) for z in (-.9, .9)]; shoot("chrome", "colon")


def cubes_parts():
    look(z=3.4, to=-.1); sky("#d8d2c8", "#ffffff", .75); lamp("AREA", (-7, -7, 10), 1500, "#fff6ea", 2.5, (0, 0, 0)); floor = cube(-60, -60, -2.4, 60, 60, -2.2, Mat("#d9d2c6", rough=.75)); ink = Mat("#f4efe6", rough=.6); k = 1.55; ready()
    shoot("cubes", "ground", False)
    for i, (x, c, r) in enumerate(((-5.55, "#1b1e24", .1), (-1.95, "#1b1e24", -.05), (1.95, "#1b1e24", .06), (5.55, "#d63a1e", -.12))):
        body = cube(-k, -k, -k, k, k, k, Mat(c, rough=.45, coat=.3), .22); g = group([body], (x, 0, -.64), (0, 0, r)); shoot("cubes", "shade_%d" % i, False); floor.visible_camera = False
        for d in SETS[i]:
            o = words(d, 0, -1.02, 2.9, ink, deep=0, bevel=0); o.location.y = -k - .006; o.parent = g; bpy.context.view_layer.update(); shoot("cubes", "%d_%s" % (i, d)); bpy.data.objects.remove(o)
        bpy.data.objects.remove(body); floor.visible_camera = True


def ready():
    sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = os.environ.get("GPU", "HIP"); pr.get_devices()
    for d in pr.devices: d.use = d.type != "CPU" and "Graphics" not in d.name
    cy = sc.cycles; cy.device, cy.samples, cy.use_denoising, cy.max_bounces, cy.sample_clamp_indirect = "GPU", 128, True, 8, 6
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1280, 688, 100; sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"


for name in ONLY:
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; rnd = random.Random(4); os.makedirs(os.path.join(OUT, name), exist_ok=True); globals()[name + "_parts"](); print("DONE", name, flush=True)
