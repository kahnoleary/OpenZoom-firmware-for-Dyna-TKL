// SPDX-License-Identifier: GPL-3.0-or-later
// The screen's receive ring (docs/screen-speed.md), shared by the firmware and its host test (test/rx_ring_host.c).
//
// Bytes from the keyboard go into a ring first, from the UART interrupt or from the poll. Frames are handled only
// outside pixel streams and never inside the handling of another frame, so a frame that draws (banner, album art)
// cannot cut into a picture being sent, and bytes are not lost while the screen draws. A pause of 50 ms between bytes
// (marked when the bytes arrive, not when they are handled) drops a half frame, as before.
//
// Before including, define:
//   RXQ_SIZE                a power of two
//   RX_HW_READY()           a received byte is waiting in the UART
//   RX_HW_BYTE()            read it
//   RX_NOW                  milliseconds, right also inside the interrupt while the main loop is busy (else a busy spell looks like a gap)
//   RX_DROP_HALF()          forget a partly received frame
//   RX_BYTE(b)              hand one byte to the frame parser
//   RX_HOLD()               (may be left out) an order waits for the main loop and there is room for one only: the next frames stay in the ring until
//                           it has run. The keyboard sends upload frames in pairs; without this the second one was thrown away while a page was drawn
//   RXQ_BIG, RXQ_BIG_SIZE   (may be left out) a second, larger place for the ring, a power of two up to 0x8000, for as long as an upload runs
//                           (rxq_move): what the keyboard sends while the flash erases a block waits there, 64 frames and not two
//   RX_LOCK(), RX_UNLOCK()  with RXQ_BIG: no receive interrupt in between
// and a uint8_t px_active (nonzero inside a pixel stream).
#pragma once
#include <stdint.h>

#ifndef RX_HOLD
#define RX_HOLD() 0
#endif
static uint8_t           rxq[RXQ_SIZE];
#ifdef RXQ_BIG
static uint8_t rxq_large; // the ring lies in RXQ_BIG
#define RXQ_BYTES (rxq_large ? RXQ_BIG : rxq)
#define RXQ_MASK (rxq_large ? RXQ_BIG_SIZE - 1u : RXQ_SIZE - 1u)
#else
#define RXQ_BYTES rxq
#define RXQ_MASK (RXQ_SIZE - 1u)
#endif
static volatile uint16_t rxq_head;
static uint16_t          rxq_tail;
static volatile uint16_t rxq_lost;
static uint8_t           rx_busy;
static uint32_t          rxq_at;            // RX_NOW when the last byte arrived
static volatile uint16_t rxq_gap = 0xFFFFu; // ring position after 50 ms without bytes

static void rxq_fill(void) {
    uint8_t *const to   = RXQ_BYTES;
    const uint32_t mask = RXQ_MASK;
    while (RX_HW_READY()) {
        uint8_t  b = (uint8_t)RX_HW_BYTE();
        uint16_t h = (uint16_t)((rxq_head + 1u) & mask);
        if (h == rxq_tail) {
            rxq_lost = (uint16_t)(rxq_lost + (rxq_lost != 0xFFFFu));
            continue;
        }
        uint32_t t = RX_NOW;
        if (t - rxq_at > 50u) {
            rxq_gap = rxq_head;
        }
        rxq_at        = t;
        to[rxq_head]  = b;
        rxq_head      = h;
    }
}

#ifdef OZ_MENU
__attribute__((noinline))
#endif
static void rxq_take(void) {
    rx_busy = 1;
    while (rxq_tail != rxq_head && !RX_HOLD()) {
        if (rxq_tail == rxq_gap) {
            RX_DROP_HALF(); // the keyboard paused for 50 ms: what came before was a half frame
            rxq_gap = 0xFFFFu;
        }
        uint8_t b = RXQ_BYTES[rxq_tail];
        rxq_tail  = (uint16_t)((rxq_tail + 1u) & RXQ_MASK);
        RX_BYTE(b);
    }
    rx_busy = 0;
}
static inline void rxq_dispatch(void) { // small: the players of films and menus have it in their few KB of fast memory
    if (!px_active && !rx_busy && rxq_tail != rxq_head) {
        rxq_take();
    }
}

// Whether a whole "other page" frame (0x39, payload 00 01 or 00 02) waits in the ring. Frames are not handled inside a pixel stream, but what is being
// drawn can end early for this one: the page is about to change.
#ifndef RXQ_COLD
#define RXQ_COLD
#endif
RXQ_COLD static int rxq_page_key(void) {
    for (uint32_t at = rxq_tail, left = (rxq_head - at) & RXQ_MASK; left >= 7u; at++, left--) {
#define RXQ_AT(i) RXQ_BYTES[(at + (i)) & RXQ_MASK]
        uint8_t dir = RXQ_AT(5u);
        if (RXQ_AT(0u) == 0xA5u && RXQ_AT(1u) == 0x39u && !RXQ_AT(2u) && RXQ_AT(3u) == 2u && !RXQ_AT(4u) && (dir == 1u || dir == 2u) &&
            RXQ_AT(6u) == (uint8_t)~(0x3Bu + dir)) {
            return 1;
        }
#undef RXQ_AT
    }
    return 0;
}

#ifdef RXQ_BIG
#ifndef RXQ_FAR
#define RXQ_FAR
#endif
// Moves the ring, with what waits in it, to the larger place or back. Never from inside rxq_take. -> 0: more waits than fits; it stays where it is.
RXQ_FAR static int rxq_move(int large) {
    if (large == rxq_large) {
        return 1;
    }
    RX_LOCK();
    uint8_t *const from = RXQ_BYTES, *const to = large ? RXQ_BIG : rxq;
    const uint32_t mask = RXQ_MASK, n = (rxq_head - rxq_tail) & mask, gap = (rxq_gap - rxq_tail) & mask;
    int            ok = n < RXQ_SIZE;
    if (ok) {
        for (uint32_t i = 0; i < n; i++) {
            to[i] = from[(rxq_tail + i) & mask];
        }
        rxq_gap   = rxq_gap != 0xFFFFu && gap < n ? (uint16_t)gap : 0xFFFFu;
        rxq_tail  = 0;
        rxq_head  = (uint16_t)n;
        rxq_large = (uint8_t)large;
    }
    RX_UNLOCK();
    return ok;
}
#endif
