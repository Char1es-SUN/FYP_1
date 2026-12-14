"""Billing ablations with per-item logging and resumability.

Every condition writes one JSONL per condition under runs/billing_ablations/
(index, id, success, reason, answer, output tail), so all numbers quoted in the
report are backed by raw outputs in the repository.

Conditions
----------
oracle           12 ground-truth policy facts only (facts-only baseline)
oracle_hint      the same 12 facts + a strategy line (unrounded intermediates)
placebo          16 generic tips with no pricing content
dose_rule_kK     rule-consolidated memory (runs/pilot_billing) + first K facts
dose_llm_kK      LLM-consolidated memory (runs/pilot_billing_llmcons) + first K facts
expel_cases      71 raw solved trajectories, similarity top-6, no distillation
thinking         no memory, thinking chain ENABLED (rule permissiveness check)
ood              LLM memory on out-of-distribution orders (300-600 pages), 30 tasks
ood_nomem        no memory on the same OOD orders

Usage (resumable; --limit caps items per invocation for chunked runs):
    python scripts/billing_ablations.py --exp oracle --n 40
    python scripts/billing_ablations.py --exp dose_rule_k4 --n 40 --limit 20
"""

import argparse
import json
import os
import random
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from emse.tasks.billing import (  # noqa: E402
    PAPER, POLICY_FACTS, BillingTask, compute, generate_task, verify)
from emse.memory import MemoryStore  # noqa: E402
from emse.prompts import build_attempt_messages  # noqa: E402

BASE = "https://api.scnet.cn/api/llm/v1/chat/completions"
MODEL = "DeepSeek-V4.1-Flash-1017"
OUT_DIR = os.path.join(ROOT, "runs", "billing_ablations")
os.makedirs(OUT_DIR, exist_ok=True)

PLACEBO = [
    "Double-check your arithmetic before answering.",
    "Read the order carefully and identify every fee component.",
    "Be careful with decimals and rounding.",
    "State your reasoning briefly, then give the final amount.",
    "Consider whether any surcharge applies to this order.",
    "Verify that the reported amount is in CNY with two decimals.",
]
HINT_LINE = ("Strategy note: keep intermediate values unrounded, apply the steps in "
             "order, and briefly show your work before the final line.")


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def append_jsonl(path, obj):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def load_memory(run_name):
    mem = MemoryStore({"retrieve_mode": "top_fitness"})
    path = os.path.join(ROOT, "runs", run_name, "memory_state.json")
    with open(path, encoding="utf-8") as f:
        mem.load_dict(json.load(f))
    return mem


def facts(k=12):
    return [{"id": i, "type": "strategy", "text": f}
            for i, f in enumerate(POLICY_FACTS[:k])]


def generate_ood_task(i, pages_min=300, pages_max=600):
    """Same policy world, page counts outside the training range (8-260)."""
    rng = random.Random(f"billing-ood:{i}")
    month, day = rng.randint(1, 12), rng.randint(1, 28)
    import datetime
    date = datetime.date(2026, month, day)
    order = {
        "tier": rng.choice(["gold", "silver", "basic"]),
        "date": date.isoformat(),
        "weekday": date.strftime("%A"),
        "weekend": date.weekday() >= 5,
        "paper": rng.choice(list(PAPER)),
        "pages": rng.randint(pages_min, pages_max),
        "duplex": rng.random() < 0.5,
    }
    stages = compute(order)
    return BillingTask(task_id=f"bill-ood-{i}", order=order,
                       expected=stages["total"], stages=stages,
                       hint_stage="subtotal", policy_idx=0)


def chat(payload):
    key = os.environ["OPENAI_API_KEY"]
    data = json.dumps(payload).encode()
    last = None
    for attempt in range(6):
        try:
            req = urllib.request.Request(
                BASE, data=data,
                headers={"Content-Type": "application/json",
                         "Authorization": "Bearer " + key})
            with urllib.request.urlopen(req, timeout=180) as r:
                out = json.loads(r.read().decode())
            return (out["choices"][0].get("message") or {}).get("content") or ""
        except Exception as exc:  # noqa: BLE001 - transient network/API errors
            last = exc
            time.sleep(min(20, 2 * (2 ** attempt)))
    raise RuntimeError(f"LLM call failed after retries: {last}")


def eval_condition(mems_fn, tasks, label, out_name, thinking=False, limit=None):
    path = os.path.join(OUT_DIR, out_name + ".jsonl")
    rows = load_jsonl(path)
    done = {r["index"] for r in rows}
    wins = sum(1 for r in rows if r["success"])
    ran = 0
    t0 = time.time()
    for i, t in enumerate(tasks):
        if i in done:
            continue
        if limit is not None and ran >= limit:
            break
        payload = {"model": MODEL,
                   "messages": build_attempt_messages(t, mems_fn(t), system=t.system),
                   "max_tokens": 700, "temperature": 0.0,
                   "thinking": {"type": "enabled" if thinking else "disabled"}}
        msg = chat(payload)
        ok, reason, expr = verify(t, msg)
        wins += int(ok)
        append_jsonl(path, {"index": i, "id": t.task_id, "success": ok,
                            "reason": reason, "answer": expr,
                            "output": msg[-600:]})
        ran += 1
        print(f"[{out_name}] {i + 1}/{len(tasks)} {t.task_id}: "
              f"{'OK' if ok else 'FAIL'}", flush=True)
    total = len(done) + ran
    rate = wins / total if total else 0.0
    print(f"{label}: {wins}/{total} = {rate:.3f} "
          f"({(time.time() - t0) / max(1, ran):.1f}s/task this chunk)", flush=True)


EXP_MAP = {
    "nomem": "nomem", "dose_nomem_k4": "dose_nomem_k4",
    "dose_nomem_k8": "dose_nomem_k8",
    "oracle": "oracle", "oracle_hint": "oracle_hint", "placebo": "placebo",
    "dose_rule_k0": "dose_rule_k0", "dose_rule_k4": "dose_rule_k4",
    "dose_rule_k8": "dose_rule_k8", "dose_llm_k4": "dose_llm_k4",
    "dose_llm_k8": "dose_llm_k8", "expel_cases": "expel_cases",
    "thinking": "thinking", "ood": "ood", "ood_nomem": "ood_nomem",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=sorted(EXP_MAP), required=True)
    ap.add_argument("--n", type=int, default=40,
                    help="number of fixed eval orders (ignored for ood: always 30)")
    ap.add_argument("--limit", type=int, default=None,
                    help="max new items this invocation (chunked runs)")
    args = ap.parse_args()

    exp = args.exp

    if exp == "nomem":
        eval_condition(lambda t: [], [generate_task("7", 10000 + i)
                                      for i in range(args.n)],
                       "no memory", exp, limit=args.limit)

    elif exp.startswith("dose_nomem_k"):
        k = int(exp.rsplit("k", 1)[1])
        given = facts(k)
        eval_condition(lambda t: list(given),
                       [generate_task("7", 10000 + i) for i in range(args.n)],
                       f"no memory + {k} facts", exp, limit=args.limit)

    elif exp in ("oracle", "oracle_hint"):
        fs = facts(12)
        if exp == "oracle_hint":
            fs = fs + [{"id": 99, "type": "strategy", "text": HINT_LINE}]
        eval_condition(lambda t: fs, [generate_task("7", 10000 + i)
                                      for i in range(args.n)],
                       f"{exp} (12 facts{' + strategy note' if exp.endswith('hint') else ''})",
                       exp, limit=args.limit)

    elif exp == "placebo":
        placebo = [{"id": i, "type": "strategy", "text": t}
                   for i, t in enumerate(PLACEBO * 3)][:16]
        eval_condition(lambda t: placebo, [generate_task("7", 10000 + i)
                                           for i in range(args.n)],
                       "placebo (16 generic tips)", exp, limit=args.limit)

    elif exp.startswith("dose_rule_k"):
        k = int(exp.rsplit("k", 1)[1])
        mem = load_memory("pilot_billing")
        given = facts(k)
        eval_condition(
            lambda t: mem.retrieve(t.prompt_block(), 16, 1600) + given,
            [generate_task("7", 10000 + i) for i in range(args.n)],
            f"rule memory + {k} facts", exp, limit=args.limit)

    elif exp.startswith("dose_llm_k"):
        k = int(exp.rsplit("k", 1)[1])
        mem = load_memory("pilot_billing_llmcons")
        given = facts(k)
        eval_condition(
            lambda t: mem.retrieve(t.prompt_block(), 16, 1600) + given,
            [generate_task("7", 10000 + i) for i in range(args.n)],
            f"LLM memory + {k} facts", exp, limit=args.limit)

    elif exp == "expel_cases":
        eps = load_jsonl(os.path.join(ROOT, "runs", "pilot_billing", "episodes.jsonl"))
        succ = {e["ep"] for e in eps if e["success"]}
        store = MemoryStore({"retrieve_mode": "similarity"})
        for idx in sorted(succ):
            t = generate_task("7", idx)
            store.add("case",
                      f"Solved order — {t.prompt_block().replace(chr(10), ' | ')} "
                      f"-> total {t.expected:.2f}.", 0)
        print(f"case bank: {len(store.entries)} raw solved cases")
        eval_condition(lambda t: store.retrieve(t.prompt_block(), 6, 1200),
                       [generate_task("7", 10000 + i) for i in range(args.n)],
                       "raw-trajectory retrieval bank (no distillation)",
                       exp, limit=args.limit)

    elif exp == "thinking":
        eval_condition(lambda t: [], [generate_task("7", 10000 + i)
                                      for i in range(args.n)],
                       "no memory, thinking enabled", exp,
                       thinking=True, limit=args.limit)

    elif exp in ("ood", "ood_nomem"):
        tasks = [generate_ood_task(i) for i in range(30)]
        if exp == "ood":
            mem = load_memory("pilot_billing_llmcons")
            eval_condition(lambda t: mem.retrieve(t.prompt_block(), 16, 1600),
                           tasks, "LLM memory on OOD orders (300-600 pages)",
                           exp, limit=args.limit)
        else:
            eval_condition(lambda t: [], tasks,
                           "no memory on OOD orders (300-600 pages)",
                           exp, limit=args.limit)


if __name__ == "__main__":
    main()
