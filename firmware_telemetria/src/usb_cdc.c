/*
 * usb_cdc.c — dispositivo USB CDC-ACM mínimo no OTG FS do STM32F411 (modo
 * escravo, sem DMA), escrito direto nos registradores (RM0383, cap. 22).
 *
 *   EP0          controle (64 B)
 *   EP1 IN/OUT   dados bulk (64 B)
 *   EP2 IN       notificação CDC (interrupção, 8 B; nunca usada)
 *
 * A transmissão sai de um buffer circular: o laço principal escreve,
 * a interrupção de fim de transferência do EP1 IN envia o próximo pacote.
 * Pacotes de no máximo 63 B dispensam o pacote de tamanho zero.
 */
#include <string.h>
#include "usb_cdc.h"
#include "board.h"

#define OTG      USB_OTG_FS
#define DEV      ((USB_OTG_DeviceTypeDef *)(USB_OTG_FS_PERIPH_BASE + USB_OTG_DEVICE_BASE))
#define INEP(n)  ((USB_OTG_INEndpointTypeDef *)(USB_OTG_FS_PERIPH_BASE + USB_OTG_IN_ENDPOINT_BASE + (n) * USB_OTG_EP_REG_SIZE))
#define OUTEP(n) ((USB_OTG_OUTEndpointTypeDef *)(USB_OTG_FS_PERIPH_BASE + USB_OTG_OUT_ENDPOINT_BASE + (n) * USB_OTG_EP_REG_SIZE))
#define FIFO(n)  (*(__IO uint32_t *)(USB_OTG_FS_PERIPH_BASE + USB_OTG_FIFO_BASE + (n) * USB_OTG_FIFO_SIZE))
#define PCGCCTL  (*(__IO uint32_t *)(USB_OTG_FS_PERIPH_BASE + USB_OTG_PCGCCTL_BASE))

#define EP_MPS   64u
#define TX_PKT   63u

/* ---------------- Descritores ---------------- */
static const uint8_t s_dev_desc[18] = {
    18, 1, 0x00, 0x02,          /* USB 2.0 */
    0x02, 0x00, 0x00, EP_MPS,   /* classe CDC */
    0x83, 0x04, 0x40, 0x57,     /* VID 0483 / PID 5740 (VCP da ST, uso de bancada) */
    0x00, 0x01, 1, 2, 3, 1
};

static const uint8_t s_cfg_desc[67] = {
    9, 2, 67, 0, 2, 1, 0, 0x80, 50,             /* config: 2 interfaces, 100 mA */
    /* interface 0: comunicação (ACM) */
    9, 4, 0, 0, 1, 0x02, 0x02, 0x01, 0,
    5, 0x24, 0x00, 0x10, 0x01,                  /* header, CDC 1.10 */
    5, 0x24, 0x01, 0x00, 1,                     /* call management */
    4, 0x24, 0x02, 0x02,                        /* ACM: line coding + control line state */
    5, 0x24, 0x06, 0, 1,                        /* union: 0 mestre, 1 escrava */
    7, 5, 0x82, 0x03, 8, 0, 16,                 /* EP2 IN, interrupção */
    /* interface 1: dados */
    9, 4, 1, 0, 2, 0x0A, 0x00, 0x00, 0,
    7, 5, 0x01, 0x02, EP_MPS, 0, 0,             /* EP1 OUT, bulk */
    7, 5, 0x81, 0x02, EP_MPS, 0, 0,             /* EP1 IN, bulk */
};

/* ---------------- Estado ---------------- */
static uint8_t  s_setup[8];
static uint8_t  s_ep0_buf[128];
static uint8_t  s_line_coding[7] = { 0x00, 0xC2, 0x01, 0x00, 0, 0, 8 };  /* 115200 8N1 */
static uint8_t  s_pending_out;            /* pedido de classe aguardando dados de EP0 */
static volatile uint8_t s_configured, s_dtr, s_tx_busy;
static volatile uint8_t s_cmd;
static volatile int     s_arg = -1;

#define TXBUF 2048u
static uint8_t  s_tx[TXBUF];
static volatile uint32_t s_th, s_tt;      /* head: laço principal; tail: ISR */

static char     s_line[16];
static uint32_t s_ll;

/* ---------------- Endpoints ---------------- */
static void ep_in_start(uint32_t ep, const uint8_t *d, uint32_t len)
{
    uint32_t pk = len ? (len + EP_MPS - 1u) / EP_MPS : 1u;
    INEP(ep)->DIEPTSIZ = (pk << USB_OTG_DIEPTSIZ_PKTCNT_Pos) | len;
    INEP(ep)->DIEPCTL |= USB_OTG_DIEPCTL_CNAK | USB_OTG_DIEPCTL_EPENA;
    for (uint32_t i = 0; i < len; i += 4u) {
        uint32_t w = 0;
        for (uint32_t j = 0; j < 4u && (i + j) < len; j++) w |= (uint32_t)d[i + j] << (8u * j);
        FIFO(ep) = w;
    }
}

static void ep0_zlp(void) { ep_in_start(0, 0, 0); }

static void ep0_arm_out(void)
{
    OUTEP(0)->DOEPTSIZ = (3u << USB_OTG_DOEPTSIZ_STUPCNT_Pos) | (1u << 19) | EP_MPS;
    OUTEP(0)->DOEPCTL |= USB_OTG_DOEPCTL_CNAK | USB_OTG_DOEPCTL_EPENA;
}

static void ep0_stall(void)
{
    INEP(0)->DIEPCTL  |= USB_OTG_DIEPCTL_STALL;
    OUTEP(0)->DOEPCTL |= USB_OTG_DOEPCTL_STALL;     /* o próximo SETUP limpa */
}

static void ep1_arm_out(void)
{
    OUTEP(1)->DOEPTSIZ = (1u << 19) | EP_MPS;
    OUTEP(1)->DOEPCTL |= USB_OTG_DOEPCTL_CNAK | USB_OTG_DOEPCTL_EPENA;
}

static void configure_eps(void)
{
    INEP(1)->DIEPCTL = USB_OTG_DIEPCTL_USBAEP | (2u << USB_OTG_DIEPCTL_EPTYP_Pos)
                     | (1u << USB_OTG_DIEPCTL_TXFNUM_Pos) | EP_MPS
                     | USB_OTG_DIEPCTL_SD0PID_SEVNFRM | USB_OTG_DIEPCTL_SNAK;
    INEP(2)->DIEPCTL = USB_OTG_DIEPCTL_USBAEP | (3u << USB_OTG_DIEPCTL_EPTYP_Pos)
                     | (2u << USB_OTG_DIEPCTL_TXFNUM_Pos) | 8u
                     | USB_OTG_DIEPCTL_SD0PID_SEVNFRM | USB_OTG_DIEPCTL_SNAK;
    OUTEP(1)->DOEPCTL = USB_OTG_DOEPCTL_USBAEP | (2u << 18) | EP_MPS
                      | USB_OTG_DOEPCTL_SD0PID_SEVNFRM;
    ep1_arm_out();
    DEV->DAINTMSK |= (1u << 1) | (1u << 2) | (1u << 17);
    s_tx_busy = 0;
}

/* ---------------- Transmissão ---------------- */
static void tx_kick(void)              /* chamar com a IRQ do USB mascarada ou dentro dela */
{
    if (s_tx_busy || !s_configured) return;
    uint8_t pkt[TX_PKT];
    uint32_t n = 0, t = s_tt;
    while (n < TX_PKT && t != s_th) { pkt[n++] = s_tx[t]; t = (t + 1u) % TXBUF; }
    if (!n) return;
    s_tt = t;
    s_tx_busy = 1;
    ep_in_start(1, pkt, n);
}

int usb_cdc_ready(void) { return s_configured && s_dtr; }

uint32_t usb_cdc_write(const void *p, uint32_t n)
{
    if (!usb_cdc_ready()) return 0;           /* ninguém ouvindo: descarta */
    const uint8_t *b = p;
    uint32_t k = 0, h = s_th;
    while (k < n) {
        uint32_t nh = (h + 1u) % TXBUF;
        if (nh == s_tt) break;                /* cheio */
        s_tx[h] = b[k++];
        h = nh;
    }
    s_th = h;
    NVIC_DisableIRQ(OTG_FS_IRQn);
    tx_kick();
    NVIC_EnableIRQ(OTG_FS_IRQn);
    return k;
}

int usb_cdc_cmd(void) { int c = s_cmd; s_cmd = USB_CMD_NONE; return c; }
int usb_cdc_arg(void) { return s_arg; }

/* "nome" ou "nome N": devolve 1 se a linha é esse comando (N vai para s_arg, -1 se ausente) */
static int cmd_num(const char *nome)
{
    uint32_t n = (uint32_t)strlen(nome);
    if (strncmp(s_line, nome, n) || (s_line[n] != '\0' && s_line[n] != ' ')) return 0;
    const char *p = s_line + n;
    while (*p == ' ') p++;
    if (*p < '0' || *p > '9') { s_arg = -1; return 1; }
    int v = 0;
    while (*p >= '0' && *p <= '9' && v < 10000) v = v * 10 + (*p++ - '0');
    s_arg = v;
    return 1;
}

static void rx_char(char c)
{
    if (c == '\r' || c == '\n') {
        s_line[s_ll] = '\0';
        if      (cmd_num("sim"))           s_cmd = USB_CMD_SIM;
        else if (cmd_num("rampa"))         s_cmd = USB_CMD_RAMPA;
        else if (!strcmp(s_line, "boot"))  s_cmd = USB_CMD_BOOT;
        else if (!strcmp(s_line, "reset")) s_cmd = USB_CMD_RESET;
        else if (!strcmp(s_line, "scan"))  s_cmd = USB_CMD_SCAN;
        else if (!strcmp(s_line, "pinos")) s_cmd = USB_CMD_PINS;
        else if (!strcmp(s_line, "bin"))   s_cmd = USB_CMD_BIN;
        else if (!strcmp(s_line, "txt"))   s_cmd = USB_CMD_TXT;
        else if (!strcmp(s_line, "devkit")) s_cmd = USB_CMD_DEVKIT;
        else if (!strcmp(s_line, "tcc"))   s_cmd = USB_CMD_TCC;
        else if (!strcmp(s_line, "alcance")) s_cmd = USB_CMD_ALCANCE;
        else if (s_ll)                     s_cmd = USB_CMD_INFO;   /* qualquer outra: ajuda */
        s_ll = 0;
    } else if (s_ll < sizeof s_line - 1u) {
        s_line[s_ll++] = c;
    }
}

/* ---------------- Requisições de controle ---------------- */
static uint32_t string_desc(uint8_t idx, uint8_t *out)
{
    static const char *const txt[] = { 0, "Prometeu", "Telemetria Prometeu (log)" };
    char ser[9];
    const char *p;
    if (idx == 0) { out[0] = 4; out[1] = 3; out[2] = 0x09; out[3] = 0x04; return 4; }
    if (idx == 3) {
        const uint32_t *uid = (const uint32_t *)UID_BASE;
        uint32_t u = uid[0] ^ uid[1] ^ uid[2];
        for (int i = 0; i < 8; i++) { uint32_t d = (u >> (28 - 4 * i)) & 0xFu; ser[i] = (char)(d < 10 ? '0' + d : 'A' + d - 10); }
        ser[8] = '\0';
        p = ser;
    } else if (idx <= 2) {
        p = txt[idx];
    } else {
        return 0;
    }
    uint32_t n = 0;
    while (p[n] && n < 60u) n++;
    out[0] = (uint8_t)(2u + 2u * n); out[1] = 3;
    for (uint32_t i = 0; i < n; i++) { out[2 + 2 * i] = (uint8_t)p[i]; out[3 + 2 * i] = 0; }
    return 2u + 2u * n;
}

static void handle_setup(void)
{
    uint8_t  rt = s_setup[0], rq = s_setup[1];
    uint16_t val = (uint16_t)(s_setup[2] | (s_setup[3] << 8));
    uint16_t len = (uint16_t)(s_setup[6] | (s_setup[7] << 8));
    const uint8_t *d = 0;
    uint32_t n = 0;

    if ((rt & 0x60u) == 0x00u) {                       /* padrão */
        switch (rq) {
        case 6:                                        /* GET_DESCRIPTOR */
            switch (val >> 8) {
            case 1: d = s_dev_desc; n = sizeof s_dev_desc; break;
            case 2: d = s_cfg_desc; n = sizeof s_cfg_desc; break;
            case 3: n = string_desc((uint8_t)val, s_ep0_buf); if (n) d = s_ep0_buf; break;
            default: break;                            /* qualifier etc.: só FS → STALL */
            }
            if (!d) break;
            ep_in_start(0, d, n < len ? n : len);
            return;
        case 5:                                        /* SET_ADDRESS */
            DEV->DCFG = (DEV->DCFG & ~(0x7Fu << USB_OTG_DCFG_DAD_Pos))
                      | ((uint32_t)(val & 0x7Fu) << USB_OTG_DCFG_DAD_Pos);
            ep0_zlp();
            return;
        case 9:                                        /* SET_CONFIGURATION */
            s_configured = (uint8_t)val;
            if (s_configured) configure_eps();
            ep0_zlp();
            return;
        case 8:                                        /* GET_CONFIGURATION */
            s_ep0_buf[0] = s_configured;
            ep_in_start(0, s_ep0_buf, len < 1 ? len : 1);
            return;
        case 0:                                        /* GET_STATUS */
            s_ep0_buf[0] = 0; s_ep0_buf[1] = 0;
            ep_in_start(0, s_ep0_buf, len < 2 ? len : 2);
            return;
        case 10:                                       /* GET_INTERFACE */
            s_ep0_buf[0] = 0;
            ep_in_start(0, s_ep0_buf, len < 1 ? len : 1);
            return;
        case 1: case 3: case 11:                       /* CLEAR/SET_FEATURE, SET_INTERFACE */
            ep0_zlp();
            return;
        default: break;
        }
    } else if ((rt & 0x60u) == 0x20u) {                /* classe CDC */
        switch (rq) {
        case 0x20:                                     /* SET_LINE_CODING: dados vêm a seguir */
            if (len) { s_pending_out = 0x20; return; }
            ep0_zlp();
            return;
        case 0x21:                                     /* GET_LINE_CODING */
            ep_in_start(0, s_line_coding, len < 7 ? len : 7);
            return;
        case 0x22:                                     /* SET_CONTROL_LINE_STATE */
            s_dtr = (uint8_t)(val & 1u);
            ep0_zlp();
            return;
        case 0x23:                                     /* SEND_BREAK */
            ep0_zlp();
            return;
        default: break;
        }
    }
    ep0_stall();
}

/* ---------------- Interrupção ---------------- */
static void flush_fifos(void)
{
    OTG->GRSTCTL = USB_OTG_GRSTCTL_TXFFLSH | (0x10u << USB_OTG_GRSTCTL_TXFNUM_Pos);
    for (uint32_t k = 0; k < 100000u && (OTG->GRSTCTL & USB_OTG_GRSTCTL_TXFFLSH); k++) { }
    OTG->GRSTCTL = USB_OTG_GRSTCTL_RXFFLSH;
    for (uint32_t k = 0; k < 100000u && (OTG->GRSTCTL & USB_OTG_GRSTCTL_RXFFLSH); k++) { }
}

static void setup_fifos(void)
{
    /* 320 palavras no total: RX 128 | EP0 TX 32 | EP1 TX 64 | EP2 TX 16 */
    OTG->GRXFSIZ            = 128u;
    OTG->DIEPTXF0_HNPTXFSIZ = (32u << 16) | 128u;
    OTG->DIEPTXF[0]         = (64u << 16) | 160u;
    OTG->DIEPTXF[1]         = (16u << 16) | 224u;
}

static void on_reset(void)
{
    s_configured = 0; s_dtr = 0; s_tx_busy = 0; s_pending_out = 0;
    for (uint32_t i = 0; i < 4u; i++) {
        INEP(i)->DIEPINT   = 0xFFFFFFFFu;
        OUTEP(i)->DOEPINT  = 0xFFFFFFFFu;
        OUTEP(i)->DOEPCTL |= USB_OTG_DOEPCTL_SNAK;
    }
    DEV->DAINT    = 0xFFFFFFFFu;
    DEV->DAINTMSK = (1u << 0) | (1u << 16);
    DEV->DOEPMSK  = USB_OTG_DOEPINT_STUP | USB_OTG_DOEPINT_XFRC;
    DEV->DIEPMSK  = USB_OTG_DIEPINT_XFRC;
    DEV->DCFG    &= ~(0x7Fu << USB_OTG_DCFG_DAD_Pos);
    setup_fifos();
    flush_fifos();
    ep0_arm_out();
}

static void on_enum_done(void)
{
    INEP(0)->DIEPCTL &= ~3u;                           /* MPSIZ = 64 B */
    DEV->DCTL |= USB_OTG_DCTL_CGINAK;
    OTG->GUSBCFG = (OTG->GUSBCFG & ~(0xFu << USB_OTG_GUSBCFG_TRDT_Pos))
                 | (6u << USB_OTG_GUSBCFG_TRDT_Pos);   /* HCLK ≥ 32 MHz */
}

static void on_rx(void)
{
    uint32_t st   = OTG->GRXSTSP;
    uint32_t ep   = st & USB_OTG_GRXSTSP_EPNUM;
    uint32_t bcnt = (st & USB_OTG_GRXSTSP_BCNT) >> 4;
    uint32_t sts  = (st & USB_OTG_GRXSTSP_PKTSTS) >> 17;
    uint8_t  tmp[EP_MPS];
    uint8_t *dst  = (sts == 6u) ? s_setup : (ep == 0u ? s_ep0_buf : tmp);
    uint32_t cap  = (sts == 6u) ? sizeof s_setup : EP_MPS;

    if (sts != 2u && sts != 6u) return;                /* 3/4: fim de transferência/SETUP */
    for (uint32_t i = 0; i < bcnt; i += 4u) {
        uint32_t w = FIFO(0);
        for (uint32_t j = 0; j < 4u && (i + j) < bcnt; j++)
            if ((i + j) < cap) dst[i + j] = (uint8_t)(w >> (8u * j));
    }
    if (sts == 2u && ep == 1u)
        for (uint32_t i = 0; i < bcnt && i < EP_MPS; i++) rx_char((char)tmp[i]);
}

static void on_out_ep(void)
{
    uint32_t da = DEV->DAINT & DEV->DAINTMSK;
    if (da & (1u << 16)) {
        uint32_t f = OUTEP(0)->DOEPINT;
        OUTEP(0)->DOEPINT = f;
        if ((f & USB_OTG_DOEPINT_XFRC) && s_pending_out == 0x20u) {
            memcpy(s_line_coding, s_ep0_buf, sizeof s_line_coding);
            s_pending_out = 0;
            ep0_zlp();
        }
        if (f & USB_OTG_DOEPINT_STUP) { s_pending_out = 0; handle_setup(); }
        ep0_arm_out();
    }
    if (da & (1u << 17)) {
        uint32_t f = OUTEP(1)->DOEPINT;
        OUTEP(1)->DOEPINT = f;
        if (f & USB_OTG_DOEPINT_XFRC) ep1_arm_out();
    }
}

static void on_in_ep(void)
{
    uint32_t da = DEV->DAINT & DEV->DAINTMSK;
    for (uint32_t ep = 0; ep < 3u; ep++) {
        if (!(da & (1u << ep))) continue;
        uint32_t f = INEP(ep)->DIEPINT;
        INEP(ep)->DIEPINT = f;
        if (ep == 1u && (f & USB_OTG_DIEPINT_XFRC)) { s_tx_busy = 0; tx_kick(); }
    }
}

void OTG_FS_IRQHandler(void)
{
    uint32_t gi = OTG->GINTSTS & OTG->GINTMSK;
    if (gi & USB_OTG_GINTSTS_USBRST)  { OTG->GINTSTS = USB_OTG_GINTSTS_USBRST;  on_reset(); }
    if (gi & USB_OTG_GINTSTS_ENUMDNE) { OTG->GINTSTS = USB_OTG_GINTSTS_ENUMDNE; on_enum_done(); }
    while (OTG->GINTSTS & USB_OTG_GINTSTS_RXFLVL) on_rx();
    if (gi & USB_OTG_GINTSTS_OEPINT) on_out_ep();
    if (gi & USB_OTG_GINTSTS_IEPINT) on_in_ep();
}

/* ---------------- Inicialização ---------------- */
void usb_cdc_init(void)
{
    /* PA11 (D-) / PA12 (D+) em AF10 */
    GPIOA->AFR[1]  = (GPIOA->AFR[1] & ~((0xFu << 12) | (0xFu << 16))) | (10u << 12) | (10u << 16);
    GPIOA->OSPEEDR |= (3u << 22) | (3u << 24);
    GPIOA->MODER   = (GPIOA->MODER & ~((3u << 22) | (3u << 24))) | (2u << 22) | (2u << 24);

    RCC->AHB2ENR |= RCC_AHB2ENR_OTGFSEN;
    __DSB();

    OTG->GAHBCFG &= ~USB_OTG_GAHBCFG_GINT;
    OTG->GUSBCFG |= USB_OTG_GUSBCFG_PHYSEL;
    for (uint32_t k = 0; k < 200000u && !(OTG->GRSTCTL & USB_OTG_GRSTCTL_AHBIDL); k++) { }
    OTG->GRSTCTL |= USB_OTG_GRSTCTL_CSRST;
    for (uint32_t k = 0; k < 200000u && (OTG->GRSTCTL & USB_OTG_GRSTCTL_CSRST); k++) { }
    for (uint32_t k = 0; k < 200000u && !(OTG->GRSTCTL & USB_OTG_GRSTCTL_AHBIDL); k++) { }

    /* transceptor ligado; sem detecção de VBUS (PA9 livre na Black Pill) */
    OTG->GCCFG = USB_OTG_GCCFG_PWRDWN | USB_OTG_GCCFG_NOVBUSSENS;
    OTG->GUSBCFG = (OTG->GUSBCFG & ~(USB_OTG_GUSBCFG_FHMOD | USB_OTG_GUSBCFG_FDMOD))
                 | USB_OTG_GUSBCFG_FDMOD;
    delay_ms(30);                                      /* troca de modo: ≥ 25 ms */

    PCGCCTL = 0;
    DEV->DCFG |= USB_OTG_DCFG_DSPD;                    /* 11: full speed, PHY interno */
    DEV->DCTL |= USB_OTG_DCTL_SDIS;
    setup_fifos();
    flush_fifos();

    DEV->DIEPMSK = 0; DEV->DOEPMSK = 0; DEV->DAINTMSK = 0; DEV->DAINT = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < 4u; i++) {
        INEP(i)->DIEPCTL  = 0; INEP(i)->DIEPTSIZ  = 0; INEP(i)->DIEPINT  = 0xFFFFFFFFu;
        OUTEP(i)->DOEPCTL = 0; OUTEP(i)->DOEPTSIZ = 0; OUTEP(i)->DOEPINT = 0xFFFFFFFFu;
    }

    OTG->GINTSTS = 0xFFFFFFFFu;
    OTG->GINTMSK = USB_OTG_GINTMSK_USBRST | USB_OTG_GINTMSK_ENUMDNEM | USB_OTG_GINTMSK_RXFLVLM
                 | USB_OTG_GINTMSK_IEPINT | USB_OTG_GINTMSK_OEPINT;
    OTG->GAHBCFG |= USB_OTG_GAHBCFG_GINT;
    NVIC_SetPriority(OTG_FS_IRQn, 3);
    NVIC_EnableIRQ(OTG_FS_IRQn);

    DEV->DCTL &= ~USB_OTG_DCTL_SDIS;                   /* liga o pull-up do D+ */
}
