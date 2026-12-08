# First-Order ODE Validation on ESP-32S (RC & RL Step Response)

Experimental validation of first-order Ordinary Differential Equations (ODEs) using an **ESP-32S** microcontroller (`GPIO 25` step excitation output and `GPIO 34` ADC sense input). Following initial RL step-response tests, the hardware setup was configured as a series **RC network** ($R = 330\ \Omega$, $C = 10\ \mu\text{F}$) to capture transient charging dynamics, fit the exponential step response, and extract effective capacitance.

---

## Repository Structure

```text
rl-ode-validation/
├── analysis/
│   ├── app.py                  # Interactive Streamlit visualization & ODE fit dashboard
│   └── validate_ode.py         # CLI nonlinear least-squares ODE parameter estimator (RC & RL)
├── assets/
│   ├── 2026-12-08T21-04_chart.png  # Measured RC step response vs. fitted curve
│   └── 2026-12-08T21-05_chart.png  # Residual and diagnostic error profile
├── data/
│   └── rc_capture.csv          # Clean 500-sample RC capture (time_us, voltage_V)
├── docs/
│   └── main.tex                # IEEEtran conference paper source for Overleaf
├── scripts/
│   └── extract_rc_csv.py       # Serial log parser extracting unique samples after --- FULL_CSV ---
├── requirements.txt            # Python package dependencies
└── README.md
```

---

## Hardware & Circuit Configuration (Series RC)

- **Microcontroller:** ESP-32S
  - `STEP_OUT_PIN` (`GPIO 25` / `D25`): Push-pull step excitation (`0 V` to `3.3 V` nominal)
  - `SENSE_ADC_PIN` (`GPIO 34` / `D34`): ADC capacitor node voltage acquisition
  - `GND`: Shared reference rail
- **Passive Components:**
  - Series resistor: $R = 330\ \Omega$
  - Polarized electrolytic capacitor: $C = 10\ \mu\text{F}$ (positive lead at RC node, negative striped lead to `GND`)
  - ADC protection resistor: $R_{\text{prot}} = 1\text{ k}\Omega$ between the RC node and `GPIO 34`
- **Theoretical Time Constant:**
  $$\tau_{\text{nom}} = R \cdot C = 330\ \Omega \times 10\ \mu\text{F} = 3.300\text{ ms}$$

---

## Installation & Python Dependencies

1. **Create and activate a virtual environment:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
2. **Install all required packages from `requirements.txt`:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

---

## Data Capture & Validation Workflow

1. **Record raw serial capture (`115200 baud`) before pressing `EN` on the ESP-32S:**
   ```bash
   stty -F /dev/ttyACM0 115200 raw -echo && cat /dev/ttyACM0 > data/raw_capture.log
   ```
2. **Extract clean CSV (`500` unique samples after `--- FULL_CSV ---`):**
   ```bash
   python3 scripts/extract_rc_csv.py
   ```
3. **Run first-order RC ODE validation:**
   ```bash
   .venv/bin/python analysis/validate_ode.py data/rc_capture.csv --mode rc --r-ext 330 --c-uf 10 --v-step 3.16
   ```
4. **Launch the interactive Streamlit dashboard (optional):**
   ```bash
   .venv/bin/streamlit run analysis/app.py
   ```

---

## IEEE Analysis Summary (`data/rc_capture.csv`)

Nonlinear least-squares regression (`scipy.optimize.curve_fit`) fits the analytical first-order step response $v_C(t) = V_{\text{offset}} + V_{\text{step}}\left(1 - e^{-t/\tau}\right)$ across $N = 500$ samples ($29.935\text{ ms}$ duration):

| Parameter / Metric | Measured / Fitted Value | Notes |
| :--- | :--- | :--- |
| Samples Analyzed ($N$) | `500` | Duration: `0.029935 s` (`29.935 ms`) |
| Total Resistance ($R_{\text{total}}$) | `330.00 Ohm` | `R_ext = 330.00 Ohm`, `R_coil = 0.00 Ohm` |
| Fitted Step & Offset | $V_{\text{step}} = 3.1177\text{ V}$, $V_{\text{offset}} = 0.0534\text{ V}$ | Nonlinear least-squares fit |
| Fitted Time Constant ($\tau_{\text{fit}}$) | `3.011069e-03 s` (`3.011 ms`) | Nominal $\tau_{\text{nom}} = 3.300\text{ ms}$ |
| Fitted Capacitance ($C_{\text{fit}} = \tau_{\text{fit}} / R_{\text{total}}$) | `9.124451e-06 F` (`9.124 uF`) | Nominal $C_{\text{nom}} = 10.000\ \mu\text{F}$ |
| Relative Capacitance Error | **`-8.76%`** | Within standard $\pm 20\%$ electrolytic tolerance |
| Goodness of Fit | **`RMSE = 0.023036 V`**, **`R^2 = 0.998620`** | High agreement with first-order LTI ODE |

### Experimental Plots

- **Step Response & Exponential Fit (`2026-12-08T21-04_chart.png`):**
  ![RC Step Response Fit](assets/2026-12-08T21-04_chart.png)
- **Residual & Diagnostic Profile (`2026-12-08T21-05_chart.png`):**
  ![RC Diagnostic Chart](assets/2026-12-08T21-05_chart.png)

---

## IEEE Overleaf Report

The complete IEEE conference paper (`docs/main.tex`) uses `IEEEtran` and references `2026-12-08T21-04_chart.png` and `2026-12-08T21-05_chart.png`. Upload `docs/main.tex` along with both PNGs into the root of an Overleaf project and compile with **LuaLaTeX** (or **pdfLaTeX**).