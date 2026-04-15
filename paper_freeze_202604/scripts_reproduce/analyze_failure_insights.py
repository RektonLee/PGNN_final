#!/usr/bin/env python3
"""Post-hoc failure-mode insights for the homology-split PocketGNN test set.

This script is deliberately diagnostic: it does not retrain the model and does not
claim deployment-time calibration. It asks whether the homology-split errors are
mostly a loss of rank signal or a calibration/dynamic-range problem, and whether
simple graph/substrate complexity descriptors explain the errors.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from rdkit import Chem
from rdkit.Chem import Descriptors, rdMolDescriptors
from scipy.stats import pearsonr, spearmanr
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold

ROOT = Path(__file__).resolve().parents[1]
PRED_PATH = ROOT / "results/test_hom40_evaluation/test_predictions.csv"
DATASET_PATH = ROOT / "data/processed/kcat_merged_hom40_test.pt"
OUT_DIR = ROOT / "results/failure_insights"

METADATA_SOURCES = [
    ROOT / "data/sota_benchmark/catpred_test_input.csv",
    ROOT / "results/baseline_comparison/catpred_input_final.csv",
    ROOT / "data/processed/kcat_full_1213.csv",
    ROOT / "data/raw/successful_full_train_1213.csv",
    ROOT / "results/baseline_comparison/catapro_input.csv",
]


def metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    return {
        "pearson": float(pearsonr(y_true, y_pred)[0]),
        "spearman": float(spearmanr(y_true, y_pred)[0]),
        "r2": float(r2_score(y_true, y_pred)),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(mean_squared_error(y_true, y_pred) ** 0.5),
    }


def parse_ec_class(ec_value) -> int | None:
    text = str(ec_value)
    head = text.split(".")[0]
    try:
        return int(float(head))
    except ValueError:
        return None


def load_metadata() -> pd.DataFrame:
    frames: List[pd.DataFrame] = []
    for path in METADATA_SOURCES:
        if not path.exists():
            continue
        df = pd.read_csv(path)
        sample_col = "sample_id" if "sample_id" in df.columns else "Enzyme_id" if "Enzyme_id" in df.columns else None
        if sample_col is None:
            continue
        smiles_col = None
        for candidate in ("smiles", "SMILES", "substrate_smiles"):
            if candidate in df.columns:
                smiles_col = candidate
                break
        cols = [sample_col]
        if "sequence" in df.columns:
            cols.append("sequence")
        if smiles_col:
            cols.append(smiles_col)
        sub = df[cols].rename(columns={sample_col: "sample_id"})
        if smiles_col and smiles_col != "smiles":
            sub = sub.rename(columns={smiles_col: "smiles"})
        frames.append(sub)
    if not frames:
        return pd.DataFrame(columns=["sample_id", "sequence", "smiles"])
    meta = pd.concat(frames, ignore_index=True)
    return meta.drop_duplicates("sample_id", keep="first")


def rdkit_descriptors(smiles: str) -> Dict[str, float]:
    mol = Chem.MolFromSmiles(str(smiles)) if pd.notna(smiles) else None
    if mol is None:
        return {
            "heavy_atoms": np.nan,
            "mol_wt": np.nan,
            "logp": np.nan,
            "tpsa": np.nan,
            "rings": np.nan,
            "hetero_atoms": np.nan,
        }
    return {
        "heavy_atoms": float(mol.GetNumHeavyAtoms()),
        "mol_wt": float(Descriptors.MolWt(mol)),
        "logp": float(Descriptors.MolLogP(mol)),
        "tpsa": float(rdMolDescriptors.CalcTPSA(mol)),
        "rings": float(rdMolDescriptors.CalcNumRings(mol)),
        "hetero_atoms": float(sum(1 for atom in mol.GetAtoms() if atom.GetAtomicNum() not in (1, 6))),
    }


def residualize(values: np.ndarray, covariate: np.ndarray) -> np.ndarray:
    mask = np.isfinite(values) & np.isfinite(covariate)
    residuals = np.full_like(values.astype(float), np.nan, dtype=float)
    model = LinearRegression().fit(covariate[mask].reshape(-1, 1), values[mask])
    residuals[mask] = values[mask] - model.predict(covariate[mask].reshape(-1, 1))
    return residuals


def safe_corr(x: pd.Series, y: pd.Series) -> Tuple[float, float, float, float, int]:
    sub = pd.concat([x, y], axis=1).dropna()
    if len(sub) < 5 or sub.iloc[:, 0].nunique() < 2:
        return np.nan, np.nan, np.nan, np.nan, len(sub)
    pr = pearsonr(sub.iloc[:, 0], sub.iloc[:, 1])
    sr = spearmanr(sub.iloc[:, 0], sub.iloc[:, 1])
    return float(pr[0]), float(pr[1]), float(sr[0]), float(sr[1]), int(len(sub))


def build_augmented_table() -> pd.DataFrame:
    dataset = torch.load(DATASET_PATH, map_location="cpu", weights_only=False)
    pred = pd.read_csv(PRED_PATH)
    if len(dataset) != len(pred):
        raise ValueError(f"Dataset/prediction length mismatch: {len(dataset)} vs {len(pred)}")

    rows = []
    for idx, sample in enumerate(dataset):
        pos = sample.pos.detach().cpu().numpy()
        center = pos.mean(axis=0)
        distances = np.sqrt(((pos - center) ** 2).sum(axis=1))
        edge_attr = sample.edge_attr.detach().cpu().numpy()
        rows.append(
            {
                "sample_idx": idx,
                "sample_id": sample.sample_id,
                "pdb_id": sample.pdb_id,
                "ec_raw": str(sample.ec),
                "ec_class": parse_ec_class(sample.ec),
                "n_nodes": int(sample.num_nodes),
                "n_edges": int(sample.edge_index.shape[1]),
                "avg_degree": float(sample.edge_index.shape[1] / sample.num_nodes),
                "pocket_radius_max": float(distances.max()),
                "pocket_radius_mean": float(distances.mean()),
                "edge_rbf_mean": float(edge_attr[:, :16].mean()),
                "edge_angle_mean": float(edge_attr[:, 16:20].mean()),
                "edge_dihedral_mean": float(edge_attr[:, 20:24].mean()),
                "y_true_pt": float(sample.y.item()),
            }
        )
    df = pd.concat([pd.DataFrame(rows), pred], axis=1)
    max_label_delta = float(np.max(np.abs(df["y_true_pt"] - df["true_kcat_log10"])))
    if max_label_delta > 1e-4:
        raise ValueError(f"Prediction order does not match dataset order; max label delta={max_label_delta}")

    meta = load_metadata()
    df = df.merge(meta, on="sample_id", how="left")
    df["seq_len"] = df["sequence"].fillna("").str.len().replace(0, np.nan)
    desc = pd.DataFrame([rdkit_descriptors(smi) for smi in df["smiles"]])
    df = pd.concat([df, desc], axis=1)
    df["squared_error"] = df["residual"] ** 2
    return df


def calibration_diagnostics(df: pd.DataFrame) -> Tuple[Dict, pd.DataFrame]:
    y = df["true_kcat_log10"].to_numpy()
    pred = df["predicted_kcat_log10"].to_numpy()

    pred_on_true = LinearRegression().fit(y.reshape(-1, 1), pred)
    true_on_pred = LinearRegression().fit(pred.reshape(-1, 1), y)

    cv_pred = np.zeros_like(y, dtype=float)
    fold_rows = []
    kfold = KFold(n_splits=5, shuffle=True, random_state=20260415)
    for fold, (train_idx, test_idx) in enumerate(kfold.split(pred), start=1):
        model = LinearRegression().fit(pred[train_idx].reshape(-1, 1), y[train_idx])
        cv_pred[test_idx] = model.predict(pred[test_idx].reshape(-1, 1))
        fold_rows.append({"fold": fold, "intercept": float(model.intercept_), "slope": float(model.coef_[0]), "n_fit": int(len(train_idx)), "n_eval": int(len(test_idx))})

    in_sample = true_on_pred.predict(pred.reshape(-1, 1))
    out = {
        "raw_metrics": metrics(y, pred),
        "cross_fitted_affine_calibration_metrics": metrics(y, cv_pred),
        "in_sample_oracle_affine_calibration_metrics": metrics(y, in_sample),
        "predicted_vs_true_slope": float(pred_on_true.coef_[0]),
        "predicted_vs_true_intercept": float(pred_on_true.intercept_),
        "true_vs_predicted_slope": float(true_on_pred.coef_[0]),
        "true_vs_predicted_intercept": float(true_on_pred.intercept_),
        "raw_prediction_range": [float(pred.min()), float(pred.max())],
        "true_range": [float(y.min()), float(y.max())],
        "cross_fitted_calibrated_range": [float(cv_pred.min()), float(cv_pred.max())],
        "residual_vs_true_pearson": float(pearsonr(y, df["residual"])[0]),
        "note": "Cross-fitted affine calibration is a post-hoc diagnostic using held-out labels inside the test set; it is not a deployment-time result.",
    }
    df["cv_affine_calibrated_pred"] = cv_pred
    df["cv_affine_residual"] = cv_pred - y
    df["cv_affine_abs_error"] = np.abs(df["cv_affine_residual"])
    return out, pd.DataFrame(fold_rows)


def target_decile_table(df: pd.DataFrame) -> pd.DataFrame:
    tmp = df.copy()
    tmp["true_decile"] = pd.qcut(tmp["true_kcat_log10"], 10, labels=False, duplicates="drop")
    grouped = tmp.groupby("true_decile", observed=True)
    table = grouped.agg(
        n=("sample_id", "size"),
        true_min=("true_kcat_log10", "min"),
        true_max=("true_kcat_log10", "max"),
        pred_mean=("predicted_kcat_log10", "mean"),
        bias=("residual", "mean"),
        mae=("absolute_error", "mean"),
        median_abs_error=("absolute_error", "median"),
        sse=("squared_error", "sum"),
    ).reset_index()
    table["rmse"] = np.sqrt(table["sse"] / table["n"])
    table["sse_share"] = table["sse"] / table["sse"].sum()
    return table


def error_concentration_table(df: pd.DataFrame) -> pd.DataFrame:
    total_sse = df["squared_error"].sum()
    total_abs = df["absolute_error"].sum()
    rows = []
    for frac in (0.05, 0.10, 0.20):
        n = int(len(df) * frac)
        worst = df.nlargest(n, "absolute_error")
        remaining = df.nsmallest(len(df) - n, "absolute_error")
        rows.append(
            {
                "worst_error_fraction": frac,
                "n_worst": n,
                "sse_share": float(worst["squared_error"].sum() / total_sse),
                "absolute_error_share": float(worst["absolute_error"].sum() / total_abs),
                "worst_true_min": float(worst["true_kcat_log10"].min()),
                "worst_true_max": float(worst["true_kcat_log10"].max()),
                "remaining_n": int(len(remaining)),
                "remaining_mae": float(mean_absolute_error(remaining["true_kcat_log10"], remaining["predicted_kcat_log10"])),
                "remaining_rmse": float(mean_squared_error(remaining["true_kcat_log10"], remaining["predicted_kcat_log10"]) ** 0.5),
                "remaining_r2": float(r2_score(remaining["true_kcat_log10"], remaining["predicted_kcat_log10"])),
            }
        )
    return pd.DataFrame(rows)


def driver_correlation_table(df: pd.DataFrame) -> pd.DataFrame:
    features = [
        "true_kcat_log10",
        "predicted_kcat_log10",
        "n_nodes",
        "n_edges",
        "avg_degree",
        "pocket_radius_max",
        "pocket_radius_mean",
        "edge_rbf_mean",
        "edge_angle_mean",
        "edge_dihedral_mean",
        "seq_len",
        "heavy_atoms",
        "mol_wt",
        "logp",
        "tpsa",
        "rings",
        "hetero_atoms",
    ]
    rows = []
    abs_error = df["absolute_error"]
    abs_error_resid = pd.Series(residualize(abs_error.to_numpy(float), df["true_kcat_log10"].to_numpy(float)), index=df.index)
    for feature in features:
        pearson_r, pearson_p, spearman_r, spearman_p, n = safe_corr(df[feature], abs_error)
        feature_resid = pd.Series(residualize(df[feature].to_numpy(float), df["true_kcat_log10"].to_numpy(float)), index=df.index)
        partial_r, partial_p, _, _, partial_n = safe_corr(feature_resid, abs_error_resid)
        rows.append(
            {
                "feature": feature,
                "n": n,
                "pearson_r_with_abs_error": pearson_r,
                "pearson_p": pearson_p,
                "spearman_r_with_abs_error": spearman_r,
                "spearman_p": spearman_p,
                "partial_pearson_after_true_kcat": partial_r,
                "partial_pearson_p": partial_p,
                "partial_n": partial_n,
            }
        )
    return pd.DataFrame(rows)


def plot_calibration(df: pd.DataFrame, deciles: pd.DataFrame, concentration: pd.DataFrame, out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))
    y = df["true_kcat_log10"]
    raw = df["predicted_kcat_log10"]
    cal = df["cv_affine_calibrated_pred"]
    lo = min(y.min(), raw.min(), cal.min()) - 0.2
    hi = max(y.max(), raw.max(), cal.max()) + 0.2

    axes[0, 0].scatter(y, raw, s=14, alpha=0.65, c=df["absolute_error"], cmap="viridis")
    axes[0, 0].plot([lo, hi], [lo, hi], "k--", lw=1, label="ideal")
    fit = LinearRegression().fit(y.to_numpy().reshape(-1, 1), raw.to_numpy())
    xx = np.linspace(y.min(), y.max(), 100)
    axes[0, 0].plot(xx, fit.predict(xx.reshape(-1, 1)), color="#c43c39", lw=2, label=f"fit slope={fit.coef_[0]:.2f}")
    axes[0, 0].set_title("Raw prediction compression")
    axes[0, 0].set_xlabel("True log10(kcat)")
    axes[0, 0].set_ylabel("Predicted log10(kcat)")
    axes[0, 0].legend(frameon=False)

    axes[0, 1].scatter(y, df["residual"], s=14, alpha=0.55, color="#355c7d")
    axes[0, 1].axhline(0, color="k", ls="--", lw=1)
    axes[0, 1].plot((deciles["true_min"] + deciles["true_max"]) / 2, deciles["bias"], color="#c43c39", marker="o", lw=2)
    axes[0, 1].set_title("Residual flips from over- to under-prediction")
    axes[0, 1].set_xlabel("True log10(kcat)")
    axes[0, 1].set_ylabel("Residual: predicted - true")

    axes[1, 0].scatter(y, cal, s=14, alpha=0.65, color="#2a9d8f")
    axes[1, 0].plot([lo, hi], [lo, hi], "k--", lw=1)
    axes[1, 0].set_title("Cross-fitted affine recalibration diagnostic")
    axes[1, 0].set_xlabel("True log10(kcat)")
    axes[1, 0].set_ylabel("Post-hoc calibrated prediction")

    axes[1, 1].bar(deciles["true_decile"].astype(str), deciles["sse_share"] * 100, color="#e76f51")
    axes[1, 1].set_title("Squared-error share by true-kcat decile")
    axes[1, 1].set_xlabel("True-kcat decile")
    axes[1, 1].set_ylabel("SSE share (%)")
    axes[1, 1].text(0.02, 0.95, f"Worst 10% errors explain {concentration.loc[concentration['worst_error_fraction'].eq(0.10), 'sse_share'].iloc[0]*100:.1f}% SSE", transform=axes[1, 1].transAxes, va="top")

    fig.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_driver_correlations(corr: pd.DataFrame, out_path: Path) -> None:
    keep = corr.dropna(subset=["spearman_r_with_abs_error"]).copy()
    keep["abs_spearman"] = keep["spearman_r_with_abs_error"].abs()
    keep = keep.sort_values("abs_spearman", ascending=False).head(14).sort_values("spearman_r_with_abs_error")
    colors = ["#c43c39" if f in {"true_kcat_log10", "predicted_kcat_log10"} else "#355c7d" for f in keep["feature"]]
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh(keep["feature"], keep["spearman_r_with_abs_error"], color=colors)
    ax.axvline(0, color="k", lw=1)
    ax.set_xlabel("Spearman correlation with absolute error")
    ax.set_title("Error drivers: target scale dominates, graph/chemistry descriptors are weak")
    fig.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = build_augmented_table()
    cal, folds = calibration_diagnostics(df)
    deciles = target_decile_table(df)
    concentration = error_concentration_table(df)
    corr = driver_correlation_table(df)

    df.to_csv(OUT_DIR / "hom40_augmented_predictions.csv", index=False)
    deciles.to_csv(OUT_DIR / "true_kcat_decile_error_contribution.csv", index=False)
    concentration.to_csv(OUT_DIR / "error_concentration.csv", index=False)
    corr.to_csv(OUT_DIR / "error_driver_correlations.csv", index=False)
    folds.to_csv(OUT_DIR / "cross_fitted_calibration_folds.csv", index=False)

    extreme_sse_share = float(deciles.loc[deciles["true_decile"].isin([0, 9]), "sse_share"].sum())
    central = df.copy()
    central["true_decile"] = pd.qcut(central["true_kcat_log10"], 10, labels=False, duplicates="drop")
    central_80 = central[~central["true_decile"].isin([0, 9])]
    summary = {
        "n_samples": int(len(df)),
        "metadata_coverage": {
            "sequence": int(df["sequence"].notna().sum()),
            "smiles": int(df["smiles"].notna().sum()),
            "valid_rdkit_molecules": int(df["heavy_atoms"].notna().sum()),
        },
        "calibration": cal,
        "extreme_true_deciles_sse_share": extreme_sse_share,
        "central_80_percent_metrics": metrics(central_80["true_kcat_log10"].to_numpy(), central_80["predicted_kcat_log10"].to_numpy()),
        "top_10_percent_error_sse_share": float(concentration.loc[concentration["worst_error_fraction"].eq(0.10), "sse_share"].iloc[0]),
        "strongest_non_target_error_correlations": corr[~corr["feature"].isin(["true_kcat_log10", "predicted_kcat_log10"])]
        .assign(abs_spearman=lambda x: x["spearman_r_with_abs_error"].abs())
        .sort_values("abs_spearman", ascending=False)
        .head(8)
        .drop(columns=["abs_spearman"])
        .to_dict(orient="records"),
        "interpretation": [
            "Raw predictions preserve rank but are compressed: predicted-vs-true slope is far below 1.",
            "Cross-fitted affine recalibration improves MAE/RMSE/R2 diagnostically, indicating that a substantial part of the error is calibration rather than total signal loss.",
            "The lowest and highest true-kcat deciles dominate squared error, so aggregate RMSE/R2 are driven by kinetic extremes.",
            "Graph size, pocket radius, sequence length, and substrate descriptors show only weak correlations with absolute error; graph construction complexity is not the main failure driver.",
        ],
    }
    with open(OUT_DIR / "failure_insights_summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    report = f"""# Hom40 Failure-Mode Insight Diagnostics

This is a post-hoc diagnostic analysis. It does not retrain PocketGNN and does not claim deployment-time recalibration.

## Key Findings

1. **Dynamic-range compression is the dominant failure mode.** Raw predicted-vs-true slope is `{cal['predicted_vs_true_slope']:.3f}`; the true range is `{cal['true_range'][0]:.2f}` to `{cal['true_range'][1]:.2f}`, while the raw prediction range is `{cal['raw_prediction_range'][0]:.2f}` to `{cal['raw_prediction_range'][1]:.2f}`.
2. **The rank signal is still meaningful.** Raw Pearson is `{cal['raw_metrics']['pearson']:.3f}`. A 5-fold cross-fitted affine recalibration diagnostic improves R2 from `{cal['raw_metrics']['r2']:.3f}` to `{cal['cross_fitted_affine_calibration_metrics']['r2']:.3f}` and MAE from `{cal['raw_metrics']['mae']:.3f}` to `{cal['cross_fitted_affine_calibration_metrics']['mae']:.3f}`. This uses test labels post hoc, so it should be described only as a calibration diagnostic.
3. **Kinetic extremes dominate the aggregate error.** The lowest and highest true-kcat deciles jointly explain `{extreme_sse_share*100:.1f}%` of total squared error. The worst 10% absolute-error samples explain `{summary['top_10_percent_error_sse_share']*100:.1f}%` of squared error.
4. **Graph/substrate complexity is not the main error driver.** Correlations between absolute error and graph size or substrate descriptors are weak; for example, Spearman correlations are `{corr.set_index('feature').loc['n_nodes','spearman_r_with_abs_error']:.3f}` for `n_nodes`, `{corr.set_index('feature').loc['n_edges','spearman_r_with_abs_error']:.3f}` for `n_edges`, `{corr.set_index('feature').loc['heavy_atoms','spearman_r_with_abs_error']:.3f}` for substrate heavy atoms, and `{corr.set_index('feature').loc['seq_len','spearman_r_with_abs_error']:.3f}` for sequence length.

## Paper-Safe Wording

The homology-split model should be described as preserving a useful trend signal under strict sequence dissimilarity, but with strong dynamic-range compression. Extreme low- and high-turnover enzymes dominate squared error, whereas simple graph-size and substrate-complexity descriptors do not explain most residual variation. This supports a future-work direction around calibration-aware losses, condition-aware labels, and targeted high/low-kcat support, rather than another claim that docking confidence or raw feature attribution explains the errors.

## Outputs

- `hom40_augmented_predictions.csv`
- `true_kcat_decile_error_contribution.csv`
- `error_concentration.csv`
- `error_driver_correlations.csv`
- `cross_fitted_calibration_folds.csv`
- `failure_insights_summary.json`
- `fig_failure_insights_calibration.png`
- `fig_error_driver_correlations.png`
"""
    (OUT_DIR / "FAILURE_INSIGHTS_REPORT.md").write_text(report)

    plot_calibration(df, deciles, concentration, OUT_DIR / "fig_failure_insights_calibration.png")
    plot_driver_correlations(corr, OUT_DIR / "fig_error_driver_correlations.png")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
