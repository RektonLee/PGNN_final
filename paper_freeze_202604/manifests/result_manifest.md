# PocketGNN Result Manifest

Last updated: 2026-04-15

Purpose: list the result files that are allowed to support paper claims. If a number is not traceable to one of these files or a documented script, do not cite it in the manuscript.

## Core current results

| Result | File | Script / origin | Paper use |
|---|---|---|---|
| Homology-aware main metrics | `results/test_hom40_evaluation/test_metrics.json` | `src/test.py` | Main performance: N=898, r=0.716, R2=0.387, MAE=0.901 |
| Homology-aware predictions | `results/test_hom40_evaluation/test_predictions.csv` | `src/test.py` | Source for residual, calibration, EC alignment |
| Shared baseline significance | `results/significance/significance_results.json` | `scripts/analyze_significance.py` | Paired shared-sample comparison with CatPred/CataPro |
| Corrected EC-wise metrics | `results/ec_analysis_corrected/ec_wise_performance.csv` | `scripts/analyze_ec_performance_from_predictions.py` | EC heterogeneity table |
| Corrected EC-aligned predictions | `results/ec_analysis_corrected/ec_aligned_predictions.csv` | `scripts/analyze_ec_performance_from_predictions.py` | Source for EC-specific calibration |
| Prediction bias summary | `results/bias_calibration/bias_calibration_summary.json` | `scripts/analyze_prediction_bias.py` | Dynamic-range compression / regression-to-the-mean |
| True-kcat bin bias table | `results/bias_calibration/true_kcat_bin_bias.csv` | `scripts/analyze_prediction_bias.py` | Supplementary Table S8 |
| EC calibration summary | `results/ec_calibration/ec_calibration_summary.csv` | `scripts/analyze_ec_calibration.py` | Supplementary Table S9; EC5 calibration failure |
| Failure insight summary | `results/failure_insights/failure_insights_summary.json` | `scripts/analyze_failure_insights.py` | Supplementary Table S10; dynamic-range compression and error concentration |
| True-kcat decile error contribution | `results/failure_insights/true_kcat_decile_error_contribution.csv` | `scripts/analyze_failure_insights.py` | Squared-error share by kinetic regime |
| Error driver correlations | `results/failure_insights/error_driver_correlations.csv` | `scripts/analyze_failure_insights.py` | Tests whether graph/substrate complexity explains residuals |
| Docking robustness | `results/docking_robustness/docking_robustness.json` | `scripts/analyze_docking_robustness.py` | DiffDock confidence is not downstream error proxy |
| Docking bin table | `results/docking_robustness/docking_robustness_by_bin.csv` | `scripts/analyze_docking_robustness.py` | Confidence tertile stability |

## Core numbers to cite

| Claim | Number | Source |
|---|---:|---|
| Homology test N | 898 | `results/test_hom40_evaluation/test_metrics.json` |
| Homology test Pearson | 0.716 | `results/test_hom40_evaluation/test_metrics.json` |
| Homology test R2 | 0.387 | `results/test_hom40_evaluation/test_metrics.json` |
| Homology test MAE | 0.901 | `results/test_hom40_evaluation/test_metrics.json` |
| Global calibration bias | -0.149 | `results/bias_calibration/bias_calibration_summary.json` |
| Prediction range | -1.30 to 1.98 | `results/bias_calibration/bias_calibration_summary.json` |
| True range | -5.52 to 6.03 | `results/bias_calibration/bias_calibration_summary.json` |
| Raw predicted-vs-true slope | 0.269 | `results/failure_insights/failure_insights_summary.json` |
| Post-hoc affine-calibrated R2 / MAE | 0.508 / 0.786 | `results/failure_insights/failure_insights_summary.json`; diagnostic only |
| Extreme true-kcat deciles SSE share | 66.0% | `results/failure_insights/failure_insights_summary.json` |
| Worst 10% AE samples SSE share | 53.3% | `results/failure_insights/failure_insights_summary.json` |
| EC5 Pearson | 0.843 | `results/ec_analysis_corrected/ec_wise_performance.csv` |
| EC5 R2 | 0.059 | `results/ec_analysis_corrected/ec_wise_performance.csv` |
| EC5 high-tertile bias | -2.755 | `results/ec_calibration/ec_calibration_summary.csv` |
| DiffDock confidence vs AE Pearson | 0.0267 | `results/docking_robustness/docking_robustness.json` |
| DiffDock confidence vs AE Spearman | 0.0361 | `results/docking_robustness/docking_robustness.json` |
| CatPred shared comparison p-value | 0.0002 | `results/significance/significance_results.json` |
| CataPro shared comparison p-value | 0.0002 | `results/significance/significance_results.json` |

## Maintenance rule

When adding a new result:

1. Record the exact file path.
2. Record the generation script/command.
3. State which manuscript claim it supports.
4. If it replaces an old result, add the old result to `DEPRECATED_RESULTS.md`.
