"""Per-key colour editor (rectangle selection, exact colour, save automatically) and keymap write feedback of the Qt interface.
Fakes only: FakeVia / FakePerKey, offscreen, never a real device."""
import os
import sys

import pytest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

pytest.importorskip("PySide6")
from PySide6.QtCore import QPointF, Qt                             # noqa: E402
from PySide6.QtQuick import QQuickItem                             # noqa: E402
from PySide6.QtTest import QTest                                   # noqa: E402

from test_qt_preview import app, window, pump, _wait, _connected   # noqa: E402,F401


def _open_perkey(app, win, backend, monkeypatch):
    from fakevia import FakePerKey
    from openzoom_app import perkey as PK
    monkeypatch.setattr(PK, "PerKeyClient", FakePerKey)
    k, fv = _connected(app, backend)
    assert _wait(app, lambda: k.perkeyAvailable)
    backend.nav.go("Per Key RGB")
    pump(app, .5)
    return k, fv


def _walk(item):
    yield item
    for c in item.childItems():
        yield from _walk(c)


def _named(win, name):
    return next(o for o in _walk(win.contentItem()) if o.objectName() == name)


def _page(app, win):
    assert _wait(app, lambda: _named(win, "page_lights").property("item") is not None)
    pump(app, .4)                                     # the keyboard glides to its place
    return _named(win, "page_lights").property("item")


def _many(page):
    v = page.property("many")
    return {int(i) for i in (v.toVariant() if hasattr(v, "toVariant") else v)}


def _drag(win, app, ma, a, b, how=Qt.NoModifier):
    at = lambda x, y: ma.mapToScene(QPointF(x, y)).toPoint()
    QTest.mousePress(win, Qt.LeftButton, how, at(*a))
    QTest.mouseMove(win, at((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
    QTest.mouseMove(win, at(*b))
    pump(app, .05)
    QTest.mouseRelease(win, Qt.LeftButton, how, at(*b))
    pump(app, .05)


def test_rectangle_selection_and_shift_adds(app, window, monkeypatch):
    win, backend, warnings = window
    k, fv = _open_perkey(app, win, backend, monkeypatch)
    page, ma, kb, board = _page(app, win), _named(win, "boardBox"), _named(win, "board"), backend.board
    u = kb.property("u")
    key = lambda name: next(r for r in board._rows if r[12].split(":")[0] == name)[0]

    def centre(i):
        q = ma.parentItem().mapToItem(ma, QPointF((board.at(i)["kx"] + board.at(i)["kw"] / 2) * u, (board.at(i)["ky"] + board.at(i)["kh"] / 2) * u))
        return q.x(), q.y()

    def click(i, how=Qt.NoModifier):
        QTest.mouseClick(win, Qt.LeftButton, how, ma.mapToScene(QPointF(*centre(i))).toPoint())
        pump(app, .05)
    a, b = key("Q"), key("P")
    click(a)
    assert _many(page) == {a}
    click(b, Qt.ShiftModifier)                        # shift adds, a plain click replaces
    assert _many(page) == {a, b}
    click(b)
    assert _many(page) == {b}
    # a box from the edge beside the keys over the whole keyboard: every light, with the lamps and the lights of the case
    _drag(win, app, ma, (1, 1), (ma.width() - 2, ma.height() - 2))
    assert _many(page) == {int(i) for i in board.everyLight()} and any(i >= 1000 for i in _many(page))
    # a small box with Ctrl keeps what was chosen
    click(b)
    x, y = centre(a)
    _drag(win, app, ma, (x - 6, y - 6), (x + 8, y + 8), Qt.ControlModifier)
    assert _many(page) == {a, b}
    assert [w for w in warnings if "null" not in w] == []


def test_exact_colour_hex_applies_to_selection(app, window, monkeypatch):
    from PySide6.QtCore import QMetaObject
    win, backend, warnings = window
    k, fv = _open_perkey(app, win, backend, monkeypatch)
    page, field = _page(app, win), _named(win, "hexField")
    page.setProperty("many", {str(backend.board._rows[i][0]): True for i in (3, 4)})
    leds = [int(x) for x in page.property("leds").toVariant()] if hasattr(page.property("leds"), "toVariant") else list(page.property("leds"))
    assert leds
    field.setProperty("text", "#12ab3c")
    QMetaObject.invokeMethod(field, "accepted")
    assert _wait(app, lambda: k.pk_client.writes)
    assert {k.perkeyColour(i) for i in leds} == {"#12ab3c"}
    k.pk_client.writes.clear()                        # a malformed value changes nothing
    field.setProperty("text", "nonsense")
    QMetaObject.invokeMethod(field, "accepted")
    pump(app, .3)
    assert k.pk_client.writes == []


def test_colours_wait_for_save_and_save_by_themselves_when_wanted(app, window, monkeypatch):
    from openzoom_app import settings
    win, backend, warnings = window
    k, fv = _open_perkey(app, win, backend, monkeypatch)
    k.perkeyAssign([0], 1, 2, 3)
    assert _wait(app, lambda: k.pk_client.writes)
    pump(app, 1.9)                                   # longer than the 1.5 s auto-save delay
    assert k.pk_client.saved is False and backend.sync.waiting
    backend.sync.save()
    assert _wait(app, lambda: k.pk_client.saved) and _wait(app, lambda: not backend.sync.waiting)
    k.pk_client.saved = False
    backend.set("auto_save", True)
    k.perkeyAssign([1], 9, 8, 7)
    assert _wait(app, lambda: k.pk_client.saved, 250)


def test_keymap_write_feedback(app, window):
    win, backend, warnings = window
    k, fv = _connected(app, backend)
    backend.nav.go("keymap")
    pump(app, .5)
    seen, msgs, failed = [], [], []
    k.keyWritten.connect(seen.append)
    k.keyWriteFailed.connect(lambda i, t: failed.append((i, t)))
    k.message.connect(lambda t, ok: msgs.append((t, ok)))
    k.assign(0, 5, 0x0029)
    assert _wait(app, lambda: seen == [5])
    assert msgs[-1][1] is True and msgs[-1][0].startswith("Applied to keyboard")

    def boom(*a, **kw):
        raise RuntimeError("no answer")
    fv.set_keycode = boom
    k.assign(0, 6, 0x0004)
    assert _wait(app, lambda: failed)
    assert failed[0][0] == 6 and msgs[-1] == ("Not applied: no answer", False)
    assert [w for w in warnings if "null" not in w] == []


def test_perkey_tab_renders(app, window, monkeypatch, tmp_path):
    win, backend, warnings = window
    k, fv = _open_perkey(app, win, backend, monkeypatch)
    pump(app, .3)
    img = win.grabWindow()
    assert not img.isNull() and img.width() > 100
    img.save(str(tmp_path / "perkey.png"))
    assert (tmp_path / "perkey.png").stat().st_size > 1000
    assert [w for w in warnings if "null" not in w] == []
