// SPDX-License-Identifier: GPL-3.0-or-later
// Part of screen.c, only in the test build (OZ_MENU): what menu.h needs from the hardware of the screen module.
#pragma once
#if !defined(BLE) || defined(OZ_PERF)
#error "OZ_MENU needs the BLE=1 build and has its own frame times: not together with OZ_PERF"
#endif

static uint32_t mn_drawn_at; // ms_now when the page was last drawn whole

// The code that runs for every column lies in the 8 KB of RAM nothing else uses (0x11001000, docs/screen-ram-clock.md). The self-test at the start writes
// over it, and so does a moving theme's drawing (low_ram.h): mn_load copies it there again.
#define MN_FAST __attribute__((section(".low.text")))
#define MN_FAST_DATA __attribute__((section(".low.rodata")))
#define MN_DATA __attribute__((section(".low_bss")))
#define MN_LOAD() mn_load()
#define MN_NEED() low_menu()

// The whole panel in the order it is refreshed: the display's rotation (0x36) is off for the length of a frame, so a column of ours is a line of its own.
// Rotated, the firmware uses 0xA0 (exchange, long side mirrored); without the exchange x = 319 is its line 0, or its last one if mirrored (0x80).
TH_CODE static int mn_begin(void) {
    static const uint8_t cols[4] TH_DATA = {0, Y_OFFSET, 0, Y_OFFSET + H - 1u}, rows[4] TH_DATA = {0, 0, (W - 1u) >> 8, (W - 1u) & 0xFFu};
    if (!(fast_mode & FM_QUAD) || !(fast_mode & FM_DMA)) {
        return 0;
    }
    lcd_cmd1(0x36, sn_rev ? 0x00 : 0x80);
    lcd_cmd(0x2A, cols, 4);
    lcd_cmd(0x2B, rows, 4);
    px_begin();
    REG(SSI_DMATDLR) = 15;
    REG(SSI_DMACR)   = 0x02;
    REG(DMA_CH0 + 0x10) = 0;
    // As dma_fill, but the source moves on.
    REG(DMA_CH0 + 0x18) = 1u << 1 | 2u << 4 | 2u << 7 | 1u << 11 | 3u << 14 | 1u << 20;
    REG(DMA_CH0 + 0x40) &= ~(7u << 5 | 1u << 8 | 3u << 10);
    REG(DMA_CH0 + 0x44) = (REG(DMA_CH0 + 0x44) & ~(1u << 1 | 0xFu << 11)) | 1u << 1 | 1u << 11;
    return 1;
}

MN_FAST static int mn_wait(void) { // for the block that is being sent; a lost one ends the menu, and page_change draws the page without DMA
    uint32_t t0 = CYCLES();
    while (REG(DMA_CHEN) & 1u) {
        uint32_t gone = CYCLES() - t0;
        if (gone > 20u * clk_mhz) { // a line alone is not worth a look at the keyboard
            uart_rx_poll();
        }
        if (gone > 100000u * clk_mhz) {
            REG(DMA_CHEN) = 0x100;
            fast_mode &= (uint8_t)~FM_DMA;
            dma_fails++;
            return 0;
        }
    }
    return 1;
}

MN_FAST static int mn_send(const uint32_t *p, uint32_t words) { // starts it as soon as the one before is through; at most 4095
    if (!mn_wait()) {
        return 0;
    }
    REG(DMA_CH0 + 0x00) = (uint32_t)p;
    REG(DMA_CH0 + 0x08) = SSI_DR;
    REG(DMA_CH0 + 0x1C) = words;
    REG(DMA_CLEAR_TFR)   = 1;
    REG(DMA_CLEAR_BLOCK) = 1;
    REG(DMA_CLEAR_ERR)   = 1;
    __asm__ volatile("dmb" ::: "memory"); // the line is in the RAM before the DMA reads it
    REG(DMA_CHEN) = 0x101;
    return 1;
}

TH_CODE static void mn_end(void) {
    REG(SSI_DMACR) = 0;
    px_end();
    lcd_cmd1(0x36, 0xA0); // rotated again, as lcd_init sets it
    win_cols = win_rows = 0xFFFFFFFFu;
}

// One line, 344 bytes: ten times eight words and six, the longest reads the PSRAM can be asked for (docs/screen-psram.md section 6). In RAM.
__attribute__((noinline)) static void mn_copy(uint32_t *to, const uint32_t *from) {
    register uint32_t *d __asm__("r0") = to;
    register const uint32_t *s __asm__("r1") = from;
    __asm__ volatile("movs r2, #10\n"
                     "1: ldmia r1!, {r3-r6, r8-r10, r12}\n"
                     "stmia r0!, {r3-r6, r8-r10, r12}\n"
                     "subs r2, #1\n"
                     "bne 1b\n"
                     "ldmia r1!, {r3-r6, r8, r9}\n"
                     "stmia r0!, {r3-r6, r8, r9}\n"
                     : "+r"(d), "+r"(s)::"r2", "r3", "r4", "r5", "r6", "r8", "r9", "r10", "r12", "cc", "memory");
}

#define MN_NOW ms_now
#define MN_CYC CYCLES()
#define MN_MHZ clk_mhz
#define MN_POLL() uart_rx_poll()
#define MN_TE() (REG(GPIO_BASE) & PA3)
#define MN_HOME(all) (draw_status(all), (all) ? cover_paint() : (void)0)
#define MN_BLACKOUT() (page_change = 1)
#define MN_BEGIN() mn_begin()
#define MN_SEND(p, words) mn_send((p), (words))
#define MN_WAIT() mn_wait()
#define MN_END() mn_end()
#define MN_COPY(to, from) mn_copy((to), (from))
#define MN_STATE (&ths)
#define MN_PAGE page
#define MN_GOTO(p) mn_goto(p)
#define MN_GRID SN_BASE(1)
#define MN_LAYOUT mn_want
#define MN_ART __attribute__((section(".far.menu"))) // read where it lies: 215 KB behind the program
static void nt_pick(void);
TH_CODE static void mn_goto(uint32_t p) { // as the main loop does before it draws a new page
    page         = (uint8_t)p;
    dirty_status = dirty_time = 0;
    nt_pick();
}
#define MN_FILM() mn_film() // or the built-in clock (mill.h), which draws itself at once too
#define MN_FILM_HOME() mn_film_home()
#define MN_FILM_BUSY() (ml_is(mn_theme_page()) && (ml.moves || !ml_on))
TH_CODE static uint8_t mn_theme_page(void) {
    return page ? (uint8_t)(page - 1u) : 0u;
}
static uint8_t mn_state; // menu.h
TH_FAR_CODE static int mn_film(void) {
    uint8_t tp = mn_theme_page();
    return page != 1u && tp < th_pages && (ml_is(tp) || (FM_OK() && fm_of(tp)));
}
TH_FAR_CODE static void mn_film_home(void) {
    uint8_t tp = mn_theme_page(), mode = sn_mode, pic = sn_pic;
    if (!ml_is(tp)) {
        fm_home(&ths, tp, (volatile uint16_t *)SN_BASE(0));
        return;
    }
    sn_mode = SN_ONLY;
    sn_pic  = 0;
    if (mn_state) { // the menu goes over it, or it is another page now
        draw_status(1);
    } else { // the display goes on showing the page: exactly what is on it
        th_draw(&ths, tp, 1);
    }
    sn_mode = mode;
    sn_pic  = pic;
}
#include "menu.h"

TH_CODE static void mn_drop(void) { // the RAM behind mn_old and the code is written over
    mn_stop();
}

// The choice of layout goes into the key store, so that it is there after a restart without the PC. Main loop, no menu, no upload.
TH_CODE static void mn_keep(void) {
    if (!mn_save || mn_state != MN_SHUT || up.active || pv_cmd) {
        return;
    }
    mn_save = 0;
    if (ble_keys_ok && ble_keys.pref != mn_want) {
        clk_normal(); // the flash is written at 48 MHz only
        (void)oks_set_pref(&ble_keys, mn_want);
    }
}

TH_CODE static int mn_shown(void) {
    return mn_state != MN_SHUT;
}

// The menu opens over every page but the upload's, and only with the PSRAM up. A banner that is showing goes. On the notifications page Select reads them
// (nt_nav comes first); there Back opens the menu.
TH_CODE static int mn_key_in(uint8_t dir) {
    if (dir == 5u) { // home at once: also out of the menu
        if (!mn_shown() || !power_on || up.active) {
            return 0;
        }
        mn_go      = 1;
        mn_to_page = 0;
        mn_nav(4, 0);
        mn_to_page = 0;
        return 1;
    }
    if (dir == 4u && !mn_shown() && nt_count && builtin_shown(2)) {
        dir = 3u;
    }
    int took = mn_nav(dir, power_on && !up.active && ble_psram_ok && page != PAGE_UPLOAD);
    if (took && toast_on) {
        toast_on     = 0;
        mn_have_home = 0;
    }
    return took;
}
