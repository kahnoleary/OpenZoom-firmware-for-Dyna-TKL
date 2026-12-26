// SPDX-License-Identifier: GPL-3.0-or-later
// Part of screen.c, only with BLE: who has the 8 KB of RAM from 0x11001000 (docs/screen-ram-clock.md), for code that is too slow from the flash.
//
// Four take turns, with 0.5 ms for the change:
//   - the menu, Glass and Calm (section .low, menu_hw.h, looks.h): linked for this RAM, so it can run only while it is there. Every way in goes through
//     low_menu().
//   - the drawing path of a moving theme (TH_PATH, section .path): linked for the flash, where it always runs, and a copy of it here is used while it is
//     here (th_path_off, TH_VIA). That is right only if nothing in it depends on where it lies: calls inside it are relative, all others absolute (TH_OUT),
//     and no constant points into it. test/path_check.py checks that in the finished image.
//   - a film (section .film, film.h): linked for this RAM too, with its buffers behind it. Every way in goes through low_film().
//   - the built-in clock while it is drawn (section .mill, mill.h): the same, through low_mill().
// The change happens in the main loop only, never during a step that runs from here: commands (a key opens the menu, an upload draws its page) wait in
// the receive ring until such a step has ended (low_hold). No interrupt handler uses either.
#pragma once
extern uint32_t __path_start[], __path_end[], __low_bss_end[];
#ifdef OZ_MENU
extern uint32_t __low_load[], __low_start[], __low_end[], __film_load[], __film_start[], __film_end[], __mill_load[], __mill_start[], __mill_end[];
extern uint32_t __scene_load[], __scene_start[], __scene_end[];
static uint8_t  scene_in; // the live 3D's code is in its place
#endif
enum { LOW_NONE, LOW_MENU, LOW_PATH, LOW_FILM, LOW_MILL };
static uint8_t  low_has;
static uint8_t  low_steps;   // the main loop is about to draw a step: the only place where the path may be copied
static uint16_t low_swaps;   // how often the RAM was filled
static uint32_t th_path_off; // from the path in the flash to its copy, 0: there is none

TH_CODE static void low_drop(void) { // something writes over it
    low_has     = LOW_NONE;
    th_path_off = 0;
}

TH_CODE static int low_copy(const uint32_t *from, uint32_t *to, uint32_t words) {
    uint32_t bad = 0;
    low_drop();
    low_swaps++;
    if (!rest_ok) { // this RAM failed its test
        return 0;
    }
    for (uint32_t i = 0; i < words; i++) {
        ((volatile uint32_t *)to)[i] = from[i];
    }
    for (uint32_t i = 0; i < words; i++) {
        bad |= ((volatile uint32_t *)to)[i] ^ from[i];
    }
    __asm__ volatile("dsb\n isb" ::: "memory");
    return !bad;
}

TH_CODE static void path_load(void) {
    if (low_has != LOW_PATH && low_copy(__path_start, __low_bss_end, (uint32_t)(__path_end - __path_start))) {
        low_has     = LOW_PATH;
        th_path_off = (uint32_t)__low_bss_end - (uint32_t)__path_start;
    }
}

// Around everything that runs through the path and looks after the keyboard meanwhile (th_motion): a command could load the menu's code over it.
TH_CODE static uint8_t low_hold(void) { // -> what low_free wants to know
    if (low_steps) {
        path_load();
    }
    uint8_t held = th_path_off && !rx_busy;
    rx_busy |= held;
    return held;
}
TH_CODE static void low_free(uint8_t held) {
    if (held) {
        rx_busy = 0;
    }
}

#ifdef OZ_MENU
TH_CODE static int mn_load(void) {
    if (low_has != LOW_MENU && low_copy(__low_load, __low_start, (uint32_t)(__low_end - __low_start))) {
        low_has = LOW_MENU;
    }
    return low_has == LOW_MENU;
}
static void fault_stop(void);
TH_CODE static void low_menu_load(void) {
    if (!mn_load()) {
        fault_stop(); // cannot be: lk_ok and the menu's opening have loaded it before
    }
}
static void low_film(void) {
    if (low_has != LOW_FILM) {
        if (!low_copy(__film_load, __film_start, (uint32_t)(__film_end - __film_start))) {
            fault_stop(); // cannot be: fm_ready has seen that this RAM works
        }
        low_has = LOW_FILM;
    }
}
TH_FAR_CODE static void low_mill(void) {
    if (low_has != LOW_MILL) {
        if (!low_copy(__mill_load, __mill_start, (uint32_t)(__mill_end - __mill_start))) {
            fault_stop(); // cannot be: lk_ok has seen that this RAM works
        }
        low_has = LOW_MILL;
    }
}
static inline __attribute__((always_inline)) void low_menu(void) {
    if (low_has != LOW_MENU) {
        low_menu_load();
    }
}
#endif
