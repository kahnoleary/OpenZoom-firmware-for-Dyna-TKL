// SPDX-License-Identifier: GPL-3.0-or-later
// The three lamps above the arrow keys show what the PC app does: connecting, saving, done (zd_lamps_core.h). At rest they are the owner's own.
#pragma once
#include <stdbool.h>
#include <stdint.h>

// PC app access (VIA custom value id 14), nothing is stored:
//   sub 0 set: [1 connecting, 2 done, 3 saving, 4 stopped]
//   sub 0 get: [1 = the keyboard can do this]
bool zd_lamps_get(uint8_t sub, uint8_t *out);
bool zd_lamps_set(uint8_t sub, const uint8_t *in);
void zd_lamps_indicators(uint8_t led_min, uint8_t led_max);
void zd_lamps_task(void); // call from housekeeping: draws them while the lights are switched off
