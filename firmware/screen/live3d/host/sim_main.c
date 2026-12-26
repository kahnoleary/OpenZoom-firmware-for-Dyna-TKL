// SPDX-License-Identifier: GPL-3.0-or-later
// What m3sim.py runs: the loops and the whole renderer, as the module's compiler makes them, all in one RAM.
#define R3_FAST __attribute__((section(".text.fast"), optimize("O2", "no-tree-loop-distribute-patterns")))
#define R3_ONCE __attribute__((section(".text.fast"), noinline, optimize("O2", "no-tree-loop-distribute-patterns")))
#define R3_FAST_SECTION ".text.fast"
#include <stdint.h>
static inline void sim_spans(uint16_t *line, int32_t width, int inside);
static int  sim_four;
static void sim_events(uint32_t y);
#define R3_EVENTS(y) sim_events(y)
struct r3_sift;
static void sim_sift(struct r3_sift *q);
#define R3_SIFT(q) sim_sift(q)
#define R3_FOUR sim_four
#define R3_SPANS(line, width, inside) sim_spans(line, width, inside)
#include "../r3d.h"
#include "../r3d_walk.h"
#include "../r3d_start.h"
#include "../r3d_loops.h"
#define R3D_FLASH
#include "../r3d_camera.h"
#include "../r3d_data.h"
#include "../r3d_show.h"
__attribute__((used)) static const r3_loop loops[] = R3_LOOPS;
uint16_t sim_line[SH_W + 4], sim_pic[R3_PIC];
__attribute__((used)) void s_corners(void) { r3_corners(sh_obj, sh_objects, SH_CX, SH_CY); }
__attribute__((used)) void s_faces(void) { r3_faces(); }
static int sim_asm;
R3_FAST static inline __attribute__((always_inline)) void sim_spans(uint16_t *line, int32_t width, int inside) { if (sim_asm && inside) r3_walk(line); else r3_spans(line, width); }
__attribute__((section(".text.fast"), optimize("O2"))) static void sim_events(uint32_t y) { if (sim_asm) r3_events_asm(y, (uint32_t)sim_four, &r3); else r3_events(y); }
static void sim_sift(struct r3_sift *q) { if (sim_asm) r3_sift_asm(q); else r3_sift(q); }
__attribute__((used)) void s_asm(uint32_t on, uint32_t four) { sim_asm = (int)on, sim_four = (int)four; }
__attribute__((used)) uint32_t s_range(void) { return r3.y0 | (uint32_t)r3.y1 << 16; }
__attribute__((used)) void s_line(uint32_t y) { r3_line(y, sim_line, SH_W); }
__attribute__((used)) void s_set(uint32_t what, uint32_t pose) {
    static const uint16_t *const pics[3] = {r3d_pic0, r3d_pic1, r3d_pic2};
    sh_take(what, pics), sh_test(what, pose);
}
void _start(void) { s_set(0, 0); s_asm(1, 1024); s_corners(); s_faces(); s_line(s_range()); }
