// What the keyboard's screen files need of QMK and ChibiOS, for the PC (link_sim.c).
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define QK_KB_8 8
#define QK_KB_9 9
#define QK_KB_10 10
#define QK_KB_11 11
#define QK_KB_13 13
typedef struct {
    int unused;
} keyrecord_t;
extern uint32_t layer_state;
static inline uint8_t get_highest_layer(uint32_t s) {
    return (uint8_t)(s ? 1 : 0);
}
uint32_t timer_read32(void);
static inline uint32_t timer_elapsed32(uint32_t t) {
    return timer_read32() - t;
}
