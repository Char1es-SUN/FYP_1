"""Crafting world task: a Minecraft-style recipe world (TextCraft / AWM lineage).

The agent starts with an empty inventory every episode. Recipes are hidden; the
agent discovers them through execution feedback ("cannot craft torch: missing
coal"). Recipes are *world knowledge*: they recur across goals, so distilled
memory from earlier episodes should transfer to held-out goals that share
sub-recipes. This is the knowledge-acquisition setting where context-driven
self-evolution is mechanistically expected to work.

Actions (one plan per attempt, ';' or newline separated):
    get <resource>      collect a base resource
    craft <item>        consume ingredients, produce item

Difficulty: goal depth (recipe tree depth 2-4 by weighted sampling).
"""

import random
import re
from collections import Counter
from dataclasses import dataclass

BASE = ["wood", "stone", "iron_ore", "coal", "sand", "clay", "wheat"]

RECIPES = {
    "plank": {"wood": 1},
    "clay_brick": {"clay": 1},
    "stone_block": {"stone": 1},
    "stick": {"plank": 1},
    "iron_ingot": {"iron_ore": 1, "coal": 1},
    "glass": {"sand": 1, "coal": 1},
    "bread": {"wheat": 2},
    "torch": {"stick": 1, "coal": 1},
    "furnace": {"stone_block": 2},
    "window": {"glass": 1, "stick": 1},
    "stone_pickaxe": {"stick": 1, "stone_block": 1},
    "iron_pickaxe": {"stick": 1, "iron_ingot": 1},
    "lantern": {"torch": 1, "iron_ingot": 1},
    "bookshelf": {"plank": 3, "stick": 1},
    "oven": {"furnace": 1, "clay_brick": 1},
    "iron_sword": {"stick": 1, "iron_ingot": 2},
    "enchanted_book": {"bookshelf": 1, "glass": 1},
    "beacon": {"glass": 3, "iron_ingot": 2},
}


def _depth(item, cache=None):
    if cache is None:
        cache = {}
    if item in cache:
        return cache[item]
    if item in BASE:
        cache[item] = 0
        return 0
    recipe = RECIPES[item]
    d = 1 + max(_depth(k, cache) for k in recipe)
    cache[item] = d
    return d


DEPTHS = {item: _depth(item) for item in RECIPES}


def min_steps(item):
    """Minimal number of actions (gets + crafts) to produce one item from scratch."""
    if item in BASE:
        return 1
    return sum(min_steps(k) * n for k, n in RECIPES[item].items()) + 1


SYSTEM_PROMPT_TEMPLATE = (
    "You are an agent in a crafting world. Your goal is given below. Recipes are "
    "unknown at first: you discover them from execution feedback, and experience "
    "notes from previous episodes may contain discovered recipes — rely on them. "
    "Base resources can be gathered with 'get <resource>'. Items are produced with "
    "'craft <item>'. Each craft consumes its ingredients exactly. You may craft "
    "intermediate items and reuse them in later crafts.\n"
    "Output the complete action sequence on a single line in the form:\n"
    "Answer: get wood; craft plank; craft stick; ...\n"
    "Use only ';' separated actions, nothing else after the Answer line."
)


@dataclass
class CraftTask:
    task_id: str
    goal: str
    depth: int
    system: str

    @property
    def max_steps(self) -> int:
        return min_steps(self.goal) + 4

    def prompt_block(self) -> str:
        base = ", ".join(BASE)
        return (
            f"Goal: craft {self.goal}.\n"
            f"Base resources (obtainable with 'get'): {base}.\n"
            f"You have at most {self.max_steps} actions. Start with an empty inventory."
        )


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

def generate_task(seed_key, idx, depth_weights=None):
    """Deterministic goal draw; depth_weights like {"2": 0.3, "3": 0.4, "4": 0.3}."""
    rng = random.Random(f"craft:{seed_key}:{idx}")
    weights = depth_weights or {"2": 0.3, "3": 0.4, "4": 0.3}
    depths = sorted(int(d) for d in weights)
    probs = [float(weights[str(d)]) for d in depths]
    total = sum(probs)
    picks = [d for d in DEPTHS if DEPTHS[d] in depths]
    r = rng.random() * total
    acc = 0.0
    chosen_depth = depths[-1]
    for d, p in zip(depths, probs):
        acc += p
        if r <= acc:
            chosen_depth = d
            break
    candidates = sorted(item for item in RECIPES if DEPTHS[item] == chosen_depth)
    goal = rng.choice(candidates)
    return CraftTask(task_id=f"cr-{seed_key}-{idx}", goal=goal,
                     depth=chosen_depth, system=SYSTEM_PROMPT_TEMPLATE)


# ---------------------------------------------------------------------------
# Execution / verification
# ---------------------------------------------------------------------------

ACTION_RE = re.compile(r"(get|craft)\s+([a-z_]+)", re.IGNORECASE)
ANSWER_RE = re.compile(r"answer\s*[:：]\s*(.+)", re.IGNORECASE | re.DOTALL)


def parse_actions(text):
    text = text or ""
    m = ANSWER_RE.findall(text)
    segment = m[-1] if m else text
    return [(verb.lower(), item.lower()) for verb, item in ACTION_RE.findall(segment)]


def _fmt_counter(c):
    return ", ".join(f"{k} x{v}" if v > 1 else k for k, v in sorted(c.items()))


def execute(task, actions):
    """Run the action list; return (success, feedback, n_steps)."""
    inv = Counter()
    used_recipes = []
    if not actions:
        return False, "format_error: no actions found (expected 'Answer: get x; craft y; ...')", 0
    for step, (verb, item) in enumerate(actions, 1):
        if step > task.max_steps:
            return (False,
                    f"too many steps: exceeded the {task.max_steps}-action limit before "
                    f"crafting {task.goal}", step)
        if verb == "get":
            if item not in BASE:
                return False, (f"step {step}: cannot get '{item}': only base resources "
                               f"({', '.join(BASE)}) can be gathered"), step
            inv[item] += 1
        else:  # craft
            recipe = RECIPES.get(item)
            if recipe is None:
                return False, (f"step {step}: cannot craft '{item}': not a valid item"), step
            need = Counter(recipe)
            missing = {k: v - inv[k] for k, v in need.items() if v > inv[k]}
            if missing:
                return (False,
                        f"step {step}: cannot craft '{item}': missing "
                        f"{_fmt_counter(missing)} (inventory: "
                        f"{_fmt_counter(inv) or 'empty'})", step)
            inv.subtract(need)
            inv[item] += 1
            used_recipes.append(f"{item} = {_fmt_counter(need)}")
            if item == task.goal:
                return (True,
                        "correct. recipes used: " + "; ".join(used_recipes), step)
    return (False,
            f"goal not crafted: ran out of actions without producing '{task.goal}' "
            f"(inventory: {_fmt_counter(inv) or 'empty'})", len(actions))


def verify(task, output_text):
    actions = parse_actions(output_text)
    ok, feedback, n_steps = execute(task, actions)
    parsed = "; ".join(f"{v} {i}" for v, i in actions) or None
    return ok, feedback, parsed
