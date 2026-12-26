# Live parts over a film

A theme can lay pictures over its [film](screen-films.md) that come and go by themselves: the figures of the clock, a sign for Caps Lock, a pulse for a
new notification. Each has a movement of its own: it falls, fades, flickers, or its light spreads out. Films for different weather can take turns.
**Coloured glass**, **The street** and [17 more clocks](ux-clock-themes.md) use this.

**State: three themes played on the real screen on 2026-12-26**, on the cable: 6.3 to 6.6 ms a picture in the middle, 10.8 at most, none of 624 later than 16.6 ms. The clocks have only been played on the PC
with the firmware's own code. Times below that are not marked as measured are estimates.

| | |
|---|---|
| Parts in a theme | 96, of which 72 at the same time |
| A part appears with | a figure of the time (each of the four places), Caps Lock, any notification, a new notification, the link (USB, 2.4 GHz, Bluetooth 1 to 3), low battery or charging, the weather |
| A part moves by | falling, leaning, fading, light that spreads; or a short sequence of pictures of its own (up to 255), for what turns or rolls |
| Smoothness | follows the display: up to 60 steps a second on the cable. Movement is worked out from the time, so a late step skips ahead and never slows down |
| Cost at rest | nothing over a still picture; over a moving film only the parts' own pixels |
| Needs | screen firmware that answers 2 to command `0x63 11`; the app says so when the screen is older |

## Making one
`pc-app/openzoom_app/parts.py` writes the format; `tools/scenes/` has the makers as examples (`make_clocks.py` is the shortest way to a new clock). In short:

1. Render the scene without the live things, and make a film of it (`make`). A still picture is a film of two equal pictures.
2. Render each live thing on its own, and turn it into a part: `runs` for solid pictures, `added` or `over` for light on the ground.
3. Give each part its trigger, the values for which it is there, and two curves: how it comes and how it goes.
4. Build the theme with one `T_BACKDROP` a film, one `T_PARTS`, and the words.

Keep light small. Every mixed pixel costs about three times as much as a solid one, and light that nobody can see costs the same.

**Sequences:** what turns or rolls needs pictures: `Part(trigger, values, [runs, runs, ...], FRAMES, step=17, going=n)`. The last `n` show how it goes, the ones before how it
comes; the last of those stays. They take room (about 5 KB for a figure of 40 x 60 pixels) but no more time than any other part. Number cubes and Chrome figures use them.

**Several films:** the first `T_BACKDROP` is the usual one. Another is shown when bit *n* of its `alt` and `alt2` is set and the weather is number *n*
(`screentheme.WX_ICONS`, counted from 1).

## The format OZP1
Numbers are little endian; places count from the start of the parts.

| At | Size | What |
|---|---|---|
| 0 | 4 | "OZP1" |
| 4 | 4 | size |
| 8, 10 | 2, 2 | how many parts, how many curves |
| 12, 16 | 4, 4 | where the parts are, where the curves are |
| 20 | 2 | the longest event, ms |
| 22 | 2 | 1: 12-hour clock; 2: some parts lie on the ground |
| 24 | 24 | for each trigger how long its events take, ms (10 numbers), then 4 bytes 0 |

A **part** has 20 bytes: trigger; flags (1 spreads from its middle, 2 lies on the ground, 4 plays its first curve once, 8 is a sequence); for which values (a bit each);
first strip, end strip, middle strip, ms a strip; delay when it comes and when it goes; the curve for each; the line it leans around; where its lines are.
In a sequence ms a strip is ms a picture, the line it leans around holds how many pictures come (low byte) and how many go (high byte), and the lines of all pictures follow each
other.
A **strip** is four of the display's lines, see [screen-films.md](screen-films.md).

Its **lines** are a table of places, one for each line and one for the end. A line is made of runs: a word with the first pixel, the number of pixels and
the kind, then for kind 1 one colour, for kind 2 a word a pixel (a colour, and how much of 32 of the ground shows through), for kind 3 two colours a word.

A **curve** has 8 bytes: where its samples are, how many, ms from one to the next. A sample: height in 1/8 pixel, lean in 1/1024, how much of it is there
(0 to 8).

Parts that **lie on the ground** need a film that stands still. They are mixed into a copy of its picture, so they cost nothing while nothing changes.
Mixing is heavy, so only 2 to 4 strips of that copy are made anew in a step and the others wait in line: what falls stays smooth, and wide light takes
a few steps longer to arrive. In Coloured glass this took the longest step from 67 to 20 ms [estimated from counted pixels].

## Checked by
`firmware/screen/app/test/test_parts.py`: after random changes at random moments the display must show exactly what drawing everything anew gives, as soon as no strip waits; at rest
it must show what the app's preview shows; damaged themes do no harm.
