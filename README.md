# Validasi Rangkaian RC, RL, dan RLC Menggunakan Persamaan Diferensial (ESP-32S)

Repositori ini berisi firmware akuisisi data, skema perangkat keras, skrip analisis *curve fitting* ODE/PDB, dan dasbor interaktif Streamlit untuk memvalidasi respons transien rangkaian **RC**, **RL**, dan **RLC** menggunakan mikrokontroler **ESP-32S**.

## Struktur Repositori

* `analysis/validate_ode.py` — Solver *curve fitting* (`scipy.optimize.curve_fit` / TRF) untuk mode `RC`, `RL`, `RLC`, serta mode tersembunyi `SECRET` (auto-identifikasi topologi + audit ADC *dead-zone*).
* `analysis/app.py` — Dasbor interaktif Streamlit dengan gerbang *mode key*, tema kondisional (`39` / `MIKU` dan `I-0163` / `SECRET`), opsi *trim* ADC *dead-zone* (`< 0.10 V`), dan *toggle* `Model Nominal`.
* `assets/` — Gambar grafik validasi dan skematik rangkaian.
* `data/` — Dataset CSV hasil tangkapan serial ESP-32S.
* `firmware/` — Kode firmware ESP-32S (eksitasi undak `GPIO 25`, pembacaan ADC `GPIO 34`).
* `hardware/` — Skematik dan dokumentasi rangkaian (`R_ext`, `R_coil`, `R_prot`, dioda *flyback*).
* `scripts/` — Skrip pendukung akuisisi atau pemrosesan data.

## Lingkungan & Cara Menjalankan

Aktifkan lingkungan Python terlebih dahulu:

```bash
source .venv/bin/activate
```

### 1. Menjalankan Analisis ODE via CLI

```bash
python analysis/validate_ode.py --mode RC --trim-deadzone
python analysis/validate_ode.py --mode RL --trim-deadzone
python analysis/validate_ode.py --mode RLC --trim-deadzone
python analysis/validate_ode.py --mode SECRET --trim-deadzone
```

### 2. Menjalankan Dasbor Streamlit

```bash
python -m streamlit run analysis/app.py --server.port 8502
```

Saat aplikasi dibuka, masukkan kunci mode (`RC`, `RL`, `RLC`, atau kunci mode rahasia seperti `SECRET`, `I-0163`, `39`, `MIKU`) pada layar gerbang masuk.

## Grafik Validasi & Residual

### Respons Tegangan (`Step Response`)
![Step Response Chart](assets/2026-12-10T14-04_chart_step.png)

### Residual Error (`Terukur - Fit`)
![Residual Error Chart](assets/2026-12-10T14-04_chart_residual.png)

## Ringkasan Validasi & Metrik

* **Konstanta waktu ($\tau$):** Mengukur laju respons sistem orde-1 ($\tau = RC$ pada RC; $\tau = L / R_{\text{total}}$ pada RL), dengan acuan $1\tau \approx 63.2\%$, $3\tau \approx 95.0\%$, dan $5\tau \approx 99.3\%$ menuju *steady-state*.
* **ADC *Dead-Zone* (`< 0.10 V`):** Pembacaan awal di area non-linear ADC dapat dipangkas saat *fitting* melalui `--trim-deadzone` atau *checkbox* di sidebar tanpa mengubah file CSV asli.
* **Metrik akurasi:** Dievaluasi melalui galat relatif $\tau$, **RMSE** tegangan, dan koefisien determinasi **$R^2$** beserta grafik residual (`Terukur - Fit`).