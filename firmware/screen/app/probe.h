// SPDX-License-Identifier: GPL-3.0-or-later
// Part of screen.c, only in the measuring build (OZ_PERF): how fast the memories and the display link are, alone and at the same time.
//
// Command 0x78 00 F1 what kb (test/stage1.py asks): what
//   00 to 0A   the CPU, kb KB: see pr_cpu. The answer is in microseconds, as everywhere below
//   10 to 13   a DMA channel, kb KB in blocks of 4: PSRAM to RAM, RAM to PSRAM, flash to RAM, flash to PSRAM. The last block is compared
//   20 to 26   a whole screen by DMA from the PSRAM while the CPU (or a second channel, 26) does other work: us | KB of that work << 16
//   28 to 2E   the same with the picture's pixels coming from the RAM
//   30, 31     64 small windows (2 pixels each), 30: another column and row each time, 31: another column only
// Status of the answer: 0 right, 1 refused, 2 the channel did not finish, 3 it reported an error, 4 the data are wrong.
// It draws stripes on the screen; the page is drawn anew after it. Its RAM: the 4 KB from 0x1100D000, which only the menu build uses (screen_ble.ld, FWUP).
#pragma once
#define PR_RAM ((volatile uint32_t *)0x1100D000UL)
#define PR_RAM_WORDS 1024u
#define PR_PS 0x22100000UL  // 64 KB
#define PR_PIC 0x22120000UL // a picture
#define PR_LINE 344u        // bytes of a line of the panel
#define PR_CODE TH_CODE __attribute__((optimize("O2", "no-tree-loop-distribute-patterns")))
#define DMA_RAW_ERR (DMA_BASE + 0x2E0)

#define PR_LDM(p) __asm__ volatile("ldmia %0!, {r3-r6, r8-r10, r12}" : "+l"(p)::"r3", "r4", "r5", "r6", "r8", "r9", "r10", "r12", "memory")
#define PR_STM(p) __asm__ volatile("stmia %0!, {r3-r6, r8-r10, r12}" : "+l"(p)::"r3", "r4", "r5", "r6", "r8", "r9", "r10", "r12", "memory")

PR_CODE static void pr_cpu(uint32_t what, uint32_t bytes) {
    uint32_t p = PR_PS, end = PR_PS + bytes;
    switch (what) {
        case 0: // read, eight words at a time
            while (p < end) {
                PR_LDM(p);
            }
            break;
        case 1: // read, word by word
            for (; p < end; p += 4u) {
                (void)REG(p);
            }
            break;
        case 2: // read, a pixel at a time
            for (; p < end; p += 2u) {
                (void)*(volatile uint16_t *)p;
            }
            break;
        case 3: // read, byte by byte
            for (; p < end; p++) {
                (void)*(volatile uint8_t *)p;
            }
            break;
        case 4: // write, eight words at a time
            while (p < end) {
                PR_STM(p);
            }
            break;
        case 5: // write, word by word
            for (; p < end; p += 4u) {
                REG(p) = p;
            }
            break;
        case 6: // write, a pixel at a time
            for (; p < end; p += 2u) {
                *(volatile uint16_t *)p = (uint16_t)p;
            }
            break;
        case 7: // the same KB again and again: faster than 1 only if something caches it
            for (; p < end; p += 4u) {
                (void)REG(PR_PS + (p & 0x3FCu));
            }
            break;
        case 8: // a row of ours in a picture stored line by line of the panel: a pixel of every line, written
        case 9: // and read
            for (uint32_t i = 0; i < bytes / 2u; i++) {
                volatile uint16_t *q = (volatile uint16_t *)(PR_PIC + (i % 320u) * PR_LINE + (i / 320u % 172u) * 2u);
                if (what == 8u) {
                    *q = (uint16_t)i;
                } else {
                    (void)*q;
                }
            }
            break;
        default: // the flash, eight words at a time, nothing of it in the cache
            FL_BEGIN();
            FL_DONE();
            p   = XIP + THEME_ADDR;
            end = p + bytes;
            while (p < end) {
                PR_LDM(p);
            }
    }
}

// Channel 1, memory to memory: as in psram_3d_fast, which ran on the module (32 bits both sides, bursts of 8, software handshake).
TH_CODE static void pr_start(uint32_t to, uint32_t from, uint32_t words) {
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

TH_CODE static uint32_t pr_wait(uint32_t ch) { // 0, or the status
    for (uint32_t t0 = CYCLES(); REG(DMA_CHEN) & 1u << ch;) {
        if (CYCLES() - t0 > 20000u * clk_mhz) {
            REG(DMA_CHEN) = 0x100u << ch;
            return 2;
        }
    }
    if (REG(DMA_RAW_ERR) & 1u << ch) {
        REG(DMA_CLEAR_ERR) = 1u << ch;
        return 3;
    }
    return 0;
}

TH_CODE static uint32_t pr_dma(uint32_t what, uint32_t kb, uint32_t *cyc) { // -> status
    uint32_t from = what == 0x10u ? PR_PS : what == 0x11u ? (uint32_t)PR_RAM : XIP + THEME_ADDR, to = what & 1u ? PR_PS : (uint32_t)PR_RAM;
    uint32_t at = kb * 1024u - 4096u; // the last block
    for (uint32_t i = 0; i < PR_RAM_WORDS; i++) { // what is copied, and (below) something else where it goes
        if (what < 0x12u) {
            REG(from + 4u * i) = i * 0x9E3779B1u ^ what;
        }
    }
    if (what == 0x10u) { // every block of it
        for (uint32_t a = 4096u; a < kb * 1024u; a += 4u) {
            REG(PR_PS + a) = REG(PR_PS + (a & 4095u));
        }
    }
    uint32_t last = to == PR_PS ? to + at : to, src = from == (uint32_t)PR_RAM ? from : from + at;
    for (uint32_t i = 0; i < PR_RAM_WORDS; i++) {
        REG(last + 4u * i) = 0x55AA55AAu;
    }
    if (what >= 0x12u) { // nothing of it in the cache
        FL_BEGIN();
        FL_DONE();
    }
    uint32_t t0 = CYCLES(), bad = 0;
    for (uint32_t a = 0; a < kb * 1024u && !bad; a += 4096u) {
        pr_start(to == PR_PS ? to + a : to, from == (uint32_t)PR_RAM ? from : from + a, PR_RAM_WORDS);
        bad = pr_wait(1);
    }
    *cyc = CYCLES() - t0;
    for (uint32_t i = 0; i < PR_RAM_WORDS && !bad; i++) {
        bad = REG(last + 4u * i) == REG(src + 4u * i) ? 0u : 4u;
    }
    return bad;
}

// 128 bytes of other work at a time, so that the next block of the picture starts soon after the one before.
PR_CODE static uint32_t pr_work(uint32_t kind, uint32_t n) {
    uint32_t p = PR_PS + n * 128u % 0x10000u, end = p + 128u;
    switch (kind) {
        case 1:
            while (p < end) {
                PR_LDM(p);
            }
            return 1;
        case 2:
            for (; p < end; p += 4u) {
                REG(p) = p;
            }
            return 1;
        case 3: // 64 pixels of a row of ours, each on another line of the panel
            for (uint32_t i = 0; i < 64u; i++) {
                *(volatile uint16_t *)(PR_PS + i * PR_LINE + n % 172u * 2u) = (uint16_t)n;
            }
            return 1;
        case 4:
            p   = XIP + THEME_ADDR + n * 128u % 0x40000u;
            end = p + 128u;
            while (p < end) {
                PR_LDM(p);
            }
            return 1;
        case 5:
            p   = (uint32_t)PR_RAM + n * 128u % 4096u;
            end = p + 128u;
            while (p < end) {
                PR_LDM(p);
            }
            return 1;
        case 6: // the second channel: 4 KB from the PSRAM
            if (REG(DMA_CHEN) & 2u) {
                return 0;
            }
            pr_start((uint32_t)PR_RAM, PR_PS, PR_RAM_WORDS);
            return 32;
        default:
            return 0;
    }
}

TH_CODE static uint32_t pr_show(uint32_t kind, uint32_t from_ram, uint32_t *out) {
    for (uint32_t i = 0; i < W * H / 2u; i++) {
        uint32_t c = (i * 2u % W >> 3 & 31u) << 6; // stripes of a dark green
        REG(PR_PIC + 4u * i) = c << 16 | c;
    }
    for (uint32_t i = 0; from_ram && i < PR_RAM_WORDS; i++) {
        PR_RAM[i] = 0x01800180u;
    }
    lcd_window(0, 0, W, H);
    px_begin();
    if (!px_q) {
        px_end();
        return 1;
    }
    REG(SSI_DMATDLR)    = 15;
    REG(SSI_DMACR)      = 0x02;
    REG(DMA_CH0 + 0x08) = SSI_DR;
    REG(DMA_CH0 + 0x10) = 0;
    REG(DMA_CH0 + 0x18) = 1u << 1 | 2u << 4 | 2u << 7 | 1u << 11 | 3u << 14 | 1u << 20; // the menu's (menu_hw.h)
    REG(DMA_CH0 + 0x40) &= ~(7u << 5 | 1u << 8 | 3u << 10);
    REG(DMA_CH0 + 0x44) = (REG(DMA_CH0 + 0x44) & ~(1u << 1 | 0xFu << 11)) | 1u << 1 | 1u << 11;
    uint32_t t0 = CYCLES(), bad = 0, done = 0, n = 0;
    for (uint32_t at = 0, words; at < W * H / 2u && !bad; at += words) {
        words               = from_ram ? 1024u : 4000u;
        words               = W * H / 2u - at < words ? W * H / 2u - at : words;
        REG(DMA_CH0 + 0x00) = from_ram ? (uint32_t)PR_RAM : PR_PIC + 4u * at;
        REG(DMA_CH0 + 0x1C) = words;
        REG(DMA_CLEAR_TFR)   = 1;
        REG(DMA_CLEAR_BLOCK) = 1;
        REG(DMA_CLEAR_ERR)   = 1;
        __asm__ volatile("dsb" ::: "memory");
        REG(DMA_CHEN) = 0x101;
        while (REG(DMA_CHEN) & 1u && !bad) {
            done += pr_work(kind, n++);
            bad = CYCLES() - t0 > 60000u * clk_mhz ? 2u : 0u;
        }
    }
    uint32_t us = (CYCLES() - t0) / clk_mhz;
    if (bad) {
        REG(DMA_CHEN) = 0x100;
    }
    uint32_t also = kind == 6u ? pr_wait(1) : 0u;
    REG(SSI_DMACR) = 0;
    px_end();
    *out = us | done / 8u << 16;
    return bad ? bad : also;
}

TH_CODE static void pr_windows(uint32_t rows) {
    uint16_t two[2] = {0x0180, 0x0180};
    for (uint32_t i = 0; i < 64u; i++) {
        lcd_window((uint16_t)(4u * i), (uint16_t)(rows ? 2u * i : 0u), 2, 1);
        px_begin();
        px_puts(two, 2);
        px_end();
    }
}

TH_CODE static uint32_t pr_command(uint32_t what, uint32_t kb, uint32_t *out) { // -> status
    scene_in = 0; // it writes over the live 3D
    kb = kb < 4u ? 4u : kb > 64u ? 64u : kb & ~3u;
    if (what <= 0x0Au || what == 0x30u || what == 0x31u) {
        uint32_t t0 = CYCLES();
        if (what >= 0x30u) {
            pr_windows(what == 0x30u);
        } else {
            pr_cpu(what, kb * 1024u);
        }
        *out = (CYCLES() - t0) / clk_mhz;
        return 0;
    }
    if (what >= 0x10u && what <= 0x13u) {
        uint32_t cyc = 0, bad = pr_dma(what, kb, &cyc);
        *out = cyc / clk_mhz;
        return bad;
    }
    if (what >= 0x20u && what <= 0x2Eu && (what & 7u) < 7u) {
        return pr_show(what & 7u, what & 8u, out);
    }
    return 1;
}
