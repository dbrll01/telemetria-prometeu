# Conteúdo para o TCC

Gerado por `gerar_resultados.py` a partir de `../estacao_solo_robocore/ensaios/` e `taxa_tx.json`.
Rodar de novo depois de cada ensaio: `python tcc/gerar_resultados.py` (na raiz do projeto).

| Arquivo | Uso no TCC |
|---|---|
| `tabelas/tabela_3_ensaio_enlace.*` | Tabela 3 (seção 4.4): uma linha por distância, média das repetições |
| `tabelas/tabela_A_tempo_no_ar_teorico_x_medido.*` | Tempo no ar calculado (SF7–SF12) e medido (SF7) |
| `tabelas/tabela_B_sensores_repouso.*` | BMP280 em repouso |
| `figuras/fig_rssi_snr_por_pacote_bancada.png` | Figura A |
| `figuras/fig_histograma_rssi_snr_bancada.png` | Figura B |
| `figuras/fig_bmp280_repouso.png` | Figura C |
| `figuras/fig_tr_rssi_por_distancia.png` | TR e RSSI por distância (aparece com 2 ou mais distâncias) |
| `figuras/fig2_pcb_*.png` | Figura 2b (cópias das imagens da PCB) |
| `tabelas/numeros_chave.json` | números usados nos textos |

Os CSV usam ponto e vírgula e vírgula decimal (abrem direto no Excel em português).
