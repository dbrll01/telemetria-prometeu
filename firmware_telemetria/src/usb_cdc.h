#ifndef USB_CDC_H
#define USB_CDC_H
#include <stdint.h>

/* Porta serial virtual (USB CDC-ACM) no USB OTG FS (PA11 D-, PA12 D+).
 * Só para depuração na bancada: em voo, sem cabo, nada é enviado e nada
 * bloqueia. O Windows 10/11 usa o driver usbser nativo (aparece como COMx). */
void     usb_cdc_init(void);
int      usb_cdc_ready(void);                    /* enumerado e terminal aberto (DTR) */
uint32_t usb_cdc_write(const void *p, uint32_t n); /* não bloqueia; descarta o excesso */

/* Comandos recebidos do terminal (uma palavra por linha) */
enum { USB_CMD_NONE = 0, USB_CMD_BOOT, USB_CMD_RESET, USB_CMD_SCAN, USB_CMD_INFO, USB_CMD_PINS,
       USB_CMD_BIN,   /* "bin": envia cada quadro de 57 B em binário (supervisório) */
       USB_CMD_TXT,   /* "txt": volta ao log em texto */
       USB_CMD_DEVKIT, /* "devkit": rádio no modo DevKit (LoRaWAN P2P) */
       USB_CMD_TCC,   /* "tcc": rádio no modo padrão (LoRa puro, quadro do TCC) */
       USB_CMD_ALCANCE, /* "alcance": ensaio de alcance (1 pacote DevKit + 3 LoRa puro por ciclo) */
       USB_CMD_SIM,   /* "sim N": toca o voo gravado N (1..); "sim 0" volta aos sensores; "sim": lista */
       USB_CMD_RAMPA }; /* "rampa": fixa o ponto de lançamento aqui; "rampa 0": volta ao automático */
int      usb_cdc_cmd(void);                      /* lê e limpa o último comando */
int      usb_cdc_arg(void);                      /* número depois do comando (-1 = sem número) */

#endif
