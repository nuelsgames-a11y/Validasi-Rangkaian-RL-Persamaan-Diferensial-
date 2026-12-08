"""
Validasi Model PDB (ODE) Orde Satu Rangkaian RL terhadap Data Arduino Nano.

Membaca data hasil pencuplikan respons undak (time_us, voltage_V), menghitung
solusi analitik tegangan pada resistor sensor V_R(t), mencocokkan parameter
eksperimental (L dan konstanta waktu tau), lalu menyimpan grafik validasi.
"""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit

# --- 1. Parameter Rangkaian & Kalibrasi Multimeter ---
CSV_PATH = Path("data/rl_step.csv")
PLOT_OUT_PATH = Path("analysis/rl_ode_validation.png")

V_STEP = 4.80        # Tegangan HIGH pin D2 terukur saat terhubung USB (Volt)
R_EXT = 330.0        # Resistansi resistor sensor terukur (Ohm)
R_WINDING = 15.0     # Resistansi DC lilitan induktor terukur (Ohm)
R_PIN = 25.0         # Estimasi resistansi internal pin GPIO Arduino Nano (~25 Ohm)
L_NOMINAL = 0.100    # Induktansi nominal dalam Henry (contoh: 0.100 H = 100 mH)

R_TOTAL = R_EXT + R_WINDING + R_PIN


# --- 2. Solusi Analitik PDB Orde Satu ---
# Persamaan PDB: L * (di/dt) + R_total * i(t) = V_step, dengan i(0) = 0
# Tegangan terukur pada R_ext: V_R(t) = i(t) * R_ext
def analytical_vr(t_sec: np.ndarray, inductance_h: float) -> np.ndarray:
    """Menghitung V_R(t) analitik untuk input undak pada t >= 0."""
    tau = inductance_h / R_TOTAL
    return V_STEP * (R_EXT / R_TOTAL) * (1.0 - np.exp(-t_sec / tau))


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, float]:
    """Menghitung Root Mean Square Error (RMSE) dan koefisien determinasi R^2."""
    residuals = y_true - y_pred
    rmse = float(np.sqrt(np.mean(residuals ** 2)))
    ss_res = float(np.sum(residuals ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 1.0
    return rmse, r2


def load_capture_csv(csv_path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Memuat kolom time_us dan voltage_V dari file CSV hasil Serial Monitor."""
    if not csv_path.exists():
        raise FileNotFoundError(
            f"File CSV tidak ditemukan di '{csv_path}'. "
            "Simpan output Serial Monitor (time_us,voltage_V) ke lokasi tersebut terlebih dahulu."
        )

    df = pd.read_csv(csv_path)
    required_cols = {"time_us", "voltage_V"}
    if not required_cols.issubset(df.columns):
        raise ValueError(f"Kolom CSV harus memiliki {required_cols}, ditemukan: {list(df.columns)}")

    t_sec = df["time_us"].to_numpy(dtype=float) * 1e-6
    v_meas = df["voltage_V"].to_numpy(dtype=float)
    return t_sec, v_meas


def main() -> None:
    t_sec, v_meas = load_capture_csv(CSV_PATH)

    # Solusi analitik berdasarkan nilai induktansi nominal
    v_analytical = analytical_vr(t_sec, L_NOMINAL)
    rmse_nom, r2_nom = compute_metrics(v_meas, v_analytical)
    tau_nom_ms = (L_NOMINAL / R_TOTAL) * 1e3

    # Pencocokan kurva (curve fit) untuk mendapatkan nilai L & tau efektif dari data
    popt, _ = curve_fit(
        analytical_vr,
        t_sec,
        v_meas,
        p0=[L_NOMINAL],
        bounds=(1e-6, 10.0),
        maxfev=10000,
    )
    l_fitted = float(popt[0])
    v_fitted = analytical_vr(t_sec, l_fitted)
    rmse_fit, r2_fit = compute_metrics(v_meas, v_fitted)
    tau_fit_ms = (l_fitted / R_TOTAL) * 1e3
    tau_err_pct = abs(tau_fit_ms - tau_nom_ms) / tau_nom_ms * 100.0 if tau_nom_ms > 0 else 0.0

    print("=== Ringkasan Validasi Model PDB Rangkaian RL ===")
    print(f"R_total                : {R_TOTAL:.2f} Ohm")
    print(f"Tau Analitik (Nominal) : {tau_nom_ms:.4f} ms (L = {L_NOMINAL * 1e3:.2f} mH)")
    print(f"Tau Hasil Fit (Data)   : {tau_fit_ms:.4f} ms (L = {l_fitted * 1e3:.2f} mH)")
    print(f"Selisih Relatif Tau     : {tau_err_pct:.2f}%")
    print(f"RMSE (vs Analitik)     : {rmse_nom:.5f} V | R^2 = {r2_nom:.5f}")
    print(f"RMSE (vs Kurva Fit)    : {rmse_fit:.5f} V | R^2 = {r2_fit:.5f}")

    # Membuat grafik perbandingan untuk laporan
    PLOT_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    t_ms = t_sec * 1e3

    plt.figure(figsize=(8.5, 4.8))
    plt.scatter(t_ms, v_meas, s=14, alpha=0.75, label="Data Terukur Arduino ($V_R$)")
    plt.plot(
        t_ms,
        v_analytical,
        "--",
        linewidth=2.0,
        label=f"Solusi Analitik ($\\tau$ = {tau_nom_ms:.3f} ms, RMSE = {rmse_nom:.4f} V)",
    )
    plt.plot(
        t_ms,
        v_fitted,
        "-",
        linewidth=1.8,
        label=f"Fit Eksperimental ($\\tau$ = {tau_fit_ms:.3f} ms, $R^2$ = {r2_fit:.4f})",
    )
    plt.title("Validasi Respons Undak Rangkaian RL: Solusi Analitik vs. Pengukuran")
    plt.xlabel("Waktu (ms)")
    plt.ylabel("Tegangan Resistor $V_R(t)$ (V)")
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    plt.savefig(PLOT_OUT_PATH, dpi=300)
    plt.close()
    print(f"Grafik tersimpan di     : {PLOT_OUT_PATH}")


if __name__ == "__main__":
    main()
