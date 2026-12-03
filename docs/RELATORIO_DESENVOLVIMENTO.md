# Relatório de desenvolvimento — firmware e ensaios de bancada

Período: 25 e 26/11/2026. Hardware: protótipo de bancada (Black Pill WeAct STM32F411CEU6, BMP280, NEO-6M,
módulo SX1276) e RoboCore IoT DevKit LoRaWAN v1.0 como receptor. PC com Windows 11.

Resultado: o firmware do protótipo foi compilado, gravado e validado. O enlace LoRa puro em 915,2 MHz/SF7 recebeu
598 de 600 pacotes (TR 99,7 %) na bancada, e o tempo no ar medido (108 ms) confirmou o calculado (107,8 ms).

## 1. Ambiente instalado

| Ferramenta | Versão | Onde | Uso |
|---|---|---|---|
| Arm GNU Toolchain | 14.3.Rel1 | `%USERPROFILE%\tools\arm-gnu-14.3\bin` (PATH do usuário) | compilar o firmware |
| GNU make | 4.4.1 | winget `ezwinports.make` | `make` pelo Git Bash |
| Headers CMSIS | git (ST) | `firmware_telemetria/vendor/` (`make deps`) | registradores do STM32F4 |
| WeAct_HID_Flash-CLI | 1.0.0 | `%USERPROFILE%\tools\weact-hid\` | gravar o protótipo |
| dfu-util + Zadig | 0.11 / 2.9 | `%USERPROFILE%\tools\` | DFU de ROM (não funcionou, ver 3) |
| arduino-cli + núcleo ESP32 | 3.3.11 | junto da Arduino IDE | gravar o ESP32 do DevKit |
| Python: pypdf, pymupdf, matplotlib, python-docx | — | pip | ler PDFs, gerar figuras |

## 2. Gravação do protótipo

O DFU de ROM (BOOT0) não funcionou neste protótipo. A placa veio com o **bootloader HID da WeAct V1.2**
(USB 0483:572A, sem driver) nos primeiros 16 KB, e a gravação passou a ser feita por ele:

```
make LOADER=hid                                                       # Git Bash, em firmware_telemetria/
~/tools/weact-hid/WeAct_HID_Flash-CLI.exe build_hid/telemetria.bin reboot
```

Entrar no bootloader: segurar KEY e apertar NRST, ou digitar `boot` no terminal do log USB.
O bootloader respondeu `FW version V1.2 0x431 ROM 512KB` (0x431 = STM32F411).

Mudanças para isso: `stm32f411ce_hid.ld` (aplicação em 0x08004000), alvo `LOADER=hid` no Makefile e, em
`SystemInit`, VTOR apontado para a tabela de vetores, USB e PLL herdados do bootloader desligados e interrupções
religadas.

## 3. Diagnóstico do USB (registro)

| Sintoma | Causa | Como foi resolvido |
|---|---|---|
| Nenhum dispositivo no Windows | primeira combinação de cabo e porta USB-C sem dados (o celular também falhava) | outra porta, testada com o celular |
| "Falha na solicitação de descritor" (VID_0000) no DFU de ROM | provável: NMEA do NEO-6M (soldado) no PA3/USART2, interface também escutada pelo bootloader de ROM | uso do bootloader HID |

## 4. Firmware: o que foi acrescentado e corrigido

| Item | Arquivo | Descrição |
|---|---|---|
| Log USB CDC | `src/usb_cdc.c`, `main.c` | Porta COM sem driver (0483:5740). Cabeçalho de boot, status a cada 1 s, comandos `scan`, `pinos`, `boot`, `reset`. Sem terminal, nada é enviado e nada bloqueia. |
| Bug de I²C | `src/i2c.c` | Um NACK (ICM-20948 sem responder) disparava a reinicialização do barramento, e o I2C1 ficava com BUSY permanente e SCL preso em 0 em modo AF, mesmo com o periférico em reset (como entrada o pino lia 1). Errata do filtro analógico do STM32F4. Correção: NACK só gera STOP; recuperação completa só em timeout, ARLO ou BERR; filtro analógico desligado (`FLTR.ANOFF`, DNF = 2). Depois disso, 0 erros em cerca de 47 min. |
| Diagnóstico de I²C | `src/i2c.c`, `main.c` | Histórico dos 4 últimos erros (linha, endereço, SR1/SR2, nível de SCL/SDA), contagem de NACKs. |
| Versão do rádio | `src/sx1276.c` | `sx1276_version()` para o log. |
| Saída binária pela USB | `src/main.c`, `src/usb_cdc.c` | Comando `bin`: cada quadro de 57 B (o mesmo do rádio) sai pela USB a 25 Hz; `txt` ou fechar a porta volta ao texto. Validado: 76 quadros em 3 s, 0 bytes descartados, 0 saltos de seq. Usado pela aba Voo do supervisório. |

Parâmetros de rádio, quadro de 57 bytes e watchdog **não** foram alterados.

## 5. Validação do protótipo (bancada)

| Item | Resultado |
|---|---|
| Clock | HSE 25 MHz ok, 96 MHz |
| SX1276 | RegVersion 0x12; tempo no ar 108 ms; 9,2586 pacotes/s; 0 reinicializações em ~47 min (>26 mil quadros) |
| BMP280 | 932,76 hPa, 25,6 °C; desvio-padrão da altitude 0,31 m; deriva de ~4 m em 45 min por variação da pressão atmosférica |
| NEO-6M | GGA a 5 Hz (configuração UBX aceita); sem fix em ambiente interno; a céu aberto, solução com 4 a 8 satélites na caminhada de 28,5 min |
| ICM-20948 | sem resposta na varredura I²C (0x68/0x69) |
| I²C | 0 erros de barramento após a correção |

Dados: `estacao_solo_robocore/ensaios/log_prototipo_bancada.txt`.

## 6. Receptor: RoboCore IoT DevKit v1.0

- ESP32 (CP210x, COM4) + módulo SMW-SX1276M0 (firmware 0.16, AU915), controlado por AT na UART2
  (GPIO16 RX, GPIO17 TX). **Reset do módulo no GPIO5, ativo em nível alto** (transistor inversor). Comandos
  terminados só em `\r`.
- O firmware de demonstração do ESP32 foi substituído pela ponte `estacao_solo_robocore/bridge/bridge.ino`.
- O "P2P" do módulo é LoRaWAN: recebe o quadro (size 57) mas o descarta com `ADDRESS_FAIL`.
- O modo de teste **`AT+RXTT 915200000 7 0`** recebe LoRa puro e informa tamanho, RSSI e SNR de cada pacote
  (e `RXerror` para CRC inválido), **sem entregar os bytes**. É o modo usado no ensaio.
- Configuração gravada no módulo: `ADR 0`, `DR 5`, `P2PCH 0`, `P2PSW 18`, `NJM 2`.

## 7. Ensaio do enlace

Procedimento e script: `estacao_solo_robocore/LEIAME.md` e `monitor.ps1` (modos bancada, `-Calibrar` e
`-Distancia`). Nenv = taxa calibrada × janela (±1 pacote nas bordas); Nrec = pacotes de 57 B com CRC físico válido.

| Condição | Enviados | Recebidos | TR | RSSI médio | SNR médio | CRC inválido |
|---|---|---|---|---|---|---|
| 1 m, bancada, 3 × 200 | 600 | 598 | 99,7 % | −29,8 dBm | 6,7 dB | 1 |

O módulo informa a SNR em quartos de dB (valor bruto médio de 26,8); a tabela já traz o valor convertido.

Ensaio de campo (26/11, de carro, área urbana, sem visada): último pacote a 583 m; TR de 73,2 % a 257 m, 99,5 % a 297 m,
97,5 % a 414 m e 79,4 % a 563 m. Ver `estacao_solo_robocore/ensaios/alcance_20261126_145747_paradas.md`.

## 8. Conteúdo para o TCC

`tcc/gerar_resultados.py` gera, a partir dos registros, as tabelas (`tcc/tabelas/`) e as figuras
(`tcc/figuras/`, 300 dpi). O artigo é montado por `tcc/montar_tcc_v2.py` (saída: v3).
