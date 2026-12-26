// SPDX-License-Identifier: GPL-3.0-or-later
// Part of screen.c, only with the menu (OZ_MENU): the live 3D renderer (../live3d) for scene.h on the screen module.
// Its inner code and its variables lie in the 8 KB from 0x1100C000 (section .scene, low_scene in low_ram.h), beside a film in the 8 KB from 0x11001000. What
// runs once a picture, the sorting, and the walker, which is as fast from there (docs/screen-3d-results.md, round 6), stay in the flash.
#pragma once
#define SC_OPT optimize("O2", "no-tree-loop-distribute-patterns", "no-tree-vectorize")
#define R3_FAST __attribute__((section(".scene.text"), SC_OPT))
#define R3_FAST_SECTION ".scene.text"
#define R3_ONCE __attribute__((section(".far.code.text"), noinline, SC_OPT))
#define R3_CUT R3_ONCE
#define R3_SORT R3_ONCE
#define R3_HELP __attribute__((section(".far.code.text")))
#define R3_SORT_SECTION ".far.code.text"
#define R3_DATA __attribute__((section(".scene_bss")))
#define R3_CONST __attribute__((section(".far.scene")))
#define SC_PIC __attribute__((section(".scene_bss")))
#define SC_CODE R3_ONCE
#define R3_EVENTS(y) r3_events_asm(y, R3_FOUR, &r3)
#define R3_SIFT(q) r3_sift_asm(q)
#define R3_SPANS(line, width, inside) sc_spans(line, width, inside)
struct r3_sift;
static void r3_events_asm(uint32_t y, uint32_t four, void *base);
static void r3_sift_asm(struct r3_sift *q);
static inline void sc_spans(uint16_t *line, int32_t width, int inside);
#include "../live3d/r3d.h"
#define R3_WALK_SECTION ".far.code.text"
#include "../live3d/r3d_walk.h"
#include "../live3d/r3d_start.h"
static inline __attribute__((always_inline)) void sc_spans(uint16_t *line, int32_t width, int inside) {
    if (inside) {
        r3_walk(line);
    } else {
        r3_spans(line, width);
    }
}
