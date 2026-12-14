"""Regenerate the figures used by the report and the deck, from raw JSONL.

Outputs (overwrite in place so the existing document scripts keep working):
  runs/pilot_billing_llmcons/consolidation_comparison.png  Billing curves (2 seeds)
  runs/pilot_billing/dose_response.png                     Dose-response (2 memories)
  runs/plancraft/plancraft_results.png                     Fixed-30 Plancraft bars

Usage: python scripts/make_figures.py
"""

import json
import math
import os
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def evals(run):
    return [(e["ep"], e["success_rate"]) for e in
            load_jsonl(os.path.join(ROOT, "runs", run, "evals.jsonl"))]


def fig_billing():
    curves = {
        ("seed 7", "rule"): evals("pilot_billing"),
        ("seed 7", "llm"): evals("pilot_billing_llmcons"),
        ("seed 11", "rule"): evals("pilot_billing_rule_s11"),
        ("seed 11", "llm"): evals("pilot_billing_llmcons_s11"),
    }
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ax.axhline(0.95, ls=":", color="0.35", lw=1.6,
               label="oracle facts baseline (38/40 = 0.95)")
    styles = {
        ("seed 7", "rule"): dict(color="#2471a3", ls="--", marker="s"),
        ("seed 7", "llm"): dict(color="#c0392b", ls="-", marker="o"),
        ("seed 11", "rule"): dict(color="#7fb3d5", ls="--", marker="s"),
        ("seed 11", "llm"): dict(color="#e6b0aa", ls="-", marker="o"),
    }
    for key, ev in curves.items():
        if not ev:
            continue
        seed, arm = key
        label = f"{seed}: {arm} consolidation"
        ax.plot([p[0] for p in ev], [p[1] for p in ev], lw=1.7, ms=4.5,
                label=label, **styles[key])
    ax.set_xlabel("training episode")
    ax.set_ylabel("held-out success rate (40 fixed orders)")
    ax.set_ylim(-0.03, 1.05)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7.8, loc="lower right", ncol=2, framealpha=0.95)
    fig.tight_layout()
    out = os.path.join(ROOT, "runs", "pilot_billing_llmcons",
                       "consolidation_comparison.png")
    fig.savefig(out, dpi=170)
    print("saved", out)


def abl(name):
    rows = load_jsonl(os.path.join(ROOT, "runs", "billing_ablations", name + ".jsonl"))
    return sum(1 for r in rows if r["success"]), len(rows)


def fig_dose():
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    xs = [0, 4, 8, 12]

    nomem = [abl("nomem"), abl("dose_nomem_k4"), abl("dose_nomem_k8"),
             abl("oracle")]
    rule = [abl("dose_rule_k0"), abl("dose_rule_k4"), abl("dose_rule_k8"),
            abl("oracle")]

    def series(counts, color, marker, label):
        pts = []
        for x, (w, n) in zip(xs, counts):
            if n == 0:
                continue
            pts.append((x, w / n))
            lo, hi = wilson(w, n)
            ax.errorbar(x, w / n, yerr=[[w / n - lo], [hi - w / n]],
                        fmt=marker, color=color, capsize=3, lw=1.4, ms=6)
        if pts:
            ax.plot([p[0] for p in pts], [p[1] for p in pts], color=color,
                    lw=1.4, alpha=0.8, label=label)

    series(nomem, "0.45", "x", "no memory + k facts")
    series(rule, "#2471a3", "s", "rule memory + k facts")
    evs = load_jsonl(os.path.join(ROOT, "runs", "pilot_billing_llmcons", "evals.jsonl"))
    if evs:
        w = round(evs[-1]["success_rate"] * evs[-1]["n"])
        llm_counts = [(w, evs[-1]["n"]), abl("dose_llm_k4"),
                      abl("dose_llm_k8"), abl("oracle")]
    else:
        llm_counts = [abl("dose_llm_k4"), abl("dose_llm_k8"), abl("oracle")]
        llm_counts = [(0, 0)] + llm_counts
    series(llm_counts, "#c0392b", "o", "LLM memory + k facts")
    ax.set_xlabel("k ground-truth policy facts pre-given at evaluation")
    ax.set_ylabel("held-out success rate (40 orders)")
    ax.set_xticks(xs)
    ax.set_ylim(-0.04, 1.06)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8.5, loc="center right")
    fig.tight_layout()
    out = os.path.join(ROOT, "runs", "pilot_billing", "dose_response.png")
    fig.savefig(out, dpi=170)
    print("saved", out)


def fig_plancraft():
    rows = load_jsonl(os.path.join(ROOT, "runs", "plancraft", "eval_fixed30.jsonl"))
    if not rows:
        print("no eval_fixed30 results yet; skip Plancraft figure")
        return
    conds = ["no_memory", "memory_rule", "memory_llmcons", "oracle_rag"]
    labels = ["no memory\n(no search)", "distilled memory\n(rule cons.)",
              "distilled memory\n(LLM cons.)", "oracle recipe\nretrieval (RAG)"]
    colors = ["0.55", "#2471a3", "#c0392b", "#0a7d63"]
    vals, los, his = [], [], []
    for c in conds:
        rs = [r for r in rows if r["condition"] == c]
        w, n = sum(1 for r in rs if r["success"]), len(rs)
        v = w / n if n else 0
        lo, hi = wilson(w, n)
        vals.append(v)
        los.append(v - lo)
        his.append(hi - v)
    fig, ax = plt.subplots(figsize=(6.6, 4.0))
    bars = ax.bar(range(len(conds)), vals, color=colors, width=0.62)
    ax.errorbar(range(len(conds)), vals, yerr=[los, his], fmt="none",
                ecolor="0.2", capsize=4, lw=1.2)
    ax.set_xticks(range(len(conds)))
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("success rate (fixed 30-task subset)")
    ax.set_ylim(0, 1.02)
    ax.grid(axis="y", alpha=0.3)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, min(0.99, v + 0.03),
                f"{v * 100:.0f}%", ha="center", fontsize=10, fontweight="bold")
    fig.tight_layout()
    out = os.path.join(ROOT, "runs", "plancraft", "plancraft_results.png")
    fig.savefig(out, dpi=170)
    print("saved", out)


if __name__ == "__main__":
    fig_billing()
    fig_dose()
    fig_plancraft()
