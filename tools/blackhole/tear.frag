// SPDX-License-Identifier: GPL-3.0-or-later
// A black hole swallows a whole planet. Light rays are followed step by step on their bent way (Schwarzschild, radius of the hole = 1). The matter of the
// planet comes from the simulation in tear.c: a grid with how much there is, where on the planet it came from and how torn it is. Own code and own art.
#version 330 core
uniform vec2 SIZE; uniform vec2 JIT; uniform float T, GAIN, FLARE, JET; uniform sampler3D MA, MB, MC; uniform vec3 LO, HI;
out vec4 OUT;
const float PI = 3.14159265;

float h1(vec3 p) { p = fract(p * 0.3183099 + vec3(.1, .2, .3)); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
vec3 h3(vec3 p) { return fract(sin(vec3(dot(p, vec3(127.1, 311.7, 74.7)), dot(p, vec3(269.5, 183.3, 246.1)), dot(p, vec3(113.5, 271.9, 124.6)))) * 43758.5453); }
float ns(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(h1(i), h1(i + vec3(1,0,0)), f.x), mix(h1(i + vec3(0,1,0)), h1(i + vec3(1,1,0)), f.x), f.y), mix(mix(h1(i + vec3(0,0,1)), h1(i + vec3(1,0,1)), f.x), mix(h1(i + vec3(0,1,1)), h1(i + vec3(1,1,1)), f.x), f.y), f.z); }
float fbm(vec3 p, int n) { float a = .5, s = 0., t = 0.; for (int i = 0; i < n; i++) { s += a * ns(p); t += a; p = p * 2.03 + 17.1; a *= .5; } return s / t; }
vec3 heat(float t) { t = clamp(t, 0., 1.6); return vec3(2.6, .78, .13) * pow(t, 1.15) + vec3(.6, 1.6, 1.25) * pow(max(t - .32, 0.), 1.9) + vec3(.2, .7, 2.2) * pow(max(t - .72, 0.), 2.0); }

vec2 plates(vec3 u) {                            // a number for the piece of crust, and how far the next crack is
  vec3 q = u * 2.7 + .35 * (vec3(ns(u * 4.), ns(u * 4. + 9.), ns(u * 4. + 21.)) - .5), i = floor(q); float a = 9., b = 9., id = 0.;
  for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) for (int z = -1; z <= 1; z++) { vec3 c = i + vec3(x, y, z); float d = length(c + .15 + .7 * h3(c) - q); if (d < a) { b = a; a = d; id = h1(c + 3.7); } else b = min(b, d); }
  return vec2(id, b - a); }
vec3 planet_colour(vec3 p, vec3 n, vec3 u, float strain, float crack, float open, vec3 V) {
  float land = fbm(u * 2.1 + 5.3, 6), fine = fbm(u * 15., 4), c = smoothstep(.50, .53, land);
  vec3 sea = mix(vec3(.006, .032, .085), vec3(.015, .13, .19), smoothstep(.40, .52, land)), soil = mix(vec3(.05, .12, .035), vec3(.30, .20, .10), smoothstep(.55, .68, land + .2 * (fine - .5)));
  vec3 a = mix(sea, soil * (.5 + fine), c); a = mix(a, vec3(.75, .84, .92), smoothstep(.80, .90, abs(u.y) + .12 * (fine - .5)));
  float cl = smoothstep(.50, .72, fbm(vec3(u.x * 2.4, u.y * 5.2, u.z * 2.4) + vec3(8. + .5 * fbm(u * 3., 3), 3., 1.), 6)); a = mix(a, vec3(.86, .90, .95), cl * .9 * (1. - .85 * strain)); a = mix(a, vec3(.055, .038, .034) * (.4 + 1.3 * fine), smoothstep(.10, .75, strain));
  vec3 L = normalize(-p), w = vec3(1., .66, .36) * 3.1, S = normalize(vec3(-.55, .62, .60)); float d = max(dot(n, L), 0.), s = max(dot(n, S), 0.);
  vec3 col = a * (w * d + vec3(.42, .72, 1.25) * .85 * s + .012); float spec = pow(max(dot(reflect(-L, n), V), 0.), 40.) * (1. - c) * (1. - cl) * (1. - strain); col += w * spec * .35;
  float rim = pow(1. - max(dot(u, V), 0.), 3.2); col += vec3(.10, .38, 1.05) * rim * (1. - strain) * (.35 + 1.3 * s + d);
  float g = fbm(u * 7. + 3., 4), glow = max(crack * smoothstep(.02, .62, strain) * (.55 + .5 * strain), open * (.72 + .5 * g)); glow *= .84 + .16 * sin(2. * PI * (T * 2. + 2.3 * ns(u * 3.))); return col * (1. - .8 * min(glow, 1.)) + heat(glow * (.55 + .75 * g)) * 1.9; }


// ---- the planet's matter
vec3 tc(vec3 p) { return (p - LO) / (HI - LO); }
bool near_matter(vec3 p) { vec3 q = tc(p); return all(greaterThan(q, vec3(0))) && all(lessThan(q, vec3(1))) && texture(MC, q).r > 0.; }
float dens(vec3 p) { return texture(MA, tc(p)).a; }
vec4 matter(vec3 p, vec3 v, vec3 way) {          // light and how much it hides, for each unit of the way
  vec4 a = texture(MA, tc(p)); float tb = texture(MB, tc(p)).r, an = atan(p.z, p.x) + T * 18.85; vec3 w = vec3(cos(an) * 3.4, p.y * 1.3 + length(p) * 1.1, sin(an) * 3.4), q = p + (vec3(fbm(w, 4), fbm(w + 7.3, 4), fbm(w + 15.1, 4)) - .5) * vec3(1.1, .85, 1.1);
  vec4 a2 = texture(MA, tc(q)); float tb2 = texture(MB, tc(q)).r, rag = a.a + a2.a > .003 ? smoothstep(.45, .97, (tb + tb2) / (a.a + a2.a)) : 0.; a = mix(a, a2, rag); tb = mix(tb, tb2, rag);      // torn matter has ragged edges
  if (a.a < .003) return vec4(0); vec3 u0 = a.xyz / a.a; float torn = clamp(tb / a.a, 0., 1.), l = length(u0), r = length(p), n1 = fbm(u0 * 7. + 3., 4);
  float loose = smoothstep(.45, .97, torn), ang = atan(p.z, p.x), turn = T * 6.2831853 * 3.; vec3 along = vec3(cos(ang + turn) * 1.6, sin(ang + turn) * 1.6, 0.);      // strands: long along the way, fine across it
  float s1 = fbm(vec3(r * 3.1, p.y * 4.2, 0.) + along + .8 * n1, 5), s2 = fbm(vec3(r * 9., p.y * 11., 5.) + along * 2.4 + 1.2 * n1, 4), str = clamp((.62 * s1 + .38 * s2 - .30) * 3.2, 0., 1.6);
  float rho = a.a * mix(1., .03 + 1.55 * str * str * str, loose), solid = smoothstep(.20, .42, rho) * (1. - .93 * loose), cool = .30 + .70 * clamp(pow(3.4 / max(r, 2.), 1.5), 0., 1.2); vec4 o = vec4(0);
  if (solid > 0.) { vec2 e = vec2(.13, 0.); vec3 n = -vec3(dens(p + e.xyy) - dens(p - e.xyy), dens(p + e.yxy) - dens(p - e.yxy), dens(p + e.yyx) - dens(p - e.yyx)); n = n / max(length(n), 1e-4); vec3 u = u0 / max(l, 1e-4); float st = clamp(torn * 1.5, 0., 1.);
    vec2 k = plates(u), k2 = plates(u.yzx * 2.3 + 4.); float crack = max(1. - smoothstep(0., .02 + .24 * st, k.y), (1. - smoothstep(0., .01 + .20 * st, k2.y)) * smoothstep(.25, .7, st) * .85) * smoothstep(.04, .22, st);
    float open = (1. - smoothstep(.70, .86, l + .10 * (n1 - .5))) * smoothstep(.02, .15, st); open = max(open * (.55 + .6 * n1), .75 * smoothstep(.5, 1., torn) * smoothstep(.34, .64, n1 + .25 * (1. - l)));
    vec3 c = planet_colour(p, n, u, smoothstep(.0, .8, st), crack, open, -way); o.rgb += c * solid * 30. * mix(1., .55, st); o.a += solid * 30.; }
  vec3 t = normalize(vec3(p.z, 0., -p.x)); float be = .58 / sqrt(max(r - .9, .4)) * 1.15, dop = sqrt(max(1. - be * be, .1)) / (1. + be * dot(t, way)) * sqrt(max(1. - 1. / r, .02)), g = (1. - solid) * rho, gl = smoothstep(.05, .35, torn);
  float hot = (.10 + .56 * cool) * (.30 + 1.0 * str) * mix(1., dop, .75), ash = smoothstep(.56, .70, ns(u0 * 13. + 5.)) * (1. - smoothstep(.75, 1.1, cool));      // ash: pieces of crust that stay dark
  o.rgb += heat(hot) * pow(dop, 1.4) * g * (.5 + 1.5 * str * str) * (1.0 + 4.4 * cool) * gl * (1. - .92 * ash); o.a += g * (2.5 + 8. * ash + 6. * (1. - gl)); return o; }

// ---- the disk that is always there, brighter when it is fed; the jets
float gas(vec3 p, float r, float turn) {         // the gas goes round faster inside; two copies half a loop apart fade into each other
  float a = atan(p.z, p.x), v = 0.;
  for (int k = 0; k < 2; k++) { float ph = fract(T * turn + .5 * float(k)), w = 1. - abs(2. * ph - 1.), b = a + 5.2 * (ph - .5) * pow(r, -1.5) * 3.2 + float(k) * 2.; vec3 q = vec3(cos(b) * r, p.y * 5., sin(b) * r);
    float n = fbm(vec3(r * 3.4 + float(k) * 9., cos(b) * 1.5, sin(b) * 1.5) + .55 * fbm(q * .9, 3), 6), m = fbm(vec3(r * 15., cos(b) * 4.2, sin(b) * 4.2) + 31., 5); v += w * (n * .72 + m * .28); }
  return v; }
vec4 medium(vec3 p, vec3 v) {
  float r = length(p.xz), y = abs(p.y); vec4 o = vec4(0);
  if (r > 2.2 && r < 9.5 && y < .06 + .05 * r) { float th = .018 + .024 * r, n = gas(p, r, 1.), d = exp(-y * y / (th * th)) * smoothstep(2.35, 3.1, r) * smoothstep(mix(6.8, 9.4, FLARE), 3.6, r); d *= pow(clamp((n - .33) * 3.3, 0., 1.7), 2.5);
    vec3 t = normalize(vec3(p.z, 0., -p.x)); float be = .58 / sqrt(max(r - .9, .4)) * 1.35, dop = sqrt(max(1. - be * be, .1)) / (1. + be * dot(t, v)); float shift = dop * sqrt(max(1. - 1. / r, .02));
    float tmp = pow(3.0 / r, .85) * (.74 + .34 * FLARE) * shift; o.rgb += heat(tmp * (.62 + .62 * n)) * d * pow(shift, 2.3) * (1.25 + 1.5 * FLARE); o.a += d * 1.5; }
  if (JET > .01 && r < 2.2 && y > 1.1 && y < 13.) { float w = .12 + .05 * y, d = exp(-r * r / (w * w)) * smoothstep(1.1, 1.9, y) * exp(-.22 * y), a = atan(p.z, p.x), n = fbm(vec3(cos(a), sin(a), 0.) * r / w * 1.4 + vec3(0, 0, y * .9 - T * 40.), 4); o.rgb += vec3(.30, .62, 1.5) * d * JET * (.10 + 3.8 * n * n) * 1.05; o.a += d * .1 * JET; }
  return o; }

vec3 sky(vec3 d) {
  vec3 c = vec3(0); for (float k = 0.; k < 3.; k++) { float z = 46. + 58. * k; vec3 q = d * z, i = floor(q), h = h3(i + k * 31.); if (h.x > .9905 - .001 * k) { float l = length(q - i - .5 - .3 * (h - .5)); float b = pow(h.y, 5.) * 5. + .22; c += b * mix(vec3(1., .72, .48), vec3(.55, .75, 1.25), h.z) * exp(-l * l * 42.); } }
  float n = fbm(d * 2.6 + 4., 6), m = fbm(d * 5.5 + 14., 5); c += vec3(.020, .012, .034) * pow(clamp(n * 1.9 - .55, 0., 1.), 2.) * (.4 + m) + vec3(.030, .010, .008) * pow(clamp(m * 1.9 - .62, 0., 1.), 2.); return c; }

void main() {
  vec2 q = (gl_FragCoord.xy + JIT - .5 * SIZE) / SIZE.x;
  vec3 cam = vec3(-1.6, 4.9, 27.5), at = vec3(-4.35, .15, 0.), f = normalize(at - cam), x = normalize(cross(f, vec3(.115, 1., 0.))), y = cross(x, f); vec3 v = normalize(f * 1.02 + x * q.x * 1.0 + y * q.y), p = cam;
  vec3 h = cross(p, v); float h2 = dot(h, h), through = 1.; vec3 c = vec3(0); bool fell = false;
  float dither = h1(vec3(gl_FragCoord.xy + 17. * JIT, 3.));
  for (int i = 0; i < 900; i++) {
    float r2 = dot(p, p), r = sqrt(r2); if (r < 1.02) { fell = true; break; } if (r > 32. && dot(p, v) > 0.) break;
    float st = clamp(.075 * r, .03, .55), rr = length(p.xz); if (rr < 10. && r > 1.6) { float dy = abs(p.y); st = min(st, max(.028 + .010 * rr * .5, (dy - .06 - .05 * rr) * .55)); } if (JET > .01 && rr < 3.) st = min(st, .16);
    vec3 way = normalize(v); vec4 m = medium(p, v); if (near_matter(p)) { st = min(st, .05); vec4 k = matter(p, v, way); m.rgb = m.rgb * 1.35 + k.rgb; m.a = m.a * 1.5 + k.a; float a = 1. - exp(-m.a * st); c += through * m.rgb * (m.a > 1e-4 ? a / m.a : st); through *= 1. - a; }
    else if (m.a > 0.) { float a = 1. - exp(-m.a * st * 1.5); c += through * m.rgb * st * 1.35; through *= 1. - a; } if (through < .01) break;
    vec3 acc = -1.5 * h2 * p / (r2 * r2 * r); if (i == 0) p += v * st * dither; v += acc * st; p += v * st; }
  if (!fell) c += through * sky(normalize(v));
  OUT = vec4(max(c, 0.) * GAIN, GAIN);
}
