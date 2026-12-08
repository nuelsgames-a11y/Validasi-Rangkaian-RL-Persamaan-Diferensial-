/**
 * Sistem Akuisisi Data Respons Undak (Step Response) Rangkaian RL
 * Platform: ESP-32S (NodeMCU-32S / ESP32-WROOM-32)
 */

#include <Arduino.h>

const uint8_t  STEP_OUT_PIN  = 25;     // Output digital pembangkit eksitasi undak V_step (~3.3V)
const uint8_t  SENSE_ADC_PIN = 34;     // Input analog ADC1_CH6 pengukur V_R(t)
const uint16_t NUM_SAMPLES   = 500;    // 500 sampel (~3 KB SRAM)

uint16_t adcMilliVolts[NUM_SAMPLES];
uint32_t sampleTimestampsUs[NUM_SAMPLES];

void configureESP32ADC() {
  analogReadResolution(12);
  analogSetPinAttenuation(SENSE_ADC_PIN, ADC_11db);
  analogReadMilliVolts(SENSE_ADC_PIN);
}

void dischargeInductor(uint16_t settleTimeMs) {
  digitalWrite(STEP_OUT_PIN, LOW);
  delay(settleTimeMs);
}

void captureStepResponse() {
  uint32_t startTimeUs = micros();
  digitalWrite(STEP_OUT_PIN, HIGH);

  for (uint16_t i = 0; i < NUM_SAMPLES; i++) {
    sampleTimestampsUs[i] = micros() - startTimeUs;
    adcMilliVolts[i]      = analogReadMilliVolts(SENSE_ADC_PIN);
  }

  digitalWrite(STEP_OUT_PIN, LOW);
}

void exportDataAsCSV() {
  Serial.println(F("time_us,voltage_V"));

  for (uint16_t i = 0; i < NUM_SAMPLES; i++) {
    float measuredVoltage = adcMilliVolts[i] / 1000.0f;
    Serial.print(sampleTimestampsUs[i]);
    Serial.print(',');
    Serial.println(measuredVoltage, 4);
  }
}

void setup() {
  Serial.begin(115200);
  delay(300);

  pinMode(STEP_OUT_PIN, OUTPUT);
  configureESP32ADC();

  dischargeInductor(500);
  captureStepResponse();
  exportDataAsCSV();
}

void loop() {
}
