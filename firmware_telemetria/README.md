# Firmware de telemetria — unidade embarcada (protótipo de bancada)

Alvo: **WeAct Black Pill STM32F411CEU6** (cristal de 25 MHz, 96 MHz de clock).
C bare-metal sobre CMSIS, sem HAL e sem RTOS. O binário tem cerca de 16 KB.

## O que o firmware faz

| Item | Comportamento |
|---|---|
| Aquisição | 25 Hz: BMP280, ICM-20948 (acel. ±16 g, giro ±2000 °/s) e AK09916 (magnetômetro interno) |
| GNSS | NEO-6M configurado no boot via UBX: 5 Hz, só GGA, modelo dinâmico "aéreo"; recepção por DMA |
| Altitude | equação barométrica com p₀ = média de 32 leituras no solo, feitas logo após ligar |
| Rádio | SX1276: 915,2 MHz, SF7, BW 125 kHz, CR 4/5, preâmbulo 8, CRC, **+17 dBm PA_BOOST** (parâmetros do TCC) |
| Envio | quadro de 57 B (TCC, Quadro 3); transmite o mais recente sempre que o rádio está livre (~9 quadros/s em SF7) |
| Watchdog | IWDG de 1 s realimentado só quando as três tarefas (laço, aquisição, rádio) marcam suas flags |
| Pós-reset | após reset por watchdog, recupera estado de voo, p₀, sequência e ponto de lançamento dos registradores de backup |
| Falhas | sensor ausente ou com erro é reinicializado a cada 2 s; o quadro continua saindo com o bit de status zerado |
| Energia | CPU dorme (WFI) entre os eventos |
| LED (PC13) | aceso na inicialização; depois pisca a cada quadro transmitido |

## Ligações

Iguais às do diagrama `ligacao_prototipo.png`. A EEPROM não é usada.

| Sinal | Pino |
|---|---|
| I²C1 SCL / SDA (BMP280 + ICM-20948) | PB6 / PB7 |
| SPI1 SCK / MISO / MOSI / NSS (LoRa) | PA5 / PA6 / PA7 / PA4 |
| LoRa RESET / DIO0 | PB0 / PB1 |
| GPS TX → / ← GPS RX | PA3 / PA2 |

## Gravar pelo USB (sem programador)

O STM32F411 tem bootloader DFU de fábrica.

1. Entre no modo DFU: segure **BOOT0**, aperte e solte **NRST** e então solte BOOT0. Outra forma é ligar o cabo USB já segurando BOOT0.
2. Grave `telemetria.bin` (ou `.hex`) no endereço `0x08000000`:
   - **STM32CubeProgrammer** (Windows/Linux/macOS): escolha a conexão *USB*, clique em *Connect*, abra o arquivo e clique em *Download*. O driver DFU vem junto com o programa.
   - **dfu-util**: `dfu-util -a 0 -s 0x08000000:leave -D telemetria.bin`
3. Aperte NRST. O LED acende rapidamente e depois começa a piscar.

**Ligue tudo parado e no chão.** Os primeiros ~1,3 s definem a pressão de referência (altitude zero).

## Compilar (opcional — o .bin já vai pronto)

Requer `arm-none-eabi-gcc` e `make`.

```
make deps   # baixa os headers CMSIS (uma vez)
make        # gera build/telemetria.bin e .hex
make flash  # grava via dfu-util
```

## Ajustes

Todos os parâmetros ficam em `src/config.h`: frequência, SF, potência, taxa de aquisição, limiares de decolagem, apogeu e pouso, e timeout do watchdog.

## Quadro (57 bytes, little-endian)

O layout completo, com unidades, está em `src/frame.h`. O receptor deve:
- configurar o rádio com os mesmos parâmetros (915,2 MHz, SF7, BW 125 kHz, CR 4/5, sync word 0x12, CRC ligado);
- conferir o CRC-16/CCITT-FALSE (polinômio 0x1021, valor inicial 0xFFFF) dos bytes 0–54 contra os bytes 55–56.

Observações:
- `seq` conta os quadros **adquiridos** (25 Hz), como na lógica do TCC. Como só o mais recente é transmitido, saltos de ~2–3 no `seq` são normais. Para medir a perda de pacotes no ensaio do enlace, compare o número de quadros recebidos com o de quadros transmitidos (~9 por segundo em SF7).
- `temp_c100` vem do BMP280; na placa final, esse campo será preenchido pelo TMP117.
