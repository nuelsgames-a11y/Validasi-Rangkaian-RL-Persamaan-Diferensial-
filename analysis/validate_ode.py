from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, BinaryIO
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

DEADZONE_THRESHOLD_V = 0.10


def rc_step_voltage_model(
    t_s: np.ndarray,
    v_step: float,
    tau_s: float,
    v_offset: float = 0.0,
) -> np.ndarray:
    """Model respons langkah orde-1 rangkaian RC: v_C(t) = v_offset + v_step * (1 - exp(-t / tau))."""
    t_clamped = np.maximum(np.asarray(t_s, dtype=float), 0.0)
    tau_safe = max(float(tau_s), 1e-9)
    return v_offset + v_step * (1.0 - np.exp(-t_clamped / tau_safe))


def rl_step_voltage_model(
    t_s: np.ndarray,
    v_step: float,
    tau_s: float,
    v_offset: float = 0.0,
    r_ext_ohm: float = 330.0,
    r_coil_ohm: float = 15.0,
) -> np.ndarray:
    """Model tegangan respons langkah orde-1 untuk rangkaian seri RL."""
    r_tot = max(r_ext_ohm + r_coil_ohm, 1e-9)
    divider_ratio = r_ext_ohm / r_tot
    t_clamped = np.maximum(np.asarray(t_s, dtype=float), 0.0)
    tau_safe = max(float(tau_s), 1e-9)
    return v_offset + v_step * divider_ratio * (1.0 - np.exp(-t_clamped / tau_safe))


def rlc_step_voltage_model(
    t_s: np.ndarray,
    v_step: float,
    omega_n: float,
    zeta: float,
    v_offset: float = 0.0,
) -> np.ndarray:
    """Model respons langkah orde-2 rangkaian seri RLC."""
    t_clamped = np.maximum(np.asarray(t_s, dtype=float), 0.0)
    wn = max(float(omega_n), 1e-3)
    z = max(float(zeta), 1e-6)

    if z < 1.0 - 1e-4:
        wd = wn * np.sqrt(1.0 - z * z)
        env = np.exp(-z * wn * t_clamped)
        resp = 1.0 - env * (np.cos(wd * t_clamped) + (z * wn / wd) * np.sin(wd * t_clamped))
    elif abs(z - 1.0) <= 1e-4:
        env = np.exp(-wn * t_clamped)
        resp = 1.0 - env * (1.0 + wn * t_clamped)
    else:
        s1 = -wn * (z - np.sqrt(z * z - 1.0))
        s2 = -wn * (z + np.sqrt(z * z - 1.0))
        denom = max(abs(s2 - s1), 1e-9)
        resp = 1.0 - (s2 * np.exp(s1 * t_clamped) - s1 * np.exp(s2 * t_clamped)) / denom

    return v_offset + v_step * resp


def load_capture_csv(source: str | Path | BinaryIO) -> tuple[np.ndarray, np.ndarray]:
    """Memuat CSV hasil capture ESP-32S dan mengembalikan (time_s, voltage_V)."""
    df = pd.read_csv(source)
    time_cols = ["time_us", "t_us", "time_s", "t", "timestamp_us", "timestamp_s"]
    volt_cols = ["voltage_V", "voltage_v", "v_meas", "v", "voltage"]

    t_col = next((c for c in time_cols if c in df.columns), df.columns[0])
    v_col = next((c for c in volt_cols if c in df.columns), df.columns[1])

    clean = pd.DataFrame(
        {
            "t_raw": pd.to_numeric(df[t_col], errors="coerce"),
            "v_V": pd.to_numeric(df[v_col], errors="coerce"),
        }
    ).dropna()

    t_arr = clean["t_raw"].to_numpy(dtype=float)
    if "us" in t_col.lower() or (len(t_arr) > 1 and np.max(t_arr) > 50.0):
        t_s = t_arr * 1e-6
    else:
        t_s = t_arr

    order = np.argsort(t_s)
    t_s = t_s[order]
    v_meas = clean["v_V"].to_numpy(dtype=float)[order]
    t_s = t_s - t_s[0]
    return t_s, v_meas


def _compute_fit_metrics(v_meas: np.ndarray, v_pred: np.ndarray) -> tuple[float, float]:
    residuals = v_meas - v_pred
    rmse_v = float(np.sqrt(np.mean(residuals**2)))
    ss_res = float(np.sum(residuals**2))
    ss_tot = float(np.sum((v_meas - np.mean(v_meas)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 1.0
    return rmse_v, float(r2)


def validate_rc_ode(
    t_s: np.ndarray,
    v_meas: np.ndarray,
    r_ohm: float = 320.0,
    c_farad: float = 9.47e-6,
    v_step_nominal: float = 3.3,
    trim_deadzone: bool = True,
) -> dict[str, Any]:
    t_arr = np.asarray(t_s, dtype=float)
    v_arr = np.asarray(v_meas, dtype=float)

    mask = (v_arr >= DEADZONE_THRESHOLD_V) if trim_deadzone else np.ones_like(v_arr, dtype=bool)
    if np.sum(mask) < 5:
        mask = np.ones_like(v_arr, dtype=bool)

    t_fit = t_arr[mask] - t_arr[mask][0]
    v_fit = v_arr[mask]

    tau_nom = max(float(r_ohm) * float(c_farad), 1e-6)
    p0 = [v_step_nominal, tau_nom, float(np.min(v_fit))]
    bounds = ([0.0, 1e-7, -1.0], [10.0, 10.0, 2.0])

    popt, pcov = curve_fit(rc_step_voltage_model, t_fit, v_fit, p0=p0, bounds=bounds, method="trf", maxfev=10000)
    perr = np.sqrt(np.diag(pcov))
    v_step_fitted, tau_fitted_s, v_offset_fitted = [float(x) for x in popt]

    v_pred_all = rc_step_voltage_model(t_arr, v_step=v_step_fitted, tau_s=tau_fitted_s, v_offset=v_offset_fitted)
    rmse_v, r2 = _compute_fit_metrics(v_arr, v_pred_all)
    tau_err_pct = ((tau_fitted_s - tau_nom) / tau_nom) * 100.0

    return {
        "mode": "RC",
        "tau_nominal_s": float(tau_nom),
        "tau_fitted_s": float(tau_fitted_s),
        "tau_std_s": float(perr[1]),
        "tau_error_pct": float(tau_err_pct),
        "v_step_fitted_V": float(v_step_fitted),
        "v_offset_fitted_V": float(v_offset_fitted),
        "rmse_V": rmse_v,
        "r2": r2,
        "trim_deadzone_applied": bool(trim_deadzone),
        "samples_used_for_fit": int(np.sum(mask)),
    }


def validate_rl_ode(
    t_s: np.ndarray,
    v_meas: np.ndarray,
    r_ext_ohm: float = 330.0,
    r_coil_ohm: float = 15.0,
    l_henry_nominal: float = 0.1,
    v_step_nominal: float = 3.3,
    trim_deadzone: bool = True,
) -> dict[str, Any]:
    t_arr = np.asarray(t_s, dtype=float)
    v_arr = np.asarray(v_meas, dtype=float)

    mask = (v_arr >= DEADZONE_THRESHOLD_V) if trim_deadzone else np.ones_like(v_arr, dtype=bool)
    if np.sum(mask) < 5:
        mask = np.ones_like(v_arr, dtype=bool)

    t_fit = t_arr[mask] - t_arr[mask][0]
    v_fit = v_arr[mask]

    r_tot = max(r_ext_ohm + r_coil_ohm, 1e-6)
    tau_nom = max(l_henry_nominal / r_tot, 1e-6)

    p0 = [v_step_nominal, tau_nom, float(np.min(v_fit))]
    bounds = ([0.0, 1e-7, -1.0], [10.0, 10.0, 2.0])

    def _fit_fn(t_in: np.ndarray, v_st: float, tau_val: float, v_off: float) -> np.ndarray:
        return rl_step_voltage_model(
            t_in,
            v_step=v_st,
            tau_s=tau_val,
            v_offset=v_off,
            r_ext_ohm=r_ext_ohm,
            r_coil_ohm=r_coil_ohm,
        )

    popt, pcov = curve_fit(_fit_fn, t_fit, v_fit, p0=p0, bounds=bounds, method="trf", maxfev=10000)
    perr = np.sqrt(np.diag(pcov))
    v_step_fitted, tau_fitted_s, v_offset_fitted = [float(x) for x in popt]

    v_pred_all = rl_step_voltage_model(
        t_arr,
        v_step=v_step_fitted,
        tau_s=tau_fitted_s,
        v_offset=v_offset_fitted,
        r_ext_ohm=r_ext_ohm,
        r_coil_ohm=r_coil_ohm,
    )
    rmse_v, r2 = _compute_fit_metrics(v_arr, v_pred_all)

    l_fitted_h = tau_fitted_s * r_tot
    tau_err_pct = ((tau_fitted_s - tau_nom) / tau_nom) * 100.0

    return {
        "mode": "RL",
        "tau_nominal_s": float(tau_nom),
        "tau_fitted_s": float(tau_fitted_s),
        "tau_std_s": float(perr[1]),
        "tau_error_pct": float(tau_err_pct),
        "L_fitted_H": float(l_fitted_h),
        "L_fitted_mH": float(l_fitted_h * 1e3),
        "L_fitted_uH": float(l_fitted_h * 1e6),
        "v_step_fitted_V": float(v_step_fitted),
        "v_offset_fitted_V": float(v_offset_fitted),
        "rmse_V": rmse_v,
        "r2": r2,
        "trim_deadzone_applied": bool(trim_deadzone),
        "samples_used_for_fit": int(np.sum(mask)),
    }


def validate_rlc_ode(
    t_s: np.ndarray,
    v_meas: np.ndarray,
    r_ohm: float = 330.0,
    l_henry_nominal: float = 0.1,
    c_farad: float = 10e-6,
    v_step_nominal: float = 3.3,
    trim_deadzone: bool = True,
) -> dict[str, Any]:
    t_arr = np.asarray(t_s, dtype=float)
    v_arr = np.asarray(v_meas, dtype=float)

    mask = (v_arr >= DEADZONE_THRESHOLD_V) if trim_deadzone else np.ones_like(v_arr, dtype=bool)
    if np.sum(mask) < 6:
        mask = np.ones_like(v_arr, dtype=bool)

    t_fit = t_arr[mask] - t_arr[mask][0]
    v_fit = v_arr[mask]

    lc_prod = max(float(l_henry_nominal) * float(c_farad), 1e-15)
    wn_nom = 1.0 / np.sqrt(lc_prod)
    zeta_nom = 0.5 * float(r_ohm) * np.sqrt(max(float(c_farad), 1e-12) / max(float(l_henry_nominal), 1e-9))

    p0 = [v_step_nominal, np.clip(wn_nom, 10.0, 1e7), np.clip(zeta_nom, 0.01, 20.0), float(np.min(v_fit))]
    bounds = ([0.0, 1.0, 1e-4, -1.0], [10.0, 1e8, 50.0, 2.0])

    popt, pcov = curve_fit(rlc_step_voltage_model, t_fit, v_fit, p0=p0, bounds=bounds, method="trf", maxfev=15000)
    perr = np.sqrt(np.diag(pcov))
    v_step_fitted, wn_fitted, zeta_fitted, v_offset_fitted = [float(x) for x in popt]

    v_pred_all = rlc_step_voltage_model(
        t_arr,
        v_step=v_step_fitted,
        omega_n=wn_fitted,
        zeta=zeta_fitted,
        v_offset=v_offset_fitted,
    )
    rmse_v, r2 = _compute_fit_metrics(v_arr, v_pred_all)

    damping_regime = (
        "Underdamped (Osilasi Teredam)"
        if zeta_fitted < 0.99
        else ("Critically Damped" if zeta_fitted <= 1.01 else "Overdamped")
    )

    return {
        "mode": "RLC",
        "damping_regime": damping_regime,
        "omega_n_nominal_rad_s": float(wn_nom),
        "omega_n_fitted_rad_s": float(wn_fitted),
        "omega_n_std_rad_s": float(perr[1]),
        "zeta_nominal": float(zeta_nom),
        "zeta_fitted": float(zeta_fitted),
        "zeta_std": float(perr[2]),
        "v_step_fitted_V": float(v_step_fitted),
        "v_offset_fitted_V": float(v_offset_fitted),
        "rmse_V": rmse_v,
        "r2": r2,
        "trim_deadzone_applied": bool(trim_deadzone),
        "samples_used_for_fit": int(np.sum(mask)),
    }


def validate_secret_mode(
    t_s: np.ndarray,
    v_meas: np.ndarray,
    *,
    r_ohm: float = 330.0,
    r_coil_ohm: float = 15.0,
    l_henry_nominal: float = 0.1,
    c_farad: float = 9.47e-6,
    v_step_nominal: float = 3.3,
) -> dict[str, Any]:
    """Secret Mode: Auto-identifikasi topologi (RC vs RL vs RLC) & audit dead-zone TRF."""
    candidates: dict[str, dict[str, Any]] = {}

    for m_name, fn in [
        ("RC", lambda: validate_rc_ode(t_s, v_meas, r_ohm=r_ohm, c_farad=c_farad, v_step_nominal=v_step_nominal, trim_deadzone=True)),
        ("RL", lambda: validate_rl_ode(t_s, v_meas, r_ext_ohm=r_ohm, r_coil_ohm=r_coil_ohm, l_henry_nominal=l_henry_nominal, v_step_nominal=v_step_nominal, trim_deadzone=True)),
        ("RLC", lambda: validate_rlc_ode(t_s, v_meas, r_ohm=r_ohm + r_coil_ohm, l_henry_nominal=l_henry_nominal, c_farad=c_farad, v_step_nominal=v_step_nominal, trim_deadzone=True)),
    ]:
        try:
            candidates[m_name] = fn()
        except Exception as exc:
            candidates[m_name] = {"mode": m_name, "r2": -1.0, "rmse_V": float("inf"), "error": str(exc)}

    best_mode = max(candidates.keys(), key=lambda k: float(candidates[k].get("r2", -1.0)))
    best_res = dict(candidates[best_mode])

    # Bandingkan efek tanpa trim vs dengan trim pada topologi terpilih
    untrimmed_res: dict[str, Any] = {}
    if best_mode == "RC":
        untrimmed_res = validate_rc_ode(t_s, v_meas, r_ohm=r_ohm, c_farad=c_farad, v_step_nominal=v_step_nominal, trim_deadzone=False)
    elif best_mode == "RL":
        untrimmed_res = validate_rl_ode(t_s, v_meas, r_ext_ohm=r_ohm, r_coil_ohm=r_coil_ohm, l_henry_nominal=l_henry_nominal, v_step_nominal=v_step_nominal, trim_deadzone=False)
    elif best_mode == "RLC":
        untrimmed_res = validate_rlc_ode(t_s, v_meas, r_ohm=r_ohm + r_coil_ohm, l_henry_nominal=l_henry_nominal, c_farad=c_farad, v_step_nominal=v_step_nominal, trim_deadzone=False)

    return {
        "mode": "SECRET",
        "detected_topology": best_mode,
        "best_fit": best_res,
        "deadzone_audit": {
            "trimmed_rmse_V": best_res.get("rmse_V"),
            "untrimmed_rmse_V": untrimmed_res.get("rmse_V"),
            "trimmed_tau_error_pct": best_res.get("tau_error_pct"),
            "untrimmed_tau_error_pct": untrimmed_res.get("tau_error_pct"),
        },
        "all_candidates": {
            k: {"r2": v.get("r2"), "rmse_V": v.get("rmse_V")} for k, v in candidates.items()
        },
    }


def validate_ode(
    mode: str,
    t_s: np.ndarray,
    v_meas: np.ndarray,
    *,
    r_ohm: float = 330.0,
    r_coil_ohm: float = 15.0,
    l_henry_nominal: float = 0.1,
    c_farad: float = 10e-6,
    v_step_nominal: float = 3.3,
    trim_deadzone: bool = True,
) -> dict[str, Any]:
    """Dispatch validasi ODE berdasarkan mode ('RC', 'RL', 'RLC', atau 'SECRET')."""
    normalized = mode.strip().upper()
    if normalized == "RC":
        return validate_rc_ode(
            t_s=t_s,
            v_meas=v_meas,
            r_ohm=r_ohm,
            c_farad=c_farad,
            v_step_nominal=v_step_nominal,
            trim_deadzone=trim_deadzone,
        )
    if normalized == "RL":
        return validate_rl_ode(
            t_s=t_s,
            v_meas=v_meas,
            r_ext_ohm=r_ohm,
            r_coil_ohm=r_coil_ohm,
            l_henry_nominal=l_henry_nominal,
            v_step_nominal=v_step_nominal,
            trim_deadzone=trim_deadzone,
        )
    if normalized == "RLC":
        return validate_rlc_ode(
            t_s=t_s,
            v_meas=v_meas,
            r_ohm=r_ohm + r_coil_ohm,
            l_henry_nominal=l_henry_nominal,
            c_farad=c_farad,
            v_step_nominal=v_step_nominal,
            trim_deadzone=trim_deadzone,
        )
    if normalized in {"SECRET", "AUTO", "I-0163"}:
        return validate_secret_mode(
            t_s=t_s,
            v_meas=v_meas,
            r_ohm=r_ohm,
            r_coil_ohm=r_coil_ohm,
            l_henry_nominal=l_henry_nominal,
            c_farad=c_farad,
            v_step_nominal=v_step_nominal,
        )
    raise ValueError(f"Mode tidak dikenal: '{mode}'. Gunakan salah satu dari: RC, RL, RLC, SECRET.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validasi ODE rangkaian RC, RL, RLC, atau SECRET.")
    parser.add_argument(
        "--mode",
        type=str,
        default="RL",
        choices=["RC", "RL", "RLC", "SECRET", "rc", "rl", "rlc", "secret"],
        help="Mode rangkaian: RC, RL, RLC, atau SECRET.",
    )
    parser.add_argument("--csv", type=Path, default=None, help="Path file CSV capture (opsional).")
    parser.add_argument("--trim-deadzone", action="store_true", help="Pangkas sampel < 0.10 V saat fitting.")
    args = parser.parse_args()

    mode = args.mode.upper()
    if args.csv is not None:
        t_s, v_meas = load_capture_csv(args.csv)
    elif mode == "RC":
        t_s = np.linspace(0.0, 0.020, 400)
        v_meas = rc_step_voltage_model(t_s, v_step=3.14, tau_s=0.003011, v_offset=0.0534)
    elif mode == "RLC":
        t_s = np.linspace(0.0, 0.010, 400)
        v_meas = rlc_step_voltage_model(t_s, v_step=3.3, omega_n=1000.0, zeta=0.52, v_offset=0.02)
    else:
        t_s = np.linspace(0.0, 0.002, 400)
        v_meas = rl_step_voltage_model(t_s, v_step=3.3, tau_s=0.00029, v_offset=0.02)

    result = validate_ode(mode=mode, t_s=t_s, v_meas=v_meas, trim_deadzone=args.trim_deadzone)
    for k, v in result.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()