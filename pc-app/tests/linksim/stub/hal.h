#pragma once
#include "quantum.h"
typedef struct {
    uint32_t STS, CTRL1, CTRL2, CTRL3;
} USART_TypeDef;
#define USART_CTRL1_PERRIEN 1u
#define USART_CTRL2_BFIEN 1u
#define USART_CTRL3_ERRIEN 1u
#define USART_STS_TDC 1u
typedef struct {
    uint32_t speed, ctrl1, ctrl2, ctrl3;
} SerialConfig;
typedef struct {
    int unused;
} output_queue_t;
typedef struct {
    int            state;
    output_queue_t oqueue;
    USART_TypeDef *usart;
} SerialDriver;
extern SerialDriver SD5;
#define SD_READY 2
#define TIME_IMMEDIATE 0
void   sdStart(SerialDriver *d, const SerialConfig *c);
void   sdStop(SerialDriver *d);
size_t sdWriteTimeout(SerialDriver *d, const uint8_t *b, size_t n, int t);
size_t sdReadTimeout(SerialDriver *d, uint8_t *b, size_t n, int t);
size_t oqGetEmptyI(output_queue_t *q);
bool   oqIsEmptyI(output_queue_t *q);
#define osalSysLock() ((void)0)
#define osalSysUnlock() ((void)0)
#define __get_PRIMASK() 0u
#define __set_PRIMASK(x) ((void)(x))
#define __disable_irq() ((void)0)
#define GPIOA 0
#define GPIOB 1
#define GPIOC 2
#define PAL_LINE(p, n) ((p)*16 + (n))
#define PAL_MODE_OUTPUT_PUSHPULL 0
#define PAL_MODE_MUX(n) (n)
#define PAL_AT32_OMODE_PUSHPULL 0
#define PAL_AT32_PULL_PULLUP 0
#define PAL_HIGH 1
#define PAL_LOW 0
#define palSetLineMode(l, m) ((void)(l), (void)(m))
#define palWriteLine(l, v) ((void)(l), (void)(v))
#define palReadLine(l) ((void)(l), 1)
