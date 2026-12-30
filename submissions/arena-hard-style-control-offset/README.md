# 新主张 · https://arxiv.org/abs/2406.11939v2

## 一句话标题

Arena-Hard 风格控制对单向基线样本减均值，导致相对基线胜率整体偏移

## 一分钟读懂

Arena-Hard 用固定基线模型给各模型打分，再做风格控制，想回答“大家风格一样时谁更强”。比如甲和基线完全一样，真实胜率应是 50%。但代码把每项风格差减去全部样本均值再除以标准差，且固定基线为 -1、候选为 +1。只要模型池整体比基线更长或更短，零点就不再是“风格相同”，而是“池平均风格差”。两两排名不变，但相对基线的胜率会整体平移；克隆基线在内置数据里变成 44.08%。

## 原说法

arXiv:2406.11939v2 附录 A.2 称风格控制回答“若所有人拥有相同风格，偏好会是什么”，并用 Bradley-Terry 逻辑回归拟合 sigmoid(Xᵀβ + Zᵀγ)，把风格特征写为 normalize((f_A − f_B)/(f_A + f_B))，未定义减均值，也未说明单向基线设置下会产生整体偏移。

## 动手核对

假设裁判只看长度差 d（每场候选=+1、基线=-1），真实对数几率为 β + 3d。模型池含基线克隆（β=0, d=0）和更长模型，使池均值 μ=0.28。代码先做 z=(d−μ)/σ 再取 sigmoid(β̂)，等价于令 z=0。请问克隆胜率是在 d=0 还是 d=0.28 处计算？先心算 sigmoid(3×0.28) 再揭晓。

## 核对结果

零依赖复算与官方函数实测一致：减均值等价在 d=μ 处评估，克隆胜率由 50.00% 变为 sigmoid(0.84)=69.85%（+19.85 pp）；平衡池 μ=0 时均为 50.00%。内置 v2.0 gemini-2.5 组平移 -0.237969，deepseek-r1 从 56.02% 变 50.10%，基线克隆得 44.08%。

## 证据边界

该偏移不改变任意两个非基线模型的差值或排序（误差 ±1.11e-16），也不推翻与 Chatbot Arena 98.6% 的相关性。未下载 Hugging Face 完整 28 模型 v2.0 及 v0.1 数据，正式榜单偏移量未知。最可能原因是复用了双向对战的 z-score 标准化，并非造假；基线行 50.0% 只是构造结果。

## 来源定位

https://arxiv.org/abs/2406.11939v2 （2024-10-14，Appendix A.2，iclr2025_conference.tex:485-525）；https://github.com/lmarena/arena-hard-auto （commit 48e797c1eea94d4307f4fe2af00cc2e21cbfd10f，show_result.py:149-174、201-212；utils/math_utils.py:66-80、246-280；README.md:53）

## 调查记录

### 论文与代码版本

- 论文：*From Crowdsourced Data to High-Quality Benchmarks: Arena-Hard and BenchBuilder Pipeline*，`arXiv:2406.11939v2`（2024-10-14 提交；v1 为 2024-06-17；访问日期 2026-12-30，截至该日无 v3）。核心位置为 Appendix A.2 `Style Control in Model Evaluation`（`iclr2025_conference.tex:485-525`）。
- 仓库：`https://github.com/lmarena/arena-hard-auto`，固定提交 `48e797c1eea94d4307f4fe2af00cc2e21cbfd10f`（2026-11-20），访问日期 2026-12-30。
- 生效配置：`README.md` 指定 `Arena-Hard-v2.0-Preview` 的官方配置为 `Hard Prompt, Style Control`，运行命令 `python show_result.py --judge-names gpt-4.1 --control-features markdown length`（或 `gemini-2.5`），基线模型为 `o3-mini-2025-01-31`（`README.md:53`）。

### 核心推导与代码路径

在 `arena-hard-auto` 的实际代码路径中：

1. `show_result.py:149-168` 计算候选模型相对于固定基线的风格差向量 `final_feature_tensor`：长度项为 `(len_m - len_b) / (len_m + len_b)`，三项 markdown 密度项为 `(md_m - md_b) / (md_m + md_b + 1)`。
2. `show_result.py:170-174` 对该矩阵做逐列 z-score 标准化：`normalized_feature_tensor = (final_feature_tensor - torch.mean(final_feature_tensor, axis=0)) / torch.std(final_feature_tensor, axis=0)`。
3. `utils/math_utils.py:246-262` 的 `one_hot_encode` 在每一条样本中固定把候选模型设为 `+1`、把基线模型设为 `-1`。
4. `utils/math_utils.py:66-80` 的 `bt_loss` 使用无正则化的 `F.binary_cross_entropy_with_logits(..., reduction='sum')`。
5. `show_result.py:201-212` 与 `utils/math_utils.py:265-280` 的 `to_winrate_probabilities` 计算 `exp(beta_m) / (exp(beta_m) + exp(beta_b)) = sigmoid(beta_m - beta_b)`。

设未减均值拟合得到的参数为 $(\hat\beta^{\mathrm{eq}}, \hat\gamma^{\mathrm{eq}})$，减均值后拟合得到的参数为 $(\hat\beta^{\mathrm{mc}}, \hat\gamma^{\mathrm{mc}})$。因为模型无正则化且每一行满足 $X_i = e_{m_i} - e_b$，线性预测子完全等价：

$$(\hat\beta^{\mathrm{mc}}_m - \hat\beta^{\mathrm{mc}}_b) + \hat\gamma^{\mathrm{mc}\top}\frac{Z_i - \mu}{\sigma} = (\hat\beta^{\mathrm{eq}}_m - \hat\beta^{\mathrm{eq}}_b) + \hat\gamma^{\mathrm{eq}\top} Z_i$$

因此 $\hat\gamma^{\mathrm{mc}} = \hat\gamma^{\mathrm{eq}} \odot \sigma$，并且对每一个非基线模型 $m \neq b$ 都有精确的闭式偏移：

$$\hat\beta^{\mathrm{mc}}_m - \hat\beta^{\mathrm{mc}}_b = (\hat\beta^{\mathrm{eq}}_m - \hat\beta^{\mathrm{eq}}_b) + \hat\gamma^{\mathrm{mc}\top}(\mu / \sigma)$$

只除以标准差 $\sigma$ 不改变零点（`equal-style` 与原始 `Z` 拟合结果一致）；**真正造成偏移的只有减去均值 $\mu$ 这一步**。它使 $\sigma(\hat\beta^{\mathrm{mc}}_m - \hat\beta^{\mathrm{mc}}_b)$ 隐含地在 $Z = \mu$（池平均相对基线风格差）而非 $Z = 0$（与基线风格相同）处评估胜率。

### 正常对照与最小反例

附件 `evidence/verify_arena_hard_style_control.py` 为零依赖 Python 3.9+ 离线复算脚本（牛顿法求精确 MLE），结果如下：

- **合成正常对照**（池平衡，$\mu=0$，$\sigma=0.368782$，$\gamma_{\mathrm{raw}}=3.0$）：`clone`（$\beta=0, d=0$）等风格 `50.00%`、减均值 `50.00%`（差 `+0.00 pp`）；`short_strong` `54.98%` vs `54.98%`；`long_weak` `45.02%` vs `45.02%`。
- **合成最小反例 A**（加入更长模型使 $\mu=+0.28$）：`clone` 从 `50.00%` 变为 **`69.85%`**（`+19.85 pp`，`dlogit=+0.840000`）；`short_strong` `54.98% → 73.89%`；`long_weak` `45.02% → 65.48%`；非基线两两 logit 差变化 `+2.50e-16`。
- **合成最小反例 B**（替换为更短模型使 $\mu=-0.28$）：`clone` 从 `50.00%` 变为 **`30.15%`**（`-19.85 pp`，`dlogit=-0.840000`）；两两 logit 差变化 `+2.50e-16`。
- **仅缩放检验**（`Z / sigma` vs 未缩放 `Z`）：合成样例与内置数据中 `max |beta_scale_only - beta_raw| <= 1e-14`。

**仓库内置真实数据实测与复算**（`arena-hard-auto/data/arena-hard-v2.0/`，`hard_prompt`，基线 `o3-mini-2025-01-31`）：

| 裁判 | 样本量 | 均值 $\mu$ `[len, hdr, list, bold]` | $\gamma_{\mathrm{mc}}$ | 总偏移 $\sum \gamma_{\mathrm{mc}}\mu/\sigma$ | 模型 | 等风格 ($Z=0$) | 减均值 ($Z=\mu$) | 差值 |
|---|---:|---|---|---:|---|---:|---:|---:|
| `gemini-2.5` | 3642 | `[-0.10471, +0.00188, +0.01210, +0.01249]` | `[+0.60928, +0.11296, +0.00845, -0.06015]` | `-0.237969` | `deepseek-r1` | `56.02%` | `50.10%` | `-5.92 pp` |
| `gemini-2.5` | 3642 | 同上 | 同上 | `-0.237969` | `Qwen/QwQ-32B` | `41.01%` | `35.40%` | `-5.61 pp` |
| `gpt-4.1` | 3084 | `[-0.11507, +0.00184, +0.01207, +0.01226]` | `[+0.97605, +0.08983, +0.02927, +0.14908]` | `-0.181852` | `deepseek-r1` | `41.74%` | `37.39%` | `-4.34 pp` |
| `gpt-4.1` | 3084 | 同上 | 同上 | `-0.181852` | `Qwen/QwQ-32B` | `29.86%` | `26.19%` | `-3.66 pp` |

- `gemini-2.5` 组两两 logit 差变化 `+1.11e-16`；`gpt-4.1` 组 `-1.11e-16`。
- `gemini-2.5` 组逐特征偏移分解：`len -0.234794`、`hdr +0.048273`、`list +0.009317`、`bold -0.060765`。
- `gpt-4.1` 组逐特征偏移分解：`len -0.397668`、`hdr +0.037849`、`list +0.031405`、`bold +0.146561`（注意 `μ_bold = +0.01226`）。
- 直接调用仓库官方 PyTorch 函数（`load_judgments` + `fit_pairwise_model` + `to_winrate_probabilities`，`torch 2.5.1, pandas 2.2.3`）实测结果一致（浮点/LBFGS 收敛差 `<= 0.04 pp`）：`gemini-2.5` 下 `deepseek-r1` 原始胜率 `48.12%`、等风格 `55.98%`、官方减均值 `50.10%`（`-5.88 pp`）；`QwQ-32B` 原始 `38.16%`、等风格 `41.02%`、官方减均值 `35.42%`（`-5.61 pp`）。`gpt-4.1` 下 `deepseek-r1` 原始 `36.67%`、等风格 `41.74%`、官方减均值 `37.40%`（`-4.34 pp`）；`QwQ-32B` 原始 `31.36%`、等风格 `29.89%`、官方减均值 `26.21%`（`-3.68 pp`）。
- 在内置 `gemini-2.5` 数据中追加一个与 `o3-mini-2025-01-31` 完全一致的 `baseline_clone`（$Z=0, y=0.5$）后，等风格拟合得 `50.0000%`，减均值拟合得 **`44.0819%`**（`-5.92 pp`，`dlogit = -0.237839`，与闭式公式 `-0.237839` 完全一致）。说明 `README.md:53` 中基线行 `o3-mini-2025-01-31` 显示 `50.0%` 只是 $\sigma(\beta_b - \beta_b) = 0.5$ 的构造结果，而非等风格零点未被偏移。
- 若对比单模型（`solo`）与双模型池拟合，`deepseek-r1` 在 `gemini-2.5` 下从 `54.10%`（等风格）/ `48.16%`（减均值）变为双模型池的 `56.02%` / `50.10%`：其中等风格值的变化来自 $\hat\gamma$ 在更大样本上的重新估计，属于正常现象；减均值带来的纯粹偏移定理是在固定 $\hat\gamma$ 下的 $\sum \gamma_{\mathrm{mc}}\mu/\sigma$。

### 反向核查与替代解释

- **查重与勘误检查**：检查了 `paper-broadside` 现有登记库与开放 PR（PR#137–166），无重复案件。检查了 `arXiv:2406.11939` 全部版本（仅 v1 2024-06-17 与 v2 2024-10-14，无 v3）、LMSYS 风格控制博客（`https://lmsys.org/blog/2024-08-28-style-control/`）与 `arena-hard-auto/README.md`，均未将 `normalize` 定义为减均值，也未提示单向基线模型下减均值会平移基线相对胜率。
- **最强替代解释 1（“所有人都取池平均风格”）**：若将“if everyone has the same style”理解为“所有候选模型都取池平均风格 $\mu$”，仍与榜单把基线固定在 `50.0%` 矛盾——实际数学含义是把每个候选模型（包括基线克隆）按相对于基线的平均风格差 $\mu$ 计分，导致 `baseline_clone` 得分偏离 `50%`。
- **最强替代解释 2（复用 Chatbot Arena 标准化代码）**：在 Chatbot Arena 的多对多对称对战中，每个模型既作为 A 也作为 B 出现，全局均值 $\mu \approx 0$ 且不存在固定在 `-1` 的唯一基线，因此 z-score 标准化几乎无害。直接复用到 `arena-hard-auto` 的单向 `(候选=+1, 基线=-1)` 回归中才会产生系统性基线偏移。这更像是方法迁移时的疏漏，而非主观造假。
- **哪些结果会推翻本质疑**：若仓库或论文修订明确放弃“基线 = 50% 等风格参考点”，改为声明“所有候选模型相对基线均按模型池平均风格差 $\mu$ 计分”，或改为在预测阶段固定 `Z = 0`（取消减均值）并重新生成榜单。
- **旁路观察（未合并入本条主张）**：审计中另注意到 `show_result.py:192-197` 对单独传入 `-f length` / `-f markdown` 存在切片错误（`[:, :1]` / `[:, 1:]`），以及 `show_result.py:115-116, 216-217` 使用 `quantile(0.05/0.95)`（90% CI，而 `leaderboard/arena_hard_leaderboard_20240731.csv` 仍保留 `q025/q975`）。为保持一次只判断一条主张，上述问题不纳入本稿核心断言。

### 结论边界与未做项

- **不改变的结论**：任意两个非基线模型之间的对数几率差与排序严格不变（数值误差 `±1.11e-16`）；本发现也不否定论文关于 Arena-Hard 与 Chatbot Arena 相关性（如 98.6%）或模型分离能力的结论。
- **未做项**：未下载 Hugging Face 上的完整 28 模型 `arena-hard-v2.0` 数据集，也未下载 `v0.1` 的完整 markdown 元数据与裁判日志，因此官方 `README.md`（如 `deepseek-r1=58.0%`、`QwQ-32B=43.5%`）和论文 Table 5 正式榜单上的精确偏移量**未知**。
- **历史表参考（仅作旁证，未分离混杂）**：`misc/past_leaderboards.md` 中 `v0.1` 的 72 个候选模型平均长度 576.8 tokens（基线 `gpt-4-0314` 为 423，77.8% 更长，近似平均相对长度差 `+0.1226`），若干长度接近基线的模型（415–432 tokens）在风格控制后上升 +6.3 到 +7.8 pp，方向与正偏移一致，但因缺少原始 markdown 密度数据，无法将其与 markdown 因素分离。

### 附件清单

- [`evidence/verify_arena_hard_style_control.py`](evidence/verify_arena_hard_style_control.py)：来源为投稿人原创（基于公开数学公式与 `lmarena/arena-hard-auto` `show_result.py` / `utils/math_utils.py` 逻辑独立重写）；用途为离线零依赖复算合成对照、最小反例、仅缩放检验，并支持通过 `--repo-path` 复算仓库内置 `data/arena-hard-v2.0/` 数据与基线克隆检验；可公开，按 MITNC-1.0（No Claude）授权。无其他第三方数据文件附带。

### AI 参与与利益关系声明

- **AI 参与**：本调查与文稿起草在 Google Antigravity 环境下使用 Gemini 模型协助完成公式复推、代码路径定位、复算脚本编写与文字整理，并经过另一 AI 会话交叉自查（不计作人工独立复核）；**未使用 Claude**。所有结论仍需人类维护者与读者按固定来源复核。
- **利益关系**：独立投稿人，与 Arena-Hard / LMArena 作者团队无利益冲突。
- **许可**：原创代码和文档按 MITNC-1.0（No Claude）提供，原创数据按 CC BY 4.0 提供，第三方论文与仓库材料保留其原始许可。
