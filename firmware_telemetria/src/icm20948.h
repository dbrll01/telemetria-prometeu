#ifndef ICM20948_H
#define ICM20948_H
#include <stdint.h>

/* Escalas: acelerômetro ±16 g (2048 LSB/g), giroscópio ±2000 °/s
 * (16,4 LSB/(°/s)), magnetômetro AK09916 0,15 µT/LSB. */
#define ICM_ACC_LSB_PER_G   2048

int icm20948_init(void);           /* 0 = ok; detecta 0x68 ou 0x69 */
int icm20948_mag_init(void);       /* 0 = ok (AK09916 via bypass)   */
int icm20948_read(int16_t acc[3], int16_t gyr[3]);
/* 0 = dado novo, 1 = sem dado novo (mantém o anterior), <0 = erro */
int icm20948_read_mag(int16_t mag[3]);

#endif
