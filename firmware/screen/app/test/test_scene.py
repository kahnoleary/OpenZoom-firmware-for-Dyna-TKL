# SPDX-License-Identifier: GPL-3.0-or-later
"""Live 3D objects over a film (scene.h): the firmware, compiled for the PC, against a fresh drawing of every moment.

    python -m pytest firmware/screen/app/test/test_scene.py      (needs a gcc for the PC)"""
import math
import os
import struct
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..", "..")
sys.path[:0] = [HERE, os.path.join(ROOT, "pc-app"), os.path.join(ROOT, "tools")]
from test_parts import FRAME, H, W, film                         # noqa: E402
from test_speed import build                                     # noqa: E402
import make_model as M                                           # noqa: E402
from openzoom_app import scene as S, scene_view as V, screentheme as T   # noqa: E402

GROUND = 0x2945


def model(tmp, name, corners, faces, **how):
    p = tmp / (name + ".obj")
    p.write_text("".join("v %f %f %f\n" % c for c in corners) + "".join("f " + " ".join(str(i + 1) for i in f) + "\n" for f in faces))
    return M.convert(str(p), **how)


def cube(tmp, **how):
    return model(tmp, "cube", [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], **how)


def ring(tmp):
    n, m, c = 16, 6, []
    for i in range(n):
        for j in range(m):
            a, b = math.tau * i / n, math.tau * j / m
            c.append(((1 + .22 * math.cos(b)) * math.cos(a), (1 + .22 * math.cos(b)) * math.sin(a), .22 * math.sin(b)))
    return model(tmp, "ring", c, [(i * m + j, (i + 1) % n * m + j, (i + 1) % n * m + (j + 1) % m, i * m + (j + 1) % m) for i in range(n) for j in range(m)])


def sheet():
    return S.sheet(*(M.shiny(k, 16) for k in ("brass", "ice", "red", "steel")))


def theme(scene, n):
    return T.Theme(bg=0, widgets=[T.Widget(T.T_BACKDROP, flags=T.B_FILM, pic=film(GROUND, n)), T.Widget(T.T_SCENE, pic=scene)]).build()


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    d = tmp_path_factory.mktemp("scene")
    box, small = cube(d, radius=30), cube(d, radius=12)
    some = [S.Object(ring(d), size=.9, part=1, moves=[S.Move(S.TURN, S.RUN, 40), S.Move(S.ROLL, S.KICK, 30, .7, over=1.5, trigger=S.NEWS)]),
            S.Object(box, (100, 20, 0), size=.8, part=3, moves=[S.Move(S.TURN, S.RUN, -60), S.Move(S.SIZE, S.EASE, -.8, over=.6, trigger=S.CAPS, values=(1,))]),
            S.Object(small, part=2, moves=[S.Move(S.X, S.SWING, 130, 6), S.Move(S.Z, S.SWING, 100, 6, .25), S.Move(S.TILT, S.HAND, hand=S.SECONDS)])]
    scene = S.build(some, sheet(), tilt=12, moves=[S.Move(S.TURN, S.SWING, 20, 5)])
    for name, n in (("still", 1), ("film", 4)):
        (d / name).write_bytes(theme(scene, n))
    return build("scene_host", d), d, scene


def test_random_changes(made):
    host, d, _ = made
    jobs = [subprocess.Popen([host, "check", str(d / n), str(k), "2500"], stdout=subprocess.PIPE, text=True) for n in ("still", "film") for k in range(1, 5)]
    out = [j.communicate()[0] for j in jobs]
    assert all(o.strip() == "0 pixels wrong, 0 faces dropped" for o in out), out


def test_a_shorter_film_takes_the_place_of_a_longer_one(made, tmp_path):
    """It begins at its first picture, though it lies at the same address as the one before (it kept the number of the old one's picture until 2026-12-26)."""
    host, d, scene = made
    long, short = theme(scene, 40), theme(scene, 3)
    long += bytes(max(0, len(short) - len(long)))
    (tmp_path / "long").write_bytes(long), (tmp_path / "short").write_bytes(short)
    out = []
    for first, steps in (("short", 0), ("long", 30)):
        subprocess.run([host, "swap", str(tmp_path / first), str(tmp_path / "short"), str(steps), str(tmp_path / "out")], check=True)
        out.append((tmp_path / "out").read_bytes())
    assert out[0] == out[1] and len(out[0]) == 9 * 2 * W * H


def test_damage(made):
    host, d, _ = made
    for n in ("still", "film"):
        r = subprocess.run([host, "damage", str(d / n), "3", "300"], capture_output=True, text=True)
        assert r.returncode == 0 and int(r.stdout.split()[0]) > 0, r.stdout


def middle(host, d, tmp_path, scene):
    """-> the middle of what is not ground in the first picture, as one sees it."""
    (tmp_path / "t").write_bytes(theme(scene, 1))
    subprocess.run([host, "play", str(tmp_path / "t"), str(tmp_path / "o"), "10"], check=True, capture_output=True)
    px = struct.unpack("<%dH" % (W * H), (tmp_path / "o").read_bytes()[:FRAME])
    at = [(W - 1 - i // H, i % H) for i, p in enumerate(px) if p != GROUND]
    return sum(x for x, _ in at) / len(at), sum(y for _, y in at) / len(at)


@pytest.mark.parametrize("at, where", [((0, 0, 0), (160, 86)), ((80, 0, 0), (233, 86)), ((0, 40, 0), (160, 49)), ((-80, -40, 0), (87, 123))])
def test_right_is_right_and_up_is_up(made, at, where, tmp_path):
    host, d, _ = made
    x, y = middle(host, d, tmp_path, S.build([S.Object(cube(tmp_path, radius=20), at)], sheet()))
    assert abs(x - where[0]) < 3 and abs(y - where[1]) < 3, (x, y)


def test_a_hand_goes_clockwise(made, tmp_path):
    """10:09:36: a hand that points up at 12 shows the minutes to the upper right and the seconds to the lower left."""
    host, d, _ = made
    far = model(tmp_path, "far", [(x, 60 + y, z) for x in (-5, 5) for y in (-5, 5) for z in (-5, 5)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], pivot=(0, 0, 0), scale=1)
    for hand, turn in ((S.HOURS, 304.8), (S.MINUTES, 57.6), (S.SECONDS, 216)):
        x, y = middle(host, d, tmp_path, S.build([S.Object(far, moves=[S.Move(S.ROLL, S.HAND, hand=hand)])], sheet()))
        got = math.degrees(math.atan2(x - 160, 86 - y)) % 360
        assert abs(got - turn) < 3, (hand, got)


@pytest.mark.parametrize("name, seed", [("still", 1), ("film", 2), ("still", 3)])
def test_the_app_shows_the_same(made, name, seed, tmp_path):
    """scene_view.py, the app's preview, against the firmware's code: every pixel."""
    host, d, scene = made
    r = subprocess.run([host, "shot", str(d / name), str(seed), "40", str(tmp_path / "o")], check=True, capture_output=True, text=True)
    raw = (tmp_path / "o").read_bytes()
    under, wrong = [GROUND] * (W * H), 0
    for i, line in enumerate(r.stdout.splitlines()):
        t, gone, sod, leds, count, conn, battery = map(int, line.split())
        got = V.draw(under, scene, T.State(sod=sod, leds=leds, conn=conn, battery=battery, values={30: count}), t, gone)
        want = struct.unpack_from("<%dH" % (W * H), raw, FRAME * i)
        wrong += sum(want[(W - 1 - x) * H + y] != got[y * W + x] for y in range(H) for x in range(W))
    assert not wrong


def test_the_builder_says_what_the_screen_would_refuse(made):
    _, d, scene = made
    good = (d / "still").read_bytes()
    assert T.film_level(good) == 3 and T.parse(good)
    assert S.length(scene) == len(scene) and S.length(scene[:-4]) == 0 and S.length(b"OZS2" + scene[4:]) == 0
    with pytest.raises(S.SceneError):
        S.build([S.Object(ring(d))] * 2, sheet())                 # 192 corners
    with pytest.raises(S.SceneError):
        S.build([S.Object(cube(d), size=1.2)], sheet())
