#ifndef GPS_H
#define GPS_H
#include <stdint.h>

typedef struct {
    int32_t  lat_e7;      /* graus × 1e7 */
    int32_t  lon_e7;
    int32_t  alt_cm;      /* altitude MSL */
    uint8_t  fix;         /* 0 = sem solução, 1 = GPS, 2 = DGPS ... */
    uint8_t  sats;
    uint32_t t_ms;        /* millis() da última sentença GGA válida */
} gps_fix_t;

void gps_init(void);      /* USART2 9600 + DMA circular + config UBX */
void gps_poll(void);      /* consome bytes do DMA; chamar no laço */
const gps_fix_t *gps_get(void);

#endif
