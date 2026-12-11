# 实验索引（每个数字怎么复现）

所有运行都在 `runs/` 下留有完整日志（episodes.jsonl / evals.jsonl / memory 快照 / config）。
环境变量：`OPENAI_API_KEY`、`OPENAI_BASE_URL=https://api.scnet.cn/api/llm/v1`（直连需绕过本机代理）。

## 主结果：Billing 知识型任务

| 结果 | 运行目录 | 复现命令 |
|---|---|---|
| 蒸馏记忆 0→60%（规则式整合） | `runs/pilot_billing/` | `python3 -m emse.run --config configs/pilot_billing.json`（原始配置，整合模式改回 rule） |
| 蒸馏记忆 0→97.5%（LLM 整合） | `runs/pilot_billing_llmcons/` | `python3 -m emse.run --config configs/pilot_billing.json --run-name pilot_billing_llmcons` |
| 无记忆基线 0/40、安慰剂 0/40、oracle 0.95、剂量-响应、ExpeL 案例库 | 见日志与下图 | `python3 scripts/billing_ablations.py --exp {oracle,placebo,dose,expel_cases} --n 40` |

图：`runs/pilot_billing/learning_curve.png`、`mechanism.png`、`dose_response.png`；
`runs/pilot_billing_llmcons/learning_curve.png`、`consolidation_comparison.png`、`memory_evolution.png`

## 权威锚定：Plancraft（COLM 2025）

| 结果 | 运行目录 | 复现命令 |
|---|---|---|
| 训练（带检索工具）+ 记忆蒸馏 | `runs/plancraft/train_episodes.jsonl` | `python3 scripts/plancraft_experiment.py --phase train --episodes 40` |
| 三条件评测 21/35/80% | `runs/plancraft/eval_episodes.jsonl` | `python3 scripts/plancraft_experiment.py --phase eval --n 30` |
| LLM 整合记忆复测（n=11） | `runs/plancraft/llmcons_eval.jsonl` | `python3 scripts/pc_llmcons_eval.py --limit 4 --target-n 11` |

图：`runs/plancraft/plancraft_results.png`

## 负对照

| 结果 | 运行目录 |
|---|---|
| Countdown 120 eps（四种注入打平 0.57，闭环平坦） | `runs/pilot_countdown/` |
| Sudoku 100 eps（评测 0.27/0.27/0.37） | `runs/pilot_sudoku/` |
| MATH 饱和（90%/85%） | 校准记录见 `实验日志.md` |

## 其他

- 任务模块：`emse/tasks/{countdown,mathqa,sudoku,billing,craft}.py`；Plancraft 适配在 `scripts/plancraft_experiment.py`
- 冒烟测试（无需 API）：`python3 -m emse.run --config configs/pilot_mock.json`
- 难度校准：`python3 scripts/calibrate_difficulty.py --config ... --model ... --n 30`；`scripts/probe_api.py` 用于探测网关模型
- 关键设计文档：`毕设方向调研与方案建议.md`（定位/数据集/模型）、`中期汇报提纲.md`（叙事）、`实验日志.md`（结果）
