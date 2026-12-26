# SPDX-License-Identifier: GPL-3.0-or-later
"""How switch health judges a key. The first group are real counts of a keyboard in good order (2026-12-25)."""
import pytest
from openzoom_app import health as H


def cell(presses, slow, doubles, recent=0, filt=0):
    return presses.to_bytes(3, "little") + slow.to_bytes(2, "little") + bytes((doubles, recent, filt))


@pytest.mark.parametrize("raw, state", [
    ((1786, 14, 2, 0, 15), H.GOOD), ((876, 4, 2, 0, 15), H.GOOD), ((43, 1, 1, 8, 15), H.GOOD), ((5252, 10, 1, 0, 15), H.GOOD), ((957, 0, 1), H.GOOD),
    ((0, 0, 0), H.UNUSED), ((30, 20, 0, 200), H.GOOD),
    ((1200, 40, 3), H.WATCH), ((10400, 700, 0, 96), H.WATCH),
    ((400, 10, 5), H.WORN), ((49400, 9000, 3, 150, 14), H.WORN), ((20000, 100, 5), H.GOOD)])
def test_state(raw, state):
    k = H.key([(0, 0)], {(0, 0): cell(*raw)})
    assert k["state"] == state
    assert ("fine" in H.describe("A", k)) == (state == H.GOOD)
