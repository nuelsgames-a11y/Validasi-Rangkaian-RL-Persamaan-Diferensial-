from pathlib import Path
import os
import subprocess

lines = [
"# Validasi Model PDB Orde Satu: Rangkaian Seri RL (ESP-32S)",
"",
"Eksperimen akuisisi data respons undak (*step response*) rangkaian seri RL orde satu menggunakan mikrokontroler **ESP-32S**, validasi persamaan diferensial biasa (PDB) di Python (`analysis/validate_ode.py`), dan antarmuka interaktif Streamlit (`analysis/app.py`).",
"",
"## Skema Rangkaian (EasyEDA)",
"",
"![Skema Rangkaian Seri RL ESP-32S](assets/Schematic_RL-circuit_2026-12-08.png)",
"",
"## Alur Kerja Sistem & Arsitektur Proyek",
"",
"```mermaid",
"flowchart TD",
'    A["ESP-32S GPIO 25<br/>Step Excitation (~3.3 V)"] --> B["Series RL Branch<br/>Inductor L1 + R_ext (330 Ohm)"]',
'    B --> C["Flyback Clamp D1<br/>1N4148 / 1N4007 to GND"]',
'    B --> D["Protection R_prot (1 kOhm)<br/>to ESP-32S GPIO 34 (ADC1)"]',
'    D --> E["firmware/rl_step_capture.ino<br/>analogReadMilliVolts() + micros()"]',
'    E --> F["Serial CSV Stream (115200 baud)<br/>time_us,voltage_V"]',
'    F --> G["analysis/validate_ode.py<br/>First-Order ODE & Curve Fitting"]',
'    G --> H["analysis/app.py<br/>Streamlit Dashboard & Residuals"]',
'    G --> I["report/main.tex<br/>IEEE Validation Report"]',
"```",
"",
"## Konfigurasi Perangkat Keras (ESP-32S)",
"",
"- **Eksitasi Undak (`STEP_OUT_PIN`):** `GPIO 25` (`~3.3 V` logika maksimum) ke ujung induktor `L1`",
"- **Pembacaan Sensor (`SENSE_ADC_PIN`):** `GPIO 34` (`ADC1_CH6`, 12-bit dengan kalibrasi `analogReadMilliVolts()`) melalui resistor proteksi `R_prot = 1 kOhm` dari `NODE_X`",
"- **Resistor Beban / Sensor (`R_ext`):** `330 Ohm` ke `GND`",
"- **Dioda Flyback (`D1`):** `1N4148` atau `1N4007` (anoda ke `GND`, katoda ke `NODE_X`)",
"- **Induktor (`L1`):** Induktor seri (`100 mH - 1 H` direkomendasikan untuk konstanta waktu transien yang jelas)",
"",
"> Peringatan: Pin ESP-32S beroperasi pada batas maksimum `3.3 V`. Jangan hubungkan jalur `5 V` / `VIN` ke rangkaian sensor `GPIO 34`.",
"",
"## Struktur Repositori",
"",
"- `firmware/rl_step_capture.ino` — Firmware akuisisi respons undak ESP-32S dan ekspor CSV (`time_us,voltage_V`)",
"- `analysis/validate_ode.py` — Skrip validasi model analitik dan *curve fitting* PDB orde satu",
"- `analysis/app.py` — Dashboard interaktif Streamlit untuk perekaman serial dan visualisasi hasil",
"- `hardware/SCH_RL-circuit_2026-12-08.json` — File skema sumber EasyEDA",
"- `assets/Schematic_RL-circuit_2026-12-08.png` — Gambar skema rangkaian",
"- `report/main.tex` — Draf laporan format IEEE",
"",
"## Menjalankan Aplikasi Streamlit",
"",
"```bash",
"python3 -m venv .venv",
".venv/bin/pip install --upgrade pip numpy pandas scipy streamlit",
".venv/bin/streamlit run analysis/app.py",
"```",
"",
]

Path("README.md").write_text("\n".join(lines), encoding="utf-8")

env = dict(os.environ, GIT_SSH_COMMAND="ssh -4")
subprocess.run(["git", "add", "README.md", "scripts/update_readme.py"], check=True)
subprocess.run(
["git", "commit", "-m", "Add schematic image and system flow diagram to README.md"],
check=True,
)
subprocess.run(["git", "push", "-u", "origin", "main"], env=env, check=True)
