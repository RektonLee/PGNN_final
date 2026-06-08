#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rebuild kcat test dataset from cached pocket PDB files only.

This script does NOT run docking. It only scans existing pocket files under
sample_data/samples/{sample_id}/docking/{sample_id}_{hash}_{cutoff}A.pdb and
reconstructs PyG Data objects.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import signal
import sys
from pathlib import Path

import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from build_graph_dataset import enhanced_build_graph  # noqa: E402
from graph_builder_rbf import parse_pocket  # noqa: E402


def _timeout_handler(signum, frame):
    raise TimeoutError("sample build timed out")


def resolve_kcat_columns(df: pd.DataFrame):
    if "experimental value[log10]" in df.columns:
        return "experimental value[log10]", None
    if "log10_kcat" in df.columns:
        return "log10_kcat", None
    if "kcat_value" in df.columns:
        return None, "kcat_value"
    if "kcat" in df.columns:
        return None, "kcat"
    raise ValueError("No kcat/log10_kcat column found in CSV.")


def compute_pocket_name(sample_id: str, smiles: str, cutoff: float):
    pocket_hash = int(hashlib.sha256(smiles.encode()).hexdigest(), 16) & 0xFFFF
    cutoff_label = int(round(cutoff))
    return f"{sample_id}_{pocket_hash}_{cutoff_label}A.pdb"


def main():
    parser = argparse.ArgumentParser(description="Rebuild diffdock dataset from cached pockets")
    parser.add_argument("--input-csv", default="data/raw/kcat_test_results.csv")
    parser.add_argument("--sample-data-dir", default="sample_data")
    parser.add_argument("--output-pt", default="data/processed/kcat_test_new_diffdock_full.pt")
    parser.add_argument("--output-csv", default="data/processed/kcat_test_new_diffdock_full.csv")
    parser.add_argument("--temperature", type=float, default=303.15)
    parser.add_argument("--pocket-cutoff", type=float, default=10.0)
    parser.add_argument("--base-pt", default="data/processed/kcat_test_new_diffdock.pt",
                        help="Existing dataset to start from (incremental mode)")
    parser.add_argument("--base-csv", default="data/processed/kcat_test_new_diffdock.csv",
                        help="Existing csv to start from (incremental mode)")
    parser.add_argument("--per-sample-timeout", type=int, default=60,
                        help="Seconds timeout for building one sample")
    parser.add_argument("--max-atoms", type=int, default=450,
                        help="Skip samples whose pocket atom count exceeds this threshold")
    parser.add_argument("--save-every", type=int, default=100,
                        help="Save checkpoint every N processed rows")
    args = parser.parse_args()
    signal.signal(signal.SIGALRM, _timeout_handler)

    df = pd.read_csv(args.input_csv)
    for col in ["sample_id", "smiles"]:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")

    log10_col, linear_col = resolve_kcat_columns(df)
    base_dir = Path(args.sample_data_dir) / "samples"

    dataset = []
    rows = []
    existing_ids = set()

    if os.path.exists(args.base_pt):
        try:
            base_dataset = torch.load(args.base_pt, weights_only=False)
            for d in base_dataset:
                sid = str(getattr(d, "sample_id", ""))
                if sid:
                    existing_ids.add(sid)
                    dataset.append(d)
            print(f"Loaded base PT: {args.base_pt} ({len(base_dataset)} samples)")
        except Exception as e:
            print(f"Warning: failed to load base PT {args.base_pt}: {e}")

    if os.path.exists(args.base_csv):
        try:
            base_rows = pd.read_csv(args.base_csv)
            rows.extend(base_rows.to_dict(orient="records"))
            print(f"Loaded base CSV: {args.base_csv} ({len(base_rows)} rows)")
        except Exception as e:
            print(f"Warning: failed to load base CSV {args.base_csv}: {e}")

    # Keep row list aligned with existing sample_ids
    if rows and existing_ids:
        rows = [r for r in rows if str(r.get("sample_id", "")) in existing_ids]

    fail_count = 0
    timeout_count = 0
    oversize_count = 0
    skip_existing_count = 0

    for idx, row in enumerate(df.itertuples(index=False), start=1):
        sample_id = str(getattr(row, "sample_id"))
        smiles = str(getattr(row, "smiles"))
        if sample_id in existing_ids:
            skip_existing_count += 1
            continue

        pocket_name = compute_pocket_name(sample_id, smiles, args.pocket_cutoff)
        pocket_pdb = base_dir / sample_id / "docking" / pocket_name

        if not pocket_pdb.exists():
            fail_count += 1
            continue

        try:
            if args.per_sample_timeout > 0:
                signal.alarm(args.per_sample_timeout)
            atoms = parse_pocket(str(pocket_pdb))
            if len(atoms) < 3:
                fail_count += 1
                signal.alarm(0)
                continue
            if args.max_atoms > 0 and len(atoms) > args.max_atoms:
                oversize_count += 1
                fail_count += 1
                signal.alarm(0)
                continue

            data = enhanced_build_graph(atoms, temperature=args.temperature)
            if log10_col:
                log10_value = float(getattr(row, log10_col))
            else:
                linear_value = float(getattr(row, linear_col))
                log10_value = float(torch.log10(torch.tensor([linear_value], dtype=torch.float)).item())

            data.y = torch.tensor([log10_value], dtype=torch.float)
            data.sample_id = sample_id
            data.pdb_id = pocket_name
            data.ec = int(getattr(row, "ec")) if hasattr(row, "ec") and pd.notna(getattr(row, "ec")) else 1

            dataset.append(data)
            existing_ids.add(sample_id)
            rows.append(row._asdict())
            signal.alarm(0)
        except TimeoutError:
            timeout_count += 1
            fail_count += 1
            signal.alarm(0)
        except Exception:
            fail_count += 1
            signal.alarm(0)

        if idx % 100 == 0:
            print(
                f"Progress: {idx}/{len(df)} | success={len(dataset)} "
                f"fail={fail_count} timeout={timeout_count} oversize={oversize_count} "
                f"skip_existing={skip_existing_count}"
            )

        if args.save_every > 0 and idx % args.save_every == 0:
            os.makedirs(Path(args.output_pt).parent, exist_ok=True)
            torch.save(dataset, args.output_pt)
            pd.DataFrame(rows).to_csv(args.output_csv, index=False)
            print(f"Checkpoint saved at {idx}/{len(df)} -> {args.output_pt}")

    os.makedirs(Path(args.output_pt).parent, exist_ok=True)
    torch.save(dataset, args.output_pt)
    pd.DataFrame(rows).to_csv(args.output_csv, index=False)
    print(f"Saved {len(dataset)} samples -> {args.output_pt}")
    print(f"Saved {len(rows)} rows -> {args.output_csv}")
    print(f"Total failed/skipped: {fail_count}")
    print(f"Total timeout: {timeout_count}")
    print(f"Total oversize skipped: {oversize_count}")
    print(f"Total skipped existing: {skip_existing_count}")


if __name__ == "__main__":
    main()
