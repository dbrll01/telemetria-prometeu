# PCB TELEMETRY v2.0 · foguete Prometeu: pacote de fabricação

Placa de 2 camadas com 50 × 40 mm, FR-4 de 1,6 mm e cobre de 1 oz. Os planos de GND ficam nas duas faces e são costurados por vias.

## O que tem aqui
- `fab/telemetria_gerber_JLCPCB.zip`: Gerbers e furação. É só subir no JLCPCB ou no PCBWay sem descompactar.
- `fab/BOM_JLCPCB.csv` e `fab/CPL_JLCPCB.csv`: lista de material e posição dos componentes para a montagem SMT da JLC.
- `fab/DRC.txt`: relatório de DRC. Tem 0 erros e 0 conexões pendentes; os 83 avisos não têm efeito elétrico (66 de biblioteca de footprints não configurada e 17 de serigrafia).
- `fab/CONFERENCIA_NETLIST.md`: conferência das redes do leiaute, no lugar do ERC (a v2.0 não tem esquemático).
- `kicad/`: projeto KiCad (v7), para abrir e editar.
- `topo.png` / `baixo.png`: visualização das duas faces.

## Opções para pedir na JLCPCB
- Layers 2, espessura 1,6 mm, cor à escolha, acabamento HASL sem chumbo ou ENIG. ENIG é melhor para o QFN e o LGA.
- Trilha mínima: 0,127 mm. Isolação mínima: 0,11 mm. Via: 0,6/0,3 mm. Isso está dentro do processo padrão.
- PCBA: enviar o BOM e o CPL. Depois disso:
  - confira a rotação de cada peça no preview e corrija as que aparecerem giradas, o que é comum em QFN e SOT;
  - confira no BOM Tool os códigos marcados como "conferir código";
  - **U7 (NEO-M8N), U8 (RFM95W) e J5 (SWD) são para soldar à mão.** Dá para tirá-los da montagem.

## Mudanças de pinos em relação ao protótipo (atualizar o firmware)
| Sinal | Pino |
|---|---|
| LED | PB12 |
| LoRa NSS / RST / DIO0 | PA4 / **PB14** / **PB13** |
| SPI1 SCK/MISO/MOSI | PA5 / PA6 / PA7 |
| Flash W25Q64 CS | PA8 |
| GPS USART2 TX/RX | PA2 / PA3 |
| I2C1 SCL/SDA | PB6 / PB7 |
| Endereços I2C | BMP388 0x76, TMP117 0x48, ICM-20948 0x68 (o ICM passa por um conversor de nível de 1,8 V) |

## Observações
- Bateria J2 (JST-PH): o pino 1 é o **+**. Confira a polaridade do cabo da bateria antes de ligar, porque muitos cabos vêm invertidos.
- O GNSS tem bias-tee (10 Ω + 27 nH a partir do VCC_RF) para antena ativa. Com antena passiva, deixe R11 sem montar.
- Revisão da placa: v2.0. A placa ficou com 50 × 40 mm e 2 camadas; a primeira versão previa 35 × 45 mm e 4 camadas.
