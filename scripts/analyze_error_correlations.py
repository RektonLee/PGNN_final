#!/usr/bin/env python3
"""
Prediction Error Analysis
分析预测误差与结构特征的相关性，识别导致预测困难的因素
"""

import sys
sys.path.insert(0, 'src')

import torch
import pandas as pd
import numpy as np
from scipy.stats import pearsonr, spearmanr
import json
import os

print("="*80)
print("Prediction Error Analysis")
print("="*80)

# Load test results
print("\n[1/5] Loading test results...")
test_csv = 'data/processed/kcat_test_results.csv'
test_pt = 'data/processed/kcat_merged_hom40_test.pt'

# Load CSV for metadata
df = pd.read_csv(test_csv)
print(f"Test CSV: {len(df)} samples")

# Load PT for graph data
test_data = torch.load(test_pt, weights_only=False)
print(f"Test PT: {len(test_data)} samples")

# Load predictions
pred_csv = 'results/test_predictions/test_predictions.csv'
if os.path.exists(pred_csv):
    pred_df = pd.read_csv(pred_csv)
    print(f"Predictions: {len(pred_df)} samples")
else:
    print(f"Warning: {pred_csv} not found, using t-SNE embeddings as fallback")
    pred_df = pd.read_csv('results/tsne_analysis/tsne_embeddings.csv')
    # Map sample_idx to actual samples
    pred_df['sample_id'] = [test_data[i].sample_id if hasattr(test_data[i], 'sample_id') else f'sample_{i}' for i in pred_df['sample_idx']]

print("\n[2/5] Computing structural features...")

# Extract features from graph data
features = []
for i, data in enumerate(test_data):
    feature_dict = {
        'sample_idx': i,
        'n_nodes': data.x.shape[0],  # Number of atoms in pocket
        'n_edges': data.edge_index.shape[1],  # Number of edges
        'avg_degree': data.edge_index.shape[1] / data.x.shape[0] if data.x.shape[0] > 0 else 0,
        'has_seq_emb': 1 if hasattr(data, 'seq_embedding') else 0,
    }

    # Extract ligand-specific features if available
    if hasattr(data, 'x'):
        # Check for ligand flag (dimension 31 in node features)
        ligand_mask = data.x[:, 31] > 0.5  # Ligand flag is index 31
        n_ligand_atoms = ligand_mask.sum().item()
        n_protein_atoms = (~ligand_mask).sum().item()

        feature_dict['n_ligand_atoms'] = n_ligand_atoms
        feature_dict['n_protein_atoms'] = n_protein_atoms
        feature_dict['ligand_ratio'] = n_ligand_atoms / data.x.shape[0] if data.x.shape[0] > 0 else 0

    # Add EC class if available
    if hasattr(data, 'ec'):
        ec = data.ec
        try:
            feature_dict['ec_class'] = int(ec.split('.')[0]) if ec != 'Unknown' else 0
        except:
            feature_dict['ec_class'] = 0
    else:
        feature_dict['ec_class'] = 0

    # Add ground truth
    if hasattr(data, 'y'):
        feature_dict['y_true'] = data.y.item()

    features.append(feature_dict)

features_df = pd.DataFrame(features)
print(f"Extracted features: {features_df.shape}")
print(f"Feature columns: {list(features_df.columns)}")

# Merge with predictions
if 'sample_idx' in pred_df.columns:
    merged_df = features_df.merge(pred_df[['sample_idx', 'prediction']], on='sample_idx', how='left')
else:
    # If no sample_idx, assume same order
    merged_df = features_df.copy()
    merged_df['prediction'] = pred_df['prediction'].values[:len(features_df)]

# Compute prediction errors
merged_df['error'] = merged_df['prediction'] - merged_df['y_true']
merged_df['abs_error'] = merged_df['error'].abs()
merged_df['squared_error'] = merged_df['error'] ** 2

print(f"\nMerged data: {merged_df.shape}")
print(f"Samples with predictions: {merged_df['prediction'].notna().sum()}")

print("\n[3/5] Computing correlations...")

# Features to correlate with error
feature_cols = ['n_nodes', 'n_edges', 'avg_degree', 'n_ligand_atoms', 'n_protein_atoms', 'ligand_ratio']

# Correlation results
correlations = []
for feature in feature_cols:
    if feature not in merged_df.columns:
        continue

    # Remove NaN values
    valid_mask = merged_df[feature].notna() & merged_df['abs_error'].notna()
    if valid_mask.sum() < 10:
        continue

    x = merged_df.loc[valid_mask, feature].values
    y = merged_df.loc[valid_mask, 'abs_error'].values

    # Pearson correlation
    r_pearson, p_pearson = pearsonr(x, y)

    # Spearman correlation (non-linear)
    r_spearman, p_spearman = spearmanr(x, y)

    correlations.append({
        'feature': feature,
        'pearson_r': float(r_pearson),
        'pearson_p': float(p_pearson),
        'spearman_r': float(r_spearman),
        'spearman_p': float(p_spearman),
        'n_samples': int(valid_mask.sum())
    })

    print(f"{feature:20s}: Pearson r={r_pearson:6.3f} (p={p_pearson:.3e}), Spearman ρ={r_spearman:6.3f}")

corr_df = pd.DataFrame(correlations)

print("\n[4/5] Analyzing error distribution by feature bins...")

# Bin analysis for key features
bin_analysis = {}
for feature in ['n_nodes', 'n_ligand_atoms', 'ec_class']:
    if feature not in merged_df.columns:
        continue

    if feature == 'ec_class':
        # Use EC classes as bins
        bins = merged_df['ec_class'].unique()
        bin_labels = [f'EC {int(ec)}' for ec in sorted(bins) if ec > 0]
        binned = merged_df[merged_df['ec_class'] > 0].copy()
        binned['bin'] = binned['ec_class'].apply(lambda x: f'EC {int(x)}')
    else:
        # Create 5 bins
        n_bins = 5
        binned = merged_df.copy()
        binned['bin'], bin_edges = pd.cut(merged_df[feature], bins=n_bins, retbins=True, labels=False)
        bin_labels = [f'{bin_edges[i]:.1f}-{bin_edges[i+1]:.1f}' for i in range(n_bins)]
        binned['bin'] = binned['bin'].apply(lambda x: bin_labels[int(x)] if pd.notna(x) else 'NA')

    # Compute statistics per bin
    bin_stats = binned.groupby('bin')['abs_error'].agg(['count', 'mean', 'std', 'median', 'min', 'max']).reset_index()
    bin_analysis[feature] = bin_stats.to_dict('records')

    print(f"\n{feature} bin analysis:")
    print(bin_stats.to_string(index=False))

print("\n[5/5] Saving results...")

output_dir = 'results/error_analysis'
os.makedirs(output_dir, exist_ok=True)

# Save merged data
merged_df.to_csv(f'{output_dir}/error_analysis_data.csv', index=False)
print(f"✅ Data saved to: {output_dir}/error_analysis_data.csv")

# Save correlations
corr_df.to_csv(f'{output_dir}/error_correlations.csv', index=False)
print(f"✅ Correlations saved to: {output_dir}/error_correlations.csv")

# Save bin analysis
with open(f'{output_dir}/error_bin_analysis.json', 'w') as f:
    json.dump(bin_analysis, f, indent=2)
print(f"✅ Bin analysis saved to: {output_dir}/error_bin_analysis.json")

# Save summary statistics
summary = {
    'n_samples': int(len(merged_df)),
    'n_with_predictions': int(merged_df['prediction'].notna().sum()),
    'mean_abs_error': float(merged_df['abs_error'].mean()),
    'std_abs_error': float(merged_df['abs_error'].std()),
    'median_abs_error': float(merged_df['abs_error'].median()),
    'max_abs_error': float(merged_df['abs_error'].max()),
    'correlations': correlations,
    'feature_statistics': {
        feature: {
            'mean': float(merged_df[feature].mean()),
            'std': float(merged_df[feature].std()),
            'min': float(merged_df[feature].min()),
            'max': float(merged_df[feature].max()),
            'median': float(merged_df[feature].median())
        }
        for feature in feature_cols if feature in merged_df.columns
    }
}

with open(f'{output_dir}/error_analysis_summary.json', 'w') as f:
    json.dump(summary, f, indent=2)
print(f"✅ Summary saved to: {output_dir}/error_analysis_summary.json")

# Generate plotting script
plot_script = """
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

# Load data
df = pd.read_csv('results/error_analysis/error_analysis_data.csv')
corr_df = pd.read_csv('results/error_analysis/error_correlations.csv')

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.dpi'] = 300

# Create figure with 2x2 subplots
fig, axes = plt.subplots(2, 2, figsize=(14, 12))

# Plot 1: Error vs Pocket Size (n_nodes)
ax = axes[0, 0]
scatter = ax.scatter(df['n_nodes'], df['abs_error'],
                    c=df['ec_class'], cmap='Set2', alpha=0.5, s=20)
ax.set_xlabel('Number of Pocket Atoms', fontweight='bold')
ax.set_ylabel('Absolute Error (log10 kcat)', fontweight='bold')
ax.set_title('Prediction Error vs Pocket Size', fontweight='bold')
cbar = plt.colorbar(scatter, ax=ax)
cbar.set_label('EC Class', fontweight='bold')
ax.grid(True, alpha=0.3)

# Add correlation text
r = corr_df[corr_df['feature']=='n_nodes']['pearson_r'].values[0]
p = corr_df[corr_df['feature']=='n_nodes']['pearson_p'].values[0]
ax.text(0.05, 0.95, f'Pearson r={r:.3f}\\np={p:.2e}',
        transform=ax.transAxes, fontsize=10, verticalalignment='top',
        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

# Plot 2: Error vs Ligand Atoms
ax = axes[0, 1]
ax.scatter(df['n_ligand_atoms'], df['abs_error'], alpha=0.5, s=20, c='steelblue')
ax.set_xlabel('Number of Ligand Atoms', fontweight='bold')
ax.set_ylabel('Absolute Error (log10 kcat)', fontweight='bold')
ax.set_title('Prediction Error vs Ligand Complexity', fontweight='bold')
ax.grid(True, alpha=0.3)

r = corr_df[corr_df['feature']=='n_ligand_atoms']['pearson_r'].values[0]
p = corr_df[corr_df['feature']=='n_ligand_atoms']['pearson_p'].values[0]
ax.text(0.05, 0.95, f'Pearson r={r:.3f}\\np={p:.2e}',
        transform=ax.transAxes, fontsize=10, verticalalignment='top',
        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

# Plot 3: Error distribution by EC class
ax = axes[1, 0]
ec_classes = sorted([c for c in df['ec_class'].unique() if c > 0])
ec_errors = [df[df['ec_class']==ec]['abs_error'].values for ec in ec_classes]
bp = ax.boxplot(ec_errors, labels=[f'EC {int(ec)}' for ec in ec_classes],
                patch_artist=True, showmeans=True)
for patch in bp['boxes']:
    patch.set_facecolor('lightblue')
ax.set_xlabel('EC Class', fontweight='bold')
ax.set_ylabel('Absolute Error (log10 kcat)', fontweight='bold')
ax.set_title('Error Distribution by Enzyme Class', fontweight='bold')
ax.grid(True, alpha=0.3, axis='y')

# Plot 4: Feature correlation heatmap
ax = axes[1, 1]
corr_matrix = corr_df[['feature', 'pearson_r']].set_index('feature')
corr_matrix = corr_matrix.T
sns.heatmap(corr_matrix, annot=True, fmt='.3f', cmap='RdBu_r', center=0,
            vmin=-0.5, vmax=0.5, ax=ax, cbar_kws={'label': 'Pearson r'})
ax.set_title('Feature-Error Correlations', fontweight='bold')
ax.set_xlabel('')
ax.set_ylabel('')

plt.tight_layout()
plt.savefig('results/error_analysis/figS4_error_analysis.png', dpi=300, bbox_inches='tight')
print('Figure saved to: results/error_analysis/figS4_error_analysis.png')
"""

with open(f'{output_dir}/plot_error_analysis.py', 'w') as f:
    f.write(plot_script)
print(f"✅ Plotting script saved to: {output_dir}/plot_error_analysis.py")

print("\n" + "="*80)
print("Summary")
print("="*80)
print(f"Total samples analyzed: {len(merged_df)}")
print(f"Mean absolute error: {merged_df['abs_error'].mean():.3f}")
print(f"Median absolute error: {merged_df['abs_error'].median():.3f}")
print("\nKey findings:")
for _, row in corr_df.iterrows():
    if abs(row['pearson_r']) > 0.1:
        direction = "increases" if row['pearson_r'] > 0 else "decreases"
        print(f"  - {row['feature']}: Error {direction} with feature (r={row['pearson_r']:.3f})")
print("="*80)

print("\n✅ Error analysis completed!")
print(f"Results saved to: {output_dir}/")
print("\nTo generate plots, run:")
print(f"  python {output_dir}/plot_error_analysis.py")
