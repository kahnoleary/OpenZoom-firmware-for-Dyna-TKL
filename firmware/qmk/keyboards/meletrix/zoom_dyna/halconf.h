// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#define HAL_USE_PWM TRUE    // RGB
#define HAL_USE_SERIAL TRUE // screen and radio
// 230400 baud is about 23 bytes per millisecond.
// The screen's queue holds two upload frames (458 bytes each): one on the wire, the next one behind it.
#define SERIAL_BUFFERS_SIZE 1024

#include_next <halconf.h>
