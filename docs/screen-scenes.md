# Live 3D objects over a film

A theme can put up to eight 3D objects in front of its [film](screen-films.md) or still picture. The screen works them out itself, picture by picture, so they can turn for ever, show the
time and react. The words of the theme stay in front of them.

**State, 2026-12-26: runs on the module; timed over the cable, nobody has looked at the display yet.** The finished firmware also ran in the chip simulator and drew the same pixels as the PC.

Measured on the module (96 MHz, on the cable, one picture may take 16.6 ms at 60 a second):

| Theme | a step, middle | longest |
|---|---|---|
| Orbits, over a still picture | 4.6 ms | 4.9 ms |
| Crane, over a still picture | 4.3 ms | 5.0 ms |
| Ring, over a still picture | 6.8 ms | 8.1 ms |
| a film alone (150 pictures of *Black Hole Film*) | 7.4 ms | 9.2 ms |
| the same with the crane in front | 9.5 ms | 11.4 ms |
| the same with the ring and its ball in front | 12.0 ms | 14.4 ms |
| the whole film with four large objects | **28.3 ms** | 43.7 ms |

So one object, or a large and a small one, fits in front of a moving film; four large ones do not. *Piri Piri Paper*, a film without 3D, takes 6.55 ms, as with the firmware before (6.52).
The steps were asked for about 20 times a second, not counted one by one. On battery nothing has been measured.

| | |
|---|---|
| Objects | 8, with 152 corners and 208 faces together, 127 faces in one |
| Surfaces | reflections: one of 32 x 32 texels for all, or up to four of 16 x 16 |
| An object moves by | swinging, turning on and on, a kick that dies away, coming and going, or as a hand of a clock (seconds, minutes, hours) |
| It reacts to | what [live parts](screen-parts.md) react to: the time, Caps Lock, notifications, the link, the battery, the weather |
| Smoothness | up to 60 steps a second; places follow from the time, so a late step skips ahead and never slows down |
| Size | three examples of about 150 KB each, nearly all of it the still picture |
| Needs | screen firmware that answers 3 to command `0x63 11` |
| In the app | the preview draws them with the same whole-number steps (`pc-app/openzoom_app/scene_view.py`), everything at rest: kicks are not shown |

## Making one
`tools/scenes/make_live3d.py` makes three: Orbits, Crane and Ring. In short: make models with `tools/make_model.py` (from .obj or .glb), describe them with `scene.Object` and `scene.Move`
(`pc-app/openzoom_app/scene.py`), and put `scene.build(...)` into a `T_SCENE` widget on a page with a film. A picture that stands still is a film of two equal pictures.

A model turns about its middle, or about `pivot`. That is how a wing gets its hinge: body and wings are three objects with the same movements, and the wings have one more.

## The format OZS1
Little endian; places count from the start of the scene. The layout is described at the top of `firmware/screen/app/scene.h`. The panel refreshes from the right to the left and the
renderer's lines are the panel's, so the file holds the scene as in a mirror. `scene.py` does that.

## Where it lies in the RAM
| | |
|---|---|
| 0x11001000, 8 KB | the film player, as before |
| 0x1100C000, 8 KB | the renderer's inner code (2.0 KB), its variables (3.9 KB) and the reflections (2.1 KB): 20 bytes free |
| flash | what runs once a picture, the sorting, and the walker |
| PSRAM, 0x221F0000 | the notifications, which had the upper 8 KB before |

The sorting (678 bytes) ran from the RAM in the measured rounds and runs from the flash here, because it does not fit. The stack was used up to 4,328 of 8,192 bytes [measured].

## Checked by
`firmware/screen/app/test/test_scene.py`: after random changes the display must show exactly what drawing everything anew gives; damaged scenes do no harm; right is right, up is up and hands go clockwise; the app's preview shows the same pixels as the firmware's code.
`firmware/screen/live3d/host/simulate_scene.py`: the finished firmware in the simulator against the PC's pictures.
