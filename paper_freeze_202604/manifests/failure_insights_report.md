# Hom40 Failure-Mode Insight Diagnostics

This is a post-hoc diagnostic analysis. It does not retrain PocketGNN and does not claim deployment-time recalibration.

## Key Findings

1. **Dynamic-range compression is the dominant failure mode.** Raw predicted-vs-true slope is `0.269`; the true range is `-5.52` to `6.03`, while the raw prediction range is `-1.30` to `1.98`.
2. **The rank signal is still meaningful.** Raw Pearson is `0.716`. A 5-fold cross-fitted affine recalibration diagnostic improves R2 from `0.387` to `0.508` and MAE from `0.901` to `0.786`. This uses test labels post hoc, so it should be described only as a calibration diagnostic.
3. **Kinetic extremes dominate the aggregate error.** The lowest and highest true-kcat deciles jointly explain `66.0%` of total squared error. The worst 10% absolute-error samples explain `53.3%` of squared error.
4. **Graph/substrate complexity is not the main error driver.** Correlations between absolute error and graph size or substrate descriptors are weak; for example, Spearman correlations are `-0.002` for `n_nodes`, `0.004` for `n_edges`, `-0.030` for substrate heavy atoms, and `0.061` for sequence length.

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
