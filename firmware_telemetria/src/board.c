/*
 * board.c — clock 96 MHz, SysTick 1 ms, LED PC13, IWDG, backup registers
 */
#include "board.h"
#include "config.h"

volatile uint32_t g_ms;
static uint8_t s_hse_ok;
static uint32_t s_rst;

void SysTick_Handler(void) { g_ms++; }

/* Chamado pelo Reset_Handler antes de main(): FPU e clock. */
extern void (*const g_vectors[])(void);

void SystemInit(void)
{
    /* Pode ter sido chamado por um bootloader (ex.: WeAct HID em 0x08000000):
     * aponta a tabela de vetores para a nossa e limpa o que ele deixou. */
    __disable_irq();
    SysTick->CTRL = 0;
    for (uint32_t i = 0; i < 8u; i++) { NVIC->ICER[i] = 0xFFFFFFFFu; NVIC->ICPR[i] = 0xFFFFFFFFu; }
    SCB->VTOR = (uint32_t)g_vectors;
    RCC->AHB2RSTR |= RCC_AHB2RSTR_OTGFSRST;        /* solta o USB (pull-up do D+) */
    RCC->AHB2RSTR &= ~RCC_AHB2RSTR_OTGFSRST;
    RCC->AHB2ENR  &= ~RCC_AHB2ENR_OTGFSEN;

    SCB->CPACR |= (0xFu << 20);                    /* CP10/CP11: FPU ligada */
    __DSB(); __ISB();

    /* Volta para o HSI e desliga a PLL antes de reconfigurá-la
     * (PLLCFGR não pode ser alterado com a PLL ligada). */
    RCC->CR |= RCC_CR_HSION;
    while (!(RCC->CR & RCC_CR_HSIRDY)) { }
    RCC->CFGR = 0;                                 /* SW = HSI, prescalers /1 */
    while ((RCC->CFGR & RCC_CFGR_SWS) != RCC_CFGR_SWS_HSI) { }
    RCC->CR &= ~RCC_CR_PLLON;
    while (RCC->CR & RCC_CR_PLLRDY) { }

    /* Tenta o cristal externo (25 MHz na Black Pill). */
    RCC->CR |= RCC_CR_HSEON;
    for (uint32_t i = 0; i < 200000u; i++) {
        if (RCC->CR & RCC_CR_HSERDY) { s_hse_ok = 1; break; }
    }

    /* STM32F411: acima de 84 MHz exige o regulador na escala 1. */
    RCC->APB1ENR |= RCC_APB1ENR_PWREN;
    (void)RCC->APB1ENR;
    PWR->CR |= PWR_CR_VOS;                         /* VOS = 11: escala 1 (até 100 MHz) */

    /* PLL: VCO = 192 MHz, SYSCLK = 96 MHz, USB = 48 MHz.
     * HSE 25 MHz → M=25 ; HSI 16 MHz (reserva) → M=16. */
    uint32_t m   = s_hse_ok ? 25u : 16u;
    uint32_t src = s_hse_ok ? RCC_PLLCFGR_PLLSRC_HSE : RCC_PLLCFGR_PLLSRC_HSI;
    if (!s_hse_ok) RCC->CR &= ~RCC_CR_HSEON;

    RCC->PLLCFGR = src
                 | (m   << RCC_PLLCFGR_PLLM_Pos)
                 | (192u << RCC_PLLCFGR_PLLN_Pos)
                 | (0u  << RCC_PLLCFGR_PLLP_Pos)   /* P = 2 */
                 | (4u  << RCC_PLLCFGR_PLLQ_Pos);  /* Q = 4 */
    RCC->CR |= RCC_CR_PLLON;
    while (!(RCC->CR & RCC_CR_PLLRDY)) { }

    FLASH->ACR = FLASH_ACR_ICEN | FLASH_ACR_DCEN | FLASH_ACR_PRFTEN
               | FLASH_ACR_LATENCY_3WS;
    RCC->CFGR = RCC_CFGR_HPRE_DIV1 | RCC_CFGR_PPRE1_DIV2 | RCC_CFGR_PPRE2_DIV1
              | RCC_CFGR_SW_PLL;
    while ((RCC->CFGR & RCC_CFGR_SWS) != RCC_CFGR_SWS_PLL) { }

    __enable_irq();                                /* o bootloader pode ter saído com PRIMASK = 1 */
}

uint8_t board_hse_ok(void) { return s_hse_ok; }

void board_init(void)
{
    /* Causa do reset: lida antes de qualquer outra coisa e depois limpa. */
    uint32_t csr = RCC->CSR;
    if (csr & (RCC_CSR_PORRSTF | RCC_CSR_BORRSTF)) s_rst |= RST_POWER;
    if (csr & RCC_CSR_IWDGRSTF)                    s_rst |= RST_IWDG;
    if (csr & RCC_CSR_SFTRSTF)                     s_rst |= RST_SOFT;
    if ((csr & RCC_CSR_PINRSTF) && !(s_rst & (RST_POWER | RST_IWDG | RST_SOFT)))
        s_rst |= RST_PIN;
    RCC->CSR |= RCC_CSR_RMVF;

    RCC->AHB1ENR |= RCC_AHB1ENR_GPIOAEN | RCC_AHB1ENR_GPIOBEN
                  | RCC_AHB1ENR_GPIOCEN | RCC_AHB1ENR_DMA1EN;
    RCC->APB2ENR |= RCC_APB2ENR_SYSCFGEN;
    __DSB();

    /* LED azul em PC13 (ativo em nível baixo) */
    GPIOC->MODER  = (GPIOC->MODER & ~(3u << 26)) | (1u << 26);
    GPIOC->BSRR   = (1u << 13);                    /* apagado */

    SysTick_Config(SYSCLK_HZ / 1000u);             /* 1 ms */
    NVIC_SetPriority(SysTick_IRQn, 1);

    /* Congela o IWDG quando o núcleo está parado no depurador. */
    DBGMCU->APB1FZ |= DBGMCU_APB1_FZ_DBG_IWDG_STOP;
}

void delay_ms(uint32_t ms)
{
    uint32_t t0 = g_ms;
    while ((g_ms - t0) < ms) { __WFI(); }
}

void led_set(int on)  { GPIOC->BSRR = on ? (1u << 29) : (1u << 13); }
void led_toggle(void) { GPIOC->ODR ^= (1u << 13); }

void iwdg_start(uint32_t timeout_ms)
{
    uint32_t rl = timeout_ms / 2u;                 /* 32 kHz / 64 = 500 Hz */
    if (rl > 0xFFFu) rl = 0xFFFu;
    if (rl == 0u)    rl = 1u;
    IWDG->KR  = 0xCCCCu;                           /* liga (LSI sobe sozinho) */
    IWDG->KR  = 0x5555u;                           /* libera PR/RLR */
    IWDG->PR  = 4u;                                /* /64 */
    IWDG->RLR = rl;
    while (IWDG->SR) { }
    IWDG->KR  = 0xAAAAu;
}

uint32_t reset_cause(void) { return s_rst; }

void bkp_init(void)
{
    RCC->APB1ENR |= RCC_APB1ENR_PWREN;
    __DSB();
    PWR->CR |= PWR_CR_DBP;                         /* libera domínio de backup */
}

uint32_t bkp_read(uint32_t idx)              { return (&RTC->BKP0R)[idx]; }
void     bkp_write(uint32_t idx, uint32_t v) { (&RTC->BKP0R)[idx] = v; }
