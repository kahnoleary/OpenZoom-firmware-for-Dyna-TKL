// SPDX-License-Identifier: GPL-3.0-or-later
// The screen keys that need more than one look. The back keys (Fn+Esc, Fn+Backspace): back at once, held: the home page.
// The knob's press with Fn: a short press selects (when it is let go), held: back, held on: the home page.
// No QMK in here, so tests/nav can run it on a PC.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define ZD_NAV_SELECT 3
#define ZD_NAV_BACK 4
#define ZD_NAV_HOME 5
#ifndef ZD_NAV_HOLD_MS
#    define ZD_NAV_HOLD_MS 500
#endif
#ifndef ZD_NAV_KNOB_BACK_MS
#    define ZD_NAV_KNOB_BACK_MS 300
#endif
#ifndef ZD_NAV_KNOB_HOME_MS
#    define ZD_NAV_KNOB_HOME_MS 1200
#endif

typedef struct {
    uint8_t  held; // back keys down (Fn+Backspace, Fn+Esc)
    bool     home; // this hold has gone home already
    uint8_t  knob; // the knob: 0 up, 1 down, 2 has gone back, 3 has gone home (or was turned: nothing more comes of this press)
    uint32_t since, knob_since;
} zd_nav_t;

// A back key goes down or up; returns the direction to send, 0 = none. Back is sent at once: a tap is as quick as before.
static inline uint8_t zd_nav_back(zd_nav_t *n, bool pressed, uint32_t now) {
    if (!pressed) {
        if (n->held) n->held--;
        return 0;
    }
    if (n->held++) return 0; // the other back key is down already
    n->since = now;
    n->home  = false;
    return ZD_NAV_BACK;
}

// The knob is pressed or released with Fn; returns the direction to send, 0 = none.
static inline uint8_t zd_nav_knob(zd_nav_t *n, bool pressed, uint32_t now) {
    uint8_t was   = n->knob;
    n->knob       = pressed;
    n->knob_since = now;
    return !pressed && was == 1 ? ZD_NAV_SELECT : 0;
}

// The knob is turned: a press that slips in with it, or is still held, is not meant.
static inline void zd_nav_turned(zd_nav_t *n) {
    if (n->knob) n->knob = 3;
}

// Every loop: the direction to send, 0 = none. Each hold gives back and home once.
static inline uint8_t zd_nav_task(zd_nav_t *n, uint32_t now) {
    if (n->held && !n->home && now - n->since >= ZD_NAV_HOLD_MS) {
        n->home = true;
        return ZD_NAV_HOME;
    }
    if (n->knob == 1 && now - n->knob_since >= ZD_NAV_KNOB_BACK_MS) {
        n->knob = 2;
        return ZD_NAV_BACK;
    }
    if (n->knob == 2 && now - n->knob_since >= ZD_NAV_KNOB_HOME_MS) {
        n->knob = 3;
        return ZD_NAV_HOME;
    }
    return 0;
}

// What waits for room on the line to the screen: while a theme or a firmware goes over, the line is often full, and a click was lost there.
// Sent in order as soon as there is room; after half a second without any, all of it is dropped (a late click would surprise).
#define ZD_NAV_WAIT 8
#define ZD_NAV_WAIT_MS 500

typedef struct {
    uint8_t  what[ZD_NAV_WAIT], n;
    uint32_t since; // since when the first one waits
} zd_nav_wait_t;

static inline void zd_nav_put(zd_nav_wait_t *w, uint8_t direction, uint32_t now) {
    if (!w->n) w->since = now;
    if (w->n < ZD_NAV_WAIT) w->what[w->n++] = direction;
}

// Every loop, and right after a click: `send` returns false while there is no room.
static inline void zd_nav_pump(zd_nav_wait_t *w, uint32_t now, bool (*send)(uint8_t direction)) {
    uint8_t sent = 0;
    while (sent < w->n && send(w->what[sent])) sent++;
    if (sent) {
        w->n -= sent;
        for (uint8_t i = 0; i < w->n; i++) w->what[i] = w->what[i + sent];
        w->since = now;
    } else if (w->n && now - w->since >= ZD_NAV_WAIT_MS) {
        w->n = 0;
    }
}
