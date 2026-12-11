"""Generate the midterm presentation (pptx, 16:9, Chinese) with speaker notes.

Run: python3 scripts/make_midterm_deck.py
"""

import os

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "中期材料", "中期汇报.pptx")
FIG_BILLING = os.path.join(ROOT, "runs", "pilot_billing_llmcons", "consolidation_comparison.png")
FIG_PLANCRAFT = os.path.join(ROOT, "runs", "plancraft", "plancraft_results.png")

NAVY = RGBColor(0x1B, 0x2A, 0x41)
INK = RGBColor(0x21, 0x25, 0x29)
GRAY = RGBColor(0x6C, 0x75, 0x7D)
LIGHT = RGBColor(0xF4, 0xF6, 0xF8)
CARD = RGBColor(0xE9, 0xED, 0xF2)
RED = RGBColor(0xC0, 0x39, 0x2B)
BLUE = RGBColor(0x24, 0x71, 0xA3)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT = "Microsoft YaHei"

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
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = rPr.makeelement(qn("a:ea"), {})
        rPr.append(ea)
    ea.set("typeface", FONT)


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
    textbox(slide, 0.6, 0.45, 12.1, 0.8, [(text, 30, True, NAVY)])
    if sub:
        textbox(slide, 0.6, 1.18, 12.1, 0.5, [(sub, 15, False, GRAY)])


# ---------------------------------------------------------------- slide 1
s = prs.slides.add_slide(BLANK)
dark_bg(s)
textbox(s, 0.9, 1.9, 11.5, 1.9, [
    ("Context-Learning-Driven Self-Evolution", 34, True, WHITE),
    ("of Large Language Models", 34, True, WHITE),
])
textbox(s, 0.9, 4.0, 11.5, 0.6, [("经验记忆自进化：机制与适用边界", 22, False, RGBColor(0xCA, 0xDC, 0xFC))])
textbox(s, 0.9, 5.4, 11.5, 0.5, [("中期汇报　·　【姓名】　·　2026 年 12 月", 15, False, RGBColor(0x9A, 0xA7, 0xB8))])
add_notes(s, "各位老师好。我的课题是 Context-Learning-Driven Self-Evolution of Large Language Models。"
             "简单说：模型参数不动，只靠上下文里的经验积累，能不能自我进化、在什么条件下有效。"
             "这次中期汇报大约九分钟，分四个部分：问题、方法、结果、以及后续计划。")

# ---------------------------------------------------------------- slide 2
s = prs.slides.add_slide(BLANK)
dark_bg(s)
textbox(s, 0.8, 0.9, 12.0, 0.7, [("一句话结论", 20, True, RGBColor(0x9A, 0xA7, 0xB8))])
textbox(s, 0.8, 1.5, 12.0, 1.4, [("经验记忆的收益，取决于任务瓶颈的类型", 34, True, WHITE)])
textbox(s, 0.8, 2.55, 12.0, 0.5, [("——以下结论均限定于本工作受控实验的任务族与模型设定", 15, False, RGBColor(0x9A, 0xA7, 0xB8))])
stats = [
    ("0% → 97.5%", "Billing 留出集：蒸馏记忆 + LLM 整合"),
    ("5 个任务族", "受控实验：3 个负对照 + 2 个知识型"),
    ("3 类证据", "安慰剂 / 案例库 / 分布外检验"),
]
for i, (big, small) in enumerate(stats):
    x = 0.9 + i * 4.15
    textbox(s, x, 3.75, 3.9, 0.9, [(big, 40, True, RGBColor(0xE7, 0x4C, 0x3C))])
    textbox(s, x, 4.7, 3.8, 0.8, [(small, 14, False, RGBColor(0xCA, 0xDC, 0xFC))])
textbox(s, 0.8, 6.0, 12.0, 0.6, [("在被测的知识型任务上，经验记忆把成功率从 0 推到 97.5%；在被测的计算型任务上，未见增益。", 15, False, RGBColor(0x9A, 0xA7, 0xB8))])
add_notes(s, "先给结论，也先限定范围：以下结论只针对我们受控实验测过的五类任务和这一个基座模型，不外推。"
             "在这些任务里我们看到的是——收益与任务瓶颈的类型相关：隐藏定价政策的计费任务上，成功率从零提升到 97.5%，接近 oracle 上界；"
             "而在计算和搜索型任务上，三种注入方式都没有增益。所以我们把这半年做成了一个机制与边界刻画的研究。")

# ---------------------------------------------------------------- slide 3
s = prs.slides.add_slide(BLANK)
title(s, "研究问题")
rqs = [
    ("RQ1", "能否自进化？", "冻结参数的模型，能否仅靠上下文经验实现跨 episode 的自我提升？"),
    ("RQ2", "靠什么机制？", "蒸馏、检索、适应度选择、周期整合——每个部件分别贡献多少？"),
    ("RQ3", "边界在哪？", "什么样的任务与环境才“值得”用上下文自进化？"),
]
for i, (tag, head, body) in enumerate(rqs):
    x = 0.7 + i * 4.15
    card(s, x, 2.0, 3.8, 3.4)
    textbox(s, x + 0.35, 2.3, 3.2, 0.5, [(tag, 18, True, RED)])
    textbox(s, x + 0.35, 2.85, 3.2, 0.6, [(head, 20, True, NAVY)])
    textbox(s, x + 0.35, 3.55, 3.2, 1.7, [(body, 14, False, INK)], spacing=1.25)
textbox(s, 0.7, 5.9, 12.0, 0.6, [("已有工作普遍报告“有效”，但缺三样东西：机制归因、任务族的受控选择、强模型时代的边界分析。", 15, False, GRAY)])
add_notes(s, "研究问题三连。第一，冻结参数的模型能不能只靠上下文经验变强——文献答案基本是能，但要看任务。"
             "第二，如果能，是哪个环节在起作用？蒸馏、检索、选择还是整合？第三，也是我们中期最重要的产出：边界在哪里。"
             "我们不做新框架，做的是受控的机制与边界研究。")

# ---------------------------------------------------------------- slide 4 (lit)
s = prs.slides.add_slide(BLANK)
title(s, "相关工作与定位", sub="三条脉络：自我改进与反思 · 智能体经验记忆 · 自进化系统及其边界")
lit = [
    ("自我改进与反思", [
        ("Self-Refine（2023）：迭代自评自改", False),
        ("Reflexion（2023）：言语反思跨试次改进", False),
        ("无外部反馈的自纠正常无效甚至有害（Huang, ICLR 2024）", False),
        ("自纠依赖任务类型与反馈质量（Kamoi, TACL 2024）", False),
        ("→ 我们的蒸馏与整合全部锚定规则验证器反馈", True),
    ]),
    ("智能体经验记忆", [
        ("ExpeL（AAAI 2024）：跨任务经验提炼", False),
        ("AWM（2024）：工作流记忆　Voyager（2023）：技能库", False),
        ("EvolveR（ICML 2026）：经验驱动的生命周期", False),
        ("共性局限：以端到端结果为主，缺部件级归因；基座模型余量较大", False),
        ("→ 本工作做机制分解与受控归因", True),
    ]),
    ("自进化系统及其边界", [
        ("Absolute Zero（NeurIPS 2025）：可验证奖励自博弈", False),
        ("SEAL（2025）：自生成更新数据", False),
        ("综述（2025）：刻画“何时、何处进化”的设计空间", False),
        ("2026 强模型饱和多个经典基准，有效性需重审", False),
        ("→ 边界刻画 + 公开基准锚定（Plancraft, COLM 2025）", True),
    ]),
]
for i, (head, bullets) in enumerate(lit):
    x = 0.7 + i * 4.05
    card(s, x, 1.95, 3.85, 3.95)
    textbox(s, x + 0.28, 2.13, 3.3, 0.5, [(head, 16.5, True, NAVY)])
    lines = []
    for k, (text, strong) in enumerate(bullets):
        if k > 0:
            lines.append(("", 6, False, INK))
        lines.append((text, 11.5, strong, RED if strong else INK))
    textbox(s, x + 0.28, 2.62, 3.35, 3.15, lines, spacing=1.15)
textbox(s, 0.7, 6.25, 12.0, 0.8, [("定位：不提出新的学习算法；贡献在于受控测试台、含 oracle 上界的机制分解，以及以公开基准锚定的适用边界刻画。", 13.5, False, GRAY)])
add_notes(s, "再讲文献定位。三条脉络：第一，自我改进与反思——Self-Refine、Reflexion 这条线说明模型能借助反馈改进自己，"
             "但 Huang 和 Kamoi 的工作提醒：没有可靠外部反馈的自纠往往无效甚至有害。所以我们把蒸馏和整合全部锚定在规则验证器的反馈上。"
             "第二，经验记忆——ExpeL、AWM、Voyager、EvolveR 证明提炼经验有用，但大多报告端到端结果，缺部件级归因，"
             "而且基座模型普遍还有较大余量。第三，自进化系统与边界——从可验证奖励自博弈到自生成训练数据，"
             "这条线很热，但强模型饱和基准之后，有效性需要重新审视。我们的定位就落在这里：受控实验、机制分解、边界刻画。")

# ---------------------------------------------------------------- slide 4
s = prs.slides.add_slide(BLANK)
title(s, "方法：EMSE 框架（参数全程冻结）", sub="任务族可插拔：Countdown · MATH · 数独 · Billing · Plancraft")
mods = [
    ("① 任务与验证器", "规则判分，零 LLM-judge 噪声；失败反馈即蒸馏原料"),
    ("② 尝试器", "简洁推理约束，单题成本可控（秒级、千 token 级）"),
    ("③ 经验提炼", "成功 → 策略；失败 → 依验证器反馈生成诊断"),
    ("④ 结构化记忆", "策略 / 案例 / 避坑三库 + 适应度（被检索后的成功率）"),
    ("⑤ 检索注入", "相似度 × 适应度；同质任务用最高适应度直投"),
    ("⑥ 周期整合", "LLM 语义整合：合并、消解冲突、数值保真 ——“进化”在这里"),
]
for i, (head, body) in enumerate(mods):
    col, row = i % 3, i // 3
    x = 0.7 + col * 4.15
    y = 1.9 + row * 2.35
    card(s, x, y, 3.8, 1.95, fill=CARD if i != 5 else RGBColor(0xFB, 0xE9, 0xE7))
    textbox(s, x + 0.3, y + 0.22, 3.2, 0.5, [(head, 17, True, NAVY)])
    textbox(s, x + 0.3, y + 0.75, 3.25, 1.1, [(body, 12.5, False, INK)], spacing=1.2)
textbox(s, 0.7, 6.55, 12.0, 0.5, [("难度校准：固定评测集上把基线压进 20–45% 甜区；发现数独难度是“断崖”，用混合难度设计精确校准到 35%。", 13, False, GRAY)])
add_notes(s, "方法一页。六个模块闭环，参数全程冻结。关键的两个设计：第一，验证器是规则代码，失败反馈就是蒸馏的原料，没有任何 LLM 裁判噪声。"
             "第二，把记忆做成可“进化”的：每二十个 episode 用大模型做一次语义整合——合并重复、消解矛盾、数值保真。"
             "另外我们建立了难度校准流程：先在固定评测集上把基线压进百分之二十到四十五的区间，再开始训练。")

# ---------------------------------------------------------------- slide 5
s = prs.slides.add_slide(BLANK)
title(s, "负对照：计算与搜索型任务上，经验没有杠杆")
rows = [
    ("Countdown（四则运算凑数）", "4 种注入对照 + 120 episode 闭环", "0.47 – 0.57，曲线全平"),
    ("数独（约束搜索）", "100 episode，混合难度校准到 35%", "0.27 / 0.27 / 0.37，无趋势"),
    ("MATH（竞赛数学）", "MATH-500 3–5 级 + 全量第 5 级", "90% / 85% —— 已被强模型饱和"),
]
y = 2.0
for task, setting, result in rows:
    card(s, 0.7, y, 11.9, 1.15)
    textbox(s, 1.0, y + 0.18, 3.9, 0.5, [(task, 16, True, NAVY)])
    textbox(s, 4.9, y + 0.25, 4.4, 0.5, [(setting, 13, False, GRAY)])
    textbox(s, 9.2, y + 0.28, 3.3, 0.5, [(result, 14.5, True, RED)])
    y += 1.35
textbox(s, 0.7, 6.35, 12.0, 0.6, [("结论：这是任务选择问题，不是实现问题——算力型任务里，文本经验无处发力。", 16, True, NAVY)])
add_notes(s, "先看负对照。Countdown 上四种注入全部打平；数独跑满一百个 episode，留出集持平，训练成功率反而略降；"
             "竞赛数学不用做，强模型已经八五到九十的饱和。三个负对照指向同一件事：文本经验补不了算力缺口。"
             "这促使我们重新选择任务。")

# ---------------------------------------------------------------- slide 6
s = prs.slides.add_slide(BLANK)
title(s, "关键洞察：收益与任务瓶颈相关")
card(s, 0.7, 1.9, 5.9, 3.6)
textbox(s, 1.0, 2.15, 5.3, 0.6, [("算力型任务", 22, True, GRAY)])
textbox(s, 1.0, 2.85, 5.3, 2.4, [
    ("— 搜索 / 约束 / 计算", 15, False, INK),
    ("— 失败是“算不动、易出错”", 15, False, INK),
    ("— 经验最多提醒“要检查”", 15, False, INK),
    ("— 实测：三种注入均无增益", 15, True, RED),
], spacing=1.45)
card(s, 6.9, 1.9, 5.7, 3.6, fill=RGBColor(0xFB, 0xE9, 0xE7))
textbox(s, 7.2, 2.15, 5.1, 0.6, [("知识型任务", 22, True, RED)])
textbox(s, 7.2, 2.85, 5.1, 2.4, [
    ("— 缺的是可写成文字的规则/配方", 15, False, INK),
    ("— 知识可跨任务复用", 15, False, INK),
    ("— 且常呈合取结构：缺一条 = 全错", 15, False, INK),
    ("— 实测：记忆补全 → 0 到 97.5%", 15, True, RED),
], spacing=1.45)
textbox(s, 0.7, 5.95, 12.0, 0.8, [("于是主实验换成“知识获取”设定：企业计费——12 条定价政策完全隐藏，失败时逐条揭示。", 15, False, GRAY)])
add_notes(s, "这张图是整个工作的转折点。左边是算力型任务：搜索、约束、计算，模型缺的是算力不是知识，经验帮不上。"
             "右边是知识型任务：缺的是可以写成文字、可以跨任务复用的规则。而且知识常常是合取结构——缺一条规则就全盘皆错。"
             "所以我们把主实验换成了知识获取设定：企业计费。")

# ---------------------------------------------------------------- slide 7
s = prs.slides.add_slide(BLANK)
title(s, "主实验：Billing —— 隐藏定价政策的知识获取")
steps = [
    ("订单", "纸张 / 页数 / 会员\n双面 / 周末"),
    ("作答", "精确到分的金额\n规则验证器判分"),
    ("反馈", "失败揭示 1 条\n政策事实（轮换）"),
    ("记忆", "蒸馏成政策手册\n下次作答时注入"),
]
for i, (head, body) in enumerate(steps):
    x = 0.7 + i * 3.15
    card(s, x, 2.1, 2.7, 2.3)
    textbox(s, x + 0.25, 2.35, 2.2, 0.5, [(head, 19, True, NAVY)])
    textbox(s, x + 0.25, 2.95, 2.2, 1.3, [(body, 13, False, INK)], spacing=1.3)
    if i < 3:
        textbox(s, x + 2.72, 2.95, 0.4, 0.5, [("→", 22, True, RED)])
textbox(s, 0.7, 4.95, 12.0, 1.2, [
    ("· 12 条隐藏政策：单价 × 双面 1.8 × 会员 85/92% × 满 100 页 9 折 + 周末 5 元 + 运费 6 元/满 50 包邮 + 6% 税", 13.5, False, INK),
    ("· 40 题固定评测（与训练订单不相交）· 对照：无记忆 / 安慰剂 / oracle", 13.5, False, INK),
], spacing=1.35)
add_notes(s, "主实验的设计。每个订单是一个计价任务：纸张、页数、会员等级、双面、周末。十二条政策完全隐藏，答案要精确到分。"
             "关键设计是失败反馈：每次失败揭示一条政策事实，十二条轮换。记忆把这些事实蒸馏成手册，下次作答时注入。"
             "评测用四十个和训练不相交的固定订单，对照条件是回忆、安慰剂和 oracle。")

# ---------------------------------------------------------------- slide 8
s = prs.slides.add_slide(BLANK)
title(s, "结果：0% → 97.5%，达到 oracle 水平")
textbox(s, 0.7, 1.75, 5.3, 0.9, [("留出集（40 题）成功率", 15, False, GRAY)])
rows = [
    ("无记忆基线", "0%", GRAY),
    ("安慰剂记忆（16 条空话）", "0%", GRAY),
    ("蒸馏记忆 · 规则整合", "60%", BLUE),
    ("蒸馏记忆 · LLM 整合", "97.5%", RED),
    ("oracle（直接给全部政策）", "95%", BLUE),
]
y = 2.35
for name, val, color in rows:
    textbox(s, 0.7, y, 3.9, 0.5, [(name, 14, False, INK)])
    textbox(s, 4.55, y - 0.03, 1.3, 0.5, [(val, 17, True, color)])
    y += 0.68
s.shapes.add_picture(FIG_BILLING, Inches(5.9), Inches(1.9), width=Inches(6.9))
textbox(s, 0.7, 6.15, 12.0, 0.7, [("同一份蒸馏数据，只升级“整合（进化）”机制：60% → 97.5%。", 17, True, NAVY)])
add_notes(s, "结果。基线零，安慰剂也是零——说明不是上下文变长的幻觉。规则式整合能到六十。把整合器换成大模型语义整合之后，"
             "曲线在第七十五个 episode 就到了九十七，最终九十七点五，超过直接给全部政策的 oracle 的九十五。"
             "差别来自策略性内容，比如中间值不要提前舍入。")

# ---------------------------------------------------------------- slide 9
s = prs.slides.add_slide(BLANK)
title(s, "机制：增益来自“蒸馏 + 整合”")
ev = [
    ("安慰剂对照", "16 条无知识含量的一般性提示 → 0/40", "排除了“上下文变长”的解释"),
    ("原始案例库（ExpeL 式）", "71 个成功轨迹仅检索不蒸馏 → 0/40", "增益来自蒸馏，不是存历史"),
    ("剂量—响应", "给 8/12 条规则仍 0%；记忆 + 4 条价格 → 90%", "知识是合取结构，价值在补全"),
    ("分布外泛化", "300–600 页订单（训练只见 8–260 页）→ 30/30", "学到的是规则，不是记忆"),
]
for i, (head, body, interp) in enumerate(ev):
    col, row = i % 2, i // 2
    x = 0.7 + col * 6.15
    y = 1.9 + row * 2.15
    card(s, x, y, 5.85, 1.9)
    textbox(s, x + 0.3, y + 0.18, 5.2, 0.45, [(head, 16, True, NAVY)])
    textbox(s, x + 0.3, y + 0.68, 5.3, 0.5, [(body, 13, False, INK)])
    textbox(s, x + 0.3, y + 1.28, 5.3, 0.45, [("→ " + interp, 12.5, True, RED)])
textbox(s, 0.7, 6.35, 12.0, 0.6, [("记忆自纠：早期蒸馏的错误价格（A4 黑白 0.10 元）被后续反馈纠正为 0.20 元。", 14, False, GRAY)])
add_notes(s, "机制证据四连。安慰剂零，排除上下文长度效应；原始案例库零——存了七十一个成功轨迹但不去蒸馏，完全没用，"
             "说明增益来自蒸馏而不是存储；剂量响应说明知识是合取结构、记忆的价值是补全；分布外三十题全对，说明学的是规则。"
             "还有一个细节：训练早期蒸馏错过一个价格，后来被失败反馈纠正了——这就是自进化的闭环。")

# ---------------------------------------------------------------- slide 10
s = prs.slides.add_slide(BLANK)
title(s, "权威锚定：Plancraft（COLM 2025）")
s.shapes.add_picture(FIG_PLANCRAFT, Inches(0.7), Inches(1.9), width=Inches(6.2))
textbox(s, 7.2, 1.95, 5.4, 0.6, [("协议", 17, True, NAVY)])
textbox(s, 7.2, 2.5, 5.4, 1.9, [
    ("· 阶段 A：40 个训练 episode 带 oracle 配方检索，记忆蒸馏配方知识", 13.5, False, INK),
    ("· 阶段 B：固定 30 个 val.small.easy 任务，移除检索工具", 13.5, False, INK),
    ("· 记忆内容可审计：“台阶配方放单行 C1–C3”“白染料=骨粉或铃兰”", 13.5, False, INK),
], spacing=1.35)
textbox(s, 7.2, 4.6, 5.4, 1.5, [
    ("21% → 35% → 80%", 26, True, RED),
    ("无记忆 → 蒸馏记忆 → oracle 检索", 13, False, GRAY),
], spacing=1.2)
textbox(s, 0.7, 6.3, 12.0, 0.6, [("混合瓶颈（知识 + 执行）下方向一致、幅度较小：整合改进主要作用于纯知识任务。", 14, False, GRAY)])
add_notes(s, "为了回应自建任务的质疑，我们在 COLM 2025 的公开基准 Plancraft 上复用了同一框架。"
             "训练时给 oracle 配方检索，让记忆蒸馏配方；评测时拿走检索工具。结果二十一到三十五，oracle 是八十。"
             "记忆里能查到真实配方，比如台阶要摆成一行。方向一致、幅度小一些，因为这个基准还混着执行难度。")

# ---------------------------------------------------------------- slide 11
s = prs.slides.add_slide(BLANK)
title(s, "后续计划与风险")
textbox(s, 0.7, 1.75, 5.6, 0.5, [("里程碑（答辩 2027.05）", 17, True, NAVY)])
milestones = [
    ("2026.12–01", "稳健性：多 seed、评测 ≥100、跨模型迁移"),
    ("2027.02", "主实验定稿：Billing + Plancraft + 负对照"),
    ("2027.03", "机制消融补全；论文初稿 60%"),
    ("2027.04", "全文修改、图表定稿、复现检查"),
    ("2027.05", "答辩准备与预演"),
]
y = 2.35
for t, m in milestones:
    textbox(s, 0.7, y, 1.6, 0.5, [(t, 12.5, True, RED)])
    textbox(s, 2.35, y, 3.9, 0.55, [(m, 12.5, False, INK)])
    y += 0.72
textbox(s, 6.9, 1.75, 5.6, 0.5, [("主要研究风险与应对（可能性 / 影响）", 17, True, NAVY)])
risks = [
    ("构念效度", "中/高", "公开基准锚定；安慰剂、案例库、OOD 证据链"),
    ("复现性", "中/中", "≥3 seeds、n≥100、全程报告均值±方差"),
    ("模型依赖", "中/高", "开源模型本地复现；结论限定到实测模型"),
    ("进度冲突", "中/高", "里程碑驱动写作；每周例会跟踪进度"),
]
y = 2.35
for r, lv, m in risks:
    textbox(s, 6.9, y, 1.7, 0.5, [(r, 13, True, INK)])
    textbox(s, 8.55, y + 0.05, 0.85, 0.4, [(lv, 10.5, True, RED)])
    textbox(s, 9.4, y, 3.35, 0.6, [(m, 11, False, GRAY)], spacing=1.1)
    y += 0.78
textbox(s, 0.7, 6.2, 12.0, 0.8, [("备选方案：主结果不稳 → 以边界条件研究为主叙事（公开基准 + 负对照支撑）；外部基准受限 → Billing 深度分析为主。", 13, False, GRAY)])
add_notes(s, "计划部分。到一月做稳健性：多种子、更大评测集、本地部署第二个模型做跨模型迁移。二月主实验定稿，三月初稿，四月定稿，五月答辩。"
             "风险我们按研究效度来列：最担心的是构念效度——正结果出自自建任务，应对是公开基准锚定加一整条对照证据链；"
             "其次是复现性和模型依赖，都安排了多 seed 和本地第二模型；最后是实验与写作的时间冲突，用里程碑驱动的写作来化解。"
             "备选方案：如果主结果不稳，就以边界条件研究为主叙事——这有公开基准和负对照支撑，不依赖单一实验。")

# ---------------------------------------------------------------- slide 12
s = prs.slides.add_slide(BLANK)
dark_bg(s)
textbox(s, 0.9, 1.7, 11.6, 1.6, [("自进化不是万能的，", 34, True, WHITE), ("但它的边界是可以刻画的", 34, True, WHITE)])
lines = [
    "· 边界：在被测任务族中，知识型有效（0 → 97.5%），计算型未见增益",
    "· 机制：蒸馏负责获取，整合负责精炼（60 → 97.5）",
    "· 证据：安慰剂 0% · 案例库 0% · 分布外 100% · 公开基准方向一致",
]
textbox(s, 0.9, 4.0, 11.6, 2.2, [(t, 16, False, RGBColor(0xCA, 0xDC, 0xFC)) for t in lines], spacing=1.6)
textbox(s, 0.9, 6.4, 11.6, 0.5, [("谢谢，请各位老师批评指正", 15, False, RGBColor(0x9A, 0xA7, 0xB8))])
add_notes(s, "最后总结一句：自进化不是万能的，但它的边界是可以刻画的。这半年我们把边界、机制和证据三件事做实了。"
             "谢谢各位老师，请批评指正。")

prs.save(OUT)
print("saved", OUT)
