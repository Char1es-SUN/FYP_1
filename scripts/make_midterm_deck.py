"""Generate the midterm presentation (pptx, 16:9, English) with speaker notes.

Outputs:
  Midterm_Presentation.pptx          13-page main deck
  Midterm_Presentation_Backup.pptx   4-page backup deck for Q&A

Run: python3 scripts/make_midterm_deck.py
"""

import os
import re
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "中期材料")
FIG_BILLING = os.path.join(ROOT, "runs", "pilot_billing_llmcons", "consolidation_comparison.png")
FIG_PLANCRAFT = os.path.join(ROOT, "runs", "plancraft", "plancraft_results.png")

NAVY = RGBColor(0x1B, 0x2A, 0x41)
INK = RGBColor(0x21, 0x25, 0x29)
GRAY = RGBColor(0x6C, 0x75, 0x7D)
LIGHT = RGBColor(0xF4, 0xF6, 0xF8)
CARD = RGBColor(0xE9, 0xED, 0xF2)
RED = RGBColor(0xC0, 0x39, 0x2B)
BLUE = RGBColor(0x24, 0x71, 0xA3)
GREEN = RGBColor(0x0A, 0x7D, 0x63)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALE = RGBColor(0xCA, 0xDC, 0xFC)
MID = RGBColor(0x9A, 0xA7, 0xB8)

FONT = "Arial"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def style_run(run, size, bold=False, color=INK, italic=False):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color


def textbox(slide, x, y, w, h, lines, anchor=MSO_ANCHOR.TOP,
            align=PP_ALIGN.LEFT, spacing=1.12):
    """lines: list of (text, size, bold, color) tuples; empty text = blank line."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    first = True
    for text, size, bold, color in lines:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = align
        p.line_spacing = spacing
        r = p.add_run()
        r.text = text
        style_run(r, size, bold, color)
    return tb


def dark_bg(slide):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = NAVY


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def read_main_notes(path, slide_count):
    """Read only the numbered talk, stopping before time cuts and Q&A."""
    talk = path.read_text(encoding="utf-8").split("\n---\n", 1)[0]
    sections = re.split(r"^## +Slide +(\d+)\b[^\n]*$", talk, flags=re.MULTILINE)
    if list(map(int, sections[1::2])) != list(range(1, slide_count + 1)):
        raise ValueError(f"{path} must contain slides 1 through {slide_count} in order")
    notes = []
    for number, body in enumerate(sections[2::2], 1):
        body = body.strip()
        if not body or re.search(r"^#", body, re.MULTILINE):
            raise ValueError(f"Check the spoken text for slide {number} in {path}")
        notes.append(re.sub(r"\*([^*\n]+)\*", r"\1", body))
    return notes


def card(slide, x, y, w, h, fill=CARD, line=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                 Inches(x), Inches(y), Inches(w), Inches(h))
    shp.adjustments[0] = 0.08
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(1)
    shp.shadow.inherit = False
    return shp


def title(slide, text, sub=None):
    textbox(slide, 0.6, 0.45, 12.1, 0.8, [(text, 28, True, NAVY)])
    if sub:
        textbox(slide, 0.6, 1.18, 12.1, 0.55, [(sub, 14, False, GRAY)])


def page_numbers(presentation, start=1):
    for i, slide in enumerate(presentation.slides, start):
        textbox(slide, 12.35, 7.08, 0.8, 0.3,
                [(str(i), 9, False, MID)], align=PP_ALIGN.RIGHT)


# ---------------------------------------------------------------- slide 1
s = prs.slides.add_slide(BLANK)
dark_bg(s)
textbox(s, 0.9, 1.9, 11.5, 1.9, [
    ("Context-Learning-Driven Self-Evolution", 33, True, WHITE),
    ("of Large Language Models", 33, True, WHITE),
])
textbox(s, 0.9, 4.0, 11.5, 0.6, [("Experience-Memory Self-Evolution: Mechanisms and Applicability Boundaries", 19, False, PALE)])
textbox(s, 0.9, 5.4, 11.5, 0.5, [("Midterm Review   ·   Sun Zhicheng   ·   December 2026", 15, False, MID)])

# ---------------------------------------------------------------- slide 2
s = prs.slides.add_slide(BLANK)
dark_bg(s)
textbox(s, 0.8, 0.9, 12.0, 0.7, [("ONE-SENTENCE CONCLUSION", 18, True, MID)])
textbox(s, 0.8, 1.5, 12.0, 1.4, [("The benefit of experience memory depends on the task bottleneck", 30, True, WHITE)])
textbox(s, 0.8, 2.8, 12.0, 0.5, [("— All claims are scoped to the task families and the single base model tested here", 14, False, MID)])
stats = [
    ("0 → 60–100%", "Billing held-out set: 2 seeds × 2 consolidators (peak 40/40)"),
    ("5 task families", "3 negative controls / saturation studies + 2 knowledge-related tasks"),
    ("Multiple controls", "placebo 0% · trajectory bank 0% · thinking-on 0% · OOD 100%"),
]
for i, (big, small) in enumerate(stats):
    x = 0.9 + i * 4.15
    textbox(s, x, 3.85, 3.95, 0.9, [(big, 34, True, RGBColor(0xE7, 0x4C, 0x3C))])
    textbox(s, x, 4.72, 3.85, 1.1, [(small, 13, False, PALE)])
textbox(s, 0.8, 6.05, 12.0, 0.9, [
    ("On the tested knowledge task, memory lifts success from 0 to 60–100%, matching a facts-only oracle (38/40) at the top;", 13.5, False, MID),
    ("computation-bound tasks show no gain. The two consolidators reverse order across seeds — numeric fidelity is the real hinge.", 13.5, False, MID),
], spacing=1.25)

# ---------------------------------------------------------------- slide 3
s = prs.slides.add_slide(BLANK)
title(s, "Research Questions")
rqs = [
    ("RQ1", "Can it self-evolve?", "Can a frozen-parameter model improve across episodes from in-context experience alone?"),
    ("RQ2", "Which mechanism?", "How much do distillation, retrieval, fitness selection, and consolidation each contribute?"),
    ("RQ3", "Where is the boundary?", "Which tasks and settings are actually worth in-context self-evolution?"),
]
for i, (tag, head, body) in enumerate(rqs):
    x = 0.7 + i * 4.15
    card(s, x, 2.0, 3.8, 3.4)
    textbox(s, x + 0.3, 2.3, 3.2, 0.5, [(tag, 18, True, RED)])
    textbox(s, x + 0.3, 2.85, 3.25, 0.6, [(head, 18.5, True, NAVY)])
    textbox(s, x + 0.3, 3.55, 3.25, 1.7, [(body, 13.5, False, INK)], spacing=1.25)
textbox(s, 0.7, 5.9, 12.0, 0.6, [("Prior work mostly reports end-to-end gains; component-level attribution, controlled task selection, and boundaries under strong models are missing.", 14, False, GRAY)])

# ---------------------------------------------------------------- slide 4 (lit)
s = prs.slides.add_slide(BLANK)
title(s, "Related Work and Positioning",
      sub="Three strands: in-context learning & self-improvement · experience memory (semantic / episodic / procedural) · self-evolving systems and their boundaries")
lit = [
    ("In-context learning", [
        ("ICL: adapt through context, not weights (Brown 2020; survey: Dong 2024)", False),
        ("Self-Refine (2023), Reflexion (2023): feedback-driven improvement", False),
        ("Self-correction without reliable feedback often fails (Huang 2024; Kamoi 2024)", False),
        ("→ Verifier-grounded distillation; weights stay frozen", True),
    ]),
    ("Experience memory & types", [
        ("ExpeL (2024): cross-task insights; AWM (2024): workflows", False),
        ("Voyager (2023): skill library; Memento (2025): case memory", False),
        ("EvolveR (ICML 2026): experience-driven lifecycle", False),
        ("CoALA (TMLR 2024): semantic / episodic / procedural stores", False),
        ("→ Strategy / case / pitfall banks; consolidation edits the stores", True),
    ]),
    ("Self-evolving systems", [
        ("Absolute Zero (2025): verifiable-reward self-play", False),
        ("SEAL (2025): self-generated weight updates", False),
        ("Gao survey (TMLR 2026): when and where to evolve", False),
        ("Compute-bound failures need test-time compute (Snell 2024)", False),
        ("→ Boundary map + public benchmark (Plancraft, COLM 2025)", True),
    ]),
]
for i, (head, bullets) in enumerate(lit):
    x = 0.7 + i * 4.05
    card(s, x, 1.95, 3.85, 3.95)
    textbox(s, x + 0.25, 2.12, 3.4, 0.55, [(head, 14.5, True, NAVY)])
    lines = []
    for k, (text, strong) in enumerate(bullets):
        if k > 0:
            lines.append(("", 4, False, INK))
        lines.append((text, 10.8, strong, RED if strong else INK))
    textbox(s, x + 0.25, 2.55, 3.42, 3.3, lines, spacing=1.06)
textbox(s, 0.7, 6.25, 12.0, 0.8, [("Gap: end-to-end gains, weak component attribution, uncontrolled task choice, asserted boundaries → Position: a controlled testbed, a mechanism decomposition, and a boundary characterization; no new learning algorithm.", 12.5, False, GRAY)])

# ---------------------------------------------------------------- slide 5 method
s = prs.slides.add_slide(BLANK)
title(s, "Method: The EMSE Framework (Parameters Frozen)",
      sub="Four task modules (Countdown · MATH · Sudoku · Billing) plus a Plancraft public-benchmark adapter")
mods = [
    ("1  Task & verifier", "Rule-based scoring, zero LLM-judge noise; failure feedback feeds distillation"),
    ("2  Attempt", "Concise reasoning; seconds and ~1k tokens per task"),
    ("3  Distillation", "Success → strategy; failure → verifier-grounded diagnosis"),
    ("4  Structured memory", "Strategy / case / pitfall banks + Laplace-smoothed fitness"),
    ("5  Retrieval & injection", "Similarity × fitness; top-fitness direct injection for homogeneous tasks"),
    ("6  Periodic consolidation", "Rule-based merge or LLM semantic merge — where “evolution” happens"),
]
for i, (head, body) in enumerate(mods):
    col, row = i % 3, i // 3
    x = 0.7 + col * 4.15
    y = 1.9 + row * 2.3
    card(s, x, y, 3.8, 1.9, fill=CARD if i != 5 else RGBColor(0xFB, 0xE9, 0xE7))
    textbox(s, x + 0.28, y + 0.18, 3.3, 0.55, [(head, 15.5, True, NAVY)])
    textbox(s, x + 0.28, y + 0.72, 3.3, 1.05, [(body, 11.5, False, INK)], spacing=1.18)
textbox(s, 0.7, 6.42, 12.0, 0.9, [
    ("Base model: DeepSeek-V4.1-Flash-1017; thinking off; training 0.7 / evaluation 0.0; seeds 7 and 11; a fixed eval_seed keeps the same 40 held-out orders.", 11.5, False, GRAY),
    ("Difficulty calibration: tune the baseline into the 20–45% band; Sudoku difficulty is a cliff, so a mixed design puts the baseline at 35%.", 11.5, False, GRAY),
], spacing=1.25)

# ---------------------------------------------------------------- slide 6
s = prs.slides.add_slide(BLANK)
title(s, "Negative Controls: No Leverage on Computation-Bound Tasks")
rows = [
    ("Countdown (arithmetic search)", "4 injection modes (0.47–0.57) + 120-episode loop (0.37–0.50)", "flat"),
    ("Sudoku (constraint search)", "100 episodes; mixed difficulty calibrated to 35%", "0.27 / 0.27 / 0.37, no trend"),
    ("MATH (competition math)", "MATH-500 levels 3–5; thinking on / off", "85% / 90% — saturated"),
]
y = 2.0
for task, setting, result in rows:
    card(s, 0.7, y, 11.9, 1.15)
    textbox(s, 1.0, y + 0.2, 3.9, 0.5, [(task, 14.5, True, NAVY)])
    textbox(s, 4.9, y + 0.22, 4.9, 0.6, [(setting, 11.8, False, GRAY)], spacing=1.1)
    textbox(s, 9.8, y + 0.28, 2.7, 0.5, [(result, 12.8, True, RED)])
    y += 1.35
textbox(s, 0.7, 6.3, 12.0, 0.7, [("Conclusion: on these tasks and this model, textual experience gives no measurable gain; failures point to compute/execution bottlenecks, not a knowledge gap.", 14.5, True, NAVY)])

# ---------------------------------------------------------------- slide 7
s = prs.slides.add_slide(BLANK)
title(s, "Key Insight: Benefit Tracks the Task Bottleneck")
card(s, 0.7, 1.9, 5.9, 3.6)
textbox(s, 1.0, 2.15, 5.3, 0.6, [("Computation-bound", 21, True, GRAY)])
textbox(s, 1.0, 2.85, 5.3, 2.4, [
    ("— search / constraints / arithmetic", 14.5, False, INK),
    ("— failures are “cannot compute or slips”", 14.5, False, INK),
    ("— experience can at most say “check your work”", 14.5, False, INK),
    ("— measured: no gain from four injection modes", 14.5, True, RED),
], spacing=1.42)
card(s, 6.9, 1.9, 5.7, 3.6, fill=RGBColor(0xFB, 0xE9, 0xE7))
textbox(s, 7.2, 2.15, 5.1, 0.6, [("Knowledge-bound", 21, True, RED)])
textbox(s, 7.2, 2.85, 5.1, 2.4, [
    ("— missing rules/recipes that can be written down", 14.5, False, INK),
    ("— knowledge is reusable across tasks", 14.5, False, INK),
    ("— often conjunctive: one missing rule breaks all", 14.5, False, INK),
    ("— measured: memory completes → 0 to 60–100%", 14.5, True, RED),
], spacing=1.42)
textbox(s, 0.7, 5.95, 12.0, 0.8, [("So the main experiment becomes a knowledge-acquisition setting: enterprise billing with 12 hidden pricing policies, revealed one per failure.", 14.5, False, GRAY)])

# ---------------------------------------------------------------- slide 8
s = prs.slides.add_slide(BLANK)
title(s, "Main Experiment: Billing with Hidden Pricing Policies")
steps = [
    ("Order", "paper / pages / tier\nduplex / weekend"),
    ("Answer", "amount to the cent\nrule verifier scores"),
    ("Feedback", "each failure reveals\none policy fact"),
    ("Memory", "distilled into rules\n+ worked cases"),
]
for i, (head, body) in enumerate(steps):
    x = 0.7 + i * 3.15
    card(s, x, 2.1, 2.7, 2.3)
    textbox(s, x + 0.25, 2.35, 2.2, 0.5, [(head, 18, True, NAVY)])
    textbox(s, x + 0.25, 2.95, 2.25, 1.3, [(body, 12.5, False, INK)], spacing=1.3)
    if i < 3:
        textbox(s, x + 2.72, 2.95, 0.4, 0.5, [("→", 22, True, RED)])
textbox(s, 0.7, 4.95, 12.0, 1.25, [
    ("· 12 hidden policies: unit price × duplex 1.8 × member 85%/92% (15%/8% off) × 10% off above 100 pages + 5.00 weekend fee + 6.00 shipping (free ≥ 50.00) + 6% tax", 12.5, False, INK),
    ("· 40 fixed held-out orders (disjoint from training) · controls: no memory / placebo / thinking-on / oracle", 12.5, False, INK),
], spacing=1.35)

# ---------------------------------------------------------------- slide 9
s = prs.slides.add_slide(BLANK)
title(s, "Results: 0% → 60–100%, Matching a Facts-Only Oracle")
textbox(s, 0.7, 1.65, 5.2, 0.5, [("Held-out success (40 fixed orders)", 13.5, False, GRAY)])
rows = [
    ("No memory (thinking on / off)", "0%", GRAY),
    ("Placebo memory (16 generic tips)", "0%", GRAY),
    ("Rule consolidation: seed 7 / seed 11", "60% / 100%", BLUE),
    ("LLM consolidation: seed 7 / seed 11", "97.5% / 65%", RED),
    ("Oracle (12 facts only)", "95%", GREEN),
]
y = 2.25
for name, val, color in rows:
    textbox(s, 0.7, y, 3.9, 0.5, [(name, 12.3, False, INK)])
    textbox(s, 4.6, y - 0.02, 1.55, 0.5, [(val, 14.5, True, color)])
    y += 0.62
s.shapes.add_picture(FIG_BILLING, Inches(5.95), Inches(1.8), width=Inches(6.85))
textbox(s, 0.7, 6.15, 12.0, 0.85, [("Two-seed means: rule 80.0% vs LLM 81.3%; paired McNemar p<0.001 within each seed but in opposite directions — we do not claim either consolidator is universally better.", 12.8, True, NAVY)], spacing=1.2)

# ---------------------------------------------------------------- slide 10
s = prs.slides.add_slide(BLANK)
title(s, "Mechanism: Numeric Fidelity Is the Hinge")
ev = [
    ("Same-memory reconsolidation", "Same snapshot: ep20 42.5% → 17.5% (two samples agree); mid-training 60% → 60%",
     "Post-hoc cleaning fails; replace the consolidator inside the loop"),
    ("Numeric fidelity", "Seed-11 LLM memory lost gold 85% (11 of 14 failures are gold orders)",
     "Semantic abstraction + near-duplicate merging can erase constants"),
    ("Dose–response", "No memory + 8/12 facts still 0%; rule memory + 4 price facts → 90%",
     "Knowledge is conjunctive; memory’s value is completion"),
    ("Out-of-distribution", "300–600-page orders (training saw 8–260) → 30/30; no memory 0/30",
     "It learned rules, not samples"),
]
for i, (head, body, interp) in enumerate(ev):
    col, row = i % 2, i // 2
    x = 0.7 + col * 6.15
    y = 1.9 + row * 2.12
    card(s, x, y, 5.85, 1.88)
    textbox(s, x + 0.28, y + 0.14, 5.3, 0.45, [(head, 14, True, NAVY)])
    textbox(s, x + 0.28, y + 0.62, 5.38, 0.65, [(body, 11.2, False, INK)], spacing=1.1)
    textbox(s, x + 0.28, y + 1.32, 5.38, 0.45, [("→ " + interp, 11.2, True, RED)])
textbox(s, 0.7, 6.3, 12.0, 0.6, [("Trajectory bank (71 successful trajectories, retrieval without distillation) scores 0/40, so the gain comes from distillation; the seed-7 rule memory also keeps contradictory 0.10/0.20.", 11.5, False, GRAY)])

# ---------------------------------------------------------------- slide 11
s = prs.slides.add_slide(BLANK)
title(s, "Public-Benchmark Anchoring: Plancraft (COLM 2025)")
s.shapes.add_picture(FIG_PLANCRAFT, Inches(0.7), Inches(1.9), width=Inches(6.2))
textbox(s, 7.2, 1.95, 5.4, 0.6, [("Protocol", 16, True, NAVY)])
textbox(s, 7.2, 2.5, 5.45, 1.9, [
    ("· Phase A: 40 training episodes with oracle recipe search; memory distils recipe knowledge", 11.8, False, INK),
    ("· Phase B: fixed common 30 tasks (VAL0001–VAL0142), search removed, four conditions in one batch", 11.8, False, INK),
    ("· Auditable memory: “slabs go in one horizontal row C1–C3”; “white dye = bone meal or lily of the valley”", 11.8, False, INK),
], spacing=1.32)
textbox(s, 7.2, 4.5, 5.4, 1.5, [
    ("16.7% → 20.0% → 43.3% → 80%", 20, True, RED),
    ("no memory → rule memory → LLM memory → oracle retrieval", 11.5, False, GRAY),
], spacing=1.2)
textbox(s, 0.7, 6.2, 12.0, 0.8, [("n=30, directional: no memory vs LLM memory p=0.047; rule vs LLM p=0.065; a hybrid bottleneck where consolidation still stays far below oracle.", 12.3, False, GRAY)])

# ---------------------------------------------------------------- slide 12
s = prs.slides.add_slide(BLANK)
title(s, "Plan and Risks")
textbox(s, 0.7, 1.75, 5.6, 0.5, [("Milestones (defense May 2027)", 16, True, NAVY)])
milestones = [
    ("2026.12–2027.01", "Robustness: third seed, n ≥ 100, numeric-aware consolidation, local second model"),
    ("2027.02", "Freeze main experiments: Billing + Plancraft + controls"),
    ("2027.03", "Complete mechanism ablations; 60% draft"),
    ("2027.04", "Revision; final figures; reproducibility check"),
    ("2027.05", "Defense preparation and rehearsal"),
]
y = 2.35
for t, m in milestones:
    textbox(s, 0.7, y, 1.75, 0.5, [(t, 11.2, True, RED)])
    textbox(s, 2.5, y, 3.85, 0.68, [(m, 10.8, False, INK)], spacing=1.1)
    y += 0.74
textbox(s, 6.9, 1.75, 5.6, 0.5, [("Main risks and mitigations (likelihood / impact)", 16, True, NAVY)])
risks = [
    ("Construct validity", "Med/High", "Public-benchmark anchoring; placebo, trajectory, thinking, OOD chain"),
    ("Replication", "Med-High/Med", "Second seed done; third seed, n≥100, report mean ± variance"),
    ("Model dependence", "Med/High", "Open-weight local replication; scope claims to tested model"),
    ("Schedule", "Med/High", "Milestone-driven writing; weekly check"),
]
y = 2.35
for r, lv, m in risks:
    textbox(s, 6.9, y, 1.75, 0.5, [(r, 12, True, INK)])
    textbox(s, 8.65, y + 0.05, 1.0, 0.4, [(lv, 9.5, True, RED)])
    textbox(s, 9.7, y, 3.15, 0.68, [(m, 10.2, False, GRAY)], spacing=1.1)
    y += 0.78
textbox(s, 0.7, 6.2, 12.0, 0.8, [("Fallback: if the main result is unstable, pivot to a boundary/mechanism study (public benchmark + controls + numeric fidelity); if external benchmarks are limited, deepen the Billing analyses.", 12, False, GRAY)])

# ---------------------------------------------------------------- slide 13
s = prs.slides.add_slide(BLANK)
dark_bg(s)
textbox(s, 0.9, 1.7, 11.6, 1.6, [("Self-evolution is not universal,", 32, True, WHITE), ("but its boundaries can be characterized", 32, True, WHITE)])
lines = [
    "· Boundary: knowledge tasks improve (0 → 60–100%); computation tasks show no gain",
    "· Mechanism: numeric fidelity sets the ceiling; consolidator ranking reverses across seeds (60↔97.5 / 100↔65)",
    "· Evidence: placebo 0% · trajectory bank 0% · thinking-on 0% · OOD 100% · public benchmark agrees",
]
textbox(s, 0.9, 4.0, 11.7, 2.2, [(t, 14.5, False, PALE) for t in lines], spacing=1.6)
textbox(s, 0.9, 6.4, 11.6, 0.5, [("Thank you — questions welcome", 15, False, MID)])

main_notes = read_main_notes(Path(OUT_DIR) / "汇报台词.md", len(prs.slides))
for slide, note in zip(prs.slides, main_notes):
    add_notes(slide, note)

page_numbers(prs, 1)
prs.save(os.path.join(OUT_DIR, "Midterm_Presentation.pptx"))
print("saved", os.path.join(OUT_DIR, "Midterm_Presentation.pptx"))

# ================================================================ backup deck
bprs = Presentation()
bprs.slide_width = Inches(13.333)
bprs.slide_height = Inches(7.5)
BB = bprs.slide_layouts[6]

# ---- backup 1: memory example
s = bprs.slides.add_slide(BB)
title(s, "Backup 1: The 16-Entry Memory (seed 7, ep120)",
      sub="After LLM consolidation: 7 rule-like entries (1 strategy + 6 pitfalls) + 9 worked cases; all numbers correct")
entries = [
    ("Strategy", "Price in order: unit price × pages → duplex ×1.8 → member 85%/92% → 10% off above 100 pages → +5.00 weekend → shipping (free if subtotal ≥50.00, else +6.00) → ×1.06 tax."),
    ("Pitfall 1", "Paper rates: A4-BW 0.20, A4-COLOR 1.50, A3-BW 0.40, A3-COLOR 3.00; never substitute across paper types."),
    ("Pitfall 2", "Membership: gold pays 85% (15% off), silver pays 92%; non-members pay full price."),
    ("Pitfall 3", "Bulk discount: 10% off only when pages strictly exceed 100, applied after the member discount."),
    ("Pitfall 4", "Weekend surcharge: 5.00 on Saturday or Sunday; none on weekdays."),
    ("Pitfall 5", "Shipping: 6.00, free when the post-discount subtotal is at least 50.00."),
    ("Pitfall 6", "Tax: 6% on the subtotal after discounts, surcharge, and shipping; always output 'Answer: <amount>'."),
    ("Case", "Silver, 104 A3-BW duplex: 104×0.40=41.60 → ×1.8=74.88 → ×0.92=68.8896 → ×0.90=62.00064 → free shipping → ×1.06=65.72 (unrounded intermediates)."),
]
lines = []
for tag, txt in entries:
    lines.append((f"[{tag}] {txt}", 11.5, False, INK))
    lines.append(("", 4, False, INK))
textbox(s, 0.7, 1.85, 11.9, 5.0, lines, spacing=1.12)
add_notes(s, "Backup page: the shape of the final 16-entry memory. Seven rule-like entries cover the twelve policies; nine cases provide procedural arithmetic templates.")

# ---- backup 2: statistics
s = bprs.slides.add_slide(BB)
title(s, "Backup 2: Statistics (Wilson 95% CI and Paired Tests)")
cols = [
    ("Proportion", "Wilson 95% CI"),
    ("0/40", "[0%, 8.8%]"),
    ("24/40 (seed-7 rule)", "[44.6%, 73.7%]"),
    ("39/40 (seed-7 LLM)", "[87.1%, 99.6%]"),
    ("40/40 (seed-11 rule)", "[91.2%, 100%]"),
    ("26/40 (seed-11 LLM)", "[49.5%, 77.9%]"),
    ("38/40 (facts-only oracle)", "[83.5%, 98.6%]"),
    ("6/30 (Plancraft rule)", "[9.5%, 37.3%]"),
    ("13/30 (Plancraft LLM)", "[27.4%, 60.8%]"),
    ("24/30 (Plancraft oracle)", "[62.7%, 90.5%]"),
]
card(s, 0.7, 1.85, 5.6, 4.9)
lines = [(f"{a:<30s} {b}", 11.5, False, INK) for a, b in cols]
textbox(s, 0.95, 2.05, 5.2, 4.5, lines, spacing=1.5)
card(s, 6.6, 1.85, 6.0, 4.9)
lines = [
    ("Paired McNemar (same 40 orders)", 12.8, True, NAVY),
    ("· seed 7: rule vs LLM, 15 to 0, p = 6.1×10⁻⁵", 11.8, False, INK),
    ("· seed 11: rule vs LLM, 14 to 0 (rule better), p = 1.2×10⁻⁴", 11.8, False, INK),
    ("· oracle vs LLM memory: 0 to 1, p = 1.00 (one task)", 11.8, False, INK),
    ("", 5, False, INK),
    ("Fisher exact (Plancraft, fixed 30)", 12.8, True, NAVY),
    ("· no memory vs rule memory: p = 1.00", 11.8, False, INK),
    ("· no memory vs LLM memory: p = 0.047 (uncorrected)", 11.8, False, INK),
    ("· rule vs LLM: McNemar p = 0.065 (2 to 9)", 11.8, False, INK),
    ("", 5, False, INK),
    ("Same-memory reconsolidation (ep20): 42.5% → 17.5%, McNemar p = 6.4×10⁻³", 11.8, False, RED),
]
textbox(s, 6.85, 2.05, 5.55, 4.5, lines, spacing=1.28)
add_notes(s, "Backup page: confidence intervals for every proportion and the paired tests. Strong claims rest on within-seed paired comparisons; oracle and memory differ by one or two tasks and are not significantly different.")

# ---- backup 3: failure analysis
s = bprs.slides.add_slide(BB)
title(s, "Backup 3: Failure Modes and Numeric Audit")
blocks = [
    ("seed 7 · rule (60%)", "16 failures. Memory keeps contradictory A4-BW 0.10 and 0.20 entries; 15 failures are compound/arithmetic, one is the shipping threshold (bill-10006)."),
    ("seed 7 · LLM (97.5%)", "The only failure is the shipping threshold, bill-10006: post-discount subtotal 46.51 < 50 should add 6.00 shipping; the model omitted it."),
    ("seed 11 · LLM (65%)", "Memory lost gold 85%, abstracted into “gold members use their stated gold rate”; 11 of 14 failures are gold orders (incl. 1 tax, 1 member-rate error), plus 2 basic and 1 silver order."),
    ("seed 11 · rule (100%)", "All twelve policy values are present; 40/40 correct."),
    ("oracle (95%)", "Both failures are the shipping-threshold boundary; a strategy note (keep intermediates unrounded) does not fix them — a rule-application residual, not a knowledge gap."),
]
y = 1.85
for head, body in blocks:
    card(s, 0.7, y, 11.9, 0.92)
    textbox(s, 0.95, y + 0.12, 2.7, 0.5, [(head, 12.3, True, NAVY)])
    textbox(s, 3.7, y + 0.09, 8.65, 0.8, [(body, 10.5, False, INK)], spacing=1.1)
    y += 1.02
add_notes(s, "Backup page: per-task failure attribution. The two seeds fail symmetrically: rule consolidation keeps contradictory numbers, LLM consolidation abstracts one away. This supports numeric fidelity as the hinge.")

# ---- backup 4: cost & reproducibility
s = bprs.slides.add_slide(BB)
title(s, "Backup 4: Cost and Reproducibility")
card(s, 0.7, 1.85, 6.0, 4.9)
lines = [
    ("Cost", 13.5, True, NAVY),
    ("· All experiments: ~5M tokens (a few to tens of RMB)", 11.5, False, INK),
    ("· One main run: 0.5–0.65M tokens, ~30 minutes", 11.5, False, INK),
    ("· Dec-13 reruns (2nd seed, same-memory, ablations, Plancraft): ~2 hours", 11.5, False, INK),
    ("· Per episode: 3–30 seconds, task-dependent", 11.5, False, INK),
]
textbox(s, 0.95, 2.05, 5.5, 4.4, lines, spacing=1.35)
card(s, 6.9, 1.85, 5.7, 4.9)
lines = [
    ("Reproducibility", 13.5, True, NAVY),
    ("· EXPERIMENTS.md: number → command → run directory", 11, False, INK),
    ("· runs/billing_ablations/*.jsonl: per-item outputs, resumable", 11, False, INK),
    ("· runs/analysis/summary.md: CIs, tests, failure attribution", 11, False, INK),
    ("· Fixed eval_seed: every seed sees the same 40 orders", 11, False, INK),
    ("· python3 scripts/analysis_stats.py", 10, False, GRAY),
    ("· python3 scripts/make_figures.py", 10, False, GRAY),
    ("· .env is gitignored; runs/ is not committed", 11, False, INK),
]
textbox(s, 7.15, 2.05, 5.35, 4.4, lines, spacing=1.32)
add_notes(s, "Backup page: cost and reproducibility. If asked about workload or where the numbers come from, point to EXPERIMENTS.md and the per-item JSONL files.")

page_numbers(bprs, 1)
bprs.save(os.path.join(OUT_DIR, "Midterm_Presentation_Backup.pptx"))
print("saved", os.path.join(OUT_DIR, "Midterm_Presentation_Backup.pptx"))
