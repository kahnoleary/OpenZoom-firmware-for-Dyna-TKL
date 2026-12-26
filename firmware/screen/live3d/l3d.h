// SPDX-License-Identifier: GPL-3.0-or-later
// Part of screen.c, only in the tournament build (L3D=1 BLE=1 sh build.sh): runs the live 3D's routines on the module, times them with the cycle counter and
// compares what they draw with what the PC drew. test/l3d_read.py asks and prints.
//
// Command 0x78 00 F1 n:
//   00 to 3F   an inner loop: number (r3d_loops.h) | bank << 4. Bank 0: code, picture and line in the 8 KB at 0x11001000; bit 0: the picture at 0x1100D000, bit 1: the line too
//   40 to 7F   a whole picture of the test (r3d_show.h): 40 | way << 4 | 4 * what + pose; what: 0 ring, 1 crystal, 2 the scene of five. Way 0: every second pixel
//              worked out, 1: every fourth where the reflection is enlarged, 2: every fourth everywhere, 3: as 1 while a DMA channel copies PSRAM to RAM
//   90 to 9B   as 1, but nothing is drawn: what the rest takes
//   80 to 87   on the whole display for 512 pictures: 0 ring, 1 crystal, 2 the scene, 3 a model file from tools/make_model.py; + 4: at every refresh, not every second
//   8E         all four in turn at every refresh, without an end; 8F stops
//   C0 + i     number i of the last test, FF: how far showing is (pictures left)
// Interrupts are off for the single span of a loop test (at most 10 us), and on for whole pictures, as in real use.
// RAM: the 8 KB and the 4 KB that this build does not use otherwise (screen_ble.ld, l3d.ld), and what is left of the ordinary one. The two groups of code take turns in the 8 KB.
#pragma once
#ifndef BLE
#error "L3D=1 needs BLE=1"
#endif
#define R3D_FLASH TH_DATA
#define L3_OPT optimize("O2", "no-tree-loop-distribute-patterns", "no-tree-vectorize")
#define L3_CODE TH_CODE __attribute__((L3_OPT))

#define R3_FAST __attribute__((section(".l3b.text"), L3_OPT))
#define R3_FAST_SECTION ".l3b.text"
#define R3_ONCE __attribute__((section(".xip.text"), noinline, L3_OPT))
#define R3_CUT R3_ONCE
#define R3_DATA __attribute__((section(".l3d_bss")))
static inline void l3_spans(uint16_t *line, int32_t width, int inside);
static int l3_four;
#define R3_FOUR l3_four
#define R3_SPANS(line, width, inside) l3_spans(line, width, inside)
#define R3_EVENTS(y) r3_events_asm(y, (uint32_t)l3_four, &r3)
#define R3_SIFT(q) r3_sift_asm(q)
struct r3_sift;
static void r3_events_asm(uint32_t y, uint32_t four, void *base);
static void r3_sift_asm(struct r3_sift *q);
#include "../live3d/r3d.h"
// Runs from the flash through its cache: measured as fast as from the RAM (round 6), and leaves the RAM free.
#define R3_WALK_SECTION ".xip.text"
#include "../live3d/r3d_walk.h"
#include "../live3d/r3d_start.h"
#define R3_CONST TH_DATA
#include "../live3d/r3d_model.h"
#include "../live3d/r3d_camera.h"
#undef R3_FAST
#undef R3_FAST_SECTION
#define R3_FAST __attribute__((section(".l3a.text"), L3_OPT))
#define R3_FAST_SECTION ".l3a.text"
#include "../live3d/r3d_loops.h"
#include "../live3d/r3d_data.h"
#define SH_DATA __attribute__((section(".l3b.data"))) // set anew after every load
#include "../live3d/r3d_show.h"
#define OZ_MODEL TH_DATA
#include "../live3d/r3d_vase.h"
#include "../live3d/r3d_test.h"

#define L3_PS 0x22100000UL // the backdrop in the PSRAM, line by line of the panel
#define L3_WORDS (SH_W / 2u) // of a line
__asm__(".section .far.l3d, \"a\"\n.balign 4\nl3_back: .incbin \"../live3d/r3d_back.bin\"\n.previous");
extern const uint8_t l3_back[];
extern uint32_t __load_start_l3a[], __load_stop_l3a[], __load_start_l3b[], __load_stop_l3b[], __l3_start[];

static uint16_t la_pic[1024] __attribute__((section(".l3a.data"))) = {1}, la_line[L3_LINE] __attribute__((section(".l3a.data"))) = {1}, la_num[64] __attribute__((section(".l3a.data"))) = {1};
static uint16_t lb_pic[R3_PIC] __attribute__((section(".l3b.data"))) = {1}, lb_sheet[R3_PIC] __attribute__((section(".l3b.data"))) = {1}; // the object's picture; the scene's other four
static uint16_t lb_line[SH_W] __attribute__((section(".l3b.data"), aligned(4))) = {1};
static uint8_t  lb_way __attribute__((section(".l3b.data"))) = 1;
// Three lines: one in the 8 KB, two in the theme player's line buffer, which keeps nothing from one page to the next and is idle meanwhile.
_Static_assert(sizeof(th_lbuf) >= 2u * SH_W * 2u, "two lines");
#define L3_LINES(i) ((i) ? (uint16_t *)(void *)&th_lbuf + ((i) - 1u) * SH_W : lb_line)
static uint32_t l3_out[12];
static uint8_t  l3_in, l3_what; // the group that is loaded; what is shown
static uint16_t l3_left;
static uint8_t  l3_obj; // what is on the display: SH_RING, SH_CRYSTAL, SH_SCENE, or SH_N: the model file
static uint32_t l3_ms;  // how long already
static uint32_t l3_te, l3_period, l3_refresh, l3_shown; // the last refresh signal and the time between two, in cycles; its number, and the one of the last picture
static struct r3_camera l3_cam;
static struct r3_model  l3_file;

L3_CODE static int l3_load(uint32_t group, const uint16_t *pic, const uint16_t *sheet);
L3_CODE static int l3_edge_of_refresh(void);
L3_CODE static int l3_take(uint32_t what) { // gets it ready; its pictures go into the RAM. -> it is there
    static const uint8_t radius[2] TH_DATA = {76, 79}; // of the two test objects
    const uint16_t *const ram[3] = {lb_pic, lb_pic, lb_sheet};
    const uint16_t *pic = what == SH_CRYSTAL ? r3d_pic1 : r3d_pic0;
    uint32_t        r   = what < SH_SCENE ? radius[what] : 70u;
    if (what == SH_N && !(r = r3_open(&l3_file, &pic, r3d_vase, sizeof(r3d_vase)))) {
        return 0;
    }
    if (!l3_load(2, pic, what == SH_SCENE ? r3d_pic2 : 0)) {
        return 0;
    }
    sh_take(what == SH_N ? SH_RING : what, ram);
    if (what == SH_N) {
        sh_obj[0].model = &l3_file;
    }
    l3_obj = (uint8_t)what;
    l3_ms  = 0;
    r3.dropped = 0; // nothing clears that RAM at the start
    r3_camera_new(&l3_cam, r, SH_W / 2u);
    if (what == SH_SCENE) {
        l3_cam.idle = 0; // everything moves by itself; r3.foc is set anew at every picture
    }
    return 1;
}

static inline __attribute__((always_inline)) void l3_spans(uint16_t *line, int32_t width, int inside) {
    if (!lb_way) {
        return;
    }
    if (inside) {
        r3_walk(line);
    } else {
        r3_spans(line, width);
    }
}

L3_CODE static int l3_load(uint32_t group, const uint16_t *pic, const uint16_t *sheet) { // 1: loops, 2: the renderer. -> it is there
    if (!rest_ok) {
        return 0;
    }
    uint32_t *from = group == 1u ? __load_start_l3a : __load_start_l3b, *end = group == 1u ? __load_stop_l3a : __load_stop_l3b, bad = 0;
    if (l3_in != group) {
        for (uint32_t *s = from, *d = __l3_start; s < end; s++, d++) {
            *(volatile uint32_t *)d = *s;
        }
        for (uint32_t *s = from, *d = __l3_start; s < end; s++, d++) {
            bad |= *(volatile uint32_t *)d ^ *s;
        }
        __asm__ volatile("dsb\n isb" ::: "memory");
        l3_in = bad ? 0u : (uint8_t)group;
    }
    volatile uint16_t *to = group == 1u ? la_pic : lb_pic;
    for (uint32_t i = 0; i < (group == 1u ? 1024u : R3_PIC); i++) {
        to[i] = pic[i];
        if (sheet) {
            ((volatile uint16_t *)lb_sheet)[i] = sheet[i];
        }
    }
    return !bad;
}

L3_CODE static uint32_t l3_middle(uint32_t *t, uint32_t n, uint32_t *worst) { // sorts
    for (uint32_t i = 1; i < n; i++) {
        uint32_t v = t[i], k = i;
        for (; k && t[k - 1u] > v; k--) {
            t[k] = t[k - 1u];
        }
        t[k] = v;
    }
    *worst = t[n - 1u];
    return t[n / 2u];
}

L3_CODE static uint32_t l3_loop(uint32_t k, uint32_t bank) { // -> status
    static const r3_loop loops[] TH_DATA = R3_LOOPS;
    if (k >= LP_N || !l3_load(1, r3d_pic0, 0)) {
        return 1;
    }
    uint16_t *pic = la_pic, *line = la_line, *far = (uint16_t *)(void *)&r3; // the renderer's variables are free
    if (bank & 1u) {
        pic = far;
        for (uint32_t i = 0; i < 1024u; i++) {
            ((volatile uint16_t *)pic)[i] = r3d_pic0[i];
        }
    }
    if (bank & 2u) {
        line = far + 1024;
    }
    for (uint32_t i = 0; i < 64u; i++) {
        ((volatile uint16_t *)la_num)[i] = r3d_pic0[i] & 1023u;
    }
    uint32_t s = 1, sum = L3_SUM0, t[L3_RUNS], direct = k >= LP_B_C;
    for (uint32_t l = 0; l < L3_LENGTHS; l++) {
        for (uint32_t r = 0; r < L3_RUNS; r++) {
            struct l3_span q = l3_next(&s, (int)direct);
            for (uint32_t i = 0; i < L3_LINE; i++) {
                ((volatile uint16_t *)line)[i] = 0x1082;
            }
            uint32_t primask, n = l3_length[l], uv = direct ? (uint32_t)la_num : q.uv;
            r3_loop  f = loops[k];
            __asm__ volatile("mrs %0, primask\n cpsid i" : "=r"(primask)::"memory");
            f(line + q.at, 0, uv, q.a, q.b, pic); // so that the call and the constants have been read from the flash
            uint32_t t0 = CYCLES();
            f(line + q.at, n, uv, q.a, q.b, pic);
            t[r] = CYCLES() - t0;
            __asm__ volatile("msr primask, %0" ::"r"(primask) : "memory");
            for (uint32_t i = 0; i < L3_LINE; i++) {
                sum = L3_SUM(sum, ((volatile uint16_t *)line)[i]);
            }
        }
        l3_out[l] = l3_middle(t, L3_RUNS, &l3_out[5u + l]);
    }
    l3_out[10] = sum;
    return sum == r3d_loop_sum[k] ? 0 : 4;
}

// Channel 1, memory to memory, 32 bits, bursts of 8.
L3_CODE static void l3_copy(uint32_t to, uint32_t from, uint32_t words) {
    uint32_t c = DMA_BASE + 0x58u;
    REG(c + 0x00)        = from;
    REG(c + 0x08)        = to;
    REG(c + 0x10)        = 0;
    REG(c + 0x18)        = 2u << 1 | 2u << 4 | 2u << 11 | 2u << 14;
    REG(c + 0x1C)        = words;
    REG(c + 0x40)        = 3u << 10;
    REG(c + 0x44)        = REG(c + 0x44) & ~(1u << 1 | 0xFu << 7 | 0xFu << 11);
    REG(DMA_CLEAR_TFR)   = 2;
    REG(DMA_CLEAR_BLOCK) = 2;
    REG(DMA_CLEAR_ERR)   = 2;
    __asm__ volatile("dsb" ::: "memory");
    REG(DMA_CHEN) = 0x202;
}
L3_CODE static int l3_wait(uint32_t ch) { // -> it is through
    for (uint32_t t0 = CYCLES(); REG(DMA_CHEN) & 1u << ch;) {
        if (CYCLES() - t0 > 20000u * clk_mhz) {
            REG(DMA_CHEN) = 0x100u << ch;
            return 0;
        }
    }
    return 1;
}

L3_CODE static uint32_t l3_picture(uint32_t way, uint32_t pose) { // -> status
    if (pose >= 12u || (way == 3u && !ble_psram_ok) || !l3_take(pose >> 2)) {
        return 1;
    }
    sh_test(pose >> 2, pose & 3u);
    r3.foc = R3_FOC;
    uint32_t t[L3_RUNS], corners[L3_RUNS], faces[L3_RUNS], lines[L3_RUNS], good = 0, worst;
    lb_way = way != 4u;
    l3_four = way == 0u ? 1 : way == 2u ? 32768 : 1024;
    for (uint32_t r = 0; r < L3_RUNS; r++) {
        uint32_t sum = L3_SUM0, spent = 0, t0 = CYCLES();
        r3_corners(sh_obj, sh_objects, SH_CX, SH_CY);
        uint32_t t1 = CYCLES();
        r3_faces();
        uint32_t t2 = CYCLES();
        for (uint32_t y = r3.y0; y < r3.y1; y++) {
            for (uint32_t i = 0; i < L3_WORDS; i++) {
                ((volatile uint32_t *)(void *)lb_line)[i] = 0x10821082u;
            }
            if (way == 3u && !(REG(DMA_CHEN) & 2u)) {
                l3_copy((uint32_t)L3_LINES(1u), L3_PS, L3_WORDS);
            }
            uint32_t t3 = CYCLES();
            r3_line(y, lb_line, SH_W);
            spent += CYCLES() - t3;
            for (uint32_t i = 0; i < SH_W; i++) {
                sum = L3_SUM(sum, ((volatile uint16_t *)lb_line)[i]);
            }
            if (!(y & 31u)) {
                uart_rx_poll();
            }
        }
        corners[r] = t1 - t0;
        faces[r]   = t2 - t1;
        lines[r]   = spent;
        t[r]       = t2 - t0 + spent;
        good += sum == r3d_sum[way == 0u ? 1u : way == 2u ? 2u : 0u][pose >> 2][pose & 3u];
        if (way == 3u) {
            (void)l3_wait(1);
        }
    }
    l3_out[0] = l3_middle(t, L3_RUNS, &l3_out[1]);
    l3_out[2] = l3_middle(corners, L3_RUNS, &worst);
    l3_out[3] = l3_middle(faces, L3_RUNS, &worst);
    l3_out[4] = l3_middle(lines, L3_RUNS, &worst);
    l3_out[5] = good;
    return way == 4u || good == L3_RUNS ? 0 : 4;
}

// ---------------------------------------------------------------- on the display
// 60 refreshes a second while showing, with the keyboard on the cable, as the menu build does it (hz_task in screen.c); 47 otherwise.
L3_CODE static void l3_hz(int fast) {
    uint8_t blank  = fast && st.have_status && st.charge ? 0xC1 : 0xFF;
    uint8_t c4[12] = {0x00, 0x13, 0xA0, 0x79, blank, blank, 0x16, 0x79, 0x0B, 0x0A, 0x16, 0x82};
    lcd_cmd1(0xDE, 0x00);
    lcd_cmd(0xC4, c4, sizeof(c4));
}
L3_CODE static uint32_t l3_show(uint32_t what) {
    if (!ble_psram_ok || (fast_mode & (FM_QUAD | FM_DMA)) != (FM_QUAD | FM_DMA) || !l3_take(what & 3u)) {
        return 1;
    }
    for (uint32_t y = 0; y < SH_H; y++) {
        sh_back(l3_back, y, L3_LINES(2u));
        for (uint32_t i = 0; i < L3_WORDS; i++) {
            REG(L3_PS + y * SH_W * 2u + 4u * i) = ((const r3_word *)(const void *)L3_LINES(2u))[i];
        }
        if (!(y & 7u)) {
            uart_rx_poll();
        }
    }
    for (uint32_t i = 0; i < 12u; i++) {
        l3_out[i] = 0;
    }
    l3_hz(1);
    l3_out[7] = !l3_edge_of_refresh(); // the first one may still be of the old length
    l3_out[7] += !l3_edge_of_refresh();
    l3_te = CYCLES();
    l3_out[7] += !l3_edge_of_refresh();
    l3_period = l3_out[7] ? 16640u * clk_mhz : CYCLES() - l3_te;
    l3_te      = CYCLES();
    l3_refresh = l3_shown = 0;
    lb_way     = 1;
    l3_four    = 1024;
    l3_what    = (uint8_t)what;
    l3_left    = 512;
    return 0;
}

L3_CODE static int l3_edge_of_refresh(void) { // -> it came
    uint32_t t0 = CYCLES(), was = 1;
    while (CYCLES() - t0 < 40000u * clk_mhz) { // two refreshes at 47 a second
        uint32_t now = REG(GPIO_BASE) & PA3;
        if (now && !was) {
            return 1;
        }
        was = now;
    }
    return 0;
}

// When a picture may start. The display reads its memory from the first line to the last in one refresh (16.6 ms), and a picture is written in the same direction in
// 10.2 to 13 ms. Written from 7 ms after the signal on it stays behind the reading, and the next reading, which begins later, stays behind it: no cut
// through the picture at any moment from then until the next signal. So 9 ms of other work do no harm, where a start at the signal itself forgave 2.
#define L3_START_US 7000u
L3_CODE static void l3_phase(uint32_t now) { // the signals that must have come, by the time
    while (now - l3_te >= l3_period) {
        l3_te += l3_period;
        l3_refresh++;
    }
}
L3_CODE static __attribute__((noinline)) void l3_signal(uint32_t now) { // seen while the lines went out: the count stays in step
    l3_phase(now);
    l3_refresh += now - l3_te > l3_period / 2u; // a little earlier than expected
    l3_te = now;
}
L3_CODE static void l3_turn(uint32_t every) { // waits for the time to start, one picture in `every` refreshes; the radio works meanwhile
    for (;;) {
        uint32_t now = CYCLES(), from = L3_START_US * clk_mhz;
        l3_phase(now);
        if (l3_refresh - l3_shown >= every) {
            if (now - l3_te >= from) {
                break;
            }
            if (now - l3_te + 1000u * clk_mhz > from) {
                continue;
            }
        }
        uart_rx_poll();
    }
    l3_out[10] += l3_out[0] ? l3_refresh - l3_shown - every : 0u;
    l3_shown = l3_refresh;
}

// One picture. A line is drawn while the one before goes to the display and the backdrop of the next one comes from the PSRAM.
// l3_out: 0 pictures, 1 us drawing, 2 the longest, 3 us from the first line to the last, 4 the longest, 5 us waiting for the backdrop, 6 us waiting for the
// display, 7 no refresh signal, 8 us between two pictures, the longest, 9 faces there was no room for,
// 10 refreshes missed, 11 us of other work between two pictures, the longest
L3_CODE static void l3_step(void) {
    static uint32_t last, ended;
    int16_t m[9];
    switch (l3_obj == SH_SCENE ? 0u : l3_left) { // the camera's tour: up and close, away, underneath
        case 420: r3_camera_orbit(&l3_cam, 9000, 6500); r3_camera_zoom(&l3_cam, 16); break;
        case 300: r3_camera_zoom(&l3_cam, -110); break;
        case 210: r3_camera_orbit(&l3_cam, -22000, -12500); r3_camera_zoom(&l3_cam, 110); break;
        case 90: r3_camera_orbit(&l3_cam, 12000, 6000); break;
        default: break;
    }
    uint32_t t0 = CYCLES(), other = (t0 - ended) / clk_mhz;
    l3_out[11] = l3_out[0] && other > l3_out[11] ? other : l3_out[11];
    uint32_t ms = l3_what & 4u ? 17u : 33u;
    l3_ms += ms;
    if (l3_obj == SH_SCENE) { // it looks round a little, so far that nothing leaves the picture
        l3_cam.to_turn = r3_sin(l3_ms * 5u) * 20;
        r3_camera_step(&l3_cam, ms, m);
        r3.foc = R3_FOC;
        sh_scene(l3_ms, m);
    } else {
        r3_camera_step(&l3_cam, ms, m);
        for (uint32_t i = 0; i < 9u; i++) {
            sh_obj[0].turn[i] = m[i];
        }
    }
    r3_corners(sh_obj, sh_objects, SH_CX, SH_CY);
    r3_faces();
    uint32_t drawing = CYCLES() - t0, y0 = r3.y0, y1 = r3.y1, back = 0, disp = 0, ok = 1;
    l3_turn(l3_what & 4u ? 1u : 2u);
    uint32_t start = CYCLES();
    static const uint8_t cols[4] TH_DATA = {0, Y_OFFSET, 0, Y_OFFSET + SH_W - 1u}, rows[4] TH_DATA = {0, 0, (SH_H - 1u) >> 8, (SH_H - 1u) & 255u};
    lcd_cmd1(0x36, 0x00);
    lcd_cmd(0x2A, cols, 4);
    lcd_cmd(0x2B, rows, 4);
    l3_copy((uint32_t)L3_LINES(0), L3_PS, L3_WORDS);
    px_begin();
    REG(SSI_DMATDLR)    = 15;
    REG(SSI_DMACR)      = 0x02;
    REG(DMA_CH0 + 0x08) = SSI_DR;
    REG(DMA_CH0 + 0x10) = 0;
    REG(DMA_CH0 + 0x18) = 1u << 1 | 2u << 4 | 2u << 7 | 1u << 11 | 3u << 14 | 1u << 20; // as mn_begin (menu_hw.h)
    REG(DMA_CH0 + 0x40) &= ~(7u << 5 | 1u << 8 | 3u << 10);
    REG(DMA_CH0 + 0x44) = (REG(DMA_CH0 + 0x44) & ~(1u << 1 | 0xFu << 11)) | 1u << 1 | 1u << 11;
    uint32_t was = REG(GPIO_BASE) & PA3;
    for (uint32_t y = 0; y < SH_H && ok; y++) {
        uint32_t t1 = CYCLES(), now = REG(GPIO_BASE) & PA3;
        if (now && !was) {
            l3_signal(t1);
        }
        was = now;
        ok          = (uint32_t)l3_wait(1);
        back += CYCLES() - t1;
        if (y + 1u < SH_H) {
            // Its buffer is free: line y - 2 was through before line y - 1, which may be on its way now, was started.
            l3_copy((uint32_t)L3_LINES((y + 1u) % 3u), L3_PS + (y + 1u) * SH_W * 2u, L3_WORDS);
        }
        if (y >= y0 && y < y1) {
            t1 = CYCLES();
            r3_line(y, L3_LINES(y % 3u), SH_W);
            drawing += CYCLES() - t1;
        }
        t1 = CYCLES();
        ok &= (uint32_t)l3_wait(0);
        disp += CYCLES() - t1;
        REG(DMA_CH0 + 0x00)  = (uint32_t)L3_LINES(y % 3u);
        REG(DMA_CH0 + 0x1C)  = L3_WORDS;
        REG(DMA_CLEAR_TFR)   = 1;
        REG(DMA_CLEAR_BLOCK) = 1;
        REG(DMA_CLEAR_ERR)   = 1;
        __asm__ volatile("dmb" ::: "memory");
        REG(DMA_CHEN) = 0x101;
        if ((y & 15u) == 15u) {
            uart_rx_poll();
        }
    }
    (void)l3_wait(0);
    (void)l3_wait(1);
    REG(SSI_DMACR) = 0;
    px_end();
    lcd_cmd1(0x36, 0xA0);
    win_cols = win_rows = 0xFFFFFFFFu;
    uint32_t us = drawing / clk_mhz, all = (CYCLES() - start) / clk_mhz, gap = (start - last) / clk_mhz;
    l3_out[1] += us;
    l3_out[2] = us > l3_out[2] ? us : l3_out[2];
    l3_out[3] += all;
    l3_out[4] = all > l3_out[4] ? all : l3_out[4];
    l3_out[5] += back / clk_mhz;
    l3_out[6] += disp / clk_mhz;
    l3_out[8] = l3_out[0] && gap > l3_out[8] ? gap : l3_out[8];
    l3_out[9] += r3.dropped;
    r3.dropped = 0;
    l3_out[0]++;
    last    = start;
    l3_left = ok && l3_left ? (uint16_t)(l3_left - 1u) : 0u; // 0 already: stopped by a command that came in while this one was drawn
    if (!l3_left && ok && l3_what & 8u) { // the next one
        l3_left = l3_take((l3_obj + 1u) % 4u) ? 512u : 0u;
    }
    if (!l3_left) {
        l3_hz(0);
        page_change = 1;
    }
    ended = CYCLES();
}

L3_CODE static uint32_t l3_command(uint32_t n, uint32_t *out) { // -> status
    if (n == 0xFFu) {
        *out = l3_left;
        return 0;
    }
    if (n >= 0xC0u && n < 0xCCu) {
        *out = l3_out[n - 0xC0u];
        return 0;
    }
    if (n == 0x8Fu) {
        l3_left = l3_left ? 1u : 0u; // one more picture, which tidies up: this may have come in the middle of one
        l3_what &= 7u;
        return 0;
    }
    if (up.active || !power_on || l3_left || clk_mhz != 96u) {
        return 1;
    }
    return n < 0x40u ? l3_loop(n & 15u, n >> 4) : n < 0x80u ? l3_picture(n >> 4 & 3u, n & 15u) : n >= 0x90u && n < 0x9Cu ? l3_picture(4, n & 15u) : n < 0x88u || n == 0x8Eu ? l3_show(n) : 1u;
}
