#!/usr/bin/env python3
"""
t-SNE Visualization of Learned Embeddings
可视化模型学到的表征，按EC类别着色
"""

import sys
sys.path.insert(0, 'src')

import torch
import torch.nn as nn
import pandas as pd
import numpy as np
from sklearn.manifold import TSNE
from sklearn.decomposition import PCA
import json
import os

print("="*80)
print("t-SNE Visualization of Learned Embeddings")
print("="*80)

# Load test dataset
print("\n[1/6] Loading test dataset...")
test_data = torch.load('data/processed/kcat_merged_hom40_test.pt', weights_only=False)
print(f"Test dataset: {len(test_data)} samples")

# Load best model
print("\n[2/6] Loading best model...")
model_path = 'outputs/kcat_esm_norm_fix/best_model.pt'
checkpoint = torch.load(model_path, map_location='cpu', weights_only=False)

# Extract model config from checkpoint
if 'model_state_dict' in checkpoint:
    state_dict = checkpoint['model_state_dict']
elif 'state_dict' in checkpoint:
    state_dict = checkpoint['state_dict']
else:
    state_dict = checkpoint

# Infer model architecture from state dict
print("Inferring model configuration...")
hidden_dim = state_dict['node_encoder.weight'].shape[0]

# Check if model has ESM projection
has_esm = 'seq_proj.0.weight' in state_dict
# Check if model has Set2Set pooling
has_set2set = 'readout.lstm.weight_ih_l0' in state_dict
pooling_type = 'set2set' if has_set2set else 'mean'

# Infer MLP input dim
mlp_input_key = 'mlp.1.weight' if 'mlp.1.weight' in state_dict else 'mlp.0.weight'
mlp_input_dim = state_dict[mlp_input_key].shape[1]

print(f"  Hidden dim: {hidden_dim}")
print(f"  Has ESM: {has_esm}")
print(f"  Pooling type: {pooling_type}")
print(f"  MLP input dim: {mlp_input_dim}")

# Load model architecture
from GNN_model import PocketGNNKcatOnly
from torch_geometric.data import Data, Batch

# Infer ESM embedding dimension from seq_proj
if has_esm:
    seq_emb_dim = state_dict['seq_proj.0.weight'].shape[1]
else:
    seq_emb_dim = 0

# Create model with inferred config
model = PocketGNNKcatOnly(
    node_input_dim=52,
    edge_input_dim=24,
    hidden_dim=hidden_dim,
    num_layers=3,
    heads=4,
    dropout=0.1,
    pooling_type=pooling_type,
    use_mlp_layernorm=True,
    use_seq_embedding=has_esm,
    seq_embedding_dim=seq_emb_dim
)

model.load_state_dict(state_dict, strict=False)  # Use strict=False to ignore BatchNorm stats
model.eval()
print("✅ Model loaded successfully")

# Extract embeddings from different layers
print("\n[3/6] Extracting embeddings from test set...")

# Prepare data
from torch_geometric.loader import DataLoader

# Initialize storage for EC labels and sample indices
ec_labels = []
sample_indices = []

# Remove metadata fields that might cause collate errors
cleaned_data = []
for i, data in enumerate(test_data):
    # Save EC label for later
    if hasattr(data, 'ec'):
        ec_labels.append(data.ec)
    else:
        ec_labels.append('Unknown')
    sample_indices.append(i)

    # Create new data object without metadata
    from torch_geometric.data import Data
    cleaned = Data(
        x=data.x,
        edge_index=data.edge_index,
        edge_attr=data.edge_attr,
        batch=getattr(data, 'batch', None),
        pos=getattr(data, 'pos', None),
        y=data.y
    )
    if hasattr(data, 'seq_embedding'):
        cleaned.seq_embedding = data.seq_embedding
    cleaned_data.append(cleaned)

test_loader = DataLoader(cleaned_data, batch_size=32, shuffle=False)

# Reset ec_labels and sample_indices for extraction loop
ec_labels_for_extraction = ec_labels.copy()
ec_labels = []
sample_indices = []

encoder_embeddings = []
pooled_embeddings = []
final_features = []
predictions = []
ec_labels = []
sample_indices = []

with torch.no_grad():
    for batch_idx, batch in enumerate(test_loader):
        # Forward pass
        out = model(batch)
        predictions.extend(out.squeeze().cpu().numpy())

        # Extract intermediate features
        # Get node embeddings after GAT layers
        x = batch.x.float()
        x = model.node_encoder(x)
        x = torch.nn.functional.relu(x)

        for i, layer in enumerate(model.att_layers):
            if i == 0:
                x = layer(x, batch.edge_index, batch.edge_attr)
            else:
                x = layer(x, batch.edge_index)

        # Pool to graph-level
        if model.pooling_type == 'mean':
            from torch_geometric.nn import global_mean_pool
            graph_emb = global_mean_pool(x, batch.batch)
        elif model.pooling_type == 'set2set':
            graph_emb = model.readout(x, batch.batch)
        else:
            graph_emb = global_mean_pool(x, batch.batch)

        pooled_embeddings.append(graph_emb.cpu().numpy())

        # Get EC labels from saved list
        start_idx = batch_idx * 32
        end_idx = min(start_idx + 32, len(ec_labels_for_extraction))
        for i in range(start_idx, end_idx):
            ec = ec_labels_for_extraction[i]
            try:
                ec_class = int(ec.split('.')[0]) if ec and ec != 'Unknown' else 0
            except:
                ec_class = 0
            ec_labels.append(ec_class)
            sample_indices.append(i)

pooled_embeddings = np.vstack(pooled_embeddings)
predictions = np.array(predictions)
ec_labels = np.array(ec_labels)

print(f"✅ Extracted embeddings: {pooled_embeddings.shape}")
print(f"   EC classes: {np.unique(ec_labels)}")

# Apply t-SNE
print("\n[4/6] Running t-SNE dimensionality reduction...")
print("   This may take a few minutes...")

# First reduce to 50D with PCA (speeds up t-SNE)
if pooled_embeddings.shape[1] > 50:
    print("   Step 1: PCA to 50D...")
    pca = PCA(n_components=50, random_state=42)
    embeddings_pca = pca.fit_transform(pooled_embeddings)
    print(f"   Explained variance: {pca.explained_variance_ratio_.sum():.3f}")
else:
    embeddings_pca = pooled_embeddings

# Apply t-SNE
print("   Step 2: t-SNE to 2D...")
tsne = TSNE(n_components=2, random_state=42, perplexity=30, max_iter=1000, verbose=1)
embeddings_2d = tsne.fit_transform(embeddings_pca)

print("✅ t-SNE completed")

# Save results
print("\n[5/6] Saving results...")
output_dir = 'results/tsne_analysis'
os.makedirs(output_dir, exist_ok=True)

# Save embeddings
results_df = pd.DataFrame({
    'sample_idx': sample_indices,
    'tsne_x': embeddings_2d[:, 0],
    'tsne_y': embeddings_2d[:, 1],
    'ec_class': ec_labels,
    'prediction': predictions[:len(ec_labels)]
})

results_df.to_csv(f'{output_dir}/tsne_embeddings.csv', index=False)
print(f"✅ Embeddings saved to: {output_dir}/tsne_embeddings.csv")

# Save statistics
stats = {
    'n_samples': len(embeddings_2d),
    'embedding_dim': pooled_embeddings.shape[1],
    'pca_variance_explained': float(pca.explained_variance_ratio_.sum()) if pooled_embeddings.shape[1] > 50 else 1.0,
    'ec_class_distribution': {int(k): int(v) for k, v in zip(*np.unique(ec_labels, return_counts=True))},
    'tsne_params': {
        'perplexity': 30,
        'n_iter': 1000,
        'random_state': 42
    }
}

with open(f'{output_dir}/tsne_stats.json', 'w') as f:
    json.dump(stats, f, indent=2)
print(f"✅ Stats saved to: {output_dir}/tsne_stats.json")

print("\n[6/6] Generating visualization...")
print("Note: matplotlib visualization skipped due to environment issues")
print("Use the saved CSV to generate plots externally")

# Generate plotting script
plot_script = """
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

# Load data
df = pd.read_csv('results/tsne_analysis/tsne_embeddings.csv')

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.dpi'] = 300

# Create figure
fig, axes = plt.subplots(1, 2, figsize=(16, 7))

# Plot 1: Color by EC class
ax = axes[0]
ec_classes = sorted([c for c in df['ec_class'].unique() if c > 0])
colors = plt.cm.Set2(np.linspace(0, 1, len(ec_classes)))

for ec_class, color in zip(ec_classes, colors):
    ec_df = df[df['ec_class'] == ec_class]
    ax.scatter(ec_df['tsne_x'], ec_df['tsne_y'],
              c=[color], label=f'EC {ec_class} (n={len(ec_df)})',
              alpha=0.6, s=30, edgecolors='k', linewidth=0.3)

ax.set_xlabel('t-SNE 1', fontweight='bold', fontsize=12)
ax.set_ylabel('t-SNE 2', fontweight='bold', fontsize=12)
ax.set_title('Learned Embeddings Colored by EC Class', fontweight='bold', fontsize=14)
ax.legend(loc='best', frameon=True, shadow=True)
ax.grid(True, alpha=0.3)

# Plot 2: Color by prediction value
ax = axes[1]
scatter = ax.scatter(df['tsne_x'], df['tsne_y'],
                     c=df['prediction'], cmap='viridis',
                     alpha=0.6, s=30, edgecolors='k', linewidth=0.3)
cbar = plt.colorbar(scatter, ax=ax)
cbar.set_label('Predicted log10(kcat)', fontweight='bold')
ax.set_xlabel('t-SNE 1', fontweight='bold', fontsize=12)
ax.set_ylabel('t-SNE 2', fontweight='bold', fontsize=12)
ax.set_title('Learned Embeddings Colored by Prediction', fontweight='bold', fontsize=14)
ax.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig('results/tsne_analysis/figS2_tsne_embeddings.png', dpi=300, bbox_inches='tight')
print('Figure saved to: results/tsne_analysis/figS2_tsne_embeddings.png')
"""

with open(f'{output_dir}/plot_tsne.py', 'w') as f:
    f.write(plot_script)
print(f"✅ Plotting script saved to: {output_dir}/plot_tsne.py")

print("\n" + "="*80)
print("Summary")
print("="*80)
print(f"Total samples: {len(embeddings_2d)}")
print(f"Embedding dimension: {pooled_embeddings.shape[1]}")
print(f"EC classes found: {len([c for c in np.unique(ec_labels) if c > 0])}")
print("="*80)

print("\n✅ t-SNE analysis completed!")
print(f"Results saved to: {output_dir}/")
print("\nTo generate plots, run:")
print(f"  cd {output_dir} && python plot_tsne.py")
