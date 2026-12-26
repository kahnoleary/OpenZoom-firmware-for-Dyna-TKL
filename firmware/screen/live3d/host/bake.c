// SPDX-License-Identifier: GPL-3.0-or-later
// PC only: writes the test objects as a header for the firmware, and what the renderer must draw with them.   bake r3d_data.h expected.bin back.bin
// expected.bin: for each way of R3_FOUR, picture and pose (r3d_show.h): y0, y1 (16 bits each), SH_H lines of SH_W pixels on 0x1082.
static int four;
#define R3_FOUR four
#include "scene.h"
#include "../r3d_loops.h"
#define R3D_FLASH
#include "../r3d_test.h"
static const r3_loop loops[] = R3_LOOPS;
static const int16_t poses = 4;
static uint32_t sum_line(uint32_t h, const uint16_t *p) { for (int i = 0; i < SH_W; i++) h = (h ^ p[i]) * 16777619u; return h; }
int main(int ac, char **av) {
    if (ac < 4) return 1;
    scene_make(); sc_poses();
    FILE *h = fopen(av[1], "wb"), *e = fopen(av[2], "wb");
    fprintf(h, "// SPDX-License-Identifier: GPL-3.0-or-later\n// Made by host/bake.c. Do not edit.\n#pragma once\n");
    for (int o = 0; o < SC_N; o++) {
        struct r3_model *m = &sc_model[o];
        fprintf(h, "static const struct r3_corner r3d_corner%d[%d] R3D_FLASH = {\n", o, m->corners);
        for (int i = 0; i < m->corners; i++) { const struct r3_corner *c = m->corner + i; fprintf(h, "    {0x%08Xu, 0x%08Xu},\n", c->a, c->b); }
        fprintf(h, "};\nstatic const struct r3_face r3d_face%d[%d] R3D_FLASH = {\n", o, m->faces);
        for (int i = 0; i < m->faces; i++) { const struct r3_face *f = m->face + i; fprintf(h, "    {{%d, %d, %d, %d}, {%d, %d, %d, %d}},\n", f->c[0], f->c[1], f->c[2], f->c[3], f->next[0], f->next[1], f->next[2], f->next[3]); }
        fprintf(h, "};\n");
        if (m->normal) {
            fprintf(h, "static const uint32_t r3d_normal%d[%d] R3D_FLASH = {", o, m->faces);
            for (int i = 0; i < m->faces; i++) fprintf(h, "%s0x%06Xu,", i % 12 ? " " : "\n    ", m->normal[i]);
            fprintf(h, "\n};\n");
        }
    }
    for (int o = 0; o < 3; o++) {
        fprintf(h, "static const uint16_t r3d_pic%d[%d] R3D_FLASH = {", o, (int)R3_PIC);
        for (unsigned i = 0; i < R3_PIC; i++) fprintf(h, "%s0x%04X,", i % 16 ? " " : "\n    ", sc_pic[o][i]);
        fprintf(h, "\n};\n");
    }
    fprintf(h, "static const struct r3_model r3d_model[%d] R3D_FLASH = {\n", SC_N);
    for (int o = 0; o < SC_N; o++) {
        char q[20] = "0"; if (sc_model[o].normal) sprintf(q, "r3d_normal%d", o);
        fprintf(h, "    {r3d_corner%d, r3d_face%d, %s, %d, %d, %d, 0},\n", o, o, q, sc_model[o].corners, sc_model[o].faces, sc_model[o].convex);
    }
    fprintf(h, "};\n");
    char ss[4000] = "";
    // every picture three times: worked out at every fourth pixel where the reflection is enlarged (what is meant to be used), nowhere, everywhere
    static const int limit[3] = {1024, 1, 32768};
    for (int k = 0; k < 3; k++) for (int o = 0; o < SH_N; o++) for (int q = 0; q < poses; q++) {
        four = limit[k];
        static uint16_t l[SH_H][SH_W];
        sh_take((uint32_t)o, sc_pics); sh_test((uint32_t)o, (uint32_t)q);
        r3_corners(sh_obj, sh_objects, SH_CX, SH_CY); r3_faces();
        uint32_t s = 2166136261u;
        for (int x = 0; x < SH_H; x++) {
            for (int y = 0; y < SH_W; y++) l[x][y] = 0x1082;
            if (x >= r3.y0 && x < r3.y1) { r3_line((uint32_t)x, l[x], SH_W); s = sum_line(s, l[x]); }
        }
        uint16_t yy[2] = {r3.y0, r3.y1}; fwrite(yy, 2, 2, e); fwrite(l, 2, SH_W * SH_H, e);
        sprintf(ss + strlen(ss), "%s0x%08Xu", q ? ", " : o ? "}, {" : k ? "}}, {{" : "{{", s);
    }
    strcat(ss, "}}");
    if (r3.dropped) { fprintf(stderr, "dropped: %d\n", r3.dropped); return 1; }
    fprintf(h, "// Four poses for the ring and the crystal; and the FNV-1a sum over the lines each picture of r3d_show.h covers, on 0x1082, as the PC draws them.\n");
    fprintf(h, "static const int16_t r3d_pose[%d][9] R3D_FLASH = {", 2 * poses);
    for (int o = 0; o < 2 * poses; o++) for (int i = 0; i < 9; i++) fprintf(h, "%s%d%s", i ? ", " : o ? ", {" : "{", r3d_pose[o][i], i == 8 ? "}" : "");
    fprintf(h, "};\nstatic const uint32_t r3d_sum[3][%d][%d] R3D_FLASH = {%s};\n", SH_N, poses, ss);
    // the loops, with the ring's picture and the numbers of its first 64 pixels as directions
    fprintf(h, "// What the inner loops must give (r3d_test.h).\nstatic const uint32_t r3d_loop_sum[%d] R3D_FLASH = {", LP_N);
    for (int k = 0; k < LP_N; k++) {
        static uint16_t num[64], line[L3_LINE]; int direct = k >= LP_B_C;
        uint32_t s = 1, sum = L3_SUM0;
        for (int i = 0; i < 64; i++) num[i] = sc_pic[0][i] & 1023;
        for (uint32_t l = 0; l < L3_LENGTHS; l++) for (uint32_t r = 0; r < L3_RUNS; r++) {
            struct l3_span q = l3_next(&s, direct);
            for (uint32_t i = 0; i < L3_LINE; i++) line[i] = 0x1082;
            if (direct) for (int i = 0; i < l3_length[l]; i++) line[q.at + i] = sc_pic[0][num[i]];
            else if (k) loops[k](line + q.at, l3_length[l], q.uv, q.a, q.b, sc_pic[0]);
            for (uint32_t i = 0; i < L3_LINE; i++) sum = L3_SUM(sum, line[i]);
        }
        fprintf(h, "%s0x%08Xu", k ? ", " : "", sum);
    }
    fprintf(h, "};\n");
    FILE *k = fopen(av[3], "wb");
    for (int x = 0; x < 81; x++) for (int y = 0; y < 44; y++) { // sh_back
        V v = back((x * 4 + .5f) / 2, (y * 4 + .5f) * 160 / 172); uint8_t c[3] = {(uint8_t)lrintf(v.x * 255), (uint8_t)lrintf(v.y * 255), (uint8_t)lrintf(v.z * 255)}; fwrite(c, 1, 3, k);
    }
    fclose(k);
    fclose(h); fclose(e);
    return 0;
}
