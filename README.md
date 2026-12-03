# Telemetria do foguete Prometeu (TCC – Eng. Elétrica IFPR)

Sistema de telemetria para foguetes experimentais com LoRa ponto a ponto (915,2 MHz, SF7, quadro de 57 bytes).

| Pasta | Conteúdo |
|---|---|
| `firmware_telemetria/` | Firmware do STM32F411CEU6 (C bare-metal, CMSIS): sensores a 25 Hz, quadro com CRC-16, rádio SX1276, log USB, modos `tcc`/`devkit`/`alcance`, simulação HIL (`sim N`) |
| `estacao_solo_robocore/` | Estação de solo com o RoboCore IoT DevKit: `receptor_devkit`, `monitor.ps1` (bancada), `ensaio_alcance.py` e `relatorio_alcance.py` (campo), `ensaios/` |
| `simulacao/` | Voos reais para SIL/HIL (`gerar_voos_sim.py` → `firmware_telemetria/src/sim_voos.c`, `sil_supervisorio.py`) |
| `PCB_TELEMETRY_v2.0_Prometeu/` | Placa v2.0 (KiCad 7, 2 camadas, 50 × 40 mm): Gerber, BOM, CPL, DRC, datasheet |
| `tcc/` | Geração de tabelas e figuras e montagem do TCC v3 (`montar_tcc_v2.py`) |
| `dados/` | Registros de voo de terceiros e banco do supervisório (ver `dados/README.md`; coordenadas GPS anonimizadas) |
| `ferramentas/` | `anonimizar_coordenadas.py` (prepara os dados para publicação) |
| `docs/` | Relatório de desenvolvimento e documentação do modo DevKit |

Documentos principais:
- `TCC_Telemetria_LoRa_Daniel_Brasileiro_v3.docx` / `.pdf`: o artigo, versão revisada (25 páginas + apêndices); a v2 fica em `historico/`.
- `MANUAL_Supervisorio.pdf`: manual de uso do supervisório (gerador em `docs/manual_supervisorio/`).
- `CONTEXTO_DESIGN_PLACA.md`: contexto para a revisão da placa.
- `CLAUDE.md`: guia de compilação, gravação e teste.
