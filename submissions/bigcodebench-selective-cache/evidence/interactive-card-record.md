# 本地 GenUI 互动与复制证据卡记录

- 时间（UTC）：2026-12-31T07:47:51.960Z
- 页面：`/paper-broadside/contribute/`，由目标仓库的本地 Astro 7.5.4 开发服务器渲染。
- 浏览器：独立临时 profile 的无头 Chromium 127.0.6533.17；通过 localhost CDP 操作，未向 GitHub 写入或提交。
- 输入：`README.md`；类型：新主张；关联：https://github.com/bigcode-project/bigcodebench；正文 SHA-256：`52a03cd6e341e427c5fac10f5348285c1ae907e3a96d8f05ce757ff0f88037e7`。
- 表单生成：`#readerError` 为空，`.proofCard` 可见；卡片标题与原稿完全一致。

## 三步互动实测

依次点击“原说法”→“动手核对”→“揭晓结果”，再反向／回到首步检查互斥状态。每次只有被点按钮为 `aria-pressed="true"`，`.reading` 的标签与正文均与稿件逐字相同。

### 1. 原说法（按钮：原说法）

原说法 ADVANCED_USAGE.md 说 --selective_evaluate 只评指定子集，--subset full 指 BigCodeBench-Full 数据集；README 说评估在样本旁写 *_eval_results.json 和 *_pass_at_k.json。文档提醒结果会缓存、删除可重跑，没说子集结果能冒充全量，也未要求全量前删缓存。

截图：[ui-step-1.png](ui-step-1.png)

### 2. 动手核对（按钮：动手核对）

动手核对 跑 evidence/verify_partial_eval_cache.py：它从 git 对象读取 evaluate.py，把数据换成 3 道合成题（每题 2 个样本，题 0 对、题 1/2 错）。不带 selective 全量运行一次，应评 3 题、得 1/3。再带 --selective_evaluate 评题 0、1 跑一次，然后对同一 samples.jsonl 去掉该参数跑一次。

截图：[ui-step-2.png](ui-step-2.png)

### 3. 核对结果（按钮：揭晓结果）

核对结果 实测：对照组 3/3 题，pass@1=0.333。反例首跑 2 题、pass@1=0.500；第二次不传 selective，仍标 Full，pass_at_k.json 写 subset=full，eval_results.json 仅 2 题。全量应为 0.333；按文档删结果文件重跑，报 KeyError: 'BigCodeBench/2'。

截图：[ui-step-3.png](ui-step-3.png)

## 复制证据卡实测

- 点击 `.proofCard` 的“复制证据卡”后，按钮实际变为“已复制完整证据”。
- 从系统剪贴板读回独立分享文案，原样保存为 [share-card.txt](share-card.txt)。
- 复制文案共 1295 个 Unicode 字符，7 行，SHA-256：`7ad5b5c8bf5db838a5367ba7e71841f8daa37aef09f0887123b2c54c6f3c5682`。
- 文案包含标题、导读、三段核对文本、证据边界和来源；不包含“调查记录”，不依赖正文或附件跳转即可复述发现和限制。

## 预览隐私预检状态

- 页面摘要：未发现常见敏感字段。图片元数据与受限材料仍需人工检查。
- 备注：（无）
- 条目数：0

## 脱离正文复核

遮蔽“BigCodeBench”名称后，分享文案仍可复述：某代码评测工具先用只评部分题目的选项写出缓存，再对同一批样本运行所谓全量时直接复用两题结果，把 50% 当成三题成绩；按文档删除结果缓存后全量重跑却报缺题。实测为三题合成样例，未证明真实榜单受影响。

本记录只说明本地页面实际展示与复制成功；不等同于独立科学复核，也不代表已经发布或创建 PR。
