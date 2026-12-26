// SPDX-License-Identifier: GPL-3.0-or-later
// Opens a model made by tools/make_model.py (docs/screen-3d-model-format.md) where it lies, in the flash or in RAM: nothing is copied. A model may come from
// anywhere, so everything the renderer relies on is checked once, here.
#pragma once
#include "r3d.h"

struct r3_head { // 32 bytes, little-endian. Every place is a multiple of 4, counted from the start of the file
    uint32_t magic, size;
    uint16_t corners, faces;
    uint8_t  flags, log2; // 1: convex, 2: painted, 4: flat; the picture has 32 x 32 texels (5)
    uint16_t radius;      // of the ball around it, in units
    uint32_t corner, face, picture, normal; // normal: one word a face if flat, otherwise 0
};
_Static_assert(sizeof(struct r3_head) == 32u, "as in make_model.py");
#define R3_MAGIC 0x314D5A4Fu // OZM1

// at: a multiple of 4; room: bytes that may be read there. -> its radius, 0: not a model this renderer can draw
R3_ONCE static __attribute__((unused)) uint32_t r3_open(struct r3_model *o, const uint16_t **pic, const void *at, uint32_t room) {
    const struct r3_head *h = (const struct r3_head *)at;
    if ((uintptr_t)at & 3u || room < sizeof(*h) || h->magic != R3_MAGIC || h->size > room || h->flags > 5u || h->log2 != 5u || !h->corners || h->corners > R3_MAXV || !h->faces || h->faces > R3_MAXF) {
        return 0;
    }
    uint32_t c = h->corners * (uint32_t)sizeof(struct r3_corner), f = h->faces * (uint32_t)sizeof(struct r3_face);
    if ((h->corner | h->face | h->picture) & 3u || h->corner > h->size || c > h->size - h->corner || h->face > h->size || f > h->size - h->face || h->picture > h->size ||
        R3_PIC * 2u > h->size - h->picture) {
        return 0;
    }
    if (h->flags & 4u ? h->normal < sizeof(*h) || h->normal & 3u || h->normal > h->size || h->faces * 4u > h->size - h->normal : h->normal) {
        return 0;
    }
    o->corner  = (const struct r3_corner *)(const void *)((const uint8_t *)at + h->corner);
    o->face    = (const struct r3_face *)(const void *)((const uint8_t *)at + h->face);
    o->normal  = h->normal ? (const uint32_t *)(const void *)((const uint8_t *)at + h->normal) : 0;
    o->corners = h->corners;
    o->faces   = h->faces;
    o->convex  = h->flags & 1u;
    o->painted = h->flags >> 1 & 1u;
    *pic       = (const uint16_t *)(const void *)((const uint8_t *)at + h->picture);
    for (uint32_t i = 0; i < h->faces; i++) {
        for (uint32_t k = 0; k < 4u; k++) {
            if (o->face[i].c[k] >= h->corners || (o->face[i].next[k] != R3_NONE && o->face[i].next[k] >= 2u * h->faces)) {
                return 0;
            }
        }
    }
    int32_t most = 0; // 1/16 unit, squared
    for (uint32_t i = 0; i < h->corners; i++) {
        uint32_t a = o->corner[i].a, b = o->corner[i].b;
        int32_t  x = R3_BITS(a, 0, 12), y = R3_BITS(a, 12, 12), z = R3_BITS(b, 0, 12), r = x * x + y * y + z * z;
        most = r > most ? r : most;
    }
    return most <= 80 * 80 * 256 && h->radius && h->radius <= 80u && (int32_t)(h->radius * h->radius * 256u) >= most ? h->radius : 0u; // the bounds in r3d.h
}
