# Conferência elétrica da netlist do leiaute (no lugar do ERC)

Data: 30/11/2026. Arquivo: `kicad/telemetria.kicad_pcb`. Ferramenta: `ferramentas/conferir_netlist_pcb.py`.

A v2.0 foi desenhada direto no editor de leiaute: `telemetria.kicad_pro` tem `"sheets": []` e não existe
`.kicad_sch`. Sem esquemático não há ERC, então a conferência foi feita sobre as redes gravadas nos pads do leiaute.

## Resultado

| Item | Valor |
|---|---|
| Footprints | 66 |
| Redes | 41 |
| Pads com rede | 249 |
| Redes com um único pad (rede "solta") | **0** |
| Pads sem rede | 56. São pinos livres, saídas ou interrupções não usadas e terminais mecânicos (lista abaixo) |
| DRC (`DRC.txt`) | 0 erros, 0 conexões pendentes |

## Pontos conferidos com a pinagem dos fabricantes

- **STM32F411 (U1):**
  - VBAT, VDD (24, 36, 48) e VDDA (por FB1) ligados ao 3,3 V; VSS e pad exposto no GND.
  - VCAP1 com 4,7 µF (C14); NRST com 100 nF; BOOT0 com 10 kΩ para GND e SW1 para 3,3 V.
  - HSE com cristal e 15 pF.
- **ICM-20948 (U2):**
  - VDD em 3,3 V e VDDIO em 1,8 V; nCS em VDDIO (modo I²C).
  - AD0 no GND (0x68); FSYNC no GND; REGOUT com 100 nF.
- **BMP388 (U3):** CSB em VDDIO (I²C) e SDO no GND (0x76). **TMP117 (U4):** ADD0 no GND (0x48).
- **Conversor de nível (Q1, Q2, BSS138):** gate em 1,8 V, source no lado de 1,8 V e drain no lado de 3,3 V. Pull-ups dos dois lados: 4,7 kΩ (R4, R5) em 3,3 V e 10 kΩ (R6, R7) em 1,8 V.
- **TPS63020 (U6):**
  - EN e VINA em VIN_SYS; PS/SYNC no GND (modo de economia em carga leve); PG sem conexão (saída).
  - Realimentação R8/R9 = 1 MΩ / 180 kΩ, o que dá 3,28 V.
- **Alimentação:** D1 (VBUS) e D2 (BAT+) com o catodo em VIN_SYS, em "OU" de diodos; D2 também bloqueia a bateria invertida.
- **NEO-M8N (U7):** VCC e V_BCKP em 3,3 V; VDD_USB no GND (USB não usada); D_SEL aberto (UART). Bias-tee R11/L2.
- **RFM95W (U8) e W25Q64 (U5)** no SPI1 com NSS/CS separados; /WP e /HOLD da memória em 3,3 V.
- **USB-C (J1):** CC1/CC2 com 5,1 kΩ para GND; USBLC6 (U9) em D+/D− e VBUS.
- **LED (D3):** catodo em PB12 (ativo em nível baixo), com 1 kΩ para 3,3 V.

## Sugestões para a próxima revisão (não são erros)

- Pull-up de 10 kΩ em FLASH_CS (PA8) e LORA_NSS (PA4), para manter a memória e o rádio desselecionados enquanto o
  microcontrolador está em reset.
- Divisor resistivo da bateria numa entrada analógica, para medir a tensão da LiPo.
- Corrigir no BOM o U1 para STM32F411CEU6 (hoje está STM32F401CEU6).
- Considerar PS/SYNC em nível alto (PWM fixo) se a ondulação do modo de economia atrapalhar o rádio ou o GNSS.

## Pads sem rede

U1: 2, 3, 4, 10, 11, 18, 19, 20, 21, 28, 30, 31, 38, 39, 40, 41, 45, 46 (GPIO livres) · U2: 1–7, 12, 14–17, 21
(NC, AUX e INT1) · U3: 7 (INT) · U4: 3 (ALERT) · U6: 14 (PG) · U7: 1–6, 8, 14–19 (SAFEBOOT, D_SEL, TIMEPULSE,
EXTINT, USB, RESET_N, LNA_EN, reservados, DDC) · U8: 7, 11, 12, 15, 16 (DIO1 a DIO5) · J1: A8, B8 (SBU) · J2: MP (fixação).
