"""Same-memory reconsolidation (causal test of the consolidation step).

For each rule-consolidation snapshot of runs/pilot_billing (ep 20, 40, ..., 120):
  1. evaluate the snapshot itself on the fixed 40 held-out orders ("rule" arm);
  2. load the SAME snapshot into a fresh memory and apply the LLM consolidator
     (Runner._llm_consolidate), then evaluate again ("llm" arm).

Because both arms share one memory snapshot and one evaluation set, the only
difference is the consolidation mechanism. Results (with per-task details) are
appended to runs/billing_samemem/results.jsonl; consolidated memories are saved
as runs/billing_samemem/memory_epXXXX_llm.json for auditability.

Usage (resumable; one snapshot per invocation is fast enough for the 590s cap):
    python scripts/billing_samemem_consolidation.py --eps 20
"""

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from emse.loop import Runner  # noqa: E402

RUN = "billing_samemem"
SNAP_DIR = os.path.join(ROOT, "runs", "pilot_billing", "memory_snapshots")
OUT_DIR = os.path.join(ROOT, "runs", RUN)
RESULTS = os.path.join(OUT_DIR, "results.jsonl")
CONS_DIR = os.path.join(OUT_DIR, "consolidated")


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def append_jsonl(path, obj):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def record(ep, arm, ev):
    return {"ep": ep, "arm": arm, "n": ev["n"],
            "success_rate": ev["success_rate"], "details": ev["details"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eps", type=int, nargs="+",
                    default=[20, 40, 60, 80, 100, 120])
    ap.add_argument("--llm-samples", type=int, default=1,
                    help="number of independent LLM reconsolidations per snapshot "
                         "(sample 1 is arm 'llm'; sample k>1 is arm 'llm_sK')")
    args = ap.parse_args()

    cfg = json.load(open(os.path.join(ROOT, "configs", "pilot_billing.json"),
                         encoding="utf-8"))
    cfg["run_name"] = RUN
    cfg["seed"] = 7
    cfg["eval_seed"] = "7"
    cfg["episodes"] = 120
    r = Runner(cfg)
    os.makedirs(CONS_DIR, exist_ok=True)

    done = {(x["ep"], x["arm"]) for x in load_jsonl(RESULTS)}

    for ep in args.eps:
        snap_path = os.path.join(SNAP_DIR, f"memory_ep{ep:04d}.json")
        if not os.path.exists(snap_path):
            print(f"[skip] no snapshot for ep {ep}")
            continue
        snap = json.load(open(snap_path, encoding="utf-8"))

        # arm 1: the rule-consolidated snapshot itself
        if (ep, "rule") not in done:
            r.memory.load_dict(json.loads(json.dumps(snap)))
            ev = r.evaluate(40, ep)
            append_jsonl(RESULTS, record(ep, "rule", ev))
            print(f"[ep {ep}] rule memory: {ev['success_rate']:.3f}", flush=True)

        # arm 2..N: same snapshot, independent LLM reconsolidations
        for sample in range(1, args.llm_samples + 1):
            arm = "llm" if sample == 1 else f"llm_s{sample}"
            if (ep, arm) in done:
                continue
            mem_path = os.path.join(
                CONS_DIR, f"memory_ep{ep:04d}_{arm}.json")
            if os.path.exists(mem_path):
                r.memory.load_dict(json.load(open(mem_path, encoding="utf-8")))
                log = {"ep": ep, "mode": "llm", "resumed": True}
            else:
                r.memory.load_dict(json.loads(json.dumps(snap)))
                log = r._llm_consolidate(ep)
                if log is None:
                    print(f"[ep {ep}] llm consolidation fell back; skipping {arm}")
                    append_jsonl(RESULTS, {"ep": ep, "arm": arm,
                                           "n": 0, "success_rate": None,
                                           "fallback": True})
                    continue
                r.memory.save(mem_path)
            ev = r.evaluate(40, ep)
            append_jsonl(RESULTS, record(ep, arm, ev))
            print(f"[ep {ep}] {arm} memory ({len(r.memory.entries)} entries): "
                  f"{ev['success_rate']:.3f}", flush=True)


if __name__ == "__main__":
    main()
