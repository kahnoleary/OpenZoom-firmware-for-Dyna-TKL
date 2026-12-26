// SPDX-License-Identifier: GPL-3.0-or-later
// PC only: draws a model file with the renderer's own code.   view MODEL.ozm OUT.ppm [pictures in a row] [turn of the first, 0..65535] [tilt] [zoom, 96..256] [a 160 x 160 ground, ppm]
// Says how many pixels lie outside the window's margin and what was dropped, and prints nothing else.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../r3d_model.h"
#include "../r3d_camera.h"
#define W 160
static uint32_t blob[1 << 14];
int main(int ac, char **av) {
    if (ac < 3) return 2;
    FILE *f = fopen(av[1], "rb");
    if (!f) return 2;
    uint32_t n = (uint32_t)fread(blob, 1, sizeof blob, f); fclose(f);
    int row = ac > 3 ? atoi(av[3]) : 4, turn = ac > 4 ? atoi(av[4]) : 0, tilt = ac > 5 ? atoi(av[5]) : 1800, zoom = ac > 6 ? atoi(av[6]) : 256;
    struct r3_model o; const uint16_t *pic; struct r3_camera c; int16_t m[9]; struct r3_object b = {0};
    uint32_t radius = r3_open(&o, &pic, blob, n);
    if (!radius) { fprintf(stderr, "not a model\n"); return 1; }
    static uint16_t ground[W * W];
    for (int i = 0; i < W * W; i++) ground[i] = 0x18E4;
    if (ac > 7) {
        f = fopen(av[7], "rb"); int w, h, m1;
        if (!f || fscanf(f, "P6 %d %d %d", &w, &h, &m1) != 3 || w != W || h != W) return 2;
        fgetc(f);
        for (int i = 0; i < W * W; i++) { int r = fgetc(f), g = fgetc(f), b = fgetc(f); ground[i] = (uint16_t)((r * 31 + 127) / 255 << 11 | (g * 63 + 127) / 255 << 5 | (b * 31 + 127) / 255); }
        fclose(f);
    }
    uint16_t *out = calloc((size_t)row * W * W, 2); long outside = 0, dropped = 0;
    for (int k = 0; k < row; k++) {
        r3_camera_new(&c, radius, W / 2);
        c.idle = 0; c.turn = c.to_turn = (turn + k * 65536 / row) * 256; c.tilt = c.to_tilt = tilt * 256; c.zoom = c.to_zoom = zoom * 256;
        r3_camera_step(&c, 16, m);
        r3.dropped = 0;
        b.model = &o; b.pic = pic; b.size = 256; memcpy(b.turn, m, sizeof m);
        r3_corners(&b, 1, W * 8, W * 8); r3_faces();
        for (int x = 0; x < W; x++) {
            uint16_t l[W + 32];
            for (int i = 0; i < W + 32; i++) l[i] = i < 16 || i >= W + 16 ? 0x18E4 : ground[(i - 16) * W + x];
            if (x >= r3.y0 && x < r3.y1) r3_line((uint32_t)x, l + 16, W);
            for (int i = 0; i < W + 32; i++) outside += i < 16 || i >= W + 16 ? l[i] != 0x18E4 : (x < 1 || x > W - 2) && l[i] != ground[(i - 16) * W + x];
            for (int y = 0; y < W; y++) out[y * row * W + k * W + x] = l[16 + y]; // line = column of the picture
        }
        dropped += r3.dropped;
    }
    f = fopen(av[2], "wb"); if (!f) return 2;
    fprintf(f, "P6 %d %d 255\n", row * W, W);
    for (int i = 0; i < row * W * W; i++) { uint16_t p = out[i]; fputc((p >> 11) * 255 / 31, f); fputc((p >> 5 & 63) * 255 / 63, f); fputc((p & 31) * 255 / 31, f); }
    fclose(f);
    printf("%ld %ld\n", outside, dropped);
    return 0;
}
