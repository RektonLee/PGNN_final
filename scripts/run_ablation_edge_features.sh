#!/bin/bash
# Edge Features Ablation Study
# 验证24维几何边特征的重要性

set -e

# Configuration
DATASET="data/processed/kcat_merged_hom40_train.pt"
VAL_DATASET="data/processed/kcat_merged_hom40_val.pt"
TEST_DATASET="data/processed/kcat_merged_hom40_test.pt"
BASE_DIR="results/ablation_edge_features"
EPOCHS=300
BATCH_SIZE=32
LR=0.001
HIDDEN_DIM=128
NUM_LAYERS=3
HEADS=4

# Create output directory
mkdir -p $BASE_DIR

echo "=========================================="
echo "Edge Features Ablation Study"
echo "=========================================="
echo "Dataset: $DATASET"
echo "Base directory: $BASE_DIR"
echo ""

# Experiment 1: No edge features (baseline comparison)
echo "[1/4] Training WITHOUT edge features..."
python src/train.py \
    --dataset $DATASET \
    --val_dataset $VAL_DATASET \
    --test_dataset $TEST_DATASET \
    --save_dir ${BASE_DIR}/no_edges \
    --hidden_dim $HIDDEN_DIM \
    --num_layers $NUM_LAYERS \
    --heads $HEADS \
    --batch_size $BATCH_SIZE \
    --lr $LR \
    --epochs $EPOCHS \
    --use_edge_features false \
    --exp_name "ablation_no_edges" \
    2>&1 | tee ${BASE_DIR}/no_edges.log

echo ""
echo "[1/4] Completed: No edge features"
echo ""

# Experiment 2: RBF only (16-dim)
echo "[2/4] Training with RBF-only edge features (16-dim)..."
python src/train.py \
    --dataset $DATASET \
    --val_dataset $VAL_DATASET \
    --test_dataset $TEST_DATASET \
    --save_dir ${BASE_DIR}/rbf_only \
    --hidden_dim $HIDDEN_DIM \
    --num_layers $NUM_LAYERS \
    --heads $HEADS \
    --batch_size $BATCH_SIZE \
    --lr $LR \
    --epochs $EPOCHS \
    --edge_feature_type rbf \
    --exp_name "ablation_rbf_only" \
    2>&1 | tee ${BASE_DIR}/rbf_only.log

echo ""
echo "[2/4] Completed: RBF only"
echo ""

# Experiment 3: RBF + Angles (20-dim)
echo "[3/4] Training with RBF + Angles (20-dim)..."
python src/train.py \
    --dataset $DATASET \
    --val_dataset $VAL_DATASET \
    --test_dataset $TEST_DATASET \
    --save_dir ${BASE_DIR}/rbf_angles \
    --hidden_dim $HIDDEN_DIM \
    --num_layers $NUM_LAYERS \
    --heads $HEADS \
    --batch_size $BATCH_SIZE \
    --lr $LR \
    --epochs $EPOCHS \
    --edge_feature_type rbf_angles \
    --exp_name "ablation_rbf_angles" \
    2>&1 | tee ${BASE_DIR}/rbf_angles.log

echo ""
echo "[3/4] Completed: RBF + Angles"
echo ""

# Experiment 4: Full features (24-dim) - baseline
echo "[4/4] Training with FULL edge features (24-dim baseline)..."
python src/train.py \
    --dataset $DATASET \
    --val_dataset $VAL_DATASET \
    --test_dataset $TEST_DATASET \
    --save_dir ${BASE_DIR}/full \
    --hidden_dim $HIDDEN_DIM \
    --num_layers $NUM_LAYERS \
    --heads $HEADS \
    --batch_size $BATCH_SIZE \
    --lr $LR \
    --epochs $EPOCHS \
    --edge_feature_type full \
    --exp_name "ablation_full_features" \
    2>&1 | tee ${BASE_DIR}/full.log

echo ""
echo "[4/4] Completed: Full features"
echo ""

# Generate comparison report
echo "=========================================="
echo "Generating comparison report..."
echo "=========================================="

python scripts/compare_ablation_results.py \
    --results_dir $BASE_DIR \
    --output ${BASE_DIR}/ablation_comparison.json

echo ""
echo "✅ Edge Features Ablation Study completed!"
echo "Results saved to: $BASE_DIR"
echo ""
echo "Next steps:"
echo "  1. Check metrics: cat ${BASE_DIR}/ablation_comparison.json"
echo "  2. View figures: ls ${BASE_DIR}/*.png"
echo "  3. Compare logs: diff ${BASE_DIR}/no_edges.log ${BASE_DIR}/full.log"
