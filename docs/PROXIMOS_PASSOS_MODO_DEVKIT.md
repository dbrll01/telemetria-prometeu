# Modo DevKit (LoRaWAN P2P) — funcionando (26/11/2026)

O RoboCore IoT DevKit (módulo SMW-SX1276M0, firmware fechado MS500) recebe e entrega o conteúdo dos quadros
do foguete. O foguete embala cada quadro de 57 B num "Unconfirmed Data Down" LoRaWAN 1.0.x; o módulo confere
endereço, contador e MIC, decifra e entrega; o ESP32 do DevKit repassa os 57 B pela USB e o supervisório
(aba Voo, origem "Foguete — USB/serial", porta do DevKit) mostra os dados sem nenhuma mudança.

**O formato ao ligar é definido por `LINK_MODE_DEFAULT` em `config.h`; hoje é `alcance` (1 pacote DevKit e 3 LoRa puro por segundo).**
O modo DevKit contínuo liga pela USB do foguete com `devkit`; o LoRa puro do TCC, com `tcc`. Sem energia, volta ao padrão.

## Como usar
1. Foguete: comando `devkit` na COM do log (ex.: `ver_dados.ps1`, digitar `devkit` e Enter).
2. DevKit: firmware `estacao_solo_robocore/receptor_devkit` gravado no ESP32 (já está). Primeira vez num módulo
   novo: comando `txt` e depois `config` na COM do DevKit (grava endereço, chaves e modo P2P).
3. Supervisório: Configuração → "Foguete — USB/serial (57 B)", porta do DevKit (COM4) → Iniciar.

## Resultados
| Teste | Resultado |
|---|---|
| AES-128 / AES-CMAC / quadro LoRaWAN em C | idêntico à referência Python; vetores FIPS-197 e RFC 4493 |
| Pacotes colados (~123 ms) | módulo lia bytes deslocados (ADDRESS_FAIL / MIC_FAIL); CRC físico 100 % ok |
| Intervalo de 250 ms + `AT+DBG 0` | **~4 quadros/s, 0 rejeições, todos com CRC-16 válido** |
| Reset do foguete (comando `reset`) | FCnt preservado no registrador de backup: nenhum MIC_FAIL depois |
| Supervisório pela COM4 (sessão #8) | 85 quadros em 21,5 s (3,95/s), salto médio de seq 6,4 (normal: 25 Hz de aquisição) |

## Protocolo (portas LoRaWAN = tipos de mensagem)
| Porta | Conteúdo | Tamanho no ar |
|---|---|---|
| 1 | quadro completo de 57 B do TCC | 70 B (~123 ms em SF7) |
| 3 | evento de voo (tipo, seq, t_ms, altitude, altitude máxima, flags; 18 B), repetido 3× | 31 B |

Chaves de TESTE (iguais em `firmware_telemetria/src/config.h` e no receptor): DevAddr 26011BDA,
NwkSKey 2B7E151628AED2A6ABF7158809CF4F3C, AppSKey 000102030405060708090A0B0C0D0E0F.

## Se o supervisório ficar "AGUARDANDO"
1. Depois de NRST ou queda de energia o foguete volta ao modo padrão (hoje `alcance`): mandar `devkit` de novo na COM3.
2. Em 26/11 o módulo do DevKit voltou com a configuração de fábrica: região KR920 (922 MHz), NJM 1 e chaves
   zeradas, ou seja, sem receber nada. Conferir na COM4 com `txt` e depois `at AT+REGION ?` (tem que dar 1, AU915)
   e `at AT+NWKSKEY ?`. Para corrigir, mandar `config` (o comando já faz REGION 1 → NJM 0 → chaves → NJM 2;
   com o módulo em P2P ele recusa as chaves com AT_PARAM_ERROR). Depois mandar `bin` e iniciar o supervisório.

## Limitações e pendências
- Sem energia no foguete o FCnt volta a 0; o receptor reinicia o módulo após 10 MIC_FAIL seguidos (não testado
  com um desligamento real).
- Os eventos da porta 3 (decolagem, apogeu e pouso) foram recebidos na reprodução HIL do voo 3041, 3 vezes cada, sem CRC
  inválido. Aparecem no modo `txt` do receptor.
- Supervisório: pelo rádio cada salto normal de seq (~6) gera um evento PERDA_SEQ. A velocidade vertical já usa janela por
  tempo (~1 s) desde 03/12/2026.
- Isso não é o enlace do TCC (LoRa puro, 57 B). Ensaios do TCC continuam com `tcc` + `monitor.ps1`.
