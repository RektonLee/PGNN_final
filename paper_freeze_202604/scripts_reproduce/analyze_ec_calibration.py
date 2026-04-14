#!/usr/bin/env python3
"""EC-specific calibration and bias diagnostics for homology-test predictions.

This post-hoc analysis uses the corrected EC-aligned prediction file. It does
not retrain the model; it quantifies dynamic-range compression and EC-specific
bias to support failure-mode discussion.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

EC_NAMES = {
    1: "Oxidoreductases",
    2: "Transferases",
    3: "Hydrolases",
    4: "Lyases",
    5: "Isomerases",
    6: "Ligases",
    7: "Translocases",
}


def safe_corr(x: np.ndarray, y: np.ndarray, method: str = "pearson") -> float:
    if len(x) < 2 or np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    if method == "spearman":
        return float(spearmanr(x, y).correlation)
    return float(pearsonr(x, y).statistic)


def calibration_slope_intercept(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, float]:
    if len(y_true) < 2 or np.std(y_true) == 0:
        return float("nan"), float("nan")
    slope, intercept = np.polyfit(y_true, y_pred, 1)
    return float(slope), float(intercept)


def summarize_group(g: pd.DataFrame, label: str, ec_class: int | None = None) -> dict:
    y_true = g["y_true"].to_numpy(dtype=float)
    y_pred = g["y_pred"].to_numpy(dtype=float)
    residual = y_pred - y_true
    abs_error = np.abs(residual)
    slope, intercept = calibration_slope_intercept(y_true, y_pred)

    # Extreme-bin bias is only meaningful with enough samples. We still report it
    # for small groups but label the sample counts.
    if len(g) >= 10:
        q_low = np.quantile(y_true, 1 / 3)
        q_high = np.quantile(y_true, 2 / 3)
        low = residual[y_true <= q_low]
        mid = residual[(y_true > q_low) & (y_true <= q_high)]
        high = residual[y_true > q_high]
    else:
        low = mid = high = np.array([], dtype=float)

    return {
        "label": label,
        "ec_class": ec_class,
        "ec_name": EC_NAMES.get(ec_class, "All") if ec_class is not None else "All",
        "n": int(len(g)),
        "true_mean": float(np.mean(y_true)),
        "pred_mean": float(np.mean(y_pred)),
        "true_std": float(np.std(y_true, ddof=1)) if len(g) > 1 else float("nan"),
        "pred_std": float(np.std(y_pred, ddof=1)) if len(g) > 1 else float("nan"),
        "true_range_min": float(np.min(y_true)),
        "true_range_max": float(np.max(y_true)),
        "pred_range_min": float(np.min(y_pred)),
        "pred_range_max": float(np.max(y_pred)),
        "bias_pred_minus_true": float(np.mean(residual)),
        "median_residual": float(np.median(residual)),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "r2": float(r2_score(y_true, y_pred)) if len(g) >= 2 else float("nan"),
        "pearson": safe_corr(y_true, y_pred, "pearson"),
        "spearman": safe_corr(y_true, y_pred, "spearman"),
        "calibration_slope_pred_vs_true": slope,
        "calibration_intercept_pred_vs_true": intercept,
        "low_true_tertile_bias": float(np.mean(low)) if len(low) else float("nan"),
        "mid_true_tertile_bias": float(np.mean(mid)) if len(mid) else float("nan"),
        "high_true_tertile_bias": float(np.mean(high)) if len(high) else float("nan"),
        "low_true_tertile_n": int(len(low)),
        "mid_true_tertile_n": int(len(mid)),
        "high_true_tertile_n": int(len(high)),
        "p90_abs_error": float(np.quantile(abs_error, 0.9)),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        default="results/ec_analysis_corrected/ec_aligned_predictions.csv",
        help="Corrected EC-aligned prediction CSV.",
    )
    parser.add_argument(
        "--outdir",
        default="results/ec_calibration",
        help="Output directory.",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(input_path)
    required = {"ec_class", "y_true", "y_pred"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    rows = [summarize_group(df, "Overall", None)]
    for ec_class, g in sorted(df.groupby("ec_class")):
        if len(g) < 2:
            continue
        rows.append(summarize_group(g, f"EC{int(ec_class)}", int(ec_class)))

    summary = pd.DataFrame(rows)
    summary.to_csv(outdir / "ec_calibration_summary.csv", index=False)
    with (outdir / "ec_calibration_summary.json").open("w") as f:
        json.dump({"source": str(input_path), "rows": rows}, f, indent=2)

    plot_df = summary[summary["label"] != "Overall"].copy()
    plot_df = plot_df[plot_df["n"] >= 2]

    plt.style.use("seaborn-v0_8-whitegrid")
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.3))

    ax = axes[0, 0]
    x = np.arange(len(plot_df))
    width = 0.36
    ax.bar(x - width / 2, plot_df["true_mean"], width, label="True mean", color="#355C7D")
    ax.bar(x + width / 2, plot_df["pred_mean"], width, label="Pred mean", color="#F67280")
    ax.set_xticks(x)
    ax.set_xticklabels(plot_df["label"], rotation=0)
    ax.set_ylabel("Mean log10(kcat)")
    ax.set_title("Mean Prediction Compression by EC Class")
    ax.legend(fontsize=8)

    ax = axes[0, 1]
    colors = ["#2A9D8F" if v >= 0 else "#C8553D" for v in plot_df["bias_pred_minus_true"]]
    ax.bar(plot_df["label"], plot_df["bias_pred_minus_true"], color=colors, alpha=0.9)
    ax.axhline(0, color="#333333", lw=1, ls="--")
    ax.set_ylabel("Bias (pred - true)")
    ax.set_title("EC-specific Mean Bias")

    ax = axes[1, 0]
    ax.bar(plot_df["label"], plot_df["calibration_slope_pred_vs_true"], color="#6C5B7B", alpha=0.9)
    ax.axhline(1, color="#333333", lw=1, ls="--", label="Ideal slope = 1")
    ax.axhline(0, color="#999999", lw=0.8)
    ax.set_ylabel("Slope of pred ~ true")
    ax.set_title("Calibration Slope by EC Class")
    ax.legend(fontsize=8)

    ax = axes[1, 1]
    ax.scatter(plot_df["pearson"], plot_df["r2"], s=plot_df["n"] * 5, color="#C06C84", alpha=0.72)
    for _, row in plot_df.iterrows():
        ax.text(row["pearson"] + 0.005, row["r2"], row["label"], fontsize=8)
    ax.axhline(0, color="#555555", lw=1, ls="--")
    ax.set_xlabel("Pearson r")
    ax.set_ylabel("R2")
    ax.set_title("Trend vs Absolute Calibration")

    fig.suptitle("EC-specific Calibration Diagnostics on Homology Test", y=1.02, fontsize=13)
    fig.tight_layout()
    fig.savefig(outdir / "fig_ec_calibration_diagnostics.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    print(summary.to_string(index=False))
    print(f"Wrote {outdir / 'ec_calibration_summary.csv'}")
    print(f"Wrote {outdir / 'fig_ec_calibration_diagnostics.png'}")


if __name__ == "__main__":
    main()
