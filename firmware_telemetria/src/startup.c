/*
 * startup.c — tabela de vetores e Reset_Handler mínimos (STM32F411xE).
 * Só os vetores usados são nomeados; os demais caem no Default_Handler.
 */
#include <stdint.h>

extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss, _estack;
extern int  main(void);
extern void SystemInit(void);

void Reset_Handler(void);
void Default_Handler(void);
void NMI_Handler(void)        __attribute__((weak, alias("Default_Handler")));
void HardFault_Handler(void)  __attribute__((weak, alias("Default_Handler")));
void MemManage_Handler(void)  __attribute__((weak, alias("Default_Handler")));
void BusFault_Handler(void)   __attribute__((weak, alias("Default_Handler")));
void UsageFault_Handler(void) __attribute__((weak, alias("Default_Handler")));
void SVC_Handler(void)        __attribute__((weak, alias("Default_Handler")));
void DebugMon_Handler(void)   __attribute__((weak, alias("Default_Handler")));
void PendSV_Handler(void)     __attribute__((weak, alias("Default_Handler")));
void SysTick_Handler(void)    __attribute__((weak, alias("Default_Handler")));
void EXTI1_IRQHandler(void)   __attribute__((weak, alias("Default_Handler")));
void OTG_FS_IRQHandler(void)  __attribute__((weak, alias("Default_Handler")));

#define N_IRQ 86   /* STM32F411: IRQ 0..85 */

__attribute__((section(".isr_vector"), used))
void (*const g_vectors[16 + N_IRQ])(void) = {
    (void (*)(void))(&_estack),
    Reset_Handler, NMI_Handler, HardFault_Handler, MemManage_Handler,
    BusFault_Handler, UsageFault_Handler, 0, 0, 0, 0,
    SVC_Handler, DebugMon_Handler, 0, PendSV_Handler, SysTick_Handler,
    /* IRQ 0..6 */
    Default_Handler, Default_Handler, Default_Handler, Default_Handler,
    Default_Handler, Default_Handler, Default_Handler,
    /* IRQ 7: EXTI1 (DIO0 do SX1276) */
    EXTI1_IRQHandler,
    /* demais: inicializados abaixo pelo designador de faixa */
    [16 + 8 ... 16 + 66] = Default_Handler,
    [16 + 67] = OTG_FS_IRQHandler,                  /* USB (log CDC) */
    [16 + 68 ... 16 + N_IRQ - 1] = Default_Handler,
};

void Reset_Handler(void)
{
    uint32_t *s = &_sidata, *d = &_sdata;
    while (d < &_edata) *d++ = *s++;
    for (d = &_sbss; d < &_ebss; ) *d++ = 0;
    SystemInit();          /* depois do .bss: as variáveis do clock não são zeradas */
    (void)main();
    for (;;) { }
}

/* Falha inesperada: trava aqui e o IWDG reinicia o MCU. */
void Default_Handler(void) { for (;;) { } }
