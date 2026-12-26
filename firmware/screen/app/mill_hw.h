// SPDX-License-Identifier: GPL-3.0-or-later
// Part of screen.c, only with the menu (OZ_MENU): what mill.h needs from the hardware of the screen module.
#pragma once
// The first 192 KB of the flash are full: the code lies behind the radio words, with its pictures. What works on every pixel runs from the 8 KB of RAM from
// 0x11001000 while the clock is drawn (low_ram.h). The page at rest lies in the PSRAM where a moving theme keeps its rows (TH_ROWS): never both at once.
#define ML_BASE 0x22080000UL
#define ML_CODE __attribute__((section(".far.mill.text"), noinline))
#define ML_FAST __attribute__((section(".mill.text"), noinline, optimize("O2", "no-tree-loop-distribute-patterns", "no-tree-vectorize")))
#define ML_DATA __attribute__((section(".mill_bss")))
#define ML_NEED() low_mill()
#define ML_ASIDE() (sn_mode != SN_OFF)
#define ML_HOLD() ml_hold()       // what the keyboard sends waits in the ring: a command could load other code over ours
#define ML_FREE(held) rx_busy &= (uint8_t)~(held)
#define ML_PACE(x) ml_pace((uint32_t)(x))
static void low_mill(void);
static void ml_pace(uint32_t x);
TH_CODE static uint8_t ml_hold(void) {
    uint8_t held = !rx_busy;
    rx_busy |= held;
    return held;
}
