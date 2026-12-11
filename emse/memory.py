"""Structured experience memory: strategy / case / pitfall banks.

- Fitness-weighted retrieval: score = (0.4 + 0.6 * fitness) * (0.3 + 0.7 * similarity)
  where fitness = (times_helped + 1) / (times_retrieved + 2)  (Laplace-smoothed).
  This is the "natural selection over memory entries" mechanism: entries that were
  retrieved and coincided with success keep a high fitness; useless ones fade.
- Consolidation (the "evolution" step): merge near-duplicates, prune weak entries,
  cap capacity. Snapshots allow drawing the memory-evolution figure later.

Similarity uses character bigrams (pure stdlib). Swap in real embeddings later if
needed; the interface stays the same.
"""

import json
import math
import os
import re
from collections import Counter

TOKEN_CHARS = 4  # rough chars-per-token for context budgeting


def _ngrams(text, n=2):
    t = re.sub(r"\s+", " ", (text or "").lower()).strip()
    return Counter(t[i:i + n] for i in range(max(0, len(t) - n + 1)))


def _cosine(c1, c2):
    if not c1 or not c2:
        return 0.0
    common = set(c1) & set(c2)
    if not common:
        return 0.0
    num = sum(c1[k] * c2[k] for k in common)
    d1 = math.sqrt(sum(v * v for v in c1.values()))
    d2 = math.sqrt(sum(v * v for v in c2.values()))
    return num / (d1 * d2) if d1 and d2 else 0.0


class MemoryStore:
    def __init__(self, cfg):
        self.cfg = cfg
        self.entries = []
        self.next_id = 1
        self._vec_cache = {}

    # -- basic ops ---------------------------------------------------
    def fitness(self, entry):
        return (entry["helped"] + 1.0) / (entry["retrieved"] + 2.0)

    def _vec(self, entry):
        key = entry["id"]
        if key not in self._vec_cache:
            self._vec_cache[key] = _ngrams(entry["text"])
        return self._vec_cache[key]

    def add(self, entry_type, text, ep):
        text = re.sub(r"\s+", " ", (text or "")).strip()
        if not text:
            return None
        if len(text) > 400:
            text = text[:400]
        new_vec = _ngrams(text)
        for e in self.entries:
            if e["type"] == entry_type and _cosine(self._vec(e), new_vec) > 0.9:
                e["mentions"] += 1
                return e["id"]
        entry = {
            "id": self.next_id,
            "type": entry_type,
            "text": text,
            "created_ep": ep,
            "retrieved": 0,
            "helped": 0,
            "mentions": 1,
        }
        self.next_id += 1
        self.entries.append(entry)
        self._vec_cache[entry["id"]] = new_vec
        return entry["id"]

    def retrieve(self, query, k, token_budget):
        qv = _ngrams(query)
        mode = self.cfg.get("retrieve_mode", "similarity")
        scored = []
        for e in self.entries:
            if mode == "top_fitness":
                # For tasks whose surface text is nearly identical (e.g. Sudoku
                # boards), similarity is uninformative; inject a ranked playbook.
                score = self.fitness(e)
            else:
                sim = _cosine(qv, self._vec(e))
                score = (0.4 + 0.6 * self.fitness(e)) * (0.3 + 0.7 * sim)
            scored.append((score, e))
        scored.sort(key=lambda x: x[0], reverse=True)
        picked, used_chars = [], 0
        for _score, e in scored:
            if len(picked) >= k:
                break
            cost = len(e["text"]) + 40
            if used_chars + cost > token_budget * TOKEN_CHARS:
                continue
            picked.append(e)
            used_chars += cost
        return picked

    def update_on_outcome(self, entry_ids, success):
        ids = set(entry_ids)
        for e in self.entries:
            if e["id"] in ids:
                e["retrieved"] += 1
                if success:
                    e["helped"] += 1

    def consolidate(self, ep):
        """Merge near-duplicates, prune weak entries, cap capacity."""
        before = len(self.entries)
        merged = 0
        kept = []
        for e in sorted(self.entries, key=lambda x: self.fitness(x), reverse=True):
            duplicate = None
            for f in kept:
                if f["type"] == e["type"] and _cosine(self._vec(f), self._vec(e)) > 0.85:
                    duplicate = f
                    break
            if duplicate is not None:
                duplicate["retrieved"] += e["retrieved"]
                duplicate["helped"] += e["helped"]
                duplicate["mentions"] += e["mentions"]
                merged += 1
            else:
                kept.append(e)
        min_fit = self.cfg.get("prune_min_fitness", 0.25)
        min_ret = self.cfg.get("prune_min_retrieved", 5)
        survivors = [e for e in kept
                     if not (e["retrieved"] >= min_ret and self.fitness(e) < min_fit)]
        pruned = len(kept) - len(survivors)
        max_entries = self.cfg.get("max_entries", 80)
        survivors.sort(key=lambda x: self.fitness(x), reverse=True)
        final = survivors[:max_entries]
        capped = len(survivors) - len(final)
        self.entries = final
        self._vec_cache = {e["id"]: _ngrams(e["text"]) for e in final}
        return {"ep": ep, "before": before, "after": len(final),
                "merged": merged, "pruned": pruned, "capped": capped}

    # -- persistence ---------------------------------------------------
    def to_dict(self):
        return {"next_id": self.next_id, "entries": self.entries}

    def load_dict(self, d):
        self.next_id = d.get("next_id", 1)
        self.entries = d.get("entries", [])
        self._vec_cache = {}

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=1)

    def snapshot(self, dirpath, ep):
        os.makedirs(dirpath, exist_ok=True)
        path = os.path.join(dirpath, f"memory_ep{ep:04d}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=1)
