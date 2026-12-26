# Clock themes for the main screen: choose

Status: **step 1, pictures only.** Nothing of this is in the firmware. Example in all pictures: 10:09, Thursday 24 December, 3 notifications, Bluetooth, 4 degrees and clouds.

![Six themes](images/ux/clock-themes/six.png)
![The same with Caps Lock on](images/ux/clock-themes/six-caps.png)

Screen: LCD behind a plastic protector, 320 x 172 pixels, 35 x 20 mm lit, slightly rounded corners, 16-bit colours (dithered in the pictures). All words have capitals of
24 pixels = 2.7 mm. Weather was added to the brief by the owner.

## The six

| | Idea | Time | Caps Lock | Notifications (0 = gone) | Date, weather, link | Weak point |
|---|---|---|---|---|---|---|
| **1 Milled** (proposed default) | The time is cut into the case metal with one round cutter; the colon is the keyboard's diamond lamps | Figures, 9.6 mm | A slot, otherwise only a fine joint, opens and lamp green shines out | An enamel coin pressed into the metal | Engraved | The least surprising of the six |
| **2 Frame dial** | The screen itself is the dial: the minute hand always reaches its frame | Hands | The frame lights up all round | In the hub, where no hand can cover it | Printed on the lacquer | At some times a hand lies over the date or the weather |
| **3 The house** | The neighbours' windows tell the time, and the sky is the weather | Lit windows | The sign on the roof goes on | The number on the lit door | Shop sign; sky and street sign; round sign | The most detail: at real size the time is the least clear of the six. It always lights its lamps, also at noon |
| **4 Lower case** | The clock types in small figures, until Caps Lock | Old-style figures, pressed into cotton paper | Figures and date become capitals, the figures red | A footnote number after the time | A line of text | A bright page: needs its dark version at night |
| **5 Raked sand** | Stones in a garden; the rake goes round them | Hours above minutes | The stones turn to red lacquer, a red A appears | A white pebble with its own rings | Pressed into smooth sand | Dark on mid-grey for the small words: the lowest contrast of the six |
| **6 Overprint** | Four inks, hours warm and minutes cool; where two meet, a new colour is born | Figures 14 mm high, cut off by the edge | The strip at the foot is printed black | A black stamp | One line below | Loud, all day; no colon |

The house in other weather, and Milled in the other case colour:

![Weather](images/ux/clock-themes/house-weather.png)
![Metals](images/ux/clock-themes/milled-metals.png)

**Default: 1 Milled.** It looks like a part of the keyboard, is the easiest to read at real size, is dark enough for the night, and comes in both case metals.

## The six that dropped out

| | Idea | Why not |
|---|---|---|
| 7 Edge light | Black figures on black, only their edges catch the light; Caps Lock fills them | Drawn and tried twice: beautiful, but not readable in half a second |
| 8 Big wheel | A minute ring larger than the screen glides past a mark | You read a scale, not a time; too close to 2 |
| 9 Only shadow | White figures on white, seen by their shadow | Too little contrast in a bright office |
| 10 In words | "nine past ten" | Known from many clocks; too long in some languages at 2.7 mm |
| 11 Abacus | Beads on four rods | Takes far longer than a few seconds to learn |
| 12 One cable | The keyboard's cable lies on the desk in the shape of the time | Says "cable" while the link is Bluetooth |

## Cost, calculated and not measured

A stored pixel takes 0.38 microseconds, a mixed one 1.2 ([ux-screen-options.md](ux-screen-options.md)). Free storage: about 3.9 MB inside the firmware area, because an update
over the running screen can carry 4.4 MB and the firmware already takes 0.65 MB.

| | Storage | Largest movement | One picture of it |
|---|---|---|---|
| 1 Milled | 0.6 MB, each metal | one figure, 4,600 px | 2 ms |
| 2 Frame dial | 1.6 MB (60 positions for each hand, with shadow) | both hands, 17,000 px, partly mixed | 7 to 20 ms |
| 3 The house | 0.4 MB with five skies | up to 13 windows, 2,700 px; rain and snow stand still | 1 ms |
| 4 Lower case | 0.5 MB | Caps Lock: all figures, 29,000 px | 11 ms |
| 5 Raked sand | 0.6 MB | the rings round a new figure, 22,000 px, worked out live | about 25 ms |
| 6 Overprint | 0.2 MB | one figure and what it overlaps, 16,000 px mixed | 20 ms |

All six together are about 3.9 MB: just the free space, so two or three fit well and all six need packing. Working memory in the 2 MB helper memory: one or two whole pictures (0.11 MB each).

## Paused on 2026-12-24: what is saved

The owner wants to make the screen firmware faster first, so that these themes can be better. Nothing below is in the firmware.

**Decided:** Milled replaces the classic clock as the built-in first page: gunmetal with the look Calm, silver with the look Glass.

**Six 3D places**, asked for by the owner ("more complex, including 3D elements"), drawn by Blender from [ux/screen/clock](ux/screen/clock) (`places.py`, `worlds.py`, `worldfaces.py`):

![Six places](images/ux/clock-themes/worlds.png)
![With Caps Lock on, without the street](images/ux/clock-themes/worlds-caps.png)

| | Idea | Caps Lock | Still to do |
|---|---|---|---|
| Monoliths | The time stands in the desert as four stones, a wanderer with a lantern before them | Glowing veins in the stones | The wanderer is small |
| Foundry | Each figure is poured hot and cools: the newest glows, the oldest are nearly dark | All four are hot | Bottom row is tight |
| Under the ice | The time glows below a frozen lake | The light turns red | Figures are cut off at the foot; Caps Lock is too dark and is told by colour alone |
| The street | The house of theme 3 in 3D; the sky is the real weather, the wet street reflects it | The sign on the roof | Caps Lock picture not made |
| Open movement | A clockwork; the hands are real, the number is in the hub | The frame lights up | Date a little wider than its plate |
| Coloured glass | Four glass figures throw coloured light on a table | The glass lights up | Looks like plastic; Caps Lock is too weak |

**The owner's favourites:** Coloured glass and The street ("the hotel"). These two are finished first when the work goes on.

**What they want from the screen:** a full 3D picture is 110 KB. A new figure changes the light and shadow round it too, so a minute change is a cross-fade of up to half the
screen, not one small box. Moving rain, sparks and wheels want 20 to 30 pictures a second beside it.

**Milled in the firmware** (written and tested on the PC on 2026-12-25; in the firmware on the screen since 2026-12-26, but nobody has looked at the clock itself there yet):

- `firmware/screen/app/mill.h` draws it, `mill_hw.h` and `mill_task` in `film_task.h` tie it to the screen, `millart.h` holds the pictures. It is the first page while no theme is stored and the look is Glass (silver) or Calm (gunmetal); with Classic the plain clock of before stays.
- The pictures come from `docs/ux/screen/clock/mill_shapes.py`, `mill_light.py` (in Blender) and `mill_pack.py`, in this order: 0.35 MB a metal and 50 KB for the cutter's way. The firmware is 1.36 MB, of 2 MB.
- What moves is worked out from the time alone, so it adapts to 60 or 47 pictures a second. At rest nothing is drawn. A minute's change sends at most 9,800 pixels in a step: about 12 ms, calculated from the times of other pages, not measured.
- Beats: when there are more notifications than when the page last looked, also after a banner. The first number after the start is only noted.
- Signs beside the coin: Bluetooth, a plug on the cable, a receiver with waves on 2.4 GHz, a battery when 15 % or less is left and it is not charging.
- Behind the Glass pages the silver is drawn half as bright, or their white letters would be hard to read.
- Left out of the preview: the light that drifts over the whole plate. It would send the whole page all the time, also on battery.
- Test: `firmware/screen/app/test/test_mill.py`; the menu's test runs over this clock too.

![The signs, gunmetal](images/ux/clock-themes/milled-signs-gunmetal.png)
![The signs, silver](images/ux/clock-themes/milled-signs-silver.png)

**When a notification arrives** (the owner's wish, 2026-12-25): the ring round the number lights up in three beats and a wave of light runs out over the metal, while the number
goes up. Coral on gunmetal, blue on silver.

## Chosen on 2026-12-25

Of 34 further ideas with something live in them the owner chose 17: Paper crane, Paper boat, Koi, Wind chime, Spinning top, Machine poster, Sound city, Line tunnel, Ribbon of lines,
Stacked figures, Line mountains, Dot ball, Ring of characters, Jellyfish of characters, Chrome figures, Number cubes and Snow globe. With Coloured glass, The street and Milled that
makes 20. The moving previews came first, then the themes (see below). Nothing of this has run on the screen yet.

## Licences

Words: Barlow (SIL Open Font License, may be built in). All large figures, signs and pictures are our own, made by [ux/screen/clock](ux/screen/clock) (`faces.py`, `glyphs.py`; relief and light
by Blender through `light.py` and `scenes.py`). The Bluetooth sign is a trademark of the Bluetooth SIG: before a commercial product carries it, its licence has to be checked.

## Not done yet

Other times than 10:09, other states, dimmed versions, movements, colour versions: step 2, for the chosen themes only. Nothing was seen on the real screen.

## Built as theme files (2026-12-25)
Played on the PC with the firmware's own code. **Not yet on the real screen**; it needs the firmware with live parts ([screen-parts.md](screen-parts.md)).

| Theme | Size | What lives | Maker |
|---|---|---|---|
| Coloured glass | 3.8 MB | Glass figures fall in and light the table. Caps Lock lights the colon, a notification makes it pulse | `tools/scenes/make_glass.py` |
| The street | 7.6 MB | The windows are the time; clear, cloudy, rain or snow like the weather outside. Rain and snow play at 30 pictures a second, the rest at 60 | `tools/scenes/make_street.py` |
| Piri Piri (bed, box, nap, sofa) | 1.4 to 2.5 MB each | A cat in 3D, drawn like a 16-bit game: 32 seconds at 60 pictures a second. The figures hop in, a notification sends up hearts | `tools/scenes/make_piripiri.py` |
| The other 17 chosen clocks (2026-12-26) | 0.5 to 8.9 MB each | below | `tools/scenes/make_clocks.py`, `make_clock_figures.py` |

### The 17 clocks
Each is a film of 8 seconds that goes round, 60 pictures a second, with live parts over it: the time, weekday and date, the weather as a thin sign with the temperature, the number of
notifications (its disc pulses in colour when a new one comes), Bluetooth 1 to 3 or 2.4 GHz, Caps Lock, low battery. A figure that changes moves the way its scene does:

| Clock | How a new figure comes |
|---|---|
| Paper crane, Paper boat, Koi | rises like paper; bobs up like a float; comes up out of the water |
| Wind chime, Spinning top, Snow globe | swings; drops and wobbles; sinks down like snow |
| Machine poster, Sound city | is pressed in; jumps with the beat |
| Line tunnel, Ribbon of lines, Line mountains, Dot ball | lights up; rides the wave; comes up behind the ridge; drops and wobbles |
| Ring of characters, Jellyfish of characters | flickers like a terminal; drifts |
| Chrome figures, Number cubes | the old one turns away and the new one turns in; the cube jumps, rolls over in the air and lands on the new figure |
| Stacked figures | is pressed in, the stack behind it follows; a light runs across every 4 seconds |

**Different from the moving previews:** between two minutes the chrome figures stand still, they do not sway, and the stack does not turn round. The wind chime's paper has a sun and waves in place of the date, which stands beside it.

**Speed, estimated:** the same count gives 22 ms a picture for Black Hole, which was measured at 14 ms on the real screen, so real times should be about 0.6 of it. By that, 12 clocks stay below
the 16.6 ms of a refresh. Five that move over the whole width (Paper crane, Paper boat, Line tunnel, Ribbon of lines, Line mountains) come to about 16 to 18 ms: they may miss a refresh now and then. Only the
real screen can tell.
