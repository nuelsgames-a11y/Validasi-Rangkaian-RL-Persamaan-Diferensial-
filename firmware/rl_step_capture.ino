/**
 * Sistem Akuisisi Data Respons Undak (Step Response) Rangkaian RL
 * Platform: Arduino Nano (ATmega328P @ 16 MHz)
 *
 * Deskripsi:
 *   Membangkitkan eksitasi undak (step input) 5V pada Pin D2 dan merekam
 *   tegangan transien pada resistor sensor di Pin A0 pada ~65 kHz (~15 us/sampel).
 *   Mengirimkan data CSV berstempel waktu melalui Serial untuk validasi model PDB (ODE).
 */

// --- Konfigurasi Pin Perangkat Keras & Pencuplikan (Sampling) ---
const uint8_t  STEP_OUT_PIN   = 2;      // Output digital pembangkit tegangan undak V_step
const uint8_t  SENSE_ADC_PIN  = A0;     // Input analog pengukur tegangan resistor V_R(t)
const uint16_t NUM_SAMPLES    = 250;    // Total 1.500 byte (aman di dalam SRAM Nano 2 KB)
const float    ADC_VREF       = 5.00f;  // Tegangan referensi rail 5V terukur (kalibrasi dengan multimeter)
const uint16_t ADC_MAX_COUNTS = 1023;   // Resolusi ADC 10-bit

// --- Buffer Akuisisi Data ---
uint16_t adcReadings[NUM_SAMPLES];
uint32_t sampleTimestampsUs[NUM_SAMPLES];

// --- Prototipe Fungsi ---
void configureHighSpeedADC();
void dischargeInductor(uint16_t settleTimeMs);
void captureStepResponse();
void exportDataAsCSV();

void setup() {
  Serial.begin(115200);
  while (!Serial) {
    ; // Tunggu hingga port serial siap digunakan
  }

  pinMode(STEP_OUT_PIN, OUTPUT);
  configureHighSpeedADC();

  // Pastikan arus awal nol: i(0) = 0 A
  dischargeInductor(500);

  // Jalankan eksitasi undak dan pencuplikan kecepatan tinggi
  captureStepResponse();

  // Kirim dataset berformat CSV ke komputer host
  exportDataAsCSV();
}

void loop() {
  // Akuisisi tunggal (single-shot) selesai. Tekan RESET untuk pengambilan data ulang.
}

/**
 * Mengatur prescaler clock ADC ATmega328P menjadi 16 (16 MHz / 16 = 1 MHz).
 * Mempercepat waktu konversi analogRead() dari ~112 us menjadi ~15 us.
 */
void configureHighSpeedADC() {
  ADCSRA = (ADCSRA & 0b11111000) | 0x04;
  analogRead(SENSE_ADC_PIN); // Pembacaan awal (dummy read) untuk menstabilkan multiplexer ADC
}

/**
 * Menahan pin eksitasi pada kondisi LOW agar energi magnetik yang tersimpan
 * pada induktor habis sepenuhnya sebelum t = 0.
 */
void dischargeInductor(uint16_t settleTimeMs) {
  digitalWrite(STEP_OUT_PIN, LOW);
  delay(settleTimeMs);
}

/**
 * Memberikan tegangan undak naik pada t = 0 dan merekam NUM_SAMPLES pasangan
 * waktu-tegangan secara berurutan ke SRAM tanpa hambatan komunikasi Serial.
 */
void captureStepResponse() {
  uint32_t startTimeUs = micros();
  digitalWrite(STEP_OUT_PIN, HIGH);  // Input undak u(t) = 1 pada t = 0

  for (uint16_t i = 0; i < NUM_SAMPLES; i++) {
    sampleTimestampsUs[i] = micros() - startTimeUs;
    adcReadings[i]        = analogRead(SENSE_ADC_PIN);
  }

  digitalWrite(STEP_OUT_PIN, LOW);   // Matikan daya rangkaian setelah perekaman selesai
}

/**
 * Mengonversi nilai mentah ADC 10-bit menjadi Volt dan mencetak tabel CSV yang rapi.
 */
void exportDataAsCSV() {
  Serial.println(F("time_us,voltage_V"));

  for (uint16_t i = 0; i < NUM_SAMPLES; i++) {
    float measuredVoltage = (adcReadings[i] * ADC_VREF) / ADC_MAX_COUNTS;
    Serial.print(sampleTimestampsUs[i]);
    Serial.print(',');
    Serial.println(measuredVoltage, 4);
  }
}