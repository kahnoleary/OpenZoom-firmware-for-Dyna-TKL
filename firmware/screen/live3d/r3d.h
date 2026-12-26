// SPDX-License-Identifier: GPL-3.0-or-later
// Live 3D for the screen (docs/screen-3d-architecture.md): a scene of several objects, each with its own model, place, turn, size and reflection. The corners
// carry a position in that reflection picture. The objects share the lists below and one order of depth, so one may stand in front of, behind or inside another.
// The same file runs on the module and on the PC (host/). Integers only, no heap, no hardware access.
//
// It draws line by line. A line of the renderer is a line of the panel (a column of our picture), so finished lines can go straight to the display in the
// order it refreshes. "x" is the place in the line, "y" the number of the line.
//   r3_corners   turns and projects the corners of all objects: place in 1/16 pixel, place in the reflection picture in 1/2048 texel (5 bits + 11 bits)
//   r3_faces     drops the faces that look away, sorts the others from far to near, all objects together, files each under its first line
//   r3_line      one line: starts the triangles that begin there, then one span for each active triangle, far ones first
// Every pixel belongs to exactly one of two neighbours: both work out the same edge from the same two corners in the same direction, and a pixel is inside if
// its middle is. Along a span only u and v change, by steps that are the same all over a triangle, so both sit in one 32-bit number: u in the upper half,
// v in the lower; what v borrows is right again as soon as v itself is in range.
//
// Bounds (host/check.c runs them): |corner| <= 80 units, so an object is at most 160 pixels wide = 2,560 sixteenths; products of two differences stay below
// 2^24; u and v differ by less than 2^16 inside a triangle, so the sums for the gradients stay below 2^30.
#pragma once
#include <stdint.h>

#ifndef R3_FAST
#define R3_FAST
#endif
#ifndef R3_ONCE // runs once a picture: may stay in the flash
#define R3_ONCE R3_FAST
#endif
#ifndef R3_SORT // sorts the faces, once a picture, in loops
#define R3_SORT R3_FAST
#endif
#ifndef R3_CUT // draws a line of which something is cut off, when r3_walk does the others: rare, may stay in the flash
#define R3_CUT R3_FAST
#endif
#ifndef R3_DATA
#define R3_DATA
#endif
#ifndef R3_T // times one part of the work
#define R3_T(k)
#endif
enum { R3_P_CORNER, R3_P_FACE, R3_P_START, R3_P_LINE, R3_P_N };

// How much a scene may have. An object: up to 128 corners and 127 faces. Bytes of RAM: 8 for a corner, 57 for a face on the line, 4 for a face seen.
#ifndef R3_MAXV
#define R3_MAXV 160u // corners of all objects together
#endif
#define R3_MAXF 127u // faces of one model
#ifndef R3_MAXT
#define R3_MAXT 208u // faces of all objects together, each object's rounded up to 16
#endif
#ifndef R3_MAXS
#define R3_MAXS 128u // seen at once; a multiple of 32, at most 128
#endif
#ifndef R3_MAXA
#define R3_MAXA 34u // crossing one line, at most 42
#endif
#ifndef R3_MAXO
#define R3_MAXO 8u // objects
#endif
#ifndef R3_LINES
#define R3_LINES 320u // of the panel; a multiple of 4, at most 510
#endif
#define R3_NONE 0xFFu // more than R3_MAXS + R3_MAXA
#define R3_MARGIN 3 // pixels that an outline may reach beyond a corner
#define R3_FOC 330 // the usual zoom, as host/design_preview.c: pixels for one unit at the distance of one unit. 100 to 500 (r3.foc)
#define R3_ZC 360 // from the eye to the middle of the scene, in units
#define R3_NEAR 200 // an object whose middle comes nearer to the eye than this is left out, and one that is more than 3/4 of its distance off to a side:
                    // the numbers in r3_corners would not fit in 32 bits, and it is out of the picture unless it is very large

// How much the place in the scene moves the reflection: 53.1 * 16384, where 53.1 / 16384 is about 1 / (2 * 360) + 1 / (2 * 260). Chosen by the distance to the
// ideal picture (host/check.c), which is a little smaller for the ring, the crystal and the scene than with 54.
#define R3_NEARBY 870000

// A corner in two words, in the flash: x and y in 1/16 unit (12 bits each), nx (8 bits); z, ny, nz the same way. The normal has the length 127.
struct r3_corner {
    uint32_t a, b;
};
#define R3_CORNER(x, y, z, nx, ny, nz) \
    { ((uint32_t)(x) & 0xFFFu) | ((uint32_t)(y) & 0xFFFu) << 12 | (uint32_t)(nx) << 24, ((uint32_t)(z) & 0xFFFu) | ((uint32_t)(ny) & 0xFFu) << 12 | (uint32_t)(nz) << 24 }
#define R3_BITS(w, at, n) ((int32_t)((uint32_t)(w) << (32 - (n) - (at))) >> (32 - (n))) // n bits with their sign: one instruction

// Three or four corners. Two words, so that two loads bring everything (the RAM has one port, docs/screen-3d-results.md). A face is the halves a b c (number
// 2 f) and a c d (2 f + 1); the picture is laid over both by the two diagonals. With three corners c and d are the same.
struct r3_face {
    uint8_t c[4];    // clockwise as seen from outside, with y down
    uint8_t next[4]; // the half behind the edge from c[i] to c[i + 1]; R3_NONE: none
} __attribute__((aligned(4)));
struct r3_model {
    const struct r3_corner *corner;
    const struct r3_face   *face;
    const uint32_t         *normal; // one for each face, nx, ny, nz from the lowest byte: flat faces, whose corners then serve all of them. 0: in the corners
    uint16_t                corners, faces;
    uint8_t                 convex; // cannot cover itself (the converter's finding; the renderer does not need it)
    uint8_t                 painted; // its corners carry places in the picture (nx: column, ny: row, 1/8 texel) instead of normals
};

struct r3_object { // one thing in the scene
    const struct r3_model *model;
    const uint16_t        *pic;     // its reflection, R3_PIC entries, or a sheet of four small ones, or the upper half of one (R3_PIC_HALF)
    int16_t                turn[9]; // 1/16384, lines of the matrix = picture x to the right, y up, z away from the viewer
    int16_t                x, y, z; // its middle from the scene's, 1/16 unit, the same directions
    uint16_t               size;    // 256: as the model
    uint8_t                part;    // of the picture: 0 all of it, 1 to 4 a quarter of 16 x 16 texels: upper left, upper right, lower left, lower right
    uint8_t                first, seen; // the renderer's: where its corners and its faces' bits begin; first R3_NONE: left out
};

struct r3_point {
    uint32_t xy; // R3_X, R3_Y
    uint32_t uv; // below R3_KNOWN: not worked out yet; the byte is its depth then, from the object's middle, in units
};
#define R3_KNOWN 256u // a place is half a texel or more from the rim, so its number is larger
struct r3_act { // a triangle that crosses the line, 56 bytes. The order is r3_walk's
    uint32_t next;      // the next nearer one on this line (R3_ACT_IN), 0: none. Of a free one: the number of the next free one
    int32_t  dxl, dxr;  // from line to line
    uint32_t uvy;       // bit 0: it has an outline now
    int32_t  xl, xr;    // edges, 1/65536 pixel, half a pixel added already
    uint32_t uv;        // at x = 0 of this line
    uint32_t uvx;       // from pixel to pixel; bit 0: R3_FOUR
    uint32_t step;      // the same for four pixels or for two, short (R3_SHORT_STEP)
    uint32_t pic;       // the reflection (R3_PIC_IN)
    uint32_t rl, rr;    // the outline's ramp at the left and the right edge (r3_ramp), 0: none
    uint32_t what;      // the lines where the right and the left edge end (9 bits each), the numbers of the two edges << 18 and << 20, its object << 22, its rank << 25
    uint32_t round;     // its corners in its object, the uppermost first; + 128: the edge from this one to the next is an outline
};
_Static_assert(sizeof(struct r3_act) == 56u, "r3d_start.h");
_Static_assert(R3_MAXO <= 8u && R3_MAXS == 128u, "three bits in `what`; r3d_start.h");

#ifndef R3_FOUR // 1 or more; steps below this, in 1/2048 texel a pixel: every fourth pixel is worked out, otherwise every second one
#define R3_FOUR 1024
#endif
#define R3_SHORT_UV(uv) (((uv) << 16) + ((uv) >> 22))
#define R3_SHORT_STEP(s) (((s) << 16) + (uint32_t)((int32_t)((s) + 0x200000u) >> 22)) // rounded, with its sign

typedef uint32_t __attribute__((may_alias)) r3_word;
#define R3_XY(i) (*(const r3_word *)(const void *)(r3.pt + (i))) // 65536 y + x, so that the difference of two is right in both parts, also left of the picture
#define R3_X(w) ((int32_t)(int16_t)(w))
#define R3_Y(w) ((int32_t)((w) + 0x8000u) >> 16)
#define R3_C(w, i) ((w) >> 8 * (i) & 255u)
#if UINTPTR_MAX > 0xFFFFFFFFu // a PC, where an address does not fit: the object's number instead
#define R3_PIC_IN(o) ((uint32_t)((o) - r3.obj))
#define R3_PIC_OF(v) (r3.obj[v].pic)
#define R3_ACT_IN(t) ((uint32_t)((t) - r3.act) + 1u)
#define R3_ACT_OF(v) (r3.act + (v) - 1u)
#else
#define R3_PIC_IN(o) ((uint32_t)(o)->pic)
#define R3_PIC_OF(v) ((const uint16_t *)(v))
#define R3_ACT_IN(t) ((uint32_t)(t))
#define R3_ACT_OF(v) ((struct r3_act *)(v))
#endif

static struct {
    struct r3_point   pt[R3_MAXV];
    struct r3_act     act[R3_MAXA];
    struct r3_object *obj;
    uint32_t          objects;
    int32_t           cx, cy, foc, inv;   // the scene's middle; the zoom, 0: the usual one; and for r3_reflect
    int32_t           room;               // a line needs so much, in 1/16 pixel, for nothing to be cut off; more than any has if something lies before its start
    int32_t           near, far;          // the scene lies between these, in units
    uint32_t          list;               // the triangles that cross the line, the farthest first (R3_ACT_IN)
    uint32_t          on[R3_MAXS / 32u];  // r3_events_asm's: a bit for the rank of each of them, bit 31 of the first word is the farthest; its slot is in `next` then
    uint32_t          seen[R3_MAXT / 16u]; // a bit for each half of a face
    uint16_t          face_of[R3_MAXS];   // its number in the model; + 128: only its first half, + 256: only its second one; its object << 9
    uint8_t           head[R3_LINES], next[R3_MAXS + R3_MAXA]; // what happens on a line: a face begins (its rank) or a slot's edge ends (R3_MAXS + slot)
    uint8_t           spare, faces;       // the first free slot, R3_NONE: none; faces seen
    uint16_t          y0, y1;             // the lines there is something on
    uint8_t           dropped;            // objects and faces there was no room for
    uint8_t           first[R3_MAXO];     // where each object's corners begin
} r3 R3_DATA __attribute__((aligned(4)));

// (cx, cy): the scene's middle in 1/16 pixel, in the line and as a line. A line of the panel runs down our picture, so x is our y, turned round.
// Only where each corner lies; what it reflects is worked out when the first face with it begins (r3_reflect), so the hidden ones cost nothing more.
R3_ONCE static void r3_corners(struct r3_object *obj, uint32_t objects, int32_t cx, int32_t cy) {
    struct r3_point *p     = r3.pt;
    uint32_t         first = 0, seen = 0;
    int32_t          x0 = 32767, x1 = -32768, near = 32767, far = -32768;
    r3.obj = obj, r3.objects = objects > R3_MAXO ? R3_MAXO : objects;
    r3.cx = cx, r3.cy = cy;
    r3.foc      = r3.foc ? r3.foc : R3_FOC;
    r3.inv      = (65536 + r3.foc / 2) / r3.foc * R3_NEARBY;
    int32_t foc = (int32_t)((uint32_t)(r3.foc * 16) << 18);
    for (struct r3_object *o = obj; o < obj + r3.objects; o++) {
        const struct r3_corner *c = o->model->corner, *end = c + o->model->corners;
        const int16_t          *m = o->turn;
        int32_t                 k[9], ox = o->x * 16, oy = o->y * 16, oz = (o->z + R3_ZC * 16) * 16, z0 = 127, z1 = -128;
        o->first = R3_NONE;
        int32_t aside = (o->x < 0 ? -o->x : o->x) > (o->y < 0 ? -o->y : o->y) ? o->x : o->y;
        if ((aside < 0 ? -aside : aside) * 64 > oz * 3) {
            continue;
        }
        if (first + o->model->corners > R3_MAXV || seen + (o->model->faces + 15u) / 16u > R3_MAXT / 16u || oz < R3_NEAR * 256) {
            r3.dropped++;
            continue;
        }
        o->first = (uint8_t)first, o->seen = (uint8_t)seen;
        r3.first[o - obj] = (uint8_t)first;
        for (uint32_t i = 0; i < 9u; i++) {
            k[i] = (m[i] * o->size + 128) >> 8;
        }
        first += o->model->corners, seen += (o->model->faces + 15u) / 16u;
        for (; c < end; c++, p++) {
            uint32_t a = c->a, b = c->b;
            int32_t  px = R3_BITS(a, 0, 12), py = R3_BITS(a, 12, 12), pz = R3_BITS(b, 0, 12);
            int32_t  X = (k[0] * px + k[1] * py + k[2] * pz) >> 10, Y = (k[3] * px + k[4] * py + k[5] * pz) >> 10, Z = (k[6] * px + k[7] * py + k[8] * pz) >> 10; // 1/256 unit
            int32_t  r = foc / (Z + oz); // one division for both; 15,000 or so: a tenth of 1/16 pixel at the rim
            Z >>= 8;
            z0 = Z < z0 ? Z : z0;
            z1 = Z > z1 ? Z : z1;
            int32_t x = cx - (((Y + oy) * r + (1 << 17)) >> 18);
            x0 = x < x0 ? x : x0;
            x1 = x > x1 ? x : x1;
            p->xy = ((uint32_t)(cy + (((X + ox) * r + (1 << 17)) >> 18)) << 16) + (uint32_t)x;
            p->uv = (uint8_t)Z;
        }
        z0 += o->z >> 4, z1 += o->z >> 4;
        near = z0 < near ? z0 : near;
        far  = z1 > far ? z1 : far;
    }
    r3.near = near, r3.far = far;
    r3.room = x0 < R3_MARGIN * 16 ? 0x7FFFFFFF : x1 + R3_MARGIN * 16;
    R3_T(R3_P_CORNER);
}

// The place in the reflection picture for the object's corner i. Kept for the other faces there, unless each has its own direction: then n keeps that one,
// turned, for the face's other corners. n[2] is R3_NEW for the first.
#define R3_NEW 0x7FFFFFFF
R3_CUT static __attribute__((noinline, used)) uint32_t r3_reflect(const struct r3_object *o, uint32_t i, uint32_t face, int32_t *n) {
    const int16_t *m = o->turn;
    uint32_t       a = o->model->corner[i].a, b = o->model->corner[i].b, part = o->part;
    int32_t        px = R3_BITS(a, 24, 8), py = R3_BITS(b, 12, 8), pz = R3_BITS(b, 24, 8), u, v;
    if (o->model->normal) {
        a = o->model->normal[face];
        px = R3_BITS(a, 0, 8), py = R3_BITS(a, 8, 8), pz = R3_BITS(a, 16, 8);
    }
    int32_t        mu = 32768, mv = 32768, half = 32768 - 1024, less = 0; // the middle of its part of the picture, and as far as it may go: half a texel from the rim
    i += o->first;
    if (part) {
        less = 1, half = 16384 - 1024;
        mu   = part & 1u ? 16384 : 49152;
        mv   = part < 3u ? 16384 : 49152;
    }
    if (o->model->painted) {
        u = ((px & 255) - 128) << 8;
        v = ((py & 255) - 128) << 8;
    } else {
        int32_t nx, ny, nz, much; // 1/16384
        if (o->model->normal && n[2] != R3_NEW) {
            nx = n[0], ny = n[1], nz = n[2];
        } else {
            nx = (m[0] * px + m[1] * py + m[2] * pz) >> 7, ny = (m[3] * px + m[4] * py + m[5] * pz) >> 7;
            nz = (m[6] * px + m[7] * py + m[8] * pz) >> 7;
            n[0] = nx, n[1] = ny, n[2] = nz;
        }
        // Where the reflected ray comes from. The picture shows the room by the direction halfway between it and the eye, which is the normal if the eye is
        // far away and the room large. Neither is true, so the place in the scene moves it: by p / (2 cos) * (1 / 360 + 1 / 260).
        if (nz > 0) { // the corner itself faces away: outside the disc, not back into it
            int32_t f = 16384 + ((nz * nz) >> 14);
            much = f;
        } else {
            uint32_t w = R3_XY(i);
            int32_t  f = (int32_t)((uint32_t)r3.inv / (uint32_t)(nz > -4096 ? 4096 : -nz)); // 1/16384 for 1/256 unit, times 256 and the zoom
            int32_t  k = (f * ((int8_t)r3.pt[i].uv + (o->z >> 4) + R3_ZC)) >> 10; // the place in the scene again, from the picture
            int32_t  X = (((int32_t)w >> 16) - r3.cy) * k >> 10, Y = (r3.cx - R3_X(w)) * k >> 10;
            int32_t  g = 16384 - ((X * nx + Y * ny) >> 14);
            nx += X, ny += Y, much = g;
        }
        much = much * 7 >> 2; // the disc has a radius of 14 texels
        u    = nx * much >> 14;
        v    = -(ny * much) >> 14;
    }
    u >>= less, v >>= less;
    u = u < -half ? -half : u >= half ? half - 1 : u;
    v = v < -half ? -half : v >= half ? half - 1 : v;
    a = (uint32_t)(mv + v) << 16 | (uint32_t)(mu + u);
    if (!o->model->normal) {
        r3.pt[i].uv = a;
    }
    return a;
}

// What r3_faces looks for in one object. For each face seen: its number, how near it is, the line where it begins, its object.
struct r3_sift { // the order is r3_sift_asm's
    const r3_word *face, *pt;
    const int8_t  *z; // of the first corner; the next one 8 bytes on
    uint32_t      *seen, faces;
    int32_t        away, scale;
    r3_word       *todo;
    uint8_t       *count;
    uint32_t       tag;
    int32_t        lo, hi;
    r3_word       *end;
    uint32_t       dropped;
};
R3_CUT static __attribute__((unused)) void r3_sift(struct r3_sift *q) { // r3_sift_asm in r3d_start.h is this in assembly
    const r3_word *f = q->face, *pt = q->pt;
    const int8_t  *z = q->z;
    uint32_t       word = 0, i = 0;
    for (; i < q->faces; i++, f += 2) {
        uint32_t w = f[0], a = pt[2u * R3_C(w, 0)], b = pt[2u * R3_C(w, 1)], c = pt[2u * R3_C(w, 2)], d = pt[2u * R3_C(w, 3)];
        int32_t  ay = R3_Y(a), by = R3_Y(b), cy = R3_Y(c), dy = R3_Y(d), px = R3_X(c) - R3_X(a), py = cy - ay;
        int32_t  s0 = (R3_X(b) - R3_X(a)) * py - px * (by - ay), s1 = px * (dy - ay) - (R3_X(d) - R3_X(a)) * py; // the halves' areas
        uint32_t half = (s0 > 0 ? 2u : 0u) | (s1 > 0 ? 1u : 0u), rest = 0;
        word          = word << 2 | half;
        if (half == 3u) {
            px = R3_X(d) - R3_X(b), py = dy - by;
            if ((R3_X(a) - R3_X(b)) * py >= px * (ay - by) || (R3_X(c) - R3_X(b)) * py <= px * (cy - by)) { // a corner points inwards: one half after the other
                half = 2u, rest = 1u;
            }
        }
        for (; half; half = rest, rest = 0) {
            int32_t t = ay < cy ? ay : cy, e = ay > cy ? ay : cy;
            if (half & 2u) {
                t = by < t ? by : t, e = by > e ? by : e;
            }
            if (half & 1u) {
                t = dy < t ? dy : t, e = dy > e ? dy : e;
            }
            t = (t + 7) >> 4; // the first line whose middle is inside
            e = (e + 7) >> 4;
            t = t < 0 ? 0 : t;
            e = e > (int32_t)R3_LINES ? (int32_t)R3_LINES : e;
            if (t >= e) {
                continue;
            }
            if (q->todo == q->end) {
                q->dropped++;
                continue;
            }
            q->lo      = t < q->lo ? t : q->lo;
            q->hi      = e > q->hi ? e : q->hi;
            uint32_t k = (uint32_t)((q->away - z[8u * R3_C(w, 0)] - z[8u * R3_C(w, 1)] - z[8u * R3_C(w, 2)] - z[8u * R3_C(w, 3)]) * q->scale) >> 14; // far: small
            q->count[k]++;
            *q->todo++ = i | (half == 3u ? 0u : half == 1u ? 256u : R3_C(w, 2) != R3_C(w, 3) ? 128u : 0u) | (uint32_t)t << 9 | k << 18 | q->tag;
        }
        if ((i & 15u) == 15u) {
            *q->seen++ = word;
        }
    }
    if (i & 15u) {
        *q->seen = word << (32u - 2u * (i & 15u));
    }
}
#ifndef R3_SIFT
#define R3_SIFT(q) r3_sift(q)
#endif

// Each face gets its rank, the farthest 0, and is filed under the line where it begins.
R3_SORT static __attribute__((noinline)) void r3_rank(const r3_word *todo, uint8_t *count, uint32_t n) {
    for (uint32_t k = 0, sum = 0; sum < n; k++) {
        while (!(k & 3u) && !*(const r3_word *)(const void *)(count + k)) { // most steps of depth are empty: four at a time
            k += 4u;
        }
        uint32_t c = count[k];
        count[k]   = (uint8_t)sum;
        sum += c;
    }
    for (uint32_t i = 0; i < n; i++) {
        uint32_t w = todo[i], rank = count[w >> 18 & 255u]++, t = w >> 9 & 511u;
        r3.face_of[rank] = (uint16_t)((w & 511u) | w >> 26 << 9);
        r3.next[rank]    = r3.head[t];
        r3.head[t]       = (uint8_t)rank;
    }
}

R3_ONCE static void r3_faces(void) {
    r3_word *todo = (r3_word *)(void *)r3.act, *count = todo + R3_MAXS; // in the memory of the triangles, which is free until the lines are drawn
    _Static_assert(R3_MAXS * 4u + 256u <= sizeof r3.act, "todo and count");
    // 256 steps from the farthest corner to the nearest
    struct r3_sift q;
    q.scale = (255 << 14) / ((r3.far - r3.near) * 4 + 1);
    q.todo = todo, q.end = count, q.count = (uint8_t *)count;
    q.lo = R3_LINES, q.hi = 0, q.dropped = 0;
    for (uint32_t k = 0; k < 64u; k++) {
        count[k] = 0;
    }
    for (uint32_t k = 0; k < R3_LINES; k += 4u) {
        *(r3_word *)(void *)(r3.head + k) = 0xFFFFFFFFu; // R3_NONE
    }
    for (uint32_t ob = 0; ob < r3.objects; ob++) {
        const struct r3_object *o = r3.obj + ob;
        if (o->first == R3_NONE) {
            continue;
        }
        q.face  = (const r3_word *)(const void *)o->model->face;
        q.faces = o->model->faces;
        q.pt    = (const r3_word *)(const void *)(r3.pt + o->first);
        q.z     = (const int8_t *)&r3.pt[o->first].uv;
        q.seen  = r3.seen + o->seen;
        q.away  = r3.far * 4 - (o->z >> 4) * 4;
        q.tag   = ob << 26;
        if (q.faces) {
            R3_SIFT(&q);
        }
    }
    r3.dropped = (uint8_t)(r3.dropped + q.dropped);
    r3.faces   = (uint8_t)(q.todo - todo);
    r3_rank(todo, (uint8_t *)count, r3.faces);
    r3.y0 = (uint16_t)(q.lo > q.hi ? q.hi : q.lo);
    r3.y1 = (uint16_t)q.hi;
    for (uint32_t i = 0; i < R3_MAXA; i++) {
        r3.act[i].next = i + 1u < R3_MAXA ? i + 1u : R3_NONE;
    }
    for (uint32_t i = 0; i < R3_MAXS / 32u; i++) {
        r3.on[i] = 0;
    }
    r3.spare = 0;
    r3.list  = 0;
    R3_T(R3_P_FACE);
}

// An edge from the upper corner a to the lower one b (R3_XY): its place in the middle of line y and its step.
static inline int32_t r3_edge(uint32_t a, uint32_t b, int32_t y, int32_t *step) {
    int32_t h = R3_Y(b) - R3_Y(a), d = h > 0 ? (int32_t)((uint32_t)(R3_X(b) - R3_X(a)) << 16) / h : 0; // 1/65536 pixel a line
    *step = d;
    // From the corner to the middle of the line, in sixteenths of a line: never past the edge's end by more than one, so the product is a place on the screen.
    return (R3_X(a) << 12) + 0x8000 + (d >> 4) * (y * 16 + 8 - R3_Y(a));
}

// How an outline is softened at an edge that moves by d a line: half of a pixel is covered at the edge, more by a fixed step for each pixel further in; the
// ramp is as long as the edge is flat, 1 to 6 pixels. The step in 1/2^32 of a pixel (a little less than all of it, so that it fits), its lowest 19 bits hold half the length in 1/256 pixel instead.
static inline uint32_t r3_ramp(int32_t d) {
    uint32_t w = (uint32_t)(d < 0 ? ~d : d) >> 8;
    w = w < 256u ? 256u : w > 1536u ? 1536u : w;
    return 0x1FE000u / w << 19 | w >> 1;
}

#define R3_AT(c, i) (pt[2u * ((c) >> 8 * ((i) & 3u) & 127u)]) // the place of the corner i of a face
#define R3_LINE_OF(p) ((uint32_t)((R3_Y(p) + 7) >> 4)) // the first line whose middle is at or below this corner

// Where an edge ends the next one follows, on both sides; behind the lowest corner the face is over. Also finds a new face's first edges.
R3_CUT static __attribute__((noinline, unused)) void r3_turn(struct r3_act *t, uint32_t y) {
    uint32_t       what = t->what, c = t->round, er = what & 511u, el = what >> 9 & 511u, r = what >> 18 & 3u, l = what >> 20 & 3u;
    uint32_t       slot = (uint32_t)(t - r3.act), a, b;
    const r3_word *pt = (const r3_word *)(const void *)(r3.pt + r3.first[what >> 22 & 7u]);
    if (er <= y) {
        while (b = R3_AT(c, r + 1u), er = R3_LINE_OF(b), (int32_t)er <= (int32_t)y) {
            if (++r == l) {
                goto over;
            }
        }
        a     = R3_AT(c, r);
        t->xr = r3_edge(a, b, (int32_t)y, &t->dxr);
        t->rr = c >> 8 * r & 128u ? r3_ramp(t->dxr) : 0u;
        er    = er > 511u ? 511u : er;
    }
    if (el <= y) {
        while (b = R3_AT(c, l), el = R3_LINE_OF(b), (int32_t)el <= (int32_t)y) {
            if (--l == r) {
                goto over;
            }
        }
        a     = R3_AT(c, l + 1u);
        t->xl = r3_edge(a, b, (int32_t)y, &t->dxl);
        t->rl = c >> 8 * l & 128u ? r3_ramp(t->dxl) : 0u;
        el    = el > 511u ? 511u : el;
    }
    t->what = er | el << 9 | r << 18 | l << 20 | (what & 0xFFC00000u);
    t->uvy  = (t->uvy & ~1u) | (t->rl | t->rr ? 1u : 0u);
    er      = er < el ? er : el;
    if (er < R3_LINES) {
        r3.next[R3_MAXS + slot] = r3.head[er];
        r3.head[er]             = (uint8_t)(R3_MAXS + slot);
    }
    return;
over:
    for (uint32_t *p = &r3.list; *p; p = &R3_ACT_OF(*p)->next) {
        if (*p == R3_ACT_IN(t)) {
            *p = t->next;
            break;
        }
    }
    t->next  = r3.spare;
    r3.spare = (uint8_t)slot;
}

#define R3_PXY(i) (*(const r3_word *)(const void *)(pt + (i)))
#define R3_UNSEEN(i) ((i) == R3_NONE ? 1u : ~seen[(i) >> 5] << ((i) & 31u) >> 31)

R3_CUT static __attribute__((unused)) void r3_start(uint32_t rank, uint32_t y) {
    if (r3.spare == R3_NONE) {
        r3.dropped++;
        return;
    }
    uint32_t                slot = r3.spare, face = r3.face_of[rank];
    const struct r3_object *o = r3.obj + (face >> 9);
    face &= 511u;
    struct r3_act   *t    = r3.act + slot;
    const r3_word   *f    = (const r3_word *)(const void *)(o->model->face + (face & 127u));
    struct r3_point *pt   = r3.pt + o->first;
    const uint32_t  *seen = r3.seen + o->seen;
    uint32_t         w = f[0], n = f[1];
    t->pic = R3_PIC_IN(o);
    if (face & 256u) { // only the second half: a c d d, and the first one lies behind a c. What lies behind d d does not matter, no line crosses it
        w = (w & 0xFF0000FFu) | (w >> 8 & 0xFFFF00u);
        n = (n & 0xFFFF0000u) | (n >> 8 & 0xFF00u) | 2u * (face & 127u);
    } else if (face & 128u) { // only the first: a b c c
        w = (w & 0xFFFFFFu) | (w & 0xFF0000u) << 8;
        n = (n & 0xFFFFFFu) | (2u * (face & 127u) + 1u) << 24;
    }
    // The outlines: + 128 on the corner where the edge begins.
    w |= R3_UNSEEN(n & 255u) << 7 | R3_UNSEEN(n >> 8 & 255u) << 15 | R3_UNSEEN(n >> 16 & 255u) << 23 | R3_UNSEEN(n >> 24) << 31;
    uint32_t a = R3_PXY(w & 127u), b = R3_PXY(w >> 8 & 127u), c = R3_PXY(w >> 16 & 127u), d = R3_PXY(w >> 24 & 127u);
    // The steps of u and v, so that they fit along both diagonals: one division for all four.
#define R3_UV(i) (pt[i].uv >= R3_KNOWN ? pt[i].uv : r3_reflect(o, i, face & 127u, own))
    int32_t  own[3] = {0, 0, R3_NEW};
    uint32_t uva = R3_UV(w & 127u), uvb = R3_UV(w >> 8 & 127u), uvc = R3_UV(w >> 16 & 127u), uvd = R3_UV(w >> 24 & 127u);
    int32_t  px = R3_X(c) - R3_X(a), py = R3_Y(c) - R3_Y(a), qx = R3_X(d) - R3_X(b), qy = R3_Y(d) - R3_Y(b), area = px * qy - qx * py; // twice the area
    int32_t  ux = 0, uy = 0, vx = 0, vy = 0;
    if (area >= 128) { // below a quarter of a pixel one colour is enough
        int32_t r  = (int32_t)(0xFFFFFFFFu / (uint32_t)area << 4); // 2^36 / area, below 2^29
        int32_t up = (int32_t)(uvc >> 16) - (int32_t)(uva >> 16), uq = (int32_t)(uvd >> 16) - (int32_t)(uvb >> 16);
        int32_t vp = (int32_t)(uvc & 0xFFFFu) - (int32_t)(uva & 0xFFFFu), vq = (int32_t)(uvd & 0xFFFFu) - (int32_t)(uvb & 0xFFFFu);
        ux = (int32_t)(((int64_t)(up * qy - uq * py) * r) >> 32); // 1/2048 texel a pixel
        uy = (int32_t)(((int64_t)(uq * px - up * qx) * r) >> 32);
        vx = (int32_t)(((int64_t)(vp * qy - vq * py) * r) >> 32);
        vy = (int32_t)(((int64_t)(vq * px - vp * qx) * r) >> 32);
    }
    t->uvx = ((((uint32_t)ux << 16) + (uint32_t)vx) & ~1u) | ((uint32_t)(ux + R3_FOUR - 1) < 2u * R3_FOUR - 1u && (uint32_t)(vx + R3_FOUR - 1) < 2u * R3_FOUR - 1u);
    t->step = R3_SHORT_STEP(t->uvx) << (t->uvx & 1u ? 2 : 1);
    t->uvy = ((uint32_t)uy << 16) + (uint32_t)vy;
    // From the middle between a and b, where the plane through the diagonals meets the picture, to pixel 0 of the line, in 1/32 pixel.
    uint32_t dx = (uint32_t)(16 - R3_X(a) - R3_X(b)), dy = (uint32_t)((int32_t)y * 32 + 16 - R3_Y(a) - R3_Y(b));
    int32_t  u = (int32_t)((uint32_t)ux * dx + (uint32_t)uy * dy) >> 5, v = (int32_t)((uint32_t)vx * dx + (uint32_t)vy * dy) >> 5;
    t->uv = (uva & uvb) + ((uva ^ uvb) >> 1 & 0x7FFF7FFFu) + ((uint32_t)u << 16) + (uint32_t)v;
    // The uppermost corner first. a -> b -> .. is the right side then and a -> d -> .. the left one. Of two at the same height either will do.
    uint32_t top = 0;
    int32_t  most = (int32_t)a;
    if ((int32_t)b < most) {
        most = (int32_t)b, top = 8u;
    }
    if ((int32_t)c < most) {
        most = (int32_t)c, top = 16u;
    }
    if ((int32_t)d < most) {
        top = 24u;
    }
    t->round = w >> top | w << (-top & 31u);
    t->rl = t->rr = 0;
    t->what       = 3u << 20 | (uint32_t)(o - r3.obj) << 22 | rank << 25;
    r3.spare      = (uint8_t)t->next;
    uint32_t *p   = &r3.list; // behind the last one that is farther away
    for (; *p && R3_ACT_OF(*p)->what < t->what; p = &R3_ACT_OF(*p)->next) {}
    t->next = *p;
    *p      = R3_ACT_IN(t);
    r3_turn(t, y);
}

// ---- pixels. Along a span the place in the reflection picture is kept short: u in the upper half with 11 bits behind the point, v in the lower one with
// 5 (r3_corners puts the picture's rows in the upper half of uv, so u here is a column). Two instructions find the texel then, three otherwise. The first
// pixel of a span is worked out in full, so the rounding cannot add up: at most n / 64 texels after n pixels.
#define R3_TEXEL(l) (((l) & 0x3E0u) + ((l) >> 27))

static inline uint16_t r3_blend(uint32_t under, uint32_t over, uint32_t a) { // a: 0 .. 32
    under = (under | under << 16) & 0x07E0F81Fu;
    over  = (over | over << 16) & 0x07E0F81Fu;
    under = (under + ((over - under) * a >> 5)) & 0x07E0F81Fu;
    return (uint16_t)(under | under >> 16);
}

// Smooth pixels, cheaply. Only every fourth pixel is worked out, or every second one where the reflection is not enlarged that much (R3_FOUR); those between
// are averages. A place whose texel is like all its neighbours (R3_CALM: the lowest bit of green, set by the converter) takes it as it is. Otherwise three
// texels are mixed by how near they are, a cheap relative of bilinear filtering that the Nintendo 64 used as well.
// The picture needs R3_PIC entries: its first row again and one more behind the last one.
#define R3_PIC (1024u + 33u)
#define R3_PIC_HALF (512u + 33u) // the parts 1 and 2 only
#define R3_CALM 0x20u
#define R3_HALF 0x04000010u // half a texel up and left: the whole part is the texel before the place then
#define R3_WIDE 0x07E0F81Fu // the colours of a pixel, five free bits above each
static inline uint32_t r3_wide(uint32_t c) { return (c | c << 16) & R3_WIDE; }
#ifndef R3_HELP
#define R3_HELP
#endif
R3_HELP static inline uint32_t r3_place(uint32_t l, const uint16_t *pic) {
    uint32_t c = pic[R3_TEXEL(l)];
    if (c & R3_CALM) {
        return c;
    }
    l -= R3_HALF;
    const uint16_t *p = pic + R3_TEXEL(l);
    uint32_t        fu = l >> 22 & 31u, fv = l & 31u, w = fu + fv, corner;
    if (w <= 32u) {
        w      = 32u - w;
        corner = p[0];
    } else { // behind the diagonal: the triangle with the fourth texel
        w -= 32u;
        c      = 32u - fv;
        fv     = 32u - fu;
        fu     = c;
        corner = p[33];
    }
    c = (r3_wide(corner) * w + r3_wide(p[1]) * fu + r3_wide(p[32]) * fv) >> 5 & R3_WIDE;
    return (c | c >> 16) & 0xFFFFu;
}
static inline uint32_t r3_average(uint32_t a, uint32_t b) { return (a & b) + ((a ^ b) >> 1 & 0x7BEFu); }

// n pixels from p on, n > 0
static inline void r3_span(uint16_t *line, const struct r3_act *t, int32_t p, int32_t n) {
    const uint16_t *pic = R3_PIC_OF(t->pic);
    uint32_t  l = t->uv + (uint32_t)p * t->uvx, a, b, m, step = t->step;
    uint16_t *d = line + p;
    l = R3_SHORT_UV(l);
    a = r3_place(l, pic);
    if (t->uvx & 1u) {
        for (; n > 1; n -= 4, d += 4, a = b) {
            b    = r3_place(l += step, pic);
            m    = r3_average(a, b);
            d[0] = (uint16_t)a;
            d[1] = (uint16_t)r3_average(a, m);
            if (n > 2) {
                d[2] = (uint16_t)m;
            }
            if (n > 3) {
                d[3] = (uint16_t)r3_average(b, m);
            }
        }
    } else {
        for (; n > 1; n -= 2, d += 2, a = b) {
            b    = r3_place(l += step, pic);
            d[0] = (uint16_t)a;
            d[1] = (uint16_t)r3_average(a, b);
        }
    }
    if (n == 1) {
        d[0] = (uint16_t)a;
    }
}

// A span with an outline at one or both ends. The ramps' pixels are kept first, each with the part of it that the object covers, then the span is drawn over
// them, and what was there is mixed in again: one or two pixels for a steep edge, as many as the edge is flat for a shallow one. A ramp longer than the span
// is harmless: what is mixed there is the same twice.
struct r3_kept {
    int32_t  p;
    uint32_t w; // the pixel, and above it the covered part: 32 bits, of which the first 16 are kept
};
static inline struct r3_kept *r3_keep(struct r3_kept *k, const uint16_t *line, int32_t width, int32_t p, int32_t to, uint32_t part, uint32_t step) {
    for (uint32_t w = 0; part >= w; p += to, k++) { // until the pixel is covered: the sum runs over
        k->p = p;
        k->w = w = (part & 0xFFFF0000u) | (p >= 0 && p < width ? line[p] : 0u);
        part = w + step;
    }
    return k;
}
R3_CUT static __attribute__((noinline, unused)) void r3_soft(uint16_t *line, const struct r3_act *t, int32_t width) {
    int32_t        xl = t->xl - (int32_t)((t->rl & 1023u) << 8), xr = t->xr + (int32_t)((t->rr & 1023u) << 8), p0 = xl >> 16, p1 = xr >> 16;
    struct r3_kept kept[20], *k = kept;
    if (p0 >= p1) {
        return;
    }
    if (t->rl) {
        k = r3_keep(k, line, width, p0, 1, (256u - ((uint32_t)xl >> 8 & 255u)) * (t->rl >> 8), t->rl);
    }
    if (t->rr) {
        k = r3_keep(k, line, width, p1 - 1, -1, ((uint32_t)xr >> 8 & 255u) * (t->rr >> 8), t->rr);
    }
    p0 = p0 < 0 ? 0 : p0;
    p1 = p1 > width ? width : p1;
    if (p0 < p1) {
        r3_span(line, t, p0, p1 - p0);
    }
    while (k-- > kept) {
        if (k->p >= 0 && k->p < width) {
            line[k->p] = r3_blend(k->w & 0xFFFFu, line[k->p], k->w >> 27);
        }
    }
}

// The triangles that cross the line, from far to near. r3_walk in r3d_walk.h does the same in assembly when nothing is cut off.
R3_CUT static __attribute__((noinline, unused)) void r3_spans(uint16_t *line, int32_t width) {
    for (uint32_t i = r3.list; i;) {
        struct r3_act *t = R3_ACT_OF(i);
        i = t->next;
        if (t->uvy & 1u) {
            r3_soft(line, t, width);
        } else {
            int32_t p0 = t->xl >> 16, p1 = t->xr >> 16;
            p0 = p0 < 0 ? 0 : p0;
            p1 = p1 > width ? width : p1;
            if (p0 < p1) {
                r3_span(line, t, p0, p1 - p0);
            }
        }
        t->xl += t->dxl;
        t->xr += t->dxr;
        t->uv += t->uvy;
    }
}
#ifndef R3_SPANS // inside: nothing is cut off along the lines, with the pixels that a ramp may reach beyond a corner
#define R3_SPANS(line, width, inside) r3_spans(line, width)
#endif

// What begins and ends on line y. r3_events_asm in r3d_start.h is this, r3_turn and r3_start in assembly.
R3_CUT static __attribute__((unused)) void r3_events(uint32_t y) {
    for (uint32_t i = r3.head[y], n; i != R3_NONE; i = n) { // edges that end come first: they were filed last
        n = r3.next[i];
        if (i < R3_MAXS) {
            r3_start(i, y);
        } else {
            r3_turn(r3.act + (i - R3_MAXS), y);
        }
    }
}
#ifndef R3_EVENTS
#define R3_EVENTS(y) r3_events(y)
#endif

// Line y into `line`, which holds what lies behind the scene. To be called for r3.y0 <= y < r3.y1, in order. On most lines nothing begins or ends, and on many
// there is nothing at all: they get by without a stack frame.
static inline __attribute__((always_inline)) void r3_line_now(const __typeof__(r3) *q, uint16_t *line, int32_t width) {
    if (q->list) {
        R3_SPANS(line, width, q->room <= width * 16);
    }
    R3_T(R3_P_LINE);
}
R3_FAST static __attribute__((noinline)) void r3_line_new(uint32_t y, uint16_t *line, int32_t width) {
    R3_EVENTS(y);
    R3_T(R3_P_START);
    r3_line_now(&r3, line, width);
}
R3_FAST static void r3_line(uint32_t y, uint16_t *line, int32_t width) {
    const __typeof__(r3) *q = &r3; // one address for all of it
    if (q->head[y] != R3_NONE) {
        r3_line_new(y, line, width);
    } else {
        r3_line_now(q, line, width);
    }
}
