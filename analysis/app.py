from __future__ import annotations

import io
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from analysis.validate_ode import (  # noqa: E402
    load_capture_csv,
    rl_step_voltage_model,
    validate_rl_ode,
)

st.set_page_config(
    page_title="Validasi PDB Rangkaian Seri RL (ESP-32S)",
    layout="wide",
)

st.title("Validasi Model PDB Orde Satu: Rangkaian Seri RL (ESP-32S)")
st.caption(
    "Eksitasi undak GPIO 25 (~3.3 V) | Pembacaan ADC GPIO 34 (analogReadMilliVolts) | "
    "R_ext = 330 Ohm | R_prot = 1 kOhm | Dioda Flyback 1N4148/1N4007"
)

st.sidebar.header("Parameter Rangkaian & ODE")
r_ext_ohm = st.sidebar.number_input("R_ext / R_load (Ohm)", min_value=1.0, value=330.0, step=10.0)
r_coil_ohm = st.sidebar.number_input("R_coil / DCR Induktor (Ohm)", min_value=0.0, value=15.0, step=1.0)
l_unit = st.sidebar.selectbox("Satuan Induktansi Nominal (L)", options=["mH", "uH", "H"], index=0)
l_raw = st.sidebar.number_input("Nilai Induktansi Nominal (L)", min_value=0.001, value=100.0, step=10.0)
v_step_nom = st.sidebar.number_input("Tegangan Undak Nominal V_step (V)", min_value=0.5, max_value=5.0, value=3.3, step=0.1)

unit_scale = {"mH": 1e-3, "uH": 1e-6, "H": 1.0}[l_unit]
l_henry_nom = l_raw * unit_scale

st.subheader("1. Input Data Respons Undak (CSV dari ESP-32S)")
uploaded_csv = st.file_uploader("Unggah file CSV hasil capture serial (kolom time_us dan voltage_V)", type=["csv"])

use_synthetic = st.checkbox("Gunakan data simulasi contoh jika belum mengunggah CSV", value=(uploaded_csv is None))

t_s: np.ndarray | None = None
v_meas: np.ndarray | None = None

if uploaded_csv is not None:
    try:
        t_s, v_meas = load_capture_csv(io.BytesIO(uploaded_csv.getvalue()))  # type: ignore[arg-type]
    except Exception as exc:
        st.error(f"Gagal memuat CSV: {exc}")
elif use_synthetic:
    r_tot_sim = r_ext_ohm + r_coil_ohm
    tau_sim = max(l_henry_nom / max(r_tot_sim, 1e-6), 1e-6)
    duration_s = max(tau_sim * 6.0, 5e-4)
    rng = np.random.default_rng(42)
    t_s = np.linspace(0.0, duration_s, 500)
    v_clean = rl_step_voltage_model(
        t_s,
        v_step=v_step_nom,
        tau_s=tau_sim,
        v_offset=0.02,
        r_ext_ohm=r_ext_ohm,
        r_coil_ohm=r_coil_ohm,
    )
    v_meas = np.clip(v_clean + rng.normal(0.0, 0.004, size=len(t_s)), 0.0, 3.3)

if t_s is not None and v_meas is not None:
    metrics = validate_rl_ode(
        t_s=t_s,
        v_meas=v_meas,
        r_ext_ohm=r_ext_ohm,
        r_coil_ohm=r_coil_ohm,
        l_henry_nominal=l_henry_nom,
        v_step_nominal=v_step_nom,
    )

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Tau Terfitting", f"{metrics['tau_fitted_s'] * 1e3:.4f} ms")
    col2.metric("L Terfitting", f"{metrics['L_fitted_mH']:.3f} mH", f"{metrics['L_fitted_uH']:.1f} uH")
    col3.metric("RMSE Tegangan", f"{metrics['rmse_V'] * 1e3:.2f} mV")
    col4.metric("Koefisien R^2", f"{metrics['r2']:.6f}")

    v_fitted_curve = rl_step_voltage_model(
        t_s,
        v_step=float(metrics["v_step_fitted_V"]),
        tau_s=float(metrics["tau_fitted_s"]),
        v_offset=float(metrics["v_offset_fitted_V"]),
        r_ext_ohm=r_ext_ohm,
        r_coil_ohm=r_coil_ohm,
    )
    v_nominal_curve = rl_step_voltage_model(
        t_s,
        v_step=v_step_nom,
        tau_s=l_henry_nom / max(r_ext_ohm + r_coil_ohm, 1e-6),
        v_offset=0.0,
        r_ext_ohm=r_ext_ohm,
        r_coil_ohm=r_coil_ohm,
    )

    st.subheader("2. Perbandingan Respons Tegangan V_R(t)")
    chart_df = pd.DataFrame(
        {
            "Terukur (ESP-32S ADC)": v_meas,
            "Curve Fit PDB Orde 1": v_fitted_curve,
            "Model Nominal": v_nominal_curve,
        },
        index=pd.Index(t_s * 1e3, name="Waktu (ms)"),
    )
    st.line_chart(chart_df)

    st.subheader("3. Residual Error (Terukur - Fit)")
    res_df = pd.DataFrame(
        {"Residual (V)": v_meas - v_fitted_curve},
        index=pd.Index(t_s * 1e3, name="Waktu (ms)"),
    )
    st.line_chart(res_df)

    with st.expander("Ringkasan Metrik Lengkap"):
        st.json(metrics)
