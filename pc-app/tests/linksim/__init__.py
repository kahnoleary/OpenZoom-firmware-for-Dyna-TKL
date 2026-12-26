"""Builds link_sim.c (the keyboard's and the screen's own C code with a made-up USB, UART and flash) and gives it to the PC app's code as a keyboard."""
import ctypes as C
import os
import re
import shutil
import subprocess
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..")
KEYBOARD = os.path.join(ROOT, "firmware", "qmk", "keyboards", "meletrix", "zoom_dyna")
SCREEN = os.path.join(ROOT, "firmware", "screen", "app")


def gcc():
    for c in (shutil.which("gcc"), "C:/QMK_MSYS/mingw64/bin/gcc.exe"):
        if c and os.path.exists(c):
            return c
    return None


def cut_out(source):
    """from_screen.h: the frame parser and the answers as they are in screen.c."""
    out = [re.search(r"#define RXQ_SIZE .*\n", source).group(0), re.search(r"#define MAX_PAYLOAD 506\n.*?\} rx;\n", source, re.S).group(0)]
    for name in ("static void send_ack(", "static void send_reply(", "static void send_sums(", "static void send_info(", "static void rx_byte("):
        at = [m.start() for m in re.finditer(re.escape(name), source) if source[m.start():].split("\n", 1)[0].rstrip().find("{") > 0]
        assert len(at) == 1, name
        out.append(source[at[0]:source.index("\n}\n", at[0]) + 3])
    return "\n".join(out)


def build(folder, keyboard=KEYBOARD):
    with open(os.path.join(SCREEN, "screen.c"), encoding="utf-8") as f:
        text = cut_out(f.read())
    with open(os.path.join(folder, "from_screen.h"), "w", encoding="utf-8") as f:
        f.write(text)
    with open(os.path.join(keyboard, "halconf.h"), encoding="utf-8") as f:
        room = re.search(r"#define SERIAL_BUFFERS_SIZE (\d+)", f.read()).group(1)
    cc, lib = gcc(), os.path.join(folder, "link_sim" + (".dll" if os.name == "nt" else ".so"))
    env = dict(os.environ, PATH=os.path.dirname(cc) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run([cc, "-O2", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-Wno-unused-variable", "-shared", *([] if os.name == "nt" else ["-fPIC"]),
                    "-static-libgcc", "-DZD_SCREEN_ROM=1", "-DZD_SCREEN_ROM_RESTORE=1", "-DZD_DIAG=0", "-DSERIAL_BUFFERS_SIZE=" + room,
                    "-I" + folder, "-I" + os.path.join(HERE, "stub"), "-I" + keyboard, "-I" + SCREEN, "-o", lib,
                    *(os.path.join(HERE, n) for n in ("link_sim.c", "kb_side.c", "scr_side.c")),
                    *(os.path.join(keyboard, n) for n in ("zd_screen_hid.c", "zd_screen_clean.c", "zd_screen_rom.c"))], check=True, env=env)
    return lib


class Link:
    """A hid.Transport whose keyboard, screen and time are in the library. Every object gets a fresh copy of the library, so a fresh keyboard."""
    _n = 0

    def __init__(self, lib, folder, many=True, old_keyboard=False, call_us=60, hurt=b"", old_rom=False, **settings):
        Link._n += 1
        copy = os.path.join(folder, "%d_%d_%s" % (os.getpid(), Link._n, os.path.basename(lib)))
        shutil.copy(lib, copy)
        self.c, self.lock, self.call_us, self.old = C.CDLL(copy), threading.RLock(), call_us, old_keyboard
        self.old_rom = old_rom                            # a keyboard that takes no scrambled data on the way through the boot ROM (sub 14)
        self.c.sim_flash.restype = C.POINTER(C.c_uint8 * 0x1000000)
        self.flash = self.c.sim_flash().contents
        self._now = C.c_uint64.in_dll(self.c, "now_us")
        self.c.sim_start()
        if not many:
            self.write_many = None
        self.set(**settings)
        self.reports = 0
        self.hurt, self.stuck, self.revived = hurt, False, 0

    def _cable(self, r):
        """hurt: some data does not get through, however often it is tried (measured, docs/screen-transfer-speed.md); then nothing more does."""
        self.stuck = self.stuck or bool(self.hurt and self.hurt in bytes(r))
        return not self.stuck

    def revive(self):
        if self.old:
            return False
        self.stuck, self.revived = False, self.revived + 1
        self.c.sim_kb_restart()
        self.c.sim_run(2000000)
        return True

    def set(self, **settings):
        for k, v in settings.items():
            C.c_int.in_dll(self.c, k).value = v

    def get(self, name):
        return C.c_int.in_dll(self.c, name).value

    # the time of the PC app: monkeypatch oza.time with this
    def monotonic(self):
        return self._now.value / 1e6

    def sleep(self, s):
        self.c.sim_run(max(10, int(s * 1e6)))

    def _known(self, r):
        return not (self.old_rom and r[0] == 0x2C and r[1] == 14)

    def _old(self, r):                                    # a keyboard firmware that does not know this kind of report: it says no in the same way
        if not self.old or r[0] != 0x1C or r[1] & 0x7F not in ((6,) if self.old == "quiet" else (6, 7)):
            return bytes(r)
        from openzoom_app.weather import crc16
        r = bytearray(r)
        r[1], r[6], r[7] = r[1] & 0x80 | 9, 0, 0
        c = crc16(bytes(r))
        r[6], r[7] = c & 0xFF, c >> 8
        return bytes(r)

    def write_many(self, reports):
        reports = list(reports)
        if not all(self._cable(r) for r in reports):
            return False
        d = b"".join(self._old(r) for r in reports if self._known(r))
        self.reports += len(d) // 32
        self.c.sim_run(self.call_us)
        self.c.sim_write(d, len(d) // 32)
        return True

    def write(self, r):
        """One at a time: Windows waits for each, and the next one misses a turn (20 reports in 40 ms, as measured)."""
        if not self._cable(r):
            return False
        self.reports += 1
        if self._known(r):
            self.c.sim_write(self._old(r), 1)
        self.c.sim_run(self.get("usb_us") + self.call_us)
        return True

    def read(self, timeout):
        b = C.create_string_buffer(32)
        self.c.sim_run(10)
        return b.raw if self.c.sim_read(b, max(0, int(timeout * 1e6))) else None
