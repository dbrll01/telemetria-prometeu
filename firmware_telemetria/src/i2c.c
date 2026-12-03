/*
 * i2c.c — I2C1 mestre (STM32F4, periférico I2C v1), 400 kHz.
 * Sequências de leitura N=1, N=2 e N>2 conforme o manual de referência
 * (RM0383, capítulo do I²C). Toda espera tem timeout; em erro o barramento é
 * recuperado (9 pulsos de SCL + STOP) e o periférico reiniciado.
 */
#include "i2c.h"
#include "board.h"
#include "config.h"

static uint32_t s_err;

uint32_t i2c_error_count(void) { return s_err; }

static void pins_af(void)
{
    /* PB6, PB7: AF4, open-drain, alta velocidade, pull-up interno leve
     * (os módulos já têm pull-up de 10 kΩ). */
    GPIOB->OTYPER  |=  (1u << 6) | (1u << 7);
    GPIOB->OSPEEDR |=  (3u << 12) | (3u << 14);
    GPIOB->PUPDR    = (GPIOB->PUPDR & ~((3u << 12) | (3u << 14))) | (1u << 12) | (1u << 14);
    GPIOB->AFR[0]   = (GPIOB->AFR[0] & ~((0xFu << 24) | (0xFu << 28))) | (4u << 24) | (4u << 28);
    GPIOB->MODER    = (GPIOB->MODER & ~((3u << 12) | (3u << 14))) | (2u << 12) | (2u << 14);
}

#define SCL_LO()  (GPIOB->BSRR = (1u << (6 + 16)))
#define SCL_HI()  (GPIOB->BSRR = (1u << 6))
#define SDA_LO()  (GPIOB->BSRR = (1u << (7 + 16)))
#define SDA_HI()  (GPIOB->BSRR = (1u << 7))
static void bit_delay(void) { for (volatile int d = 0; d < 100; d++) { } }   /* ~5 µs */

/* Libera um escravo que ficou segurando SDA (reset no meio de leitura) e
 * percorre a sequência da errata do F4 (SDA↓, SCL↓, SCL↑, SDA↑ com os pinos
 * em GPIO open-drain e PE = 0), que destrava o filtro analógico. */
static void bus_recover(void)
{
    GPIOB->OTYPER |= (1u << 6) | (1u << 7);                   /* open-drain */
    SCL_HI(); SDA_HI();
    GPIOB->MODER = (GPIOB->MODER & ~((3u << 12) | (3u << 14))) | (1u << 12) | (1u << 14);
    bit_delay();
    for (int i = 0; i < 9; i++) { SCL_LO(); bit_delay(); SCL_HI(); bit_delay(); }
    SDA_LO(); bit_delay();                                    /* START */
    SCL_LO(); bit_delay();
    SCL_HI(); bit_delay();
    SDA_HI(); bit_delay();                                    /* STOP */
}

void i2c_init(void)
{
    RCC->APB1ENR |= RCC_APB1ENR_I2C1EN;
    __DSB();
    /* Periférico desligado e resetado pelo RCC antes de mexer nos pinos. */
    I2C1->CR1 = 0;
    RCC->APB1RSTR |=  RCC_APB1RSTR_I2C1RST;
    RCC->APB1RSTR &= ~RCC_APB1RSTR_I2C1RST;
    bus_recover();
    pins_af();
    I2C1->CR1 = I2C_CR1_SWRST;
    bit_delay();
    I2C1->CR1 = 0;

    /* Filtro analógico DESLIGADO, filtro digital de 2 ciclos de APB1 (~42 ns).
     * Na bancada (2026-11-26) o filtro analógico travou depois de NACKs:
     * SCL preso em 0 em modo AF mesmo com o I2C1 em reset (como entrada o
     * pino lia 1) e BUSY permanente — errata do STM32F4 "I2C analog filter
     * may provide wrong value, locking BUSY flag". Com ANOFF não ocorreu mais. */
    I2C1->FLTR  = I2C_FLTR_ANOFF | (2u << I2C_FLTR_DNF_Pos);
    I2C1->CR2   = (APB1_HZ / 1000000u);                 /* 48 */
    I2C1->CCR   = I2C_CCR_FS | (APB1_HZ / (3u * 400000u)); /* Fast, duty 2:1 */
    I2C1->TRISE = (APB1_HZ / 1000000u) * 300u / 1000u + 1u;
    I2C1->CR1   = I2C_CR1_PE;
}

/* Diagnóstico: últimos 4 erros (linha do fonte, endereço, SR1/SR2). */
static i2c_err_t s_hist[4];
static uint32_t  s_hist_n;

const i2c_err_t *i2c_error_hist(uint32_t *n) { *n = s_hist_n; return s_hist; }

static uint8_t  s_nack;                     /* último erro de wait_sr1 foi só NACK */
static uint32_t s_nack_n;
uint32_t i2c_nack_count(void) { return s_nack_n; }

#define I2C_SPIN  ((SYSCLK_HZ / 1000u) * I2C_TIMEOUT_MS / 12u)

static void fail_at(uint16_t line, uint8_t addr)
{
    i2c_err_t *e = &s_hist[s_hist_n++ % 4u];
    e->line = line; e->addr = addr;
    e->sr1 = (uint16_t)I2C1->SR1; e->sr2 = (uint16_t)I2C1->SR2;
    e->pins = (uint8_t)((GPIOB->IDR >> 6) & 3u);        /* bit0 SCL, bit1 SDA */
    e->nack = s_nack;
    I2C1->CR1 |= I2C_CR1_STOP;
    I2C1->CR1 &= ~(I2C_CR1_POS | I2C_CR1_ACK);
    if (s_nack) {
        /* NACK (dispositivo ausente ou ocupado): o barramento está bom.
         * Basta o STOP; reinicializar aqui travava o BUSY (ver i2c_init). */
        s_nack = 0;
        s_nack_n++;
        for (uint32_t k = 0; k < I2C_SPIN && (I2C1->CR1 & I2C_CR1_STOP); k++) { }
        return;
    }
    s_err++;                                   /* falha real: timeout, ARLO, BERR */
    i2c_init();
}
#define fail() fail_at((uint16_t)__LINE__, addr)

/* Espera um bit de SR1 com timeout; detecta NACK (AF).
 * Timeout por contagem de voltas (I2C_SPIN, acima; funciona também com IRQ
 * desabilitada, quando o SysTick não avança): ~12 ciclos/volta a 96 MHz. */

static int wait_sr1(uint32_t mask)
{
    for (uint32_t k = 0; k < I2C_SPIN; k++) {
        uint32_t sr = I2C1->SR1;
        if (sr & mask) return 0;
        if (sr & (I2C_SR1_AF | I2C_SR1_ARLO | I2C_SR1_BERR)) {
            s_nack = (sr & (I2C_SR1_ARLO | I2C_SR1_BERR)) ? 0u : 1u;
            I2C1->SR1 = 0;
            return -1;
        }
    }
    return -2;
}

static int start_addr(uint8_t addr, uint8_t rd)
{
    I2C1->CR1 |= I2C_CR1_START;
    if (wait_sr1(I2C_SR1_SB)) return -1;
    I2C1->DR = (uint8_t)((addr << 1) | rd);
    if (wait_sr1(I2C_SR1_ADDR)) return -1;
    return 0;
}

static int wait_not_busy(void)
{
    for (uint32_t k = 0; k < I2C_SPIN; k++) {
        if (!(I2C1->SR2 & I2C_SR2_BUSY)) return 0;
    }
    return -1;
}

int i2c_write_reg(uint8_t addr, uint8_t reg, uint8_t val)
{
    if (wait_not_busy()) { fail(); return -1; }
    if (start_addr(addr, 0)) { fail(); return -1; }
    (void)I2C1->SR2;                                   /* limpa ADDR */
    I2C1->DR = reg;
    if (wait_sr1(I2C_SR1_TXE)) { fail(); return -1; }
    I2C1->DR = val;
    if (wait_sr1(I2C_SR1_BTF)) { fail(); return -1; }
    I2C1->CR1 |= I2C_CR1_STOP;
    return 0;
}

int i2c_probe(uint8_t addr)
{
    if (wait_not_busy()) { fail(); return -1; }
    int r = start_addr(addr, 0);
    if (r == 0) (void)I2C1->SR2;
    I2C1->CR1 |= I2C_CR1_STOP;
    if (r) { I2C1->SR1 = 0; }
    s_nack = 0;                                        /* NACK aqui é o resultado esperado */
    return r;
}

int i2c_read_regs(uint8_t addr, uint8_t reg, uint8_t *buf, uint32_t n)
{
    if (n == 0u) return 0;
    if (wait_not_busy()) { fail(); return -1; }

    /* fase de escrita do ponteiro de registrador */
    if (start_addr(addr, 0)) { fail(); return -1; }
    (void)I2C1->SR2;
    I2C1->DR = reg;
    if (wait_sr1(I2C_SR1_BTF)) { fail(); return -1; }

    /* START repetido em leitura */
    if (n == 2u) I2C1->CR1 |= I2C_CR1_POS | I2C_CR1_ACK;
    else         I2C1->CR1 |= I2C_CR1_ACK;
    if (start_addr(addr, 1)) { I2C1->CR1 &= ~I2C_CR1_POS; fail(); return -1; }

    if (n == 1u) {
        I2C1->CR1 &= ~I2C_CR1_ACK;
        __disable_irq();                               /* errata: ADDR→STOP atômico */
        (void)I2C1->SR2;
        I2C1->CR1 |= I2C_CR1_STOP;
        __enable_irq();
        if (wait_sr1(I2C_SR1_RXNE)) { fail(); return -1; }
        buf[0] = (uint8_t)I2C1->DR;
        return 0;
    }

    if (n == 2u) {
        __disable_irq();
        (void)I2C1->SR2;
        I2C1->CR1 &= ~I2C_CR1_ACK;
        __enable_irq();
        if (wait_sr1(I2C_SR1_BTF)) { I2C1->CR1 &= ~I2C_CR1_POS; fail(); return -1; }
        __disable_irq();
        I2C1->CR1 |= I2C_CR1_STOP;
        buf[0] = (uint8_t)I2C1->DR;
        __enable_irq();
        buf[1] = (uint8_t)I2C1->DR;
        I2C1->CR1 &= ~I2C_CR1_POS;
        return 0;
    }

    /* n > 2 */
    (void)I2C1->SR2;
    uint32_t i = 0;
    while ((n - i) > 3u) {
        if (wait_sr1(I2C_SR1_RXNE)) { fail(); return -1; }
        buf[i++] = (uint8_t)I2C1->DR;
    }
    /* restam 3: N-2 no DR, N-1 no registrador de deslocamento */
    if (wait_sr1(I2C_SR1_BTF)) { fail(); return -1; }
    I2C1->CR1 &= ~I2C_CR1_ACK;
    __disable_irq();
    buf[i++] = (uint8_t)I2C1->DR;
    if (wait_sr1(I2C_SR1_BTF)) { __enable_irq(); fail(); return -1; }
    I2C1->CR1 |= I2C_CR1_STOP;
    buf[i++] = (uint8_t)I2C1->DR;
    __enable_irq();
    if (wait_sr1(I2C_SR1_RXNE)) { fail(); return -1; }
    buf[i] = (uint8_t)I2C1->DR;
    return 0;
}
