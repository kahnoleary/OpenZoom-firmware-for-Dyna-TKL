# SPDX-License-Identifier: GPL-3.0-or-later
"""The screen of somebody who has v1.0.0 (or still the maker's firmware) gets the bigger firmware of v1.1: through the boot ROM, against the model of
test_screenflash.py. The radio words have to move with it, and a write that breaks off anywhere has to be finished by simply starting it again."""
import os

import pytest

from openzoom_app import oza, radiowords as R, screenflash as F
from test_screenflash import Dying, Keyboard, run

SIZE = 0x9F000
WORDS = [0x11110000 + i for i in range(len(R.RADIO_INDICES))]


def image(size, seed):
    d = bytearray((os.urandom(4096) + bytes([seed]) * 60) * (size // 4096 + 1))[:size]
    d[0x1234:0x1234 + len(F.TAG)] = F.TAG
    d[R.FW_BIG - R.BLOCK_SIZE:R.FW_BIG] = b"\xff" * R.BLOCK_SIZE            # a release holds no words
    return bytes(d)


def module_1_0():
    """v1.0.0 with this module's words, a theme and a pairing key; between them whatever the maker left."""
    flash = bytearray(os.urandom(0x10000) * 256)
    flash[:R.FW_BIG] = image(R.FW_BIG, 1)
    flash[R.FW_BIG - R.BLOCK_SIZE:R.FW_BIG] = R.block_from_words(WORDS)
    return flash


NEW = image(SIZE, 2)


def right(kb, before):
    got = bytes(kb.flash)
    assert R.words_from_module(got[:R.FW_BIG]) == (WORDS, "own")
    assert got[:R.FW_BIG - R.BLOCK_SIZE] == NEW[:R.FW_BIG - R.BLOCK_SIZE] and got[R.FW_BIG:SIZE] == NEW[R.FW_BIG:]
    assert got[SIZE:] == bytes(before[SIZE:])                               # the theme, the GIF and the pairing key


def test_v1_0_to_v1_1(tmp_path):
    before = module_1_0()
    kb = Keyboard(before)
    text, log = run(kb, NEW, backup_dir=str(tmp_path))
    right(kb, before)
    assert "taken from the firmware already on the module" in text
    saved = [n for n in os.listdir(tmp_path) if n.endswith(".bin")]                                 # ours: no hour of backup, only this part
    assert len(saved) == 1 and os.path.getsize(tmp_path / saved[0]) == R.FW_BIG
    assert kb.writes[0] >= R.FW_BIG and kb.writes[-1] < F.BLOCK                                      # the header last
    assert kb.protect_calls[-1] is True
    assert "Nothing was written" in run(Keyboard(kb.flash), NEW, backup_dir=str(tmp_path))[0]


@pytest.mark.parametrize("at", [1, 2, 60, 111, 112, 113, 140, 158, 159])
def test_a_write_that_breaks_off_is_finished_by_starting_again(tmp_path, at):
    before = module_1_0()
    kb = Dying(before, exc=KeyboardInterrupt, at_erase=at)
    with pytest.raises(KeyboardInterrupt):
        run(kb, NEW, backup_dir=str(tmp_path))
    again = Keyboard(kb.flash)
    run(again, NEW, backup_dir=str(tmp_path))
    right(again, before)


def test_the_radio_words_survive_a_power_cut_in_their_own_block(tmp_path):
    before = module_1_0()
    kb = Keyboard(before)

    def cut(pkt, write=kb.write):
        if pkt[1] == 9 and R.FW_BIG - 0x1000 <= int.from_bytes(pkt[2:6], "little") < R.FW_BIG:        # erased, not written yet
            raise RuntimeError("power")
        return write(pkt)
    kb.write = cut
    with pytest.raises(RuntimeError):
        run(kb, NEW, backup_dir=str(tmp_path))
    assert R.words_from_module(bytes(kb.flash[:R.FW_BIG]))[0] is None
    again = Keyboard(kb.flash)
    run(again, NEW, backup_dir=str(tmp_path))
    right(again, before)
