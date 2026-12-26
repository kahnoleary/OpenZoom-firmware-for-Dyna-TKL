#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# PC side of the live 3D: makes r3d_data.h, compares the renderer with the ideal picture, runs its machine code in the simulator.
#   sh build.sh FOLDER      results go to FOLDER; HOSTCC and CC are the two compilers
set -e
cd "$(dirname "$0")"
OUT=${1:?folder for the results}
HOSTCC=${HOSTCC:-gcc}
CC=${CC:-arm-none-eabi-gcc}
PYTHON=${PYTHON:-python3}
W="-Wall -Wextra -Wno-unused -Wno-parentheses -Wno-misleading-indentation -Wno-missing-field-initializers"
$HOSTCC -O2 -ffast-math $W -o "$OUT/bake.exe" bake.c -lm
$HOSTCC -O2 -ffast-math $W -o "$OUT/check.exe" check.c -lm
"$OUT/bake.exe" ../r3d_data.h "$OUT/expected.bin" ../r3d_back.bin
$PYTHON demo_vase.py "$OUT/vase.obj"
$PYTHON ../../../../tools/make_model.py "$OUT/vase.obj" "$OUT/vase.ozm" --look red --header ../r3d_vase.h
$CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -Ttext=0x11001000 -o "$OUT/sim.elf" sim_main.c
"$OUT/check.exe" "$OUT" &
$PYTHON simulate.py "$OUT/sim.elf" "$OUT/expected.bin" > "$OUT/loops.txt" &
L=$!
$PYTHON simulate.py "$OUT/sim.elf" "$OUT/expected.bin" --frames ${FRAMES:-4} > "$OUT/frames.txt" &
F=$!
$PYTHON compare.py "$OUT/sim.elf" 2 20 > "$OUT/compare.txt" &
R=$!
wait $L || BAD=1
wait $F || BAD=1
wait $R || BAD=1
wait
cat "$OUT/loops.txt" "$OUT/frames.txt" "$OUT/compare.txt"
exit ${BAD:-0}
