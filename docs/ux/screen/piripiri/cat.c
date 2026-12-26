// SPDX-License-Identifier: GPL-3.0-or-later
// Piri Piri, a cat in 3D drawn like a picture of a 16-bit game: round shapes that melt into each other, flat painted tones, a dark line of one pixel.
//   gcc -O2 -fopenmp cat.c -lm -o cat ;  cat SCENE TIME OUT.raw        320 x 172, RGB, 4 bytes a pixel (the last one: which part, 0 = nothing)
// SCENE: nap (on its side, seen from above), box, loaf, face. TIME in seconds: it breathes, blinks and flicks an ear.
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define W 320
#define H 172
typedef struct { double x, y, z; } V;
static V v(double x, double y, double z) { return (V){x, y, z}; }
static V add(V a, V b) { return v(a.x + b.x, a.y + b.y, a.z + b.z); }
static V sub(V a, V b) { return v(a.x - b.x, a.y - b.y, a.z - b.z); }
static V mul(V a, double k) { return v(a.x * k, a.y * k, a.z * k); }
static double dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V cross(V a, V b) { return v(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static double len(V a) { return sqrt(dot(a, a)); }
static V norm(V a) { double l = len(a); return mul(a, 1 / (l > 1e-9 ? l : 1)); }
static double clampd(double a, double lo, double hi) { return a < lo ? lo : a > hi ? hi : a; }

typedef struct { V o, x, y, z; double k; } F; // a frame: where, its axes, how large
static F world(void) { return (F){{0, 0, 0}, {1, 0, 0}, {0, 1, 0}, {0, 0, 1}, 1}; }
static V to(const F *f, V p) { return add(f->o, mul(add(add(mul(f->x, p.x), mul(f->y, p.y)), mul(f->z, p.z)), f->k)); }
static V from(const F *f, V p) { p = mul(sub(p, f->o), 1 / f->k); return v(dot(p, f->x), dot(p, f->y), dot(p, f->z)); }
static F frame(V o, V up, V forward, double k) { F f; f.o = o; f.y = norm(up); f.x = norm(cross(f.y, forward)); f.z = cross(f.x, f.y); f.k = k; return f; }
static F turned(F f, double yaw, double pitch, double roll) { // about its own axes
    V x = f.x, y = f.y, z = f.z, t;
    t = add(mul(x, cos(yaw)), mul(z, -sin(yaw))); z = add(mul(x, sin(yaw)), mul(z, cos(yaw))); x = t;
    t = add(mul(y, cos(pitch)), mul(z, sin(pitch))); z = add(mul(y, -sin(pitch)), mul(z, cos(pitch))); y = t;
    t = add(mul(x, cos(roll)), mul(y, sin(roll))); y = add(mul(x, -sin(roll)), mul(y, cos(roll))); x = t;
    f.x = x; f.y = y; f.z = z; return f;
}

enum { G_NONE, G_BODY, G_HEAD, G_ARM1, G_ARM2, G_LEG1, G_LEG2, G_TAIL, G_EAR1, G_EAR2, G_BOX, G_NOSE, G_MANY };
enum { M_WHITE, M_ORANGE, M_PINK, M_CARD, M_INK, M_STRIPE, M_BELLY };
typedef struct { int type, group; F f; V a, b; double r1, r2, melt; } P; // 0 egg (b: its radii), 1 a cone with round ends, 2 a plank (b: half its size, r1: round edge)
typedef struct { unsigned groups; F f; V c, r; int mat; double rough; } D; // paint: everything inside an egg
static P ps[96]; static int np;
static D ds[64]; static int nd;
static double soft[G_MANY];
static F head; static double blink, eyes_open, mouth, gaze_x, gaze_y, flick2; static int look; static double ear_k[2] = {1, 1}, eye_w = .215;
static void egg(int g, F f, V c, V r) { ps[np++] = (P){0, g, f, c, r, 0, 0}; }
static void cone(int g, F f, V a, V b, double r1, double r2) { ps[np++] = (P){1, g, f, a, b, r1, r2}; }
static void plank(int g, F f, V c, V half, double r) { ps[np++] = (P){2, g, f, c, half, r, 0}; }
static void paint(unsigned groups, F f, V c, V r, int mat, double rough) { ds[nd++] = (D){groups, f, c, r, mat, rough}; }

// A paw: z towards the toes, y the back of it, the pads below. Four toes, the two in the middle reach further; f.k is half its width.
static struct { int g; F f; } paws[8]; static int npaw;
static const double TOE[4][3] = {{-.68, .40, .30}, {-.235, .72, .29}, {.235, .72, .29}, {.68, .40, .30}}; // to the side, forward, half its width
#ifndef PAW
#define PAW .76      // how large
#define TOES .34     // how much the toes melt into each other
#define LINE 0xdfbca6 // between them
#define SHORT .20    // how much shorter those lines are
#endif
static void paw(int g, F f, int pads) {
    f.o = sub(f.o, mul(f.y, (1 - PAW) * .62 * f.k)); f.k *= PAW; // the sole stays where it was
    egg(g, f, v(0, 0, -.12), v(.90, .62, .92)); ps[np - 1].melt = .30 * f.k;
    for (int i = 0; i < 4; i++) { egg(g, f, v(TOE[i][0], -.10, TOE[i][1]), v(TOE[i][2], .44, .46)); ps[np - 1].melt = TOES * f.k; }
    paws[npaw].g = g; paws[npaw++].f = f;
    if (!pads) return;
    unsigned m = 1u << g;
    for (int i = 0; i < 4; i++) paint(m, f, v(TOE[i][0] * 1.02, -.50, TOE[i][1] + .10), v(.19, .34, .27), M_PINK, 0);
    paint(m, f, v(0, -.62, .02), v(.32, .40, .30), M_PINK, 0); // the large pad: one lobe in front, two behind
    paint(m, f, v(-.25, -.60, -.20), v(.24, .40, .23), M_PINK, 0); paint(m, f, v(.25, -.60, -.20), v(.24, .40, .23), M_PINK, 0);
}
static struct { int g; V a, b; } marks[16]; static int nmark; // short faint lines, seen from above
static int marked(int g, V p, double pixel) {
    p.z = 0;
    for (int i = 0; i < nmark; i++) if (marks[i].g == g) { V ab = sub(marks[i].b, marks[i].a); double t = clampd(dot(sub(p, marks[i].a), ab) / dot(ab, ab), 0, 1); if (len(sub(p, add(marks[i].a, mul(ab, t)))) < .52 * pixel) return 1; }
    return 0;
}
static int between_toes(int g, V p, double pixel) {
    for (int i = 0; i < npaw; i++) if (paws[i].g == g) {
        V q = from(&paws[i].f, p); double w = .55 * pixel / paws[i].f.k;
        if (q.y < -.42 || q.y > .36 || q.z > 1.5) continue;
        if ((fabs(q.x) < w && q.z > .70 + SHORT) || (fabs(fabs(q.x) - .47) < w && q.z > .56 + SHORT)) return 1;
    }
    return 0;
}

static double prim(const P *p, V w) {
    V q = from(&p->f, w);
    if (p->type == 0) {
        V d = sub(q, p->a), e = v(d.x / p->b.x, d.y / p->b.y, d.z / p->b.z), g = v(e.x / p->b.x, e.y / p->b.y, e.z / p->b.z);
        double k0 = len(e), k1 = len(g);
        return (k1 < 1e-9 ? -p->b.x : k0 * (k0 - 1) / k1) * p->f.k;
    }
    if (p->type == 2) {
        V d = sub(q, p->a), e = v(fabs(d.x) - p->b.x + p->r1, fabs(d.y) - p->b.y + p->r1, fabs(d.z) - p->b.z + p->r1);
        return (len(v(fmax(e.x, 0), fmax(e.y, 0), fmax(e.z, 0))) + fmin(fmax(e.x, fmax(e.y, e.z)), 0) - p->r1) * p->f.k;
    }
    V ab = sub(p->b, p->a), aq = sub(q, p->a);
    double t = clampd(dot(aq, ab) / dot(ab, ab), 0, 1);
    return (len(sub(aq, mul(ab, t))) - (p->r1 + (p->r2 - p->r1) * t)) * p->f.k;
}
static double neck; // more than 0: the head grows out of the body, without a line between them
static double smin(double a, double b, double k) { double h = fmax(k - fabs(a - b), 0) / k; return fmin(a, b) - h * h * k * .25; }
static double noise(V p);
static double field(V w, int *which) {
    double g[G_MANY], best = 1e9;
    for (int i = 0; i < G_MANY; i++) g[i] = 1e9;
    for (int i = 0; i < np; i++) { double d = prim(&ps[i], w); int k = ps[i].group; g[k] = g[k] > 1e8 ? d : smin(g[k], d, ps[i].melt > 0 ? ps[i].melt : soft[k]); }
    if (g[G_TAIL] < .3) g[G_TAIL] += .05 * (noise(mul(w, 6.5)) - .5);
    for (int i = 1; i < G_MANY; i++) if (g[i] < best) { best = g[i]; if (which) *which = i; }
    double all = best; // ears melt into the head, limbs into the body
    all = fmin(all, smin(g[G_HEAD], fmin(g[G_EAR1], g[G_EAR2]), .10));
    if (neck > 0) all = fmin(all, smin(g[G_HEAD], g[G_BODY], neck));
    for (int i = G_ARM1; i <= G_TAIL; i++) all = fmin(all, smin(g[G_BODY], g[i], i == G_LEG1 || i == G_LEG2 ? .25 : .12));
    return all;
}
static uint32_t hash(int x, int y, int z) { uint32_t h = (uint32_t)x * 374761393u + (uint32_t)y * 668265263u + (uint32_t)z * 2147483647u; h = (h ^ h >> 13) * 1274126177u; return h ^ h >> 16; }
static double noise(V p) { // smooth, 0 to 1
    int x = (int)floor(p.x), y = (int)floor(p.y), z = (int)floor(p.z); double fx = p.x - x, fy = p.y - y, fz = p.z - z, s = 0;
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy); fz = fz * fz * (3 - 2 * fz);
    for (int i = 0; i < 8; i++) s += (hash(x + (i & 1), y + (i >> 1 & 1), z + (i >> 2)) & 1023) / 1023. * (i & 1 ? fx : 1 - fx) * (i & 2 ? fy : 1 - fy) * (i & 4 ? fz : 1 - fz);
    return s;
}
static const uint32_t TONES[7][4] = {{0xfdf3e4, 0xf5dfcb, 0xdfbca6, 0xa9807a}, {0xf2a553, 0xe48c39, 0xc46a26, 0x8c431c}, {0xf6b3ae, 0xe58f93, 0xbf6a74, 0x84414f}, {0xe9bd85, 0xd3a069, 0xb27f4c, 0x7d5534}, {0x2e0f12, 0x2e0f12, 0x2e0f12, 0x2e0f12}, {0xd37a2b, 0xb8621f, 0x964917, 0x6d3012}, {0xf6d3c3, 0xeebfae, 0xd39c90, 0xa0716f}};

// The pupil of its left eye (on the right as we see it), as the real cat has it: tall and narrow, a soft corner towards the nose, a point below that leans outwards.
#ifndef NOSE
#define NOSE .100 // how far the corner reaches
#define SLIM .080 // the round side
#endif
static int cornered(double x, double y) {
    double v = y / .185; if (fabs(v) >= 1) return 0;
    double lean = -.030 * v, round = sqrt(1 - v * v), straight = v > .12 ? (1 - v) / .88 : (1 + v) / 1.12; // to the corner in straight lines, softened by the round shape
    return x - lean < SLIM * (v < 0 ? .45 * round + .55 * (1 + v) : round) && x - lean > -NOSE * (.60 * straight + .40 * round);
}
// The face is drawn on: x to its left as we see it is -x. Returns 1 and a colour, or 0.
static int face(V q, V n, uint32_t *c) {
    if (n.z < .15) return 0;
    for (int s = -1; s <= 1; s += 2) {
        double x = (q.x - s * .43) * s, y = q.y + .06, open = eyes_open * (1 - blink); // x grows outwards
        if (open > .3) {
            double e = sqrt(x * x / (.20 * .20) + y * y / (.215 * .215 * open * open));
            if (e < 1.18) {
                double hx = q.x - s * .43 + (s > 0 ? -.115 : .07), hy = y - .09 * open, ix = q.x - s * .43 - gaze_x, iy = y - gaze_y, pu = s > 0 ? (cornered(ix, iy / open) ? 0 : 2) : sqrt(ix * ix / .0132 + iy * iy / (.030 * open * open));
                *c = e > .97 ? 0x2e0f12 : hx * hx + hy * hy < .0046 && open > .7 ? 0xffffff : pu < 1 ? 0x1f0f12 : y > .05 ? 0xb98a24 : e > .70 && y < -.03 ? 0xf6df7a : 0xe2b83c;
                return 1;
            }
        } else { // asleep: a small arc, lower in the middle
            double m = clampd(mouth * 1.4 - .3, 0, 1), arc = (-.03 + (look ? -1 : 1) * .55 * x * x + .10 * x) * (1 - m) + (.05 - 1.5 * x * x + .12 * x) * m; // a yawn squeezes them shut
            if (fabs(x) < eye_w && fabs(y - arc) < .042) { *c = 0x2e0f12; return 1; }
        }
    }
    if (mouth > .06) { // a yawn: from right under the nose, where the lip lifts, down to the chin; wide above, narrow below
        double m = mouth, x = fabs(q.x), top = -.465 + .065 * m - .045 * clampd(1 - x / .12, 0, 1) * m, low = -.53 - .43 * m, u = (top - q.y) / (top - low);
        double w = (.10 + .205 * m) * (1.04 - .42 * u), a = x / w, e = pow(a, 2.6) + pow(fabs(2 * u - 1), 2.6);
        if (u > -.2 && u < 1.2 && e < 1) {
            double ty = (u - .80) / .34, tx = x / (w * .74), tooth = .46 * w;
            *c = e > .80 ? 0x3a1214 : tx * tx + ty * ty < 1 ? (x < .016 && u > .62 ? 0xc9626f : 0xe8878d) : u < .34 ? 0x5a1a22 : 0x7a2a30;
            if (m > .45 && fabs(x - tooth - .045) < .036 * (1 - (u - .10) / .26) && u > .04 && u < .36) *c = 0xfff6ea; // the two long teeth
            return 1;
        }
    }
    if (q.y < -.36 && q.y > -.62 && mouth < .5) { // down from the nose, then two arcs
        double x = fabs(q.x), arc = -.50 - .06 * sin(clampd(x / .22, 0, 1) * M_PI);
        if (x < .024 && q.y > -.50) { *c = 0xb06a6c; return 1; }
        if (x < .23 && fabs(q.y - arc) < .027) { *c = 0x8a4348; return 1; }
    }
    return 0;
}

// A tail: one curve through n points, thick where it begins, slim at the end. The rings are soft and lie towards the tip, as on the photographs.
static V curve(const V *q, int n, double u) { // Catmull-Rom, u from 0 to 1
    double f = u * (n - 1); int i = (int)f; if (i > n - 2) i = n - 2; f -= i;
    V a = q[i ? i - 1 : 0], b = q[i], c = q[i + 1], d = q[i + 2 < n ? i + 2 : n - 1];
    V m = mul(sub(c, a), .5), k = mul(sub(d, b), .5); double g = f * f, h = g * f;
    return add(add(mul(b, 2 * h - 3 * g + 1), mul(m, h - 2 * g + f)), add(mul(c, 3 * g - 2 * h), mul(k, h - g)));
}
static double tail_rough = .16; static int tail_lit; // 1: no shadow falls on it
static double tail_r(double u, double thick) { return thick * (u < .25 ? 1.35 - 1.2 * u : 1.05 - .42 * (u - .25) / .75) * (u > .93 ? 1 - 2.5 * (u - .93) : 1); }
static void tail(const V *q, int n, double thick, double from_) {
    F w = world(); const int m = 22; soft[G_TAIL] = .10;
    for (int i = 0; i < m; i++) cone(G_TAIL, w, curve(q, n, i / (double)m), curve(q, n, (i + 1.) / m), tail_r(i / (double)m, thick), tail_r((i + 1.) / m, thick));
    static const double at[6] = {.02, .24, .43, .63, .82, .99}, wide[6] = {.055, .070, .075, .085, .080, .10}; // along what is left after from_
    double l = 0; for (int i = 0; i < m; i++) l += len(sub(curve(q, n, (i + 1.) / m), curve(q, n, i / (double)m)));
    for (int i = 0; i < 6; i++) {
        double u = from_ + (1 - from_) * at[i]; V c = curve(q, n, fmin(u, 1)), t = norm(sub(curve(q, n, fmin(u + .02, 1)), curve(q, n, u - .02)));
        F f = frame(c, t, fabs(t.z) > .9 ? v(1, 0, 0) : v(0, 0, 1), 1);
        paint(1u << G_TAIL, f, v(.10, .06, 0), v(tail_r(u, thick) * 2.2, wide[i] * l * .62 * (1 - from_ * .4), tail_r(u, thick) * 2.2), M_STRIPE, tail_rough);
    }
    paint(1u << G_TAIL, w, v(0, 0, 0), v(99, 99, 99), M_ORANGE, 0);
}

static F make_head(F f, double flick) {
    head = f;
    egg(G_HEAD, f, v(0, .04, 0), v(.95, .80, .82));
    egg(G_HEAD, f, v(-.42, -.28, .26), v(.48, .38, .46)); egg(G_HEAD, f, v(.42, -.28, .26), v(.48, .38, .46));
    egg(G_HEAD, f, v(-.17 - .05 * mouth, -.40 + .05 * mouth, .72), v(.25, .18, .22)); egg(G_HEAD, f, v(.17 + .05 * mouth, -.40 + .05 * mouth, .72), v(.25, .18, .22));
    egg(G_HEAD, f, v(0, -.56 - .27 * mouth, .50 - .06 * mouth), v(.22, .16, .24));
    if (mouth > .01) for (int s = -1; s <= 1; s += 2) // the jaw hangs on both cheeks and turns down with the chin: one piece with the head
        cone(G_HEAD, f, v(s * .40, -.40, .30), v(s * .11, -.56 - .27 * mouth, .50 - .04 * mouth), .25, .17);
    egg(G_HEAD, f, v(0, -.10, .62), v(.23, .36, .28));
    egg(G_NOSE, f, v(0, -.27 + .045 * mouth, .93), v(.105, .072, .075));
    for (int s = -1; s <= 1; s += 2) {
        F e = f; e.o = to(&f, v(s * .56, .46, -.04));
        e = turned(e, s * .30, -.05, -s * (.36 + (s > 0 ? flick : flick2)));
        int g = s < 0 ? G_EAR1 : G_EAR2;
        for (int i = 0; i < 6; i++) { double t = i / 6., u = (i + 1) / 6.; cone(g, e, v(0, t * 1.02 * ear_k[s > 0], -.05 * t), v(0, u * 1.02 * ear_k[s > 0], -.05 * u), .37 * pow(1 - t, .85) + .06, .37 * pow(1 - u, .85) + .06); }
        paint(1u << g, e, v(-s * .02, .30 * ear_k[s > 0], .34), v(.27, .62 * ear_k[s > 0], .24), M_PINK, .02);
        paint(1u << g, e, v(0, .2, 0), v(1, 1.6, 1), M_ORANGE, 0);
    }
    unsigned h = 1u << G_HEAD;
    for (int i = 0; i < 3; i++) paint(h, f, v(-.40 + .17 * i, .62 + .05 * (i == 1), .55), v(.040, .24 - .03 * i, .5), M_STRIPE, .03);
    paint(h, f, v(.13, .30, .75), v(.15, .50, .75), M_WHITE, .07);    // the blaze: from the forehead down, a little to one side
    paint(h, f, v(.10, .00, .85), v(.27, .36, .60), M_WHITE, .06);
    paint(h, f, v(.10, -.66, .60), v(.92, .66, 1.1), M_WHITE, .06);   // muzzle, cheeks, chin
    paint(h, f, v(-.50, .50, .05), v(.75, .86, 1.2), M_ORANGE, .06);
    paint(h, f, v(.68, .50, .05), v(.62, .80, 1.2), M_ORANGE, .06);
    return f;
}

static int gid; static double ground_z; static V cam_x, cam_y, cam_z, cam_o; static double px;
static void camera(double pitch, V at, double sx, double sy, double pixels) { // at is seen at (sx, sy)
    cam_x = v(1, 0, 0); cam_y = v(0, cos(pitch), -sin(pitch)); cam_z = v(0, sin(pitch), cos(pitch)); px = pixels;
    cam_o = add(at, add(mul(cam_x, (W / 2. - sx) / pixels), mul(cam_y, (sy - H / 2.) / pixels)));
}

static double keys(double t, int n, const double (*k)[2]) { // time and place: from one to the next, quick in the middle, calm at the ends
    if (t <= k[0][0]) return k[0][1];
    for (int i = 1; i < n; i++) if (t < k[i][0]) { double u = (t - k[i - 1][0]) / (k[i][0] - k[i - 1][0]); return k[i - 1][1] + (k[i][1] - k[i - 1][1]) * u * u * (3 - 2 * u); }
    return k[n - 1][1];
}
#define KEYS(t, ...) keys(t, sizeof((const double[][2]){__VA_ARGS__}) / 16, (const double[][2]){__VA_ARGS__})
static double shut(double t, double a, double b) { return KEYS(t, {a - .10, 0}, {a, 1}, {b, 1}, {b + .16, 0}); } // eyelids: down fast, up a little slower
static double turn, nod, tilt, ear, tip;
static void life(double t) { // 32 seconds: it looks at us, at the clock, flicks an ear, follows a heart, yawns, tilts its head and blinks slowly
    t = fmod(t, 32); double w4 = 2 * M_PI / 4;
    mouth = KEYS(t, {19.0, 0}, {19.5, .22}, {20.35, 1}, {20.7, .95}, {21.15, 1}, {21.6, .04}, {21.75, .20}, {21.95, 0});
    blink = fmax(fmax(fmax(shut(t, 1.9, 1.95), shut(t, 5.05, 5.1)), fmax(shut(t, 8.85, 8.9), shut(t, 13.0, 13.05))), fmax(shut(t, 23.4, 23.45), shut(t, 30.4, 30.45)));
    blink = fmax(blink, KEYS(t, {18.9, 0}, {19.6, 1}, {21.8, 1}, {22.3, 0})); blink = fmax(blink, KEYS(t, {26.3, 0}, {27.0, 1}, {27.7, 1}, {28.4, 0}));
    turn = KEYS(t, {4.9, 0}, {5.15, .05}, {5.85, -.56}, {6.2, -.50}, {8.7, -.50}, {9.5, .05}, {9.9, 0}, {13.1, 0}, {14.0, -.26}, {16.4, -.18}, {17.3, 0});
    nod = KEYS(t, {4.9, 0}, {5.3, .05}, {5.9, 0}, {13.1, 0}, {14.2, .04}, {16.3, -.26}, {17.4, 0}, {18.7, 0}, {19.1, .07}, {20.4, -.44}, {21.1, -.46}, {21.75, .08}, {22.4, 0});
    tilt = KEYS(t, {4.9, 0}, {6.0, .10}, {8.7, .10}, {9.6, 0}, {24.6, 0}, {24.8, .03}, {25.5, -.25}, {25.9, -.21}, {28.8, -.21}, {29.6, .02}, {30, 0});
    gaze_x = KEYS(t, {4.7, 0}, {4.82, -.05}, {5.5, -.03}, {8.5, -.03}, {8.62, .04}, {9.4, 0}, {12.9, 0}, {13.05, -.05}, {16.6, -.02}, {17.2, 0});
    gaze_y = KEYS(t, {13.0, 0}, {13.5, -.02}, {16.2, .06}, {16.7, .06}, {17.2, 0});
    flick2 = .9 * KEYS(t, {10.9, 0}, {10.98, .42}, {11.08, -.10}, {11.2, .30}, {11.36, -.04}, {11.5, 0}) + KEYS(t, {5.0, 0}, {5.5, -.10}, {8.8, -.10}, {9.4, 0}) + KEYS(t, {19.3, 0}, {20.0, .22}, {21.2, .22}, {21.9, 0});
    ear = KEYS(t, {2.9, 0}, {2.98, .38}, {3.08, -.08}, {3.25, 0}, {25.8, 0}, {25.88, .34}, {25.98, -.05}, {26.1, 0}) + KEYS(t, {19.3, 0}, {20.0, .22}, {21.2, .22}, {21.9, 0});
    tip = .10 * sin(t * w4) + .50 * KEYS(t, {6.9, 0}, {7.25, 1}, {7.7, -.15}, {8.1, .7}, {8.6, 0}, {14.4, 0}, {14.8, .9}, {15.3, -.1}, {15.8, .8}, {16.4, 0}, {29.0, 0}, {29.4, .8}, {30.0, 0});
}
static int story; // 1: 32 seconds long, for a theme
static void nap(double t) { // the pose of the drawing. x to the right, y up the screen, z towards us
#define A(px_, py_, z_) v(((px_)-600) / 100., (490 - (py_)) / 100., z_)
#define MARK(g_, x0, y0, x1, y1) (marks[nmark].g = g_, marks[nmark].a = A(x0, y0, 0), marks[nmark++].b = A(x1, y1, 0))
    F w = world(); double b = .05 * sin(t * 2 * M_PI / 4);
    soft[G_BODY] = 1.0; soft[G_LEG1] = soft[G_LEG2] = .5; soft[G_ARM1] = soft[G_ARM2] = .4; soft[G_TAIL] = .2;
    cone(G_BODY, w, A(350, 300, .9), A(500, 345, 1.1), 1.30, 1.72 + b);
    cone(G_BODY, w, A(500, 345, 1.1), A(740, 415, 1.2), 1.72 + b, 1.62 + b);
    cone(G_BODY, w, A(740, 415, 1.2), A(875, 590, 1.1), 1.62 + b, 1.72);
    cone(G_BODY, w, A(875, 590, 1.1), A(850, 700, .7), 1.72, 1.35);
    cone(G_BODY, w, A(410, 410, .9), A(560, 500, .9), .95, 1.05); ps[np - 1].melt = .5; // the back, along the blanket
    static const double T[7][2] = {{0, 0}, {1.3, 0}, {2.5, 1.06}, {3.1, .97}, {5.0, 1}, {6.4, -.05}, {7.2, 0}}; // the tail swings up, lies still, falls back
    double sw = keys(fmod(t, 8), 7, T), la = keys(fmod(t - .28 + 8, 8), 7, T), st = 0, dr = 0, ne = 0, fl = .25 * exp(-40 * pow(fmod(t, 8) - 3, 2));
    if (story) {
        #define SWING(t) KEYS(t, {0, 0}, {1.3, 0}, {2.6, 1.06}, {3.2, .97}, {9.0, 1}, {10.5, -.06}, {11.2, 0}, {18.0, 0}, {19.2, 1.05}, {19.8, .97}, {23.5, 1}, {24.9, -.05}, {25.6, 0})
        sw = SWING(t); la = SWING(t - .28);
        dr = KEYS(t, {13.0, 0}, {13.12, 1}, {13.26, .1}, {13.4, .8}, {13.56, 0}, {14.1, 0}, {14.22, .9}, {14.4, .1}, {14.5, .5}, {14.7, 0}); // it dreams
        st = KEYS(t, {27.0, 0}, {28.1, 1}, {28.6, .94}, {29.2, 1}, {30.2, -.06}, {30.7, 0});                                            // and stretches
        ne = KEYS(t, {21.0, 0}, {21.5, 1}, {22.0, -.5}, {22.6, .3}, {23.2, 0});                                                       // the head settles
        fl = KEYS(t, {4.9, 0}, {4.98, .34}, {5.08, -.06}, {5.2, .2}, {5.4, 0}, {16.2, 0}, {16.28, .34}, {16.4, 0}, {28.0, 0}, {28.3, .15}, {29.4, .15}, {30, 0});
    }
    double tw = .10 * sin(t * 2 * M_PI / 2) * (1 - sw); // its tip comes a little later
    cone(G_LEG1, w, A(360, 270, 1.2), A(180 - 26 * st, 272 - 5 * st, .8), .80, .38); egg(G_LEG1, w, A(158 - 28 * st, 268 - 5 * st, .8), v(.40, .37, .40)); // the feet from the side: no soles
    cone(G_LEG2, w, A(330, 350, 1.0), A(125 - 22 * st, 336 - 2 * st, .9), .80, .39); egg(G_LEG2, w, A(97 - 24 * st, 332 - 2 * st, .9), v(.43, .385, .40));
    { V q[5] = {A(300, 345, .8), A(200, 368 - 8 * sw, .5), A(120 - 38 * sw, 372 - 10 * sw, .40), A(124 - 90 * la, 408 - 86 * la, .38), A(170 - 116 * la + 24 * tw, 430 - 170 * la, .38)}; tail_rough = .03; tail_lit = 1; tail(q, 5, .41, .56); } // short and thick
    double ax = 12 * dr - 8 * st, ay = -14 * dr + 26 * st, bx = -8 * dr + 6 * st, by = 12 * dr;
    cone(G_ARM1, w, A(784, 490, 2.3), A(806, 582, 3.1), .60, .58); cone(G_ARM1, w, A(806, 582, 3.1), A(858 + ax / 2, 655 + ay / 3, 3.5), .58, .485); cone(G_ARM1, w, A(858 + ax / 2, 655 + ay / 3, 3.5), A(925 + ax, 700 + ay, 3.6), .485, .42);
    cone(G_ARM2, w, A(1015, 645, 2.3), A(936 + bx, 606 + by, 3.25), .56, .50); // the other one comes from the right, its paw rounded to the left
    MARK(G_ARM1, 927 + ax, 692 + ay, 952 + ax, 684 + ay); MARK(G_ARM1, 924 + ax, 718 + ay, 952 + ax, 718 + ay); // toes, only hinted at
    MARK(G_ARM2, 922 + bx, 574 + by, 943 + bx, 598 + by); MARK(G_ARM2, 905 + bx, 600 + by, 922 + bx, 616 + by); MARK(G_LEG2, 62 - 24 * st, 331 - 2 * st, 84 - 24 * st, 331 - 2 * st);
    ear_k[1] = .88; ear_k[0] = .74; // her left ear is the upper one here
    eye_w = .155;
    neck = .55; cone(G_BODY, w, A(800, 640, 1.5), A(735, 740, 1.55), 1.15, .95); ps[np - 1].melt = .6;
    F f = frame(A(704, 767, 1.95), v(-.93, .36, .05), v(.24, -.14, 1), 1.51);
    make_head(turned(f, 0, .02 * sin(t * 2 * M_PI / 4) - .16 * st, .07 * ne - .05 * st), fl);
    { static const double L[3][4] = {{806, 724, 814, 752}, {829, 812, 831, 826}, {831, 826, 826, 842}}; // two short lines at the cheek; they move with the head
      for (int i = 0; i < 3; i++) { V m = to(&head, from(&f, A(L[i][0], L[i][1], 1.95))), n = to(&head, from(&f, A(L[i][2], L[i][3], 1.95))); m.z = n.z = 0; marks[nmark].g = -1; marks[nmark].a = m; marks[nmark++].b = n; } }
    unsigned bd = 1u << G_BODY | 1u << G_LEG1;
    paint(bd, w, A(768, 245, 1), v(.66, .50, 3), M_ORANGE, .12); paint(bd, w, A(865, 300, 1), v(.66, .40, 3), M_ORANGE, .06); paint(bd, w, A(930, 368, 1), v(.42, .55, 3), M_ORANGE, .06);
    paint(bd, w, A(610, 550, 1), v(1.28, .95, 3), M_ORANGE, .06); paint(1u << G_BODY, w, A(235, 300, 1), v(.6, .2, 3), M_ORANGE, .05);
    paint(bd | 1u << G_LEG2, w, A(425, 330, 1), v(.42, .72, 4), M_BELLY, .2); paint(bd | 1u << G_LEG2, w, A(345, 262, 1), v(.95, .30, 4), M_BELLY, .2);
    cam_x = v(1, 0, 0); cam_y = v(0, 1, 0); cam_z = v(0, 0, 1); px = 17.6; cam_o = v(-1.35 - .06 - (story ? .34 : 0), -.42, 0); ground_z = 0;
#undef A
#undef MARK
}
static void body_paint(F w, V back, V r) { paint(1u << G_BODY, w, back, r, M_ORANGE, .10); }
static void loaf(double t) { // lying with the paws under it, looking at us
    F w = world(); double b = .03 * sin(t * 2 * M_PI / 4);
    soft[G_BODY] = 1.0; soft[G_ARM1] = soft[G_ARM2] = .4; soft[G_TAIL] = .2;
    egg(G_BODY, w, v(.25, 1.35, -1.6), v(2.15 + b, 1.75 + b, 2.2)); egg(G_BODY, w, v(-.15, 1.15, .1), v(1.40, 1.40, 1.1));
    cone(G_ARM1, w, v(-.75, .42, .7), v(-.62, .36, 1.55), .42, .40); cone(G_ARM2, w, v(.35, .42, .7), v(.30, .36, 1.55), .42, .40);
    { double a = .10 * sin(t * 2 * M_PI / 4); V q[5] = {v(1.7, .55, -2.0), v(2.45, .40, -.9), v(2.45, .30, .45), v(1.75, .28, 1.45), v(.98 - .5 * a, .30 + fmax(0, a), 1.72)}; tail(q, 5, .29, .30); }
    F f = frame(v(-.22, 2.75, .75), v(0, 1, .0), v(-.10, .02, 1), 1.42);
    make_head(turned(f, .06 * sin(t * .8), .03 * sin(t * 1.57), -.10), .3 * exp(-40 * pow(fmod(t, 8) - 3, 2)));
    body_paint(w, v(1.3, 2.6, -1.9), v(2.1, 2.2, 2.4)); paint(1u << G_BODY, w, v(-2.3, 1.9, -1.6), v(1.2, 1.3, 1.6), M_ORANGE, .1);
    camera(.30, v(0, 1.75, 0), 236, 101, 30);
}
static void bed(double t) {
    t = fmod(t, 32); double w4 = 2 * M_PI / 4; life(t);
    F w = world(); double b = .03 * sin(t * w4) + .05 * mouth;
    soft[G_BODY] = 1.0; soft[G_ARM1] = soft[G_ARM2] = .4;
    egg(G_BODY, w, v(.25, 1.35, -1.6), v(2.15 + b, 1.75 + b, 2.2)); egg(G_BODY, w, v(-.15, 1.15, .1), v(1.40 + .5 * b, 1.40, 1.1));
    cone(G_ARM1, w, v(-.75, .42, .7), v(-.62, .36, 1.55), .42, .40); cone(G_ARM2, w, v(.35, .42, .7), v(.30, .36, 1.55), .42, .40);
    if (story) paw(G_ARM1, frame(v(-.66, .36, 1.62), v(0, 1, .25), v(-.06, -.25, 1), .53), 0), paw(G_ARM2, frame(v(.38, .36, 1.62), v(0, 1, .25), v(.06, -.25, 1), .53), 0);
    { V q[5] = {v(1.7, .55, -2.0), v(2.45, .40, -.9), v(2.45, .30, .45), v(1.75, .28 + .3 * fmax(0, tip), 1.45), v(.98 - .5 * tip, .30 + 1.3 * fmax(0, tip), 1.72)}; tail(q, 5, .29, .30); }
    F f = frame(v(-.22 - .10 * turn, 2.75 + .02 * sin(t * w4 - .6) + .05 * mouth, .75), v(0, 1, .0), v(-.10, .02, 1), 1.42);
    make_head(turned(f, turn + .06 * sin(t * 2 * M_PI / 8), nod + .03 * sin(t * w4), -.10 + tilt), ear);
    body_paint(w, v(1.3, 2.6, -1.9), v(2.1, 2.2, 2.4)); paint(1u << G_BODY, w, v(-2.3, 1.9, -1.6), v(1.2, 1.3, 1.6), M_ORANGE, .1);
    camera(.30, v(0, 1.75, 0), 236, 101, 30);
}
static void in_box(double t) { // head and paws over the edge of a box
    F w = world(); double b = .03 * sin(t * 2 * M_PI / 4);
    soft[G_BODY] = .8; soft[G_ARM1] = soft[G_ARM2] = .3; soft[G_BOX] = .02;
    { double hid = story ? KEYS(t, {15.8, 0}, {16.3, 1}, {18.6, 1}, {19.2, 0}, {3.9 + 32, 0}) + KEYS(t, {3.7, 0}, {4.2, .8}, {5.7, .8}, {6.3, 0}) : t > 3 && t < 5 ? sin((t - 3) * M_PI / 2) : 0, a = .35 * sin(t * 2 * M_PI / 4) + .25 * sin(t * 2 * M_PI) * hid; V q[5] = {v(2.2, -.6, -1.5), v(2.55, .8, -1.5), v(2.75 + .15 * a, 1.9, -1.5), v(2.55 + .7 * a, 2.8, -1.5), v(2.85 + 1.5 * a, 3.45, -1.5)}; tail(q, 5, .27, .28); }
    cone(G_ARM1, w, v(-1.35, .55, -.5), v(-1.42, .62, .12), .40, .40); cone(G_ARM1, w, v(-1.42, .62, .12), v(-1.42, .50, .30), .38, .30); paw(G_ARM1, frame(v(-1.42, .33, .46), v(0, .30, 1), v(-.04, -1, .30), .52), 0);
    static const double D[8][2] = {{0, 0}, {2.0, 0}, {2.25, -.08}, {2.75, 1.05}, {2.9, 1}, {5.0, 1}, {5.4, -.11}, {5.9, 0}}, L[8][2] = {{0, 0}, {3.0, 0}, {3.3, -.36}, {3.9, -.36}, {4.25, .36}, {4.75, .36}, {5.1, 0}, {8, 0}};
    double dk = keys(fmod(t, 8), 8, D), lk = keys(fmod(t, 8), 8, L), down = 0, lean = 0, pat = 0, wave = 0, fl = .3 * exp(-40 * pow(fmod(t, 8) - 4.05, 2));
    if (story) { // it ducks and peeks, looks down at the time, hides altogether, comes back, tilts its head, and pats the box
        dk = KEYS(t, {2.9, 0}, {3.15, -.08}, {3.65, 1.05}, {3.8, 1}, {6.0, 1}, {6.4, -.11}, {6.9, 0}, {15, 0}, {15.25, -.08}, {15.8, 1.55}, {16, 1.5}, {17.4, 1.5}, {17.8, 1}, {18.8, 1}, {19.2, -.12}, {19.7, 0});
        lk = KEYS(t, {4.0, 0}, {4.3, -.36}, {4.9, -.36}, {5.25, .36}, {5.75, .36}, {6.1, 0}, {17.9, 0}, {18.1, .30}, {18.6, .30}, {18.9, 0});
        down = KEYS(t, {10.4, 0}, {10.6, -.03}, {11.1, .24}, {11.4, .21}, {13.2, .21}, {13.8, -.03}, {14.2, 0});
        lean = KEYS(t, {21.0, 0}, {21.2, .03}, {21.9, -.27}, {22.3, -.23}, {24.8, -.23}, {25.4, .02}, {25.8, 0});
        pat = KEYS(t, {25.9, 0}, {26.1, -.06}, {26.6, 1.06}, {26.8, 1}, {28.5, 1}, {28.7, 1.05}, {29.2, -.05}, {29.4, 0}); // it shows its pads
        wave = KEYS(t, {26.6, 0}, {26.95, .30}, {27.35, -.26}, {27.75, .24}, {28.15, -.14}, {28.5, 0});
        fl = KEYS(t, {8.9, 0}, {8.98, .38}, {9.08, -.08}, {9.25, 0}, {16.8, 0}, {16.88, .38}, {17, -.05}, {17.1, .3}, {17.3, 0}, {30.2, 0}, {30.28, .3}, {30.45, 0});
        gaze_y = -.055 * clampd(down * 5, 0, 1); gaze_x = lk * .10;
        blink = fmax(fmax(shut(t, 1.8, 1.85), shut(t, 10.45, 10.5)), fmax(shut(t, 13.4, 13.45), shut(t, 29.4, 29.45)));
        blink = fmax(blink, KEYS(t, {22.8, 0}, {23.4, 1}, {24.0, 1}, {24.6, 0}));
    }
    double in = clampd(3 * dk, 0, 1);
    egg(G_BODY, w, v(.1, .1 - 1.5 * fmax(0, dk), -1.35), v(1.75 + b, 1.6, 1.2));
    cone(G_ARM2, w, v(1.35, .55, -.5), v(1.42, .62 + .16 * pat, .12), .40, .40); V hand = v(1.42 + .42 * pat - .5 * wave, .33 + 1.08 * pat, .46 + .25 * sin(clampd(pat, 0, 1) * M_PI)); double an = pat * 2.75; // it turns over on its way up
    cone(G_ARM2, w, v(1.42, .62 + .16 * pat, .12), v(hand.x, hand.y + .17 - .39 * pat, hand.z - .16 + .10 * pat), .38, .30 + .03 * clampd(pat, 0, 1));
    paw(G_ARM2, frame(hand, v(0, .30 * cos(an) + sin(an), cos(an) - .30 * sin(an)), v(.04 - wave, -cos(an) + .30 * sin(an), .30 * cos(an) + sin(an)), .52 + .08 * clampd(pat, 0, 1)), 1);
    F f = frame(v(.10 * dk, 1.55 - 1.30 * dk, -.15 - 1.12 * in * in * (3 - 2 * in)), v(0, 1, .02), v(.0, .05, 1), 1.40);
    make_head(turned(f, .08 * sin(t * 2 * M_PI / 8) * (1 - dk) + lk, .03 * sin(t * 2 * M_PI / 4) - .16 * dk + down, .06 * (1 - dk) - .25 * lk + lean), fl);
    plank(G_BOX, w, v(0, -1.4, .15), v(4.0, 1.75, .06), .03);                                 // front
    F l = turned(w, 0, 0, .38); l.o = v(-4.0, .32, -.9); plank(G_BOX, l, v(-.85, 0, 0), v(.85, .05, 1.1), .03); // flaps
    F r = turned(w, 0, 0, -.38); r.o = v(4.0, .32, -.9); plank(G_BOX, r, v(.85, 0, 0), v(.85, .05, 1.1), .03);
    plank(G_BOX, w, v(0, -1.1, -2.1), v(4.0, 1.42, .06), .03); plank(G_BOX, w, v(-3.95, -1.4, -.95), v(.06, 1.75, 1.1), .03); plank(G_BOX, w, v(3.95, -1.4, -.95), v(.06, 1.75, 1.1), .03);
    body_paint(w, v(1.6, 1.0, -1.6), v(1.3, 1.6, 1.4));
    camera(.24, v(0, .35, .15), 160, 98, 27);
}
static void sit(double t) { // on the sofa: it looks at us, then a long yawn
    F w = world(); double b = .03 * sin(t * 2 * M_PI / 4), y = clampd((t - 3.0) / .7, 0, 1) * clampd((5.6 - t) / .6, 0, 1); y = y * y * (3 - 2 * y);
    if (story) life(fmod(t + 9, 32)), y = mouth; else { mouth = y; if (y > .35) blink = 1; }
    soft[G_BODY] = .9; soft[G_ARM1] = soft[G_ARM2] = .5; soft[G_LEG1] = soft[G_LEG2] = .4; soft[G_TAIL] = .15;
    egg(G_BODY, w, v(-.05, 2.0, -.2), v(1.12 + b, 1.65, 1.05)); egg(G_BODY, w, v(.45, 1.25, -1.0), v(1.55 + b, 1.30, 1.5));
    cone(G_ARM1, w, v(-.55, 1.6, .45), v(-.60, .45, .78), .42, .32); paw(G_ARM1, frame(v(-.63, .33, 1.0), v(0, 1, .1), v(-.08, -.1, 1), .54), 0);
    cone(G_ARM2, w, v(.32, 1.6, .45), v(.40, .45, .78), .42, .32); paw(G_ARM2, frame(v(.44, .33, 1.0), v(0, 1, .1), v(.08, -.1, 1), .54), 0);
    egg(G_LEG1, w, v(1.35, .80, -.35), v(.72, .82, 1.0)); egg(G_LEG1, w, v(1.48, .27, .45), v(.42, .28, .60)); paw(G_LEG1, frame(v(1.52, .32, .85), v(0, 1, .1), v(.18, -.1, 1), .54), 0);
    double a = .30 * sin(t * 2 * M_PI / 4) + .10 * sin(t * 2 * M_PI / 2) + (story ? 1.1 * tip : 0); V q[5] = {v(1.3, .45, -1.6), v(2.35, .42, -1.2), v(2.90 + .15 * a, 1.15, -1.0), v(2.72 + .7 * a, 2.05, -1.0), v(3.0 + 1.6 * a, 2.80, -1.0)};
    tail(q, 5, .29, .36);
    F f = frame(v(-.12, 3.75 + .12 * y, .25), v(0, 1, -.02), v(-.22 * (1 - y), .02, 1), 1.30);
    if (story) make_head(turned(f, .9 * turn + .05 * sin(t * 2 * M_PI / 8), .85 * nod + .03 * sin(t * 2 * M_PI / 4), tilt - .06), ear); else
    make_head(turned(f, .10 * sin(t * .8), -.40 * y, -.06 + .06 * sin(t * .8)), .3 * exp(-40 * pow(fmod(t, 8) - 1.6, 2)));
    paint(1u << G_BODY, w, v(-.35, 2.5, .8), v(1.05, 2.6, 1.35), M_WHITE, .10);                     // chest
    paint(1u << G_BODY, w, v(1.02, 1.75, .1), v(.10, .9, 1.2), M_WHITE, .10);                      // the white stripe behind the shoulder
    paint(1u << G_LEG1, w, v(1.3, .1, .5), v(.9, .55, 1.0), M_WHITE, .08);
    for (int i = 0; i < 3; i++) paint(1u << G_LEG1 | 1u << G_BODY, w, v(1.55 + .18 * i, 1.15 + .42 * i, -.4), v(.40, .055, 1.5), M_STRIPE, .02);
    paint(1u << G_BODY | 1u << G_LEG1, w, v(1.5, 1.7, -.9), v(1.5, 2.2, 2.2), M_ORANGE, .10);
    camera(.16, v(0, 2.75, 0), 226, 90, 26.4);
}
static void portrait(double t) {
    F w = world(); double b = .03 * sin(t * 2 * M_PI / 4);
    soft[G_BODY] = 1.2; soft[G_ARM1] = soft[G_ARM2] = .4;
    egg(G_BODY, w, v(.35, -2.6, -.7), v(1.75 + b, 2.3, 1.35)); egg(G_BODY, w, v(.05, -1.0, -.25), v(.95, 1.0, .85));
    F f = frame(v(0, 0, 0), v(0, 1, -.02), v(-.12, .10, 1), 1);
    make_head(turned(f, .05 * sin(t * .8), .05 * sin(t * 1.57), -.12 + .04 * sin(t * .8)), .3 * exp(-40 * pow(fmod(t, 8) - 3, 2)));
    body_paint(w, v(2.0, -2.2, -.9), v(1.2, 2.0, 1.6)); body_paint(w, v(-1.6, -2.7, -1.0), v(.9, 1.3, 1.2));
    camera(0, v(0, 0, 0), 226, 88, 62);
}

int main(int argc, char **argv) {
    if (argc < 4) return 2;
    double t = atof(argv[2]), sun = 1;
    for (int i = 0; i < G_MANY; i++) soft[i] = .3;
    soft[G_HEAD] = .22; soft[G_EAR1] = soft[G_EAR2] = .06; soft[G_NOSE] = .02; ground_z = -1e9;
    double u = fmod(t, 4); blink = u > 2.6 && u < 2.8 && !strstr(argv[1], "32") ? 1 : 0;
    if (strstr(argv[1], "32")) story = 1, t = fmod(t, 32);
    if (!strncmp(argv[1], "nap", 3)) nap(t); else if (!strcmp(argv[1], "loaf")) eyes_open = 1, loaf(t); else if (!strncmp(argv[1], "bed", 3)) eyes_open = 1, bed(t); else if (!strncmp(argv[1], "box", 3)) eyes_open = 1, in_box(t); else if (!strncmp(argv[1], "sofa", 4)) eyes_open = 1, sit(t); else look = 1, portrait(t);
    V light = norm(add(add(mul(cam_x, -.45), mul(cam_y, .75)), mul(cam_z, .62)));
    static double depth[H][W]; static int id[H][W]; static V nn[H][W]; static uint32_t col[H][W]; static uint8_t shadow[H][W], line_too[H][W];
    const double e = .01; (void)sun; (void)gid;
#pragma omp parallel for schedule(dynamic, 4)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        V o = add(cam_o, add(mul(cam_x, (x + .5 - W / 2.) / px), mul(cam_y, (H / 2. - y - .5) / px))), d = mul(cam_z, -1), p;
        double s = -12; int g = 0;
        for (int i = 0; i < 160 && s < 14; i++) { p = add(o, mul(d, s)); double f = field(p, &g); if (f < .004) break; s += f * .8; }
        depth[y][x] = 1e6;
        if (s >= 14) {
            if (ground_z > -1e8) { // on a blanket: does something keep the light away?
                p = add(o, mul(d, o.z - ground_z)); double m = 1e9;
                V sl = norm(v(-.35, .55, 1.0));
                for (double k = .05; k < 6;) { double f = field(add(p, mul(sl, k)), 0); m = fmin(m, f); if (f < .01) break; k += fmax(.04, f * .8); }
                shadow[y][x] = m < .02 ? 2 : field(p, 0) < .16 ? 1 : 0;
            }
            continue;
        }
        V n = norm(v(field(add(p, v(e, 0, 0)), 0) - field(sub(p, v(e, 0, 0)), 0), field(add(p, v(0, e, 0)), 0) - field(sub(p, v(0, e, 0)), 0), field(add(p, v(0, 0, e)), 0) - field(sub(p, v(0, 0, e)), 0)));
        depth[y][x] = s; id[y][x] = g; nn[y][x] = n;
        int mat = g == G_BOX ? M_CARD : g == G_NOSE ? M_PINK : M_WHITE;
        for (int i = 0; i < nd; i++) if (ds[i].groups >> g & 1) {
            V q = sub(from(&ds[i].f, p), ds[i].c); double r = len(v(q.x / ds[i].r.x, q.y / ds[i].r.y, q.z / ds[i].r.z));
            V z = mul(from(&ds[i].f, p), 7); if (r + ds[i].rough * 2 * (noise(z) - .5) * 1.6 < 1) { mat = ds[i].mat; break; }
        }
        double ao = 1; for (int i = 1; i <= 4; i++) ao -= fmax(0, .11 * i - field(add(p, mul(n, .11 * i)), 0)) * .55 / i;
        double sh = 1; { double k = .12; for (int i = 0; i < 40 && k < 5; i++) { double f = field(add(p, mul(light, k)), 0); if (f < .01) { sh = 0; break; } k += fmax(.03, f); } }
        if (tail_lit && g == G_TAIL) sh = 1, ao = fmax(ao, .9);
        double l = (.5 + .5 * dot(n, light)) * clampd(ao, 0, 1) - (1 - sh) * .20 + (g == G_BOX ? 0 : .10 * (noise(mul(p, 3.1)) - .5));
        if (neck > 0 && g != G_TAIL && l < .47 && mat == M_WHITE && p.x > .9) l = l > .16 ? .47 : .28; // the chest stays light, as in the drawing
        if (neck > 0 && g == G_BODY && mat == M_ORANGE && l < .48) l = l > .20 ? .48 : .30;
        int tone = l > .66 ? 0 : l > .46 ? 1 : l > .27 ? 2 : 3;
        col[y][x] = TONES[mat][tone];
        uint32_t c;
        if (nmark && (g == G_HEAD || g == G_BODY || g == G_ARM1) && marked(-1, p, 1 / px)) line_too[y][x] = 1;
        if (nmark && marked(g, p, 1 / px)) col[y][x] = 0xcfa390;
        if (npaw && between_toes(g, p, 1 / px)) col[y][x] = LINE;
        if (g == G_HEAD || g == G_NOSE) { V q = from(&head, p), m = v(dot(n, head.x), dot(n, head.y), dot(n, head.z)); if (g == G_HEAD && face(q, m, &c)) col[y][x] = c; }
    }
    // lines: round everything, in the folds between two parts, and where one part lies clearly over another
    static uint8_t line[H][W]; memcpy(line, line_too, sizeof line);
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        for (int k = 0; k < 4; k++) {
            int a = x + (k == 0) - (k == 1), b = y + (k == 2) - (k == 3);
            if (a < 0 || b < 0 || a >= W || b >= H) continue;
            double d = depth[b][a] - depth[y][x]; // the line is drawn on what lies behind
            int i = id[y][x], j = id[b][a], ears = (i >= G_EAR1 && i <= G_EAR2) || (j >= G_EAR1 && j <= G_EAR2);
            if (neck > 0 && depth[y][x] < 1e5 && depth[b][a] < 1e5 && ((i == G_HEAD && j == G_BODY) || (j == G_HEAD && i == G_BODY))) {
                double wy = 490 - 100 * ((H / 2. - y - .5) / px + cam_o.y); // only two short lines at the cheek
                if (!(wy > 722 && wy < 752) && !(wy > 806 && wy < 850)) continue;
            }
            if (neck > 0 && d < 0 && ((i == G_HEAD && j == G_ARM1) || (i == G_BODY && j == G_ARM1 && b * 1. > 86 + (.42 - .95) * 17.6 && a < 176))) line[y][x] = 1; // the arm lies over the cheek
            if (neck > 0 && ears && d > 0 && (i == G_BODY || j == G_BODY) && i != j && depth[y][x] < 1e5 && depth[b][a] < 1e5) line[y][x] = 1; // the ear lies on the back
            if (depth[y][x] < 1e5 && depth[b][a] < 1e5 && i != j && !ears && i != G_NOSE && j != G_NOSE && d < 0 && dot(nn[y][x], nn[b][a]) < .80) line[y][x] = 1;
            if (depth[y][x] > 1e5 ? depth[b][a] < 1e5 : d < -(id[y][x] == id[b][a] ? .55 : .30) && id[b][a] != G_NOSE) line[y][x] = 1;
        }
    }
    FILE *f = fopen(argv[3], "wb");
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        uint32_t c = line[y][x] ? 0x35110f : depth[y][x] < 1e5 ? col[y][x] : 0;
        uint8_t o[4] = {(uint8_t)(c >> 16), (uint8_t)(c >> 8), (uint8_t)c, line[y][x] ? 255 : depth[y][x] < 1e5 ? (uint8_t)(100 + id[y][x]) : shadow[y][x]};
        fwrite(o, 4, 1, f);
    }
    fclose(f);
    return 0;
}
