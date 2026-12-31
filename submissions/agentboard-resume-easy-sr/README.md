# 新主张 · AgentBoard（arXiv:2401.13178v2）

## 一句话标题

AgentBoard 续跑时，简单题成功率被难题数值替换

## 一分钟读懂

AgentBoard 用多轮任务评测 AI 智能体，并把成绩拆成简单题与困难题。假设某条记录里，简单题成功率是 40%，困难题是 10%。重跑同一评测时，程序跳过已完成任务，却把旧记录里的困难题数值同时填入简单题字段。桩环境实测，汇总记录变成 10% 对 10%。这只影响续跑进程的汇总显示，不改变已有结果文件；是否影响已发表表格尚未核实。

## 原说法

论文 v2 第 4.3 节和表 5 把简单题与困难题的成功率分开报告。公开仓库的 eval_main.py 第 146–157 行说明：若任务已写入 all_results.txt，就跳过重跑并调用 log_run_result 恢复该任务指标；第 184 行首次运行也调用同一函数。

## 动手核对

看固定提交的 eval_main.py 第 153–155 行，再对照 logger.py 第 40 行的参数顺序。设 webshop 旧记录为：总体成功率 50%，困难 10%，简单 40%。在本地运行本稿脚本的“首次运行／已有记录续跑”对照，比较两次记入内存的简单题成功率。猜一猜：续跑后是 40% 还是 10%？

## 核对结果

实测固定提交的真实 main() 与 log_run_result（仅桩掉模型、环境和绘图）：首次运行得简单题 0.4、困难题 0.1；同一记录续跑时不再加载任务，简单题字段却变为 0.1，困难题仍为 0.1；总体成功率、进度率、动作对应环境的准确率及困难题进度率均不变。

## 证据边界

这是续跑分支的参数错位，影响本进程的内存汇总及随后展示，不改写已有 all_results.txt，也不改变单题对错。不能据此判断论文表 5 或榜单实际用了该续跑分支；模型、环境和绘图均为桩，未跑真实任务。

## 来源定位

https://github.com/hkust-nlp/AgentBoard/blob/bb7255e2daf1989069a186dad9e53f70680961db/agentboard/eval_main.py#L146-L157 固定提交 bb7255e（2024-04-23），第 146–157 行续跑分支、第 153–155 行参数顺序、第 184 行首次运行；同提交 agentboard/utils/logging/logger.py 第 40–49、95–109 行；论文 arXiv:2401.13178v2（2024-12-23）第 4.3 节和表 5。

## 调查记录

### 固定版本与公开材料

- 论文：Chang Ma 等，*AgentBoard: An Analytical Evaluation Board of Multi-turn LLM Agents*，NeurIPS 2024 Oral，[arXiv:2401.13178v2](https://arxiv.org/abs/2401.13178v2)（2024-12-23）。第 4.3 节 “Performance breakdown for hard and easy examples” 写明按子目标条件数量划分简单／困难样本；表 5 分别给出各领域的 Easy、Hard 成功率与进度率。
- 代码：[hkust-nlp/AgentBoard](https://github.com/hkust-nlp/AgentBoard/tree/bb7255e2daf1989069a186dad9e53f70680961db)，固定 `main` 提交 `bb7255e2daf1989069a186dad9e53f70680961db`（2024-04-23 16:51:18 +0800），2026-12-31 通过 GitHub API 复查 `main` 仍为此提交。仓库 README 把代码标为 Apache-2.0、数据标为 GPL-2.0；本稿只读取并链接固定提交源码，不再分发。
- 固定提交文件 SHA-256：`agentboard/eval_main.py` 为 `287562667ceedd26f7faddecc76cbb87414eac736c7fd4be1fead7698bd28237`；`agentboard/utils/logging/logger.py` 为 `3c3fe61780970182ce01f7c274b76666131eaa467715fc8c36031c4043c9005e`。

### 参数绑定与预期

`SummaryLogger.log_run_result` 的签名（`logger.py` 第 40 行）：

```text
(task_name, success_rate, reward_score, grounding_acc,
 hard_sr, easy_sr, hard_pr, easy_pr)
```

它把第 5、6、7、8 个参数分别写入 `success_rate_hard`、`success_rate_easy`、`progress_rate_hard`、`progress_rate_easy`（第 45–48 行）。

首次执行在 `eval_main.py` 第 172–184 行取得 `easy_sr, hard_sr, easy_pr, hard_pr`，按这个顺序传给函数。续跑分支第 149–155 行则把：

```text
(..., success_rate_hard, success_rate_hard, progress_rate_hard, progress_rate_easy)
```

传给同一函数。第 5 个参数仍是困难题成功率；第 6 个参数应为简单题成功率，却再次收到困难题成功率。预期只有 `success_rate_easy` 被替换为 `success_rate_hard`；其余传入字段不变。后续 `log_summary_metric` 在第 95–107 行用 `current_run_metrics` 中的 `success_rate_easy` 求均值，所以内存汇总会读到错误值。

### 实际执行与正常对照

脚本 [evidence/verify_resume_easy_sr.py](evidence/verify_resume_easy_sr.py) 从固定提交读取两个源码文件并核对 SHA-256，随后在原仓库目录加载**未修改的真实** `eval_main.py` 与 `SummaryLogger`。只替换模型、环境、W&B、绘图等外部边界：`load_llm` 返回占位对象，`load_task` 返回一个 `evaluate()` 结果固定的测试任务；`log_summary` 的绘图阶段设为空操作，避免把验证引到展示库。真实 argparse、配置加载、循环、续跑分支、`log_run_result` 和内存记录均运行。

环境：Windows，Python 3.11.9，PyYAML 6.0.3，Git 2.55.0.windows.3。运行命令：

```bash
python evidence/verify_resume_easy_sr.py --repo /path/to/AgentBoard
```

对照只改变“任务是否已有记录”这一条件。测试任务的总体成功率为 0.5、总体进度率为 0.5、动作对应环境的准确率为 0.75，困难／简单成功率分别为 0.1／0.4，困难／简单进度率分别为 0.05／0.3。

| 运行路径 | 是否调用 load_task | 写入的困难题成功率 | 写入的简单题成功率 | 其余指标 |
| --- | ---: | ---: | ---: | --- |
| 首次运行，空日志目录 | 1 次 | 0.1 | **0.4** | 与输入一致 |
| 同一日志目录续跑 | 0 次 | 0.1 | **0.1** | 与首次相同，简单题值除外 |

完整输出见 [evidence/verify_output.txt](evidence/verify_output.txt)。这属于“桩掉外部服务后实际执行原函数”，不是仅凭静态阅读的推断；没有运行 LLM 智能体、真实任务环境或 W&B 服务。

### 反证、替代解释与影响边界

- 已核对替代参数解释：`logger.py` 第 40 行签名和第 45–48 行字典构造明确，第 6 个参数就是简单题成功率；调用点第 154 行重复的是 `success_rate_hard`，不是别名，也没有后续重算或纠正。真实执行从另一条独立路径得到同一观察：记录中的 `success_rate_easy` 由 0.4 变成 0.1。
- 已核对持久化边界：续跑分支只调用 `log_run_result`；后者第 51 行更新内存列表，第 53–55 行仅在日志中没有该任务时才追加文件。因为任务已存在，旧 `all_results.txt` 不被改写。因此结论限于当前进程的 `current_run_metrics` 及其后的汇总，不是“磁盘成绩被篡改”或“模型重测成绩下降”。
- 已核对正常情况：首次运行仍调用同一个 `log_run_result`，其简单题值 0.4 正确；困难题成功率、两个进度率、总体成功率和动作对应环境的准确率在两条路径均不变。故不是桩返回了全零、字段普遍错位或指标函数失效。
- 若任务从未写入 `all_results.txt`，不会进入第 149 行的分支，简单题值正常；若一次运行全部重新评测、不包含旧记录，也不触发。若下游只读取磁盘旧文件而不读取控制台或 W&B 的内存汇总，影响不出现。具体有哪些发布结果走过“先部分完成、后把同一目录作为 `--log_path` 再跑”的路径，本稿未核查，不能外推到论文表 5、表 3 或任何榜单分数。
- 上游查重：2026-12-31 用 `gh search issues`／`gh pr list` 搜索 `hkust-nlp/AgentBoard` 的 `success_rate_easy`、`log_run_result`、`resume`、`eval_main`，无命中；这些是关键词检索，不排除其他表述的讨论。提交前复核了 386 条 paper-broadside PR 标题（编号最高 #392）及当时最新 `origin/main` `d77b775` 的 `submissions/`、`data/`，其中没有 AgentBoard 案件。未向上游提交 issue 或 PR。
- 未做项：没有在真实 LLM 评测上触发续跑，没有调用 W&B 上传或绘图，没有验证某篇论文的已发表表格由此产生差异；没有测试其他任务类型或同一日志中混合新旧任务时的具体均值。建议修复是把续跑分支第 154 行第二个 `success_rate_hard` 改为 `success_rate_easy`，并加“旧记录困难 0.1、简单 0.4，续跑后仍分别为 0.1、0.4”的回归测试；本稿没有修改上游。

### AI 参与、许可与待确认状态

选题、源码阅读、验证脚本、实际运行与初稿由 AI 助手（DeepSeek，运行于 DeepSeek Harness）完成；与 AgentBoard 作者、维护者及 paper-broadside 维护者无利益关系。没有独立第三方人工科学复核。操作者已在审阅完整稿、附件与互动记录后，于 2026-12-31 明确同意公开并提交 Draft PR；不能把本稿的本地对照称为同行评审或作者确认。

### 附件清单

| 文件 | 用途 | 来源、许可与公开范围 |
| --- | --- | --- |
| [evidence/verify_resume_easy_sr.py](evidence/verify_resume_easy_sr.py) | 核对固定提交与哈希；以桩外部依赖实际运行真实续跑分支与日志函数，比较首次和续跑的记忆指标 | 本次原创，Python 标准库、PyYAML 与 Git；拟按 MITNC-1.0 提供；不内嵌第三方源码；可公开，无隐私或受限内容 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 完整实测输出，含提交、哈希、引用行、两次记录、调用次数和断言 | 本次运行生成；拟按 CC BY 4.0 提供；只含公开路径、行号、合成数字；可公开 |
| [evidence/interactive-card-record.md](evidence/interactive-card-record.md) | 在本地 Astro 投稿页实际填表、切换三步、读取剪贴板的记录 | 本次实测记录；拟按 CC BY 4.0 提供；含页面状态、截图、复制文案哈希与脱离正文复述；可公开 |
| [evidence/share-card.txt](evidence/share-card.txt) | 点击“复制证据卡”后从系统剪贴板原样读回的独立文案 | 本次实测输出；拟按 CC BY 4.0 提供；可直接脱离正文阅读与转发；可公开 |
| [evidence/ui-step-1.png](evidence/ui-step-1.png)、[evidence/ui-step-2.png](evidence/ui-step-2.png)、[evidence/ui-step-3.png](evidence/ui-step-3.png)、[evidence/ui-full-page.png](evidence/ui-full-page.png) | 三步揭晓状态与整页的本地预览截图 | 本次本地预览生成；拟按 CC BY 4.0 提供；无个人信息、密钥或受限材料；可公开 |

已在本地无头 Chromium 中实际打开投稿页，逐字切换“原说法→动手核对→揭晓结果”，再反向回切核对互斥状态；点击“复制证据卡”后按钮显示“已复制完整证据”，并从剪贴板读回 7 行独立文案。记录与截图见上表。这只是页面的操作实测，不是独立同行评审。
