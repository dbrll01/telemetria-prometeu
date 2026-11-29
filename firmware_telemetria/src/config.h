/*
 * config.h — parâmetros do sistema de telemetria (protótipo de bancada)
 * Alvo: WeAct Black Pill STM32F411CEU6, HSE 25 MHz, SYSCLK 96 MHz
 *
 * Os parâmetros do rádio seguem o TCC: 915 MHz (faixa 915–928 MHz),
 * SF7, BW 125 kHz, CR 4/5, preâmbulo de 8 símbolos, cabeçalho explícito,
 * CRC ativo, +17 dBm na saída PA_BOOST, carga útil de 57 bytes.
 */
#ifndef CONFIG_H
#define CONFIG_H

/* ---------------- Identificação ---------------- */
#define SYSTEM_ID              0xA5u      /* 1º byte do quadro */

/* ---------------- Rádio LoRa (SX1276) ---------------- */
/* 915,2 MHz: com BW de 125 kHz o canal ocupa 915,1375–915,2625 MHz,
 * inteiro dentro da faixa 915–928 MHz (Anatel). 915,0 MHz invadiria
 * a borda inferior.                                                    */
#define LORA_FREQ_HZ           915200000UL
#define LORA_SF                7u         /* 7..12                     */
#define LORA_BW_CODE           7u         /* 7 = 125 kHz (RegModemConfig1) */
#define LORA_CR_CODE           1u         /* 1 = 4/5                   */
#define LORA_PREAMBLE          8u
#define LORA_SYNC_WORD         0x12u      /* rede privada              */
#define LORA_TX_POWER_DBM      17         /* PA_BOOST, 2..17 dBm       */
#define LORA_OCP_MA            120u       /* limite de corrente do PA  */

/* Intervalo mínimo entre transmissões. Com SF7 o tempo no ar de um quadro
 * de 57 B é ~108 ms (TCC, Tabela 1); 0 = transmite assim que o rádio
 * fica livre (~9 quadros/s).                                           */
#define TX_MIN_INTERVAL_MS     0u
#define TX_TIMEOUT_MS          4000u      /* cobre SF12 (~2,6 s)       */

/* ---------------- Aquisição ---------------- */
#define ACQ_PERIOD_MS          40u        /* 25 Hz (limite do BMP280 c/ x16) */
#define P0_CAL_SAMPLES         32u        /* média da pressão de solo  */

/* ---------------- Detecção de fases de voo ---------------- */
#define LIFTOFF_ALT_CM         2000       /* 20 m acima do solo        */
#define LIFTOFF_ACC_G          3          /* |a| > 3 g ...             */
#define LIFTOFF_ACC_SAMPLES    3          /* ... por 3 amostras (120 ms) */
#define APOGEE_DROP_CM         500        /* 5 m abaixo do máximo      */
#define APOGEE_SAMPLES         3
#define LANDED_WINDOW_MS       5000u      /* altura estável por 5 s    */
#define LANDED_BAND_CM         200        /* variação < 2 m            */

/* ---------------- Watchdog ---------------- */
#define IWDG_TIMEOUT_MS        1000u      /* LSI ~32 kHz, /64 → 500 Hz */

/* ---------------- Barramentos ---------------- */
#define I2C_TIMEOUT_MS         3u
#define SENSOR_RETRY_MS        2000u      /* nova tentativa de init    */
#define GNSS_STALE_MS          2000u      /* sem GGA → GNSS inválido   */

/* ---------------- Modo DevKit (opcional, desligado por padrão) ----------------
 * Embala o quadro num "Unconfirmed Data Down" LoRaWAN 1.0.x para que o módulo
 * SMW-SX1276M0 do RoboCore IoT DevKit (modo P2P, firmware fechado) o aceite e
 * entregue ao host. Liga/desliga pela USB: "devkit" / "tcc". Os parâmetros de
 * rádio NÃO mudam; só o conteúdo do pacote (+13 bytes, ~123 ms em SF7).
 * As chaves abaixo são de TESTE e precisam ser as mesmas gravadas no módulo:
 *   AT+DADDR 26011BDA
 *   AT+NWKSKEY 2B7E151628AED2A6ABF7158809CF4F3C
 *   AT+APPSKEY 000102030405060708090A0B0C0D0E0F                              */
#define DEVKIT_DEVADDR         0x26011BDAu
#define DEVKIT_NWKSKEY         { 0x2B,0x7E,0x15,0x16,0x28,0xAE,0xD2,0xA6,0xAB,0xF7,0x15,0x88,0x09,0xCF,0x4F,0x3C }
#define DEVKIT_APPSKEY         { 0x00,0x01,0x02,0x03,0x04,0x05,0x06,0x07,0x08,0x09,0x0A,0x0B,0x0C,0x0D,0x0E,0x0F }
#define DEVKIT_PORT_FRAME      1u         /* quadro completo de 57 B           */
#define DEVKIT_PORT_EVENT      3u         /* evento de voo (decolagem, apogeu, pouso) */
#define DEVKIT_EVENT_REPEATS   3u         /* cada evento vai 3x: o módulo perde ~1 em 2 */
/* Intervalo mínimo entre pacotes no modo DevKit: o MCU do módulo precisa de tempo
 * para ler e entregar cada pacote; com pacotes colados ele lê bytes deslocados
 * (ADDRESS_FAIL / MIC_FAIL com CRC físico ok). Ajustável por "devkit <ms>".       */
#define DEVKIT_MIN_INTERVAL_MS 250u
/* Formato do rádio ao ligar (os comandos "tcc", "devkit" e "alcance" trocam em tempo de execução):
 *   0 = LoRa puro do TCC (quadro de 57 B, envio contínuo)
 *   1 = modo DevKit (quadro embalado em LoRaWAN, a cada DEVKIT_MIN_INTERVAL_MS)
 *   2 = ensaio de alcance: a cada ALCANCE_CICLO pacotes, 1 DevKit (posição GNSS + FCnt, para saber
 *       onde o foguete está e quantos pacotes saíram) e os demais LoRa puro do TCC; todos espaçados de
 *       DEVKIT_MIN_INTERVAL_MS. Mesmo rádio (SF7, 125 kHz, 4/5, 915,2 MHz, +17 dBm) nos dois tipos. */
#define LINK_MODE_DEFAULT      2
#define ALCANCE_CICLO          4u         /* 1 DevKit + 3 TCC por ciclo (1 s com 250 ms entre pacotes) */

/* ---------------- Log de depuração (USB CDC) ---------------- */
#define LOG_PERIOD_MS          1000u      /* uma linha de status por segundo */

/* Endereços I2C (7 bits) */
#define BMP280_ADDR            0x76u      /* SDO em GND                */
#define ICM20948_ADDR_A        0x68u      /* AD0 = 0                   */
#define ICM20948_ADDR_B        0x69u      /* AD0 = 1 (jumper AD0-H)    */
#define AK09916_ADDR           0x0Cu      /* magnetômetro interno (bypass) */

#endif
