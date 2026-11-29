/*
 * bmp280.c — Bosch BMP280 por I2C, modo normal.
 * Pressão ×16, temperatura ×2, filtro IIR 4, standby 0,5 ms → ~26 Hz.
 * IIR baixo de propósito: coeficiente alto suaviza mais, porém atrasa
 * a resposta e "achata" o apogeu.
 * Compensação inteira de 64 bits do datasheet (BST-BMP280-DS001).
 */
#include "bmp280.h"
#include "i2c.h"
#include "config.h"

#define REG_CALIB   0x88
#define REG_ID      0xD0
#define REG_RESET   0xE0
#define REG_CTRL    0xF4
#define REG_CONFIG  0xF5
#define REG_DATA    0xF7
#define CHIP_ID     0x58

static uint16_t T1, P1;
static int16_t  T2, T3, P2, P3, P4, P5, P6, P7, P8, P9;

static inline uint16_t u16le(const uint8_t *b) { return (uint16_t)(b[0] | (b[1] << 8)); }

int bmp280_init(void)
{
    uint8_t id = 0, c[24];
    if (i2c_read_regs(BMP280_ADDR, REG_ID, &id, 1) || id != CHIP_ID) return -1;
    if (i2c_read_regs(BMP280_ADDR, REG_CALIB, c, sizeof c)) return -1;

    T1 = u16le(&c[0]);           T2 = (int16_t)u16le(&c[2]);  T3 = (int16_t)u16le(&c[4]);
    P1 = u16le(&c[6]);           P2 = (int16_t)u16le(&c[8]);  P3 = (int16_t)u16le(&c[10]);
    P4 = (int16_t)u16le(&c[12]); P5 = (int16_t)u16le(&c[14]); P6 = (int16_t)u16le(&c[16]);
    P7 = (int16_t)u16le(&c[18]); P8 = (int16_t)u16le(&c[20]); P9 = (int16_t)u16le(&c[22]);

    /* config: t_sb = 0,5 ms (000), filtro = 4 (010), sem SPI 3 fios */
    if (i2c_write_reg(BMP280_ADDR, REG_CONFIG, (0u << 5) | (2u << 2))) return -1;
    /* ctrl_meas: osrs_t = x2 (010), osrs_p = x16 (101), modo normal (11) */
    if (i2c_write_reg(BMP280_ADDR, REG_CTRL, (2u << 5) | (5u << 2) | 3u)) return -1;
    return 0;
}

int bmp280_read(uint32_t *press_q8, int32_t *temp_c100)
{
    uint8_t d[6];
    if (i2c_read_regs(BMP280_ADDR, REG_DATA, d, 6)) return -1;

    int32_t adc_P = (int32_t)(((uint32_t)d[0] << 12) | ((uint32_t)d[1] << 4) | (d[2] >> 4));
    int32_t adc_T = (int32_t)(((uint32_t)d[3] << 12) | ((uint32_t)d[4] << 4) | (d[5] >> 4));
    if (adc_P == 0x80000 || adc_T == 0x80000) return -2;   /* ainda sem conversão */

    /* temperatura */
    int32_t v1 = ((((adc_T >> 3) - ((int32_t)T1 << 1))) * (int32_t)T2) >> 11;
    int32_t v2 = (((((adc_T >> 4) - (int32_t)T1) * ((adc_T >> 4) - (int32_t)T1)) >> 12)
                 * (int32_t)T3) >> 14;
    int32_t t_fine = v1 + v2;
    *temp_c100 = (t_fine * 5 + 128) >> 8;

    /* pressão (Q24.8 Pa) */
    int64_t a = (int64_t)t_fine - 128000;
    int64_t b = a * a * (int64_t)P6;
    b += (a * (int64_t)P5) << 17;
    b += (int64_t)P4 << 35;
    a = ((a * a * (int64_t)P3) >> 8) + ((a * (int64_t)P2) << 12);
    a = ((((int64_t)1) << 47) + a) * (int64_t)P1 >> 33;
    if (a == 0) return -3;
    int64_t p = 1048576 - adc_P;
    p = (((p << 31) - b) * 3125) / a;
    a = ((int64_t)P9 * (p >> 13) * (p >> 13)) >> 25;
    b = ((int64_t)P8 * p) >> 19;
    p = ((p + a + b) >> 8) + ((int64_t)P7 << 4);
    *press_q8 = (uint32_t)p;
    return 0;
}
