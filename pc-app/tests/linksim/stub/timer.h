#pragma once
#include "quantum.h"
void raw_hid_send(uint8_t *data, uint8_t length);
bool via_command_kb(uint8_t *data, uint8_t length);
