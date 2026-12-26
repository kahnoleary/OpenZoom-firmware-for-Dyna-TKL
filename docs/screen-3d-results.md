# Live 3D on the small screen: results

Scoreboard of the renderer in [screen-3d-design.md](screen-3d-design.md). Every number says where it comes from:
**measured** on the module, **calculated** with ARM's cycle tables by our simulator (`live3d/host/m3sim.py`, memory that never waits), or **estimated**.

Test objects: a chrome ring (224 triangles, 109 seen on average, about 8,300 pixels, 1,625 spans; since round 2 drawn as 112 four-cornered faces, 58 seen, 1,087 spans) and an ice crystal (28 triangles, 12 seen, about 6,300
pixels, 527 spans), 160 x 160, four poses each. "Error" is the root mean square distance to a 36 times supersampled ideal picture, 0 to 255, over 24 poses;
"flicker" is the same for the change between two pictures of a very slow turn.

## How it is checked

| Step | What it proves |
| --- | --- |
| `sh live3d/host/build.sh FOLDER` | the C renderer against the ideal picture; every loop and the whole renderer as the module's machine code, in the simulator, pixel for pixel the same as the C code on the PC |
| `python live3d/host/simulate_image.py screen_l3d_local.elf ...` | the finished firmware's own test commands and its picture on the display, in the simulator |
| `python app/test/l3d_read.py` | the same tests on the module, timed with its cycle counter; the pixels are compared with the PC's by a checksum |

## Whole picture (calculated)

| Version | Ring, cycles a pixel | Crystal, cycles a pixel | Error ring / crystal | Kept |
| --- | --- | --- | --- | --- |
| 1. First C version | 49.6 | 27.8 | 16.84 / 8.07 | no |
| 2. Short format for the picture coordinates, spans in assembly, everything else through C | 53.6 | 27.1 | 16.86 / 7.94 | no: leaving the assembly for each outline or change cost 195 cycles |
| 3. Changes filed by line, outline ramps worked out once, a whole line stays in the assembly | 39.7 | 21.3 | same pixels as 2 but for a few at the outline | |
| 4. Start of a triangle with fewer long products | **38.4** (3.30 ms) | **21.1** (1.38 ms) | 16.86 / 7.94, flicker 5.15 / 2.89 | round 1 |
| 4, all in C | 47.5 | 25.0 | the same pixels | as the readable version |

Round 2. The last two columns of cycles are the forecast for the module, with the rule of its one RAM port that round 1 found (it came out 6 to 8 % too low there):

| Version | Ring | Crystal | Ring, forecast | Crystal, forecast | Error ring / crystal | Kept |
| --- | --- | --- | --- | --- | --- | --- |
| 4. Round 1 | 38.4 | 21.1 | 46.9 | 26.0 | 16.86 / 7.94 | |
| 5. Corners and faces in two words each | 38.1 | 21.1 | 45.8 | 25.8 | same pixels | yes: 1 to 2 % |
| 6. Faces with four corners, one gradient along the diagonals | 33.8 | 21.7 | 40.9 | 26.6 | 17.14 / 7.92, flicker 5.52 / 2.89 | yes |
| 7. Outline split into ramp, middle, ramp, in C | 33.0 | 21.0 | 39.8 | 25.6 | same pixels as 6 | as the readable version |
| 8. The same inside the assembly walker | 29.2 | 18.1 | 35.5 | 22.3 | same pixels as 6 | yes |
| 9. Hidden corners get no reflection, corners in 8 bytes instead of 10 | 29.6 | 18.1 | 36.0 | 22.4 | 17.14 / 7.90, flicker 5.53 / 2.82 | yes: slower by the tables, but 7,000 cycles leave the slow flash |
| **10. Pixels in pairs, eight a round, instead of 32 unrolled** | **29.9** | **18.0** | **36.3** | **22.5** | same pixels as 9 | yes, 460 bytes smaller; both are in the image, the module decides |

Two mistakes found by looking at the pictures and by drawing 20,000 poses: a face that had to be split drew its second half from the first half's line on (a streak
above the ring), and plain triangles got an outline on every side. In 20,000 poses nothing is drawn outside the object now, and nothing is dropped
(at most 65 faces seen, 25 on a line).

Target: 20 (stretch 14) with about 100 triangles over 10,000 pixels. The ring has spans of 5 pixels on average, and a span costs 57 cycles before its first
pixel; that, not the pixels, is what keeps it from the target (round 1; 7.5 pixels a span since round 2).

Where the cycles went in round 1, a pixel: ring: spans 16.8, outline 9.0, starting triangles 8.3, faces 2.6, corners 1.8. Crystal: spans 8.7, outline 8.0, starting 2.2,
corners 1.7, faces 0.4.

## Inner loops (calculated; cycles for a span, without the call)

| Loop | Bytes | 1 px | 3 | 6 | 12 | 31 | A pixel | |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| c | 124 | 32 | 61 | 97 | 157 | 341 | 9.8 | exact coordinates, C |
| c4 | 268 | 55 | 82 | 120 | 180 | 330 | 8.3 | the same, four at a time, words written |
| pair | 74 | 27 | 41 | 73 | 127 | 293 | 9.0 | the same in assembly, loads and stores in pairs |
| jump | 672 | 36 | 50 | 71 | 113 | 246 | 7.0 | the same, 32 pixels unrolled, entered in the middle |
| short_c | 142 | 35 | 68 | 101 | 155 | 320 | 8.8 | one coordinate with 5 bits behind the point, C |
| **short** | 624 | 43 | 55 | 73 | 109 | 223 | **6.0** | the same, unrolled. In use (`r3d_walk.h`) |
| short2 | 624 | 43 | 55 | 73 | 109 | 223 | 6.0 | another order: the module has to say whether it matters |
| short_pair | 94 | 35 | 47 | 76 | 124 | 271 | 8.0 | small |
| short_eight | 232 | 39 | 51 | 80 | 109 | 226 | 6.0 | a third of the size for almost the same speed |
| b_c | 24 | 11 | 29 | 56 | 110 | 281 | 9.0 | design B, C |
| **b** | 84 | 29 | 47 | 54 | 80 | 183 | **5.0** | design B, four pixels a round |
| b_word | 78 | 29 | 47 | 55 | 83 | 190 | 5.3 | with words: slower by the tables, fewer accesses to the RAM |

If code and data share one port of the RAM (they do, see below), no loop can be faster than its number of accesses: 7.2 for `short`, 6.5 for `b`, 5.2 for `b_word`. The tournament
runs each loop with the reflection and the line in another RAM to find out.

## RAM (of the tournament's build)

| What | Round 1 | Round 2 |
| --- | --- | --- |
| code that runs for lines and faces, without the versions in C | 3,232 | 2,968 |
| variables | 3,364 | 3,172 |
| reflection | 2,048 | 2,048 |
| three lines for the display | 960 | 960 |
| together | 9,604 | 9,148 |

That is **8.9 KB, still over the 7 KB aimed at**. Finding corners and faces runs from the flash.

## Measured on the module, round 1 (2026-12-25, 96 MHz, over the cable)

All 52 loop tests and 24 picture tests drew exactly the pixels of the PC, with Bluetooth connected too.

| Whole picture, cycles a pixel, average of four poses | Ring | Crystal |
| --- | --- | --- |
| all in C | 64.6 | 33.4 |
| assembly | 50.2 | 27.8 |
| same, while a DMA works | 51.9 | 28.6 |
| assembly, Bluetooth connected | 50.3 | 27.8 |
| slowest single picture, assembly, ms | 4.63 | 2.01 |

| Parts, cycles a picture | Corners | Faces | Starting triangles | Spans and outline |
| --- | --- | --- | --- | --- |
| ring | 24419 | 40580 | 86374 | 262676 |
| crystal | 16010 | 5554 | 14092 | 138841 |

| On the display, 160 x 160, at every refresh | Drawing, ms (longest) | First to last line sent, ms (longest) | With Bluetooth: drawing |
| --- | --- | --- | --- |
| ring | 4.57 (4.97) | 5.66 (5.90) | 4.59 (4.99) |
| crystal | 1.91 (2.23) | 4.37 (4.50) | 1.92 (2.24) |

This build runs the display at 47 refreshes a second (21.2 ms apart); 60 needs the menu build's setting. The "30 a second" test ran at about 24, because it waits for a refresh for 20 ms only.

| Loop, measured cycles | 1 px | 3 | 6 | 12 | 31 | A pixel |
| --- | --- | --- | --- | --- | --- | --- |
| c | 36 | 75 | 122 | 200 | 439 | 12.6 |
| c4 | 64 | 95 | 147 | 222 | 415 | 10.2 |
| pair | 31 | 49 | 83 | 143 | 329 | 9.8 |
| jump | 41 | 58 | 83 | 134 | 296 | 8.5 |
| short_c | 39 | 82 | 134 | 215 | 460 | 12.9 |
| short | 48 | 64 | 88 | 136 | 288 | 8.0 |
| short2 | 50 | 66 | 90 | 138 | 290 | 8.0 |
| short_pair | 38 | 54 | 88 | 145 | 320 | 9.2 |
| short_eight | 41 | 58 | 92 | 130 | 271 | 7.4 |
| b_c | 18 | 44 | 83 | 161 | 408 | 13.0 |
| b | 36 | 66 | 80 | 115 | 275 | 8.4 |
| b_word | 36 | 64 | 72 | 104 | 248 | 7.6 |

**The RAM has one port.** The numbers are the same whichever RAM holds the reflection and the line, and a loop takes about a cycle for each word of its code plus two for
each load or store. So the loops with the fewest accesses and the shortest code win, not those with the fewest instructions: `short_eight` beats `short` on long
spans at a third of the size, and `b_word` beats `b`. The simulator knows this rule now (`port` in `m3sim.py`): over the 60 measured loop times it is 2.7 % too high on average,
26 % at worst (`b` with 12 pixels); whole pictures come out 6 to 8 % too low, mostly because corners and faces run from the flash.

## Measured on the module, round 2 (2026-12-25, 96 MHz, over the cable)

All 24 picture tests drew exactly the pixels of the PC, with Bluetooth connected too.

| Whole picture, cycles a pixel, average of four poses | Ring | Crystal | Round 1 |
| --- | --- | --- | --- |
| **assembly, 8 a round** | **35.9** | **22.3** | 50.2 / 27.8 |
| assembly, 32 unrolled | 36.3 | 22.8 | loses: longer and slower, removed next round |
| 8 a round, while a DMA works | 37.0 | 23.0 | 51.9 / 28.6 |
| 8 a round, Bluetooth connected | 35.9 | 22.3 | 50.3 / 27.8 |
| slowest single picture, ms | 3.26 | 1.56 | 4.63 / 2.01 |

| Parts, cycles a picture | Corners | Faces | Starting faces | Spans and outline |
| --- | --- | --- | --- | --- |
| ring | 10,628 | 22,938 | 85,809 | 177,058 |
| crystal | 8,856 | 6,572 | 24,602 | 99,596 |

| On the display, 160 x 160, at each of 60 refreshes a second | Drawing, ms (longest) | First to last line sent, ms (longest) | With Bluetooth: drawing |
| --- | --- | --- | --- |
| ring | 3.32 (3.87) | 5.09 (5.53) | 3.33 (3.88) |
| crystal | 1.55 (1.88) | 4.43 (4.55) | 1.56 (1.89) |

No refresh was missed in 512 pictures (longest time between two: 16.7 ms). The forecast was right within 1 % on average. Starting faces did not get cheaper for the
ring although there are half as many: the reflection of a corner is worked out there now, from data in the slow flash. That is the next thing to look at, after the spans.

## Texture filtering (PC, 24 poses; the cost is estimated until the loops exist)

![Ideal, now, trilinear, two points averaged, bigger picture](images/screen-3d-filter.png)

"Flicker" is the noise while the object turns very slowly.

| Way | Reads a pixel | Ring: error, flicker | Crystal: error, flicker | Extra RAM |
| --- | --- | --- | --- | --- |
| now: one texel, places moved in a 2 x 2 pattern | 1 | 17.09, 5.25 | 8.06, 2.85 | |
| nearest of four picture sizes, with the pattern | 1 | 17.08, 5.32 | 8.06, 2.85 | 672 |
| "dithered" trilinear: pattern picks place and size | 1 | 17.05, 5.32 | 8.06, 2.85 | 672 |
| two texels averaged | 2 | 15.54, 4.14 | 7.32, 2.47 | |
| 64 x 64 picture, smoothed beforehand, with the pattern | 1 | 15.38, 3.78 | 7.20, 2.42 | 6,144 |
| three texels, as the Nintendo 64 | 3 | 15.26, 3.05 | 7.15, 2.19 | |
| bilinear | 4 | 15.16, 2.99 | 7.03, 2.18 | |
| trilinear | 8 | 15.02, 2.96 | 7.03, 2.18 | 672 |

Trilinear is bilinear plus a mix of two picture sizes. The second half does next to nothing here: the reflection is shrunk on only about 12 % of the ring's pixels and on
none of the crystal's. The first half does: 43 % less flicker on the ring, 24 % on the crystal, and no dots. So the "bi" half is what round 3 builds.

## Round 3: smooth reflections

![Ideal, round 2, round 3, round 3 from the finished firmware](images/screen-3d-round3.png)

Three texels are mixed for every second pixel only, and the pixels between are the average of their neighbours. That is as calm as mixing four for each pixel, for about half
the work. Faces that show no strong contrast (a map of 8 x 8 bits for each reflection picture says so) keep the quick way.

| Version | Ring, forecast cycles a pixel | Crystal | Ring: error, flicker | Crystal: error, flicker | Kept |
| --- | --- | --- | --- | --- | --- |
| round 2, measured | 35.9 | 22.3 | 17.14, 5.53 | 7.90, 2.82 | |
| smooth everywhere | 62.3 | 43.0 | 15.11, 3.29 (limit 40) | 7.26, 2.19 (limit 40) | in the image, to compare |
| smooth where neighbours differ by 64 of 255, first version | 62.1 | 37.1 | 15.13, 3.32 | 7.28, 2.19 | no |
| the same, a short way for smooth spans without an outline | 58.8 | 35.6 | same pixels | same pixels | yes |
| **limit 160 for the ring, 90 for the crystal** | **54.5** | **33.1** | **15.23, 3.51** | **7.33, 2.21** | yes |
| smooth nowhere (the outline's new way costs more, see below) | 40.9 | 25.0 | | | in the image, to compare |

Against round 2: 37 % less flicker on the ring, 22 % on the crystal, for about half as much drawing time again. **This moves away from the target of 20 cycles a pixel**; it buys
picture quality. The largest costs now are the mixing itself, about 38 cycles each time, and 100 or so for a short smooth span with an outline.

Tried or worked out, and not taken:

| Idea | Why not |
| --- | --- |
| 64 x 64 picture with 256 colours, smoothed beforehand | only about 3 cycles a pixel dearer than round 2 (estimated), flicker 3.80 and 2.42; but 2.5 KB more RAM, which does not fit into the 8 KB together with the code |
| the colours spread over 32 bits beforehand | saves about 3 cycles a pixel (estimated), costs 2 KB |
| two texels averaged | flicker 4.14 and 2.47 |
| starting faces | looked at instruction by instruction: 2 % at most to be had without rewriting it in assembly |

The outline is mixed after the span has been drawn, from a copy of what was there, so that smooth and quick spans share it. On quick spans that costs about 4 cycles a pixel
more on the ring than round 2's way.

20,000 poses for each object: nothing dropped, no pixel outside the object. RAM: code 3,112, variables 3,172, reflection 2,114, three lines 960 = 9,358 bytes (9.1 KB), and 90 bytes more stack.

### Measured on the module, round 3 (2026-12-25, 96 MHz, over the cable)

All picture tests drew exactly the pixels of the PC, with Bluetooth connected too.

| Whole picture, cycles a pixel, average of four poses | Ring | Crystal |
| --- | --- | --- |
| **smooth where there is contrast** | **54.4** | **33.9** |
| smooth nowhere | 39.7 | 24.8 |
| smooth everywhere | 62.6 | 45.0 |
| where there is contrast, while a DMA works | 56.2 | 35.0 |
| where there is contrast, Bluetooth connected | 54.5 | 33.9 |
| slowest single picture, ms | 5.12 | 2.38 |

| Parts, cycles a picture | Corners | Faces | Starting faces | Spans and outline |
| --- | --- | --- | --- | --- |
| ring | 11,166 | 22,100 | 92,778 | 324,289 |
| crystal | 11,186 | 6,255 | 26,172 | 168,761 |

| On the display, 160 x 160, at each of 60 refreshes a second | Drawing, ms (longest) | First to last line sent, ms (longest) | With Bluetooth: drawing |
| --- | --- | --- | --- |
| ring | 4.98 (5.78) | 6.39 (6.96) | 4.99 (5.80) |
| crystal | 2.31 (2.87) | 4.73 (4.99) | 2.31 (2.87) |

No refresh was missed in 512 pictures (longest time between two: 16.7 ms).

## Round 4: the same smooth look, cheaper

![Ideal and round 4](images/screen-3d-round4.png)

Every face is smooth now; the map of contrasts and the dots on calm faces are gone. Where the reflection is enlarged only every fourth pixel is worked out, the three between are averages. A texel that
hardly differs from its neighbours is taken as it is. The ring has 15 x 8 corners (240 triangles in 120 faces), was 14 x 8.

| Version (PC, 24 poses) | Ring: error, flicker | Crystal: error, flicker | Kept |
| --- | --- | --- | --- |
| round 3 (ring 14 x 8) | 15.23, 3.51 | 7.33, 2.21 | |
| every second pixel | 13.72, 2.95 | 7.21, 2.19 | in the image, to compare |
| every fourth, always | 13.79, 3.28 | 7.29, 2.20 | no: frays edges in the reflection; in the image, to compare |
| the same at fixed places on the display | 13.73, 2.78 | | no: visible blocks, though the numbers are better |
| every fourth where enlarged, calm below 24 of 255 | 13.68, 3.04 | 7.28, 2.20 | |
| **the same, calm below 50** | **13.69, 3.12** | **7.29, 2.21** | yes: 30 % fewer places to mix |
| two texels mixed | 13.94, 4.04 | 7.12, 2.44 | no: visible steps |
| four texels in two halves | 13.91, 3.97 | | no |
| rounder rings: 14 x 9, 18 x 7, 21 x 6 | 13.83, 3.19; 14.78, 3.42; 15.74, 3.27 | | no |

The first version of the calm mark put streaks at inner edges and a green tint on the metal. Neither showed in the numbers; both were found by looking at the picture.

| Cycles a pixel, average of four poses | Ring | Crystal | |
| --- | --- | --- | --- |
| round 3 | 54.4 | 33.9 | measured |
| **round 4, every fourth where enlarged** | **50.0** | **28.2** | forecast |
| every second pixel | 52.9 | 33.0 | forecast |
| every fourth everywhere | 48.4 | 28.2 | forecast |
| all in C | 74.6 | 43.1 | forecast |

So about 8 % less for the ring and 17 % less for the crystal than round 3, with a better picture. **The ring gains little.** Its spans are 7 pixels on average, and what a span costs before its first pixel (about 75 cycles)
has not changed. Starting faces, sorting, corners and the walk from edge to edge take about 13 cycles a pixel; that is the next thing to work on.

20,000 poses for each object: nothing dropped, no pixel outside the object (at most 69 faces seen, 26 on a line). RAM (calculated from the image): code 2,880, variables 3,180, reflection 2,114, three lines 960 = **9,134 bytes (8.9 KB), still over the 7 KB aimed at**.

New besides: model files from `.obj` and `.glb` ([screen-3d-model-format.md](screen-3d-model-format.md)) and a camera ([screen-3d-architecture.md](screen-3d-architecture.md)). The test image shows a vase from such a
file as its third object.

### Measured on the module, round 4 (2026-12-25, 96 MHz, over the cable)

All picture tests drew exactly the pixels of the PC, with Bluetooth connected too. The owner looked at the display: "looks very good".

| Whole picture, cycles a pixel, average of four poses | Ring | Crystal |
| --- | --- | --- |
| **every fourth pixel where enlarged (in use)** | **51.1** | **29.0** |
| every second pixel | 53.7 | 33.4 |
| every fourth everywhere | 49.5 | 29.0 |
| in use, while a DMA works | 52.9 | 29.9 |
| in use, Bluetooth connected | 51.2 | 29.1 |
| slowest single picture, ms | 4.89 | 2.05 |

Against round 3 (54.4 and 33.9): 6 % less for the ring, 14 % for the crystal. The forecast (50.0 and 28.2) was 2 to 3 % too low.

| Parts, average cycles a picture | Corners | Faces | Starting faces | Spans and outline |
| --- | --- | --- | --- | --- |
| ring | 13,509 | 24,366 | 93,863 | 289,683 |
| crystal | 9,779 | 4,347 | 24,041 | 143,754 |

**Starting faces is 22 % of the ring's time**, 11 cycles a pixel, and still C: the next thing to rewrite.

| On the display, 160 x 160, at each of 60 refreshes a second | Drawing, ms (longest) | First to last line sent, ms (longest) | With Bluetooth: drawing |
| --- | --- | --- | --- |
| ring | 4.59 (5.92) | 6.14 (6.75) | 4.61 (5.95) |
| crystal | 1.72 (2.29) | 4.50 (4.76) | 1.73 (2.31) |
| vase from a model file | 4.00 (4.45) | 5.93 (6.24) | 4.02 (4.49) |

No refresh was missed in 512 pictures each (longest time between two: 16.7 ms). The camera now moves the objects, so these times are not of the same views as round 3's.

## Several objects at once (2026-12-25)

The renderer now draws a list of objects, each with its own model, place, size, turn and reflection. Test scene: a ring with a crystal inside it, a ball going round both, a cube and a gem; 160 corners,
170 faces, on the whole display of 320 x 172.

![The test firmware's own pictures, from the simulator](images/screen-3d-scene.png)

Calculated first; measured on the module below.

| Average of four poses | Ring | Crystal | Scene of five | |
| --- | --- | --- | --- | --- |
| cycles a pixel | 52.3 | 28.9 | 71.3 | forecast |
| round 4, one object only | 50.0 | 28.2 | | forecast (measured: 51.1, 29.0) |
| error, flicker of 255 | 13.68, 3.12 | 7.29, 2.21 | 8.99, 3.11 (before the cube and the gem moved in by 7 units) | calculated |

By the forecast, being able to draw several costs a single ring about 5 % and a single crystal about 2 %; measured, 6 % and 3 %. The scene costs more a pixel because its objects are small: many starts of spans, few pixels in each.

20,000 poses each (calculated): ring at most 69 faces seen and 26 on a line, crystal 16 and 9, scene 104 and 34; nothing dropped, no pixel outside the objects. **34 is all the room there is on a line**: a
fuller scene needs more, 48 bytes each (at most 42). With twice the camera's swing 12 of 20,000 pictures lost a face, and the cube and the gem were cut off at the sides of the display; so the swing was halved and both moved in.

| RAM of the renderer (from the image) | Bytes |
| --- | --- |
| variables | 4,088 |
| code, two reflections, one line, the list of objects | 8,068 |
| two more lines, shared with the theme player, which is idle meanwhile | 688 |
| **together** | **12,844: 12.5 KB, far over the 7 KB aimed at** |

Free in the test firmware: 124 bytes of the 8 KB, 136 of the ordinary RAM. In the normal firmware the 8 KB belong to the theme player, so this does not fit there yet.

### Measured on the module (2026-12-25, 96 MHz, over the cable)

All 48 picture tests drew exactly the pixels of the PC, with Bluetooth connected too.

| Whole picture, cycles a pixel, average of four poses | Ring | Crystal | Scene of five |
| --- | --- | --- | --- |
| **every fourth pixel where enlarged (in use)** | **54.0** | **29.8** | **74.2** |
| every second pixel | 56.6 | 34.3 | 77.8 |
| every fourth everywhere | 52.4 | 29.8 | 72.9 |
| in use, while a DMA works | 55.3 | 30.9 | 75.9 |
| in use, Bluetooth connected | 54.1 | 29.8 | 74.4 |
| slowest single picture, ms | 5.08 | 2.11 | 6.70 |

The forecast (52.3, 28.9, 71.3) was 3 to 4 % too low.

| Parts, average cycles a picture | Corners | Faces | Starting faces | Spans and outline |
| --- | --- | --- | --- | --- |
| ring | 19,688 | 29,638 | 109,145 | 286,843 |
| crystal | 3,736 | 9,469 | 31,356 | 142,428 |
| scene | 27,925 | 40,893 | **174,139 (29 %)** | 361,400 |

| On the whole display, 512 pictures each | Drawing, ms (longest) | First to last line sent, ms (longest) | With Bluetooth: drawing | longest time between two pictures, without and with Bluetooth, ms |
| --- | --- | --- | --- | --- |
| ring, 30 a second | 4.93 (7.11) | 11.93 (12.76) | 4.95 (7.13) | 33.4, 50.0 |
| scene, 30 a second | 6.67 (7.71) | 12.29 (12.87) | 6.69 (7.73) | 33.4, 50.0 |
| ring, 60 a second | 5.29 (6.74) | 11.96 (12.52) | 5.31 (6.78) | 16.7, 33.3 |
| crystal, 60 a second | 2.00 (2.65) | 10.24 (10.44) | 2.01 (2.67) | 16.7, 16.7 |
| **scene, 60 a second** | **6.87 (7.70)** | 12.38 (12.89) | 6.89 (7.70) | **16.7, 33.3** |
| vase from a file, 60 a second | 4.60 (5.15) | 11.64 (12.02) | 4.62 (5.16) | 16.7, 16.7 |

Without Bluetooth no refresh was missed. **With Bluetooth connected four of the six runs missed at least one refresh**; round 4, with the smaller window, missed none. Drawing did not get slower, so something else came in between; what is not known.
Most of the time from first to last line is the display's bus: even the quick crystal needs 10.2 ms for the whole display.

The first run showed 11 dropped faces for the ring, the same run repeated 0: the counter started with what happened to be in the RAM. It is set to 0 now; that change is built but not on the module.

## Round 5: everything but the corners in assembly (2026-12-25)

Kept. Hypothesis: starting faces took 29 % of the scene's time as compiled C, partly from the slow flash; written by hand it is shorter, faster, and leaves
room in the RAM for the sorting too.

| Forecast, cycles a pixel, average of four poses | Ring | Crystal | Scene of five |
| --- | --- | --- | --- |
| before | 52.3 | 28.9 | 71.3 |
| **round 5** | **46.9** | **26.4** | **61.5** |
| less by | 10 % | 9 % | 14 % |

**Measured on the module, 2026-12-25: right, but about two thirds of the forecast's gain or less.** All 48 pictures have the PC's pixels, with Bluetooth too.

| Measured, cycles a pixel, average of four poses | Ring | Crystal | Scene of five |
| --- | --- | --- | --- |
| before | 54.0 | 29.8 | 74.2 |
| **round 5** | **50.8** | **28.6** | **67.4** |
| less by | 6 % | 4 % | 9 % |
| Bluetooth connected | 50.9 | 28.6 | 67.7 |

| Measured, scene, cycles a picture, average of four poses | Corners | Faces | Starting faces | Spans and outline | Together |
| --- | --- | --- | --- | --- | --- |
| before | 27,925 | 40,893 | 174,139 | 361,400 | 604,320 |
| round 5 | 25,426 | 33,903 | 130,833 | 359,677 | 549,821 |

Starting faces became 25 % cheaper, not the 39 % calculated, and the changes to the lines gained nothing that can be measured. Why the module is further from the forecast here than before is not known.

| What changed, cycles in the scene's third pose | Before | After |
| --- | --- | --- |
| edges and new faces (`r3_events_asm`) with the reflection's place at the corners | about 144,000 | 88,200 |
| which faces are seen (`r3_sift_asm`, now in RAM), their order | 29,200 | 24,100 |
| the set-up of each line, empty groups of 32 faces, the outlines' last loop | 335,000 | 320,100 |

- The picture: the place in the reflection is now worked out more exactly at a face's start, so some pixels differ by a rounding. Error and flicker of 255: ring 13.68, 3.13; crystal 7.29, 2.23; scene 8.92, 3.11, as before.
- Checked: assembly = C = PC in all 36 test pictures; assembly = C in 30 random views (`host/compare.py`: any turn, size and place, painted models, half outside the picture); 20,000 poses each, nothing dropped.
- RAM: 8,168 bytes of the 8 KB (24 free) and 4,096 of variables (none free): 12,952 with the two shared lines. No smaller: the room went to the sorting.

**Missed refreshes with Bluetooth.** Read in the code: while a picture is sent, the work for Bluetooth waits (`ble_task` while `px_active`), so all of it falls between two pictures. A picture had to start at the refresh signal, and
sending takes 12.4 of 16.6 ms; with the preparations 2 to 3 ms were left. Now a picture starts at any time from 7 ms after the signal to the next one: it is written more slowly than
needed to catch up with the display's own reading, and ends before the next reading does, so there is no cut in it. In the simulator, with the bus as slow as measured, 14 ms of other work before a picture cost no refresh, and
writing and reading never crossed. The test image counts missed refreshes and the longest other work.

**Measured:** with Bluetooth connected no refresh was missed in 12 of 12 runs of 512 pictures (before: 4 of 6 runs missed at least one), nor in 6 of 6 without it. The longest other work was 2.9 ms, as much as the old rule
had left, which fits the explanation.

| On the display, measured | Drawing, ms (longest) | First to last line, ms (longest) | Longest between two pictures, with Bluetooth, ms |
| --- | --- | --- | --- |
| ring, 60 a second | 5.02 (6.51) | 11.62 (12.20) | 16.7 |
| crystal, 60 | 1.87 (2.58) | 10.15 (10.36) | 16.7 |
| scene, 60 | 6.23 (7.05) | 11.87 (12.35) | 17.0 |
| vase from a file, 60 | 4.36 (4.90) | 11.46 (11.82) | 18.1 |

## Round 6: the pixel code from the flash's cache (2026-12-25)

**No faster. One part kept because it frees RAM.** Hypothesis: 14 to 16 % of the time is lost because code and data share the one port of the RAM (estimated from round 5:
calculated against measured). The same code run from the flash through its 4 KB cache would leave the port to the data.

| Measured, cycles a pixel, average of four poses | Ring | Crystal | Scene of five | Kept |
| --- | --- | --- | --- | --- |
| all from the RAM, as in round 5 | 50.9 | 28.5 | 66.9 | |
| **the walker from the flash** | **50.4** | **27.9** | **67.5** | yes: the same speed within 2 %, 858 bytes less RAM |
| the walker and the loops that sort the edges | 58.0 | 29.5 | 76.4 | no |
| `r3_walk_b` (one test at the end of a loop, outline pixels stored as words; calculated 2.4 % faster in the scene's third pose) and the same loops | 62.0 | 30.2 | 81.1 | no |
| with Bluetooth: RAM / the walker from the flash | 51.1 / 50.6 | 28.5 / 27.9 | 67.0 / 67.7 | |

- All 96 pictures have the PC's pixels, half of them with Bluetooth connected. On the display 0 refreshes missed in 8 runs of 512 pictures, also with Bluetooth. Drawing at 60 a second: ring 5.01 ms (longest 6.49), scene 6.21 (7.02), as in round 5.
- The hypothesis is not confirmed: leaving the port to the data gained the walker as much as fetching from the flash cost it. With the sorting loops the code is likely too much for the 4 KB cache (not measured by itself). With the walker in the flash the scene's corners, which also run from there, became 8 % slower.
- Not measured: the walker from the flash on the whole display (only the third way ran there, 15 % slower than the RAM), and the final image, in which it lies at another address than in the test. In the simulator that image draws the same 12 pictures and misses no refresh.
- RAM: 7,308 bytes of the 8 KB (884 free, before 24), 4,096 of variables (none free): 12,092 with the two shared lines.

This is the first round below 3 %. After a second one in a row the speed work stops, as agreed.

## Round 7: one chain of faces, fewer accesses to the RAM (2026-12-26)

**19 % fewer cycles for the scene in the forecast, 18 % by the tables, at the same picture quality. Not measured: the keyboard was not at hand.** So nothing here says how fast it is on the
screen. In round 5 the module gave only about two thirds of the forecast's gain.

| Cycles a pixel, average of four poses | Ring | Crystal | Scene of five | Scene, cycles a picture |
| --- | --- | --- | --- | --- |
| round 6, calculated | 40.6 | 22.9 | 53.0 | 432,600 |
| **round 7, calculated** | **34.2** | **18.3** | **43.5** | **354,000** |
| round 6, forecast for the module | 46.9 | 26.4 | 61.5 | 501,200 |
| **round 7, forecast for the module** | **39.1** | **20.9** | **49.6** | **403,800** |
| round 6, measured | 50.4 | 27.9 | 67.5 | |
| round 7, estimated from the two rows above and round 5's experience | | | 54 to 60 | 440,000 to 490,000 |

| Pictures a second, scene, drawing alone | Round 6 | Round 7 |
| --- | --- | --- |
| calculated | 222 | 271 |
| forecast | 192 | 238 |
| estimated | | 196 to 218 |
| a window of 160 x 160 covered completely, estimated | 56 | 62 to 69 |
| a window of 128 x 128 covered completely, estimated | 87 | 98 to 108 |

The display shows at most 60: its bus alone needs 10 ms for a whole picture.

| Step | Scene, calculated | Scene, forecast | What changed |
| --- | --- | --- | --- |
| 1 | -15.0 % | -17.0 % | The faces of a line hang in a chain, so the walker (`r3_walk_asm`) no longer looks for them in bits. A face's state is 56 bytes in the order the walker needs, read and written in one go each. A corner is two words. Outline pixels wait on the stack until the span is drawn. Two averages in one register |
| 2 | -2.2 % | -1.9 % | A bit for each place in the order finds a new face's neighbour in the chain; lines on which nothing begins need no set-up |
| 3 | -1.3 % | -0.8 % | Four pixels between two equal colours are written without averages (44 % of them in the scene, 71 % in the crystal); which faces are seen, and the reflection's place, with fewer multiplications |
| 4 | -0.2 % | -0.2 % | Empty steps of depth four at a time; a new face goes on without reading its state again |

Three steps in a row below 3 %, after round 6 below 3 %: the speed work stops here, as agreed.

| Where the scene's cycles go (calculated, a picture) | Round 6 | Round 7 |
| --- | --- | --- |
| spans and outline (`r3_walk_asm`) | 295,000 | 224,100 |
| edges, new faces, reflection's place | 84,600 | 84,200 |
| which faces are seen, their order | 23,600 | 22,400 |
| corners | 16,500 | 14,700 |
| set-up of the lines | 11,000 | 7,000 |

- **The goal of 20 cycles a pixel for the whole scene is not reached.** Spans are short (6.6 pixels): each costs about 40 cycles before its first pixel, a third of the places need three texels mixed (32 cycles each), and
  outlines take 50,000 a picture. The inner loop alone is there: about 7 cycles a pixel, 5 where the colour stays the same, on enlarged, calm places (calculated).
- The picture: error and flicker of 255: ring 13.45, 3.12 (before 13.68, 3.13); crystal 7.27, 2.23 (7.29, 2.23); scene 8.85, 3.09 (8.92, 3.11). Against the ideal picture the four poses of the scene have
  28.96, 30.80, 28.50 and 28.77 dB (before 28.91, 30.80, 28.38, 28.71). About 1 % of the colour values differ from round 6, so there is no new picture here. The small gain in error comes from
  a constant (`R3_NEARBY`) that was chosen with these same test pictures; with the old value it would be a little worse than before: 13.72, 7.43, 8.94.
- **A mistake of the earlier rounds, found and corrected:** where an object lay partly before the start of a line, the assembly drew some edges wrong (11 of 240 random views; now none of the same 240). A corner's word had its x without a sign.
  The C code was right, and the views of the usual check never showed it. `host/build.sh` now compares 20 random views, three of which the old code draws wrong.
- Checked: assembly = C = PC in all test pictures and loops; assembly = C in 240 random views; the finished image in the simulator: 12 pictures and all 26 loops right, no refresh missed with 0, 2 and 11 ms of other work.
  20,000 random poses each in C, with traps for overflowing numbers: no pixel outside the objects. Nothing dropped for the ring and the crystal; in the scene, with a camera that swings by 17 degrees both ways,
  19 faces found no room among the 34 on a line (round 6 in the same poses: 20).
- RAM (from the image): 7,476 bytes of the 8 KB (716 free), 4,048 of variables (48 free): 12,212 with the two shared lines, 120 more than before. The test's own reflections, lines and objects are 4,772 of the 7,476.
- Nothing waits longer than before: interrupts stay on, and work still ends after each line.
- Tried, not kept: every eighth pixel on nearly flat reflections (error of the crystal 7.38 instead of 7.30, about 1 % for the scene); a cheaper average (more flicker). Worked out by hand, not built: corners in assembly (no gain
  over the compiler), redrawing only what changed (everything moves), 64 x 64 reflections.

**To measure it, with the owner there:** `sh firmware/screen/live3d/host/build.sh FOLDER`, then in `firmware/screen/app` `L3D=1 BLE=1 sh build.sh`; write `screen_l3d_local.bin` to the screen the usual way; then
`python firmware/screen/app/test/l3d_read.py`, once more with Bluetooth connected. Compare "fourth where enlarged" with round 6: 50.4, 27.9, 67.5.

## Known weaknesses

- Objects that pass through each other are drawn wrong: each face has one depth.
- Flat sides of the cube and the gem differ a little in colour from the ideal: one reflection place for each corner, and a sheet of four reflections has only 16 x 16 texels for each.

- The ring's outline is a polygon with 15 corners; inner edges between facets are not smoothed, which shows as small steps where the ring's near side meets its far side.
- Highlights are softer than the ideal's: the reflection has 32 x 32 texels.
- The object on the display is mirrored left to right, because the panel is refreshed from the right; harmless for the tests.
