"""The live feed and the spectrum start by themselves when they were left on (the Qt app used to wait for a click)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QGuiApplication          # one with graphics: a later test in the same run opens the window
from openzoom_qt import themebridge as tb


def test_autostart_starts_what_was_left_on(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    app = QGuiApplication.instance() or QGuiApplication([])
    b = tb.ThemeBridge()
    calls = []
    monkeypatch.setattr(b, "_feed", lambda: calls.append("feed"))
    monkeypatch.setattr(b, "_spectrum", lambda: calls.append("spectrum"))
    b.o["live_feed"], b.o["bp_spectrum"] = True, True
    b._autostart()
    assert calls == ["spectrum", "feed"]
    calls.clear()
    b.o["live_feed"], b.o["bp_spectrum"] = False, False
    b._autostart()
    assert calls == []
