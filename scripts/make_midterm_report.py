"""Generate the midterm report (English, docx): A4, 12pt, single spacing, 2.0/2.2cm margins,
references in a two-column continuous section.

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
sec.top_margin = sec.bottom_margin = Cm(2.0)
sec.left_margin = sec.right_margin = Cm(2.2)

# centered page number in the footer
from docx.oxml import OxmlElement
footer_p = sec.footer.paragraphs[0]
footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER


def _footer_run():
    r = footer_p.add_run()
    r.font.name = "Times New Roman"
    r.font.size = Pt(9)
    return r


for kind, payload in (("begin", None), ("instr", "PAGE"), ("end", None)):
    r = _footer_run()
    if kind == "instr":
        el = OxmlElement("w:instrText")
        el.set(qn("xml:space"), "preserve")
        el.text = payload
    else:
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), kind)
    r._r.append(el)

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(12)
pf = normal.paragraph_format
pf.line_spacing = 1.0
pf.space_before = Pt(0)
pf.space_after = Pt(2)


def para(text, indent=True, size=12, bold=False, align=None, space_after=1):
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


def para_lead(lead, text, indent=True, size=12):
    """Paragraph that starts with a bold subsection lead-in run."""
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(1)
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    r = p.add_run(lead + "  ")
    r.font.name = "Times New Roman"
    r.font.size = Pt(size)
    r.bold = True
    r2 = p.add_run(text)
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(size)
    return p


def heading(text, size=14, before=7, after=3):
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
    r.font.size = Pt(9.5)
    return p


def make_table(header, rows, widths, font_size=9.5):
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
    for row in table.rows:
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
r = p.add_run("Experience-Memory Self-Evolution: Mechanisms and Applicability Boundaries")
r.font.name = "Times New Roman"
r.font.size = Pt(12)
r.italic = True

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(8)
r = p.add_run("Author: Sun Zhicheng (")
r.font.name = "Times New Roman"
r.font.size = Pt(12)
r = p.add_run("孙郅程")
r.font.name = "Times New Roman"
r.font.size = Pt(12)
r._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Microsoft YaHei")
r = p.add_run(")　　December 2026")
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
    "and under which conditions. We implement EMSE, a parameter-frozen framework in which "
    "task trajectories are distilled into a structured memory (strategy/case/pitfall banks "
    "with fitness-weighted retrieval) and periodically consolidated—the locus of “evolution”. "
    "Over five task families, memory yields no measurable gain on computation- and "
    "search-bound tasks (Countdown, Sudoku), and MATH is saturated (85–90%). On a "
    "knowledge-acquisition task (enterprise billing with hidden pricing policies), held-out "
    "success rises from 0% to 60–100% across two seeds and two consolidators (peak 40/40), "
    "matching a facts-only oracle (38/40) within noise; placebo memory, a raw-trajectory bank, "
    "and a thinking-enabled baseline all remain at 0%, and out-of-distribution orders reach "
    "30/30. The consolidator ranking reverses across seeds (rule/LLM: 60/97.5 at seed 7; "
    "100/65 at seed 11), and a same-memory reconsolidation test shows that consolidation "
    "cannot be retrofitted after lossy rule-based merging; the binding constraint is numeric "
    "fidelity. On a fixed 30-task Plancraft subset, memory reaches 43% versus 17% without "
    "memory (oracle retrieval 80%). The report ends with milestones, risks, and a fallback "
    "plan.")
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
     "model does not accumulate experience the way humans do. Updating weights is expensive "
     "and carries catastrophic-forgetting and auditability risks. Whether a model can "
     "self-evolve purely through in-context experience—and when—is therefore both "
     "natural and practically important.")
para("Since 2023, experiential learning and memory-augmented agents have become an active "
     "research area (Section 2). Prior work reports end-to-end gains with little "
     "component-level attribution, often in environments and base models that leave large "
     "headroom; with strong 2026 models saturating classical benchmarks, such claims need "
     "re-examination. This report is "
     "a controlled study of mechanisms and boundaries. RQ1: Can a frozen-parameter model "
     "improve across episodes purely from in-context experience? RQ2: Which mechanisms drive "
     "the improvement? RQ3: Which tasks and settings make in-context self-evolution "
     "worthwhile?")

# ---------------- 2 related work ----------------
heading("2  Related Work")
para_lead("2.1  In-context learning and adaptation without weight updates.",
          "LLMs adapt to new tasks by conditioning on instructions and demonstrations—in-context "
          "learning (ICL)—rather than by gradient updates (Brown et al., 2020); surveys document "
          "its mechanisms and sensitivity to context content and format "
          "(Dong et al., 2024). Frozen parameters avoid the cost and catastrophic forgetting of "
          "weight updates (Kirkpatrick et al., 2017), but they also mean that any improvement "
          "must pass through the context window. This report takes ICL literally as the learning "
          "substrate: what a model can learn from experience is bounded by what its context can "
          "express.")
para_lead("2.2  Self-improvement, self-correction, and textual optimization.",
          "Self-Refine iteratively critiques and revises its own outputs (Madaan et al., 2023), "
          "and Reflexion stores verbal reflections across trials (Shinn et al., 2023). Intrinsic "
          "self-correction without external feedback, however, often fails or degrades reasoning "
          "(Huang et al., 2024) and depends on task type and feedback quality (Kamoi et al., "
          "2024); our distillation and consolidation are therefore grounded in rule-verifier "
          "feedback. A related line optimizes prompts or textual programs directly in language "
          "space (OPRO, Yang et al., 2024) but searches for one task prompt, whereas we maintain "
          "a population of reusable memory entries across tasks.")
para_lead("2.3  Experience memory and memory architectures.",
          "ExpeL extracts cross-task insights from trajectories (Zhao et al., 2024); Agent "
          "Workflow Memory induces reusable workflows (Wang et al., 2024); Voyager grows a code "
          "skill library (Wang et al., 2023); Memento retrieves case-based memories without "
          "fine-tuning (Zhou et al., 2025); EvolveR organizes an experience-driven lifecycle "
          "(Wu et al., 2026). Cognitive-architecture frameworks classify such stores as working, "
          "episodic, semantic, and procedural memory (Sumers et al., 2024; Zhang et al., 2024), "
          "and our strategy, case, and pitfall banks are semantic, episodic, and procedural "
          "stores; consolidation edits the stores themselves, not the model. Retrieval-augmented "
          "generation (Lewis et al., 2020) and virtual-context agents such as MemGPT (Packer et "
          "al., 2023) retrieve documents or interaction history without turning outcomes into "
          "reusable rules, and memory-stream agents (Park et al., 2023) reflect over observations "
          "in social simulation. Weight-level counterparts—STaR (Zelikman et al., 2022), ReST "
          "(Gulcehre et al., 2023), and self-rewarding language models (Yuan et al., 2024)—fold "
          "experience into parameters. Our setting sits between these lines: parameters stay "
          "frozen, and improvement must come from distilled, consolidated experience injected in "
          "context.")
para_lead("2.4  Self-evolving systems and their boundaries.",
          "A recent strand studies self-evolving agents broadly: self-play with verifiable "
          "rewards (Absolute Zero, Zhao et al., 2025), self-generated update data (SEAL, Zweiger "
          "et al., 2025), and design-space surveys (Gao et al., 2026). These systems mostly "
          "report end-to-end gains with limited component-level attribution, and their headroom "
          "often comes from base models that strong 2026 models no longer leave on classical "
          "benchmarks. Test-time-compute results further show that compute-bound failures are "
          "better addressed by spending more inference-time computation (Snell et al., 2024)—the "
          "regime our negative controls occupy, and the reason we expect textual memory to have "
          "no leverage there.")
para_lead("2.5  Research gap and positioning.",
          "Three gaps follow. First, task selection is rarely controlled: positive results live "
          "where the baseline has headroom, and the task’s bottleneck type is not varied as a "
          "factor. Second, few works isolate which component—distillation, retrieval, fitness "
          "selection, or consolidation—carries the gain, and fewer still apply consolidation to "
          "a fixed memory offline to separate it from the loop. Third, boundaries are asserted "
          "rather than measured on public benchmarks with rule-based scoring. Table 1 contrasts "
          "representative systems. Our contribution is not a new learning algorithm but (i) a "
          "controlled, task-family-agnostic testbed with rule-based verification and calibrated "
          "difficulty, (ii) a mechanism decomposition—distillation-vs-retrieval, rule-vs-LLM "
          "consolidation, same-memory reconsolidation, a facts-only oracle baseline, and seed "
          "replication—and (iii) an explicit boundary characterization anchored on Plancraft "
          "(Dagan et al., COLM 2025).")
make_table(
    ["Representative work", "Weights", "Experience medium and evolution", "Scope of evidence"],
    [
        ["Reflexion (2023)", "Frozen", "Per-trial verbal reflections; no cross-task store",
         "Single task; no mechanism attribution"],
        ["ExpeL (2024)", "Frozen", "Insight and trajectory pool; similarity retrieval",
         "End-to-end; no component attribution"],
        ["AWM (2024), Voyager (2023)", "Frozen", "Induced workflows; code skill library",
         "End-to-end; open-ended environments"],
        ["Memento (2025)", "Frozen", "Case-based memory (kNN); no fine-tuning",
         "End-to-end; no boundary analysis"],
        ["EvolveR (2026)", "Updated (RL)", "Experience base trained back via RL",
         "Learning curves; limited attribution"],
        ["Absolute Zero, SEAL (2025)", "Updated", "Self-play / self-generated updates",
         "End-to-end; no bottleneck control"],
        ["This work", "Frozen",
         "Strategy/case/pitfall banks with fitness; rule vs. LLM consolidation",
         "Decomposition, facts-only oracle, same-memory test, two seeds, public benchmark, OOD"],
    ],
    widths=[3.5, 1.9, 5.6, 5.0],
    font_size=9.2,
)
caption("Table 1. Representative experience-based and self-evolving systems in relation to "
        "this work.")

# ---------------- 3 method ----------------
heading("3  Method")
para("3.1  The EMSE framework. EMSE (Experience-Memory Self-Evolution) consists of six modules "
     "in a closed loop, with the base model parameters frozen throughout: (1) a task and rule "
     "verifier that performs deterministic checking, giving zero LLM-judge noise and "
     "executable failure feedback; (2) an attempt module constrained to concise reasoning; "
     "(3) an experience distiller that turns successes into reusable strategies and failures "
     "into verifier-grounded diagnoses; (4) a structured memory with strategy, case, and "
     "pitfall banks, each entry carrying a Laplace-smoothed fitness (helped + 1) / (retrieved "
     "+ 2); (5) retrieval and injection using similarity × fitness, or top-fitness direct "
     "injection; and (6) periodic consolidation—the locus of “evolution”—for which the "
     "framework implements two consolidators: a rule-based merger (similarity deduplication "
     "plus fitness pruning) and an LLM-based semantic consolidator instructed to preserve "
     "numbers verbatim. All experiments use DeepSeek-V4.1-Flash-1017 via an OpenAI-compatible "
     "endpoint (thinking disabled; training temperature 0.7, evaluation 0.0; seeds 7 and 11), "
     "with a fixed eval_seed so every run is scored on the same held-out tasks; main runs "
     "cost ~0.5–0.65M tokens each (~30 min).")
para("3.2  Task families and difficulty calibration. Four task modules are implemented in the "
     "framework—Countdown (arithmetic search), MATH (competition mathematics), Sudoku "
     "(constraint satisfaction), and Billing (enterprise pricing)—and Plancraft (Minecraft "
     "crafting) is attached as a public-benchmark adapter. Difficulty is calibrated on a fixed "
     "evaluation set: parameters are tuned until the base model’s success falls in a 20–45% "
     "band. Calibration itself yielded a methodological finding: for Sudoku the "
     "givens-to-difficulty curve is a cliff rather than a slope (47 givens ≈ 85%, 45 ≈ 17%, "
     "40 ≈ 0%), so we adopt a mixed design (25% easy + 75% hard) that places the baseline at "
     "35%.")
para("3.3  Knowledge-acquisition design. Billing hides twelve pricing policies (paper prices, "
     "a 1.8× duplex factor, 85%/92% membership discounts, 10% bulk discount above 100 pages, "
     "a 5.00 weekend surcharge, 6.00 shipping free above a 50.00 subtotal, and 6% tax); "
     "answers are exact to the cent and each failure reveals one policy fact in rotation. "
     "Evaluation uses 40 fixed orders disjoint from training. For Plancraft, 40 training "
     "episodes run with an oracle recipe-retrieval tool so that memory can distill recipe "
     "knowledge; the tool is then removed and a fixed 30-task val.small.easy subset is "
     "evaluated under four conditions: no memory, rule-consolidated memory, LLM-consolidated "
     "memory, and oracle recipe retrieval.")

# ---------------- 4 experiments ----------------
heading("4  Experiments and Results")
para("4.1  Negative controls. Countdown, 30 fixed tasks: four injection modes (none, "
     "similarity retrieval, top-3 lessons, two worked examples) yield 0.57 / 0.57 / 0.57 / "
     "0.47, and a 120-episode loop stays flat (0.37–0.50); with thinking enabled the baseline "
     "is 27/30. Sudoku, 100 episodes: 0.27 / 0.27 / 0.37 against a 0.35 baseline, with "
     "training success declining from 0.48 to 0.35. MATH is saturated (90% without thinking; "
     "85% with thinking). The negative results are not an artifact of disabling thinking: "
     "saturated baselines leave no room for memory.")
para("4.2  Main experiment. Table 2 and Figure 1 summarize Billing on 40 fixed held-out orders. "
     "No memory, placebo memory, a raw-trajectory retrieval bank, and a thinking-enabled "
     "no-memory baseline all achieve 0/40; the facts-only oracle reaches 38/40 = 95%, unchanged "
     "by an added strategy note. Distilled memory reaches 60% (seed 7) and 100% (seed 11) with "
     "rule-based consolidation, and 97.5% (seed 7) and 65% (seed 11) with LLM consolidation. "
     "The best runs (39/40 and 40/40) match the facts-only oracle within one or two tasks; we "
     "do not claim to exceed it. Paired McNemar shows 15:0 discordant pairs favoring LLM "
     "consolidation at seed 7 (p = 6.1×10⁻⁵) and 14:0 favoring rule consolidation at seed 11 "
     "(p = 1.2×10⁻⁴); the two-seed means are 80.0% and 81.3%. The ordering reverses, so LLM "
     "consolidation is not a uniform upgrade.")
doc.add_picture(FIG1, width=Cm(11.2))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
caption("Figure 1. Billing learning curves on the same 40 held-out orders (solid: seed 7; "
        "dashed: seed 11; blue: rule consolidation; red: LLM consolidation); dotted line: "
        "facts-only oracle baseline (38/40 = 0.95).")
make_table(
    ["Task family", "Bottleneck", "Key result (held-out set)"],
    [
        ["Countdown", "Computation / search", "No gain under any injection (0.47–0.57); "
         "120-episode loop flat (0.37–0.50)"],
        ["Sudoku", "Computation / search", "Flat over 100 episodes (0.27–0.37; baseline 0.35)"],
        ["MATH", "Computation / reasoning", "Saturated by the base model (85–90%)"],
        ["Billing", "Knowledge acquisition", "0 → 60–100% (2 seeds × 2 consolidators; peak "
         "40/40); facts-only oracle 38/40"],
        ["Plancraft", "Knowledge + execution", "16.7% → 20.0% (rule) / 43.3% (LLM) memory; "
         "oracle retrieval 80%"],
    ],
    widths=[2.8, 3.6, 9.6],
)
caption("Table 2. Summary of results across five task families.")
para("4.3  Mechanism analyses. (i) Dose–response: with k ground-truth facts pre-given "
     "(k = 0, 4, 8), no-memory stays at 0% and reaches 95% only when all twelve facts are "
     "given—knowledge is conjunctive. Rule-consolidated memory starts at 60% and reaches 90% "
     "with four price facts (92.5% with eight), so memory completes missing knowledge and "
     "numeric precision is the bottleneck; LLM-consolidated memory is already at 97.5% and "
     "stays at 95–97.5% with extra facts. (ii) A raw-trajectory retrieval bank (71 "
     "trajectories, similarity top-6, no distillation) scores 0/40, isolating the "
     "storage/retrieval component; the gain comes from distillation. (iii) A same-memory "
     "reconsolidation test loads each rule-consolidation snapshot, applies the LLM consolidator "
     "to exactly that memory, and re-evaluates: ep20 drops from 42.5% to 17.5% (two "
     "independent samples), mid-training snapshots stay at 60%, and ep100 improves by 5pp. The "
     "rule pass had already merged away the correct A4-BW price (0.20 became 0.10) at ep20, so "
     "offline reconsolidation cannot recover it; consolidation must replace rule-based merging "
     "inside the loop, not follow it. The failure modes are symmetric: the seed-7 rule memory "
     "retains contradictory values (0.10 and 0.20), and the seed-11 LLM memory loses the gold "
     "85% constant through semantic abstraction (11 of its 14 failures are gold-member "
     "orders). Numeric fidelity, not the consolidator label, is the binding constraint. "
     "(iv) Out-of-distribution orders of 300–600 pages (training covered 8–260 pages) are "
     "solved 30/30 with memory versus 0/30 without.")
para("4.4  Public-benchmark anchoring. On the fixed 30-task Plancraft subset we observe 5/30 "
     "(16.7%) without memory, 6/30 (20.0%) with rule-consolidated memory, 13/30 (43.3%) with "
     "LLM-consolidated memory, and 24/30 (80%) with oracle recipe retrieval. The rule-memory "
     "gain is not significant (Fisher p = 1.00); LLM memory versus no memory yields p = 0.047 "
     "(uncorrected), and rule versus LLM memory p = 0.065 (McNemar); with n = 30 these are "
     "directional. Memory entries contain auditable recipes (“slabs: place the ingredient in "
     "one horizontal row, e.g., C1–C3”). Plancraft is a hybrid knowledge + execution "
     "bottleneck (oracle cap 80%), on which semantic consolidation transfers better than raw "
     "distillation but remains far from the ceiling. Earlier partial runs mixed different task "
     "subsets; this fixed-subset rerun is authoritative.")

# ---------------- 5 discussion ----------------
heading("5  Discussion and Limitations")
para("Across the five task families tested, the effectiveness of in-context self-evolution is "
     "associated with the task’s bottleneck type. When the task is computation- or "
     "search-bound (Countdown, Sudoku, saturated MATH), textual experience has no leverage; "
     "when the bottleneck is knowledge the model lacks—knowledge that can be written down and "
     "reused across tasks (Billing policies, Plancraft recipes)—distilled memory completes the "
     "knowledge and lifts success far above the no-memory baseline. Two findings constrain the "
     "story. First, the consolidator ranking reverses across two seeds while the means are "
     "nearly equal: rule consolidation preserves contradictory numbers, while LLM "
     "consolidation can abstract away a critical constant. "
     "Second, consolidation cannot be applied post hoc: a same-memory "
     "reconsolidation of rule-consolidated snapshots does not recover lost values. Limitations "
     "are fourfold: two seeds with 30–40-item evaluation sets leave wide confidence intervals; "
     "only one model is used, since cross-model transfer was blocked by API latency (50–180 s "
     "per call) and is left to local deployment; Plancraft covers only the easy split; and "
     "numeric fidelity depends on the consolidator.")

# ---------------- 6 future plan ----------------
heading("6  Future Plan")
para("6.1  Milestones and timeline. Working backwards from the defense (May 2027), the "
     "milestones are listed in Table 3. The second seed is complete; the next robustness step "
     "is a third seed, n ≥ 100 evaluation sets, a numeric cross-checking consolidator, and a "
     "locally deployed second model for cross-model transfer.")
make_table(
    ["Timeline", "Work", "Deliverable & acceptance"],
    [
        ["Dec 2026 – Jan 2027",
         "Robustness: ≥3 seeds, n ≥ 100, numeric-aware consolidation, local second model", "Main results as mean ± variance; cross-model report"],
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
caption("Table 3. Milestones and timeline.")
para("6.2  Research risks, likelihood, impact, and mitigation. Risks are stated as threats to "
     "validity rather than infrastructure incidents (Table 4). The most serious threat is "
     "construct validity—the positive result lives in a synthetic billing task—followed by "
     "replication and model dependence; each has a concrete mitigation.")
make_table(
    ["Risk", "Likelihood", "Impact", "Mitigation"],
    [
        ["Construct validity: the task may be built to favor memory", "Medium",
         "High", "Plancraft anchor; placebo/trajectory/thinking baselines; OOD; facts-only "
         "oracle"],
        ["Replication: may not survive seeds, larger n, or other models", "Medium-High",
         "Medium", "≥3 seeds; n ≥ 100; second model; report mean ± variance"],
        ["Model dependence: findings may be model-specific", "Medium", "High",
         "Local open-weight replication; claims scoped to tested models"],
        ["Schedule: experiments vs. writing compete for time", "Medium", "High",
         "Milestones; weekly check; descope extensions first"],
    ],
    widths=[5.8, 1.9, 1.5, 6.8],
    font_size=9.0,
)
caption("Table 4. Research risks, likelihood, impact, and mitigation.")
para("6.3  Fallback plan. If the main result does not survive multi-seed and larger-sample "
     "validation, the thesis pivots to a boundary-conditions and mechanism study supported by "
     "the public-benchmark replication, the negative controls, and the numeric-fidelity "
     "analysis. If external benchmarks cannot be extended within budget, the work concentrates "
     "on the Billing analyses—dose–response, out-of-distribution generalization, and the "
     "consolidator crossover; if the online endpoint becomes unavailable, an open-weight "
     "7–8B model re-runs the pipeline locally, at a migration cost still to be validated.")

# ---------------- 7 conclusion ----------------
heading("7  Conclusion")
para("In the five task families and the single base model tested, in-context self-evolution "
     "pays off when the bottleneck is missing, reusable knowledge, not when it is computation "
     "or search. On the knowledge task, distilled memory lifts held-out success from 0% to "
     "60–100% across two seeds and two consolidators, reaching the level of a facts-only "
     "oracle, while placebo memory, raw-trajectory retrieval, and thinking-enabled baselines "
     "stay at 0%. The consolidator comparison is deliberately reported as a caution: its "
     "ranking reverses across seeds, and both failure modes are numeric-fidelity failures. "
     "The next step is a numerically grounded consolidator with more seeds and larger "
     "evaluation sets, and a cross-model replication.")

# ---------------- references ----------------
from docx.enum.section import WD_SECTION
ref_sec = doc.add_section(WD_SECTION.CONTINUOUS)
ref_sec.top_margin = Cm(2.0)
ref_sec.bottom_margin = Cm(2.0)
ref_sec.left_margin = Cm(2.2)
ref_sec.right_margin = Cm(2.2)
import docx.oxml.ns as _ns
_cols = ref_sec._sectPr.xpath("./w:cols")[0]
_cols.set(_ns.qn("w:num"), "2")
_cols.set(_ns.qn("w:space"), "340")
heading("References", before=6)
refs = [
    "Brown T, Mann B, Ryder N, et al. Language models are few-shot learners. NeurIPS 2020.",
    "Dong Q, Li L, Dai D, et al. A survey on in-context learning. arXiv:2301.00234, 2024.",
    "Kirkpatrick J, Pascanu R, Rabinowitz N, et al. Overcoming catastrophic forgetting in neural networks. PNAS 2017.",
    "Madaan A, Tandon N, Gupta P, et al. Self-Refine: Iterative refinement with self-feedback. NeurIPS 2023.",
    "Shinn N, Cassano F, Gopinath A, et al. Reflexion: Language agents with verbal reinforcement learning. NeurIPS 2023.",
    "Huang J, Chen X, Mishra S, et al. Large language models cannot self-correct reasoning yet. ICLR 2024.",
    "Kamoi R, Das S, Jiao Y, et al. When can LLMs actually correct their own mistakes? A critical survey of self-correction of LLMs. TACL 2024.",
    "Yang C, Wang X, Lu Y, et al. Large language models as optimizers. ICLR 2024.",
    "Zhao A, Huang D, Xu Q, et al. ExpeL: LLM agents are experiential learners. AAAI 2024.",
    "Wang Z Z, Mao J, Fried D, Neubig G. Agent Workflow Memory. arXiv:2409.07429, 2024.",
    "Wang G, Xie Y, Jiang Y, et al. Voyager: An open-ended embodied agent with large language models. TMLR 2024.",
    "Zhou H, Chen Y, Guo S, et al. Memento: Fine-tuning LLM agents without fine-tuning LLMs. arXiv:2508.16153, 2025.",
    "Wu R, Wang X, Mei Y, et al. EvolveR: Self-evolving LLM agents through an experience-driven lifecycle. ICML 2026.",
    "Sumers T R, Yao S, Narasimhan K, Griffiths T L. Cognitive architectures for language agents. TMLR 2024. arXiv:2309.02427.",
    "Zhang Z, Bo X, Ma C, et al. A survey on the memory mechanism of large language model based agents. arXiv:2404.13501, 2024.",
    "Lewis P, Perez E, Piktus A, et al. Retrieval-augmented generation for knowledge-intensive NLP tasks. NeurIPS 2020.",
    "Packer C, Wooders S, Lin K, et al. MemGPT: Towards LLMs as operating systems. arXiv:2310.08560, 2023.",
    "Park J S, O'Brien J C, Cai C J, et al. Generative agents: Interactive simulacra of human behavior. UIST 2023.",
    "Zelikman E, Wu Y, Mu J, Goodman N. STaR: Bootstrapping reasoning with reasoning. NeurIPS 2022.",
    "Gulcehre C, Paine T L, Srinivasan S, et al. Reinforced self-training (ReST) for language modeling. arXiv:2308.08998, 2023.",
    "Yuan W, Pang R Y, Cho K, et al. Self-rewarding language models. ICML 2024.",
    "Zhao A, Wu Y, Yue J, et al. Absolute Zero: Reinforced self-play reasoning with zero data. NeurIPS 2025.",
    "Zweiger A, Pari J, Guo H, Aky\u00fcrek E. SEAL: Self-adapting language models. arXiv:2506.10943, 2025.",
    "Gao H, et al. A survey of self-evolving agents: What, when, how, and where to evolve on the path to artificial super intelligence. TMLR 2026. arXiv:2507.21046.",
    "Snell C, Lee J, Xu K, Kumar A. Scaling LLM test-time compute optimally can be more effective than scaling model parameters. arXiv:2408.03314, 2024.",
    "Dagan G, Keller F, Lascarides A. Plancraft: An evaluation benchmark for LLM planning. COLM 2025.",
]
for i, ref in enumerate(refs, 1):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.left_indent = Cm(0.55)
    p.paragraph_format.first_line_indent = Cm(-0.55)
    r = p.add_run(f"[{i}] {ref}")
    r.font.name = "Times New Roman"
    r.font.size = Pt(7.5)

out = os.path.join(OUT_DIR, "Midterm_Report.docx")
doc.save(out)
print("saved", out)
