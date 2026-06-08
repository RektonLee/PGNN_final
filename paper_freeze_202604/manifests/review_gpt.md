我如果是 **Journal of Cheminformatics** 的 reviewer，会给你一个很直接的判断：

**现在这稿子更像“有潜力的 major revision”，不是“可以直接投然后碰碰运气”。**
而且最危险的不是结果不够漂亮，而是**方法学口径有一处会被抓得很重**。这个刊物本身就收 cheminformatics、software/database，以及 **method development for molecular modelling**，所以它会天然更看重：方法定义清不清楚、benchmark 公不公平、workflow 是否可复现、以及你到底比现有 pipeline 新在哪里。([Springer][1])

下面我按“毒舌 reviewer 模式”说。

## 1. 最大雷点：你现在对 homology split 的写法，容易被认为不够诚实

你正文里写的是：40% homology-aware split 是 primary OOD indicator，并且写成 “no test sequence exceeds 40% identity to any training enzyme” 这种很强的表述。 
但你自己的项目文档又明确写了：**当前主 checkpoint 是用 `kcat_full_1213.pt` 训练的，只是拿 `kcat_merged_hom40_test.pt` 去做外部测试**，不该暗示成 “strictly trained only on hom40 train split”。  

这在 reviewer 眼里不是小瑕疵，是**方法学可信度问题**。
说得再狠一点：**这一条如果不改，我会倾向直接拒稿，而不是让你小修。**

你现在有两条路：

第一条，最干净：
**重训 hom40-train / val / test 的正式模型，最好 3 seeds。** 这样你整篇文章一下就站稳了。

第二条，最现实：
**全文改口径**。不要再写成 strict homology training protocol，而是写成：

* evaluated on a 40% homology-aware held-out test set
* external homology-aware stress test
* paired shared-sample comparison is a separate benchmark setting

这会让 paper 弱一点，但会更安全。 

## 2. 这篇现在还“不够像 Journal of Cheminformatics”

你的稿子现在有点夹在中间：
既不是纯 biology discovery paper，也还没完全写成 **cheminformatics / molecular modeling methodology paper**。

JoC 喜欢的是：
“我提出了一个可复用、定义清晰、能和现有 workflow 比较的计算方法/管线，并且把输入、输出、基准、复现实验讲清楚。”([Springer][1])

你现在虽然有 pipeline，但叙事还是偏“大而泛”的 enzyme AI 文章。
reviewer 会问：

* 你的 **methodological unit** 到底是什么？是 PocketGNN 模型，还是 docking-to-pocket pipeline？
* 你主要贡献是 **representation**，还是 **workflow automation**？
* 你跟 CatPred/CataPro 比，究竟是在比 **predictor**，还是在比 **一种结构前处理策略**？

你必须选一个主轴。
我建议你把主轴改成：

> **An automated pocket-centric cheminformatics workflow for structure-aware enzyme kinetics prediction**

也就是：
**不是“我做了一个更强 AI”，而是“我定义并验证了一条 automated docking-derived pocket representation pipeline”。**

这样更像 JoC。

## 3. 你对 docking/pocket pipeline 的验证还不够，尤其对 JoC 来说

你现在最核心的结构信息来源是：

PDB / ESMFold → RDKit conformer → DiffDock blind docking → top-ranked pose 周围 5Å pocket → graph。 

这条链条本身很有意思，但你现在对它的验证，在 JoC reviewer 看来还是偏薄：

* redocking 只有 **5 个复合物**；
* 你已经自己承认 DiffDock confidence 不是 downstream error proxy；
* 现在还缺少对 **pose sensitivity / pocket extraction sensitivity** 的系统性分析。 

我会怎么挑刺：

> The proposed representation critically depends on a docking-derived top pose, yet the manuscript provides only a very limited validation of this preprocessing choice. It remains unclear how sensitive the downstream model is to pose ranking errors, pocket radius selection, and structure source quality.

能改的点很具体：

1. 加一个 **pocket extraction sensitivity**：
   比较 pocket radius = 4Å / 5Å / 6Å。

2. 加一个 **pose sensitivity**：
   top-1 pose vs top-5 pose 中不同 pose 构图，结果方差多大。

3. 加一个 **structure source split**：
   PDB-only 子集 vs predicted-structure 子集。

4. 加一个 **failure accounting**：
   docking 失败、构图失败、缺失结构，各自多少；最终从原始样本到可评估样本的 flowchart。

5. 最好加一个 **pose perturbation robustness**：
   对 pocket 中心做一点扰动，看看预测是否稳。

这组补充不一定都要大做，但至少做 2–3 个，你的 pipeline 才像“被认真审过的 cheminformatics method”。

## 4. baseline 现在“有优势”，但还不够“无法反驳”

你 shared-sample 上赢 CatPred/CataPro，这当然是有价值的；而且你自己也知道，这只能叫 **paired shared-sample comparison**，不能叫严格 OOD baseline。 

问题是 reviewer 会继续问：

> 你真正的主 setting 是 homology-aware OOD，那为什么主 baseline 不在同一个严格 setting 上比较？

这是个非常自然的问题。

你现在最好的处理方式不是硬扛，而是：

* 在主文里承认：**shared-sample comparison = fair overlap benchmark**；
* homology-aware setting = **stress test of transferability**；
* 两者功能不同，不混说。

然后尽量补一个更扎实的 baseline 包：

1. 至少给一个 **same-feature simpler baseline**
   比如 RF/XGBoost on aggregated pocket descriptors，或者 graph-free pocket descriptors。

2. 给一个 **ablation ladder**

   * sequence-only
   * structure-only
   * structure + sequence
   * no angle/dihedral
   * no docking confidence / no global embedding
     你文里已经有一部分，但还不够像“系统的 method ablation”。

3. 如果做得到，补一个 **hom40 上的可运行 baseline**
   哪怕不是 CatPred/CataPro 全量，也比完全没有强。

## 5. 你的真正 weakness 不是性能低，而是 calibration；但你还没有把它升格成主贡献

你的数据其实已经很清楚了：

* hom40 test: r = 0.716, R² = 0.387, MAE = 0.901；
* prediction range 明显比 true range 窄；
* lowest decile bias +1.95，highest decile bias -2.04。 

这不是“顺手补一个 limitation”就完了。
这是你现在最该主动打出去的一拳：

> **PocketGNN transfers rank/trend signal under family shift, but suffers from dynamic-range compression.**

因为这会让 reviewer 觉得你不是在逃避问题，而是在定义问题。

具体改法：

1. 把 calibration figure 从 supplementary 往主文提。
2. Results 顺序改成：
   主性能 → paired benchmark → calibration failure mode → docking robustness → EC heterogeneity → interpretability。
   你自己的项目文档其实已经给了这个顺序。
3. Discussion 里直接写：
   本方法适合 **trend-aware screening**，不适合当 precision kinetic oracle。

这会让文章成熟很多。

## 6. interpretability 这块，现在只能“降级”，不能硬讲

你已经有非常清楚的内部判断了：

* node features 混合 one-hot、count、continuous；
* zero-baseline IG 对类别变量没有清楚物理路径；
* raw gradient magnitude 受 feature scale 影响；
* 因此不能做强机制 claim。 

所以 reviewer 视角下，我会说：

> The interpretability section is not yet strong enough to support mechanistic claims and should either be reframed as qualitative/exploratory or replaced by perturbation-based analyses.

改法很明确：

1. 主文只保留 **ALDH2 qualitative case**。
2. 所有 feature percentage / feature dominance 之类表述删掉。
3. 真想补强，只做一种：
   **group masking / permutation**，按 node group / edge group 做。
4. 这部分如果来不及，宁可缩短，不要硬撑。 

## 7. reproducibility 还不够过关，尤其如果你想往 JoC 的“方法/软件”方向靠

你 supplementary 里现在还是：

* processed dataset: will be released upon publication
* GitHub: `[user]/PocketGNN` 这种 placeholder
* code availability 还不够像一个 ready-for-review package。

而 JoC 如果你按 software / workflow 的气质去投，对 reproducibility 很严格：
要求第三方可复现，所需 datasets/software/algorithms 要提供或可无门槛获取；software article 要有源码、开源许可证、和与现有软件的直接比较。([Springer][2])

所以你至少要做到：

1. 真 repo，不要 placeholder。
2. 冻结版本：GitHub + Zenodo DOI。
3. machine-readable results：CSV / JSON 都放出。
4. 训练、测试、分析脚本可一键跑通。
5. 给一个 `paper_freeze_202604` 这种 freeze package 的公开版。
6. 画一个 data provenance / exclusion flowchart。
7. 明确哪些数据能公开、哪些不能公开、为什么。
   JoC 也明确要求有 Availability of data and materials section。([Springer][2])

## 8. 你的 novelty 还没有被你自己写锋利

你现在文里还在讲一种比较泛的故事：
“local 3D geometry + global sequence semantics”。这方向没错，但 2025–2026 已经不够锋利了。

reviewer 会想：
“这不就是 another multimodal enzyme predictor 吗？”

你真正该讲的 novelty 不是“结构 + 序列”，而是这三个更具体的点：

1. **docking-derived active pocket representation**，而不是全蛋白结构。
2. **geometry-enhanced edge statistics**，而不是只有距离。
3. **automation under missing binding-site annotation**，适合大规模 predicted-structure pipeline。 

把 novelty 写细，reviewer 才不会觉得你在复述公知趋势。

---

## 我会给你的“可执行改稿清单”

按优先级来：

### A. 必改，不改就危险

1. 全文修正 homology split 口径，或者重训 hom40-only。
2. 把 shared-sample vs homology test 的功能边界写清楚。
3. 删除任何可能让人误解为强机制解释的 IG 表述。

### B. 很值得补

1. pocket radius / pose sensitivity 分析。
2. PDB vs predicted-structure 子集对比。
3. calibration figure 升到主文。
4. 增加 same-feature simpler baseline。
5. 补充 run-to-run variability，哪怕 3 seeds 也很值。

### C. 投稿前最好完成

1. 真正公开的 repo 和 freeze package。
2. 完整 code/data availability。
3. results manifest 和 figure provenance。
4. 引言和讨论重写成 cheminformatics method paper 的口吻。([Springer][2])

---

## 你导师发的几篇论文，有没有帮助？

**有，而且里面最有用的不是“结论”，而是“写法和审稿逻辑”。**

### 1) Horizyn-1：**很有帮助，但会把你的短板照得更明显**

这篇最值得学的地方有三个：

* 它把 **input standardization / representation choice / split strategy** 写得很细；
* 它有 **真正的 experimental validation**；
* 它做了 **scaling / fine-tuning / novelty distance** 这类 reviewer 很喜欢的外推分析。 

你不需要学它的任务设定，但要学它的“**证据链完整度**”。
它对你的帮助主要在：

* Introduction / Related work 的更新；
* Benchmark 写法；
* 讨论“novel chemistry / out-of-distribution reaction”时的语言。

但它也会让 reviewer 更容易问你：
“别人都有更现实的 validation，你这里只有 retrospective benchmark，为什么我要信你的 workflow？”
所以它是把双刃剑。

### 2) StructureDCA：**非常有帮助，尤其对你现在的结构叙事**

这篇核心逻辑是：
**不是盲目加复杂度，而是把结构信息以 physically meaningful 的方式加进去，结果更准、更省、更可解释。** 它强调 contact-restricted sparsity、性能提升和 interpretability/efficiency 的统一。

这对你最有帮助的点是：

* 你也在讲“结构信息不是越多越好，关键是 pocket-centric and physically grounded”；
* 你可以借它的逻辑去强化：
  **whole-structure may be noisy, pocket structure is a targeted structural prior**。
* 它还提醒你：**结构上下文要对**。这正好支持你去补 PDB vs predicted structure、pose sensitivity 这些分析。

### 3) racerTS：**这篇对你投 JoC 最有帮助**

老实说，这篇是你最该学写法的一篇。
它几乎就是标准 JoC 风格：

* 明确 workflow；
* 明确 input / output；
* 直接和现有工具比较；
* benchmark 不是只看一个总指标，而是分成 computational cost、exhaustiveness、validity、accuracy、usability。 

你完全可以学它的套路，把 PocketGNN workflow 拆成几项 reviewer 真关心的维度：

* predictive performance
* preprocessing robustness
* docking/pocket validity
* calibration
* reproducibility / usability

这会比你现在“结果堆一堆”更像 JoC。

### 4) Science 那篇 AI protein engineering review：**适合写引言和讨论，不适合救方法学漏洞**

它很适合给你提供一个更高层的叙事：
enzyme engineering 是 hardest problem，评价 generative / predictive models 本来就难，in silico benchmark 往往不够，真正困难在于 generalization、evaluation、and conditioning on desired properties。

它对你最有用的是：

* Introduction 开头的大背景；
* Discussion 里解释为什么 enzyme kinetics 比 binder design 更难；
* 帮你把“诚实 reporting limitations”写得更高级。

但它不能帮你补最关键的 methodological gap。那部分还得你自己补。

---

## 最后一句最狠的话

**你这篇现在最像“有思路、有一些好结果、但方法学叙述还没彻底对齐”的稿子。**
投 Journal of Cheminformatics 不是没希望，但前提是你必须让 reviewer 看到：

* 你知道这是一篇 **cheminformatics / molecular modeling method**；
* 你没有在偷换 evaluation claim；
* 你对 pipeline 的每个脆弱环节都做了足够诚实的审查。

否则 reviewer 会觉得：
**“作者很会讲故事，但 workflow 还没审到可以放心发表的程度。”**

微信那篇链接我这边没成功抓到正文；把标题或者截图贴出来，我再把它放进你这套投稿策略里。

[1]: https://link.springer.com/journal/13321/aims-and-scope "Aims and scope | Journal of Cheminformatics | Springer Nature Link"
[2]: https://link.springer.com/journal/13321/submission-guidelines/software "Software | Journal of Cheminformatics | Springer Nature Link"
