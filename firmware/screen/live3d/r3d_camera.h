// SPDX-License-Identifier: GPL-3.0-or-later
// A camera that goes round the object and comes closer. Times in ms, so that the movement is the same at 30, 47 and 60 pictures a second.
// The angles are 16 bits for one turn: running over is what a full turn does.
#pragma once
#include "r3d.h"

struct r3_camera {
    int32_t  turn, tilt, zoom;      // now: angles in 1/65536 turn with 8 bits behind the point; zoom in 1/256 of what fits (r3_camera_new), 8 more behind
    int32_t  to_turn, to_tilt, to_zoom; // where it is going
    int32_t  idle;                  // it turns by itself: 1/65536 turn a second
    uint32_t foc;                   // the zoom at which the object just fits
};
#define R3_TILT_MOST (12000 << 8) // 66 degrees: from there up the turn feels like rolling

#ifndef R3_CONST
#define R3_CONST
#endif
static const int16_t r3_sine[65] R3_CONST = {0,     402,   804,   1205,  1606,  2006,  2404,  2801,  3196,  3590,  3981,  4370,  4756,  5139,  5520,  5897,  6270,
                                             6639,  7005,  7366,  7723,  8076,  8423,  8765,  9102,  9434,  9760,  10080, 10394, 10702, 11003, 11297, 11585,
                                             11866, 12140, 12406, 12665, 12916, 13160, 13395, 13623, 13842, 14053, 14256, 14449, 14635, 14811, 14978, 15137,
                                             15286, 15426, 15557, 15679, 15791, 15893, 15986, 16069, 16143, 16207, 16261, 16305, 16340, 16364, 16379, 16384};
R3_ONCE static __attribute__((unused)) int32_t r3_sin(uint32_t a) { // 1/65536 turn -> 1/16384
    a &= 0xFFFFu;
    uint32_t b = a & 0x7FFFu;
    b          = b > 0x4000u ? 0x8000u - b : b;
    uint32_t i = b >> 8, f = b & 255u;
    int32_t  v = r3_sine[i];
    v += i < 64u ? ((r3_sine[i + 1u] - v) * (int32_t)f + 128) >> 8 : 0;
    return a & 0x8000u ? -v : v;
}

// radius: from r3_open; half: half the window, in pixels. The whole ball around the object stays inside with 3 pixels for the outline: r3_walk does not clip.
R3_ONCE static __attribute__((unused)) void r3_camera_new(struct r3_camera *c, uint32_t radius, uint32_t half) {
    // The ball's edge is seen at foc * r / sqrt(z^2 - r^2); the root lies between z - r^2 / z / 2 * 1.06 and z for r up to 80.
    uint32_t root = R3_ZC - (radius * radius * 34u / R3_ZC >> 6) - 1u;
    c->foc        = (half - 3u) * root / radius;
    c->foc        = c->foc > 500u ? 500u : c->foc;
    c->turn = c->to_turn = 0;
    c->tilt = c->to_tilt = 1800 << 8; // a little from above
    c->zoom = c->to_zoom = 240 << 8;
    c->idle = 5461;                   // one turn in 12 s
}
// Moves by so much of a turn (1/65536) and comes closer by 1/256: one notch of the knob, a key, the pace of typing
R3_ONCE static __attribute__((unused)) void r3_camera_orbit(struct r3_camera *c, int32_t turn, int32_t tilt) {
    c->to_turn += turn * 256;
    c->to_tilt += tilt * 256;
    c->to_tilt = c->to_tilt > R3_TILT_MOST ? R3_TILT_MOST : c->to_tilt < -R3_TILT_MOST ? -R3_TILT_MOST : c->to_tilt;
}
R3_ONCE static __attribute__((unused)) void r3_camera_zoom(struct r3_camera *c, int32_t by) {
    c->to_zoom += by * 256;
    c->to_zoom = c->to_zoom > 256 << 8 ? 256 << 8 : c->to_zoom < 96 << 8 ? 96 << 8 : c->to_zoom; // never past the window's edge
}
// The nine numbers for r3_corners: turned about its own upright axis first, then tilted towards the viewer. x right, y up, z away.
R3_ONCE static __attribute__((unused)) void r3_look(uint32_t turn, uint32_t tilt, int16_t *m) {
    int32_t sy = r3_sin(turn), cy = r3_sin(turn + 0x4000u), sx = r3_sin(tilt), cx = r3_sin(tilt + 0x4000u);
    m[0] = (int16_t)cy, m[1] = 0, m[2] = (int16_t)sy;
    m[3] = (int16_t)(-(sx * sy) >> 14), m[4] = (int16_t)cx, m[5] = (int16_t)((sx * cy) >> 14);
    m[6] = (int16_t)(-(cx * sy) >> 14), m[7] = (int16_t)-sx, m[8] = (int16_t)((cx * cy) >> 14);
}
// One picture later. m: for r3_corners. The rest of the way shrinks by the same share in the same time (a quarter of a second for about two thirds).
R3_ONCE static __attribute__((unused)) void r3_camera_step(struct r3_camera *c, uint32_t ms, int16_t *m) {
    ms          = ms > 100u ? 100u : ms;
    int32_t own = c->idle * (int32_t)ms * 32 / 125; // up to ten turns a second
    c->turn     = (int32_t)((uint32_t)c->turn + (uint32_t)own); // both run on together
    c->to_turn  = (int32_t)((uint32_t)c->to_turn + (uint32_t)own);
    int32_t k   = (int32_t)(ms * 256u / (ms + 250u)); // 1/256: x / (1 + x) is the way of a spring that never swings over
    c->turn     = (int32_t)((uint32_t)c->turn + (uint32_t)(int32_t)(((int64_t)(int32_t)((uint32_t)c->to_turn - (uint32_t)c->turn) * k) >> 8));
    c->tilt += ((c->to_tilt - c->tilt) * k) >> 8;
    c->zoom += ((c->to_zoom - c->zoom) * k) >> 8;
    r3.foc     = (int32_t)(c->foc * (uint32_t)(c->zoom >> 4) >> 12);
    r3_look((uint32_t)c->turn >> 8, (uint32_t)c->tilt >> 8, m);
}

// Where an object is, and how it is turned: about its own upright axis first, then tilted towards the viewer, then rolled in the picture. 1/65536 turn.
struct r3_pose {
    int16_t  x, y, z; // from the scene's middle, 1/16 unit: right, up, away
    uint16_t turn, tilt, roll, size; // size: 256 as the model
};
// Puts the object into the scene as the camera (the nine numbers of r3_camera_step) sees it. model, pic and part stay as they are.
R3_ONCE static __attribute__((unused)) void r3_put(struct r3_object *o, const int16_t *cam, const struct r3_pose *p) {
    int32_t s1 = r3_sin(p->turn), c1 = r3_sin(p->turn + 0x4000u), s2 = r3_sin(p->tilt), c2 = r3_sin(p->tilt + 0x4000u), s3 = r3_sin(p->roll), c3 = r3_sin(p->roll + 0x4000u);
    int32_t a = -((s2 * s1) >> 14), b = (s2 * c1) >> 14; // the second line of tilt * turn; the first is c1 0 s1, the third -c2 s1, -s2, c2 c1
    int32_t own[9] = {(c3 * c1 - s3 * a) >> 14, (-s3 * c2) >> 14, (c3 * s1 - s3 * b) >> 14, (s3 * c1 + c3 * a) >> 14, (c3 * c2) >> 14, (s3 * s1 + c3 * b) >> 14, -((c2 * s1) >> 14), -s2, (c2 * c1) >> 14};
    for (uint32_t i = 0; i < 9u; i += 3u) {
        for (uint32_t k = 0; k < 3u; k++) {
            o->turn[i + k] = (int16_t)((cam[i] * own[k] + cam[i + 1u] * own[k + 3u] + cam[i + 2u] * own[k + 6u]) >> 14);
        }
    }
    o->x    = (int16_t)((cam[0] * p->x + cam[1] * p->y + cam[2] * p->z) >> 14);
    o->y    = (int16_t)((cam[3] * p->x + cam[4] * p->y + cam[5] * p->z) >> 14);
    o->z    = (int16_t)((cam[6] * p->x + cam[7] * p->y + cam[8] * p->z) >> 14);
    o->size = p->size;
}
