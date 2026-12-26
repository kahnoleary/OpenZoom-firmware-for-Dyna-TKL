// SPDX-License-Identifier: GPL-3.0-or-later
// PC only: the renderer's own code (r3d.h) against the ideal picture.   check FOLDER [corners round the ring] [round its tube]
#include "scene.h"
static uint16_t line[W], bk[W][W];
static float    want[W][W][3], got[W][W][3], w0[W][W][3], g0[W][W][3];
static long     n_act, n_face, n_most;
static void draw(int ob, const int16_t *m, float o[W][W][3]) {
    sh_take((uint32_t)ob, sc_pics); memcpy(sh_obj[0].turn, m, 18);
    r3_corners(sh_obj, 1, W * 8, W * 8);
    r3_faces();
    n_face += r3.faces;
    for (int x = 0; x < W; x++) {
        for (int y = 0; y < W; y++) line[y] = bk[x][y];
        if (x >= r3.y0 && x < r3.y1) r3_line((uint32_t)x, line, W);
        long a = 0; for (uint32_t i = r3.list; i; i = R3_ACT_OF(i)->next) a++;
        n_act += a; n_most = a > n_most ? a : n_most;
        for (int y = 0; y < W; y++) { o[y][x][0] = (line[y] >> 11) / 31.f; o[y][x][1] = (line[y] >> 5 & 63) / 63.f; o[y][x][2] = (line[y] & 31) / 31.f; }
    }
}
int main(int ac, char **av) {
    char f[300]; if (ac > 3) { sc_nu = atoi(av[2]); sc_nw = atoi(av[3]); }
    scene_make();
    for (int x = 0; x < W; x++) for (int y = 0; y < W; y++) bk[x][y] = pack565(back(x + .5f, y + .5f));
    for (ice = 0; ice < 2; ice++) {
        double e = 0, g = 0, eo = 0; int F = 0; n_act = n_face = n_most = 0;
        for (int q = 0; q < 6; q++) for (int i = 0; i < 4; i++, F++) { // six places on the way round, four slow steps at each
            int16_t m[9];
            model(1); pose(.9f + q * 1.05f + i * .006f); raster(REF, 6); resolve(6, 0); memcpy(want, out, sizeof out);
            sc_matrix(m); draw(ice, m, got);
            if (i == 0) { memcpy(out, got, sizeof out); sprintf(f, "%s/a%d_%d.ppm", av[1], ice, q); save(f); memcpy(out, want, sizeof out); sprintf(f, "%s/i%d_%d.ppm", av[1], ice, q); save(f); }
            for (int k = 0; k < W * W * 3; k++) { double a = ((float *)got)[k] - ((float *)want)[k]; e += a * a; if (i) { double b = a - (((float *)g0)[k] - ((float *)w0)[k]); g += b * b; } }
            memcpy(w0, want, sizeof want); memcpy(g0, got, sizeof got);
        }
        (void)eo;
        printf("%-8s error %5.2f  flicker %5.2f of 255 | %d corners, %d faces, %ld seen, %ld spans, at most %ld in a line, dropped %d\n", ice ? "crystal" : "ring", 255 * sqrt(e / F / (W * W * 3)),
               255 * sqrt(g / (F * 3 / 4) / (W * W * 3)), sc_model[ice].corners, sc_model[ice].faces, n_face / F, n_act / F, n_most, r3.dropped);
    }
    // the scene of five: ours beside the ideal one, still and in motion (four pictures 1/60 s apart at each of four moments)
    static uint8_t grid[81][44][3]; static uint16_t l[SH_W]; static float own[SH_W][SH_H][3], own0[SH_W][SH_H][3], id0[SH_W][SH_H][3];
    static const int16_t cam[9] = {16384, 0, 0, 0, 16110, 2979, 0, -2979, 16110}; double e = 0, g = 0; int F = 0; n_act = n_face = n_most = 0;
    for (int x = 0; x < 81; x++) for (int y = 0; y < 44; y++) { V v = back((x * 4 + .5f) / 2, (y * 4 + .5f) * 160 / 172); grid[x][y][0] = (uint8_t)lrintf(v.x * 255); grid[x][y][1] = (uint8_t)lrintf(v.y * 255); grid[x][y][2] = (uint8_t)lrintf(v.z * 255); }
    sh_take(SH_SCENE, sc_pics);
    for (int q = 0; q < 4; q++) for (int i = 0; i < 4; i++, F++) {
        sh_scene((uint32_t)(1000 + q * 2300 + i * 1000 / 60), cam);
        r3_corners(sh_obj, sh_objects, SH_CX, SH_CY); r3_faces(); n_face += r3.faces;
        for (int x = 0; x < SH_H; x++) {
            sh_back(&grid[0][0][0], (uint32_t)x, l);
            if (x >= r3.y0 && x < r3.y1) r3_line((uint32_t)x, l, SH_W);
            long a = 0; for (uint32_t k = r3.list; k; k = R3_ACT_OF(k)->next) a++;
            n_act += a; n_most = a > n_most ? a : n_most;
            for (int y = 0; y < SH_W; y++) { own[y][x][0] = (l[y] >> 11) / 31.f; own[y][x][1] = (l[y] >> 5 & 63) / 63.f; own[y][x][2] = (l[y] & 31) / 31.f; }
        }
        ideal();
        for (int k = 0; k < SH_W * SH_H * 3; k++) { double a = ((float *)own)[k] - ((float *)id_out)[k]; e += a * a; if (i) { double b = a - (((float *)own0)[k] - ((float *)id0)[k]); g += b * b; } }
        memcpy(own0, own, sizeof own); memcpy(id0, id_out, sizeof id0);
        for (int w = 0; w < 2 && !i; w++) {
            sprintf(f, "%s/%c2_%d.ppm", av[1], "ai"[w], q); FILE *h = fopen(f, "wb"); if (!h) return 1; fprintf(h, "P6 %d %d 255\n", SH_H, SH_W);
            for (int k = 0; k < SH_W * SH_H * 3; k++) fputc((int)(fminf(1, (w ? (float *)id_out : (float *)own)[k]) * 255 + .5f), h);
            fclose(h);
        }
    }
    int nc = 0, nf = 0; for (uint32_t i = 0; i < sh_objects; i++) nc += sh_obj[i].model->corners, nf += sh_obj[i].model->faces;
    printf("%-8s error %5.2f  flicker %5.2f of 255 | %d corners, %d faces, %ld seen, %ld spans, at most %ld in a line, dropped %d\n", "scene", 255 * sqrt(e / F / (SH_W * SH_H * 3)),
           255 * sqrt(g / (F * 3 / 4) / (SH_W * SH_H * 3)), nc, nf, n_face / F, n_act / F, n_most, r3.dropped);
    return 0;
}
