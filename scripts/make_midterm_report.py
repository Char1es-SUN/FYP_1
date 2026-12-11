"""Generate the midterm report (English, docx): A4, 12pt, single spacing, 2.5cm margins.

Run: python3 scripts/make_midterm_report.py
Then convert to PDF to count pages (must be 4-6).
"""

import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "中期材料")
os.makedirs(OUT_DIR, exist_ok=True)
FIG1 = os.path.join(ROOT, "runs", "pilot_billing_llmcons", "consolidation_comparison.png")

doc = Document()

sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.top_margin = sec.bottom_margin = Cm(2.5)
sec.left_margin = sec.right_margin = Cm(2.5)

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(12)
pf = normal.paragraph_format
pf.line_spacing = 1.0
pf.space_before = Pt(0)
pf.space_after = Pt(3)


def para(text, indent=True, size=12, bold=False, align=None, space_after=3):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    if align is not None:
        p.alignment = align
    if not indent:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(size)
    r.bold = bold
    return p


def heading(text, size=14, before=10, after=4):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(size)
    r.bold = True
    return p


def caption(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(5)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(10.5)
    return p


def make_table(header, rows, widths, font_size=10.5):
    table = doc.add_table(rows=1 + len(rows), cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, w in enumerate(widths):
        for cell in table.columns[j].cells:
            cell.width = Cm(w)
    for j, h in enumerate(header):
        cell = table.rows[0].cells[j]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size)
        r.bold = True
    for i, row in enumerate(rows, 1):
        for j, val in enumerate(row):
            cell = table.rows[i].cells[j]
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = (WD_ALIGN_PARAGRAPH.CENTER if j in (0,) or j >= len(row) - 1
                           else WD_ALIGN_PARAGRAPH.LEFT)
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"
            r.font.size = Pt(font_size)
    from docx.oxml import OxmlElement
    for row in table.rows:
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
    for row in table.rows[:-1]:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.keep_with_next = True
    return table


# ---------------- title block ----------------
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(2)
r = p.add_run("Context-Learning-Driven Self-Evolution of Large Language Models")
r.font.name = "Times New Roman"
r.font.size = Pt(15)
r.bold = True

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(2)
r = p.add_run("Experience-Memory Self-Evolution: Mechanisms and Applicability Boundaries"
              " — Midterm Report")
r.font.name = "Times New Roman"
r.font.size = Pt(12)
r.italic = True

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(8)
r = p.add_run("Author: [Your Name]　　Student ID: [ID]　　Supervisor: [Name]　　"
              "December 2026")
r.font.name = "Times New Roman"
r.font.size = Pt(12)

# ---------------- abstract ----------------
p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.0
p.paragraph_format.space_after = Pt(2)
r = p.add_run("Abstract—")
r.font.name = "Times New Roman"
r.font.size = Pt(12)
r.bold = True
r2 = p.add_run(
    "Large language models (LLMs) are usually deployed with frozen parameters: every task "
    "starts from scratch, while weight updates are costly and risk catastrophic forgetting. "
    "This report asks whether a model can self-evolve purely through in-context experience, "
    "and under which conditions such self-evolution is effective. We implement EMSE, a "
    "parameter-frozen framework in which task trajectories are distilled into a structured "
    "memory (strategy/case/pitfall banks with fitness-weighted retrieval) and periodically "
    "consolidated by an LLM-driven step—the locus of “evolution”. Over five task families, "
    "memory yields no measurable gain on computation- and search-bound tasks (Countdown, "
    "Sudoku), and MATH is saturated by the strong base model (85–90%). On a "
    "knowledge-acquisition task (enterprise billing with hidden pricing policies), held-out "
    "success rises from 0% to 97.5%, matching and slightly exceeding an oracle given all "
    "ground-truth rules (95%), while placebo memory and an ExpeL-style raw case bank both "
    "remain at 0%, and out-of-distribution orders reach 100%. On the public Plancraft "
    "benchmark (COLM 2025) we observe the same direction (21%→35%, oracle 80%). Mechanism "
    "analyses show that the distilled knowledge is conjunctive, that memory’s value lies in "
    "completion, and that upgrading only the consolidation mechanism lifts success from 60% "
    "to 97.5%. The report ends with milestones and a timeline, research risks with "
    "likelihood and impact, mitigations, and a fallback plan.")
r2.font.name = "Times New Roman"
r2.font.size = Pt(12)

p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.0
p.paragraph_format.space_after = Pt(6)
r = p.add_run("Keywords: ")
r.font.name = "Times New Roman"
r.font.size = Pt(12)
r.bold = True
r2 = p.add_run("self-evolution; in-context learning; experience memory; large language models; "
               "applicability boundaries")
r2.font.name = "Times New Roman"
r2.font.size = Pt(12)

# ---------------- 1 introduction ----------------
heading("1  Introduction and Research Questions")
para("Large language models (LLMs) have become general-purpose task solvers, yet they are "
     "typically deployed with frozen parameters: each new task starts from scratch, and the "
     "model does not accumulate experience the way humans do. Updating weights with new data "
     "is expensive and carries catastrophic-forgetting and auditability risks. Whether a model "
     "can self-evolve purely through in-context experience—and when this actually works—is "
     "therefore both a natural and a practically important question.")
para("Since 2023, experiential learning and memory-augmented agents have become an active "
     "research area: Reflection-based methods refine outputs with verbal feedback, experiential "
     "agents extract reusable insights from trajectories, workflow memories induce routines "
     "from past interactions, and recent self-evolving frameworks organize experience "
     "lifecycles. Section 2 reviews this literature in detail. Two observations motivate our "
     "study. First, most prior work reports end-to-end gains but offers little component-level "
     "attribution—it is unclear whether distillation, retrieval, selection, or consolidation "
     "drives the improvement. Second, conclusions often depend on particular environments and "
     "on base models that leave large headroom; in 2026, strong models saturate many classical "
     "benchmarks, so “it works” claims need to be re-examined under current capability.")
para("This report therefore takes the form of a controlled study of mechanisms and boundaries "
     "rather than a proposal of yet another framework. Three research questions organize the "
     "experiments. RQ1: Can a frozen-parameter model improve across episodes purely from "
     "in-context experience? RQ2: Which mechanisms drive the improvement—experience "
     "distillation, retrieval and injection, fitness-based selection, periodic consolidation? "
     "RQ3: What are the applicability boundaries—which tasks and settings make in-context "
     "self-evolution worthwhile?")

# ---------------- 2 related work ----------------
heading("2  Related Work")
para("Self-improvement and self-correction. A first line studies whether LLMs can refine their "
     "own outputs. Self-Refine (Madaan et al., 2023) iteratively critiques and revises "
     "responses; Reflexion (Shinn et al., 2023) maintains verbal reflections across trials and "
     "improves decision-making in interactive settings. However, intrinsic self-correction "
     "without external feedback often fails or even degrades reasoning performance (Huang et "
     "al., 2024), and a critical survey (Kamoi et al., 2024) concludes that reliable "
     "self-correction depends on task type and on the quality of external feedback. Our "
     "framework adopts this lesson: every distillation and consolidation step is grounded in "
     "rule-based verifier feedback rather than unconstrained self-critique.")
para("Experience memory for agents. ExpeL (Zhao et al., 2024) learns from multi-task "
     "trajectories by extracting cross-task insights; Agent Workflow Memory (Wang et al., 2024) "
     "induces reusable workflows from past trajectories in web navigation; Voyager (Wang et al., "
     "2023) grows a skill library in Minecraft; and EvolveR (Wu et al., 2026) organizes an "
     "experience-driven lifecycle that internalizes experience through training. These systems "
     "demonstrate that distilled experience can help, but they typically report end-to-end "
     "results in specific environments, provide limited component-level attribution, and "
     "operate with base models that leave substantial headroom.")
para("Self-evolving systems and their boundaries. A recent strand studies self-evolving agents "
     "more broadly, including self-play with verifiable rewards (Absolute Zero, Zhao et al., "
     "2025), models that generate their own update data (SEAL, Zweiger et al., 2025), and "
     "surveys that map the design space (Gao et al., 2025). Meanwhile, strong 2026-era models "
     "saturate many classical benchmarks, so effectiveness claims require re-examination. Our "
     "work contributes no new learning algorithm; instead it provides (i) a controlled, "
     "task-family-agnostic testbed with rule-based verification and calibrated difficulty, "
     "(ii) a mechanism decomposition including distillation-vs-case-retrieval and "
     "rule-vs-LLM consolidation ablations with oracle upper bounds, and (iii) an explicit "
     "characterization of applicability boundaries, anchored on the public Plancraft benchmark "
     "(Dagan et al., COLM 2025).")

# ---------------- 3 method ----------------
heading("3  Method")
para("3.1  The EMSE framework. EMSE (Experience-Memory Self-Evolution) consists of six modules "
     "in a closed loop, with the base model parameters frozen throughout: (1) a task and rule "
     "verifier that performs deterministic checking, giving zero LLM-judge noise and executable "
     "failure feedback; (2) an attempt module constrained to concise reasoning, keeping "
     "per-episode cost at seconds and 10²–10³ tokens; (3) an experience distiller that turns "
     "successes into reusable strategies and failures into diagnoses grounded in verifier "
     "feedback; (4) a structured memory with strategy, case, and pitfall banks, each entry "
     "carrying a fitness score (the success rate of episodes in which it was retrieved); "
     "(5) retrieval and injection, using similarity × fitness, or top-fitness direct injection "
     "for homogeneous tasks; and (6) periodic consolidation—an LLM-driven step that merges "
     "duplicates, resolves conflicts, and preserves numeric fidelity. Consolidation is where "
     "“evolution” happens. Memory snapshots and resumable runs make results reproducible and "
     "cost-accountable.")
para("3.2  Task families and difficulty calibration. Five modules are pluggable: Countdown "
     "(arithmetic search), MATH (competition mathematics), Sudoku (constraint satisfaction), "
     "Billing (enterprise pricing), and Plancraft (Minecraft crafting, a public benchmark). To "
     "avoid “too hard to learn or too easy to improve”, difficulty is calibrated on a fixed "
     "evaluation set: task parameters are tuned until the base model’s success rate falls in a "
     "20–45% band before training. Calibration itself yielded a methodological finding: for "
     "Sudoku the givens-to-difficulty curve is a cliff rather than a slope (47 givens ≈ 85%, "
     "45 ≈ 17%, 40 ≈ 0%), so we adopt a mixed-difficulty design (25% easy + 75% hard) that "
     "places the baseline at 35%.")
para("3.3  Knowledge-acquisition design. Billing hides twelve pricing policies (paper prices, a "
     "1.8× duplex factor, 85%/92% membership discounts, 10% bulk discount above 100 pages, a "
     "flat 5.00 weekend surcharge, 6.00 shipping free above a 50.00 subtotal, and 6% tax); "
     "answers are exact to the cent and each failure reveals one policy fact in rotation. "
     "Evaluation uses 40 fixed orders disjoint from training, under four conditions: no memory, "
     "placebo memory (16 generic tips), distilled memory, and an oracle given all twelve facts. "
     "For Plancraft, 40 training episodes run with an oracle recipe-retrieval tool so that "
     "memory can distill recipe knowledge; the tool is then removed and 30 fixed "
     "val.small.easy tasks are evaluated under no-memory / memory / oracle-RAG conditions.")

# ---------------- 4 experiments ----------------
heading("4  Experiments and Results")
para("4.1  Negative controls. Countdown, 30 fixed evaluation tasks: four injection modes (none, "
     "similarity retrieval, top-3 lessons, two worked examples) yield 0.57 / 0.57 / 0.57 / "
     "0.47, and a 120-episode loop stays flat (0.37–0.50). Sudoku, 100 episodes: held-out "
     "success is 0.27 / 0.27 / 0.37 against a 0.35 baseline, while training success declines "
     "from 0.48 to 0.35. MATH is saturated by the base model (90% on a MATH-500 numeric subset "
     "of levels 3–5; 85% on level 5 only). On computation- and search-bound tasks, textual "
     "experience therefore has no leverage—a task-selection issue rather than an implementation "
     "issue.")
para("4.2  Main experiment. Table 1 and Figure 1 summarize 120 training episodes on Billing "
     "with 40 fixed held-out orders. No-memory and placebo memory both achieve 0%; rule-based "
     "consolidation reaches 60% (eval points 0.40 / 0.57 / 0.60 / 0.60 / 0.60); upgrading the "
     "consolidator to LLM-based semantic consolidation raises success to 97.5% (0.40 / 0.75 / "
     "0.97 / 0.95 / 0.975), matching and slightly exceeding the oracle upper bound of 95%—the "
     "consolidated memory also contains strategic content such as “do not round intermediate "
     "values”. The final memory is a 16-entry, contradiction-free policy manual; an early "
     "mis-distilled price (A4 black-and-white 0.10) is corrected to 0.20 by later feedback, "
     "evidencing the acquire–consolidate–correct loop.")
doc.add_picture(FIG1, width=Cm(14.0))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
caption("Figure 1. Billing learning curves: rule-based consolidation (dashed) vs. LLM "
        "consolidation (solid); dotted line: oracle upper bound (0.95).")
make_table(
    ["Task family", "Bottleneck", "Key result (held-out set)"],
    [
        ["Countdown", "Computation / search", "No gain under any injection (0.47–0.57)"],
        ["Sudoku", "Computation / search", "Flat over 100 episodes (0.27–0.37; baseline 0.35)"],
        ["MATH", "Computation / reasoning", "Saturated by the base model (85%–90%)"],
        ["Billing", "Knowledge acquisition", "0 → 60% (rule consolidation) → 97.5% (LLM "
         "consolidation); oracle 95%"],
        ["Plancraft", "Knowledge + execution", "21% → 35% (memory); oracle retrieval 80%"],
    ],
    widths=[2.8, 3.6, 9.6],
)
caption("Table 1. Summary of results across five task families.")
para("4.3  Mechanism analyses. A dose–response experiment reveals the structure of the "
     "knowledge: with k ground-truth policies pre-given (k = 0, 4, 8, 12), no-memory stays at "
     "0% for k ≤ 8 and reaches 95% only at k = 12—the knowledge is conjunctive, and partial "
     "rules are worthless—whereas memory starts at 60% and reaches 90% with four price facts, "
     "showing that memory completes missing knowledge and that its weakness is numeric "
     "precision. Two ablations localize the mechanism: an ExpeL-style case bank built from 71 "
     "successful trajectories, with retrieval but no distillation, achieves 0/40 versus 60% for "
     "distilled memory (the gain comes from distillation, not storage); and changing only the "
     "consolidation mechanism (rule-based to LLM-based) on the same distilled data lifts success "
     "from 60% to 97.5%. Finally, out-of-distribution orders of 300–600 pages (training covered "
     "8–260 pages) are solved 30/30, indicating extrapolable rules rather than memorized "
     "samples.")
para("4.4  Public-benchmark anchoring. On Plancraft (COLM 2025) we observe 21% (7/33) without "
     "memory, 35% (11/31) with distilled memory, and 80% (24/30) with oracle recipe retrieval. "
     "Memory entries contain auditable recipes (“slabs: place the ingredient in one horizontal "
     "row, e.g. C1–C3”; “white dye = bone meal or lily of the valley”). With LLM-consolidated "
     "memory, success is 36% (n = 11), unchanged—consistent with a hybrid knowledge + execution "
     "bottleneck (oracle cap 80%) on which consolidation has less leverage than on pure "
     "knowledge tasks.")

# ---------------- 5 discussion ----------------
heading("5  Discussion and Limitations")
para("Across the five task families tested, the effectiveness of in-context self-evolution is "
     "associated with the task’s bottleneck type. When the task is computation- or "
     "search-bound (Countdown, Sudoku, saturated MATH), textual experience has no leverage; "
     "when the bottleneck is knowledge the model lacks—knowledge that can be written down and "
     "reused across tasks (Billing policies, Plancraft recipes)—distilled memory completes the "
     "knowledge, and LLM consolidation further refines it toward oracle performance. Because "
     "such knowledge is often conjunctive (missing one rule breaks everything), acquisition and "
     "refinement must cooperate: distillation acquires, consolidation refines, and consolidation "
     "contributed most of the gain in our study. Limitations are fourfold: the experiments use a "
     "single seed with 30–40-item evaluation sets (statistical noise of roughly ±10 percentage "
     "points); only one model is used, since cross-model transfer was blocked by API latency "
     "(50–180 s per call on alternative models) and is left to local deployment; Plancraft covers "
     "only the easy split; and numeric fidelity depends on LLM consolidation, which could be "
     "further strengthened with numeric cross-checking.")

# ---------------- 6 future plan ----------------
heading("6  Future Plan")
para("6.1  Milestones and timeline. Working backwards from the defense (May 2027), the "
     "milestones are listed in Table 2. We follow a writing-first principle: each phase ends "
     "with its corresponding chapter drafted, avoiding a last-minute writing crunch.")
make_table(
    ["Timeline", "Work", "Deliverable & acceptance"],
    [
        ["Dec 2026 – Jan 2027",
         "Robustness: ≥3 seeds, evaluation sets ≥100, a locally deployed second model for "
         "cross-model transfer", "All main results as mean ± variance; cross-model report"],
        ["Feb 2027", "Main experiments frozen: Billing, Plancraft, and three negative controls",
         "Complete experiment matrix and raw logs"],
        ["Mar 2027", "Mechanism and ablation completion; first draft of method and experiments",
         "60% draft; supervisor review"],
        ["Apr 2027", "Full-text revision; figures finalized; reproducibility check",
         "Final thesis and appendix"],
        ["May 2027", "Defense preparation and rehearsal", "Slides, script, demo"],
    ],
    widths=[3.2, 8.2, 4.6],
)
caption("Table 2. Milestones and timeline.")
para("6.2  Research risks, likelihood, impact, and mitigation. Risks are stated as threats to "
     "the validity of the conclusions rather than infrastructure incidents (Table 3). The most "
     "serious threat is construct validity—the positive result lives in a synthetic billing "
     "task—followed by replication and model dependence. Each risk has a concrete mitigation "
     "and, where necessary, a fallback that preserves a defensible thesis.")
make_table(
    ["Risk", "Likelihood", "Impact", "Mitigation"],
    [
        ["Construct validity: the positive task may be self-designed to favor memory", "Medium",
         "High", "Public-benchmark anchoring (Plancraft); placebo and case-bank controls; OOD "
         "tests; oracle decomposition"],
        ["Replication: conclusions may not survive seeds, larger evaluation sets, or other "
         "models", "Medium-High", "Medium", "≥3 seeds; n ≥ 100 evaluation; second model via "
         "local deployment; report mean ± variance"],
        ["Model dependence: findings may be specific to the studied proprietary model",
         "Medium", "High", "Replicate on an open-weight model locally; scope all claims to the "
         "models actually tested"],
        ["Schedule: experiments and thesis writing compete for time", "Medium", "High",
         "Milestone-driven writing; weekly supervisor check; descope extensions first"],
    ],
    widths=[5.4, 1.9, 1.5, 7.2],
)
caption("Table 3. Research risks, likelihood, impact, and mitigation.")
para("6.3  Fallback plan. If the main result does not survive multi-seed and larger-sample "
     "validation, the thesis pivots to a boundary-conditions study supported independently by "
     "the public-benchmark replication and the three negative controls, so the narrative does "
     "not depend on any single experiment. If external benchmarks cannot be extended within "
     "budget (e.g., complex Plancraft splits exceed the base model’s capability), the work "
     "concentrates on the depth of the Billing analyses—dose–response, out-of-distribution "
     "generalization, and consolidation ablations—positioning itself as a system-and-empirical "
     "study. If the online model endpoint becomes unavailable, an open-weight 7–8B model will "
     "re-run the full pipeline locally; the framework is configuration-driven and resumable, "
     "so the migration cost is about half a day.")

# ---------------- references ----------------
heading("References")
refs = [
    "Madaan A, Tandon N, Gupta P, et al. Self-Refine: Iterative refinement with self-feedback. NeurIPS 2023.",
    "Shinn N, Cassano F, Gopinath A, et al. Reflexion: Language agents with verbal reinforcement learning. NeurIPS 2023.",
    "Zhao A, Huang D, Xu Q, et al. ExpeL: LLM agents are experiential learners. AAAI 2024.",
    "Wang Z Z, Mao J, Fried D, Neubig G. Agent Workflow Memory. arXiv:2409.07429, 2024.",
    "Wang G, Xie Y, Jiang Y, et al. Voyager: An open-ended embodied agent with large language models. TMLR 2024.",
    "Huang J, Chen X, Mishra S, et al. Large language models cannot self-correct reasoning yet. ICLR 2024.",
    "Kamoi R, Das S, Jiao Y, et al. When can LLMs actually correct their own mistakes? A critical survey of self-correction of LLMs. TACL 2024.",
    "Zhao A, Wu Y, Yue J, et al. Absolute Zero: Reinforced self-play reasoning with zero data. NeurIPS 2025.",
    "Zweiger A, Pari J, Guo H, Akyürek E. SEAL: Self-adapting language models. arXiv:2506.10943, 2025.",
    "Wu R, Wang X, Mei Y, et al. EvolveR: Self-evolving LLM agents through an experience-driven lifecycle. ICML 2026.",
    "Dagan G, Keller F, Lascarides A. Plancraft: An evaluation benchmark for LLM planning. COLM 2025.",
    "Gao H, et al. A survey of self-evolving agents: What, when, how, and where to evolve. 2025.",
]
for i, ref in enumerate(refs, 1):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.left_indent = Cm(0.74)
    p.paragraph_format.first_line_indent = Cm(-0.74)
    r = p.add_run(f"[{i}] {ref}")
    r.font.name = "Times New Roman"
    r.font.size = Pt(9.5)

out = os.path.join(OUT_DIR, "Midterm_Report.docx")
doc.save(out)
print("saved", out)
