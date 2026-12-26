// SPDX-License-Identifier: GPL-3.0-or-later
// r3_walk: r3_spans (r3d.h) in Thumb-2, for a scene of which nothing is cut off. The C code says the same and gives the same pixels (host/simulate.py).
// Why it is fast: the triangles of a line hang together in a chain, so nothing is searched; the state of one comes and goes in one LDM and one STM; no clipping;
// four pixels cost one place in the reflection, and most places one load; two averages are worked out in one register; what is rare (three texels mixed, an
// outline) lies aside, so the usual way has no jump. The RAM has one port for code and data: few loads and stores count for more than few instructions.
#pragma once
#include <stddef.h>
#define R3_WALK_WIDE(r) "orr.w " r ", " r ", " r ", lsl #16\n and.w " r ", " r ", r10\n"
// The place r6 -> its colour in `to` (what lies above 16 bits there is worthless); `mix` is where three texels are mixed, `back` where that comes back to
#define R3_WALK_PLACE(to, mix, back) "and " to ", r6, #0x3E0\n add.w " to ", " to ", r6, lsr #27\n ldrh.w " to ", [r9, " to ", lsl #1]\n lsls r7, " to ", #26\n bpl " mix "\n" back ":\n"
// Three texels mixed (r3_place in r3d.h). fv: r0, fu: r12, the third weight: `to` until it is used up. Behind the diagonal the other way round
#define R3_WALK_THREE(to, one, two, corner) \
    "ldrh.w lr, [r7" corner "]\n" R3_WALK_WIDE("lr") "mul " to ", lr, " to "\n ldrh.w lr, [r7, #2]\n ldrh.w r7, [r7, #64]\n" R3_WALK_WIDE("lr") "mla " to ", lr, " one ", " to "\n" R3_WALK_WIDE("r7") \
    "mla " to ", r7, " two ", " to "\n and.w " to ", r10, " to ", lsr #5\n orr.w " to ", " to ", " to ", lsr #16\n"
#define R3_WALK_MIX(to, mix, back) \
    mix ": sub.w r0, r6, #0x04000000\n subs r0, #16\n and r7, r0, #0x3E0\n add.w r7, r7, r0, lsr #27\n add.w r7, r9, r7, lsl #1\n" \
    "ubfx r12, r0, #22, #5\n and r0, r0, #31\n add.w " to ", r0, r12\n rsbs.w " to ", " to ", #32\n bmi 1f\n" R3_WALK_THREE(to, "r12", "r0", "") "b " back "b\n" \
    "1: negs " to ", " to "\n rsb.w r0, r0, #32\n rsb.w r12, r12, #32\n" R3_WALK_THREE(to, "r0", "r12", ", #66") "b " back "b\n"
// A pixel of a ramp, lr: where it is, + 1; r7: the part of it that is covered; both on the stack until the span is drawn. The next one if `step` does not run over
#define R3_WALK_KEEP(step, to, again, on) \
    again ": ldrh r12, [lr, #-1]\n bfi r7, r12, #0, #16\n strd lr, r7, [sp, #-8]!\n adds r7, r7, " step "\n bcs " on "f\n" to " lr, lr, #2\n b " again "b\n" on ":\n"
// Always: r8 the line, r10 R3_WIDE, r11 the averages' mask. In a span: r9 its picture, r1 pixels left - 2, r3 step, r4 colour, r5 pixel, r6 place; r0, r2, r7, r12, lr free.
// Stack: the next triangle; above it, while a span with an outline is drawn, the pixels under its ramps in two words each, the first of them odd.
#ifndef R3_WALK_SECTION
#define R3_WALK_SECTION R3_FAST_SECTION
#endif
__attribute__((naked, noipa, section(R3_WALK_SECTION), aligned(16))) static void r3_walk_asm(__attribute__((unused)) uint16_t *line, __attribute__((unused)) uint32_t list) {
    __asm__ volatile(
        "push {r3-r11, lr}\n mov r8, r0\n mov r7, r1\n movw r10, #0xF81F\n movt r10, #0x07E0\n movw r11, #0x7BEF\n movt r11, #0x7BEF\n"
        "10: ldmia r7!, {r0-r6}\n"                                            // next, dxl, dxr, uvy, xl, xr, uv
        "str r0, [sp]\n lsls r0, r3, #31\n add r1, r4\n add r2, r5\n add r3, r6\n stmdb r7, {r1-r3}\n bne.w 80f\n" // for the next line
        "lsrs r4, r4, #16\n rsbs r1, r4, r5, lsr #16\n ble 50f\n"             // the first pixel, how many
        "ldmia r7, {r2, r3, r9}\n"                                            // uvx, step, picture
        "18: mla r6, r4, r2, r6\n add.w r5, r8, r4, lsl #1\n lsrs r0, r6, #22\n add.w r6, r0, r6, lsl #16\n" R3_WALK_PLACE("r4", "60f", "61")
        "lsls r2, r2, #31\n beq 30f\n subs r1, #2\n blt 40f\n"
        "20: adds r6, r6, r3\n" R3_WALK_PLACE("r2", "62f", "63") "cmp r2, r4\n beq 24f\n" // every fourth pixel; nearly half of the time it is like the last one
        "bfi r4, r2, #16, #16\n and.w r0, r4, r4, ror #16\n eor.w r7, r4, r4, ror #16\n and.w r7, r11, r7, lsr #1\n add r7, r0\n" // the middle one, twice
        "and.w r0, r4, r7\n eor.w r12, r4, r7\n and.w r12, r11, r12, lsr #1\n add r0, r12\n" // the two beside it
        "strh r4, [r5]\n strh r0, [r5, #2]\n subs r1, #4\n bmi 21f\n"
        "strh r7, [r5, #4]\n lsrs r0, r0, #16\n strh r0, [r5, #6]\n adds r5, #8\n mov r4, r2\n b 20b\n"
        "21: adds r1, #3\n bmi 50f\n strh r7, [r5, #4]\n beq 50f\n lsrs r0, r0, #16\n strh r0, [r5, #6]\n cmp r1, #2\n it eq\n strheq r2, [r5, #8]\n b 50f\n" // two to five were left
        "24: strh r4, [r5]\n strh r4, [r5, #2]\n subs r1, #4\n bmi 25f\n strh r4, [r5, #4]\n strh r4, [r5, #6]\n adds r5, #8\n b 20b\n"
        "25: adds r1, #3\n bmi 50f\n strh r4, [r5, #4]\n beq 50f\n strh r4, [r5, #6]\n cmp r1, #2\n it eq\n strheq r4, [r5, #8]\n b 50f\n"
        "30: subs r1, #2\n blt 40f\n"
        "31: adds r6, r6, r3\n" R3_WALK_PLACE("r2", "64f", "65")              // every second one
        "eor.w r7, r4, r2\n and.w r7, r11, r7, lsr #1\n and.w r0, r4, r2\n add r0, r7\n strh r4, [r5]\n strh r0, [r5, #2]\n subs r1, #2\n blt 32f\n"
        "adds r6, r6, r3\n" R3_WALK_PLACE("r4", "66f", "67")                  // and once more, the colours the other way round
        "eor.w r7, r4, r2\n and.w r7, r11, r7, lsr #1\n and.w r0, r4, r2\n add r0, r7\n strh r2, [r5, #4]\n strh r0, [r5, #6]\n adds r5, #8\n subs r1, #2\n bge 31b\n"
        "adds r1, #1\n bne 50f\n"
        "40: strh r4, [r5]\n b 50f\n"
        "32: adds r1, #1\n it eq\n strheq r2, [r5, #4]\n"
        "50: ldr r7, [sp]\n lsrs r0, r7, #1\n bcs 90f\n bne 10b\n"
        "51: pop {r3-r11, pc}\n"
        // The ramps: r1 the pixel under it and the covered part, r2 what was drawn over it. All of it under + (over - under) * part
        "90: ldr r1, [sp, #4]\n add sp, #8\n ldrh r2, [r7, #-1]\n lsrs r3, r1, #27\n bfi r1, r1, #16, #16\n and.w r1, r1, r10\n" R3_WALK_WIDE("r2")
        "subs r2, r2, r1\n muls r2, r3, r2\n add.w r1, r1, r2, lsr #5\n and.w r1, r1, r10\n orr.w r1, r1, r1, lsr #16\n strh r1, [r7, #-1]\n"
        "ldr r7, [sp]\n lsrs r0, r7, #1\n bcs 90b\n bne 10b\n b 51b\n"
        // An outline: the edges go outwards by half their ramp. r4 the first pixel, r5 the right edge, r0 and r1 the ramps
        "80: ldmia r7!, {r2, r3, r9}\n ldrd r0, r1, [r7]\n ubfx r7, r0, #0, #10\n sub.w r4, r4, r7, lsl #8\n ubfx r7, r1, #0, #10\n add.w r5, r5, r7, lsl #8\n"
        "ubfx r7, r4, #8, #8\n asrs r4, r4, #16\n cmp.w r4, r5, asr #16\n bge 50b\n"
        "cbz r0, 82f\n rsb.w r7, r7, #256\n lsr.w lr, r0, #8\n mul r7, lr, r7\n add.w lr, r8, r4, lsl #1\n add.w lr, lr, #1\n" R3_WALK_KEEP("r0", "add.w", "81", "82")
        "cbz r1, 84f\n ubfx r7, r5, #8, #8\n lsr.w lr, r1, #8\n mul r7, lr, r7\n asrs r0, r5, #16\n add.w lr, r8, r0, lsl #1\n sub.w lr, lr, #1\n" R3_WALK_KEEP("r1", "sub.w", "83", "84")
        "rsb.w r1, r4, r5, asr #16\n b 18b\n"
        R3_WALK_MIX("r4", "60", "61") R3_WALK_MIX("r2", "62", "63") R3_WALK_MIX("r2", "64", "65") R3_WALK_MIX("r4", "66", "67"));
}
#if UINTPTR_MAX == 0xFFFFFFFFu
_Static_assert(offsetof(struct r3_act, uvx) == 28u && offsetof(struct r3_act, rl) == 40u && sizeof(struct r3_act) == 56u, "r3_walk_asm");
#endif
static inline void r3_walk(uint16_t *line) { r3_walk_asm(line, r3.list); }
