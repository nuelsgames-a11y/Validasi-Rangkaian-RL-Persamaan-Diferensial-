from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit


def rl_step_voltage_model(
    t_s: np.ndarray,
    v_step: float,
    tau_s: float,
    v_offset: float,
    r_ext_ohm: float,
    r_coil_ohm: float,
) -> np.ndarray:
    """Analytical first-order step voltage model (RL sense resistor or RC capacitor)."""
    r_total = max(r_ext_ohm + r_coil_ohm, 1e-6)
    divider_gain = r_ext_ohm / r_total
    tau_safe = max(tau_s, 1e-12)
    return v_offset + v_step * divider_gain * (1.0 - np.exp(-t_s / tau_safe))


def load_capture_csv(csv_path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Load CSV containing time_us (or time_s) and voltage_V (or voltage_mV)."""
    df = pd.read_csv(csv_path)

    if "time_s" in df.columns:
        t_s = df["time_s"].to_numpy(dtype=float)
    elif "time_us" in df.columns:
        t_s = df["time_us"].to_numpy(dtype=float) * 1e-6
    else:
        raise ValueError("CSV must include a 'time_us' or 'time_s' column.")

    if "voltage_V" in df.columns:
        v_meas = df["voltage_V"].to_numpy(dtype=float)
    elif "voltage_mV" in df.columns:
        v_meas = df["voltage_mV"].to_numpy(dtype=float) / 1000.0
    else:
        raise ValueError("CSV must include a 'voltage_V' or 'voltage_mV' column.")

    valid = np.isfinite(t_s) & np.isfinite(v_meas)
    t_s = t_s[valid]
    v_meas = v_meas[valid]

    if len(t_s) < 5:
        raise ValueError("Need at least 5 valid data rows for ODE validation.")

    t_s = t_s - t_s[0]
    return t_s, v_meas


def validate_rl_ode(
    t_s: np.ndarray,
    v_meas: np.ndarray,
    r_ext_ohm: float = 330.0,
    r_coil_ohm: float = 0.0,
    l_henry_nominal: float | None = None,
    c_farad_nominal: float | None = None,
    v_step_nominal: float = 3.3,
) -> dict[str, float | None]:
    """Fit first-order RL or RC step response and compare against analytical/nominal ODE."""
    r_total = r_ext_ohm + r_coil_ohm
    if c_farad_nominal is not None and c_farad_nominal > 0:
        tau_init = r_total * c_farad_nominal
    elif l_henry_nominal is not None and l_henry_nominal > 0:
        tau_init = l_henry_nominal / r_total
    else:
        tau_init = max(float(np.ptp(t_s)) * 0.2, 1e-6)

    v0_init = float(v_meas[0])
    v_step_init = max(float(np.max(v_meas) - v0_init) * (r_total / r_ext_ohm), 0.1)

    p0 = [v_step_init, tau_init, v0_init]
    bounds = ([0.0, 1e-12, -1.0], [10.0, 10.0, 3.3])

    def _fit_fn(t: np.ndarray, v_step_est: float, tau_est: float, v_off_est: float) -> np.ndarray:
        return rl_step_voltage_model(
            t,
            v_step=v_step_est,
            tau_s=tau_est,
            v_offset=v_off_est,
            r_ext_ohm=r_ext_ohm,
            r_coil_ohm=r_coil_ohm,
        )

    popt, _ = curve_fit(_fit_fn, t_s, v_meas, p0=p0, bounds=bounds, maxfev=10000)
    v_step_fit, tau_fit, v_offset_fit = [float(x) for x in popt]

    v_fit = _fit_fn(t_s, v_step_fit, tau_fit, v_offset_fit)
    v_nom = rl_step_voltage_model(
        t_s,
        v_step=v_step_nominal,
        tau_s=tau_init,
        v_offset=0.0,
        r_ext_ohm=r_ext_ohm,
        r_coil_ohm=r_coil_ohm,
    )

    residuals = v_meas - v_fit
    rmse_v = float(np.sqrt(np.mean(residuals**2)))
    ss_res = float(np.sum(residuals**2))
    ss_tot = float(np.sum((v_meas - np.mean(v_meas)) ** 2))
    r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else 1.0

    l_fitted_h = tau_fit * r_total
    l_rel_error_pct = (
        (l_fitted_h - l_henry_nominal) / l_henry_nominal * 100.0
        if (l_henry_nominal is not None and l_henry_nominal > 0)
        else None
    )

    c_fitted_f = tau_fit / max(r_total, 1e-6)
    c_rel_error_pct = (
        (c_fitted_f - c_farad_nominal) / c_farad_nominal * 100.0
        if (c_farad_nominal is not None and c_farad_nominal > 0)
        else None
    )

    return {
        "r_ext_ohm": r_ext_ohm,
        "r_coil_ohm": r_coil_ohm,
        "r_total_ohm": r_total,
        "v_step_fitted_V": v_step_fit,
        "v_offset_fitted_V": v_offset_fit,
        "tau_fitted_s": tau_fit,
        "L_fitted_H": l_fitted_h,
        "L_fitted_mH": l_fitted_h * 1e3,
        "L_fitted_uH": l_fitted_h * 1e6,
        "L_nominal_H": l_henry_nominal,
        "L_rel_error_pct": l_rel_error_pct,
        "C_fitted_F": c_fitted_f,
        "C_fitted_uF": c_fitted_f * 1e6,
        "C_nominal_F": c_farad_nominal,
        "C_rel_error_pct": c_rel_error_pct,
        "rmse_V": rmse_v,
        "r2": r2,
        "v_fit_last_V": float(v_fit[-1]),
        "v_nom_last_V": float(v_nom[-1]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate first-order series RC or RL step-response ODE against ESP-32S capture CSV."
    )
    parser.add_argument("csv_path", type=Path, help="Path to CSV exported from ESP-32S.")
    parser.add_argument("--mode", choices=["rc", "rl"], default="rc", help="Circuit type: rc or rl (default: rc).")
    parser.add_argument("--r-ext", type=float, default=330.0, help="Series resistor R in ohms (default: 330).")
    parser.add_argument("--r-coil", type=float, default=0.0, help="Extra series resistance in ohms (default: 0).")
    parser.add_argument("--c-uf", type=float, default=10.0, help="Nominal capacitance C in microfarads (default: 10).")
    parser.add_argument("--l-henry", type=float, default=None, help="Nominal inductance L in henrys (for RL mode).")
    parser.add_argument("--v-step", type=float, default=3.3, help="Nominal ESP-32S GPIO 25 step voltage in V (default: 3.3).")
    args = parser.parse_args()

    c_nominal_f = (args.c_uf * 1e-6) if args.mode == "rc" else None
    l_nominal_h = args.l_henry if args.mode == "rl" else None

    t_s, v_meas = load_capture_csv(args.csv_path)
    metrics = validate_rl_ode(
        t_s=t_s,
        v_meas=v_meas,
        r_ext_ohm=args.r_ext,
        r_coil_ohm=args.r_coil,
        l_henry_nominal=l_nominal_h,
        c_farad_nominal=c_nominal_f,
        v_step_nominal=args.v_step,
    )

    label = "RC" if args.mode == "rc" else "RL"
    print(f"=== First-Order {label} ODE Validation (ESP-32S) ===")
    print(f"Samples analyzed : {len(t_s)} (duration: {t_s[-1]:.6f} s)")
    print(f"R_total          : {metrics['r_total_ohm']:.2f} Ohm (R_ext={metrics['r_ext_ohm']:.2f}, R_coil={metrics['r_coil_ohm']:.2f})")
    print(f"Fitted V_step    : {metrics['v_step_fitted_V']:.4f} V (offset: {metrics['v_offset_fitted_V']:.4f} V)")
    print(f"Fitted tau       : {metrics['tau_fitted_s']:.6e} s ({metrics['tau_fitted_s'] * 1e3:.3f} ms)")

    if args.mode == "rc":
        print(f"Fitted C         : {metrics['C_fitted_F']:.6e} F ({metrics['C_fitted_uF']:.3f} uF)")
        if metrics["C_nominal_F"] is not None:
            print(
                f"Nominal C        : {metrics['C_nominal_F']:.6e} F "
                f"({metrics['C_nominal_F'] * 1e6:.3f} uF | rel. error: {metrics['C_rel_error_pct']:+.2f}%)"
            )
    else:
        print(
            f"Fitted L         : {metrics['L_fitted_H']:.6e} H "
            f"({metrics['L_fitted_mH']:.3f} mH / {metrics['L_fitted_uH']:.2f} uH)"
        )
        if metrics["L_nominal_H"] is not None:
            print(f"Nominal L        : {metrics['L_nominal_H']:.6e} H (rel. error: {metrics['L_rel_error_pct']:+.2f}%)")

    print(f"Fit RMSE         : {metrics['rmse_V']:.6f} V | R^2: {metrics['r2']:.6f}")


if __name__ == "__main__":
    main()