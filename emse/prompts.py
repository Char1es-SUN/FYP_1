"""Prompt templates: attempt, success distillation, failure diagnosis."""

ATTEMPT_SYSTEM = (
    "You are a careful puzzle solver. You will be given a Countdown puzzle: several "
    "numbers and a target. Using each number exactly once, and only the operations "
    "+, -, *, / and parentheses, reach the target. "
    "Keep your reasoning under 60 words, then end with a final line exactly in the "
    "form:\n"
    "Answer: <expression>\n"
    "Every given number must appear exactly once in the expression, and the expression "
    "must evaluate exactly to the target. If you cannot find a solution, still output "
    "your best expression."
)


def build_attempt_messages(task, memories, system=None):
    parts = [task.prompt_block()]
    if memories:
        lines = ["Relevant experience from previous episodes (use only if helpful):"]
        for i, m in enumerate(memories, 1):
            lines.append(f"[{i}] ({m['type']}) {m['text']}")
        parts.append("\n".join(lines))
    return [
        {"role": "system", "content": system or ATTEMPT_SYSTEM},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


DISTILL_SUCCESS_SYSTEM = (
    "You extract reusable lessons from a successfully solved puzzle. "
    'Return exactly one JSON object: {"type": "strategy" | "case" | "pitfall", '
    '"text": "..."}. The text must be at most two sentences. Use "strategy" for a '
    'general reusable rule, "case" for a concrete worked example worth remembering, '
    'and "pitfall" for a warning. Copy any numbers exactly as given; they are '
    "authoritative."
)

DISTILL_FAILURE_SYSTEM = (
    "You diagnose mistakes in a failed puzzle attempt. "
    'Return exactly one JSON object: {"type": "strategy" | "case" | "pitfall", '
    '"text": "..."}. The text must be at most two sentences and must state the '
    "concrete lesson that would help avoid this exact mistake in the future. "
    "Copy any numbers exactly as given; they are authoritative."
)


def _trim(text, limit=1500):
    text = text or ""
    return text if len(text) <= limit else text[-limit:]


def build_distill_messages(task, output_text, ok, reason, memories_used):
    if ok:
        system = DISTILL_SUCCESS_SYSTEM
        verdict = "The attempt was verified correct."
    else:
        system = DISTILL_FAILURE_SYSTEM
        verdict = f"The attempt failed. Verifier feedback: {reason}"
    used = "; ".join(f"({m['type']}) {m['text']}" for m in memories_used) or "(none)"
    user = (
        f"{task.prompt_block()}\n\n"
        f"The solver's response:\n{_trim(output_text)}\n\n"
        f"{verdict}\n\n"
        f"Experience entries that were in context: {used}\n\n"
        "Now return the single JSON object."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
