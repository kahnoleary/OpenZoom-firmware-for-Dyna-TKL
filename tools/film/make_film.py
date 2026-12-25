#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes a film (.ozf) for a screen theme from a folder of rendered pictures. Guide: docs/screen-films.md. Needs Python 3.10+, Pillow and a C compiler (gcc or clang).

    python tools/film/make_film.py RENDERS --out dragon.ozf --fps 30 --quality 200
    python tools/make_theme.py --name "My Dragon" --film dragon.ozf

The film goes round: the picture after the last one is the first. A lower quality number is better and larger. --max KB looks for the best one that fits."""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

W, H = 320, 172
HERE = os.path.dirname(os.path.abspath(__file__))


def packer():
    """The compiled pack.c, made when it is missing or older than its source."""
    src = os.path.join(HERE, "pack.c")
    exe = os.path.join(tempfile.gettempdir(), "openzoom_film_pack" + (".exe" if os.name == "nt" else ""))
    if os.path.exists(exe) and os.path.getmtime(exe) > os.path.getmtime(src):
        return exe
    cc = next((c for c in (os.environ.get("CC"), "gcc", "clang", "cc") if c and shutil.which(c)), None)
    if not cc:
        sys.exit("A C compiler (gcc or clang) is needed to pack films.")
    base = [cc, "-O3", "-o", exe, src, "-lm"]
    if subprocess.run(base + ["-march=native", "-fopenmp"], capture_output=True).returncode and subprocess.run(base).returncode:
        sys.exit("pack.c could not be compiled.")
    return exe


def picture(path):
    from PIL import Image, ImageOps
    with Image.open(path) as im:
        return ImageOps.fit(im.convert("RGB"), (W, H), Image.LANCZOS).tobytes()


def pack(raw, out, fps, quality):
    r = subprocess.run([packer(), raw, out, str(fps), str(quality)], capture_output=True, text=True)
    if r.returncode:
        sys.exit("Packing failed: " + r.stderr.strip())
    return r.stdout.splitlines()[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Makes a film for a screen theme from a folder of pictures.")
    ap.add_argument("folder", help="pictures in the order of their names, all of one shape")
    ap.add_argument("--out", required=True, help="the film to write (.ozf)")
    ap.add_argument("--fps", type=int, default=30, help="pictures a second, 1 to 60 (default 30)")
    ap.add_argument("--quality", type=float, default=200, help="20 is close to the original, 200 good, 600 small (default 200)")
    ap.add_argument("--max", type=int, metavar="KB", help="look for the best quality that keeps the film below this size")
    a = ap.parse_args(argv)
    if not 1 <= a.fps <= 60:
        sys.exit("--fps goes from 1 to 60.")
    files = sorted((f for f in os.listdir(a.folder) if re.search(r"\.(png|jpe?g|bmp|webp)$", f, re.I)), key=lambda f: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", f)])
    if not 2 <= len(files) <= 9000:
        sys.exit("The folder needs 2 to 9000 pictures; it has %d." % len(files))
    fd, raw = tempfile.mkstemp(suffix=".rgb")
    try:
        with os.fdopen(fd, "wb") as f, ThreadPoolExecutor(8) as ex:
            for px in ex.map(picture, [os.path.join(a.folder, n) for n in files]):
                f.write(px)
        said = pack(raw, a.out, a.fps, a.quality)
        if a.max:
            lo, hi = a.quality, a.quality
            while os.path.getsize(a.out) > a.max * 1024 and hi < 20000:
                lo, hi = hi, hi * 2
                said = pack(raw, a.out, a.fps, hi)
            for _ in range(4 if hi > lo else 0):
                mid = (lo * hi) ** .5
                said = pack(raw, a.out, a.fps, mid)
                lo, hi = (mid, hi) if os.path.getsize(a.out) > a.max * 1024 else (lo, mid)
            if hi > lo:
                said = pack(raw, a.out, a.fps, hi)
            if os.path.getsize(a.out) > a.max * 1024:
                sys.exit("It does not fit %d KB: use fewer pictures." % a.max)
    finally:
        os.remove(raw)
    print(said)
    print("%d pictures, %.1f s a loop" % (len(files), len(files) / a.fps))


if __name__ == "__main__":
    main()
