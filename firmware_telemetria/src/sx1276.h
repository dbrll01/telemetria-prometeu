#ifndef SX1276_H
#define SX1276_H
#include <stdint.h>

/* SPI1: PA5 SCK, PA6 MISO, PA7 MOSI, PA4 NSS; PB0 RESET; PB1 DIO0 (EXTI1) */
int  sx1276_init(void);                                /* 0 = ok */
void sx1276_send(const uint8_t *data, uint8_t len);    /* não bloqueia */
/* 1 se o DIO0 sinalizou TxDone desde a última chamada (limpa a flag) */
int  sx1276_tx_done(void);
uint8_t sx1276_version(void);   /* RegVersion lido no último init (0x12 = SX1276) */

#endif
