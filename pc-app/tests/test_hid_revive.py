"""After "start anew" the keyboard stays on the cable for about 2 s: the app must not open it before it has gone and come back."""
import os

import pytest

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows only")


@pytest.mark.parametrize("gone, back", [(2.05, 3.31), (0.4, 1.0), (5.0, 9.0)])
def test_opens_only_what_came_back(monkeypatch, gone, back):
    from openzoom_app import hid_win as H
    now, opened = [0.0], []
    monkeypatch.setattr(H.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(H.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    monkeypatch.setattr(H, "find_raw_path", lambda: None if gone <= now[0] < back else "path")
    monkeypatch.setattr(H, "_open", lambda path, access: 1)
    monkeypatch.setattr(H, "hidd", type("D", (), {"HidD_SetOutputReport": staticmethod(lambda *a: 1)}))
    monkeypatch.setattr(H, "k32", type("K", (), {"CloseHandle": staticmethod(lambda h: 1)}))
    t = H.Transport.__new__(H.Transport)
    t._path, t.rh, t.wh, t.ev, t.stuck = "path", None, None, None, True
    monkeypatch.setattr(t, "_open_handles", lambda path: opened.append(now[0]))
    assert t.revive() and not t.stuck
    assert len(opened) == 1 and opened[0] >= back


def _answers(monkeypatch, reports):
    """A keyboard connection on which these reports arrive, one after the other."""
    from openzoom_app import hid_win as H
    left, writes = list(reports), []

    class Read:
        def __init__(self, t):
            pass

        def result(self, timeout_s):
            return b"\0" + left.pop(0).ljust(32, b"\0") if left else None
    monkeypatch.setattr(H, "_Read", Read)
    monkeypatch.setattr(H, "k32", type("K", (), {"WriteFile": staticmethod(lambda *a: writes.append(1) or 1)}))
    t = H.Transport.__new__(H.Transport)
    t._xlock, t.rh, t.wh, t.stuck, t.timeout = __import__("threading").RLock(), 1, 1, False, 1.0
    monkeypatch.setattr(t, "_drain", lambda: None)
    monkeypatch.setattr(t, "_written", lambda ok: True)
    return t, writes


def test_answers_to_the_live_screen_data_are_not_taken_for_the_keymap(monkeypatch):
    """2026-12-26: "Connect failed: unexpected reply 0x1C to 0x12", because the live data starts with the app and every program gets every report."""
    from openzoom_app import via as V
    t, writes = _answers(monkeypatch, [bytes([0x1C, 1])] * 20 + [bytes([0x12, 0, 0, 28, 7])])
    assert t.exchange(V.pad(bytes([0x12, 0, 0, 28])))[:5] == bytes([0x12, 0, 0, 28, 7])
    assert len(writes) == 1                               # asked once, not again for every report of somebody else


def test_a_refusal_and_the_screens_own_channel_come_through(monkeypatch):
    from openzoom_app import via as V
    assert _answers(monkeypatch, [bytes([0xFF, 0x2C])])[0].exchange(V.pad(bytes([0x2C, 14])))[0] == 0xFF
    assert _answers(monkeypatch, [bytes([0xBA, 1])])[0].exchange(V.pad(bytes([0x1C, 2])))[0] == 0xBA
    t, _ = _answers(monkeypatch, [bytes([0x1C, 1])] * 3)
    with pytest.raises(V.TransportError, match="did not answer"):
        t.exchange(V.pad(bytes([0x12])))
