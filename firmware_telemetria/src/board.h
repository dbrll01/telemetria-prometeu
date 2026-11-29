#ifndef BOARD_H
#define BOARD_H
#include <stdint.h>
#include "stm32f4xx.h"

#define SYSCLK_HZ   96000000UL
#define APB1_HZ     48000000UL
#define APB2_HZ     96000000UL

extern volatile uint32_t g_ms;            /* incrementado pelo SysTick */
static inline uint32_t millis(void) { return g_ms; }

void     board_init(void);                /* clock, SysTick, GPIO, LED */
void     delay_ms(uint32_t ms);
void     led_toggle(void);
void     led_set(int on);

/* Watchdog independente (IWDG) */
void     iwdg_start(uint32_t timeout_ms);
static inline void iwdg_kick(void) { IWDG->KR = 0xAAAAu; }

/* Causa do último reset (lida uma vez no boot) */
#define RST_POWER   (1u << 0)   /* POR / BOR            */
#define RST_IWDG    (1u << 1)   /* watchdog independente */
#define RST_PIN     (1u << 2)   /* botão NRST           */
#define RST_SOFT    (1u << 3)
uint32_t reset_cause(void);

/* Registradores de backup (sobrevivem a reset de watchdog) */
void     bkp_init(void);
uint32_t bkp_read(uint32_t idx);
void     bkp_write(uint32_t idx, uint32_t val);

uint8_t  board_hse_ok(void);              /* 1 se o cristal de 25 MHz partiu */

#endif
