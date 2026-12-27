// SPDX-License-Identifier: GPL-3.0-or-later
// Live 3D objects over a film (scene.h), run by the firmware's own code on the PC.
//   scene_host play THEME OUT.raw MS "ms:what=value ..."   what the display shows 60 times a second (raw RGB565, the panel's order); prints how much was drawn
//   scene_host check THEME SEED STEPS                      random changes: after every step the display must show what drawing everything anew gives
//   scene_host shot THEME SEED N OUT.raw                 N random moments with everything at rest; prints the state, for the app's preview (scene_view.py)
//   scene_host swap THEME NEXT STEPS OUT.raw               NEXT takes the place of THEME after so many steps: what the display shows then
//   scene_host damage THEME SEED N                         random bytes changed: nothing may be read or written wrongly
#include <stdint.h>
#define TH_SCENE
#define SC_NEED() 1
#define PARTS_MAIN parts_main
#include "parts_host.c"

int main(int argc, char **argv) {
    if (argc < 5) return 2;
    FILE *f = fopen(argv[2], "rb");
    if (!f) return 2;
    fseek(f, 0, SEEK_END);
    uint32_t size = (uint32_t)ftell(f);
    rewind(f);
    img = malloc(size);
    if (fread(img, 1, size, f) != size) return 2;
    fclose(f);
    if (!th_valid(img, size)) { printf("not a valid theme\n"); return 3; }
    th_use(img, size);
    if (!sc_of(0)) { printf("no scene\n"); return 3; }
    th_state_basic(&S, 0, 87, 1, 5, 1, 0, 10 * 3600 + 9 * 60 + 36, 2026, 12, 24, 4);
    set("temp", 4), set("count", 3);
    S.ms = 5000;
    if (!strcmp(argv[1], "play")) {
        FILE       *out  = fopen(argv[3], "wb");
        const char *ev   = argc > 5 ? argv[5] : "";
        uint32_t    last = (uint32_t)atoi(argv[4]), sod0 = (uint32_t)S.sod, ms0 = 0, strips = 0, most = 0, n = 0;
        th_page_paint(0);
        th_draw(&S, 0, 1);
        fm_refresh(&S, 0, 1, 16667, 0);
        for (uint32_t i = 0; i * 50 / 3 < last; i++, n++) {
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
            uint32_t k = (uint32_t)step(1);
            strips += k, most = k > most ? k : most;
            fwrite(lcd, sizeof lcd, 1, out);
        }
        fclose(out);
        printf("%u steps, %u of 80 strips on average, %u at most, %u faces dropped\n", n, strips / n, most, r3.dropped);
        return 0;
    }
    srand((unsigned)atoi(argv[3]));
    if (!strcmp(argv[1], "damage")) {
        uint8_t *good = malloc(size);
        uint32_t played = 0;
        memcpy(good, img, size);
        for (int k = atoi(argv[4]); k; k--) {
            const uint8_t *b = sc_of(0);
            uint32_t       at = (uint32_t)(b - img), len = th_u32(b + 4), pic = th_u32(b + 32);
            for (int j = 0; j < 12; j++) {
                uint32_t to = j < 8 ? 8 + (uint32_t)rand() % (pic - 8) : (uint32_t)(((uint64_t)rand() << 15 ^ (uint64_t)rand()) % len);
                if (to < 24 || to >= 36) img[at + to] = (uint8_t)rand();
            }
            if (th_valid(img, size)) {
                fm.film = 0, sc.b = 0;
                for (int i = 0; i < 40; i++) { S.ms += 100; S.sod = rand() % 86400; S.leds = rand() & 2; S.val[30]++; step(1 + (uint32_t)(rand() % 3)); }
                played++;
            }
            memcpy(img, good, size);
        }
        printf("%u damaged ones were played\n", played);
        return 0;
    }
    if (!strcmp(argv[1], "swap")) { // after so many steps another theme comes to the same place
        th_page_paint(0);
        th_draw(&S, 0, 1);
        for (int k = atoi(argv[4]); k; k--) step(1);
        f = fopen(argv[3], "rb");
        size = (uint32_t)fread(img, 1, size, f); // not larger than the first
        fclose(f);
        if (!th_valid(img, size)) return 3;
        th_use(img, size);
        th_page_paint(0);
        th_draw(&S, 0, 1);
        FILE *out = fopen(argv[5], "wb");
        for (int k = 0; k < 9; k++) step(1), fwrite(lcd, sizeof lcd, 1, out);
        fclose(out);
        return 0;
    }
    if (!strcmp(argv[1], "shot")) {
        FILE *out = fopen(argv[5], "wb");
        th_page_paint(0);
        th_draw(&S, 0, 1);
        step(1);
        for (int k = atoi(argv[4]); k; k--) {
            uint32_t t = (uint32_t)rand() * 7u % 1000000u, gone = (uint32_t)rand() % 20u;
            S.sod = rand() % 9 ? rand() * 5 % 86400 : -1, S.leds = rand() & 2, S.val[30] = (int16_t)(rand() % 3), S.conn = (uint8_t)(rand() % 6), S.battery = (uint8_t)(rand() % 40);
            sc.b = 0;
            sc_step(&S, 0, t);
            sc.sod_at = t - gone;
            fm_all();
            fm_show(0, 0, t, 0);
            printf("%u %u %d %d %d %d %d\n", t, gone, S.sod, S.leds, S.val[30], S.conn, S.battery);
            fwrite(lcd, sizeof lcd, 1, out);
        }
        fclose(out);
        return 0;
    }
    static uint16_t was[320][172];
    uint32_t        bad = 0;
    th_page_paint(0);
    th_draw(&S, 0, 1);
    step(1);
    for (int k = atoi(argv[4]); k; k--) {
        int r = rand() % 60;
        S.ms += 16 + (uint32_t)(rand() % 8 ? 0 : rand() % 400);
        if (r == 0) S.sod = rand() % 86400;
        if (r < 3) S.sod = (S.sod + 1) % 86400;
        if (r == 3 || r == 9) S.leds ^= 2;
        if (r == 4) S.val[30] = (int16_t)(rand() % 6);
        if (r == 5) S.conn = (uint8_t)(rand() % 6);
        if (r == 6) S.battery = (uint8_t)(rand() % 40);
        if (r == 7) S.sod = -1;
        step(1 + (uint32_t)(rand() % 3));
        if (twice) { printf("a strip was sent twice\n"); return 1; }
        memcpy(was, lcd, sizeof was);
        fm_all();
        fm_show(0, 0, fm.t, 0);
        for (uint32_t x = 0; x < 320; x++) for (uint32_t y = 0; y < 172; y++) if (was[319 - x][y] != lcd[319 - x][y]) { if (bad++ < 5) printf("%d left: %u,%u shows %04X, not %04X\n", k, x, y, was[319 - x][y], lcd[319 - x][y]); }
        twice = 0;
    }
    printf("%u pixels wrong, %u faces dropped\n", bad, r3.dropped);
    return bad != 0;
}
