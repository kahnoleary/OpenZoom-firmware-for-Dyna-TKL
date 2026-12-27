# Films behind a theme

A theme page can have a **film** as its background: a loop of whole 320 x 172 pictures, rendered on the PC. The clock, the battery, all other
values, snow and stars stay **live** on top of it.

**Status:** plays on one keyboard since 2026-12-25 (theme of 3.7 MB, sent in 87 s over the cable). A step with a new picture takes 17.8 ms there
(median; the longest seen 20.9 ms) of the 33.3 ms there are at 30 a second [measured over 28 s]; the owner saw it run smoothly. A film at 60 a second
(6.7 MB, sent in 156 s) takes 14 ms a picture (median, 9 to 15), of 16.6 [measured]. After one late picture the player unpacked two at a time to catch up, 21 to 28 ms, and
stayed at about 30 a second for some seconds [measured]. Now it goes on from where it was instead: 1 of 264
samples over 16.6 ms, before 68 of 279 [measured]. Not measured: battery, long
running. Needs a screen firmware that plays films; the app says so when the screen has an older one.

| | |
|---|---|
| Longest film | what fits in 9.25 MB: about 25 to 30 seconds of a busy scene, minutes of a calm one [calculated from two films] |
| Pictures a second | 1 to 60 can be stored. A busy scene plays at 30; the snow and stars over it still move 60 times a second |
| Picture count | up to 9000 |

## Make one
You need Python 3.10 or newer, Pillow and a C compiler (gcc or clang).

1. Render a folder of PNG pictures at 30 a second. The picture *after* the last one must be the first one again. 640 x 344 is large enough.
2. Pack them:

```powershell
python tools/film/make_film.py renders --out my.ozf --fps 30 --quality 200
```

3. Make the theme and look at its preview:

```powershell
python tools/make_theme.py --name "My Film" --film my.ozf --snow 20
```

`--quality`: 20 is close to the original, 200 is good, 600 is small. `--max 6000` looks for the best quality that fits 6000 KB.

**Smaller and smoother:** keep the camera still; only what changes costs room and time. Fine noise costs the most, so remove render noise.
Something that falls or twinkles all the time is better live (`--snow`, `--stars`) than in the film.

In a design (`designkit.py`): `k.film(data)` first, then dots, then the text, then `k.edges()`, which gives all letters a dark edge.

## The file (OZF1)
Little endian. In a theme it lies at a multiple of 4; the backdrop item has kind 11, and the film's place in x (low half) and y (high half).

| Offset | Size | Meaning |
|---|---|---|
| 0 | 4 | `OZF1` |
| 4 | 4 | length of the film, a multiple of 4 |
| 8 | 2, 2 | 320, 172 |
| 12 | 2 | pictures, 1 to 9000 |
| 14 | 1 | pictures a second, 1 to 60 |
| 15 | 1 | 0 |
| 16 | 4 | where the still picture is: 110,080 bytes RGB565, what most of the film shows at each place |
| 20 | 4 | where the book is: 256 shapes of 4 x 4 pixels, 2 bits a pixel, the most used first |
| 24 | 4 | where the table is: the place of each picture, then of the picture that leads from the last back to the first, then the end |

A picture is stored in the display's own order: line 0 is x = 319, a line runs from y = 0 to 171. Four lines are a **strip**, 43 blocks of
4 x 4. A picture starts with 10 bytes, one bit for each strip that changes; for each of those follow runs of blocks. A run is one byte (what kind,
how many) and what the kind needs:

| First byte | Kind | Longest run |
|---|---|---|
| 0x00 | kept as it is | 48 |
| 0x30 | from the still picture | 48 |
| 0x60 | moved from another place of the strip | 32 |
| 0x80 | one colour | 16 |
| 0x90, 0xB0 | a new pair of colours, with its own shape / one from the book | 32, 16 |
| 0xC0, 0xE0 | one of the last 256 pairs, with its own shape / one from the book | 32, 8 |
| 0xE8 | the same, two blocks with one pair | 8 |
| 0xF0 | two pairs, one for two lines each | 8 |
| 0xF8 | every pixel | 8 |

What follows the closing picture was made for the first picture exactly as the screen had it, so exactly that one has to return. The last 16 pictures each repair some strips
on the way there, so that the closing one is no heavier than the others.

A pair of colours gives four: both, and two in between (5:3 and 3:5). The exact reader is `firmware/screen/app/film.h`; the same in Python is
`pc-app/openzoom_app/film.py`; the writer is `tools/film/pack.c`. `firmware/screen/app/test/test_film.py` checks that all three agree and that
damaged films do no harm.

## How the screen plays it
Pictures and text are never drawn on the display itself. A strip is unpacked in the fast memory, the snow and the text are laid over it, and it is
sent while the next one is made, just behind the line the display is showing, so nothing tears. Text is drawn only when it changes.

A theme can have several films that take turns with the weather, and [live parts](screen-parts.md) over them. A film of one or two pictures is a
still picture: nothing is drawn while nothing changes.
