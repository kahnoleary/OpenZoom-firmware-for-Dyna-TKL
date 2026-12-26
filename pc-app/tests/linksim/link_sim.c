// SPDX-License-Identifier: GPL-3.0-or-later
// The way from the PC to the screen in made-up time: USB reports at the polling interval, the keyboard's own code (kb_side.c), the UART with its
// speed on both ends, the screen's own code (scr_side.c) and its flash; and whatever can go wrong with a report or a byte on the way.
// test_link_sim.py builds it as a library and puts it under the PC app's own code. Nothing here talks to a real device.
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define API __attribute__((visibility("default")))
API uint32_t t_sector = 50000, t_block = 150000, t_page = 700, t_chunk = 400; // us: flash and handling, typical values of such chips, not measured
API uint32_t usb_us = 125, loop_us = 100;
API int      rate_out_lost, rate_out_bad, rate_out_twice, rate_in_lost, rate_wire; // one in so many (0 = never)
API uint32_t kb_baud = 115200, scr_baud = 115200;
API uint64_t now_us;
API int      kb_waited, in_most;
API uint8_t  boot_rom; // rom_model.h answers in place of the screen's firmware
API int      kb_status_changes; // somebody types meanwhile: the words a minute change
extern uint32_t scr_cost, ms_now;
extern uint8_t scr_flash[];

void zd_screen_init(void);
void zd_screen_task(void);
bool via_command_kb(uint8_t *data, uint8_t length);
void scr_byte(uint8_t b);
void scr_turn(void);
void scr_power(void);

static uint32_t seed = 1;
API void        sim_seed(uint32_t s) { seed = s; }
static int      one_in(int n) {
    seed = seed * 1103515245u + 12345u;
    return n && (seed >> 12) % (uint32_t)n == 0;
}
uint32_t timer_read32(void) { return (uint32_t)(now_us / 1000u) + 5000u; }

void zd_screen_status_user(uint8_t status[32]) {
    if (kb_status_changes) {
        status[19] = (uint8_t)(timer_read32() / 250u);
    }
}

// ---- queues of (when, data)
typedef struct {
    uint64_t at;
    uint8_t  d[32];
} report_t;
#define N 4096
static report_t out_q[N], in_q[N];
static unsigned out_r, out_w, in_r, in_w;
static uint64_t out_slot, in_slot;
typedef struct {
    uint64_t at; // may leave from then on
    uint8_t  b;
} byte_t;
#define M 65536
static byte_t   k2s[M], s2k[M];
static unsigned k2s_r, k2s_w, s2k_r, s2k_w;
static uint64_t k2s_free, s2k_free;
static uint8_t  kb_rx[4096];
static unsigned kb_rx_r, kb_rx_w;
static uint64_t kb_next, scr_next;

size_t oqGetEmptyI(void *q) { (void)q; return (size_t)SERIAL_BUFFERS_SIZE - (k2s_w - k2s_r); }
int    sim_coming(void) { return k2s_r != k2s_w; } // bytes are on their way to the screen
bool   oqIsEmptyI(void *q) { (void)q; return k2s_w == k2s_r && now_us >= k2s_free; }
size_t sdWriteTimeout(void *d, const uint8_t *b, size_t n, int t) {
    (void)d;
    (void)t;
    for (size_t i = 0; i < n; i++) {
        k2s[k2s_w++ % M] = (byte_t){now_us, b[i]};
    }
    return n;
}
size_t sdReadTimeout(void *d, uint8_t *b, size_t n, int t) {
    size_t i = 0;
    (void)d;
    (void)t;
    while (i < n && kb_rx_r != kb_rx_w) {
        b[i++] = kb_rx[kb_rx_r++ % sizeof kb_rx];
    }
    return i;
}
void sim_kb_reset(void) { kb_rx_r = kb_rx_w; }
API void sim_kb_restart(void) { // it starts anew, at the slow serial speed; the screen is still at the fast one
    out_r = out_w;
    in_r = in_w;
    k2s_r = k2s_w;
    kb_rx_r = kb_rx_w;
    zd_screen_init();
}
void raw_hid_send(uint8_t *data, uint8_t length) {
    (void)length;
    int waiting = 0; // the PC's driver takes one at every turn, whether the app reads or not
    for (unsigned i = in_w; i != in_r && in_q[(i - 1u) % N].at > now_us; i--) {
        waiting++;
    }
    in_most = waiting + 1 > in_most ? waiting + 1 : in_most;
    kb_waited += waiting >= 4; // the keyboard's own queue of four is full: here it would stand still until the PC has taken one
    if (one_in(rate_in_lost)) {
        return;
    }
    in_slot           = (in_slot > now_us ? in_slot : now_us) + usb_us;
    in_q[in_w % N].at = in_slot;
    memcpy(in_q[in_w++ % N].d, data, 32);
}
void sim_scr_tx(uint8_t b) { s2k[s2k_w++ % M] = (byte_t){now_us + scr_cost, b}; }
static uint32_t scr_baud_next; // the screen lets its last answer out before it changes over
static unsigned scr_baud_at;
void sim_scr_speed(uint8_t i) {
    static const uint32_t baud[3] = {115200, 461538, 923077};
    scr_baud_next = baud[i];
    scr_baud_at   = s2k_w;
}
#include "rom_model.h"

static uint8_t wire(uint8_t b, uint32_t from, uint32_t to) {
    if (from > to + to / 30u || to > from + from / 30u) {
        return (uint8_t)(b * 37u + 11u); // two speeds: nonsense arrives
    }
    return one_in(rate_wire) ? (uint8_t)(b ^ 0x10u) : b;
}

static void step(void) { // 10 us of everything
    now_us += 10;
    ms_now = (uint32_t)(now_us / 1000u);
    while (k2s_r != k2s_w && now_us >= k2s_free && now_us >= k2s[k2s_r % M].at) {
        uint8_t b = wire(k2s[k2s_r++ % M].b, kb_baud, boot_rom ? 115200 : scr_baud);
        k2s_free  = (k2s_free + 20 > now_us ? k2s_free : now_us) + 10000000u / kb_baud;
        if (boot_rom) {
            rom_byte(b);
        } else {
            scr_byte(b);
        }
    }
    while (s2k_r != s2k_w && now_us >= s2k_free && now_us >= s2k[s2k_r % M].at) {
        kb_rx[kb_rx_w++ % sizeof kb_rx] = wire(s2k[s2k_r++ % M].b, boot_rom ? 115200 : scr_baud, kb_baud);
        s2k_free                        = (s2k_free + 20 > now_us ? s2k_free : now_us) + 10000000u / (boot_rom ? 115200 : scr_baud);
    }
    if (scr_baud_next && s2k_r == scr_baud_at && now_us >= s2k_free) {
        scr_baud      = scr_baud_next;
        scr_baud_next = 0;
    }
    if (now_us >= kb_next) {
        kb_next = now_us + loop_us;
        for (int k = 0; k < 4 && out_r != out_w && now_us >= out_q[out_r % N].at; k++) {
            uint8_t d[32];
            memcpy(d, out_q[out_r++ % N].d, 32);
            via_command_kb(d, 32);
        }
        zd_screen_task();
    }
    if (rom_at && now_us >= rom_at) {
        rom_at = 0;
        sim_rom_start();
    }
    if (now_us >= scr_next && !boot_rom) {
        scr_cost = 0;
        scr_turn();
        scr_next = now_us + scr_cost + 30u;
        scr_cost = 0;
    }
}

API void sim_start(void) {
    memset(scr_flash, 0xFF, 0x1000000);
    zd_screen_init();
    scr_power();
    for (int i = 0; i < 60000; i++) {
        step();
    }
    in_r = in_w;
}
API void sim_run(uint32_t us) {
    for (uint64_t end = now_us + us; now_us < end;) {
        step();
    }
}
// Reports go out one at each turn of the PC; returns when the last one is with the keyboard.
API void sim_write(const uint8_t *d, int count) {
    for (int i = 0; i < count; i++, d += 32) {
        out_slot = (out_slot > now_us ? out_slot : now_us) + usb_us;
        int bad = one_in(rate_out_bad), lost = one_in(rate_out_lost), twice = one_in(rate_out_twice);
        for (int k = 0; k < (lost ? 0 : twice ? 2 : 1); k++) {
            out_q[out_w % N].at = out_slot;
            memcpy(out_q[out_w % N].d, d, 32);
            if (bad) {
                out_q[out_w % N].d[8 + (seed >> 7) % 24u] ^= 0x04;
            }
            out_w++;
        }
        while (now_us < out_slot) {
            step();
        }
    }
}
API int sim_read(uint8_t *d, uint32_t us) { // 1: a report, 0: none in that time
    for (uint64_t end = now_us + us;; step()) {
        if (in_r != in_w && now_us >= in_q[in_r % N].at) {
            memcpy(d, in_q[in_r++ % N].d, 32);
            return 1;
        }
        if (now_us >= end) {
            return 0;
        }
    }
}
void sim_to_rom(void) { rom_at = now_us + 450000u; }
API uint8_t *sim_flash(void) { return scr_flash; }
