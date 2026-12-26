# The model file of the live 3D (`.ozm`, version 1)

Made by [`tools/make_model.py`](../tools/make_model.py) from `.obj` or `.glb`, opened by `r3_open()` in [`live3d/r3d_model.h`](../firmware/screen/live3d/r3d_model.h).
Little-endian. Read where it lies: nothing is unpacked or copied but the picture, so every part starts at a multiple of 4 bytes from the start of the file, and the file itself must lie at one.

| At | Bytes | |
| --- | --- | --- |
| 0 | 4 | `OZM1` |
| 4 | 4 | size of the whole file, a multiple of 4 |
| 8 | 2 | corners, 1 to 128 |
| 10 | 2 | faces, 1 to 127 |
| 12 | 1 | 1: convex (cannot cover itself: no sorting needed). 2: painted. 4: flat |
| 13 | 1 | 5: the picture has 32 x 32 texels |
| 14 | 2 | radius of the ball around the origin that holds it, in units, at most 80 |
| 16 | 12 | where the corners, the faces and the picture start |
| 28 | 4 | flat: where the directions of the faces start; otherwise 0 |

**A corner, 8 bytes.** x right, y up, z away from the viewer.

| Bits | |
| --- | --- |
| 0 to 11, 12 to 23 of the first word, 0 to 11 of the second | x, y, z in 1/16 unit, signed |
| 24 to 31 of the first word; 12 to 19 and 24 to 31 of the second | the normal in 1/127, signed. Painted: column and row in the picture in 1/8 texel, and 0 |

**A face, 8 bytes.** Four corner numbers in turn: triangles 0 1 2 and 0 2 3; the last two alike: only one triangle. Then, for each of its four edges, what lies behind it: the
face's number times 2, + 1 for its second triangle; 255: nothing. That is how the renderer knows an outline without looking for it. Seen from outside the corners run counter-clockwise.

**Flat.** Every face has one direction for all of it: 4 bytes for each face, x, y, z in 1/127, signed, and 0; the corners' own are 0. Each place is one corner then, whatever number of faces meet there: a cube has 8, not 24.
The converter does this by itself where nothing is round. Files without it stay valid.

**The picture, 2,114 bytes.** RGB565, 32 rows of 32, then the first row again and one texel more. It is what a small mirror ball shows of the room, 28 texels across; with it come
metal, ice, lacquer. Painted: an ordinary picture. The lowest bit of green says that a texel is nearly the same as its neighbours; those are not mixed, which is faster.

Example: a vase of 127 corners and 115 faces takes 4,076 bytes, half of it the picture.

## What the converter does

    python tools/make_model.py vase.glb vase.ozm --look red          brass, steel, ice, red, ink, porcelain, or your own picture of a mirror ball
    python tools/make_model.py dice.obj dice.ozm --paint dice.png    a picture laid on instead of a reflection
    python tools/make_model.py vase.glb vase.ozm --header vase.h     also as a C array

It places and scales the model, makes it simpler until it fits (Garland and Heckbert 1997, the reflections keep the directions of the full model), joins triangles in pairs, and finds
the neighbours. `.glb`: triangles, the parts' own positions, normals, texture coordinates. Not supported, with a message: compressed or sparse data, files in several parts, bones, movement.
Only one material a model. A picture must be square; painted models are not made simpler, so they must fit already. Holes in the surface are reported, as the inside is not drawn.

A file may come from anywhere: `r3_open()` checks every number the renderer relies on, and refuses the file otherwise. Tests: `app/test/test_model.py`.
