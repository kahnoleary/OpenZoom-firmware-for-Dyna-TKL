// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of the screen keys (hold back = home, Fn + knob press and hold): gcc -Wall -Wextra -o test_nav test_nav.c && ./test_nav
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_nav.h"

static int     room; // how many clicks the line takes now
static uint8_t got[64], gots;
static bool    line(uint8_t d) {
    if (!room) return false;
    room--;
    got[gots++] = d;
    return true;
}

static void waiting(uint32_t t) {
    zd_nav_wait_t w = {0};
    gots = 0, room = 99;
    zd_nav_put(&w, 1, t), zd_nav_pump(&w, t, line);
    assert(gots == 1 && !w.n); // room: at once
    room = 0;
    for (uint8_t d = 1; d <= 5; d++) zd_nav_put(&w, d, t + 10 * d), zd_nav_pump(&w, t + 10 * d, line);
    zd_nav_pump(&w, t + 10 + ZD_NAV_WAIT_MS - 1, line);
    assert(gots == 1 && w.n == 5); // full: all wait
    room = 2, zd_nav_pump(&w, t + 509, line);
    assert(gots == 3 && w.n == 3); // the first two go, the time starts again
    zd_nav_put(&w, 2, t + 600), zd_nav_pump(&w, t + 1000, line);
    room = 99, zd_nav_pump(&w, t + 1001, line);
    const uint8_t want[] = {1, 1, 2, 3, 4, 5, 2};
    assert(gots == 7 && !w.n && !memcmp(got, want, 7)); // in order, each once
    room = 0;
    for (int i = 0; i < 20; i++) zd_nav_put(&w, 1, t), zd_nav_pump(&w, t, line);
    assert(w.n == ZD_NAV_WAIT); // more than fits: the last ones are lost, nothing else
    zd_nav_pump(&w, t + ZD_NAV_WAIT_MS, line);
    room = 99, zd_nav_pump(&w, t + ZD_NAV_WAIT_MS + 1, line);
    assert(!w.n && gots == 7); // too late: none
}

int main(void) {
    waiting(0xFFFFFF80u), waiting(4000);
    for (uint32_t t0 = 0xFFFFFF00u, k = 0; k < 2; k++, t0 = 5000) { // also while the clock runs over
        zd_nav_t n = {0};
        assert(!zd_nav_task(&n, t0));
        assert(zd_nav_back(&n, true, t0) == ZD_NAV_BACK); // a tap: back at once, never home
        assert(!zd_nav_task(&n, t0 + 200) && !zd_nav_back(&n, false, t0 + 200) && !zd_nav_task(&n, t0 + 5000));

        assert(zd_nav_back(&n, true, t0) == ZD_NAV_BACK); // held: home exactly once
        int homes = 0;
        for (uint32_t i = 0; i < 3000; i++) {
            uint8_t go = zd_nav_task(&n, t0 + i);
            assert(!go || (go == ZD_NAV_HOME && i == ZD_NAV_HOLD_MS));
            homes += go == ZD_NAV_HOME;
        }
        assert(homes == 1 && !zd_nav_back(&n, false, t0 + 3000));

        assert(zd_nav_back(&n, true, t0) == ZD_NAV_BACK); // both back keys: one back, home while either is down
        assert(!zd_nav_back(&n, true, t0 + 100) && !zd_nav_back(&n, false, t0 + 200));
        assert(zd_nav_task(&n, t0 + ZD_NAV_HOLD_MS) == ZD_NAV_HOME);
        zd_nav_back(&n, false, t0 + 900);
        assert(!zd_nav_back(&n, false, t0 + 900) && !n.held); // a release too many does no harm
    }
    for (uint32_t t = 0xFFFFFE00u, k = 0; k < 2; k++, t = 9000) { // the knob with Fn
        zd_nav_t n = {0};
        assert(!zd_nav_knob(&n, true, t) && !zd_nav_task(&n, t + ZD_NAV_KNOB_BACK_MS - 1)); // short: select, when it is let go, once
        assert(zd_nav_knob(&n, false, t + ZD_NAV_KNOB_BACK_MS - 1) == ZD_NAV_SELECT && !zd_nav_task(&n, t + 9000) && !zd_nav_knob(&n, false, t + 9000));

        for (uint32_t up = ZD_NAV_KNOB_BACK_MS; up <= 3000; up += 200) { // held: back, held on: home, and no select at the end
            int back = 0, home = 0;
            assert(!zd_nav_knob(&n, true, t));
            for (uint32_t i = 0; i <= up; i++) {
                uint8_t go = zd_nav_task(&n, t + i);
                assert(!go || (go == ZD_NAV_BACK && i == ZD_NAV_KNOB_BACK_MS) || (go == ZD_NAV_HOME && i == ZD_NAV_KNOB_HOME_MS));
                back += go == ZD_NAV_BACK;
                home += go == ZD_NAV_HOME;
            }
            assert(back == 1 && home == (up >= ZD_NAV_KNOB_HOME_MS) && !zd_nav_knob(&n, false, t + up) && !zd_nav_task(&n, t + 5000));
        }
        zd_nav_turned(&n); // turning without a press changes nothing
        assert(!zd_nav_knob(&n, true, t) && zd_nav_knob(&n, false, t + 50) == ZD_NAV_SELECT);
        assert(!zd_nav_knob(&n, true, t)); // turned while pressed: only the turning counts
        zd_nav_turned(&n);
        assert(!zd_nav_task(&n, t + 3000) && !zd_nav_knob(&n, false, t + 3000));
        assert(!zd_nav_knob(&n, true, t) && zd_nav_knob(&n, false, t + 50) == ZD_NAV_SELECT); // and the next press is a press again
        assert(!zd_nav_knob(&n, true, t) && zd_nav_back(&n, true, t + 10) == ZD_NAV_BACK); // a back key at the same time: each its own
        assert(zd_nav_task(&n, t + ZD_NAV_KNOB_BACK_MS + 10) == ZD_NAV_BACK && zd_nav_task(&n, t + 510) == ZD_NAV_HOME);
    }
    for (uint32_t t = 0xFFFFFE00u, k = 0; k < 2; k++, t = 9000) { // a held page key goes on until it is let go
        zd_nav_t n = {0};
        zd_nav_page(&n, 2, true, t);
        for (uint32_t i = 0; i <= 2000; i++) {
            uint8_t go = zd_nav_roll(&n, t + i, true);
            assert(go == (i >= ZD_NAV_ROLL_AFTER_MS && (i - ZD_NAV_ROLL_AFTER_MS) % ZD_NAV_ROLL_MS == 0 ? 2 : 0));
        }
        zd_nav_page(&n, 1, true, t + 2000); // the other one as well: that one counts, and the first one's release does not end it
        zd_nav_page(&n, 2, false, t + 2010);
        assert(!zd_nav_roll(&n, t + 2399, true) && zd_nav_roll(&n, t + 2400, true) == 1);
        assert(!zd_nav_roll(&n, t + 2550, false) && !zd_nav_roll(&n, t + 2551, true) && zd_nav_roll(&n, t + 2700, true) == 1); // a full line: left out
        zd_nav_page(&n, 1, false, t + 2800);
        assert(!zd_nav_roll(&n, t + 9000, true));
        zd_nav_page(&n, 2, true, t), zd_nav_page(&n, 2, false, t + 100); // a tap: only its own step
        assert(!zd_nav_roll(&n, t + 5000, true));
    }
    puts("nav tests passed");
}
