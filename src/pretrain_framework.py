"""
Phase 2: 自监督预训练框架

预训练任务：
1. Masked Atom Modeling (MAM): 预测被遮盖的原子类型
2. Distance Prediction (DP): 预测原子对之间的距离
3. Contrastive Learning (CL): 对比学习（同一口袋的不同增强视图应该相似）
4. Denoising: 从加噪坐标恢复原始结构

使用方法：
    # 第一步：在大规模无标签蛋白数据上预训练
    python src/pretrain_pocket.py --dataset data/unlabeled_pockets.pt --save_dir pretrained_models/

    # 第二步：在下游任务上微调
    python src/finetune_kcat.py --pretrained pretrained_models/best.pt --dataset data/kcat_train.pt
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.data import Data, Batch
import numpy as np
import random


class PretrainPocketModel(nn.Module):
    """
    预训练模型包装器

    包含多个自监督任务的head
    """
    def __init__(self, encoder, hidden_dim=128, num_atom_types=10):
        super().__init__()
        self.encoder = encoder  # 可以是任何 GNN/Evoformer
        self.hidden_dim = hidden_dim

        # Task 1: Masked Atom Modeling (MAM)
        self.mam_head = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, num_atom_types)  # 预测原子类型
        )

        # Task 2: Distance Prediction (DP)
        self.distance_head = nn.Sequential(
            nn.Linear(hidden_dim * 2, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 1)  # 预测距离
        )

        # Task 3: Contrastive Learning (CL) projection head
        self.contrast_proj = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 128)  # 投影到对比空间
        )

        # Task 4: Denoising head
        self.denoising_head = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 3)  # 预测坐标偏移
        )

    def forward_mam(self, data, mask_indices):
        """
        Masked Atom Modeling

        Args:
            data: PyG Data object
            mask_indices: 被遮盖的原子索引

        Returns:
            logits: [num_masked, num_atom_types]
        """
        # 获取节点嵌入
        node_embeddings = self.encoder(data, return_embedding=False)  # 需要实现 node-level 输出

        # 提取被遮盖节点的嵌入
        masked_embeddings = node_embeddings[mask_indices]

        # 预测原子类型
        logits = self.mam_head(masked_embeddings)
        return logits

    def forward_distance(self, data, atom_pairs):
        """
        Distance Prediction

        Args:
            data: PyG Data object
            atom_pairs: [num_pairs, 2] 原子对索引

        Returns:
            pred_distances: [num_pairs, 1]
        """
        node_embeddings = self.encoder(data, return_embedding=False)

        # 提取原子对的嵌入
        atom_i_emb = node_embeddings[atom_pairs[:, 0]]
        atom_j_emb = node_embeddings[atom_pairs[:, 1]]

        # 拼接并预测距离
        pair_emb = torch.cat([atom_i_emb, atom_j_emb], dim=-1)
        pred_distances = self.distance_head(pair_emb)
        return pred_distances

    def forward_contrastive(self, data1, data2):
        """
        Contrastive Learning

        Args:
            data1, data2: 同一口袋的两个增强视图

        Returns:
            z1, z2: 对比空间中的表示
        """
        # 获取图级嵌入
        graph_emb1 = self.encoder.get_embedding(data1)
        graph_emb2 = self.encoder.get_embedding(data2)

        # 投影到对比空间
        z1 = self.contrast_proj(graph_emb1)
        z2 = self.contrast_proj(graph_emb2)

        return z1, z2

    def forward_denoising(self, data, noisy_pos):
        """
        Denoising (坐标去噪)

        Args:
            data: PyG Data object
            noisy_pos: [N, 3] 加噪后的坐标

        Returns:
            pred_offset: [N, 3] 预测的坐标偏移
        """
        # 临时替换坐标
        original_pos = data.pos.clone()
        data.pos = noisy_pos

        node_embeddings = self.encoder(data, return_embedding=False)

        # 预测坐标偏移
        pred_offset = self.denoising_head(node_embeddings)

        # 恢复原始坐标
        data.pos = original_pos

        return pred_offset


# ==================== 数据增强（用于对比学习） ====================

class PocketAugmentation:
    """口袋数据增强"""

    @staticmethod
    def random_rotation(pos):
        """随机旋转"""
        # 生成随机旋转矩阵
        theta = torch.rand(3) * 2 * np.pi
        Rx = torch.tensor([
            [1, 0, 0],
            [0, torch.cos(theta[0]), -torch.sin(theta[0])],
            [0, torch.sin(theta[0]), torch.cos(theta[0])]
        ], dtype=pos.dtype, device=pos.device)

        Ry = torch.tensor([
            [torch.cos(theta[1]), 0, torch.sin(theta[1])],
            [0, 1, 0],
            [-torch.sin(theta[1]), 0, torch.cos(theta[1])]
        ], dtype=pos.dtype, device=pos.device)

        Rz = torch.tensor([
            [torch.cos(theta[2]), -torch.sin(theta[2]), 0],
            [torch.sin(theta[2]), torch.cos(theta[2]), 0],
            [0, 0, 1]
        ], dtype=pos.dtype, device=pos.device)

        R = Rz @ Ry @ Rx
        return pos @ R.T

    @staticmethod
    def add_noise(pos, noise_level=0.1):
        """添加高斯噪声"""
        noise = torch.randn_like(pos) * noise_level
        return pos + noise

    @staticmethod
    def random_crop(data, crop_ratio=0.8):
        """随机裁剪（移除部分原子）"""
        num_atoms = data.x.shape[0]
        num_keep = int(num_atoms * crop_ratio)
        keep_indices = torch.randperm(num_atoms)[:num_keep]

        # 创建子图
        data_cropped = Data(
            x=data.x[keep_indices],
            pos=data.pos[keep_indices],
            edge_index=subgraph(keep_indices, data.edge_index),
            edge_attr=data.edge_attr,
            batch=data.batch[keep_indices] if hasattr(data, 'batch') else None
        )
        return data_cropped

    @staticmethod
    def augment(data, augmentation_types=['rotation', 'noise']):
        """
        应用多种增强

        Args:
            data: PyG Data object
            augmentation_types: 增强类型列表

        Returns:
            data_aug: 增强后的数据
        """
        data_aug = data.clone()

        if 'rotation' in augmentation_types:
            data_aug.pos = PocketAugmentation.random_rotation(data_aug.pos)

        if 'noise' in augmentation_types:
            data_aug.pos = PocketAugmentation.add_noise(data_aug.pos, noise_level=0.05)

        if 'crop' in augmentation_types:
            data_aug = PocketAugmentation.random_crop(data_aug, crop_ratio=0.9)

        return data_aug


# ==================== 损失函数 ====================

def masked_atom_modeling_loss(pred_logits, true_labels):
    """MAM 损失（交叉熵）"""
    return F.cross_entropy(pred_logits, true_labels)


def distance_prediction_loss(pred_distances, true_distances):
    """距离预测损失（MSE）"""
    return F.mse_loss(pred_distances, true_distances)


def contrastive_loss(z1, z2, temperature=0.5):
    """
    NT-Xent 对比损失（SimCLR 风格）

    Args:
        z1, z2: [batch_size, hidden_dim]
        temperature: 温度参数

    Returns:
        loss: 标量
    """
    batch_size = z1.shape[0]

    # L2 归一化
    z1 = F.normalize(z1, dim=-1)
    z2 = F.normalize(z2, dim=-1)

    # 计算相似度矩阵
    representations = torch.cat([z1, z2], dim=0)  # [2B, D]
    similarity_matrix = torch.matmul(representations, representations.T)  # [2B, 2B]

    # 创建标签（正样本对）
    labels = torch.arange(batch_size, device=z1.device)
    labels = torch.cat([labels + batch_size, labels], dim=0)  # [2B]

    # Mask 掉自己和自己的相似度
    mask = torch.eye(2 * batch_size, dtype=torch.bool, device=z1.device)
    similarity_matrix = similarity_matrix.masked_fill(mask, -9e15)

    # 计算损失
    similarity_matrix = similarity_matrix / temperature
    loss = F.cross_entropy(similarity_matrix, labels)

    return loss


def denoising_loss(pred_offset, true_offset):
    """去噪损失（MSE）"""
    return F.mse_loss(pred_offset, true_offset)


# ==================== 预训练循环 ====================

def pretrain_step(model, data, optimizer, task_weights={'mam': 1.0, 'distance': 1.0, 'contrastive': 1.0, 'denoising': 0.5}):
    """
    单步预训练

    Args:
        model: PretrainPocketModel
        data: PyG Data batch
        optimizer: PyTorch optimizer
        task_weights: 各任务的权重

    Returns:
        total_loss: 总损失
        loss_dict: 各任务损失的字典
    """
    model.train()
    optimizer.zero_grad()

    loss_dict = {}
    total_loss = 0.0

    # Task 1: Masked Atom Modeling
    if 'mam' in task_weights:
        # 随机遮盖 15% 的原子
        num_atoms = data.x.shape[0]
        mask_ratio = 0.15
        num_mask = int(num_atoms * mask_ratio)
        mask_indices = torch.randperm(num_atoms)[:num_mask]

        # 保存真实标签（假设元素类型在 x 的前10维）
        true_labels = data.x[mask_indices, :10].argmax(dim=-1)

        # 遮盖（替换为特殊token）
        data.x[mask_indices] = 0  # 简单起见，用0向量遮盖

        # 预测
        pred_logits = model.forward_mam(data, mask_indices)
        mam_loss = masked_atom_modeling_loss(pred_logits, true_labels)
        loss_dict['mam'] = mam_loss.item()
        total_loss += task_weights['mam'] * mam_loss

    # Task 2: Distance Prediction
    if 'distance' in task_weights:
        # 随机采样原子对
        num_atoms = data.x.shape[0]
        num_pairs = min(100, num_atoms * (num_atoms - 1) // 2)  # 限制数量
        atom_pairs = torch.randint(0, num_atoms, (num_pairs, 2), device=data.x.device)

        # 计算真实距离
        true_distances = torch.norm(
            data.pos[atom_pairs[:, 0]] - data.pos[atom_pairs[:, 1]],
            dim=-1, keepdim=True
        )

        # 预测
        pred_distances = model.forward_distance(data, atom_pairs)
        dist_loss = distance_prediction_loss(pred_distances, true_distances)
        loss_dict['distance'] = dist_loss.item()
        total_loss += task_weights['distance'] * dist_loss

    # Task 3: Contrastive Learning
    if 'contrastive' in task_weights:
        # 生成两个增强视图
        data1 = PocketAugmentation.augment(data, ['rotation', 'noise'])
        data2 = PocketAugmentation.augment(data, ['rotation', 'noise'])

        # 对比学习
        z1, z2 = model.forward_contrastive(data1, data2)
        cl_loss = contrastive_loss(z1, z2)
        loss_dict['contrastive'] = cl_loss.item()
        total_loss += task_weights['contrastive'] * cl_loss

    # Task 4: Denoising
    if 'denoising' in task_weights:
        # 添加噪声
        noise = torch.randn_like(data.pos) * 0.1
        noisy_pos = data.pos + noise

        # 预测偏移
        pred_offset = model.forward_denoising(data, noisy_pos)
        denoise_loss = denoising_loss(pred_offset, -noise)  # 负号：从噪声坐标恢复
        loss_dict['denoising'] = denoise_loss.item()
        total_loss += task_weights['denoising'] * denoise_loss

    # 反向传播
    total_loss.backward()
    optimizer.step()

    return total_loss.item(), loss_dict


# ==================== 使用示例 ====================

if __name__ == '__main__':
    from enhanced_pocket_gnn import EnhancedPocketGNN

    # 创建编码器
    encoder = EnhancedPocketGNN(
        node_input_dim=52,
        edge_input_dim=24,
        hidden_dim=128,
        use_pair_repr=False,  # 预训练时可以关闭（加速）
        output_dim=128  # 输出嵌入而不是预测值
    )

    # 创建预训练模型
    pretrain_model = PretrainPocketModel(encoder, hidden_dim=128, num_atom_types=10)

    # 优化器
    optimizer = torch.optim.Adam(pretrain_model.parameters(), lr=1e-4)

    # 模拟数据
    x = torch.randn(100, 52)
    pos = torch.randn(100, 3)
    edge_index = torch.randint(0, 100, (2, 500))
    edge_attr = torch.randn(500, 24)
    batch = torch.zeros(100, dtype=torch.long)
    data = Data(x=x, pos=pos, edge_index=edge_index, edge_attr=edge_attr, batch=batch)

    # 预训练一步
    total_loss, loss_dict = pretrain_step(pretrain_model, data, optimizer)
    print(f"Total Loss: {total_loss:.4f}")
    print(f"Loss breakdown: {loss_dict}")
