// SPDX-License-Identifier: GPL-3.0-or-later
// Live 3D objects in front of a film (format OZS1, docs/screen-scenes.md): up to eight models, each with a place, a size, a turn and movements of its own.
// Part of film.h; the renderer is ../live3d/r3d.h. pc-app/openzoom_app/scene.py writes the format.
//
//   0  "OZS1", size, u8 objects, u8 movements of the camera, u16 all movements, i16 line and i16 row where the middle of the scene is, u16 zoom (R3_FOC),
//      u16 turn and u16 tilt of the camera, u16 0, u32 where the objects are, u32 where the movements are, u32 where the reflections are (R3_PIC), u32 0
//   an object, 24 bytes: u32 its model (OZM1), u8 which part of the reflections (0 all, 1 to 4 a quarter), u8 first movement, u8 how many, u8 0,
//      i16 x, y, z in 1/16 unit, u16 size (256: as the model), u16 turn, tilt, roll (1/65536), u16 0
//   a movement, 12 bytes: u8 what (SW_*), u8 kind (SK_*), i16 how much, u16 speed, u16 phase, u8 trigger (PT_*), u8 0, u16 for which of its values
//
// The panel is refreshed from the right to the left and a line of the renderer is a line of the panel, so everything here is as in a mirror: the PC turns
// the models and the numbers round when it writes the file, which costs nothing here.
// Where an object is depends only on the time, in steps of 1/60 s (fm.t), and on when its triggers changed. So it moves evenly at any speed of the display.
#pragma once
#define R3_MAXV 152u // as many as there is RAM for. Python: scene.CORNERS
#ifdef SC_HW
#include SC_HW // where its parts go, and the assembly
#else
#include "../live3d/r3d.h"
#endif
#ifndef R3_CONST
#define R3_CONST
#endif
#include "../live3d/r3d_model.h"
#include "../live3d/r3d_camera.h"
#ifndef SC_CODE
#define SC_CODE PA_CODE
#endif
#ifndef SC_PIC
#define SC_PIC
#endif
#ifndef SC_NEED // the renderer's code and memory are there
#define SC_NEED() 0
#endif
#define SC_MAGIC 0x31535A4FUL // "OZS1"
#define SC_MOVES 96u
enum { SW_X, SW_Y, SW_Z, SW_SIZE, SW_TURN, SW_TILT, SW_ROLL, SW_N }; // of the camera: SW_SIZE the zoom, SW_TURN, SW_TILT
enum {
    SK_SWING, // how much * sine(phase + speed / 16 a step)
    SK_RUN,   // how much / 16 a step, on and on
    SK_KICK,  // when its trigger comes to one of its values: how much * sine(speed a step), dying away over `phase` steps
    SK_EASE,  // how much while its trigger has one of its values; there in `phase` steps, with speed 1 a little too far first
    SK_HAND,  // a hand of a clock: speed 0 seconds, 1 minutes, 2 hours; how much: 1, or -1 the other way round
    SK_N
};

static struct {
    const uint8_t *b;                // the scene whose reflections are here
    uint32_t       since[PA_TAGS], sod_at;
    int32_t        sod;
    uint16_t       from[R3_MAXO], to[R3_MAXO]; // the lines each object was on
    uint8_t        was[PA_TAGS], is[PA_TAGS];
    uint8_t        count;
} sc;
static uint16_t sc_sheet[R3_PIC] SC_PIC;
static uint8_t sc_first FM_BSS; // nothing is known yet
struct sc_scene { // of one picture, on the stack of fm_show
    struct r3_object obj[R3_MAXO];
    struct r3_model  model[R3_MAXO];
};

SC_CODE static int sc_ok(const uint8_t *b, uint32_t size) {
    if (size < 40u || th_u32(b) != SC_MAGIC || th_u32(b + 4) > size) {
        return 0;
    }
    uint32_t all = th_u32(b + 4), n = b[8], moves = th_u16(b + 10), ob = th_u32(b + 24), mv = th_u32(b + 28), pic = th_u32(b + 32), corners = 0, faces = 0;
    if (all < 40u || !n || n > R3_MAXO || moves > SC_MOVES || b[9] > moves || ((all | ob | mv | pic) & 3u) || ob > all || (all - ob) / 24u < n || mv > all || (all - mv) / 12u < moves ||
        pic > all || all - pic < R3_PIC * 2u || th_u16(b + 16) < 100u || th_u16(b + 16) > 500u) {
        return 0;
    }
    for (uint32_t i = 0; i < moves; i++) {
        const uint8_t *m = b + mv + 12u * i;
        if (m[0] >= SW_N || m[1] >= SK_N || m[8] >= PA_TAGS || (m[1] == SK_HAND && th_u16(m + 4) > 2u) || ((m[1] == SK_KICK || m[1] == SK_EASE) && (!th_u16(m + 6) || th_u16(m + 6) > 1800u))) {
            return 0;
        }
    }
    for (uint32_t i = 0; i < n; i++) {
        const uint8_t  *o = b + ob + 24u * i;
        uint32_t        at = th_u32(o);
        struct r3_model m;
        const uint16_t *own;
        if (o[4] > 4u || o[5] > moves || o[6] > moves - o[5] || th_u16(o + 14) > 256u || (at & 3u) || at > all || !r3_open(&m, &own, b + at, all - at)) {
            return 0;
        }
        corners += m.corners;
        faces += (m.faces + 15u) & ~15u;
    }
    return corners <= R3_MAXV && faces <= R3_MAXT;
}

SC_CODE static const uint8_t *sc_of(uint8_t page) { // the scene of a page, or 0
    for (uint8_t i = th_page_at[page]; i < th_page_at[page + 1u] - 1u; i++) {
        const uint8_t *w = th_widget_at(i);
        if (w[0] == TW_SCENE) {
            return th_img + th_u32(w + 4);
        }
    }
    return 0;
}

// What has happened up to step t. Before every fm_show.
SC_CODE static void sc_step(const struct th_state *s, uint8_t page, uint32_t t) {
    const uint8_t *b = sc_of(page);
    if (!b || !SC_NEED()) {
        return;
    }
    if (sc.b != b) {
        fm_bytes(sc_sheet, b + th_u32(b + 32), sizeof sc_sheet);
        sc.b     = b;
        sc_first = 1;
    }
    uint8_t c = (s->valid >> 30 & 1u) ? (uint8_t)s->val[30] : 0u;
    for (uint32_t i = 0; i < PA_TAGS; i++) {
        uint8_t v = pa_value(s, i, 0);
        if (sc_first) {
            sc.was[i] = sc.is[i] = v;
            sc.since[i] = t - 100000u;
        } else if (i == PT_NEWS ? c > sc.count : v != sc.is[i]) {
            sc.was[i]   = sc.is[i];
            sc.is[i]    = v;
            sc.since[i] = t;
        }
    }
    sc.count = c;
    if (sc_first || sc.sod != s->sod) {
        sc.sod    = s->sod;
        sc.sod_at = sc_first ? t - 100000u : t;
    }
    if (sc_first) {
        for (uint32_t i = 0; i < R3_MAXO; i++) {
            sc.from[i] = sc.to[i] = 0;
        }
        r3.dropped = 0;
    }
    sc_first = 0;
}

SC_CODE static int32_t sc_way(uint32_t d, uint32_t all, int over) { // 0 to 256 in `all` steps, gently, or a little too far first
    if (d >= all) {
        return 256;
    }
    int32_t x = (int32_t)(d * 256u / all), y = x - 256;
    return over ? 256 + ((y * y >> 8) * (563 * y / 256 + 307) >> 8) : (x * x >> 8) * (768 - 2 * x) >> 8;
}

SC_CODE static void sc_moves(const uint8_t *b, uint32_t first, uint32_t n, uint32_t t, int32_t *v) {
    for (const uint8_t *m = b + th_u32(b + 28) + 12u * first, *end = m + 12u * n; m < end; m += 12) {
        int32_t  much = (int16_t)th_u16(m + 2), w = 0;
        uint32_t speed = th_u16(m + 4), phase = th_u16(m + 6), tag = m[8], mask = th_u16(m + 10), d = t - sc.since[tag];
        switch (m[1]) {
            case SK_SWING:
                w = much * r3_sin(phase + (t * speed >> 4)) >> 14;
                break;
            case SK_RUN:
                w = (int32_t)(t * (uint32_t)much) >> 4;
                break;
            case SK_KICK:
                if (d < phase && (tag == PT_NEWS || (mask >> sc.is[tag] & 1u))) {
                    int32_t left = (int32_t)((phase - d) * 128u / phase); // squared: it dies away fast, then slowly
                    w            = (much * r3_sin(d * speed) >> 14) * (left * left) >> 14;
                }
                break;
            case SK_EASE: {
                int32_t a = (int32_t)(mask >> sc.was[tag] & 1u), z = (int32_t)(mask >> sc.is[tag] & 1u);
                w = much * (a * 256 + (z - a) * sc_way(d, phase, speed & 1u)) >> 8;
                break;
            }
            default:
                if (sc.sod >= 0) { // 1/256 s; each second it swings into its place
                    uint32_t at = ((uint32_t)sc.sod + 43199u) % 43200u * 256u + (uint32_t)sc_way(t - sc.sod_at, 14u, 1);
                    at          = speed == 0 ? at % 15360u * 64u / 15u : speed == 1u ? at % 921600u * 16u / 225u : at % 11059200u * 4u / 675u;
                    w           = much < 0 ? -(int32_t)at : (int32_t)at;
                }
        }
        v[m[0]] += w;
    }
}

SC_CODE static int16_t sc_short(int32_t v) {
    return (int16_t)(v > 32000 ? 32000 : v < -32000 ? -32000 : v);
}

// Gets the scene at step t ready for its lines, and marks the strips where something is or was. -> how many objects there are
SC_CODE __attribute__((noinline)) static uint32_t sc_ready(struct sc_scene *q, uint8_t page, uint32_t t) {
    const uint8_t *b = sc_of(page);
    int32_t        v[SW_N] = {0};
    int16_t        cam[9];
    uint32_t       n = 0;
    uint8_t        which[R3_MAXO];
    if (!b || sc.b != b) {
        return 0;
    }
    sc_moves(b, 0, b[9], t, v);
    int32_t foc = th_u16(b + 16) * (256 + v[SW_SIZE]) >> 8;
    r3.foc      = foc < 100 ? 100 : foc > 500 ? 500 : foc;
    r3_look((uint32_t)(th_u16(b + 18) + v[SW_TURN]), (uint32_t)(th_u16(b + 20) + v[SW_TILT]), cam);
    for (uint32_t i = 0; i < b[8]; i++) {
        const uint8_t *o = b + th_u32(b + 24) + 24u * i, *at = b + th_u32(o);
        for (uint32_t k = 0; k < SW_N; k++) {
            v[k] = 0;
        }
        sc_moves(b, o[5], o[6], t, v);
        int32_t size = th_u16(o + 14) + v[SW_SIZE];
        fm_mark(sc.from[i], sc.to[i]);
        sc.from[i] = sc.to[i] = 0;
        if (size < 8) {
            continue; // not there
        }
        const struct r3_head *h = (const struct r3_head *)(const void *)at; // r3_open has checked it when the theme came
        struct r3_model      *m = &q->model[n];
        m->corner  = (const struct r3_corner *)(const void *)(at + h->corner);
        m->face    = (const struct r3_face *)(const void *)(at + h->face);
        m->normal  = h->normal ? (const uint32_t *)(const void *)(at + h->normal) : 0;
        m->corners = h->corners;
        m->faces   = h->faces;
        m->convex  = h->flags & 1u;
        m->painted = h->flags >> 1 & 1u;
        struct r3_pose p = {sc_short((int16_t)th_u16(o + 8) + v[SW_X]), sc_short((int16_t)th_u16(o + 10) + v[SW_Y]), sc_short((int16_t)th_u16(o + 12) + v[SW_Z]),
                            (uint16_t)(th_u16(o + 16) + v[SW_TURN]), (uint16_t)(th_u16(o + 18) + v[SW_TILT]), (uint16_t)(th_u16(o + 20) + v[SW_ROLL]), (uint16_t)(size > 256 ? 256 : size)};
        r3_put(&q->obj[n], cam, &p);
        q->obj[n].model = m;
        q->obj[n].pic   = sc_sheet;
        q->obj[n].part  = o[4];
        which[n++]      = (uint8_t)i;
    }
    if (!n) {
        return 0;
    }
    r3_corners(q->obj, n, (int16_t)th_u16(b + 14) * 16, (int16_t)th_u16(b + 12) * 16);
    for (uint32_t i = 0; i < n; i++) {
        const struct r3_object *o = &q->obj[i];
        if (o->first == R3_NONE) {
            continue;
        }
        int32_t lo = 32767, hi = -32768;
        for (uint32_t k = o->first; k < o->first + (uint32_t)o->model->corners; k++) {
            int32_t y = R3_Y(R3_XY(k));
            lo        = y < lo ? y : lo;
            hi        = y > hi ? y : hi;
        }
        lo = lo >> 4, hi = (hi >> 4) + 1;
        lo = lo < 0 ? 0 : lo, hi = hi > (int32_t)R3_LINES ? (int32_t)R3_LINES : hi;
        if (lo < hi) {
            sc.from[which[i]] = (uint16_t)lo;
            sc.to[which[i]]   = (uint16_t)hi;
            fm_mark((uint32_t)lo, (uint32_t)hi);
        }
    }
    r3_faces();
    return n;
}

SC_CODE __attribute__((noinline)) static void sc_skip(uint32_t s) { // strip s is not drawn: nothing lies there, but the last faces above it may end on its first line
    for (uint32_t y = 4u * s; y < 4u * s + 4u; y++) {
        if (r3.head[y] != R3_NONE) {
            R3_EVENTS(y);
        }
    }
}
R3_FAST __attribute__((noinline)) static void sc_lay(uint32_t s, uint32_t *strip) { // what of it lies in strip s; every strip is drawn or skipped, from the first to the last
    for (uint32_t y = 4u * s; y < 4u * s + 4u; y++, strip += FM_ROW / 2u) {
        if (y >= r3.y0 && y < r3.y1) {
            r3_line(y, (uint16_t *)(void *)strip, (int32_t)FM_ROW);
        }
    }
}
