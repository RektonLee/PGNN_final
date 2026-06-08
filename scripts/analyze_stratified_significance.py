#!/usr/bin/env python3
"""
Stratified paired significance analysis for PocketGNN baselines.

Stratification variables:
1. sequence length
2. ligand heavy atom count

This script compares PocketGNN against CatPred/CataPro on shared samples
within each stratum and reports paired bootstrap confidence intervals plus
paired permutation p-values.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from rdkit import Chem


HIGHER_BETTER = {"pearson", "r2"}
LOWER_BETTER = {"mae", "rmse"}
METRICS = ("pearson", "r2", "mae", "rmse")


def safe_pearson(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    if y_true.size < 2 or np.std(y_true) == 0 or np.std(y_pred) == 0:
        return float("nan")
    return float(np.corrcoef(y_true, y_pred)[0, 1])


def safe_r2(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    if y_true.size < 2:
        return float("nan")
    ss_res = np.sum((y_true - y_pred) ** 2)
    ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
    if ss_tot == 0:
        return float("nan")
    return float(1.0 - ss_res / ss_tot)


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    err = y_true - y_pred
    return {
        "pearson": safe_pearson(y_true, y_pred),
        "r2": safe_r2(y_true, y_pred),
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err**2))),
    }


def metric_advantage(metric: str, a_val: float, b_val: float) -> float:
    if metric in HIGHER_BETTER:
        return a_val - b_val
    return b_val - a_val


def bootstrap_advantage(
    y_true: np.ndarray,
    y_pred_a: np.ndarray,
    y_pred_b: np.ndarray,
    metric: str,
    n_boot: int,
    rng: np.random.Generator,
) -> List[float]:
    observed = metric_advantage(
        metric,
        compute_metrics(y_true, y_pred_a)[metric],
        compute_metrics(y_true, y_pred_b)[metric],
    )

    samples = np.zeros(n_boot, dtype=np.float64)
    for i in range(n_boot):
        idx = rng.integers(0, y_true.size, size=y_true.size)
        samples[i] = metric_advantage(
            metric,
            compute_metrics(y_true[idx], y_pred_a[idx])[metric],
            compute_metrics(y_true[idx], y_pred_b[idx])[metric],
        )

    lo, hi = np.percentile(samples, [2.5, 97.5])
    return [float(observed), float(lo), float(hi)]


def permutation_pvalue(
    y_true: np.ndarray,
    y_pred_a: np.ndarray,
    y_pred_b: np.ndarray,
    metric: str,
    n_perm: int,
    rng: np.random.Generator,
) -> float:
    observed = metric_advantage(
        metric,
        compute_metrics(y_true, y_pred_a)[metric],
        compute_metrics(y_true, y_pred_b)[metric],
    )
    extreme = 0
    n = y_true.size
    for _ in range(n_perm):
        mask = rng.random(n) < 0.5
        perm_a = y_pred_a.copy()
        perm_b = y_pred_b.copy()
        perm_a[mask], perm_b[mask] = y_pred_b[mask], y_pred_a[mask]
        value = metric_advantage(
            metric,
            compute_metrics(y_true, perm_a)[metric],
            compute_metrics(y_true, perm_b)[metric],
        )
        if abs(value) >= abs(observed):
            extreme += 1
    return float((extreme + 1) / (n_perm + 1))


def load_merged_pairs(
    pocketgnn_csv: Path,
    catpred_csv: Path,
    catapro_csv: Path,
) -> Dict[str, pd.DataFrame]:
    pocketgnn = pd.read_csv(pocketgnn_csv).rename(
        columns={
            "experimental value[log10]": "y_true",
            "predicted value[log10]": "pocketgnn_pred",
        }
    )
    pocketgnn["seq_len"] = pocketgnn["sequence"].astype(str).str.len()
    pocketgnn["heavy_atoms"] = pocketgnn["smiles"].apply(
        lambda s: Chem.MolFromSmiles(s).GetNumHeavyAtoms()
        if Chem.MolFromSmiles(s) is not None
        else np.nan
    )
    pocketgnn = pocketgnn[
        ["sample_id", "y_true", "pocketgnn_pred", "seq_len", "heavy_atoms"]
    ]

    catpred = pd.read_csv(catpred_csv).rename(
        columns={
            "experimental_value_log10": "y_true_catpred",
            "catpred_prediction_log10": "catpred_pred",
        }
    )[["sample_id", "y_true_catpred", "catpred_pred"]]

    catapro = pd.read_csv(catapro_csv).rename(
        columns={
            "y_true": "y_true_catapro",
            "catapro_pred": "catapro_pred",
        }
    )[["sample_id", "y_true_catapro", "catapro_pred"]]

    merged_catpred = pocketgnn.merge(catpred, on="sample_id", how="inner")
    merged_catpred = merged_catpred[
        np.abs(merged_catpred["y_true"] - merged_catpred["y_true_catpred"]) < 1e-8
    ].copy()

    merged_catapro = pocketgnn.merge(catapro, on="sample_id", how="inner")
    merged_catapro = merged_catapro[
        np.abs(merged_catapro["y_true"] - merged_catapro["y_true_catapro"]) < 1e-8
    ].copy()

    return {
        "PocketGNN_vs_CatPred": merged_catpred,
        "PocketGNN_vs_CataPro": merged_catapro,
    }


def assign_tertiles(df: pd.DataFrame, column: str) -> pd.DataFrame:
    q1, q2 = df[column].quantile([1 / 3, 2 / 3]).tolist()
    out = df.copy()
    out[f"{column}_bin"] = pd.cut(
        out[column],
        bins=[-np.inf, q1, q2, np.inf],
        labels=["low", "mid", "high"],
        include_lowest=True,
    )
    out[f"{column}_range"] = pd.cut(
        out[column],
        bins=[-np.inf, q1, q2, np.inf],
        labels=[f"<= {q1:.0f}", f"{q1:.0f}-{q2:.0f}", f"> {q2:.0f}"],
        include_lowest=True,
    )
    return out


def analyze_pair(
    pair_name: str,
    df: pd.DataFrame,
    baseline_col: str,
    n_boot: int,
    n_perm: int,
    seed: int,
) -> List[Dict]:
    rows = []
    for feature in ("seq_len", "heavy_atoms"):
        stratified = assign_tertiles(df, feature)
        for bin_name, group in stratified.groupby(f"{feature}_bin", observed=False):
            group = group.dropna(
                subset=["y_true", "pocketgnn_pred", baseline_col, feature]
            ).copy()
            if len(group) < 30:
                continue

            y_true = group["y_true"].to_numpy(dtype=np.float64)
            y_pred_a = group["pocketgnn_pred"].to_numpy(dtype=np.float64)
            y_pred_b = group[baseline_col].to_numpy(dtype=np.float64)

            rng = np.random.default_rng(seed + len(rows) * 17)
            metric_results = {}
            for metric in METRICS:
                observed, ci_lo, ci_hi = bootstrap_advantage(
                    y_true, y_pred_a, y_pred_b, metric, n_boot=n_boot, rng=rng
                )
                p_value = permutation_pvalue(
                    y_true, y_pred_a, y_pred_b, metric, n_perm=n_perm, rng=rng
                )
                metric_results[metric] = {
                    "advantage": observed,
                    "ci_95": [ci_lo, ci_hi],
                    "p_value": p_value,
                }

            rows.append(
                {
                    "pair": pair_name,
                    "feature": feature,
                    "bin": str(bin_name),
                    "range_label": str(group[f"{feature}_range"].iloc[0]),
                    "n_samples": int(len(group)),
                    "pocketgnn_metrics": compute_metrics(y_true, y_pred_a),
                    "baseline_metrics": compute_metrics(y_true, y_pred_b),
                    "significance": metric_results,
                }
            )
    return rows


def write_markdown(rows: List[Dict], output_path: Path) -> None:
    lines = ["# Stratified Significance Analysis", ""]
    for pair in ("PocketGNN_vs_CatPred", "PocketGNN_vs_CataPro"):
        pair_rows = [row for row in rows if row["pair"] == pair]
        if not pair_rows:
            continue
        lines.append(f"## {pair}")
        lines.append("")
        for feature in ("seq_len", "heavy_atoms"):
            feature_rows = [row for row in pair_rows if row["feature"] == feature]
            if not feature_rows:
                continue
            lines.append(f"### {feature}")
            lines.append("")
            lines.append(
                "| Bin | Range | N | PGNN r | Baseline r | r advantage | p | PGNN MAE | Baseline MAE | MAE advantage | p |"
            )
            lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
            for row in feature_rows:
                sig_r = row["significance"]["pearson"]
                sig_mae = row["significance"]["mae"]
                lines.append(
                    "| {bin} | {range_label} | {n_samples} | {pr:.3f} | {br:.3f} | {adv_r:.3f} | {p_r:.4f} | {pmae:.3f} | {bmae:.3f} | {adv_mae:.3f} | {p_mae:.4f} |".format(
                        bin=row["bin"],
                        range_label=row["range_label"],
                        n_samples=row["n_samples"],
                        pr=row["pocketgnn_metrics"]["pearson"],
                        br=row["baseline_metrics"]["pearson"],
                        adv_r=sig_r["advantage"],
                        p_r=sig_r["p_value"],
                        pmae=row["pocketgnn_metrics"]["mae"],
                        bmae=row["baseline_metrics"]["mae"],
                        adv_mae=sig_mae["advantage"],
                        p_mae=sig_mae["p_value"],
                    )
                )
            lines.append("")
    output_path.write_text("\n".join(lines), encoding="utf-8")


def plot_advantages(rows: List[Dict], output_dir: Path) -> None:
    for pair in ("PocketGNN_vs_CatPred", "PocketGNN_vs_CataPro"):
        pair_rows = [row for row in rows if row["pair"] == pair]
        if not pair_rows:
            continue

        fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), dpi=200)
        for ax, feature in zip(axes, ("seq_len", "heavy_atoms")):
            feature_rows = [row for row in pair_rows if row["feature"] == feature]
            x = np.arange(len(feature_rows))
            r_adv = [row["significance"]["pearson"]["advantage"] for row in feature_rows]
            mae_adv = [row["significance"]["mae"]["advantage"] for row in feature_rows]
            labels = [f"{row['bin']}\n{row['range_label']}" for row in feature_rows]

            ax.bar(x - 0.18, r_adv, width=0.35, label="Pearson advantage", color="#2b6cb0")
            ax.bar(x + 0.18, mae_adv, width=0.35, label="MAE advantage", color="#d69e2e")
            ax.axhline(0.0, color="black", linewidth=0.8)
            ax.set_xticks(x)
            ax.set_xticklabels(labels)
            ax.set_title(feature)
            ax.set_ylabel("Positive means PocketGNN better")
            ax.grid(alpha=0.25, axis="y")

        handles, labels = axes[0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="upper center", ncol=2, frameon=False)
        fig.suptitle(pair.replace("_vs_", " vs "), y=1.02)
        fig.tight_layout()
        fig.savefig(output_dir / f"{pair.lower()}_stratified_advantages.png", bbox_inches="tight")
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Stratified paired significance analysis.")
    parser.add_argument(
        "--pocketgnn_csv",
        type=Path,
        default=Path("data/raw/kcat_test_results.csv"),
    )
    parser.add_argument(
        "--catpred_csv",
        type=Path,
        default=Path("results/baseline_comparison/catpred_predictions_with_truth.csv"),
    )
    parser.add_argument(
        "--catapro_csv",
        type=Path,
        default=Path("results/baseline_comparison/catapro_results.csv"),
    )
    parser.add_argument("--n_boot", type=int, default=1000)
    parser.add_argument("--n_perm", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=20260317)
    parser.add_argument(
        "--output_dir",
        type=Path,
        default=Path("results/stratified_significance"),
    )
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)

    merged = load_merged_pairs(args.pocketgnn_csv, args.catpred_csv, args.catapro_csv)
    rows = []
    rows.extend(
        analyze_pair(
            "PocketGNN_vs_CatPred",
            merged["PocketGNN_vs_CatPred"],
            baseline_col="catpred_pred",
            n_boot=args.n_boot,
            n_perm=args.n_perm,
            seed=args.seed,
        )
    )
    rows.extend(
        analyze_pair(
            "PocketGNN_vs_CataPro",
            merged["PocketGNN_vs_CataPro"],
            baseline_col="catapro_pred",
            n_boot=args.n_boot,
            n_perm=args.n_perm,
            seed=args.seed + 1000,
        )
    )

    (args.output_dir / "stratified_significance.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    pd.json_normalize(rows).to_csv(
        args.output_dir / "stratified_significance.csv",
        index=False,
    )
    write_markdown(rows, args.output_dir / "STRATIFIED_SIGNIFICANCE_REPORT.md")
    plot_advantages(rows, args.output_dir)

    print(f"[OK] Saved: {args.output_dir / 'stratified_significance.json'}")
    print(f"[OK] Saved: {args.output_dir / 'stratified_significance.csv'}")
    print(f"[OK] Saved: {args.output_dir / 'STRATIFIED_SIGNIFICANCE_REPORT.md'}")


if __name__ == "__main__":
    main()
