"""Statistics and failure analysis for the midterm materials.

Computes Wilson 95% CIs, exact McNemar tests for paired evaluations, a Fisher
exact test for Plancraft, single-fault classifications of Billing failures, and
a seed-level summary. Writes runs/analysis/summary.md and prints it.

Usage: python scripts/analysis_stats.py
"""

import json
import math
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT_DIR = os.path.join(ROOT, "runs", "analysis")
os.makedirs(OUT_DIR, exist_ok=True)

from emse.tasks.billing import (  # noqa: E402
    PAPER, compute, generate_task)


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# ---------------- statistics ----------------
def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def mcnemar_exact(b, c):
    """Two-sided exact McNemar test given discordant counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def fisher_exact(a, b, c, d):
    """Two-sided Fisher exact test for [[a, b], [c, d]] (sum of tables no rarer)."""
    def prob(x):
        return (math.comb(a + b, x) * math.comb(c + d, (a + c) - x)
                / math.comb(a + b + c + d, a + c))
    r1, c1, n = a + b, a + c, a + b + c + d
    lo = max(0, c1 - (n - r1))
    hi = min(r1, c1)
    p_obs = prob(a)
    total = sum(prob(x) for x in range(lo, hi + 1) if prob(x) <= p_obs + 1e-12)
    return min(1.0, total)


def fmt_ci(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {k / n:.3f}  [{lo * 100:.1f}%, {hi * 100:.1f}%]"


# ---------------- failure classification ----------------
def compute_with(order, member_factor=None, duplex_factor=None, use_bulk=True,
                 use_weekend=True, ship="auto", tax=0.06, paper_price=None):
    price = paper_price if paper_price is not None else PAPER[order["paper"]]
    base = price * order["pages"]
    if order["duplex"]:
        base *= duplex_factor if duplex_factor is not None else 1.8
    mf = member_factor if member_factor is not None else {
        "gold": 0.85, "silver": 0.92, "basic": 1.0}[order["tier"]]
    after_member = base * mf
    after_bulk = after_member * (0.90 if (use_bulk and order["pages"] > 100) else 1.0)
    fee = 5.0 if (use_weekend and order["weekend"]) else 0.0
    if ship == "free":
        ship_fee = 0.0
    elif ship == "always":
        ship_fee = 6.0
    else:
        ship_fee = 0.0 if after_bulk >= 50.0 else 6.0
    subtotal = after_bulk + fee + ship_fee
    return round(subtotal * (1.0 + tax), 2)


def classify_failure(order, predicted, gold):
    """Return the single-policy fault that best explains a wrong answer."""
    if predicted is None:
        return "format_error (no 'Answer:' line)"
    try:
        v = float(predicted)
    except ValueError:
        return "parse_error"
    hyps = {}
    tier = order["tier"]
    if tier != "basic":
        hyps["membership discount omitted"] = compute_with(order, member_factor=1.0)
        hyps["wrong membership rate"] = compute_with(
            order, member_factor={"gold": 0.92, "silver": 0.85}.get(tier))
    if order["duplex"]:
        hyps["duplex factor 2.0 instead of 1.8"] = compute_with(order, duplex_factor=2.0)
        hyps["duplex ignored"] = compute_with(order, duplex_factor=1.0)
    if order["pages"] > 100:
        hyps["bulk discount omitted"] = compute_with(order, use_bulk=False)
    else:
        hyps["bulk discount misapplied"] = compute_with(order, use_bulk=True)
    if order["weekend"]:
        hyps["weekend surcharge omitted"] = compute_with(order, use_weekend=False)
    else:
        hyps["weekend surcharge added"] = compute_with(order, use_weekend=True)
    hyps["shipping always charged"] = compute_with(order, ship="always")
    hyps["shipping always free"] = compute_with(order, ship="free")
    hyps["tax omitted"] = compute_with(order, tax=0.0)
    for other, price in PAPER.items():
        if other != order["paper"]:
            hyps[f"paper price of {other}"] = compute_with(order, paper_price=price)
    best, best_diff = None, 1e9
    for label, total in hyps.items():
        d = abs(v - total)
        if d < best_diff:
            best, best_diff = label, d
    if best_diff <= 0.02 and abs(v - gold) > 0.011:
        return best
    return "unexplained (arithmetic or compound error)"


# ---------------- loaders ----------------
def final_eval(run):
    evs = load_jsonl(os.path.join(ROOT, "runs", run, "evals.jsonl"))
    return evs[-1] if evs else None


def curve(run):
    return [(e["ep"], e["success_rate"]) for e in
            load_jsonl(os.path.join(ROOT, "runs", run, "evals.jsonl"))]


def ablation(name):
    rows = load_jsonl(os.path.join(ROOT, "runs", "billing_ablations", name + ".jsonl"))
    win = sum(1 for r in rows if r["success"])
    return win, len(rows), rows


def per_task(ev):
    return {d["id"]: d for d in ev["details"]}


def main():
    lines = []
    add = lines.append

    add("# 统计分析（自动生成：scripts/analysis_stats.py）\n")

    # ---- Billing main conditions ----
    runs = {
        ("seed 7", "rule"): "pilot_billing",
        ("seed 7", "llm"): "pilot_billing_llmcons",
        ("seed 11", "rule"): "pilot_billing_rule_s11",
        ("seed 11", "llm"): "pilot_billing_llmcons_s11",
    }
    add("## 1. Billing 主结果：学习曲线与 Wilson 95% CI\n")
    finals = {}
    for key, run in runs.items():
        ev = final_eval(run)
        if not ev:
            add(f"- {key[0]} / {key[1]}: （尚无结果：{run}）")
            continue
        finals[key] = ev
        w = round(ev["success_rate"] * ev["n"])
        add(f"- {key[0]} / {key[1]}: {fmt_ci(w, ev['n'])}  "
            f"曲线 {curve(run)}")
    add("")

    # paired McNemar per seed
    add("## 2. 配对 McNemar（同一固定 40 题；规则 vs LLM 整合）\n")
    for seed in ("seed 7", "seed 11"):
        a, b = finals.get((seed, "rule")), finals.get((seed, "llm"))
        if not a or not b:
            add(f"- {seed}: 数据未齐")
            continue
        ra, rb = per_task(a), per_task(b)
        ids = sorted(set(ra) & set(rb))
        both = sum(ra[i]["success"] and rb[i]["success"] for i in ids)
        ronly = sum(ra[i]["success"] and not rb[i]["success"] for i in ids)
        lonly = sum(rb[i]["success"] and not ra[i]["success"] for i in ids)
        neither = sum(not ra[i]["success"] and not rb[i]["success"] for i in ids)
        p = mcnemar_exact(ronly, lonly)
        add(f"- {seed}: both {both}, rule-only {ronly}, LLM-only {lonly}, "
            f"neither {neither}; McNemar exact p = {p:.2e}")
        if lonly:
            add(f"  - 仅 LLM 对的任务：{', '.join(i for i in ids if rb[i]['success'] and not ra[i]['success'])}")
        if ronly:
            add(f"  - 仅规则对的任务：{', '.join(i for i in ids if ra[i]['success'] and not rb[i]['success'])}")
    add("")

    # aggregate over seeds
    add("### 双 seed 汇总（最终评测点）\n")
    for arm in ("rule", "llm"):
        vals = [finals[(s, arm)]["success_rate"] for s in ("seed 7", "seed 11")
                if (s, arm) in finals]
        if len(vals) == 2:
            add(f"- {arm}: mean {statistics.mean(vals):.3f}, "
                f"range {min(vals):.3f}–{max(vals):.3f} (per-seed values {vals})")
    add("")

    # ---- same-memory reconsolidation ----
    add("## 3. 同记忆重整合（同一快照：规则记忆 vs LLM 重整合后）\n")
    rows = load_jsonl(os.path.join(ROOT, "runs", "billing_samemem", "results.jsonl"))
    by = {}
    for r in rows:
        if r.get("success_rate") is not None:
            by.setdefault(r["ep"], {})[r["arm"]] = r
    if by:
        add("| 快照 | 规则记忆 | LLM 重整合 s1 | LLM 重整合 s2 |")
        add("|---|---|---|---|")
        for ep in sorted(by):
            a = by[ep].get("rule")
            b = by[ep].get("llm")
            c = by[ep].get("llm_s2")
            def cell(x):
                return ("—" if not x else
                        f"{x['success_rate'] * 100:.1f}% "
                        f"({round(x['success_rate'] * x['n'])}/{x['n']})")
            add(f"| ep {ep} | {cell(a)} | {cell(b)} | {cell(c)} |")
        # paired McNemar per snapshot where both exist
        d_add = []
        for ep in sorted(by):
            a, b = by[ep].get("rule"), by[ep].get("llm")
            if not a or not b:
                continue
            ra = {d["id"]: d["success"] for d in a["details"]}
            rb = {d["id"]: d["success"] for d in b["details"]}
            ids = set(ra) & set(rb)
            ronly = sum(ra[i] and not rb[i] for i in ids)
            lonly = sum(rb[i] and not ra[i] for i in ids)
            if ronly + lonly:
                d_add.append(f"- ep {ep}: McNemar p = {mcnemar_exact(ronly, lonly):.2e} "
                             f"(rule-only {ronly}, LLM-only {lonly})")
        add("")
        lines.extend(d_add)
    else:
        add("- （尚无结果）")
    add("")

    # ---- numeric coverage of final memories ----
    add("## 3b. 最终记忆的数值覆盖（记忆文本中是否出现 12 条政策的关键数值）\n")
    checks = [("A4-BW 0.20", r"0\.20"), ("A4-COLOR 1.50", r"1\.50"),
              ("A3-BW 0.40", r"0\.40"), ("A3-COLOR 3.00", r"3\.00"),
              ("duplex 1.8", r"1\.8(?!\d)"), ("gold 85%", r"(85\s*%|0\.85|pay[s]? 85)"),
              ("silver 92%", r"(92\s*%|0\.92)"), ("bulk 90%", r"(90\s*%|0\.90)"),
              ("weekend 5.00", r"5\.00"), ("shipping 6.00", r"6\.00"),
              ("free ship 50.00", r"50\.00"), ("tax 6%", r"6\s*%")]
    import re
    for key, run in runs.items():
        path = os.path.join(ROOT, "runs", run, "memory_state.json")
        if not os.path.exists(path):
            continue
        d = json.load(open(path, encoding="utf-8"))
        text = " ".join(e["text"] for e in d["entries"])
        missing = [name for name, pattern in checks
                   if not re.search(pattern, text)]
        add(f"- {key[0]} / {key[1]}（{len(d['entries'])} 条）: "
            f"{'全部包含' if not missing else '缺失 ' + ', '.join(missing)}")
    add("")

    # ---- ablations ----
    add("## 4. Billing 消融与基线（逐题 JSONL 于 runs/billing_ablations/）\n")
    for name in ("oracle", "oracle_hint", "placebo",
                 "dose_rule_k0", "dose_rule_k4", "dose_rule_k8",
                 "dose_llm_k4", "dose_llm_k8", "expel_cases", "thinking",
                 "ood", "ood_nomem"):
        w, n, _ = ablation(name)
        if n:
            add(f"- {name}: {fmt_ci(w, n)}")
    add("")

    # oracle vs llm final paired
    if (("seed 7", "llm") in finals):
        w, n, rows_o = ablation("oracle")
        if n == 40:
            oracle_map = {r["id"]: r["success"] for r in rows_o}
            llm_map = {d["id"]: d["success"] for d in finals[("seed 7", "llm")]["details"]}
            ids = sorted(set(oracle_map) & set(llm_map))
            only_or = sum(oracle_map[i] and not llm_map[i] for i in ids)
            only_llm = sum(llm_map[i] and not oracle_map[i] for i in ids)
            add(f"- oracle(仅事实) vs LLM 记忆（同 40 题）：仅 oracle 对 {only_or}，"
                f"仅记忆对 {only_llm}，McNemar p = {mcnemar_exact(only_or, only_llm):.2f}")
            add("")

    # ---- failure classification ----
    add("## 5. 失败类型（最终评测点，全部失败题逐题归因）\n")
    for key in (("seed 7", "rule"), ("seed 7", "llm"), ("seed 11", "rule"),
                ("seed 11", "llm")):
        ev = finals.get(key)
        if not ev:
            continue
        counts = {}
        examples = []
        for d in ev["details"]:
            if d["success"]:
                continue
            i = int(d["id"].split("-")[-1]) - 10000
            t = generate_task("7", 10000 + i)
            label = classify_failure(t.order, d.get("expr"), t.expected)
            counts[label] = counts.get(label, 0) + 1
            examples.append(f"    - {d['id']}: {label} (answer {d.get('expr')}, "
                            f"expected {t.expected:.2f})")
        add(f"- {key[0]} / {key[1]}（{len(examples)} 个失败）：")
        for label, c in sorted(counts.items(), key=lambda x: -x[1]):
            add(f"  - {label}: {c}")
        add("\n".join(examples))
    add("")

    # ---- Plancraft ----
    add("## 6. Plancraft 固定共同 30 题\n")
    rows = load_jsonl(os.path.join(ROOT, "runs", "plancraft", "eval_fixed30.jsonl"))
    if rows:
        by = {}
        for r in rows:
            by.setdefault(r["condition"], {})[r["id"]] = r["success"]
        for cond, d in by.items():
            w = sum(d.values())
            add(f"- {cond}: {fmt_ci(w, len(d))}")
        if "no_memory" in by and "memory_rule" in by:
            ids = sorted(set(by["no_memory"]) & set(by["memory_rule"]))
            a = sum(by["no_memory"][i] for i in ids)
            b = sum(by["memory_rule"][i] for i in ids)
            p = fisher_exact(a, len(ids) - a, b, len(ids) - b)
            add(f"- Fisher exact, no_memory vs memory_rule: p = {p:.3f}")
        if "no_memory" in by and "memory_llmcons" in by:
            ids = sorted(set(by["no_memory"]) & set(by["memory_llmcons"]))
            a = sum(by["no_memory"][i] for i in ids)
            b = sum(by["memory_llmcons"][i] for i in ids)
            p = fisher_exact(a, len(ids) - a, b, len(ids) - b)
            add(f"- Fisher exact, no_memory vs memory_llmcons: p = {p:.3f}")
        if "memory_llmcons" in by and "oracle_rag" in by:
            ids = sorted(set(by["memory_llmcons"]) & set(by["oracle_rag"]))
            ronly = sum(by["memory_llmcons"][i] and not by["oracle_rag"][i] for i in ids)
            lonly = sum(by["oracle_rag"][i] and not by["memory_llmcons"][i] for i in ids)
            add(f"- McNemar, memory_llmcons vs oracle_rag: memory-only {ronly}, "
                f"oracle-only {lonly}, p = {mcnemar_exact(ronly, lonly):.3f}")
        if "memory_rule" in by and "memory_llmcons" in by:
            ids = sorted(set(by["memory_rule"]) & set(by["memory_llmcons"]))
            ronly = sum(by["memory_rule"][i] and not by["memory_llmcons"][i] for i in ids)
            lonly = sum(by["memory_llmcons"][i] and not by["memory_rule"][i] for i in ids)
            add(f"- McNemar, memory_rule vs memory_llmcons: rule-only {ronly}, "
                f"LLM-only {lonly}, p = {mcnemar_exact(ronly, lonly):.3f}")
    else:
        add("- （尚无结果）")
    add("")

    text = "\n".join(lines)
    with open(os.path.join(OUT_DIR, "summary.md"), "w", encoding="utf-8") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
