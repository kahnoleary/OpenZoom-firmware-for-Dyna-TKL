"""Writes a new screen firmware while the one on the screen keeps running, so that the display shows how far it is (firmware/screen/app/fwup.h,
docs/screen-update.md). The screen keeps the new version in a free part of its memory, checks it, copies it into place and starts it.

Only our own firmware that knows this can do it; for all others write() says None and screenflash.flash goes through the boot ROM as before, which
also repairs whatever went wrong here. Only what is new is sent: the screen gives checksums of what it runs, in pieces of 256 bytes, and copies the
pieces that are in the new version too, wherever they lie there (docs/screen-transfer-speed.md). The checksum over the whole new version, as the
screen stored it, decides at the end as always; if it is wrong, everything is sent. The module's radio words stay on the module: the screen puts them into the new version itself."""
import struct
import time
import zlib

from . import oza, radiowords

TARGET = 2                       # of an upload (oza.CMD_BEGIN)
INSTALL, SUM, HAS_WORDS, SUMS = 8, 9, 10, 13   # queries and orders of oza.CMD_CONTROL (14: oza._copy_there)
PIECE, SUMS_MOST = 256, 20       # as fwup.h
MAGIC = b"OWU1"
SECTOR = 0x1000
WORDS = radiowords.FW_BIG - radiowords.BLOCK_SIZE
COMES_BACK_S = 90.0              # the copy takes some seconds; a sector that does not hold at once is repeated
COPY_S = 15.0                    # for the progress shown meanwhile


def package(image):
    """What is sent: a sector with the size, then the image."""
    return (MAGIC + struct.pack("<I", len(image))).ljust(SECTOR, b"\xff") + bytes(image)


def checksum(image):
    """The sum the screen gives for a firmware it runs: the radio words count as empty."""
    return zlib.crc32(image[:WORDS] + b"\xff" * radiowords.BLOCK_SIZE + image[WORDS + radiowords.BLOCK_SIZE:])


def running_sums(link, size, cancelled=lambda: False):
    """The CRC-32 of every whole piece of the first size bytes of what the screen runs, or None: it cannot tell (or not now)."""
    out = []
    while len(out) < size // PIECE:
        n = min(SUMS_MOST, size // PIECE - len(out))
        for _ in range(3):
            try:
                a = link.request(oza.CMD_CONTROL, struct.pack("<BBHB", 0, SUMS, len(out), n), 1.0)
            except oza.LinkTrouble:
                link.settle()
                continue
            if a and len(a) == 6 + 4 * n and oza._status(a) == (0, len(out)):
                break
            if cancelled() or a and a[1]:
                return None
        else:
            return None
        out += struct.unpack_from("<%dI" % n, a, 6)
    return out


def plan(image, sums):
    """-> [(None or the place in the running firmware, first, end), ...] over package(image) for oza._upload: what to send and what to copy.
    Pieces are looked for at every fourth byte (the code is laid out in words), so code that has only moved is found. A single piece at
    another place could be a chance match of the checksum and is sent; two in a row are not chance."""
    known = {}
    for k, s in enumerate(sums):
        known.setdefault(s, k)
    runs, i, end = [], 0, len(image)
    while i + PIECE <= end:
        s, at = zlib.crc32(image[i:i + PIECE]), i // PIECE
        k = None
        if runs and runs[-1][1] == i and (runs[-1][0] + i - runs[-1][2]) // PIECE < len(sums) and sums[(runs[-1][0] + i - runs[-1][2]) // PIECE] == s:
            runs[-1][1] = i = i + PIECE               # goes on where the run is
            continue
        if i % PIECE == 0 and at < len(sums) and sums[at] == s:
            k = at
        elif s in known:
            k = known[s]
        if k is None:
            i += 4
            continue
        runs.append([k * PIECE, i + PIECE, i])         # from, end, first
        i += PIECE
    out, done = [], 0
    for src, stop, first in runs:
        if stop - first < 2 * PIECE and src != first:
            continue
        a, b = (first + 7) // 8 * 8, stop // 8 * 8        # the screen stores 8 bytes at a time
        out += [(None, done, SECTOR + a), (src + a - first, SECTOR + a, SECTOR + b)]
        done = SECTOR + b
    return [p for p in out + [(None, done, SECTOR + end)] if p[2] > p[1]]


def _query(link, payload, timeout=3.0):
    """The value the screen answers, or None (no answer, or it does not know the question)."""
    try:
        st = oza._status(link.request(oza.CMD_CONTROL, b"\x00" + payload, timeout))
    except oza.OzaError:
        return None
    return st[1] if st and st[0] == 0 else None


def running(link, image):
    """The checksum over the first len(image) bytes of what the screen runs, or None."""
    return _query(link, struct.pack("<BI", SUM, len(image)))


def write(transport, image, progress=lambda fraction, text: None, cancelled=lambda: False, cancel=None, clock=time.monotonic, sleep=time.sleep):
    """-> a sentence about what happened, or None: this screen cannot do it (nothing was changed). Raises screenflash.FlashError."""
    from . import screenflash as F
    image = bytes(image)
    if len(image) < radiowords.FW_BIG:
        return None
    try:
        link = oza.UsbLink(transport)
        if not oza.is_openzoom_screen(link) or not _query(link, bytes([HAS_WORDS])):
            return None                                  # without radio words on the module the other way looks for them in the backups
    except oza.OzaError:
        return None
    want, now = checksum(image), running(link, image)
    if now is None:
        return None
    if now == want:
        return "The screen already has this firmware. Nothing was written."
    if cancelled():
        raise F.Cancelled("Cancelled. Nothing was written.")
    text = "Sending the new version. The screen shows how far it is, and keeps working if this is interrupted."
    progress(0.25, text)
    shown = [0.25]                                       # a second try does not run the bar backwards

    def sending(f):
        shown[0] = max(shown[0], 0.25 + 0.55 * f)
        progress(shown[0], text)

    def send(parts):
        oza.upload(link, package(image), progress=sending, cancel=cancel, log=lambda m: None, target=TARGET, plan=parts)
    try:
        sums = running_sums(link, len(image), cancelled)
        if sums:
            try:
                send(plan(image, sums))
            except oza.OzaError:                         # whatever it was: once more, all of it
                link.settle()
                send(None)
        else:
            send(None)
    except oza.Cancelled:
        raise F.Cancelled("Cancelled. The screen keeps the version it has.")
    except oza.OzaError as e:
        raise F.FlashError("%s\n\nThe screen keeps the version it has. Start the update again." % e)
    text = "The screen puts the new version into place. Keep the cable in."
    progress(0.8, text)
    try:
        st = oza._status(link.request(oza.CMD_CONTROL, b"\x00" + bytes([INSTALL]) + b"INST" + struct.pack("<I", len(image)), 5.0))
    except oza.OzaError:
        st = None                                        # the answer may be lost: what the screen runs in the end tells
    if st and st[0]:
        raise F.FlashError("The screen did not accept the new version (%s). It keeps the one it has. Start the update again." % oza.STATUS_TEXT.get(st[0], st[0]))
    start = clock()
    while clock() - start < COMES_BACK_S:
        sleep(1.0)
        progress(0.8 + 0.17 * min(1.0, (clock() - start) / COPY_S), text)
        try:
            link.settle()
            if not oza.is_openzoom_screen(link):
                continue
        except oza.OzaError:
            continue
        now = running(link, image)
        if now == want:
            progress(1.0, "Done")
            return "The new version is on the screen and checked."
        if now is not None:
            raise F.FlashError("The screen still has the version it had. Nothing is broken: start the update again.")
    raise F.FlashError("The screen did not come back after the update. Nothing is broken for good: start the update again, it is then written the "
                       "older way (the screen stays dark meanwhile).")
