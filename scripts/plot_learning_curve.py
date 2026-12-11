"""Plot the learning curve: rolling training success + held-out eval curve.

Usage: python scripts/plot_learning_curve.py runs/pilot_countdown
"""

import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def rolling(values, window):
    out, acc = [], []
    for v in values:
        acc.append(v)
        if len(acc) > window:
            acc.pop(0)
        out.append(sum(acc) / len(acc))
    return out


def main(run_dir, window=20):
    eps = load_jsonl(os.path.join(run_dir, "episodes.jsonl"))
    evals = load_jsonl(os.path.join(run_dir, "evals.jsonl"))
    if not eps:
        raise SystemExit(f"no episodes found under {run_dir}")

    xs = [e["ep"] for e in eps]
    ys = rolling([1.0 if e["success"] else 0.0 for e in eps], window)

    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.plot(xs, ys, label=f"training success (rolling {window})", color="#0a7d63")
    if evals:
        ax.plot([e["ep"] for e in evals],
                [e["success_rate"] for e in evals],
                "o-", label="held-out eval", color="#c0392b")
    ax.set_xlabel("episode")
    ax.set_ylabel("success rate")
    ax.set_ylim(0, 1.05)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    out = os.path.join(run_dir, "learning_curve.png")
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "runs/pilot_mock")
