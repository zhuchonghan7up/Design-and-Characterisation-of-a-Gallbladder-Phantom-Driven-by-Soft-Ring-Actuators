"""Recalculate the single-ring results (Table 6.2, Table D.1) and the cumulative
collection during cyclic actuation (Table 6.4) from the retained bench records.

Usage:  python reproduce_tables.py
Needs:  Python 3.8+, pandas, NumPy. Reads the CSV files beside this script.

Definitions follow Section 6.1 and Appendix D.2 of the thesis.
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
FILL_ML = 45.0

# Retained single-ring trials (Table D.5). tube4-3-1 replaces tube4-3; tueb3-3 is
# R3 trial 3 (file name as recorded).
SINGLE = {
    ("R1", 1): "tube1-1", ("R1", 2): "tube1-2", ("R1", 3): "tube1-3",
    ("R2", 1): "tube2-1", ("R2", 2): "tube2-2", ("R2", 3): "tube2-3",
    ("R3", 1): "tube3-1", ("R3", 2): "tube3-2", ("R3", 3): "tueb3-3",
    ("R4", 1): "tube4-1", ("R4", 2): "tube4-2", ("R4", 3): "tube4-3-1",
}
# Trace handling (Appendix D.2)
START_S = {("R3", 1): 17.2}  # baseline 17.2-19.2 s after cup handling
END_S = {("R2", 2): 32.4}    # cup handled from 32.6 s

CYCLIC = {
    "Peristaltic": ["per-cycle-1", "per-cycle-2", "per-cycle-3"],
    "Simultaneous": ["tonic-cycle-1", "tonic-cycle-2", "tonic-cycle-3-1"],
}
BOUNDARIES_S = [16, 32, 48, 64, 80, 96, 168]


def peak_rise(p, valid, base):
    """Maximum three-point moving average over windows of three consecutive
    valid readings, minus the baseline pressure."""
    best = -np.inf
    for i in range(len(p) - 2):
        if valid[i] and valid[i + 1] and valid[i + 2]:
            best = max(best, p[i:i + 3].mean())
    return best - base


def single_ring(key, name):
    df = pd.read_csv(HERE / "single-ring" / f"{name}.csv")
    t = 0.2 * np.arange(len(df))  # 200 ms intervals from the first logged sample
    keep = np.ones(len(df), bool)
    if key in START_S:
        keep &= t >= START_S[key] - 1e-9
    if key in END_S:
        keep &= t <= END_S[key] + 1e-9
    df = df[keep].reset_index(drop=True)
    v = df["volume_ml"].to_numpy()
    p = df["pressure_kpa"].to_numpy()
    ok = (df["pressure_valid"] == 1).to_numpy()
    base = slice(0, 10)            # first 10 readings (2.0 s)
    final = slice(len(df) - 26, None)  # final 5.0 s, both endpoints (26 readings)
    net = v[final].mean() - v[base].mean()
    dp = peak_rise(p, ok, p[base][ok[base]].mean())
    rate = max(v[i + 5] - v[i] for i in range(len(v) - 5)) / 1.0
    return net, dp, rate


def cyclic_boundaries(name):
    df = pd.read_csv(HERE / "cyclic" / f"{name}.csv")
    first = df["run_id"].iloc[0]
    start = df.index[(df["cycle_phase"] != "stopped") & (df["run_id"] != first)][0]
    run = df.loc[start, "run_id"]
    pre = df.iloc[:start]
    pre = pre[(pre["weight_valid"] == 1) & (pre["tare_valid"] == 1)]
    base = pre["volume_ml"].mean()  # all valid readings before the programme started
    run_df = df.iloc[start:]
    run_df = run_df[run_df["run_id"] == run]
    t = run_df["run_elapsed_s"].to_numpy()  # time from controller start
    v = run_df["volume_ml"].to_numpy() - base
    out = {}
    for b in BOUNDARIES_S:
        idx = np.flatnonzero(t < b - 1e-9)[-5:]  # five readings before the boundary
        if t.max() < b or len(idx) < 5 or t[idx[0]] < b - 1.0 - 1e-9:
            out[b] = np.nan
        else:
            out[b] = v[idx].mean()
    return out


def main():
    rows = []
    for key, name in SINGLE.items():
        net, dp, rate = single_ring(key, name)
        rows.append({"Ring": key[0], "Trial": key[1], "File": name,
                     "Net (mL)": net, "Peak dp (kPa)": dp, "Peak 1 s rate (mL/s)": rate})
    trials = pd.DataFrame(rows)
    print("Table D.1  Single-ring trial values")
    print(trials.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

    g = trials.groupby("Ring")
    t62 = pd.DataFrame({
        "Net volume (mL)": g["Net (mL)"].mean().map("{:.2f}".format) + " ± " + g["Net (mL)"].std().map("{:.2f}".format),
        "Fill collected (%)": (g["Net (mL)"].mean() / FILL_ML * 100).map("{:.1f}".format),
        "dp (kPa)": g["Peak dp (kPa)"].mean().map("{:.3f}".format) + " ± " + g["Peak dp (kPa)"].std().map("{:.3f}".format),
        "Peak 1 s rate (mL/s)": g["Peak 1 s rate (mL/s)"].mean().map("{:.2f}".format) + " ± " + g["Peak 1 s rate (mL/s)"].std().map("{:.2f}".format),
    })
    print("\nTable 6.2  Single-ring ejection at PWM 120 (mean ± sample SD, n = 3)")
    print(t62.to_string())

    print("\nTable 6.4  Cumulative collection at nominal cycle boundaries (mean ± sample SD, n = 3)")
    for prog, names in CYCLIC.items():
        vals = pd.DataFrame({n: cyclic_boundaries(n) for n in names}).T
        print(f"\n{prog}")
        for b in BOUNDARIES_S:
            col = vals[b]
            if col.isna().any():
                continue
            m, s = col.mean(), col.std()
            print(f"  {b:>3} s   {m:6.2f} ± {s:.2f} mL   {m / FILL_ML * 100:5.1f} %")


if __name__ == "__main__":
    main()
