import io
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit
import serial
from serial.tools import list_ports
import streamlit as st

st.set_page_config(page_title="Validasi PDB Rangkaian RL", layout="wide")
st.title("Validasi Model PDB Orde Satu: Rangkaian Seri RL")

CSV_DEFAULT = Path("data/rl_step.csv")
PLOT_OUT = Path("analysis/rl_ode_validation.png")

st.sidebar.header("1. Kalibrasi Multimeter")
v_step = st.sidebar.number_input("V_step / ADC_VREF (V)", value=4.80, step=0.01, format="%.3f")
r_ext = st.sidebar.number_input("R_ext / R2 Sensor (Ohm)", value=330.0, step=1.0, format="%.2f")
r_winding = st.sidebar.number_input("R_winding Induktor (Ohm)", value=15.0, step=0.5, format="%.2f")
r_pin = st.sidebar.number_input("R_pin GPIO Nano (Ohm)", value=25.0, step=1.0, format="%.2f")
l_nominal_mh = st.sidebar.number_input("Induktansi Nominal L1 (mH)", value=100.0, step=5.0, format="%.2f")

r_total = r_ext + r_winding + r_pin
l_nominal_h = l_nominal_mh * 1e-3

st.sidebar.markdown(f"**R_total:** `{r_total:.2f} Ohm`")
st.sidebar.divider()
st.sidebar.header("2. Koneksi Arduino Nano")

ports = [p.device for p in list_ports.comports()]
selected_port = st.sidebar.selectbox("Port Serial", ports if ports else ["/dev/ttyUSB0", "/dev/ttyACM0"])
baud_rate = st.sidebar.selectbox("Baud Rate", [115200, 9600], index=0)


def capture_from_arduino(port: str, baud: int) -> pd.DataFrame:
    # Memicu reset hardware lewat DTR dan membaca 1 siklus CSV dari Arduino Nano
    with serial.Serial(port, baud, timeout=2.5) as ser:
        ser.setDTR(False)
        time.sleep(0.1)
        ser.reset_input_buffer()
        ser.setDTR(True)

        lines = []
        started = False
        deadline = time.time() + 4.0
        while time.time() < deadline:
            raw = ser.readline().decode("utf-8", errors="ignore").strip()
            if not raw:
                if started and len(lines) > 10:
                    break
                continue
            if raw.startswith("time_us,voltage_V"):
                started = True
                lines = [raw]
                continue
            if started:
                lines.append(raw)
                if len(lines) >= 251:
                    break

    if len(lines) < 5:
        raise RuntimeError("Data tidak diterima dari Nano. Pastikan firmware sudah ter-upload dan port benar.")

    df = pd.read_csv(io.StringIO("\n".join(lines)))
    df["time_us"] = pd.to_numeric(df["time_us"], errors="coerce")
    df["voltage_V"] = pd.to_numeric(df["voltage_V"], errors="coerce")
    return df.dropna().sort_values("time_us")


col_btn1, col_btn2 = st.columns([1, 2])
with col_btn1:
    if st.button("Rekam dari Arduino Nano", type="primary", use_container_width=True):
        try:
            with st.spinner("Mereset Nano & merekam respons undak..."):
                df_new = capture_from_arduino(selected_port, baud_rate)
            CSV_DEFAULT.parent.mkdir(parents=True, exist_ok=True)
            df_new.to_csv(CSV_DEFAULT, index=False)
            st.success(f"Terekam {len(df_new)} sampel ke `{CSV_DEFAULT}`")
        except Exception as exc:
            st.error(f"Gagal membaca serial: {exc}")

with col_btn2:
    uploaded_csv = st.file_uploader("Atau unggah file CSV manual", type=["csv"], label_visibility="collapsed")

df_data = None
if uploaded_csv is not None:
    df_data = pd.read_csv(uploaded_csv)
elif CSV_DEFAULT.exists():
    df_data = pd.read_csv(CSV_DEFAULT)

if df_data is None or df_data.empty:
    st.info("Hubungkan Arduino Nano lalu klik **Rekam dari Arduino Nano**, atau unggah file CSV untuk mulai validasi.")
    st.stop()

df_data["time_us"] = pd.to_numeric(df_data["time_us"], errors="coerce")
df_data["voltage_V"] = pd.to_numeric(df_data["voltage_V"], errors="coerce")
df_data = df_data.dropna().sort_values("time_us")

t_sec = df_data["time_us"].to_numpy(dtype=float) * 1e-6
v_meas = df_data["voltage_V"].to_numpy(dtype=float)


def analytical_vr(t: np.ndarray, inductance_h: float) -> np.ndarray:
    tau = inductance_h / r_total
    return v_step * (r_ext / r_total) * (1.0 - np.exp(-t / tau))


def metrics(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, float]:
    res = y_true - y_pred
    rmse = float(np.sqrt(np.mean(res ** 2)))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = 1.0 - (float(np.sum(res ** 2)) / ss_tot) if ss_tot > 0 else 1.0
    return rmse, r2


v_ana = analytical_vr(t_sec, l_nominal_h)
rmse_nom, r2_nom = metrics(v_meas, v_ana)
tau_nom_ms = (l_nominal_h / r_total) * 1e3

popt, _ = curve_fit(analytical_vr, t_sec, v_meas, p0=[l_nominal_h], bounds=(1e-6, 10.0), maxfev=10000)
l_fit_h = float(popt[0])
v_fit = analytical_vr(t_sec, l_fit_h)
rmse_fit, r2_fit = metrics(v_meas, v_fit)
tau_fit_ms = (l_fit_h / r_total) * 1e3

m1, m2, m3, m4 = st.columns(4)
m1.metric("Tau Analitik", f"{tau_nom_ms:.3f} ms", f"L = {l_nominal_mh:.1f} mH")
m2.metric("Tau Hasil Fit", f"{tau_fit_ms:.3f} ms", f"L = {l_fit_h * 1e3:.2f} mH")
m3.metric("RMSE (vs Analitik)", f"{rmse_nom:.4f} V")
m4.metric("Koefisien R^2 (Fit)", f"{r2_fit:.4f}")

fig, ax = plt.subplots(figsize=(9, 4.5))
t_ms = t_sec * 1e3
ax.scatter(t_ms, v_meas, s=16, alpha=0.8, label="Data Terukur Arduino ($V_R$)")
ax.plot(t_ms, v_ana, "--", linewidth=2, label=f"Solusi Analitik ($\\tau$ = {tau_nom_ms:.3f} ms)")
ax.plot(t_ms, v_fit, "-", linewidth=2, label=f"Fit Eksperimental ($\\tau$ = {tau_fit_ms:.3f} ms, $R^2$ = {r2_fit:.4f})")
ax.set_title("Validasi Respons Undak Rangkaian RL")
ax.set_xlabel("Waktu (ms)")
ax.set_ylabel("Tegangan Resistor $V_R(t)$ (V)")
ax.grid(True, linestyle=":", alpha=0.6)
ax.legend()
fig.tight_layout()

PLOT_OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(PLOT_OUT, dpi=300)
st.pyplot(fig)
plt.close(fig)

with st.expander("Lihat Tabel Data Mentah (CSV)"):
    st.dataframe(df_data, use_container_width=True)
