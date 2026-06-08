# 0319组会汇报（论文进展、当前结果与投稿计划）

---

---

## 1. 汇报提纲


1. 研究目标与方法概览  
2. 当前主结果  
3. 与基线方法的比较  
4. 结构对接与方法合理性验证  
5. 可解释性分析  
6. 论文完成度与投稿计划


---

## 2. 研究问题与方法概览


- 目标是预测酶催化常数 log10(kcat)
- 现有方法要么偏序列，要么偏结构，缺少局部几何与全局语义的联合建模
- PocketGNN 的核心思路是：
  - 局部 3D 口袋图表示催化微环境
  - 全局序列 embedding 补充进化和语义信息
  - 最后做跨模态融合回归


> 这个工作的核心不是单纯堆模型，而是把催化真正依赖的局部几何约束和全局蛋白上下文一起纳入表征。

### 插图

![PocketGNN 方法概览](paperwriting/Architecture_EN.jpg)

---

## 3. 当前主结果

### 数据与设置

- 主评估设置：40% 同源性拆分
- 测试集：898 个样本
- 该设置更接近 OOD 泛化，而不是简单随机拆分

### 关键结果

| 指标 | 数值 |
|------|------|
| Pearson r | **0.716** |
| R² | **0.387** |
| MAE | **0.901** |
| RMSE | **1.197** |

数据来源：
- `results/test_hom40_evaluation/test_metrics.json`
 

- 在严格同源性拆分下，Pearson 0.716 说明模型已经抓到了比较稳的趋势关系
- R² 没有特别高，但这类跨酶泛化任务本身难度较高，不能用随机拆分下的指标来判断

### 插图

![PocketGNN 主结果散点图](results/test_hom40_evaluation/test_kcat_prediction_scatter.png)

![PocketGNN 主结果残差直方图](results/test_hom40_evaluation/test_residual_histogram.png)

---

## 4. 与基线方法的比较

### 共同样本上的公平比较

| 共同样本集 | 方法 | 样本数 | Pearson r | R² | MAE |
|------------|------|--------|-----------|----|-----|
| CatPred overlap | CatPred | 3439 | 0.608 | 0.165 | 0.942 |
| CatPred overlap | PocketGNN | 3439 | **0.864** | **0.745** | **0.479** |
| CataPro overlap | CataPro | 1455 | 0.683 | 0.444 | 0.892 |
| CataPro overlap | PocketGNN | 1455 | **0.868** | **0.752** | **0.487** |

说明：
- 不同 baseline 覆盖样本数不同，因此不能只看不同文件里的总体指标
- 现在已经进一步做了共同样本上的 paired 显著性检验

### 统计显著性

#### PocketGNN vs CatPred（n=3439）
- Pearson 优势：+0.2565，p = 0.0002
- R² 优势：+0.5808，p = 0.0002
- MAE 优势：+0.4636，p = 0.0002
- RMSE 优势：+0.6291，p = 0.0002

#### PocketGNN vs CataPro（n=1455）
- Pearson 优势：+0.1853，p = 0.0002
- R² 优势：+0.3077，p = 0.0002
- MAE 优势：+0.4050，p = 0.0002
- RMSE 优势：+0.3913，p = 0.0002

数据来源：
- `results/significance/significance_results.json`

### 结论

> 现在不只是“看起来比 baseline 好”，而是在共同样本配对比较下，优势具有统计显著性。

### 新补的分层稳健性

- 按序列长度三分位分层后，PocketGNN 对 CatPred 的 Pearson 优势仍在 **0.207-0.281**
- 按底物 heavy atom 三分位分层后，PocketGNN 对 CatPred 的 Pearson 优势仍在 **0.244-0.286**
- 对 CataPro 也是一致趋势，Pearson 优势在 **0.158-0.227**
- 说明改进不是集中在某一类序列长度或某一类底物上

数据来源：
- `results/stratified_significance/STRATIFIED_SIGNIFICANCE_REPORT.md`

### 插图

![PocketGNN 与基线方法比较主图](paperwriting/figures/fig1_method_comparison.png)

![PocketGNN 与基线方法比较散点图](results/baseline_comparison/comparison_scatter.png)

---

## 5. 结构对接与方法合理性验证

### 为什么要讲这页

- 结构输入是否可信？
- 所以要主动说明，对接模块不是黑箱前处理，而是方法链条中的关键验证点

### 当前结果

- 已完成 DiffDock 与 Vina 的对接对比
- 已补 docking robustness 分析（940 个成功对接样本）
- 目的不是证明 DiffDock 在所有场景绝对最强，而是证明它适合当前自动化流程
- 对我们这个大规模任务，核心优势是：
  - 无需手动指定 binding site
  - 可批量处理
  - 与后续 pocket 提取流程兼容

### robustness 结果

- DiffDock confidence 与预测绝对误差几乎无相关：
  - Pearson r = 0.0267, p = 0.413
  - Spearman rho = 0.0361, p = 0.268
- 按 confidence 三分位分层后，模型性能基本稳定：
  - low: Pearson 0.886, MAE 0.449
  - mid: Pearson 0.835, MAE 0.481
  - high: Pearson 0.834, MAE 0.491

这说明在已经成功构图的样本上，下游预测并不强依赖“只有高 confidence pose 才能工作”。

### 

> 对接模块在这里更像是一个自动化结构预处理器。我们关心的是它是否足够稳定地提供可用 pocket，而不是把 docking benchmark 本身作为论文核心。

### 插图

![DiffDock 与 Vina 对接比较](paperwriting/figures/fig3_docking_comparison.png)

![Docking robustness 分析](results/docking_robustness/docking_robustness.png)

---

## 6. 不同酶类上的泛化表现

### EC-wise 结果

| EC 类别 | N | R² | Pearson r | MAE |
|---------|---|----|-----------|-----|
| EC 1 | 227 | 0.792 | 0.914 | 0.406 |
| EC 2 | 67 | 0.693 | 0.886 | 0.475 |
| EC 3 | 36 | 0.832 | 0.936 | 0.449 |
| EC 4 | 42 | 0.885 | 0.958 | 0.465 |
| EC 5 | 31 | 0.950 | 0.978 | 0.309 |
| EC 6 | 18 | 0.944 | 0.976 | 0.363 |

数据来源：
- `results/ec_wise_analysis/ec_performance.json`


- 模型不是只在某一类酶上有效
- 六大 EC 类别上都能保持较强相关性
- 支撑“泛化能力”而不是追求绝对最高分

### 插图

![EC-wise 泛化表现](results/ec_analysis/figS_ec_wise_performance.png)

---

## 7. 可解释性分析


目前不只是停留在“模型预测得还可以”，还补上了为什么这个模型设计合理。

### 关键结果

#### 边特征重要性分解
- RBF 距离：11.15%
- 键角：61.88%
- 二面角：26.97%

也就是说：
- **角度相关几何特征总贡献约 88.9%**

数据来源：
- `results/interpretability/feature_importance/feature_importance_summary.json`

### 要讲的话

- 这个结果非常符合酶催化的化学直觉
- 模型主要依赖的不是“原子离得近不近”
- 而是更细的几何关系，尤其是角度和构象信息
- 这说明 24 维边特征设计不是堆特征，而是真的学到了与催化有关的结构约束

### 插图

![特征类型重要性](results/interpretability/feature_importance/figS12b_feature_type_importance.png)

![边特征重要性](results/interpretability/feature_importance/figS12_edge_feature_importance.png)

![节点特征重要性](results/interpretability/feature_importance/figS12_node_feature_importance.png)

---

## 8. 误差分析与局限性

### 已有观察

- 口袋更大、图更复杂时，误差会略有升高
- 不同 EC 类别的误差分布不同
- 说明任务难度部分来自机制异质性和结构复杂度，而不是单一建模问题

### 局限

1. 结构输入仍然受到预测结构和 docking 质量影响，但当前 robustness 结果表明这种影响不是简单线性主导  
2. 不同基线的样本覆盖不完全一致  
3. 目前解释性还主要在 feature level，机制级 case study 还可以继续补



### 插图

![残差分析图](results/test_hom40_evaluation/test_residuals.png)

![高误差样本分析](results/interpretability/outliers/figS14_outlier_investigation.png)

---

## 9. 论文当前完成度

### 已完成部分

- 主文稿框架基本完成
- 主要图表已经有现成版本
- 补充材料框架已完成
- 显著性分析与解释性分析已经补进来
- 投稿相关材料已经基本具备雏形

### 当前剩余工作

1. 统一主文、SI、组会材料中的数字与样本数  
2. 完成最小必要补证  
3. 整理完整投稿包

### 进度表

| 模块 | 当前状态 |
|------|----------|
| 主结果 | 已稳定 |
| 基线比较 | 已完成 |
| 显著性 | 已完成 |
| 分层显著性 | 已完成 |
| docking robustness | 已完成 |
| 可解释性 | 已完成 |
| 投稿材料 | 接近完成 |
| 最后补证 | 还剩少量文字整合 |

---

## 10. 投稿前计划

### 三步走

#### Step 1: 文稿定版
- 统一全文数字口径
- 确认图表与 caption
- 明确哪些进主文，哪些进 SI

#### Step 2: 最小必要补证
- 将已完成的分层显著性和 docking robustness 正式写入主文 / SI
- 补一个更干净的高误差样本归因总结

#### Step 3: 投稿与预案
- 完成 cover letter、availability、checklist
- 准备可能的审稿人问题


---




---

## 附：Markdown 中已插入的图

1. 研究框架：`paperwriting/Architecture_EN.jpg`
2. 主结果：`results/test_hom40_evaluation/test_kcat_prediction_scatter.png`
3. 主结果残差：`results/test_hom40_evaluation/test_residual_histogram.png`
4. 基线比较：`paperwriting/figures/fig1_method_comparison.png`
5. 基线比较散点：`results/baseline_comparison/comparison_scatter.png`
6. 对接比较：`paperwriting/figures/fig3_docking_comparison.png`
7. docking robustness：`results/docking_robustness/docking_robustness.png`
8. EC 泛化：`results/ec_analysis/figS_ec_wise_performance.png`
9. 特征类型重要性：`results/interpretability/feature_importance/figS12b_feature_type_importance.png`
10. 边特征重要性：`results/interpretability/feature_importance/figS12_edge_feature_importance.png`
11. 节点特征重要性：`results/interpretability/feature_importance/figS12_node_feature_importance.png`
12. 误差分析：`results/test_hom40_evaluation/test_residuals.png`
13. 高误差样本分析：`results/interpretability/outliers/figS14_outlier_investigation.png`

---

