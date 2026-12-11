"""Plancraft (COLM 2025) experiment: distilled memory vs oracle recipe retrieval.

Design
------
Phase A (training episodes): the agent has the oracle search tool
("search: <item>" -> recipe text). EMSE memory distills reusable recipe facts /
strategies from every episode (success or failure).

Phase B (evaluation, fixed val.small subset): the search tool is REMOVED. Three
conditions are compared:
  1. no-memory      : plain agent, no search, no memory   (baseline)
  2. memory         : plain agent, no search, distilled memory injected
  3. oracle-rag     : search tool available, no memory    (ceiling)

Usage (sandbox, from project root; run in chunks, everything resumes):
    python scripts/plancraft_experiment.py --phase train --episodes 60
    python scripts/plancraft_experiment.py --phase eval --n 30
"""

import argparse
import json
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from plancraft.simple import get_plancraft_examples, PlancraftGymWrapper
from plancraft.environment import (
    MoveActionHandler,
    SmeltActionHandler,
    ImpossibleActionHandler,
    GoldSearchActionHandler,
)
from plancraft.environment.prompts import get_system_prompt

from emse.llm import make_client
from emse.loop import _parse_distill
from emse.memory import MemoryStore
from emse.prompts import build_distill_messages  # noqa: F401 (kept for reference)

OUT_DIR = os.path.join(ROOT, "runs", "plancraft")
MEM_PATH = os.path.join(OUT_DIR, "memory_state.json")
os.makedirs(OUT_DIR, exist_ok=True)

MIN_STEPS, MAX_STEPS = 2, 5  # legacy band (unused after easy-split switch)
MAX_ENV_STEPS = 16


def load_easy(split):
    exs = get_plancraft_examples(split)
    return [e for e in exs
            if e.optimal_path_length is not None
            and int(e.optimal_path_length) == 1
            and not e.impossible]


def load_band(split):
    exs = [e for e in get_plancraft_examples(split)]
    band = [e for e in exs
            if e.optimal_path_length is not None
            and MIN_STEPS <= int(e.optimal_path_length) <= MAX_STEPS
            and not e.impossible]
    return band


def system_content(allow_search):
    handlers = [MoveActionHandler(), SmeltActionHandler(), ImpossibleActionHandler()]
    if allow_search:
        handlers.append(GoldSearchActionHandler())
    sysmsg = get_system_prompt(handlers)
    return sysmsg["content"] if isinstance(sysmsg, dict) else str(sysmsg)


def run_episode(client, example, memory_notes, allow_search, llm_cfg):
    handlers = [MoveActionHandler(), SmeltActionHandler(), ImpossibleActionHandler()]
    if allow_search:
        handlers.append(GoldSearchActionHandler())
    wrapper = PlancraftGymWrapper(example, actions=handlers,
                                  max_steps=MAX_ENV_STEPS, use_text_inventory=True)
    obs, _r, term, trunc, info = wrapper.step()
    system = system_content(allow_search)
    history, search_log = [], []
    inventory_text = obs.get("text", "")
    steps = 0
    while not (term or trunc) and steps < MAX_ENV_STEPS:
        notes = ""
        if memory_notes:
            notes = ("Experience notes from previous tasks "
                     "(use only if relevant):\n" +
                     "\n".join(f"- {t}" for t in memory_notes))
        recipes = ""
        if search_log:
            recipes = "Recipe results so far:\n" + "\n".join(search_log[-3:]) + "\n\n"
        user = (f"Current task and inventory:\n{inventory_text}\n\n"
                f"{recipes}{notes}\n\n"
                "Output exactly one action line for the next step, nothing else. "
                "Use slot labels exactly as shown in the inventory (e.g. [I19]).")
        try:
            action, _u = client.chat(
                [{"role": "system", "content": system},
                 {"role": "user", "content": user}],
                temperature=0.0,
                max_tokens=llm_cfg.get("max_tokens", 128),
                meta={"kind": "attempt"},
            )
        except Exception as exc:  # noqa: BLE001
            return False, history, search_log, f"llm_error: {exc}"
        action = (action or "").strip().splitlines()[0][:200] if action else ""
        history.append(action)
        obs, _r, term, trunc, info = wrapper.step(action)
        new_text = obs.get("text", "") or ""
        if new_text.startswith("Recipes to craft") or new_text.startswith("No recipe"):
            search_log.append(new_text.strip())
        elif "inventory:" in new_text or new_text.startswith("Craft an item"):
            inventory_text = new_text
        steps += 1
    return wrapper.success, history, search_log, info.get("reason", "?")


def distill_episode(client, example, history, search_log, success, llm_cfg):
    traj = "\n".join(history[-12:]) or "(no actions)"
    searches = "\n".join(search_log[-6:]) or "(none)"
    user = (
        f"Task: craft {example.target} from a Minecraft inventory.\n\n"
        f"Actions taken:\n{traj}\n\n"
        f"Recipe searches made:\n{searches}\n\n"
        f"Outcome: {'SUCCESS' if success else 'FAILURE'}.\n\n"
        "Extract ONE reusable lesson for future tasks. Return exactly one JSON "
        'object: {"type": "strategy" | "case" | "pitfall", "text": "..."}. '
        "The text must be at most two sentences. Recipe facts (e.g. "
        "'quartz is smelted from nether_quartz_ore') and grid-placement rules "
        "are the most valuable lessons."
    )
    try:
        text, _u = client.chat(
            [{"role": "user", "content": user}],
            temperature=0.3, max_tokens=1000, meta={"kind": "distill"})
        return _parse_distill(text)
    except Exception:  # noqa: BLE001
        return "strategy", ""


def eval_examples(n):
    band = load_easy("val.small.easy")
    band.sort(key=lambda e: e.id)
    return band[:n]


def train_examples(n, seed=7):
    band = load_easy("train")
    band.sort(key=lambda e: e.id)
    rng = random.Random(seed)
    rng.shuffle(band)
    return band[:n]


def append_jsonl(path, obj):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["train", "eval"], required=True)
    ap.add_argument("--episodes", type=int, default=60)
    ap.add_argument("--n", type=int, default=30)
    args = ap.parse_args()

    cfg = json.load(open(os.path.join(ROOT, "configs", "pilot_billing.json")))
    llm_cfg = cfg["llm"]
    llm_cfg["max_tokens"] = 128
    client = make_client(cfg)

    mem = MemoryStore({"retrieve_mode": "top_fitness"})
    if os.path.exists(MEM_PATH):
        mem.load_dict(json.load(open(MEM_PATH)))

    if args.phase == "train":
        examples = train_examples(args.episodes)
        log_path = os.path.join(OUT_DIR, "train_episodes.jsonl")
        done = set()
        if os.path.exists(log_path):
            done = {json.loads(l)["id"] for l in open(log_path)}
        for i, ex in enumerate(examples, 1):
            if ex.id in done:
                continue
            notes = [e["text"] for e in mem.retrieve(ex.target, 6, 800)]
            ok, hist, searches, reason = run_episode(
                client, ex, notes, allow_search=True, llm_cfg=llm_cfg)
            etype, body = distill_episode(
                client, ex, hist, searches, ok, llm_cfg)
            if body:
                mem.add(etype, body, i)
            append_jsonl(log_path, {
                "id": ex.id, "target": ex.target, "success": ok,
                "steps": len(hist), "reason": reason,
                "n_search": len(searches), "mem_entries": len(mem.entries),
            })
            mem.save(MEM_PATH)
            print(f"[train {i}/{len(examples)}] {ex.id} {ex.target}: "
                  f"{'OK' if ok else 'FAIL'} steps={len(hist)} mem={len(mem.entries)}",
                  flush=True)

    else:
        examples = eval_examples(300)
        log_path = os.path.join(OUT_DIR, "eval_episodes.jsonl")
        done = set()
        if os.path.exists(log_path):
            for l in open(log_path):
                r = json.loads(l)
                done.add((r["condition"], r["id"]))
        conditions = ["no_memory", "memory", "oracle_rag"]
        for cond in conditions:
            for ex in examples:
                if (cond, ex.id) in done:
                    continue
                if cond == "memory":
                    notes = [e["text"] for e in mem.retrieve(ex.target, 8, 1000)]
                else:
                    notes = []
                ok, hist, searches, reason = run_episode(
                    client, ex, notes,
                    allow_search=(cond == "oracle_rag"), llm_cfg=llm_cfg)
                append_jsonl(log_path, {
                    "condition": cond, "id": ex.id, "target": ex.target,
                    "success": ok, "steps": len(hist), "reason": reason,
                })
                print(f"[eval {cond}] {ex.id} {ex.target}: "
                      f"{'OK' if ok else 'FAIL'} steps={len(hist)}", flush=True)
                # stop early per condition once we have args.n results
                n_done = sum(1 for l in open(log_path)
                             if json.loads(l)["condition"] == cond)
                if n_done >= args.n:
                    break

        counts = {}
        for l in open(log_path):
            r = json.loads(l)
            key = r["condition"]
            counts.setdefault(key, [0, 0])
            counts[key][0] += int(r["success"])
            counts[key][1] += 1
        print("\n=== summary ===")
        for cond, (w, t) in sorted(counts.items()):
            print(f"{cond:12s}: {w}/{t} = {w / t:.2f}")


if __name__ == "__main__":
    main()
