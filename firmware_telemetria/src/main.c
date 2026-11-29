/*
 * main.c — unidade embarcada de telemetria (protótipo de bancada)
 *
 * Laço cooperativo, sem RTOS:
 *   - aquisição a 25 Hz (BMP280 + ICM-20948 + AK09916) e montagem do quadro;
 *   - GNSS consumido do buffer DMA a cada volta;
 *   - rádio transmite o quadro mais recente sempre que está livre
 *     (TxDone por interrupção) — a taxa fica limitada pelo tempo no ar;
 *   - entre eventos a CPU dorme (WFI) até o próximo tick de 1 ms.
 *
 * Watchdog por flags: cada tarefa marca seu bit ao completar um ciclo.
 * O IWDG só é realimentado quando TODOS os bits foram marcados desde a
 * última realimentação. Se qualquer tarefa travar, o MCU reinicia em ~1 s.
 * Após um reset por watchdog, o estado de voo, a pressão de referência
 * (p0), o contador de sequência e o ponto de lançamento são recuperados
 * dos registradores de backup — sem recalibrar no meio do voo.
 */
#include <math.h>
#include <string.h>
#include "board.h"
#include "config.h"
#include "i2c.h"
#include "bmp280.h"
#include "icm20948.h"
#include "gps.h"
#include "sx1276.h"
#include "frame.h"
#include "usb_cdc.h"
#include "lorawan_p2p.h"
#include "sim.h"

/* ---------------- Watchdog por flags ---------------- */
#define WDF_LOOP   (1u << 0)
#define WDF_ACQ    (1u << 1)
#define WDF_RADIO  (1u << 2)
#define WDF_ALL    (WDF_LOOP | WDF_ACQ | WDF_RADIO)
static uint32_t s_wdf;

static inline void wdg_check(void)
{
    if ((s_wdf & WDF_ALL) == WDF_ALL) { iwdg_kick(); s_wdf = 0; }
}

/* ---------------- Registradores de backup ---------------- */
#define BKP_MAGIC_VAL  0x54454C31u          /* "TEL1" */
enum { BK_MAGIC, BK_P0, BK_STATE, BK_SEQ, BK_LAT0, BK_LON0, BK_MAXALT, BK_LP_VALID, BK_LW_FCNT };
static uint32_t s_lw_fcnt;                     /* contador LoRaWAN (FCnt), no registrador de backup */

/* ---------------- Estado ---------------- */
static frame_t  s_frame;
static uint8_t  s_frame_ready;

static uint8_t  s_baro_ok, s_imu_ok, s_mag_ok, s_radio_ok;
static uint8_t  s_state = ST_PAD;
static uint8_t  s_sticky;                    /* FLG_WDT_RESET | FLG_RADIO_RST */
static uint32_t s_seq;

static float    s_p0;                        /* Pa */
static uint8_t  s_p0_valid;
static float    s_p0_acc;
static uint32_t s_p0_n;

static int32_t  s_alt_cm, s_max_alt_cm;
static int      s_lift_cnt, s_apo_cnt;
static int32_t  s_land_ref_cm;
static uint32_t s_land_t0;

static int32_t  s_lat0, s_lon0;
static uint8_t  s_lp_valid;
static float    s_coslat0 = 1.0f;

static int16_t  s_acc[3], s_gyr[3], s_mag[3];
static uint32_t s_press_q8;
/* Saída USB em binário: cada quadro de 57 B, a 25 Hz, para o supervisório.
 * Liga com o comando "bin"; desliga com "txt" ou ao fechar a porta (DTR). */
static uint8_t  s_usb_bin;
static uint32_t s_bmp_fail;
static int32_t  s_temp_c100;

/* ---------------- Utilidades ---------------- */
/* Simulação HIL (sim.h) e ponto de lançamento fixado à mão (comando "rampa") */
static uint32_t s_sim;                         /* 0 = sensores reais; N = tocando sim_voos[N-1] */
static uint32_t s_sim_i;                       /* próxima amostra do voo */
static uint8_t  s_lp_locked;                   /* 1 = rampa fixada por comando: não segue o GNSS no solo */
static uint8_t  s_gnss_ok;

static void set_launch_point(int32_t lat, int32_t lon)
{
    s_lat0 = lat; s_lon0 = lon; s_lp_valid = 1;
    s_coslat0 = cosf((float)lat * 1e-7f * 0.01745329252f);
    bkp_write(BK_LAT0, (uint32_t)lat);
    bkp_write(BK_LON0, (uint32_t)lon);
    bkp_write(BK_LP_VALID, 1);
}

static uint32_t horiz_dist_cm(int32_t lat, int32_t lon)
{
    if (!s_lp_valid) return 0;
    const float k = 1e-7f * 0.01745329252f * 6371000.0f * 100.0f;   /* e7 graus → cm */
    float dy = (float)(lat - s_lat0) * k;
    float dx = (float)(lon - s_lon0) * k * s_coslat0;
    return (uint32_t)sqrtf(dx * dx + dy * dy);
}

static void restore_or_reset_backup(void)
{
    bkp_init();
    if ((reset_cause() & RST_IWDG) && bkp_read(BK_MAGIC) == BKP_MAGIC_VAL) {
        uint32_t p0 = bkp_read(BK_P0);
        if (p0) { memcpy(&s_p0, &p0, 4); s_p0_valid = 1; }
        s_state       = (uint8_t)(bkp_read(BK_STATE) & FLG_STATE_MASK);
        s_seq         = bkp_read(BK_SEQ);
        s_max_alt_cm  = (int32_t)bkp_read(BK_MAXALT);
        if (bkp_read(BK_LP_VALID))
            set_launch_point((int32_t)bkp_read(BK_LAT0), (int32_t)bkp_read(BK_LON0));
        s_sticky |= FLG_WDT_RESET;
    } else {
        for (uint32_t i = BK_MAGIC; i <= BK_LP_VALID; i++) bkp_write(i, 0);
        bkp_write(BK_MAGIC, BKP_MAGIC_VAL);
    }
    if (reset_cause() & RST_IWDG) s_sticky |= FLG_WDT_RESET;
    s_lw_fcnt = bkp_read(BK_LW_FCNT);          /* fora do bloco acima: vale também após NRST */
}

static void devkit_queue_event(uint8_t new_state, uint32_t now);   /* modo DevKit, abaixo */

/* ---------------- Máquina de estados de voo ---------------- */
static void flight_update(uint32_t now)
{
    uint8_t prev_state = s_state;
    int32_t a2 = (int32_t)s_acc[0] * s_acc[0] + (int32_t)s_acc[1] * s_acc[1]
               + (int32_t)s_acc[2] * s_acc[2];
    const int32_t g_lim = LIFTOFF_ACC_G * ICM_ACC_LSB_PER_G;

    switch (s_state) {
    case ST_PAD:
        s_lift_cnt = ((s_imu_ok || s_sim) && a2 > g_lim * g_lim) ? s_lift_cnt + 1 : 0;
        if ((s_p0_valid && s_alt_cm > LIFTOFF_ALT_CM) || s_lift_cnt >= LIFTOFF_ACC_SAMPLES) {
            s_state = ST_ASCENT;
            s_max_alt_cm = s_alt_cm;
        }
        break;

    case ST_ASCENT:
        if (s_alt_cm > s_max_alt_cm) { s_max_alt_cm = s_alt_cm; s_apo_cnt = 0; }
        else if (s_alt_cm < s_max_alt_cm - APOGEE_DROP_CM) {
            if (++s_apo_cnt >= APOGEE_SAMPLES) {
                s_state = ST_DESCENT;
                s_land_ref_cm = s_alt_cm; s_land_t0 = now;
            }
        }
        break;

    case ST_DESCENT: {
        int32_t d = s_alt_cm - s_land_ref_cm;
        if (d < 0) d = -d;
        if (d > LANDED_BAND_CM) { s_land_ref_cm = s_alt_cm; s_land_t0 = now; }
        else if ((now - s_land_t0) >= LANDED_WINDOW_MS) s_state = ST_LANDED;
        break;
    }

    default: break;
    }
    bkp_write(BK_STATE, s_state);
    bkp_write(BK_MAXALT, (uint32_t)s_max_alt_cm);
    if (s_state != prev_state) devkit_queue_event(s_state, now);
}

/* ---------------- Simulação HIL ---------------- */
/* Começa um voo do zero: estado SOLO, p0 recalibrado com as primeiras amostras da rampa do voo. */
static void flight_reset(void)
{
    s_state = ST_PAD; s_max_alt_cm = 0; s_alt_cm = 0;
    s_lift_cnt = 0; s_apo_cnt = 0;
    s_p0_valid = 0; s_p0_acc = 0.0f; s_p0_n = 0;
    bkp_write(BK_STATE, s_state); bkp_write(BK_MAXALT, 0); bkp_write(BK_P0, 0);
}

static void sim_start(uint32_t n) { s_sim = n; s_sim_i = 0; flight_reset(); }
static void sim_stop(void)
{
    s_sim = 0; s_sim_i = 0;
    memset(s_acc, 0, sizeof s_acc); memset(s_gyr, 0, sizeof s_gyr); memset(s_mag, 0, sizeof s_mag);
    flight_reset();
}

/* ---------------- Aquisição e montagem do quadro ---------------- */
static void acquire(uint32_t now)
{
    /* simulação: a amostra do voo gravado substitui pressão e IMU (a temperatura continua real) */
    const sim_amostra_t *sa = 0;
    if (s_sim) {
        const sim_voo_t *v = &sim_voos[s_sim - 1u];
        sa = &v->a[s_sim_i < v->n ? s_sim_i : v->n - 1u];
        if (s_sim_i < v->n) s_sim_i++;
    }

    /* barômetro */
    if (s_baro_ok || sa) {
        int r = 0;
        if (s_baro_ok) {
            r = bmp280_read(&s_press_q8, &s_temp_c100);
            if (r == -1) { s_baro_ok = 0; s_bmp_fail++; }  /* erro de barramento: reinit depois */
        }
        if (sa) { s_press_q8 = sa->press_q8; r = 0; }
        if (r == 0) {
            float p = (float)s_press_q8 * (1.0f / 256.0f);
            if (!s_p0_valid) {                      /* calibração do solo, sem bloquear */
                s_p0_acc += p;
                if (++s_p0_n >= P0_CAL_SAMPLES) {
                    s_p0 = s_p0_acc / (float)s_p0_n;
                    s_p0_valid = 1;
                    uint32_t raw; memcpy(&raw, &s_p0, 4);
                    bkp_write(BK_P0, raw);
                }
                s_alt_cm = 0;
            } else {
                s_alt_cm = (int32_t)(4433000.0f * (1.0f - powf(p / s_p0, 0.190295f)));
            }
        }
    }

    /* IMU */
    if (sa) {
        memcpy(s_acc, sa->acc, sizeof s_acc);
        memcpy(s_gyr, sa->gyr, sizeof s_gyr);
        s_mag[0] = SIM_MAG_MARCA; s_mag[1] = (int16_t)s_sim; s_mag[2] = (int16_t)s_sim_i;
    } else {
        if (s_imu_ok && icm20948_read(s_acc, s_gyr)) s_imu_ok = 0;
        if (s_mag_ok && icm20948_read_mag(s_mag) < 0) s_mag_ok = 0;
    }

    /* GNSS */
    const gps_fix_t *g = gps_get();
    uint8_t gnss_ok = (g->fix > 0) && ((now - g->t_ms) < GNSS_STALE_MS);
    s_gnss_ok = gnss_ok;
    if (gnss_ok && s_state == ST_PAD && g->sats >= 4 && !s_lp_locked) set_launch_point(g->lat_e7, g->lon_e7);

    flight_update(now);

    /* quadro */
    frame_t *f = &s_frame;
    f->id        = SYSTEM_ID;
    f->seq       = s_seq++;
    f->t_ms      = now;
    memcpy(f->acc, s_acc, sizeof f->acc);
    memcpy(f->gyr, s_gyr, sizeof f->gyr);
    memcpy(f->mag, s_mag, sizeof f->mag);
    f->press_cpa   = (uint32_t)(((uint64_t)s_press_q8 * 25u) >> 6);   /* ×100/256 */
    f->temp_c100   = (int16_t)s_temp_c100;
    f->alt_baro_cm = s_alt_cm;
    f->lat_e7      = gnss_ok ? g->lat_e7 : 0;
    f->lon_e7      = gnss_ok ? g->lon_e7 : 0;
    f->alt_gnss_cm = gnss_ok ? g->alt_cm : 0;
    uint8_t q = g->fix > 3 ? 3 : g->fix;
    uint8_t n = g->sats > 63 ? 63 : g->sats;
    f->gnss      = (uint8_t)((q << 6) | n);
    f->dist_h_cm = gnss_ok ? horiz_dist_cm(g->lat_e7, g->lon_e7) : 0;
    f->flags     = (uint8_t)(s_state
                 | (s_baro_ok && s_p0_valid ? FLG_BARO_OK : 0)
                 | (s_imu_ok || sa ? FLG_IMU_OK : 0)
                 | (s_mag_ok && !sa ? FLG_MAG_OK : 0)
                 | (gnss_ok   ? FLG_GNSS_OK : 0)
                 | s_sticky);
    f->crc = crc16_ccitt((const uint8_t *)f, sizeof(frame_t) - 2u);
    s_frame_ready = 1;
    if (s_usb_bin) usb_cdc_write(f, sizeof(frame_t));   /* mesmo quadro do rádio */

    bkp_write(BK_SEQ, s_seq);
}

/* ---------------- Modo DevKit (embalagem LoRaWAN P2P, opcional) ---------------- */
enum { LINK_TCC = 0, LINK_DEVKIT = 1, LINK_ALCANCE = 2 };
static uint8_t  s_link_devkit = LINK_MODE_DEFAULT;    /* LINK_* (config.h) */
static uint32_t s_alc_slot;                    /* posição no ciclo do modo alcance (0 = DevKit) */
static uint32_t s_tx_tcc;                      /* pacotes LoRa puro enviados (quadro do TCC) */
static uint32_t s_devkit_interval_ms = DEVKIT_MIN_INTERVAL_MS;
static uint8_t  s_lw_buf[sizeof(frame_t) + LW_OVERHEAD + 8];

typedef struct __attribute__((packed)) {
    uint8_t  type;                             /* FlightState para o qual o foguete passou  */
    uint32_t seq;
    uint32_t t_ms;
    int32_t  alt_cm;
    int32_t  max_alt_cm;
    uint8_t  flags;
} devkit_event_t;                              /* 18 bytes, porta 3 */
static devkit_event_t s_evt;
static uint8_t s_evt_left;                     /* repetições pendentes do último evento     */

static void devkit_queue_event(uint8_t new_state, uint32_t now)
{
    s_evt.type = new_state;
    s_evt.seq = s_seq;
    s_evt.t_ms = now;
    s_evt.alt_cm = s_alt_cm;
    s_evt.max_alt_cm = s_max_alt_cm;
    s_evt.flags = s_frame.flags;
    s_evt_left = DEVKIT_EVENT_REPEATS;
}

/* Monta o próximo pacote do modo DevKit: evento pendente tem prioridade. */
static uint8_t devkit_next_packet(void)
{
    static const uint8_t nwk[16] = DEVKIT_NWKSKEY, app[16] = DEVKIT_APPSKEY;
    const uint8_t *pl; uint32_t len; uint8_t port;
    if (s_evt_left) { pl = (const uint8_t *)&s_evt; len = sizeof s_evt; port = DEVKIT_PORT_EVENT; s_evt_left--; }
    else            { pl = (const uint8_t *)&s_frame; len = sizeof(frame_t); port = DEVKIT_PORT_FRAME; }
    /* O FCnt nunca pode voltar: o receptor recusa contadores menores que o último visto.
     * Fica no registrador de backup, que sobrevive a reset por watchdog e por NRST. */
    uint32_t n = lw_build_downlink(s_lw_buf, DEVKIT_DEVADDR, s_lw_fcnt++, port, pl, len, nwk, app);
    bkp_write(BK_LW_FCNT, s_lw_fcnt);
    return (uint8_t)n;
}

/* ---------------- Rádio ---------------- */
static uint8_t  s_radio_busy;
static uint32_t s_tx_t0, s_last_tx;
static uint32_t s_tx_count, s_radio_resets, s_tx_airtime_ms;

static void radio_task(uint32_t now)
{
    if (s_radio_ok) {
        if (s_radio_busy) {
            if (sx1276_tx_done()) {
                s_radio_busy = 0;
                s_tx_count++;
                s_tx_airtime_ms = now - s_tx_t0;
                led_toggle();                                  /* pisca a cada quadro enviado */
            } else if ((now - s_tx_t0) > TX_TIMEOUT_MS) {      /* TxDone perdido: reinicia rádio */
                s_radio_busy = 0;
                s_radio_resets++;
                s_sticky |= FLG_RADIO_RST;
                if (sx1276_init()) s_radio_ok = 0;
            }
        }
        #if TX_MIN_INTERVAL_MS > 0
        if ((now - s_last_tx) < TX_MIN_INTERVAL_MS) { s_wdf |= WDF_RADIO; return; }
#endif
        if (!s_radio_busy && s_frame_ready && s_link_devkit != LINK_TCC && (now - s_last_tx) >= s_devkit_interval_ms) {
            /* DevKit: sempre embalado. Alcance: o 1º pacote do ciclo embalado, os demais LoRa puro. */
            if (s_link_devkit == LINK_DEVKIT || s_alc_slot == 0u) {
                sx1276_send(s_lw_buf, devkit_next_packet());   /* mesmo rádio, conteúdo embalado */
            } else {
                sx1276_send((const uint8_t *)&s_frame, sizeof(frame_t));
                s_tx_tcc++;
            }
            if (s_link_devkit == LINK_ALCANCE) s_alc_slot = (s_alc_slot + 1u) % ALCANCE_CICLO;
            s_frame_ready = 0;
            s_radio_busy  = 1;
            s_tx_t0 = s_last_tx = now;
        }
        if (!s_radio_busy && s_frame_ready && s_link_devkit == LINK_TCC) {
            sx1276_send((const uint8_t *)&s_frame, sizeof(frame_t));
            s_tx_tcc++;
            s_frame_ready = 0;
            s_radio_busy  = 1;
            s_tx_t0 = s_last_tx = now;
        }
    }
    s_wdf |= WDF_RADIO;
}

/* ---------------- Reinicialização de sensores ausentes ---------------- */
static void sensor_retry(uint32_t now)
{
    static uint32_t t_last;
    if ((now - t_last) < SENSOR_RETRY_MS) return;
    t_last = now;
    if (!s_baro_ok)  s_baro_ok  = (bmp280_init() == 0);
    if (!s_imu_ok)   { s_imu_ok = (icm20948_init() == 0); if (s_imu_ok) s_mag_ok = 0; }
    if (s_imu_ok && !s_mag_ok) s_mag_ok = (icm20948_mag_init() == 0);
    if (!s_radio_ok) s_radio_ok = (sx1276_init() == 0);
}

/* ---------------- Log de depuração por USB CDC ----------------
 * Uma linha de status por segundo, só com o terminal aberto (DTR).
 * Ao abrir o terminal sai um cabeçalho com o resultado da inicialização.
 * Comandos (digitar e Enter): scan, boot (bootloader HID), reset.     */
static uint8_t  s_i2c_map[16];                /* bit por endereço 0x00..0x7F */
static uint8_t  s_boot_baro, s_boot_imu, s_boot_mag, s_boot_radio;

static char     s_lb[320];
static uint32_t s_ln;

static void ls(const char *s) { while (*s && s_ln < sizeof s_lb - 1u) s_lb[s_ln++] = *s++; }
static void lc(char c)        { if (s_ln < sizeof s_lb - 1u) s_lb[s_ln++] = c; }

static void lu(uint32_t u, int width)
{
    char t[10]; int n = 0;
    do { t[n++] = (char)('0' + u % 10u); u /= 10u; } while (u && n < 10);
    while (n < width) t[n++] = '0';
    while (n) lc(t[--n]);
}

/* v em unidades de 10^-dec */
static void lfix(int64_t v, int dec)
{
    static const uint32_t p10[] = { 1, 10, 100, 1000, 10000, 100000, 1000000, 10000000 };
    if (v < 0) { lc('-'); v = -v; }
    lu((uint32_t)(v / p10[dec]), 1);
    if (dec) { lc('.'); lu((uint32_t)(v % p10[dec]), dec); }
}

static void lhex(uint32_t v, int digits)
{
    for (int i = digits - 1; i >= 0; i--) { uint32_t d = (v >> (4 * i)) & 0xFu; lc((char)(d < 10 ? '0' + d : 'A' + d - 10)); }
}

static void lflush(void) { ls("\r\n"); usb_cdc_write(s_lb, s_ln); s_ln = 0; }

static void i2c_scan(void)
{
    memset(s_i2c_map, 0, sizeof s_i2c_map);
    for (uint8_t a = 0x08; a < 0x78; a++)
        if (i2c_probe(a) == 0) s_i2c_map[a >> 3] |= (uint8_t)(1u << (a & 7u));
}

static void log_i2c_map(void)
{
    ls("I2C:");
    int any = 0;
    for (uint32_t a = 0x08; a < 0x78; a++)
        if (s_i2c_map[a >> 3] & (1u << (a & 7u))) {
            ls(" 0x"); lhex(a, 2); any = 1;
            if (a == BMP280_ADDR) ls("(BMP280)");
            else if (a == ICM20948_ADDR_A || a == ICM20948_ADDR_B) ls("(ICM-20948)");
            else if (a == AK09916_ADDR) ls("(AK09916)");
        }
    if (!any) ls(" nenhum dispositivo");
    lflush();
}

static const char *okf(int ok) { return ok ? "ok" : "FALHOU"; }

static void log_banner(void)
{
    ls("=== Telemetria Prometeu - prototipo de bancada (STM32F411) ==="); lflush();
    ls("build " __DATE__ " " __TIME__ " | reset:");
    uint32_t rc = reset_cause();
    if (rc & RST_POWER) ls(" energia");
    if (rc & RST_IWDG)  ls(" WATCHDOG");
    if (rc & RST_PIN)   ls(" NRST");
    if (rc & RST_SOFT)  ls(" software");
    ls(" | HSE 25 MHz: "); ls(okf(board_hse_ok()));
    lflush();
    ls("boot: BMP280 "); ls(okf(s_boot_baro));
    ls(" | ICM-20948 "); ls(okf(s_boot_imu));
    ls(" | AK09916 ");   ls(okf(s_boot_mag));
    ls(" | SX1276 ");    ls(okf(s_boot_radio));
    ls(" (RegVersion 0x"); lhex(sx1276_version(), 2); ls(")");
    lflush();
    ls("LoRa: "); lfix(LORA_FREQ_HZ / 1000u, 3); ls(" MHz SF"); lu(LORA_SF, 1);
    ls(" BW125 CR4/5 +"); lu(LORA_TX_POWER_DBM, 1); ls(" dBm | quadro 57 B | aquisicao 25 Hz");
    lflush();
    log_i2c_map();
    ls("comandos: scan | pinos | bin / txt | tcc / devkit / alcance (formato do radio) | sim [N] | rampa [0] | boot | reset"); lflush();
}

static void log_status(void)
{
    static const char *const st[] = { "SOLO", "SUBIDA", "DESCIDA", "POUSADO" };
    const frame_t *f = &s_frame;

    ls("t="); lfix(f->t_ms, 3); ls("s seq="); lu(f->seq, 1);
    ls(" "); ls(st[f->flags & FLG_STATE_MASK]);
    ls(" [");
    ls(f->flags & FLG_BARO_OK ? "BARO " : "baro- ");
    ls(f->flags & FLG_IMU_OK  ? "IMU "  : "imu- ");
    ls(f->flags & FLG_MAG_OK  ? "MAG "  : "mag- ");
    ls(f->flags & FLG_GNSS_OK ? "GNSS"  : "gnss-");
    if (f->flags & FLG_WDT_RESET) ls(" WDT");
    if (f->flags & FLG_RADIO_RST) ls(" RRST");
    ls("] flags=0x"); lhex(f->flags, 2);
    if (s_sim) {
        const sim_voo_t *v = &sim_voos[s_sim - 1u];
        ls("  SIM voo "); ls(v->nome); ls(" "); lfix((int64_t)s_sim_i * 4, 2); ls("/"); lfix((int64_t)v->n * 4, 2); ls(" s");
        if (s_sim_i >= v->n) ls(" (fim: parado no chao; sim 0 volta aos sensores)");
    }
    if (s_lp_locked) ls("  RAMPA FIXA");
    lflush();

    ls("  baro: P="); lfix(f->press_cpa / 100u, 2); ls(" hPa T="); lfix(f->temp_c100, 2);
    ls(" C h="); lfix(f->alt_baro_cm, 2); ls(" m");
    if (s_p0_valid) { ls(" (p0="); lfix((int64_t)s_p0, 2); ls(" hPa)"); }
    else            { ls(" (calibrando p0)"); }
    lflush();

    int32_t mg[3];
    for (int i = 0; i < 3; i++) mg[i] = (int32_t)f->acc[i] * 1000 / ICM_ACC_LSB_PER_G;
    int32_t amag = (int32_t)sqrtf((float)mg[0] * mg[0] + (float)mg[1] * mg[1] + (float)mg[2] * mg[2]);
    ls("  acel: "); for (int i = 0; i < 3; i++) { lfix(mg[i], 3); ls(i < 2 ? ", " : " g"); }
    ls(" |a|="); lfix(amag, 3); ls(" g");
    ls("  giro: "); for (int i = 0; i < 3; i++) { lfix((int32_t)f->gyr[i] * 100 / 164, 1); ls(i < 2 ? ", " : " dps"); }
    lflush();
    ls("  mag: "); for (int i = 0; i < 3; i++) { lfix((int32_t)f->mag[i] * 15 / 10, 1); ls(i < 2 ? ", " : " uT"); }
    lflush();

    const gps_fix_t *g = gps_get();
    ls("  gnss: fix="); lu(g->fix, 1); ls(" sats="); lu(g->sats, 1);
    if (g->t_ms == 0) ls(" (nenhuma sentenca GGA recebida)");
    else { ls(" ultima GGA ha "); lu(millis() - g->t_ms, 1); ls(" ms"); }
    if (f->flags & FLG_GNSS_OK) {
        ls(" lat="); lfix(f->lat_e7, 7); ls(" lon="); lfix(f->lon_e7, 7);
        ls(" alt="); lfix(f->alt_gnss_cm, 2); ls(" m dist="); lfix(f->dist_h_cm, 2); ls(" m");
    }
    lflush();

    ls("  radio: "); ls(s_radio_ok ? "ok" : "FALHOU");
    if (s_link_devkit == LINK_DEVKIT)  { ls(" [DEVKIT fcnt="); lu(s_lw_fcnt, 1); ls("]"); }
    if (s_link_devkit == LINK_ALCANCE) { ls(" [ALCANCE fcnt="); lu(s_lw_fcnt, 1); ls(" tcc="); lu(s_tx_tcc, 1); ls("]"); }
    ls(" tx="); lu(s_tx_count, 1); ls(" tempo_no_ar="); lu(s_tx_airtime_ms, 1);
    ls(" ms reinicios="); lu(s_radio_resets, 1);
    ls(" | i2c_erros="); lu(i2c_error_count(), 1); ls(" nacks="); lu(i2c_nack_count(), 1);
    ls(" bmp_falhas="); lu(s_bmp_fail, 1);
    lflush();
    uint32_t ne; const i2c_err_t *h = i2c_error_hist(&ne);
    if (i2c_error_count()) {                      /* histórico só se houve falha real */
        ls("  i2c ultimos erros (mais recente primeiro):");
        for (uint32_t k = 0; k < 4u && k < ne; k++) {
            const i2c_err_t *e = &h[(ne - 1u - k) % 4u];
            ls(" [0x"); lhex(e->addr, 2); ls(e->nack ? " NACK" : " FALHA"); ls(" i2c.c:"); lu(e->line, 1);
            ls(" SR1="); lhex(e->sr1, 4); ls(" SR2="); lhex(e->sr2, 4);
            ls(" SCL="); lu(e->pins & 1u, 1); ls(" SDA="); lu((e->pins >> 1) & 1u, 1); ls("]");
        }
        lflush();
    }
}

/* Diagnóstico do barramento I2C: registradores e nível real dos pinos. */
static void log_pins(void)
{
    ls("GPIOB MODER="); lhex(GPIOB->MODER, 8); ls(" OTYPER="); lhex(GPIOB->OTYPER, 4);
    ls(" PUPDR="); lhex(GPIOB->PUPDR, 8); ls(" AFRL="); lhex(GPIOB->AFR[0], 8);
    ls(" ODR="); lhex(GPIOB->ODR, 4); ls(" IDR="); lhex(GPIOB->IDR, 4); lflush();
    ls("I2C1 CR1="); lhex(I2C1->CR1, 4); ls(" CR2="); lhex(I2C1->CR2, 4); ls(" SR1="); lhex(I2C1->SR1, 4);
    ls(" SR2="); lhex(I2C1->SR2, 4); ls(" CCR="); lhex(I2C1->CCR, 4); lflush();

    uint32_t moder = GPIOB->MODER;
    ls("pinos em AF:      SCL="); lu((GPIOB->IDR >> 6) & 1u, 1); ls(" SDA="); lu((GPIOB->IDR >> 7) & 1u, 1);
    GPIOB->MODER = moder & ~((3u << 12) | (3u << 14));            /* entrada pura */
    for (volatile int d = 0; d < 2000; d++) { }
    ls(" | como ENTRADA: SCL="); lu((GPIOB->IDR >> 6) & 1u, 1); ls(" SDA="); lu((GPIOB->IDR >> 7) & 1u, 1);
    uint32_t pupd = GPIOB->PUPDR;
    GPIOB->PUPDR = pupd & ~((3u << 12) | (3u << 14));             /* sem pull-up interno */
    for (volatile int d = 0; d < 2000; d++) { }
    ls(" | ENTRADA sem pull-up interno: SCL="); lu((GPIOB->IDR >> 6) & 1u, 1); ls(" SDA="); lu((GPIOB->IDR >> 7) & 1u, 1);
    GPIOB->PUPDR = pupd;
    GPIOB->MODER = moder;
    lflush();
}

static void log_task(uint32_t now)
{
    static uint8_t  was_ready;
    static uint32_t t_last;
    uint8_t ready = (uint8_t)usb_cdc_ready();

    if (ready && !was_ready) { log_banner(); t_last = now; }
    was_ready = ready;
    if (!ready) { (void)usb_cdc_cmd(); s_usb_bin = 0; return; }

    switch (usb_cdc_cmd()) {
    case USB_CMD_SCAN:  i2c_scan(); log_i2c_map(); break;
    case USB_CMD_PINS:  log_pins(); break;
    case USB_CMD_BIN:   s_usb_bin = 1; break;             /* nenhum texto a partir daqui */
    case USB_CMD_TXT:   s_usb_bin = 0; log_banner(); break;
    case USB_CMD_DEVKIT:
        s_link_devkit = LINK_DEVKIT;
        if (!s_usb_bin) { ls("radio: modo DEVKIT (LoRaWAN P2P, DevAddr 0x"); lhex(DEVKIT_DEVADDR, 8); ls(", porta 1 quadro, porta 3 eventos)"); lflush(); }
        break;
    case USB_CMD_TCC:
        s_link_devkit = LINK_TCC;
        if (!s_usb_bin) { ls("radio: modo TCC (LoRa puro, quadro de 57 B)"); lflush(); }
        break;
    case USB_CMD_ALCANCE:
        s_link_devkit = LINK_ALCANCE; s_alc_slot = 0;
        if (!s_usb_bin) { ls("radio: modo ALCANCE (1 pacote DevKit com GNSS + 3 LoRa puro de 57 B a cada 1 s)"); lflush(); }
        break;
    case USB_CMD_SIM: {
        int n = usb_cdc_arg();
        if (n > 0 && (uint32_t)n <= sim_n_voos) {
            sim_start((uint32_t)n);
            if (!s_usb_bin) { ls("sim: tocando o voo "); ls(sim_voos[n - 1].nome); ls(" ("); lu(sim_voos[n - 1].n / 25u, 1);
                              ls(" s, apogeu do log "); lfix(sim_voos[n - 1].apogeu_cm, 2); ls(" m); p0 recalibrado com a rampa do voo"); lflush(); }
        } else if (n == 0) {
            sim_stop();
            if (!s_usb_bin) { ls("sim: desligada; sensores reais, estado SOLO, p0 recalibrando"); lflush(); }
        } else if (!s_usb_bin) {
            ls("voos gravados (sim N para tocar, sim 0 para parar):"); lflush();
            for (uint32_t i = 0; i < sim_n_voos; i++) {
                ls("  "); lu(i + 1u, 1); ls(": "); ls(sim_voos[i].nome); ls(" - "); lu(sim_voos[i].n / 25u, 1);
                ls(" s, apogeu "); lfix(sim_voos[i].apogeu_cm, 2); ls(" m"); lflush();
            }
        }
        break;
    }
    case USB_CMD_RAMPA: {
        const gps_fix_t *g = gps_get();
        if (usb_cdc_arg() == 0) {
            s_lp_locked = 0;
            if (!s_usb_bin) { ls("rampa: automatica (segue o GNSS enquanto em SOLO)"); lflush(); }
        } else if (s_gnss_ok && g->sats >= 4) {
            set_launch_point(g->lat_e7, g->lon_e7);
            s_lp_locked = 1;
            if (!s_usb_bin) { ls("rampa: fixada na posicao atual ("); lu(g->sats, 1); ls(" satelites); a distancia passa a contar daqui"); lflush(); }
        } else if (!s_usb_bin) {
            ls("rampa: sem fix GNSS com 4+ satelites; nada mudou"); lflush();
        }
        break;
    }
    case USB_CMD_INFO:  log_banner(); break;
    case USB_CMD_RESET:
        ls("reiniciando..."); lflush(); delay_ms(50);
        NVIC_SystemReset();
        break;
    case USB_CMD_BOOT:
        ls("entrando no bootloader HID (grave com WeAct_HID_Flash-CLI)..."); lflush(); delay_ms(50);
        RTC->BKP19R = 0x1234u;                    /* pedido lido pelo bootloader WeAct */
        NVIC_SystemReset();
        break;
    default: break;
    }

    if (!s_usb_bin && (now - t_last) >= LOG_PERIOD_MS) { t_last = now; log_status(); }
}

/* ---------------- main ---------------- */
int main(void)
{
    board_init();
    led_set(1);                                 /* aceso durante a inicialização */
    iwdg_start(IWDG_TIMEOUT_MS);
    restore_or_reset_backup();
    usb_cdc_init();                             iwdg_kick();

    i2c_init();
    i2c_scan();                                 iwdg_kick();
    s_baro_ok  = (bmp280_init() == 0);          iwdg_kick();
    s_imu_ok   = (icm20948_init() == 0);        iwdg_kick();
    s_mag_ok   = s_imu_ok && (icm20948_mag_init() == 0);
    s_radio_ok = (sx1276_init() == 0);          iwdg_kick();
    gps_init();                                 iwdg_kick();
    s_boot_baro = s_baro_ok; s_boot_imu = s_imu_ok; s_boot_mag = s_mag_ok; s_boot_radio = s_radio_ok;
    led_set(0);

    uint32_t t_acq = millis();
    for (;;) {
        uint32_t now = millis();

        gps_poll();

        if ((now - t_acq) >= ACQ_PERIOD_MS) {
            t_acq += ACQ_PERIOD_MS;
            if ((now - t_acq) > 4u * ACQ_PERIOD_MS) t_acq = now;   /* não acumula atraso */
            acquire(now);
            s_wdf |= WDF_ACQ;
        }

        radio_task(now);
        sensor_retry(now);
        log_task(now);

        s_wdf |= WDF_LOOP;
        wdg_check();
        __WFI();                                /* dorme até o próximo tick/IRQ */
    }
}
