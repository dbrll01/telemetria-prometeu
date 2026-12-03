# Dados do projeto

| Pasta / arquivo | O que é | Origem |
|---|---|---|
| `voos_altimeter_cloud/3041.csv`, `3056.csv`, `3057.csv` | Registros de voo reais do foguete *30 Payloader II*, altímetro BECs Nano (pressão, aceleração, giroscópio). **Dados de terceiros**: Data from [AltimeterCloud.com](https://www.altimetercloud.com); kit Estes Payloader II de um estágio, construído por Bernard. O site pede crédito com link quando os dados são usados em produto ou serviço comercial | https://www.altimetercloud.com/pt/rockets/30_payloader_ii/ (acesso em 26 nov. 2026) |
| `supervisorio/telemetria.db` | Banco SQLite do supervisório (cópia de 26/11/2026): sessões de voo pelo rádio. As sessões 15 a 17 são simulação no PC (porta "SIL"); as 18 a 21 são HIL no protótipo (quadros com mag = 0x7FFF) | supervisório C#/WPF (`github.com/dbrll01/supervisorio-telemetria`) |
| `../estacao_solo_robocore/ensaios/` | Ensaio de bancada do enlace (1 m, 3 × 200 pacotes), ensaio de alcance de carro (`alcance_20261126_145747*`) e o banco `ensaios_alcance.db` | `monitor.ps1`, `ensaio_alcance.py`, `relatorio_alcance.py` |
| `../tcc/ensaio_devkit/sessao_13/` | Caminhada de 28,5 min (GNSS, recepção), posição em metros relativos | `tcc/analisar_sessao_devkit.py` |
| `../tcc/tabelas/`, `../tcc/figuras/` | Tabelas e figuras do TCC | `tcc/gerar_resultados.py`, `tcc/fig1_diagrama_blocos.py` |

Observações:
- A SNR informada pelo módulo RoboCore está em **quartos de dB**. Os CSV brutos guardam o valor do módulo, e os
  scripts e o banco `ensaios_alcance.db` (coluna `snr_db`) já trazem o valor convertido.
- **Privacidade:** as coordenadas GPS do ensaio de carro e do banco do supervisório foram deslocadas para um
  referencial fictício, com a estação de solo em (0°, 0°), por `ferramentas/anonimizar_coordenadas.py`. As distâncias
  à estação e entre pontos são preservadas (diferença máxima de 0,00 m nas 1.560 posições do ensaio), e os scripts de
  análise funcionam sem alteração. Os mapas sobre ruas reais não são reproduzíveis com estes dados.
