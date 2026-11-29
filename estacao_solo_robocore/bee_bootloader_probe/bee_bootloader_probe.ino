// Sondagem NÃO destrutiva do bootloader de fábrica do STM32 dentro do módulo
// LoRaWAN Bee V2 (SMW-SX1276M0) no RoboCore IoT DevKit v1.0.
// Requisito físico: pino 9 do módulo (BOOT1) ligado ao 3V3.
// Protocolo: ST AN3155 (USART, 8E1, sincronismo 0x7F, ACK 0x79 / NACK 0x1F).
// Só usa comandos de LEITURA: Get, Get ID e Read Memory. Nada é apagado ou gravado.

#define BEE_RX  16   // RX2 <- DOUT do módulo
#define BEE_TX  17   // TX2 -> DIN do módulo
#define BEE_RST 5    // reset do módulo, ATIVO EM NÍVEL ALTO (transistor inversor)

HardwareSerial Bee(2);
const uint8_t ACK = 0x79, NACK = 0x1F;

void resetModule() {
  digitalWrite(BEE_RST, HIGH); delay(20);
  digitalWrite(BEE_RST, LOW);  delay(150);
}

int readByte(uint32_t timeoutMs) {
  uint32_t t0 = millis();
  while (millis() - t0 < timeoutMs) if (Bee.available()) return Bee.read();
  return -1;
}

void flushIn() { while (Bee.available()) Bee.read(); }

void dumpPending(const char *label, uint32_t ms) {
  uint32_t t0 = millis(); int n = 0;
  Serial.printf("  %s:", label);
  while (millis() - t0 < ms) {
    if (Bee.available()) { int c = Bee.read(); Serial.printf(" %02X", c); if (++n >= 48) break; }
  }
  Serial.printf("  (%d bytes)\n", n);
}

bool cmd(uint8_t c) {
  flushIn();
  Bee.write(c); Bee.write((uint8_t)(c ^ 0xFF));
  int r = readByte(500);
  Serial.printf("  cmd 0x%02X -> %s\n", c, r == ACK ? "ACK" : r == NACK ? "NACK" : r < 0 ? "sem resposta" : "byte inesperado");
  if (r >= 0 && r != ACK && r != NACK) Serial.printf("     (recebido 0x%02X)\n", r);
  return r == ACK;
}

bool trySync(long baud) {
  Bee.end();
  Bee.begin(baud, SERIAL_8E1, BEE_RX, BEE_TX);
  resetModule();
  dumpPending("bytes espontaneos apos o reset", 300);
  for (int i = 0; i < 3; i++) {
    flushIn();
    Bee.write(0x7F);
    int r = readByte(300);
    Serial.printf("  0x7F @ %ld bps -> ", baud);
    if (r == ACK)  { Serial.println("ACK: bootloader respondeu!"); return true; }
    if (r == NACK) { Serial.println("NACK (bootloader ja sincronizado): ok"); return true; }
    Serial.println(r < 0 ? "sem resposta" : "byte inesperado");
    if (r >= 0) Serial.printf("     (recebido 0x%02X)\n", r);
  }
  return false;
}

void setup() {
  Serial.begin(115200);
  pinMode(BEE_RST, OUTPUT);
  digitalWrite(BEE_RST, LOW);
  delay(500);
  Serial.println("\n=== Sondagem do bootloader do modulo Bee (somente leitura) ===");

  const long bauds[] = { 115200, 57600, 38400, 19200, 9600 };
  bool ok = false;
  for (long b : bauds) { if ((ok = trySync(b))) break; }
  if (!ok) { Serial.println("RESULTADO: bootloader NAO respondeu em nenhuma velocidade."); return; }

  // GET: versão do bootloader e comandos suportados
  if (cmd(0x00)) {
    int n = readByte(300), ver = readByte(300);
    Serial.printf("  bootloader versao %d.%d, %d comandos:", ver >> 4, ver & 15, n);
    for (int i = 0; i < n; i++) Serial.printf(" %02X", readByte(300));
    Serial.printf("  [fim %s]\n", readByte(300) == ACK ? "ACK" : "?");
  }

  // GET ID: identificação do chip
  if (cmd(0x02)) {
    int n = readByte(300), hi = readByte(300), lo = readByte(300);
    readByte(300);
    Serial.printf("  PID = 0x%02X%02X (n=%d)\n", hi, lo, n);
  }

  // READ MEMORY 16 bytes em 0x08000000: NACK aqui = proteção de leitura (RDP) ativa
  if (cmd(0x11)) {
    uint8_t a[4] = { 0x08, 0x00, 0x00, 0x00 };
    for (uint8_t x : a) Bee.write(x);
    Bee.write((uint8_t)(a[0] ^ a[1] ^ a[2] ^ a[3]));
    int r = readByte(500);
    if (r == ACK) {
      Bee.write((uint8_t)15); Bee.write((uint8_t)(15 ^ 0xFF));
      if (readByte(500) == ACK) {
        Serial.print("  flash[0x08000000..+16]:");
        for (int i = 0; i < 16; i++) Serial.printf(" %02X", readByte(300));
        Serial.println("\nRESULTADO: memoria LEGIVEL - da para fazer backup do firmware original.");
      }
    } else {
      Serial.println("RESULTADO: endereco recusado.");
    }
  } else {
    Serial.println("RESULTADO: Read Memory recusado - provavel protecao de leitura (RDP) ativa.");
  }
  // devolve o módulo ao firmware normal na próxima energização (sem o jumper)
}

void loop() {}
