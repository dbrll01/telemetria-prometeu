/*
 * sx1276.c — Semtech SX1276 em modo LoRa, só transmissão.
 * O fim da transmissão chega pelo DIO0 (TxDone) numa interrupção EXTI que
 * apenas levanta uma flag; o acesso SPI fica todo no laço principal.
 */
#include "sx1276.h"
#include "board.h"
#include "config.h"

#define REG_FIFO           0x00
#define REG_OP_MODE        0x01
#define REG_FRF_MSB        0x06
#define REG_FRF_MID        0x07
#define REG_FRF_LSB        0x08
#define REG_PA_CONFIG      0x09
#define REG_OCP            0x0B
#define REG_LNA            0x0C
#define REG_FIFO_ADDR_PTR  0x0D
#define REG_FIFO_TX_BASE   0x0E
#define REG_IRQ_FLAGS      0x12
#define REG_MODEM_CFG1     0x1D
#define REG_MODEM_CFG2     0x1E
#define REG_PREAMBLE_MSB   0x20
#define REG_PREAMBLE_LSB   0x21
#define REG_PAYLOAD_LEN    0x22
#define REG_MODEM_CFG3     0x26
#define REG_SYNC_WORD      0x39
#define REG_DIO_MAPPING1   0x40
#define REG_VERSION        0x42
#define REG_PA_DAC         0x4D

#define MODE_LORA   0x80
#define MODE_SLEEP  0x00
#define MODE_STDBY  0x01
#define MODE_TX     0x03

static volatile uint8_t s_txdone;
static uint8_t s_version;

uint8_t sx1276_version(void) { return s_version; }

#define NSS_LOW()   (GPIOA->BSRR = (1u << (4 + 16)))
#define NSS_HIGH()  (GPIOA->BSRR = (1u << 4))

static uint8_t spi_xfer(uint8_t b)
{
    while (!(SPI1->SR & SPI_SR_TXE)) { }
    *(volatile uint8_t *)&SPI1->DR = b;
    while (!(SPI1->SR & SPI_SR_RXNE)) { }
    return *(volatile uint8_t *)&SPI1->DR;
}

static void wr(uint8_t reg, uint8_t v)
{
    NSS_LOW(); spi_xfer(reg | 0x80u); spi_xfer(v);
    while (SPI1->SR & SPI_SR_BSY) { }
    NSS_HIGH();
}

static uint8_t rd(uint8_t reg)
{
    NSS_LOW(); spi_xfer(reg & 0x7Fu); uint8_t v = spi_xfer(0);
    while (SPI1->SR & SPI_SR_BSY) { }
    NSS_HIGH();
    return v;
}

static void hw_init(void)
{
    RCC->APB2ENR |= RCC_APB2ENR_SPI1EN;
    __DSB();

    /* PA5/6/7 AF5 (SPI1); PA4 saída (NSS) */
    GPIOA->AFR[0]  = (GPIOA->AFR[0] & ~(0xFFFu << 20)) | (5u << 20) | (5u << 24) | (5u << 28);
    GPIOA->MODER   = (GPIOA->MODER & ~(0xFFu << 8)) | (1u << 8) | (2u << 10) | (2u << 12) | (2u << 14);
    GPIOA->OSPEEDR |= (0xFFu << 8);
    NSS_HIGH();

    /* PB0 RESET (saída), PB1 DIO0 (entrada com pull-down) */
    GPIOB->MODER = (GPIOB->MODER & ~((3u << 0) | (3u << 2))) | (1u << 0);
    GPIOB->PUPDR = (GPIOB->PUPDR & ~(3u << 2)) | (2u << 2);

    /* SPI1 mestre, modo 0, 96 MHz / 16 = 6 MHz (SX1276 aceita até 10 MHz) */
    SPI1->CR1 = 0;
    SPI1->CR1 = SPI_CR1_MSTR | SPI_CR1_SSM | SPI_CR1_SSI | (3u << SPI_CR1_BR_Pos) | SPI_CR1_SPE;

    /* EXTI1 ← PB1, borda de subida */
    SYSCFG->EXTICR[0] = (SYSCFG->EXTICR[0] & ~(0xFu << 4)) | (1u << 4);
    EXTI->RTSR |= (1u << 1);
    EXTI->FTSR &= ~(1u << 1);
    EXTI->PR    = (1u << 1);
    EXTI->IMR  |= (1u << 1);
    NVIC_SetPriority(EXTI1_IRQn, 2);
    NVIC_EnableIRQ(EXTI1_IRQn);
}

void EXTI1_IRQHandler(void)
{
    EXTI->PR = (1u << 1);
    s_txdone = 1;
}

int sx1276_tx_done(void)
{
    if (!s_txdone) return 0;
    s_txdone = 0;
    wr(REG_IRQ_FLAGS, 0xFF);
    return 1;
}

int sx1276_init(void)
{
    static uint8_t hw_ready;
    if (!hw_ready) { hw_init(); hw_ready = 1; }

    /* pulso de reset */
    GPIOB->BSRR = (1u << 16);  delay_ms(2);
    GPIOB->BSRR = (1u << 0);   delay_ms(10);

    s_version = rd(REG_VERSION);
    if (s_version != 0x12) return -1;

    wr(REG_OP_MODE, MODE_SLEEP);                 /* LoRa só pode ser ligado em sleep */
    wr(REG_OP_MODE, MODE_LORA | MODE_SLEEP);

    uint32_t frf = (uint32_t)(((uint64_t)LORA_FREQ_HZ << 19) / 32000000ULL);
    wr(REG_FRF_MSB, (uint8_t)(frf >> 16));
    wr(REG_FRF_MID, (uint8_t)(frf >> 8));
    wr(REG_FRF_LSB, (uint8_t)frf);

    /* PA_BOOST: Pout = 17 − (15 − OutputPower) dBm */
    int p = LORA_TX_POWER_DBM;
    if (p > 17) p = 17;
    if (p < 2)  p = 2;
    wr(REG_PA_DAC, 0x84);                        /* modo normal (sem +20 dBm) */
    wr(REG_PA_CONFIG, (uint8_t)(0x80 | 0x70 | (p - 2)));
    /* OCP: Imax = 45 + 5·trim (até 120 mA) */
    wr(REG_OCP, (uint8_t)(0x20 | ((LORA_OCP_MA - 45u) / 5u)));
    wr(REG_LNA, 0x23);

    wr(REG_MODEM_CFG1, (uint8_t)((LORA_BW_CODE << 4) | (LORA_CR_CODE << 1)));   /* cabeçalho explícito */
    wr(REG_MODEM_CFG2, (uint8_t)((LORA_SF << 4) | 0x04));                       /* CRC ligado */
    /* LowDataRateOptimize obrigatório quando T_sym > 16 ms (SF11/12 em 125 kHz) */
    wr(REG_MODEM_CFG3, (uint8_t)(0x04 | ((LORA_SF >= 11u && LORA_BW_CODE == 7u) ? 0x08 : 0x00)));
    wr(REG_PREAMBLE_MSB, (uint8_t)(LORA_PREAMBLE >> 8));
    wr(REG_PREAMBLE_LSB, (uint8_t)LORA_PREAMBLE);
    wr(REG_SYNC_WORD, LORA_SYNC_WORD);

    wr(REG_FIFO_TX_BASE, 0x00);
    wr(REG_DIO_MAPPING1, 0x40);                  /* DIO0 = TxDone */
    wr(REG_IRQ_FLAGS, 0xFF);
    wr(REG_OP_MODE, MODE_LORA | MODE_STDBY);
    s_txdone = 0;
    return 0;
}

void sx1276_send(const uint8_t *data, uint8_t len)
{
    wr(REG_OP_MODE, MODE_LORA | MODE_STDBY);
    wr(REG_FIFO_ADDR_PTR, 0x00);

    NSS_LOW();                                    /* escrita em rajada na FIFO */
    spi_xfer(REG_FIFO | 0x80u);
    for (uint8_t i = 0; i < len; i++) spi_xfer(data[i]);
    while (SPI1->SR & SPI_SR_BSY) { }
    NSS_HIGH();

    wr(REG_PAYLOAD_LEN, len);
    s_txdone = 0;
    wr(REG_OP_MODE, MODE_LORA | MODE_TX);
}
