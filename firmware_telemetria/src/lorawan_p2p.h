#ifndef LORAWAN_P2P_H
#define LORAWAN_P2P_H
#include <stdint.h>

/*
 * Embalagem LoRaWAN 1.0.x mínima para o "modo DevKit": o módulo SMW-SX1276M0 do
 * RoboCore IoT DevKit (firmware fechado, modo P2P) só entrega ao host quadros de
 * descida LoRaWAN válidos (endereço, contador e MIC conferidos). O conteúdo é nosso:
 * a porta (FPort) diz o tipo de mensagem.
 *
 *   MHDR(1) | DevAddr(4) | FCtrl(1) | FCnt(2) | FPort(1) | FRMPayload(N, AES) | MIC(4)
 *
 * Sobrecarga: 13 bytes. Só cifra (AES-128 em modo CTR do LoRaWAN) e CMAC — o
 * receptor é o módulo; este lado nunca decifra.
 */

#define LW_OVERHEAD   13u
#define LW_MAX_PAYLOAD 200u

void aes128_encrypt(const uint8_t key[16], const uint8_t in[16], uint8_t out[16]);
void aes128_cmac(const uint8_t key[16], const uint8_t *msg, uint32_t len, uint8_t mac[16]);

/* Monta um quadro "Unconfirmed Data Down" em dst (tamanho >= len + 13).
 * Retorna o tamanho total, ou 0 se len for grande demais. */
uint32_t lw_build_downlink(uint8_t *dst, uint32_t devaddr, uint32_t fcnt, uint8_t fport,
                           const uint8_t *payload, uint32_t len,
                           const uint8_t nwkskey[16], const uint8_t appskey[16]);

#endif
