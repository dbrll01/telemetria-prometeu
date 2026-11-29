/*
 * icm20948.c — TDK ICM-20948 (acel + giro) e magnetômetro AK09916 interno.
 * O AK09916 é lido no barramento principal com o modo bypass do ICM
 * (INT_PIN_CFG.BYPASS_EN), sem usar o mestre I2C auxiliar: mais simples
 * e uma transação a menos por ciclo.
 */
#include "icm20948.h"
#include "i2c.h"
#include "board.h"
#include "config.h"

/* banco 0 */
#define B0_WHO_AM_I      0x00
#define B0_USER_CTRL     0x03
#define B0_PWR_MGMT_1    0x06
#define B0_PWR_MGMT_2    0x07
#define B0_INT_PIN_CFG   0x0F
#define B0_ACCEL_XOUT_H  0x2D
/* banco 2 */
#define B2_GYRO_SMPLRT   0x00
#define B2_GYRO_CONFIG_1 0x01
#define B2_ACCEL_SMPLRT2 0x11
#define B2_ACCEL_CONFIG  0x14
/* qualquer banco */
#define REG_BANK_SEL     0x7F
#define WHO_AM_I_VAL     0xEA

/* AK09916 */
#define AK_WIA2   0x01
#define AK_ST1    0x10
#define AK_CNTL2  0x31
#define AK_CNTL3  0x32

static uint8_t s_addr;

static int wr(uint8_t r, uint8_t v) { return i2c_write_reg(s_addr, r, v); }
static int bank(uint8_t b)          { return wr(REG_BANK_SEL, (uint8_t)(b << 4)); }

int icm20948_init(void)
{
    uint8_t id = 0;
    s_addr = ICM20948_ADDR_A;
    if (i2c_read_regs(s_addr, B0_WHO_AM_I, &id, 1) || id != WHO_AM_I_VAL) {
        s_addr = ICM20948_ADDR_B;
        if (i2c_read_regs(s_addr, B0_WHO_AM_I, &id, 1) || id != WHO_AM_I_VAL) return -1;
    }

    if (bank(0)) return -1;
    (void)wr(B0_PWR_MGMT_1, 0x80);          /* reset do dispositivo */
    delay_ms(15);
    if (bank(0))                     return -1;
    if (wr(B0_PWR_MGMT_1, 0x01))     return -1;   /* acorda, clock automático (PLL) */
    delay_ms(5);
    if (wr(B0_PWR_MGMT_2, 0x00))     return -1;   /* acel e giro ligados */
    if (wr(B0_USER_CTRL, 0x00))      return -1;   /* mestre I2C aux desligado */
    if (wr(B0_INT_PIN_CFG, 0x02))    return -1;   /* BYPASS_EN */

    if (bank(2)) return -1;
    if (wr(B2_GYRO_SMPLRT, 0))       return -1;   /* 1,1 kHz */
    /* GYRO_CONFIG_1: DLPFCFG=3 (~51 Hz), FS=±2000 °/s, DLPF ligado */
    if (wr(B2_GYRO_CONFIG_1, (3u << 3) | (3u << 1) | 1u)) return -1;
    if (wr(B2_ACCEL_SMPLRT2, 0))     return -1;
    /* ACCEL_CONFIG: DLPFCFG=3 (~50 Hz), FS=±16 g, DLPF ligado */
    if (wr(B2_ACCEL_CONFIG, (3u << 3) | (3u << 1) | 1u)) return -1;
    if (bank(0)) return -1;
    return 0;
}

int icm20948_mag_init(void)
{
    uint8_t id = 0;
    if (i2c_read_regs(AK09916_ADDR, AK_WIA2, &id, 1) || id != 0x09) return -1;
    (void)i2c_write_reg(AK09916_ADDR, AK_CNTL3, 0x01);   /* reset */
    delay_ms(2);
    return i2c_write_reg(AK09916_ADDR, AK_CNTL2, 0x08);  /* contínuo 100 Hz */
}

int icm20948_read(int16_t acc[3], int16_t gyr[3])
{
    uint8_t d[12];
    if (i2c_read_regs(s_addr, B0_ACCEL_XOUT_H, d, 12)) return -1;
    for (int i = 0; i < 3; i++) {
        acc[i] = (int16_t)((d[2 * i] << 8) | d[2 * i + 1]);       /* big-endian */
        gyr[i] = (int16_t)((d[6 + 2 * i] << 8) | d[6 + 2 * i + 1]);
    }
    return 0;
}

int icm20948_read_mag(int16_t mag[3])
{
    /* ST1, HXL..HZH, TMPS, ST2 — ler ST2 libera o próximo dado */
    uint8_t d[9];
    if (i2c_read_regs(AK09916_ADDR, AK_ST1, d, 9)) return -1;
    if (!(d[0] & 0x01)) return 1;                 /* DRDY = 0 */
    if (d[8] & 0x08)    return 1;                 /* HOFL: saturação */
    for (int i = 0; i < 3; i++)
        mag[i] = (int16_t)(d[1 + 2 * i] | (d[2 + 2 * i] << 8));   /* little-endian */
    return 0;
}
