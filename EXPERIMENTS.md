# 实验索引（每个数字怎么复现）

所有运行都在 `runs/` 下留有日志（episodes.jsonl / evals.jsonl / memory 快照 / config）
或逐题 JSONL。环境变量：`OPENAI_API_KEY`、`OPENAI_BASE_URL=https://api.scnet.cn/api/llm/v1`
（直连需绕过本机代理：`unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY`）。
评测集由 `eval_seed` 固定：第二 seed 运行也评测同一批 40 题（bill-7-10000…10039）。

## 主结果：Billing 知识型任务（固定 40 题）

| 结果 | 运行目录 | 复现命令 |
|---|---|---|
| seed 7 规则整合 60% | `runs/pilot_billing/` | 复制 `configs/pilot_billing.json`，`memory.consolidate_mode` 改为 `"rule"`，`python3 -m emse.run --config <cfg>` |
| seed 7 LLM 整合 97.5% | `runs/pilot_billing_llmcons/` | `python3 -m emse.run --config configs/pilot_billing.json --run-name pilot_billing_llmcons` |
| seed 11 规则整合 100% | `runs/pilot_billing_rule_s11/` | `python3 -m emse.run --config configs/pilot_billing_rule_s11.json` |
| seed 11 LLM 整合 65% | `runs/pilot_billing_llmcons_s11/` | `python3 -m emse.run --config configs/pilot_billing_llmcons_s11.json` |

图：`runs/pilot_billing_llmcons/consolidation_comparison.png`（四条曲线 + oracle 基线）、
`runs/pilot_billing/learning_curve.png`、`mechanism.png`

## Billing 基线 / oracle / 剂量 / 案例库 / thinking / OOD（逐题落盘）

所有条件输出在 `runs/billing_ablations/<exp>.jsonl`（可断点续跑，`--limit` 分块）。

| 数字 | 命令 |
|---|---|
| 无记忆 0/40 | `python3 scripts/billing_ablations.py --exp nomem --n 40` |
| 安慰剂 0/40 | `python3 scripts/billing_ablations.py --exp placebo --n 40` |
| oracle 38/40 | `python3 scripts/billing_ablations.py --exp oracle --n 40` |
| oracle + 策略提示 38/40 | `python3 scripts/billing_ablations.py --exp oracle_hint --n 40` |
| thinking 开启 0/40 | `python3 scripts/billing_ablations.py --exp thinking --n 40` |
| 原始轨迹检索库 0/40 | `python3 scripts/billing_ablations.py --exp expel_cases --n 40` |
| 规则记忆 + k 条事实（k=0/4/8） | `--exp dose_rule_k0 / dose_rule_k4 / dose_rule_k8` |
| LLM 记忆 + k 条事实（k=4/8） | `--exp dose_llm_k4 / dose_llm_k8` |
| 无记忆 + k 条事实（k=4/8） | `--exp dose_nomem_k4 / dose_nomem_k8` |
| OOD 300–600 页（记忆 30/30，无记忆 0/30） | `--exp ood --limit 30` / `--exp ood_nomem --limit 30` |

图：`runs/pilot_billing/dose_response.png`（三组曲线）

## 同记忆重整合（因果检验）

对 `runs/pilot_billing/memory_snapshots/memory_ep{0020…0120}.json` 逐个：
规则记忆评测 → LLM 重整合 → 同一 40 题再评测。结果在
`runs/billing_samemem/results.jsonl`，重整合后的记忆在 `runs/billing_samemem/consolidated/`。

```
python3 scripts/billing_samemem_consolidation.py --eps 20 40 60 80 100 120
# 随机性检查：对同一快照做两次独立重整合
python3 scripts/billing_samemem_consolidation.py --eps 20 --llm-samples 2
```

## 权威锚定：Plancraft（COLM 2025，固定共同 30 题）

需要 `plancraft` 包（PyPI 0.4.9；本沙箱以 `pip install plancraft --no-deps` 加轻量依赖安装）。

| 结果 | 运行目录 | 命令 |
|---|---|---|
| 训练（带检索工具）+ 记忆蒸馏 | `runs/plancraft/train_episodes.jsonl` | `python3 scripts/plancraft_experiment.py --phase train --episodes 40` |
| 四条件固定 30 题：5/6/13/24 | `runs/plancraft/eval_fixed30.jsonl` | `python3 scripts/plancraft_eval_fixed.py --limit 20`（可重复调用续跑） |
| 旧三条件评测（已被固定题集重跑取代） | `runs/plancraft/eval_episodes.jsonl` | `python3 scripts/plancraft_experiment.py --phase eval --n 30` |
| 旧 LLM 整合子集复测（n=11） | `runs/plancraft/llmcons_eval.jsonl` | `python3 scripts/pc_llmcons_eval.py --limit 4 --target-n 11` |

图：`runs/plancraft/plancraft_results.png`（固定 30 题 + Wilson CI）

## 负对照

| 结果 | 运行目录 |
|---|---|
| Countdown 120 eps（四种注入 0.47–0.57，闭环平坦 0.37–0.50） | `runs/pilot_countdown/` |
| Sudoku 100 eps（评测 0.27/0.27/0.37） | `runs/pilot_sudoku/` |
| MATH 饱和（90%/85%） | 校准记录见 `实验日志.md` |

## 统计与图

- `python3 scripts/analysis_stats.py` → `runs/analysis/summary.md`
  （Wilson CI、McNemar、Fisher、失败归因、数值覆盖审计）
- `python3 scripts/make_figures.py` → 重生成报告/幻灯用三张图

## 其他

- 任务模块：`emse/tasks/{countdown,mathqa,sudoku,billing,craft}.py`；Plancraft 适配在
  `scripts/plancraft_experiment.py`
- 冒烟测试（无需 API）：`python3 -m emse.run --config configs/pilot_mock.json`
- 难度校准：`python3 scripts/calibrate_difficulty.py --config ... --model ... --n 30`；
  `scripts/probe_api.py` 用于探测网关模型
- 关键设计文档：`毕设方向调研与方案建议.md`（定位/数据集/模型）、
  `中期汇报提纲.md`（叙事）、`实验日志.md`（结果）
