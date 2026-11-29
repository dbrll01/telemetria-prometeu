// Ponte USB <-> módulo LoRaWAN Bee V2 (SMW-SX1276M0) no RoboCore IoT DevKit v1.0.
// O ESP32 fala com o módulo pela UART2 (GPIO16 = RX, GPIO17 = TX), 115200 8N1,
// como no exemplo Bridge_ESP32 da RoboCore. Tudo que chega pela USB vai para o
// módulo e vice-versa, para configurar e monitorar por comandos AT do PC.
// Placa: "ESP32 Dev Module".

#define LORA_RX  16   // RX2 <- Bee_DOUT
#define LORA_TX  17   // TX2 -> Bee_DIN
#define LORA_RST 5    // D5  -> Bee_RST (esquemático IoT DevKit v1.0, folha 1)

HardwareSerial LoRaSerial(2);

void setup() {
  Serial.begin(115200);
  LoRaSerial.begin(115200, SERIAL_8N1, LORA_RX, LORA_TX);
  delay(100);
  Serial.println();
  Serial.println("[ponte] USB <-> SMW-SX1276M0 (115200), reiniciando o modulo...");
  // Reset ATIVO EM NÍVEL ALTO: a placa tem um transistor inversor entre o
  // GPIO5 e o RESET do módulo (biblioteca RoboCore_SMW_SX1276M0, reset()).
  pinMode(LORA_RST, OUTPUT);
  digitalWrite(LORA_RST, HIGH);
  delay(5);
  digitalWrite(LORA_RST, LOW);          // módulo rodando; a mensagem de boot aparece em seguida
}

void loop() {
  while (Serial.available())     LoRaSerial.write(Serial.read());
  while (LoRaSerial.available()) Serial.write(LoRaSerial.read());
}
