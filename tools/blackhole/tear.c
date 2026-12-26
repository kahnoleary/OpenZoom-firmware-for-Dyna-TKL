// SPDX-License-Identifier: GPL-3.0-or-later
// A planet torn apart by a black hole: matter as particles on a grid (MLS-MPM, a barely compressible fluid held together by its own pull), in the
// pull of the hole (Paczynski-Wiita, radius of the hole = 1, speed of light = 1).   tear OUT.bin FRAMES   also a library: splat() fills the grids for the shader.
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <omp.h>
typedef float F;
#define GX 208
#define GY 48
#define GZ 160
#define DX .17f
static const F O[3] = {-25.f, -4.f, -13.f};
static const F GM = .5f, PR = 2.6f;
typedef struct { F x[3], v[3], C[9], J, d; int id; } P;
static F (*grid)[4]; static P *p, *q; static int *ord, *cnt, *cell; static float *u0;
#define BX (GX / 4)
#define BZ (GZ / 4)
static F rnd(void) { static uint32_t s = 12345; s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (s >> 8) * (1.f / 16777216.f); }
static inline void base(const F *x, int *b, F w[3][3]) {
  for (int k = 0; k < 3; k++) { F g = (x[k] - O[k]) / DX; b[k] = (int)(g - .5f); F f = g - b[k]; w[k][0] = .5f * (1.5f - f) * (1.5f - f); w[k][1] = .75f - (f - 1) * (f - 1); w[k][2] = .5f * (f - .5f) * (f - .5f); } }
static F env(const char *n, F d) { const char *s = getenv(n); return s ? (F)atof(s) : d; }
int main(int argc, char **argv) {
  int frames = atoi(argv[2]), n = 0, want = (int)env("N", 900000), alive; FILE *f = fopen(argv[1], "wb"); F dt = .25f, per = env("PER", 1.45f), K = .005f, GMP = env("GMP", .0088f), AL = env("AL", .006f), RO = env("RO", 6.f), RD = env("RD", .02f), LA = env("LA", 3);
  F X0 = env("X0", -21.5f), Z0 = env("Z0", 2.5f), VX = env("VX", .10f), VZ = env("VZ", .045f), Y0 = env("Y0", .5f);
  p = malloc(want * sizeof(P)); q = malloc(want * sizeof(P)); u0 = malloc(want * 12); ord = malloc(want * 4); cell = malloc(want * 4); cnt = malloc((BX * BZ + 1) * 4); grid = calloc((size_t)GX * GY * GZ, 16);
  while (n < want) { F a[3] = {rnd() * 2 - 1, rnd() * 2 - 1, rnd() * 2 - 1}; if (a[0] * a[0] + a[1] * a[1] + a[2] * a[2] > 1) continue; P *z = p + n; memset(z, 0, sizeof *z); for (int k = 0; k < 3; k++) { u0[n * 3 + k] = a[k]; z->x[k] = a[k] * PR + (F[3]){X0, Y0, Z0}[k]; } z->v[0] = VX; z->v[2] = VZ; z->J = .985f; z->id = n++; }
  F vol = 4.18879f * PR * PR * PR / want, m = vol, c[3] = {X0, Y0, Z0}; alive = n; fwrite(&n, 4, 1, f); fwrite(&frames, 4, 1, f); fwrite(u0, 12, n, f); uint16_t *out = malloc(n * 8); int step = 0; F done = 0;
  for (int fr = 0; fr < frames; fr++) {
    memset(out, 0, n * 8);
#pragma omp parallel for
    for (int i = 0; i < alive; i++) { P *z = p + i; uint16_t *o = out + 4 * z->id; for (int k = 0; k < 3; k++) o[k] = (uint16_t)((z->x[k] - O[k]) * 1800.f); F d = z->d; o[3] = 1 + (uint16_t)(60000.f * (d > 1 ? 1 : d)); }
    int gone = n - alive; fwrite(&gone, 4, 1, f); fwrite(out, 8, n, f); if (fr % 32 == 0) { printf("%d alive %d centre %.1f %.1f %.1f\n", fr, alive, c[0], c[1], c[2]); fflush(stdout); }
    F sl = fr < 90 ? 1 : (fr > 130 ? env("SLOW", .72f) : 1 + (env("SLOW", .72f) - 1) * (fr - 90) / 40.f); for (done += per * sl; done >= dt; done -= dt, step++) {
      if (!alive) break;
      memset(cnt, 0, (BX * BZ + 1) * 4);
#pragma omp parallel for
      for (int i = 0; i < alive; i++) { int b[3]; F w[3][3]; base(p[i].x, b, w); cell[i] = (b[0] >> 2) + BX * (b[2] >> 2); }
      for (int i = 0; i < alive; i++) cnt[cell[i] + 1]++;
      for (int i = 0; i < BX * BZ; i++) cnt[i + 1] += cnt[i];
      if (step % 20 == 0) { int *a = malloc((BX * BZ + 1) * 4); memcpy(a, cnt, (BX * BZ + 1) * 4); for (int i = 0; i < alive; i++) q[a[cell[i]]++] = p[i]; P *t = p; p = q; q = t; free(a); for (int i = 0; i < alive; i++) ord[i] = i; }
      else { int *a = malloc((BX * BZ + 1) * 4); memcpy(a, cnt, (BX * BZ + 1) * 4); for (int i = 0; i < alive; i++) ord[a[cell[i]]++] = i; free(a); }
#pragma omp parallel for
      for (int z = 0; z < GZ; z++) memset(grid[(size_t)z * GY * GX], 0, (size_t)GX * GY * 16);
      for (int col = 0; col < 4; col++)
#pragma omp parallel for schedule(dynamic, 1) collapse(2)
        for (int bz = col >> 1; bz < BZ; bz += 2) for (int bx = col & 1; bx < BX; bx += 2) for (int e = cnt[bx + BX * bz]; e < cnt[bx + BX * bz + 1]; e++) {
          P *z = p + ord[e]; int b[3]; F w[3][3]; base(z->x, b, w); F Ji = 1 / z->J, J2 = Ji * Ji, pr = K * (J2 * J2 * J2 * Ji - 1); if (pr < 0) pr = 0; F s = 4 * dt * vol * z->J * pr / (DX * DX), A[9]; for (int k = 0; k < 9; k++) A[k] = m * z->C[k]; A[0] += s; A[4] += s; A[8] += s;
          for (int k = 0; k < 3; k++) for (int j = 0; j < 3; j++) for (int i = 0; i < 3; i++) { F ww = w[0][i] * w[1][j] * w[2][k], d[3] = {(b[0] + i) * DX + O[0] - z->x[0], (b[1] + j) * DX + O[1] - z->x[1], (b[2] + k) * DX + O[2] - z->x[2]}; F *g = grid[(size_t)(b[2] + k) * GY * GX + (b[1] + j) * GX + b[0] + i]; g[3] += ww * m; for (int a = 0; a < 3; a++) g[a] += ww * (m * z->v[a] + A[a * 3] * d[0] + A[a * 3 + 1] * d[1] + A[a * 3 + 2] * d[2]); } }
      double sx = 0, sy = 0, sz = 0; int sn = 0;
#pragma omp parallel for reduction(+ : sx, sy, sz, sn)
      for (int i = 0; i < alive; i++) { F a = p[i].x[0] - c[0], b = p[i].x[1] - c[1], e = p[i].x[2] - c[2]; if (a * a + b * b + e * e < PR * PR * 1.1f) { sx += p[i].x[0]; sy += p[i].x[1]; sz += p[i].x[2]; sn++; } }
      F MP = GMP * sn / n; if (sn > n / 50) { c[0] = sx / sn; c[1] = sy / sn; c[2] = sz / sn; } else MP = 0;
      F late = fr / 384.f; late = late < .62f ? 0 : (late - .62f) / .38f;
#pragma omp parallel for schedule(static, 4096)
      for (int i = 0; i < alive; i++) { P *z = p + i; int b[3]; F w[3][3]; base(z->x, b, w); F v[3] = {0}, C[9] = {0};
        for (int k = 0; k < 3; k++) for (int j = 0; j < 3; j++) for (int l = 0; l < 3; l++) { F *g = grid[(size_t)(b[2] + k) * GY * GX + (b[1] + j) * GX + b[0] + l]; if (g[3] <= 0) continue; F ww = w[0][l] * w[1][j] * w[2][k], im = ww / g[3], d[3] = {(b[0] + l) * DX + O[0] - z->x[0], (b[1] + j) * DX + O[1] - z->x[1], (b[2] + k) * DX + O[2] - z->x[2]}; for (int a = 0; a < 3; a++) { F gv = g[a] * im; v[a] += gv; for (int h = 0; h < 3; h++) C[a * 3 + h] += gv * d[h] * 4 / (DX * DX); } }
        F r = sqrtf(z->x[0] * z->x[0] + z->x[1] * z->x[1] + z->x[2] * z->x[2]), g = GM / (r * (r - 1) * (r - 1)), e[3] = {z->x[0] - c[0], z->x[1] - c[1], z->x[2] - c[2]}, l = sqrtf(e[0] * e[0] + e[1] * e[1] + e[2] * e[2]), h = l > PR ? l : PR, s = MP / (h * h * h);
        F near = r < 5 ? 1 : (r > 12 ? 0 : (12 - r) / 7), al = AL * near * (1 + LA * late) + .010f * late * (r > 9), sp = 0;
        for (int k = 0; k < 3; k++) { v[k] += dt * (-g * z->x[k] - s * e[k] - al * v[k]); sp += v[k] * v[k]; } v[1] -= dt * .02f * near * v[1]; F vr = (v[0] * z->x[0] + v[2] * z->x[2]) / (r * r); if (vr > 0 && r > RO && fr > 120) { F s2 = dt * RD * (r - RO); if (s2 > .5f) s2 = .5f; v[0] -= s2 * vr * z->x[0]; v[2] -= s2 * vr * z->x[2]; }
        if (sp > .72f) { sp = sqrtf(.72f / sp); v[0] *= sp; v[1] *= sp; v[2] *= sp; }
        F tr = C[0] + C[4] + C[8]; z->J *= 1 + dt * tr; if (z->J > 1.01f) z->J = 1.01f; if (z->J < .6f) z->J = .6f; F st = 0; for (int a = 0; a < 3; a++) for (int o = 0; o < 3; o++) { F y = .5f * (C[a * 3 + o] + C[o * 3 + a]) - (a == o) * tr / 3; st += y * y; } st = sqrtf(st); if (st > .004f) z->d += dt * (st - .004f) * .55f; if (z->d > 1) z->d = 1;
        for (int k = 0; k < 3; k++) { z->v[k] = v[k]; z->x[k] += dt * v[k]; F lo = O[k] + 3 * DX, hi = O[k] + ((int[3]){GX, GY, GZ}[k] - 4) * DX; if (z->x[k] < lo) z->x[k] = lo; if (z->x[k] > hi) z->x[k] = hi; } memcpy(z->C, C, sizeof C); if (r < 1.7f) z->id = -1 - z->id; }
      int a = 0; for (int i = 0; i < alive; i++) if (p[i].id >= 0) { if (a != i) p[a] = p[i]; a++; } alive = a; } }
  fclose(f); return 0; }
// ---- for the shader: A = weight and where on the planet it came from, B = how torn it is, D = coarse map of where anything is
__declspec(dllexport) void splat(const uint16_t *pos, const float *u, int n, int nx, int ny, int nz, const float *o, float dx, float unit, float *A, float *B, int clear) {
  int nt = 24; if (clear) {
#pragma omp parallel for
    for (int z = 0; z < nz; z++) { memset(A + (size_t)z * ny * nx * 4, 0, (size_t)nx * ny * 16); memset(B + (size_t)z * ny * nx, 0, (size_t)nx * ny * 4); } }
  int *zc = malloc(n * 4); int bn = nz / 4 + 1, *ct = calloc(bn + 2, 4), *od = malloc(n * 4);
#pragma omp parallel for
  for (int i = 0; i < n; i++) { const uint16_t *s = pos + 4 * i; zc[i] = -1; if (!s[3]) continue; F g[3]; int ok = 1; for (int k = 0; k < 3; k++) { g[k] = (s[k] / 1800.f + O[k] - o[k]) / dx; if (g[k] < 2 || g[k] > (int[3]){nx, ny, nz}[k] - 3) ok = 0; } if (ok) zc[i] = (int)(g[2] - .5f) >> 2; }
  for (int i = 0; i < n; i++) if (zc[i] >= 0) ct[zc[i] + 1]++;
  for (int i = 0; i < bn; i++) ct[i + 1] += ct[i];
  int *a = malloc((bn + 1) * 4); memcpy(a, ct, (bn + 1) * 4); for (int i = 0; i < n; i++) if (zc[i] >= 0) od[a[zc[i]]++] = i; free(a);
  for (int col = 0; col < 2; col++)
#pragma omp parallel for schedule(dynamic, 1) num_threads(nt)
    for (int b0 = col; b0 < bn; b0 += 2) for (int e = ct[b0]; e < ct[b0 + 1]; e++) { int i = od[e]; const uint16_t *s = pos + 4 * i; int b[3]; F w[3][3]; for (int k = 0; k < 3; k++) { F g = (s[k] / 1800.f + O[k] - o[k]) / dx; b[k] = (int)(g - .5f); F f = g - b[k]; w[k][0] = .5f * (1.5f - f) * (1.5f - f); w[k][1] = .75f - (f - 1) * (f - 1); w[k][2] = .5f * (f - .5f) * (f - .5f); }
      F d = (s[3] - 1) / 60000.f; for (int k = 0; k < 3; k++) for (int j = 0; j < 3; j++) for (int l = 0; l < 3; l++) { F ww = w[0][l] * w[1][j] * w[2][k] * unit; size_t c = ((size_t)(b[2] + k) * ny + b[1] + j) * nx + b[0] + l; F *g = A + 4 * c; g[0] += ww * u[3 * i]; g[1] += ww * u[3 * i + 1]; g[2] += ww * u[3 * i + 2]; g[3] += ww; B[c] += ww * d; } }
  free(zc); free(ct); free(od); }
__declspec(dllexport) void coarse(const float *A, int nx, int ny, int nz, unsigned char *D, int s) {      // a coarse map, one cell wider all round
  int X = nx / s, Y = ny / s, Z = nz / s; unsigned char *t = calloc((size_t)X * Y * Z, 1);
#pragma omp parallel for
  for (int z = 0; z < nz; z++) for (int y = 0; y < ny; y++) for (int x = 0; x < nx; x++) { size_t c = ((size_t)z * ny + y) * nx + x; const F *g = A + 4 * c; if (g[3] > .004f && x / s < X && y / s < Y && z / s < Z) t[((size_t)(z / s) * Y + y / s) * X + x / s] = 255; }
#pragma omp parallel for
  for (int z = 0; z < Z; z++) for (int y = 0; y < Y; y++) for (int x = 0; x < X; x++) { int v = 0; for (int k = -1; k <= 1; k++) for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) { int a = x + i, b = y + j, c = z + k; if (a >= 0 && b >= 0 && c >= 0 && a < X && b < Y && c < Z) v |= t[((size_t)c * Y + b) * X + a]; } D[((size_t)z * Y + y) * X + x] = v; }
  free(t); }
// Halfway between two stored moments: a into the middle of a and b; what the hole has taken in b is gone.
__declspec(dllexport) void middle(uint16_t *a, const uint16_t *b, int n) {
#pragma omp parallel for
  for (int i = 0; i < n; i++) for (int k = 0; k < 4; k++) a[4 * i + k] = b[4 * i + 3] && a[4 * i + 3] ? (uint16_t)((a[4 * i + k] + b[4 * i + k]) / 2) : 0; }
