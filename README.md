# Validasi Model PDB Orde Satu: Rangkaian Seri RL (ESP-32S)

Eksperimen akuisisi data respons undak (*step response*) rangkaian seri RL orde satu menggunakan mikrokontroler **ESP-32S**, validasi persamaan diferensial biasa (PDB) di Python (`analysis/validate_ode.py`), dan antarmuka interaktif Streamlit (`analysis/app.py`).

## Konfigurasi Perangkat Keras (ESP-32S)

* **Eksitasi Undak (`STEP_OUT_PIN`):** `GPIO 25` (`~3.3 V` logika maksimum) ke ujung induktor `L1`
* **Pembacaan Sensor (`SENSE_ADC_PIN`):** `GPIO 34` (`ADC1_CH6`, 12-bit dengan kalibrasi `analogReadMilliVolts()`) melalui resistor proteksi `R_prot = 1 kOhm` dari `NODE_X`
* **Resistor Beban / Sensor (`R_ext`):** `330 Ohm` ke `GND`
* **Dioda Flyback (`D1`):** `1N4148` atau `1N4007` (anoda ke `GND`, katoda ke `NODE_X`)
* **Induktor (`L1`):** Induktor seri (`100 mH - 1 H` direkomendasikan untuk konstanta waktu transien yang jelas)

> Peringatan: Pin ESP-32S beroperasi pada batas maksimum `3.3 V`. Jangan hubungkan jalur `5 V` / `VIN` ke rangkaian sensor `GPIO 34`.

## Struktur Repositori

* `firmware/rl_step_capture.ino` — Firmware akuisisi respons undak ESP-32S dan ekspor CSV (`time_us,voltage_V`)
* `analysis/validate_ode.py` — Skrip validasi model analitik dan *curve fitting* PDB orde satu
* `analysis/app.py` — Dashboard interaktif Streamlit untuk perekaman serial dan visualisasi hasil
* `hardware/` & `assets/` — Skema EasyEDA dan diagram rangkaian
* `report/main.tex` — Draf laporan format IEEE

## Menjalankan Aplikasi Streamlit
[200~bash
[200~bash
.venv/bin/streamlit run analysis/app.py~
[200~EOF
git add README.md && git commit -m "Update README.md for ESP-32S RL validation setup"~
