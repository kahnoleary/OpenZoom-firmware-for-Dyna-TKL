// SPDX-License-Identifier: GPL-3.0-or-later
// Part of screen.c, only with the menu (OZ_MENU): how a film reaches the display and when it goes on (film.h, film_hw.h).
#pragma once
#define FM_LINE_NS 37000u // a line of the panel takes 37.0 us at both speeds (measured, docs/screen-mcu-analysis.md, question 4)
#define FM_PERIOD_US (hz_fast ? 16633u : 21238u)

// The panel's signal is high between two pictures: it begins with line 0 when it falls.
TH_CODE static int fm_look(void) { // -> 1: it has just begun
    uint8_t high = (REG(GPIO_BASE) & PA3) != 0;
    int     fell = fm_te.level && !high;
    fm_te.level  = high;
    if (fell) {
        fm_te.at = CYCLES();
    }
    return fell;
}

FM_FAST static int fm_wait(void) { // for the strip that is being sent
    uint32_t t0 = CYCLES();
    while (REG(DMA_CHEN) & 1u) {
        uint32_t gone = CYCLES() - t0;
        if (gone > 20u * clk_mhz) {
            uart_rx_poll();
        }
        if (gone > 100000u * clk_mhz) { // a lost one: the page is drawn without DMA from now on, and without the film
            REG(DMA_CHEN) = 0x100;
            fast_mode &= (uint8_t)~FM_DMA;
            dma_fails++;
            page_change = 1;
            return 0;
        }
    }
    return 1;
}

// Waits until the panel has gone past line l, so that what is written there shows at the next refresh, all of it.
TH_FAR_CODE static void fm_pace(uint32_t l) { // (it only waits: not worth the RAM)
    uint32_t need = (l + 2u) * (FM_LINE_NS / 1000u) * clk_mhz, t0 = CYCLES();
    if (t0 - fm_te.at >= need) {
        return;
    }
    while (CYCLES() - fm_te.at < need) {
        uart_rx_poll();
    }
    fm_te.wait += CYCLES() - t0;
}

TH_CODE static void fm_begin(void) {
    (void)mn_begin(); // the whole panel, in its own order
}

TH_CODE static void fm_line(uint32_t l) { // the stream goes on at line l
    uint8_t rows[4] = {(uint8_t)(l >> 8), (uint8_t)l, (W - 1u) >> 8, (W - 1u) & 0xFFu};
    (void)fm_wait();
    REG(SSI_DMACR) = 0;
    px_end();
    lcd_cmd(0x2B, rows, 4);
    px_begin();
    REG(SSI_DMACR) = 0x02;
}

FM_FAST static void fm_send(const uint32_t *p) {
    if (!fm_wait()) {
        return;
    }
    REG(DMA_CH0 + 0x00) = (uint32_t)p;
    REG(DMA_CH0 + 0x08) = SSI_DR;
    REG(DMA_CH0 + 0x1C) = 344u;
    REG(DMA_CLEAR_TFR)   = 1;
    REG(DMA_CLEAR_BLOCK) = 1;
    REG(DMA_CLEAR_ERR)   = 1;
    __asm__ volatile("dmb" ::: "memory"); // the strip is in the RAM before the DMA reads it
    REG(DMA_CHEN) = 0x101;
}

TH_CODE static void fm_end(void) {
    (void)fm_wait();
    mn_end();
}

TH_CODE static void film_task(uint8_t tp) { // each turn of the main loop on a page with a film: once per refresh of the panel at most
    uint32_t gone = fm_te.late, us = FM_PERIOD_US;
    if (FM_ASIDE()) {
        return;
    }
    fm_te.late = 0;
    if (fm_look()) {
        gone     = ((ms_now - fm_te.ms) * 1000u + us / 2u) / us;
        gone     = gone ? gone : 1u;
        fm_te.ms = ms_now;
    } else if (gone && CYCLES() - fm_te.at + fm.work * 10u * clk_mhz < (us + 11000u) * clk_mhz) { // begun late: done before the panel comes to the last lines again?
        fm_te.ms += (gone * us + 500u) / 1000u;
    } else if (ms_now - fm_te.ms > 100u) { // no signal: go on without it
        gone     = 1;
        fm_te.at = CYCLES();
        fm_te.ms = ms_now;
    } else {
        return;
    }
    uint32_t t0 = CYCLES();
    uint8_t  held = !rx_busy; // what the keyboard sends waits in the ring: a command could load other code over ours
    rx_busy |= held;
    fm_te.wait = 0;
    fm_refresh(&ths, tp, gone, us, !hz_fast);
    if (held) {
        rx_busy = 0;
    }
    uint32_t now = CYCLES(), all = us * clk_mhz;
    if (now - t0 > 20u * clk_mhz) { // something was sent
        uint32_t work = (now - t0 - fm_te.wait) / (10u * clk_mhz);
        work          = work > 0xFFFFu ? 0xFFFFu : work;
        if (fm.was_new < 2u) {
            *(fm.was_new ? &fm.work : &fm.dots) = (uint16_t)work;
            fm.one   = fm.news == 1u ? (uint16_t)work : fm.one;
            fm.worst = work > fm.worst ? (uint16_t)work : fm.worst;
        }
        step_last     = (uint16_t)(work / 10u);
        step_worst    = step_last > step_worst ? step_last : step_worst;
    }
    while (now - fm_te.at >= all) {
        fm_te.at += all;
        fm_te.late++;
    }
    fm_te.level = (REG(GPIO_BASE) & PA3) != 0;
}

// While a changed widget is drawn into the film's pictures (the clock with its dark edge takes 0.1 s): the film's next step, when it is time. The old
// text stays on the display until all of the new one is there.
TH_CODE TH_OUT static void film_between(void) {
    if (!fm.between || fm.inside || low_has != LOW_FILM) {
        return;
    }
    uint8_t mode = sn_mode, face = fm.face;
    sn_mode   = SN_OFF;
    fm.face   = 0;
    fm.inside = 1;
    tick_poll(); // the main loop does not come by meanwhile
    film_task((uint8_t)(fm.between - 1u));
    fm.inside = 0;
    fm.face   = face;
    sn_mode   = mode;
}

// The 8 KB from 0x1100C000 belong to the live 3D (section .scene, scene_hw.h) from the first page with it on; nothing takes turns there. The notifications
// lie in the PSRAM, which a film, and so a scene, needs anyway.
TH_FAR_CODE static int low_scene(void) { // -> it is there
    if (!scene_in && rest_ok && ble_psram_ok) {
        uint32_t bad = 0, words = (uint32_t)(__scene_end - __scene_start);
        for (uint32_t i = 0; i < words; i++) {
            ((volatile uint32_t *)__scene_start)[i] = __scene_load[i];
        }
        for (uint32_t i = 0; i < words; i++) {
            bad |= ((volatile uint32_t *)__scene_start)[i] ^ __scene_load[i];
        }
        __asm__ volatile("dsb\n isb" ::: "memory");
        sc.b     = 0;
        rest_ok  = 2; // the upper half is in use
        scene_in = !bad;
    }
    return scene_in;
}

// ---------------------------------------------------------------- the built-in clock (mill.h)

ML_CODE static void ml_pace(uint32_t x) { // until the panel, which goes from the right to the left, has passed column x
    uint32_t need = (TH_W - x + 2u) * (FM_LINE_NS / 1000u) * clk_mhz;
    while (CYCLES() - fm_te.at < need) {
        uart_rx_poll();
    }
}

TH_FAR_CODE static void mill_task(void) { // each turn of the main loop on its page: a step once per refresh of the panel, while something moves
    if (!ml.moves || ML_ASIDE()) {
        return;
    }
    if (fm_look()) {
        fm_te.ms = ms_now;
    } else if (ms_now - fm_te.ms <= 30u) {
        return;
    } else { // no signal, or this is the first look
        fm_te.at = CYCLES() - FM_PERIOD_US * clk_mhz;
        fm_te.ms = ms_now;
    }
    uint32_t t0 = CYCLES();
    uint8_t  held = ML_HOLD();
    ml_step(ms_now);
    ML_FREE(held);
    uint32_t work = (CYCLES() - t0) / (clk_mhz * 100u);
    step_last     = (uint16_t)(work > 0xFFFFu ? 0xFFFFu : work);
    step_worst    = step_last > step_worst ? step_last : step_worst;
    fm_te.level   = (REG(GPIO_BASE) & PA3) != 0;
}
