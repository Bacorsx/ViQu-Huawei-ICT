// Semáforo del gateway por USB (rama ViQu-Huawei, kit de bajo costo).
// El gateway corre en un notebook sin GPIO: con VIQU_SEMAFORO=serial:COMx (gateway/semaforo_local.py) envía una línea por
// cada cambio de estado — VERDE, AMARILLO, ROJO, ROJO_SC o GRIS — y esta placa (cualquier ESP32 DevKit o una Heltec de
// sobra; con Arduino IDE) enciende los LED. ROJO_SC (rojo sin confirmar) parpadea en rojo; GRIS apaga todo.
// LED de 5 mm con resistencia de 220 Ω a GND. Cambiar los pines si la placa usa otros.

const int PIN_VERDE = 25, PIN_AMARILLO = 26, PIN_ROJO = 27;
String linea, estado = "GRIS";
unsigned long t0 = 0;

void luces(bool v, bool a, bool r) {
  digitalWrite(PIN_VERDE, v); digitalWrite(PIN_AMARILLO, a); digitalWrite(PIN_ROJO, r);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_VERDE, OUTPUT); pinMode(PIN_AMARILLO, OUTPUT); pinMode(PIN_ROJO, OUTPUT);
  luces(true, true, true); delay(400); luces(false, false, false);      // prueba de los tres LED al encender
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') { linea.trim(); if (linea.length()) estado = linea; linea = ""; }
    else if (linea.length() < 16) linea += c;
  }
  bool parpadeo = (millis() - t0) % 600 < 300;
  if (estado == "VERDE") luces(true, false, false);
  else if (estado == "AMARILLO") luces(false, true, false);
  else if (estado == "ROJO") luces(false, false, true);
  else if (estado == "ROJO_SC") luces(false, false, parpadeo);
  else luces(false, false, false);                                       // GRIS: sin dato confiable
}
