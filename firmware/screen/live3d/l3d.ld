/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Added to app/screen_ble.ld by the tournament build (l3d.h): two groups of code that take turns in the 8 KB at 0x11001000, and the renderer's variables at 0x1100D000. */
SECTIONS {
    OVERLAY 0x11001000 : AT(ALIGN(LOADADDR(.far) + SIZEOF(.far), 16)) {
        .l3a { *(.l3a.text*) *(.l3a.data*) . = ALIGN(4); }
        .l3b { *(.l3b.text*) *(.l3b.data*) . = ALIGN(4); }
    }
    __l3_start = ADDR(.l3a);
    ASSERT(SIZEOF(.l3a) <= 0x2000 && SIZEOF(.l3b) <= 0x2000, "the 8 KB are too small")
    ASSERT(SIZEOF(.low) == 0, "the 8 KB are in use")
    .l3d_bss 0x1100D000 (NOLOAD) : { *(.l3d_bss*) }
    ASSERT(SIZEOF(.l3d_bss) <= 0x1000, "the 4 KB are too small")
}
INSERT AFTER .bss;
