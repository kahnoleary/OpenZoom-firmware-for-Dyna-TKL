# Screen MCU: what limits frame rate and 3D (analysis)

Written 2026-12-24 and brought up to date the same evening, after three changes: the display refreshes 60 times a second on the cable, the storage is divided anew, and some code left the fast memory. No optimization of the drawing has been done yet.

**Labels:** **confirmed** = read in the code or build output, or measured on the module (one module, the owner's). **inferred** = calculated or concluded. **unknown** = nobody has checked.
Files without a folder are in `firmware/screen/app/`. Line numbers are those of the working tree of this day (much of it is not committed yet).
Build used: `MENU=1 BLE=1 sh build.sh`, plus a linker map, in a scratch copy: 650,136 bytes, no warnings (image `menu_test12_local.bin`, SHA-256 starts 45b661077b1d8777).

**The three things to know first**

1. **The firmware draws no live 3D.** Everything that looks 3D is a set of pictures made on a PC and played back. Live 3D exists only in two test programs (`firmware/screen/psram_3d`, `psram_3d_fast`). One of them reached 70 pictures a second on the module.
2. **Moving pages are capped at 20 steps a second by a constant**, and the heaviest themes do not reach even that (50 to 58 ms a step).
3. **The panel refreshes 60 times a second on the cable, 47 on battery.** More cannot be seen. Even steps at 60 are 60, 30 and 20, so today's 20-step themes fit exactly once they keep their time.

## Display

**1. Controller, resolution, colours, byte order.** JD9853 (Jadard): **inferred**, strongly: the set-up opens with that chip's unlock command `DF 98 53` (`screen.c:342`), and commands and quad pixel format match its [preliminary datasheet](https://files.waveshare.com/wiki/common/Jd9853_datasheet.pdf); no chip marking was read.
320 x 172: **confirmed** (`screen.c:65-67`, on the module). Inside, the panel stands upright: 172 pixels a line, 320 lines, refreshed along our long side (`menu.h:10`, `menu_hw.h:34`): **confirmed**.
RGB565 (`3A 05`), high byte first on the wire. The display block sends 16-bit values, so a normal little-endian pixel needs no swap (`px_puts`, `screen.c:303`): **confirmed**. Backdrop photos in a theme are stored high byte first and are swapped with one instruction (`th_back_row`, `theme.h:642`): **confirmed**.

**2. Connection and clock.** Quad SPI: commands on one line, pixels on four (`ssi_quad`, `px_begin`, `screen.c:263-291`): **confirmed**.
48 MHz = 24 MB/s: the block's source is set to 96 MHz (`screen.c:172`, bit 6) and the divider to 2 (`screen.c:199`): **confirmed in the code**. It fits a measurement: one full screen sent in 8.5 ms is impossible at 24 MHz (9.2 ms). Not measured with an instrument.
Highest: 2 is the smallest divider of this block (**inferred**, DesignWare design) and 96 MHz the fastest source found. The datasheet's quad write cycle is at least 20 ns, so 50 MHz at most (section 10.3.4; the table's values are shifted in the PDF, so this reading is **inferred**). **The link already runs at its documented limit.**

**3. DMA or CPU.** **confirmed**:

| What | How it is sent | Does the CPU wait? |
|---|---|---|
| Normal pages and themes | CPU, pixel by pixel (`px_puts`) | yes, it spins on the send queue |
| One-colour areas from 64 pixels | DMA (`dma_fill`, `screen.c:1500`) | yes, but it serves the keyboard link |
| Page menu | DMA, one 172-pixel column at a time, while the CPU makes the next (`mn_send`, `menu_hw.h:70`) | only if it is early |
| 3D test programs | DMA, whole picture from PSRAM | no |

**4. Refresh signal (TE).** Wired to **PA3**, switched on by the set-up (`35 00`): **confirmed** (`menu.h:826`, `test/menu_read.py`). Only the page menu waits for it. Normal pages ignore it, so they can tear: **confirmed**.
**The refresh is a setting** (**confirmed**): `hz_task` (`screen.c:2041`) sets 60.1 a second while the keyboard has USB power and 47.1 on battery.
Our set-up table was taken over from the original firmware. The datasheet names 60 a second in its TE timing (8.3.2) and a 10 MHz clock with 5 % tolerance (8.4), but leaves the registers for the refresh as "TBD".
Another product with a JD9853 and a 172 x 320 panel uses [nearly the same table](https://github.com/lovyan03/LovyanGFX/issues/746). In register `C4`, page 0, it has shorter values where ours are long:

| | Bytes 1 to 12 of `C4` |
|---|---|
| Ours | 00 **13** A0 79 **FF FF** 16 79 0B 0A 16 82 |
| Other product | 00 **00** A0 79 **0B 0A** 16 79 0B 0A 16 82 |

These look like pauses between lines and between pictures, so the original firmware probably slowed the refresh on purpose (power, or more time to send a picture). 
**Measured on 2026-12-24 with the test build: the refresh can be set.** Bytes 5 and 6 of `C4` are empty lines around the picture; bit 7 does not count. All 12 measured settings fit within 0.01 ms:

    refresh time = 0.0370 ms x (320 + (byte 5 & 0x7F) + (byte 6 & 0x7F))

| Bytes 5, 6 | Refreshes a second |
|---|---|
| FF FF (battery, and the original firmware) | 47.1 |
| **C1 C1 (cable)** | **60.1** |
| A4 A3 | 69.1 (seen for a moment only) |

Byte 2 showed no effect between 13 and 0E. The picture itself always takes 11.8 ms; only the pause gets shorter (9.4 ms at 47, 4.8 ms at 60). The owner on 60: "Looks good, very smooth." The power it takes is not measured.


**5. Highest full-screen rate.** 110,080 bytes a picture (**calculated**):

| Limit | Time | Pictures a second |
|---|---|---|
| Link, 48 MHz x 4 lines (now and the limit) | 4.6 ms | 218 |
| CPU sends one colour (measured) | 8.5 ms | 118 |
| DMA from PSRAM, CPU at 96 MHz | at most 14.3 ms (70 a second were seen) | 70 |
| **Panel refresh (measured)** | **16.65 ms on the cable**, 21.2 on battery | **60**, 47 |

## Clocks and memory

**6. CPU clock while drawing.** 96 MHz after a self-test at start (`self_test`, `screen.c:1739`; measured 95): **confirmed**. Lower: 48 MHz while the radio starts, during uploads and flash writes, and if the self-test fails (`clk_normal`, `:1724`); 16 MHz with the display off (`:2560`); sleep between events (`cpu_idle`, `:2398`). A Bluetooth connection does not lower it.

**7. Flash and PSRAM.**

| | Mode | Measured | Faster? |
|---|---|---|---|
| Flash | 4 lines, 48 MHz (`fl_test`, `screen.c:1682`): **confirmed** | 64 KB in 3.9 ms = 17 MB/s | Clock: **unknown**, not tried. Only 2 of 16 timing settings work now, so the margin is thin |
| PSRAM (2 MB at 0x22000000) | 4 lines, 48 MHz (`ble_psram_up`, `ble_radio.h:386`): **confirmed** | CPU at 48 MHz: burst write 21.4, word write 19.1, burst read 11.6, word read 5.9 MB/s (`docs/screen-psram.md` 6) | Clock: **unknown**. CPU at 96 MHz (2026-12-25): see "The memories" under question 24 |

**For the CPU the PSRAM is about as fast to read as the flash** (eight words at a time 18.6 against 17.1 MB/s, measured at 96 MHz), but it is not cached: pixel by pixel only 3.9 MB/s. So moving pictures from flash to PSRAM helps only what reads whole rows.

**8. DMA and 2D help.** One DesignWare-type controller at 0x20020000. The code uses three channels, at most 4,095 items a block. **confirmed** on the module: RAM to display, PSRAM to display, RAM to PSRAM, PSRAM to RAM (test program `psram_3d_fast`, options ROWDMA and HOLEOPT; the image with both ran at 60 and 70 pictures a second; the photo that shows both switched on is not on record, so "both active" is **inferred**). Flash as a source: **works** (2026-12-25, 64 KB to RAM at 15.9 and to PSRAM at 14.3 MB/s, data compared).
No 2D accelerator: **confirmed absent** as far as the chip kit's drivers and the vendor's firmware show.

**9. Cache.** About 4 KB in front of the flash: **confirmed** (reading again: 2 KB 0.03 ms, 4 KB 0.2 ms, 8 KB 2.8 ms). Line length: **unknown**, 32 bytes assumed below. RAM is not cached. PSRAM looks uncached (**inferred**: the test programs need no upkeep and DMA always saw fresh data). The only upkeep is switching the cache off and on around flash writes (`FL_BEGIN`, `FL_DONE`, `screen.c:719`).

**10. Where everything is.** From the linker, menu build: **confirmed**.

| RAM | Size | Holds | Free |
|---|---|---|---|
| 0x11000000 | 4 KB | boot ROM's data | no |
| 0x11001000 | 8 KB | fast code of the menu and the Glass/Calm pages (7,536 bytes), 388 of data | **about 268 bytes** (all 8 KB in a build without the menu) |
| 0x11003000 | 11 KB | fast code (4,492), variables (5,908) | **732 bytes** (20 before the upload commands moved to flash) |
| 0x11005C00 | 1 KB | clock and flash test code | 228 bytes |
| 0x11006000 | 8 KB | stack | deepest use measured on 2026-12-25: **4,116 bytes** (menu, Bluetooth session, a theme sent over Bluetooth and over the cable); 2,324 on a theme page |
| 0x11008000 | 5.9 KB | fast code (among it the sprite loop) and radio variables | 0 |
| 0x11009728 | 10.2 KB | Bluetooth memory (at least 10 KB needed) | about 216 bytes |
| 0x1100C000 | 8 KB | notifications (4 KB) and one flash sector buffer (4 KB) | shared, see below |

**RAM is nearly full. This is the main obstacle for live 3D**, not the CPU. Three sources, all **inferred**: the menu's fast code is needed only while the menu is open, the 4 KB sector buffer only during uploads, and part of the 8 KB stack.

PSRAM: album cover below 0x22020000, three saved pictures from there to 0x22080000 (`snap.h`, `looks.h`), then **about 1.5 MB free**. Flash: since 2026-12-24 a firmware may have 2 MB (0.65 used) and one theme 9.25 MB (map: `docs/screen-update.md`). There is no heap apart from Bluetooth's.

## Renderer

**11. What the main screen is made of.** **confirmed**: a stored photo (110 KB, or 256 colours) or a computed backdrop; stored moving pictures (256 colours, 16 strengths of see-through, up to 128 x 128, up to 64 frames); drawn dots, rain and stars; text. No live 3D. No graphics library: all own code (`theme.h`, `looks.h`, `menu.h`). The vendor kit contains LVGL 7.11, not used.

**12. One step of a moving page.** **confirmed** (`pages_task`, `screen.c:2311`):

1. Keyboard messages and radio are served (`uart_rx_poll`).
2. Every 100 ms: each text of the page is made anew and drawn if it changed (`th_draw`, `theme.h:2540`).
3. If a new 50 ms step has begun (`TH_MOTION_MS`, `theme.h:113`): for each moving picture, one after the other (`th_layer_move`, `:2437`):
   1. Old and new frame are read from flash, row by row from both edges, to find the changed part (`th_spr_extent`, `:2230`), up to three times for the same row.
   2. Everything that touches this area is collected (`th_layer_gather`, `:2043`).
   3. A window is opened on the display for each band of rows (`th_rect_paint`, `:2298`; it runs from flash).
   4. In pieces of 64 pixels: backdrop from flash into a small RAM row, dots and pictures mixed over it (`th_layer_row`, `:1893`, in RAM), then `px_puts` sends it and waits.
   5. Text inside the area is drawn again.
4. About every 256 pixels the keyboard and radio are served.

There is no full-screen buffer, no double buffer and no wait for the refresh. A pixel goes from flash through 128 bytes of RAM to the display. Full-screen passes: none in a step; one at a page change, plus the texts. Exceptions: the Glass and Calm backdrop is prepared in PSRAM once and read from there (`lk_row`), and the menu sends columns by DMA.

**13. Rasterizer.** The firmware: **none**. The test program (`firmware/screen/psram_3d_fast/p3d_scenes.h`), **confirmed**:

| Feature | State |
|---|---|
| Depth | yes, 16 bits, one row at a time (640 bytes) |
| Light | per corner, with a highlight, blended across the triangle |
| Perspective | corners only, to 1/16 pixel |
| Back faces | skipped |
| Texture, perspective correction, blending, smooth edges | no. The planet scene has a calculated texture, not triangles |
| Clipping | to rows and screen edges only |
| Limits | 176 corners, 200 triangles, 64 active in a row |

**14. Triangles, textures, pixels, overdraw.** Live scenes: 0 triangles. Test torus: 336 triangles with its ring, about 160 visible, 9,900 to 13,800 pixels written, 1.0 to 1.15 times each: **confirmed** (PC count).
Themes, counted on the PC with the firmware's own code (20 s each): **confirmed as counts**.

| Theme | Pixels a step | Share of the screen | Windows a step |
|---|---|---|---|
| Cataclysm | 25,200 | 46 % | 67 |
| Shepherd Moon | 19,000 | 35 % | 26 |
| Black Hole | 13,900 | 25 % | 36 |
| Planetfall | 11,500 | 21 % | 18 |
| Piri Piri | 2,400 | 4 % | 16 |
| Synthwave | 800 | 2 % | 29 |

Overdraw is about 2 (backdrop, then a picture over it), mixed in RAM; the display gets each pixel once.

**15. Floats, 64-bit, divisions, branches.** No floating point and no library helpers in the image: **confirmed** (symbol list). The test program uses 64-bit products once per triangle.

| Loop | Disassembly | Costly parts |
|---|---|---|
| `px_puts` | 7 instructions, **14.8 cycles a pixel measured**; the wire needs 8 | the wait loop |
| Photo backdrop (`th_back_row`) | 5 instructions, about 9 cycles plus flash | reads flash 2 bytes at a time |
| 256-colour backdrop | about 12 instructions | up to 2 divisions a pixel where colours cycle |
| Moving picture (`th_layer_row`) | about 12 instructions solid, 25 mixed | 3 flash reads and 2 branches a pixel: number, strength, colour |
| Dots and trails (`th_blend`) | 3 divisions a pixel | called through a jump from RAM to flash |

**16. Redraw.** Only what changed, by box, then by row: **confirmed**. Whole page at a page change.

**17. How pictures and themes are made.** **confirmed**. Scenes: Blender or Python scripts in `tools/render_*.py` make the PNG files in `pc-app/openzoom_app/assets`. The PC app (`screentheme.py`, `design_*.py`) packs them into a theme file (OZT1) and sends it to the screen. Animations: OZA1 (`docs/screen-animation-format.md`). Built-in art: `gen_sysimg.py` and the C headers. Test models: `gen_tables.py`. There is no converter for 3D models.

## System

**18. Toolchain.** arm-none-eabi-gcc 15.2.0, `-mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror`, one source file (`build.sh:28`): **confirmed**. `-O2` only for marked functions (`TH_HOT`, `MN_HOT`, `LK_FAST`, `OZW_HOT`). In RAM: the two pixel loops, `px_puts`, menu and Glass/Calm loops, flash writers, clock test. From flash: `th_rect_paint`, the changed-row search, collecting, text, radio service. Code in RAM runs at 1 cycle an instruction, from flash at 1.8 to 2.7: measured.

**19. What competes.** **confirmed**: no operating system. Interrupts: keyboard link (highest, 0x00) and radio (0x80) (`ble_radio.h:717`); the timer only ends sleep. The radio's main work runs in the main loop, `ble_service` (`ble_radio.h:1046`), at most every 0.5 ms and needed "at least every few milliseconds" (`docs/screen-bluetooth.md` 8.13). One pass takes 12 to 19 us on average and at most 74 us without a connection; with one, 8 of 16,600 to 20,700 passes took over 1 ms, the longest 3.0 ms (measured 2026-12-25). Drawing must keep calling `uart_rx_poll`.

**20. Data from outside.** The keyboard sends checked messages over a serial link (0x35 status with Caps Lock on change, 0x38 time, 0x32 display on or off, 0x39 page keys, 0x70 to 0x7B values, texts, spectrum); the PC app can send most of them over Bluetooth: **confirmed** (`handle_frame`, `docs/protocol-specs.md`). They are handled between pieces of a drawing, never inside one, and mostly set marks for the next look (every 100 ms). So **Caps Lock can show up to 100 ms late, plus one step**: **inferred**. The album cover is drawn at once and can delay a step. The spectrum comes about 20 times a second. Time per message: **unknown**.

**21. Measuring and tests.** **confirmed**: a measuring build (`PERF=1`, `perf.h`, read by `test/perf_read.py`) splits a step into composing, sending, waiting and radio, and shows stack use. It was run on the module on 2026-12-24 (question 24). The normal firmware answers `0x78 00 F5` (step time) and `F4` (single parts). On the PC: `test/motion_replay.c` runs the real drawing code and proves that a change draws the same picture; `test/menu_host.c`, `step_host.c`, `theme_host.c`, `test_speed.py`; `psram_3d_fast/host_render.c` for the 3D test. No debug port in use.

**22. Flashing and recovery.** **confirmed**: `tools/screenwrite.py IMAGE` over the keyboard's USB cable, about 70 s (`docs/screen-update.md`). A new firmware goes into a spare flash area first and is copied after its checksum is right. The chip's own boot program listens for about 30 ms after each start, so the keyboard can always write the screen again, also after a firmware that hangs. The app makes a full 16 MB backup before the first write.

**23. Vendor code and licences.** **confirmed**: the project is GPL-3.0-or-later. The image holds no vendor code. It calls routines in the chip's ROM by address. The chip kit has no licence: facts from it may be used, its code and text may not. The radio's settings come from the user's own module and are never published. Fonts: Ubuntu Font Licence and OFL. Weather icons: CC BY 4.0 (`THIRD_PARTY.md`).

## Conclusions

**24. Where the time goes. Measured on 2026-12-24** with the measuring build (`perf_read.py 20 --parts`), on the cable, 96 MHz, the owner's *Black Hole* theme:

| Part of a step | Time | Share |
|---|---|---|
| Composing the picture | 53.0 ms | 87 % |
| Sending, by the CPU | 5.3 ms | 9 % |
| Keyboard and radio | 2.4 ms | 4 % |
| **A step** | **60.6 ms**, slowest 72.3: 16.3 steps a second, processor awake 99 % | |

Then the same with the slow flash setting (`0x78 00 F4 06 00`): 299 ms a step. 64 KB of flash take 22.3 ms in that setting and 3.8 ms in the normal one, so a step reads about 825 KB of flash (**calculated** from the two), and **about 49 of its 61 ms are waiting for flash: 80 %**. *Cataclysm* gives the same picture from older measurements (235 and 58 ms): about 630 KB, 37 ms.

What is read: on the PC the real drawing code was run against a model of a 4 KB cache. The theme's pictures explain 7 ms (*Black Hole* with default options) to 14 ms (*Cataclysm*). **The rest is most likely the drawing code itself** (**inferred**): it runs from flash, and the pictures keep pushing it out of the small cache. The page menu had the same problem: 64 ms a frame with code and letters in flash, 24.5 ms after they moved to RAM and further work (`docs/ux-screen-menus.md`: measured).

**Measured on 2026-12-25** (`test/stage1.py`, cable, 96 MHz): one image runs the same drawing code from flash or from RAM. Mean ms of a step:

| Theme | Code in | Step | Slowest | Search | Collect | Mix | Text | Rest | Send | Link, radio |
|---|---|---|---|---|---|---|---|---|---|---|
| *Black Hole*, the owner's | flash | 61.5 | 68.3 | 22.3 | 5.7 | 18.7 | 1.8 | 5.6 | 5.1 | 2.4 |
| | RAM | **49.3** | 50.9 | 19.3 | 2.7 | 17.8 | 0.7 | 2.0 | 5.1 | 1.7 |
| *Black Hole*, built-in | flash | 32.7 | 35.8 | 9.5 | 2.7 | 9.1 | 4.5 | 2.6 | 2.9 | 1.4 |
| | RAM | **25.9** | 27.9 | 7.9 | 1.3 | 8.7 | 3.2 | 0.9 | 2.8 | 1.1 |
| *Cataclysm*, built-in | flash | 67.7 | 74.6 | 22.3 | 7.1 | 18.5 | 5.3 | 6.5 | 5.3 | 2.7 |
| | RAM | **53.3** | 56.8 | 19.3 | 3.5 | 17.6 | 3.5 | 2.2 | 5.3 | 1.9 |

**The guess was only partly right.** Code in flash costs 7 to 14 ms a step, about a fifth, not 40 to 60 %. The two largest parts, search and mix, stay almost as they were. Both still wait for data: with the slow flash setting and the code in RAM they grow to 64 and 63 ms (the owner's theme). The "49 of 61 ms are waiting" above is therefore too high. On the PC a step of the built-in *Black Hole* reads 25 KB of picture to find what changed and 16 KB to mix it. Why mixing waits longer than its pictures explain is **unknown** (palettes and the backdrop are the candidates).

With a Bluetooth session a step takes 0.4 to 0.8 ms longer. In the first 8 s after connecting the theme stood still for about half the time, with both themes: cause **unknown**.

**Stage 2, measured on 2026-12-25** (same script with `--compare`): what changes is searched once and kept in the PSRAM, the photo is read only where the picture above lets it through, and the menu and the themes share the fast 8 KB. The pictures are the same pixel for pixel (PC replay of 71 themes).

| Theme, built-in | Step before | Step now | Slowest before | Slowest now | Awake before | Awake now | Search | Mix |
|---|---|---|---|---|---|---|---|---|
| *Black Hole* | 32.7 | **14.5** | 35.8 | **16.4** | 68 % | **34 %** | 9.5 to 0.7 | 9.1 to 5.8 |
| *Cataclysm* | 67.7 | **30.1** | 74.6 | **31.9** | 99 % | **64 %** | 22.3 to 2.6 | 18.5 to 12.2 |
| *Cataclysm*, Bluetooth | | 30.3 | | 32.1 | | 65 % | | |

Both hold 20.0 steps a second, *Cataclysm* reached about 15 before. In the first step round, while the changes are searched, *Cataclysm* takes 32.3 ms, slowest 38.0. Stack: at most 2,128 of 8,192 bytes. A window cost of 8 or 16 pixels instead of 32 changes less than 0.5 ms: left at 32. *Event Horizon* (its picture travels) gains nothing from the two options: 8.2 ms a step. The pause after a Bluetooth connection is still there: 8.3 steps a second in the first 8 s, cause **unknown**. The owner's own *Black Hole* has not been measured with Stage 2.

**The memories**, 64 KB each, CPU at 96 MHz, MB/s: CPU reads PSRAM by eight words 18.6, by words 11.8, by pixels 3.9, by bytes 2.3; writes 21.4 in every size, but 6.0 when each pixel is on another line of the panel. DMA: PSRAM to RAM 13.8, RAM to PSRAM 21.4. A whole screen by DMA takes 4.6 ms from RAM and **9.5 ms from PSRAM** (11.1 to 17.6 while the CPU uses the PSRAM too, 9.5 while it reads flash). A window costs 8 us, 11 with a new row.

Order of the bottlenecks before that measurement:

| | Bottleneck | Share of a step |
|---|---|---|
| 1 | Drawing code fetched from flash again and again | 40 to 60 % (inferred) |
| 2 | Picture data read from flash, much of it only to search for changes | 12 to 25 % (inferred) |
| 3 | Mixing and calculating | about 15 % |
| 4 | The CPU sends the pixels and waits | 9 % (measured) |
| 5 | Drawing far more than changes: *Black Hole* changes 4,500 pixels a step and draws 14,000; *Cataclysm* 9,700 and 25,000 (PC count) | inside 1 to 4 |

Also measured: stack 1,272 of 8,192 bytes (theme page, no menu in this build); one full screen sent by the CPU 10.3 ms; the photo backdrop 23.8 ms. The radio's memory shows as completely used (9,724 of 9,724 bytes): either true at its start or the mark is not reliable: **unknown**.

Two limits are not in this list because they are not drawing time: the fixed 50 ms step, and no wait for the refresh (tearing).

For live 3D the order is different (**inferred** from the test program): RAM first, then the PSRAM's speed (110 KB written and read: 14.6 of 16.65 ms), then the triangles (5 to 8 ms for the torus at 96 MHz).

**25. Most visible quality for the cost** (**inferred**):

1. **Smooth, tear-free motion**: make a row in RAM while the DMA sends the one before, keep the hot code out of flash, store the changed rows in the theme, and step with the refresh (20 for old themes, up to 60 for new ones) instead of every 50 ms. Pictures stay the same; every theme gains.
2. **One live 3D object in a rendered scene**: detailed backdrop from the PC with its depth, and in a window of about 160 x 160 a live object of some 200 triangles with a metal, glass or ice look from a small reflection picture. Such a window is under half a screen of pixels, so 30 a second looks safe; 60 needs a smaller window (about 128 x 128) or a faster loop than estimated. It needs 4 to 7 KB of RAM.
3. **Live light on stored objects**: store for each pixel which way the surface faces (one of about 250 directions) instead of its colour, and work out one table of 250 colours per step. A highlight or a reflection then travels over a detailed metal or ice object, at about the drawing cost of a normal moving picture and with one frame instead of 64. It needs 0.5 to 1 KB of RAM for the table.

Already done, so not worth proposing: dithering. Backdrops, 256-colour moving pictures and computed gradients all have it (`screentheme.py`: `picture`, `_even_shades`; `theme.h:531`).

## Budgets at 96 MHz

| Pictures a second | Cycles a picture | Cycles a pixel, full screen | Cycles a pixel, 160 x 160 window |
|---|---|---|---|
| 23.5 | 4.09 million | 74 | 160 |
| 30 | 3.20 million | 58 | 125 |
| 47 | 2.04 million | 37 | 80 |
| **60 (the cable's refresh)** | 1.60 million | 29 | 62 |

## The owner's answers (2026-12-24)

A detailed picture from the PC with one live 3D object in it. Both speed and detail. Today's themes look exactly the same, only smoother. The clock page first, with Coloured glass and The street as the goal, then the heavy themes. Full speed on the cable, at most today's use on battery. No debug probe: everything is measured over the keyboard cable.
The prompt made from this: [screen-mcu-optimization-prompt.md](screen-mcu-optimization-prompt.md).

## What is still unknown

| Unknown | Changes | How to find out |
|---|---|---|
| ~~Why the theme pauses for some seconds after a Bluetooth connection~~ **found 2026-12-25**: a banner "BLE LINK OK" stayed for 5 s, and the page stands still under a banner. It is gone, like the ones at the start | smoothness | read in `ble_radio.h`; to be seen on the module |
| Power the display takes at 60 | whether battery may use it too | not measurable over the cable; a day on battery with each setting |
