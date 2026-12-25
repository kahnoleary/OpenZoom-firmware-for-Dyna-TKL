#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The drawing path (TH_PATH, low_ram.h) runs in two places: in the flash, for which it is linked, and in a copy in the RAM. That is right only if nothing in
it depends on where it lies. Checks a finished image: every call or jump in the path stays in it (those out of it are absolute), and no constant points into it.

    python test/path_check.py screen_menu_local.elf [arm-none-eabi-objdump]
"""
import re
import subprocess
import sys


def main():
    elf, objdump = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "arm-none-eabi-objdump"
    out = lambda *a: subprocess.run([objdump, *a, elf], capture_output=True, text=True, check=True).stdout
    at, end = (next(int(f[0], 16) for f in map(str.split, out("-t").splitlines()) if f and f[-1] == n) for n in ("__path_start", "__path_end"))
    bad, branches, words = [], 0, 0
    for line in out("-d", "-j", ".xip", "--start-address=0x%x" % at, "--stop-address=0x%x" % end).splitlines():
        m = re.match(r"\s*([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(\S+)\s*(.*)", line)
        if not m:
            continue
        op, args = m[3], m[4]
        if op == ".word":
            words += 1
            if at <= int(args.split()[0], 16) & ~1 < end:
                bad.append(line)
        elif re.match(r"(b|bl|cbn?z)(eq|ne|cs|cc|mi|pl|vs|vc|hi|ls|ge|lt|gt|le)?(\.[nw])?$", op):
            branches += 1
            if not at <= int(args.split(",")[-1].split()[0], 16) < end:
                bad.append(line)
    print("path: %d bytes at %08x; %d branches, %d constants" % (end - at, at, branches, words))
    if bad or branches < 100 or words < 20:
        print("NOT RIGHT:", *bad, sep="\n")
        return 1
    print("nothing in it depends on its place")


if __name__ == "__main__":
    sys.exit(main())
