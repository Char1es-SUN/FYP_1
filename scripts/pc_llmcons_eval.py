"""Resumable mini-eval: Plancraft memory + LLM consolidation (no search tool).

Loads runs/plancraft/memory_state_llmcons.json, evaluates the first N val.small.easy
tasks, appends per-episode results to runs/plancraft/llmcons_eval.jsonl so runs can
be chained in chunks.

Usage: python scripts/pc_llmcons_eval.py --limit 4 --target-n 11
"""

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from plancraft.simple import get_plancraft_examples  # noqa: E402
from emse.loop import Runner  # noqa: E402
from emse.llm import make_client  # noqa: E402
from scripts.plancraft_experiment import run_episode  # noqa: E402

OUT = os.path.join(ROOT, "runs", "plancraft", "llmcons_eval.jsonl")
MEMC = os.path.join(ROOT, "runs", "plancraft", "memory_state_llmcons.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=4)
    ap.add_argument("--target-n", type=int, default=11)
    args = ap.parse_args()

    cfg = json.load(open(os.path.join(ROOT, "configs", "pilot_billing.json")))
    cfg["run_name"] = "pc_llmcons_eval"
    r = Runner(cfg)
    r.memory.load_dict(json.load(open(MEMC)))
    client = make_client(cfg)

    exs = sorted(get_plancraft_examples("val.small.easy")[:30], key=lambda e: e.id)
    done = set()
    wins = 0
    if os.path.exists(OUT):
        rs = [json.loads(l) for l in open(OUT)]
        done = {x["id"] for x in rs}
        wins = sum(1 for x in rs if x["success"])
    ran = 0
    for ex in exs:
        if ex.id in done:
            continue
        if len(done) >= args.target_n or ran >= args.limit:
            break
        notes = [e["text"] for e in r.memory.retrieve(ex.target, 14, 1200)]
        ok, hist, searches, reason = run_episode(
            client, ex, notes, allow_search=False, llm_cfg=cfg["llm"])
        wins += int(ok)
        done.add(ex.id)
        ran += 1
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps({"id": ex.id, "target": ex.target,
                                "success": ok}) + "\n")
        print(f"{ex.id} {ex.target}: {'OK' if ok else 'FAIL'} "
              f"({len(done)}/{args.target_n}, wins {wins})", flush=True)
    print(f"total so far: {wins}/{len(done)}")


if __name__ == "__main__":
    main()
