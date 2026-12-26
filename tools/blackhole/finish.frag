// SPDX-License-Identifier: GPL-3.0-or-later
#version 330 core
uniform sampler2D A; uniform vec2 SIZE; out vec4 OUT;
vec3 at(vec2 p) { return texture(A, p / SIZE).rgb; }
void main() { vec2 p = gl_FragCoord.xy; vec3 c = at(p), g = vec3(0); float w = 0.;       // the glow of bright places, small, middle and wide
  for (int i = 0; i < 96; i++) { float k = float(i) + .5, r = pow(k / 96., 1.6) * SIZE.x * .085, a = k * 2.39996; vec2 q = clamp(p + r * vec2(cos(a), sin(a)), vec2(1), SIZE - 1.); float e = exp(-r / (SIZE.x * .022)); g += e * min(at(q), 7.); w += e; }
  c = c + .20 * g / w; c *= .92; c = clamp((c * (2.51 * c + .03)) / (c * (2.43 * c + .59) + .14), 0., 1.); OUT = vec4(pow(c, vec3(1. / 2.2)), 1.); }
