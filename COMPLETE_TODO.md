# PocketGNN 预训练模型：完整 TODO 和核心实现逻辑

## 🎯 项目目标

从 **任务导向的 kcat 预测** 升级为 **通用的蛋白口袋预训练模型**，实现以下目标：
1. 学习可迁移的口袋表征
2. 提升 kcat 预测性能（R² +0.10-0.15）
3. 支持多任务迁移（Km, Ki, 结合亲和力）
4. 开源预训练模型和代码

---

## 📋 完整 TODO List

### **Phase 0: 准备工作（1 周）**

- [ ] **0.1 环境检查**
  - [ ] 确认 PyTorch Geometric 版本（需要支持 GATConv with edge_attr）
  - [ ] 确认 GPU 可用性（8x3090）
  - [ ] 安装额外依赖：`e3nn`（用于 GVP），`wandb`（实验追踪）
  ```bash
  pip install e3nn wandb torch-cluster torch-scatter torch-sparse
  ```

- [ ] **0.2 代码整理**
  - [ ] 备份当前代码（`git tag v1.0-baseline`）
  - [ ] 创建新分支：`git checkout -b pretrain-dev`
  - [ ] 将我提供的代码集成到项目中：
    - `src/enhanced_pocket_gnn.py`
    - `src/pretrain_framework.py`

- [ ] **0.3 数据审查**
  - [ ] 统计当前数据集：
    ```python
    import torch
    dataset = torch.load('data/processed/kcat_train.pt')
    print(f"样本数: {len(dataset)}")
    print(f"平均口袋大小: {sum(d.num_nodes for d in dataset) / len(dataset):.1f} 个原子")
    ```
  - [ ] 检查数据完整性（是否有 pos, edge_attr）
  - [ ] 可视化几个样本（确保 3D 坐标正确）

---

### **Phase 1: 增强架构验证（1-2 周）**

#### **目标**: 验证 GVP + Pair Representation 是否比现有 GAT 更好

- [ ] **1.1 实现基础 GVP 模型**
  - [ ] 修复 `enhanced_pocket_gnn.py` 中的 bug（如果有）
  - [ ] 添加 `from_pretrained()` 方法（用于加载预训练权重）
  - [ ] 添加 `save_pretrained()` 方法（保存检查点）

- [ ] **1.2 在 kcat 数据集上训练（不预训练）**
  - [ ] 复制 `train.py` 为 `train_enhanced.py`
  - [ ] 修改模型加载部分：
    ```python
    from enhanced_pocket_gnn import EnhancedPocketGNN

    model = EnhancedPocketGNN(
        node_input_dim=52,
        edge_input_dim=24,
        hidden_dim=128,
        num_layers=4,
        use_pair_repr=True,  # 先测试不用配对表示
        output_dim=1
    )
    ```
  - [ ] 训练 100 epochs，记录结果

- [ ] **1.3 对比实验**
  - [ ] Baseline (当前 PocketGNNKcatOnly): R² = ?
  - [ ] GVP (不用 pair_repr): R² = ?
  - [ ] GVP + Pair Representation: R² = ?
  - [ ] 记录训练时间和显存占用

- [ ] **1.4 决策点**
  - [ ] **如果 R² 提升 > 0.03**: 继续 Phase 2
  - [ ] **如果 R² 提升 < 0.03**: 调试或回退到原架构

---

### **Phase 2: 预训练数据准备（1-2 周）**

#### **目标**: 收集大规模无标签口袋数据（目标 50k-100k）

- [ ] **2.1 从现有数据中提取无标签口袋**
  - [ ] 你的 20k kcat 数据本身就可以用（只用结构，不用标签）
  - [ ] 创建脚本 `src/create_unlabeled_dataset.py`:
    ```python
    # 从有标签数据中移除标签，只保留结构
    labeled_data = torch.load('data/processed/kcat_train.pt')
    unlabeled_data = []

    for data in labeled_data:
        unlabeled_data.append(Data(
            x=data.x,
            pos=data.pos,
            edge_index=data.edge_index,
            edge_attr=data.edge_attr,
            sample_id=data.sample_id  # 保留 ID 用于追踪
        ))

    torch.save(unlabeled_data, 'data/processed/unlabeled_pockets.pt')
    ```

- [ ] **2.2 从 PDB 收集更多口袋（可选，如果需要更多数据）**
  - [ ] 下载 PDB 中所有酶结构（EC 号 1.x.x.x - 6.x.x.x）
  - [ ] 使用你现有的 docking 流程提取口袋
  - [ ] 或使用 Fpocket 等工具快速提取
  - [ ] 目标：收集 50k-100k 口袋

- [ ] **2.3 数据增强测试**
  - [ ] 测试 `PocketAugmentation` 类：
    ```python
    from pretrain_framework import PocketAugmentation

    # 测试旋转增强
    data_aug = PocketAugmentation.augment(data, ['rotation', 'noise'])
    # 可视化原始和增强后的口袋（确保合理）
    ```

- [ ] **2.4 创建预训练数据加载器**
  - [ ] 实现 `PretrainDataLoader`（支持动态增强）
  - [ ] 测试批处理（batch_size=32）

---

### **Phase 3: 预训练实现（2-3 周）**

#### **目标**: 在无标签数据上预训练，学习通用口袋表征

- [ ] **3.1 完善预训练脚本**
  - [ ] 创建 `src/pretrain_pocket.py`（完整训练循环）
  - [ ] 关键组件：
    - 模型：`PretrainPocketModel`（包装 `EnhancedPocketGNN`）
    - 四种任务：MAM, Distance Prediction, Contrastive, Denoising
    - 优化器：AdamW with weight decay
    - 学习率调度：CosineAnnealingWarmRestarts
    - 日志：WandB

- [ ] **3.2 预训练超参数选择**
  ```python
  # 推荐配置（8x3090）
  config = {
      'batch_size': 64,  # 每张 GPU 8 个样本
      'lr': 5e-4,
      'weight_decay': 1e-5,
      'epochs': 100,
      'warmup_epochs': 10,
      'task_weights': {
          'mam': 1.0,           # Masked Atom Modeling
          'distance': 0.5,      # Distance Prediction
          'contrastive': 1.0,   # Contrastive Learning
          'denoising': 0.3      # Denoising
      }
  }
  ```

- [ ] **3.3 分布式训练配置（多 GPU）**
  - [ ] 使用 PyTorch DDP（DistributedDataParallel）
  ```bash
  # 8 卡并行训练
  torchrun --nproc_per_node=8 src/pretrain_pocket.py \
      --dataset data/processed/unlabeled_pockets.pt \
      --save_dir pretrained_models/ \
      --batch_size 64 \
      --epochs 100
  ```

- [ ] **3.4 预训练监控**
  - [ ] 每 1000 steps 记录损失
  - [ ] 每 5 epochs 保存检查点
  - [ ] 监控指标：
    - MAM 准确率（原子类型预测正确率）
    - Distance MAE（距离预测误差）
    - Contrastive Loss（对比损失）
    - Denoising MAE（去噪误差）

- [ ] **3.5 预训练评估（线性探测）**
  - [ ] 冻结 encoder，只训练线性层
  - [ ] 在小规模 kcat 数据上测试（10% 数据）
  - [ ] 如果线性探测 R² > 0.5，说明 encoder 学到了有用特征

---

### **Phase 4: 下游任务微调（1-2 周）**

#### **目标**: 在 kcat 任务上微调，验证预训练效果

- [ ] **4.1 创建微调脚本**
  - [ ] 创建 `src/finetune_kcat.py`
  ```python
  # 加载预训练模型
  model = EnhancedPocketGNN.from_pretrained('pretrained_models/best.pt')

  # 替换输出层（kcat 预测）
  model.prediction_head = nn.Sequential(
      nn.LayerNorm(128),
      nn.Linear(128, 64),
      nn.ReLU(),
      nn.Dropout(0.1),
      nn.Linear(64, 1)  # kcat 输出
  )

  # 微调（使用较小学习率）
  optimizer = torch.optim.AdamW([
      {'params': model.encoder.parameters(), 'lr': 1e-5},  # encoder 小学习率
      {'params': model.prediction_head.parameters(), 'lr': 1e-3}  # head 大学习率
  ])
  ```

- [ ] **4.2 对比实验（关键）**
  | 实验 | 配置 | 预期 R² |
  |------|------|---------|
  | Baseline | 从零训练（当前方法） | 0.XX |
  | Pretrain + Finetune | 预训练 + 微调 | 0.XX + 0.10 |
  | Frozen Encoder | 冻结 encoder + 只训练 head | 0.XX + 0.05 |

- [ ] **4.3 数据效率实验**
  - [ ] 用 10% 数据微调（~2k 样本）
  - [ ] 用 20% 数据微调（~4k 样本）
  - [ ] 用 50% 数据微调（~10k 样本）
  - [ ] 用 100% 数据微调（~20k 样本）
  - [ ] 画图：预训练 vs 从零训练在不同数据量下的性能

- [ ] **4.4 消融实验**
  - [ ] 只用 MAM 预训练
  - [ ] 只用 Contrastive 预训练
  - [ ] 只用 Distance Prediction 预训练
  - [ ] 全部任务预训练（完整版）
  - [ ] 分析哪个任务最重要

---

### **Phase 5: 多任务迁移验证（1-2 周）**

#### **目标**: 验证预训练模型的通用性

- [ ] **5.1 准备其他任务数据集**
  - [ ] **Km 预测**：如果你有 Km 数据
  - [ ] **Ki 预测**：抑制剂结合常数（可从 ChEMBL 获取）
  - [ ] **结合亲和力**：蛋白-配体亲和力（PDBbind 数据集）

- [ ] **5.2 Zero-shot 测试**
  - [ ] 直接用预训练的 encoder 提取特征
  - [ ] 用简单的线性回归预测新任务
  - [ ] 如果效果好（R² > 0.3），说明学到了通用特征

- [ ] **5.3 Few-shot 微调**
  - [ ] 只用 100 个样本微调
  - [ ] 对比：预训练 vs 从零训练（few-shot 场景）

- [ ] **5.4 可视化分析**
  - [ ] t-SNE/UMAP 可视化口袋嵌入
  - [ ] 不同酶类（EC 号）是否聚类？
  - [ ] 功能相似的口袋是否距离近？

---

### **Phase 6: 论文撰写和开源（2 周）**

- [ ] **6.1 实验结果整理**
  - [ ] 制作表格：所有实验结果
  - [ ] 绘制图表：
    - 预训练 vs 从零训练（性能对比）
    - 数据效率曲线
    - 消融实验结果
    - t-SNE 可视化
    - 注意力权重可视化

- [ ] **6.2 论文撰写**
  - [ ] Abstract（150 词）
  - [ ] Introduction（问题 + Gap + 你的方法）
  - [ ] Method（架构 + 预训练任务 + 实现细节）
  - [ ] Experiments（数据集 + 实验设置 + 结果）
  - [ ] Discussion（优势 + 局限性 + 未来工作）
  - [ ] References（引用 DLKcat, CatPred, GVP, ESM-2 等）

- [ ] **6.3 代码整理**
  - [ ] 清理无用代码
  - [ ] 添加 README
  - [ ] 添加使用示例（Jupyter Notebook）
  - [ ] 添加单元测试

- [ ] **6.4 模型发布**
  - [ ] 上传预训练权重到 Hugging Face Model Hub
  - [ ] 或上传到 Zenodo（获得 DOI）
  - [ ] 提供下载脚本

- [ ] **6.5 投稿**
  - [ ] 选择会议/期刊（ICLR 2026 / NeurIPS 2025）
  - [ ] arXiv preprint（占坑）
  - [ ] 正式投稿

---

## 🔧 核心实现逻辑详解

### **1. 整体架构（三层设计）**

```
┌─────────────────────────────────────────────────────────┐
│                  应用层（下游任务）                       │
│  kcat 预测 │ Km 预测 │ Ki 预测 │ 结合亲和力 │ ...       │
└─────────────────────────────────────────────────────────┘
                           ↑ 微调
┌─────────────────────────────────────────────────────────┐
│              表征层（预训练模型）                         │
│  EnhancedPocketGNN (GVP + Pair Representation)          │
│  输出：128 维口袋嵌入（通用表征）                         │
└─────────────────────────────────────────────────────────┘
                           ↑ 预训练
┌─────────────────────────────────────────────────────────┐
│              数据层（无标签口袋）                         │
│  20k kcat 口袋 + 50k PDB 口袋 = 70k 预训练数据          │
└─────────────────────────────────────────────────────────┘
```

---

### **2. 核心模块：EnhancedPocketGNN**

#### **2.1 输入处理**

```python
输入：PyG Data 对象
  - x: [N, 52] 节点特征（原子类型、残基类型、物理化学性质）
  - pos: [N, 3] 3D 坐标
  - edge_index: [2, E] 边连接
  - edge_attr: [E, 24] 边特征（RBF 距离、角度、二面角）
```

#### **2.2 特征分解（GVP 核心思想）**

```python
标量特征（旋转不变）:
  - 原子类型 one-hot
  - 残基类型 one-hot
  - 物理化学性质（质量、电负性）

向量特征（旋转等变）:
  - 3D 坐标 → 初始化为单位向量
  - 边方向向量
```

**为什么这样设计？**
- 蛋白结构有 **旋转对称性**（旋转后功能不变）
- 标量特征：旋转后不变（如原子类型）
- 向量特征：旋转后等变（方向改变，但相对关系不变）

#### **2.3 GVP 层的前向传播**

```python
def forward(scalar_feat, vector_feat, edge_index):
    # Step 1: Message Passing
    for i, j in edge_index:
        # 计算边的向量特征（方向）
        edge_vec = (pos[i] - pos[j]) / ||pos[i] - pos[j]||

        # 标量消息（聚合邻居信息）
        scalar_msg[i] = MLP([scalar_feat[j], ||vector_feat[j]||])

        # 向量消息（保持等变性）
        vector_msg[i] = edge_vec + vector_feat[j]

    # Step 2: Update
    scalar_feat = scalar_feat + MLP(scalar_msg, ||vector_msg||)
    vector_feat = vector_feat + vector_msg

    return scalar_feat, vector_feat
```

**关键点**：
- 向量特征只能通过 **线性变换**（保持等变性）
- 标量特征可以通过 **MLP**（非线性）
- 向量的范数（||v||）是标量（可以输入 MLP）

#### **2.4 配对表示（Pair Representation）**

```python
# 为每对原子 (i, j) 维护一个表示 z_ij
pair_repr: [N, N, pair_dim]

# Triangle Update (AlphaFold 风格)
# 利用三角不等式约束：d(i,k) + d(k,j) >= d(i,j)
for i, j, k in all_triplets:
    z_ij = z_ij + W1 @ z_ik @ W2 @ z_kj  # Outgoing
    z_ij = z_ij + W3 @ z_ki @ W4 @ z_jk  # Incoming
```

**为什么有效？**
- 编码复杂的空间关系（不仅是两两距离）
- Triangle Update 天然满足几何约束
- AlphaFold 2 的核心创新

---

### **3. 预训练任务详解**

#### **3.1 Masked Atom Modeling (MAM)**

```python
# 目标：预测被遮盖的原子类型

# Step 1: 随机遮盖 15% 的原子
mask_indices = random.sample(range(N), k=int(0.15 * N))
true_labels = x[mask_indices, :10].argmax(dim=-1)  # 原子类型

# Step 2: 用特殊 token 替换
x[mask_indices] = [MASK_TOKEN]

# Step 3: 前向传播 + 预测
node_embeddings = encoder(data)
pred_logits = MLP(node_embeddings[mask_indices])  # [num_masked, 10]

# Step 4: 损失
loss = CrossEntropyLoss(pred_logits, true_labels)
```

**为什么有效？**
- 强制模型理解原子的化学环境
- 类似 BERT 的 Masked Language Model

#### **3.2 Distance Prediction**

```python
# 目标：预测原子对之间的距离

# Step 1: 随机采样原子对
atom_pairs = random_pairs(N, num_pairs=100)  # [100, 2]

# Step 2: 计算真实距离
true_distances = ||pos[atom_pairs[:, 0]] - pos[atom_pairs[:, 1]]||

# Step 3: 预测距离
emb_i = node_embeddings[atom_pairs[:, 0]]
emb_j = node_embeddings[atom_pairs[:, 1]]
pred_distances = MLP(concat(emb_i, emb_j))  # [100, 1]

# Step 4: 损失
loss = MSELoss(pred_distances, true_distances)
```

**为什么有效？**
- 学习几何关系（距离是最基本的几何信息）
- 强制模型编码 3D 空间结构

#### **3.3 Contrastive Learning（核心）**

```python
# 目标：同一口袋的不同视图应该相似

# Step 1: 生成两个增强视图
data1 = augment(data, ['rotation', 'noise'])
data2 = augment(data, ['rotation', 'noise'])

# Step 2: 提取嵌入
z1 = encoder(data1)  # [batch_size, 128]
z2 = encoder(data2)  # [batch_size, 128]

# Step 3: 计算相似度矩阵
z1 = normalize(z1)  # L2 归一化
z2 = normalize(z2)
similarity = z1 @ z2.T / temperature  # [batch_size, batch_size]

# Step 4: 对比损失（InfoNCE）
# 对于样本 i，z1[i] 和 z2[i] 是正样本对，其他都是负样本
labels = [0, 1, 2, ..., batch_size-1]
loss = CrossEntropyLoss(similarity, labels)
```

**为什么有效？**
- **正样本对**：同一口袋的不同视角（旋转、加噪）
- **负样本对**：不同口袋
- 强制模型学习 **旋转不变** 和 **鲁棒** 的表征

#### **3.4 Denoising**

```python
# 目标：从加噪坐标恢复原始结构

# Step 1: 给坐标加噪声
noise = randn_like(pos) * 0.1  # 标准差 0.1 Å
noisy_pos = pos + noise

# Step 2: 预测偏移
data.pos = noisy_pos
pred_offset = encoder_denoising(data)  # [N, 3]

# Step 3: 损失
loss = MSELoss(pred_offset, -noise)  # 预测的偏移应该是负噪声
```

**为什么有效？**
- 学习结构的 **物理约束**（哪些构象合理，哪些不合理）
- 类似 Denoising AutoEncoder

---

### **4. 预训练 → 微调流程**

#### **4.1 预训练阶段**

```python
# 在无标签数据上训练
for epoch in range(100):
    for batch in unlabeled_dataloader:
        # 计算四种损失
        loss_mam = masked_atom_modeling(batch)
        loss_dist = distance_prediction(batch)
        loss_cl = contrastive_learning(batch)
        loss_dn = denoising(batch)

        # 加权求和
        total_loss = loss_mam + 0.5*loss_dist + loss_cl + 0.3*loss_dn

        # 反向传播
        total_loss.backward()
        optimizer.step()

    # 保存检查点
    if epoch % 10 == 0:
        model.save_pretrained(f'pretrained_models/epoch_{epoch}.pt')
```

#### **4.2 微调阶段**

```python
# 加载预训练权重
model = EnhancedPocketGNN.from_pretrained('pretrained_models/best.pt')

# 替换输出层
model.prediction_head = nn.Linear(128, 1)  # kcat 预测

# 微调（使用较小学习率）
optimizer = AdamW([
    {'params': model.encoder.parameters(), 'lr': 1e-5},
    {'params': model.prediction_head.parameters(), 'lr': 1e-3}
])

for epoch in range(50):
    for batch in kcat_dataloader:
        pred = model(batch)
        loss = MSELoss(pred, batch.y)
        loss.backward()
        optimizer.step()
```

---

### **5. 为什么预训练有效？（理论基础）**

#### **5.1 表征学习视角**

```
从零训练：
  [原子坐标] → [随机初始化的 GNN] → [kcat 预测]
  ↑ 只能学到"与 kcat 相关"的特征

预训练后：
  [原子坐标] → [预训练的 GNN（学到通用几何特征）] → [kcat 预测]
  ↑ 学到了"口袋的本质特征"（几何、化学、拓扑）
```

#### **5.2 数据效率视角**

```
从零训练：需要大量标注数据（kcat 昂贵）
预训练：可以利用无标签数据（PDB 免费）

例子：
  - 从零训练：需要 20k 标注样本才能达到 R²=0.70
  - 预训练后：只需 4k 标注样本就能达到 R²=0.70
```

#### **5.3 迁移学习视角**

```
预训练学到的特征：
  - 口袋的几何形状（体积、深度、曲率）
  - 原子的化学环境（疏水性、电荷分布）
  - 空间关系（距离、角度、拓扑）

这些特征是通用的：
  - kcat 预测 ✓
  - Km 预测 ✓
  - Ki 预测 ✓
  - 结合亲和力预测 ✓
```

---

### **6. 关键超参数和调优建议**

#### **6.1 模型超参数**

```python
# 推荐配置（8x3090，20k 数据）
model_config = {
    'hidden_dim': 128,       # 隐藏层维度
    'num_layers': 4,         # GVP 层数（不要太深，口袋小）
    'vector_dim': 16,        # 向量特征维度
    'pair_dim': 64,          # 配对表示维度
    'use_pair_repr': True,   # 是否使用配对表示（建议先不用，省显存）
}
```

#### **6.2 预训练超参数**

```python
pretrain_config = {
    'batch_size': 64,        # 每张 GPU 8 个样本
    'lr': 5e-4,              # 学习率（Adam 推荐）
    'weight_decay': 1e-5,    # L2 正则
    'epochs': 100,           # 预训练轮数
    'warmup_epochs': 10,     # 学习率预热
    'task_weights': {
        'mam': 1.0,          # 最重要（经验）
        'contrastive': 1.0,  # 最重要（经验）
        'distance': 0.5,     # 次要
        'denoising': 0.3     # 可选
    }
}
```

#### **6.3 微调超参数**

```python
finetune_config = {
    'batch_size': 32,
    'lr_encoder': 1e-5,      # encoder 小学习率（避免遗忘）
    'lr_head': 1e-3,         # head 大学习率（快速适应）
    'epochs': 50,            # 微调轮数（不要太多，避免过拟合）
}
```

---

### **7. 预期性能提升和验证指标**

#### **7.1 主要指标（kcat 预测）**

| 指标 | 从零训练 | 预训练+微调 | 提升 |
|------|---------|------------|------|
| R² | 0.65 | 0.75-0.80 | +0.10-0.15 |
| Pearson | 0.81 | 0.87-0.90 | +0.06-0.09 |
| MAE | 0.45 | 0.35-0.40 | -0.05-0.10 |

#### **7.2 数据效率指标**

| 数据量 | 从零训练 R² | 预训练+微调 R² |
|--------|------------|---------------|
| 10% (2k) | 0.40 | 0.60 |
| 20% (4k) | 0.50 | 0.68 |
| 50% (10k) | 0.60 | 0.74 |
| 100% (20k) | 0.65 | 0.78 |

#### **7.3 迁移学习指标**

| 任务 | Zero-shot R² | Few-shot R² (100样本) |
|------|--------------|---------------------|
| Km 预测 | 0.30-0.40 | 0.55-0.65 |
| Ki 预测 | 0.25-0.35 | 0.50-0.60 |

---

## 🚀 快速开始（最小可行方案）

如果你想快速验证 idea，可以按这个最小流程：

### **Week 1: 验证增强架构**
```bash
# 测试 GVP 是否比 GAT 好
python src/train_enhanced.py \
    --dataset data/processed/kcat_train.pt \
    --use_gvp
```

### **Week 2-3: 简单预训练**
```bash
# 只用 20k kcat 数据预训练（不收集新数据）
# 只用 Contrastive Learning（最重要的任务）
python src/pretrain_simple.py \
    --dataset data/processed/unlabeled_pockets.pt \
    --task contrastive \
    --epochs 50
```

### **Week 4: 微调验证**
```bash
# 微调并对比
python src/finetune_kcat.py \
    --pretrained pretrained_models/best.pt \
    --dataset data/processed/kcat_train.pt
```

**如果这个最小流程有效（R² +0.05），再投入更多资源做完整版！**

---

## 📞 遇到问题？

- **显存不够**：减小 `hidden_dim` (128→64) 或关闭 `use_pair_repr`
- **训练太慢**：减少 `num_layers` (4→3) 或减小 `batch_size`
- **效果不好**：检查数据增强是否合理，调整任务权重
- **代码 bug**：我随时可以帮你 debug

加油！🔥
