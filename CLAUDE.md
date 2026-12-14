# 项目交接说明（CLAUDE.md）

> 本文件供新会话快速恢复上下文。上次更新时间：2026-12-13（补实验与材料修订后）。

## 项目

本科毕业设计 FYP，题目 *Context-Learning-Driven Self-Evolution of Large Language Models*
（中文：上下文学习驱动的语言模型自进化）。目标是"高效完成一场毕设表演"，不追求顶会发表。
答辩约 2027 年 5 月；中期材料已于 2026 年 12 月完成并做了一轮补实验修订。

## 课题与结论（截至 2026-12-13）

框架 EMSE：参数冻结，经验蒸馏 → 结构化记忆（策略/案例/避坑 + 适应度）→ 检索注入 →
周期整合（LLM 语义整合 = "进化"发生处）。规则验证器判分，无 LLM-judge 噪声。

一句话结论（注意措辞限定）：**在本工作受控实验测过的五类任务与单一基座模型上，经验记忆的
收益取决于任务瓶颈类型**——知识型任务 0 → 60–100%（两 seed × 两整合器，峰值 40/40），
计算/搜索型任务无增益。**不能表述为"LLM 整合普遍更好"**：seed 7 上 LLM 优（60→97.5），
seed 11 上规则优（100→65），两 seed 均值 80.0 vs 81.3，方向交叉；稳健结论是"记忆有效、
峰值与仅给事实的 oracle（95%）同水平、整合器选择不稳健"。

## 必读文档（按顺序）

1. `实验日志.md` —— 权威结果记录：每个数字、设计、成本、局限、结论矩阵
2. `EXPERIMENTS.md` —— 数字 → 复现命令 → run 目录 的映射
3. `中期汇报提纲.md` —— 叙事结构
4. `毕设方向调研与方案建议.md` —— 选题/数据集/模型选型依据
5. `runs/analysis/summary.md` —— 自动生成的统计（Wilson CI、McNemar、Fisher、失败归因）

## 文件地图

- `emse/`：框架（`run.py` CLI 支持 `--eval-seed`、`loop.py`、`llm.py`、`memory.py`、`prompts.py`、`tasks/`）
- `scripts/`：消融（`billing_ablations.py`，全部条件逐题落盘且可续跑）、同记忆重整合
  （`billing_samemem_consolidation.py`）、Plancraft（`plancraft_experiment.py`、
  `plancraft_eval_fixed.py` 固定 30 题、`pc_llmcons_eval.py` 旧子集）、统计
  （`analysis_stats.py`）、绘图（`make_figures.py`）、中期报告/幻灯生成
  （`make_midterm_report.py`、`make_midterm_deck.py`）
- `configs/`：pilot_billing(.json / llmcons 用同一配置换 run-name)、
  `pilot_billing_llmcons_s11.json`、`pilot_billing_rule_s11.json`、
  pilot_countdown/sudoku/math/craft、mock
- `runs/`：全部原始结果。权威运行：`pilot_billing`（seed7 规则）、
  `pilot_billing_llmcons`（seed7 LLM）、`pilot_billing_rule_s11`（seed11 规则）、
  `pilot_billing_llmcons_s11`（seed11 LLM）、`billing_samemem`（同记忆重整合）、
  `billing_ablations`（逐题消融）、`plancraft/eval_fixed30.jsonl`（固定 30 题）、
  `analysis/summary.md`。
  注意：`*_test/_unit/_smoke/_offline` 是测试运行；`runs/pilot_billing_s11` 是**旧的不完整
  seed 11 规则运行**（仅 ep30，评测题集不同，已废弃），第二 seed 以 `*_s11` 两个新目录为准；
  `runs/pilot_craft` 是自建 Craft 场景（120 eps，评测 0.40/0.33/0.33），已被 Plancraft 替代，
  留作最终论文 pilot/备份
- `中期材料/`：`Midterm_Report.docx/pdf`（英文正式版，6 页；Section 2 为 2.1–2.5 小节结构，
  含代表性系统对比表 Table 1，参考文献 26 条、双栏排版）、
  `Midterm_Presentation.pptx/pdf`（英文主 deck，13 页）、
  `Midterm_Presentation_Backup.pptx/pdf`（英文备份页，4 页）、
  `汇报台词.md`（英文台词，约 9 分钟 + 8 分钟精简方案 + Q&A）、
  `中期前改进建议.md`（自查清单）。旧中文报告、中文 deck、中文台词已移入
  `中期材料/archive/`，提交时勿用

## 运行约定

- 模型：DeepSeek-V4.1-Flash-1017，经 SCNet 网关 `https://api.scnet.cn/api/llm/v1`（OpenAI 兼容），关闭 thinking（`{"thinking":{"type":"disabled"}}`）
- 环境变量：`OPENAI_API_KEY`、`OPENAI_BASE_URL`，本地统一存放在项目根目录 `.env`（已 gitignore、权限 600）。运行前 `set -a; source .env; set +a`。**key 绝不进入 git、代码或其他文档**；旧 key 曾明文出现在对话中，若发现异常应提示用户轮换
- 沙箱/本机代理会打断到 api.scnet.cn 的 TLS：所有 API 命令需 `unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY`
- 长命令必须重定向日志再 tail（超时杀进程会丢 stdout）；单次 timeout ≤ 590s，按 20–30 episode 分块续跑
- 结果纪律：每次实验落 `runs/<name>/`，并同步更新 `实验日志.md` 与 `EXPERIMENTS.md`
- Plancraft 依赖：沙箱内 `pip install plancraft==0.4.9 --no-deps` + pydantic/pydantic-settings/hydra-core 等轻量依赖

## 关键数字（详见实验日志）

| 任务族 | 结果 |
|---|---|
| Billing（主实验，固定 40 题） | 无记忆 0%、安慰剂 0%、thinking-on 0%、轨迹库 0%；oracle 仅事实 38/40=95%（+策略提示仍 95%）；记忆 0→60–100%：seed7 规则 60 / LLM 97.5，seed11 规则 100 / LLM 65；两 seed 均值 80.0 vs 81.3（交叉）；OOD 30/30（无记忆 0/30）；剂量证明知识为合取结构（无记忆+8 条事实仍 0%） |
| Billing-机制 | seed7 McNemar 15:0（p=6.1e-5）；seed11 14:0 反向（p=1.2e-4）；同记忆离线重整合无效/有害（ep20 42.5→17.5），解释：规则合并已丢正确数值，必须在闭环内替换整合器；seed11 LLM 记忆缺 gold 85%（11/14 失败为 gold 订单） |
| Plancraft（COLM 2025，固定 30 题） | 16.7 → 20.0（规则）→ 43.3（LLM）→ 80（oracle RAG）；Fisher 无记忆 vs LLM p=0.047；规则 vs LLM McNemar p=0.065 |
| Countdown / Sudoku / MATH | 负对照：0.47–0.57 平 / 0.27–0.37 平 / 85–90% 饱和 |

## 已知局限与待办

1. 两 seed、评测 n=30–40（Wilson CI 仍宽）→ 最终论文需 ≥3 seeds、n≥100，报告均值±方差
2. 整合器不稳健（seed×整合器交叉；LLM 会抽象丢数值，规则会保留矛盾数值）→ 最终论文补数值交叉校验/冲突感知合并
3. 单模型 → 跨模型迁移留给本地部署（线上其他模型延迟 50–180s/题不可用）
4. Plancraft 仅 easy 分档；agent 基准 temperature=0 亦非逐位可复现，需固定题集/环境
5. 中期报告作者栏仍为占位符 `[Your Name]/[ID]/[Supervisor]`，提交前须替换
6. 版本历史：仓库已推送至 `github.com/Char1es-SUN/FYP_1`（main，私有，本机走 SSH 推送）。沙箱内无法用 SSH fetch/push（无你的密钥），需要远端操作时由用户在 Mac 上执行 `git push`；`runs/`、`.env` 不入库
