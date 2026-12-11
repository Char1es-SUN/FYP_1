# 项目交接说明（CLAUDE.md）

> 本文件供新会话快速恢复上下文。上次更新时间：2026-12-11（中期材料完成后）。

## 项目

本科毕业设计 FYP，题目 *Context-Learning-Driven Self-Evolution of Large Language Models*
（中文：上下文学习驱动的语言模型自进化）。目标是"高效完成一场毕设表演"，不追求顶会发表。
答辩约 2027 年 5 月；中期材料已于 2026 年 12 月完成。

## 课题与结论（截至中期）

框架 EMSE：参数冻结，经验蒸馏 → 结构化记忆（策略/案例/避坑 + 适应度）→ 检索注入 → 周期整合（LLM 语义整合 = "进化"发生处）。规则验证器判分，无 LLM-judge 噪声。

一句话结论（注意措辞限定）：**在本工作受控实验测过的五类任务与单一基座模型上，经验记忆的收益取决于任务瓶颈类型**——知识型任务 0→97.5%，计算/搜索型任务无增益。不得表述为"只在知识型任务上有效"（导师/审阅已指出过绝对化问题）。

## 必读文档（按顺序）

1. `实验日志.md` —— 权威结果记录：每个数字、设计、成本、局限、结论矩阵
2. `EXPERIMENTS.md` —— 数字 → 复现命令 → run 目录 的映射
3. `中期汇报提纲.md` —— 叙事结构
4. `毕设方向调研与方案建议.md` —— 选题/数据集/模型选型依据

## 文件地图

- `emse/`：框架（`run.py` CLI、`loop.py`、`llm.py`、`memory.py`、`prompts.py`、`tasks/`）
- `scripts/`：消融（`billing_ablations.py`）、Plancraft（`plancraft_experiment.py`、`pc_llmcons_eval.py`）、校准、绘图、中期报告/幻灯生成（`make_midterm_report.py`、`make_midterm_deck.py`）
- `configs/`：pilot_billing(.json / llmcons 用同一配置换 run-name)、pilot_countdown/sudoku/math/craft、mock
- `runs/`：全部原始结果（episodes/evals jsonl、state、memory 快照、图）。注意：`*_test/_unit/_smoke/_offline` 是测试运行；`runs/pilot_billing_s11` 是**未完成的种子 11 运行**（仅 ep25 评测 0.65），不要当作最终结果
- `中期材料/`：`Midterm_Report.docx/pdf`（英文正式版，6 页）、`中期汇报.pptx/pdf`（13 页）、`汇报台词.md`（约 9:20）。`中期报告.docx/pdf` 是旧中文稿，已废弃，提交时勿用

## 运行约定

- 模型：DeepSeek-V4.1-Flash-1017，经 SCNet 网关 `https://api.scnet.cn/api/llm/v1`（OpenAI 兼容），关闭 thinking（`{"thinking":{"type":"disabled"}}`）
- 环境变量：`OPENAI_API_KEY`、`OPENAI_BASE_URL`，本地统一存放在项目根目录 `.env`（已 gitignore、权限 600）。运行前 `set -a; source .env; set +a`。**key 绝不进入 git、代码或其他文档**；旧 key 曾明文出现在对话中，若发现异常应提示用户轮换
- 沙箱/本机代理会打断到 api.scnet.cn 的 TLS：所有 API 命令需 `unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY` 或 curl `--noproxy '*'`
- 长命令必须重定向日志再 tail（超时杀进程会丢 stdout）；单次 timeout ≤ 590s
- 结果纪律：每次实验落 `runs/<name>/`，并同步更新 `实验日志.md` 与 `EXPERIMENTS.md`

## 关键数字（详见实验日志）

| 任务族 | 结果 |
|---|---|
| Billing（主实验） | 0% → 60%（规则整合）→ 97.5%（LLM 整合）；oracle 95%；安慰剂 0%；ExpeL 原始案例库 0%；OOD 30/30；剂量-响应证明知识为合取结构 |
| Plancraft（COLM 2025） | 21% → 35%（记忆）；oracle RAG 80%；LLM 整合复测 36%（n=11） |
| Countdown / Sudoku / MATH | 负对照：0.47–0.57 平 / 0.27–0.37 平 / 85–90% 饱和 |

## 已知局限与待办

1. 单 seed、评测 n=30–40（±10–15pp 噪声）→ 最终论文需 ≥3 seeds、n≥100，报告均值±方差
2. 单模型 → 跨模型迁移留给本地部署（线上其他模型延迟 50–180s/题不可用）
3. Plancraft 仅 easy 分档；complex 分档训练成功率 0/15
4. 中期报告作者栏仍为占位符 `[Your Name]/[ID]/[Supervisor]`，提交前须替换
5. 版本历史：仓库已推送至 `github.com/Char1es-SUN/FYP_1`（main，私有，本机走 SSH 推送）。沙箱内无法用 SSH fetch/push（无你的密钥），需要远端操作时由用户在 Mac 上执行 `git push`；`runs/`、`.env` 不入库
