#!/usr/bin/env python3
"""
筛选数据集中有 PDB 实验结构的酶-底物复合物

使用方法：
    python src/find_pdb_complexes.py --input data/processed/kcat_train.pt --output results/pdb_matched.csv
"""

import torch
import requests
import pandas as pd
import argparse
from tqdm import tqdm
from typing import List, Dict, Optional
import time
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class PDBMatcher:
    """查询 PDB 数据库，匹配酶-底物复合物"""

    def __init__(self):
        self.pdb_api_url = "https://search.rcsb.org/rcsbsearch/v2/query"
        self.cache = {}

    def query_by_ec_number(self, ec_number: str) -> List[str]:
        """通过 EC 号查询 PDB"""
        if ec_number in self.cache:
            return self.cache[ec_number]

        query = {
            "query": {
                "type": "terminal",
                "service": "text",
                "parameters": {
                    "attribute": "rcsb_polymer_entity.rcsb_ec_lineage.id",
                    "operator": "exact_match",
                    "value": ec_number
                }
            },
            "return_type": "entry",
            "request_options": {
                "return_all_hits": True
            }
        }

        try:
            response = requests.post(self.pdb_api_url, json=query, timeout=10)
            if response.status_code == 200:
                data = response.json()
                pdb_ids = [hit['identifier'] for hit in data.get('result_set', [])]
                self.cache[ec_number] = pdb_ids
                return pdb_ids
            else:
                logger.warning(f"Query failed for EC {ec_number}: {response.status_code}")
                return []
        except Exception as e:
            logger.error(f"Error querying EC {ec_number}: {e}")
            return []

    def check_ligand_in_pdb(self, pdb_id: str) -> bool:
        """检查 PDB 是否包含小分子配体"""
        try:
            url = f"https://data.rcsb.org/rest/v1/core/entry/{pdb_id}"
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                data = response.json()
                # 检查是否有 ligand
                if 'rcsb_entry_info' in data:
                    num_ligands = data['rcsb_entry_info'].get('deposited_nonpolymer_entity_instance_count', 0)
                    return num_ligands > 0
            return False
        except Exception as e:
            logger.error(f"Error checking ligand for {pdb_id}: {e}")
            return False

    def get_pdb_metadata(self, pdb_id: str) -> Dict:
        """获取 PDB 元数据（分辨率、方法等）"""
        try:
            url = f"https://data.rcsb.org/rest/v1/core/entry/{pdb_id}"
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                data = response.json()
                return {
                    'pdb_id': pdb_id,
                    'method': data.get('exptl', [{}])[0].get('method', 'unknown'),
                    'resolution': data.get('rcsb_entry_info', {}).get('resolution_combined', [None])[0],
                    'year': data.get('rcsb_accession_info', {}).get('deposit_date', '')[:4]
                }
        except Exception as e:
            logger.error(f"Error fetching metadata for {pdb_id}: {e}")
        return {'pdb_id': pdb_id, 'method': 'unknown', 'resolution': None, 'year': None}


def load_dataset(file_path: str):
    """加载 PyTorch Geometric 数据集"""
    logger.info(f"Loading dataset from {file_path}")
    data = torch.load(file_path)
    logger.info(f"Loaded {len(data)} samples")
    return data


def extract_metadata(dataset) -> pd.DataFrame:
    """从数据集中提取元数据（EC号、样本ID等）"""
    records = []
    for i, sample in enumerate(dataset):
        record = {
            'index': i,
            'sample_id': sample.get('sample_id', f'sample_{i}'),
            'ec': sample.get('ec', None),
            'pdb_id': sample.get('pdb_id', None),
            'substrate': sample.get('substrate', None),  # 如果有 SMILES
        }
        records.append(record)

    df = pd.DataFrame(records)
    logger.info(f"Extracted metadata for {len(df)} samples")
    return df


def match_pdb_structures(df: pd.DataFrame, matcher: PDBMatcher) -> pd.DataFrame:
    """匹配 PDB 结构"""
    results = []

    for _, row in tqdm(df.iterrows(), total=len(df), desc="Matching PDB structures"):
        ec_number = row['ec']

        if pd.isna(ec_number):
            continue

        # 查询该 EC 号对应的 PDB 结构
        pdb_ids = matcher.query_by_ec_number(str(ec_number))

        if not pdb_ids:
            continue

        # 筛选包含配体的 PDB
        for pdb_id in pdb_ids[:5]:  # 限制每个 EC 号最多查 5 个 PDB（避免太慢）
            time.sleep(0.1)  # 避免请求过快

            has_ligand = matcher.check_ligand_in_pdb(pdb_id)
            if has_ligand:
                metadata = matcher.get_pdb_metadata(pdb_id)
                results.append({
                    'sample_index': row['index'],
                    'sample_id': row['sample_id'],
                    'ec': ec_number,
                    'matched_pdb': pdb_id,
                    'method': metadata['method'],
                    'resolution': metadata['resolution'],
                    'year': metadata['year']
                })

    result_df = pd.DataFrame(results)
    logger.info(f"Found {len(result_df)} PDB-matched samples")
    return result_df


def main():
    parser = argparse.ArgumentParser(description="Find PDB complexes in dataset")
    parser.add_argument('--input', type=str, required=True, help='Input .pt file')
    parser.add_argument('--output', type=str, default='results/pdb_matched.csv', help='Output CSV file')
    args = parser.parse_args()

    # 加载数据集
    dataset = load_dataset(args.input)

    # 提取元数据
    df = extract_metadata(dataset)

    # 匹配 PDB 结构
    matcher = PDBMatcher()
    result_df = match_pdb_structures(df, matcher)

    # 保存结果
    result_df.to_csv(args.output, index=False)
    logger.info(f"Results saved to {args.output}")

    # 打印统计信息
    print("\n=== Summary ===")
    print(f"Total samples: {len(df)}")
    print(f"Matched PDB structures: {len(result_df)}")
    print(f"Unique EC numbers with PDB: {result_df['ec'].nunique()}")
    print(f"Unique PDB IDs: {result_df['matched_pdb'].nunique()}")

    if len(result_df) > 0:
        print("\n=== Top 10 Matched PDBs ===")
        print(result_df[['sample_id', 'ec', 'matched_pdb', 'resolution', 'method']].head(10))


if __name__ == '__main__':
    main()