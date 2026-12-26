// SPDX-License-Identifier: GPL-3.0-or-later
// The screen's own code for uploads (oza_upload.h, fwup.h, rx_ring.h, and from screen.c, cut out by test_link_sim.py into from_screen.h, the frame
// parser and the answers) with a simulated flash that takes its time (link_sim.c).
#include <setjmp.h>
#include <stdint.h>
#include <string.h>

uint8_t         scr_flash[0x1000000];
extern uint32_t t_sector, t_block, t_page, t_chunk; // us
extern uint32_t scr_baud;
uint32_t        scr_cost; // what the command that runs has taken so far
uint32_t        ms_now;
int             scr_bad, scr_resets, scr_weak_every, scr_cut_copy; // scr_cut_copy: a byte from the keyboard cuts a write short (flash_put in screen.c)
int             sim_coming(void);
static int      protected_ = 1, weak_n;
static uint8_t  page, page_change, oza_ok, theme_changed, px_active, ble_origin;
static uint32_t play_stats(void) { return 0; }
static uint32_t play_counts(void) { return 0; }
void            sim_scr_tx(uint8_t b);
static void     uart_putc(char c) { sim_scr_tx((uint8_t)c); }

static void spent(uint32_t at, uint32_t n) {
    scr_bad += at + n > 0xFF0000u || (at < 0x200000u && !scr_resets);
}
static void fl_erase(uint32_t at, uint32_t n) {
    spent(at, n);
    scr_cost += n == 0x10000u ? t_block : t_sector * (n / 0x1000u);
    if (!protected_) {
        memset(scr_flash + at, 0xFF, n);
    }
}
static void fl_write(uint32_t at, uint32_t n, const uint8_t *b) {
    spent(at, n);
    scr_bad += ((at | n) & 7u) != 0;
    scr_cost += t_page * ((at + n - 1u) / 256u - at / 256u + 1u);
    int weak = (scr_weak_every && ++weak_n % scr_weak_every == 0) || (scr_cut_copy && sim_coming());
    for (uint32_t i = 0; i < n && !protected_; i++) {
        scr_flash[at + i] &= weak && i > n / 2u ? 0xFF : b[i];
    }
}
#define FL_BEGIN() ((void)0)
#define FL_DONE() ((void)0)
#define FL_ERASE(offset, size) fl_erase((offset), (size))
#define FL_ERASE_BLOCK(offset) fl_erase((offset), 0x10000u)
#define FL_WRITE(offset, n, buf) fl_write((offset), (n), (buf))
#define FL_STATUS(value) (protected_ = ((value)&0x7C) != 0)
#define FL_PTR(offset) ((const uint8_t *)scr_flash + (offset))
void sim_scr_speed(uint8_t index);
void sim_to_rom(void);
#define LINK_SPEED(index) sim_scr_speed(index)
static uint8_t sector[0x1000] __attribute__((aligned(8)));
static jmp_buf restarted;
#define FWU_BUF sector
#define FWU_BSS
#define FWU_COLD
#define FWU_ALLOWED() (!ble_origin)
#define FWU_OPEN() ((void)0)
#define FWU_RESET() longjmp(restarted, 1)
#define TH_CODE
#define OZ_FWUP
static void send_reply(uint8_t cmd, uint8_t status, uint32_t value);
static void send_sums(uint8_t cmd, uint8_t status, uint32_t value, const uint8_t *data, uint32_t n);
static void up_show(void);
#define UP_SHOW() up_show()
int            scr_small_ring; // a module whose PSRAM does not work, or a screen from before the larger ring
static uint8_t rxq_large;
static int     rxq_move(int large);
#define UP_ROOM() (scr_small_ring ? 512u : 0x8000u)
#define UP_WIDE(on) ((on) ? (!scr_small_ring && rxq_move(1)) : (rxq_large && rxq_move(0)))
#include "oza_upload.h"
static void handle_frame(uint8_t cmd, const uint8_t *p, uint16_t n);
#include "from_screen.h" // rx_byte, RXQ_SIZE, send_reply, send_sums, send_info, send_ack

static uint8_t fifo[16];
static int     fifo_n;
static uint8_t fifo_get(void) {
    uint8_t b = fifo[0];
    memmove(fifo, fifo + 1, (size_t)--fifo_n);
    return b;
}
#define RX_HW_READY() (fifo_n > 0)
#define RX_HW_BYTE() fifo_get()
#define RX_NOW ms_now
#define RX_DROP_HALF() (rx.have = 0)
#define RX_BYTE(b) rx_byte(b)
int scr_no_hold; // a screen from before RX_HOLD
#define RX_HOLD() (up_cmd && !scr_no_hold)
static uint8_t ring_large[0x8000];
#define RXQ_BIG ring_large
#define RXQ_BIG_SIZE 0x8000u
#define RX_LOCK() ((void)0)
#define RX_UNLOCK() ((void)0)
#include "rx_ring.h"
int scr_ring_large(void) { return rxq_large; }

int scr_old; // the last order of 0x63 it knows: 10 from before the sums and the copy, 7 from before the update while it runs; 0: all
int scr_frames_dropped, scr_most_waiting;
int scr_draws; // us: a theme is on the display, every turn of the main loop draws a page unless an upload runs
static void handle_frame(uint8_t cmd, const uint8_t *p, uint16_t n) { // the part of screen.c's that matters here
    if (cmd >= 0x60 && cmd <= 0x64) {
        if (!up_cmd && n <= CHUNK_MAX + 5u && n >= 1 && p[0] == 0x00) {
            memcpy(up_buf, p, n);
            up_len = n;
            up_cmd = cmd;
        } else {
            scr_frames_dropped++;
        }
        return;
    }
    if (cmd == 0x7E) { // to_rom.h
        send_reply(cmd, 0, 0);
        sim_to_rom();
    } else if (cmd == 0xFB) {
        send_info();
    } else if (cmd == 0x31 || cmd == 0x32 || cmd == 0x35 || cmd == 0x38 || cmd == 0x39) {
        send_ack(cmd);
    }
}
void scr_byte(uint8_t b) { // from the wire, at any time: the receive interrupt
    if (fifo_n < 16) {
        fifo[fifo_n++] = b;
    }
    rxq_fill();
    if (scr_draws) { // it is drawing a page: frames are taken out of the ring in between, orders run when the page is done
        rxq_dispatch();
    }
    int waiting      = (rxq_head - rxq_tail) & (int)RXQ_MASK;
    scr_most_waiting = waiting > scr_most_waiting ? waiting : scr_most_waiting;
}
int scr_lost(void) { return rxq_lost; }
int scr_uploading(void) { return up.active; }
void scr_power(void) { // the module starts
    memset(&up, 0, sizeof up);
    memset(&rx, 0, sizeof rx);
    up_cmd = 0;
    fwu_size = 0;
    link_speed = 0;
    sim_scr_speed(0);
    protected_ = 1;
    fifo_n = rxq_head = rxq_tail = rxq_large = 0;
}
int             scr_late_draw; // a screen from before UP_SHOW: it draws after its answer, while the next two frames come in
int             scr_fell_back; // to the slow link speed by itself
static uint32_t shown;
static void     draw(void) { // the page: the whole of it, then every new per cent. Nothing leaves the ring meanwhile
    uint32_t pct = 100u * up.next / (up.total ? up.total : 1u);
    scr_cost += page_change ? 40000u : pct != shown ? 12000u : 0u;
    shown       = pct;
    page_change = up_progress_dirty = 0;
}
static void up_show(void) {
    if (!scr_late_draw) {
        draw();
    }
}
// One turn of the main loop. The work is done at once, its time is counted in scr_cost and the answers leave after it.
void scr_turn(void) {
    rxq_dispatch();
    if (scr_draws && !up.active) {
        scr_cost += (uint32_t)scr_draws;
    }
    if (up_cmd) {
        scr_cost += t_chunk;
        if (scr_old && up_cmd == 0x63 && ((uint8_t *)up_buf)[1] > scr_old) {
            up_cmd  = 0;
            link_at = ms_now;
            send_reply(0x63, UP_BAD_REQUEST, 0);
        } else {
            upload_command();
        }
        link_at = up.at = ms_now + scr_cost / 1000u;
        if (fwu_size) {
            scr_resets++;
            if (!setjmp(restarted)) {
                fwu_copy(fwu_size, 0);
            }
            scr_cost += 1000000u;
            scr_power();
        }
        return;
    }
    uint8_t was = link_speed;
    link_task();
    scr_fell_back += was && !link_speed;
    if (up.active && (page_change || up_progress_dirty)) {
        draw();
    }
}
