// SPDX-License-Identifier: GPL-3.0-or-later
// Design preview (PC, floating point): an ideal render against three candidate designs. Not firmware code.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define W 160
#define FOC 330.f
#define ZC 360.f
#define PI 3.14159265f
typedef struct { float x, y, z; } V;
typedef struct { V p, n; float u, v; } P;
static V    add(V a, V b) { return (V){a.x + b.x, a.y + b.y, a.z + b.z}; }
static V    mul(V a, float k) { return (V){a.x * k, a.y * k, a.z * k}; }
static float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V    norm(V a) { return mul(a, 1.f / sqrtf(dot(a, a) + 1e-12f)); }
static V    crs(V a, V b) { return (V){a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static float M[9];
static V rot(V a) { return (V){M[0] * a.x + M[1] * a.y + M[2] * a.z, M[3] * a.x + M[4] * a.y + M[5] * a.z, M[6] * a.x + M[7] * a.y + M[8] * a.z}; }
static void rotm(float x, float y, float z) {
    float a = sinf(x), b = cosf(x), c = sinf(y), d = cosf(y), e = sinf(z), f = cosf(z);
    float m[9] = {f * d, f * c * a - e * b, f * c * b + e * a, e * d, e * c * a + f * b, e * c * b - f * a, -c, d * a, d * b};
    memcpy(M, m, sizeof M);
}
static float sm(float a, float b, float x) { x = (x - a) / (b - a); x = x < 0 ? 0 : x > 1 ? 1 : x; return x * x * (3 - 2 * x); }
// the room that is reflected: a studio with two light panels, a horizon and a dark floor. y up, z away from the viewer
static V env(V d) {
    float up = d.y, s = sm(-.12f, .10f, up);
    V floor_ = {.05f + .10f * (1 + up), .04f + .08f * (1 + up), .06f + .10f * (1 + up)}, sky = {.62f - .42f * up, .70f - .36f * up, .86f - .26f * up};
    V c = add(mul(floor_, 1 - s), mul(sky, s));
    V l1 = norm((V){-.62f, .62f, -.48f}), l2 = norm((V){.85f, .25f, -.2f});
    c = add(c, mul((V){1.25f, 1.2f, 1.1f}, sm(.90f, .955f, dot(d, l1))));
    c = add(c, mul((V){1.0f, .55f, .25f}, sm(.90f, .97f, dot(d, l2)) * .9f));
    return c;
}
static V refl(V p, V n) { // seen from the eye at (0, 0, -ZC), with a room of finite size
    V d = norm((V){p.x, p.y, p.z + ZC});
    V r = add(d, mul(n, -2 * dot(d, n)));
    return norm(add(r, mul(p, 1.f / 260.f)));
}
static int   ice;
static V     tint(V c, float f) { // f: 0 seen head on .. 1 at a grazing angle
    V t = ice ? (V){.55f + .4f * f, .80f + .2f * f, 1.f} : (V){1.f, .80f + .15f * f, .52f + .4f * f};
    return (V){c.x * t.x, c.y * t.y, c.z * t.z};
}
static V surf(V p, V n) { // the exact colour
    V d = norm((V){p.x, p.y, p.z + ZC});
    float f = powf(1 - fminf(1, fabsf(dot(d, n))), 3);
    V c = tint(env(refl(p, n)), f);
    return ice ? add(mul(c, .62f), (V){.03f, .10f, .17f}) : c;
}
// ---- sphere map: the reflected room and the tint as one picture, by reflected direction
#define E 64
static float emap[E][E][3];
static int   en;
static void sph(V r, float *u, float *v) { float m = 1.f / sqrtf(2 * (1.0001f - r.z)); *u = .5f + r.x * m * .5f; *v = .5f - r.y * m * .5f; }
static V    unsph(float u, float v) {
    float a = (u - .5f) * 2, b = -(v - .5f) * 2, q = a * a + b * b;
    if (q > .999f) { float k = sqrtf(.999f / q); a *= k; b *= k; q = .999f; }
    float k = 2 * sqrtf(1 - q);
    return norm((V){a * k, b * k, 2 * q - 1});
}
static int q565(float c, int bits) { int m = (1 << bits) - 1; c = c < 0 ? 0 : c > 1 ? 1 : c; return (int)(c * m + .5f); }
static void mk_env(int n) {
    en = n;
    for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) {
        V c = {0, 0, 0};
        for (int k = 0; k < 16; k++) {
            float u = (x + (k % 4 + .5f) / 4) / n, v = (y + (k / 4 + .5f) / 4) / n;
            V r = unsph(u, v), h = norm(add(r, (V){0, 0, -1})); // the normal that sends the eye there
            V e = tint(env(r), powf(1 - fminf(1, fabsf(h.z)), 3));
            c = add(c, mul(ice ? add(mul(e, .62f), (V){.03f, .10f, .17f}) : e, 1 / 16.f));
        }
        emap[y][x][0] = q565(c.x, 5) / 31.f; emap[y][x][1] = q565(c.y, 6) / 63.f; emap[y][x][2] = q565(c.z, 5) / 31.f;
    }
}
// ---- 250 directions
static V   dirs[256];
static int nd = 250;
static void mk_dirs(int half) {
    for (int i = 0; i < nd; i++) {
        float z = half ? .12f - 1.12f * (i + .5f) / nd : 1 - 2 * (i + .5f) / nd, a = i * 2.39996323f, r = sqrtf(1 - z * z);
        dirs[i] = (V){r * cosf(a), r * sinf(a), z};
    }
}
static const int B4[16] = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};
static int near_dir(V n, int x, int y, float spread) {
    float j = (B4[(y & 3) * 4 + (x & 3)] + .5f) / 16 - .5f, k = (B4[(x + 1 & 3) * 4 + (y + 2 & 3)] + .5f) / 16 - .5f;
    V t = norm(fabsf(n.y) < .9f ? crs(n, (V){0, 1, 0}) : crs(n, (V){1, 0, 0})), b = crs(n, t);
    n = norm(add(n, add(mul(t, j * spread), mul(b, k * spread))));
    int best = 0; float bd = -9;
    for (int i = 0; i < nd; i++) { float d = dot(n, dirs[i]); if (d > bd) { bd = d; best = i; } }
    return best;
}
// ---- models
static P   *vt; static int (*tr)[3]; static int nt, nv;
static void model(int fine) {
    nt = nv = 0;
    if (!ice) { // a ring
        int nu = fine ? 240 : 20, nw = fine ? 96 : 8;
        for (int i = 0; i <= nu; i++) for (int j = 0; j <= nw; j++) {
            float a = 2 * PI * i / nu, b = 2 * PI * j / nw, k = fine ? 1 : 1.03f, r = 50 + 19 * k * cosf(b);
            vt[nv++] = (P){{r * cosf(a), r * sinf(a), 19 * k * sinf(b)}, {cosf(b) * cosf(a), cosf(b) * sinf(a), sinf(b)}, (float)i / nu, (float)j / nw};
        }
        for (int i = 0; i < nu; i++) for (int j = 0; j < nw; j++) {
            int a = i * (nw + 1) + j, b = a + nw + 1;
            tr[nt][0] = a; tr[nt][1] = b; tr[nt++][2] = b + 1; tr[nt][0] = a; tr[nt][1] = b + 1; tr[nt++][2] = a + 1;
        }
    } else { // a crystal: two rings of 7 corners and two points, flat faces
        V q[16]; int f[28][3], n = 0;
        for (int i = 0; i < 7; i++) {
            float a = 2 * PI * i / 7, r = 34 + 6 * sinf(i * 2.4f), s = 38 + 5 * cosf(i * 1.9f);
            q[i] = (V){r * cosf(a), 30 + 6 * sinf(i * 1.7f), r * sinf(a)}; q[7 + i] = (V){s * cosf(a + .2f), -26 + 5 * cosf(i * 2.1f), s * sinf(a + .2f)};
        }
        q[14] = (V){5, 74, 3}; q[15] = (V){-3, -72, -4};
        for (int i = 0; i < 7; i++) {
            int j = (i + 1) % 7;
            int g[4][3] = {{14, j, i}, {i, j, 7 + j}, {i, 7 + j, 7 + i}, {15, 7 + i, 7 + j}};
            memcpy(f[n], g, sizeof g); n += 4;
        }
        for (int i = 0; i < n; i++) {
            V a = q[f[i][0]], b = q[f[i][1]], c = q[f[i][2]], m = norm(crs(add(b, mul(a, -1)), add(c, mul(a, -1))));
            if (dot(m, add(a, add(b, c))) < 0) m = mul(m, -1);
            for (int k = 0; k < 3; k++) { vt[nv] = (P){q[f[i][k]], m, (i % 7 + (k == 1)) / 7.f, (i / 7 + (k == 2)) / 4.f}; tr[nt][k] = nv++; }
            nt++;
        }
    }
}
// ---- the backdrop: a dark wall with a glow, a soft shadow
static V back(float x, float y) {
    float dx = (x - 62) / 90, dy = (y - 50) / 80, g = expf(-(dx * dx + dy * dy) * 1.6f), s = expf(-(powf((x - 86) / 60, 2) + powf((y - 150) / 12, 2)));
    float l = sm(118, 160, y);
    V c = {.05f + .16f * g + .05f * l, .07f + .15f * g + .05f * l, .13f + .22f * g + .07f * l};
    return mul(c, 1 - .7f * s);
}
enum { REF, TRI, STORED, TEXN, FINE };
static V lut2[32][32];
static int fold = 1;
static float  zb[1280 * 1280], im[1280 * 1280][3];
static unsigned char mk[1280 * 1280];
static short  txn[64][128]; static int TU = 64, TV = 32;
static V      lut[256];
static long   npx, nsp, nvis; static int dither = 1;
static void raster(int mode, int ss) {
    int S = W * ss; static P t[200000]; static float sx[200000], sy[200000], su[200000], sv[200000];
    for (int i = 0; i < S * S; i++) { zb[i] = 1e9; mk[i] = 0; }
    for (int i = 0; i < nv; i++) {
        t[i] = vt[i]; t[i].p = rot(vt[i].p); t[i].n = rot(vt[i].n);
        float k = FOC / (t[i].p.z + ZC);
        sx[i] = (W / 2 + t[i].p.x * k) * ss; sy[i] = (W / 2 - t[i].p.y * k) * ss;
        if (mode != REF) { sx[i] = roundf(sx[i] * 16) / 16; sy[i] = roundf(sy[i] * 16) / 16; }
        sph(refl(t[i].p, t[i].n), su + i, sv + i);
        if (fold) { V e = norm((V){t[i].p.x, t[i].p.y, t[i].p.z + ZC}); float q = dot(t[i].n, e);
            if (q > 0) { float a = su[i] - .5f, b = .5f - sv[i], l = sqrtf(a * a + b * b) + 1e-6f, r2 = hypotf(t[i].n.x, t[i].n.y) + 1e-6f, g = (.5f + (.5f - fminf(.5f, l)));
                su[i] = .5f + t[i].n.x / r2 * g; sv[i] = .5f - t[i].n.y / r2 * g; } }
    }
    npx = nsp = nvis = 0;
    for (int k = 0; k < nt; k++) {
        int a = tr[k][0], b = tr[k][1], c = tr[k][2];
        float ar = (sx[b] - sx[a]) * (sy[c] - sy[a]) - (sx[c] - sx[a]) * (sy[b] - sy[a]);
        V fn = add(t[a].n, add(t[b].n, t[c].n)), pc = t[a].p; pc.z += ZC;
        V gn = crs(add(t[b].p, mul(t[a].p, -1)), add(t[c].p, mul(t[a].p, -1))); if (dot(gn, fn) < 0) gn = mul(gn, -1);
        if (dot(gn, pc) >= 0 || fabsf(ar) < 1e-6f) continue;
        nvis++;
        float x0 = fminf(sx[a], fminf(sx[b], sx[c])), x1 = fmaxf(sx[a], fmaxf(sx[b], sx[c])), y0 = fminf(sy[a], fminf(sy[b], sy[c])), y1 = fmaxf(sy[a], fmaxf(sy[b], sy[c]));
        for (int y = (int)fmaxf(0, floorf(y0)); y <= y1 && y < S; y++) { int hit = 0;
            for (int x = (int)fmaxf(0, floorf(x0)); x <= x1 && x < S; x++) {
                float px = x + .5f, py = y + .5f;
                float wb = ((px - sx[a]) * (sy[c] - sy[a]) - (sx[c] - sx[a]) * (py - sy[a])) / ar, wc = ((sx[b] - sx[a]) * (py - sy[a]) - (px - sx[a]) * (sy[b] - sy[a])) / ar, wa = 1 - wb - wc;
                if (wa < 0 || wb < 0 || wc < 0) continue;
                hit = 1; npx++;
                float z = wa * t[a].p.z + wb * t[b].p.z + wc * t[c].p.z; int o = y * S + x;
                if (z >= zb[o]) continue;
                zb[o] = z; mk[o] = 1;
                V col;
                if (mode == REF || mode == STORED || mode == FINE) {
                    V p = add(mul(t[a].p, wa), add(mul(t[b].p, wb), mul(t[c].p, wc))), n = norm(add(mul(t[a].n, wa), add(mul(t[b].n, wb), mul(t[c].n, wc))));
                    col = surf(p, n);
                    if (mode == FINE) { float j = (B4[(y & 3) * 4 + (x & 3)] + .5f) / 16 - .5f, k = (B4[(x + 1 & 3) * 4 + (y + 2 & 3)] + .5f) / 16 - .5f;
                        int a = (int)(16 + n.x * 16 + j * .9f), b = (int)(16 + n.y * 16 + k * .9f); col = lut2[b < 0 ? 0 : b > 31 ? 31 : b][a < 0 ? 0 : a > 31 ? 31 : a]; }
                    if (mode == STORED) col = lut[near_dir(n, x, y, .16f)];
                } else if (mode == TRI) {
                    float u = (wa * su[a] + wb * su[b] + wc * su[c]) * en, v = (wa * sv[a] + wb * sv[b] + wc * sv[c]) * en;
                    if (dither) { static const float du[4] = {.25f, .5f, .75f, 0}, dv[4] = {0, .75f, .5f, .25f}; int q = (y & 1) * 2 + (x & 1); u += du[q] - .375f; v += dv[q] - .375f; }
                    int iu = u < 0 ? 0 : u >= en ? en - 1 : (int)u, iv = v < 0 ? 0 : v >= en ? en - 1 : (int)v;
                    col = (V){emap[iv][iu][0], emap[iv][iu][1], emap[iv][iu][2]};
                } else {
                    float u = (wa * t[a].u + wb * t[b].u + wc * t[c].u) * TU, v = (wa * t[a].v + wb * t[b].v + wc * t[c].v) * TV;
                    if (dither) { static const float du[4] = {.25f, .5f, .75f, 0}, dv[4] = {0, .75f, .5f, .25f}; int q = (y & 1) * 2 + (x & 1); u += du[q] - .375f; v += dv[q] - .375f; }
                    col = lut[txn[((int)floorf(v) + TV) % TV][((int)floorf(u) + TU) % TU]];
                }
                im[o][0] = col.x; im[o][1] = col.y; im[o][2] = col.z;
            }
            nsp += hit;
        }
    }
}
static float out[W][W][3];
static void resolve(int ss, unsigned char *cov) { // cov: the edge's coverage for ss 1
    for (int y = 0; y < W; y++) for (int x = 0; x < W; x++) {
        V c = {0, 0, 0}, bk = back(x + .5f, y + .5f);
        if (!cov) {
            for (int j = 0; j < ss; j++) for (int i = 0; i < ss; i++) {
                int o = (y * ss + j) * W * ss + x * ss + i; V p = mk[o] ? (V){im[o][0], im[o][1], im[o][2]} : bk;
                p.x = fminf(p.x, 1); p.y = fminf(p.y, 1); p.z = fminf(p.z, 1); c = add(c, p);
            }
            c = mul(c, 1.f / (ss * ss));
            out[y][x][0] = c.x; out[y][x][1] = c.y; out[y][x][2] = c.z;
        } else {
            int o = y * W + x; float a = cov[o] / 8.f; int s = mk[o] ? o : -1;
            if (s < 0 && a > 0) { static const int dx[8] = {-1, 1, 0, 0, -1, 1, -1, 1}, dy[8] = {0, 0, -1, 1, -1, -1, 1, 1};
                for (int k = 0; k < 8 && s < 0; k++) { int X = x + dx[k], Y = y + dy[k]; if (X >= 0 && Y >= 0 && X < W && Y < W && mk[Y * W + X]) s = Y * W + X; } }
            if (s < 0) a = 0;
            float f[3] = {bk.x, bk.y, bk.z};
            for (int k = 0; k < 3; k++) out[y][x][k] = q565(s >= 0 ? f[k] * (1 - a) + fminf(im[s][k], 1) * a : f[k], k == 1 ? 6 : 5) / (k == 1 ? 63.f : 31.f);
        }
    }
}
static unsigned char cv[W * W];
static void coverage(int mode) { // 4 x 4 samples of the outline, in eighths
    raster(mode, 4);
    for (int y = 0; y < W; y++) for (int x = 0; x < W; x++) { int n = 0; for (int k = 0; k < 16; k++) n += mk[(y * 4 + k / 4) * W * 4 + x * 4 + k % 4]; cv[y * W + x] = (unsigned char)((n + 1) / 2); }
}
static void save(const char *f) { FILE *h = fopen(f, "wb"); fprintf(h, "P6 %d %d 255\n", W, W); for (int i = 0; i < W * W * 3; i++) { float c = ((float *)out)[i]; fputc((int)(fminf(1, fmaxf(0, c)) * 255 + .5f), h); } fclose(h); }
static float buf[5][W * W * 3], prev[5][W * W * 3];
static void pose(float t) { if (ice) rotm(.25f + .1f * sinf(t), t, .18f); else rotm(.95f + .2f * sinf(t * .7f), .35f * sinf(t), t); }
static void luts(int obj, float t, float t0) { // obj: directions of the model (turned now); else: as stored in pose t0, turned on by the rest
    float M1[9], M0[9]; pose(t0); memcpy(M0, M, sizeof M); pose(t); memcpy(M1, M, sizeof M);
    for (int i = 0; i < nd; i++) {
        V n = dirs[i];
        if (!obj) { memcpy(M, M0, sizeof M); n = (V){M[0] * n.x + M[3] * n.y + M[6] * n.z, M[1] * n.x + M[4] * n.y + M[7] * n.z, M[2] * n.x + M[5] * n.y + M[8] * n.z}; memcpy(M, M1, sizeof M); }
        n = rot(n); V c = surf((V){0, 0, -10}, n);
        lut[i] = (V){q565(c.x, 5) / 31.f, q565(c.y, 6) / 63.f, q565(c.z, 5) / 31.f};
    }
}
static void luts2(float t, float t0) { // the stored picture holds the direction as 5 + 5 bits: one colour for each, turned on by the rest
    float M1[9], M0[9]; pose(t0); memcpy(M0, M, sizeof M); pose(t); memcpy(M1, M, sizeof M);
    for (int b = 0; b < 32; b++) for (int a = 0; a < 32; a++) {
        V n = {(a - 15.5f) / 16, (b - 15.5f) / 16, 0}; float q = n.x * n.x + n.y * n.y; if (q > 1) { n.x /= sqrtf(q); n.y /= sqrtf(q); q = 1; } n.z = -sqrtf(1 - q);
        n = (V){M0[0] * n.x + M0[3] * n.y + M0[6] * n.z, M0[1] * n.x + M0[4] * n.y + M0[7] * n.z, M0[2] * n.x + M0[5] * n.y + M0[8] * n.z};
        memcpy(M, M1, sizeof M); n = rot(n); V c = surf((V){0, 0, -10}, n); lut2[b][a] = (V){q565(c.x, 5) / 31.f, q565(c.y, 6) / 63.f, q565(c.z, 5) / 31.f};
    }
}
#ifndef R3_NO_MAIN
int main(int ac, char **av) {
    const char *d = av[1]; char f[300]; (void)ac;
    vt = malloc(sizeof(P) * 200000); tr = malloc(sizeof(int) * 3 * 200000);
    static const char *nm[5] = {"ideal", "A triangles, 32x32 reflection", "B stored picture, 5+5 bit directions", "B with 250 directions", "C triangles, stored directions"};
    for (ice = 0; ice < 2; ice++) {
        double err[5] = {0}, mot[5] = {0}; long cnt[3] = {0}; mk_env(32); int F = 8;
        mk_dirs(0); model(1);
        for (int y = 0; y < TV; y++) for (int x = 0; x < TU; x++) { // the model's own directions as a texture
            V n; if (!ice) { float a = 2 * PI * (x + .5f) / TU, b = 2 * PI * (y + .5f) / TV; n = (V){cosf(b) * cosf(a), cosf(b) * sinf(a), sinf(b)}; }
            else { int k = (x * 7 / TU) + 7 * (y * 4 / TV); n = vt[tr[k % nt][0]].n; }
            txn[y][x] = (short)near_dir(n, x, y, ice ? 0.f : .22f);
        }
        for (int i = 0; i < F; i++) {
            float t = .9f + i * .006f, step = 2 * PI / 64, t0 = floorf(t / step + .5f) * step;
            for (int m = 0; m < 5; m++) {
                if (m == 0) { model(1); pose(t); raster(REF, 6); resolve(6, 0); }
                if (m == 2) { luts2(t, t0); model(1); pose(t0); coverage(REF); raster(FINE, 1); resolve(1, cv); }
                if (m == 1) { model(0); pose(t); coverage(TRI); dither = m == 1; raster(TRI, 1); dither = 1; resolve(1, cv); if (m == 1) { cnt[0] += nvis; cnt[1] += nsp; cnt[2] += npx; } }
                if (m == 3) { mk_dirs(1); luts(0, t, t0); model(1); pose(t0); coverage(REF); raster(STORED, 1); resolve(1, cv); }
                if (m == 4) { mk_dirs(0); luts(1, t, t); model(0); pose(t); coverage(TRI); raster(TEXN, 1); resolve(1, cv); }
                memcpy(buf[m], out, sizeof out);
                if (i == 0) { sprintf(f, "%s/%d_%d.ppm", d, ice, m); save(f); }
                double e = 0, g = 0;
                for (int k = 0; k < W * W * 3; k++) { double a = buf[m][k] - buf[0][k]; e += a * a; if (i) { double b = (buf[m][k] - prev[m][k]) - (buf[0][k] - prev[0][k]); g += b * b; } }
                err[m] += e / (W * W * 3); mot[m] += g / (W * W * 3);
            }
            memcpy(prev, buf, sizeof buf);
        }
        printf("%s: %ld triangles seen, %ld spans, %ld pixels (%.1f a span)\n", ice ? "crystal" : "ring", cnt[0] / F, cnt[1] / F, cnt[2] / F, (double)cnt[2] / cnt[1]);
        for (int m = 1; m < 5; m++) printf("  %-34s error %5.2f  flicker while turning slowly %5.2f  (of 255)\n", nm[m], 255 * sqrt(err[m] / F), 255 * sqrt(mot[m] / (F - 1)));
    }
    return 0;
}
#endif
