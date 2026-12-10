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
    DEADZONE_THRESHOLD_V,
    load_capture_csv,
    rc_step_voltage_model,
    rl_step_voltage_model,
    rlc_step_voltage_model,
    validate_ode,
)

st.set_page_config(
    page_title="ODE Validation // ESP-32S",
    layout="wide",
)

MODE_KEYS: dict[str, str] = {
    "RC": "RC",
    "RL": "RL",
    "RLC": "RLC",
    "SECRET": "SECRET",
    "I-0163": "SECRET",
    "39": "SECRET",
    "MIKU": "SECRET",
}

if "unlocked_mode" not in st.session_state:
    st.session_state.unlocked_mode = None
if "entered_code" not in st.session_state:
    st.session_state.entered_code = ""


def _apply_theme_effect(code_upper: str, mode: str) -> str:
    """Mengembalikan varian efek ('miku', 'npd', atau 'standard') dan menyuntikkan CSS."""
    if code_upper in {"39", "MIKU"}:
        variant = "miku"
        st.markdown(
            """
            <style>
            .stApp {
                background: linear-gradient(180deg, #07191c 0%, #0b2428 100%);
                color: #e6fffb;
            }
            [data-testid="stSidebar"] {
                background-color: #061417;
                border-right: 1px solid #39c5bb55;
            }
            .stButton > button, .stFormSubmitButton > button {
                background-color: #39c5bb !important;
                color: #041315 !important;
                font-weight: 700 !important;
                border: none !important;
            }
            .miku-badge {
                display: inline-block;
                padding: 4px 10px;
                border-radius: 999px;
                background: rgba(57, 197, 187, 0.18);
                border: 1px solid #39c5bb;
                color: #7ef9f0;
                font-family: monospace;
                font-size: 0.85rem;
                margin-bottom: 8px;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )
    elif code_upper in {"I-0163", "SECRET"} or mode == "SECRET":
        variant = "npd"
        st.markdown(
            """
            <style>
            .stApp {
                background: radial-gradient(circle at top right, #2a1026 0%, #0b0b10 55%, #160c14 100%);
                color: #fff5fb;
            }
            [data-testid="stSidebar"] {
                background-color: #120b14;
                border-right: 1px solid #f472b666;
            }
            .stButton > button, .stFormSubmitButton > button {
                background-color: #f472b6 !important;
                color: #14050e !important;
                font-weight: 800 !important;
                border: none !important;
            }
            .npd-banner {
                padding: 8px 12px;
                border-left: 4px solid #f472b6;
                background: rgba(244, 114, 182, 0.12);
                color: #fbcfe8;
                font-family: monospace;
                font-size: 0.85rem;
                margin-bottom: 10px;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )
    else:
        variant = "standard"

    return variant


current_code_preview = st.session_state.entered_code.strip().upper()
current_mode_preview = st.session_state.unlocked_mode or ""
ui_variant = _apply_theme_effect(current_code_preview, current_mode_preview)

# Gerbang masuk: minta input mode/password terlebih dahulu setiap sesi baru
if st.session_state.unlocked_mode is None:
    if ui_variant == "miku":
        st.markdown('<div class="miku-badge">♪ CHANNEL 39 // MIKU TELEMETRY GATE</div>', unsafe_allow_html=True)
        st.markdown("### [ ♪ 39-SYS ] ENTER MODE KEY TO SYNC")
        st.caption("Teal harmonic lock engaged — drop the mode key to open the scope.")
    elif ui_variant == "npd":
        st.markdown(
            '<div class="npd-banner">MAIN CHARACTER GATE // OBVIOUSLY THE CIRCUIT OBEYS US</div>',
            unsafe_allow_html=True,
        )
        st.markdown("### [ NPD // MAIN-CHARACTER LOCK ] DROP THE KEY")
        st.caption("No mid curves allowed. Type the key so the ODE can humble itself.")
    else:
        st.markdown("### [ SYSTEM LOCKED ] — ENTER MODE KEY TO INITIALIZE")
        st.caption("Type a valid mode key to get in.")

    with st.form("mode_gate_form", clear_on_submit=False):
        entered_key = st.text_input(
            "Mode / Access Key",
            type="password",
            placeholder="Type mode key and hit Enter...",
        )
        submitted = st.form_submit_button("Authenticate")

    if submitted:
        normalized_key = entered_key.strip().upper()
        st.session_state.entered_code = normalized_key
        if normalized_key in MODE_KEYS:
            st.session_state.unlocked_mode = MODE_KEYS[normalized_key]
            st.rerun()
        else:
            st.error("flopped key — not even close. try again.")

    st.stop()

selected_mode: str = st.session_state.unlocked_mode

st.sidebar.header("Main Character Controls" if ui_variant == "npd" else "Session & Parameter Rangkaian")
if st.sidebar.button("Lock & Switch Mode"):
    st.session_state.unlocked_mode = None
    st.session_state.entered_code = ""
    st.rerun()

r_ext_ohm = st.sidebar.number_input(
    "R_ext / R_seri (Ohm)",
    min_value=1.0,
    value=320.0 if selected_mode == "RC" else 330.0,
    step=10.0,
)
r_coil_ohm = st.sidebar.number_input("R_coil / DCR Induktor (Ohm)", min_value=0.0, value=15.0, step=1.0)
l_unit = st.sidebar.selectbox("Satuan Induktansi (L)", options=["mH", "uH", "H"], index=0)
l_raw = st.sidebar.number_input("Nilai Induktansi Nominal (L)", min_value=0.001, value=100.0, step=10.0)
c_uf = st.sidebar.number_input("Kapasitansi Nominal C (uF)", min_value=0.001, value=9.47, step=0.1)
v_step_nom = st.sidebar.number_input("Tegangan Undak Nominal V_step (V)", min_value=0.5, max_value=5.0, value=3.3, step=0.1)

trim_deadzone = st.sidebar.checkbox(
    f"Trim ADC Dead-Zone (< {DEADZONE_THRESHOLD_V:.2f} V)",
    value=True,
    help="Snips low-voltage ADC flop points (< 0.10 V) during fitting without touching raw CSV.",
)
show_nominal = st.sidebar.checkbox("Tampilkan Model Nominal", value=False)

unit_scale = {"mH": 1e-3, "uH": 1e-6, "H": 1.0}[l_unit]
l_henry_nom = l_raw * unit_scale
c_farad_nom = c_uf * 1e-6

if ui_variant == "miku":
    st.markdown('<div class="miku-badge">♪ 39 // HATSUNE MIKU TEAL-MODE ACTIVE</div>', unsafe_allow_html=True)
    st.title(f"♪ Validasi PDB [{selected_mode}] — ESP-32S Harmonic Bench")
    st.caption("39-Hz spirit active | GPIO 25 step (~3.3 V) | GPIO 34 ADC | R_prot = 1 kOhm")
elif ui_variant == "npd":
    st.markdown(
        '<div class="npd-banner">NPD ENERGY // THE MATH ATE AND LEFT NO CRUMBS — ZERO APOLOGIES</div>',
        unsafe_allow_html=True,
    )
    st.title(f"👑 [NPD // {selected_mode}] Pure Main-Character ODE Validation")
    st.caption(
        "Obviously the fit slaps | GPIO 25 step (~3.3 V) | GPIO 34 ADC (no excuses) | R_prot = 1 kOhm"
    )
else:
    st.title(f"Validasi Model PDB: Rangkaian {selected_mode} (ESP-32S)")
    st.caption(
        f"Active Mode: {selected_mode} | Eksitasi undak GPIO 25 (~3.3 V) | "
        "Pembacaan ADC GPIO 34 (analogReadMilliVolts) | R_prot = 1 kOhm"
    )

st.subheader("1. Input Data Respons Undak (CSV dari ESP-32S)" if ui_variant != "npd" else "1. Drop the CSV (Let the Signal Flex)")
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
    rng = np.random.default_rng(42)
    if selected_mode == "RC":
        tau_sim = max(r_ext_ohm * c_farad_nom, 1e-6)
        t_s = np.linspace(0.0, tau_sim * 6.0, 500)
        v_clean = rc_step_voltage_model(t_s, v_step=3.14, tau_s=tau_sim, v_offset=0.0534)
    elif selected_mode == "RLC":
        wn_sim = 1.0 / np.sqrt(max(l_henry_nom * c_farad_nom, 1e-15))
        zeta_sim = 0.5 * (r_ext_ohm + r_coil_ohm) * np.sqrt(c_farad_nom / max(l_henry_nom, 1e-9))
        t_s = np.linspace(0.0, max(8.0 / max(wn_sim, 1.0), 0.005), 500)
        v_clean = rlc_step_voltage_model(t_s, v_step=v_step_nom, omega_n=wn_sim, zeta=zeta_sim, v_offset=0.02)
    else:
        r_tot_sim = r_ext_ohm + r_coil_ohm
        tau_sim = max(l_henry_nom / max(r_tot_sim, 1e-6), 1e-6)
        t_s = np.linspace(0.0, max(tau_sim * 6.0, 5e-4), 500)
        v_clean = rl_step_voltage_model(
            t_s, v_step=v_step_nom, tau_s=tau_sim, v_offset=0.02, r_ext_ohm=r_ext_ohm, r_coil_ohm=r_coil_ohm
        )
    v_meas = np.clip(v_clean + rng.normal(0.0, 0.006, size=len(t_s)), 0.0, 3.3)

if t_s is not None and v_meas is not None:
    metrics = validate_ode(
        mode=selected_mode,
        t_s=t_s,
        v_meas=v_meas,
        r_ohm=r_ext_ohm,
        r_coil_ohm=r_coil_ohm,
        l_henry_nominal=l_henry_nom,
        c_farad=c_farad_nom,
        v_step_nominal=v_step_nom,
        trim_deadzone=trim_deadzone,
    )

    active_metrics = metrics["best_fit"] if selected_mode == "SECRET" else metrics
    active_mode = str(active_metrics["mode"])

    if selected_mode == "SECRET":
        msg = (
            f"Crown goes to **{active_mode}** — obviously highest R² ({active_metrics['r2']:.6f}), everyone else is mid."
            if ui_variant == "npd"
            else f"Topologi Terdeteksi Otomatis: **{active_mode}** (R² = {active_metrics['r2']:.6f})"
        )
        st.success(msg)
        c_cand, c_dz = st.columns(2)
        with c_cand:
            st.markdown("**Who Actually Slapped (RC vs. RL vs. RLC)**" if ui_variant == "npd" else "**Perbandingan Kandidat Topologi**")
            st.dataframe(pd.DataFrame(metrics["all_candidates"]).T, use_container_width=True)
        with c_dz:
            st.markdown("**Dead-Zone Glow-Up Audit (< 0.10 V)**" if ui_variant == "npd" else "**Audit ADC Dead-Zone (< 0.10 V)**")
            st.json(metrics["deadzone_audit"])

    col1, col2, col3, col4 = st.columns(4)
    if active_mode == "RLC":
        col1.metric("Omega_n Fitted", f"{active_metrics['omega_n_fitted_rad_s']:.1f} rad/s")
        col2.metric("Zeta (Redaman)", f"{active_metrics['zeta_fitted']:.4f}", active_metrics.get("damping_regime", ""))
        v_fitted_curve = rlc_step_voltage_model(
            t_s,
            v_step=float(active_metrics["v_step_fitted_V"]),
            omega_n=float(active_metrics["omega_n_fitted_rad_s"]),
            zeta=float(active_metrics["zeta_fitted"]),
            v_offset=float(active_metrics["v_offset_fitted_V"]),
        )
        v_nominal_curve = rlc_step_voltage_model(
            t_s,
            v_step=v_step_nom,
            omega_n=float(active_metrics["omega_n_nominal_rad_s"]),
            zeta=float(active_metrics["zeta_nominal"]),
            v_offset=0.0,
        )
    elif active_mode == "RC":
        col1.metric("Tau Terfitting", f"{active_metrics['tau_fitted_s'] * 1e3:.4f} ms", f"{active_metrics['tau_error_pct']:+.2f}%")
        col2.metric("Tau Referensi", f"{active_metrics['tau_nominal_s'] * 1e3:.4f} ms")
        v_fitted_curve = rc_step_voltage_model(
            t_s,
            v_step=float(active_metrics["v_step_fitted_V"]),
            tau_s=float(active_metrics["tau_fitted_s"]),
            v_offset=float(active_metrics["v_offset_fitted_V"]),
        )
        v_nominal_curve = rc_step_voltage_model(
            t_s,
            v_step=v_step_nom,
            tau_s=float(active_metrics["tau_nominal_s"]),
            v_offset=0.0,
        )
    else:
        col1.metric("Tau Terfitting", f"{active_metrics['tau_fitted_s'] * 1e3:.4f} ms", f"{active_metrics['tau_error_pct']:+.2f}%")
        col2.metric("L Terfitting", f"{active_metrics['L_fitted_mH']:.3f} mH", f"{active_metrics['L_fitted_uH']:.1f} uH")
        v_fitted_curve = rl_step_voltage_model(
            t_s,
            v_step=float(active_metrics["v_step_fitted_V"]),
            tau_s=float(active_metrics["tau_fitted_s"]),
            v_offset=float(active_metrics["v_offset_fitted_V"]),
            r_ext_ohm=r_ext_ohm,
            r_coil_ohm=r_coil_ohm,
        )
        v_nominal_curve = rl_step_voltage_model(
            t_s,
            v_step=v_step_nom,
            tau_s=float(active_metrics["tau_nominal_s"]),
            v_offset=0.0,
            r_ext_ohm=r_ext_ohm,
            r_coil_ohm=r_coil_ohm,
        )

    col3.metric("RMSE Tegangan", f"{active_metrics['rmse_V'] * 1e3:.2f} mV")
    col4.metric("Koefisien R^2", f"{active_metrics['r2']:.6f}")

    st.subheader("2. Perbandingan Respons Tegangan (V)" if ui_variant != "npd" else "2. Voltage Curve Serving Main-Character Energy")
    chart_data: dict[str, np.ndarray] = {
        "Terukur (ESP-32S ADC)": v_meas,
        f"Curve Fit ({active_mode})": v_fitted_curve,
    }
    if show_nominal:
        chart_data["Model Nominal"] = v_nominal_curve

    chart_df = pd.DataFrame(chart_data, index=pd.Index(t_s * 1e3, name="Waktu (ms)"))
    st.line_chart(chart_df)

    st.subheader("3. Residual Error (Terukur - Fit)" if ui_variant != "npd" else "3. Residual Receipts (Barely Even There)")
    res_df = pd.DataFrame({"Residual (V)": v_meas - v_fitted_curve}, index=pd.Index(t_s * 1e3, name="Waktu (ms)"))
    st.line_chart(res_df)

    with st.expander("Raw Receipts & Flex Metrics" if ui_variant == "npd" else "Ringkasan Metrik Lengkap"):
        st.json(metrics)