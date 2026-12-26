#!/usr/bin/env python3
"""Renders the black hole that eats a planet on the PC's graphics card.   python render.py OUT FRAMES SAMPLES [WIDTH] [FIRST STEP] [PARTS]"""
import os
import sys

from PySide6 import QtCore, QtGui, QtOpenGL

HERE = os.path.dirname(os.path.abspath(__file__))
CORNERS = "#version 330 core\nvoid main() { vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(p * 2. - 1., 0., 1.); }"


def halton(i, b):
    f, r = 1.0, 0.0
    while i: f /= b; r += f * (i % b); i //= b
    return r


def main():
    out, frames, samples = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); more = [int(v) for v in sys.argv[4:]] + [1280, 0, 1, 1][len(sys.argv) - 4:]
    w, first, step, parts = more; h = w * 172 // 320; os.makedirs(out, exist_ok=True)
    fmt = QtGui.QSurfaceFormat(); fmt.setVersion(3, 3); fmt.setProfile(QtGui.QSurfaceFormat.OpenGLContextProfile.CoreProfile); QtGui.QSurfaceFormat.setDefaultFormat(fmt)
    app = QtGui.QGuiApplication([]); surface = QtGui.QOffscreenSurface(); surface.setFormat(fmt); surface.create(); gl = QtGui.QOpenGLContext(); gl.setFormat(fmt); assert gl.create() and gl.makeCurrent(surface); f = gl.functions()
    made = []
    for name in ("scene.frag", "finish.frag"):
        text = open(os.path.join(HERE, name), encoding="utf-8").read(); i = text.index("#version"); text = text[i:].split("\n", 1); p = QtOpenGL.QOpenGLShaderProgram()
        p.addShaderFromSourceCode(QtOpenGL.QOpenGLShader.ShaderTypeBit.Vertex, CORNERS); p.addShaderFromSourceCode(QtOpenGL.QOpenGLShader.ShaderTypeBit.Fragment, text[0] + "\n" + text[1])
        if not p.link(): sys.exit(p.log())
        made.append(p)
    vao = QtOpenGL.QOpenGLVertexArrayObject(); vao.create(); vao.bind(); a = QtOpenGL.QOpenGLFramebufferObjectFormat(); a.setInternalTextureFormat(0x8814); A = QtOpenGL.QOpenGLFramebufferObject(w, h, a); B = QtOpenGL.QOpenGLFramebufferObject(w, h)
    f.glViewport(0, 0, w, h); size = QtGui.QVector2D(w, h)
    for n in range(first, frames, step):
        A.bind(); f.glClearColor(0, 0, 0, 0); f.glClear(0x4000); f.glEnable(0x0BE2); f.glBlendFunc(1, 1); p = made[0]; p.bind(); p.setUniformValue("SIZE", size); p.setUniformValue1f("GAIN", 1.0 / samples); p.setUniformValue1i("PARTS", parts)
        for s in range(samples): p.setUniformValue("JIT", QtGui.QVector2D(halton(s + 1, 2) - 0.5, halton(s + 1, 3) - 0.5)); p.setUniformValue1f("T", ((n + 0.5 * s / samples) / frames) % 1.0); f.glDrawArrays(4, 0, 3); f.glFinish()
        f.glDisable(0x0BE2); B.bind(); p = made[1]; p.bind(); f.glActiveTexture(0x84C0); f.glBindTexture(0x0DE1, A.texture()); p.setUniformValue1i("A", 0); p.setUniformValue("SIZE", size); f.glDrawArrays(4, 0, 3)
        B.toImage().convertToFormat(QtGui.QImage.Format.Format_RGB32).save(os.path.join(out, "%04d.png" % n))


if __name__ == "__main__":
    main()
