"""
Phase 1: 增强版 PocketGNN - 集成 SOTA 几何特征

改进点：
1. 使用 Geometric Vector Perceptrons (GVP) 替代标准 GAT
2. 添加多尺度几何特征
3. 增加配对表示（Pair Representation）
4. 保持与现有数据格式的兼容性

参考文献：
- GVP-GNN: Jing et al., "Learning from Protein Structure with Geometric Vector Perceptrons", ICLR 2021
- AlphaFold 2: Jumper et al., "Highly accurate protein structure prediction with AlphaFold", Nature 2021
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import MessagePassing, global_mean_pool
from torch_geometric.utils import softmax
import math


class GeometricVectorPerceptron(MessagePassing):
    """
    Geometric Vector Perceptron Layer

    特征分为两部分：
    - 标量特征 (s): 旋转不变，shape [N, scalar_dim]
    - 向量特征 (v): 旋转等变，shape [N, vector_dim, 3]
    """
    def __init__(self, scalar_in, scalar_out, vector_in, vector_out, edge_dim=0):
        super().__init__(aggr='add')
        self.scalar_in = scalar_in
        self.scalar_out = scalar_out
        self.vector_in = vector_in
        self.vector_out = vector_out

        # Message function
        self.message_scalar_mlp = nn.Sequential(
            nn.Linear(2 * scalar_in + vector_in + edge_dim, scalar_out),
            nn.LayerNorm(scalar_out),
            nn.ReLU()
        )

        self.message_vector_mlp = nn.Linear(vector_in, vector_out, bias=False)

        # Update function
        self.update_scalar_mlp = nn.Sequential(
            nn.Linear(scalar_in + scalar_out + vector_out, scalar_out),
            nn.LayerNorm(scalar_out),
            nn.ReLU()
        )

        self.update_vector_mlp = nn.Linear(vector_in + vector_out, vector_out, bias=False)

    def forward(self, scalar_feat, vector_feat, edge_index, edge_attr=None, pos=None):
        """
        Args:
            scalar_feat: [N, scalar_in]
            vector_feat: [N, vector_in, 3]
            edge_index: [2, E]
            edge_attr: [E, edge_dim] (optional)
            pos: [N, 3] (optional, for edge vectors)
        """
        # 计算向量特征的范数（标量）
        vector_norm = torch.norm(vector_feat, dim=-1)  # [N, vector_in]

        # Message passing
        scalar_msg, vector_msg = self.propagate(
            edge_index,
            scalar_feat=scalar_feat,
            vector_feat=vector_feat,
            vector_norm=vector_norm,
            edge_attr=edge_attr,
            pos=pos
        )

        # Update
        scalar_out = self.update_scalar(scalar_feat, scalar_msg, vector_msg)
        vector_out = self.update_vector(vector_feat, vector_msg)

        return scalar_out, vector_out

    def message(self, scalar_feat_i, scalar_feat_j, vector_feat_j, vector_norm_j, edge_attr, pos_i, pos_j):
        """
        Construct messages for node i from neighbor j
        """
        # 标量消息
        scalar_input = [scalar_feat_i, scalar_feat_j, vector_norm_j]
        if edge_attr is not None:
            scalar_input.append(edge_attr)
        scalar_msg = self.message_scalar_mlp(torch.cat(scalar_input, dim=-1))

        # 向量消息（保持旋转等变性）
        vector_msg = self.message_vector_mlp(vector_feat_j.transpose(1, 2)).transpose(1, 2)

        # 可选：添加边方向向量
        if pos_i is not None and pos_j is not None:
            edge_vec = (pos_i - pos_j).unsqueeze(1)  # [E, 1, 3]
            edge_vec = edge_vec / (torch.norm(edge_vec, dim=-1, keepdim=True) + 1e-6)
            vector_msg = vector_msg + edge_vec

        return scalar_msg, vector_msg

    def update_scalar(self, scalar_feat, scalar_msg, vector_msg):
        """Update scalar features"""
        vector_msg_norm = torch.norm(vector_msg, dim=-1)  # [N, vector_out]
        update_input = torch.cat([scalar_feat, scalar_msg, vector_msg_norm], dim=-1)
        return self.update_scalar_mlp(update_input)

    def update_vector(self, vector_feat, vector_msg):
        """Update vector features (maintain equivariance)"""
        vector_input = torch.cat([vector_feat, vector_msg], dim=1)  # [N, vector_in + vector_out, 3]
        return self.update_vector_mlp(vector_input.transpose(1, 2)).transpose(1, 2)


class PairRepresentationLayer(nn.Module):
    """
    配对表示层（受 AlphaFold 启发）

    为每一对原子 (i, j) 维护一个表示 z_ij
    用于编码复杂的空间关系
    """
    def __init__(self, pair_dim, num_heads=4):
        super().__init__()
        self.pair_dim = pair_dim
        self.num_heads = num_heads

        # Triangle Multiplication (Outgoing)
        self.tri_mul_out = nn.Parameter(torch.randn(pair_dim, pair_dim, pair_dim))

        # Triangle Multiplication (Incoming)
        self.tri_mul_in = nn.Parameter(torch.randn(pair_dim, pair_dim, pair_dim))

        # Triangle Attention
        self.tri_attn = nn.MultiheadAttention(pair_dim, num_heads, batch_first=True)

        # Transition (MLP)
        self.transition = nn.Sequential(
            nn.LayerNorm(pair_dim),
            nn.Linear(pair_dim, pair_dim * 4),
            nn.ReLU(),
            nn.Linear(pair_dim * 4, pair_dim)
        )

    def forward(self, pair_repr, mask=None):
        """
        Args:
            pair_repr: [N, N, pair_dim] 配对表示
            mask: [N, N] 可选的mask（例如只考虑距离 < cutoff 的原子对）

        Returns:
            updated_pair_repr: [N, N, pair_dim]
        """
        N = pair_repr.shape[0]

        # Triangle Multiplication (Outgoing)
        # z_ij = sum_k z_ik * W * z_kj
        tri_out = torch.einsum('ikc,cde,kje->ije', pair_repr, self.tri_mul_out, pair_repr)
        pair_repr = pair_repr + tri_out

        # Triangle Multiplication (Incoming)
        tri_in = torch.einsum('ikc,cde,jke->ije', pair_repr, self.tri_mul_in, pair_repr)
        pair_repr = pair_repr + tri_in

        # Triangle Attention (starting node)
        # 对每个 i，在所有 j 上做 attention
        pair_flat = pair_repr.reshape(N, N, self.pair_dim)  # [N, N, pair_dim]
        attn_out, _ = self.tri_attn(pair_flat, pair_flat, pair_flat, key_padding_mask=mask)
        pair_repr = pair_repr + attn_out

        # Transition
        pair_repr = pair_repr + self.transition(pair_repr)

        return pair_repr


class EnhancedPocketGNN(nn.Module):
    """
    增强版 PocketGNN - Phase 1

    改进点：
    1. GVP layers 替代 GAT（几何等变性）
    2. 配对表示层（AlphaFold-style）
    3. 多尺度几何特征
    4. 支持预训练和微调
    """
    def __init__(
        self,
        node_input_dim=52,
        edge_input_dim=24,
        hidden_dim=128,
        num_layers=4,
        vector_dim=16,
        pair_dim=64,
        dropout=0.1,
        use_pair_repr=True,
        output_dim=1  # 默认单任务（kcat）
    ):
        super().__init__()

        self.use_pair_repr = use_pair_repr

        # 节点编码器：标量特征 + 向量特征
        self.scalar_encoder = nn.Linear(node_input_dim, hidden_dim)
        self.vector_encoder = nn.Linear(3, vector_dim)  # 从坐标初始化向量特征

        # GVP layers
        self.gvp_layers = nn.ModuleList([
            GeometricVectorPerceptron(
                scalar_in=hidden_dim,
                scalar_out=hidden_dim,
                vector_in=vector_dim,
                vector_out=vector_dim,
                edge_dim=edge_input_dim
            )
            for _ in range(num_layers)
        ])

        # 配对表示层（可选）
        if use_pair_repr:
            self.pair_init = nn.Linear(edge_input_dim, pair_dim)
            self.pair_layers = nn.ModuleList([
                PairRepresentationLayer(pair_dim, num_heads=4)
                for _ in range(num_layers // 2)  # 配对层较慢，用较少层数
            ])

            # 配对表示 -> 节点表示（Outer Product Mean）
            self.pair_to_node = nn.Linear(pair_dim, hidden_dim)

        # Readout
        self.readout = global_mean_pool

        # 预测头（可替换为不同的下游任务）
        self.prediction_head = nn.Sequential(
            nn.LayerNorm(hidden_dim),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim // 2, output_dim)
        )

    def forward(self, data, return_embedding=False):
        """
        Args:
            data: PyG Data object
                - x: [N, node_input_dim]
                - pos: [N, 3]
                - edge_index: [2, E]
                - edge_attr: [E, edge_input_dim]
                - batch: [N]
            return_embedding: 如果为True，返回图嵌入而不是预测值

        Returns:
            如果 return_embedding=False: [batch_size, output_dim]
            如果 return_embedding=True: [batch_size, hidden_dim]
        """
        x, pos, edge_index, edge_attr, batch = \
            data.x, data.pos, data.edge_index, data.edge_attr, data.batch

        # 初始化标量和向量特征
        scalar_feat = self.scalar_encoder(x)  # [N, hidden_dim]
        vector_feat = self.vector_encoder(pos.unsqueeze(1))  # [N, vector_dim, 3]

        # 初始化配对表示（如果使用）
        if self.use_pair_repr:
            N = x.shape[0]
            # 从边特征初始化配对表示
            pair_repr = torch.zeros(N, N, self.pair_init.out_features, device=x.device)
            row, col = edge_index
            pair_repr[row, col] = self.pair_init(edge_attr)
            pair_repr[col, row] = self.pair_init(edge_attr)  # 对称性

        # GVP layers
        for i, gvp_layer in enumerate(self.gvp_layers):
            scalar_feat, vector_feat = gvp_layer(
                scalar_feat, vector_feat, edge_index, edge_attr, pos
            )

            # 每隔一层更新配对表示
            if self.use_pair_repr and i % 2 == 0 and i // 2 < len(self.pair_layers):
                pair_repr = self.pair_layers[i // 2](pair_repr)

                # 配对表示 -> 节点表示
                pair_to_node_msg = self.pair_to_node(pair_repr.mean(dim=1))  # [N, hidden_dim]
                scalar_feat = scalar_feat + pair_to_node_msg

        # Readout（池化为图级表示）
        graph_embedding = self.readout(scalar_feat, batch)  # [batch_size, hidden_dim]

        if return_embedding:
            return graph_embedding

        # 预测头
        out = self.prediction_head(graph_embedding)
        return out

    def get_embedding(self, data):
        """便捷方法：获取图嵌入"""
        return self.forward(data, return_embedding=True)


# ==================== 使用示例 ====================

if __name__ == '__main__':
    from torch_geometric.data import Data, Batch

    # 创建模拟数据
    x = torch.randn(100, 52)  # 100个原子，52维特征
    pos = torch.randn(100, 3)  # 3D坐标
    edge_index = torch.randint(0, 100, (2, 500))  # 500条边
    edge_attr = torch.randn(500, 24)  # 24维边特征
    batch = torch.zeros(100, dtype=torch.long)  # 单个图

    data = Data(x=x, pos=pos, edge_index=edge_index, edge_attr=edge_attr, batch=batch)

    # 创建模型
    model = EnhancedPocketGNN(
        node_input_dim=52,
        edge_input_dim=24,
        hidden_dim=128,
        num_layers=4,
        use_pair_repr=True,
        output_dim=1  # kcat预测
    )

    # 前向传播
    out = model(data)
    print(f"预测输出: {out.shape}")  # [1, 1]

    # 获取嵌入（用于下游任务）
    embedding = model.get_embedding(data)
    print(f"图嵌入: {embedding.shape}")  # [1, 128]
