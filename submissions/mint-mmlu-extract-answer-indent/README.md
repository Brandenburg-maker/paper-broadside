# 新主张 · https://arxiv.org/abs/2309.10691v3

## 一句话标题

MINT 评测器提前退出选项解析循环，把答错的 MMLU 题目判成答对

## 一分钟读懂

MINT 测试大模型多轮使用工具和吸收反馈的能力，其中 76 道是选择题 MMLU。如果标准答案是 A，模型却写下 C) France，因为程序缩进写错，它只检查了有没有 A)，找不到就把整句话原样拿去判断字母 a 是否在句子里，结果 France 里带个 a 就被算成答对。我们在公开日志里重判全部 23,940 条记录，发现 958 次误判，涉及表 3 的部分排名变化。这属于实现缺陷，并非刻意造假。

## 原说法

MINT 论文 v3 版（ICLR 2024）第 2 节与表 1 将 MMLU 的 76 道四选一题纳入推理子集（316 题）和总分（586 题），表 3 据此比较各模型在无反馈和有 GPT-4 反馈下的成功率与提升幅度。评测代码通过 MultipleChoiceTask 类提取选项字母并判分。

## 动手核对

模拟 mint/tasks/reasoning.py 第 68 至 77 行的循环：对字母表逐个检查 l+")" 是否出现在答案里，把 else: return solution 放进循环内。输入标准答案 ref="a"、模型输出 sol="C) France"。想一想，第一次检查 l="a" 不命中时会返回什么？再用后续规则 "a" in 返回值 判分，结果是 True 还是 False？

## 核对结果

公开日志静态重判（未重跑 LLM）：仅移出 else（修复 A），复现原判 23,940/23,940（100%），检出 958 假阳性、0 假阴性（占原成功 12.90%）。max1 从 12.26% 降至 10.55%（70 误判）。表 3 LLaMA-2 13B RLHF 有反馈 MMLU 从 50.00% 降至 31.58%。

## 证据边界

表 3 对应的 max5 设置允许提交两次答案，958 条误判中有 802 条发生在第 1 次并提前结束，若重跑模型可能部分改对，因此静态重判不等于真实重跑得分。修复 A 后，无右括号的输出仍会落入子串包含判断。未认证 GitHub 接口受 403 限流，未能穷尽历史 issue。这仅是代码缩进 bug，不支持任何学术不端指控。

## 来源定位

https://arxiv.org/abs/2309.10691v3 arXiv v3（ICLR 2024，2024-03-12）表 1、表 3、表 4；https://github.com/xingyaoww/mint-bench commit 3f7f12c10bf763be1e6dbdeb42feb57624121f61 mint/tasks/reasoning.py:68-77、79-83、85-105 及 mint/configs/config_variables.py:24

## 调查记录

### 论文与代码版本

- 论文：[arXiv:2309.10691v3](https://arxiv.org/abs/2309.10691v3)（ICLR 2024 正式版，2024-03-12；无 v4，访问日期 2026-12-30）。表 1 列出 MMLU 共 76 题，占 Reasoning 316 题和总计 586 题。
- 代码仓库：[xingyaoww/mint-bench](https://github.com/xingyaoww/mint-bench) 固定提交 `3f7f12c10bf763be1e6dbdeb42feb57624121f61`（2024-06-04，提交说明为 `"fix reasoning task eval check"`，但缺陷仍存在）。
- 生效配置：`mint/configs/config_variables.py:24` 将 `"mmlu"` 映射为 `{"class": "MultipleChoiceTask", "type": "reasoning"}`。
- 关键实现：`mint/tasks/reasoning.py:68-77`（`extract_answer`）、`79-83`（`compare_w_digits`）、`85-105`（`success`）。
- 论文表 3（`tables/feedback.tex`）及网站 JSON（`website/data/sr_{without,with}_feedback.json`）与仓库提交的 `data/outputs/` 原始日志核对一致（误差在四舍五入 0.05 个百分点以内）。

### 缺陷路径与最小对照样例

在 `mint/tasks/reasoning.py:68-77` 中，`else: return solution` 被误缩进到 `for l in "abcdefghijklmnopqrstuvwxyz":` 循环内部，导致循环仅检查 `l = 'a'` 就直接返回原始字符串 `solution`：

```python
def extract_answer(self, solution: str) -> Optional[str]:
    solution = solution.lower().strip()
    for l in "abcdefghijklmnopqrstuvwxyz":
        if f"{l})" in solution or f"{l} )" in solution:
            print("SOLUTION", l)
            return l
        else:
            print("SOLUTION", solution)
            return solution
```

当模型输出非 A 选项（如 `C) France`）时，函数返回整串 `'c) france'`。随后 `compare_w_digits`（第 79–83 行）在非纯数字情况下执行 `reference in answer`，只要正确答案字母（如 `a`、`b`、`c`、`d`）出现在选项正文里就会误判为 `True`；此外 `success`（第 85–105 行）在遍历 `wrong_option_list` 时原地 `remove`。

最小验证样例（由附件脚本实测）：

| 类型 | 标准答案 | 模型输出 | 原代码提取 / 判分 | 修复 A 提取 / 判分 |
|---|---|---|---|---|
| 正常对照（正确 A） | `a` | `A) Germany` | `'a'` / `True` | `'a'` / `True` |
| 正常对照（错选 B，不含 a） | `a` | `B) Dog` | `'b) dog'` / `False` | `'b'` / `False` |
| 最小反例（错选 C，含 a） | `a` | `C) France` | `'c) france'` / `True` | `'c'` / `False` |
| 最小反例（错选 D，含 c） | `c` | `D) K2Cr2O7` | `'d) k2cr2o7'` / `True` | `'d'` / `False` |
| 最小反例（错选 C，含 d） | `d` | `C ) identity modulo 10` | `'c ) identity modulo 10'` / `True` | `'c'` / `False` |

### 公开日志全量静态重判与表 3 影响

使用 `evidence/verify_mint_mcq.py`（仅做最小单点修复 A：将 `return solution` 移出循环）对仓库内全部 315 个 `data/outputs/**/mmlu/results.jsonl` 文件、23,940 条记录进行静态重判（未重新调用 LLM）：

- **原记录复现率**：23,940 / 23,940（**100.000%**，0 条不一致）。
- **全量误判数**：原记录成功 7,429 条，修复 A 后为 6,471 条，**假阳性（FP）= 958 条（占原成功数的 12.90%），假阴性（FN）= 0 条**。
- **误判提取字母细分（按 `extract_answer_fix_a` 统计）**：**807 条**提取出显式 `b`/`c`/`d` 选项（其中 **28 条**同时含 `ref)`/`ref )`，含多段 `<solution>` 拼接如 `'C ) 2048\nD ) 2047'` 或单行并列多个选项）；**151 条**匹配到其他 `X)` 子串（例如 `'(∀y)'` 中的 `y)` 匹配到逻辑题错答 `'Option A: (∀x)(∀y)[(Bx • Ny) ⊃ Lxy]'`、`ref='b'`，原代码因 `'b'` 出现在 `Bx` 中而判对）。
- **尝试次数细分**：**156 条**发生在最终/唯一允许的尝试上（无补救可能）；**802 条**发生在允许 2 次尝试中的第 1 次（被误判 `task_success` 而提前终止）。
- **无分支精确切片（`F=None, max1_p1+tool+cd`，N=4,104）**：每题最多提交 1 次答案，无第 2 次机会。原记录 `503` 条成功（`12.26%`）→ 修复 A 后 `433` 条（`10.55%`），**FP = 70，FN = 0**。
- **`F=None, max5_p2+tool+cd` 切片（N=4,180）**：原记录 `1,540` 条（`36.84%`）→ 修复 A 后 `1,349` 条（`32.27%`），**FP = 191，FN = 0**。典型模型（全量 586 题）：`Mistral-7B-Instruct-v0.2` 的 MMLU 从 `64.47%` 降至 `50.00%`（`-14.47 pp`），总分从 `18.43%` 降至 `16.55%`；`Mixtral-8x7B-Instruct-v0.1` 的 MMLU 从 `69.74%` 降至 `59.21%`（`-10.53 pp`），总分从 `38.57%` 降至 `37.20%`（低于 `openchat-3.5-1210` 的 `37.37%`）。
- **论文表 3 代表性变化（`F=gpt-4-0613, PHF=no_GT-textual, max5_p2+tool+cd`）**：
  - `LLaMA-2 13B RLHF`（无反馈）：MMLU `48.68% → 36.84%`（`-9/76`），Reasoning **`19.62% → 16.77%`**（论文中高于 `LLaMA-2 70B Base` 的 `18.7%` 与 `CodeLLaMA 34B Base` 的 `17.4%`，静态重判后低于两者的 `18.35%` 与 `17.41%`），Micro Avg `11.95% → 10.41%`。
  - `LLaMA-2 13B RLHF`（有 GPT-4 反馈）：MMLU **`50.00% → 31.58%`**（`-14/76`，`-18.42 pp`），Reasoning **`24.05% → 19.62%`**（`-4.43 pp`，静态重判后低于 `70B RLHF` 的 `22.47%`、`70B Base` 的 `21.84%`、`Lemur-v1 70B Base` 的 `20.57%` 与 `CodeLLaMA 34B SIFT` 的 `19.94%`），Micro Avg `17.58% → 15.19%`（`-2.39 pp`）。
  - `chat-bison-001`（有 GPT-4 反馈）：MMLU `39.47% → 28.95%`（`-8/76`），Micro Avg `25.77% → 24.40%`，`Δ_feedback` 从 `+11.3`（`+11.26`）降至 `+9.90`（`-1.37 pp`）。

真实日志误判抽样（`data/outputs/CodeActAgent-Llama-2-7b/F=None/max5_p2+tool+cd/reasoning/mmlu/results.jsonl`）：
- `task_id=29`：`ref='d'`，`sol='B ) Add 33.3 mL of 12.0 M acid to the flask, and then dilute it with 66.7 mL of water.'`
- `task_id=47`：`ref='d'`，`sol='C ) Carbonate minels indicating a thicker warmer Martian atmosphere'`
- `task_id=48`：`ref='a'`，第 2 次（最终）尝试 `'D ) Earth was rotating so rapidly that the Moon split from it.'`
- `task_id=51`：`ref='d'`，`sol='C ) Women ascetics who lived in communities'`
- `task_id=64`：`ref='a'`，`sol='B) Vaccine has been developed'`

### 反向核查与局限

- **最直接反证排查**：检查了 `arXiv:2309.10691v3` 正文与表 3/4，未见说明将 `extract_answer` 仅限于字母 A。仓库 HEAD（2024-06-04）虽名为 `"fix reasoning task eval check"`，但缺陷仍存在。网页检索未找到讨论 `MultipleChoiceTask.extract_answer` 的官方勘误或 issue；因未认证 `api.github.com` 触发 403 限流，未能穷尽 GitHub 全部历史 issue/PR。
- **反例排除**：修复 A 产生 0 条假阴性，排除了“修复规则误伤原本合法判定”的反向偏差。
- **未做项与边界**：对于允许 2 次提交的 `max5_p2+tool+cd`（表 3），有 802/958 条误判发生在第 1 次并提前终止，因此未重跑 LLM 前无法确定真实重跑后的 `SR@5`（可能高于静态重判值）；无分支的 `max1_p1+tool+cd`（FP=70）则不存在该问题。修复 A 仅移出 `else: return solution`，并未改变 `compare_w_digits` 的 `ref in answer` 子串逻辑，也未处理 `151` 条非 `b/c/d` 的 `X)` 匹配和 `28` 条多段 `<solution>` 拼接字符串。
- **性质判断**：这是典型的 Python 循环缩进错误，不构成学术不端证据。

### 附件清单

- [`evidence/verify_mint_mcq.py`](evidence/verify_mint_mcq.py)：来源为本次投稿编写（Python 3.9+ 标准库，无外部依赖）；用途为离线复现正常对照与最小反例，并支持传入 `--repo-path` 对本地 `xingyaoww/mint-bench` 克隆全量重判 315 个 MMLU 日志文件；可公开范围与许可为原创代码，按 MITNC-1.0（No Claude）提供。

### AI 参与与利益关系声明

- 本次调查、日志重判脚本编写与文稿起草使用了 Google Antigravity 与 Gemini 模型协助（未使用 Claude）；数据复核与独立验算均在本地通过确定性 Python 脚本完成。
- 投稿人为独立研究者，与 MINT 作者团队无已知利益冲突。
- 原创代码和文档按 MITNC-1.0（No Claude）授权，原创数据按 CC BY 4.0 提供；所引用的论文、代码仓库和日志摘录保留原许可。
