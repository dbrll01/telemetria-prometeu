// Estação de solo com o RoboCore IoT DevKit v1.0 — "modo DevKit" do foguete Prometeu.
//
// O foguete (comando "devkit") embala cada quadro de 57 B num "Unconfirmed Data Down"
// LoRaWAN 1.0.x; o módulo SMW-SX1276M0 (P2P) confere endereço, contador e MIC, decifra
// e entrega "[EVENT] RECVB <porta>:<hex>". Este programa:
//   - porta 1: confere o CRC-16 do quadro e o envia pela USB, em BINÁRIO (57 bytes),
//     exatamente como a USB do protótipo no comando "bin" — o supervisório (aba Voo,
//     origem "Foguete — USB/serial") lê sem nenhuma mudança;
//   - porta 3: eventos de voo (decolagem, apogeu, pouso), mostrados no modo texto.
// Comandos pela USB: "txt" (legível), "bin" (binário, padrão), "config" (grava endereço,
// chaves e modo P2P no módulo), "at <comando>" (repassa um comando AT, modo texto) e
// "alcance" (ensaio de alcance: uma linha CSV por pacote recebido).
//
// Modo alcance (foguete no comando "alcance": 1 pacote DevKit + 3 LoRa puro de 57 B por ciclo):
// com a depuração do módulo ligada (AT+DBG 1), cada pacote recebido gera uma linha "Rx1 <tipo>
// size N rssi R snr S". Os LoRa puro do TCC (57 B, primeiro byte 0xA5) aparecem como
// "CONFIRMED_DOWN size 57 ... ADDRESS_FAIL": o módulo não entrega o conteúdo, mas mede RSSI/SNR.
// Saída (uma linha por pacote, campos separados por vírgula):
//   P,ms,rssi,snr                                   pacote LoRa puro do TCC (57 B)
//   D,ms,fcnt,rssi,snr,seq,lat_e7,lon_e7,gnss,alt_baro_cm,flags   pacote DevKit com o quadro
//   E,ms,fcnt,rssi,snr,tipo,alt_cm,max_alt_cm       evento de voo (porta 3)
//   F,ms,rssi,snr                                   pacote DevKit com MIC inválido
//   X,ms,fcnt,rssi,snr                              quadro DevKit com CRC-16 inválido
// Placa: "ESP32 Dev Module".

#define BEE_RX  16   // RX2 <- DOUT
#define BEE_TX  17   // TX2 -> DIN
#define BEE_RST 5    // RESET do módulo, ATIVO EM NÍVEL ALTO (transistor inversor)

// Mesmas chaves de teste do firmware do foguete (config.h)
static const char *DEVADDR = "26011BDA";
static const char *NWKSKEY = "2B7E151628AED2A6ABF7158809CF4F3C";
static const char *APPSKEY = "000102030405060708090A0B0C0D0E0F";
static const int MIC_FAIL_RESET = 10;   // falhas seguidas => o foguete zerou o FCnt: reinicia o módulo

HardwareSerial Bee(2);
static bool binMode = true;
static bool alcMode = false;            // ensaio de alcance (CSV); implica binMode = false
static int lastRssi, lastSnr, lastSize;
static uint32_t lastFcnt;
static char line[400];
static int lineLen;
static char usbLine[100];
static int usbLen;
static uint32_t frames, crcErr, events, micFails, moduleResets;
static int micFailRun;

static uint16_t crc16(const uint8_t *p, int n) {
  uint16_t c = 0xFFFF;
  while (n--) { c ^= (uint16_t)(*p++) << 8; for (int k = 0; k < 8; k++) c = (c & 0x8000) ? (c << 1) ^ 0x1021 : c << 1; }
  return c;
}

static int hexval(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

static void text(const char *fmt, ...) {
  if (binMode || alcMode) return;
  char b[200]; va_list ap; va_start(ap, fmt); vsnprintf(b, sizeof b, fmt, ap); va_end(ap);
  Serial.print(b);
}

static void beeCmd(const char *cmd, uint32_t waitMs = 400) {
  Bee.print(cmd); Bee.print("\r");
  uint32_t t0 = millis();
  while (millis() - t0 < waitMs) { while (Bee.available()) { int c = Bee.read(); if (!binMode && !alcMode) Serial.write(c); } }
}

static void resetModule() {
  digitalWrite(BEE_RST, HIGH); delay(5); digitalWrite(BEE_RST, LOW);
  uint32_t t0 = millis();                       // espera o "Boot completed"
  String boot;
  while (millis() - t0 < 3000) { while (Bee.available()) boot += (char)Bee.read(); if (boot.indexOf("Boot completed") >= 0) break; }
  delay(200);
  // a depuração (volátil) atrasava a leitura de pacotes colados; no modo alcance ela é necessária
  // (dá o RSSI/SNR de cada pacote) e o foguete espaça os pacotes de 250 ms
  beeCmd(alcMode ? "AT+DBG 1" : "AT+DBG 0");
  moduleResets++;
  micFailRun = 0;
}

static void handleRecv(int port, const char *hex) {
  int n = strlen(hex) / 2;
  uint8_t b[128];
  if (n > (int)sizeof b) return;
  for (int i = 0; i < n; i++) {
    int h = hexval(hex[2 * i]), l = hexval(hex[2 * i + 1]);
    if (h < 0 || l < 0) return;
    b[i] = (uint8_t)(h << 4 | l);
  }
  micFailRun = 0;
  if (port == 1 && n == 57) {
    if (b[0] != 0xA5 || crc16(b, 55) != (uint16_t)(b[55] | b[56] << 8)) {
      crcErr++; text("quadro com CRC-16 invalido\r\n");
      if (alcMode) Serial.printf("X,%lu,%lu,%d,%d\n", (unsigned long)millis(), (unsigned long)lastFcnt, lastRssi, lastSnr);
      return;
    }
    frames++;
    if (alcMode) {
      uint32_t sq = b[1] | b[2] << 8 | b[3] << 16 | (uint32_t)b[4] << 24;
      int32_t ab = (int32_t)(b[33] | b[34] << 8 | b[35] << 16 | (uint32_t)b[36] << 24);
      int32_t la = (int32_t)(b[37] | b[38] << 8 | b[39] << 16 | (uint32_t)b[40] << 24);
      int32_t lo = (int32_t)(b[41] | b[42] << 8 | b[43] << 16 | (uint32_t)b[44] << 24);
      Serial.printf("D,%lu,%lu,%d,%d,%lu,%ld,%ld,%u,%ld,%u\n", (unsigned long)millis(), (unsigned long)lastFcnt, lastRssi, lastSnr,
                    (unsigned long)sq, (long)la, (long)lo, b[49], (long)ab, b[54]);
      return;
    }
    if (binMode) { Serial.write(b, 57); return; }
    uint32_t seq = b[1] | b[2] << 8 | b[3] << 16 | (uint32_t)b[4] << 24;
    uint32_t tms = b[5] | b[6] << 8 | b[7] << 16 | (uint32_t)b[8] << 24;
    uint32_t pc = b[27] | b[28] << 8 | b[29] << 16 | (uint32_t)b[30] << 24;
    int16_t tc = (int16_t)(b[31] | b[32] << 8);
    int32_t alt = (int32_t)(b[33] | b[34] << 8 | b[35] << 16 | (uint32_t)b[36] << 24);
    static const char *st[] = { "SOLO", "SUBIDA", "DESCIDA", "POUSADO" };
    text("quadro seq=%lu t=%.2fs %s P=%.2fhPa T=%.2fC h=%.2fm flags=0x%02X\r\n", (unsigned long)seq, tms / 1000.0,
         st[b[54] & 3], pc / 10000.0, tc / 100.0, alt / 100.0, b[54]);
  } else if (port == 3 && n >= 18) {
    events++;
    static const char *ev[] = { "VOLTOU AO SOLO", "DECOLAGEM", "APOGEU", "POUSO" };
    int32_t alt = (int32_t)(b[9] | b[10] << 8 | b[11] << 16 | (uint32_t)b[12] << 24);
    int32_t mx = (int32_t)(b[13] | b[14] << 8 | b[15] << 16 | (uint32_t)b[16] << 24);
    if (alcMode) { Serial.printf("E,%lu,%lu,%d,%d,%u,%ld,%ld\n", (unsigned long)millis(), (unsigned long)lastFcnt, lastRssi, lastSnr, b[0], (long)alt, (long)mx); return; }
    uint32_t tms = b[5] | b[6] << 8 | b[7] << 16 | (uint32_t)b[8] << 24;
    text(">>> EVENTO %s em t=%.2fs: altitude %.2f m, maxima %.2f m\r\n", ev[b[0] & 3], tms / 1000.0, alt / 100.0, mx / 100.0);
  }
}

static void handleBeeLine(const char *l) {
  const char *rx = strstr(l, "Rx1 ");           // só com AT+DBG 1: um por pacote recebido
  if (rx) {
    const char *p;
    lastSize = (p = strstr(rx, "size ")) ? atoi(p + 5) : -1;
    lastRssi = (p = strstr(rx, "rssi ")) ? atoi(p + 5) : 0;
    lastSnr  = (p = strstr(rx, "snr "))  ? atoi(p + 4) : 0;
    if (alcMode && lastSize == 57) Serial.printf("P,%lu,%d,%d\n", (unsigned long)millis(), lastRssi, lastSnr);
  }
  const char *cn = strstr(l, " Cnt ");
  if (cn) lastFcnt = strtoul(cn + 5, 0, 10);
  const char *r = strstr(l, "RECVB ");
  if (r) {
    int port = atoi(r + 6);
    const char *colon = strchr(r, ':');
    if (colon) handleRecv(port, colon + 1);
    return;
  }
  if (strstr(l, "MIC_FAIL")) {
    micFails++;
    if (alcMode) Serial.printf("F,%lu,%d,%d\n", (unsigned long)millis(), lastRssi, lastSnr);
    if (++micFailRun >= MIC_FAIL_RESET) {
      text("%d MIC_FAIL seguidos: o foguete provavelmente zerou o contador; reiniciando o modulo\r\n", micFailRun);
      resetModule();
    }
  }
}

static void handleUsbLine(char *l) {
  if (!strcmp(l, "bin")) { if (alcMode) { alcMode = false; beeCmd("AT+DBG 0"); } binMode = true; return; }
  if (!strcmp(l, "alcance")) {
    binMode = false; alcMode = true;
    beeCmd("AT+DBG 1");
    Serial.printf("# alcance: P,ms,rssi,snr | D,ms,fcnt,rssi,snr,seq,lat_e7,lon_e7,gnss,alt_baro_cm,flags | E,ms,fcnt,rssi,snr,tipo,alt_cm,max_cm | F,ms,rssi,snr | X,ms,fcnt,rssi,snr\n");
    return;
  }
  if (!strcmp(l, "txt")) {
    if (alcMode) { alcMode = false; beeCmd("AT+DBG 0"); }
    binMode = false;
    text("receptor DevKit (modo texto): %lu quadros, %lu eventos, %lu CRC invalidos, %lu MIC_FAIL, %lu reinicios do modulo\r\n",
         (unsigned long)frames, (unsigned long)events, (unsigned long)crcErr, (unsigned long)micFails, (unsigned long)moduleResets);
    return;
  }
  if (!strcmp(l, "config")) {
    // O módulo pode voltar "de fábrica" (visto em 26/11: região KR920, chaves zeradas).
    // Região AU915 (canal P2P 0 = 915,2 MHz) e as chaves só são aceitas fora do modo P2P,
    // por isso passa por ABP (NJM 0) antes de gravar, e só depois volta para P2P (NJM 2).
    beeCmd("AT+DBG 0");
    beeCmd("AT+REGION 1", 3000);
    beeCmd("AT+NJM 0", 3000);
    beeCmd("AT+DBG 0");
    char c[64];
    snprintf(c, sizeof c, "AT+DADDR %s", DEVADDR);   beeCmd(c, 1000);
    snprintf(c, sizeof c, "AT+NWKSKEY %s", NWKSKEY); beeCmd(c, 1000);
    snprintf(c, sizeof c, "AT+APPSKEY %s", APPSKEY); beeCmd(c, 1000);
    beeCmd("AT+ADR 0", 800); beeCmd("AT+DR 5", 800); beeCmd("AT+P2PCH 0", 800); beeCmd("AT+P2PSW 18", 800);
    beeCmd("AT+NJM 2", 3000);                        // reinicia o módulo em P2P
    resetModule();
    return;
  }
  if (!strncmp(l, "at ", 3) && !binMode) { beeCmd(l + 3, 1500); return; }
}

void setup() {
  Serial.begin(115200);
  Bee.begin(115200, SERIAL_8N1, BEE_RX, BEE_TX);
  pinMode(BEE_RST, OUTPUT);
  digitalWrite(BEE_RST, LOW);
  resetModule();
  moduleResets = 0;
}

void loop() {
  while (Bee.available()) {
    char c = (char)Bee.read();
    if (c == '\n' || c == '\r') { if (lineLen) { line[lineLen] = 0; handleBeeLine(line); lineLen = 0; } }
    else if (lineLen < (int)sizeof line - 1) line[lineLen++] = c;
  }
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') { if (usbLen) { usbLine[usbLen] = 0; handleUsbLine(usbLine); usbLen = 0; } }
    else if (usbLen < (int)sizeof usbLine - 1) usbLine[usbLen++] = c;
  }
}
