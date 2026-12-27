# Live 3D objects over a film

A theme can put up to eight 3D objects in front of its [film](screen-films.md) or still picture. The screen works them out itself, picture by picture, so they can turn for ever, show the
time and react. The words of the theme stay in front of them.

**State, 2026-12-26: in version 1.1. It runs on the module; timed over the cable, nobody has looked at the display yet.** The finished firmware also ran in the chip simulator and drew the same pixels as the PC.

Measured on the module (96 MHz, on the cable, one picture may take 16.6 ms at 60 a second):

| Theme | a step, middle | longest |
|---|---|---|
| Orbits, over a still picture | 4.6 ms | 4.9 ms |
| Crane, over a still picture | 4.3 ms | 5.0 ms |
| Ring, over a still picture | 6.8 ms | 8.1 ms |
| a film alone (150 pictures of *Black Hole Film*) | 7.4 ms | 9.2 ms |
| the same with the crane in front | 9.5 ms | 11.4 ms |
| the same with the ring and its ball in front | 12.0 ms | 14.4 ms |
| *Planet of Signs*, over a film made for it (as the next five, `make_film3d.py`) | 5.5 ms | 6.8 ms |
| *Weather Vane* | 7.5 ms | 10.4 ms |
| *Sword* | 8.8 ms | 11.4 ms |
| *Lantern* | 10.7 ms | 20.4 ms (1 of 401 over 16.6) |
| *Stone* | 9.1 ms | 20.7 ms (3 of 401 over 16.6) |
| *Night Drive* | 10.2 ms | 11.7 ms (0 of 720 over 16.6; before the change to the packer below 20.3 ms, 6 of 402) |
| the first *Stone*, whose film changed nearly the whole display in every picture | 16.4 ms | 29.7 ms (99 of 373 over 16.6) |
| the first *Night Drive*, the same | **30.8 ms** | 46.6 ms (every one over 16.6) |
| the whole film with four large objects | **28.3 ms** | 43.7 ms |

So one object, or a large and a small one, fits in front of a moving film; four large ones do not. *Piri Piri Paper*, a film without 3D, takes 6.55 ms, as with the firmware before (6.52).
The late ones of *Stone* and *Lantern*, and of *Night Drive* before, came once a round, when the film started over: the picture that leads back to the first one changed all 80 strips.
`tools/film/pack.c` no longer does that (2026-12-27): 0 to 48 strips, no more than any other picture. *Night Drive* has no late picture since then [measured over 36 s, 15 rounds];
*Stone* and *Lantern* were tried in the simulator only. A film packed before that date keeps its late picture until it is packed again.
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

### With a moving film behind
`tools/scenes/make_film3d.py` makes six: Sword, Night Drive, Stone, Weather Vane (six skies, chosen by the weather), Planet of Signs and Lantern. What it takes care of:

- **The film goes round without a jump**: whatever moves in it does so a whole number of times.
- **Nothing in the film keeps step with an object.** When a picture is late the film goes on from there and the objects skip ahead, so the two drift apart over time.
- **Every colour is one the screen has** (5, 6 and 5 bits). Between two of them a plain ground gets faint patches that come and go.
- **Nothing drifts behind the clock**, so it stays easy to read and does not have to be drawn again.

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
