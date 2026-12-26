// SPDX-License-Identifier: GPL-3.0-or-later
// The same input for the inner loops on the PC (host/bake.c) and on the module (l3d.h). A loop's test: for each length, L3_RUNS spans at places and with steps
// that look like real ones, odd and even; the sum goes over the pixels and four on either side, which must stay as they were.
#pragma once
#define L3_RUNS 15u
#define L3_LENGTHS 5u
#define L3_LINE 48u // pixels of the buffer
static const uint8_t l3_length[L3_LENGTHS] R3D_FLASH = {1, 3, 6, 12, 31};
#define L3_SUM0 2166136261u
#define L3_SUM(h, v) (((h) ^ (v)) * 16777619u)
static inline uint32_t l3_random(uint32_t *s) {
    *s = *s * 1664525u + 1013904223u;
    return *s ^ *s >> 15;
}
struct l3_span {
    uint32_t uv, a, b, at;
};
static inline struct l3_span l3_next(uint32_t *s, int direct) { // steps of up to 2 texels; direct: the loops of design B, an even place and numbers instead
    uint32_t       u = l3_random(s), v = l3_random(s), w = l3_random(s);
    struct l3_span r = {u, ((v & 0x1FFFu) - 0x1000u) * 0x10000u + (v >> 16 & 0x1FFFu) - 0x1000u, 0, 4u + (direct ? 0u : w & 1u)};
    r.b = r.a + ((w >> 4 & 0x3FFu) - 0x200u) * 0x10001u;
    return r;
}
