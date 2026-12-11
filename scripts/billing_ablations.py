"""Billing ablations: oracle / placebo / dose-response / ExpeL-style case bank.

All experiments reuse the final memory of runs/pilot_billing_llmcons unless noted.
Results reported in 实验日志.md.

Usage examples:
    python scripts/billing_ablations.py --exp oracle --n 40
    python scripts/billing_ablations.py --exp placebo --n 40
    python scripts/billing_ablations.py --exp dose --n 40          # k=4 and k=8
    python scripts/billing_ablations.py --exp expel_cases --n 40   # from pilot_billing run
"""

import argparse
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from emse.tasks.billing import generate_task, verify, POLICY_FACTS  # noqa: E402
from emse.memory import MemoryStore  # noqa: E402
from emse.prompts import build_attempt_messages  # noqa: E402

BASE = "https://api.scnet.cn/api/llm/v1/chat/completions"
MODEL = "DeepSeek-V4.1-Flash-1017"
PLACEBO = [
    "Double-check your arithmetic before answering.",
    "Read the order carefully and identify every fee component.",
    "Be careful with decimals and rounding.",
    "State your reasoning briefly, then give the final amount.",
    "Consider whether any surcharge applies to this order.",
    "Verify that the reported amount is in CNY with two decimals.",
]


def eval_condition(mems_fn, n, label):
    key = os.environ["OPENAI_API_KEY"]
    wins = 0
    t0 = time.time()
    for i in range(n):
        t = generate_task("7", 10000 + i)
        payload = {"model": MODEL,
                   "messages": build_attempt_messages(t, mems_fn(t), system=t.system),
                   "max_tokens": 700, "temperature": 0.0,
                   "thinking": {"type": "disabled"}}
        req = urllib.request.Request(
            BASE, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + key})
        with urllib.request.urlopen(req, timeout=120) as r:
            out = json.loads(r.read().decode())
        msg = (out["choices"][0].get("message") or {}).get("content") or ""
        ok, _, _ = verify(t, msg)
        wins += int(ok)
    print(f"{label}: {wins}/{n} = {wins / n:.2f}  ({(time.time() - t0) / n:.1f}s/task)")


def load_final_memory():
    mem = MemoryStore({"retrieve_mode": "top_fitness"})
    mem.load_dict(json.load(open(os.path.join(
        ROOT, "runs", "pilot_billing_llmcons", "memory_state.json"))))
    return mem


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=["oracle", "placebo", "dose", "expel_cases"],
                    required=True)
    ap.add_argument("--n", type=int, default=40)
    args = ap.parse_args()

    if args.exp == "oracle":
        facts = [{"id": i, "type": "strategy", "text": f}
                 for i, f in enumerate(POLICY_FACTS)]
        eval_condition(lambda t: facts, args.n, f"oracle all {len(facts)} facts")

    elif args.exp == "placebo":
        placebo = [{"id": i, "type": "strategy", "text": t}
                   for i, t in enumerate(PLACEBO * 3)]
        eval_condition(lambda t: placebo[:16], args.n, "placebo (16 generic tips)")

    elif args.exp == "dose":
        mem = load_final_memory()
        for k in (4, 8):
            given = [{"id": 1000 + i, "type": "strategy", "text": f}
                     for i, f in enumerate(POLICY_FACTS[:k])]
            eval_condition(lambda t, g=given: mem.retrieve(
                t.prompt_block(), 16, 1600) + g,
                args.n, f"memory + {k} given rules")

    else:  # expel_cases
        eps = [json.loads(l) for l in open(os.path.join(
            ROOT, "runs", "pilot_billing", "episodes.jsonl"))]
        succ = {e["ep"] for e in eps if e["success"]}
        store = MemoryStore({"retrieve_mode": "similarity"})
        for idx in sorted(succ):
            t = generate_task("7", idx)
            store.add("case",
                      f"Solved order — {t.prompt_block().replace(chr(10), ' | ')} "
                      f"-> total {t.expected:.2f}.", 0)
        print(f"case bank: {len(store.entries)} raw solved cases")
        eval_condition(lambda t: store.retrieve(t.prompt_block(), 6, 1200),
                       args.n, "ExpeL-style raw case bank (no distillation)")


if __name__ == "__main__":
    main()
