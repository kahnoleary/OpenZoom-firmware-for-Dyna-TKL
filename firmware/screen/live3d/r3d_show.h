// SPDX-License-Identifier: GPL-3.0-or-later
// What the tests and the demo draw, the same on the PC and on the module: the ring and the crystal alone, and a scene of five objects that all move by themselves.
// After r3d.h, r3d_camera.h and r3d_data.h.
#pragma once
#define SH_W 172 // the whole display: 320 lines of 172 pixels
#define SH_H 320
#define SH_CX (SH_W * 8)
#define SH_CY (SH_H * 8)
enum { SH_RING, SH_CRYSTAL, SH_SCENE, SH_N };
#ifndef SH_DATA
#define SH_DATA
#endif
static struct r3_object sh_obj[5] SH_DATA;
static uint32_t         sh_objects;

// pic: the pictures of r3d_data.h, wherever they have been put: brass, ice, the sheet of four. SH_RING needs the first, SH_CRYSTAL the second, SH_SCENE 0 and 2
R3_ONCE static void sh_take(uint32_t what, const uint16_t *const *pic) {
    static const uint8_t model[5] R3D_FLASH = {2, 1, 3, 4, 5};
    sh_objects = what == SH_SCENE ? 5u : 1u;
    for (uint32_t i = 0; i < sh_objects; i++) {
        sh_obj[i].model = &r3d_model[what == SH_SCENE ? model[i] : what];
        sh_obj[i].pic   = pic[what == SH_SCENE ? (i ? 2u : 0u) : what];
        sh_obj[i].part  = (uint8_t)(what == SH_SCENE ? i : 0u);
        sh_obj[i].x = sh_obj[i].y = sh_obj[i].z = 0;
        sh_obj[i].size = 256;
    }
}
// The scene after ms: a ring with a crystal spinning inside it, a ball that circles both, a cube on the left, a gem on the right.
R3_ONCE static void sh_scene(uint32_t ms, const int16_t *cam) {
    uint32_t       a = ms * 9u, b = ms * 6u; // 1/65536 turn: one round in 7 and in 11 seconds
    struct r3_pose p[5] = {
        {0, 0, 0, (uint16_t)(ms * 5u), (uint16_t)(3000 + (r3_sin(b) >> 2)), 0, 210},
        {0, (int16_t)(r3_sin(a) >> 9), 0, (uint16_t)(ms * 16u), 1500, 0, 84},
        {(int16_t)(r3_sin(a) * 101 >> 10), (int16_t)(r3_sin(a + 9000u) * 30 >> 10), (int16_t)(r3_sin(a + 0x4000u) * 101 >> 10), (uint16_t)(ms * 3u), 0, 0, 256},
        {-138 * 16, (int16_t)(8 * 16 + (r3_sin(b + 20000u) >> 7)), 0, (uint16_t)(ms * 7u), (uint16_t)(ms * 4u), 0, 256},
        {139 * 16, (int16_t)(-4 * 16 + (r3_sin(b + 50000u) >> 7)), 0, (uint16_t)(ms * 11u), 2000, 3000, 256},
    };
    for (uint32_t i = 0; i < 5u; i++) {
        r3_put(&sh_obj[i], cam, &p[i]);
    }
}
// One of four pictures for the tests: the ring and the crystal as in rounds 1 to 4, or the scene at four moments.
R3_ONCE static void sh_test(uint32_t what, uint32_t pose) {
    static const int16_t cam[3][9] R3D_FLASH = {{16384, 0, 0, 0, 16110, 2979, 0, -2979, 16110}, {15396, 0, 5604, -1019, 16110, 2800, -5510, -2979, 15140}, {16384, 0, 0, 0, 16384, 0, 0, 0, 16384}};
    if (what == SH_SCENE) {
        int16_t m[9];
        for (uint32_t i = 0; i < 9u; i++) {
            m[i] = cam[pose < 3u ? pose : 0u][i];
        }
        sh_scene(1000u + pose * 2300u, m);
        return;
    }
    for (uint32_t i = 0; i < 9u; i++) {
        sh_obj[0].turn[i] = r3d_pose[4u * what + pose][i];
    }
}
// The backdrop: colours of 8 bits a channel at every fourth pixel, 81 x 44 of them, line by line. In between they are blended and rounded to the display's
// colours with a pattern of 4 x 4, so a soft gradient of 110 KB takes 11.
#define SH_BACK (81u * 44u * 3u)
R3_ONCE static __attribute__((unused)) void sh_back(const uint8_t *g, uint32_t y, uint16_t *line) {
    static const uint8_t t[4][4] R3D_FLASH = {{0, 8, 2, 10}, {12, 4, 14, 6}, {3, 11, 1, 9}, {15, 7, 13, 5}};
    g += (y >> 2) * 44u * 3u;
    uint32_t fy = y & 3u;
    for (uint32_t x = 0; x < SH_W; x++) {
        const uint8_t *p = g + (x >> 2) * 3u;
        uint32_t       fx = x & 3u, d = t[y & 3u][fx] * 2u + 1u, c[3]; // d / 32 of a step
        for (uint32_t k = 0; k < 3u; k++, p++) {
            uint32_t v = (p[0] * (4u - fx) + p[3] * fx) * (4u - fy) + (p[132] * (4u - fx) + p[135] * fx) * fy; // 16 * 255 at most
            c[k] = (v * (k == 1u ? 63u : 31u) + d * 127u) / 4080u;
        }
        line[x] = (uint16_t)(c[0] << 11 | c[1] << 5 | c[2]);
    }
}
