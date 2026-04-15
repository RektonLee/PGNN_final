# 0415 组会汇报：论文收束、关键结果审计与项目上下文冻结

日期：2026-04-15

本次汇报目标不是继续堆新实验，而是说明：论文主线已经从“强解释性包装”收束为“稳健预测 + 失败模式分析 + 清楚边界管理”，同时代码、结果、论文和上下文文档已经同步进 git，方便后续人和 AI 共同维护。

---

## 0. 给导师的简短汇报口径

这次主要是把上次组会指出的几个风险点补了一轮，没有重训主模型，也没有把结果包装得更漂亮。整体结果确实不是特别理想，尤其是 homology split 下的 R2 和极端 kcat 绝对误差仍然有限；但我补了更系统的 failure-mode 分析，让论文从“单纯报分数”变成“预测结果 + 错误来源 + 方法边界”的叙事。

具体做了四件事：

1. **EC-wise 旧图重做**：撤掉旧的错误 EC 图和漂亮但不可信的旧表，改用与主 prediction 对齐的 corrected EC-wise 结果。
2. **confidence/error 重新解释**：不再说 docking confidence 和误差存在机制关系，而是证明 DiffDock confidence 不能作为 downstream error proxy。
3. **IG 解释性降调**：不再写强百分比机制 claim，把 Integrated Gradients 改成 exploratory，并在 limitation 里说明 mixed-scale/categorical features 的问题。
4. **新增 calibration/failure analysis**：补了 true-kcat 分箱 bias 和 EC-specific calibration，说明模型主要问题是 dynamic-range compression，尤其高 kcat 样本被系统性低估。

现在论文的卖点不是“结果特别好”，而是：

> PocketGNN 在 homology-aware test 上仍保留趋势信号；同时我们清楚展示了它的校准问题、EC 类别差异和解释性边界。这使论文更诚实，也更容易 defend。

---

## 1. 本周核心结论

### 1.1 论文主线已重新收束

当前最稳主线：

> PocketGNN 通过自动 docking-to-pocket pipeline 构建底物条件化活性口袋图，并融合 ESM-2 全局序列语义，在 homology-aware held-out test 上保留可迁移的 kcat 趋势预测能力；同时 calibration、EC-wise、docking confidence 和 attribution 分析显示模型仍存在清楚限制。

这比之前更稳，因为现在不再依赖三个薄弱点：

1. 旧 EC-wise 图。
2. Integrated Gradients 强百分比解释。
3. confidence/error 的过度机制解释。

### 1.2 当前论文定位

现在论文不再强调：

- 模型已经解决 kcat prediction。
- 所有 EC 类别都强泛化。
- DiffDock confidence 说明 docking 质量不重要。
- Integrated Gradients 证明机制。

现在强调：

- scalable structure-aware predictor。
- local pocket geometry + global sequence semantics。
- homology-aware test 上仍有 trend signal。
- dynamic-range compression 是主要 failure mode。
- EC-wise behavior is heterogeneous。
- attribution is exploratory。

---

## 2. 主结果和新增分析

### 2.1 主 homology-aware test

来源：`results/test_hom40_evaluation/test_metrics.json`

| N | Pearson r | R2 | MAE | RMSE |
|---:|---:|---:|---:|---:|
| 898 | 0.716 | 0.387 | 0.901 | 1.197 |

解释口径：

- Pearson 0.716 表明模型仍能保留可迁移趋势信号。
- R2/MAE 说明绝对校准仍有限。
- 不把该结果包装成完美 OOD 泛化。

图：

![主结果散点图](results/test_hom40_evaluation/test_kcat_prediction_scatter.png)

### 2.2 新增 calibration/bias 分析

新增脚本：`scripts/analyze_prediction_bias.py`

新增结果：

- `results/bias_calibration/bias_calibration_summary.json`
- `results/bias_calibration/true_kcat_bin_bias.csv`
- `results/bias_calibration/fig_prediction_bias_calibration.png`

关键发现：

| 指标 | 值 |
|---|---:|
| global bias pred-true | -0.149 |
| true log10(kcat) range | -5.52 to 6.03 |
| predicted log10(kcat) range | -1.30 to 1.98 |
| lowest true-kcat decile bias | +1.95 |
| highest true-kcat decile bias | -2.04 |

解释：

- 模型不是随机乱错，而是存在 dynamic-range compression。
- 低真实 kcat 被高估，高真实 kcat 被低估。
- 这解释了为什么 Pearson 仍可用，但 R2/MAE 被极端区间限制。

图：

![Prediction bias calibration](results/bias_calibration/fig_prediction_bias_calibration.png)

### 2.2b 新增 failure-insight 深挖实验

新增脚本：`scripts/analyze_failure_insights.py`

新增结果：

- `results/failure_insights/failure_insights_summary.json`
- `results/failure_insights/true_kcat_decile_error_contribution.csv`
- `results/failure_insights/error_concentration.csv`
- `results/failure_insights/error_driver_correlations.csv`
- `results/failure_insights/fig_failure_insights_calibration.png`
- `results/failure_insights/fig_error_driver_correlations.png`

关键发现：

| 指标 | 值 |
|---|---:|
| raw predicted-vs-true slope | 0.269 |
| raw Pearson / R2 / MAE | 0.716 / 0.387 / 0.901 |
| post-hoc 5-fold affine calibration R2 / MAE | 0.508 / 0.786 |
| lowest + highest true-kcat deciles SSE share | 66.0% |
| worst 10% absolute-error samples SSE share | 53.3% |
| Spearman(error, n_nodes) | -0.002 |
| Spearman(error, n_edges) | 0.004 |
| Spearman(error, substrate heavy atoms) | -0.030 |
| Spearman(error, sequence length) | 0.061 |

解释：

- 这是目前最有用的新 insight：模型不是完全没有信号，而是有明显 dynamic-range compression。
- 极端低/高 kcat 是整体 R2/RMSE 的主要压力源；最低和最高 true-kcat decile 只占 20% 样本，却贡献 66.0% squared error。
- cross-fitted affine calibration 只能作为 post-hoc diagnostic，不能写成真正部署结果；但它说明一部分误差来自校准斜率，而不是排序信号完全丢失。
- 图规模、边数量、底物 heavy atoms、序列长度与误差都只有弱相关，说明主失败源不是“口袋图太大/底物太复杂”这种简单因素。

图：

![Failure insight calibration](results/failure_insights/fig_failure_insights_calibration.png)

![Error driver correlations](results/failure_insights/fig_error_driver_correlations.png)

### 2.3 Corrected EC-wise 分析

新增脚本：`scripts/analyze_ec_performance_from_predictions.py`

新增结果：

- `results/ec_analysis_corrected/ec_wise_performance.csv`
- `results/ec_analysis_corrected/ec_wise_performance.json`
- `results/ec_analysis_corrected/fig_ec_wise_performance_corrected.png`

正确 EC-wise 结果：

| EC | N | Pearson r | R2 | MAE |
|---|---:|---:|---:|---:|
| EC1 | 703 | 0.667 | 0.350 | 0.900 |
| EC2 | 67 | 0.773 | 0.503 | 0.559 |
| EC3 | 36 | 0.885 | 0.376 | 0.932 |
| EC4 | 42 | 0.813 | 0.422 | 1.047 |
| EC5 | 31 | 0.843 | 0.059 | 1.383 |
| EC6 | 18 | 0.973 | 0.615 | 0.932 |

处理口径：

- 旧 EC 图和旧漂亮表格不再使用。
- 新结论是 EC-wise heterogeneous。
- EC5 高 Pearson 但 R2/MAE 差，说明 calibration 或小样本不稳定。

图：

![Corrected EC-wise performance](results/ec_analysis_corrected/fig_ec_wise_performance_corrected.png)

### 2.4 新增 EC-specific calibration 分析

新增脚本：`scripts/analyze_ec_calibration.py`

新增结果：

- `results/ec_calibration/ec_calibration_summary.csv`
- `results/ec_calibration/ec_calibration_summary.json`
- `results/ec_calibration/fig_ec_calibration_diagnostics.png`

核心发现：

| EC | Calibration slope | High-tertile bias | 解释 |
|---|---:|---:|---|
| EC1 | 0.242 | -1.270 | 主体 EC 中也存在动态范围压缩 |
| EC2 | 0.425 | -0.764 | 相对较好，但 slope 仍低于 1 |
| EC3 | 0.406 | -1.523 | trend 强但高值低估 |
| EC4 | 0.277 | -1.651 | 高值低估明显 |
| EC5 | 0.303 | -2.755 | 解释 Pearson 高但 R2/MAE 差 |
| EC6 | 0.394 | -1.322 | 小样本 trend 强，但高值仍低估 |

解释口径：

- EC5 不是随机失败，而是严重 under-prediction 高 true-kcat 样本。
- EC-wise 的问题本质上是 calibration/sample-support issue。
- 这增强了论文的 failure-mode analysis。

图：

![EC-specific calibration diagnostics](results/ec_calibration/fig_ec_calibration_diagnostics.png)

### 2.5 Docking robustness 口径修正

来源：`results/docking_robustness/docking_robustness.json`

| 指标 | 值 |
|---|---:|
| N | 940 |
| overall Pearson | 0.853 |
| overall R2 | 0.720 |
| overall MAE | 0.473 |
| confidence vs abs error Pearson | 0.0267, p=0.413 |
| confidence vs abs error Spearman | 0.0361, p=0.268 |

新口径：

> DiffDock confidence is not a reliable downstream error proxy among successfully constructed graphs.

不再说：

- docking 质量不重要。
- confidence 和 error 无关代表 pose 不影响模型。

图：

![Docking robustness](results/docking_robustness/docking_robustness.png)

---

## 3. 组会反馈三点处理

### 3.1 梯度积分 / Integrated Gradients

问题：

- 节点特征混合 one-hot、计数、连续物理量。
- zero-baseline IG 对类别变量没有明确物理路径。
- raw gradient magnitude 受尺度影响。

处理：

- 主文和摘要删除强百分比 claim。
- Interpretability 降级为 qualitative saliency case。
- Supplementary 标注 IG 为 exploratory diagnostic。
- Future work 写 group perturbation / masking + train-set-fitted standardization。

### 3.2 特征归一化

问题：

- 当前输入特征没有统一标准化。
- 这对 attribution 尤其敏感。

处理：

- 不作为当前训练 bug 修复。
- 因为训练和推理使用一致尺度，主性能结果内部一致。
- 但 feature importance 必须降调。
- Supplementary 新增 feature-scale diagnostic 表。

### 3.3 “样本越多误差越大” / confidence scatter 随机

问题：

- 原 scatter 中密集区域更容易看到大误差点，可能只是样本量效应。
- confidence 与 absolute error 没有稳定单调关系。

处理：

- 新增 density-aware decile 表。
- 不再解释为 confidence/error 机制关系。
- 改写为 confidence score 不是 downstream error proxy。

---

## 4. 论文修改内容

### 4.1 `paperwriting/gemini.tex`

主要改动：

1. Abstract 删除 IG 强机制 claim。
2. Contributions 第 3 点改为 component sensitivity / failure modes。
3. Docking robustness 改写 confidence/error 解释。
4. 新增 calibration diagnostic 段落。
5. EC-wise section 使用 corrected EC 结果和图。
6. Interpretability 降级为 exploratory + qualitative case。
7. Limitations 增加 feature scaling and attribution。
8. Conclusion 强调 heterogeneity 和 calibration challenge。
9. 新增主文 `Failure-Mode Diagnostics` 小节和诊断表，把 dynamic-range compression、confidence proxy failure、EC5 calibration failure 放在一起讲。

### 4.2 `paperwriting/supplementary_info.md`

主要改动：

1. 替换 corrected EC 表。
2. 新增 feature-scale diagnostic 表。
3. docking robustness 表改写为 confidence 不是 error proxy。
4. 新增 density-aware confidence bins。
5. 新增 Table S8 prediction bias across true-kcat bins。
6. Figure S6 IG 标注为 exploratory。
7. 新增 Figure S7 prediction bias and calibration。

### 4.3 LaTeX 编译

已运行：

```bash
cd paperwriting
pdflatex -interaction=nonstopmode gemini.tex
pdflatex -interaction=nonstopmode gemini.tex
```

结果：

- 编译通过。
- 输出 `paperwriting/gemini.pdf`，15 页。

---

## 5. 新增维护文档

### 5.1 深度上下文文档

文件：`PROJECT_DEEP_CONTEXT_FOR_HUMAN_AND_AI.md`

用途：

- 给人和 AI 理解整个项目。
- 包含代码 pipeline、数据规模、模型设定、结果证据链、争议点、反方质疑、推荐答法。

### 5.2 实验设定与结果索引

文件：`EXPERIMENT_SETTINGS_AND_RESULTS.md`

用途：

- 记录模型怎么训。
- 训练数据和测试数据是什么。
- 关键结果和图表在哪里。
- 哪些结果可信，哪些 deprecated。

### 5.3 论文讲解与 rebuttal 手册

文件：`PAPER_EXPLAINER_FOR_TALK_AND_REBUTTAL.md`

用途：

- 假设论文已经投出或接收，用来给别人讲论文。
- 包含 one-minute pitch、逐图讲解、常见问题、rebuttal 预案。

### 5.4 论文冻结包

目录：`paper_freeze_202604/`

内容：

- manuscript: 当前 `gemini.tex`, `supplementary_info.md`, `gemini.pdf`
- figures: 主文和补充图
- results_core: 核心 JSON/CSV
- scripts_reproduce: 复现脚本
- manifests: 文档、checksum、source manifest

---

## 6. 代码与结果文件变动

### 6.1 新增复现脚本

| 脚本 | 用途 |
|---|---|
| `scripts/analyze_ec_performance_from_predictions.py` | 从主 prediction 对齐 hom40 test，生成 corrected EC-wise 结果 |
| `scripts/analyze_prediction_bias.py` | 生成 true-kcat bin calibration/bias 分析 |
| `scripts/analyze_docking_robustness.py` | 分析 DiffDock confidence 与 downstream error |
| `scripts/analyze_significance.py` | shared-sample baseline paired significance |

### 6.2 新增结果目录

| 目录 | 内容 |
|---|---|
| `results/ec_analysis_corrected/` | corrected EC-wise 表、JSON、图、aligned predictions |
| `results/bias_calibration/` | calibration summary、true-kcat bin 表、bias 图 |
| `results/docking_robustness/` | docking confidence robustness 结果 |
| `results/significance/` | paired baseline significance 结果 |
| `results/test_hom40_evaluation/` | 主 hom40 metrics、predictions、散点/残差图 |

---

## 7. Git 同步状态

当前分支：`final-experiments-paper-writing`

已提交 commit：

```text
1c7b911 docs: freeze paper context and reproducible analyses
```

该 commit 包含：

- 论文正文和补充材料更新。
- 当前 PDF。
- 三份核心维护文档。
- paper freeze 包。
- corrected EC、bias calibration、docking robustness、significance、hom40 evaluation 核心结果。
- 关键复现脚本。

未包含：

- `.pt` 数据文件。
- 模型 checkpoint。
- DiffDock cache。
- 旧组会文件和无关脏文件。

本次新增的 0415 报告和论文讲解手册后续也应提交到 git。

---

## 8. 当前风险与下一步

### 8.1 当前最主要风险

1. 主 checkpoint 是从 `kcat_full_1213.pt` 训练，再在 hom40 test 上评估；不要写成严格 hom40 train-only protocol。
2. 还没有 multi-seed 训练稳定性。
3. shared-sample baseline comparison 不是严格 OOD baseline。
4. docking confidence 不是真实 pose RMSD。
5. IG 不可作为强定量解释。

### 8.2 下一步建议

优先级从高到低：

1. 对 `gemini.tex` 做 narrative polish pass。
2. 建立 `figure_manifest.md` 和 `deprecated_results.md`。
3. 如果时间允许，做 EC-specific calibration/bias plot。
4. 如果必须强化 strict OOD claim，再考虑 hom40 train-only retraining + multi-seed。

---

## 9. 本次汇报一句话总结

> 论文已经从“结果堆叠和过强解释性 claim”收束为“结构化 pocket predictor + homology-aware trend signal + failure-mode analysis”。现在项目的关键代码、论文、核心结果和上下文文档已经冻结并同步，后续重点应放在 narrative polish 和边界管理，而不是继续盲目扩实验。
