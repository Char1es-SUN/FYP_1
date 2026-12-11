"""Countdown task: constructive generation, prompt text, reference solver, rule verifier.

A Countdown instance gives several numbers and a target. The solver must use each
number exactly once, with + - * / and parentheses, to reach the target.

Generation is constructive: numbers are combined with random operations first, and
the resulting integer becomes the target, so every generated task is guaranteed
solvable. Difficulty is controlled via value range and target range.
"""

import random
import re
from dataclasses import dataclass
from fractions import Fraction

OPS = ["+", "-", "*", "/"]


@dataclass
class CountdownTask:
    task_id: str
    numbers: list
    target: int
    solution: str = ""

    def prompt_block(self) -> str:
        nums = ", ".join(str(n) for n in self.numbers)
        return (
            f"Numbers: {nums}\n"
            f"Target: {self.target}\n"
            "Use each number exactly once with +, -, *, / and parentheses "
            "to reach the target."
        )


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

def _combine(a, b, op):
    (v1, e1), (v2, e2) = a, b
    if op == "+":
        return v1 + v2, f"({e1} + {e2})"
    if op == "-":
        return v1 - v2, f"({e1} - {e2})"
    if op == "*":
        return v1 * v2, f"({e1} * {e2})"
    if v2 == 0:
        return None
    return v1 / v2, f"({e1} / {e2})"


def _random_solution(rng, numbers):
    """Combine all numbers in a random order with random ops; return (value, expr)."""
    items = [(Fraction(n), str(n)) for n in numbers]
    while len(items) > 1:
        i, j = rng.sample(range(len(items)), 2)
        if rng.random() < 0.5:
            i, j = j, i
        pair = _combine(items[i], items[j], rng.choice(OPS))
        if pair is None:
            continue
        items = [items[k] for k in range(len(items)) if k not in (i, j)]
        items.append(pair)
    return items[0]


def generate_task(seed_key, idx, num_values=4, value_min=1, value_max=12,
                  target_min=10, target_max=120, max_attempts=500):
    """Deterministically generate task #idx for a given seed key."""
    rng = random.Random(f"{seed_key}:{idx}")
    for _ in range(max_attempts):
        numbers = [rng.randint(value_min, value_max) for _ in range(num_values)]
        val, expr = _random_solution(rng, numbers)
        if val.denominator != 1:
            continue
        target = int(val)
        if not (target_min <= target <= target_max):
            continue
        if target in numbers:
            continue
        return CountdownTask(
            task_id=f"cd-{seed_key}-{idx}",
            numbers=numbers,
            target=target,
            solution=expr,
        )
    raise RuntimeError("failed to generate a solvable Countdown task")


# ---------------------------------------------------------------------------
# Reference solver (brute force over pairwise combinations)
# ---------------------------------------------------------------------------

def solve(numbers, target):
    """Return an expression string reaching the target, or None."""
    target = Fraction(target)
    items = [(Fraction(n), str(n)) for n in numbers]

    def rec(cur):
        if len(cur) == 1:
            v, e = cur[0]
            return e if v == target else None
        n = len(cur)
        for i in range(n):
            for j in range(i + 1, n):
                rest = [cur[k] for k in range(n) if k != i and k != j]
                a, b = cur[i], cur[j]
                cands = [
                    (a[0] + b[0], f"({a[1]} + {b[1]})"),
                    (a[0] - b[0], f"({a[1]} - {b[1]})"),
                    (b[0] - a[0], f"({b[1]} - {a[1]})"),
                    (a[0] * b[0], f"({a[1]} * {b[1]})"),
                ]
                if b[0] != 0:
                    cands.append((a[0] / b[0], f"({a[1]} / {b[1]})"))
                if a[0] != 0:
                    cands.append((b[0] / a[0], f"({b[1]} / {a[1]})"))
                for v, e in cands:
                    found = rec(rest + [(v, e)])
                    if found:
                        return found
        return None

    return rec(items)


# ---------------------------------------------------------------------------
# Verification (rule-based, no LLM judge)
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"\d+|[-+*/()]")
ALLOWED_RE = re.compile(r"^[\d+\-*/(). ]+$")
ANSWER_RE = re.compile(r"answer\s*[:：]\s*(.+)", re.IGNORECASE)
_UNICODE_OPS = str.maketrans({
    "×": "*", "÷": "/", "−": "-", "–": "-", "—": "-",
    "（": "(", "）": ")", "＋": "+", "－": "-", "＊": "*", "／": "/",
})


def eval_expression(expr):
    """Evaluate a parenthesized arithmetic expression exactly (with Fractions)."""
    tokens = _TOKEN_RE.findall(expr)
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def parse_expr():
        nonlocal pos
        val = parse_term()
        while peek() in ("+", "-"):
            op = tokens[pos]
            pos += 1
            rhs = parse_term()
            val = val + rhs if op == "+" else val - rhs
        return val

    def parse_term():
        nonlocal pos
        val = parse_factor()
        while peek() in ("*", "/"):
            op = tokens[pos]
            pos += 1
            rhs = parse_factor()
            if op == "*":
                val = val * rhs
            else:
                if rhs == 0:
                    raise ZeroDivisionError("division by zero")
                val = val / rhs
        return val

    def parse_factor():
        nonlocal pos
        tok = peek()
        if tok == "(":
            pos += 1
            val = parse_expr()
            if peek() != ")":
                raise ValueError("missing ')'")
            pos += 1
            return val
        if tok is not None and tok.isdigit():
            pos += 1
            return Fraction(int(tok))
        raise ValueError(f"unexpected token: {tok!r}")

    val = parse_expr()
    if pos != len(tokens):
        raise ValueError("trailing tokens")
    return val


def extract_expression(text):
    """Pull the final answer expression out of the model output."""
    text = (text or "").translate(_UNICODE_OPS)
    candidates = []
    matches = ANSWER_RE.findall(text)
    if matches:
        candidates.append(matches[-1])
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if lines:
        candidates.append(lines[-1])
    for cand in candidates:
        cand = cand.strip().strip("`*_").strip().rstrip("。.*")
        cand = re.sub(r"^(?:\*{0,2}answer\*{0,2}\s*[:：]?|=\s*)", "",
                      cand, flags=re.IGNORECASE).strip()
        cand = cand.strip("`*_").strip()
        if ALLOWED_RE.match(cand) and re.search(r"\d", cand):
            return cand
    return None


def verify(task, output_text):
    """Check the answer against the instance; return (ok, reason, parsed_expression)."""
    expr = extract_expression(output_text)
    if expr is None:
        return False, "format_error: no valid expression found", None
    used = [int(x) for x in re.findall(r"\d+", expr)]
    if sorted(used) != sorted(task.numbers):
        return (False,
                f"wrong_numbers: used {sorted(used)}, expected {sorted(task.numbers)}",
                expr)
    try:
        value = eval_expression(expr)
    except ZeroDivisionError:
        return False, "division_by_zero", expr
    except ValueError as exc:
        return False, f"parse_error: {exc}", expr
    if value != task.target:
        return (False,
                f"wrong_value: expression equals {value}, target is {task.target}",
                expr)
    return True, "correct", expr
