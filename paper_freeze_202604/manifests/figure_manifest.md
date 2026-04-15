# PocketGNN Figure Manifest

Last updated: 2026-04-15

Purpose: map every paper-relevant figure to its source file, data source, current trust status, and allowed interpretation. This prevents accidental reuse of deprecated figures.

## Main-text figures

| Figure / role | File | Source data / script | Status | Allowed interpretation |
|---|---|---|---|---|
| Method architecture | `paperwriting/Architecture_EN.jpg` | Manually prepared method schematic | Current | Shows the pipeline: structure + DiffDock pocket graph + ESM-2 fusion |
| Main homology scatter | `paperwriting/test_kcat_prediction_scatter.png` | Copied from `results/test_hom40_evaluation/test_kcat_prediction_scatter.png` | Current | Homology-aware held-out test trend signal, not perfect absolute prediction |
| DiffDock vs Vina comparison | `paperwriting/diffdock_vs_vina_comparison.png` | Redocking comparison on 5 Astex complexes | Current with caution | Supports automation rationale; do not claim global DiffDock superiority |
| Corrected EC-wise performance | `results/ec_analysis_corrected/fig_ec_wise_performance_corrected.png` | `scripts/analyze_ec_performance_from_predictions.py` | Current | EC-wise performance is heterogeneous |
| ALDH2 qualitative saliency | `paperwriting/visualize.png` | Saliency/case visualization | Current with caution | Qualitative plausibility only; not quantitative mechanism proof |

## Supplementary figures

| Figure / role | File | Source data / script | Status | Allowed interpretation |
|---|---|---|---|---|
| Prediction bias / calibration | `results/bias_calibration/fig_prediction_bias_calibration.png` | `scripts/analyze_prediction_bias.py` | Current | Shows dynamic-range compression in homology test predictions |
| EC-specific calibration | `results/ec_calibration/fig_ec_calibration_diagnostics.png` | `scripts/analyze_ec_calibration.py` | Current | Shows EC-dependent bias and calibration slope; supports EC5 discussion |
| Failure insight calibration | `results/failure_insights/fig_failure_insights_calibration.png` | `scripts/analyze_failure_insights.py` | Current with caution | Shows compression, residual sign flip, post-hoc calibration diagnostic, and squared-error concentration |
| Error driver correlations | `results/failure_insights/fig_error_driver_correlations.png` | `scripts/analyze_failure_insights.py` | Current | Shows graph/substrate complexity descriptors are weak residual drivers |
| Docking robustness | `results/docking_robustness/docking_robustness.png` | `scripts/analyze_docking_robustness.py` | Current | DiffDock confidence is not downstream error proxy |
| Exploratory node IG | `paperwriting/figS12_node_feature_importance.png` | `scripts/analyze_feature_importance.py` | Exploratory only | Hypothesis generation only; do not use as strong feature importance |
| Exploratory edge IG | `paperwriting/figS12_edge_feature_importance.png` | `scripts/analyze_feature_importance.py` | Exploratory only | Hypothesis generation only; quantitative comparison is scale-sensitive |
| Exploratory feature-type IG | `paperwriting/figS12b_feature_type_importance.png` | `scripts/analyze_feature_importance.py` | Exploratory only | Do not claim mechanism or percentage dominance |

## Deprecated / avoid

| Figure | Reason |
|---|---|
| `results/ec_analysis/figS_ec_wise_performance.png` | Generated using an old/wrong model configuration; not aligned to main prediction file |
| `paperwriting/figures/fig4_ablation.png` | Based on older ablation/interpretability context; should not drive main claims unless regenerated under current protocol |
| Any figure based on `results/ec_wise_analysis/ec_performance.json` | That analysis had prediction-length mismatch / placeholder risk |

## Maintenance rule

When adding or replacing any paper figure:

1. Add the source path and generation script here.
2. Mark whether it is current, exploratory, or deprecated.
3. State the exact claim it supports.
4. Copy only current paper figures into `paper_freeze_202604/figures/`.
