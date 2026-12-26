#!/usr/bin/env python3
"""Draws the film of the planet that is swallowed.   python tear.py FILM.bin TEAR.dll OUT SAMPLES WIDTH FIRST LAST STEP [half]      half: the pictures between N and N + 1, for twice the rate. FILM.bin and the DLL come from tear.c"""
# SPDX-License-Identifier: GPL-3.0-or-later
import ctypes as C
import math
import os
import sys

from PySide6 import QtCore, QtGui, QtOpenGL

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from render import CORNERS, halton  # noqa: E402

LOOP, DX, DIM, LO, S = 384, .085, (416, 80, 304), (-23.5, -3.4, -12.9), 8


def main():
    film, dll, out = sys.argv[1:4]; samples, w, first, last, step = (int(v) for v in sys.argv[4:9]); h = w * 172 // 320; os.makedirs(out, exist_ok=True); half = sys.argv[9:10] == ["half"]; lib = C.CDLL(os.path.abspath(dll)); nx, ny, nz = DIM; cells = nx * ny * nz
    f = open(film, "rb"); n, frames = (int.from_bytes(f.read(4), "little") for _ in range(2)); u0 = (C.c_float * (3 * n))(); f.readinto(u0); start, rec = 8 + 12 * n, 4 + 8 * n; gone = []
    for i in range(frames): f.seek(start + rec * i); gone.append(int.from_bytes(f.read(4), "little") / n)
    rate = [0.0] * LOOP
    for i in range(1, frames): rate[i % LOOP] += gone[i] - gone[i - 1]
    def smooth(late, wide): v = [sum(rate[(i - late - k) % LOOP] * math.exp(-(k / wide) ** 2) for k in range(-3 * wide, 3 * wide + 1)) for i in range(LOOP)]; m = max(v); return [x / m for x in v]
    flare, jet = smooth(8, 14), smooth(20, 11); A, B, D, pos = (C.c_float * (4 * cells))(), (C.c_float * cells)(), (C.c_ubyte * (cells // S ** 3))(), (C.c_uint16 * (4 * n))(); pos2 = (C.c_uint16 * (4 * n))(); lo = (C.c_float * 3)(*LO); unit = C.c_float(4.18879 * 2.6 ** 3 / DX ** 3 / n)
    fmt = QtGui.QSurfaceFormat(); fmt.setVersion(3, 3); fmt.setProfile(QtGui.QSurfaceFormat.OpenGLContextProfile.CoreProfile); QtGui.QSurfaceFormat.setDefaultFormat(fmt); app = QtGui.QGuiApplication([])  # noqa: F841
    surface = QtGui.QOffscreenSurface(); surface.setFormat(fmt); surface.create(); gl = QtGui.QOpenGLContext(); gl.setFormat(fmt); assert gl.create() and gl.makeCurrent(surface); g = gl.functions(); raw = C.windll.opengl32; raw.wglGetProcAddress.restype = C.c_void_p; raw.wglGetProcAddress.argtypes = [C.c_char_p]
    tex3d = C.WINFUNCTYPE(None, *[C.c_int] * 9, C.c_void_p)(raw.wglGetProcAddress(b"glTexImage3D")); progs = []
    for name in ("tear.frag", "finish.frag"):
        text = open(os.path.join(HERE, name), encoding="utf-8").read(); text = text[text.index("#version"):]; p = QtOpenGL.QOpenGLShaderProgram(); p.addShaderFromSourceCode(QtOpenGL.QOpenGLShader.ShaderTypeBit.Vertex, CORNERS); p.addShaderFromSourceCode(QtOpenGL.QOpenGLShader.ShaderTypeBit.Fragment, text)
        if not p.link(): sys.exit(p.log())
        progs.append(p)
    vao = QtOpenGL.QOpenGLVertexArrayObject(); vao.create(); vao.bind(); a = QtOpenGL.QOpenGLFramebufferObjectFormat(); a.setInternalTextureFormat(0x8814); fa, fb = QtOpenGL.QOpenGLFramebufferObject(w, h, a), QtOpenGL.QOpenGLFramebufferObject(w, h); g.glViewport(0, 0, w, h); size = QtGui.QVector2D(w, h); ids = (C.c_uint * 3)(); raw.glGenTextures(3, ids)
    for k, near in enumerate((0, 0, 1)):
        g.glActiveTexture(0x84C1 + k); g.glBindTexture(0x806F, ids[k])
        for q, v in ((0x2801, 0x2601 - near), (0x2800, 0x2601 - near), (0x2802, 0x812F), (0x2803, 0x812F), (0x8072, 0x812F)): g.glTexParameteri(0x806F, q, v)
    g.glPixelStorei(0x0CF5, 1)
    for i in range(first, last, step):
        to = os.path.join(out, "%04d.png" % i)
        if os.path.exists(to): continue
        for j, k in enumerate(k for k in (i, i + LOOP) if k < frames): f.seek(start + rec * k + 4); f.readinto(pos); half and k + 1 < frames and (f.seek(start + rec * (k + 1) + 4), f.readinto(pos2), lib.middle(pos, pos2, n)); lib.splat(pos, u0, n, nx, ny, nz, lo, C.c_float(DX), unit, A, B, int(j == 0))      # the last of the old planet and the new one
        lib.coarse(A, nx, ny, nz, D, S)
        for k, (inner, x, y, z, fo, ty, data) in enumerate(((0x881A, nx, ny, nz, 0x1908, 0x1406, A), (0x822D, nx, ny, nz, 0x1903, 0x1406, B), (0x8229, nx // S, ny // S, nz // S, 0x1903, 0x1401, D))): g.glActiveTexture(0x84C1 + k); g.glBindTexture(0x806F, ids[k]); tex3d(0x806F, 0, inner, x, y, z, 0, fo, ty, C.addressof(data))
        fa.bind(); g.glClearColor(0, 0, 0, 0); g.glClear(0x4000); g.glEnable(0x0BE2); g.glBlendFunc(1, 1); p = progs[0]; p.bind(); p.setUniformValue("SIZE", size); lo3 = [v - DX / 2 for v in LO]; p.setUniformValue("LO", QtGui.QVector3D(*lo3)); p.setUniformValue("HI", QtGui.QVector3D(*[v + DX * d for v, d in zip(lo3, DIM)]))
        for q, v in (("GAIN", 1 / samples), ("FLARE", (flare[i % LOOP] + flare[(i + half) % LOOP]) / 2), ("JET", max(0.0, (jet[i % LOOP] + jet[(i + half) % LOOP]) / 2 - .25) / .75)): p.setUniformValue1f(q, v)
        for k, q in enumerate(("MA", "MB", "MC")): p.setUniformValue1i(q, k + 1)
        for s in range(samples): p.setUniformValue("JIT", QtGui.QVector2D(halton(s + 1, 2) - .5, halton(s + 1, 3) - .5)); p.setUniformValue1f("T", ((i + .5 * half + .5 * s / samples) / LOOP) % 1.0); g.glDrawArrays(4, 0, 3); g.glFinish()
        g.glDisable(0x0BE2); fb.bind(); p = progs[1]; p.bind(); g.glActiveTexture(0x84C0); g.glBindTexture(0x0DE1, fa.texture()); p.setUniformValue1i("A", 0); p.setUniformValue("SIZE", size); g.glDrawArrays(4, 0, 3); fb.toImage().convertToFormat(QtGui.QImage.Format.Format_RGB32).save(to)


if __name__ == "__main__":
    main()
