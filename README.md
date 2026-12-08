# Validasi Model PDB (ODE) Rangkaian RL Menggunakan Arduino Nano

Repositori ini berisi skematik rangkaian, *firmware* akuisisi data, skrip validasi persamaan diferensial biasa (PDB / ODE) orde satu, serta panduan keselamatan dan alur kerja tim untuk mata kuliah **Persamaan Diferensial**.

---

## 1. Model Matematis (PDB Orde Satu)

Persamaan diferensial arus $i(t)$ pada rangkaian seri RL dengan eksitasi undak (*step input*) $V_{\text{step}}$ pada $t \ge 0$ dan kondisi awal $i(0) = 0\text{ A}$:

$$L \frac{di}{dt} + R_{\text{total}}\,i(t) = V_{\text{step}}$$

dengan resistansi total seri:

$$R_{\text{total}} = R_{\text{ext}} + R_{\text{winding}} + R_{\text{pin}}$$

Solusi analitik arus dan tegangan terukur pada resistor sensor $R_{\text{ext}}$ adalah:

$$i(t) = \frac{V_{\text{step}}}{R_{\text{total}}}\left(1 - e^{-\frac{R_{\text{total}}}{L}t}\right), \qquad V_R(t) = i(t)\,R_{\text{ext}} = V_{\text{step}}\left(\frac{R_{\text{ext}}}{R_{\text{total}}}\right)\left(1 - e^{-\frac{R_{\text{total}}}{L}t}\right)$$

dengan konstanta waktu $\tau = \dfrac{L}{R_{\text{total}}}$.

---

## 2. Arsitektur Sistem & Skematik Rangkaian

### Diagram Aliran Sinyal & Akuisisi Data

```mermaid
flowchart LR
    subgraph Nano["Arduino Nano (ATmega328P @ 16 MHz)"]
        D2["Pin D2 (Step Output 0V -> 5V)"]
        A0["Pin A0 (ADC Prescaler 16 / ~15 us)"]
    end

    subgraph Breadboard["Rangkaian Seri RL & Proteksi"]
        L1["Induktor L1 (100 mH - 1 H)"]
        NX(("NODE_X"))
        Rext["R2 / R_ext (330 Ohm)"]
        D1["Dioda Flyback D1 (1N4007 / 1N4148)"]
        Rprot["R1 / R_prot (1 kOhm)"]
        GND["GND"]
    end

    PC["Python Analysis (validate_ode.py)"]

    D2 --> L1 --> NX
    NX --> Rext --> GND
    GND -.->|Anoda -> Katoda| D1 -.-> NX
    NX --> Rprot --> A0
    Nano -->|USB Serial 115200 baud CSV| PC
```

### Skematik EasyEDA

![Skematik Rangkaian RL](assets/rl_step_validation.png)

---

## 3. Daftar Komponen ("Ingredients")

* **Mikrokontroler:** Arduino Nano (ATmega328P @ 16 MHz) + kabel data Mini-B USB
* **Breadboard:** *Solderless breadboard* standar & kabel jumper
* **Induktor ($L_1$):** $100\text{ mH} - 1\text{ H}$ (ukur hambatan dalam lilitan $R_{\text{winding}}$ dengan multimeter)
* **Resistor Sensor ($R_2$ / $R_{\text{ext}}$):** $270\ \Omega - 470\ \Omega$ ($1/4\text{ W}$, rekomendasi $330\ \Omega$) — **wajib $\ge 250\ \Omega$** agar arus pin `D2` tetap aman ($< 20\text{ mA}$)
* **Resistor Proteksi ADC ($R_1$ / $R_{\text{prot}}$):** $1\text{ k}\Omega$ ($1/4\text{ W}$) di jalur ke `A0` untuk membatasi arus gangguan
* **Dioda Flyback ($D_1$):** `1N4007` atau `1N4148` untuk meredam lonjakan tegangan balik negatif (*inductive kickback*) saat `D2` turun ke `LOW`
* **Multimeter Digital (DMM):** Untuk mengukur nilai aktual $R_{\text{ext}}$, $R_{\text{winding}}$, dan tegangan rail `5V` saat terhubung USB (`ADC_VREF`)

---

## 4. Aturan Keselamatan Wajib (Laptop & Arduino Nano)

1. **Cabut kabel USB** dari laptop setiap kali memindahkan kabel atau komponen di breadboard untuk mencegah korsleting `5V` ke `GND`.
2. **Perhatikan polaritas dioda ($D_1$):** Sisi bergaris (**katoda**) menghadap ke titik pertemuan induktor dan $R_2$ (`NODE_X`); sisi polos (**anoda**) terhubung ke `GND`.
3. **Jangan hubungkan catu daya eksternal** ke pin `VIN` atau `5V` bersamaan dengan kabel USB ke laptop.
4. **Gunakan daya baterai laptop** (cabut *charger* AC) saat pengambilan data bila memungkinkan untuk menghindari *ground loop*.

---

## 5. Standard Operating Procedure (SOP) Pengujian

1. **Kalibrasi Statis (Multimeter):** Ukur dan catat nilai aktual $R_{\text{ext}}$, $R_{\text{winding}}$, serta tegangan pin `5V` ke `GND` (`ADC_VREF`) saat Nano terhubung ke laptop.
2. **Upload Firmware:** Buka `firmware/rl_step_capture.ino` di Arduino IDE, sesuaikan `ADC_VREF`, pilih board **Arduino Nano**, lalu *Upload*.
3. **Rekam Data CSV:** Buka **Serial Monitor** di `115200` baud, tekan tombol **RESET** pada Nano untuk memicu satu siklus pengukuran ($i(0) = 0\text{ A}$), lalu simpan output `time_us,voltage_V` ke `data/rl_step.csv`.
4. **Jalankan Validasi ODE:** Sesuaikan parameter terukur di `analysis/validate_ode.py` lalu jalankan:
   ```bash
   python3 analysis/validate_ode.py
   ```
   Skrip akan mencetak $\tau_{\text{analitik}}$, $\tau_{\text{fit}}$, **RMSE**, dan **$R^2$**, serta menyimpan grafik perbandingan ke `analysis/rl_ode_validation.png`.

---

## 6. Hasil Validasi Eksperimental

![Grafik Validasi PDB Rangkaian RL](analysis/rl_ode_validation.png)

*(Jalankan `python3 analysis/validate_ode.py` setelah mengisi `data/rl_step.csv` untuk memperbarui grafik di atas.)*

---

## 7. Struktur Repositori

```text
Validasi-Rangkaian-RL-Persamaan-Diferensial-/
├── .gitignore
├── README.md
├── assets/
│   └── rl_step_validation.png     # Gambar skematik dari EasyEDA
├── hardware/
│   └── rl_step_validation.json    # File skematik EasyEDA
├── firmware/
│   └── rl_step_capture.ino        # Kode step generator & ADC logger Arduino Nano
├── analysis/
│   ├── validate_ode.py            # Skrip pencocokan kurva & kalkulasi galat
│   └── rl_ode_validation.png      # Output grafik validasi PDB vs data terukur
├── data/
│   └── rl_step.csv                # Dataset mentah hasil Serial Monitor
└── report/
    └── main.tex                   # Laporan IEEE Overleaf
```
