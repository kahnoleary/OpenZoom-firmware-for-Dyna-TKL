// SPDX-License-Identifier: GPL-3.0-or-later
// Part of screen.c, only with the menu (OZ_MENU): what film.h needs from the hardware of the screen module.
#pragma once
// The code and the buffers lie in the 8 KB from 0x11001000 while a film plays (low_ram.h); the pictures in the free part of the PSRAM (snap.h).
#define TH_FILM
#define FM_PIC(i) ((volatile uint16_t *)(0x22100000UL + (uint32_t)(i) * 0x20000UL))
#define FM_OVER ((volatile uint32_t *)0x22160000UL) // 225 KB
#define PA_ST ((struct pa_state *)0x221E0000UL) // behind the pictures
#define PA_CODE TH_FAR_CODE
#define FM_OK() fm_ready()
#define FM_FAST __attribute__((section(".film.text"), noinline, optimize("O2", "no-tree-loop-distribute-patterns", "no-tree-vectorize")))
#define FM_TAB __attribute__((section(".film.rodata")))
#define FM_DATA __attribute__((section(".film_bss")))
#define FM_BSS __attribute__((section(".bss.ble_film")))
#define FM_NEED() low_film()
#define FM_INTO(i) fm_into(i)
#define FM_INTO_END() (sn_mode = fm_was.mode, sn_pic = fm_was.pic)
#define FM_SPAN(a, b) ((a) = sn_from, (b) = sn_to)
#define FM_ASIDE() (sn_mode != SN_OFF)
#define FM_BEGIN() fm_begin()
#define FM_LINE(l) fm_line(l)
#define FM_SEND(p) fm_send(p)
#define FM_END() fm_end()
#define FM_PACE(l) fm_pace(l)
#define FM_POLL() uart_rx_poll()
#define FM_BETWEEN() film_between()
#define TH_SCENE // live 3D objects over a film (scene.h)
#define SC_HW "scene_hw.h"
#define SC_NEED() low_scene()
static int low_scene(void);

static uint8_t ble_psram_ok, hz_fast;
static void    low_film(void);
static void    fm_begin(void);
static void    fm_line(uint32_t l);
static void    fm_send(const uint32_t *p);
static void    fm_end(void);
static void    fm_pace(uint32_t l);
static struct { uint8_t mode, pic; } fm_was FM_BSS;
static struct { // the panel's refresh
    uint32_t at;     // cycles when it began to show the lines
    uint32_t ms;     // the same as ms_now
    uint32_t begin;  // cycles when the step began
    uint32_t wait;   // of them only waited
    uint8_t  level, late; // late: refreshes that began while a step ran
} fm_te FM_BSS;

TH_CODE static int fm_ready(void) {
    return ble_psram_ok && rest_ok && (fast_mode & (FM_QUAD | FM_DMA)) == (FM_QUAD | FM_DMA);
}

TH_CODE static void fm_into(uint32_t i) { // the drawing goes into picture i of the film's
    fm_was.mode = sn_mode;
    fm_was.pic  = sn_pic;
    sn_mode     = SN_ONLY;
    sn_pic      = (uint8_t)(7u + i); // SN_BASE(7) is FM_PIC(0)
    sn_from     = TH_W;
    sn_to       = 0;
}
_Static_assert(SN_BASE(7) == 0x22100000UL, "FM_PIC and SN_BASE differ");
