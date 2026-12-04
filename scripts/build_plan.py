# -*- coding: utf-8 -*-
"""Lesson plan (Word, A4 landscape, right to left) on the Bahrain Teachers College template, then PDF through Word.

    python -X utf8 <skill>/scripts/build_plan.py --project <dir>            -> plan/lesson-plan.docx + .pdf, then a check
    python -X utf8 <skill>/scripts/build_plan.py --project <dir> --no-pdf   Word file only (no Microsoft Word needed)
    python -X utf8 <skill>/scripts/build_plan.py --project <dir> --check    the check alone

Everything comes from project.json (student, lesson, objective, units, pretest, paths, goal, plan, links).
Template: red EA0000 banners, grey F2F2F2 labels, right-to-left tables, Sakkal Majalla (installed with Windows).
Blocks, in the template's order: General info · Lesson info (prior knowledge = the units, new concepts, materials,
competencies / 21st-century skills) · Warm-up · Introduction · Content table (time / objective with Bloom level /
materials & strategies / procedures with teacher and student roles / assessment) with the pretest, the three path
activities and the goal WebAR activity with its assessment · Closing · 21st-century skills · Annex: links with QR.

Optional keys read when present: units[].bloom (Bloom level of a unit; default by kind), plan.minutes
({"warmup":5,"intro":5,"pretest":20,"path_activity":20,"path_assessment":5,"goal_activity":10,"goal_assessment":6,
"closing":5}), plan.competencies [..], plan.logo_right / plan.logo_left (image paths inside the project),
pretest.teacher / pretest.student / pretest.strategy, activity.fallback, activity.materials, assessment.pass,
links.pretest / links.pathN_activity / links.pathN_assessment / links.goal_activity / links.goal_assessment.
Link defaults when not given: pretest = site_base, pathN assessment = site_base + "pathN.html",
goal assessment = site_base + "goal.html", game = site_base + "game/", tour360 = site_base + "tour360/",
WebAR = links.goal_webar / links.pathN_webar.

Word traps handled (found when building the college template before):
- Sakkal Majalla Bold opens a gap after ر ز و د ذ before an alef and swallows the following space: bold runs get an
  invisible non-joiner (U+200C) and a no-break space (U+00A0) there; the check removes them before comparing text.
- "Keep with next" inside a table cell moves the whole row to the next page: it is not used inside cells.
- Rows may break across pages: a row that cannot split and is taller than a page would be cut off by Word.
- "الدرس 2-1" and "ص 40-41": the first number is put on the right, as in the textbook.
"""
import argparse
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from docx import Document                                   # noqa: E402
from docx.enum.section import WD_ORIENT                     # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT   # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH               # noqa: E402
from docx.oxml import OxmlElement                           # noqa: E402
from docx.oxml.ns import qn                                 # noqa: E402
from docx.shared import Cm, Pt, Emu                         # noqa: E402
from docx_rtl import (_format_run, add_field, add_hyperlink, rtl_table, set_document_rtl,   # noqa: E402
                      split_runs, style_rtl)

FONT = "Sakkal Majalla"
RED, GRAY, BORDER = "EA0000", "F2F2F2", "808080"
BLUE, DARKRED, BLACK, WHITE = (0x1F, 0x4E, 0x79), (0xC0, 0x00, 0x00), (0, 0, 0), (255, 255, 255)
PAGE_W, PAGE_H, MARGIN = 16838, 11906, 720          # twips, A4 landscape
W = PAGE_W - 2 * MARGIN                              # usable width, twips
ZWNJ, NBSP = chr(0x200C), chr(0x00A0)
ORD = {1: "الأول", 2: "الثاني", 3: "الثالث"}
SKILLS = ["التفكير الناقد وحل المشكلات", "التعاون والتواصل", "الإبداع والابتكار", "المعرفة المعلوماتية",
          "المعرفة الرقمية", "الوعي العالمي والثقافي", "القدرة على التكيف والمرونة", "الذكاء العاطفي"]
BLOOM_DEFAULT = {"معرفة": "التذكر", "مهارة": "التطبيق", "إثراء": "الفهم"}
MINUTES = {"warmup": 5, "intro": 5, "pretest": 20, "path_activity": 20, "path_assessment": 5,
           "goal_activity": 10, "goal_assessment": 6, "closing": 5}
INTERNAL = [(r"\bU\d+\b", "unit code"), (r"\bS\d{2}-\d{3}", "evidence id"), (r"\bR[1-8]\b", "rubric code"),
            (r"\bM\d{1,2}\b", "stage code"), (r"\.(py|json|csv|md|ps1)\b", "file name"),
            (r"مسودة|TODO|FIXME|USERNAME|\bREPO\b", "tracking word or placeholder")]


# ================================================================ data
def minutes(n):
    n = int(n)
    if n == 1:
        return "دقيقة واحدة"
    if n == 2:
        return "دقيقتان"
    return "%d%s%s" % (n, NBSP, "دقائق" if 3 <= n <= 10 else "دقيقة")   # no line break between number and unit


def resolve_links(p):
    """Site URLs come from build_book_docx.urls() (single source shared with the book and build_web.py)."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from build_book_docx import urls
        out = urls(p)
        for path in p.get("paths", []):
            out.setdefault("path%d_assessment" % path["n"], "")
        out.setdefault("goal_assessment", "")
        return out
    except ImportError:
        pass
    L = p.get("links") or {}
    base = (L.get("site_base") or "").strip()

    def site(page):
        return (base.rstrip("/") + "/" + page) if base else ""

    out = {"pretest": L.get("pretest") or (p.get("pretest") or {}).get("link") or base}
    for path in p.get("paths", []):
        n, act = path["n"], path.get("activity", {})
        tech = act.get("tech", "")
        default = {"webar": L.get("path%d_webar" % n, ""), "game": site("game/"), "tour360": site("tour360/")}.get(tech, "")
        out["path%d_activity" % n] = act.get("link") or L.get("path%d_activity" % n) or default
        out["path%d_assessment" % n] = (path.get("assessment") or {}).get("link") or L.get("path%d_assessment" % n) or site("path%d.html" % n)
    g = p.get("goal", {})
    out["goal_activity"] = (g.get("activity") or {}).get("link") or L.get("goal_activity") or L.get("goal_webar", "")
    out["goal_assessment"] = (g.get("assessment") or {}).get("link") or L.get("goal_assessment") or site("goal.html")
    return out


def bad_link(url):
    return (not url) or ("USERNAME" in url) or ("/REPO" in url) or not re.match(r"https?://", url)


def dot(s):
    s = s.strip()
    return s if re.search(r"[.؟!:»]$", s) else s + "."


# ================================================================ Word helpers
def bold_fix(t):
    t = re.sub(r"([رزودذ])(?=[اأإآ])", lambda m: m.group(1) + ZWNJ, t)
    return re.sub(r"([رزودذ]) ", lambda m: m.group(1) + NBSP, t)


READ_RTL = re.compile(r"(?:(?<=الدرس )|(?<=ص)|(?<=ص ))(\d+)([-–])(\d+)")
MARK = re.compile(r"\[\[(b|y|yb):(.*?)\]\]")


def put(par, text, bold=False, color=None, size=None, highlight=None):
    """Arabic/Latin runs; lesson and page ranges keep their first number on the right."""
    fmt = dict(bold=bold, color=color, size=size, highlight=highlight)
    pos = 0
    for m in READ_RTL.finditer(text):
        _plain(par, text[pos:m.start()], fmt)
        _format_run(par.add_run(m.group(1)), False, **fmt)
        _format_run(par.add_run(m.group(2)), True, **fmt)
        _format_run(par.add_run(m.group(3)), False, **fmt)
        pos = m.end()
    _plain(par, text[pos:], fmt)


def _plain(par, text, fmt):
    if not text:
        return
    for chunk, rtl in split_runs(text):
        _format_run(par.add_run(bold_fix(chunk) if fmt["bold"] and rtl else chunk), rtl, **fmt)


def write(par, text, bold=False, color=None, size=None):
    """Text with markers: [[b:..]] bold, [[y:..]] yellow highlight, [[yb:..]] both."""
    pos = 0
    for m in MARK.finditer(text):
        put(par, text[pos:m.start()], bold=bold, color=color, size=size)
        k = m.group(1)
        put(par, m.group(2), bold=bold or "b" in k, color=color, size=size, highlight="YELLOW" if "y" in k else None)
        pos = m.end()
    put(par, text[pos:], bold=bold, color=color, size=size)


def spacing(par, before=1.5, after=1.5, keep=False):
    pf = par.paragraph_format
    pf.space_before, pf.space_after = Pt(before), Pt(after)
    pf.line_spacing = 1.0
    if keep:
        pf.keep_with_next = True


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def cell_margins(cell, top=50, bottom=50, side=90):
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for k, v in (("top", top), ("bottom", bottom), ("left", side), ("right", side)):
        e = OxmlElement("w:" + k)
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    tcPr.append(mar)


def new_table(doc, cols, container=None):
    """Fixed-width, right-to-left table with grey borders; cols in twips (first = rightmost)."""
    host = container if container is not None else doc
    if container is None:
        t = host.add_table(rows=0, cols=len(cols))
    else:  # a header or a cell: python-docx wants the width there
        t = host.add_table(0, len(cols), Emu(sum(cols) * 635))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    rtl_table(t)
    tblPr = t._tbl.tblPr
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    tblPr.append(lay)
    tw = tblPr.find(qn("w:tblW"))
    if tw is None:
        tw = OxmlElement("w:tblW")
        tblPr.append(tw)
    tw.set(qn("w:w"), str(sum(cols)))
    tw.set(qn("w:type"), "dxa")
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement("w:" + side)
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "4")
        e.set(qn("w:color"), BORDER)
        borders.append(e)
    tblPr.append(borders)
    for gc, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), cols):
        gc.set(qn("w:w"), str(w))
    t._cols_tw = cols
    return t


def add_row(t, header=False, cant_split=False, min_h=None):
    row = t.add_row()
    trPr = row._tr.get_or_add_trPr()
    if header:
        e = OxmlElement("w:tblHeader")
        trPr.append(e)
    if cant_split:
        trPr.append(OxmlElement("w:cantSplit"))
    if min_h:
        h = OxmlElement("w:trHeight")
        h.set(qn("w:val"), str(min_h))
        h.set(qn("w:hRule"), "atLeast")
        trPr.append(h)
    for c, w in zip(row.cells, t._cols_tw):
        c.width = Emu(w * 635)
        cell_margins(c)
        c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    return row


def merged(row):
    c = row.cells[0].merge(row.cells[-1]) if len(row.cells) > 1 else row.cells[0]
    return c


def banner(t, title):
    row = add_row(t, header=True, min_h=480)
    c = merged(row)
    shade(c, RED)
    p = c.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    spacing(p, 2, 2)
    put(p, title, bold=True, color=WHITE, size=14)
    return row


class Cell:
    """Writes blocks into a table cell."""

    def __init__(self, cell, size=11, tight=False):
        self.cell, self.size, self.tight = cell, size, tight
        self.used = False

    def p(self, align=None):
        if not self.used:
            self.used = True
            par = self.cell.paragraphs[0]
        else:
            par = self.cell.add_paragraph()
        spacing(par, 0.8 if self.tight else 1.5, 0.8 if self.tight else 1.5)
        if align is not None:
            par.alignment = align
        return par

    def text(self, t, bold=False, color=None, size=None, align=None, before=None):
        par = self.p(align)
        if before is not None:
            par.paragraph_format.space_before = Pt(before)
        write(par, t, bold=bold, color=color, size=size or self.size)
        return par

    def bullet(self, t):
        par = self.p()
        par.paragraph_format.left_indent = Cm(0.55)        # the start side of a right-to-left paragraph
        par.paragraph_format.first_line_indent = Cm(-0.4)
        write(par, "•" + NBSP + " " + t, size=self.size)
        return par

    def numbered(self, items):
        for i, t in enumerate(items, 1):
            par = self.p()
            par.paragraph_format.left_indent = Cm(0.6)
            par.paragraph_format.first_line_indent = Cm(-0.45)
            write(par, "%d. %s" % (i, t), size=self.size)

    def link(self, url):
        par = self.p(WD_ALIGN_PARAGRAPH.RIGHT)
        pPr = par._p.get_or_add_pPr()
        bidi = OxmlElement("w:bidi")
        bidi.set(qn("w:val"), "0")
        pPr.insert(0, bidi)
        if url:
            add_hyperlink(par, url)
            for r in par._p.iter(qn("w:r")):
                rPr = r.find(qn("w:rPr"))
                fonts = OxmlElement("w:rFonts")
                for s in ("w:ascii", "w:hAnsi", "w:cs"):
                    fonts.set(qn(s), "Calibri")
                rPr.insert(0, fonts)
                sz = OxmlElement("w:sz")
                sz.set(qn("w:val"), "19")
                rPr.append(sz)
        else:
            write(par, "(الرابط لم يُضف بعد)", size=self.size)

    def red(self, t):
        return self.text(t, bold=True, color=DARKRED, size=self.size + 1, align=WD_ALIGN_PARAGRAPH.CENTER)

    def sub(self, t):
        return self.text(t, bold=True, color=BLUE, size=self.size + 0.5, before=3)

    def role(self, t):
        return self.text(t, bold=True, color=BLUE, before=2.5)

    def bold(self, t):
        return self.text(t, bold=True, before=3)

    def blocks(self, items):
        for it in items:
            if isinstance(it, str):
                self.text(it)
                continue
            (k, v), = it.items()
            {"b": self.bullet, "n": self.numbered, "link": self.link, "red": self.red, "sub": self.sub,
             "role": self.role, "bold": self.bold}[k](v)


def label_cell(cell, text, size=11):
    shade(cell, GRAY)
    Cell(cell, size).text(text, bold=True)


# ================================================================ blocks of the template
def header_footer(doc, p, project):
    sect = doc.sections[0]
    hdr = sect.header
    hp = hdr.paragraphs[0]
    plan = p.get("plan", {})
    side = 3600
    t = new_table(doc, [side, W - 2 * side, side], container=hdr)
    # header table: no inner borders
    row = add_row(t)
    for k, key in ((0, "logo_right"), (2, "logo_left")):
        c = row.cells[k]
        par = c.paragraphs[0]
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        img = plan.get(key)
        if img and (project / img).exists():
            par.add_run().add_picture(str(project / img), height=Cm(1.6))
    title = row.cells[1].paragraphs[0]
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    put(title, "خطة درس", bold=True, size=17)
    tblPr = t._tbl.tblPr
    for b in tblPr.findall(qn("w:tblBorders")):
        for side_name in ("insideV", "insideH"):
            e = b.find(qn("w:" + side_name))
            if e is not None:
                e.set(qn("w:val"), "nil")
    hp._p.getparent().remove(hp._p)
    hdr.add_paragraph()
    fp = sect.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    put(fp, "- ", size=10)
    add_field(fp, "PAGE", "1")
    put(fp, " -", size=10)


def spacer(doc, pts=6, page_break=False):
    par = doc.add_paragraph()
    spacing(par, 0, pts)
    par.paragraph_format.page_break_before = page_break
    r = par.add_run("")
    r.font.size = Pt(2)
    return par


def general_info(doc, p):
    s, lesson, plan = p["student"], p["lesson"], p.get("plan", {})
    c = W // 6
    cols = [c, c, c, c, c, W - 5 * c]
    t = new_table(doc, cols)
    banner(t, "معلومات عامة")
    rows = [
        [("الاسم", s.get("name", "")), ("الرقم الجامعي", s.get("id", "")), ("رقم الشعبة", s.get("section", ""))],
        [("السنة", s.get("year", "")), ("الفصل", s.get("semester", "")), ("التاريخ", plan.get("date", ""))],
        [("المادة/ المرحلة", lesson.get("subject", "")), ("المدة", plan.get("duration", "")), ("اليوم/ الوقت", plan.get("day_time", ""))],
        [("المدرسة*", plan.get("school", "")), ("اسم المعلم المتعاون*", s.get("instructor", "")), ("الحصة/ الصف*", lesson.get("grade", ""))],
    ]
    for pairs in rows:
        row = add_row(t, min_h=430)
        for i, (label, value) in enumerate(pairs):
            label_cell(row.cells[2 * i], label)
            Cell(row.cells[2 * i + 1]).text(value)


def lesson_info(doc, p, units):
    lesson, plan = p["lesson"], p.get("plan", {})
    lw = int(W * 0.24)
    t = new_table(doc, [lw, W - lw])
    banner(t, "معلومات الدرس")
    know = [u for u in units if u.get("kind") == "معرفة"]
    skill = [u for u in units if u.get("kind") == "مهارة"]
    prior = ["يحتاج التلميذ قبل هذا الدرس إلى %d معارف سابقة و%d مهارات سابقة، يقيسها الاختبار التشخيصي:" % (len(know), len(skill))]
    if know:
        prior += [{"role": "المعارف السابقة:"}] + [{"b": dot(u["text"])} for u in know]
    if skill:
        prior += [{"role": "المهارات السابقة:"}] + [{"b": dot(u["text"])} for u in skill]
    topic = "%s/ الدرس %s: %s (%s، %s)" % (lesson.get("unit", ""), lesson.get("lesson_number", ""), lesson.get("lesson_title", ""),
                                         lesson.get("textbook", ""), lesson.get("pages", ""))
    comp = [{"b": dot(x)} for x in plan.get("competencies", [])]
    comp += [{"role": "مهارات القرن الحادي والعشرين:"}] + [{"b": dot(x)} for x in plan.get("skills21", [])]
    rows = [
        ("الموضوع/ الوحدة", [topic]),
        ("الخلفية المعرفية (المعارف والمهارات)", prior),
        ("المفاهيم الجديدة", ["، ".join(plan.get("new_concepts", [])) + "."] if plan.get("new_concepts") else [""]),
        ("المواد/ المصادر/ الأدوات التعليمية", [{"b": dot(x)} for x in plan.get("materials", [])] or [""]),
        ("الكفايات/ مهارات القرن الحادي والعشرين", comp),
    ]
    for label, value in rows:
        row = add_row(t, min_h=460)
        label_cell(row.cells[0], label)
        Cell(row.cells[1]).blocks(value)


def phase(doc, title, mins, purpose, body):
    cols = [1500, 3300, 1700, W - 6500]
    t = new_table(doc, cols)
    banner(t, title)
    row = add_row(t, min_h=400)
    label_cell(row.cells[0], "المدة")
    Cell(row.cells[1]).text(minutes(mins))
    label_cell(row.cells[2], "الغرض")
    Cell(row.cells[3]).text(purpose)
    row = add_row(t)
    c = merged(row)
    c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    Cell(c).blocks(body)


def content_table(doc, rows):
    """One table per group (pretest, each path, the goal), each on its own page with the column heads repeated.
    Rows may still break across pages when a group is longer than a page (a row that cannot break is cut by Word)."""
    cols = [800, 2900, 2900, W - 800 - 2900 - 2900 - 3500, 3500]
    for i, g in enumerate(rows):
        if i:
            spacer(doc, 0, page_break=True)
        t = new_table(doc, cols)
        banner(t, "المحتوى" if i == 0 else "المحتوى (تابع)")
        head = add_row(t, header=True)
        for c, text in zip(head.cells, ("الزمن", "الأهداف التعليمية (مستويات بلوم)", "المواد التعليمية/ الاستراتيجيات التعليمية",
                                        "الإجراءات والأنشطة", "تقييم التعلم/ التقويم من أجل التعلم")):
            shade(c, GRAY)
            Cell(c).text(text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        row = add_row(t)
        for c in row.cells:
            c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        Cell(row.cells[0]).text(g["time"], bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        for k, key in ((1, "objective"), (2, "materials"), (3, "procedures"), (4, "evaluation")):
            Cell(row.cells[k], size=10.5, tight=True).blocks(g[key])


def skills_table(doc, active):
    def on(name):
        return any(a and (a in name or name in a or a.split()[0] in name.split()) for a in active)

    c = W // 8
    cols = [c] * 7 + [W - 7 * c]
    t = new_table(doc, cols)
    banner(t, "مهارات القرن الحادي والعشرين")
    r1 = add_row(t, cant_split=True)
    r2 = add_row(t, cant_split=True)
    for i, name in enumerate(SKILLS):
        Cell(r1.cells[i], size=10).text(name, color=BLUE, align=WD_ALIGN_PARAGRAPH.CENTER)
        par = Cell(r2.cells[i]).p(WD_ALIGN_PARAGRAPH.CENTER)
        run = par.add_run("☒" if on(name) else "☐")
        run.font.name = "Segoe UI Symbol"
        run.font.size = Pt(13)
    return [n for n in SKILLS if on(n)]


def links_annex(doc, items, out_dir):
    try:
        import segno
    except ImportError:
        segno = None
    h = doc.add_paragraph()
    spacing(h, 3, 6)
    h.paragraph_format.page_break_before = True
    put(h, "ملحق: روابط الدرس" + (" ورموز QR" if segno else ""), bold=True, color=DARKRED, size=15)
    cols = [4200, W - 4200 - 2400, 2400] if segno else [4200, W - 4200]
    t = new_table(doc, cols)
    head = add_row(t, header=True)
    for c, text in zip(head.cells, ("النشاط", "الرابط", "رمز QR")):
        shade(c, GRAY)
        Cell(c).text(text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    qr_dir = out_dir / "_qr"
    for key, title, url in items:
        row = add_row(t, cant_split=True)
        Cell(row.cells[0]).text(title, bold=True)
        Cell(row.cells[1]).link(url)
        if segno:
            par = Cell(row.cells[2]).p(WD_ALIGN_PARAGRAPH.CENTER)
            if url:
                qr_dir.mkdir(parents=True, exist_ok=True)
                f = qr_dir / (key + ".png")
                segno.make(url, error="m").save(str(f), scale=8, border=2)
                par.add_run().add_picture(str(f), width=Cm(1.9))


# ================================================================ content rows
def build_rows(p, L, T, units_by_id):
    pre = p["pretest"]
    qs = pre.get("questions", [])
    qnum = {}
    for i, q in enumerate(qs, 1):
        qnum.setdefault(q.get("unit"), []).append(i)

    def unit_line(u):
        nums = " و ".join(str(n) for n in qnum.get(u["id"], []))
        return {"b": "%s (%s)" % (u["text"], nums) if nums else dot(u["text"])}

    know = [u for u in p["units"] if u.get("kind") == "معرفة"]
    skill = [u for u in p["units"] if u.get("kind") == "مهارة"]
    per = sorted({len(v) for v in qnum.values()})
    per_txt = ("سؤالان لكل معرفة أو مهارة سابقة" if per == [2] else "%s لكل معرفة أو مهارة سابقة" % "-".join(map(str, per)) + " أسئلة") if per else ""
    points = pre.get("points_each", 5)
    total = points * len(qs)
    routing = []
    for path in p["paths"]:
        lo, hi = path.get("range", [0, 0])
        routing.append({"b": "[[b:من %s إلى %s]]: المسار %s «%s» (%s)." % (lo, hi, ORD.get(path["n"], path["n"]), path["name"], path.get("level", ""))})
    skills21 = "، ".join(p.get("plan", {}).get("skills21", []))
    rows = [{
        "time": minutes(T["pretest"]),
        "objective": [{"sub": "الاختبار التشخيصي: «%s»" % pre.get("title", "")},
                      "[[b:الغرض:]] تشخيص المعارف والمهارات السابقة، وتحديد المسار المناسب لكل تلميذ.",
                      {"bold": "المعارف السابقة وأرقام أسئلتها:"}] + [unit_line(u) for u in know] +
                     [{"bold": "المهارات السابقة وأرقام أسئلتها:"}] + [unit_line(u) for u in skill],
        "materials": ["[[b:الاستراتيجية:]] %s." % pre.get("strategy", "التقويم التشخيصي القبلي"),
                      "[[b:التقنية:]] موقع اختبار إلكتروني يُفتح من الكتاب الإلكتروني بلا حساب ولا تسجيل دخول.",
                      "[[b:رابط الاختبار:]]", {"link": L["pretest"]},
                      "[[b:المواد:]] جهاز متصل بالإنترنت لكل تلميذ."],
        "procedures": [{"red": "الاختبار التشخيصي (%s)" % minutes(T["pretest"])},
                       "%d سؤالاً من نوع الاختيار من متعدد، مرتبة من السهل إلى الصعب، %s، و%d درجات لكل سؤال (المجموع %d درجة)."
                       % (len(qs), per_txt, points, total),
                       {"role": "دور المعلم (موجّه وميسّر):"}] +
                      [{"b": dot(x)} for x in pre.get("teacher", ["يجهّز الأجهزة ويفتح رابط الاختبار مع التلاميذ.",
                                                                   "يتجول ويساعد من يحتاج دون أن يلمّح إلى الإجابة.",
                                                                   "يطّلع على درجة كل تلميذ ومساره."])] +
                      [{"role": "دور التلميذ:"}] +
                      [{"b": dot(x)} for x in pre.get("student", ["يقرأ السؤال ويختار بديلاً.",
                                                                   "يقرأ التغذية الراجعة قبل السؤال التالي.",
                                                                   "يكتب درجته في الكتاب ويفتح صفحة مساره."])],
        "evaluation": [{"red": "نتيجة الاختبار والتوجيه إلى المسار"},
                       {"sub": "1) التغذية الراجعة:"},
                       "تغذية راجعة فورية لكل بديل، وفي النهاية تظهر درجة التلميذ من %d واسم مساره." % total,
                       {"sub": "2) التوجيه بحسب الدرجة:"}] + routing,
    }]
    for path in p["paths"]:
        n, act, ass = path["n"], path.get("activity", {}), path.get("assessment", {})
        lo, hi = path.get("range", [0, 0])
        if path.get("units"):
            obj = [{"bold": "الفاقد التعليمي الذي يعالجه:"}]
            for uid in path["units"]:
                u = units_by_id.get(uid, {"text": uid, "kind": ""})
                obj.append({"b": "%s [[b:(%s)]]" % (u["text"], u.get("bloom") or BLOOM_DEFAULT.get(u.get("kind"), "الفهم"))})
        else:
            obj = [{"bold": "المحتوى الإثرائي الجديد:"}]
            for c in path.get("content", []):
                obj.append({"b": "%s [[b:(%s)]]" % (c["what"].rstrip("."), c.get("bloom") or BLOOM_DEFAULT["إثراء"])})
        qn_ = ass.get("questions", [])
        example = ""
        if qn_:
            fb = qn_[0].get("feedback", [])
            wrong = [f for i, f in enumerate(fb) if i != qn_[0].get("answer")]
            example = wrong[0] if wrong else (fb[0] if fb else "")
        evaluation = [{"red": "تقييم المسار %s: «%s» (%s)" % (ORD.get(n, n), ass.get("title", ""), minutes(T["path_assessment"]))},
                      "%d أسئلة من نوع الاختيار من متعدد، غير أسئلة الاختبار التشخيصي لتقيس التقدم، بتغذية راجعة فورية لكل بديل." % len(qn_),
                      "[[b:رابط التقييم:]]", {"link": L["path%d_assessment" % n]}]
        if example:
            evaluation.append("[[b:مثال على التغذية الراجعة:]] «%s»" % example)
        if ass.get("pass"):
            evaluation.append("[[b:متابعة التقدم:]] " + dot(ass["pass"]))
        materials = ["[[b:الاستراتيجية:]] %s." % act.get("strategy", ""),
                     "[[b:التقنية الغامرة:]] %s." % act.get("tech_label", ""),
                     "[[b:رابط التقنية:]]", {"link": L["path%d_activity" % n]}]
        if act.get("materials"):
            materials.append("[[b:المواد:]] " + dot(act["materials"]))
        if act.get("fallback"):
            materials.append("[[b:البديل عند تعطل التقنية:]] " + dot(act["fallback"]))
        procedures = [{"red": "نشاط المسار %s: «%s» (%s)" % (ORD.get(n, n), act.get("title", ""), minutes(T["path_activity"]))}]
        if act.get("steps"):
            procedures += [{"role": "خطوات النشاط:"}, {"n": [dot(x) for x in act["steps"]]}]
        procedures += [{"role": "دور المعلم:"}] + [{"b": dot(x)} for x in act.get("teacher", [])]
        procedures += [{"role": "دور التلميذ:"}] + [{"b": dot(x)} for x in act.get("student", [])]
        if skills21:
            procedures.append("[[y:مهارات القرن الحادي والعشرين: %s.]]" % skills21)
        rows.append({
            "time": minutes(T["path_activity"] + T["path_assessment"]),
            "objective": [{"sub": "المسار %s: «%s»" % (ORD.get(n, n), path["name"])},
                          "[[b:درجة الاختبار:]] من %s إلى %s (المستوى %s)." % (lo, hi, path.get("level", ""))] + obj,
            "materials": materials, "procedures": procedures, "evaluation": evaluation,
        })
    g, o = p["goal"], p["objective"]
    act, ass = g.get("activity", {}), g.get("assessment", {})
    names = {"S": "محدد", "M": "قابل للقياس", "A": "قابل للتحقيق", "R": "واقعي ومرتبط بالدرس", "T": "محدد بزمن"}
    smart = [{"b": "[[b:%s:]] %s" % (names[k], dot(v))} for k, v in (o.get("smart") or {}).items() if k in names]
    qn_ = ass.get("questions", [])
    ex = ""
    if qn_:
        fb = qn_[0].get("feedback", [])
        wrong = [f for i, f in enumerate(fb) if i != qn_[0].get("answer")]
        ex = wrong[0] if wrong else ""
    procedures = [{"red": "نشاط الهدف: «%s» (%s)" % (act.get("title", ""), minutes(T["goal_activity"]))}]
    if act.get("steps"):
        procedures += [{"role": "خطوات النشاط (تعليمات التلميذ):"}, {"n": [dot(x) for x in act["steps"]]}]
    procedures += [{"role": "دور المعلم (موجّه وميسّر):"}] + [{"b": dot(x)} for x in act.get("teacher", [])]
    procedures += [{"role": "دور التلميذ (ناشط وفاعل):"}] + [{"b": dot(x)} for x in act.get("student", [])]
    if skills21:
        procedures.append("[[y:مهارات القرن الحادي والعشرين: %s.]]" % skills21)
    evaluation = [{"red": "تقييم الهدف: «%s» (%s)" % (ass.get("title", ""), minutes(T["goal_assessment"]))},
                  "%d أسئلة من نوع الاختيار من متعدد تقيس الهدف نفسه، بتغذية راجعة فورية لكل بديل." % len(qn_),
                  "[[b:رابط التقييم:]]", {"link": L["goal_assessment"]}]
    if (o.get("smart") or {}).get("M"):
        evaluation.append("[[b:معيار تحقق الهدف:]] " + dot(o["smart"]["M"]))
    if ex:
        evaluation.append("[[b:مثال على التغذية الراجعة:]] «%s»" % ex)
    materials = ["[[b:الاستراتيجية:]] %s." % act.get("strategy", ""),
                 "[[b:التقنية الغامرة:]] %s." % act.get("tech_label", ""),
                 "[[b:رابط التقنية:]]", {"link": L["goal_activity"]}]
    if act.get("materials"):
        materials.append("[[b:المواد:]] " + dot(act["materials"]))
    if act.get("fallback"):
        materials.append("[[b:البديل عند تعطل التقنية:]] " + dot(act["fallback"]))
    rows.append({
        "time": minutes(T["goal_activity"] + T["goal_assessment"]),
        "objective": [{"sub": "نشاط الهدف وتقييمه"}, {"bold": "الهدف التعليمي للدرس:"}, o.get("text", ""),
                      "[[b:(مستوى %s)]]" % o.get("level", "")] + ([{"bold": "خصائص الهدف (SMART):"}] + smart if smart else []),
        "materials": materials, "procedures": procedures, "evaluation": evaluation,
    })
    return rows


# ================================================================ build
def build(project, p):
    out_dir = project / "plan"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "lesson-plan.docx"
    plan = p.get("plan", {})
    T = dict(MINUTES, **(plan.get("minutes") or {}))
    L = resolve_links(p)
    units_by_id = {u["id"]: u for u in p.get("units", [])}

    doc = Document()
    sect = doc.sections[0]
    sect.orientation = WD_ORIENT.LANDSCAPE
    sect.page_width, sect.page_height = Emu(PAGE_W * 635), Emu(PAGE_H * 635)
    sect.left_margin = sect.right_margin = Emu(MARGIN * 635)
    has_logo = any(plan.get(k) and (project / plan[k]).exists() for k in ("logo_right", "logo_left"))
    sect.top_margin, sect.bottom_margin = Emu((1750 if has_logo else 1250) * 635), Emu(700 * 635)
    sect.header_distance, sect.footer_distance = Emu(340 * 635), Emu(300 * 635)
    set_document_rtl(doc)
    style_rtl(doc.styles["Normal"], FONT, 11)
    doc.styles["Normal"].paragraph_format.space_after = Pt(0)
    core = doc.core_properties
    core.title = "خطة درس: " + p["lesson"].get("lesson_title", "")
    core.author = p["student"].get("name", "")
    core.comments = ""
    header_footer(doc, p, project)

    general_info(doc, p)
    spacer(doc)
    lesson_info(doc, p, p.get("units", []))
    spacer(doc)
    o = p["objective"]
    phase(doc, "النشاط الاستهلالي", T["warmup"], "إثارة اهتمام التلاميذ، وربط الدرس بحياتهم.",
          [{"role": "دور المعلم:"}, {"b": dot(plan.get("warmup", ""))}])
    spacer(doc)
    intro = [{"role": "دور المعلم:"}, {"b": dot(plan.get("intro", ""))}, {"b": "يعرض هدف الدرس: " + dot(o.get("text", ""))}]
    if p.get("guide"):
        intro += [{"b": "يشغّل مع التلاميذ صفحة إرشادات التلميذ في الكتاب الإلكتروني:"}, {"n": [dot(x) for x in p["guide"]]}]
    phase(doc, "المقدمة", T["intro"], "عرض هدف الدرس، وتعريف التلاميذ بطريقة العمل في الكتاب الإلكتروني.", intro)
    spacer(doc, page_break=True)
    content_table(doc, build_rows(p, L, T, units_by_id))
    spacer(doc)
    phase(doc, "النشاط الختامي", T["closing"], "تلخيص ما تعلّمه التلاميذ، والتأكد من تحقق الهدف.",
          [{"role": "دور المعلم والتلميذ:"}, {"b": dot(plan.get("closing", ""))}])
    spacer(doc)
    skills_table(doc, plan.get("skills21", []))
    items = [("pretest", "الاختبار التشخيصي", L["pretest"])]
    for path in p["paths"]:
        n = path["n"]
        items.append(("path%d_activity" % n, "نشاط المسار %s: %s" % (ORD.get(n, n), path.get("activity", {}).get("title", "")), L["path%d_activity" % n]))
        items.append(("path%d_assessment" % n, "تقييم المسار %s" % ORD.get(n, n), L["path%d_assessment" % n]))
    items.append(("goal_activity", "نشاط الهدف: " + p["goal"].get("activity", {}).get("title", ""), L["goal_activity"]))
    items.append(("goal_assessment", "تقييم الهدف", L["goal_assessment"]))
    links_annex(doc, items, out_dir)
    try:
        doc.save(out)
    except PermissionError:
        raise SystemExit("the Word file is open: close %s and run again" % out)
    print("saved", out)
    return out


def doc_text(path):
    z = zipfile.ZipFile(path)
    xml = z.read("word/document.xml").decode("utf-8")
    text = re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", xml))
    text = text.replace("&amp;", "&").replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
    return text.replace(ZWNJ, "").replace(NBSP, " "), xml


def check(project, p, path):
    problems, notes = [], []
    if not path.exists():
        return ["the Word file was not built: " + str(path)], notes
    text, xml = doc_text(path)
    flat = re.sub(r"\s+", " ", text)
    L = resolve_links(p)

    def need(s, what):
        s = re.sub(r"\s+", " ", (s or "").strip()).rstrip(".")
        if not s:
            problems.append("%s: empty in project.json" % what)
        elif s not in flat:
            problems.append("%s not found in the plan: «%s»" % (what, s[:60]))

    for u in p.get("units", []):
        need(u["text"], "prior skill/knowledge")
    no_bloom = [u["id"] for u in p.get("units", []) if not u.get("bloom")]
    if no_bloom:
        notes.append("%d units have no \"bloom\" key: the plan shows a default level by kind (معرفة: التذكر، مهارة: التطبيق). "
                     "Add \"bloom\" to each unit to choose it." % len(no_bloom))
    need(p["objective"].get("text"), "objective")
    if len(p.get("paths", [])) != 3:
        problems.append("project.json must have 3 paths, it has %d" % len(p.get("paths", [])))
    for path in p.get("paths", []):
        n, act, ass = path["n"], path.get("activity", {}), path.get("assessment", {})
        tag = "path %s" % n
        need(act.get("title"), tag + " activity title")
        need(act.get("strategy"), tag + " strategy")
        if not act.get("teacher"):
            problems.append(tag + ": no teacher role")
        if not act.get("student"):
            problems.append(tag + ": no student role")
        for x in act.get("teacher", []) + act.get("student", []):
            need(x, tag + " role line")
        need(ass.get("title"), tag + " assessment title")
        for key in ("path%d_activity" % n, "path%d_assessment" % n):
            if bad_link(L[key]):
                problems.append("%s: link missing or placeholder (%s)" % (key, L[key] or "empty"))
            elif L[key] not in xml:
                problems.append("%s: link not in the plan" % key)
    g = p.get("goal", {})
    need(g.get("activity", {}).get("title"), "goal activity title")
    need(g.get("assessment", {}).get("title"), "goal assessment title")
    for x in g.get("activity", {}).get("teacher", []) + g.get("activity", {}).get("student", []):
        need(x, "goal role line")
    for key in ("pretest", "goal_activity", "goal_assessment"):
        if bad_link(L[key]):
            problems.append("%s: link missing or placeholder (%s)" % (key, L[key] or "empty"))
        elif L[key] not in xml:
            problems.append("%s: link not in the plan" % key)
    for pat, what in INTERNAL:
        for m in re.finditer(pat, text):
            problems.append("%s in the plan: «%s» … %s" % (what, m.group(0), flat[max(0, flat.find(m.group(0)) - 30): flat.find(m.group(0)) + 30]))
    return problems, notes


def to_pdf(docx):
    ps = HERE / "docx2pdf.ps1"
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps), "-Docx", str(docx)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    print((r.stdout or "").strip())
    if r.returncode != 0:
        print((r.stderr or "").strip()[-1200:])
        return None
    pdf = docx.with_suffix(".pdf")
    return pdf if pdf.exists() else None


def main():
    ap = argparse.ArgumentParser(description="Lesson plan on the Bahrain Teachers College template")
    ap.add_argument("--project", default=".")
    ap.add_argument("--no-pdf", action="store_true", help="skip the PDF (no Microsoft Word needed)")
    ap.add_argument("--check", action="store_true", help="check the existing Word file only")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    pj = project / "project.json"
    if not pj.exists():
        raise SystemExit("project.json not found in " + str(project))
    p = json.loads(pj.read_text(encoding="utf-8"))
    out = project / "plan" / "lesson-plan.docx"
    if not a.check:
        out = build(project, p)
        if not a.no_pdf:
            pdf = to_pdf(out)
            if not pdf:
                problems_pdf = ["the PDF was not written (is Microsoft Word installed? is the PDF open?)"]
            else:
                problems_pdf = []
                site = project / "site"            # the book links to <site_base>/plan.pdf
                site.mkdir(exist_ok=True)
                (site / "plan.pdf").write_bytes(pdf.read_bytes())
                print("copied to site/plan.pdf (publish it with the site)")
        else:
            problems_pdf = []
    else:
        problems_pdf = []
    problems, notes = check(project, p, out)
    problems += problems_pdf
    for n_ in notes[:6]:
        print("note:", n_)
    if problems:
        print("Problems:")
        for i, pr in enumerate(problems, 1):
            print("%d. %s" % (i, pr))
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
