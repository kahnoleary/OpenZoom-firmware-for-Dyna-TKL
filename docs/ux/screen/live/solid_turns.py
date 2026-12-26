# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside Blender: chrome figures that turn and cubes that roll, picture by picture, for the themes (sequences, docs/screen-parts.md).
    blender -b --factory-startup -P solid_turns.py -- FOLDER FONT chrome|cubes       PART=0/2 shares the work; what is there is not made again
FOLDER/chrome_turn/PLACE_FIGURE_NNN.png: IN pictures of how it comes, then OUT of how it goes. FOLDER/cubes_turn/PLACE_NNN.png: the cube without a figure,
PLACE_FIGURE_nNNN.png with the new figure, PLACE_FIGURE_oNNN.png with the old one."""
import os
here = os.path.dirname(os.path.abspath(__file__)); names = __import__("sys").argv[-1:]
exec(open(os.path.join(here, "solid_parts.py"), encoding="utf-8").read().split("\nfor name in ONLY:")[0])
STEP, IN, OUT_, ROLL = .017, 30, 18, 62
part, of = (int(x) for x in os.environ.get("PART", "0/1").split("/")); count = [0]


def spin_in(k): s = (k + 1) * STEP; return -pi / 2 * exp(-7 * s) * cos(9 * s) * (1 if k < IN - 1 else 0)
def spin_out(k): x = (k + 1) / OUT_; return -.14 * sin(pi * x / .35) if x < .35 else pi / 2 * ((x - .35) / .65) ** 2


def roll(k):
    """-> height, turn, how much it is squashed: it crouches, goes up and over, lands and settles."""
    up, air, s = .24, .46, (k + 1) * STEP
    if k == ROLL - 1: return 0, pi / 2, 0
    if s < up: return 0, -.10 * ease(s / up), -.06 * sin(pi * s / up)
    q = (s - up) / air
    if q < 1: return 1.15 * 4 * q * (1 - q), -.10 + (pi / 2 + .10) * ease(q * 1.02), .04 * sin(pi * q)
    e = s - up - air; return (.13 * 4 * (e / .2) * (1 - e / .2) if e < .2 else 0), pi / 2, -.07 * exp(-e * 11) * cos(e * 26)


def picture(name, what):
    f = os.path.join(OUT, name, what + ".png"); count[0] += 1
    if count[0] % of != part or os.path.exists(f): return
    sc.render.film_transparent = True; sc.render.filepath = f; bpy.ops.render.render(write_still=True)


def small(): sc.render.resolution_x, sc.render.resolution_y = 640, 344; sc.cycles.samples = 40; sc.render.image_settings.compression = 15


def chrome_turn():
    look(); sky("#16061f", "#ff7a4a", .8); card("#ff2f7a", 9, (-9, -7, 2), (3, 9)); card("#35c8ff", 9, (9, -7, -1), (3, 9)); card("#ffe07a", 7, (0, -10, 9), (12, 2)); card("#ffffff", 9, (2, -14, 1), (1, 9)); m = Mat("#ffffff", 1, .05); ready(); small()
    for i, (x, turn) in enumerate(zip((-5.0, -2.1, 2.1, 5.05), (.16, .07, .11, -.16))):
        for c in SETS[i]:
            o = words(c, 0, -1.95, 5.6, m, deep=.42, bevel=.13); o.data.bevel_resolution = 5; g = group([o], (x, 0, 0))
            for k in range(IN + OUT_):
                a = spin_in(k) if k < IN else spin_out(k - IN); g.rotation_euler.z = turn + a; g.location.z = .16 * abs(sin(a)); picture("chrome_turn", "%d_%s_%03d" % (i, c, k))
            bpy.data.objects.remove(o)


def cubes_turn():
    look(z=3.4, to=-.1); sky("#d8d2c8", "#ffffff", .75); lamp("AREA", (-7, -7, 10), 1500, "#fff6ea", 2.5, (0, 0, 0)); floor = cube(-60, -60, -2.4, 60, 60, -2.2, Mat("#d9d2c6", rough=.75)); ink = Mat("#f4efe6", rough=.6); k_ = 1.55; ready(); small(); floor.visible_camera = False
    for i, (x, c, r) in enumerate(((-5.55, "#1b1e24", .1), (-1.95, "#1b1e24", -.05), (1.95, "#1b1e24", .06), (5.55, "#d63a1e", -.12))):
        body = cube(-k_, -k_, -k_, k_, k_, k_, Mat(c, rough=.45, coat=.3), .22); inner = group([body]); g = group([inner], (x, 0, -.64), (0, 0, r))
        def pose(k): z, turn, sq = roll(k); g.location.z = -.64 + z + k_ * sq; g.scale = (1 - sq * .5, 1 - sq * .5, 1 + sq); inner.rotation_euler.x = -turn; return turn
        for k in range(ROLL): pose(k); picture("cubes_turn", "%d_%03d" % (i, k))
        for d in SETS[i]:
            for kind, face in (("o", pi / 2), ("n", pi)):                  # the old one stands on the front, the new one waits below
                o = words(d, 0, 0, 2.9, ink, deep=0, bevel=0, turn=(face, 0, 0)); up = Vector((0, cos(face), sin(face))); n = Vector((0, -sin(face), cos(face))); o.location = n * (k_ + .006) - up * 1.02; o.parent = inner
                for k in range(ROLL):
                    t = pose(k)
                    if (kind == "o" and t < 1.4) or (kind == "n" and t > .06): picture("cubes_turn", "%d_%s_%s%03d" % (i, d, kind, k))
                bpy.data.objects.remove(o)
        bpy.data.objects.remove(body)


for name in names:
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; rnd = random.Random(4); os.makedirs(os.path.join(OUT, name + "_turn"), exist_ok=True); globals()[name + "_turn"](); print("DONE", name, count[0], flush=True)
