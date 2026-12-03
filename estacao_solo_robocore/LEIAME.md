# Teste de enlace com o RoboCore IoT DevKit v1.0 (receptor)

Placa: ESP32 (ESP-WROOM-32, USB CP210x → COM4) + módulo LoRaWAN Bee V2 (SMW-SX1276M0, firmware 0.16, AU915).
O módulo é controlado por comandos AT pela UART2 do ESP32.

## Ligação (esquemático IoT DevKit v1.0, folha 1)
| ESP32 | Módulo |
|---|---|
| GPIO17 (TX2) | DIN |
| GPIO16 (RX2) | DOUT |
| GPIO5 (D5) | RESET, **ativo em nível ALTO** (transistor inversor na placa) |

Comandos AT: 115200 8N1, terminados só com `\r`, resposta `<OK>`.

## Arquivos
- `bridge/bridge.ino`: ponte USB ↔ módulo (substituiu o firmware de demonstração do DevKit). Placa "ESP32 Dev Module".
- `probe/probe.ino`: diagnóstico usado para achar a velocidade e os pinos (não precisa mais).
- `monitor.ps1`: **ensaio do enlace em LoRa puro** (modo `AT+RXTT`), com CSV por pacote e TR = Nrec/Nenv usando o contador `tx=` do protótipo (COM3).

Gravar a ponte (Arduino IDE já instalada neste PC):
```
"%LOCALAPPDATA%\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe" compile --fqbn esp32:esp32:esp32 bridge
"%LOCALAPPDATA%\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe" upload  --fqbn esp32:esp32:esp32 -p COM4 bridge
```

## Configuração gravada no módulo (fica na flash dele)
```
AT+ADR 0       sem ADR
AT+DR 5        DR5 do AU915 = SF7 / BW 125 kHz
AT+P2PCH 0     canal 0 = 915,2 MHz
AT+P2PSW 18    sync word 0x12 (já era o padrão)
AT+NJM 2       modo P2P (reinicia o módulo)
```
Para voltar ao LoRaWAN: `AT+NJM 1` (OTAA) e `AT+ADR 1`.

## Resultado (2026-11-26, protótipo a ~1 m, bancada)
- O módulo recebe **todos os quadros de 57 B** em 915,2 MHz / SF7 / BW125 / sync 0x12: os parâmetros do TCC conferem.
- RSSI −28 dBm (−32 a −26), SNR 7,0 dB (6,3 a 8,8). O módulo informa a SNR em quartos de dB; aqui o valor já está convertido.
- Recebe ~4,6 quadros/s de ~9,3 transmitidos: o módulo demora para reabrir a recepção depois de cada pacote
  (intervalo de 216 ms = 2 tempos no ar) e perde um a cada dois. **É limitação do módulo, não perda no enlace.**
- **O conteúdo não é entregue**: o "P2P" do SMW-SX1276M0 é LoRaWAN (cabeçalho, DevAddr, AES, MIC). Ele lê o byte 0
  (0xA5) como "Confirmed Down" e os bytes 1–4 (`seq`) como endereço, e descarta com `ADDRESS_FAIL`.

Conclusão: com LoRa puro, serve para validar o enlace físico (frequência, SF, sync word, tamanho, RSSI/SNR, alcance), mas
**não entrega o conteúdo**. Como estação de solo, usa-se o modo DevKit (quadro encapsulado em LoRaWAN, ver
`docs/PROXIMOS_PASSOS_MODO_DEVKIT.md`). Para decodificar o quadro em LoRa puro e conferir o CRC-16 é preciso outro receptor (SX1276/RFM95W por SPI).

## LoRa puro: modo de teste `AT+RXTT` (é o que o ensaio usa)
O firmware do módulo tem um modo de teste de RF que recebe **LoRa puro, sem LoRaWAN**:
```
AT+RXTT 915200000 7 0     frequência, SF, BW (0 = 125 kHz); sync word = AT+P2PSW (18 = 0x12)
AT+TSTP                   para o teste
```
Cada pacote com CRC físico válido gera `[EVENT] RxDone size 57 rssi -29 snr 28` (SNR em quartos de dB: 28 = 7 dB); com CRC inválido, `RXerror`.
Recebe **todos** os pacotes (~9,2/s), sem a perda de 1 em 2 do modo P2P. **Os bytes do quadro não são entregues**
(`AT+RECVB` vem vazio): dá para medir taxa de recepção, RSSI e SNR, mas não decodificar `seq` nem o CRC-16 da aplicação.

Ensaio de bancada (2026-11-26, ~1 m, 30 s): Nenv 259, Nrec 259, **TR 100 %**, 0 erros de CRC,
RSSI −29,3 dBm (−33 a −27), SNR 6,9 dB (6,3 a 8,3, convertida).

## Procedimento do ensaio de alcance (protocolo do TCC)

1. **Calibrar na bancada** (protótipo ligado na COM3, transmitindo):
   `powershell -File monitor.ps1 -Calibrar -Seconds 120` → grava `taxa_tx.json`
   (2026-11-26: **9,2586 pacotes/s**, medido no relógio a cristal do STM32; janela de 200 pacotes = 21,60 s).
   Recalibrar se o firmware do protótipo mudar.
2. **Em campo**: protótipo alimentado por power bank, **ligado parado** e com a antena montada;
   notebook + DevKit no outro ponto. Medir a distância pelas coordenadas GNSS dos dois pontos e anotar
   altura e orientação das antenas, visada e obstáculos.
3. Para cada distância:
   `powershell -File monitor.ps1 -Distancia 250 -Pacotes 200 -Repeticoes 3 -Obs "visada direta, antenas a 1,5 m"`
   - um CSV bruto por repetição em `ensaios\<dist>m_rep<k>_<data>.csv` (RSSI e SNR de cada pacote);
   - uma linha por repetição em `ensaios\resumo_ensaios.csv` (Nenv, Nrec, erros de CRC, TR, perda, RSSI/SNR mín/méd/máx).
4. Na bancada, com o protótipo na COM3, Nenv vem direto do contador `tx=`: `powershell -File monitor.ps1 -Seconds 60`.

Incerteza: Nenv = taxa × janela tem ±1 pacote nas bordas da janela (0,5 % em 200 pacotes).
Validação na bancada (1 m, 2 × 200): Nrec 199 e 199 → TR 99,5 %, compatível com essa incerteza.
Como o módulo não entrega o `seq`, Nrec conta pacotes com CRC físico válido, e não identificadores distintos.

## Tentativa de reprogramar o módulo Bee (26/11/2026): inviável

- O manual AT diz: "Powered by MS500, the Ultra-Low Power Advanced Security MCU". O módulo **não é STM32**: é um
  microcontrolador de segurança proprietário (os nomes PA/PB dos pinos enganam).
- Sondagem somente leitura (`bee_bootloader_probe/`), com o pino 9 (BOOT1) do módulo em 3V3: nenhum bootloader
  respondeu (AN3155, 8E1, 9.600 a 115.200 bps); o módulo iniciou o firmware normal. Nada foi apagado ou gravado.
- Sem documentação, ferramenta de gravação ou interface SWD, e com provável exigência de firmware assinado,
  não há caminho seguro para um firmware de recepção bruta. Para decodificar o quadro, usar um SX1276/RFM95W
  ligado por SPI (ver as opções no relatório de desenvolvimento).
