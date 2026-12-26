// SPDX-License-Identifier: GPL-3.0-or-later
// A black hole eating a planet. Light rays are followed step by step on their bent way (Schwarzschild, radius of the hole = 1), so the disk, the
// planet and the stars are all seen as the hole bends them. Everything repeats when T goes from 0 to 1. Own code and own art.
#version 330 core
uniform vec2 SIZE; uniform vec2 JIT; uniform float T; uniform float GAIN; uniform int PARTS;     // PARTS: 1 planet and what falls, 2 without the big rocks
out vec4 OUT;
const float PI = 3.14159265;
const vec3 PC = vec3(-8.7, 0.15, 5.67);            // the planet
const float PR = 2.6;
const float ROCKS = 26.0, MOVE = 6.0;             // rocks along the way, and how many places they move in one loop

float h1(vec3 p) { p = fract(p * 0.3183099 + vec3(.1, .2, .3)); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
vec3 h3(vec3 p) { return fract(sin(vec3(dot(p, vec3(127.1, 311.7, 74.7)), dot(p, vec3(269.5, 183.3, 246.1)), dot(p, vec3(113.5, 271.9, 124.6)))) * 43758.5453); }
float ns(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(h1(i), h1(i + vec3(1,0,0)), f.x), mix(h1(i + vec3(0,1,0)), h1(i + vec3(1,1,0)), f.x), f.y), mix(mix(h1(i + vec3(0,0,1)), h1(i + vec3(1,0,1)), f.x), mix(h1(i + vec3(0,1,1)), h1(i + vec3(1,1,1)), f.x), f.y), f.z); }
float fbm(vec3 p, int n) { float a = .5, s = 0., t = 0.; for (int i = 0; i < n; i++) { s += a * ns(p); t += a; p = p * 2.03 + 17.1; a *= .5; } return s / t; }
vec3 heat(float t) { t = clamp(t, 0., 1.6); return vec3(2.6, .78, .13) * pow(t, 1.15) + vec3(.6, 1.6, 1.25) * pow(max(t - .32, 0.), 1.9) + vec3(.2, .7, 2.2) * pow(max(t - .72, 0.), 2.0); }

// ---- the way down: from the planet's near side round the hole into the disk; s 0 .. 1
const float PHI0 = 2.5445;                       // atan(PC.z, PC.x)
float way_r(float s) { return mix(7.75, 2.5, pow(s, .72)); }
float way_a(float s) { return PHI0 - .02 - 3.9 * pow(s, 1.35); }
float way_y(float s) { return .15 * (1. - s) * (1. - s); }
vec3 way(float s) { float r = way_r(s), a = way_a(s); return vec3(r * cos(a), way_y(s), r * sin(a)); }
float way_s(vec3 p) { float a = atan(p.z, p.x), d = PHI0 - .02 - a; if (d < -1.2) d += 2. * PI; return pow(clamp(d / 3.9, 0., 1.), 1. / 1.35); }

// ---- planet
vec2 plates(vec3 u) {                            // a number for the piece of crust, and how far the next crack is
  vec3 q = u * 2.7 + .35 * (vec3(ns(u * 4.), ns(u * 4. + 9.), ns(u * 4. + 21.)) - .5), i = floor(q); float a = 9., b = 9., id = 0.;
  for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) for (int z = -1; z <= 1; z++) { vec3 c = i + vec3(x, y, z); float d = length(c + .15 + .7 * h3(c) - q); if (d < a) { b = a; a = d; id = h1(c + 3.7); } else b = min(b, d); }
  return vec2(id, b - a); }
const vec3 TO = vec3(.838, .0, -.546);            // from the planet to the hole
float planet(vec3 p, out vec3 u, out float strain, out float crack, out float open) {
  p -= PC; float m = length(p); u = p / max(m, 1e-4); float c = dot(u, TO); strain = smoothstep(-.25, .95, c); open = 0.; crack = 0.;
  if (m > PR * 1.75) return m - PR * 1.6;
  float R = PR * (1. + .34 * pow(max(c, 0.), 4.)); vec2 k = plates(u), k2 = plates(u.yzx * 2.3 + 4.); crack = max(1. - smoothstep(0., .03 + .24 * strain * strain, k.y), (1. - smoothstep(0., .02 + .20 * strain * strain, k2.y)) * smoothstep(.35, .8, strain) * .8) * smoothstep(.0, .22, strain);
  open = smoothstep(.74, .93, c + .16 * (ns(u * 5.) - .5));
  R += PR * (.20 * strain * strain * strain * (.65 * k.x + .35 * k2.x - .3)) - PR * .13 * strain * strain * crack - PR * .26 * open + PR * .016 * (fbm(u * 6., 4) - .5) * (1. + 3. * strain);
  return (m - R) * .55; }
vec3 planet_colour(vec3 p, vec3 n, vec3 u, float strain, float crack, float open, vec3 V) {
  float land = fbm(u * 2.1 + 5.3, 6), fine = fbm(u * 15., 4), c = smoothstep(.50, .53, land);
  vec3 sea = mix(vec3(.006, .032, .085), vec3(.015, .13, .19), smoothstep(.40, .52, land)), soil = mix(vec3(.05, .12, .035), vec3(.30, .20, .10), smoothstep(.55, .68, land + .2 * (fine - .5)));
  vec3 a = mix(sea, soil * (.5 + fine), c); a = mix(a, vec3(.75, .84, .92), smoothstep(.80, .90, abs(u.y) + .12 * (fine - .5)));
  float cl = smoothstep(.50, .72, fbm(vec3(u.x * 2.4, u.y * 5.2, u.z * 2.4) + vec3(8. + .5 * fbm(u * 3., 3), 3., 1.), 6)); a = mix(a, vec3(.86, .90, .95), cl * .9 * (1. - strain)); a = mix(a, vec3(.055, .038, .034) * (.4 + 1.3 * fine), smoothstep(.10, .75, strain));
  vec3 L = normalize(-p), w = vec3(1., .66, .36) * 3.1, S = normalize(vec3(-.55, .62, .60)); float d = max(dot(n, L), 0.), s = max(dot(n, S), 0.);
  vec3 col = a * (w * d + vec3(.42, .72, 1.25) * .85 * s + .012); float spec = pow(max(dot(reflect(-L, n), V), 0.), 40.) * (1. - c) * (1. - cl) * (1. - strain); col += w * spec * .35;
  float rim = pow(1. - max(dot(u, V), 0.), 3.2); col += vec3(.10, .38, 1.05) * rim * (1. - strain) * (.35 + 1.3 * s + d);
  float g = fbm(u * 7. + 3., 4), glow = max(crack * smoothstep(.02, .62, strain) * (.55 + .5 * strain), open * (.72 + .5 * g)); glow *= .84 + .16 * sin(2. * PI * (T * 2. + 2.3 * ns(u * 3.))); return col * (1. - .8 * min(glow, 1.)) + heat(glow * (.55 + .75 * g)) * 1.9; }

// ---- rocks on the way
float rocks(vec3 p, out vec3 q, out float hot, out float kind) {
  float s = way_s(p), best = 9.; q = vec3(0); hot = 0.; kind = 0.; float base = floor(s * ROCKS - fract(T) * MOVE);
  if (length(p.xz) > 9.2) return length(p.xz) - 8.9;
  for (float k = -2.; k <= 2.; k++) { float i = base + k, u = (i + .5 + fract(T) * MOVE) / ROCKS; if (u < .012 || u > .97) continue;
    float id = mod(i, MOVE); for (float j = 0.; j < 4.; j++) { vec3 r = h3(vec3(id, j * 7. + 2., 5.)), r2 = h3(vec3(id, j * 5. + 1., 11.)); float g = 1. - u; vec3 c = way(clamp(u + (r.x - .5) * .05, 0., 1.)) + (r2 - .5) * vec3(1.1, 1.5, 1.1) * (.25 + .9 * g);
      float z = mix(.06, j < 1. ? .56 : (j < 2. ? .30 : .15), pow(r.y, 1.2)) * (.22 + .85 * pow(g, .8)) * smoothstep(.0, .06, u); vec3 d = p - c; float l = length(d); if (l > z * 2.2 + .25) { best = min(best, l - z * 1.5); continue; }
      float a = 2. * PI * (T * (1. + floor(r.z * 2.99)) + r2.x) + u * 9.; mat2 m = mat2(cos(a), sin(a), -sin(a), cos(a)); d.xz = m * d.xz; d.xy = mat2(.8, .6, -.6, .8) * d.xy; vec3 e = d / z + r * 9.;
      vec3 b = abs(d) / vec3(1., .78, .88); float f = max(max(b.x, b.y), b.z) * .62 + length(d) * .62 - z * (.86 + .55 * (fbm(e * 1.5, 3) - .5)); f *= .62; if (f < best) { best = f; q = e; hot = smoothstep(.05, .85, u); kind = r.z; } } }
  return best; }

// ---- the disk and the torn-off gas: (light, how much it hides)
float gas(vec3 p, float r, float turn) {         // the gas goes round faster inside; two copies half a loop apart fade into each other
  float a = atan(p.z, p.x), v = 0.;
  for (int k = 0; k < 2; k++) { float ph = fract(T * turn + .5 * float(k)), w = 1. - abs(2. * ph - 1.), b = a + 5.2 * (ph - .5) * pow(r, -1.5) * 3.2 + float(k) * 2.; vec3 q = vec3(cos(b) * r, p.y * 5., sin(b) * r);
    float n = fbm(vec3(r * 3.4 + float(k) * 9., cos(b) * 1.5, sin(b) * 1.5) + .55 * fbm(q * .9, 3), 6), m = fbm(vec3(r * 15., cos(b) * 4.2, sin(b) * 4.2) + 31., 5); v += w * (n * .72 + m * .28); }
  return v; }
vec4 medium(vec3 p, vec3 v) {
  float r = length(p.xz), y = abs(p.y); vec4 o = vec4(0);
  if (r > 2.2 && r < 12.5 && y < .06 + .05 * r) { float th = .018 + .024 * r, n = gas(p, r, 1.), d = exp(-y * y / (th * th)) * smoothstep(2.35, 3.1, r) * smoothstep(12.2, 6.0, r); d *= pow(clamp((n - .33) * 3.3, 0., 1.7), 2.5);
    vec3 t = normalize(vec3(p.z, 0., -p.x)); float be = .58 / sqrt(max(r - .9, .4)) * 1.35, dop = sqrt(max(1. - be * be, .1)) / (1. + be * dot(t, v)); float shift = dop * sqrt(max(1. - 1. / r, .02));
    float tmp = pow(3.0 / r, .85) * .86 * shift; o.rgb += heat(tmp * (.62 + .62 * n)) * d * pow(shift, 2.3) * 2.1; o.a += d * 1.5; }
  if (PARTS > 0) { float s = way_s(p); if (s > 0.001 && s < .985) { vec3 c = way(s); float w = mix(.95, .30, pow(s, .6)) * smoothstep(-.03, .05, s), l = length(vec2(length(p.xz) - length(c.xz), (p.y - c.y) * 1.25)); if (l < w * 1.6) {
      float f = fbm(vec3(s * 30. - T * 12., (p.y - c.y) * 3.2 / w, (r - way_r(s)) * 3.2 / w) + vec3(0, 3, 7), 5), g = fbm(vec3(s * 30. - T * 12. - 30. * 0., (p.y - c.y) * 3.2 / w, (r - way_r(s)) * 3.2 / w) + vec3(12, 3, 7), 5); f = mix(f, g, fract(T));
      float d = exp(-2.6 * l * l / (w * w)) * pow(clamp((f - .33) * 2.6, 0., 1.5), 1.6) * smoothstep(.985, .8, s); o.rgb += heat(.34 + .52 * s + .30 * (f - .4)) * d * 2.6; o.a += d * 1.9; } } }
  return o; }

vec3 sky(vec3 d) {
  vec3 c = vec3(0); for (float k = 0.; k < 3.; k++) { float z = 46. + 58. * k; vec3 q = d * z, i = floor(q), h = h3(i + k * 31.); if (h.x > .9905 - .001 * k) { float l = length(q - i - .5 - .3 * (h - .5)); float b = pow(h.y, 5.) * 5. + .22; c += b * mix(vec3(1., .72, .48), vec3(.55, .75, 1.25), h.z) * exp(-l * l * 42.); } }
  float n = fbm(d * 2.6 + 4., 6), m = fbm(d * 5.5 + 14., 5); c += vec3(.020, .012, .034) * pow(clamp(n * 1.9 - .55, 0., 1.), 2.) * (.4 + m) + vec3(.030, .010, .008) * pow(clamp(m * 1.9 - .62, 0., 1.), 2.); return c; }

void main() {
  vec2 q = (gl_FragCoord.xy + JIT - .5 * SIZE) / SIZE.x;
  vec3 cam = vec3(-1.6, 4.9, 27.5), at = vec3(-4.35, .15, 0.), f = normalize(at - cam), x = normalize(cross(f, vec3(.115, 1., 0.))), y = cross(x, f); vec3 v = normalize(f * 1.02 + x * q.x * 1.0 + y * q.y), p = cam;
  vec3 h = cross(p, v); float h2 = dot(h, h), through = 1.; vec3 c = vec3(0); bool fell = false, hit = false;
  float dither = h1(vec3(gl_FragCoord.xy, 3.));
  for (int i = 0; i < 620; i++) {
    float r2 = dot(p, p), r = sqrt(r2); if (r < 1.02) { fell = true; break; } if (r > 32. && dot(p, v) > 0.) break;
    float st = clamp(.075 * r, .03, 1.2), rr = length(p.xz); if (rr < 13. && r > 1.6) { float dy = abs(p.y); st = min(st, max(.028 + .010 * rr * .5, (dy - .06 - .05 * rr) * .55)); }
    if (PARTS > 0) { vec3 u; float a, b, o; float d = planet(p, u, a, b, o); if (d < .0035) {
        vec2 e = vec2(.012, 0.); vec3 t; float A, B, O; vec3 n = normalize(vec3(planet(p + e.xyy, t, A, B, O), planet(p + e.yxy, t, A, B, O), planet(p + e.yyx, t, A, B, O)) - d); c += through * planet_colour(p, n, u, a, b, o, -normalize(v)); hit = true; break; } st = min(st, max(d, .004));
      if (PARTS == 1) { vec3 z; float g, k; float w = rocks(p, z, g, k); if (w < .004) { vec2 e = vec2(.012, 0.); vec3 t; float G, K; vec3 n = normalize(vec3(rocks(p + e.xyy, t, G, K), rocks(p + e.yxy, t, G, K), rocks(p + e.yyx, t, G, K)) - w); vec3 L = normalize(-p);
          float t1 = fbm(z * 2.2, 4), cr = 1. - smoothstep(.0, .055 + .05 * g, abs(t1 - .5)); vec3 col = mix(vec3(.17, .115, .085), vec3(.075, .06, .06), t1) * (vec3(1., .66, .36) * 3.4 * max(dot(n, L), 0.) + vec3(.42, .72, 1.25) * .55 * max(dot(n, normalize(vec3(-.55, .62, .6))), 0.) + .02);
          col += heat(cr * (.42 + .55 * g) + .32 * g * g) * 1.25; c += through * col; hit = true; break; } st = min(st, max(w, .005)); } }
    vec4 m = medium(p, v); if (m.a > 0.) { float a = 1. - exp(-m.a * st * 1.5); c += through * m.rgb * st * 1.35; through *= 1. - a; if (through < .01) break; }
    vec3 acc = -1.5 * h2 * p / (r2 * r2 * r); if (i == 0) p += v * st * dither; v += acc * st; p += v * st; }
  if (!fell && !hit) c += through * sky(normalize(v));
  OUT = vec4(max(c, 0.) * GAIN, GAIN);
}
