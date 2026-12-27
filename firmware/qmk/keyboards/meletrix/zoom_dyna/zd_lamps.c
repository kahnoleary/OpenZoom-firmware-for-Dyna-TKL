// SPDX-License-Identifier: GPL-3.0-or-later
// The three lamps above the arrow keys while the PC app connects or saves, see zd_lamps.h.
#include <string.h>
#include "quantum.h"
#include "ws2812.h"
#include "wireless.h"
#include "zd_lamps.h"
#include "zd_lamps_core.h"

static const uint8_t led[3] = {98, 93, 94}; // left to right (docs/hardware.md, underglow front)
// The app's lamp green (#8FF0D2) as light: a screen's numbers are not linear, an LED's are.
static const uint8_t green[3] = {70, 222, 165};

extern ws2812_led_t ws2812_leds[WS2812_LED_COUNT];

static zl_t lamps;

bool zd_lamps_get(uint8_t sub, uint8_t *out) {
    if (sub) return false;
    out[0] = 1;
    return true;
}

bool zd_lamps_set(uint8_t sub, const uint8_t *in) {
    return sub == 0 && zl_say(&lamps, in[0], timer_read32());
}

static uint8_t light(uint8_t own, uint8_t i, const zl_out_t *o, uint8_t c) {
    return zl_mix(own, (uint16_t)green[c] * RGB_MATRIX_MAXIMUM_BRIGHTNESS / 255, o->lamp[i], o->mix);
}

void zd_lamps_indicators(uint8_t led_min, uint8_t led_max) {
    static ws2812_led_t own[3], drawn[3];
    static bool         mine[3]; // `drawn` is what this function put there last
    zl_out_t            o;
    if (lamps.play == ZL_IDLE) return;
    zl_draw(&lamps, timer_read32(), &o); // the last time with mix 0: the owner's colour again
    for (uint8_t i = 0; i < 3; i++) {
        if (led[i] < led_min || led[i] >= led_max) continue;
        ws2812_led_t now = ws2812_leds[led[i]];
        if (!mine[i] || memcmp(&now, &drawn[i], sizeof now)) own[i] = now; // the effect has drawn it since; raindrops for one do not draw every picture
        rgb_matrix_set_color(led[i], light(own[i].r, i, &o, 0), light(own[i].g, i, &o, 1), light(own[i].b, i, &o, 2));
        drawn[i] = ws2812_leds[led[i]];
        mine[i]  = lamps.play != ZL_IDLE;
    }
}

// Lights switched off: QMK draws nothing then. They are not switched on for this, because the app reads and saves "on" at this very moment.
// On battery the supply of the LEDs is off as well: then the lamps stay dark.
void zd_lamps_task(void) {
    static uint32_t drawn;
    if (lamps.play == ZL_IDLE || rgb_matrix_is_enabled() || timer_elapsed32(drawn) < 16) return;
    drawn = timer_read32();
    zl_out_t o;
    bool     on = zl_draw(&lamps, drawn, &o);
    if (rgb_matrix_get_suspend_state() || zw_on_battery()) return;
    for (uint8_t i = 0; i < 3; i++) {
        if (on) rgb_matrix_set_color(led[i], light(0, i, &o, 0), light(0, i, &o, 1), light(0, i, &o, 2));
        else rgb_matrix_set_color(led[i], 0, 0, 0);
    }
    rgb_matrix_update_pwm_buffers();
}
