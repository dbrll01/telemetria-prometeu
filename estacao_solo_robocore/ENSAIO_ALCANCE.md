# Ensaio de alcance (protótipo no carro, ~2 km)

**Montagem:** o protótipo vai no carro, na powerbank. O DevKit fica em casa, na COM4, com o PC gravando.

## O que cada lado faz
- **Protótipo** (firmware com `LINK_MODE_DEFAULT 2`): ao ligar, já entra no modo `alcance`. A cada 1 s ele manda
  1 pacote DevKit (quadro de 57 B embalado em LoRaWAN, com posição GNSS e contador FCnt) e
  3 pacotes **LoRa puro de 57 B**, que são o enlace do TCC. Há 250 ms entre cada pacote.
  Os dois tipos usam o mesmo rádio: 915,2 MHz, SF7, BW 125 kHz, CR 4/5, sync 0x12, +17 dBm.
- **DevKit** (`receptor_devkit`, comando `alcance`): liga a depuração do módulo e imprime uma linha CSV por pacote.
  Os pacotes LoRa puro dão RSSI e SNR (o módulo não entrega o conteúdo deles). Os pacotes DevKit dão posição,
  FCnt, RSSI e SNR.
- **PC**: `python estacao_solo_robocore\ensaio_alcance.py` grava tudo em `ensaios\alcance_<data>.csv` e mostra a
  cada 5 s a distância, o RSSI, a SNR e a TR dos últimos 30 s. No fim, com Ctrl+C, gera:
  - `_resumo.md`: a Tabela 3 por faixa de 250 m;
  - `_tr_rssi.png`, `_rssi_pacotes.png` e `_trajeto.png`.

Pacotes enviados: entre dois pacotes DevKit recebidos com FCnt a e b, saíram 3·(b − a) pacotes LoRa puro.
TR = recebidos / enviados, conforme a Equação (9).

## Roteiro
1. **Em casa, antes de sair:**
   - Antena no protótipo. Nunca ligue sem antena.
   - Ligue o protótipo na powerbank **ao lado do DevKit**.
   - Espere o GNSS ter fix, de 1 a 5 min, perto de uma janela.
2. Rode no PC: `python estacao_solo_robocore\ensaio_alcance.py`. Espere aparecer
   "estação fixada pela mediana de N posições". Isso exige o protótipo parado ao lado do DevKit, já com fix.
   - Se preferir, informe a posição da estação: `--estacao lat,lon`.
3. **No carro:**
   - Protótipo com a antena **na vertical**, perto do vidro ou do lado de fora, longe de metal.
   - GNSS virado para o céu, no painel.
4. **Percurso:** pare de **1 a 2 min** em cada distância aproximada: 250, 500, 750, 1000, 1500 e 2000 m.
   Assim a TR de cada faixa fica bem medida. Se perder o sinal, a TR daquele trecho fica atribuída à última posição
   recebida (limitação do método).
5. Volte pelo mesmo caminho e, em casa, aperte Ctrl+C no PC.
6. Para refazer a análise: `python estacao_solo_robocore\ensaio_alcance.py --analisar ensaios\alcance_<data>.csv`.

## Condições a anotar para o TCC
Data e hora, altura das antenas (a do DevKit em casa e a do protótipo no carro), se há visada direta, os obstáculos
(casas, morros, árvores) e o tempo.

## Observações
- O supervisório não pode estar aberto, porque usa a mesma COM4.
- Bancada (26/11): 106 pacotes TCC para 35 DevKit em 40 s, TR de 100 %, RSSI de −13 dBm.
- Os outros modos continuam disponíveis pela USB do protótipo: `tcc` (LoRa puro contínuo, 9,26 pacotes/s, para o
  `monitor.ps1`) e `devkit` (supervisório).
