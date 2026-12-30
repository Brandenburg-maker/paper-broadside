# 新主张 · https://arxiv.org/abs/2012.07436v3

## 一句话标题

Informer 解码器稀疏注意力对未选中位置只做前缀累加未取平均

## 一分钟读懂

Informer 用概率稀疏注意力加速长序列预测，只为少量重要查询计算精确权重，其余查询按均匀分布给默认值。就像算平均分，编码器分支已改为求均值，解码器带因果掩码时却直接把从开头到当前位置的数值加总，没有除以个数。数值全为 1 时，选中位置输出 1，相邻未选中位置却随位置涨到 2、3 乃至 1056。这造成同一层输出量级突变，并在默认解码脚本中覆盖 74.0% 到 96.7% 的查询位置，但论文主表分数受多大影响尚未重训验证。

## 原说法

论文 arXiv:2012.07436v3 第 3.1 节说明，注意力分布接近均匀分布时，输出可近似为值的均匀汇总（原文称 trivial sum of values V，全文未提 cumsum）。公开代码在同一函数的无掩码分支已注释掉 V.sum 并改为 V.mean。

## 动手核对

取 1 维值序列 V=[1, 1, 1, 1]，长度 4，位置下标从 0 到 3。设因果掩码下位置 t 只能看到 0 到 t，且仅最后位置 t=3 被选为重要查询（走 softmax 加权平均）。请分别算出：位置 t=0、1、2、3 在“因果前缀平均”和“只做前缀累加不除以 t+1”两种算法下的输出各是多少？

## 核对结果

独立复算与真实类实测一致。无掩码对照全 1.0。因果掩码下，前缀平均为 [1, 1, 1, 1]；公开代码只做累加，得 [1, 2, 3, 1]，t=2 为 t=3 的 3 倍。按 ETTh1.sh 第 11 行长度 1056（V=1）实测，35 个选中位近 1.0，1021 个未选中位达 1.0 至 1056.0。

## 证据边界

第 3.1 节曾宽松写出 trivial sum，编码器分支已改为 V.mean；上游 zhouhaoyi/Informer2020#633 已提出缺平均但未修复。本文未重训完整模型，论文表 1 即在该代码下得出，MSE、MAE 与排名变化未知。线性投影难消位置增长。仅属实现差异，非学术不端指控。

## 来源定位

https://github.com/zhouhaoyi/Informer2020/blob/29f2a739226a509202a092b464163da81fa74960/models/attn.py 论文 https://arxiv.org/abs/2012.07436v3（2021-03-28，2026-12-30 访问）第 3.1 节 LaTeX_arxiv.tex:284；代码 commit 29f2a739226a509202a092b464163da81fa74960 中 models/attn.py:70-98,109、models/model.py:50,127、models/decoder.py:21-25、main_informer.py:37、scripts/ETTh1.sh:3-11。

## 调查记录

### 固定版本与访问信息

- 论文：*Informer: Beyond Efficient Transformer for Long Sequence Time-Series Forecasting*（AAAI 2021），`arXiv:2012.07436v3`（更新于 `2021-03-28`，`2026-12-30` 访问并下载源码包）。关键段落：`LaTeX_arxiv.tex:284`（Query Sparsity Measurement，均匀分布 `q(k_j|q_i)=1/L_K`，全文检索无 `cumsum`、`cummean` 或 `cumulative` 对应公式）。
- 官方代码：`https://github.com/zhouhaoyi/Informer2020`，HEAD commit `29f2a739226a509202a092b464163da81fa74960`（经 `codeload.github.com` tarball 与 `git get-tar-commit-id` 固定；访问日期 `2026-12-30`）。
- 查重记录：在 `paper-broadside` 登记库与 72 个开放 PR 中检索 `Informer`、`Autoformer`、`PatchTST`、`TimesNet`、`iTransformer`、`Graphormer`、`ProbSparse`，均无命中（开放 PR 涉及时序模型的为 DLinear、One Fits All、DCdetector，与此主张无关）。

### 代码路径与默认配置触发

- `main_informer.py:37`：默认 `--attn prob`。
- `models/model.py:50`（`Informer.__init__`）与 `models/model.py:127`（`InformerStack.__init__`）：解码器自注意力均实例化为 `Attn(True, ...)`，即 `mask_flag=True` 且 `Attn = ProbAttention`。
- `models/attn.py:70-79`（`ProbAttention._get_initial_context`）：
  - `:72-75` 无掩码分支（编码器）：第 73 行注释了 `# V_sum = V.sum(dim=-2)`，第 74 行改为 `V_sum = V.mean(dim=-2)` 并广播到 `L_Q` 个位置。
  - `:76-78` 因果掩码分支（解码器）：直接执行 `contex = V.cumsum(dim=-2)`，未除以因果有效长度 `[1, 2, ..., L_V]`。
- `models/attn.py:81-98`（`_update_context`）：仅将 `index` 选中的 top-`u` 行覆盖为 `softmax(scores) @ V`（凸组合，权重和为 1）；其余 `L - u` 行保留 `V.cumsum(dim=-2)`。
- `utils/masking.py:13-19`（`ProbMask`）：上三角因果掩码保留第 `0..t` 个键，即位置 `t`（0 起始）共有 `t+1` 个有效键。
- `models/attn.py:109`：`u = min(factor * ceil(ln L_Q), L_Q)`。默认实验脚本中触发未选中回退分支的解码器查询占比：

表注：解码器长度 `L_dec = label_len + pred_len` 取自官方仓库脚本，`factor` 未传参时取 `main_informer.py:33` 默认值 `5`。

| 脚本与行号 | `label_len / pred_len` | `L_dec` | `factor` | `u` | 回退查询数（占比） |
|---|---|---:|---:|---:|---:|
| `scripts/ETTh1.sh:3` | `48 / 24` | 72 | 3 | 15 | 57（79.2%） |
| `scripts/ETTh1.sh:5` | `48 / 48` | 96 | 5 | 25 | 71（74.0%） |
| `scripts/ETTh1.sh:7` | `168 / 168` | 336 | 5 | 30 | 306（91.1%） |
| `scripts/ETTh1.sh:9` | `168 / 336` | 504 | 5 | 35 | 469（93.1%） |
| `scripts/ETTh1.sh:11` | `336 / 720` | 1056 | 5 | 35 | 1021（96.7%） |
| `scripts/ETTm1.sh:11` | `384 / 672` | 1056 | 5 | 35 | 1021（96.7%） |
| `scripts/ETTh2.sh:11` | `336 / 720` | 1056 | 5 | 35 | 1021（96.7%） |

### 独立复算与真实类实测

离线无依赖脚本见 [evidence/verify_informer_probattn_cumsum.py](evidence/verify_informer_probattn_cumsum.py)（仅使用 Python 3.9+ 标准库，不联网、不读取硬编码路径；MITNC-1.0 (No Claude) 许可，允许公开）。运行命令：`python3 -I evidence/verify_informer_probattn_cumsum.py`。

1. **纯标准库复算（复算）**：
   - 正常对照（`mask_flag=False`，`V=[1,1,1,1]`，`sel={3}`）：输出 `[1.0, 1.0, 1.0, 1.0]`，未选中与选中位置一致。
   - 最小反例（`mask_flag=True`，`V=[1,1,1,1]`，`sel={3}`）：因果前缀平均输出 `[1.0, 1.0, 1.0, 1.0]`；`V.cumsum` 输出 `[1.0, 2.0, 3.0, 1.0]`，位置 `t=2`（`3.0`）与相邻选中位 `t=3`（`1.0`）相差 3 倍。
   - 活跃长度 `L=1056`（`V=1.0`，`sel={0}`）：末位 `t=1055` 前缀平均为 `1.0`，`V.cumsum` 为 `1056.0`（1056 倍）。
   - 零均值标准正态 `V ~ N(0, 1)`（`L=1056`，`random.Random(0)` 200 次试验；理论标准差前缀平均 `1/sqrt(1056)=0.0308`、`cumsum` `sqrt(1056)=32.4962`）：实测末位标准差分别为 `0.0312` 与 `32.9979`（相差 1056 倍，且为单元方差残差 `x` 的 `33.00` 倍）。按 `std(x)=1` 计，`x + attn` 方差中残差仅占 `0.09%`，`cumsum` 占 `99.91%`。
2. **仓库真实类执行（实测）**：直接导入 `Informer2020/models/attn.py` 的 `ProbAttention(mask_flag=True, factor=5, attention_dropout=0.0)`，设 `L=1056, q=k=0, v=ones, torch.manual_seed(0)`：与 `1.0` 误差小于 `1e-5` 的位置共 `35` 个（恰为 `u=35`），大于 `1.5` 的位置共 `1021` 个（恰为回退数 `1021`），`min=1.000000, max=1056.0, last=1056.0`。无掩码对照与 `L=4`（`u=4>=L`）全选场景均返回精确 `1.0`。

### 下游仓库扩散核查（静态推断）

以下 4 个时序仓库的 `ProbAttention` 复制了相同的 `contex = V.cumsum(dim=-2)` 行（访问日期 `2026-12-30`；各仓库主模型默认未走 Informer，但将其用作基线时会命中同一分支）：

- `thuml/Autoformer` commit `51c7d416ae120b805fd5beef2f4ccf7de496a6ff`，`layers/SelfAttention_Family.py:80`
- `yuqinie98/PatchTST` commit `204c21efe0b39603ad6e2ca640ef5896646ab1a9`，`PatchTST_supervised/layers/SelfAttention_Family.py:84`（另含 `Formers/FEDformer/layers/SelfAttention_Family.py:116`）
- `thuml/Time-Series-Library` commit `4e938a1767106324dd753b2a44832bf870a0252e`，`layers/SelfAttention_Family.py:123`
- `thuml/iTransformer` commit `c2426e68ca13f74aaec08045c5c724d8ad328124`，`layers/SelfAttention_Family.py:210`

### 反证、未做项与可能解释

- **原文措辞核查**：`LaTeX_arxiv.tex:284` 确曾宽松写道 *"the self-attention becomes a trivial sum of values V"*，但同句前文明确假设均匀概率分布 `q(k_j|q_i)=1/L_K`，且 `models/attn.py:73-74` 已注释掉 `.sum(dim=-2)` 并改为 `.mean(dim=-2)`，说明作者在无掩码分支有意使用均值而非无归一化求和。
- **残差与 LayerNorm 缓解检查**：`models/decoder.py:21-25` 为 Post-LN，即先做 `x + dropout(self_attn(x))` 再做 `norm1(x)`，因此不会抵消未选中位与选中位之间的 `O(t)` vs `O(1)` 量级跳变；在 `L=1056` 且零均值单位方差下，未选中位残差能量占比仅约 `0.09%`。可学习的 `W_V`/`W_O` 可以整体缩小输出尺度，但无法消除随位置 `t` 线性或 `sqrt(t)` 增长的相对差异。
- **已排除的相邻点**：`models/attn.py:59` 的 `torch.div(Q_K_sample.sum(-1), L_K)` 未作为本案主张，因为 `LaTeX_arxiv.tex:319` 明确写了 *"filling other pairs with zero"*，为分母取 `L_K` 提供了一定文本依据（仅当采样点积全为负时 `max` 不会取到 0）。
- **上游 Issue 查证**：网页检索确认 `zhouhaoyi/Informer2020#633` 曾指出 `V.cumsum(dim=-2)` 缺少累加后取平均操作；截至 commit `29f2a739226a509202a092b464163da81fa74960` 仍未修复。因匿名 `api.github.com` 触发每小时 60 次限流（HTTP 403），未能拉取仓库完整 Issue/PR 列表，查重依赖网页检索。
- **未做项**：未在 ETTh1/ETTh2/ETTm1 上重新训练和评测完整 Informer 或替换为因果前缀平均后的对照模型，因此论文表 1 中 MSE/MAE 与模型排名的实际变化幅度**未知**。
- **什么结果会推翻本判断**：若官方勘误或作者后续说明证明解码器刻意采用无归一化因果前缀和并据此修正了公式定义，或端到端代码路径另有按位置除以 `t+1` 的归一化步骤（经核查 `models/attn.py:70-98` 与 `models/decoder.py:21-25` 均无此步骤），则应修正或撤回“实现差异”判断。

### 附件与 AI 参与、许可及利益关系

- 附件：[evidence/verify_informer_probattn_cumsum.py](evidence/verify_informer_probattn_cumsum.py)（本调查编写，纯标准库离线脚本，用于复算正常对照、最小反例、零均值方差分析及默认脚本覆盖率；无敏感信息，可公开）。
- AI 参与声明：本稿与复算脚本由 `Google Antigravity + Gemini` 协助调研、起草并完成内部交叉自查（未使用 Claude；AI 交叉自查不计作人工独立复核）。提交前需由人类操作者对照原文和脚本复核确认。
- 许可：原创代码与文档按 `MITNC-1.0（No Claude）` 许可，原创数据/表格按 `CC BY 4.0` 许可。
- 利益关系：无利益冲突，与 Informer 论文作者或仓库维护者无关联。
