# Deprecated / Unsafe Result Index

Last updated: 2026-04-15

Purpose: make unsafe old results explicit so humans and AI agents do not accidentally reuse them.

## Deprecated EC-wise results

| File | Status | Reason | Replacement |
|---|---|---|---|
| `results/ec_analysis/figS_ec_wise_performance.png` | Deprecated | Generated from an old/wrong model configuration; Pearson panel was not aligned with the current main evaluation | `results/ec_analysis_corrected/fig_ec_wise_performance_corrected.png` |
| `results/ec_analysis/ec_wise_performance.csv` | Deprecated | Same old analysis family as the deprecated figure | `results/ec_analysis_corrected/ec_wise_performance.csv` |
| `results/ec_wise_analysis/ec_performance.json` | Deprecated | Prediction length mismatch / placeholder prediction risk | `results/ec_analysis_corrected/ec_wise_performance.json` |
| `results/ec_wise_analysis/ec_performance.csv` | Deprecated | Same issue as above | `results/ec_analysis_corrected/ec_wise_performance.csv` |

## Deprecated or downgraded interpretability results

| File | Status | Reason | Replacement / current use |
|---|---|---|---|
| `results/ablation_edge_features.txt` | Unsafe for main claim | Full-model Pearson in that quick ablation was inconsistent with the main model, indicating a config/load mismatch | Do not cite; use future group perturbation if needed |
| `results/interpretability/feature_importance/feature_importance_summary.json` | Exploratory only | Zero-baseline IG on mixed categorical/continuous features is not rigorous for quantitative mechanism claims | Mention only as exploratory if necessary |
| `paperwriting/figS12_node_feature_importance.png` | Exploratory only | Node features include one-hot/category variables and mixed scales | Use only as hypothesis-generating supplementary context |
| `paperwriting/figS12_edge_feature_importance.png` | Exploratory only | Raw attribution magnitudes are scale-sensitive | Use only as hypothesis-generating supplementary context |
| `paperwriting/figS12b_feature_type_importance.png` | Exploratory only | Do not infer percentage dominance or mechanism proof | Use only as hypothesis-generating supplementary context |

## Baseline comparison caveat

| File | Status | Reason | Current interpretation |
|---|---|---|---|
| `results/significance/significance_results.json` | Current but bounded | Shared-sample paired comparison, not strict homology-aware baseline split | Supports paired benchmark advantage only |
| `results/significance_quick/significance_results.json` | Superseded | Quick version replaced by final significance analysis | Use `results/significance/significance_results.json` |

## General rule

If a result is not listed in `RESULT_MANIFEST.md`, treat it as provisional until audited.
