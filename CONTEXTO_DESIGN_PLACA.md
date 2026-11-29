# Contexto do projeto para a conversa do design da placa (TELEMETRY v2.0 · foguete Prometeu)

Este arquivo resume tudo o que foi feito e medido com o protótipo de bancada até 26/11/2026. Ele foi escrito para ser
colado numa conversa sobre a PCB, por isso destaca o que afeta o leiaute, o BOM e a montagem.
Repositório: `github.com/dbrll01/telemetria-prometeu` (privado). TCC: Daniel Brasileiro de Jesus, Eng. Elétrica,
IFPR Telêmaco Borba. Orientador: Andre Vitor Dobrychtop. Coorientador: Celso Villela Batista Junior.

## 1. O sistema em uma frase
Unidade embarcada com STM32F411CEU6 que mede pressão, temperatura, IMU e GNSS a 25 Hz. Ela monta um quadro de
57 bytes com CRC-16 e o transmite por LoRa ponto a ponto, sem LoRaWAN, a uma estação de solo. A estação é o
RoboCore IoT DevKit, ligado a um supervisório em C#/WPF.

## 2. Placa v2.0 (estado atual dos arquivos)
| Item | Valor |
|---|---|
| Camadas / tamanho | **2 camadas, 50 × 40 mm**, FR-4 de 1,6 mm, cobre de 1 oz, GND nas duas faces costurado por vias |
| Face dos componentes | **todos os 66 na face superior** (montagem SMT em uma etapa) |
| Histórico | a versão anterior tinha 4 camadas e 35 × 45 mm; o TCC trata a redução como otimização de engenharia (custo e montagem) |
| DRC (KiCad 7, 25/11) | 0 erros, 0 pads sem conexão; 83 avisos (66 de biblioteca de footprints não configurada, 17 de serigrafia) |
| ERC | **sem relatório**; o pacote só tem o `.kicad_pcb`, falta o `.kicad_sch` |
| Arquivos | `PCB_TELEMETRY_v2.0_Prometeu/` → `kicad/`, `fab/` (Gerber, BOM, CPL, DRC), `topo.png`, `baixo.png`, `telemetria_3D.glb`, datasheet `TLM-1_Datasheet_v0.2_EN-PT.pdf` |
| Soldar à mão | U7 (NEO-M8N), U8 (RFM95W) e J5 (SWD) |

### Componentes principais (BOM)
STM32F411CEU6 (veja o alerta abaixo), ICM-20948 com E/S de 1,8 V (XC6206 + BSS138 no I²C), BMP388 (0x76),
TMP117 (0x48), W25Q64JV (flash, CS em PA8), RFM95W-915S2 (SX1276) com U.FL, NEO-M8N com U.FL e bias-tee
(10 Ω + 27 nH a partir do VCC_RF; deixar R11 sem montar se a antena for passiva), TPS63020 (buck-boost de 3,3 V, L1 de
1,5 µH), USB-C com USBLC6-2SC6 e CC de 5,1 kΩ, bateria LiPo 1S em JST-PH (o pino 1 é o **+**), cristal de 25 MHz,
BOOT0, LED em PB12 (ativo em nível baixo).

> **ALERTA — microcontrolador no BOM:** `fab/BOM_JLCPCB.csv` lista **U1 = STM32F401CEU6 (LCSC C161736)**. O
> projeto adota o **STM32F411CEU6**, que é a concepção original, compatível pino a pino; o F401 era só alternativa
> de disponibilidade. Corrigir o BOM (e o símbolo/valor no KiCad) antes de pedir a montagem. O firmware roda a
> 96 MHz (HSE de 25 MHz → PLL M=25, N=192, P=2, Q=4; USB a 48 MHz; VOS escala 1, 3 WS) e **não serve para o F401**,
> que vai só até 84 MHz.

### Pinos da v2.0 (diferem do protótipo)
| Sinal | v2.0 | Protótipo (Black Pill) |
|---|---|---|
| LED | PB12 (ativo baixo) | PC13 |
| LoRa NSS / RST / DIO0 | PA4 / **PB14** / **PB13** | PA4 / PB0 / PB1 |
| SPI1 SCK/MISO/MOSI | PA5 / PA6 / PA7 | igual |
| Flash CS | PA8 | — |
| GNSS USART2 TX/RX | PA2 / PA3 | igual |
| I²C1 SCL/SDA | PB6 / PB7 (pull-ups de 4,7 kΩ: R4 e R5) | igual |

## 3. O que já foi validado no protótipo (o mesmo MCU, sensores diferentes)
Protótipo: WeAct Black Pill STM32F411CEU6, BMP280, NEO-6M, módulo SX1276 (XL1276). O ICM-20948 **não estava ligado**.

| Requisito do TCC (Quadro 2) | Situação | Evidência |
|---|---|---|
| RQ1 IMU de 9 eixos | **não ensaiado com sensor real** | só com dados de voo injetados (HIL) |
| RQ2 altitude relativa | verificado no protótipo (BMP280) | ruído de 0,31 m em repouso; deriva de ~4 m em 45 min; apogeu a < 0,5 m em 3 voos HIL |
| RQ3 temperatura interna (TMP117) | **não ensaiado** | o protótipo usa a temperatura do BMP280 |
| RQ4 posição e distância (GNSS) | verificado com NEO-6M | fix com 4 a 10 satélites; caminhada e rota de carro gravadas; comando `rampa` fixa o ponto de lançamento |
| RQ5 MCU | verificado | firmware bare-metal a 96 MHz, 25 Hz, watchdog, registradores de backup |
| RQ6 registro em flash | **não ensaiado** | o protótipo não tem flash |
| RQ7 enlace sem infraestrutura | verificado | bancada: TR de 99,7 % (598/600); campo: recepção até 583 m |
| RQ8 bateria LiPo 1S / TPS63020 | **não ensaiado** | o protótipo foi alimentado por USB/powerbank |
| RQ9 caber em fuselagem pequena | só por projeto | 50 × 40 mm; conferir com o diâmetro interno do foguete |
| Watchdog (travamento forçado) | **pendente** | — |

## 4. Resultados de rádio que importam para o leiaute de RF
Rádio: 915,2 MHz, SF7, BW de 125 kHz, CR 4/5, preâmbulo 8, sync 0x12, +17 dBm em PA_BOOST, OCP de 120 mA.
Quadro de 57 B: 108 ms no ar (calculado 107,8 ms), 9,26 pacotes/s.
- **Bancada (~1 m):** RSSI de −29,8 dBm e SNR de 6,7 dB. O módulo da RoboCore informa a SNR em **quartos de dB**:
  o valor bruto de "26,8" corresponde a 6,7 dB.
- **Campo, de carro, em área urbana:** DevKit dentro de casa, protótipo dentro do carro.
  - Recepção até 583 m; o carro não passou de ~760 m.
  - TR por parada: 73,2 % a 257 m, 99,5 % a 297 m, 97,5 % a 414 m e 79,4 % a 563 m.
  - A partir de 150 m, o RSSI ficou entre −100 e −130 dBm, no limite da sensibilidade de SF7 (−123 dBm).
  - **O local e as antenas pesaram mais que a distância.**
- Implicações para a placa:
  - trilha de RF de 50 Ω (coplanar com GND) até o U.FL, curta e com vias de costura;
  - afastar o U.FL de LoRa do de GNSS e do TPS63020/L1;
  - prever a posição da antena na fuselagem, vertical e longe de metal;
  - antena GNSS ativa só com R11 montado.
- Pendências de leiaute que só se respondem com o KiCad aberto: a distância entre os U.FL, a largura e o cálculo da
  trilha de RF e a posição do TPS63020/L1 em relação ao RFM95W e ao NEO-M8N.

## 5. Problemas de bancada que afetam a v2.0
| Problema | Como apareceu | Correção / o que fazer na v2.0 |
|---|---|---|
| I²C travado após NACK (sensor ausente) | SCL preso em 0 no modo AF (errata do filtro analógico do STM32F4) | no firmware: NACK só gera STOP; `FLTR.ANOFF=1`, DNF=2. Manter os pull-ups de 4,7 kΩ |
| DFU de ROM (BOOT0) não enumerava | "falha na solicitação de descritor" | suspeita: o GNSS enviando NMEA no PA3 (USART2), que o bootloader de ROM escuta. **Na v2.0 o GNSS está no mesmo PA3**: prever um jumper ou resistor de 0 Ω na linha TX do GNSS, ou gravar por SWD (J5). Gravar por DFU apaga o bootloader HID da WeAct |
| USB CDC às vezes não abria ("dispositivo não está funcionando") | após reconectar o cabo com a placa já energizada; um cabo e uma porta passavam dados de forma instável (a gravação caía no meio) | usar cabo de dados bom; a v2.0 já tem ESD e CC de 5,1 kΩ |
| Altitude deslocada em repouso | +4 m em 45 min (variação da pressão atmosférica) | calibrar p0 pouco antes do lançamento |

## 6. Firmware (o que muda para a v2.0)
- Fonte: `firmware_telemetria/` (C bare-metal, CMSIS, sem HAL). Compilação: `make LOADER=hid` (protótipo) e
  `make` (0x08000000, para SWD/DFU).
- Para a v2.0: criar um alvo `BOARD=v2` com os pinos da tabela acima e drivers de BMP388 (até 50 Hz), TMP117 e
  W25Q64 (gravar todos os quadros e apagar antes do voo). O ICM-20948 com E/S de 1,8 V não muda o software.
- Modos de rádio (comandos pela USB): `tcc` (LoRa puro do TCC), `devkit` (LoRaWAN, para a estação RoboCore),
  `alcance` (1 DevKit + 3 LoRa puro por segundo; padrão hoje, `LINK_MODE_DEFAULT 2`), `sim N` (voo real injetado,
  HIL) e `rampa`.
- Quadro de 57 B: `src/frame.h`. Parâmetros: `src/config.h`.

## 7. Onde estão os dados
| Dado | Caminho |
|---|---|
| Registros de voo reais (Altimeter Cloud, BECs Nano: 3041, 3056 e 3057) | `dados/voos_altimeter_cloud/` |
| Ensaio de bancada do enlace (CSV por repetição, resumo) | `estacao_solo_robocore/ensaios/` |
| Ensaio de alcance de carro (CSV bruto, banco SQLite, figuras) | `estacao_solo_robocore/ensaios/alcance_20261126_145747*`, `ensaios_alcance.db` |
| Banco do supervisório (sessões reais e HIL) | `dados/supervisorio/telemetria.db` |
| Tabelas e figuras do TCC | `tcc/tabelas/`, `tcc/figuras/` |
| TCC v2 (artigo, 25 p. + apêndices) | `TCC_Telemetria_LoRa_Daniel_Brasileiro_v2.docx` / `.pdf` |
| Relatório de desenvolvimento | `docs/RELATORIO_DESENVOLVIMENTO.md` |

## 8. Referências usadas (as que interessam ao projeto da placa)
- SEMTECH. **SX1276/77/78/79**: 137 MHz to 1020 MHz low power long range transceiver: datasheet. Rev. 7, 2020.
- SEMTECH. **LoRa modem designer's guide**: SX1272/3/6/7/8, 2013.
- STMICROELECTRONICS. **STM32F411xC, STM32F411xE**: datasheet DS10314; **RM0383**: reference manual.
- STMICROELECTRONICS. AN2606: bootloader do sistema (para confirmar quais interfaces o ROM escuta no F411).
- TDK INVENSENSE. **ICM-20948**: datasheet DS-000189, 2017. BOSCH SENSORTEC. **BMP388**: datasheet, 2018.
- TEXAS INSTRUMENTS. **TMP117**: datasheet SNOSD82D, 2022; **TPS6302x**: datasheet.
- U-BLOX. **NEO-M8**: data sheet UBX-13003366, 2015. WINBOND. **W25Q64JV**: datasheet, 2018.
- OTT, H. W. **Electromagnetic compatibility engineering**. Wiley, 2009 (planos de referência, desacoplamento).
- IPC. **IPC-2221B**: generic standard on printed board design, 2012.
- RAPPAPORT, T. S. **Comunicações sem fio**, 2009 (orçamento de enlace, zona de Fresnel).
- AGÊNCIA NACIONAL DE TELECOMUNICAÇÕES. Resolução nº 680/2017 e Ato nº 14.448/2017 (radiação restrita, 902–907,5 e
  915–928 MHz).
- ALTIMETER CLOUD. **30 Payloader II**: registros de voo 3041, 3056 e 3057. Disponível em:
  https://www.altimetercloud.com/pt/rockets/30_payloader_ii/. Acesso em: 26 nov. 2026.

## 9. Perguntas em aberto para a conversa da placa
1. Trocar o U1 do BOM para STM32F411CEU6 (e conferir o código LCSC).
2. Exportar o esquemático (`.kicad_sch`), rodar o ERC e gerar a Figura 2a do TCC.
3. Qual é o diâmetro interno da fuselagem? Os 50 × 40 mm cabem (RQ9)?
4. Trilha de RF de 50 Ω, distância entre os U.FL e posição do conversor em relação aos rádios.
5. Isolar o TX do GNSS no PA3 para o DFU de ROM funcionar, ou adotar só SWD.
6. Primeira energização: seguir as Application Guidelines do datasheet (3,3 V e 1,8 V, DFU, varredura I²C, JEDEC
   ID da flash EF 40 17) antes de soldar o NEO-M8N e o RFM95W. **Nunca transmitir sem antena** (+17 dBm sem carga
   pode danificar o PA).
