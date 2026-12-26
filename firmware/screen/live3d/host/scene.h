// SPDX-License-Identifier: GPL-3.0-or-later
// PC only: the two test objects and their reflection pictures in the renderer's format, made from the ideal renderer (design_preview.c).
#pragma once
#define R3_NO_MAIN
#include "design_preview.c"
#include "../r3d.h"

#define SC_N 6 // the ring, the crystal; for the scene: a ring with fewer corners, a ball, a cube, a gem
static struct r3_corner sc_corner[SC_N][512];
static struct r3_face   sc_face[SC_N][R3_MAXF];
static uint32_t         sc_normal[SC_N][R3_MAXF];
static struct r3_model  sc_model[SC_N];
static uint16_t         sc_pic[3][R3_PIC]; // brass, ice, and a sheet of four: ice, red, steel, jade
static const float      sc_calm = 50; // of 255: a texel that differs less than this from all its neighbours is not mixed (docs/screen-3d-results.md)
static int              sc_nu = 15, sc_nw = 8;

static uint16_t pack565(V c) { return (uint16_t)(q565(c.x, 5) << 11 | q565(c.y, 6) << 5 | q565(c.z, 5)); }
static int      same(const struct r3_corner *a, const struct r3_corner *b) { return !((a->a ^ b->a) & 0xFFFFFF) && !((a->b ^ b->b) & 0xFFF); }

static V        corner_at(const struct r3_corner *c) { return (V){R3_BITS(c->a, 0, 12), R3_BITS(c->a, 12, 12), R3_BITS(c->b, 0, 12)}; }
static V        normal_at(const struct r3_corner *c) { return (V){R3_BITS(c->a, 24, 8), R3_BITS(c->b, 12, 8), R3_BITS(c->b, 24, 8)}; }
static int      sc_quads = 1;

static void sc_ring(int nu, int nw) { // the coarse ring, its corners a little outside the round one, so that the outline is right on average
    nt = nv = 0;
    float ku = 1.f / sqrtf(cosf(PI / nu)), kw = 1.f / sqrtf(cosf(PI / nw));
    for (int i = 0; i < nu; i++) for (int j = 0; j < nw; j++) {
        float a = 2 * PI * (i + (j & 1) * .5f) / nu, b = 2 * PI * j / nw, r = (50 + 19 * kw * cosf(b)) * (cosf(b) > 0 ? ku : 1);
        vt[nv++] = (P){{r * cosf(a), r * sinf(a), 19 * kw * sinf(b)}, {cosf(b) * cosf(a), cosf(b) * sinf(a), sinf(b)}, 0, 0};
    }
    for (int i = 0; i < nu; i++) for (int j = 0; j < nw; j++) {
        int j1 = (j + 1) % nw, i1 = (i + 1) % nu, a = i * nw + j, b = i1 * nw + j, c = i * nw + j1, d = i1 * nw + j1;
        if (j & 1 && j1 == (j + 1)) { tr[nt][0] = a; tr[nt][1] = b; tr[nt++][2] = d; tr[nt][0] = a; tr[nt][1] = d; tr[nt++][2] = c; }
        else { tr[nt][0] = a; tr[nt][1] = b; tr[nt++][2] = c; tr[nt][0] = b; tr[nt][1] = d; tr[nt++][2] = c; }
    }
}

static void sc_quad(int a, int b, int c, int d) { tr[nt][0] = a; tr[nt][1] = b; tr[nt++][2] = c; tr[nt][0] = a; tr[nt][1] = c; tr[nt++][2] = d; }
static void sc_ball(int n, float r) { // a cube's sides cut into n x n, blown up
    nt = nv = 0;
    for (int f = 0; f < 6; f++) {
        for (int i = 0; i <= n; i++) for (int j = 0; j <= n; j++) {
            float u = tanf((2.f * i / n - 1) * PI / 4), v = tanf((2.f * j / n - 1) * PI / 4), s = f & 1 ? -1 : 1; V d = f < 2 ? (V){s, u, v} : f < 4 ? (V){u, s, v} : (V){u, v, s};
            d = norm(d); vt[nv++] = (P){mul(d, r), d, 0, 0};
        }
        for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) { int a = nv - (n + 1) * (n + 1) + i * (n + 1) + j; sc_quad(a, a + 1, a + n + 2, a + n + 1); }
    }
}
static void sc_flat(const V *q, const int (*f)[4], int n) { // each side with its own corners and direction
    nt = nv = 0;
    for (int i = 0; i < n; i++) {
        V a = q[f[i][0]], m = norm(crs(add(q[f[i][1]], mul(a, -1)), add(q[f[i][2]], mul(a, -1)))); if (dot(m, a) < 0) m = mul(m, -1);
        for (int k = 0; k < 4; k++) vt[nv++] = (P){q[f[i][k]], m, 0, 0};
        if (f[i][2] == f[i][3]) { tr[nt][0] = nv - 4; tr[nt][1] = nv - 3; tr[nt++][2] = nv - 2; } else sc_quad(nv - 4, nv - 3, nv - 2, nv - 1);
    }
}
// The mesh of model i: as the renderer gets it, or as fine as it ought to look.
static void sc_mesh(int i, int fine) {
    int was = ice;
    if (!vt) { vt = malloc(sizeof(P) * 200000); tr = malloc(sizeof(int) * 3 * 200000); }
    ice = i == 1;
    if (i == 1 || (fine && (!i || i == 2))) model(fine);
    else if (!i) sc_ring(sc_nu, sc_nw);
    else if (i == 2) sc_ring(13, 8);
    else if (i == 3) sc_ball(fine ? 32 : 2, fine ? 14 : 14.6f);
    else if (i == 4) {
        V q[8]; for (int k = 0; k < 8; k++) q[k] = (V){k & 1 ? 13 : -13, k & 2 ? 13 : -13, k & 4 ? 13 : -13};
        static const int f[6][4] = {{0, 1, 3, 2}, {4, 5, 7, 6}, {0, 1, 5, 4}, {2, 3, 7, 6}, {0, 2, 6, 4}, {1, 3, 7, 5}}; sc_flat(q, f, 6);
    } else {
        static const V q[6] = {{0, 23, 0}, {0, -23, 0}, {15, 2, 0}, {0, 2, 15}, {-15, 2, 0}, {0, 2, -15}};
        static const int f[8][4] = {{0, 2, 3, 3}, {0, 3, 4, 4}, {0, 4, 5, 5}, {0, 5, 2, 2}, {1, 2, 3, 3}, {1, 3, 4, 4}, {1, 4, 5, 5}, {1, 5, 2, 2}}; sc_flat(q, f, 8);
    }
    ice = was;
}
// What a material makes of the light it reflects. f: 0 seen head on .. 1 at a grazing angle
static V sc_look(int k, V e, float f) {
    if (k < 2) { int was = ice; ice = k; e = tint(e, f); ice = was; return k ? add(mul(e, .62f), (V){.03f, .10f, .17f}) : e; }
    if (k == 2) return (V){.30f + .55f * e.x, .02f + (.14f + .6f * f) * e.y, .03f + (.13f + .6f * f) * e.z};
    if (k == 3) return (V){.02f + .74f * e.x, .03f + .79f * e.y, .05f + .88f * e.z};
    return (V){.01f + (.16f + .6f * f) * e.x, .20f + .52f * e.y, .10f + (.34f + .5f * f) * e.z};
}
// A look as the picture of n x n texels at (x0, y0) of a sheet; the disc has a radius of 14/32 of it, what is outside repeats its rim.
static void sc_paint(uint16_t *pic, int x0, int y0, int n, int k) {
    static float col[33][33][3];
    for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) {
        V s = {0, 0, 0};
        for (int q = 0; q < 16; q++) {
            float u = .5f + (x + (q % 4 + .5f) / 4 - n / 2) / (n * .875f), v = .5f + (y + (q / 4 + .5f) / 4 - n / 2) / (n * .875f);
            V r = unsph(u, v), h = norm(add(r, (V){0, 0, -1})), e = sc_look(k, env(r), powf(1 - fminf(1, fabsf(h.z)), 3));
            e.x = fminf(e.x, 1); e.y = fminf(e.y, 1); e.z = fminf(e.z, 1);
            s = add(s, mul(e, 1 / 16.f));
        }
        pic[(y0 + y) * 32 + x0 + x] = pack565(s);
        col[y][x][0] = s.x; col[y][x][1] = s.y; col[y][x][2] = s.z;
    }
    for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) { // R3_CALM: like all its neighbours. The next green with that bit, up or down, so that nothing gets a tint
        float most = 0, g = col[y][x][1] * 63; uint16_t *p = pic + (y0 + y) * 32 + x0 + x;
        for (int j = y ? y - 1 : 0; j < n && j <= y + 1; j++) for (int i = x ? x - 1 : 0; i < n && i <= x + 1; i++)
            for (int c = 0; c < 3; c++) most = fmaxf(most, 255 * fabsf(col[y][x][c] - col[j][i][c]));
        int g6 = most <= sc_calm ? 2 * (int)floorf(g / 2) + 1 : 2 * (int)floorf((g + 1) / 2);
        *p = (uint16_t)((*p & ~0x7E0) | (g6 > 63 ? 62 : g6) << 5);
    }
    for (int i = 0; i < 33; i++) pic[1024 + i] = pic[i];
}

static void scene_make(void) {
    for (int o = 0; o < SC_N; o++) {
        int flat = o == 1 || o > 3; // each face has a direction of its own; the corners have none
        sc_mesh(o, 0);
        struct r3_corner *c = sc_corner[o]; struct r3_face *f = sc_face[o];
        static int at[2000]; int nc = 0;
        for (int i = 0, j; i < nv; i++) { // the same corner only once
            V n = flat ? (V){0, 0, 0} : vt[i].n;
            struct r3_corner q = R3_CORNER(lrintf(vt[i].p.x * 16), lrintf(vt[i].p.y * 16), lrintf(vt[i].p.z * 16), lrintf(n.x * 127), lrintf(n.y * 127), lrintf(n.z * 127));
            for (j = 0; j < nc && memcmp(c + j, &q, sizeof q); j++) {}
            if (j == nc) c[nc++] = q;
            at[i] = j;
        }
        static int t3[400][3], with[400]; static uint32_t dir[400]; int nf = 0;
        for (int i = 0; i < nt; i++) {
            int a = at[tr[i][0]], b = at[tr[i][1]], d = at[tr[i][2]]; V m = add(vt[tr[i][0]].n, add(vt[tr[i][1]].n, vt[tr[i][2]].n));
            V g = crs(add(corner_at(c + b), mul(corner_at(c + a), -1)), add(corner_at(c + d), mul(corner_at(c + a), -1)));
            if (dot(g, m) > 0) { int k = b; b = d; d = k; }
            t3[i][0] = a; t3[i][1] = b; t3[i][2] = d; with[i] = -1; m = vt[tr[i][0]].n;
            dir[i] = ((uint32_t)lrintf(m.x * 127) & 255u) | ((uint32_t)lrintf(m.y * 127) & 255u) << 8 | ((uint32_t)lrintf(m.z * 127) & 255u) << 16;
        }
        for (int i = 0; i < nt; i++) if (with[i] < 0) { // two triangles with a common edge make one face: the ring's and the ball's pairs, what lies in one plane
            int a = t3[i][0], b = t3[i][1], d = t3[i][2], e = d, j, k = 0;
            for (j = i + 1; j < (flat || !sc_quads ? nt : i + 2 - (i & 1)) && sc_quads; j++) if (with[j] < 0 && (!flat || dir[i] == dir[j])) {
                for (k = 0; k < 9; k++) if (t3[i][k / 3] == t3[j][(k % 3 + 1) % 3] && t3[i][(k / 3 + 1) % 3] == t3[j][k % 3]) break;
                if (k < 9) break;
            }
            if (sc_quads && j < nt && k < 9 && with[j] < 0) { // the shared edge from d to a
                a = t3[i][(k / 3 + 1) % 3]; b = t3[i][(k / 3 + 2) % 3]; d = t3[i][k / 3]; e = t3[j][(k % 3 + 2) % 3]; with[j] = i;
            }
            with[i] = i;
            sc_normal[o][nf] = dir[i];
            f[nf++] = (struct r3_face){{(uint8_t)a, (uint8_t)b, (uint8_t)d, (uint8_t)e}, {R3_NONE, R3_NONE, R3_NONE, R3_NONE}};
        }
        if (nc > 128 || nf > (int)R3_MAXF) { fprintf(stderr, "object %d: %d corners, %d faces\n", o, nc, nf); exit(1); }
        for (int i = 0; i < nf; i++) for (int e = 0; e < 4; e++) for (int j = 0; j < nf; j++) for (int g = 0; g < 4; g++)
            if (i != j && f[i].c[e] != f[i].c[(e + 1) % 4] && same(c + f[i].c[e], c + f[j].c[(g + 1) % 4]) && same(c + f[i].c[(e + 1) % 4], c + f[j].c[g]))
                f[i].next[e] = (uint8_t)(2 * j + (g > 1 && f[j].c[2] != f[j].c[3]));
        for (int i = 0; i < nf; i++) for (int e = 0; e < 4; e++) if (f[i].next[e] == R3_NONE && f[i].c[e] != f[i].c[(e + 1) % 4]) fprintf(stderr, "object %d: face %d has an open edge\n", o, i);
        sc_model[o] = (struct r3_model){c, f, flat ? sc_normal[o] : 0, (uint16_t)nc, (uint16_t)nf, (uint8_t)(o == 1 || o > 2), 0};
    }
    sc_paint(sc_pic[0], 0, 0, 32, 0); sc_paint(sc_pic[1], 0, 0, 32, 1);
    for (int k = 0; k < 4; k++) sc_paint(sc_pic[2], k % 2 * 16, k / 2 * 16, 16, k + 1);
}
static void sc_matrix(int16_t *m) { for (int i = 0; i < 9; i++) m[i] = (int16_t)lrintf(M[i] * 16384); }

// The scene of r3d_show.h, for the PC: the same names as in r3d_data.h
#ifndef R3D_FLASH
#define R3D_FLASH
#endif
#define r3d_model sc_model
static int16_t r3d_pose[8][9];
static const uint16_t *const sc_pics[3] = {sc_pic[0], sc_pic[1], sc_pic[2]};
#include "../r3d_camera.h"
#include "../r3d_show.h"
static void sc_poses(void) { for (int o = 0; o < 2; o++) for (int q = 0; q < 4; q++) { ice = o; pose(.9f + q * 1.6f); sc_matrix(r3d_pose[4 * o + q]); } }

// The ideal picture of sh_obj: fine meshes, the exact colour, 16 places a pixel. Upright: pic[y][x].
static float id_out[SH_W][SH_H][3];
static void ideal(void) {
    enum { SS = 4, X = SH_H * SS, Y = SH_W * SS };
    static float zz[Y][X], cc[Y][X][3], sx[40000], sy[40000]; static P t[40000];
    for (int y = 0; y < Y; y++) for (int x = 0; x < X; x++) { V b = back((x + .5f) / SS / 2, (y + .5f) / SS * 160 / 172); zz[y][x] = 1e9; cc[y][x][0] = b.x; cc[y][x][1] = b.y; cc[y][x][2] = b.z; }
    for (uint32_t o = 0; o < sh_objects; o++) {
        const struct r3_object *q = sh_obj + o; int m = (int)(q->model - sc_model), look = m == 1 ? 1 : m > 2 ? m - 1 : 0; float k = q->size / 256.f;
        sc_mesh(m, 1);
        for (int i = 0; i < 9; i++) M[i] = q->turn[i] / 16384.f;
        for (int i = 0; i < nv; i++) {
            t[i].p = add(mul(rot(vt[i].p), k), (V){q->x / 16.f, q->y / 16.f, q->z / 16.f}); t[i].n = rot(vt[i].n);
            float f = FOC / (t[i].p.z + ZC); sx[i] = (SH_H / 2 + t[i].p.x * f) * SS; sy[i] = (SH_W / 2 - t[i].p.y * f) * SS;
        }
        for (int i = 0; i < nt; i++) {
            int a = tr[i][0], b = tr[i][1], c = tr[i][2]; float ar = (sx[b] - sx[a]) * (sy[c] - sy[a]) - (sx[c] - sx[a]) * (sy[b] - sy[a]);
            if (fabsf(ar) < 1e-6f) continue;
            float x0 = fminf(sx[a], fminf(sx[b], sx[c])), x1 = fmaxf(sx[a], fmaxf(sx[b], sx[c])), y0 = fminf(sy[a], fminf(sy[b], sy[c])), y1 = fmaxf(sy[a], fmaxf(sy[b], sy[c]));
            for (int y = (int)fmaxf(0, y0 - 1); y <= y1 && y < Y; y++) for (int x = (int)fmaxf(0, x0 - 1); x <= x1 && x < X; x++) {
                float px = x + .5f, py = y + .5f, wb = ((px - sx[a]) * (sy[c] - sy[a]) - (sx[c] - sx[a]) * (py - sy[a])) / ar, wc = ((sx[b] - sx[a]) * (py - sy[a]) - (px - sx[a]) * (sy[b] - sy[a])) / ar, wa = 1 - wb - wc;
                float z = wa * t[a].p.z + wb * t[b].p.z + wc * t[c].p.z;
                if (wa < 0 || wb < 0 || wc < 0 || z >= zz[y][x]) continue;
                zz[y][x] = z;
                V p = add(mul(t[a].p, wa), add(mul(t[b].p, wb), mul(t[c].p, wc))), n = norm(add(mul(t[a].n, wa), add(mul(t[b].n, wb), mul(t[c].n, wc)))), d = norm((V){p.x, p.y, p.z + ZC});
                V e = sc_look(look, env(refl(p, n)), powf(1 - fminf(1, fabsf(dot(d, n))), 3));
                cc[y][x][0] = fminf(1, e.x); cc[y][x][1] = fminf(1, e.y); cc[y][x][2] = fminf(1, e.z);
            }
        }
    }
    memset(id_out, 0, sizeof id_out);
    for (int y = 0; y < Y; y++) for (int x = 0; x < X; x++) for (int k = 0; k < 3; k++) id_out[y / SS][x / SS][k] += cc[y][x][k] / (SS * SS);
}
