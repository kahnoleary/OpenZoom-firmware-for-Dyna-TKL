# SPDX-License-Identifier: GPL-3.0-or-later
"""The outlines the three favourites need, for Blender:  python fav_shapes.py OUT.json"""
import json, os, sys
out = sys.argv[1]; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "clock")); sys.argv = ["x", os.path.dirname(os.path.abspath(out))]
import base64                                                                                                    # noqa: E402
from worldfaces import (CAP, block, bluetooth, circle, cloud_sign, cutter, diamond, faces, join, moved, rings, rounded, temp, words)     # noqa: E402,F401
from glyphs import strokes                                                                                       # noqa: E402

w, h, t = 5.3, 9.2, 1.75
G = {d: rings(block(d, w * 40, h * 40, t * 40), h * 40, 1 / 40) for d in os.environ.get("DIGITS", "109")}; G["colon"] = rings(moved(join(circle(1.25, 3.0, .8), circle(1.25, 6.6, .8)), 0, 0, 40), h * 40, 1 / 40); G["CAPS"] = rings(words("CAPS", "bold", 84, 0, 84), 84, 1 / 40)


def points(p, n=90): return [(p.pointAtPercent(i / n).x(), p.pointAtPercent(i / n).y()) for i in range(n + 1)]
way = {d: [points(p) for p in strokes(d, 47, 86, 12)] for d in "0123456789"}
base, y, fh = 154, 17, 86; KK = 3; faces.KK = KK
flat = dict(small=join(words("THU 24 DEC", "narrow", CAP, 18, base), temp(4, "narrow", 241, base), moved(cloud_sign(), 273, base - 21), moved(bluetooth(3), 272, y + fh - 24)), coin=circle(283, 38, 21), coin_no=words("3", "barlow", CAP, 283, 50, "centre"), coin_new=words("4", "barlow", CAP, 283, 50, "centre"), seam=rounded(16, 112, 288, 9, 4.5))
json.dump(dict(G=G, way=way, k=KK, masks={n: base64.b64encode(faces.mask(p)).decode() for n, p in flat.items()}), open(out, "w"))
