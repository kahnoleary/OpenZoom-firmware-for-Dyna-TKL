// SPDX-License-Identifier: GPL-3.0-or-later
// Live parts over a film (parts.h), run by the firmware's own code on the PC.
//   parts_host play THEME OUT.raw MS "ms:what=value ..."   what the display shows 60 times a second (raw RGB565, the panel's order); prints what the steps cost
//   parts_host check THEME SEED STEPS                      random changes: whenever no light waits to be mixed the display must show what drawing
//                                                          everything anew gives, and it never waits long
//   parts_host damage THEME SEED N                         random bytes changed: nothing may be read or written wrongly
// what: sod, caps, count, conn, battery, charge, sky, temp
#include <stdint.h>
static unsigned long long spent[4];
#define FM_SPENT(what, n) (spent[what] += (n))
#define main film_main
#include "film_host.c"
#undef main
#ifndef PARTS_MAIN
#define PARTS_MAIN main
#endif

static struct th_state S;
static void set(const char *what, int v) {
    if (!strcmp(what, "sod")) S.sod = v;
    else if (!strcmp(what, "caps")) S.leds = v ? 2 : 0;
    else if (!strcmp(what, "count")) S.val[30] = (int16_t)v, S.valid |= 1ull << 30;
    else if (!strcmp(what, "temp")) S.val[24] = (int16_t)v, S.valid |= 1ull << 24;
    else if (!strcmp(what, "sky")) S.val[29] = (int16_t)v, S.valid |= 1ull << 29;
    else if (!strcmp(what, "conn")) S.conn = (uint8_t)v;
    else if (!strcmp(what, "battery")) S.battery = (uint8_t)v;
    else if (!strcmp(what, "charge")) S.charge = (uint8_t)v;
    else fprintf(stderr, "what is %s?\n", what), exit(2);
}
static int step(uint32_t gone) {
    memset(sent, 0, sizeof sent);
    spans[0] = 320, spans[1] = 0;
    th_draw(&S, 0, 0);
    spans[0] = 320, spans[1] = 0;
    fm_refresh(&S, 0, gone, 16667, 0);
    int n = 0;
    for (int i = 0; i < 80; i++) n += sent[i];
    return n;
}
int PARTS_MAIN(int argc, char **argv) {
    if (argc < 5) return 2;
    FILE *f = fopen(argv[2], "rb");
    fseek(f, 0, SEEK_END);
    uint32_t size = (uint32_t)ftell(f);
    rewind(f);
    img = malloc(size);
    if (fread(img, 1, size, f) != size) return 2;
    fclose(f);
    if (!th_valid(img, size)) { printf("not a valid theme\n"); return 3; }
    th_use(img, size);
    th_state_basic(&S, 0, 87, 1, 5, 1, 0, 10 * 3600 + 9 * 60 + 58, 2026, 12, 24, 4);
    set("temp", 4), set("count", 3);
    S.ms = 5000;
    if (!strcmp(argv[1], "play")) {
        FILE       *out = fopen(argv[3], "wb");
        const char *ev = argc > 5 ? argv[5] : "";
        uint32_t    last = (uint32_t)atoi(argv[4]), sod0 = 0, ms0 = 0, over = 0, n = 0;
        double      worst = 0, all = 0;
        for (const char *e = ev; sscanf(e, "0:%*[a-z]=%*d") == 0 && !strncmp(e, "0:", 2);) { // before the page is drawn
            char w[16]; int v;
            sscanf(e, "0:%15[a-z]=%d", w, &v), set(w, v);
            e = strchr(e, ' '), ev = e ? ++e : "";
            if (!*ev) break;
        }
        sod0 = (uint32_t)S.sod;
        th_page_paint(0);
        th_draw(&S, 0, 1);
        fm_refresh(&S, 0, 1, 16667, 0);
        for (uint32_t i = 0; i * 50 / 3 < last; i++) {
            uint32_t t = i * 50 / 3;
            char     w[16];
            int      at, v;
            S.ms  = 6000 + t;
            S.sod = (int32_t)((sod0 + (t - ms0) / 1000) % 86400);
            while (sscanf(ev, "%d:%15[a-z]=%d", &at, w, &v) == 3 && (uint32_t)at <= t) {
                set(w, v);
                if (!strcmp(w, "sod")) sod0 = (uint32_t)v, ms0 = t;
                ev = strchr(ev, ' ');
                ev = ev ? ev + 1 : "";
            }
            memset(spent, 0, sizeof spent);
            int    strips = step(1);
            double ms     = strips * .30 + spent[0] * .0012 + spent[1] * .0004 + spent[2] * .0018 + spent[3] * .27; // estimated from measured steps (docs/screen-films.md)
            worst = ms > worst ? ms : worst, all += ms, over += ms > 16.6, n++;
            if (getenv("STEPS")) printf("%5u ms: %2d strips, %5llu mixed %5llu stored %5llu moved, %2llu strips of ground: %.1f ms\n", t, strips, spent[0], spent[1], spent[2], spent[3], ms);
            fwrite(lcd, sizeof lcd, 1, out);
        }
        fclose(out);
        printf("%u steps, %.1f ms on average, %.1f ms the longest, %u longer than a refresh (parts and ground only, estimated)\n", n, all / n, worst, over);
        return 0;
    }
    srand((unsigned)atoi(argv[3]));
    if (!strcmp(argv[1], "damage")) {
        uint8_t *good = malloc(size);
        uint32_t played = 0;
        memcpy(good, img, size);
        for (int k = atoi(argv[4]); k; k--) {
            const uint8_t *b = pa_of(0);
            uint32_t       at = (uint32_t)(b - img), len = th_u32(b + 4), head = th_u32(b + 16) + 8u * th_u16(b + 10);
            for (int j = 0; j < 30; j++) img[at + (j < 2 ? 24 + (uint32_t)rand() % head : (uint32_t)(((uint64_t)rand() << 15 ^ (uint64_t)rand()) % len))] = (uint8_t)rand();
            if (th_valid(img, size)) {
                fm.film = 0;
                for (int i = 0; i < 40; i++) { S.ms += 100; S.sod = rand() % 86400; S.leds = rand() & 2; S.val[30]++; step(1); }
                played++;
            }
            memcpy(img, good, size);
        }
        printf("%u damaged ones were played\n", played);
        return 0;
    }
    static uint16_t was[320][172];
    uint32_t        bad = 0, waits = 0, seen = 0;
    th_page_paint(0);
    th_draw(&S, 0, 1);
    step(1);
    for (int k = atoi(argv[4]); k; k--) {
        int r = k % 160 > 60 ? 59 : rand() % 60; // quiet for a while, now and then
        S.ms += 16 + (uint32_t)(rand() % 8 ? 0 : rand() % 400);
        if (r == 0) S.sod = rand() % 86400;
        if (r < 3) S.sod = (S.sod / 60 * 60 + 60) % 86400;
        if (r == 3 || r == 9) S.leds ^= 2;
        if (r == 4) S.val[30] = (int16_t)(rand() % 6);
        if (r == 5) S.conn = (uint8_t)(rand() % 6);
        if (r == 6) S.battery = (uint8_t)(rand() % 40);
        if (r == 7) S.sod = -1;
        if (r == 8 && rand() % 4 == 0) set("sky", rand() % 13);
        step(1 + (uint32_t)(rand() % 3));
        if (twice) { printf("a strip was sent twice\n"); return 1; }
        waits = PA_ST->lines ? waits + 1u : 0u;
        if (waits > 250u) { printf("light waits for ever\n"); return 1; }
        if (waits) continue;
        seen++;
        memcpy(was, lcd, sizeof was);
        pa_step(&S, 0, 1);
        fm_show(0, 0, fm.t, 0);
        if (memcmp(was, lcd, sizeof was)) {
            for (uint32_t x = 0; x < 320; x++) for (uint32_t y = 0; y < 172; y++) if (was[319 - x][y] != lcd[319 - x][y]) { if (bad++ < 5) printf("%d left: %u,%u shows %04X, not %04X\n", k, x, y, was[319 - x][y], lcd[319 - x][y]); y = 172; }
        }
        twice = 0;
    }
    printf("%u columns wrong\n", bad);
    if (seen < (uint32_t)atoi(argv[4]) / 4u) { printf("only %u steps could be compared\n", seen); return 1; }
    return bad != 0;
}
