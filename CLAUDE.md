# Telemetria do foguete Prometeu (TCC – Eng. Elétrica IFPR)

Contexto para o Claude Code. O projeto anterior foi feito numa sessão em nuvem, sem acesso à USB.
Agora o objetivo é **compilar, gravar e testar o firmware no hardware real**, a partir deste PC (Windows).

Autor: Daniel Brasileiro (github.com/dbrll01). Responda em português.

## Estrutura da pasta

```
telemetria-prometeu/
├── CLAUDE.md                     ← este arquivo
├── _orig/telemetria_original.bin ← binário que veio da sessão em nuvem (referência)
├── firmware_telemetria/
│   ├── src/                      (C bare-metal, CMSIS, sem HAL/RTOS; usb_cdc.c = log USB)
│   ├── Makefile                  (make deps | make | make LOADER=hid | make flash | make clean)
│   ├── stm32f411ce.ld            (app em 0x08000000, gravação por DFU/SWD)
│   ├── stm32f411ce_hid.ld        (app em 0x08004000, bootloader HID da WeAct)
│   ├── vendor/                   (headers CMSIS, criados por make deps)
│   ├── build/                    (make)
│   └── build_hid/                (make LOADER=hid) ← o que vai para o protótipo
├── estacao_solo_robocore/        ← receptor: RoboCore IoT DevKit (COM4), ponte ESP32, monitor.ps1, ensaios/ (CSV)
├── tcc/                          ← gerar_resultados.py → tabelas/ e figuras/ para o TCC
├── docs/RELATORIO_DESENVOLVIMENTO.md ← registro de tudo o que foi feito no hardware
└── PCB_TELEMETRY_v2.0_Prometeu/
    ├── kicad/telemetria.kicad_pcb    (KiCad 7)
    ├── fab/ (Gerbers JLC, BOM_JLCPCB.csv, CPL_JLCPCB.csv, DRC.txt)
    ├── TLM-1_Datasheet_v1.0_EN-PT.pdf
    └── telemetria_3D.glb
```

## Dois hardwares diferentes: não confundir

| | **Protótipo de bancada** (o que existe hoje) | **Placa TELEMETRY v2.0** (PCB, ainda não fabricada) |
|---|---|---|
| MCU | Black Pill WeAct **STM32F411CEU6** (confirmado: ID 0x431, 512 KB) com **bootloader HID WeAct V1.2** nos primeiros 16 KB | STM32F411CEU6 |
| Barômetro | **BMP280** (0x76) | BMP388 (0x76) |
| IMU | ICM-20948 em módulo (0x68 ou 0x69) | ICM-20948 com E/S de 1,8 V via BSS138 (0x68) |
| Temperatura | — | TMP117 (0x48) |
| GNSS | **NEO-6M** | NEO-M8N |
| Rádio | módulo SX1276 (XL1276) | RFM95W (SX1276) |
| Memória | EEPROM AT24C02 (não usada) | Flash W25Q64JV, CS em PA8 |
| LED | **PC13** | PB12 (ativo em nível baixo) |
| LoRa RESET / DIO0 | **PB0 / PB1** | **PB14 / PB13** |
| Comum | I2C1 PB6/PB7 · SPI1 PA5/PA6/PA7, NSS PA4 · USART2 PA2 (TX→GPS RX) / PA3 (RX←GPS TX) | igual |

**O firmware atual é para o PROTÓTIPO** (BMP280, NEO-6M, LED PC13, LoRa em PB0/PB1).
Para a placa v2.0, mudar os pinos e incluir drivers de BMP388, TMP117 e W25Q64 (ver "Próximos passos").

⚠️ Se o chip da Black Pill for **STM32F401**, NÃO gravar este binário: ele configura 96 MHz e o F401 vai só até 84 MHz.
Nesse caso: PLLN=336, PLLP=4, PLLQ=7, 2 WS de flash, sem VOS escala 1, RAM de 96K, `-DSTM32F401xE` e N_IRQ=85.

## Firmware: o essencial

- Relógio: HSE de 25 MHz → PLL (M=25, N=192, P=2, Q=4) → SYSCLK de 96 MHz, USB de 48 MHz. APB1 = 48 MHz, APB2 = 96 MHz. VOS na escala 1 e flash com 3 WS.
- Rádio (parâmetros do TCC, não mudar sem pedir): 915,2 MHz, SF7, BW 125 kHz, CR 4/5, preâmbulo 8, cabeçalho explícito, CRC ativo, sync word 0x12, **+17 dBm em PA_BOOST**, OCP de 120 mA.
- Quadro: 57 bytes, little-endian, CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) sobre os bytes 0–54. Layout em `src/frame.h`. O mesmo quadro vai para o rádio (e, na placa v2.0, para a flash).
- Aquisição a 25 Hz no protótipo (limite do BMP280 com oversampling x16). Altitude pela equação barométrica, com p₀ = média de 32 amostras logo após ligar (**ligar parado no chão**).
- GNSS configurado por UBX no boot: 5 Hz, só GGA, modelo dinâmico aéreo; recepção por DMA.
- Watchdog IWDG de 1 s, realimentado só quando laço, aquisição e rádio marcam suas flags. Estado de voo, p₀, sequência e ponto de lançamento ficam nos registradores de backup e sobrevivem ao reset.
- Fases de voo: decolagem (> 20 m ou > 3 g por 3 amostras), apogeu (5 m abaixo do máximo), pouso (variação < 2 m por 5 s).
- Todos os parâmetros ficam em `src/config.h`.

## Ferramentas no Windows (já instaladas neste PC)

| Ferramenta | Onde |
|---|---|
| Arm GNU Toolchain 14.3 | `%USERPROFILE%\tools\arm-gnu-14.3\bin` (PATH do usuário) |
| GNU make 4.4.1 | winget `ezwinports.make` — rodar o `make` pelo **Git Bash** (o Makefile usa `mkdir -p`/`rm -rf`) |
| WeAct_HID_Flash-CLI | `%USERPROFILE%\tools\weact-hid\` — **grava o protótipo** (exe sem assinatura: executar só com autorização do usuário) |
| dfu-util 0.11 + Zadig 2.9 | `%USERPROFILE%\tools\` — para o DFU de ROM (não funcionou no protótipo, ver abaixo) |

## Gravar o protótipo (bootloader HID da WeAct) ← caminho que funciona

A Black Pill veio com o bootloader HID da WeAct (USB 0483:572A, sem driver). A aplicação fica em **0x08004000**.

1. Entrar no bootloader: segure **KEY**, aperte e solte **NRST**, solte KEY (o LED azul pisca).
   Com o firmware novo rodando, também dá para digitar `boot` + Enter no terminal do log USB.
2. `make LOADER=hid` (Git Bash, dentro de `firmware_telemetria`).
3. `~/tools/weact-hid/WeAct_HID_Flash-CLI.exe build_hid/telemetria.bin reboot` (`read` só consulta o chip).
4. O LED acende ~1 s e depois pisca a cada quadro transmitido; a porta COM do log aparece.

### DFU de ROM (BOOT0): não funcionou neste protótipo
O Windows mostra "Dispositivo USB desconhecido (falha na solicitação de descritor)", VID_0000. Suspeita: o NEO-6M
(soldado) mandando NMEA no PA3/USART2, que é uma das interfaces que o bootloader de ROM escuta. Gravar por DFU
(`make` → 0x08000000) **apaga o bootloader HID**. Se um dia o HID se perder: ST-LINK por SWD.
Obs.: a primeira combinação de cabo e porta USB-C testada não passava dados (até o celular falhou nela).

## Como testar

1. **LED**: piscando = laço rodando e rádio transmitindo.
2. **Log USB CDC** (`src/usb_cdc.c`, `log_task` em `main.c`): a placa aparece como porta COM (0483:5740, driver
   usbser do Windows). Abrir com qualquer terminal (115200, **DTR ligado**). Ao abrir sai um cabeçalho (causa do
   reset, HSE, resultado do init de cada sensor, RegVersion do SX1276, varredura I²C) e depois um status por
   segundo (pressão, temperatura, altitude, acel/giro/mag, GNSS, contagem e tempo no ar do rádio, erros I²C).
   Comandos: `scan` (nova varredura I²C), `pinos` (diagnóstico I²C), `boot` (entra no bootloader HID), `reset`,
   `bin` (passa a enviar cada quadro de 57 B em binário, 25 Hz — usado pelo supervisório) e `txt` (volta ao texto),
   `tcc` / `devkit` / `alcance` (formato do rádio; `LINK_MODE_DEFAULT` em `config.h` decide o formato ao ligar — hoje 2, ensaio de alcance, ver `estacao_solo_robocore/ENSAIO_ALCANCE.md`),
   `sim N` (toca o voo real N gravado no firmware no lugar do barômetro e da IMU; `sim` lista, `sim 0` volta aos
   sensores; quadros simulados têm mag = {0x7FFF, N, amostra}) e `rampa` (fixa o ponto de lançamento aqui; `rampa 0`
   volta ao automático). Os voos vêm de `simulacao/gerar_voos_sim.py` → `src/sim_voos.c`.
   O supervisório C#/WPF (`Documents/Portifolio/supervisorio-telemetria`, aba **Voo**) lê esse modo binário.
   Sem cabo/terminal nada é enviado e nada bloqueia; o USB não participa do watchdog.
3. **SWD** (ST-LINK + OpenOCD/GDB): ler variáveis globais, flags de status e o último quadro.
4. **Receptor LoRa** (estação de solo): uma segunda placa com SX1276 e mesmos parâmetros, decodificando o quadro e conferindo o CRC.

Checklist de validação do protótipo (bancada, 2026-11-26):
- [x] Compila sem avisos (`make` e `make LOADER=hid`)
- [x] Grava pelo bootloader HID; LED pisca; log USB (COM3) funciona; comando `boot` regrava sem apertar KEY
- [x] I²C: BMP280 em 0x76 responde · [ ] ICM-20948 **não está ligado** ao protótipo (varredura não acha 0x68/0x69)
- [x] Pressão coerente: ~933,2 hPa, 25 °C; altitude em repouso estável (ruído ~±0,1 m, offset ~0,3 m logo após o boot)
- [ ] Altitude: variação ao levantar ~1 m
- [ ] IMU: |a| ≈ 1 g parado (depende de ligar o ICM-20948)
- [~] GNSS: GGA chegando a 5 Hz (configuração UBX ok); falta fix a céu aberto e FLG_GNSS_OK = 1
- [~] Rádio: SX1276 ok (RegVersion 0x12), ~9 pacotes/s, **tempo no ar medido 108 ms** em SF7; falta receptor para conferir o CRC
- [ ] Watchdog: um travamento forçado reinicia e a flag FLG_WDT_RESET aparece no quadro

### Bug de I²C corrigido na bancada
Um NACK (ex.: ICM ausente) disparava `i2c_init()`, e depois disso o I2C1 ficava com BUSY permanente e o SCL
preso em 0 **em modo AF** (como entrada o pino lia 1; nem o reset pelo RCC soltava). É a errata do STM32F4 do
filtro analógico. Correções em `src/i2c.c`: NACK só gera STOP (sem reinicializar); recuperação completa só para
timeout/ARLO/BERR; **filtro analógico desligado** (`FLTR.ANOFF=1`, DNF=2). O comando `pinos` do log mostra os
registradores e o nível real de SCL/SDA, se o problema voltar.

## Próximos passos (quando a placa v2.0 chegar)

- Criar um alvo de build para a placa (ex.: `make BOARD=v2`), com os pinos da tabela acima.
- Drivers de BMP388 (até 50 Hz), TMP117 e W25Q64JV (gravar todos os quadros; apagar antes do voo).
- ICM-20948 com E/S de 1,8 V: sem mudança de software (o conversor de nível é transparente).
- Primeira energização da placa: seguir a seção "Application Guidelines" do datasheet (trilhos de 3,3 V e 1,8 V, DFU, varredura I²C, JEDEC ID da flash EF 40 17) **antes** de soldar o NEO-M8N e o RFM95W.

## Regras

- Nunca transmitir sem antena ligada no rádio (+17 dBm sem carga pode danificar o PA).
- Não alterar frequência, potência ou parâmetros LoRa sem pedir (eles vêm do TCC e da regulamentação Anatel).
- Antes de gravar, confirmar com o usuário qual hardware está ligado (protótipo ou placa v2.0).
