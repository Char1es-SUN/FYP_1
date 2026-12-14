# EMSE —— 经验记忆自进化：最小实验脚手架

毕设 pilot 用的最小可运行闭环：**参数冻结，上下文进化**。

每个 episode：出题 → 模型作答 → 规则验证器判分 → 把成败蒸馏成经验存入记忆库 → 下次检索注入上下文 → 周期性整合记忆（合并/剪枝/容量控制）→ 周期性在留出集上评测。训练滚动成功率 + 留出集曲线就是"自进化"的直接证据。

核心代码零第三方依赖（纯标准库），只有画图需要 matplotlib。

## 三条命令跑通

```bash
cd FYP_1   # 项目根目录（本 README 所在目录）

# 1) 冒烟测试（无需任何 API，用假模型把整条流水线跑一遍）
python3 -m emse.run --config configs/pilot_mock.json

# 2) 真跑（以 SCNet 网关的 DeepSeek-V4.1-Flash-1017 为例；成本 < ¥5）
export OPENAI_API_KEY=sk-你的key
export OPENAI_BASE_URL=https://api.scnet.cn/api/llm/v1
python3 -m emse.run --config configs/pilot_api.json --eval-seed 7

# 3) 画学习曲线
python3 scripts/plot_learning_curve.py runs/pilot_countdown
```

想先花几毛钱试水：在真跑命令后加 `--episodes 20 --eval-size 10 --eval-every 10`。

### 难度校准（正式跑前必做）

找到让**这个模型**落在 20-45% 成功率甜区的题目难度，把输出的 `task` 片段写回 config：

```bash
python3 scripts/calibrate_difficulty.py --config configs/pilot_api.json --model deepseek-chat --n 30
```

四个预设从易到难（4 数 / 5 数、不同数值与目标范围），脚本会自动推荐最接近 30% 的那档。换一个模型就要重新校准一次——不同模型难度拨杆的位置不一样。

### 换其他后端

- **SCNet（国家超算互联网）网关**：`OPENAI_BASE_URL=https://api.scnet.cn/api/llm/v1`（同站另有 Anthropic 兼容端点 `/api/llm/anthropic`，本框架用不上）；模型名先用 `python3 scripts/probe_api.py` 列出来再填进 config
- **Qwen（DashScope 兼容模式）**：`OPENAI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1`，把 `configs/pilot_api.json` 里的 `"model"` 改成 `"qwen-plus"`（或你开通的 Qwen 模型名）
- **本地 vLLM / Ollama 兼容端点**：`OPENAI_BASE_URL=http://127.0.0.1:8000/v1`，`OPENAI_API_KEY` 随便填
- **不加记忆的基线**：在命令后加 `--no-memory`（自动生成 `pilot_countdown_nomem` 运行目录）

## 跑完之后看什么

每次运行在 `runs/<run_name>/` 下产出：

| 文件 | 内容 |
|---|---|
| `episodes.jsonl` | 每 episode 一行：题目、模型输出、验证结果与原因、检索到的记忆 id、耗时、token |
| `evals.jsonl` | 周期性留出集评测（默认每 40 个 episode 评 50 题，温度 0） |
| `consolidation.jsonl` | 每次记忆整合的日志（合并/剪枝/容量） |
| `memory_snapshots/` | 记忆库演化快照（画"记忆长大"的图用） |
| `learning_curve.png` | 训练滚动成功率 + 留出集曲线（中期/论文的核心图） |
| `summary.json` | 总 token 消耗与最终记忆库大小 |

**主结果看 `evals.jsonl` 的留出集评测**：同一 `eval_seed` 下的固定题集曲线（以及
`runs/pilot_billing_llmcons/consolidation_comparison.png` 的整合器对比）才是论文里
"泛化"与"机制"的证据；`episodes.jsonl` 的训练滚动均值只作参考。

## 目录结构

```
emse/
├── tasks/countdown.py   # 任务生成（构造法保证可解）+ 规则验证器 + 暴力求解器
├── prompts.py           # 作答 / 成功蒸馏 / 失败诊断 的提示词
├── llm.py               # OpenAI 兼容 HTTP 客户端 + Mock 假模型
├── memory.py            # 三库记忆（strategy/case/pitfall）+ 适应度加权检索 + 整合
├── loop.py              # 闭环实验循环（断点续跑、留出集评测）
└── run.py               # 命令行入口
configs/                 # pilot_mock.json（冒烟）/ pilot_api.json（真跑）
scripts/plot_learning_curve.py
runs/                    # 实验输出（自动创建）
```

## 设计要点（写论文时直接引用）

- **规则验证器，不用 LLM judge**：绕开评测噪声，也绕开"无外部反馈时自我修正失效"的著名问题（Huang et al., 2023）。蒸馏时的错误诊断直接来自验证器的具体反馈。
- **构造式任务生成**：先随机组合数字得到目标，保证每题可解；难度通过数字范围/目标范围调节。
- **难度校准**：正式跑之前用 100 题抽样确认基础模型成功率落在 20%-60% 区间（太高没有提升空间，太低学不动）。pilot 若曲线不动，优先调这个。
- **记忆的自然选择**：每条记忆有 `fitness = (helped+1)/(retrieved+2)`，检索分数 = 适应度 × 相似度；整合时合并高相似条目、剪掉低适应度条目、按容量截断。快照可用于画记忆演化图。
- **训练集与留出集分离**：episodes 上看到的是训练滚动均值，`evals.jsonl` 是固定留出集的独立评测——论文里只认后者作为"泛化"的证据。

## 注意事项

- Python 3.10+；仅画图需要 `pip install -r requirements.txt`（matplotlib）
- **断点续跑**：直接重跑同一命令即可（从 `state.json` 恢复）；**从头再来请删掉整个 `runs/<run_name>/` 目录**
- `runs/pilot_mock/` 是冒烟测试的示例输出，可以随时删
- `configs/pilot_api.json` 里的 `prune_min_fitness` 等阈值可按真实成功率微调（若基础成功率明显高于 50%，可上调；反之下调）

## 当前状态与下一步

中期已完成：五类任务（四模块 + Plancraft 适配器）、两个 seed × 两种整合器、oracle /
安慰剂 / 轨迹库 / thinking-on / 剂量 / OOD 对照、Plancraft 固定 30 题同批评测。
结论与全部数字见 `实验日志.md`，每个数字的复现命令见 `EXPERIMENTS.md`。

最终论文还需：

1. **≥3 seeds、评测 n≥100**，报告均值±方差（当前 2 seeds、n=30–40）
2. **数值感知的整合器**：当前 LLM 语义整合会抽象丢失关键常数（gold 85%），规则整合会保留矛盾数值
3. **本地第二模型**（vLLM + Qwen 7–8B）做跨模型迁移；线上其他模型延迟 50–180s/题不可用
4. Plancraft 扩展到更难分档（当前仅 easy）
