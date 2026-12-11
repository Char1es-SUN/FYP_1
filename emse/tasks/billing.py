"""Enterprise billing: hidden pricing policy learned from verifier feedback.

The pricing policy (paper prices, duplex factor, membership/bulk discounts, weekend
fee, shipping threshold, tax) is deliberately NOT stated in the prompt. Task
instances are orders; the rule verifier checks the final amount to the cent and,
on failure, returns ONE staged hint (a correct intermediate value), rotating across
episodes so different components of the policy become learnable over time.

This is a knowledge-acquisition task family: text experience is exactly the right
kind of memory for it (unlike pure-search puzzles such as Countdown or Sudoku).
"""

import datetime
import random
import re
from dataclasses import dataclass

SYSTEM_PROMPT = (
    "You are an order-billing assistant for an internal print shop. Compute the final "
    "tax-inclusive total price of the order. The shop follows internal pricing "
    "policies that are NOT listed here; use any experience notes provided. "
    "Reason briefly, then end with a final line exactly in the form:\n"
    "Answer: <amount>\n"
    "e.g. Answer: 123.45 (CNY, two decimals)."
)

# --- Hidden policy -----------------------------------------------------------
PAPER = {
    "A4-BW": 0.20,
    "A4-COLOR": 1.50,
    "A3-BW": 0.40,
    "A3-COLOR": 3.00,
}
DUPLEX_FACTOR = 1.8          # double-sided costs 1.8x base (not 2x)
BULK_THRESHOLD = 100         # pages strictly above this get 10% off
BULK_FACTOR = 0.90
MEMBER = {"gold": 0.85, "silver": 0.92, "basic": 1.00}
WEEKEND_FEE = 5.0
FREE_SHIP_THRESHOLD = 50.0   # threshold applies to post-discount subtotal
SHIP_FEE = 6.0
TAX = 0.06

TIERS = ["gold", "silver", "basic"]
TIER_CN = {"gold": "gold member", "silver": "silver member", "basic": "non-member"}

ANSWER_RE = re.compile(r"answer\s*[:：]\s*([-+]?\d+(?:\.\d+)?)", re.IGNORECASE)


@dataclass
class BillingTask:
    task_id: str
    order: dict
    expected: float
    stages: dict
    hint_stage: str
    policy_idx: int = 0
    system: str = SYSTEM_PROMPT

    def prompt_block(self) -> str:
        o = self.order
        return (
            "Order:\n"
            f"- Customer tier: {TIER_CN[o['tier']]}\n"
            f"- Date: {o['date']} ({o['weekday']})\n"
            f"- Paper: {o['paper']}, pages: {o['pages']}\n"
            f"- Duplex: {'yes' if o['duplex'] else 'no'}\n"
            "Compute the final tax-inclusive total price."
        )


# ---------------------------------------------------------------------------
# Rule engine
# ---------------------------------------------------------------------------

def compute(order):
    base = PAPER[order["paper"]] * order["pages"]
    if order["duplex"]:
        base *= DUPLEX_FACTOR
    after_member = base * MEMBER[order["tier"]]
    after_bulk = after_member * (BULK_FACTOR if order["pages"] > BULK_THRESHOLD else 1.0)
    fee = WEEKEND_FEE if order["weekend"] else 0.0
    ship = 0.0 if after_bulk >= FREE_SHIP_THRESHOLD else SHIP_FEE
    subtotal = after_bulk + fee + ship
    total = round(subtotal * (1.0 + TAX), 2)
    return {
        "base": round(base, 2),
        "after_member": round(after_member, 2),
        "after_bulk": round(after_bulk, 2),
        "fee": round(fee, 2),
        "ship": round(ship, 2),
        "subtotal": round(subtotal, 2),
        "total": total,
    }


HINT_TEXT = {
    "member": "Internal-policy hint: the amount after the membership discount "
              "should be {v:.2f}.",
    "bulk": "Internal-policy hint: the amount after the bulk discount should be {v:.2f}.",
    "ship": "Internal-policy hint: the shipping fee for this order is {v:.2f}.",
    "fee": "Internal-policy hint: the weekend surcharge for this order is {v:.2f}.",
    "subtotal": "Internal-policy hint: the pre-tax subtotal should be {v:.2f}.",
}

# Rotating policy facts revealed one per failed attempt: pure reusable knowledge.
POLICY_FACTS = [
    "Policy note: A4 black-and-white printing costs 0.20 per page.",
    "Policy note: A4 color printing costs 1.50 per page.",
    "Policy note: A3 black-and-white printing costs 0.40 per page.",
    "Policy note: A3 color printing costs 3.00 per page.",
    "Policy note: double-sided (duplex) printing multiplies the base cost by 1.8.",
    "Policy note: gold members get a 15% discount (they pay 85%).",
    "Policy note: silver members pay 92% of the base amount.",
    "Policy note: non-members pay full price (no membership discount).",
    "Policy note: orders strictly above 100 pages get an extra 10% off (they pay 90%).",
    "Policy note: weekend orders add a flat 5.00 surcharge.",
    "Policy note: shipping costs 6.00, and is free when the post-discount subtotal "
    "is at least 50.00.",
    "Policy note: a 6% tax is applied to the subtotal (after discounts, surcharge "
    "and shipping).",
]


def _pick_hint_stage(order, idx):
    applicable = ["member", "ship", "subtotal"]
    if order["pages"] > BULK_THRESHOLD:
        applicable.append("bulk")
    if order["weekend"]:
        applicable.append("fee")
    return applicable[idx % len(applicable)]


# ---------------------------------------------------------------------------
# Generation / verification
# ---------------------------------------------------------------------------

def generate_task(seed_key, idx):
    rng = random.Random(f"billing:{seed_key}:{idx}")
    month = rng.randint(1, 12)
    day = rng.randint(1, 28)
    date = datetime.date(2026, month, day)
    order = {
        "tier": rng.choice(TIERS),
        "date": date.isoformat(),
        "weekday": date.strftime("%A"),
        "weekend": date.weekday() >= 5,
        "paper": rng.choice(list(PAPER.keys())),
        "pages": rng.randint(8, 260),
        "duplex": rng.random() < 0.5,
    }
    stages = compute(order)
    hint_stage = _pick_hint_stage(order, idx)
    return BillingTask(task_id=f"bill-{seed_key}-{idx}", order=order,
                       expected=stages["total"], stages=stages,
                       hint_stage=hint_stage,
                       policy_idx=idx % len(POLICY_FACTS))


def extract_answer(text):
    m = ANSWER_RE.findall(text or "")
    if m:
        return m[-1]
    return None


HINT_STAGE_KEY = {
    "member": "after_member",
    "bulk": "after_bulk",
    "ship": "ship",
    "fee": "fee",
    "subtotal": "subtotal",
}


def verify(task, output_text):
    raw = extract_answer(output_text)
    if raw is None:
        return False, "format_error: expected a line 'Answer: <amount>'", None
    try:
        value = float(raw)
    except ValueError:
        return False, f"parse_error: {raw[:40]}", raw
    if abs(value - task.expected) <= 0.011:
        return True, "correct", raw
    fact = POLICY_FACTS[task.policy_idx]
    return False, f"wrong_total: {value:.2f} vs expected. {fact}", raw
