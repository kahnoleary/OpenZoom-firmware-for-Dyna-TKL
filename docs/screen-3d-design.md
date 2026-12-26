# Live 3D on the screen: limits and designs (step 1)

The first study. What was built from it: [screen-3d-architecture.md](screen-3d-architecture.md).

Written 2026-12-25. **measured** = on the module. **calculated** = instructions counted with ARM's timing rules, or work counted on the PC. **estimated** = the rest. Nothing here has run on the module yet, except the old torus.

Sources: ARM Cortex-M3 Technical Reference Manual DDI 0337H, section 3.3 (cycles, load/store pairing); the disassembly of `psram_3d_fast_all.elf`; its PC work counter (`host_render.c count`); memory speeds from `docs/screen-mcu-analysis.md`; ideas from Michael Abrash's *Graphics Programming Black Book* (chapters 56, 57, 67 to 70), Fabian Giesen's *Triangle rasterization in practice* and Paul Nettle's note on Unreal's texture offsets (flipcode). Chris Hecker's articles could not be opened. Ideas only, no code taken.

## Where the old torus spends its time (calculated)

Average picture: 12,025 pixels in 2,050 pieces of a row ("spans"), 159 visible triangles of 336, 170 corners. **A span is only 5.9 pixels long, so the work per span weighs as much as the pixels.**

| Part | Cycles each | Cycles a drawn pixel |
|---|---|---|
| Inner loop: depth test, colour table, two pointers, branch | 18 to 20 a pixel | 19 |
| Span: load and step 4 edge values, two 64-bit products, clip, time measurement | about 125 | 21 |
| Clearing colour and depth rows, whole screen | 105,000 a picture | 9 |
| Triangle start: 4 divisions, 64-bit slopes | about 350 | 5 |
| Triangle test and sorting | 116 a tested triangle | 3 |
| Corners: turn, project, light | 217 | 3 |
| **Total** | | **about 60 = 7.5 ms** (measured: 5 to 8 ms) |

## The least each part can cost (calculated, memory without waiting)

| Part | How | Least |
|---|---|---|
| Reflection pixel | both coordinates in one register; `and`, `add`, `adds` per pixel, then loads and stores in pairs: 11 cycles for two pixels | **5.5** a pixel |
| the same, if code and data share one memory port | 8 words of code + 4 accesses for two pixels | **6** a pixel |
| Stored-picture pixel | one word holds two table numbers: 9 cycles for two pixels | **4.5** a pixel |
| Span | edges carry x only and serve both neighbours; texture start = row value + x * step, one `MLA` for both coordinates | 28 to 35 a span |
| Triangle | one shared division, 4 gradients | about 120 |
| Edge | one reciprocal from a table, one product | about 35 |
| Corner | turn, project, reflection position | about 110 |

Which of the two pixel figures holds is **unknown**: it depends on whether code and data can lie in separate memory banks. That is the first question for the tournament image.
The softening of enlarged texture pixels (2 x 2 offsets) costs **nothing** per pixel: in a loop that draws two pixels, the offsets go into the two alternating steps.

100 visible triangles, 10,000 pixels, about 1,400 spans, in cycles a pixel: pixels 6 to 7.5, spans 4.5, triangles and edges 1.7, corners 0.9, back-face test 0.5, smooth outline 1.1, starting the transfers 1.6. **Together 16 to 18.** So 20 is realistic. 14 needs longer spans (larger triangles), not a faster inner loop.

Bus time for a window of 160 x 160 (calculated from measured speeds): backdrop from PSRAM 3.7 ms, to the display 2.1 ms, both beside the processor's work. 60 pictures a second leave 16.6 ms.

## Picture quality (PC preview, 160 x 160)

![Designs](images/screen-3d-designs.png)

Error and flicker against the ideal, of 255, lower is better. Flicker: 8 pictures, a third of a degree apart.

| | Ring: error | Ring: flicker | Crystal: error | Crystal: flicker |
|---|---|---|---|---|
| **A** live triangles, 32 x 32 reflection | 13.5 | 5.7 | 2.9 | 1.5 |
| **B** stored picture, live light, 5 + 5 bits of direction | 22.0 | 8.8 | 7.1 | 2.5 |
| B with 250 directions | 23.4 | 9.1 | 7.2 | 2.9 |
| **C** live triangles with stored directions | 25.8 | 7.8 | 9.2 | 3.5 |

The preview calculates in floating point and takes perfect edges, so the firmware can only come close to it. B's error comes mostly from the pose: it shows the nearest of 64 stored ones. The ring in A has 20 x 8 parts; its corners can be seen at the top right and in the hole.

## Designs

**A. Live triangles.** Turns freely to any angle. Metal and ice from the reflection picture, glass from a small bent copy of the backdrop with the same loop.
**B. Stored picture, live light.** The PC stores 64 poses; each pixel holds which way the surface faces. Each picture, 1,024 colours are worked out anew, so light and reflections move smoothly. Unlimited detail and round outlines, but the shape itself turns in steps of 5.6 degrees and only the stored way round.
**C. Live triangles with stored directions.** Tried and rejected: grainy on everything round.
**A + B. One set of line buffers, one reflection table, two kinds of object.** A for what must react and turn, B for detailed things.

| | A | B | A + B |
|---|---|---|---|
| Cycles a pixel, all included (estimated) | 16 to 18 | 9 to 11 | by object |
| 10,000 pixels (estimated) | 1.7 to 1.9 ms | 0.9 to 1.1 ms | |
| RAM (estimated) | 7.0 KB | 4.6 KB | 7.0 KB, one kind of object at a time |
| Flash per object | 2 to 4 KB | 1 to 1.3 MB | |
| Free rotation, reacts live | yes | light only | yes |
| Detail | about 100 to 200 triangles | as rendered | both |

RAM of A: reflection 2,048, code 1,900, three lines 960, corners 640, active edges and triangles 860, lists 560.

**Recommended: A + B, with A built first.** B then adds about 300 bytes of code.

## Risks

- **RAM.** The 8 KB shared by the menu and the moving themes (branch `screen-smooth-themes`) is the natural place. A page with live 3D could then not also have the themes' fast code there, so its stored animations would run from flash, 7 to 14 ms a step slower for the heaviest themes (measured). The 4 KB upload buffer is the other candidate.
- The old cost model was 1.5 to 1.7 times too fast on the module. The figures above need the tournament image before anyone relies on them.
- Objects that cover themselves (a ring) need a drawing order: prepared offline for A, free of charge for B.
- 32 x 32 reflections show grain in the highlights. 64 x 64 would take 8 KB, or 4 KB with 8 bits and a second lookup.

## What the Nintendo 64 manuals add

Read in December 2026: the [online manuals on ultra64.ca](https://ultra64.ca/files/documentation/online-manuals/man/). Ideas only, no text or code taken.

| Idea there | Here |
| --- | --- |
| Its "bilinear" filter mixes [three texels, not four](https://ultra64.ca/files/documentation/online-manuals/man/n64man/gdp/gDPSetTextureFilter.html), and it [advises to soften hard edges in the texture beforehand](https://ultra64.ca/files/documentation/online-manuals/man/pro-man/pro14/14-01.html) | three texels are as good as four on our objects (screen-3d-results.md): to be written and timed |
| [Outer edges are softened after drawing](https://ultra64.ca/files/documentation/online-manuals/man/pro-man/pro15/15-06.html), from a stored coverage in 8 steps and the neighbours' colours | each outline pixel would be mixed once a line, not once a face: to be tried |
| [A coverage mask per pixel, in which neighbours of one surface complete each other](https://ultra64.ca/files/documentation/online-manuals/man/pro-man/pro15/15-03.html) | could soften inner edges too |
| [Nearly sorted lists sort almost for free: start from the last picture's order](https://ultra64.ca/files/documentation/online-manuals/man/pro-man/pro24/24-05.html) | the ring's faces: at most the sorting part of 23,000 cycles |
| Its fastest microcode [leaves out clipping, lighting and perspective in textures, and simplifies the slopes of edges, which tears surfaces apart](https://ultra64.ca/files/documentation/online-manuals/man/n64man/ucode/gspTurbo3D.html) | we leave out the same three, but keep exact edges |
| [Reflection from the normal's direction, in a round 32 x 32 picture](https://ultra64.ca/files/documentation/online-manuals/man/pro-man/pro11/11-07.html) | what we do already |

It says nothing about fast loops on an ordinary processor: a separate chip fills the pixels there.
