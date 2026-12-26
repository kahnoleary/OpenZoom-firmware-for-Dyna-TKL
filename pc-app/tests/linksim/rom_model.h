// The module's boot ROM as zd_screen_rom.c knows it: the greeting, and the commands to read, erase, write, hash and leave. Times are typical, the hash
// is the 80 KB/s measured on the module (docs/investigation-screen-firmware.md).
static uint8_t  rom_in[300], rom_step, rom_sr1 = 0x7C;
static unsigned rom_have;
static uint64_t rom_at;
API uint32_t    t_md5_kb = 12800;
API int         rom_weak, rom_cut = -1, rom_ops, rom_writes, rom_md5_wrong; // the next so many writes do not hold; power off at the n-th erase or write
extern uint32_t scr_cost;

static void md5(const uint8_t *p, uint32_t n, uint8_t out[16]) {
    static const uint8_t r[16] = {7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21};
    static uint32_t      k[64];
    if (!k[0]) { // floor(2^32 * |sin(i + 1)|)
        for (int i = 0; i < 64; i++) {
            double s = __builtin_sin((double)(i + 1));
            k[i]     = (uint32_t)((s < 0 ? -s : s) * 4294967296.0);
        }
    }
    uint32_t h[4] = {0x67452301u, 0xEFCDAB89u, 0x98BADCFEu, 0x10325476u};
    uint32_t all  = ((n + 8u) / 64u + 1u) * 64u;
    for (uint32_t at = 0; at < all; at += 64u) {
        uint32_t w[16] = {0};
        for (uint32_t i = 0; i < 64u; i++) {
            uint32_t q = at + i;
            uint8_t  b = q < n ? p[q] : q == n ? 0x80 : q >= all - 8u && q < all - 4u ? (uint8_t)((n * 8u) >> 8 * (q - (all - 8u))) : 0;
            w[i / 4u] |= (uint32_t)b << 8 * (i % 4u);
        }
        uint32_t a = h[0], b = h[1], c = h[2], d = h[3];
        for (uint32_t i = 0; i < 64u; i++) {
            uint32_t f, g;
            if (i < 16u) {
                f = (b & c) | (~b & d), g = i;
            } else if (i < 32u) {
                f = (d & b) | (~d & c), g = (5u * i + 1u) & 15u;
            } else if (i < 48u) {
                f = b ^ c ^ d, g = (3u * i + 5u) & 15u;
            } else {
                f = c ^ (b | ~d), g = (7u * i) & 15u;
            }
            uint32_t t = d, x = a + f + k[i] + w[g], s = r[(i / 16u) * 4u + i % 4u];
            d = c, c = b, b += x << s | x >> (32u - s), a = t;
        }
        h[0] += a, h[1] += b, h[2] += c, h[3] += d;
    }
    for (int i = 0; i < 16; i++) {
        out[i] = (uint8_t)(h[i / 4] >> 8 * (i % 4));
    }
}

static void rom_text(const char *s) {
    while (*s) {
        sim_scr_tx((uint8_t)*s++);
    }
}
void sim_rom_start(void) { // the module's power comes back, or our firmware restarted it
    boot_rom = 1;
    rom_step = 0;
    rom_have = 0;
    rom_sr1  = 0x7C;
    scr_cost = 0;
    rom_text("freqchip");
}
API void sim_replug(void) {
    k2s_r = k2s_w;
    s2k_r = s2k_w;
    sim_rom_start();
}
static void rom_byte(uint8_t b) {
    if (rom_have >= sizeof rom_in) {
        return;
    }
    if (rom_step == 3) { // the power went: nobody there
        return;
    }
    rom_in[rom_have++] = b;
    if (rom_step == 0) {
        if (rom_have == 8) {
            if (memcmp(rom_in, "FR8000OK", 8)) {
                return;
            }
            rom_step = 1;
            rom_have = 0;
            rom_text("ok");
        }
        return;
    }
    if (rom_have < 7) {
        return;
    }
    uint8_t  cmd  = rom_in[0], r[7 + 256];
    uint32_t at   = rom_in[1] | (uint32_t)rom_in[2] << 8 | (uint32_t)rom_in[3] << 16 | (uint32_t)rom_in[4] << 24, n = rom_in[5] | (uint32_t)rom_in[6] << 8;
    uint32_t more = cmd == 0x06 || cmd == 0x02 || cmd == 0x1F ? n : 0u, extra = 0;
    if (rom_have < 7 + more) {
        return;
    }
    memcpy(r, rom_in, 7);
    r[0]     = (uint8_t)(cmd + 1u);
    rom_have = 0;
    scr_cost = 100;
    if (cmd == 0x08) {
        memcpy(r + 7, scr_flash + (at & 0xFFFFFFu), n);
        extra = n;
    } else if (cmd == 0x0C || cmd == 0x02) {
        rom_ops++;
        int cut = rom_cut >= 0 && rom_cut-- == 0;
        if (cmd == 0x0C) {
            memset(scr_flash + at, rom_sr1 ? scr_flash[at] : 0xFF, rom_sr1 ? 0 : cut ? 0x800 : 0x1000);
            scr_cost += t_sector;
        } else {
            rom_writes++;
            for (uint32_t i = 0; i < (cut ? n / 2u : n) && !rom_sr1; i++) {
                scr_flash[at + i] &= rom_weak && i == 7u ? 0xAAu : rom_in[7 + i];
            }
            rom_weak -= rom_weak > 0;
            scr_cost += t_page;
        }
        if (cut) {
            rom_step = 3;
            return;
        }
    } else if (cmd == 0x1B) {
        r[5] = rom_sr1;
        r[6] = 0x02;
    } else if (cmd == 0x1D) {
        rom_sr1 = r[1] & 0x7Cu;
    } else if (cmd == 0x1F) {
        uint32_t len = rom_in[7] | (uint32_t)rom_in[8] << 8 | (uint32_t)rom_in[9] << 16 | (uint32_t)rom_in[10] << 24;
        md5(scr_flash + (at - 0x10000000u), len, r + 7);
        r[7] ^= rom_md5_wrong ? 1 : 0;
        extra = 16;
        scr_cost += len / 1024u * t_md5_kb;
    } else if (cmd == 0x10) {
        for (uint32_t i = 0; i < 7u; i++) {
            sim_scr_tx(r[i]);
        }
        boot_rom = 0; // the module starts its firmware
        scr_cost = 0;
        scr_power();
        return;
    }
    for (uint32_t i = 0; i < 7u + extra; i++) {
        sim_scr_tx(r[i]);
    }
    scr_cost = 0;
}
