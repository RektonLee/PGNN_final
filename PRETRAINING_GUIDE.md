# 从任务导向到预训练模型：完整实施指南

## 🎯 愿景

从 **kcat/Km 回归任务** 转向 **通用蛋白口袋表征学习**，构建可迁移的预训练模型，让下游任务都能受益。

---

## 📊 为什么要做预训练模型？

### 当前问题

1. **数据量限制**：你的 kcat 数据集可能只有几千条，从零训练容易过拟合
2. **任务特异性**：只针对 kcat 优化，学到的表征可能不够通用
3. **缺乏迁移能力**：换个任务（如 Km, Ki, 结合亲和力）需要重新训练

### 预训练的优势

1. **利用无标签数据**：PDB 有几十万蛋白结构，全都能用来预训练
2. **学到通用表征**：预训练强制模型学习蛋白口袋的本质特征（几何、化学、拓扑）
3. **提升下游性能**：预训练 + 微调通常比从零训练效果好 10-30%
4. **更高的影响力**：发布预训练模型，别人可以在不同任务上使用

---

## 🏗️ 分阶段实施方案

### **Phase 1: 增强当前架构（1-2周）**

**目标**：保持现有框架，但升级关键组件

#### 改进点

1. **Geometric Vector Perceptrons (GVP)**
   - 替代标准 GAT，显式建模旋转等变性
   - 将特征分为标量（旋转不变）和向量（旋转等变）

2. **配对表示（Pair Representation）**
   - 受 AlphaFold 启发，为每对原子 $(i, j)$ 维护一个表示
   - Triangle Update 利用几何约束

3. **多尺度几何特征**
   - 添加拓扑特征（Persistent Homology）
   - 添加口袋形状描述符（Zernike 矩）

#### 实现

已创建 `src/enhanced_pocket_gnn.py`，包含：
- `GeometricVectorPerceptron`: GVP 层
- `PairRepresentationLayer`: 配对表示层
- `EnhancedPocketGNN`: 完整模型

#### 使用方法

```python
from enhanced_pocket_gnn import EnhancedPocketGNN

model = EnhancedPocketGNN(
    node_input_dim=52,
    edge_input_dim=24,
    hidden_dim=128,
    num_layers=4,
    use_pair_repr=True,  # 使用配对表示
    output_dim=1  # kcat 预测
)

# 训练（与现有流程兼容）
out = model(data)  # [batch_size, 1]

# 获取嵌入（用于下游任务）
embedding = model.get_embedding(data)  # [batch_size, 128]
```

#### 预期效果

- R² 提升 0.03-0.08
- 模型更稳定，不易过拟合
- 学到的表征更通用

---

### **Phase 2: 自监督预训练（2-4周）**

**目标**：在大规模无标签数据上预训练，学习通用口袋表征

#### 预训练任务

| 任务 | 描述 | 监督信号 |
|------|------|---------|
| **Masked Atom Modeling (MAM)** | 随机遮盖原子类型，预测被遮盖的原子 | 原子类型标签（自动获取） |
| **Distance Prediction (DP)** | 预测原子对之间的距离 | 3D 坐标（自动计算） |
| **Contrastive Learning (CL)** | 同一口袋的不同增强视图应该相似 | 正负样本对（自动生成） |
| **Denoising** | 给坐标加噪声，训练模型恢复原始结构 | 原始坐标（自动获取） |

#### 数据来源

1. **PDB**：下载所有蛋白结构（~200k）
2. **AlphaFold DB**：AlphaFold 预测的结构（~200M）
3. **你自己的数据**：即使没有 kcat 标签，结构本身就能用来预训练

#### 实现

已创建 `src/pretrain_framework.py`，包含：
- `PretrainPocketModel`: 预训练模型包装器
- `PocketAugmentation`: 数据增强（旋转、加噪、裁剪）
- `pretrain_step`: 预训练循环
- 四种损失函数（MAM, DP, CL, Denoising）

#### 使用方法

```bash
# 第一步：在无标签数据上预训练
python src/pretrain_pocket.py \
    --dataset data/unlabeled_pockets.pt \
    --save_dir pretrained_models/ \
    --epochs 100

# 第二步：在 kcat 任务上微调
python src/finetune_kcat.py \
    --pretrained pretrained_models/best.pt \
    --dataset data/kcat_train.pt \
    --epochs 50
```

#### 预期效果

- 预训练后，下游任务 R² 提升 0.05-0.15
- 数据效率提升：只需 20% 的标注数据就能达到相同性能
- 迁移能力：预训练模型可用于其他任务（Km, Ki, 结合亲和力）

---

### **Phase 3: Transformer/Evoformer 架构（1-2月）**

**目标**：替换 GNN，使用更强的 Transformer/Evoformer

#### 为什么要用 Transformer？

1. **全局感受野**：每个原子都能"看到"整个口袋
2. **更强的表达能力**：Self-Attention 比 Message Passing 更灵活
3. **SOTA 证明**：AlphaFold 2/3, ESM, ProteinMPNN 都用 Transformer

#### Evoformer 的优势

- **配对表示**：编码原子对之间的关系
- **Triangle Update**：利用几何约束（三角不等式）
- **Axial Attention**：降低复杂度（$O(N^4) \to O(N^3)$）

#### 实现（需要额外开发）

```python
# 伪代码
class EvoformerBlock(nn.Module):
    def __init__(self, node_dim, pair_dim):
        self.triangle_mul_out = TriangleMultiplication('outgoing')
        self.triangle_mul_in = TriangleMultiplication('incoming')
        self.triangle_attn_start = TriangleAttention('starting')
        self.triangle_attn_end = TriangleAttention('ending')
        self.outer_product_mean = OuterProductMean()

    def forward(self, node_repr, pair_repr):
        # 配对表示更新
        pair_repr = pair_repr + self.triangle_mul_out(pair_repr)
        pair_repr = pair_repr + self.triangle_mul_in(pair_repr)
        pair_repr = pair_repr + self.triangle_attn_start(pair_repr)
        pair_repr = pair_repr + self.triangle_attn_end(pair_repr)

        # 节点表示更新（从配对表示聚合信息）
        node_repr = node_repr + self.outer_product_mean(node_repr, pair_repr)

        return node_repr, pair_repr
```

#### 预期效果

- R² 再提升 0.05-0.10
- 模型容量更大，适合更大规模的预训练
- 可能需要更多计算资源

---

## 📈 对比学习框架（贯穿所有阶段）

### 核心思想

- **正样本对**：同一个口袋的不同视图（旋转、加噪、裁剪）应该映射到相似的表征
- **负样本对**：不同口袋的表征应该远离

### SimCLR 风格的对比损失

```python
def contrastive_loss(z1, z2, temperature=0.5):
    # L2 归一化
    z1 = F.normalize(z1, dim=-1)
    z2 = F.normalize(z2, dim=-1)

    # 计算相似度
    similarity = torch.matmul(z1, z2.T) / temperature

    # 对比损失（InfoNCE）
    labels = torch.arange(z1.shape[0], device=z1.device)
    loss = F.cross_entropy(similarity, labels)

    return loss
```

### 数据增强策略

1. **几何增强**
   - 随机旋转（保持 E(3) 不变性）
   - 随机平移
   - 添加高斯噪声（模拟结构不确定性）

2. **拓扑增强**
   - 随机裁剪（移除部分原子）
   - Subgraph sampling

3. **特征增强**
   - Dropout 节点特征
   - 特征 masking

---

## 🎓 下游任务适配

预训练模型如何用于不同任务？

### 方案 1: 冻结 Encoder + 训练新 Head

```python
# 加载预训练模型
encoder = EnhancedPocketGNN.from_pretrained('pretrained_models/best.pt')

# 冻结 encoder
for param in encoder.parameters():
    param.requires_grad = False

# 添加新的任务 head
task_head = nn.Sequential(
    nn.Linear(128, 64),
    nn.ReLU(),
    nn.Linear(64, 1)  # 例如：预测 Km
)

# 只训练 task_head
optimizer = torch.optim.Adam(task_head.parameters(), lr=1e-3)
```

### 方案 2: 全模型微调（推荐）

```python
# 加载预训练模型
model = EnhancedPocketGNN.from_pretrained('pretrained_models/best.pt')

# 替换输出层
model.prediction_head[-1] = nn.Linear(64, 1)  # 新任务

# 微调整个模型（使用较小的学习率）
optimizer = torch.optim.Adam([
    {'params': model.encoder.parameters(), 'lr': 1e-5},  # encoder 用小学习率
    {'params': model.prediction_head.parameters(), 'lr': 1e-3}  # head 用大学习率
])
```

### 方案 3: 直接提取嵌入（用于传统 ML）

```python
# 提取嵌入
model = EnhancedPocketGNN.from_pretrained('pretrained_models/best.pt')
embeddings = []
labels = []

for data in dataloader:
    emb = model.get_embedding(data)  # [batch_size, 128]
    embeddings.append(emb.detach().cpu().numpy())
    labels.append(data.y.cpu().numpy())

embeddings = np.concatenate(embeddings)
labels = np.concatenate(labels)

# 用传统 ML 模型
from sklearn.ensemble import RandomForestRegressor
rf = RandomForestRegressor()
rf.fit(embeddings, labels)
```

---

## 📊 评估预训练模型的质量

### 1. **线性探测（Linear Probing）**

冻结 encoder，只训练一个线性层：

```python
# 如果线性层效果好，说明 encoder 学到了高质量的表征
linear_probe = nn.Linear(128, 1)
# 训练...
```

### 2. **t-SNE/UMAP 可视化**

查看不同口袋的嵌入是否有合理的聚类：

```python
from sklearn.manifold import TSNE
import matplotlib.pyplot as plt

embeddings = model.get_embeddings(dataloader)
tsne = TSNE(n_components=2)
embeddings_2d = tsne.fit_transform(embeddings)

plt.scatter(embeddings_2d[:, 0], embeddings_2d[:, 1], c=labels)
plt.show()
```

### 3. **Probing Tasks**

在简单的辅助任务上测试：
- 预测口袋体积
- 预测配体大小
- 预测疏水性

---

## 🚀 推荐的实施顺序

### **Week 1-2: Phase 1 增强架构**

1. 测试 `enhanced_pocket_gnn.py`
2. 在 kcat 数据集上训练，与现有模型对比
3. 分析：GVP vs GAT, 是否值得继续

### **Week 3-4: Phase 2a 数据准备**

1. 从 PDB 下载大规模蛋白结构
2. 提取口袋（可以用 Fpocket 或你现有的流程）
3. 构建无标签数据集（`.pt` 格式）

### **Week 5-6: Phase 2b 预训练**

1. 实现预训练脚本（`pretrain_pocket.py`）
2. 在无标签数据上预训练（建议 GPU 服务器）
3. 监控损失和学习曲线

### **Week 7-8: Phase 2c 微调和评估**

1. 在 kcat 任务上微调预训练模型
2. 对比：预训练 vs 从零训练
3. 迁移实验：在 Km, Ki 等任务上测试

### **Week 9+: Phase 3 Evoformer（可选）**

如果 Phase 2 效果显著，再投入更多资源实现 Evoformer

---

## 📝 论文写作建议

### 故事线

1. **Introduction**: 现有方法只针对特定任务（kcat），缺乏通用性
2. **Method**: 提出预训练框架，学习通用蛋白口袋表征
3. **Experiments**:
   - 预训练提升下游任务性能
   - 迁移学习实验（多个任务）
   - 消融实验（哪个预训练任务最重要？）
   - 可视化（t-SNE, 注意力权重）
4. **Discussion**: 预训练模型的泛化能力和局限性

### 卖点

- **首个蛋白口袋预训练模型**（如果真的首个）
- **SOTA 架构**（GVP, Evoformer）
- **多任务验证**（不只是 kcat）
- **开源模型和代码**（提升影响力）

---

## 🔬 参考文献（必读）

### 预训练

- **SimCLR**: Chen et al., "A Simple Framework for Contrastive Learning of Visual Representations", ICML 2020
- **MoCo**: He et al., "Momentum Contrast for Unsupervised Visual Representation Learning", CVPR 2020
- **BERT**: Devlin et al., "BERT: Pre-training of Deep Bidirectional Transformers", NAACL 2019

### 几何 GNN

- **GVP-GNN**: Jing et al., "Learning from Protein Structure with Geometric Vector Perceptrons", ICLR 2021
- **SE(3)-Transformer**: Fuchs et al., "SE(3)-Transformers: 3D Roto-Translation Equivariant Attention Networks", NeurIPS 2020
- **EGNN**: Satorras et al., "E(n) Equivariant Graph Neural Networks", ICML 2021

### AlphaFold

- **AlphaFold 2**: Jumper et al., "Highly accurate protein structure prediction with AlphaFold", Nature 2021
- **Evoformer 详解**: https://www.blopig.com/blog/2021/07/alphafold-2-is-here-whats-behind-the-structure-prediction-miracle/

### 蛋白预训练

- **ESM-2**: Lin et al., "Evolutionary-scale prediction of atomic-level protein structure with a language model", Science 2023
- **ProteinMPNN**: Dauparas et al., "Robust deep learning-based protein sequence design using ProteinMPNN", Science 2022

---

## 💡 最后的建议

1. **不要急于实现所有功能**：先做 Phase 1，验证效果，再决定是否继续
2. **重视数据质量**：预训练的效果很大程度上取决于数据
3. **做好消融实验**：证明每个组件的贡献
4. **开源你的模型**：这是提升影响力的最好方式
5. **与 ESM-2 对比**：ESM-2 是序列表征的 SOTA，你的是结构表征，两者互补

祝你成功！🚀
