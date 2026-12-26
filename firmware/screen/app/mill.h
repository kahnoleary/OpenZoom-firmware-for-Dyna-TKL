// SPDX-License-Identifier: GPL-3.0-or-later
// Part of theme.h, only with TH_LOOKS: Milled, the built-in clock (docs/ux-clock-themes.md). Gunmetal with the look Calm, silver with Glass; the look
// Classic keeps the plain clock of before. It is the status page while no theme is stored.
//
// The page as it is at rest lies in the PSRAM (ML_BASE): the plate, and on it the pictures of the figures, the letters and the signs (millart.h). What moves
// is worked out over it from the time alone (ml_at), so every step can be repeated, and one that comes late just shows a later moment:
//   - a figure changes: the old one closes, then the cutter goes along the new one's lines, hot at its tip, and chips fly
//   - more notifications than before: three beats of light in the coin and a wave that runs out over the metal
//   - Caps Lock: the seam opens and shines
// Only what differs from the step before is sent.
//
// Before including theme.h, define: ML_BASE (address of 110,080 bytes), ML_ASIDE() (what is drawn now does not go to the display alone: no movement).
#include "millart.h"
#ifndef ML_CODE // most of it; ML_FAST: what works on every pixel (the firmware: RAM, brought there by ML_NEED); ML_DATA: its variables, lost between steps
#define ML_CODE TH_CODE
#define ML_FAST TH_HOT
#define ML_DATA
#define ML_NEED()
#endif
#ifndef ML_ASIDE
#define ML_ASIDE() 0
#endif
#ifndef ML_HOLD // round everything that draws: nothing else may come between
#define ML_HOLD() 0
#define ML_FREE(held) ((void)(held))
#endif
#ifndef ML_PACE // before column x is written from the right: the panel has passed it
#define ML_PACE(x) ((void)0)
#endif
#define ML_CLOSE_MS 450 // the old figure closes
#define ML_START_MS 300 // the cutter begins
#define ML_CUT_MS 950
#define ML_COOL_MS 160 // the last cut cools down
#define ML_NEXT_MS 280 // the next figure begins this much later
#define ML_CAPS_ON_MS 250
#define ML_CAPS_OFF_MS 350
#define ML_BEAT_MS 620
#define ML_BEATS 3
#define ML_WAVE_MS 1150
#define ML_COUNT_MS 60 // the number changes while the first beat is brightest
#define ML_PULSE_MS (ML_BEAT_MS * (ML_BEATS - 1) + ML_WAVE_MS)
#define ML_FULL (255u * 16u + 32u) // 255 in ml_cut: the very edge, not cut but there at the end
#define ML_DASH 10u
#define ML_CX 283
#define ML_CY 38
#define ML_REACH 140u // of the light, half pixels from the middle of the coin
#define ML_CHIPS 32u  // chips of a figure

static struct {
    uint8_t  caps, link, wx, day, month, wday, has_temp, met; // what is shown; met: `seen` is a number that was shown
    uint8_t  moves;    // bits 0 to 3 the figures, 4 the seam, 5 the coin: not at rest
    uint8_t  fig[4], old[4];
    int16_t  temp;
    uint16_t count, seen; // notifications: the number in the coin, the one the last beats were for
    uint32_t at[4], caps_at, pulse_at; // ms when each began
    uint32_t ms;       // the moment that is on the display
} ml;

// ---------------------------------------------------------------- a moment of what moves

struct ml_now {
    uint8_t  old[4];        // how much of the old figure is left, 0 to 32
    uint16_t cut[4];        // how far the cutter is: 16 to a step of ml_cut, 0 = has not begun
    uint8_t  hot[4], tx[4], ty[4]; // its tip: how hot (0 to 32), and where (half pixels in the figure's box)
    uint8_t  caps, light;   // the seam 0 to 32, the coin 0 to 16
    uint8_t  glow[ML_REACH]; // the light at each distance from the coin, 32 = 1
    uint8_t  n;
    struct {
        int16_t x, y;
        uint8_t a;
    } chip[4u * 16u];
};
static struct ml_now ml_a ML_DATA, ml_b ML_DATA; // on the display, and now

ML_CODE static uint32_t ml_ease(int32_t at, int32_t len) { // 0 to 1024, soft at both ends
    int32_t x = at <= 0 ? 0 : at >= len ? 256 : at * 256 / len;
    return (uint32_t)(((x * x * x) >> 8) * ((x * (6 * x - 15 * 256) + 10 * 65536) >> 8) >> 14);
}

ML_CODE static uint32_t ml_exp(uint32_t v) { // 1024 e^-(v/256)
    static const uint16_t whole[8] TH_FAR = {1024, 377, 139, 51, 19, 7, 3, 1}, part[9] TH_FAR = {1024, 904, 797, 704, 621, 548, 484, 427, 377};
    uint32_t              i = v >> 5 & 7u, f = v & 31u;
    return v >= 2048u ? 0u : whole[v >> 8] * (part[i] * (32u - f) + part[i + 1u] * f) >> 15;
}

ML_CODE static uint32_t ml_share(int32_t at) { // how much of its way the cutter has gone, 0 to 1024
    int32_t q = at <= 0 ? 0 : at >= ML_CUT_MS ? 1024 : at * 1024 / ML_CUT_MS;
    return ((uint32_t)q + ml_ease(at, ML_CUT_MS)) / 2u;
}

ML_CODE static void ml_tip_at(uint32_t d, uint32_t share, int32_t *x, int32_t *y) { // half pixels
    const uint8_t *t = ml_tip + 130u * d + 2u * (share >> 4);
    int32_t        f = (int32_t)(share & 15u);
    *x = share >= 1024u ? t[0] : (t[0] * (16 - f) + t[2] * f) / 16;
    *y = share >= 1024u ? t[1] : (t[1] * (16 - f) + t[3] * f) / 16;
}

ML_CODE static void ml_at(struct ml_now *m, uint32_t ms) {
    m->n = m->light = 0;
    for (uint32_t i = 0; i < ML_REACH; i++) {
        m->glow[i] = 0;
    }
    for (uint32_t i = 0; i < 4u; i++) {
        m->old[i] = m->hot[i] = m->tx[i] = m->ty[i] = 0;
        m->cut[i] = 0;
        if (!(ml.moves >> i & 1u)) {
            continue;
        }
        int32_t d = (int32_t)(ms - ml.at[i]), e = d - ML_START_MS, x, y;
        m->old[i] = (uint8_t)(32u - ml_ease(d, ML_CLOSE_MS) / 32u);
        if (e <= 0) {
            continue;
        }
        uint32_t s = ml_share(e);
        m->cut[i]  = (uint16_t)(s * ML_FULL / 1024u);
        m->hot[i]  = (uint8_t)(e < ML_CUT_MS ? 32 : e < ML_CUT_MS + ML_COOL_MS ? 32 - 32 * (e - ML_CUT_MS) / ML_COOL_MS : 0);
        ml_tip_at(ml.fig[i], s, &x, &y);
        m->tx[i] = (uint8_t)x;
        m->ty[i] = (uint8_t)y;
        for (uint32_t k = 0; k < ML_CHIPS; k++) { // each flies for 0.42 s from where the tip was
            int32_t born = (int32_t)(k * ML_CUT_MS / ML_CHIPS), age = e - born;
            if (age <= 0 || age >= 420 || m->n >= sizeof m->chip / sizeof m->chip[0]) {
                continue;
            }
            uint32_t r = (k + 1u + 37u * i) * 2654435761u;
            int32_t  fast = 26 + (int32_t)(r >> 24) * 44 / 255, fade = age * 32 / 420;
            ml_tip_at(ml.fig[i], ml_share(born), &x, &y);
            m->chip[m->n].x = (int16_t)(ml_fx[i] + (x * 64 + fast * age * th_sin256(r >> 8 & 255u) / 1000) / 128);
            m->chip[m->n].y = (int16_t)(ML_FY + (y * 64 + fast * age * th_sin256(((r >> 8) + 64u) & 255u) / 1000) / 128);
            m->chip[m->n].a = (uint8_t)((8u + (r >> 16 & 7u)) * (uint32_t)(32768 - fade * fade * fade) >> 15);
            m->n += m->chip[m->n].x > 0 && m->chip[m->n].x < (int32_t)TH_W - 2 && m->chip[m->n].y > 0 && m->chip[m->n].y < (int32_t)TH_H - 2;
        }
    }
    m->caps = ml.caps ? 32 : 0;
    if (ml.moves & 16u) {
        uint32_t k = ml_ease((int32_t)(ms - ml.caps_at), ml.caps ? ML_CAPS_ON_MS : ML_CAPS_OFF_MS) / 32u;
        m->caps    = (uint8_t)(ml.caps ? k : 32u - k);
    }
    for (int32_t b = 0; b < ML_BEATS && ml.moves & 32u; b++) {
        int32_t d = (int32_t)(ms - ml.pulse_at) - ML_BEAT_MS * b;
        if (d <= 0 || d >= ML_WAVE_MS) {
            continue;
        }
        // The beat: up in 0.07 s, then it fades; each is a little weaker. The wave: away from the coin, wider and weaker as it goes.
        uint32_t beat = (d < 70 ? (uint32_t)d * 1024u / 70u : ml_exp((uint32_t)(d - 70) * 1363u / 1024u)) * (uint32_t)(100 - 12 * b) / 100u;
        static const uint16_t way[9] TH_FAR = {0, 194, 338, 467, 588, 703, 813, 920, 1024}; // quick at first
        uint32_t q = (uint32_t)d * 1024u / ML_WAVE_MS, left = 1024u - q, far = 2u * 21u * 32u + 6u * 32u + 92u * (way[q >> 7] * (128u - (q & 127u)) + way[(q >> 7) + 1u] * (q & 127u)) / 4096u;
        uint32_t wide = 141u + 256u * q / 1024u, wave = 430u * left / 1024u * (205u + 819u * left / 1024u) / 1024u; // far, wide: 1/32 of half a pixel; wave: of 1024
        uint32_t rim = ml_on == 1u ? 2253u : 1536u;
        uint32_t rest = 1024u - beat * 7u / 8u, lit = (1024u - rest * rest / 1024u) / 64u; // light adds up before the eye's curve, these colours after it
        m->light = lit > m->light ? (uint8_t)lit : m->light;
        for (uint32_t i = 0; i < ML_REACH; i++) {
            int32_t  o = (int32_t)i - 45, w = (int32_t)i * 32 - (int32_t)far;
            uint32_t v = m->glow[i];
            v += (o > -9 && o < 9 ? rim * ml_exp((uint32_t)(o * o) * 256u / 9u) / 1024u * beat / 1024u : 0u) / 32u;
            v += (i > 42u ? 430u * ml_exp((i - 42u) * 128u / 9u) / 1024u * beat / 1024u : 0u) / 32u;
            w = w < 0 ? -w : w;
            w = w * 16 / (int32_t)wide; // sixteenths of its width
            v += w < 44 ? wave * ml_exp((uint32_t)(w * w)) / 1024u / 32u : 0u;
            m->glow[i] = (uint8_t)(i >= ML_REACH - 1u ? 0u : v > 111u ? 111u : v);
        }
    }
}

// ---------------------------------------------------------------- pixels

TH_INLINE uint16_t ml_mix(uint32_t a, uint32_t b, uint32_t k) { // k of 32 parts b
    a = (a | a << 16) & 0x07E0F81Fu;
    b = (b | b << 16) & 0x07E0F81Fu;
    a = (a + ((b - a) * k >> 5)) & 0x07E0F81Fu;
    return (uint16_t)(a | a >> 16);
}
TH_INLINE uint16_t ml_glow(uint32_t c, const uint8_t *add, uint32_t k, uint32_t dot) { // light on top; k of 32 parts, dot: 0 to 7, against steps in it
    uint32_t r = (c >> 11) * 8u + (add[0] * k >> 5) + dot, g = (c >> 5 & 63u) * 4u + (add[1] * k >> 5) + (dot >> 1), b = (c & 31u) * 8u + (add[2] * k >> 5) + dot;
    r          = r > 255u ? 255u : r;
    g          = g > 255u ? 255u : g;
    b          = b > 255u ? 255u : b;
    return (uint16_t)((r >> 3) << 11 | (g >> 2) << 5 | b >> 3);
}
TH_INLINE uint32_t ml_dot(int32_t x, int32_t y) {
    return ((uint32_t)(x ^ y) & 1u) << 2 | ((uint32_t)y & 1u) << 1 | ((uint32_t)(x ^ y) >> 1 & 1u);
}

// A row of a picture whose box begins at pixel sx, over the n pixels in `out` that begin at x. k: how much of it, of 32 parts. cut: the figure's times, only what
// the cutter has reached at `far` is there.
ML_FAST static void ml_row_of(const uint16_t *s, uint32_t row, int32_t sx, int32_t x, int32_t n, uint16_t *out, uint32_t k, const uint8_t *cut, int32_t far) {
    const uint16_t *w = s + s[row];
    int32_t         at = sx - x;
    for (uint32_t runs = *w++; runs; runs--) {
        uint32_t        head = *w++, len = head >> 8 & 127u;
        const uint16_t *c = w, *g = w + len;
        at += (int32_t)(head & 255u);
        w = head & 0x8000u ? g + (len + 3u) / 4u : g;
        int32_t from = at < 0 ? -at : 0, to = at + (int32_t)len > n ? n - at : (int32_t)len;
        if (from < to && head & 0x8000u) {
            for (int32_t i = from; i < to; i++) {
                uint32_t p = out[at + i], m = g[i >> 2] >> 4 * (i & 3) & 15u;
                p          = ((p & 0xF81Fu) * m >> 4 & 0xF81Fu) + ((p & 0x07E0u) * m >> 4 & 0x07E0u) + c[i];
                out[at + i] = k == 32u ? (uint16_t)p : ml_mix(out[at + i], p, k);
            }
        } else if (from < to && cut) {
            const uint8_t *t = cut + (at + x - sx);
            for (int32_t i = from; i < to; i++) {
                int32_t a = far - 16 * t[i]; // two steps of soft edge
                if (a > 0) {
                    out[at + i] = a >= 32 ? c[i] : ml_mix(out[at + i], c[i], (uint32_t)a);
                }
            }
        } else if (from < to && k == 32u) {
            for (int32_t i = from; i < to; i++) {
                out[at + i] = c[i];
            }
        } else if (from < to) {
            for (int32_t i = from; i < to; i++) {
                out[at + i] = ml_mix(out[at + i], c[i], k);
            }
        }
        at += (int32_t)len;
    }
}

ML_CODE static uint32_t ml_number(uint32_t n, uint32_t *id, uint32_t *wide) { // the digits of the coin -> how many
    uint32_t set = n > 99u ? ML_NO_THREE : n > 9u ? ML_NO_TWO : ML_NO_BIG, k = 0;
    if (n > 99u) {
        id[k++] = set + 9u;
        id[k++] = set + 9u;
        id[k++] = set + 10u;
    } else {
        if (n > 9u) {
            id[k++] = set + n / 10u;
        }
        id[k++] = set + n % 10u;
    }
    *wide = 0;
    for (uint32_t i = 0; i < k; i++) {
        *wide += ml_sprs[ml_on - 1u][id[i]].adv;
    }
    return k;
}
#define ML_NUMBER_Y (ml.count > 99u ? 46 : ml.count > 9u ? 49 : 50)

struct ml_put {
    const ml_spr *s;
    int16_t       x, y;
};
ML_CODE static uint32_t ml_letter(char c) {
    static const char letters[] TH_FAR = ML_LETTERS;
    uint32_t i = 0;
    while (letters[i] && letters[i] != c) {
        i++;
    }
    return ML_LETTER + i;
}
TH_INLINE void ml_add_to(struct ml_put *l, uint32_t *n, uint32_t id, int32_t x, int32_t y) {
    const ml_spr *s = &ml_sprs[ml_on - 1u][id];
    l[*n].s   = s;
    l[*n].x   = (int16_t)(x + s->ox);
    l[(*n)++].y = (int16_t)(y + s->oy);
}
TH_INLINE uint32_t ml_figure(uint32_t cell, uint32_t d) { // its picture
    static const uint8_t first[4] TH_FAR = {0, 4, 15, 22}, most[4] TH_FAR = {3, 10, 6, 10};
    return first[cell] + (d < most[cell] ? d : most[cell]);
}
#define ML_LIST 32u
ML_CODE static uint32_t ml_list(struct ml_put *l) { // everything that is at rest on the plate
    uint32_t n = 0, id[3], wide, k;
    for (uint32_t i = 0; i < 4u; i++) {
        if (!(ml.moves >> i & 1u)) {
            ml_add_to(l, &n, ML_FIG + ml_figure(i, ml.fig[i]), ml_fx[i], ML_FY);
        }
    }
    if (ml.caps && !(ml.moves & 16u)) {
        ml_add_to(l, &n, ML_CAPS, 0, 0);
    }
    if (ml.count) {
        ml_add_to(l, &n, ML_COIN, 0, 0);
        k         = ml_number(ml.count, id, &wide);
        int32_t x = ML_CX - (int32_t)wide / 2;
        for (uint32_t i = 0; i < k; i++) {
            ml_add_to(l, &n, id[i], x, ML_NUMBER_Y);
            x += ml_sprs[ml_on - 1u][id[i]].adv;
        }
    }
    if (ml.link) {
        ml_add_to(l, &n, ML_LINK + ml.link - 1u, 272, 103);
    }
    char  text[8];
    char *p = text;
    if (ml.month) { // THU 24 DEC
        char d[11];
        th_copy3(d, th_days + 3u * ml.wday);
        d[3] = ' ';
        p    = th_num(d + 4, ml.day, 1);
        *p++ = ' ';
        th_copy3(p, th_months + 3u * (ml.month - 1u));
        p += 3;
        int32_t x = 18;
        for (const char *c = d; c < p; c++) {
            uint32_t s = ml_letter(*c);
            if (*c != ' ') {
                ml_add_to(l, &n, s, x, 154);
            }
            x += *c == ' ' ? 6 : ml_sprs[ml_on - 1u][s].adv;
        }
    }
    if (ml.wx) {
        ml_add_to(l, &n, ML_WEATHER + ml.wx - 1u, 272, 155);
    }
    if (ml.has_temp) { // from the right, the degree sign first
        int32_t  x = (ml.wx ? 268 : 303) - 11;
        uint32_t v = (uint32_t)(ml.temp < 0 ? -ml.temp : ml.temp);
        ml_add_to(l, &n, ML_LETTER + sizeof ML_LETTERS - 1u, x, 154);
        x -= 2;
        for (v = v > 199u ? 199u : v; ; v /= 10u) {
            k = ml_letter((char)('0' + v % 10u));
            x -= ml_sprs[ml_on - 1u][k].adv;
            ml_add_to(l, &n, k, x, 154);
            if (v < 10u) {
                break;
            }
        }
        if (ml.temp < 0) {
            k = ml_letter('-');
            ml_add_to(l, &n, k, x - ml_sprs[ml_on - 1u][k].adv, 154);
        }
    }
    return n;
}

#define ML_AT(x, y) ((volatile uint16_t *)ML_BASE + (uint32_t)(y) * TH_W + (uint32_t)(x))
ML_FAST static void ml_words(volatile uint32_t *to, const volatile uint32_t *from, uint32_t n) { // eight at a time is quicker for the PSRAM too
#ifdef __arm__
    for (; n >= 8u; n -= 8u) {
        __asm__ volatile("ldmia %[f]!, {r3-r6, r8-r10, r12}\n stmia %[t]!, {r3-r6, r8-r10, r12}\n"
                         : [t] "+l"(to), [f] "+l"(from)::"r3", "r4", "r5", "r6", "r8", "r9", "r10", "r12", "memory");
    }
#endif
    for (; n; n--) {
        *to++ = *from++;
    }
}

// The picture at rest anew, in a rectangle (x0 and x1 even).
ML_FAST static void ml_lay(const struct ml_put *l, uint32_t n, int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    uint32_t        line[TH_W / 2u];
    uint16_t       *row = (uint16_t *)line;
    const uint16_t *plate = ml_art + ml_plate[ml_on - 1u];
    for (int32_t y = y0; y < y1; y++) {
        const uint16_t *p = plate + (uint32_t)y * TH_W + (uint32_t)x0;
        for (int32_t i = 0; i < x1 - x0; i++) {
            row[i] = p[i];
        }
        for (uint32_t i = 0; i < n; i++) {
            const ml_spr *s = l[i].s;
            if (y >= l[i].y && y < l[i].y + s->h && l[i].x < x1 && l[i].x + s->w > x0) {
                ml_row_of(ml_art + s->at, (uint32_t)(y - l[i].y), l[i].x, x0, x1 - x0, row, 32, 0, 0);
            }
        }
        ml_words((volatile uint32_t *)(volatile void *)ML_AT(x0, y), line, (uint32_t)(x1 - x0) / 2u);
        TH_POLL();
    }
}
ML_CODE static void ml_rest(int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    struct ml_put l[ML_LIST];
    uint32_t      n = ml_list(l);
    ML_NEED();
    ml_lay(l, n, x0 & ~1, y0, (x1 + 1) & ~1, y1);
}

struct ml_over { // what does not change during a step: worked out once, for ml_row
    const uint16_t *was[4], *is[4], *caps;
    const uint8_t  *cut[4], *add, *hot;
    uint16_t        face;
    uint8_t         n;
    struct ml_put   no[3];
};
static struct ml_over ml_o ML_DATA;

// n pixels from x, y as they are at the moment m.
ML_FAST static void ml_row(const struct ml_now *m, int32_t x, int32_t y, int32_t n, uint16_t *out) {
    const volatile uint16_t *p = ML_AT(x, y);
    int32_t                  i = 0;
    if (x & 1) {
        out[i++] = *p;
    }
    for (; i + 2 <= n; i += 2) {
        uint32_t two = *(const volatile uint32_t *)(const volatile void *)(p + i);
        out[i]       = (uint16_t)two;
        out[i + 1]   = (uint16_t)(two >> 16);
    }
    if (i < n) {
        out[i] = p[i];
    }
    for (uint32_t c = 0; c < 4u && y >= ML_FY && y < ML_FY + ML_FH; c++) {
        int32_t fx = ml_fx[c], fy = y - ML_FY;
        if (!(ml.moves >> c & 1u) || fx >= x + n || fx + ML_FW <= x) {
            continue;
        }
        if (m->old[c]) {
            ml_row_of(ml_o.was[c], (uint32_t)fy, fx, x, n, out, m->old[c], 0, 0);
        }
        if (m->cut[c]) {
            const uint8_t *cut = ml_o.cut[c] + (uint32_t)fy * ML_FW;
            ml_row_of(ml_o.is[c], (uint32_t)fy, fx, x, n, out, 32, cut, m->cut[c]);
            int32_t dy = 2 * fy + 1 - m->ty[c];
            if (m->hot[c] && dy > -23 && dy < 23) {
                int32_t a = m->tx[c] / 2 - 11, b = a + 23;
                a = a < 0 ? 0 : a;
                b = b > ML_FW ? ML_FW : b;
                a = fx + a < x ? x - fx : a;
                b = fx + b > x + n ? x + n - fx : b;
                for (; a < b; a++) {
                    int32_t dx = 2 * a + 1 - m->tx[c], q = (dx * dx + dy * dy) >> 2;
                    if (q < 128 && !(cut[a] & 1u) && 16 * cut[a] < m->cut[c]) { // odd: the edge
                        out[fx + a - x] = ml_glow(out[fx + a - x], ml_o.hot + 3 * q, m->hot[c], ml_dot(a, fy));
                    }
                }
            }
        }
    }
    if (ml.moves & 16u && m->caps && y >= 108 && y < 124) {
        ml_row_of(ml_o.caps, (uint32_t)(y - 108), 12, x, n, out, m->caps, 0, 0);
    }
    if (ml.moves & 32u && y < ML_CY + 70 && x + n > ML_CX - 70) {
        const uint8_t *d = ml_dist + 70 * (y < ML_CY ? ML_CY - 1 - y : y - ML_CY);
        i                = x < ML_CX - 70 ? ML_CX - 70 - x : 0;
        for (; i < n; i++) {
            int32_t  at = x + i;
            uint32_t q  = d[at < ML_CX ? ML_CX - 1 - at : at - ML_CX];
            if (q < 42u && ml.count && m->light) {
                out[i] = ml_mix(out[i], ml_o.face, 2u * m->light);
            }
            if (q < ML_REACH && m->glow[q]) {
                out[i] = ml_glow(out[i], ml_o.add + 3u * m->glow[q], 32, ml_dot(at, y));
            }
        }
        for (uint32_t k = 0; k < ml_o.n && m->light; k++) { // the number stays as it is
            const struct ml_put *s = &ml_o.no[k];
            if (y >= s->y && y < s->y + s->s->h && s->x < x + n && s->x + s->s->w > x) {
                ml_row_of(ml_art + s->s->at, (uint32_t)(y - s->y), s->x, x, n, out, 32, 0, 0);
            }
        }
    }
    for (uint32_t k = 0; k < m->n; k++) { // a chip: two pixels, one above the other or side by side
        int32_t at = m->chip[k].x - x, dy = y - m->chip[k].y;
        if (dy == 0 && at >= 0 && at < n) {
            out[at] = ml_mix(out[at], 0xF7BEu, 2u * m->chip[k].a);
        }
        at += k & 1u ? 1 : 0;
        if (dy == (k & 1u ? 0 : 1) && at >= 0 && at < n) {
            out[at] = ml_mix(out[at], 0xF7BEu, m->chip[k].a);
        }
    }
}

ML_FAST static void ml_paint(const struct ml_now *m, int32_t x0, int32_t y0, int32_t x1, int32_t y1) {
    uint16_t row[TH_W] __attribute__((aligned(4)));
    x0 = x0 < 0 ? 0 : x0;
    y0 = y0 < 0 ? 0 : y0;
    x1 = x1 > (int32_t)TH_W ? (int32_t)TH_W : x1;
    y1 = y1 > (int32_t)TH_H ? (int32_t)TH_H : y1;
    if (x0 >= x1 || y0 >= y1) {
        return;
    }
    TH_WINDOW((uint32_t)x0, (uint32_t)y0, (uint32_t)(x1 - x0), (uint32_t)(y1 - y0));
    for (int32_t y = y0; y < y1; y++) {
        ml_row(m, x0, y, x1 - x0, row);
        TH_PUTS(row, (uint32_t)(x1 - x0));
        if ((y & 7) == 7) {
            TH_POLL();
        }
    }
    TH_END();
}

// The light round the coin: only the pixels whose light is another one than at the moment `was` (coin: and the coin).
ML_FAST static void ml_paint_light(const struct ml_now *m, const struct ml_now *was, int coin) {
    uint16_t row[140];
    uint8_t  other[256];
    for (uint32_t i = 0; i < 256u; i++) {
        other[i] = (uint8_t)(i < ML_REACH && (m->glow[i] != was->glow[i] || (i < 50u && (coin || m->light != was->light))));
    }
    for (int32_t y = 0; y < ML_CY + 70; y++) {
        const uint8_t *d = ml_dist + 70 * (y < ML_CY ? ML_CY - 1 - y : y - ML_CY);
        for (int32_t x = ML_CX - 70; x < (int32_t)TH_W;) {
            while (x < (int32_t)TH_W && !other[d[x < ML_CX ? ML_CX - 1 - x : x - ML_CX]]) {
                x++;
            }
            int32_t from = x, to = x;
            for (; x < (int32_t)TH_W && x < to + 24; x++) { // a short gap costs less than another window
                to = other[d[x < ML_CX ? ML_CX - 1 - x : x - ML_CX]] ? x + 1 : to;
            }
            if (to > from) {
                ml_row(m, from, y, to - from, row);
                TH_WINDOW((uint32_t)from, (uint32_t)y, (uint32_t)(to - from), 1u);
                TH_PUTS(row, (uint32_t)(to - from));
                TH_END();
            }
            x = to > from ? to : x;
        }
        if ((y & 7) == 7) {
            TH_POLL();
        }
    }
}

ML_CODE static void ml_ready(void) { // before ml_row: the fast code and what it looks at
    ML_NEED();
    const ml_spr *s = ml_sprs[ml_on - 1u];
    for (uint32_t i = 0; i < 4u; i++) {
        ml_o.was[i] = ml_art + s[ML_FIG + ml_figure(i, ml.old[i])].at;
        ml_o.is[i]  = ml_art + s[ML_FIG + ml_figure(i, ml.fig[i])].at;
        ml_o.cut[i] = ml_cut + (uint32_t)ml.fig[i] * ML_FW * ML_FH;
    }
    ml_o.caps = ml_art + s[ML_CAPS].at;
    ml_o.add  = ml_add + 336u * (ml_on - 1u);
    ml_o.hot  = ml_hot + 384u * (ml_on - 1u);
    ml_o.face = ml_on == 1u ? TH_RGB(56, 146, 255) : TH_RGB(255, 132, 100);
    uint32_t id[3], wide, n = 0, k = ml.count ? ml_number(ml.count, id, &wide) : 0;
    int32_t  x = k ? ML_CX - (int32_t)wide / 2 : 0;
    for (uint32_t i = 0; i < k; i++) {
        ml_add_to(ml_o.no, &n, id[i], x, ML_NUMBER_Y);
        x += s[id[i]].adv;
    }
    ml_o.n = (uint8_t)n;
}

// The whole page as it is now, wherever the drawing goes.
ML_CODE static void ml_whole(uint32_t ms) {
    ml_ready();
    ml_at(&ml_b, ms);
    ml_paint(&ml_b, 0, 0, TH_W, TH_H);
}

// ---------------------------------------------------------------- what is shown

ML_CODE static void ml_repaint(int32_t x0, int32_t y0, int32_t x1, int32_t y1) { // something at rest is another one now
    ml_rest(x0, y0, x1, y1);
    ml_ready();
    ml_at(&ml_b, ml.ms);
    ml_paint(&ml_b, x0, y0, x1, y1);
}

// A step: the display goes on from the moment ml.ms to `ms`.
ML_CODE static void ml_step(uint32_t ms) {
    int coin = 0;
    if (!ml.moves) {
        return;
    }
    ml_ready();
    ml_at(&ml_a, ml.ms);
    ml_at(&ml_b, ms);
    uint8_t ends = 0;
    for (uint32_t i = 0; i < 4u; i++) {
        ends |= (uint8_t)((ml.moves >> i & 1u && (int32_t)(ms - ml.at[i]) >= ML_START_MS + ML_CUT_MS + 430) << i);
    }
    ends |= ml.moves & 16u && ms - ml.caps_at >= (ml.caps ? ML_CAPS_ON_MS : ML_CAPS_OFF_MS) ? 16u : 0u;
    ends |= ml.moves & 32u && ms - ml.pulse_at >= ML_PULSE_MS ? 32u : 0u;
    if (ml.moves & 32u && ml.count != ml.seen && ms - ml.pulse_at >= ML_COUNT_MS) {
        ml.count = ml.seen;
        ml_rest(ML_CX - 26, ML_CY - 26, ML_CX + 26, ML_CY + 26);
        ml_ready();
        coin = 1;
    }
    if (ml.moves & 32u) {
        ML_PACE(ML_CX - 70);
        ml_paint_light(&ml_b, &ml_a, coin);
    }
    for (uint32_t i = 4; i--;) { // from the right to the left, behind the panel
        if (!(ml.moves >> i & 1u)) {
            continue;
        }
        ML_PACE(ml_fx[i]);
        if (ml_a.old[i] != ml_b.old[i] || (ml_a.cut[i] != ml_b.cut[i] && ml_b.cut[i] > 255u * 16u)) {
            ml_paint(&ml_b, ml_fx[i], ML_FY, ml_fx[i] + ML_FW, ML_FY + ML_FH);
        } else if (ml_a.cut[i] != ml_b.cut[i] || ml_a.hot[i] != ml_b.hot[i]) { // round the way the tip has gone
            uint32_t a = ml_a.cut[i] * 64u / ML_FULL, b = ml_b.cut[i] * 64u / ML_FULL + 2u;
            a -= a > 0; // the soft edge of the cut is a little behind the tip, and where a new line begins a little before
            int32_t  x0 = ml_b.tx[i], x1 = x0, y0 = ml_b.ty[i], y1 = y0;
            for (; a <= b && a <= 64u; a++) {
                const uint8_t *t = ml_tip + 130u * ml.fig[i] + 2u * a;
                x0 = t[0] < x0 ? t[0] : x0;
                x1 = t[0] > x1 ? t[0] : x1;
                y0 = t[1] < y0 ? t[1] : y0;
                y1 = t[1] > y1 ? t[1] : y1;
            }
            x0 = x0 / 2 - 13 < 0 ? 0 : x0 / 2 - 13;
            y0 = y0 / 2 - 13 < 0 ? 0 : y0 / 2 - 13;
            x1 = x1 / 2 + 14 > ML_FW ? ML_FW : x1 / 2 + 14;
            y1 = y1 / 2 + 14 > ML_FH ? ML_FH : y1 / 2 + 14;
            ml_paint(&ml_b, ml_fx[i] + x0, ML_FY + y0, ml_fx[i] + x1, ML_FY + y1);
        }
    }
    if (ml_a.caps != ml_b.caps) {
        ML_PACE(12);
        ml_paint(&ml_b, 12, 108, 308, 124);
    }
    for (uint32_t k = 0; k < ml_a.n; k++) {
        ml_paint(&ml_b, ml_a.chip[k].x, ml_a.chip[k].y, ml_a.chip[k].x + 2, ml_a.chip[k].y + 2);
    }
    for (uint32_t k = 0; k < ml_b.n; k++) {
        ml_paint(&ml_b, ml_b.chip[k].x, ml_b.chip[k].y, ml_b.chip[k].x + 2, ml_b.chip[k].y + 2);
    }
    ml.ms = ms;
    if (ends) { // at rest: into the picture; the display shows it already
        ml.moves &= (uint8_t)~ends;
        for (uint32_t i = 0; i < 4u; i++) {
            if (ends >> i & 1u) {
                ml_rest(ml_fx[i], ML_FY, ml_fx[i] + ML_FW, ML_FY + ML_FH);
            }
        }
        if (ends & 16u) {
            ml_rest(12, 108, 308, 124);
        }
    }
}

// The clock's part of th_draw.
ML_CODE static void ml_draw(const struct th_state *s, int all) {
    uint8_t  metal = th_img == ml_img[0] ? 1u : 2u, apart = ML_ASIDE() || ml_apart, fig[4] = {ML_DASH, ML_DASH, ML_DASH, ML_DASH};
    uint8_t  caps = s->leds >> 1 & 1u, broken = 0, low = s->battery && s->battery <= 15u && !s->charge, was = 0;
    uint8_t  link = low ? 4u : s->conn == 5u ? 2u : s->conn == 4u ? 3u : s->conn >= 1u && s->conn <= 3u ? 1u : 0u;
    uint32_t has = (uint32_t)(s->valid >> 24), dated = s->year && s->month >= 1u && s->month <= 12u; // slots 24 on: temperature, 29 the weather, 30 notifications
    uint8_t  wx = has >> 5 & 1u && s->val[29] >= 1 && s->val[29] <= 12 ? (uint8_t)s->val[29] : 0u, day = dated ? s->day : 0u, month = dated ? s->month : 0u, wday = dated ? s->weekday % 7u : 0u;
    int16_t  temp = has & 1u ? s->val[24] : 0;
    uint16_t count = has >> 6 & 1u && s->val[30] > 0 ? (uint16_t)s->val[30] : 0u;
    if (s->sod >= 0) {
        uint32_t m = (uint32_t)s->sod / 60u % 1440u;
        fig[0] = (uint8_t)(m / 600u), fig[1] = (uint8_t)(m / 60u % 10u), fig[2] = (uint8_t)(m % 60u / 10u), fig[3] = (uint8_t)(m % 10u);
    }
    if (!all && !apart && ml_on == metal) {
        ml_step(s->ms); // what is over is at rest before something new begins
    }
    // More of them than when it last looked: beats, also after a banner that covered the page. The first number of all is only noted.
    int more = !apart && (has >> 6 & 1u) && ml.met && count > ml.seen;
    if (!apart && (has >> 6 & 1u) && !more && !(ml.moves & 32u && count == ml.seen)) {
        ml.seen = count;
        ml.met  = 1;
    }
    if (all || ml_on != metal || (apart && ml.moves)) {
        ml_on    = metal;
        ml.moves = 0;
        for (uint32_t i = 0; i < 4u; i++) {
            ml.fig[i] = fig[i];
        }
        ml.caps = caps, ml.link = link, ml.wx = wx, ml.day = day, ml.month = month, ml.wday = wday, ml.temp = temp, ml.has_temp = has & 1u;
        ml.count = more ? ml.seen : count;
        ml.ms    = s->ms;
        ml_rest(0, 0, TH_W, TH_H);
        ml_whole(s->ms);
    } else {
        for (uint32_t i = 4; i--;) { // the last figure first
            if (fig[i] == ml.fig[i]) {
                continue;
            }
            broken |= ml.moves >> i & 1u;
            ml.old[i] = ml.fig[i];
            ml.fig[i] = fig[i];
            ml.at[i]  = s->ms + ML_NEXT_MS * was++;
            ml.moves  = (uint8_t)(apart ? ml.moves & ~(1u << i) : ml.moves | 1u << i);
            ml_rest(ml_fx[i], ML_FY, ml_fx[i] + ML_FW, ML_FY + ML_FH);
            if (apart) {
                ml_repaint(ml_fx[i], ML_FY, ml_fx[i] + ML_FW, ML_FY + ML_FH);
            }
        }
        if (caps != ml.caps) {
            uint32_t len = ml.caps ? ML_CAPS_ON_MS : ML_CAPS_OFF_MS, gone = ml.moves & 16u ? s->ms - ml.caps_at : len;
            ml.caps    = caps;
            ml.caps_at = gone < len ? s->ms - (len - gone) * (caps ? ML_CAPS_ON_MS : ML_CAPS_OFF_MS) / len : s->ms; // turned back half way: from there
            ml.moves   = (uint8_t)(apart ? ml.moves & ~16u : ml.moves | 16u);
            ml_repaint(12, 108, 308, 124);
        }
        if (link != ml.link) {
            ml.link = link;
            ml_repaint(268, 74, 306, 108);
        }
        if (day != ml.day || month != ml.month || wday != ml.wday) {
            ml.day = day, ml.month = month, ml.wday = wday;
            ml_repaint(12, 126, 200, 160);
        }
        if (wx != ml.wx || temp != ml.temp || (has & 1u) != ml.has_temp) {
            ml.wx = wx, ml.temp = temp, ml.has_temp = has & 1u;
            ml_repaint(200, 124, 310, 160);
        }
        if (!more && count != ml.count && !(ml.moves & 32u && count == ml.seen)) { // fewer, or without beats
            ml.count = count;
            ml_repaint(ML_CX - 26, ML_CY - 26, ML_CX + 26, ML_CY + 26);
        }
    }
    if (broken) { // it changes again before it was done: chips and glow of the first cut may be anywhere
        ml_whole(ml.ms);
    }
    if (more) {
        if (ml.moves & 32u && s->ms - ml.pulse_at < ML_PULSE_MS) { // still beating: it goes on where it is, with the new number; at most one round more
            ml.count = ml.seen = count;
            ml_repaint(ML_CX - 26, ML_CY - 26, ML_CX + 26, ML_CY + 26);
        } else {
            ml.seen     = count;
            ml.pulse_at = s->ms;
            ml.moves |= 32u;
        }
    }
    if (!ml.moves) {
        ml.ms = s->ms;
    }
}
