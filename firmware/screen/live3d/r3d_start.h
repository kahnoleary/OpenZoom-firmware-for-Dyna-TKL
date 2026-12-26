// SPDX-License-Identifier: GPL-3.0-or-later
// The renderer but its pixels in Thumb-2: r3_sift, which faces are seen; and r3_events (r3d.h) with r3_turn, r3_start and r3_reflect in Thumb-2: what begins and ends on a line. The C code says the same and gives the same pixels (host/simulate.py).
// Why it is fast: one frame for all events of a line, where the C code opened one for each edge; a corner's x and y are subtracted in one go; the slot
// is known from the event; a new face runs on into the search for its first edges with everything still in its register. Dividing takes 2 to 12 cycles and stays.
// Limits, given by the size of a scene: x and y of a corner within +-16383 (1000 pixels), so that sums and differences of two fit in 16 bits.
#pragma once
#include <stddef.h>
// Always: r8 the triangle, r9 the next event, r10 r3, r11 the middle of the line as a corner's word (16 y + 8 above, 0x7FFF below: more than any x), r12 this event.
// Stack: 0 the four places, 16 the face's direction (r3_reflect), 28 R3_FOUR, 32 dx, 36 dy, 40 r9, 44 r12, 48 the face's number, 52 lr, 56 its object's corners.
// An edge from the upper corner `a` to a lower one, `b` - `a` in `b`: its step -> [r8 + sl], its place in the middle of the line -> [r8 + sx]. t: free.
#define R3_EV_EDGE(a, b, t, sl, sx) \
    "lsl.w lr, " b ", #16\n add.w " b ", " b ", #0x8000\n asrs " b ", " b ", #16\n sdiv " b ", lr, " b "\n str.w " b ", [r8, #" sl "]\n" \
    "sub.w lr, r11, " a "\n asr.w lr, lr, #16\n asrs " t ", " b ", #4\n mul lr, " t ", lr\n lsls " a ", " a ", #16\n add.w lr, lr, " a ", asr #4\n add.w lr, lr, #0x8000\n str.w lr, [r8, #" sx "]\n"
// Its ramp, from the step in d, if the flag in bit 7 of r6 says that it is an outline -> [r8 + to]
#define R3_EV_RAMP(d, t, to) \
    "movs " t ", #0\n lsls r6, r6, #24\n bpl 1f\n" \
    "eor.w " d ", " d ", " d ", asr #31\n lsrs " d ", " d ", #8\n cmp " d ", #256\n it lo\n movlo.w " d ", #256\n cmp.w " d ", #1536\n it hi\n movhi.w " d ", #1536\n" \
    "mov.w " t ", #0x1FE000\n udiv " t ", " t ", " d "\n lsrs " d ", " d ", #1\n orr.w " t ", " d ", " t ", lsl #19\n" \
    "1: str.w " t ", [r8, #" to "]\n"
// The triangle that comes before `rank` in the chain -> r4: where its `next` lies. The bit of the rank is set or cleared meanwhile (op). Free: r1, r2, r4, r5
#define R3_EV_BEFORE(rank, op) \
    "lsr.w r1, " rank ", #5\n add.w r1, r10, r1, lsl #2\n ldr.w r2, [r1, %[on]]\n mov.w r4, #0x80000000\n ror.w r4, r4, " rank "\n " op ".w r5, r2, r4\n str.w r5, [r1, %[on]]\n" \
    "rsb.w r4, r4, #0\n lsls r4, r4, #1\n ands r2, r4\n bne 2f\n" \
    "1: subs r1, #4\n cmp r1, r10\n blo 3f\n ldr.w r2, [r1, %[on]]\n cmp r2, #0\n beq 1b\n" \
    "2: rbit r2, r2\n clz r2, r2\n sub.w r1, r1, r10\n rsb.w r2, r2, r1, lsl #3\n add r2, r10\n ldrb.w r2, [r2, %[slot]]\n rsb.w r2, r2, r2, lsl #3\n add.w r4, r10, r2, lsl #3\n add.w r4, r4, %[act]\n b 4f\n" \
    "3: addw r4, r10, %[list]\n 4: "
// The face's edge at bit k: + 128 there if nothing that is seen lies behind it. r3: which faces are seen, r5: corners, r6: neighbours
#define R3_EV_OPEN(k, flag) \
    "ubfx r1, r6, #" k ", #8\n lsrs r2, r1, #5\n ldr.w r2, [r3, r2, lsl #2]\n cmp r1, #255\n it eq\n moveq r2, #0\n negs r1, r1\n rors r2, r1\n it pl\n orrpl.w r5, r5, #" flag "\n"
#define R3_EV_PLACE(k, at) "ubfx r1, r5, #" k ", #7\n add.w r2, r7, r1, lsl #3\n ldr r0, [r2, #4]\n cmp.w r0, #256\n it lo\n bllo 70f\n str r0, [sp, #" at "]\n"
#define R3_EV_CORNER(to, k) "ubfx " to ", r5, #" k ", #7\n ldr.w " to ", [r7, " to ", lsl #3]\n"

__attribute__((naked, noipa, section(R3_FAST_SECTION))) static void r3_events_asm(__attribute__((unused)) uint32_t y, __attribute__((unused)) uint32_t four, __attribute__((unused)) void *base) {
    __asm__ volatile(
        "push {r4-r11, lr}\n sub sp, #60\n str r1, [sp, #28]\n mov r10, r2\n add r2, r0\n ldrb.w r9, [r2, %[head]]\n lsls r0, r0, #20\n add.w r11, r0, #0x88000\n sub.w r11, r11, #1\n"
        "2: mov r12, r9\n add.w r3, r10, r9\n ldrb.w r9, [r3, %[next]]\n subs.w r0, r12, #128\n bmi 10f\n"
        // ---- r3_turn
        "rsb.w r0, r0, r0, lsl #3\n add.w r8, r10, r0, lsl #3\n add.w r8, r8, %[act]\n"
        "20: ldrd r4, r5, [r8, #48]\n ubfx r7, r4, #22, #3\n add r7, r10\n ldrb.w r7, [r7, %[first]]\n add.w r7, r10, r7, lsl #3\n"
        "21: ubfx r0, r4, #18, #2\n ubfx r1, r4, #20, #2\n ubfx r2, r4, #0, #9\n cmp.w r2, r11, asr #20\n bgt 30f\n"
        "lsls r3, r0, #3\n ror.w r6, r5, r3\n"                                // the right edge ends: the next one
        "22: ubfx r3, r6, #8, #7\n ldr.w r3, [r7, r3, lsl #3]\n cmp r3, r11\n bgt 23f\n"
        "adds r0, #1\n cmp r0, r1\n beq 60f\n ror.w r6, r6, #8\n b 22b\n"
        "23: add.w r2, r3, #0x78000\n usat r2, #9, r2, asr #20\n and r4, r6, #127\n ldr.w r4, [r7, r4, lsl #3]\n subs r3, r3, r4\n" R3_EV_EDGE("r4", "r3", "r5", "8", "20") R3_EV_RAMP("r3", "r4", "44")
        "ldrd r4, r5, [r8, #48]\n"
        "30: ubfx r3, r4, #9, #9\n cmp.w r3, r11, asr #20\n bgt 40f\n"
        "lsls r3, r1, #3\n ror.w r6, r5, r3\n"                                // the left one
        "31: and r3, r6, #127\n ldr.w r4, [r7, r3, lsl #3]\n cmp r4, r11\n bgt 32f\n"
        "subs r1, #1\n cmp r1, r0\n beq 60f\n ror.w r6, r6, #24\n b 31b\n"
        "32: add.w r3, r4, #0x78000\n usat r3, #9, r3, asr #20\n ubfx r5, r6, #8, #7\n ldr.w r5, [r7, r5, lsl #3]\n subs r4, r4, r5\n" R3_EV_EDGE("r5", "r4", "r7", "4", "16") R3_EV_RAMP("r4", "r5", "40")
        "ldr.w r4, [r8, #48]\n"
        "40: bfi r4, r2, #0, #9\n bfi r4, r3, #9, #9\n bfi r4, r0, #18, #2\n bfi r4, r1, #20, #2\n str.w r4, [r8, #48]\n"
        "ldrd r6, r7, [r8, #40]\n orrs r6, r7\n it ne\n movne r6, #1\n ldr.w r7, [r8, #12]\n bfi r7, r6, #0, #1\n str.w r7, [r8, #12]\n"
        "cmp r2, r3\n it gt\n movgt r2, r3\n cmp.w r2, #320\n bge 41f\n"      // filed under the line where the first of the two ends
        "add r2, r10\n ldrb.w r3, [r2, %[head]]\n add.w r4, r10, r12\n strb.w r3, [r4, %[next]]\n strb.w r12, [r2, %[head]]\n"
        "41: cmp.w r9, #255\n bne 2b\n"
        "add sp, #60\n pop {r4-r11, pc}\n"
        "60: ldr.w r7, [r8, #48]\n lsrs r7, r7, #25\n" R3_EV_BEFORE("r7", "bic") "ldr.w r2, [r8]\n str r2, [r4]\n" // the face is over: out of the chain
        "ldrb.w r4, [r10, %[spare]]\n str.w r4, [r8]\n sub.w r12, r12, #128\n strb.w r12, [r10, %[spare]]\n b 41b\n"
        // ---- r3_start: r12 its rank
        "9: ldrb.w r1, [r10, %[dropped]]\n adds r1, #1\n strb.w r1, [r10, %[dropped]]\n b 41b\n"
        "10: ldrb.w r6, [r10, %[spare]]\n cmp r6, #255\n beq 9b\n rsb.w r0, r6, r6, lsl #3\n add.w r8, r10, r0, lsl #3\n add.w r8, r8, %[act]\n ldr.w r1, [r8]\n strb.w r1, [r10, %[spare]]\n"
        "add.w r0, r10, r12, lsl #1\n ldrh.w r0, [r0, %[face_of]]\n lsrs r3, r0, #9\n"
        "lsl.w r1, r12, #25\n orr.w r1, r1, r3, lsl #22\n orr.w r1, r1, #0x300000\n str.w r1, [r8, #48]\n"
        "add.w r2, r10, r12\n strb.w r6, [r2, %[next]]\n" R3_EV_BEFORE("r12", "orr") "ldr r2, [r4]\n str.w r2, [r8]\n str.w r8, [r4]\n" // into the chain
        "adds r6, #128\n str r6, [sp, #44]\n str.w r9, [sp, #40]\n"
        "ldr.w r4, [r10, %[obj]]\n add.w r3, r3, r3, lsl #2\n add.w r4, r4, r3, lsl #3\n"
        "ldrb.w r7, [r4, %[o_first]]\n add.w r7, r10, r7, lsl #3\n str r7, [sp, #56]\n ldrb.w r3, [r4, %[o_seen]]\n add.w r3, r10, r3, lsl #2\n add.w r3, r3, %[seen]\n"
        "ldrd r1, r2, [r4]\n str.w r2, [r8, #36]\n ldr r1, [r1, #4]\n and r2, r0, #127\n str r2, [sp, #48]\n add.w r1, r1, r2, lsl #3\n ldrd r5, r6, [r1]\n"
        "bics r0, r0, #0xFE00\n cmp r0, #128\n bhs 50f\n"
        "11: " R3_EV_OPEN("0", "0x80") R3_EV_OPEN("8", "0x8000") R3_EV_OPEN("16", "0x800000") R3_EV_OPEN("24", "0x80000000")
        "mvn.w r0, #0x80000000\n str r0, [sp, #24]\n" R3_EV_PLACE("0", "0") R3_EV_PLACE("8", "4") R3_EV_PLACE("16", "8") R3_EV_PLACE("24", "12")
        R3_EV_CORNER("r0", "0") R3_EV_CORNER("r1", "8") R3_EV_CORNER("r2", "16") R3_EV_CORNER("r3", "24")
        // The uppermost corner: the first of `round`. y counts, x is below it in the same word
        "mov lr, r0\n movs r6, #0\n cmp r1, lr\n itt lt\n movlt lr, r1\n movlt r6, #8\n cmp r2, lr\n itt lt\n movlt lr, r2\n movlt r6, #16\n cmp r3, lr\n it lt\n movlt r6, #24\n"
        "rors r5, r6\n str.w r5, [r8, #52]\n"
        "adds r4, r0, r1\n sxth r5, r4\n subs r4, r4, r5\n asrs r4, r4, #16\n rsb.w r5, r5, #16\n rsb.w r4, r4, r11, asr #15\n strd r5, r4, [sp, #32]\n" // dx, dy
        // The diagonals: px r0, py r2, qx r1, qy r3
        "subs r2, r2, r0\n sxth r0, r2\n subs r2, r2, r0\n asrs r2, r2, #16\n subs r3, r3, r1\n sxth r1, r3\n subs r3, r3, r1\n asrs r3, r3, #16\n"
        "mul r4, r0, r3\n mls r4, r1, r2, r4\n cmp r4, #128\n blt 55f\n"
        "mov.w r5, #-1\n udiv r4, r5, r4\n lsls r4, r4, #4\n"
        "ldm.w sp, {r5, r6, r7, r12}\n"                                      // along them: up lr, uq r5, vp r7, vq r6
        "lsr.w lr, r7, #16\n sub.w lr, lr, r5, lsr #16\n uxth r7, r7\n uxth r5, r5\n subs r7, r7, r5\n"
        "lsr.w r5, r12, #16\n sub.w r5, r5, r6, lsr #16\n uxth.w r12, r12\n uxth r6, r6\n sub.w r6, r12, r6\n"
        "mul r12, lr, r3\n mls r12, r5, r2, r12\n smull r9, r12, r12, r4\n"   // ux
        "mul r5, r5, r0\n mls r5, lr, r1, r5\n smull r9, r5, r5, r4\n"       // uy
        "mul lr, r7, r3\n mls lr, r6, r2, lr\n smull r9, lr, lr, r4\n"       // vx
        "mul r6, r6, r0\n mls r6, r7, r1, r6\n smull r9, r6, r6, r4\n"       // vy
        "12: add.w r0, lr, r12, lsl #16\n bic r0, r0, #1\n ldr r1, [sp, #28]\n subs r1, #1\n lsls r3, r1, #1\n adds r3, #1\n add.w r2, r12, r1\n add.w r4, lr, r1\n"
        "cmp r2, r3\n it lo\n cmplo r4, r3\n it lo\n orrlo.w r0, r0, #1\n str.w r0, [r8, #28]\n add.w r1, r6, r5, lsl #16\n str.w r1, [r8, #12]\n"
        "add.w r2, r0, #0x200000\n asrs r2, r2, #22\n add.w r2, r2, r0, lsl #16\n lsls r2, r2, #1\n lsls r3, r0, #31\n it mi\n lslmi r2, r2, #1\n str.w r2, [r8, #32]\n" // R3_SHORT_STEP
        "ldrd r2, r3, [sp, #32]\n mul r0, r12, r2\n mla r0, r5, r3, r0\n asrs r0, r0, #5\n mul r1, lr, r2\n mla r1, r6, r3, r1\n"
        "ldrd r4, r5, [sp]\n and.w r2, r4, r5\n eors r4, r5\n bic r4, r4, #0x10000\n add.w r2, r2, r4, lsr #1\n add.w r2, r2, r0, lsl #16\n add.w r2, r2, r1, asr #5\n"
        "str.w r2, [r8, #24]\n movs r0, #0\n strd r0, r0, [r8, #40]\n ldrd r9, r12, [sp, #40]\n ldr r7, [sp, #56]\n ldr.w r5, [r8, #52]\n movs r1, #3\n mov r6, r5\n b 22b\n" // r0 is 0: both edges at the uppermost corner
        "50: and r2, r0, #127\n lsls r2, r2, #1\n lsls r0, r0, #23\n bmi 51f\n"  // only one half of the face
        "lsrs r1, r5, #16\n bfi r5, r1, #24, #8\n adds r2, #1\n bfi r6, r2, #24, #8\n b 11b\n"
        "51: lsrs r1, r5, #8\n bfi r1, r5, #0, #8\n and r5, r5, #0xFF000000\n orrs r5, r1\n lsrs r1, r6, #16\n bfi r6, r1, #8, #8\n bfi r6, r2, #0, #8\n b 11b\n"
        "55: movs r5, #0\n movs r6, #0\n mov.w r12, #0\n mov.w lr, #0\n b 12b\n"
        // ---- r3_reflect: r1 the corner, r2 its place in r3.pt, r4 the object -> r0. Free: r3, r6, r9, r12, lr. A painted model takes the C code.
        "70: str.w lr, [sp, #52]\n ldr r3, [r4]\n ldr r6, [r3, #8]\n cbz r6, 71f\n"
        "ldr r0, [sp, #24]\n mvn.w r1, #0x80000000\n cmp r0, r1\n beq 72f\n add r3, sp, #16\n ldm r3, {r0, r1, r3}\n b 74f\n"
        "72: ldr r3, [sp, #48]\n ldr.w r6, [r6, r3, lsl #2]\n sxtb r3, r6\n sbfx r12, r6, #16, #8\n sbfx r6, r6, #8, #8\n b 73f\n"
        "71: ldrb r0, [r3, %[painted]]\n cmp r0, #0\n bne.w 79f\n ldr r3, [r3]\n add.w r3, r3, r1, lsl #3\n ldrd r3, r6, [r3]\n asrs r3, r3, #24\n asr.w r12, r6, #24\n sbfx r6, r6, #12, #8\n"
        "73: ldrsh.w r0, [r4, #8]\n ldrsh.w r9, [r4, #10]\n ldrsh.w lr, [r4, #12]\n muls r0, r3, r0\n mla r0, r9, r6, r0\n mla r0, lr, r12, r0\n asrs r0, r0, #7\n"
        "ldrsh.w r1, [r4, #14]\n ldrsh.w r9, [r4, #16]\n ldrsh.w lr, [r4, #18]\n muls r1, r3, r1\n mla r1, r9, r6, r1\n mla r1, lr, r12, r1\n asrs r1, r1, #7\n"
        "ldrsh.w r9, [r4, #20]\n mul r3, r9, r3\n ldrsh.w r9, [r4, #22]\n ldrsh.w lr, [r4, #24]\n mla r3, r9, r6, r3\n mla r3, lr, r12, r3\n asrs r3, r3, #7\n"
        "add r6, sp, #16\n stm r6!, {r0, r1, r3}\n"
        "74: cmp r3, #0\n bgt 78f\n"                                           // the corner itself faces away
        "rsb.w r12, r3, #0\n cmp.w r12, #4096\n it lt\n movlt.w r12, #4096\n ldr.w r9, [r10, %[inv]]\n udiv r12, r9, r12\n"
        "ldrsb.w r9, [r2, #4]\n ldrsh.w lr, [r4, %[o_z]]\n add.w r9, r9, lr, asr #4\n add.w r9, r9, #360\n"
        "mul r12, r9, r12\n asr.w r12, r12, #10\n ldr r6, [r2]\n ldr.w lr, [r10, %[cy]]\n rsb.w lr, lr, r6, asr #16\n mul lr, r12, lr\n asr.w lr, lr, #10\n"
        "sxth r6, r6\n ldr.w r3, [r10, %[cx]]\n subs r6, r3, r6\n mul r6, r12, r6\n asrs r6, r6, #10\n mul r9, lr, r0\n mla r9, r6, r1, r9\n asr.w r9, r9, #14\n rsb.w r9, r9, #16384\n add r0, lr\n add r1, r6\n"
        "75: rsb.w r9, r9, r9, lsl #3\n asr.w r9, r9, #2\n mul r0, r9, r0\n mul r1, r9, r1\n asrs r0, r0, #14\n rsb.w r1, r1, #0\n asrs r1, r1, #14\n"
        "ldrb.w r3, [r4, %[part]]\n mov.w r9, #31744\n mov.w r6, #32768\n mov r12, r6\n cbz r3, 76f\n"
        "asrs r0, r0, #1\n asrs r1, r1, #1\n mov.w r9, #15360\n mov.w r6, #16384\n mov r12, r6\n cmp r3, #3\n it ge\n movge.w r12, #49152\n lsls r3, r3, #31\n it pl\n movpl.w r6, #49152\n"
        "76: add.w r3, r0, r9\n cmp.w r3, r9, lsl #1\n bhs 80f\n 81: add.w r3, r1, r9\n cmp.w r3, r9, lsl #1\n bhs 82f\n"
        "83: add r0, r6\n add r1, r12\n add.w r0, r0, r1, lsl #16\n ldr r3, [r4]\n ldr r3, [r3, #8]\n cbnz r3, 77f\n str r0, [r2, #4]\n" // kept, unless each face has its own
        "77: ldr.w pc, [sp, #52]\n"
        "80: cmp r0, #0\n ite ge\n subge.w r0, r9, #1\n rsblt.w r0, r9, #0\n b 81b\n"
        "82: cmp r1, #0\n ite ge\n subge.w r1, r9, #1\n rsblt.w r1, r9, #0\n b 83b\n"
        "78: mul r9, r3, r3\n asr.w r9, r9, #14\n add.w r9, r9, #16384\n b 75b\n"
        "79: mov r0, r4\n ldr r2, [sp, #48]\n add r3, sp, #16\n bl r3_reflect\n ldr.w pc, [sp, #52]\n"
        :
        : [act] "i"(offsetof(__typeof__(r3), act)), [obj] "i"(offsetof(__typeof__(r3), obj)), [list] "i"(offsetof(__typeof__(r3), list)), [on] "i"(offsetof(__typeof__(r3), on)), [slot] "i"(offsetof(__typeof__(r3), next) + 31u), [seen] "i"(offsetof(__typeof__(r3), seen)),
          [face_of] "i"(offsetof(__typeof__(r3), face_of)), [head] "i"(offsetof(__typeof__(r3), head)),
          [next] "i"(offsetof(__typeof__(r3), next)), [spare] "i"(offsetof(__typeof__(r3), spare)), 
          [dropped] "i"(offsetof(__typeof__(r3), dropped)), [first] "i"(offsetof(__typeof__(r3), first)), [cx] "i"(offsetof(__typeof__(r3), cx)), [cy] "i"(offsetof(__typeof__(r3), cy)), [inv] "i"(offsetof(__typeof__(r3), inv)),
          [painted] "i"(offsetof(struct r3_model, painted)), [o_z] "i"(offsetof(struct r3_object, z)), [part] "i"(offsetof(struct r3_object, part)), [o_first] "i"(offsetof(struct r3_object, first)),
          [o_seen] "i"(offsetof(struct r3_object, seen)));
}

// r3_sift (r3d.h): which faces of an object are seen, how near, from which line on. r8 corners, r9 the next face, r10 q, r11 the bits, r12 its number, r6 its corners,
// r7 the halves to file: 3 both, 2 or 1 one of them, 6 the first and then the second.
#define R3_SIFT_CORNERS "uxtb r0, r6\n ldr.w r0, [r8, r0, lsl #3]\n ubfx r1, r6, #8, #8\n ldr.w r1, [r8, r1, lsl #3]\n ubfx r2, r6, #16, #8\n ldr.w r2, [r8, r2, lsl #3]\n lsrs r3, r6, #24\n ldr.w r3, [r8, r3, lsl #3]\n"
// `to` - `from` as they lie in the memory, and its y. The cross product of two such is v1 y2 - v2 y1: what the upper halves add to both is the same.
#define R3_SIFT_WAY(v, y, to, from) "sub.w " v ", " to ", " from "\n add.w " y ", " v ", #0x8000\n asr.w " y ", " y ", #16\n"
#ifndef R3_SORT_SECTION
#define R3_SORT_SECTION R3_FAST_SECTION
#endif
__attribute__((naked, noipa, section(R3_SORT_SECTION), aligned(4))) static void r3_sift_asm(__attribute__((unused)) struct r3_sift *q) {
    __asm__ volatile(
        "push {r4-r11, lr}\n mov r10, r0\n ldrd r9, r8, [r0]\n mov.w r11, #0\n mov.w r12, #0\n"
        "1: ldr r6, [r9], #8\n" R3_SIFT_CORNERS R3_SIFT_WAY("r5", "r4", "r2", "r0") R3_SIFT_WAY("lr", "r7", "r1", "r0") // a to c, a to b
        "mul lr, r4, lr\n mul r7, r5, r7\n lsl.w r11, r11, #2\n subs.w lr, lr, r7\n it gt\n orrgt.w r11, r11, #2\n" R3_SIFT_WAY("lr", "r7", "r3", "r0") // a to d
        "mul r5, r7, r5\n mul r4, lr, r4\n subs r5, r5, r4\n it gt\n orrgt.w r11, r11, #1\n"
        "ands.w r7, r11, #3\n beq 8f\n cmp r7, #3\n bne 2f\n"
        R3_SIFT_WAY("r5", "r4", "r3", "r1") R3_SIFT_WAY("lr", "r7", "r0", "r1") "mul lr, r4, lr\n mul r7, r5, r7\n subs.w lr, lr, r7\n bge 7f\n" // does a corner point inwards?
        R3_SIFT_WAY("lr", "r7", "r2", "r1") "mul lr, r4, lr\n mul r7, r5, r7\n subs.w lr, lr, r7\n ble 7f\n movs r7, #3\n"
        // From the first line to the last. y counts, x is below it in the same word
        "2: mov r4, r0\n mov r5, r2\n cmp r0, r2\n itt gt\n movgt r4, r2\n movgt r5, r0\n"
        "lsls r0, r7, #30\n bpl 3f\n cmp r1, r4\n it lt\n movlt r4, r1\n cmp r1, r5\n it gt\n movgt r5, r1\n"
        "3: lsls r0, r7, #31\n beq 4f\n cmp r3, r4\n it lt\n movlt r4, r3\n cmp r3, r5\n it gt\n movgt r5, r3\n"
        "4: add.w r4, r4, #0x78000\n usat r4, #9, r4, asr #20\n add.w r5, r5, #0x78000\n asrs r5, r5, #20\n cmp.w r5, #320\n it gt\n movgt.w r5, #320\n"
        "cmp r4, r5\n bge 6f\n ldrd r0, r1, [r10, #40]\n cmp r4, r0\n it lt\n movlt r0, r4\n cmp r5, r1\n it gt\n movgt r1, r5\n"
        "ldr.w lr, [r10, #28]\n ldr.w r2, [r10, #48]\n cmp lr, r2\n beq 9f\n strd r0, r1, [r10, #40]\n"
        "ldr.w r5, [r10, #8]\n uxtb r0, r6\n ldrsb.w r0, [r5, r0, lsl #3]\n ubfx r1, r6, #8, #8\n ldrsb.w r1, [r5, r1, lsl #3]\n ubfx r2, r6, #16, #8\n ldrsb.w r2, [r5, r2, lsl #3]\n lsrs r3, r6, #24\n ldrsb.w r3, [r5, r3, lsl #3]\n"
        "add r0, r1\n add r0, r2\n add r0, r3\n ldrd r1, r2, [r10, #20]\n subs r1, r1, r0\n muls r1, r2, r1\n lsrs r1, r1, #14\n" // how near
        "ldrd r2, r3, [r10, #32]\n ldrb r0, [r2, r1]\n adds r0, #1\n strb r0, [r2, r1]\n"
        "orr.w r3, r3, r12\n orr.w r3, r3, r4, lsl #9\n orr.w r3, r3, r1, lsl #18\n cmp r7, #3\n bne 5f\n"
        "10: str r3, [lr], #4\n str.w lr, [r10, #28]\n"
        "6: cmp r7, #6\n beq 11f\n"
        "8: add.w r12, r12, #1\n tst.w r12, #15\n beq 12f\n 13: ldr.w r0, [r10, #16]\n cmp r12, r0\n bne 1b\n"
        "ands.w r12, r12, #15\n beq 14f\n lsl.w r12, r12, #1\n rsb.w r12, r12, #32\n lsl.w r11, r11, r12\n ldr.w r0, [r10, #12]\n str.w r11, [r0]\n"
        "14: pop {r4-r11, pc}\n"
        "12: ldr.w r0, [r10, #12]\n str r11, [r0], #4\n str.w r0, [r10, #12]\n b 13b\n"
        "5: cmp r7, #1\n beq 15f\n ubfx r0, r6, #16, #8\n cmp.w r0, r6, lsr #24\n it ne\n orrne.w r3, r3, #128\n b 10b\n"
        "15: orr.w r3, r3, #256\n b 10b\n"
        "7: movs r7, #6\n b 2b\n"
        "11: movs r7, #1\n" R3_SIFT_CORNERS "b 2b\n"
        "9: ldr.w r0, [r10, #52]\n adds r0, #1\n str.w r0, [r10, #52]\n b 6b\n");
}
#if UINTPTR_MAX == 0xFFFFFFFFu
_Static_assert(offsetof(struct r3_sift, todo) == 28u && offsetof(struct r3_sift, lo) == 40u && offsetof(struct r3_sift, dropped) == 52u, "r3_sift_asm");
#endif
_Static_assert(offsetof(__typeof__(r3), pt) == 0 && sizeof(struct r3_object) == 40u && offsetof(struct r3_object, pic) == 4u && offsetof(struct r3_model, face) == 4u && offsetof(struct r3_model, normal) == 8u && offsetof(struct r3_object, turn) == 8u && R3_ZC == 360 &&
                   offsetof(__typeof__(r3), first) < 4096u && R3_LINES == 320u && R3_KNOWN == 256u && offsetof(struct r3_act, dxr) == 8u && offsetof(struct r3_act, uvy) == 12u && offsetof(struct r3_act, step) == 32u &&
                   offsetof(struct r3_act, xl) == 16u && offsetof(struct r3_act, uv) == 24u && offsetof(struct r3_act, rl) == 40u && offsetof(struct r3_act, what) == 48u && sizeof(struct r3_act) == 56u,
               "r3_events_asm");
