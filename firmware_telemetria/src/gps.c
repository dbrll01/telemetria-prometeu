/*
 * gps.c — u-blox NEO-6M em USART2 (PA2 TX, PA3 RX), 9600 baud.
 * Recepção por DMA1 Stream5 Canal 4 em buffer circular: a CPU não é
 * interrompida a cada byte; o laço principal só lê o que chegou.
 *
 * No boot o receptor é configurado por UBX (configuração volátil, refeita
 * a cada partida): 5 Hz, só a sentença GGA, modelo dinâmico "aéreo <4 g".
 * O parser trabalha em inteiros (sem atof) e valida o checksum NMEA.
 */
#include "gps.h"
#include "board.h"
#include "config.h"

#define RXBUF 256u
static uint8_t  s_rx[RXBUF];
static uint32_t s_tail;
static gps_fix_t s_fix;

/* ---------------- UART ---------------- */
static void uart_putc(uint8_t c)
{
    uint32_t t0 = millis();
    while (!(USART2->SR & USART_SR_TXE)) { if ((millis() - t0) > 5u) return; }
    USART2->DR = c;
}

static void ubx_send(uint8_t cls, uint8_t id, const uint8_t *pl, uint16_t len)
{
    uint8_t ca = 0, cb = 0;
    uint8_t hdr[4] = { cls, id, (uint8_t)len, (uint8_t)(len >> 8) };
    uart_putc(0xB5); uart_putc(0x62);
    for (int i = 0; i < 4; i++) { uart_putc(hdr[i]); ca += hdr[i]; cb += ca; }
    for (uint16_t i = 0; i < len; i++) { uart_putc(pl[i]); ca += pl[i]; cb += ca; }
    uart_putc(ca); uart_putc(cb);
}

static void ubx_configure(void)
{
    /* CFG-RATE: 200 ms (5 Hz), navRate 1, referência GPS */
    static const uint8_t rate[6] = { 200, 0, 1, 0, 1, 0 };
    ubx_send(0x06, 0x08, rate, sizeof rate);
    delay_ms(20);

    /* CFG-MSG: desliga GLL, GSA, GSV, RMC, VTG; GGA a cada solução */
    static const uint8_t ids[6]   = { 0x01, 0x02, 0x03, 0x04, 0x05, 0x00 };
    static const uint8_t rates[6] = { 0,    0,    0,    0,    0,    1    };
    for (int i = 0; i < 6; i++) {
        uint8_t m[3] = { 0xF0, ids[i], rates[i] };
        ubx_send(0x06, 0x01, m, 3);
        delay_ms(20);
    }

    /* CFG-NAV5: máscara só do modelo dinâmico, dynModel = 8 (aéreo <4 g) */
    uint8_t nav5[36] = { 0 };
    nav5[0] = 0x01; nav5[2] = 8;
    ubx_send(0x06, 0x24, nav5, sizeof nav5);
    delay_ms(20);
}

void gps_init(void)
{
    RCC->APB1ENR |= RCC_APB1ENR_USART2EN;
    __DSB();

    /* PA2 / PA3 em AF7 */
    GPIOA->AFR[0] = (GPIOA->AFR[0] & ~((0xFu << 8) | (0xFu << 12))) | (7u << 8) | (7u << 12);
    GPIOA->MODER  = (GPIOA->MODER & ~((3u << 4) | (3u << 6))) | (2u << 4) | (2u << 6);
    GPIOA->PUPDR  = (GPIOA->PUPDR & ~(3u << 6)) | (1u << 6);          /* pull-up no RX */

    USART2->BRR = (APB1_HZ + 4800u) / 9600u;
    USART2->CR3 = USART_CR3_DMAR;
    USART2->CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE;

    /* DMA1 Stream5, canal 4: USART2_RX → s_rx, circular */
    DMA1_Stream5->CR = 0;
    while (DMA1_Stream5->CR & DMA_SxCR_EN) { }
    DMA1->HIFCR = 0x00000F40u;                                     /* limpa flags do stream 5 */
    DMA1_Stream5->PAR  = (uint32_t)&USART2->DR;
    DMA1_Stream5->M0AR = (uint32_t)s_rx;
    DMA1_Stream5->NDTR = RXBUF;
    DMA1_Stream5->CR   = (4u << DMA_SxCR_CHSEL_Pos) | DMA_SxCR_MINC | DMA_SxCR_CIRC
                       | DMA_SxCR_EN;
    s_tail = 0;

    delay_ms(100);
    ubx_configure();
}

const gps_fix_t *gps_get(void) { return &s_fix; }

/* ---------------- Parser NMEA ---------------- */
#define LINE_MAX 96
static char     s_line[LINE_MAX];
static uint32_t s_len;

static int hexval(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

/* "4807.03812" + 'N' → graus × 1e7. deg_digits = 2 (lat) ou 3 (lon). */
static int parse_coord(const char *s, char hemi, int deg_digits, int32_t *out)
{
    if (!*s) return -1;
    int32_t deg = 0;
    for (int i = 0; i < deg_digits; i++) {
        if (s[i] < '0' || s[i] > '9') return -1;
        deg = deg * 10 + (s[i] - '0');
    }
    s += deg_digits;
    /* minutos com até 5 casas → minutos × 1e5 */
    int64_t min_e5 = 0;
    int dec = -1;
    for (; *s; s++) {
        if (*s == '.') { dec = 0; continue; }
        if (*s < '0' || *s > '9') return -1;
        if (dec >= 5) continue;
        min_e5 = min_e5 * 10 + (*s - '0');
        if (dec >= 0) dec++;
    }
    if (dec < 0) dec = 0;
    for (; dec < 5; dec++) min_e5 *= 10;
    int64_t v = (int64_t)deg * 10000000LL + (min_e5 * 100LL) / 60LL;
    if (hemi == 'S' || hemi == 'W') v = -v;
    *out = (int32_t)v;
    return 0;
}

/* "545.4" → 54540 cm */
static int parse_alt_cm(const char *s, int32_t *out)
{
    if (!*s) return -1;
    int neg = 0;
    if (*s == '-') { neg = 1; s++; }
    int32_t ip = 0, fp = 0, fd = 0;
    for (; *s && *s != '.'; s++) { if (*s < '0' || *s > '9') return -1; ip = ip * 10 + (*s - '0'); }
    if (*s == '.') {
        for (s++; *s && fd < 2; s++, fd++) { if (*s < '0' || *s > '9') return -1; fp = fp * 10 + (*s - '0'); }
    }
    if (fd == 1) fp *= 10;
    int32_t v = ip * 100 + fp;
    *out = neg ? -v : v;
    return 0;
}

static uint32_t parse_uint(const char *s)
{
    uint32_t v = 0;
    for (; *s >= '0' && *s <= '9'; s++) v = v * 10u + (uint32_t)(*s - '0');
    return v;
}

static void handle_sentence(char *line)
{
    /* line = "GPGGA,....*CS" (sem '$') */
    char *star = 0;
    uint8_t cs = 0;
    for (char *p = line; *p; p++) {
        if (*p == '*') { star = p; break; }
        cs ^= (uint8_t)*p;
    }
    if (!star) return;
    int h = hexval(star[1]), l = hexval(star[2]);
    if (h < 0 || l < 0 || (uint8_t)((h << 4) | l) != cs) return;
    *star = '\0';

    /* separa campos em vírgulas (campos vazios preservados) */
    char *f[16];
    int nf = 0;
    f[nf++] = line;
    for (char *p = line; *p && nf < 16; p++) {
        if (*p == ',') { *p = '\0'; f[nf++] = p + 1; }
    }
    if (nf < 10) return;
    if (!(f[0][2] == 'G' && f[0][3] == 'G' && f[0][4] == 'A')) return;   /* xxGGA */

    uint8_t fix  = (uint8_t)parse_uint(f[6]);
    uint8_t sats = (uint8_t)parse_uint(f[7]);
    s_fix.fix  = fix;
    s_fix.sats = sats;
    if (fix > 0) {
        int32_t lat, lon, alt;
        if (parse_coord(f[2], f[3][0], 2, &lat) == 0 &&
            parse_coord(f[4], f[5][0], 3, &lon) == 0 &&
            parse_alt_cm(f[9], &alt) == 0) {
            s_fix.lat_e7 = lat;
            s_fix.lon_e7 = lon;
            s_fix.alt_cm = alt;
        } else {
            s_fix.fix = 0;
        }
    }
    s_fix.t_ms = millis();
}

void gps_poll(void)
{
    uint32_t head = RXBUF - DMA1_Stream5->NDTR;
    if (head >= RXBUF) head = 0;
    if (USART2->SR & USART_SR_ORE) { (void)USART2->DR; }   /* limpa overrun */

    while (s_tail != head) {
        char c = (char)s_rx[s_tail];
        s_tail = (s_tail + 1u) % RXBUF;

        if (c == '$') { s_len = 0; continue; }
        if (c == '\r') continue;
        if (c == '\n') {
            if (s_len > 6 && s_len < LINE_MAX) { s_line[s_len] = '\0'; handle_sentence(s_line); }
            s_len = 0;
            continue;
        }
        if (s_len < LINE_MAX - 1u) s_line[s_len++] = c;
        else s_len = LINE_MAX;                  /* linha longa demais: descarta */
    }
}
