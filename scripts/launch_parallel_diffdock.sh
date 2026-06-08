#!/bin/bash
# Launch 2 workers for samples that have PDB files (0-4072)
# CORRECTED: Only 2 GPUs available (RTX 3090 x2)

cd /home/lizihao/Work/enzyme_prediction/PGNN_clean

mkdir -p logs

echo "Starting 2 workers for samples with PDB (total 4072)..."
echo "System: 2x RTX 3090 GPUs"

# Each GPU gets ~2036 samples
# GPU 0: 0-2035
CUDA_VISIBLE_DEVICES=0 nohup python scripts/batch_diffdock_clean.py \
  --start_from 0 --max_samples 2036 \
  > logs/diffdock_gpu0.log 2>&1 &
echo "GPU 0: PID $! (samples 0-2035)"

# GPU 1: 2036-4071
CUDA_VISIBLE_DEVICES=1 nohup python scripts/batch_diffdock_clean.py \
  --start_from 2036 --max_samples 2036 \
  > logs/diffdock_gpu1.log 2>&1 &
echo "GPU 1: PID $! (samples 2036-4071)"

sleep 3

echo ""
echo "✅ Both workers launched for 4072 samples with PDB!"
echo ""
echo "Monitor: python scripts/check_diffdock_progress.py"
echo "Stop: bash scripts/stop_diffdock.sh"
