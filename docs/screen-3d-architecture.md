# Live 3D on the screen: architecture

How the renderer works and why. Results: [screen-3d-results.md](screen-3d-results.md). Model files: [screen-3d-model-format.md](screen-3d-model-format.md). First study: [screen-3d-design.md](screen-3d-design.md).

Chip: Cortex-M3 at 96 MHz, no floating point, no vector instructions, about 56 KB of RAM of which the firmware leaves 7 to 9 KB. Panel: 320 x 172, RGB565, 60.1 refreshes a second on the cable.

## The decision: line by line, sorted by face, no depth buffer

| | Whole picture with depth buffer | Painter, whole picture | Strips with a small depth buffer | **Line by line, far to near** |
| --- | --- | --- | --- | --- |
| RAM for 160 x 160 (calculated) | 51,200 + 51,200 bytes | 51,200 | 160 x 16: 5,120 + 5,120, and lists of triangles for each strip | **three lines: 960**, and 4.0 KB of variables |
| Pixels drawn twice | shaded or at least tested twice | all hidden ones shaded | as with depth | **hidden ones of the faces turned to us: 4 to 6 % of the scene, 28 % in one pose (calculated)** |
| Work for each pixel besides the colour | read, compare, write a depth: at least 5 cycles | none | the same 5 | none; about 40 cycles at each start of a span |
| Faces that cut through each other | right | wrong | right | **wrong: one order for the whole face** |
| Fits here | no | only in the slow PSRAM | hardly | yes |

The picture would fit into the 2 MB of PSRAM, but each access from the processor is many times slower there, so only DMA uses it. What costs time on this chip is RAM accesses,
because code and data share one port; a depth buffer adds two or three to each pixel.

One picture:

1. **Corners** turn into display positions, 1/16 pixel, with one division each.
2. **Faces** that look away are left out by the sign of their area; the others are sorted by depth, unless the model is convex. Each is filed under its first line.
3. **For each line** a DMA brings the backdrop from the PSRAM. The faces that cross the line hang in a chain, the farthest first, and are drawn in that order, so a nearer one covers what lies behind it.
4. **Pixels**: the place in the reflection picture runs along in fixed point. Every second pixel is mixed from three texels, every fourth where the picture is enlarged, the others are averages.
5. **Outline**: up to two pixels are mixed with what lies behind. Inner edges are not smoothed.
6. The line goes to the display by DMA while the next one is worked out: three lines take turns.

Steps 2 to 5 are assembly (`r3d_start.h`, `r3d_walk.h`) with a C version that draws the same pixels (`r3d.h`), checked line by line.

**Several objects** go through the same steps together: all their corners, then all their faces in one list sorted by depth, then line by line. So they hide each other pixel by pixel, a crystal can hang
inside a ring. Each object (`struct r3_object`) has a model, a reflection, a turn, a place in 1/16 unit and a size (256 = as in the model). A flat model has one direction for each
face instead of one for each corner, so a cube has 8 corners, not 24.

Limits: 8 objects, 160 corners, 208 faces, 128 of them seen, 34 on one line (`r3d.h`); 127 faces a model. What was given up: faces that go through each other, and one material for each object. What lies above or below the picture
is cut off quickly; what is cut off at the two ends of a line goes through slower C code.

## Camera

`r3d_camera.h`: `r3_camera_new()` works out the zoom at which the model's ball just fits, `r3_camera_orbit()` and `r3_camera_zoom()` set where to go, `r3_camera_step()` moves there softly by the
time that has passed, so 30, 47 and 60 pictures a second look alike, and gives the nine numbers of the turn. All whole numbers. With one object it can never leave the window.
`r3_put(object, camera, pose)` places an object of a scene as that camera sees it.

## The way out to a display

The renderer writes one line of RGB565 into a buffer and knows nothing about the display:

    r3_open(&model, &picture, file, bytes)            once
    r3_camera_new(&camera, radius, half_the_window)
    each picture:
        r3_camera_step(&camera, ms, turn)
        r3_put(&object[i], &camera, &pose[i])         each object
        r3_corners(object, objects, cx, cy)           the middle, in 1/16 pixel
        r3_faces()
        for y in r3.y0 .. r3.y1 - 1, in order:
            line = what lies behind the object
            r3_line(y, line, width)
            flush(y, line, width)

`flush` and the backdrop belong to the display. On this module both exist (`live3d/l3d.h`). For any other hardware they are not written, and nothing below was tried elsewhere:

    // TODO for another display: void flush(uint32_t y, const uint16_t *line, uint32_t width)
    // - line holds `width` pixels, RGB565 in the processor's byte order; swap the bytes here if the display wants the other one.
    // - It may return before the line has been sent. The buffer must then stay untouched until the transfer ends, so take turns with two or more buffers and wait
    //   for the oldest one, never for the one just given.
    // - Lines come in rising order, each once a picture. Lines above r3.y0 and from r3.y1 on hold only backdrop, and have to be sent too.
    // - Against tearing: send no line that the refresh has not passed yet, and be done before the next refresh catches up (here: start 7 ms after the signal or later).

The code is plain C11 without a library. The headers can be included from C++ through a C file; they were not compiled as C++.

## What can go wrong, and how to see it

| Problem | How it shows | What to measure | What is done about it here |
| --- | --- | --- | --- |
| Floating point worked out in software | everything slow; `__aeabi_fmul` and the like in the link map | search the map for `__aeabi_` | none in the firmware; 64-bit divisions are kept out as well, the linker refuses them |
| Waiting for the display's bus | drawing is short, the picture still takes long | cycles spent waiting for a free line (`send` against `draw`) | from first to last line of 160 x 160 it takes 4.7 ms even for the quick crystal (measured); drawing goes on meanwhile |
| Waiting for the backdrop | the same | cycles waiting for the PSRAM's DMA | asked for one line ahead |
| Reading from the flash | cycle counts jump from picture to picture, 1.7 to 1.9 times the tables (measured) | the same loop from RAM and from flash | picture, variables and what begins and ends on a line are in RAM; the pixel code fits into the flash's cache |
| A file at an odd address | `LDM` and `LDRD` stop the processor | `r3_open()` refuses it | everything at multiples of 4 |
| Pixels drawn twice | cycles rise with depth, not with area | pixels written against pixels covered | faces turned away are left out; the rest is cheaper to draw over than to cut (estimated) |
| Many short spans | cycles a pixel high at the same area | spans a picture, pixels a span (ring: about 1,180 spans of 7) | joined pairs of triangles, fewer faces |
| DMA takes RAM accesses away | 3 % slower while a DMA runs (measured) | the same picture with and without | none needed |
| Too many faces on a line, too many objects | parts missing | `r3.dropped`, most faces on a line | room for more than 20,000 random poses needed |
| Interrupts held up | keys or Bluetooth late | longest time with interrupts off, longest picture | the renderer never turns them off; work ends after each line |
| Tearing | a slanted cut through the object | longest time between two refresh signals used; first to last line sent | starts 7 ms after the signal or later, behind the display's own reading (`L3_START_US`) |

**Numbers to keep for every version:** cycles for corners, faces and lines (the processor's own cycle counter, `DWT->CYCCNT`); pixels, so cycles a pixel; average and *longest* picture; time from first
to last line sent; waits for backdrop and display; longest time between two pictures; checksum of the pixels against the PC's. All of them once more with Bluetooth connected.
`python firmware/screen/app/test/l3d_read.py` reads them out over the keyboard's cable. Pictures a second alone say little: they jump between 60 and 30 when a picture misses one refresh.

## Where the ideas come from

No code was taken from any of these.

- M. Abrash, *Graphics Programming Black Book*, and C. Giesen's articles on rasterizing: edges, fill rules. Epic's note on Unreal's software renderer and the Nintendo 64 manuals: three-texel mixing.
- [a3d](https://github.com/0015/a3d) (Apache-2.0): quantized corners with offsets instead of pointers in a file that is used where it lies; a camera with orbit and zoom. It draws tiles, optionally with a depth buffer, and uses floating point.
- [esp32_3d_engine](https://components.espressif.com/components/andresragot/esp32_3d_engine) (MIT): floating point and a whole picture in RAM; that shape does not fit here.
- [LVGL 9.3 canvas](https://lvgl.io/docs/open/9.3/API/widgets/canvas/lv_canvas): a buffer for flat drawing. 320 x 172 would take 110,080 bytes. Its way to a display is not described on that page, so no connection to LVGL is written here.
- The RP2040 board design guide could not be read as text; nothing here rests on it.
- M. Garland and P. Heckbert, *Surface Simplification Using Quadric Error Metrics*, 1997: the converter.
