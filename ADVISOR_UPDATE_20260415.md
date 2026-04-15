# 0415 导师汇报口径：结果一般，但论文更 solid 了

这份文件用于和导师口头汇报，不是论文正文。

## 一句话版本

我这轮没有重训模型，而是针对上次组会提到的几个问题补了分析和改了论文叙事。主结果没有变得更漂亮，homology split 下 R2 仍然一般；但现在论文更 solid，因为我把问题解释清楚了：模型有趋势预测能力，但存在 dynamic-range compression、EC-wise calibration 差异、DiffDock confidence 不能当误差 proxy，以及 IG 解释性不能强 claim。

## 可以直接说的话

老师，我这次主要补的是上次组会指出的几个风险点。结果本身确实不是特别理想，尤其是严格一点的 homology-aware test 下，Pearson 还有 0.716，但 R2 只有 0.387，MAE 大概 0.90。所以我没有再把论文往“模型特别强、机制解释很充分”那个方向写，而是改成了更稳的叙事：模型能保留趋势预测信号，但绝对校准和解释性还有明显边界。

我主要做了几件事：

1. EC-wise 的旧图我不用了，重新用主预测文件对齐测试集算了一版 corrected EC 结果。
2. 我新增了 prediction bias/calibration 分析，发现模型主要是把极端 kcat 往中间压。低 kcat 被高估，高 kcat 被低估。
3. 我又补了 EC-specific calibration，发现 EC5 不是完全没趋势，而是高 kcat tertile 被平均低估 2.755 个 log units，所以 Pearson 高但 R2/MAE 很差。
4. docking confidence 那块我改成更保守的说法：DiffDock confidence 不能作为 downstream error proxy，而不是说 docking 质量不重要。
5. Integrated Gradients 我也降调了，因为 one-hot/categorical features 用 zero baseline 积分不太严谨，现在只作为 exploratory。

现在论文会显得更充实一些，不是因为分数变好，而是因为分析更完整，能解释为什么结果是这样、模型哪里可靠、哪里不可靠。

另外我又补了一个更深入的 failure-insight 分析：最低和最高 true-kcat decile 只占 20% 样本，但贡献了 66.0% 的 squared error；最差 10% absolute-error 样本贡献了 53.3% 的 squared error。这说明现在 R2/RMSE 不好看，很大程度是极端动力学区间导致的。模型的 predicted-vs-true slope 只有 0.269，说明它把动态范围压得很厉害；一个 post-hoc 5-fold affine calibration 诊断能把 R2 从 0.387 提到 0.508、MAE 从 0.901 降到 0.786。这个不能当部署结果，只能说明错误里有相当一部分是 calibration slope 问题，而不是模型完全没有排序信号。

## 具体新增内容

### 1. 主文新增 Failure-Mode Diagnostics

位置：`paperwriting/gemini.tex`

新增内容：

- Global calibration：true range 是 `-5.52 to 6.03`，pred range 只有 `-1.30 to 1.98`。
- True-kcat deciles：最低 decile 平均高估 `+1.95`，最高 decile 平均低估 `-2.04`。
- Error concentration：最低和最高 true-kcat decile 贡献 `66.0%` squared error。
- Docking confidence：confidence vs absolute error Pearson `0.027`, p=`0.41`。
- EC5 calibration：Pearson `0.843`，但 R2 `0.059`，high-tertile bias `-2.755`。

这张表的作用是承认结果不完美，但把不完美变成可分析的 failure mode。

### 1b. 新增 failure-insight 深挖

新增文件：

- `scripts/analyze_failure_insights.py`
- `results/failure_insights/failure_insights_summary.json`
- `results/failure_insights/fig_failure_insights_calibration.png`
- `results/failure_insights/fig_error_driver_correlations.png`

核心结论：

- raw predicted-vs-true slope 是 `0.269`，证明 dynamic-range compression 很强。
- post-hoc 5-fold affine calibration 诊断：R2 `0.387 -> 0.508`，MAE `0.901 -> 0.786`。
- lowest + highest true-kcat deciles 贡献 `66.0%` squared error。
- worst 10% absolute-error samples 贡献 `53.3%` squared error。
- n_nodes、n_edges、substrate heavy atoms、sequence length 与 error 的 Spearman 相关都很弱。

这个分析可以帮我回答“为什么结果一般”：不是模型完全失效，而是极端 kcat 区间支撑不足 + 输出范围被压缩。

### 2. Supplementary 新增 EC-specific calibration

新增文件：

- `scripts/analyze_ec_calibration.py`
- `results/ec_calibration/ec_calibration_summary.csv`
- `results/ec_calibration/fig_ec_calibration_diagnostics.png`

核心结论：所有主要 EC class 的 calibration slope 都明显小于 1，说明模型普遍存在 dynamic-range compression，不只是某一个类别偶然出问题。

### 3. 论文解释性降调

原来如果写“某类几何特征贡献很高”，容易被问 Integrated Gradients 是否合理。现在改成：

- IG 只作为 exploratory。
- 不用百分比机制 claim。
- limitation 里写 mixed categorical/continuous features 和 feature scale 问题。
- future work 写 group perturbation / masking。

## 现在论文最稳的定位

不要说：

- 模型已经解决 kcat prediction。
- 所有 EC 都强泛化。
- docking confidence 无关说明 docking 不重要。
- IG 证明机制。

要说：

- 这是 scalable structure-aware predictor。
- 在 homology-aware test 上保留趋势信号。
- 绝对校准仍然有限。
- 新增分析解释了误差来源。
- 论文现在是 failure-aware / limitation-aware 的稳健版本。

## 如果导师问：那 novelty 是什么？

可以回答：

1. 把 substrate-conditioned active pocket graph 做成可扩展 pipeline。
2. 图里加入距离、角度、二面角统计，建模局部 stereochemistry。
3. 融合 ESM-2 的全局序列语义。
4. 不只报平均指标，还系统分析 homology-aware test 下的 failure modes。
5. 明确指出 docking confidence 和 IG attribution 的边界，避免过度解释。

## 如果导师问：结果不好怎么办？

可以回答：

结果确实不是“特别好看”的那种，但现在更诚实也更能 defend。Pearson 0.716 说明模型有用；R2/MAE 一般说明绝对校准还不够。新增 calibration 分析说明错误不是随机的，而是极端值被压向中间。这个结论可以自然引出 future work，比如 calibration-aware loss、uncertainty、condition-aware modeling、hom40-only retraining 和 group perturbation。

## 下一步建议

如果继续推进，我建议优先做论文 polish，而不是继续盲目加实验：

1. 把 Results 顺序和段落逻辑再顺一遍。
2. 把 Failure-Mode Diagnostics 表和 Supplementary 表对应好。
3. 检查 Methods 是否过度暗示 hom40 train-only protocol。
4. 准备一版 5 分钟讲稿。

如果导师强烈要求更严格实验，再考虑 hom40 train-only retraining + multi-seed。
