/*
 * sim.h — simulação HIL: voos reais gravados no firmware substituem o barômetro e a IMU.
 *
 * Comando "sim N" (USB) toca o voo N a 25 Hz; o resto do firmware (cálculo de altitude,
 * fases de voo, quadro, rádio, modo DevKit) roda exatamente como num voo real.
 * Quadros simulados: mag = { SIM_MAG_MARCA, N, amostra } (valor impossível para o AK09916)
 * e FLG_MAG_OK = 0. A temperatura e o GNSS continuam sendo os reais.
 */
#ifndef SIM_H
#define SIM_H
#include <stdint.h>

#define SIM_MAG_MARCA 0x7FFF       /* > fundo de escala do AK09916 (±32752): marca quadro simulado */

typedef struct {
    uint32_t press_q8;             /* Pa × 256 (formato do driver do BMP280) */
    int16_t  acc[3];               /* 2048 LSB/g */
    int16_t  gyr[3];               /* 16,4 LSB/(°/s) */
} sim_amostra_t;

typedef struct {
    const char          *nome;
    const sim_amostra_t *a;
    uint32_t             n;
    int32_t              apogeu_cm;    /* do log, para conferir */
    uint32_t             n_reais;      /* amostras vindas do log (o resto é sintético) */
} sim_voo_t;

extern const sim_voo_t sim_voos[];
extern const uint32_t  sim_n_voos;

#endif
