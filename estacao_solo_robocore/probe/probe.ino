// Diagnóstico do módulo LoRaWAN Bee V2 no IoT DevKit: tenta várias velocidades e
// as duas ordens de pinos, dá um pulso de reset (GPIO5) e mostra qualquer byte
// que o módulo enviar (boot) e a resposta a "AT".
HardwareSerial M(2);
const long bauds[] = { 115200, 9600, 57600, 38400, 19200 };
const int  pins[][2] = { { 16, 17 }, { 17, 16 } };   // { RX, TX }

void dump(uint32_t ms) {
  uint32_t t0 = millis(); int n = 0;
  while (millis() - t0 < ms) {
    while (M.available()) { int c = M.read(); n++;
      if (c >= 32 && c < 127) Serial.write(c); else Serial.printf("<%02X>", c); }
  }
  Serial.printf("  [%d bytes]\n", n);
}

void setup() {
  Serial.begin(115200);
  delay(300);
  pinMode(5, OUTPUT);
  Serial.printf("\nGPIO5 (reset) lido antes de mexer: configurado como saida\n");
  for (auto &pp : pins) for (long b : bauds) {
    M.end();
    M.begin(b, SERIAL_8N1, pp[0], pp[1]);
    Serial.printf("== RX=%d TX=%d baud=%ld | boot:", pp[0], pp[1], b);
    digitalWrite(5, LOW); delay(50); digitalWrite(5, HIGH);
    dump(1500);
    Serial.print("   AT ->");
    M.print("AT\r\n");
    dump(800);
  }
  Serial.println("== fim");
}

void loop() {}
