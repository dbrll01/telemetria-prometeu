#ifndef BMP280_H
#define BMP280_H
#include <stdint.h>

int bmp280_init(void);   /* 0 = ok */
/* Lê a última conversão. press_q8: pressão em Pa no formato Q24.8;
 * temp_c100: temperatura em centésimos de °C. */
int bmp280_read(uint32_t *press_q8, int32_t *temp_c100);

#endif
