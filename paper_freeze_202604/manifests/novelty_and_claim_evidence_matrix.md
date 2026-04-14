# PocketGNN Novelty and Claim-Evidence Matrix

Last updated: 2026-04-15

Purpose: keep the manuscript claims defensible. Each claim must have evidence, a safe wording, a known weakness, and a rebuttal strategy. If a claim cannot be mapped here, it should not be emphasized in the manuscript.

---

## Claim 1: Pocket-centric structural modeling is useful for kcat prediction

### Safe wording

PocketGNN provides a scalable pocket-centric structure-aware predictor that preserves transferable trend signal for enzyme turnover prediction.

### Evidence

| Evidence | Source |
|---|---|
| Homology-aware held-out test: N=898, Pearson r=0.716, R2=0.387, MAE=0.901 | `results/test_hom40_evaluation/test_metrics.json` |
| Shared-sample paired comparison outperforms CatPred and CataPro | `results/significance/significance_results.json` |
| Pocket graph includes 52D node features and 24D edge features | `src/graph_builder_rbf.py`, `src/build_graph_dataset.py` |

### Novelty angle

Most sequence-centric kcat predictors emphasize global protein/substrate representations. PocketGNN explicitly constructs a substrate-conditioned local active-pocket graph and fuses it with global ESM-2 sequence context.

### Weakness

The current main checkpoint was trained on `kcat_full_1213.pt` and evaluated on homology-aware test; it should not be overstated as a fully retrained homology-split training protocol.

### Rebuttal stance

Clarify the evaluation as homology-aware held-out/stress-test evaluation and propose homology-train-only multi-seed retraining as future stricter validation.

---

## Claim 2: Local geometry and global sequence context are complementary

### Safe wording

PocketGNN is designed to combine local stereochemical context from pocket graphs with global evolutionary semantics from ESM-2.

### Evidence

| Evidence | Source |
|---|---|
| Model architecture uses GAT pocket encoder + Set2Set pooling + ESM-2 late fusion | `src/GNN_model.py`, `results/test_hom40_evaluation/test_metrics.json` |
| Main model config: `pooling_type=set2set`, `use_seq_embedding=true`, `seq_embedding_dim=640` | `results/test_hom40_evaluation/test_metrics.json` |
| Architecture figure | `paperwriting/Architecture_EN.jpg` |

### Novelty angle

The model explicitly bridges short-range catalytic pocket geometry and long-range sequence/evolutionary context rather than relying only on sequence embeddings or whole-protein structural summaries.

### Weakness

Current manuscript does not yet include a clean, current graph-only vs ESM-only vs fusion ablation under the same homology-aware protocol.

### Rebuttal stance

State this as a design contribution and predictive framework, not as a fully isolated causal proof of complementarity. If needed, run a future controlled ablation.

---

## Claim 3: The automated DiffDock-to-pocket pipeline is scalable and practical

### Safe wording

DiffDock enables automated substrate-conditioned pocket construction without manual binding-site specification, making large-scale pocket graph generation practical.

### Evidence

| Evidence | Source |
|---|---|
| DiffDock pipeline and pocket extraction described in manuscript | `paperwriting/gemini.tex` |
| Redocking/Vina comparison figure | `paperwriting/diffdock_vs_vina_comparison.png` |
| Docking robustness subset N=940 | `results/docking_robustness/docking_robustness.json` |

### Novelty angle

The value is not that DiffDock is universally more accurate than Vina; the value is automatic binding-site-free preprocessing for large enzyme-substrate collections.

### Weakness

DiffDock confidence is not a pose RMSD measurement, and large-scale direct pose validation is not available.

### Rebuttal stance

Keep the claim focused on automation. Explicitly state that confidence is not a downstream error proxy and not a substitute for direct pose-quality validation.

---

## Claim 4: Homology-aware evaluation reveals transferable trend signal but limited calibration

### Safe wording

PocketGNN preserves meaningful trend signal under homology-aware held-out evaluation, while absolute calibration remains challenging.

### Evidence

| Evidence | Source |
|---|---|
| Pearson r=0.716 on 898 homology-aware test samples | `results/test_hom40_evaluation/test_metrics.json` |
| R2=0.387 and MAE=0.901 show imperfect calibration | `results/test_hom40_evaluation/test_metrics.json` |
| Dynamic-range compression: true range -5.52 to 6.03, prediction range -1.30 to 1.98 | `results/bias_calibration/bias_calibration_summary.json` |
| Lowest true-kcat decile bias +1.95, highest decile bias -2.04 | `results/bias_calibration/true_kcat_bin_bias.csv` |

### Novelty angle

The paper does not only report a score; it diagnoses how the model fails under a more difficult split.

### Weakness

R2 is moderate, and extreme kinetic regimes remain poorly calibrated.

### Rebuttal stance

Acknowledge the limitation and use the calibration analysis to show the error structure is interpretable rather than random.

---

## Claim 5: EC-wise behavior is heterogeneous and reveals calibration limitations

### Safe wording

Performance varies across EC classes, with EC5 illustrating a case where trend correlation remains high but absolute calibration is poor.

### Evidence

| Evidence | Source |
|---|---|
| Corrected EC table: EC5 Pearson 0.843, R2 0.059, MAE 1.383 | `results/ec_analysis_corrected/ec_wise_performance.csv` |
| EC5 mean bias -1.178 and high-tertile bias -2.755 | `results/ec_calibration/ec_calibration_summary.csv` |
| EC calibration figure | `results/ec_calibration/fig_ec_calibration_diagnostics.png` |

### Novelty angle

The paper uses EC-wise diagnostics to expose class-dependent calibration behavior, not just average performance.

### Weakness

Some EC classes have small sample sizes, especially EC6 and EC5.

### Rebuttal stance

Describe EC-wise analysis as descriptive/failure-mode analysis, not as definitive per-class benchmarking.

---

## Claim 6: DiffDock confidence is not a downstream error proxy

### Safe wording

Among successfully constructed pocket graphs, DiffDock confidence does not reliably predict downstream kcat prediction error.

### Evidence

| Evidence | Source |
|---|---|
| Confidence vs absolute error Pearson r=0.0267, p=0.413 | `results/docking_robustness/docking_robustness.json` |
| Spearman rho=0.0361, p=0.268 | `results/docking_robustness/docking_robustness.json` |
| Confidence tertile MAE remains 0.449-0.491 | `results/docking_robustness/docking_robustness.json` |

### Novelty angle

The paper warns against treating docking confidence as a generic uncertainty score for downstream enzymatic prediction.

### Weakness

Confidence is not true pose quality, and the analysis only covers successfully constructed graphs.

### Rebuttal stance

State the conclusion narrowly and explicitly: confidence is not a downstream error proxy; direct pose-quality validation remains future work.

---

## Claim 7: Current feature attribution is exploratory only

### Safe wording

Gradient-based attribution is used only as exploratory/qualitative support; rigorous feature-group importance requires normalization-aware perturbation.

### Evidence

| Evidence | Source |
|---|---|
| Node features mix one-hot, count-like, and continuous variables | `src/graph_builder_rbf.py`, `paperwriting/supplementary_info.md` |
| Feature-scale diagnostic table | `paperwriting/supplementary_info.md` |
| Interpretability section explicitly downgrades IG | `paperwriting/gemini.tex` |

### Novelty angle

The paper is methodologically careful: it does not overclaim mechanistic proof from scale-sensitive attributions.

### Weakness

No final group perturbation study yet.

### Rebuttal stance

Acknowledge and frame it as future validation; keep qualitative saliency as illustrative only.

---

## Manuscript priority ranking

| Priority | Claim | Why |
|---:|---|---|
| 1 | Pocket-centric structure-aware predictor preserves trend signal | Main contribution and strongest evidence |
| 2 | Calibration/failure-mode analysis explains limitations | Makes moderate R2 defensible |
| 3 | EC-wise heterogeneity and EC5 calibration failure | Adds biological/task-specific nuance |
| 4 | DiffDock confidence is not downstream uncertainty | Prevents overinterpretation and improves rigor |
| 5 | Feature attribution caveat | Protects paper from method criticism |
| 6 | Shared-sample baseline advantage | Useful, but must not be framed as strict homology benchmark |

## Final safe one-sentence claim

PocketGNN is a scalable, docking-derived pocket graph and ESM-2 fusion framework that preserves transferable trend signal for enzyme turnover prediction under homology-aware evaluation, while calibration, EC-wise, docking-confidence, and attribution diagnostics reveal clear limitations for future work.
