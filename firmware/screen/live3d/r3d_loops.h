// SPDX-License-Identifier: GPL-3.0-or-later
// The tournament's inner loops (docs/screen-3d-results.md). All draw n pixels of a span from the reflection picture, with two steps in turn (a, b). Two families, because they do not give the same pixels:
//   exact   both places with 11 bits behind the point. lp_c in C.
//   short   one of them with 5 bits, so that two instructions find the texel instead of three. lp_span, the renderer's own in rounds 1 to 3.
// Unrolled loops hold 32 pixels and are entered so that the last pixel is the last one in the code: no counting. Pixels lie at fixed places before the end,
// so they need no moving pointer either.
#pragma once
// n pixels from d on; a: the step from this pixel to the next, b: from that one to the one after it, and so on in turn
static inline void lp_span(uint16_t *d, uint32_t n, uint32_t l, uint32_t a, uint32_t b, const uint16_t *pic) {
    for (; n > 1u; n -= 2u, d += 2) {
        d[0] = pic[R3_TEXEL(l)];
        l += a;
        d[1] = pic[R3_TEXEL(l)];
        l += b;
    }
    if (n) {
        d[0] = pic[R3_TEXEL(l)];
    }
}
#define R3_ARGS uint16_t *d, uint32_t n, uint32_t uv, uint32_t a, uint32_t b, const uint16_t *pic
#define R3_LOOP R3_FAST static __attribute__((noinline))

R3_LOOP void lp_empty(R3_ARGS) { (void)d, (void)n, (void)uv, (void)a, (void)b, (void)pic; __asm__ volatile(""); }
#define R3_TEXEL_X(uv) ((uv) >> 27 << 5 | ((uv) >> 11 & 31u))
R3_LOOP void lp_c(R3_ARGS) {
    for (; n > 1u; n -= 2u, d += 2) {
        d[0] = pic[R3_TEXEL_X(uv)];
        uv += a;
        d[1] = pic[R3_TEXEL_X(uv)];
        uv += b;
    }
    if (n) {
        d[0] = pic[R3_TEXEL_X(uv)];
    }
}

R3_LOOP void lp_c4(R3_ARGS) { // four at a time, written as words where that is possible
    if (n && (uintptr_t)d & 2u) {
        *d++ = pic[R3_TEXEL_X(uv)];
        uv += a;
        n--;
        uint32_t s = a;
        a          = b;
        b          = s;
    }
    uint32_t *w = (uint32_t *)(void *)d;
    for (; n >= 4u; n -= 4u, w += 2) {
        uint32_t p = pic[R3_TEXEL_X(uv)];
        uv += a;
        p |= (uint32_t)pic[R3_TEXEL_X(uv)] << 16;
        uv += b;
        w[0] = p;
        p    = pic[R3_TEXEL_X(uv)];
        uv += a;
        p |= (uint32_t)pic[R3_TEXEL_X(uv)] << 16;
        uv += b;
        w[1] = p;
    }
    for (d = (uint16_t *)(void *)w; n; n--) {
        *d++ = pic[R3_TEXEL_X(uv)];
        uv += a;
        uint32_t s = a;
        a          = b;
        b          = s;
    }
}

// ---- the short family, the renderer's: uv and the steps come in full and are made short first.
R3_LOOP void lp_short_c(R3_ARGS) { lp_span(d, n, R3_SHORT_UV(uv), R3_SHORT_STEP(a), R3_SHORT_STEP(b), pic); }

// ---- the picture with a direction for every pixel (design B): one table lookup
R3_LOOP void lp_b_c(R3_ARGS) { // uv: where the numbers lie
    const uint16_t *s = (const uint16_t *)(uintptr_t)uv;
    (void)a, (void)b;
    for (; n; n--) {
        *d++ = pic[*s++];
    }
}

#ifdef __arm__
#define R3_UN __attribute__((unused))
#define R3_ARGS_ASM R3_UN uint16_t *d, R3_UN uint32_t n, R3_UN uint32_t uv, R3_UN uint32_t a, R3_UN uint32_t b, R3_UN const uint16_t *pic
#define R3_NAKED __attribute__((naked, noipa, section(R3_FAST_SECTION)))
#define R3_IN "push {r4-r7, lr}\n ldrd r4, r12, [sp, #20]\n" // b, pic. Nine cycles, the same for all

// Two pixels a round, exact: both addresses first, so that the two loads and the two stores go together.
R3_NAKED static void lp_pair(R3_ARGS_ASM) {
    __asm__ volatile(R3_IN "subs r1, #2\n blo 2f\n"
                           "1: lsrs r7, r2, #27\n ubfx r5, r2, #11, #5\n add r5, r5, r7, lsl #5\n adds r2, r2, r3\n"
                           "lsrs r7, r2, #27\n ubfx r6, r2, #11, #5\n add r6, r6, r7, lsl #5\n adds r2, r2, r4\n"
                           "ldrh r5, [r12, r5, lsl #1]\n ldrh r6, [r12, r6, lsl #1]\n strh r5, [r0, #0]\n strh r6, [r0, #2]\n"
                           "adds r0, #4\n subs r1, #2\n bhs 1b\n"
                           "2: lsls r1, r1, #31\n beq 3f\n"
                           "lsrs r7, r2, #27\n ubfx r5, r2, #11, #5\n add r5, r5, r7, lsl #5\n ldrh r5, [r12, r5, lsl #1]\n strh r5, [r0]\n"
                           "3: pop {r4-r7, pc}\n .ltorg\n");
}

#define R3_SWAP "lsls r7, r1, #31\n itt mi\n movmi r7, r3\n movmi r3, r4\n it mi\n movmi r4, r7\n" // an odd number: the steps change places
#define R3_PIX_EXACT(step, at) \
    "lsrs r7, r2, #27\n ubfx r5, r2, #11, #5\n add.w r5, r5, r7, lsl #5\n adds r2, r2, " step "\n ldrh.w r5, [r12, r5, lsl #1]\n strh r5, [r0, #" at "]\n"
// Unrolled, exact: 18 bytes a pixel.
R3_NAKED static void lp_jump(R3_ARGS_ASM) {
    __asm__ volatile(R3_IN "0: cmp r1, #32\n bhi 4f\n" R3_SWAP "add r7, r1, r1, lsl #3\n adr.w r6, 9f + 1\n sub r6, r6, r7, lsl #1\n add r0, r0, r1, lsl #1\n subs r0, #64\n bx r6\n"
                           ".balign 4\n .set at, 0\n .rept 16\n" R3_PIX_EXACT("r3", "at") ".set at, at + 2\n" R3_PIX_EXACT("r4", "at") ".set at, at + 2\n .endr\n"
                           "9: pop {r4-r7, pc}\n"
                           "4: movs r6, #16\n subs r1, #32\n 6:\n" R3_PIX_EXACT("r3", "0") R3_PIX_EXACT("r4", "2") "adds r0, #4\n subs r6, #1\n bne 6b\n b 0b\n");
}

#define R3_TO_SHORT /* 7 cycles */ \
    "lsrs r7, r2, #22\n add r2, r7, r2, lsl #16\n mov.w r6, #0x200000\n adds r7, r3, r6\n asrs r7, r7, #22\n add r3, r7, r3, lsl #16\n" \
    "adds r7, r4, r6\n asrs r7, r7, #22\n add r4, r7, r4, lsl #16\n"
#define R3_PIX_SHORT(step, at) "and r5, r2, #0x3E0\n add.w r5, r5, r2, lsr #27\n adds r2, r2, " step "\n ldrh.w r5, [r12, r5, lsl #1]\n strh r5, [r0, #" at "]\n"
#define R3_PIX_SHORT2(step, at) "and r5, r2, #0x3E0\n add.w r5, r5, r2, lsr #27\n ldrh.w r5, [r12, r5, lsl #1]\n adds r2, r2, " step "\n strh r5, [r0, #" at "]\n"
#define R3_SHORT_BODY(PIX) \
    __asm__ volatile(R3_IN R3_TO_SHORT "0: cmp r1, #32\n bhi 4f\n" R3_SWAP "adr.w r6, 9f + 1\n sub r6, r6, r1, lsl #4\n add r0, r0, r1, lsl #1\n subs r0, #64\n bx r6\n" \
                           ".balign 4\n .set at, 0\n .rept 16\n" PIX("r3", "at") ".set at, at + 2\n" PIX("r4", "at") ".set at, at + 2\n .endr\n" \
                           "9: pop {r4-r7, pc}\n" \
                           "4: movs r6, #16\n subs r1, #32\n 6:\n" PIX("r3", "0") PIX("r4", "2") "adds r0, #4\n subs r6, #1\n bne 6b\n b 0b\n")
// Unrolled, short: 16 bytes a pixel, so the way in is one shift.
R3_NAKED static void lp_short(R3_ARGS_ASM) { R3_SHORT_BODY(R3_PIX_SHORT); }
// The same, the step between load and store.
R3_NAKED static void lp_short2(R3_ARGS_ASM) { R3_SHORT_BODY(R3_PIX_SHORT2); }
// Two pixels a round, short.
R3_NAKED static void lp_short_pair(R3_ARGS_ASM) {
    __asm__ volatile(R3_IN R3_TO_SHORT "subs r1, #2\n blo 2f\n"
                           "1: and r5, r2, #0x3E0\n add.w r5, r5, r2, lsr #27\n adds r2, r2, r3\n and r6, r2, #0x3E0\n add.w r6, r6, r2, lsr #27\n adds r2, r2, r4\n"
                           "ldrh r5, [r12, r5, lsl #1]\n ldrh r6, [r12, r6, lsl #1]\n strh r5, [r0, #0]\n strh r6, [r0, #2]\n"
                           "adds r0, #4\n subs r1, #2\n bhs 1b\n"
                           "2: lsls r1, r1, #31\n beq 3f\n and r5, r2, #0x3E0\n add.w r5, r5, r2, lsr #27\n ldrh r5, [r12, r5, lsl #1]\n strh r5, [r0]\n"
                           "3: pop {r4-r7, pc}\n");
}
// Eight pixels a round, short, in pairs.
#define R3_TWO(o0, o1) \
    "and r5, r2, #0x3E0\n add.w r5, r5, r2, lsr #27\n adds r2, r2, r3\n and r6, r2, #0x3E0\n add.w r6, r6, r2, lsr #27\n adds r2, r2, r4\n" \
    "ldrh r5, [r12, r5, lsl #1]\n ldrh r6, [r12, r6, lsl #1]\n strh r5, [r0, #" o0 "]\n strh r6, [r0, #" o1 "]\n"
R3_NAKED static void lp_short_eight(R3_ARGS_ASM) {
    __asm__ volatile(R3_IN R3_TO_SHORT "subs r1, #8\n blo 2f\n 1:\n" R3_TWO("0", "2") R3_TWO("4", "6") R3_TWO("8", "10") R3_TWO("12", "14")
                     "adds r0, #16\n subs r1, #8\n bhs 1b\n"
                     "2: adds r1, #6\n bmi 4f\n 3:\n" R3_TWO("0", "2") "adds r0, #4\n subs r1, #2\n bpl 3b\n"
                     "4: lsls r1, r1, #31\n beq 5f\n and r5, r2, #0x3E0\n add.w r5, r5, r2, lsr #27\n ldrh r5, [r12, r5, lsl #1]\n strh r5, [r0]\n"
                     "5: pop {r4-r7, pc}\n");
}

// Design B, four pixels a round: two words of numbers, four loads in a row, two stores. d and the numbers begin at an even pixel, n is any number.
R3_NAKED static void lp_b(R3_ARGS_ASM) {
    __asm__ volatile(R3_IN "mov lr, r2\n subs r1, #4\n blo 2f\n"
                           "1: ldrh r2, [lr, #0]\n ldrh r3, [lr, #2]\n ldrh r4, [lr, #4]\n ldrh r5, [lr, #6]\n add.w lr, lr, #8\n"
                           "ldrh r2, [r12, r2, lsl #1]\n ldrh r3, [r12, r3, lsl #1]\n ldrh r4, [r12, r4, lsl #1]\n ldrh r5, [r12, r5, lsl #1]\n"
                           "strh r2, [r0, #0]\n strh r3, [r0, #2]\n strh r4, [r0, #4]\n strh r5, [r0, #6]\n"
                           "adds r0, #8\n subs r1, #4\n bhs 1b\n"
                           "2: adds r1, #4\n beq 4f\n"
                           "3: ldrh r2, [lr], #2\n ldrh r2, [r12, r2, lsl #1]\n strh r2, [r0], #2\n subs r1, #1\n bne 3b\n"
                           "4: pop {r4-r7, pc}\n");
}
R3_NAKED static void lp_b_word(R3_ARGS_ASM) { // the same with words
    __asm__ volatile(R3_IN "mov lr, r2\n subs r1, #4\n blo 2f\n"
                           "1: ldrd r2, r4, [lr], #8\n lsrs r3, r2, #16\n uxth r2, r2\n lsrs r5, r4, #16\n uxth r4, r4\n"
                           "ldrh r2, [r12, r2, lsl #1]\n ldrh r3, [r12, r3, lsl #1]\n ldrh r4, [r12, r4, lsl #1]\n ldrh r5, [r12, r5, lsl #1]\n"
                           "orr r2, r2, r3, lsl #16\n orr r4, r4, r5, lsl #16\n strd r2, r4, [r0], #8\n"
                           "subs r1, #4\n bhs 1b\n"
                           "2: adds r1, #4\n beq 4f\n"
                           "3: ldrh r2, [lr], #2\n ldrh r2, [r12, r2, lsl #1]\n strh r2, [r0], #2\n subs r1, #1\n bne 3b\n"
                           "4: pop {r4-r7, pc}\n");
}
#else // on the PC: the C version stands in, which gives the pixels the assembly has to give
#define lp_pair lp_c
#define lp_jump lp_c
#define lp_short lp_short_c
#define lp_short2 lp_short_c
#define lp_short_pair lp_short_c
#define lp_short_eight lp_short_c
#define lp_b lp_b_c
#define lp_b_word lp_b_c
#endif

typedef void (*r3_loop)(R3_ARGS);
enum { LP_EMPTY, LP_C, LP_C4, LP_PAIR, LP_JUMP, LP_SHORT_C, LP_SHORT, LP_SHORT2, LP_SHORT_PAIR, LP_SHORT_EIGHT, LP_B_C, LP_B, LP_B_WORD, LP_N };
#define R3_LOOPS {lp_empty, lp_c, lp_c4, lp_pair, lp_jump, lp_short_c, lp_short, lp_short2, lp_short_pair, lp_short_eight, lp_b_c, lp_b, lp_b_word}
