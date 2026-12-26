"""Milled, the built-in clock (mill.h), compiled for the PC: after random events every step must leave exactly what a fresh drawing of that moment shows.

    python -m pytest firmware/screen/app/test/test_mill.py      (needs a gcc for the PC)"""
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_speed import build  # noqa: E402

FRAME = 2 * 320 * 172


@pytest.fixture(scope="module")
def clock(tmp_path_factory):
    return build("mill_host", tmp_path_factory.mktemp("mill"))


def run(clock, *args):
    r = subprocess.run([clock] + [str(a) for a in args], capture_output=True, text=True)
    assert r.returncode == 0 and "FAIL" not in r.stdout, r.stdout
    return r.stdout


def film(clock, tmp_path, look, ms, events):
    run(clock, "film", tmp_path / "o.raw", look, ms, 16667, events)
    d = (tmp_path / "o.raw").read_bytes()
    return [d[i:i + FRAME] for i in range(0, len(d), FRAME)]


def test_random_events(clock):
    jobs = [subprocess.Popen([clock, "check", str(1 + n % 2), str(n), "3000"], stdout=subprocess.PIPE, text=True) for n in range(6)]
    assert all("all right" in j.communicate()[0] for j in jobs)


@pytest.mark.parametrize("look", [1, 2])
def test_at_rest_nothing_moves_and_a_minute_ends_where_it_should(clock, look, tmp_path):
    f = film(clock, tmp_path, look, 3000, "500:time=36600")
    assert all(p == f[0] for p in f[:29]) and len(set(f[31:100])) > 60 and all(p == f[-1] for p in f[-20:])
    assert film(clock, tmp_path, look, 100, "0:time=36600")[0] == f[-1]


def test_beats_only_when_there_are_more(clock, tmp_path):
    f = film(clock, tmp_path, 2, 4000, "0:count=3 500:count=4")
    assert len(set(f)) > 80 and all(p == f[-1] for p in f[-20:])
    assert len(set(film(clock, tmp_path, 2, 1000, "0:count=3 500:count=2"))) == 2
    assert len(set(film(clock, tmp_path, 2, 1000, "500:count=4"))) == 2                      # the first number after the start is only noted
    f = film(clock, tmp_path, 2, 4000, "0:count=3 500:page=1")
    assert len(set(f)) == 1                                                                   # drawn anew after a banner: no beats without news
