// SPDX-License-Identifier: GPL-3.0-or-later
// Data for the screen is scrambled on the USB cable (oza.scramble in the PC app). Some rows of bytes get damaged there far more often than others, for
// one the colour E5 69 XORed with 5A, over and over (docs/screen-transfer-speed.md). A fixed mask only moves that to another colour; a sequence that
// depends on the seed and the place lets nothing repeat.
#pragma once
#include <stdint.h>

static inline void zd_unscramble(uint8_t *to, const uint8_t *from, uint8_t n, uint8_t seed, uint16_t offset) {
    uint16_t x = (uint16_t)((seed * 0x0101u) ^ (offset * 0x6D2Bu) ^ 0xACE1u);
    while (n--) {
        x     = (uint16_t)(x * 0x6255u + 0x3619u);
        *to++ = *from++ ^ (uint8_t)(x >> 8);
    }
}
