"""Episode loop: attempt -> verify -> distill -> memory update -> consolidate / eval."""

import json
import os
import time

from .llm import make_client
from .memory import MemoryStore
from .prompts import build_attempt_messages, build_distill_messages
from .tasks import billing, countdown, craft, mathqa, sudoku


def _parse_distill(text):
    """Best-effort parse of the distillation JSON; falls back to raw text."""
    text = (text or "").strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(text[start:end + 1])
            etype = str(obj.get("type", "strategy")).lower().strip()
            if etype not in ("strategy", "case", "pitfall"):
                etype = "strategy"
            body = str(obj.get("text", "")).strip()
            if body:
                return etype, body
        except Exception:  # noqa: BLE001 - fall through to raw text
            pass
    return "strategy", text[:300] if text else ""


class Runner:
    def __init__(self, cfg):
        self.cfg = cfg
        self.seed = cfg.get("seed", 7)
        # Evaluation tasks are generated with their own seed key so that runs with
        # different training seeds are compared on the SAME held-out set.
        self.eval_seed = cfg.get("eval_seed", self.seed)
        self.task_cfg = cfg.get("task", {})
        self.mem_cfg = cfg.get("memory", {})
        self.llm_cfg = cfg.get("llm", {})
        self.task_type = self.task_cfg.get("type", "countdown")
        self._pools = {}
        if self.task_type == "math":
            self._pools["train"] = mathqa.load_pool(
                self.task_cfg["train_path"],
                level_min=self.task_cfg.get("level_min"),
                level_max=self.task_cfg.get("level_max"))
            self._pools["eval"] = mathqa.load_pool(
                self.task_cfg["eval_path"],
                level_min=self.task_cfg.get("level_min"),
                level_max=self.task_cfg.get("level_max"))
        self.output_dir = os.path.join(cfg.get("output_dir", "runs"), cfg["run_name"])
        os.makedirs(self.output_dir, exist_ok=True)
        self.client = make_client(cfg)
        self.memory = MemoryStore(self.mem_cfg)
        self.episodes_path = os.path.join(self.output_dir, "episodes.jsonl")
        self.evals_path = os.path.join(self.output_dir, "evals.jsonl")
        self.consolidation_path = os.path.join(self.output_dir, "consolidation.jsonl")
        self.state_path = os.path.join(self.output_dir, "state.json")
        self.memory_dir = os.path.join(self.output_dir, "memory_snapshots")
        self.ep_done = 0
        with open(os.path.join(self.output_dir, "config.json"), "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)

    # -- helpers -------------------------------------------------------
    def _make_task(self, idx, seed_key=None):
        seed_key = str(self.seed if seed_key is None else seed_key)
        if self.task_type == "math":
            return mathqa.sample_task(self._pools["train"], seed_key, idx)
        t = self.task_cfg
        if self.task_type == "billing":
            return billing.generate_task(seed_key=seed_key, idx=idx)
        if self.task_type == "sudoku":
            return sudoku.generate_task(
                seed_key=seed_key, idx=idx,
                size=t.get("size", 9), givens=t.get("givens", 40),
                easy_givens=t.get("easy_givens"),
                hard_givens=t.get("hard_givens"),
                easy_ratio=t.get("easy_ratio", 0.0))
        if self.task_type == "craft":
            return craft.generate_task(
                seed_key=seed_key, idx=idx,
                depth_weights=t.get("depth_weights"))
        return countdown.generate_task(
            seed_key=seed_key,
            idx=idx,
            num_values=t.get("num_values", 4),
            value_min=t.get("value_min", 1),
            value_max=t.get("value_max", 12),
            target_min=t.get("target_min", 10),
            target_max=t.get("target_max", 120),
        )

    def _eval_tasks(self, n):
        if self.task_type == "math":
            return mathqa.eval_tasks(self._pools["eval"], n)
        return [self._make_task(10_000 + i, seed_key=self.eval_seed)
                for i in range(n)]

    def _verify(self, task, text):
        if self.task_type == "math":
            return mathqa.verify(task, text)
        if self.task_type == "billing":
            return billing.verify(task, text)
        if self.task_type == "sudoku":
            return sudoku.verify(task, text)
        if self.task_type == "craft":
            return craft.verify(task, text)
        return countdown.verify(task, text)

    def _append_jsonl(self, path, obj):
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")

    def _save_state(self, ep):
        self.memory.save(os.path.join(self.output_dir, "memory_state.json"))
        with open(self.state_path, "w", encoding="utf-8") as f:
            json.dump({"ep_done": ep, "usage": self.client.usage}, f)

    def _load_state(self):
        if not os.path.exists(self.state_path):
            return False
        with open(self.state_path, encoding="utf-8") as f:
            state = json.load(f)
        self.ep_done = state.get("ep_done", 0)
        mem_file = os.path.join(self.output_dir, "memory_state.json")
        if os.path.exists(mem_file):
            with open(mem_file, encoding="utf-8") as f:
                self.memory.load_dict(json.load(f))
        for k, v in state.get("usage", {}).items():
            self.client.usage[k] = v
        return True

    def _attempt(self, task, temperature):
        mems = []
        if self.mem_cfg.get("enabled", True):
            mems = self.memory.retrieve(
                task.prompt_block(),
                self.mem_cfg.get("retrieve_k", 6),
                self.mem_cfg.get("token_budget", 900),
            )
        messages = build_attempt_messages(task, mems,
                                          system=getattr(task, "system", None))
        t0 = time.time()
        text, _usage = self.client.chat(
            messages,
            temperature=temperature,
            max_tokens=self.llm_cfg.get("max_tokens", 1024),
            meta={"kind": "attempt"},
        )
        return text, mems, time.time() - t0

    # -- main loop -------------------------------------------------------
    def run(self):
        if self._load_state():
            print(f"[runner] resumed at episode {self.ep_done}")
        total = self.cfg.get("episodes", 200)
        eval_every = self.cfg.get("eval_every", 40)
        eval_size = self.cfg.get("eval_size", 50)
        cons_every = self.mem_cfg.get("consolidate_every", 20)
        for ep in range(self.ep_done + 1, total + 1):
            task = self._make_task(ep)
            text, mems, latency = self._attempt(
                task, self.llm_cfg.get("temperature", 0.7))
            ok, reason, expr = self._verify(task, text)
            mem_ids = [m["id"] for m in mems]
            self.memory.update_on_outcome(mem_ids, ok)
            new_entry = None
            if self.mem_cfg.get("enabled", True):
                if (ok and self.mem_cfg.get("distill_success", True)) or \
                        (not ok and self.mem_cfg.get("distill_failure", True)):
                    kind = "distill_success" if ok else "distill_failure"
                    dmsgs = build_distill_messages(task, text, ok, reason, mems)
                    dtext, _u = self.client.chat(
                        dmsgs, temperature=0.3, max_tokens=1000,
                        meta={"kind": kind})
                    etype, body = _parse_distill(dtext)
                    new_entry = self.memory.add(etype, body, ep)
            record = {
                "ep": ep,
                "task": {"id": task.task_id,
                         "numbers": getattr(task, "numbers", None),
                         "target": getattr(task, "target", None),
                         "solution": getattr(task, "solution", None),
                         "problem": (getattr(task, "problem", None) or "")[:400]},
                "success": ok,
                "reason": reason,
                "expr": expr,
                "context_ids": mem_ids,
                "new_entry_id": new_entry,
                "output": text[-800:],
                "latency_s": round(latency, 2),
                "tokens": dict(self.client.usage),
            }
            self._append_jsonl(self.episodes_path, record)
            tag = "OK  " if ok else "FAIL"
            print(f"[ep {ep:04d}] {tag} ({reason[:60]}) | "
                  f"ctx={len(mem_ids)} | mem={len(self.memory.entries)}")
            if ep % cons_every == 0:
                mode = self.mem_cfg.get("consolidate_mode", "rule")
                log = None
                if mode == "llm":
                    log = self._llm_consolidate(ep)
                if log is None:
                    log = self.memory.consolidate(ep)
                self.memory.snapshot(self.memory_dir, ep)
                self._append_jsonl(self.consolidation_path, log)
                print(f"[consolidate] {log}")
            if ep % eval_every == 0 or ep == total:
                ev = self.evaluate(eval_size, ep)
                self._append_jsonl(self.evals_path, ev)
                print(f"[eval @ {ep}] success={ev['success_rate']:.3f} "
                      f"on {ev['n']} tasks")
            self._save_state(ep)
        summary = {
            "run": self.cfg["run_name"],
            "episodes": total,
            "usage": dict(self.client.usage),
            "memory_entries": len(self.memory.entries),
        }
        with open(os.path.join(self.output_dir, "summary.json"),
                  "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=1)
        print(f"[done] {summary}")

    def _llm_consolidate(self, ep, max_entries=16):
        """LLM-driven memory consolidation: merge duplicates, resolve conflicts,
        keep exact numbers verbatim. Returns a log dict, or None to fall back."""
        entries = sorted(self.memory.entries,
                         key=lambda e: self.memory.fitness(e), reverse=True)[:60]
        if len(entries) < 4:
            return None
        before = len(self.memory.entries)
        bullets = "\n".join(f"- [{e['type']}] {e['text']}" for e in entries)
        prompt = (
            "You are consolidating an experience memory for a task agent.\n"
            f"Below are {len(entries)} notes accumulated from past episodes; they may "
            "be redundant or contradictory.\n"
            f"Produce a canonical memory of at most {max_entries} entries:\n"
            "- merge duplicates and resolve contradictions; trust statements that "
            "match verifier feedback most literally (exact numbers are authoritative);\n"
            "- keep every exact number VERBATIM;\n"
            "- each entry at most two sentences.\n"
            'Output exactly one JSON array, e.g. [{"type": "strategy", "text": "..."}], '
            "with types in {strategy, case, pitfall}, and nothing else.\n\n"
            f"Notes:\n{bullets}"
        )
        try:
            text, _u = self.client.chat(
                [{"role": "user", "content": prompt}],
                temperature=0.2, max_tokens=1600, meta={"kind": "consolidate"})
        except Exception:  # noqa: BLE001 - fall back to rule-based consolidation
            return None
        start, end = text.find("["), text.rfind("]")
        if start == -1 or end <= start:
            return None
        try:
            items = json.loads(text[start:end + 1])
        except Exception:  # noqa: BLE001
            return None
        clean = []
        for it in items:
            if not isinstance(it, dict):
                continue
            etype = str(it.get("type", "strategy")).lower().strip()
            if etype not in ("strategy", "case", "pitfall"):
                etype = "strategy"
            body = str(it.get("text", "")).strip()
            if body:
                clean.append((etype, body))
        if not clean:
            return None
        self.memory.entries = []
        self.memory._vec_cache = {}
        for etype, body in clean[:max_entries]:
            self.memory.add(etype, body, ep)
        return {"ep": ep, "mode": "llm", "before": before,
                "after": len(self.memory.entries),
                "merged": max(0, before - len(clean))}

    def evaluate(self, n, ep):
        """Held-out evaluation with the current memory, frozen (no memory updates)."""
        tasks = self._eval_tasks(n)
        wins = 0
        t0 = time.time()
        details = []
        for task in tasks:
            text, _mems, _lat = self._attempt(task, temperature=0.0)
            ok, reason, expr = self._verify(task, text)
            wins += int(ok)
            details.append({"id": task.task_id, "success": ok,
                            "expr": expr, "reason": reason})
        return {
            "ep": ep,
            "n": len(tasks),
            "success_rate": wins / max(1, len(tasks)),
            "latency_s": round(time.time() - t0, 1),
            "details": details,
        }
