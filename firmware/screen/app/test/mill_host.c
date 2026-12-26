// SPDX-License-Identifier: GPL-3.0-or-later
// Milled, the built-in clock (mill.h), on the PC.
//   mill_host film OUT look MS EVERY_US "ms:what=value ..."   a picture every EVERY_US microseconds (320 x 172, 16-bit colours) while things happen:
//       time (seconds of the day), caps, count, link, battery, charge, wx, temp, date (weekday month day as 41224), page (drawn anew, as after a banner)
//   mill_host check look SEED N                               random events; after every step the display must be what a fresh drawing of that moment is
// Prints the longest step: pixels sent, windows, and a time worked out from them (calculated, not measured).
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../font5x7.h"
static uint16_t fb[172][320], keep[172][320];
static uint32_t wx, wy, ww, wh, wi, sent, windows, mute;
static void px_window(uint32_t x, uint32_t y, uint32_t w, uint32_t h) {
    if (!w || !h || x + w > 320 || y + h > 172) {
        printf("FAIL window outside the screen %u %u %u %u\n", x, y, w, h);
        exit(2);
    }
    wx = x, wy = y, ww = w, wh = h, wi = 0;
    windows += !mute;
}
static void px_put(uint16_t c) {
    if (wi >= ww * wh) {
        printf("FAIL too many pixels\n");
        exit(2);
    }
    fb[wy + wi / ww][wx + wi % ww] = c;
    wi++;
    sent += !mute;
}
static void px_end(void) {
    if (wi != ww * wh) {
        printf("FAIL too few pixels\n");
        exit(2);
    }
}
static void px_fill(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint16_t c) {
    px_window(x, y, w, h);
    for (uint32_t i = 0; i < w * h; i++) px_put(c);
}
#define TH_W 320u
#define TH_H 172u
#define TH_FILL(x, y, w, h, c) px_fill((x), (y), (w), (h), (c))
#define TH_WINDOW(x, y, w, h) px_window((x), (y), (w), (h))
#define TH_PUT(c) px_put(c)
#define TH_END() px_end()
#define TH_POLL() ((void)0)
#define TH_LOOKS
static uint32_t lk_ram[320 * 172 / 2], lk_grid_ram[256], ml_ram[320 * 172 / 2 + 2];
#define LK_BASE ((uintptr_t)lk_ram)
#define LK_GRID ((uintptr_t)lk_grid_ram)
#define LK_OK() 1
#define LK_PIX(x, y) fb[y][x]
#define LK_HOME_BEGIN() ((void)0)
#define LK_HOME_END() ((void)0)
#define ML_BASE ((uintptr_t)ml_ram)
static int aside;
#define ML_ASIDE() aside
#include "../theme.h"

static struct th_state s;
static uint32_t rnd = 1;
static uint32_t any(uint32_t n) {
    rnd = rnd * 1664525u + 1013904223u;
    return (rnd >> 8) % n;
}
static void set(const char *what, int v) {
    if (!strcmp(what, "time")) s.sod = v;
    else if (!strcmp(what, "caps")) s.leds = v ? 2 : 0;
    else if (!strcmp(what, "count")) s.val[30] = (int16_t)v, s.valid |= 1ull << 30;
    else if (!strcmp(what, "nocount")) s.valid &= ~(1ull << 30);
    else if (!strcmp(what, "link")) s.conn = (uint8_t)v;
    else if (!strcmp(what, "battery")) s.battery = (uint8_t)v;
    else if (!strcmp(what, "charge")) s.charge = (uint8_t)v;
    else if (!strcmp(what, "wx")) s.val[29] = (int16_t)v, s.valid |= 1ull << 29;
    else if (!strcmp(what, "temp")) s.val[24] = (int16_t)v, s.valid |= 1ull << 24;
    else if (!strcmp(what, "date")) s.year = 2026, s.weekday = (uint8_t)(v / 10000), s.month = (uint8_t)(v / 100 % 100), s.day = (uint8_t)(v % 100);
    else if (!strcmp(what, "page")) th_page_paint(0), th_draw(&s, 0, 1);
    else {
        printf("FAIL what is %s?\n", what);
        exit(2);
    }
}
static uint32_t worst, worst_at, worst_px, worst_win, steps, over;
static void step(uint32_t ms) { // as the main loop does
    sent = windows = 0;
    ml_step(ms);
    uint32_t us = (sent * 1200u + windows * 32u * 380u) / 1000u; // 1.2 us for a mixed pixel, a window like 32 stored ones: measured on other pages
    steps += sent != 0;
    over += us > 11000u;
    if (us > worst) worst = us, worst_at = ms, worst_px = sent, worst_win = windows;
}
static void same(uint32_t ms, const char *when) { // the display against a fresh drawing of the same moment
    struct ml_now was = ml_b;
    memcpy(keep, fb, sizeof fb);
    mute = 1;
    if (ml.moves) ml_whole(ml.ms);
    else ml_rest(0, 0, 320, 172), ml_whole(ml.ms);
    mute = 0;
    ml_b = was;
    for (int y = 0; y < 172; y++)
        for (int x = 0; x < 320; x++)
            if (fb[y][x] != keep[y][x]) {
                printf("FAIL %s at %u ms: pixel %d %d is %04X, fresh %04X (moves %u)\n", when, ms, x, y, keep[y][x], fb[y][x], ml.moves);
                exit(3);
            }
}

int main(int argc, char **argv) {
    if (argc < 5) return 1;
    th_look = (uint8_t)atoi(argv[!strcmp(argv[1], "film") ? 3 : 2]);
    th_use(0, 0);
    th_state_basic(&s, 0, 87, 1, 1, 1, 0, 10 * 3600 + 9 * 60, 2026, 12, 24, 4);
    if (!ml_is(0)) {
        printf("FAIL the clock is not the default\n");
        return 3;
    }
    if (!strcmp(argv[1], "film")) {
        FILE    *o = fopen(argv[2], "wb");
        uint32_t end_ms = (uint32_t)atoi(argv[4]), every = (uint32_t)atoi(argv[5]), tick = 0;
        char     all[2000];
        struct { uint32_t ms; char what[16]; int v; } ev[64];
        int      n = 0, next = 0;
        strncpy(all, argc > 6 ? argv[6] : "", sizeof all - 1);
        for (char *t = strtok(all, " "); t; t = strtok(0, " ")) {
            if (sscanf(t, "%u:%15[a-z]=%d", &ev[n].ms, ev[n].what, &ev[n].v) == 3) n++;
        }
        for (; next < n && !ev[next].ms; next++) set(ev[next].what, ev[next].v);
        th_page_paint(0);
        th_draw(&s, 0, 1);
        for (uint32_t us = 0; us < end_ms * 1000u; us += every) {
            uint32_t ms = us / 1000u;
            int      news = 0;
            s.ms = ms;
            for (; next < n && ev[next].ms <= ms; next++) set(ev[next].what, ev[next].v), news = 1;
            if (news || ms / 100u != tick) tick = ms / 100u, th_draw(&s, 0, 0);
            step(ms);
            fwrite(fb, 2, 320 * 172, o);
        }
        fclose(o);
    } else {
        rnd = (uint32_t)atoi(argv[3]);
        uint32_t ms = 5000u;
        s.ms = ms;
        th_page_paint(0);
        th_draw(&s, 0, 1);
        for (int i = 0, m = atoi(argv[4]); i < m; i++) {
            ms += any(4) ? 16u : any(300);
            s.ms = ms;
            if (!any(24)) {
                switch (any(12)) {
                    case 0: case 1: s.sod = any(9) ? (s.sod + 60) % 86400 : (int32_t)any(86400); break;
                    case 2: s.sod = any(4) ? s.sod : -1; if (s.sod < 0 && any(2)) s.sod = 0; break;
                    case 3: case 4: s.leds ^= 2; break;
                    case 5: set("count", s.val[30] + 1 + (int)any(12)); break;
                    case 6: set("count", any(3) ? (int)any(120) : 0); break;
                    case 7: s.conn = (uint8_t)any(6); break;
                    case 8: set("wx", (int)any(14)); set("temp", (int)any(150) - 40); break;
                    case 9: set("date", (int)(any(7) * 10000 + (1 + any(12)) * 100 + 1 + any(31))); break;
                    case 10: s.battery = any(2) ? 87 : 9; break;
                    case 11: { // the page comes back, or is drawn into another picture meanwhile
                        if (any(2)) set("page", 0);
                        else aside = 1, th_draw(&s, 0, 0), aside = 0;
                    }
                }
                th_draw(&s, 0, 0);
            } else if (!any(6)) th_draw(&s, 0, 0);
            same(ms, "after th_draw");
            step(ms);
            same(ms, "after a step");
        }
        printf("all right\n");
    }
    printf("steps %u, longest %u us (calculated) at %u ms: %u pixels, %u windows; over 11 ms: %u\n", steps, worst, worst_at, worst_px, worst_win, over);
    return 0;
}
