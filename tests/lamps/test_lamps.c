// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of the three lamps' movement:
//   K=../../firmware/qmk/keyboards/meletrix/zoom_dyna; gcc -Wall -Wextra -I$K -o test_lamps test_lamps.c && ./test_lamps
#include <assert.h>
#include <stdio.h>
#include "zd_lamps_core.h"

static zl_out_t o;

// Plays from `from` in steps of a picture until it stands still. -> ms it took
static uint32_t play(zl_t *z, uint32_t from, uint32_t most) {
    uint32_t t = 0;
    while (zl_draw(z, from + t, &o)) {
        assert(t < most);
        t += 16;
    }
    assert(o.mix == 0);
    return t;
}

static void test_connecting(uint32_t t0) {
    zl_t z = {0};
    assert(!zl_draw(&z, t0, &o) && o.mix == 0);
    assert(zl_say(&z, ZL_CONNECTING, t0));
    assert(zl_say(&z, ZL_DONE, t0 + 5)); // connected at once: one run is still shown in full, then the flash
    int first[3] = {0}, best[3] = {0};
    for (int t = 0; t < 480; t++) {
        assert(zl_draw(&z, t0 + t, &o) && o.mix == 255);
        for (int i = 0; i < 3; i++) {
            assert(o.lamp[i] >= ZL_LOW);
            if (o.lamp[i] > best[i]) best[i] = o.lamp[i], first[i] = t;
        }
    }
    assert(best[0] == 255 && best[1] > 245 && best[2] > 245 && first[0] < first[1] && first[1] < first[2]);
    assert(zl_draw(&z, t0 + 500, &o) && z.play == ZL_FLASH && o.lamp[0] == 255 && o.mix == 255);
    int was = 255;
    for (int t = 500; t < 1010; t++) {
        bool on = zl_draw(&z, t0 + t, &o);
        assert(on && o.mix <= was);
        was = o.mix;
    }
    assert(was < 3 && !zl_draw(&z, t0 + 1010, &o) && o.mix == 0);

    zl_say(&z, ZL_CONNECTING, t0 + 2000); // a slow one: to and fro
    zl_draw(&z, t0 + 2479, &o);
    assert(o.lamp[2] > 245 && o.lamp[0] == ZL_LOW);
    zl_draw(&z, t0 + 2959, &o);
    assert(z.back && o.lamp[0] > 245 && o.lamp[2] == ZL_LOW);
    zl_say(&z, ZL_STOP, t0 + 3000); // failed: no flash
    while (zl_draw(&z, t0 += 16, &o)) assert(z.play == ZL_RUN);
}

static void test_saving(uint32_t t0) {
    zl_t z = {0};
    zl_say(&z, ZL_SAVING, t0);
    zl_say(&z, ZL_DONE, t0 + 2);
    zl_draw(&z, t0, &o);
    assert(o.lamp[0] == 255 && o.lamp[1] == 255);
    zl_draw(&z, t0 + 120, &o);
    assert(o.lamp[0] == ZL_LOW && o.lamp[1] == ZL_LOW);
    zl_draw(&z, t0 + 300, &o);
    assert(o.lamp[0] == ZL_LOW && o.lamp[1] > 200 && o.lamp[0] == o.lamp[2]);
    zl_draw(&z, t0 + 560, &o);
    assert(o.lamp[0] == 255 && o.lamp[1] == 255);
    uint32_t t = play(&z, t0 + 560, 700);
    assert(t >= 560 && t <= 600);

    zl_say(&z, ZL_SAVING, t0 + 2000);
    zl_draw(&z, t0 + 2300, &o);
    zl_say(&z, ZL_SAVING, t0 + 2300); // the next key: the movement goes on, it does not begin again
    assert(z.at == t0 + 2000);
    zl_draw(&z, t0 + 2720, &o);
    assert(z.play == ZL_SAVE && z.at == t0 + 2600);
    zl_say(&z, ZL_DONE, t0 + 2730);
    t = play(&z, t0 + 2730, 1100);
    assert(t > 900);

    zl_say(&z, ZL_CONNECTING, t0 + 9000); // saving never breaks into connecting
    zl_say(&z, ZL_SAVING, t0 + 9100);
    assert(z.play == ZL_RUN);
}

static void test_app_gone(void) {
    zl_t z = {0};
    zl_say(&z, ZL_CONNECTING, 50);
    uint32_t t = play(&z, 50, ZL_LOST_MS + 600);
    assert(t >= ZL_LOST_MS);
    assert(!zl_say(&z, 0, 0) && !zl_say(&z, 5, 0) && !zl_say(&z, 255, 0) && z.play == ZL_IDLE);
}

static void test_colour(void) {
    assert(zl_mix(200, 100, 255, 0) == 200 && zl_mix(200, 100, 255, 255) == 100 && zl_mix(0, 222, ZL_LOW, 255) <= 3 && zl_mix(255, 255, 255, 128) == 255);
}

int main(void) {
    test_connecting(1000);
    test_connecting(0xFFFFFF00u); // the clock runs over in between
    test_saving(1000);
    test_saving(0xFFFFFF00u);
    test_app_gone();
    test_colour();
    puts("lamps: all right");
    return 0;
}
