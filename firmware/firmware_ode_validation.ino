/**
 * firmware_ode_validation.ino
 * ESP-32S Transient Step Response Capture for RC, RL, and RLC Circuits
 * 
 * Pinout:
 * - GPIO 25: Excitation Step Output (~3.3V)
 * - GPIO 34: ADC Input (analogReadMilliVolts)
 * - GND: Common ground
 */

#include <Arduino.h>

// --- PIN DEFINITIONS ---
const int PIN_STEP_OUT = 25;  // GPIO 25: Step Excitation
const int PIN_ADC_IN   = 34;  // GPIO 34: ADC (analogReadMilliVolts)

// --- SAMPLING PARAMETERS ---
const int MAX_SAMPLES = 500;            // Jumlah titik data per capture
unsigned long times_us[MAX_SAMPLES];    // Array waktu (mikrosekon)
float voltages_V[MAX_SAMPLES];          // Array tegangan (Volt)

// --- CONFIGURATION ---
const unsigned long DELAY_BETWEEN_TESTS_MS = 3000; // Jeda antar pengujian
const unsigned long DISCHARGE_TIME_MS      = 1500; // Waktu pengosongan sebelum step

void setup() {
  Serial.begin(115200);
  while (!Serial) delay(10);

  pinMode(PIN_STEP_OUT, OUTPUT);
  digitalWrite(PIN_STEP_OUT, LOW);

  // Kalibrasi ADC internal ESP32
  analogReadResolution(12); // 12-bit (0-4095)
  analogSetAttenuation(ADC_11db); // Jangkauan ~0V - 3.1V / 3.3V

  Serial.println("\n==================================================");
  Serial.println("ESP-32S RC/RL/RLC ODE VALIDATION FIRMWARE INITIALIZED");
  Serial.println("Kirim karakter 'S' via Serial Monitor untuk memulai capture.");
  Serial.println("==================================================");
}

void executeStepCapture() {
  Serial.println("\n>>> Menyiapkan pengosongan rangkaian (Discharging)...");
  digitalWrite(PIN_STEP_OUT, LOW);
  delay(DISCHARGE_TIME_MS);

  Serial.println(">>> Mulai Capture (Pemberian Step High)...");
  
  // Disable interrupt agar pewaktuan mikro-sekon presisi
  noInterrupts();
  
  unsigned long t_start = micros();
  digitalWrite(PIN_STEP_OUT, HIGH); // Trigger Step Excitation (0 -> 3.3V)

  for (int i = 0; i < MAX_SAMPLES; i++) {
    times_us[i] = micros() - t_start;
    // analogReadMilliVolts() menggunakan kalibrasi pabrik ESP32
    voltages_V[i] = analogReadMilliVolts(PIN_ADC_IN) / 1000.0;
  }
  
  // Turunkan kembali tegangan eksitasi
  digitalWrite(PIN_STEP_OUT, LOW);
  interrupts();

  Serial.println(">>> Capture Selesai. Mengirim data CSV...");
  Serial.println("time_us,voltage_V");
  
  for (int i = 0; i < MAX_SAMPLES; i++) {
    Serial.print(times_us[i]);
    Serial.print(",");
    Serial.println(voltages_V[i], 4);
  }
  Serial.println(">>> Selesai. Kirim 'S' untuk capture ulang.");
}

void loop() {
  if (Serial.available() > 0) {
    char cmd = Serial.read();
    if (cmd == 'S' || cmd == 's') {
      executeStepCapture();
    }
  }
}