"""Uploads through the keyboard's and the screen's own code, compiled for the PC, over a made-up USB cable, UART and flash (linksim): the bytes arrive
exactly, whatever gets lost, damaged or doubled on the way, with every mix of old and new keyboard, screen and app."""
import os
import random
import struct
import sys
import types
import zlib

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

import linksim  # noqa: E402
from openzoom_app import fwup, oza, radiowords as R, screenflash as F  # noqa: E402

pytestmark = pytest.mark.skipif(not linksim.gcc(), reason="no host C compiler")
THEME, STAGE = 0x6B0000, 0x200000


@pytest.fixture(scope="module")
def lib(tmp_path_factory):
    d = str(tmp_path_factory.mktemp("linksim"))
    return linksim.build(d), d


@pytest.fixture
def link(lib, monkeypatch):
    def make(**k):
        t = linksim.Link(*lib, **k)
        monkeypatch.setattr(oza, "time", types.SimpleNamespace(monotonic=t.monotonic, sleep=t.sleep))
        return t
    return make


def theme(n, seed=1):
    return b"OZT1" + random.Random(seed).randbytes(n - 4)


def send(t, img, target=1, **k):
    counts = {}
    oza.upload(oza.UsbLink(t), img, target=target, log=lambda m: None, counts=counts, **k)
    at = THEME if target == 1 else 0x400000
    assert bytes(t.flash[at:at + len(img)]) == img
    assert not t.get("scr_bad")
    return counts


def test_a_theme_arrives_and_the_keyboard_never_stands_still(link):
    t = link(kb_status_changes=1)                       # and the status goes to the screen meanwhile, four times a second
    c = send(t, theme(200000))
    assert c["way"] == "fast" and c["again"] == 0 and not t.get("scr_frames_dropped") and not t.c.scr_lost()
    assert c["ahead"] == 64 and not t.get("kb_waited") and t.get("in_most") <= 4 and t.get("scr_most_waiting") < 0x7800


def test_the_line_does_not_stand_still_while_a_block_is_erased(link):
    """An erased block of 64 KB takes 0.25 s [measured]: with the larger ring the PC goes on sending, with a small one it waits."""
    took = {}
    for small in (0, 1):
        t = link(scr_small_ring=small, t_block=250000)
        c = send(t, theme(1000000))
        assert c["way"] == "fast" and c["ahead"] == (2 if small else 64) and c["again"] == 0 and not t.c.scr_lost()
        took[small] = c["seconds"]
        t.c.sim_run(100000)
        assert not t.c.scr_ring_large()                             # back in the fast memory afterwards
    assert took[1] - took[0] > 0.8 * 0.25 * (1000000 // 65536 - 1)


def test_a_screen_that_does_not_know_the_larger_ring_gets_two_at_a_time(link):
    c = send(link(scr_old=14), theme(200000))
    assert c["way"] == "fast" and c["ahead"] == 2 and c["again"] == 0


@pytest.mark.parametrize("trouble", [{"rate_wire": 40000}, {"rate_wire": 150000}, {"rate_out_lost": 2500}, {"rate_in_lost": 700}, {"scr_weak_every": 90}, {"t_block": 900000}])
def test_many_on_their_way_and_some_get_lost(link, trouble):
    t = link(**trouble)
    c = send(t, theme(400000))
    assert c["ahead"] == 64 and not t.c.scr_lost()


def test_stopped_with_many_on_their_way(link):
    """Cancelled in the middle, right before a block is erased: the screen has left the upload, and the next one goes through."""
    import threading
    t, stop = link(t_block=250000), threading.Event()
    img = theme(300000)
    with pytest.raises(oza.Cancelled):
        oza.upload(oza.UsbLink(t), img, progress=lambda f: f * len(img) > 130000 and stop.set(), cancel=stop, target=1, log=lambda m: None)
    t.c.sim_run(4000000)
    assert not t.c.scr_uploading() and not t.c.scr_ring_large() and bytes(t.flash[THEME:THEME + 4]) == b"\xff" * 4
    assert send(t, img)["way"] == "fast"


def test_a_screen_that_draws_lets_the_next_frame_wait(link):
    """A theme plays: the orders run only when a page is done, 16 ms later. The second frame of a pair must not get lost (measured 2026-12-25)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("transfer_speed", os.path.join(HERE, "..", "..", "tools", "transfer_speed.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    t = link(scr_draws=16000, kb_status_changes=1)
    _, lost, _, way = m.measure_link(oza.UsbLink(t), 60)
    assert way == "fast" and lost == 0 and not t.get("scr_frames_dropped") and not t.c.scr_lost()
    t = link(scr_draws=16000, scr_old=10, scr_no_hold=1)            # one that would lose it gets one at a time
    _, lost, _, way = m.measure_link(oza.UsbLink(t), 60)
    assert way == "slow" and lost == 0 and not t.get("scr_frames_dropped")
    t = link(scr_draws=16000, scr_no_hold=1)                        # the fault itself, so that this test is known to find it
    m.measure_link(oza.UsbLink(t), 40)
    assert t.get("scr_frames_dropped")
    assert send(link(scr_draws=16000), theme(60000))["again"] == 0


@pytest.mark.parametrize("n", [1000, 448 * 9, 448 * 9 + 8, 65536 + 1, 65536 * 2 - 3])
def test_every_length_arrives(link, n):
    send(link(), theme(n))
    send(link(), b"OZA1" + theme(n)[4:], target=0)


@pytest.mark.parametrize("fault", ["rate_out_lost", "rate_out_bad", "rate_out_twice", "rate_in_lost", "rate_wire", "all"])
@pytest.mark.parametrize("seed", [3, 4])
def test_whatever_happens_on_the_way_what_is_stored_is_right(link, fault, seed):
    t = link(kb_status_changes=1)
    t.c.sim_seed(seed)
    img = theme(120000, seed)
    if fault == "all":
        t.set(rate_out_lost=900, rate_out_bad=900, rate_out_twice=900, rate_in_lost=300, rate_wire=40000)
    else:
        t.set(**{fault: {"rate_wire": 15000, "rate_in_lost": 60}.get(fault, 300)})
    c = send(t, img)
    assert c["again"] or c["way"] != "fast" or fault in ("rate_out_twice", "rate_in_lost")     # a lost answer shows in the next one


@pytest.mark.parametrize("many", [True, False])
@pytest.mark.parametrize("fault", [{}, {"rate_out_lost": 500, "rate_in_lost": 500, "rate_wire": 60000}])
def test_an_older_keyboard_is_noticed_and_gets_the_older_way(link, many, fault):
    t = link(old_keyboard=True, many=many, usb_us=1000, **fault)
    assert send(t, theme(60000))["way"] == "slow"


def test_when_the_fast_way_stops_working_the_slow_one_goes_on_from_there(link):
    t, img = link(), theme(100000)

    def progress(f):
        t.old = t.old or f > 0.4 and "quiet"
    assert send(t, img, progress=progress)["way"] == "fast, then slow"
    assert t.reports * 24 < len(img) * 1.3               # not from the start


@pytest.mark.parametrize("seed", range(1, 7))
def test_a_very_bad_cable_ends_exact_or_with_a_clear_no(link, seed):
    """The sum of one frame is 8 bits, so two errors in one can pass it; the checksum over everything finds that, as ever."""
    t = link(rate_wire=900)
    t.c.sim_seed(seed)
    try:
        send(t, theme(9000))
    except oza.OzaError:
        assert bytes(t.flash[THEME:THEME + 4]) == b"\xff" * 4                       # the screen goes on without it


def test_a_flash_that_forgets_is_written_again(link):
    send(link(scr_weak_every=9), theme(100000))


def test_the_page_with_the_progress_costs_no_frame(link):
    """Drawn after the answer, the next two frames came in meanwhile, more than the ring holds: one lost at nearly every per cent (measured 2026-12-25)."""
    t = link()
    c = send(t, theme(200000))
    assert c["way"] == "fast" and c["again"] == 0 and not t.c.scr_lost()
    t = link(scr_late_draw=1, scr_small_ring=1)                     # such a screen: slower, but all of it arrives, at the fast link speed to the end
    c = send(t, theme(200000, 2))
    assert t.c.scr_lost() and c["again"] and not t.get("scr_fell_back")


def test_a_screen_that_cannot_store_while_the_next_one_comes_gets_it_the_older_way(link, monkeypatch):
    """The test firmware of 2026-12-25: the keyboard's interrupt cut every write short (flash_put in screen.c)."""
    monkeypatch.setattr(oza, "RESTART_WAIT", 0)
    assert send(link(scr_cut_copy=1), theme(100000))["way"] == "slow"


HURT = bytes(range(0xFC, 0x100)) + b"\0\1\2"
GRADIENT = b"OZT1" + bytes(n & 0xFF for n in range(60000))      # counts up: HURT is in it hundreds of times


def test_data_that_the_cable_damages_is_disguised(link):
    t = link(hurt=HURT)
    assert send(t, GRADIENT)["way"] == "fast" and not t.revived
    t = link(hurt=HURT, scr_old=10, scr_no_hold=1)                  # an older screen: one chunk at a time, disguised as well
    assert send(t, GRADIENT)["way"] == "slow" and not t.revived


@pytest.mark.parametrize("many", [True, False])
def test_a_stuck_connection_is_started_again_and_the_upload_ends_well(link, many):
    t, seen = link(many=many), []
    t._cable = lambda r: seen.append(bytes(r)) or True
    send(t, GRADIENT)
    t = link(hurt=seen[len(seen) // 2][8:20], many=many)            # as if just this one piece did not get through: the second time it is scrambled differently
    send(t, GRADIENT)
    assert t.revived == 1


def test_one_colour_never_repeats_on_the_cable(link):
    """E5 69 over and over, XORed with the old mask 5A, was the row that stopped a real cable (2026-12-26): a theme of one colour."""
    t, seen = link(), []
    t._cable = lambda r: seen.append(bytes(r)) or True
    send(t, b"OZT1" + b"\xE5\x69" * 60000)
    data = [r[8:32] for r in seen if r[0] == 0x1C and r[5] == 24]
    assert len(data) > 5000 and not [d for d in data if d[:4] in (d[4:8], d[8:12]) or d[:2] * 3 in d]
    assert len(set(data)) > 0.9 * min(len(data), 256 * 19)

def test_an_old_keyboard_that_gets_stuck_says_what_to_do(link):
    with pytest.raises(oza.OzaError, match="Unplug its cable"):
        send(link(hurt=HURT, old_keyboard=True, usb_us=1000), GRADIENT)


def test_cancel_ends_the_upload_at_once(link):
    import threading
    t, stop = link(), threading.Event()
    with pytest.raises(oza.Cancelled):
        oza.upload(oza.UsbLink(t), theme(200000), target=1, log=lambda m: None, cancel=stop, progress=lambda f: f > 0.3 and stop.set())
    assert not t.c.scr_uploading() and bytes(t.flash[THEME:THEME + 4]) == b"\xff" * 4
    send(t, theme(30000))                                # and the next one works


# ---- a new firmware while the old one runs

WORDS = R.block_from_words([1000 + n for n in range(len(R.RADIO_INDICES))])      # made up


def firmware(seed, size=R.FW_BIG + 0x23000):
    d = bytearray(random.Random(seed).randbytes(size))
    struct.pack_into("<I", d, 0x0C, 0x10000155)
    struct.pack_into("<I", d, 0x60, 0x51525251)
    d[0x2234:0x2234 + len(F.TAG)] = F.TAG
    d[fwup.WORDS:fwup.WORDS + 256] = b"\xff" * 256
    return bytes(d)


def moved(old, by=44):
    """A later build: something new at 0x5000, all behind it moved, and small changes here and there."""
    d = bytearray(old[:0x5000] + random.Random(9).randbytes(by) + old[0x5000:fwup.WORDS - by] + b"\xff" * 256 + old[fwup.WORDS + 256:])
    for at in range(0x7000, len(d), 0x9100):
        if not fwup.WORDS - 4 < at < fwup.WORDS + 256:
            d[at:at + 4] = b"new!"
    return bytes(d)


OLD = firmware(5)
NEW = moved(OLD)


def update(t, new=NEW, old=OLD):
    t.flash[0:len(old)] = old
    t.flash[fwup.WORDS:fwup.WORDS + 256] = WORDS
    said = fwup.write(t, new, clock=t.monotonic, sleep=t.sleep)
    want = bytearray(new)
    want[fwup.WORDS:fwup.WORDS + 256] = WORDS
    assert bytes(t.flash[0:len(new)]) == bytes(want) and "on the screen and checked" in said and t.get("scr_resets") == 1
    return t.reports * 24


def test_only_what_is_new_is_sent_and_the_radio_words_stay_secret(link):
    t, seen = link(), []
    read = t.read
    t.read = lambda s: (lambda r: (r and seen.append(r), r)[1])(read(s))
    sent = update(t)
    assert sent < len(NEW) // 4
    assert WORDS[:12] not in b"".join(r[8:8 + r[5]] for r in seen)
    piece = struct.pack("<I", zlib.crc32(WORDS))
    assert piece not in b"".join(r[8:8 + r[5]] for r in seen)


def test_a_screen_that_cannot_copy_gets_all_of_it(link):
    assert update(link(scr_old=10)) > len(NEW)


def test_old_keyboard_and_new_screen_and_the_other_way_round(link):
    assert update(link(old_keyboard=True, many=False, usb_us=1000)) < len(NEW) // 4
    assert update(link(old_keyboard=True, scr_old=10, usb_us=1000)) > len(NEW)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_an_update_over_a_bad_cable_is_exact(link, seed):
    t = link(rate_out_lost=700, rate_out_bad=700, rate_in_lost=200, rate_wire=40000)
    t.c.sim_seed(seed)
    update(t)


def test_a_wrong_guess_about_what_the_screen_has_is_found_and_all_is_sent(link, monkeypatch):
    real = fwup.running_sums
    monkeypatch.setattr(fwup, "running_sums", lambda *a: real(*a)[1:] + [0])       # every piece is taken for its neighbour
    assert update(link()) > len(NEW)


def test_an_unrelated_version_is_simply_sent(link):
    assert update(link(), firmware(77)) > len(NEW)


def test_the_plan_makes_the_new_version_out_of_the_old_one():
    for by in (0, 4, 44, 256, 1000):
        new = moved(OLD, by)
        parts = fwup.plan(new, [zlib.crc32(OLD[i:i + 256]) for i in range(0, len(new), 256)])
        out = b""
        for src, a, b in parts:
            assert a == len(out) and a % 8 == 0
            out += fwup.package(new)[a:b] if src is None else OLD[src:src + b - a]
        assert out == fwup.package(new)
        assert sum(b - a for s, a, b in parts if s is None) < 40000
    assert fwup.plan(NEW, []) == [(None, 0, len(NEW) + 0x1000)]


def test_power_off_at_every_step_while_it_sends_leaves_the_old_firmware_alone(link):
    """Until everything is there and checked nothing below 2 MB is touched, so a cut then changes nothing; the copy after it is as before
    (firmware/screen/app/test/fwup_host.c cuts that one at every step)."""
    t = link()
    t.flash[0:len(OLD)] = OLD
    t.flash[fwup.WORDS:fwup.WORDS + 256] = WORDS
    before, looks = bytes(t.flash[0:STAGE]), []

    def progress(f, text):
        if not t.get("scr_resets"):
            looks.append(bytes(t.flash[0:STAGE]) == before)
    fwup.write(t, NEW, progress, clock=t.monotonic, sleep=t.sleep)
    assert len(looks) > 50 and all(looks)


def test_the_measuring_script(link, tmp_path, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("transfer_speed", os.path.join(HERE, "..", "..", "tools", "transfer_speed.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    t = link()
    assert m.main(["link"], t) == 0 and "(fast way)" in capsys.readouterr().out and bytes(t.flash) == b"\xff" * len(t.flash)
    t = link(usb_us=1000)
    assert m.main(["link", "--old"], t) == 0 and "(slow way)" in capsys.readouterr().out
    f = tmp_path / "a.ozt"
    f.write_bytes(theme(50000))
    assert m.main(["theme", str(f)], link()) == 0 and " 0 frames repeated" in capsys.readouterr().out


# ---- a new firmware through the module's boot ROM

SMALL = firmware(6, R.FW_BIG)
SMALL_NEW = moved(SMALL, 0)
SMALL_NEW = SMALL_NEW[:0x20] + b"new head" + SMALL_NEW[0x28:]


def through_the_rom(t, new=SMALL_NEW, folder=None):
    said, unplugged = [], []

    def progress(f, text):
        said.append(text)
        if F.TOP_OFF in text and not unplugged:          # the user does what the app asks for
            unplugged.append(1)
            t.c.sim_replug()
    return F.flash(t, new, progress, clock=t.monotonic, sleep=t.sleep, backup_dir=folder), said


def with_firmware(t, old=SMALL):
    t.flash[0:len(old)] = old
    t.flash[fwup.WORDS:fwup.WORDS + 256] = WORDS
    return t


def wanted(new):
    return new[:fwup.WORDS] + WORDS + new[fwup.WORDS + 256:]


def differing(a, b):
    return sum(a[i:i + 4096] != b[i:i + 4096] for i in range(0, len(b), 4096))


def test_through_the_rom_only_changed_blocks_are_written(link):
    t = with_firmware(link(scr_old=7))
    start = t.monotonic()
    done, said = through_the_rom(t)
    n = differing(SMALL, SMALL_NEW)
    assert "%d of 48 blocks" % n in done and bytes(t.flash[0:len(SMALL)]) == wanted(SMALL_NEW)
    assert not [x for x in said if x.startswith("Reading")] and t.monotonic() - start < 8 + n
    assert "Nothing was written" in through_the_rom(t)[0]


def test_a_module_without_our_firmware_is_read_as_before(link, tmp_path):
    t = with_firmware(link(scr_old=7))
    t.c.sim_replug()                                      # its firmware does not run
    done, said = through_the_rom(t, folder=str(tmp_path))
    assert "blocks" in done and bytes(t.flash[0:len(SMALL)]) == wanted(SMALL_NEW)
    assert [x for x in said if x.startswith("Reading")]


@pytest.mark.parametrize("trouble", [{"rom_weak": 1}, {"rom_weak": 3}, {"rom_md5_wrong": 1}])
def test_a_page_that_does_not_hold_and_a_hash_that_cannot_be_trusted(link, trouble):
    t = with_firmware(link(scr_old=7, **trouble))
    done, _ = through_the_rom(t)
    assert "blocks" in done and bytes(t.flash[0:len(SMALL)]) == wanted(SMALL_NEW)


def test_data_the_keyboard_does_not_take_goes_the_slow_way(link, monkeypatch):
    """Three blocks may fail the fast way, each is then written the plain one; after them nothing is tried the fast way any more."""
    t, pages = with_firmware(link(scr_old=7, old_rom=True)), []
    real = F.Rom.write_pages
    monkeypatch.setattr(F.Rom, "_stage", lambda self, page: False)
    monkeypatch.setattr(F.Rom, "write_pages", lambda self, a, d: pages.append(a) or real(self, a, d))
    through_the_rom(t)
    assert bytes(t.flash[0:len(SMALL)]) == wanted(SMALL_NEW) and len(pages) == 3


@pytest.mark.parametrize("old", [False, True])
def test_data_the_cable_damages_reaches_the_module_all_the_same(link, old):
    """Everywhere in the new firmware, the first block too. With a keyboard that knows no disguise the write stops, as it always did."""
    new = bytearray(SMALL_NEW)
    for a in (0x864, 0x3064, 0x9164, 0x20064):         # so that the bad row lies inside a page
        new[a:a + 0x300] = bytes(n & 0xFF for n in range(0x300))
    t = with_firmware(link(scr_old=7, hurt=HURT, old_rom=old))
    if old:
        with pytest.raises(F.FlashError, match="Nothing is broken for good"):
            through_the_rom(t, bytes(new))
    else:
        through_the_rom(t, bytes(new))
        assert bytes(t.flash[0:len(new)]) == wanted(bytes(new))


def test_answers_that_get_lost_are_asked_for_again(link, tmp_path):
    t = with_firmware(link(scr_old=7, rate_in_lost=400))
    t.c.sim_replug()
    try:
        through_the_rom(t, folder=str(tmp_path))
    except F.FlashError:                                  # or it says so; then what is there is no half firmware that starts
        assert bytes(t.flash[0:4096]) == SMALL[:4096]
    else:
        assert bytes(t.flash[0:len(SMALL)]) == wanted(SMALL_NEW)


def test_the_radio_words_are_copied_to_the_pc_before_the_short_way_is_taken(link, tmp_path):
    t = with_firmware(link(scr_old=7))
    _, said = through_the_rom(t, folder=str(tmp_path))
    assert [x for x in said if x.startswith("Reading")] and R.backup_with_words(str(tmp_path))
    t.flash[0:len(SMALL)] = wanted(SMALL)
    _, said = through_the_rom(t, folder=str(tmp_path))
    assert not [x for x in said if x.startswith("Reading")] and bytes(t.flash[0:len(SMALL)]) == wanted(SMALL_NEW)


def test_a_neighbour_that_changes_meanwhile_is_put_right_before_the_header(link):
    t = with_firmware(link(scr_old=7))
    hurt, once = 0x9000, []
    assert SMALL[hurt:hurt + 4096] == SMALL_NEW[hurt:hurt + 4096]                      # a block that is left alone

    def progress(f, text):
        if "Writing" in text and not once:
            once.append(1)
            t.flash[hurt] = SMALL_NEW[hurt] ^ 0x40
    F.flash(t, SMALL_NEW, progress, clock=t.monotonic, sleep=t.sleep)
    assert once and bytes(t.flash[0:len(SMALL)]) == wanted(SMALL_NEW)


def test_power_off_at_every_erase_and_write_through_the_rom(link):
    few = SMALL_NEW[:0x9000] + SMALL[0x9000:]            # the header and what changes in 0x5000..0x9000
    t = with_firmware(link(scr_old=7))
    through_the_rom(t, few)
    steps, want = t.get("rom_ops"), wanted(few)
    assert steps > 30
    for cut in range(steps):
        t = with_firmware(link(scr_old=7, rom_cut=cut))
        with pytest.raises(F.FlashError):
            through_the_rom(t, few)
        now = bytes(t.flash[0:len(few)])
        assert now[:4096] == SMALL[:4096] or now[4096:] == want[4096:], cut            # the header changes when all the rest is right
        t = link(scr_old=7)                              # the keyboard's cable out and in, as the app says; the screen does not start
        t.flash[0:len(few)] = now
        t.c.sim_replug()
        through_the_rom(t, few)
        assert bytes(t.flash[0:len(few)]) == want, cut


def test_the_measuring_script(link, tmp_path, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("transfer_speed", os.path.join(HERE, "..", "..", "tools", "transfer_speed.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    t = link()
    assert m.main(["link"], t) == 0 and "(fast way)" in capsys.readouterr().out and bytes(t.flash) == b"\xff" * len(t.flash)
    t = link(usb_us=1000)
    assert m.main(["link", "--old"], t) == 0 and "(slow way)" in capsys.readouterr().out
    f = tmp_path / "a.ozt"
    f.write_bytes(theme(50000))
    assert m.main(["theme", str(f)], link()) == 0 and " 0 frames repeated" in capsys.readouterr().out
