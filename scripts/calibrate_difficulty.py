"""Difficulty calibration: find the preset where a given model lands in the sweet zone.

The EMSE loop only learns when the base model succeeds sometimes (good experience
to distill) and fails sometimes (room to improve). This script profiles a model on
several Countdown difficulty presets and recommends the preset closest to ~30%
success (sweet zone: 20%-45%).

Usage (from the project root):

    # real model via relay / official API (env vars as in the runner)
    python scripts/calibrate_difficulty.py --config configs/pilot_api.json --model deepseek-chat --n 30

    # smoke test without any API
    python scripts/calibrate_difficulty.py --config configs/pilot_mock.json --provider mock --n 5
"""

import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from emse.llm import make_client  # noqa: E402
from emse.prompts import build_attempt_messages  # noqa: E402
from emse.tasks.countdown import generate_task, verify  # noqa: E402

# (name, generator params) — ordered from easy to hard
PRESETS = [
    ("easy_4x1-9_t10-100",
     dict(num_values=4, value_min=1, value_max=9, target_min=10, target_max=100)),
    ("base_4x1-12_t10-120",
     dict(num_values=4, value_min=1, value_max=12, target_min=10, target_max=120)),
    ("hard_5x1-13_t10-200",
     dict(num_values=5, value_min=1, value_max=13, target_min=10, target_max=200)),
    ("harder_5x1-20_t20-500",
     dict(num_values=5, value_min=1, value_max=20, target_min=20, target_max=500)),
    ("values_4x1-30_t100-2000",
     dict(num_values=4, value_min=1, value_max=30, target_min=100, target_max=2000)),
    ("hard_6x1-13_t20-1000",
     dict(num_values=6, value_min=1, value_max=13, target_min=20, target_max=1000)),
]


def main():
    ap = argparse.ArgumentParser(description="Countdown difficulty calibration.")
    ap.add_argument("--config", required=True)
    ap.add_argument("--model", default=None, help="override llm.model")
    ap.add_argument("--provider", default=None, help="override llm.provider (e.g. mock)")
    ap.add_argument("--n", type=int, default=30, help="tasks per preset")
    args = ap.parse_args()

    with open(args.config, encoding="utf-8") as f:
        cfg = json.load(f)
    if args.model:
        cfg.setdefault("llm", {})["model"] = args.model
    if args.provider:
        cfg.setdefault("llm", {})["provider"] = args.provider

    client = make_client(cfg)
    llm = cfg.get("llm", {})
    print(f"model={llm.get('model')}  provider={llm.get('provider')}  n={args.n}")
    print(f"{'preset':22s} {'success':>8s} {'fmt_err':>8s} {'avg_tok':>8s} {'avg_s':>7s}")

    results = []
    for name, params in PRESETS:
        wins = fmt_err = 0
        tokens = 0
        t_start = time.time()
        for i in range(args.n):
            task = generate_task("calib", 50000 + i, **params)
            t0 = client.usage["prompt_tokens"] + client.usage["completion_tokens"]
            text, _ = client.chat(
                build_attempt_messages(task, []),
                temperature=llm.get("temperature", 0.7),
                max_tokens=llm.get("max_tokens", 1024),
                meta={"kind": "attempt"},
            )
            ok, reason, _ = verify(task, text)
            wins += int(ok)
            fmt_err += int(reason.startswith("format_error"))
            tokens += (client.usage["prompt_tokens"]
                       + client.usage["completion_tokens"] - t0)
        succ = wins / args.n
        results.append((name, params, succ))
        print(f"{name:22s} {succ:8.2f} {fmt_err / args.n:8.2f} "
              f"{tokens / args.n:8.0f} {(time.time() - t_start) / args.n:6.1f}s")

    best_name, best_params, best_succ = min(results, key=lambda r: abs(r[2] - 0.30))
    print()
    if all(s < 0.15 for _, _, s in results):
        print("所有预设都太难：把 num_values 降到 3，或缩小数值/目标范围。")
    elif all(s > 0.60 for _, _, s in results):
        print("所有预设都偏易：把 num_values 加到 6，或扩大数值/目标范围。")
    elif 0.20 <= best_succ <= 0.45:
        print(f"推荐预设: {best_name}  success={best_succ:.2f}  （甜区 20-45%）")
    else:
        print(f"最接近的预设: {best_name} success={best_succ:.2f}，"
              "建议在它附近微调数值范围")
    print('把下面这段写进 config 的 "task":')
    print(json.dumps(best_params, indent=2))


if __name__ == "__main__":
    main()
