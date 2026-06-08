# Supplementary Information

## PocketGNN: A Cross-Modal Framework Unifying Local 3D Pocket Geometry and Global Sequence Semantics for Enzyme Kinetic Prediction

---

## Table of Contents

1. [Supplementary Methods](#supplementary-methods)
2. [Supplementary Tables](#supplementary-tables)
3. [Supplementary Figures](#supplementary-figures)
4. [Data Availability](#data-availability)
5. [Code Availability](#code-availability)

---

## Supplementary Methods

### S1. Data Collection and Preprocessing

#### S1.1 IntEnzyDB Data Extraction

We collected enzyme kinetic data from IntEnzyDB database, applying the following filters:
- $k_{cat}$ values in range $[10^{-2}, 10^{6}]$ s$^{-1}$
- Removal of duplicate protein-substrate pairs
- Quality filtering based on experimental conditions

**Data Statistics**:
- Total samples after filtering: 9,059 enzyme-substrate pairs
- Unique enzymes: ~3,500
- Unique substrates: ~4,200
- EC classes represented: 6 major classes (EC 1-6)

**EC Class Distribution** (test set, N=898):
- EC 1 (Oxidoreductases): 703 samples (78.3%)
- EC 2 (Transferases): 67 samples (7.5%)
- EC 3 (Hydrolases): 36 samples (4.0%)
- EC 4 (Lyases): 42 samples (4.7%)
- EC 5 (Isomerases): 31 samples (3.5%)
- EC 6 (Ligases): 18 samples (2.0%)
- EC 7: 1 sample (excluded from per-class analysis)

#### S1.2 Protein Structure Acquisition

For samples with available PDB structures (N=4,072):
1. Retrieved from RCSB PDB database
2. Cleaned to remove heteroatoms and water molecules
3. Quality checked for completeness

For samples without PDB (N=4,989):
- Sequences available for all samples
- Can be predicted using ESMFold (future work)

#### S1.3 Data Quality Control Pipeline

**Filtering Steps** (in order of application):
1. **Range filtering**: Remove kcat values outside [10^-2, 10^6] s^-1
2. **Duplicate removal**: Keep only unique enzyme-substrate pairs (same UniProt ID + SMILES)
3. **Assay condition consistency**: Prefer measurements at 25°C, pH 7.0 when multiple values exist
4. **Structure availability**: Require either PDB structure or predictable sequence
5. **SMILES validity**: Verify substrate SMILES using RDKit
6. **Outlier removal**: Exclude values >5 standard deviations from log-kcat mean

**Final Dataset Composition**:
- **Training set**: 9,059 samples (after all filters)
- **Homology split**:
  - Training: 8,620 samples
  - Validation: 996 samples
  - Test: 898 samples
- **Shared baseline subsets**:
  - CatPred overlap: 3,439 samples
  - CataPro overlap: 1,455 samples

#### S1.4 Molecular Docking Protocol

**DiffDock Configuration**:
```python
--inference_steps 20
--samples_per_complex 1
--no_final_step_noise
--batch_size 1
```

**Rationale for DiffDock over AutoDock Vina**:
- No requirement for binding site specification
- SE(3)-invariant (robust to protein orientation)
- Suitable for predicted structures without reference ligand
- Blind docking capability essential for large-scale processing

### S2. Graph Construction Details

#### S2.1 Node Features (52 dimensions)

| Feature Type | Dimensions | Description |
|--------------|-----------|-------------|
| Element Type | 10 | One-hot: C, N, O, S, P, F, Cl, Br, I, H |
| Residue Type | 21 | One-hot: 20 amino acids + LIG |
| Ligand Flag | 1 | Binary indicator (0 or 1) |
| Min Distance | 1 | Distance to nearest neighbor |
| Electronic | 16 | Electron configuration features |
| Atomic Props | 3 | Mass, electronegativity, radius |

#### S2.2 Edge Features (24 dimensions)

| Feature Type | Dimensions | Formula | Range |
|--------------|-----------|---------|-------|
| RBF Distance | 16 | $\phi(d) = \exp(-\gamma(d-\mu)^2)$ | 0-8Å |
| Bond Angles | 4 | $\theta_{ijk}$ for edge neighbors | 0-π |
| Dihedral Angles | 4 | $\phi_{ijkl}$ for edge quartets | -π to π |

**RBF Centers**: Evenly spaced from 0 to 8Å
**γ parameter**: 0.5 Å$^{-2}$

#### S2.3 Graph Construction Algorithm

```python
# Pseudocode
1. Load protein-ligand complex PDB
2. Extract atoms within 5Å of ligand (pocket)
3. Build radius graph with 4.0Å cutoff
4. Compute node features (52-dim)
5. Compute edge features (24-dim RBF + angles)
6. Normalize features (optional)
7. Store as PyTorch Geometric Data object
```

### S3. Model Architecture Details

#### S3.1 PocketGNNKcatOnly Hyperparameters

| Hyper parameter | Value | Tuning Range | Selection Method |
|-----------------|-------|--------------|------------------|
| Hidden dimension | 128 | [64, 128, 256] | Grid search |
| Number of layers | 3 | [2, 3, 4, 5] | Validation loss |
| Attention heads | 4 | [2, 4, 8] | Grid search |
| Dropout rate | 0.3 | [0.0, 0.1, 0.3, 0.5] | Validation loss |
| Learning rate | 1e-3 | [1e-4, 1e-3, 1e-2] | Validation loss |
| Weight decay | 1e-4 | [0, 1e-5, 1e-4] | Regularization |
| Batch size | 32 | [16, 32, 64] | GPU memory |
| Pooling type | set2set | [mean, attention, set2set] | Ablation |

#### S3.2 Training Configuration

- **Optimizer**: Adam with AMSGrad
- **Loss function**: Mean Squared Error (MSE)
- **Scheduler**: ReduceLROnPlateau (patience=20, factor=0.5)
- **Early stopping**: patience=50 epochs
- **Max epochs**: 500
- **Gradient clipping**: max_norm=1.0

#### S3.3 Computational Resources

**Training Hardware**:
- **Primary GPU**: NVIDIA RTX 3090 (24GB VRAM) or equivalent
- **Alternative GPUs**: RTX 3080, A6000, V100 (16-32GB VRAM)
- **CPU**: AMD Ryzen 9 5950X or Intel Xeon equivalent
- **RAM**: 64GB DDR4 recommended
- **Storage**: 500GB SSD for datasets and checkpoints

**Training Time**:
- **Full model (9,059 samples)**: 3-6 hours per run
- **Homology split training**: 2-4 hours
- **Epoch time**: ~1-2 minutes/epoch (batch_size=32)
- **Total epochs**: 100-300 (with early stopping)
- **Checkpoint selection**: Based on validation loss

**Inference Time**:
- **Per sample**: <1 second on GPU (batch processing)
- **898-sample test set**: ~30 seconds total
- **CPU inference**: 5-10 seconds per sample (not recommended)

**DiffDock Docking**:
- **Per sample**: 30-90 seconds (single-sample mode, 20 inference steps)
- **Batch mode**: Not used in this study (memory constraints)
- **GPU vs CPU**: 10-20x speedup on GPU
- **Failed dockings**: ~5-10% rate (pose quality or convergence issues)

**Memory Usage**:
- **Training peak VRAM**: 8-12GB (batch_size=32, hidden_dim=128)
- **Inference VRAM**: 2-4GB per sample
- **Graph dataset memory**: ~2-4GB RAM for 9,059 samples

### S4. Baseline Method Reproduction

#### S4.1 CatPred

- Used official implementation from GitHub
- ESM-2 embeddings (650M model)
- Evaluated on our benchmark CSV and aligned on shared samples for paired comparison
- Hyperparameters: default from paper

#### S4.2 CataPro

- Official codebase
- Fine-tuned ProtBERT model
- Predictions aligned to our sample IDs before paired comparison
- Hyperparameters: optimized per their protocol

#### S4.3 DLKcat & UniKP

- Re-implemented based on published methods
- Sequence-only inputs
- Morgan fingerprints for ligands
- Cross-validation protocol matched

---

## Supplementary Tables

### Table S1: Verified data files used in this study

| File / split | Samples | Role |
|--------------|---------|------|
| `data/processed/kcat_full_1213.pt` | 9,059 | Full processed graph dataset used for random-split style experiments |
| `data/processed/kcat_merged_hom40_train.pt` | 8,620 | Homology-aware training set |
| `data/processed/kcat_merged_hom40_val.pt` | 996 | Homology-aware validation set |
| `data/processed/kcat_merged_hom40_test.pt` | 898 | Homology-aware test set used for main OOD evaluation |
| `data/raw/kcat_test_results.csv` | 3,444 | Benchmark CSV for shared-sample baseline comparison |
| `data/processed/kcat_test_new_diffdock.csv` | 940 | DiffDock subset used for docking robustness analysis |

### Table S2: Per-EC Class Performance

| EC Class | Enzyme Type | Test Samples | Pearson r | R² | MAE |
|----------|-------------|--------------|-----------|-----|-----|
| EC 1 | Oxidoreductases | 703 | 0.667 | 0.350 | 0.900 |
| EC 2 | Transferases | 67 | 0.773 | 0.503 | 0.559 |
| EC 3 | Hydrolases | 36 | 0.885 | 0.376 | 0.932 |
| EC 4 | Lyases | 42 | 0.813 | 0.422 | 1.047 |
| EC 5 | Isomerases | 31 | 0.843 | 0.059 | 1.383 |
| EC 6 | Ligases | 18 | 0.973 | 0.615 | 0.932 |
| Overall | All annotated test samples | 898 | 0.716 | 0.387 | 0.901 |

EC 7 contains one sample and is omitted from the per-class metric rows. These values are computed from `results/test_hom40_evaluation/test_predictions.csv` aligned to `data/processed/kcat_merged_hom40_test.pt`.

### Table S3: Feature-scale diagnostic for the graph inputs

| Feature group | Approximate observed range | Notes for interpretation |
|---------------|----------------------------|--------------------------|
| Element and residue one-hot | 0-1 | Categorical indicators; zero-baseline interpolation has no direct physical meaning |
| Ligand flag | 0-1 | Binary indicator |
| Nearest-neighbor distance | 0.50-1.82 | Continuous local geometry descriptor |
| Electronic occupancy descriptors | 0-6 | Count-like descriptors, larger scale than one-hot features |
| Atomic mass | 12.01-32.06 | Continuous physicochemical property, not standardized in current model |
| Electronegativity | 2.55-3.44 | Continuous physicochemical property |
| Atomic radius | 0.66-1.05 | Continuous physicochemical property |
| RBF distance edge features | approximately 0-1 | Bounded radial basis encoding |
| Angle and dihedral edge summaries | -1 to 1 | Cosine-based geometry summaries |

Training and inference use the same feature construction, so the predictive evaluation is internally consistent. However, raw gradient magnitudes can be affected by these mixed scales; quantitative attribution should therefore be interpreted cautiously unless re-evaluated with train-set-fitted standardization and group perturbation.

### Table S4: Shared-sample benchmark comparison

| Shared subset | Method | N | Pearson r | R² | MAE | RMSE |
|---------------|--------|---|-----------|-----|-----|------|
| CatPred overlap | CatPred | 3,439 | 0.608 | 0.165 | 0.942 | 1.405 |
| CatPred overlap | **PocketGNN** | **3,439** | **0.864** | **0.745** | **0.479** | **0.775** |
| CataPro overlap | CataPro | 1,455 | 0.683 | 0.444 | 0.892 | 1.178 |
| CataPro overlap | **PocketGNN** | **1,455** | **0.868** | **0.752** | **0.487** | **0.787** |

### Table S5: Stratified paired significance on shared subsets

| Comparison | Stratification | Pearson advantage range | MAE advantage range | Significance |
|------------|----------------|-------------------------|---------------------|--------------|
| PocketGNN vs CatPred | Sequence length tertiles | 0.207-0.281 | 0.391-0.544 | all p = 0.0005 |
| PocketGNN vs CatPred | Ligand heavy atom tertiles | 0.244-0.286 | 0.413-0.547 | all p = 0.0005 |
| PocketGNN vs CataPro | Sequence length tertiles | 0.158-0.227 | 0.355-0.433 | all p = 0.0005 |
| PocketGNN vs CataPro | Ligand heavy atom tertiles | 0.167-0.208 | 0.394-0.418 | all p = 0.0005 |

### Table S6: Docking robustness on the DiffDock subset

| Metric | Result |
|--------|--------|
| Samples | 940 |
| Overall Pearson r | 0.853 |
| Overall R² | 0.720 |
| Overall MAE | 0.473 |
| confidence vs abs error | Pearson r = 0.0267, p = 0.413 |
| confidence vs abs error | Spearman rho = 0.0361, p = 0.268 |
| low-confidence tertile | Pearson r = 0.886, MAE = 0.449 |
| mid-confidence tertile | Pearson r = 0.835, MAE = 0.481 |
| high-confidence tertile | Pearson r = 0.834, MAE = 0.491 |

These results show that DiffDock confidence is not a reliable downstream error proxy among successfully constructed graphs. They should not be used as a substitute for direct pose-quality validation, because confidence is not the same measurement as experimental pose RMSD.

### Table S7: Error correlations and density-aware confidence bins

| Variable vs absolute error | Pearson r | p-value | Spearman rho | p-value |
|----------------------------|-----------|---------|--------------|---------|
| DiffDock confidence | 0.0267 | 0.413 | 0.0361 | 0.268 |
| Number of pocket nodes | -0.0450 | 0.168 | -0.0419 | 0.199 |
| Number of edges | -0.0405 | 0.214 | -0.0423 | 0.195 |

Confidence deciles have similar sample counts by construction; visible large-error points in dense scatter regions should therefore be interpreted as a sample-density effect rather than a monotonic confidence-error trend.

| Confidence decile | N | MAE | Median AE | 90th percentile AE |
|-------------------|---:|----:|----------:|-------------------:|
| -4.54 to -2.16 | 94 | 0.472 | 0.264 | 1.095 |
| -2.16 to -1.66 | 97 | 0.401 | 0.246 | 0.859 |
| -1.66 to -1.33 | 93 | 0.511 | 0.239 | 1.400 |
| -1.33 to -1.11 | 94 | 0.404 | 0.211 | 0.909 |
| -1.11 to -0.89 | 92 | 0.585 | 0.254 | 1.341 |
| -0.89 to -0.72 | 95 | 0.394 | 0.292 | 0.737 |
| -0.72 to -0.56 | 97 | 0.470 | 0.270 | 1.294 |
| -0.56 to -0.28 | 93 | 0.478 | 0.247 | 0.981 |
| -0.28 to -0.03 | 91 | 0.502 | 0.286 | 1.458 |
| -0.03 to 1.05 | 94 | 0.525 | 0.320 | 1.184 |

### Table S8: Prediction bias across true-kcat quantile bins

This post-hoc calibration diagnostic uses the same 898 predictions as the 40% homology-split main test. Residual is defined as predicted minus true $\log_{10}(k_{cat})$. The model compresses the dynamic range of predictions: low true-kcat enzymes are over-predicted, high true-kcat enzymes are under-predicted, and the central kinetic range is best calibrated.

| True-kcat bin | N | True mean | Pred mean | Bias | MAE | 90th percentile AE |
|---------------|---:|----------:|----------:|-----:|----:|-------------------:|
| -5.52 to -1.16 | 90 | -2.138 | -0.188 | 1.950 | 1.950 | 3.319 |
| -1.16 to -0.42 | 92 | -0.803 | 0.092 | 0.895 | 0.911 | 1.553 |
| -0.42 to 0.03 | 88 | -0.159 | 0.240 | 0.399 | 0.472 | 0.886 |
| 0.03 to 0.38 | 92 | 0.216 | 0.404 | 0.187 | 0.380 | 0.657 |
| 0.38 to 0.64 | 88 | 0.524 | 0.508 | -0.016 | 0.243 | 0.682 |
| 0.64 to 0.98 | 89 | 0.816 | 0.579 | -0.237 | 0.323 | 0.852 |
| 0.98 to 1.40 | 94 | 1.178 | 0.694 | -0.483 | 0.502 | 0.830 |
| 1.40 to 1.96 | 85 | 1.672 | 0.777 | -0.895 | 0.895 | 1.314 |
| 1.96 to 2.54 | 90 | 2.267 | 0.982 | -1.285 | 1.285 | 1.657 |
| 2.54 to 6.03 | 90 | 3.280 | 1.237 | -2.044 | 2.044 | 3.146 |

### Table S9: EC-specific calibration diagnostics

This post-hoc diagnostic uses `results/ec_analysis_corrected/ec_aligned_predictions.csv`. The calibration slope is the slope of a linear fit from true $\log_{10}(k_{cat})$ to predicted $\log_{10}(k_{cat})$ within each EC class. Slopes below 1 indicate compressed prediction dynamic range. High-tertile bias is the mean residual (predicted minus true) among samples in the highest true-kcat tertile within that EC class.

| EC class | N | Mean bias | Calibration slope | High-tertile bias | MAE | Pearson r | R² |
|----------|---:|----------:|------------------:|------------------:|----:|----------:|---:|
| EC 1 | 703 | -0.063 | 0.242 | -1.270 | 0.900 | 0.667 | 0.350 |
| EC 2 | 67 | -0.224 | 0.425 | -0.764 | 0.559 | 0.773 | 0.503 |
| EC 3 | 36 | -0.648 | 0.406 | -1.523 | 0.932 | 0.885 | 0.376 |
| EC 4 | 42 | -0.217 | 0.277 | -1.651 | 1.047 | 0.813 | 0.422 |
| EC 5 | 31 | -1.178 | 0.303 | -2.755 | 1.383 | 0.843 | 0.059 |
| EC 6 | 18 | -0.187 | 0.394 | -1.322 | 0.932 | 0.973 | 0.615 |

EC 5 is the clearest example where high rank/trend correlation coexists with poor absolute calibration: its high true-kcat tertile is under-predicted by 2.755 log units on average. This supports the main-text interpretation that EC-wise differences reflect calibration and sample-support effects rather than uniformly strong per-class generalization.

### Table S10: Failure-mode insight diagnostics

This diagnostic uses `scripts/analyze_failure_insights.py`, the current homology-split prediction file, and the aligned homology-split graph dataset. It is intended to explain where aggregate errors come from, not to introduce a new trained model. The cross-fitted affine recalibration row uses held-out labels post hoc within the test set and should therefore be interpreted only as a calibration diagnostic.

| Diagnostic | Value | Interpretation |
|------------|------:|----------------|
| Raw predicted-vs-true slope | 0.269 | Predictions preserve ranking but compress the kinetic dynamic range |
| Raw Pearson / R² / MAE | 0.716 / 0.387 / 0.901 | Main homology-split performance |
| 5-fold post-hoc affine-calibrated R² / MAE | 0.508 / 0.786 | Diagnostic evidence that part of the error is affine calibration rather than complete signal loss |
| Lowest + highest true-kcat deciles SSE share | 66.0% | Extreme kinetic regimes dominate RMSE and R² |
| Worst 10% absolute-error samples SSE share | 53.3% | A small tail of failures contributes disproportionately to squared error |
| Spearman(error, n_nodes) | -0.002 | Pocket graph size is not a meaningful error driver |
| Spearman(error, n_edges) | 0.004 | Edge count is not a meaningful error driver |
| Spearman(error, substrate heavy atoms) | -0.030 | Substrate size is not a meaningful error driver |
| Spearman(error, sequence length) | 0.061 | Sequence length has at most weak association with error |

The main conclusion is that the current homology-split limitation is primarily a calibration and kinetic-range-support problem. Simple graph-size, pocket-size, sequence-length, and substrate-size descriptors do not explain most residual variation, suggesting that future work should prioritize calibration-aware losses, better support for high/low $k_{cat}$ regimes, assay-condition modeling, and uncertainty calibration rather than treating graph construction size as the dominant failure source.

---

## Supplementary Figures

### Figure S1: Data Distribution Overview

**Description**: Distribution of log10(kcat) values across the dataset.

**Key Statistics**:
- Mean: 0.42 log10(s^-1)
- Median: 0.35 log10(s^-1)
- Range: -5.52 to 6.03 log10(s^-1)
- Distribution shows slight right skew

**Note**: Additional distribution plots available in the GitHub repository.

### Figure S2: Model Training Dynamics

**Description**: Training and validation loss curves for the main PocketGNN model.

**Key Observations**:
- Convergence achieved within ~200 epochs
- Validation loss plateaus with early stopping
- No severe overfitting observed

**Note**: Training curves available in `outputs/kcat_enhanced_run/` directory.

### Figure S3: Residual Analysis and Error Distribution

**Description**: Comprehensive residual analysis showing prediction error patterns.

**Sub-panels**:
- A. Residuals vs. predicted values
- B. Error distribution by EC class
- C. Error vs. experimental kcat values
- D. Q-Q plot for normality assessment

**Note**: Residual plots generated from `results/test_hom40_evaluation/test_predictions.csv`.

### Figure S4: Attention Weight Visualization

**Description**: GAT attention weights mapped onto pocket structures.

**Key Features**:
- Attention集中在活性位点残基
- 底物结合区域显示高attention权重
- 催化残基被模型识别为重要

**Note**: Case study visualizations available in `paperwriting/visualize.png` (ALDH2 example).

### Figure S5: Learned Representation Space

**Description**: t-SNE visualization of learned pocket representations.

**Color Coding**:
- By EC class: Shows clustering by enzyme function
- By kcat value: Reveals kinetic trends in embedding space

**Note**: Visualization scripts available in `scripts/visualize_tsne_embeddings.py`.

### Figure S6: Exploratory Feature Attribution

**Panel A** (`figS12_node_feature_importance.png`):
- Top-20 most important node features (52-dim atom descriptors)
- Exploratory gradient-based attribution on mixed-scale node inputs
- Not used as a quantitative mechanistic claim in the main text

**Panel B** (`figS12_edge_feature_importance.png`):
- Top-20 most important edge features (24-dim geometric encodings)
- Exploratory attribution over RBF, angle, and dihedral channels
- Requires normalization-aware group perturbation for rigorous quantitative comparison

**Panel C** (`figS12b_feature_type_importance.png`):
- Preliminary decomposition of edge-channel sensitivity
- Reported as exploratory only because raw gradient magnitudes are scale-dependent
- Future validation should use train-set-fitted feature standardization and group masking/permutation

### Figure S7: Prediction Bias and Calibration

`results/bias_calibration/fig_prediction_bias_calibration.png`

- Left: scatter plot with true-kcat quantile-bin means overlaid against the ideal calibration diagonal
- Right: mean residual and MAE across true-kcat quantile bins
- Supports the interpretation that homology-split errors are partly driven by dynamic-range compression rather than random noise alone

### Figure S8: EC-specific Calibration Diagnostics

`results/ec_calibration/fig_ec_calibration_diagnostics.png`

- Mean true and predicted $\log_{10}(k_{cat})$ by EC class
- EC-specific mean bias and calibration slopes
- Pearson-vs-$R^2$ panel showing cases where trend preservation and absolute calibration diverge

### Figure S9: Homology-Split Failure-Mode Insight Diagnostics

`results/failure_insights/fig_failure_insights_calibration.png`

- Raw prediction compression against the ideal calibration diagonal
- Residual sign transition from low-kcat over-prediction to high-kcat under-prediction
- Cross-fitted affine recalibration as a post-hoc diagnostic, not as a deployable model
- Squared-error share by true-kcat decile, showing that kinetic extremes dominate aggregate error

### Figure S10: Error Driver Correlations

`results/failure_insights/fig_error_driver_correlations.png`

- Spearman correlations between absolute error and target/graph/substrate descriptors
- Target scale and prediction scale dominate error behavior
- Graph size, edge count, substrate size, and sequence length show weak associations with absolute error

---

### S5. Interpretability Analysis Methods

#### S5.1 Exploratory Integrated Gradients

We used Integrated Gradients (IG)~\citep{sundararajan2017axiomatic} as an exploratory diagnostic rather than as definitive mechanistic evidence. This distinction is important because PocketGNN node features include one-hot categorical variables, count-like electronic descriptors, and continuous physicochemical quantities on different scales. A zero-vector baseline is convenient computationally, but it does not define a physically meaningful interpolation path for every categorical feature.

**Algorithm**:
For an input feature $x$ and baseline $x'$ (zero vector), the attribution is computed as:

$$\text{IG}(x) = (x - x') \times \int_{\alpha=0}^{1} \frac{\partial f(x' + \alpha(x - x'))}{\partial x} d\alpha$$

In practice, we approximate the integral using Riemann sum with $n=50$ steps:

$$\text{IG}(x) \approx (x - x') \times \frac{1}{n} \sum_{k=1}^{n} \frac{\partial f(x' + \frac{k}{n}(x - x'))}{\partial x}$$

**Implementation Details**:
- **Baseline**: Zero vector, used only for exploratory diagnostics
- **Interpolation steps**: 50
- **Feature types analyzed**:
  - Node features (52-dim): mixed categorical, count-like, and continuous atom descriptors
  - Edge features (24-dim): RBF, angle, and dihedral encodings
- **Aggregation**: Sum absolute attribution scores across all nodes/edges
- **Interpretation**: Relative percentages are not used as primary evidence because they can be affected by feature scale and baseline choice

**Sample Selection**:
We analyzed 100 test enzyme-substrate pairs for feature attribution aggregation.
The illustrative catalytic-residue visualization is reported as a separate case study.

**Computational Cost**: on the order of seconds per sample on GPU for 50-step attribution

#### S5.2 Feature Decomposition Caveat

For exploratory analysis, the 24-dimensional edge features were decomposed into three groups:

| Feature Type | Dimensions | Indices | Description |
|--------------|-----------|---------|-------------|
| RBF Distance Encoding | 16 | [0:16] | Gaussian radial basis functions (0-8Å) |
| Bond Angles | 4 | [16:20] | $\theta_{ijk}$ for edge neighbor pairs |
| Dihedral Angles | 4 | [20:24] | $\phi_{ijkl}$ for edge atom quartets |

For each group, raw absolute attribution scores can be summed across dimensions:

$$\text{Importance}(\text{group}) = \sum_{i \in \text{group}} |\text{IG}_i|$$

These relative contributions are useful for hypothesis generation, but not sufficient for a quantitative mechanistic claim. A stricter follow-up analysis should compare feature groups by masking or permuting whole groups under the actual main-model configuration, ideally after train-set-fitted feature standardization.

#### S5.3 Validation Against Known Catalytic Residues

For the ALDH2 case study (Figure 3), we validated model attention against experimentally characterized catalytic residues:

**Known catalytic residues** (from literature):
- Cys302: Catalytic nucleophile
- Glu268: Proton abstractor
- Asn169: Substrate orientation

**Model saliency analysis**:
We computed Input × Gradient saliency for each atom:

$$\text{Saliency}(i) = |x_i \times \nabla_{x_i} f(x)|$$

This case study is used qualitatively to verify that high-saliency regions coincide with known catalytic machinery, rather than as a standalone quantitative benchmark.

#### S5.4 Reproducibility

All interpretability analysis scripts are available in the repository:
- `scripts/analyze_feature_importance.py`: exploratory Integrated Gradients implementation
- `scripts/visualize_attention_weights.py`: Attention heatmap generation
- `scripts/select_interpretability_cases.py`: Representative case selection
- `scripts/investigate_outliers.py`: Error and outlier analysis

**Random seeds**: Fixed at 42 for all analyses to ensure reproducibility.

---

## Data Availability

**Training Data**:
- Source: IntEnzyDB (publicly available)
- Processed dataset: Will be released upon publication
- URL: [GitHub repository]

**Test Data**:
- 40% homology split test set
- Available in supplementary materials

**Protein Structures**:
- PDB IDs provided in supplementary dataset
- AlphaFold structures for predicted proteins

---

## Code Availability

**GitHub Repository**: https://github.com/RektonLee/PGNN_final

**Includes**:
- Complete training/evaluation code
- Pre-trained model weights
- DiffDock integration scripts
- Graph construction tools
- Visualization utilities

**License**: MIT

**Dependencies**:
```
python>=3.9
pytorch>=2.0
torch-geometric>=2.3
rdkit>=2022.9
biopython>=1.79
transformers>=4.25
```

**Installation**:
```bash
git clone https://github.com/[user]/PocketGNN
cd PocketGNN
pip install -r requirements.txt
```

---

## References

[Supplementary references not in main text]

1. Corso, G. et al. DiffDock: Diffusion Steps, Twists, and Turns for Molecular Docking. ICLR 2023.
2. Lin, Z. et al. Evolutionary-scale prediction of atomic-level protein structure with a language model. Science 379, 1123-1130 (2023).
3. [Additional method-specific references]
