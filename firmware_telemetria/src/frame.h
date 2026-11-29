/*
 * frame.h — quadro de telemetria de 57 bytes (TCC, Quadro 3).
 * Little-endian, empacotado. O receptor deve usar exatamente este layout.
 *
 *  off  tam  campo              unidade
 *   0    1   id                 —
 *   1    4   seq                contador de quadros adquiridos
 *   5    4   t_ms               ms desde o boot
 *   9    6   acc[3]             bruto, 2048 LSB/g (±16 g)
 *  15    6   gyr[3]             bruto, 16,4 LSB/(°/s) (±2000 °/s)
 *  21    6   mag[3]             bruto, 0,15 µT/LSB
 *  27    4   press_cpa          Pa × 100
 *  31    2   temp_c100          °C × 100 (do BMP280; TMP117 na placa final)
 *  33    4   alt_baro_cm        cm acima do ponto de lançamento
 *  37    4   lat_e7             graus × 1e7
 *  41    4   lon_e7             graus × 1e7
 *  45    4   alt_gnss_cm        cm (MSL)
 *  49    1   gnss               bits 7-6: qualidade do fix (0-3); 5-0: satélites
 *  50    4   dist_h_cm          cm do ponto de lançamento
 *  54    1   flags              ver FLG_*
 *  55    2   crc                CRC-16/CCITT-FALSE dos bytes 0..54
 */
#ifndef FRAME_H
#define FRAME_H
#include <stdint.h>

typedef struct __attribute__((packed)) {
    uint8_t  id;
    uint32_t seq;
    uint32_t t_ms;
    int16_t  acc[3];
    int16_t  gyr[3];
    int16_t  mag[3];
    uint32_t press_cpa;
    int16_t  temp_c100;
    int32_t  alt_baro_cm;
    int32_t  lat_e7;
    int32_t  lon_e7;
    int32_t  alt_gnss_cm;
    uint8_t  gnss;
    uint32_t dist_h_cm;
    uint8_t  flags;
    uint16_t crc;
} frame_t;

_Static_assert(sizeof(frame_t) == 57, "quadro deve ter 57 bytes");

/* flags (byte 54) */
#define FLG_STATE_MASK  0x03u   /* 0 solo, 1 subida, 2 descida, 3 pousado */
#define FLG_BARO_OK     0x04u
#define FLG_IMU_OK      0x08u
#define FLG_MAG_OK      0x10u
#define FLG_GNSS_OK     0x20u   /* fix válido e recente */
#define FLG_WDT_RESET   0x40u   /* houve reset por watchdog desde a energização */
#define FLG_RADIO_RST   0x80u   /* rádio foi reiniciado por timeout */

enum { ST_PAD = 0, ST_ASCENT = 1, ST_DESCENT = 2, ST_LANDED = 3 };

/* CRC-16/CCITT-FALSE (poli 0x1021, início 0xFFFF), sem tabela */
static inline uint16_t crc16_ccitt(const uint8_t *p, uint32_t n)
{
    uint16_t crc = 0xFFFFu;
    while (n--) {
        uint8_t x = (uint8_t)((crc >> 8) ^ *p++);
        x ^= (uint8_t)(x >> 4);
        crc = (uint16_t)((crc << 8) ^ ((uint16_t)x << 12) ^ ((uint16_t)x << 5) ^ x);
    }
    return crc;
}

#endif
