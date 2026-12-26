"""Transport.write_many (hid_win.py) against a Windows pipe in place of the keyboard."""
import os
import sys
import threading

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if os.name != "nt":
    pytest.skip("Windows only", allow_module_level=True)

from multiprocessing.connection import Listener  # noqa: E402

from openzoom_app import hid_win as H  # noqa: E402


@pytest.fixture
def pipe():
    name = r"\\.\pipe\openzoom_test_%d" % os.getpid()
    listener = Listener(name, "AF_PIPE")
    there = []
    th = threading.Thread(target=lambda: there.append(listener.accept()))
    th.start()
    t = H.Transport.__new__(H.Transport)
    t._path, t.wh, t.rh, t.ev, t.timeout = name, True, None, None, 1.0           # wh: only looked at, the writes have their own handle
    yield t, lambda: (th.join(), there[0])[1]
    t.wh = None
    t.close()
    th.join()
    there[0].close()
    listener.close()


def test_reports_arrive_whole_and_in_order(pipe):
    t, end = pipe
    out = [bytes([n % 256]) * 32 for n in range(200)]
    got = []

    def read():
        c = end()
        while len(got) < len(out):
            got.append(c.recv_bytes())
    th = threading.Thread(target=read)
    th.start()
    for k in range(0, 200, 20):
        assert t.write_many(out[k:k + 20])
    th.join(5)
    assert got == [b"\0" + r for r in out]


def test_a_keyboard_that_takes_nothing_is_given_up(pipe):
    t, _ = pipe
    assert not all(t.write_many([bytes(32)] * 20) for _ in range(2000))
