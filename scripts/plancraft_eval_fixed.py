"""Plancraft evaluation on a FIXED common subset (no early stop, no resume mixing).

All conditions are evaluated on the same 30 val.small.easy tasks (VAL0001-
VAL0142, sorted by id), so denominators are comparable across conditions.

Conditions
----------
no_memory        plain agent, no search, no memory
memory_rule      rule-consolidated distilled memory (memory_state.json), no search
memory_llmcons   LLM-consolidated memory (memory_state_llmcons.json), no search
oracle_rag       search tool available, no memory (ceiling reference)

Per-episode results go to runs/plancraft/eval_fixed30.jsonl and the script is
resumable per (condition, task id).

Usage (chunked, e.g. 24 episodes per invocation):
    python scripts/plancraft_eval_fixed.py --limit 24
    python scripts/plancraft_eval_fixed.py --conditions no_memory memory_rule
"""

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from emse.llm import make_client  # noqa: E402
from emse.memory import MemoryStore  # noqa: E402
from scripts.plancraft_experiment import load_easy, run_episode  # noqa: E402

OUT = os.path.join(ROOT, "runs", "plancraft", "eval_fixed30.jsonl")
MEM_RULE = os.path.join(ROOT, "runs", "plancraft", "memory_state.json")
MEM_LLM = os.path.join(ROOT, "runs", "plancraft", "memory_state_llmcons.json")
CONDITIONS = ["no_memory", "memory_rule", "memory_llmcons", "oracle_rag"]


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def append_jsonl(path, obj):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--limit", type=int, default=None,
                    help="max new episodes this invocation (chunked runs)")
    ap.add_argument("--conditions", nargs="+", default=CONDITIONS,
                    choices=CONDITIONS)
    args = ap.parse_args()

    cfg = json.load(open(os.path.join(ROOT, "configs", "pilot_billing.json"),
                         encoding="utf-8"))
    llm_cfg = cfg["llm"]
    llm_cfg["max_tokens"] = 128
    client = make_client(cfg)

    examples = sorted(load_easy("val.small.easy"), key=lambda e: e.id)[:args.n]

    memories = {
        "memory_rule": MemoryStore({"retrieve_mode": "top_fitness"}),
        "memory_llmcons": MemoryStore({"retrieve_mode": "top_fitness"}),
    }
    memories["memory_rule"].load_dict(json.load(open(MEM_RULE, encoding="utf-8")))
    memories["memory_llmcons"].load_dict(json.load(open(MEM_LLM, encoding="utf-8")))

    rows = load_jsonl(OUT)
    done = {(r["condition"], r["id"]) for r in rows}
    ran = 0
    for cond in args.conditions:
        for ex in examples:
            if (cond, ex.id) in done:
                continue
            if args.limit is not None and ran >= args.limit:
                print(f"[done] chunk limit reached ({ran} new episodes)")
                return
            if cond.startswith("memory"):
                notes = [e["text"] for e in memories[cond].retrieve(
                    ex.target, 8, 1000)]
            else:
                notes = []
            ok, hist, searches, reason = run_episode(
                client, ex, notes,
                allow_search=(cond == "oracle_rag"), llm_cfg=llm_cfg)
            append_jsonl(OUT, {"condition": cond, "id": ex.id,
                               "target": ex.target, "success": ok,
                               "steps": len(hist), "reason": reason})
            done.add((cond, ex.id))
            ran += 1
            print(f"[{cond}] {ex.id} {ex.target}: "
                  f"{'OK' if ok else 'FAIL'} steps={len(hist)}", flush=True)

    counts = {}
    for l in open(OUT, encoding="utf-8"):
        r = json.loads(l)
        counts.setdefault(r["condition"], [0, 0])
        counts[r["condition"]][0] += int(r["success"])
        counts[r["condition"]][1] += 1
    print("\n=== summary (all records in eval_fixed30.jsonl) ===")
    for cond, (w, t) in sorted(counts.items()):
        print(f"{cond:14s}: {w}/{t} = {w / t:.3f}")


if __name__ == "__main__":
    main()
