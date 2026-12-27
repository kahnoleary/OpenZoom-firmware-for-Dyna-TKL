// SPDX-License-Identifier: GPL-3.0-or-later
// How the three lamps above the arrow keys move while the PC app connects or saves; the same movement as in the app's drawing
// (pc-app/openzoom_qt/qml/bench/Trio.qml). No hardware in here: PC test in tests/lamps.
//   connecting: one light runs to and fro (0.48 s each way) and always ends at a side
//   saving    : all go down, then the middle one and then the outer two come up (0.6 s), again as long as it lasts
//   done      : all three full, then they fade back into the owner's own colours
#pragma once
#include <stdbool.h>
#include <stdint.h>

enum { ZL_CONNECTING = 1, ZL_DONE = 2, ZL_SAVING = 3, ZL_STOP = 4 }; // what the app says
enum { ZL_IDLE = 0, ZL_RUN, ZL_SAVE, ZL_FLASH };

#define ZL_RUN_MS 480u
#define ZL_SAVE_MS 600u
#define ZL_FULL_MS 110u
#define ZL_FADE_MS 420u
#define ZL_LOST_MS 10000u // the app went away without a word: the movement ends by itself
#define ZL_LOW 26         // a lamp that waits: a tenth

typedef struct {
    uint8_t  play;
    bool     back; // the light runs from right to left
    bool     more; // the app has not said that it is done
    bool     ok;   // it ends with the flash
    uint32_t at, said;
} zl_t;

typedef struct {
    uint8_t lamp[3]; // left to right, 255 = full
    uint8_t mix;     // 255 = only the lamp, 0 = only the owner's own colour
} zl_out_t;

// 0..255 over `of` ms
static inline uint32_t zl_part(uint32_t t, uint32_t of) { return t >= of ? 255 : t * 255 / of; }
static inline uint32_t zl_soft(uint32_t x) { return x * x * (765 - 2 * x) / 65025; } // slow at both ends
static inline uint32_t zl_quick(uint32_t x) { // slow at the end only
    uint32_t r = 255 - x;
    return 255 - r * r * r / 65025;
}
static inline uint8_t zl_up(uint32_t x) { return ZL_LOW + (255 - ZL_LOW) * x / 255; }

static inline void zl_play(zl_t *z, uint8_t play, uint32_t now) {
    z->play = play;
    z->at   = now;
    z->back = false;
}

static inline bool zl_say(zl_t *z, uint8_t what, uint32_t now) {
    if (what < ZL_CONNECTING || what > ZL_STOP) return false;
    z->said = now;
    z->more = what == ZL_CONNECTING || what == ZL_SAVING;
    z->ok   = what != ZL_STOP;
    if (what == ZL_CONNECTING && z->play != ZL_RUN) zl_play(z, ZL_RUN, now);
    if (what == ZL_SAVING && z->play != ZL_RUN && z->play != ZL_SAVE) zl_play(z, ZL_SAVE, now);
    return true;
}

// -> false: nothing moves, the lamps are the owner's.
static inline bool zl_draw(zl_t *z, uint32_t now, zl_out_t *o) {
    if (z->more && now - z->said >= ZL_LOST_MS) z->more = z->ok = false;
    uint32_t len = z->play == ZL_RUN ? ZL_RUN_MS : ZL_SAVE_MS;
    while ((z->play == ZL_RUN || z->play == ZL_SAVE) && now - z->at >= len) { // one movement is always shown to its end
        if (z->more) {
            z->at += len;
            z->back = !z->back;
        } else {
            zl_play(z, z->ok ? ZL_FLASH : ZL_IDLE, z->at + len);
        }
    }
    uint32_t t = now - z->at;
    if (z->play == ZL_FLASH && t >= ZL_FULL_MS + ZL_FADE_MS) z->play = ZL_IDLE;
    o->mix = 255;
    if (z->play == ZL_RUN) {
        int32_t p = zl_soft(zl_part(t, ZL_RUN_MS)) * 2; // 255 = one lamp further
        if (z->back) p = 510 - p;
        for (int32_t i = 0; i < 3; i++) {
            int32_t d  = i * 255 > p ? i * 255 - p : p - i * 255;
            o->lamp[i] = d >= 242 ? ZL_LOW : zl_up(255 - d * 255 / 242);
        }
    } else if (z->play == ZL_SAVE) {
        uint8_t down = 255 - (255 - ZL_LOW) * zl_part(t, 120) / 255;
        o->lamp[1]   = t < 120 ? down : zl_up(zl_quick(zl_part(t - 120, 200)));
        o->lamp[0] = o->lamp[2] = t < 120 ? down : t < 320 ? ZL_LOW : zl_up(zl_quick(zl_part(t - 320, 220)));
    } else {
        o->lamp[0] = o->lamp[1] = o->lamp[2] = 255;
        o->mix = z->play == ZL_IDLE ? 0 : t < ZL_FULL_MS ? 255 : 255 - zl_soft(zl_part(t - ZL_FULL_MS, ZL_FADE_MS));
    }
    return z->play != ZL_IDLE;
}

// One colour of one lamp. The square makes the steps look even: the light of an LED grows with the number, the eye sees dark steps larger.
static inline uint8_t zl_mix(uint8_t own, uint8_t full, uint8_t lamp, uint8_t mix) {
    uint32_t l = (uint32_t)full * lamp * lamp / 65025;
    return (uint8_t)((l * mix + (uint32_t)own * (255 - mix) + 127) / 255);
}
