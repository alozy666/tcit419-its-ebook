# -*- coding: utf-8 -*-
"""The documentation file (Word, A4, right to left), one chapter per step of the assignment (1-18), then PDF.

    python -X utf8 <skill>/scripts/build_doc.py --project <dir>            -> docs/documentation.docx + .pdf, then a check
    python -X utf8 <skill>/scripts/build_doc.py --project <dir> --no-pdf   Word file only
    python -X utf8 <skill>/scripts/build_doc.py --project <dir> --check    the check alone

Sources: project.json (student, lesson, objective, units, pretest, paths, goal, plan, links, references,
ai_disclosure) and evidence/index.csv (rows with include_in_doc=yes, in file order, each under the chapter of its
brief_step). The originals stay in evidence/raw/; the Word file holds JPEG copies (<= 1200 px wide, quality 50) made
in docs/_img/. Every picture gets a numbered caption (SEQ field: Word renumbers it and the PDF shows the numbers).

Step 17 lists every link with the number of the figure that shows its content: a capture whose tag is
"link:<key>" (keys: pretest, path1_activity, path1_assessment, ... goal_activity, goal_assessment), otherwise the
first capture of the step that holds that link.

The check refuses internal codes (S01-..., R1..R8, U1, M1), file names (.py .json .csv .md .ps1 .png ...), tracking
words (مسودة, TODO, FIXME) and placeholder links, checks that the 18 chapters are there, and warns about steps
without a capture.
"""
import argparse
import csv
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from docx import Document                                   # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT              # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK     # noqa: E402
from docx.oxml import OxmlElement                           # noqa: E402
from docx.oxml.ns import qn                                 # noqa: E402
from docx.shared import Cm, Pt                              # noqa: E402
from PIL import Image, ImageOps                             # noqa: E402

from build_plan import bad_link, resolve_links              # noqa: E402  (same link rules as the plan)
from docx_rtl import (add_field, add_hyperlink, add_ltr_paragraph, add_runs, rtl_table,   # noqa: E402
                      set_document_rtl, style_rtl)

FALLBACK_FONT = "Segoe UI"            # installed with Windows, has Arabic
GREY, INK = (90, 96, 105), (27, 36, 48)
MAX_PX, QUALITY = 1200, 50
FIG_CM, MAX_H_CM = 16.0, 19.0
LIMIT_MB = 25
ORD = {1: "الأول", 2: "الثاني", 3: "الثالث"}
STEP_TITLES = {
    1: "اختيار الدرس", 2: "الهدف السلوكي", 3: "المهارات والمعارف السابقة", 4: "تحليلها إلى مهارات فرعية",
    5: "الاختبار التشخيصي", 6: "تحديد المسارات", 7: "أنشطة المسارات", 8: "تقييم المسارات",
    9: "نشاط الهدف (WebAR)", 10: "تقييم الهدف", 11: "خطة الدرس", 12: "تصميم الكتاب الإلكتروني",
    13: "خطة الدرس في الكتاب", 14: "المصادر والمراجع", 15: "تصدير الكتاب EPUB3", 16: "ملف التوثيق",
    17: "لقطات الشاشة والروابط", 18: "ملف PDF والتسليم",
}
SMART_NAMES = {"S": "محدد (Specific)", "M": "قابل للقياس (Measurable)", "A": "قابل للتحقيق (Achievable)",
               "R": "واقعي ومرتبط بالدرس (Relevant)", "T": "محدد بزمن (Time-bound)"}
TPACK_NAMES = [("T", "المعرفة التقنية"), ("P", "المعرفة التربوية"), ("C", "معرفة المحتوى"),
               ("TP", "التقنية والتدريس"), ("TC", "التقنية والمحتوى"), ("PC", "التدريس والمحتوى"),
               ("TPACK", "التكامل بين الثلاثة")]
INTERNAL = [(r"\bS\d{2}-\d{3}", "evidence id"), (r"\bR[1-8]\b", "rubric code"), (r"\bU\d{1,2}\b", "unit code"),
            (r"\bM\d{1,2}\b", "stage code"), (r"\.(py|json|csv|md|ps1|txt|png|jpe?g|docx)\b", "file name"),
            (r"مسودة|TODO|FIXME|USERNAME|\bREPO\b|lorem", "tracking word or placeholder")]
LINK_STEP = {"pretest": 5, "path1_activity": 7, "path2_activity": 7, "path3_activity": 7, "path1_assessment": 8,
             "path2_assessment": 8, "path3_assessment": 8, "goal_activity": 9, "goal_assessment": 10}


# ================================================================ style from identity
def installed_fonts():
    """Family names of the fonts Windows has (all users and this user), from the registry."""
    names = set()
    try:
        import winreg
    except ImportError:
        return names
    key = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, key) as k:
                i = 0
                while True:
                    try:
                        name = winreg.EnumValue(k, i)[0]
                    except OSError:
                        break
                    i += 1
                    base = re.sub(r"\s*\((TrueType|OpenType)\)\s*$", "", name)
                    for part in base.split("&"):
                        part = part.strip()
                        names.add(part.lower())
                        names.add(re.sub(r"\s+(Regular|Bold|Medium|Light|Italic|Black|ExtraBold|ExtraLight|SemiBold|Thin)$", "", part, flags=re.I).lower())
        except OSError:
            continue
    return names


def pick_font(p):
    """The identity's body font (then heading font) if Windows has it, else Segoe UI."""
    have = installed_fonts()
    fonts = (p.get("identity") or {}).get("fonts") or {}
    for f in (fonts.get("body"), fonts.get("heading")):
        if f and f.lower() in have:
            return f
    return FALLBACK_FONT


def hex_rgb(h, default):
    h = (h or "").lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) if re.fullmatch(r"[0-9A-Fa-f]{6}", h) else default


def tint(rgb, keep=0.14):
    """A pale tint of a colour (table heads), as a hex string."""
    return "%02X%02X%02X" % tuple(round(255 - (255 - c) * keep) for c in rgb)


class Style:
    font = FALLBACK_FONT
    accent = (31, 138, 91)
    head_fill = "DDF0E7"


# ================================================================ document pieces
def new_document(p):
    pal = (p.get("identity") or {}).get("palette") or {}
    Style.font = pick_font(p)
    Style.accent = hex_rgb(pal.get("accent"), Style.accent)
    Style.head_fill = tint(Style.accent)
    FONT, ACC = Style.font, Style.accent
    doc = Document()
    sect = doc.sections[0]
    sect.page_width, sect.page_height = Cm(21), Cm(29.7)
    sect.left_margin = sect.right_margin = Cm(2)
    sect.top_margin = sect.bottom_margin = Cm(2)
    set_document_rtl(doc)
    style_rtl(doc.styles["Normal"], FONT, 12, color=INK)
    style_rtl(doc.styles["Title"], FONT, 26, bold=True, color=ACC)
    style_rtl(doc.styles["Heading 1"], FONT, 17, bold=True, color=ACC)
    style_rtl(doc.styles["Heading 2"], FONT, 13.5, bold=True, color=ACC)
    style_rtl(doc.styles["Caption"], FONT, 10, bold=False, color=GREY)
    style_rtl(doc.styles["TOC Heading"], FONT, 17, bold=True, color=ACC)
    for name in ("Title", "Heading 1"):                 # a thin accent rule under the big titles
        pPr = doc.styles[name].element.get_or_add_pPr()
        for old in pPr.findall(qn("w:pBdr")):
            pPr.remove(old)
        bdr = OxmlElement("w:pBdr")
        bot = OxmlElement("w:bottom")
        bot.set(qn("w:val"), "single")
        bot.set(qn("w:sz"), "6")
        bot.set(qn("w:space"), "4")
        bot.set(qn("w:color"), "%02X%02X%02X" % ACC)
        bdr.append(bot)
        pPr.append(bdr)
    for name in ("Heading 1", "Heading 2"):
        doc.styles[name].paragraph_format.space_before = Pt(12)
        doc.styles[name].paragraph_format.space_after = Pt(6)
    doc.styles["Heading 1"].paragraph_format.page_break_before = True
    doc.styles["Caption"].font.italic = False
    doc.styles["Normal"].paragraph_format.space_after = Pt(6)
    doc.styles["Normal"].paragraph_format.line_spacing = 1.25
    foot = sect.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_field(foot, "PAGE", "1")
    core = doc.core_properties
    core.author = core.last_modified_by = p["student"].get("name", "")
    core.title = "ملف توثيق المشروع النهائي: " + p.get("identity", {}).get("book_title", "")
    core.subject = p["student"].get("course_code", "")
    core.comments = core.keywords = ""
    return doc


def para(doc, text, align=None, **fmt):
    p = doc.add_paragraph()
    add_runs(p, text, **fmt)
    if align is not None:
        p.alignment = align
    return p


def heading(doc, text, level=1):
    h = doc.add_heading(level=level)
    add_runs(h, text)
    return h


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def bullets(doc, items):
    for it in items:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.7)          # the start side of a right-to-left paragraph
        p.paragraph_format.first_line_indent = Cm(-0.45)
        p.paragraph_format.space_after = Pt(2)
        add_runs(p, "• " + it)


def numbered(doc, items):
    for i, it in enumerate(items, 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.8)
        p.paragraph_format.first_line_indent = Cm(-0.55)
        p.paragraph_format.space_after = Pt(2)
        add_runs(p, "%d. %s" % (i, it))


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def repeat_header(row):
    row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))


def fix_widths(t, widths):
    """Word follows the grid and the table width, not only the cell widths: set all three (centimetres)."""
    tw = lambda cm: str(int(round(cm * 567)))
    tblPr = t._tbl.tblPr
    w = tblPr.find(qn("w:tblW"))
    if w is None:
        w = OxmlElement("w:tblW")
        tblPr.append(w)
    w.set(qn("w:w"), tw(sum(widths)))
    w.set(qn("w:type"), "dxa")
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    tblPr.append(lay)
    for gc, cm in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), tw(cm))
    for row in t.rows:
        for c, cm in zip(row.cells, widths):
            c.width = Cm(cm)


def table(doc, rows, widths=None, size=10.5, links=()):
    """rows[0] is the head row. `links`: column indexes whose cells are web addresses."""
    t = doc.add_table(rows=0, cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    rtl_table(t)
    for i, r in enumerate(rows):
        row = t.add_row()
        if i == 0:
            repeat_header(row)
        for k, (c, text) in enumerate(zip(row.cells, r)):
            par = c.paragraphs[0]
            par.paragraph_format.space_after = Pt(1)
            par.paragraph_format.line_spacing = 1.1
            if i == 0:
                shade(c, Style.head_fill)
                add_runs(par, str(text), bold=True, size=size)
            elif k in links and str(text).startswith("http"):
                add_hyperlink(par, str(text))
            else:
                add_runs(par, str(text), size=size)
    if widths:
        fix_widths(t, widths)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def link_line(doc, label, url):
    p = doc.add_paragraph()
    add_runs(p, label + ": ", bold=True)
    if url and not bad_link(url):
        add_hyperlink(p, url)
    else:
        add_runs(p, "(لم يُضف بعد)")


# ================================================================ figures
def reduce(src, img_dir):
    img_dir.mkdir(parents=True, exist_ok=True)
    im = ImageOps.exif_transpose(Image.open(src))
    if im.mode in ("RGBA", "LA", "P"):
        rgba = im.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[-1])
        im = bg
    im = im.convert("RGB")
    if im.width > MAX_PX:
        im = im.resize((MAX_PX, round(im.height * MAX_PX / im.width)), Image.LANCZOS)
    dst = img_dir / (Path(src).stem + ".jpg")
    im.save(dst, "JPEG", quality=QUALITY, optimize=True, progressive=True)
    return dst, im.size


class Figures:
    def __init__(self, project, img_dir):
        self.project, self.img_dir = project, img_dir
        self.n = 0
        self.num = {}            # evidence id -> figure number
        self.missing = []

    def add(self, doc, row):
        src = self.project / row["file"]
        if not src.exists():
            self.missing.append(row["file"])
            return
        self.n += 1
        self.num[row["id"]] = self.n
        dst, (w, h) = reduce(src, self.img_dir)
        width = min(FIG_CM, FIG_CM * w / MAX_PX + 4)      # small pictures stay small
        if width * h / w > MAX_H_CM:                       # tall phone captures: limit the height
            width = MAX_H_CM * w / h
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        shape = p.add_run().add_picture(str(dst), width=Cm(width))
        shape._inline.docPr.set("descr", row.get("caption_ar", ""))
        c = doc.add_paragraph(style="Caption")
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraph_format.space_after = Pt(10)
        add_runs(c, "شكل ")
        add_field(c, "SEQ شكل \\* ARABIC", str(self.n))
        add_runs(c, ": " + row.get("caption_ar", "").strip())


def read_evidence(project):
    f = project / "evidence" / "index.csv"
    if not f.exists():
        return [], {}
    with open(f, encoding="utf-8-sig", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if (r.get("include_in_doc") or "").strip().lower() == "yes"]
    by = {}
    for r in rows:
        try:
            by.setdefault(int(r["brief_step"]), []).append(r)
        except (KeyError, ValueError):
            continue
    return rows, by


# ================================================================ chapters
def counts(p):
    know = [u for u in p.get("units", []) if u.get("kind") == "معرفة"]
    skill = [u for u in p.get("units", []) if u.get("kind") == "مهارة"]
    return know, skill


def qnums(p):
    out = {}
    for i, q in enumerate(p.get("pretest", {}).get("questions", []), 1):
        out.setdefault(q.get("unit"), []).append(i)
    return out


def describe(n, p, L):
    """1-2 sentences for each step, from project.json."""
    s, les, o, ident = p["student"], p["lesson"], p["objective"], p.get("identity", {})
    know, skill = counts(p)
    pre = p.get("pretest", {})
    qs = pre.get("questions", [])
    pts = pre.get("points_each", 5)
    paths = p.get("paths", [])
    g = p.get("goal", {})
    plan = p.get("plan", {})
    char = ident.get("character", {})
    techs = "، ".join("%s للمسار %s" % (x.get("activity", {}).get("tech_label", ""), ORD.get(x["n"], x["n"])) for x in paths)
    return {
        1: "اختير درس «%s» (الدرس %s) من %s، في %s (%s)، لمادة %s في %s."
           % (les.get("lesson_title"), les.get("lesson_number"), les.get("unit"), les.get("textbook"), les.get("pages"), les.get("subject"), les.get("grade")),
        2: "صيغ للدرس هدف سلوكي واحد بالفعل «%s» من مستوى %s في تصنيف بلوم، وروعيت فيه خصائص SMART كما في الجدول."
           % (o.get("verb", ""), o.get("level", "")),
        3: "حُدّدت المعارف والمهارات السابقة التي يحتاجها التلميذ قبل الدرس ليحقق الهدف، بالرجوع إلى الكتاب المدرسي: %d معارف سابقة و%d مهارات سابقة."
           % (len(know), len(skill)),
        4: "حُلّلت المعارف والمهارات السابقة إلى وحدات فرعية يقيس كلاً منها سؤالان أو أكثر في الاختبار التشخيصي، كما في الجدول.",
        5: "صُمّم الاختبار التشخيصي «%s» موقعاً إلكترونياً يفتحه التلميذ دون تسجيل دخول: %d سؤالاً من نوع الاختيار من متعدد، مرتبة من السهل إلى الصعب، و%d درجات لكل سؤال (المجموع %d درجة)، ولكل بديل تغذية راجعة فورية."
           % (pre.get("title", ""), len(qs), pts, pts * len(qs)),
        6: "تحدد درجة الاختبار التشخيصي مسار التلميذ من ثلاثة مسارات: المسار الأول للمستوى المنخفض، والثاني للمتوسط، والثالث للمرتفع.",
        7: "صُمّم لكل مسار نشاط غامر بتقنية مختلفة (%s)، ولكل نشاط استراتيجية وأدوار للمعلم والتلميذ وبطاقة بنموذج TPACK." % techs,
        8: "لكل مسار تقييم إلكتروني من أسئلة الاختيار من متعدد غير أسئلة الاختبار التشخيصي، لقياس تقدم التلميذ، مع تغذية راجعة فورية لكل بديل.",
        9: "نشاط الهدف «%s» نشاط واقع معزز على الويب (WebAR) بالاستراتيجية «%s»، يفتحه التلميذ برمز QR من الكتاب، وفيه خطوات النشاط وأدوار المعلم والتلميذ."
           % (g.get("activity", {}).get("title", ""), g.get("activity", {}).get("strategy", "")),
        10: "تقييم الهدف «%s» صفحة إلكترونية من %d أسئلة تقيس الهدف نفسه، يفتحها التلميذ بعد نشاط الهدف، ولكل إجابة تغذية راجعة."
            % (g.get("assessment", {}).get("title", ""), len(g.get("assessment", {}).get("questions", []))),
        11: "صُمّمت خطة الدرس على نموذج كلية البحرين للمعلمين بعناصره كلها: المعلومات العامة، ومعلومات الدرس والخلفية المعرفية، والنشاط الاستهلالي والمقدمة، وجدول المحتوى بالأهداف والاستراتيجيات وأدوار المعلم والتلميذ والتقييم، والنشاط الختامي، ومهارات القرن الحادي والعشرين. مدة الدرس %s."
            % plan.get("duration", ""),
        12: "صُمّم الكتاب الإلكتروني «%s» درساً رقمياً على هيئة نظام تدريس ذكي: يبدأ التلميذ بالاختبار التشخيصي، ثم يوجهه الكتاب إلى مساره، ثم إلى نشاط الهدف. هويته: %s، وشخصيته «%s» (%s). وأُنتج بالبرامج الثلاثة: Microsoft Word ثم calibre ثم Sigil."
            % (ident.get("book_title", ""), ident.get("theme", ""), char.get("name", ""), char.get("description", "")),
        13: "وُضعت خطة الدرس كاملة صفحةً في نهاية الكتاب الإلكتروني، قبل صفحة المصادر والمراجع.",
        14: "آخر صفحة في الكتاب صفحة المصادر والمراجع بصيغة APA 7 (%d مرجعاً)، والقائمة نفسها في آخر هذا الملف." % len(p.get("references", [])),
        15: "في calibre اختير الإخراج EPUB والإصدار EPUB 3، ثم فُتح الكتاب في Sigil وحُفظ منه الملف النهائي، وحجمه أقل من 10 ميجابايت، ويُفتح في عارض calibre وفي Sigil.",
        16: "هذا الملف هو ملف التوثيق بصيغة Word، وفي أوله بيانات الطالب وبيانات المشروع، ثم فصل لكل خطوة من خطوات المشروع.",
        17: "لكل خطوة من خطوات التنفيذ لقطات شاشة في فصلها من هذا الملف. وهذه الروابط المستخدمة في المشروع، ومع كل رابط رقم الشكل الذي يُظهر محتواه:",
        18: "صُنع ملف PDF من ملف التوثيق هذا ببرنامج Word نفسه. وتُرفع الملفات الثلاثة على بلاك بورد: الكتاب الإلكتروني بصيغة EPUB 3، وملف التوثيق بصيغة Word، وملف التوثيق بصيغة PDF.",
    }[n]


def path_of(row, paths):
    rid, cap = row.get("id", ""), row.get("caption_ar", "")
    for path in paths:
        n = path["n"]
        if ("path%d" % n) in rid or ("المسار " + ORD.get(n, "")) in cap or path.get("name", "@@") in cap:
            return n
    return None


def step_tables(doc, n, p, L):
    les, o = p["lesson"], p["objective"]
    paths = p.get("paths", [])
    g = p.get("goal", {})
    if n == 1:
        table(doc, [("البيان", "القيمة"), ("المادة", les.get("subject", "")), ("الصف", les.get("grade", "")),
                    ("الوحدة", les.get("unit", "")), ("الدرس", "%s: %s" % (les.get("lesson_number", ""), les.get("lesson_title", ""))),
                    ("الكتاب المدرسي", les.get("textbook", "")), ("الصفحات", les.get("pages", ""))], widths=[4, 12])
    elif n == 2:
        para(doc, "الهدف: " + o.get("text", ""), bold=True)
        rows = [("خاصية SMART", "كيف تحققت")] + [(SMART_NAMES[k], v) for k, v in (o.get("smart") or {}).items() if k in SMART_NAMES]
        table(doc, rows, widths=[4.5, 11.5])
        para(doc, "مستوى الهدف في تصنيف بلوم: %s (الفعل «%s»)." % (o.get("level", ""), o.get("verb", "")))
    elif n == 3:
        know, skill = counts(p)
        para(doc, "المعارف السابقة:", bold=True)
        bullets(doc, [u["text"] for u in know])
        para(doc, "المهارات السابقة:", bold=True)
        bullets(doc, [u["text"] for u in skill])
    elif n == 4:
        qn = qnums(p)
        rows = [("النوع", "المعرفة أو المهارة الفرعية", "أرقام أسئلتها")]
        for u in p.get("units", []):
            rows.append((u.get("kind", ""), u["text"], " و ".join(str(x) for x in qn.get(u["id"], [])) or "-"))
        table(doc, rows, widths=[2.2, 10.8, 3])
    elif n == 5:
        pre = p.get("pretest", {})
        units = {u["id"]: u for u in p.get("units", [])}
        pts = pre.get("points_each", 5)
        rows = [("رقم السؤال", "المعرفة أو المهارة التي يقيسها", "مستوى الصعوبة", "الدرجة")]
        for i, q in enumerate(pre.get("questions", []), 1):
            rows.append((str(i), units.get(q.get("unit"), {}).get("text", ""), q.get("level", ""), str(pts)))
        rows.append(("", "المجموع", "", str(pts * len(pre.get("questions", [])))))
        para(doc, "مخطط الاختبار (جدول المواصفات):", bold=True)
        table(doc, rows, widths=[2, 9.5, 2.5, 2], size=10)
        link_line(doc, "رابط الاختبار", L["pretest"])
    elif n == 6:
        rows = [("المسار", "المستوى", "درجة الاختبار", "ما يعالجه")]
        units = {u["id"]: u for u in p.get("units", [])}
        for path in paths:
            lo, hi = path.get("range", [0, 0])
            kinds = sorted({units.get(u, {}).get("kind", "") for u in path.get("units", [])} - {""})
            what = ("الفاقد التعليمي: " + " و".join("ال" + ("معارف" if k == "معرفة" else "مهارات") + " السابقة" for k in kinds)) if kinds else "محتوى إثرائي جديد"
            rows.append(("%s: %s" % (ORD.get(path["n"], path["n"]), path.get("name", "")), path.get("level", ""), "من %s إلى %s" % (lo, hi), what))
        table(doc, rows, widths=[4.5, 2.5, 3, 6])
    elif n == 7:
        rows = [("المسار", "النشاط", "التقنية الغامرة", "الاستراتيجية", "الرابط")]
        for path in paths:
            a = path.get("activity", {})
            rows.append((ORD.get(path["n"], path["n"]), a.get("title", ""), a.get("tech_label", ""), a.get("strategy", ""), L["path%d_activity" % path["n"]]))
        table(doc, rows, widths=[1.8, 3.2, 3.6, 3, 4.4], size=10, links=(4,))
    elif n == 8:
        rows = [("المسار", "التقييم", "عدد الأسئلة", "الرابط")]
        for path in paths:
            a = path.get("assessment", {})
            rows.append(("%s: %s" % (ORD.get(path["n"], path["n"]), path.get("name", "")), a.get("title", ""), str(len(a.get("questions", []))), L["path%d_assessment" % path["n"]]))
        table(doc, rows, widths=[4, 4, 2, 6], size=10, links=(3,))
    elif n == 9:
        a = g.get("activity", {})
        table(doc, [("البيان", "القيمة"), ("النشاط", a.get("title", "")), ("التقنية", a.get("tech_label", "")),
                    ("الاستراتيجية", a.get("strategy", "")), ("الرابط", L["goal_activity"])], widths=[4, 12], links=(1,))
        if a.get("steps"):
            para(doc, "خطوات النشاط:", bold=True)
            numbered(doc, a["steps"])
        roles(doc, a)
        tpack(doc, g.get("tpack"))
    elif n == 10:
        a = g.get("assessment", {})
        rows = [("رقم السؤال", "السؤال")] + [(str(i), q.get("stem", "")) for i, q in enumerate(a.get("questions", []), 1)]
        table(doc, rows, widths=[2.5, 13.5])
        if (o.get("smart") or {}).get("M"):
            para(doc, "معيار تحقق الهدف: " + o["smart"]["M"] + ".")
        link_line(doc, "رابط تقييم الهدف", L["goal_assessment"])
    elif n == 11:
        plan = p.get("plan", {})
        if plan.get("skills21"):
            para(doc, "مهارات القرن الحادي والعشرين في الخطة: " + "، ".join(plan["skills21"]) + ".")


def roles(doc, a):
    t = a.get("teacher", [])
    s = a.get("student", [])
    if not t and not s:
        return
    rows = [("دور المعلم", "دور التلميذ")]
    for i in range(max(len(t), len(s))):
        rows.append((t[i] if i < len(t) else "", s[i] if i < len(s) else ""))
    table(doc, rows, widths=[8, 8])


def tpack(doc, tp):
    if not tp:
        return
    rows = [("مكوّن TPACK", "في هذا النشاط")] + [(name, tp[k]) for k, name in TPACK_NAMES if tp.get(k)]
    table(doc, rows, widths=[4, 12], size=10)


def cover(doc, p):
    s, les, ident = p["student"], p["lesson"], p.get("identity", {})
    for _ in range(2):
        doc.add_paragraph()
    para(doc, s.get("university", ""), WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=15)
    para(doc, s.get("college", ""), WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=14)
    para(doc, "المقرر: %s (%s)" % (s.get("course_name", ""), s.get("course_code", "")), WD_ALIGN_PARAGRAPH.CENTER, size=13)
    doc.add_paragraph()
    t = doc.add_paragraph(style="Title")
    add_runs(t, "ملف توثيق المشروع النهائي")
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para(doc, "درس رقمي: «%s»" % ident.get("book_title", ""), WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16)
    para(doc, "%s، الدرس %s «%s»، %s" % (les.get("subject", ""), les.get("lesson_number", ""), les.get("lesson_title", ""), les.get("grade", "")),
         WD_ALIGN_PARAGRAPH.CENTER, size=13)
    for _ in range(4):
        doc.add_paragraph()
    for line in ("إعداد الطالب: " + s.get("name", ""),
                 "الرقم الجامعي: %s   |   الشعبة: %s" % (s.get("id", ""), s.get("section", "")),
                 "إشراف: " + s.get("instructor", ""),
                 "%s   |   العام الجامعي %s" % (s.get("semester", ""), s.get("year", ""))):
        para(doc, line, WD_ALIGN_PARAGRAPH.CENTER, size=13)
    page_break(doc)
    title = doc.add_paragraph(style="TOC Heading")      # not a Heading 1: the contents must not list itself
    add_runs(title, "المحتويات")
    par = doc.add_paragraph()
    add_field(par, 'TOC \\o "1-2" \\h \\z \\u', "يُحدَّث جدول المحتويات عند فتح الملف في Word (انقر عليه ثم F9).")


def data_chapter(doc, p, L):
    s, les, o, ident = p["student"], p["lesson"], p["objective"], p.get("identity", {})
    heading(doc, "بيانات الطالب وبيانات المشروع", 1)
    heading(doc, "بيانات الطالب", 2)
    table(doc, [("البيان", "القيمة"), ("اسم الطالب", s.get("name", "")), ("الرقم الجامعي", s.get("id", "")),
                ("الشعبة", s.get("section", "")), ("التخصص", s.get("major", "")),
                ("المقرر", "%s (%s)" % (s.get("course_name", ""), s.get("course_code", ""))),
                ("الأستاذ", s.get("instructor", "")), ("الفصل الدراسي", "%s، العام الجامعي %s" % (s.get("semester", ""), s.get("year", "")))],
          widths=[4, 12])
    heading(doc, "بيانات المشروع", 2)
    paths = p.get("paths", [])
    table(doc, [("البيان", "القيمة"), ("عنوان المشروع", "إنشاء درس رقمي على هيئة نظام تدريس ذكي"),
                ("اسم الكتاب الإلكتروني", ident.get("book_title", "")),
                ("الدرس", "%s: %s (%s، %s)" % (les.get("lesson_number", ""), les.get("lesson_title", ""), les.get("textbook", ""), les.get("pages", ""))),
                ("المادة والصف", "%s، %s" % (les.get("subject", ""), les.get("grade", ""))),
                ("الهدف التعليمي", o.get("text", "")),
                ("المسارات", "، ".join("%s (%s)" % (x.get("name", ""), x.get("level", "")) for x in paths)),
                ("ملفات التسليم", "الكتاب الإلكتروني (EPUB 3)، وملف التوثيق (Word و PDF)")], widths=[4, 12])
    heading(doc, "ملخص المشروع", 2)
    acts = "، ".join("%s «%s»" % (x.get("activity", {}).get("tech_label", ""), x.get("activity", {}).get("title", "")) for x in paths)
    para(doc, "«%s» درس رقمي تفاعلي على هيئة نظام تدريس ذكي لدرس «%s» في %s. يبدأ التلميذ باختبار تشخيصي إلكتروني، فتوجهه درجته إلى واحد من ثلاثة مسارات أنشطتها: %s. ولكل مسار تقييم بتغذية راجعة، ثم يلتقي التلاميذ في نشاط الهدف «%s» بتقنية الواقع المعزز، ثم تقييم الهدف. وفي آخر الكتاب خطة الدرس والمصادر والمراجع."
         % (ident.get("book_title", ""), les.get("lesson_title", ""), les.get("subject", ""), acts, p.get("goal", {}).get("activity", {}).get("title", "")))
    if p.get("ai_disclosure"):
        para(doc, "الاستعانة بالذكاء الاصطناعي: استُعين بمساعد ذكاء اصطناعي في تنظيم الخطوات التقنية وتجهيز بعض الملفات وصياغة أجزاء من النصوص، "
                  "وراجع الطالب المحتوى التعليمي كله (الهدف والمهارات والأسئلة والأنشطة والتقييمات) واعتمده بنفسه.", size=11)


def references(doc, p):
    heading(doc, "المصادر والمراجع", 1)
    for r in p.get("references", []):
        e = (r.get("apa") or "").strip()
        if not e:
            continue
        if re.match(r"[A-Za-z]", e):
            par = add_ltr_paragraph(doc, e)
        else:
            par = para(doc, e)
        par.paragraph_format.left_indent = Cm(1.0)         # APA hanging indent
        par.paragraph_format.first_line_indent = Cm(-1.0)


# ================================================================ build and check
def build(project, p):
    out_dir = project / "docs"
    out = out_dir / "documentation.docx"
    out_dir.mkdir(parents=True, exist_ok=True)
    L = resolve_links(p)
    rows, by = read_evidence(project)
    doc = new_document(p)
    cover(doc, p)
    data_chapter(doc, p, L)
    figs = Figures(project, out_dir / "_img")
    paths = p.get("paths", [])
    for n in range(1, 19):
        heading(doc, "الخطوة %d: %s" % (n, STEP_TITLES[n]), 1)
        para(doc, describe(n, p, L))
        ev = by.get(n, [])
        if n in (7, 8):
            step_tables(doc, n, p, L)
            for path in paths:
                mine = [r for r in ev if path_of(r, paths) == path["n"]]
                if n == 8 and not mine:
                    continue                     # no empty sub-headings
                heading(doc, "المسار %s: %s" % (ORD.get(path["n"], path["n"]), path.get("name", "")), 2)
                if n == 7:
                    a = path.get("activity", {})
                    if a.get("steps"):
                        para(doc, "خطوات النشاط:", bold=True)
                        numbered(doc, a["steps"])
                    roles(doc, a)
                    tpack(doc, path.get("tpack"))
                for r in mine:
                    figs.add(doc, r)
            rest = [r for r in ev if path_of(r, paths) is None]
            if rest:
                heading(doc, "مشترك بين المسارات", 2)
                for r in rest:
                    figs.add(doc, r)
        elif n == 17:
            for r in ev:
                figs.add(doc, r)
            links_table(doc, p, L, figs, by, rows)
        else:
            step_tables(doc, n, p, L)
            for r in ev:
                figs.add(doc, r)
    references(doc, p)
    try:
        doc.save(out)
    except PermissionError:
        raise SystemExit("the Word file is open: close %s and run again" % out)
    print("saved %s  (%.1f MB, %d figures, font %s)" % (out, out.stat().st_size / 1e6, figs.n, Style.font))
    return out, figs


def links_table(doc, p, L, figs, by, rows):
    names = {"pretest": "الاختبار التشخيصي", "goal_activity": "نشاط الهدف (WebAR)", "goal_assessment": "تقييم الهدف"}
    for path in p.get("paths", []):
        n = path["n"]
        names["path%d_activity" % n] = "نشاط المسار %s: %s" % (ORD.get(n, n), path.get("activity", {}).get("title", ""))
        names["path%d_assessment" % n] = "تقييم المسار %s" % ORD.get(n, n)
    order = ["pretest"] + [k for path in p.get("paths", []) for k in ("path%d_activity" % path["n"], "path%d_assessment" % path["n"])] + ["goal_activity", "goal_assessment"]
    t = doc.add_table(rows=1, cols=3)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    rtl_table(t)
    repeat_header(t.rows[0])
    for c, text in zip(t.rows[0].cells, ("الرابط", "العنوان", "شكل محتواه")):
        shade(c, Style.head_fill)
        add_runs(c.paragraphs[0], text, bold=True, size=10.5)
    figs.link_fig = {}
    for key in order:
        fig = None
        for r in rows:
            if (r.get("tag") or "").strip() == "link:" + key and r["id"] in figs.num:
                fig = figs.num[r["id"]]
                break
        if fig is None:
            cands = by.get(LINK_STEP.get(key, 0), [])
            if key.startswith("path"):
                n = int(key[4])
                cands = [r for r in cands if path_of(r, p.get("paths", [])) == n] or []
            for r in cands:
                if r["id"] in figs.num:
                    fig = figs.num[r["id"]]
                    break
        figs.link_fig[key] = fig
        cells = t.add_row().cells
        add_runs(cells[0].paragraphs[0], names.get(key, key), size=10.5)
        if L.get(key) and not bad_link(L[key]):
            add_hyperlink(cells[1].paragraphs[0], L[key])
        else:
            add_runs(cells[1].paragraphs[0], "(لم يُضف بعد)", size=10.5)
        add_runs(cells[2].paragraphs[0], ("شكل %d" % fig) if fig else "-", size=10.5)
    fix_widths(t, (5.5, 8, 2.5))
    doc.add_paragraph()


def check(project, p, path, figs=None):
    problems, warnings = [], []
    if not path.exists():
        return ["the Word file was not built: " + str(path)], warnings
    z = zipfile.ZipFile(path)
    xml = z.read("word/document.xml").decode("utf-8")
    text = re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", xml))
    text = text.replace("&amp;", "&").replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
    flat = re.sub(r"\s+", " ", text)
    for pat, what in INTERNAL:
        for m in re.finditer(pat, flat):
            problems.append("%s: «%s» … %s" % (what, m.group(0), flat[max(0, m.start() - 40): m.end() + 30]))
    for n in range(1, 19):
        if "الخطوة %d: %s" % (n, STEP_TITLES[n]) not in flat:
            problems.append("chapter for step %d is missing" % n)
    L = resolve_links(p)
    for key, url in L.items():
        if bad_link(url):
            problems.append("link %s is missing or a placeholder (%s): put it in project.json" % (key, url or "empty"))
    _rows, by = read_evidence(project)
    for n in range(1, 19):
        if not by.get(n):
            warnings.append("step %d (%s) has no screenshot with include_in_doc=yes" % (n, STEP_TITLES[n]))
    if figs is not None:
        for f in figs.missing:
            problems.append("picture listed in evidence/index.csv not found: " + f)
        for key, fig in getattr(figs, "link_fig", {}).items():
            if not fig:
                warnings.append("no figure shows the content of link %s (tag a capture with link:%s)" % (key, key))
    size = path.stat().st_size / 1e6
    if size > LIMIT_MB:
        warnings.append("the Word file is %.1f MB (above %d MB)" % (size, LIMIT_MB))
    pics = sum(1 for n_ in z.namelist() if n_.startswith("word/media/"))
    print("checked: %.1f MB, %d pictures, %d characters" % (size, pics, len(flat)))
    return problems, warnings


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
    ap = argparse.ArgumentParser(description="Documentation file (Word + PDF), one chapter per assignment step")
    ap.add_argument("--project", default=".")
    ap.add_argument("--no-pdf", action="store_true", help="skip the PDF (no Microsoft Word needed)")
    ap.add_argument("--check", action="store_true", help="check the existing Word file only")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    pj = project / "project.json"
    if not pj.exists():
        raise SystemExit("project.json not found in " + str(project))
    p = json.loads(pj.read_text(encoding="utf-8"))
    out = project / "docs" / "documentation.docx"
    figs = None
    extra = []
    if not a.check:
        out, figs = build(project, p)
        if not a.no_pdf and not to_pdf(out):
            extra.append("the PDF was not written (is Microsoft Word installed? is the PDF open?)")
    problems, warnings = check(project, p, out, figs)
    problems += extra
    for w in warnings:
        print("warning:", w)
    if problems:
        print("Problems:")
        for i, pr in enumerate(problems, 1):
            print("%d. %s" % (i, pr))
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
