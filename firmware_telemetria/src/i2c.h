#ifndef I2C_H
#define I2C_H
#include <stdint.h>

/* I2C1 em PB6 (SCL) / PB7 (SDA), 400 kHz, modo polling com timeout.
 * Todas as funções retornam 0 em sucesso e <0 em erro; nunca travam. */
void i2c_init(void);
int  i2c_write_reg(uint8_t addr, uint8_t reg, uint8_t val);
int  i2c_read_regs(uint8_t addr, uint8_t reg, uint8_t *buf, uint32_t n);
int  i2c_probe(uint8_t addr);
uint32_t i2c_error_count(void);   /* falhas de barramento (timeout, ARLO, BERR) */
uint32_t i2c_nack_count(void);    /* NACKs (dispositivo ausente): não reiniciam o barramento */
/* histórico circular dos últimos 4 erros; *n = total de erros registrados */
typedef struct { uint16_t line, sr1, sr2; uint8_t addr, pins, nack; } i2c_err_t;
const i2c_err_t *i2c_error_hist(uint32_t *n);

#endif
