#include <Bonezegei_DHT11.h>

/*
  Arduino Mega 2560: resistive soil moisture module + DHT11, sent to the dashboard over USB.
  Wiring:
    Soil module:  VCC -> pin 7 (powered only while measuring, so the probe corrodes less)
                  GND -> GND,  AO -> A0   (DO pin unused)
    DHT11:        VCC -> 5V,  GND -> GND,  DATA -> pin 2
                  (bare 4-pin sensor: also put a 10k resistor between DATA and 5V)
  Library (Library Manager): "DHT sensor library" (Adafruit) + "Adafruit Unified Sensor"
  The dashboard sends the letter R; this sketch answers with one line of JSON.
*/
#include <DHT.h>

#define DHT_PIN    2
#define SOIL_PIN   A0
#define SOIL_POWER 7

// Calibrate: print "raw" (it is in the JSON) with the probe in dry air and in a glass of water.
// This kind of module gives a HIGH number when dry and a LOW number when wet.
const int RAW_DRY = 1000;
const int RAW_WET = 350;

DHT dht(DHT_PIN, DHT11);
int lastRaw = 0;

int readSoilPercent() {
  digitalWrite(SOIL_POWER, HIGH);
  delay(300);                                   // let the reading settle
  long sum = 0;
  for (int i = 0; i < 20; i++) { sum += analogRead(SOIL_PIN); delay(10); }
  digitalWrite(SOIL_POWER, LOW);
  lastRaw = sum / 20;
  return constrain(map(lastRaw, RAW_DRY, RAW_WET, 0, 100), 0, 100);
}

void setup() {
  Serial.begin(9600);
  pinMode(SOIL_POWER, OUTPUT);
  digitalWrite(SOIL_POWER, LOW);
  dht.begin();
}

void loop() {
  if (Serial.available() && Serial.read() == 'R') {
    float t = dht.readTemperature(), h = dht.readHumidity();
    if (isnan(t) || isnan(h)) { Serial.println("{\"error\":\"dht\"}"); return; }
    int m = readSoilPercent();
    Serial.print("{\"moisture\":"); Serial.print(m);
    Serial.print(",\"temp\":");     Serial.print(t, 1);
    Serial.print(",\"humidity\":"); Serial.print(h, 0);
    Serial.print(",\"raw\":");      Serial.print(lastRaw);
    Serial.println("}");
  }
}
