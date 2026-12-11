"""MATH-style word problems: loader, canonical answer normalization, verifier.

Pools
-----
- train pool: JSONL items used to draw episodes (MATH train split, or any held-out
  subset). Item fields: either MATH format {"problem", "solution", "answer", "level",
  "subject"} or GSM8K format {"question", "answer": "... #### 42"}.
- eval pool: JSONL items in MATH format (e.g. MATH-500). Evaluation uses the first
  `n` filtered items, so the eval set is fixed and reproducible.

Only items whose reference answer canonicalizes to an exact rational (integer,
decimal, or simple fraction) are kept. This trades coverage for a rule-based,
judge-free verifier: answers are compared as exact Fractions.
"""

import json
import random
import re
from dataclasses import dataclass, field
from fractions import Fraction

SYSTEM_PROMPT = (
    "You are a careful math problem solver. Solve the problem step by step. "
    "Keep your reasoning under 120 words, then end with a final line exactly in the "
    "form:\n"
    "Answer: <final answer>\n"
    "The final answer must be a number: an integer, a decimal, or a simple fraction "
    "like 3/4. Do not include units, spaces, or LaTeX commands."
)

_UNICODE = str.maketrans({
    "×": "*", "÷": "/", "−": "-", "–": "-", "—": "-", "＋": "+", "－": "-",
    "％": "%", "，": ",",
})
ANSWER_RE = re.compile(r"answer\s*[:：]\s*(.+)", re.IGNORECASE)


@dataclass
class MathTask:
    task_id: str
    problem: str
    answer: str  # canonical reference answer string (e.g. "3/4")
    answer_value: object  # Fraction
    meta: dict = field(default_factory=dict)
    system: str = SYSTEM_PROMPT

    def prompt_block(self) -> str:
        return f"Problem: {self.problem}"


# ---------------------------------------------------------------------------
# Answer normalization / parsing
# ---------------------------------------------------------------------------

def normalize_answer(text) -> str:
    s = (text or "").strip().translate(_UNICODE)
    s = s.replace("$", "").replace(" ", "")
    s = re.sub(r"\\boxed\{([^{}]*)\}", r"\1", s)
    s = s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    s = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1/\2", s)
    s = s.replace("\\left", "").replace("\\right", "")
    s = s.replace("{", "").replace("}", "")
    s = s.replace(",", "")
    s = s.rstrip(".")
    if s.startswith("+"):
        s = s[1:]
    return s


def parse_value(text):
    """Parse to an exact Fraction, or None if not a simple number."""
    s = normalize_answer(text)
    if not s:
        return None
    if "/" in s:
        num, _, den = s.partition("/")
        try:
            return Fraction(num) / Fraction(den)
        except (ValueError, ZeroDivisionError):
            return None
    try:
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        return None


# ---------------------------------------------------------------------------
# Pool loading
# ---------------------------------------------------------------------------

def _item_to_dict(item):
    """Unify MATH and GSM8K item formats."""
    if "problem" in item:
        return {
            "problem": item["problem"],
            "answer": item.get("answer", ""),
            "level": item.get("level"),
            "subject": item.get("subject", ""),
        }
    # GSM8K: answer ends with "#### <number>"
    ans = item.get("answer", "")
    m = re.search(r"####\s*([^\n]+)$", ans.strip())
    return {
        "problem": item.get("question", ""),
        "answer": m.group(1).strip() if m else "",
        "level": None,
        "subject": "gsm8k",
    }


def _level_num(level):
    if level is None:
        return None
    m = re.search(r"(\d)", str(level))
    return int(m.group(1)) if m else None


def load_pool(path, level_min=None, level_max=None, require_verifiable=True):
    """Load a JSONL pool, optionally filtering by level and numeric verify-ability."""
    pool = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                item = _item_to_dict(json.loads(line))
            except json.JSONDecodeError:
                continue
            lv = _level_num(item["level"])
            if level_min is not None and (lv is None or lv < level_min):
                continue
            if level_max is not None and (lv is None or lv > level_max):
                continue
            if require_verifiable:
                if parse_value(item["answer"]) is None:
                    continue
            pool.append(item)
    return pool


# ---------------------------------------------------------------------------
# Task construction
# ---------------------------------------------------------------------------

def make_task(item, task_id, idx=None):
    value = parse_value(item["answer"])
    canonical = normalize_answer(item["answer"])
    meta = {"subject": item.get("subject", ""), "level": item.get("level"), "idx": idx}
    return MathTask(task_id=task_id, problem=item["problem"], answer=canonical,
                    answer_value=value, meta=meta)


def sample_task(pool, seed_key, idx):
    """Deterministic training-pool sample for episode #idx."""
    rng = random.Random(f"{seed_key}:{idx}")
    item = pool[rng.randrange(len(pool))]
    return make_task(item, task_id=f"math-{seed_key}-{idx}", idx=idx)


def eval_tasks(pool, n):
    """Fixed evaluation set: the first n items of the (filtered) eval pool."""
    return [make_task(item, task_id=f"math-eval-{i}", idx=i)
            for i, item in enumerate(pool[:n])]


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def extract_answer(text):
    text = (text or "").translate(_UNICODE)
    candidates = []
    matches = ANSWER_RE.findall(text)
    if matches:
        candidates.append(matches[-1])
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if lines:
        candidates.append(lines[-1])
    for raw in candidates:
        cand = raw.strip().strip("`*_ ").strip()
        cand = re.sub(r"^\*{0,2}answer\*{0,2}\s*[:：]?", "", cand,
                      flags=re.IGNORECASE).strip()
        cand = cand.strip("`*_ ").rstrip("。.").strip()
        if cand:
            return cand
    return None


def verify(task, output_text):
    raw = extract_answer(output_text)
    if raw is None:
        return False, "format_error: no answer found", None
    value = parse_value(raw)
    if value is None:
        return False, f"unparseable_answer: {raw[:60]}", raw
    if value != task.answer_value:
        return False, f"wrong_value: got {value}, expected {task.answer_value}", raw
    return True, "correct", raw
