# -*- coding: utf-8 -*-
"""The book's Word manuscript: thirteen pages in the order the assignment asks, built from project.json.

    python -X utf8 <skill>/scripts/build_book_docx.py --project <dir>           builds book/word/book.generated.docx, then checks it
    python -X utf8 <skill>/scripts/build_book_docx.py --project <dir> check [file.docx]
                                                                               checks a file (default: book/word/book.docx when it
                                                                               exists, else the generated one)

The file that goes on to calibre is book/word/book.docx: open the generated file in Word, look at it (Navigation pane =
the thirteen Heading 1), and save it from Word under that name (File > Save As). Running this script again never
replaces what was saved from Word.

What the file follows (the course workshop and what calibre needs):
  - Arabic in all three places calibre reads (document language property, w:lang w:val and w:bidi) and a
    right-to-left section; otherwise calibre writes lang="en" on every page.
  - each page starts with a Heading 1 that carries a Word bookmark (Insert > Bookmark) and ends with a Page Break, so
    calibre makes one file per page; screens inside a page are Heading 2; body is Normal; no blank paragraphs, no
    header, footer or page numbers; pictures In Line with Text with alternative text.
  - links between pages are hyperlinks to those bookmarks (Insert > Link > Place in This Document): the index page,
    the three path links of the pretest, the links between the paths and to the goal.
  - every page ends with a marker [[page:<name>]]: in Sigil the whole page is replaced by its designed page from
    book/sigil-inbox/Text/ (build_book_pages.py). A missing web link is written [[link:<name>]] until project.json has it.
"""
import argparse
import io
import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# ---------------------------------------------------------------- shared with build_book_pages.py
# (file name in Sigil, bookmark name). calibre turns a bookmark into id="id_<bookmark>" on the heading.
PAGES = [("01-cover", "cover"), ("02-assignment", "assignment"), ("03-lesson", "lesson"), ("04-objective", "objective"),
         ("05-index", "index"), ("06-guide", "guide"), ("07-pretest", "pretest"), ("08-path1", "path1"),
         ("09-path2", "path2"), ("10-path3", "path3"), ("11-goal", "goal"), ("12-plan", "plan"), ("13-references", "references")]
FILE = {mark: name + ".xhtml" for name, mark in PAGES}
ORDINAL = {1: "الأول", 2: "الثاني", 3: "الثالث"}
TPACK_LABELS = [("T", "المعرفة التقنية (T)"), ("P", "المعرفة التربوية (P)"), ("C", "معرفة المحتوى (C)"),
                ("TP", "التقنية مع التربية (TPK)"), ("TC", "التقنية مع المحتوى (TCK)"), ("PC", "التربية مع المحتوى (PCK)"),
                ("TPACK", "التكامل (TPACK)")]
DEFAULT_ASSIGNMENT = {
    "title": "المشروع النهائي: درس رقمي على هيئة نظام تدريس ذكي (ITS)",
    "text": "كتاب إلكتروني تفاعلي (EPUB3) يبدأ باختبار تشخيصي يوجّه كل تلميذ إلى مسار يناسبه: منخفض أو متوسط أو مرتفع، "
            "ثم ينتهي بنشاط الهدف بالواقع المعزز (WebAR) وتقييمه. يُنتَج الكتاب بخط Word ثم calibre ثم Sigil.",
}
# the character's sentence on a page when project.json gives none (voice.lines[].id = the page's bookmark, or "hello")
DEFAULT_LINES = {
    "hello": "أهلاً! أنا {name}. هيا نتعلّم معاً.",
    "objective": "هذا هدف درسنا اليوم.",
    "guide": "اقرأ الخطوات، ثم ابدأ رحلتك.",
    "pretest": "ابدأ الاختبار، ثم اكتب درجتك لتعرف مسارك.",
    "path1": "هذا مسارك. هيا نبدأ النشاط!",
    "path2": "هذا مسارك. هيا نبدأ النشاط!",
    "path3": "هذا مسارك. هيا نكتشف!",
    "goal": "وصلنا إلى نشاط الهدف. هيا نطبّق ما تعلّمناه!",
}
# default file names of the pages on the student's site (links.site_base + name); any links.<key> overrides
# = the pages build_web.py writes; the ONE place where site URLs are defined (build_plan / build_doc import urls())
SITE_FILES = {"pretest": "", "path1_assessment": "assessment.html?id=path1", "path2_assessment": "assessment.html?id=path2",
              "path3_assessment": "assessment.html?id=path3", "goal_assessment": "assessment.html?id=goal"}
TECH_FILES = {"game": "game.html?path=%d", "tour360": "tour360.html?path=%d"}


def load_project(project_dir):
    path = Path(project_dir) / "project.json"
    if not path.exists():
        sys.exit("project.json not found in %s (copy templates/project.example.json there and fill it in)" % Path(project_dir).resolve())
    return json.loads(path.read_text(encoding="utf-8"))


def titles(P):
    """the Heading 1 of every page (the same words in Word, in the designed pages and in the book's contents)"""
    t = {"cover": P["identity"]["book_title"], "assignment": "بيانات التكليف", "lesson": "بيانات الدرس", "objective": "هدف الدرس",
         "index": "الفهرس", "guide": "إرشادات التلميذ", "pretest": "الاختبار التشخيصي", "goal": "واجهة الهدف",
         "plan": "خطة الدرس", "references": "المصادر والمراجع"}
    if P.get("pretest", {}).get("title"):
        t["pretest"] += ": " + P["pretest"]["title"]
    for p in P["paths"]:
        t["path%d" % p["n"]] = "المسار %s: %s" % (ORDINAL[p["n"]], p["name"])
    if P.get("goal", {}).get("activity", {}).get("title"):
        t["goal"] += ": " + P["goal"]["activity"]["title"]
    return t


def urls(P):
    """every web link of the book: key -> url ('' while it is not known yet)"""
    links = P.get("links", {})
    base = (links.get("site_base") or "").strip()
    if base and not base.endswith("/"):
        base += "/"
    out = {}
    for key, name in SITE_FILES.items():
        out[key] = links.get(key) or (base + name if base else "")
    for p in P["paths"]:
        a = p["activity"]
        key = "path%d_activity" % p["n"]
        url = links.get(key) or a.get("link") or ""
        if not url and a.get("tech") == "webar":
            url = links.get("path%d_webar" % p["n"], "")
        if not url and a.get("tech") in TECH_FILES and base:
            url = base + TECH_FILES[a["tech"]] % p["n"]
        out[key] = url
    out["goal_activity"] = links.get("goal_activity") or P["goal"]["activity"].get("link") or links.get("goal_webar", "")
    if links.get("plan") or base:
        out["plan"] = links.get("plan") or base + "plan.pdf"   # build_plan.py copies the PDF to site/plan.pdf
    return {k: v.strip() for k, v in out.items()}


def link_problems(P):
    problems = []
    base = P.get("links", {}).get("site_base", "")
    if re.search(r"USERNAME|REPO", base):
        problems.append("links.site_base still has the example USERNAME/REPO: write your GitHub Pages address")
    for key, url in urls(P).items():
        if not url:
            problems.append("no web link yet for %s (fill links.%s or the activity's link in project.json)" % (key, key))
        elif not url.startswith("https://"):
            problems.append("link %s is not https: %s" % (key, url))
    return problems


def unit_numbers(P):
    """unit id -> its number as the pupil sees it (1, 2, ...): internal ids such as U3 never appear in the book"""
    return {u["id"]: i + 1 for i, u in enumerate(P["units"])}


def unit_rows(P):
    """[(number, kind, text, question numbers, marks)] for the pretest's table of units x questions"""
    pts = P["pretest"].get("points_each", 5)
    rows = []
    for i, u in enumerate(P["units"]):
        qs = [j + 1 for j, q in enumerate(P["pretest"]["questions"]) if q["unit"] == u["id"]]
        rows.append((i + 1, u["kind"], u["text"], qs, len(qs) * pts))
    return rows


def path_ranges(P):
    """the three score bands as the assignment words them: below 25, 25 to 75, above 75 (from paths[].range)"""
    paths = sorted(P["paths"], key=lambda p: p["n"])
    mid = paths[1]["range"]
    return {1: "أقل من %d" % mid[0], 2: "من %d إلى %d" % (mid[0], mid[1]), 3: "أكبر من %d" % mid[1]}, mid[0], mid[1]


def voice_line(P, key):
    for line in P.get("voice", {}).get("lines", []):
        if line.get("id") == key and line.get("text"):
            return line["text"]
    default = DEFAULT_LINES.get(key)
    return default.format(name=P["identity"]["character"]["name"]) if default else ""


def unit_label(P, unit):
    nums = unit_numbers(P)
    if unit in nums:
        u = P["units"][nums[unit] - 1]
        return "%s %d: %s" % (u["kind"], nums[unit], u["text"])
    return unit          # e.g. «إثراء» for the enrichment path


def plan_lines(P):
    pl = P.get("plan", {})
    out = []
    for label, key in (("مدة الدرس", "duration"), ("التاريخ", "date"), ("اليوم والوقت", "day_time"), ("المدرسة", "school")):
        if pl.get(key):
            out.append((label, pl[key]))
    for label, key in (("المواد والأدوات", "materials"), ("المفاهيم الجديدة", "new_concepts"), ("مهارات القرن الحادي والعشرين", "skills21")):
        if pl.get(key):
            out.append((label, "، ".join(pl[key])))
    for label, key in (("التهيئة", "warmup"), ("التمهيد", "intro"), ("الغلق", "closing")):
        if pl.get(key):
            out.append((label, pl[key]))
    # the six elements the brief requires in the plan, summarised on the book page (full plan = links.plan)
    out.append(("المعارف والمهارات السابقة", "، ".join(u["text"] for u in P.get("units", []))))
    out.append(("الهدف", P["objective"]["text"]))
    for p in P.get("paths", []):
        a = p["activity"]
        out.append(("نشاط المسار %s" % ORDINAL[p["n"]], "%s · %s · %s" % (a["title"], a.get("tech_label", a.get("tech", "")), a.get("strategy", ""))))
        out.append(("تقييم المسار %s" % ORDINAL[p["n"]], p.get("assessment", {}).get("title", "تقييم بتغذية راجعة (رابطه في صفحة المسار)")))
    ga = P["goal"]["activity"]
    out.append(("نشاط الهدف", "%s · %s · %s" % (ga["title"], ga.get("tech_label", "WebAR"), ga.get("strategy", ""))))
    out.append(("تقييم الهدف", P["goal"].get("assessment", {}).get("title", "تقييم الهدف")))
    return out


def qr_png(url, scale=10):
    import segno
    buf = io.BytesIO()
    segno.make(url, error="m").save(buf, kind="png", scale=scale, border=2)
    return buf.getvalue()


AI_LINE = "استُعين بأدوات الذكاء الاصطناعي في المساعدة على صياغة بعض النصوص وتوليد بعض الوسائط، وراجع الطالب كل ما استُعمل منها وعدّله."


# ---------------------------------------------------------------- the Word file
class Book:
    def __init__(self, P, project):
        from docx import Document
        from docx.shared import Cm
        from docx_rtl import set_document_rtl, style_rtl
        self.P, self.project = P, Path(project)
        self.urls = urls(P)
        self.t = titles(P)
        self.doc = Document()
        sect = self.doc.sections[0]
        sect.page_width, sect.page_height = Cm(21), Cm(29.7)
        sect.left_margin = sect.right_margin = sect.top_margin = sect.bottom_margin = Cm(2.2)
        set_document_rtl(self.doc, "ar-BH")
        # python-docx starts from a Word 2010 template: without this Word opens the file in Compatibility Mode
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        for node in self.doc.settings.element.iter(w + "compatSetting"):
            if node.get(w + "name") == "compatibilityMode":
                node.set(w + "val", "15")
        # the book's two families (identity.fonts); Word shows a substitute if one is not installed, and calibre's
        # "Filter style information: Fonts" drops them anyway (the designed pages bring their own fonts)
        fonts = dict({"heading": "IBM Plex Sans Arabic", "body": "Tajawal"}, **P["identity"].get("fonts", {}))
        st = self.doc.styles
        style_rtl(st["Normal"], fonts["body"], 14)
        style_rtl(st["Heading 1"], fonts["heading"], 24, bold=True, color=(27, 36, 48))
        style_rtl(st["Heading 2"], fonts["heading"], 17, bold=True, color=(31, 138, 91))
        style_rtl(st["Caption"], fonts["body"], 11, color=(90, 90, 90))
        style_rtl(st["Quote"], fonts["body"], 14, color=(27, 36, 48))
        self.pages = 0
        self.assets = self.project / "book" / "word" / "assets"
        self.assets.mkdir(parents=True, exist_ok=True)

    # ---- paragraphs
    def p(self, text, style=None, **fmt):
        from docx_rtl import add_runs
        par = self.doc.add_paragraph(style=style)
        return add_runs(par, text, **fmt)

    def labelled(self, label, text):
        from docx_rtl import add_runs
        par = self.doc.add_paragraph()
        add_runs(par, label + ": ", bold=True)
        add_runs(par, text)

    def h1(self, key):
        from docx_rtl import add_bookmark, add_runs
        if self.pages:
            self.doc.add_page_break()
        self.pages += 1
        h = self.doc.add_heading(level=1)
        add_runs(h, self.t[key])
        add_bookmark(h, key)

    def h2(self, text):
        from docx_rtl import add_runs
        add_runs(self.doc.add_heading(level=2), text)

    def end_page(self, key):
        self.p("[[page:%s]]" % key)

    def link_to(self, key, text=None, par=None):
        from docx_rtl import add_internal_link
        add_internal_link(par if par is not None else self.doc.add_paragraph(), key, text or self.t[key])

    def index_link(self):
        self.link_to("index", "العودة إلى الفهرس")

    def say(self, key):
        from docx_rtl import add_runs
        line = voice_line(self.P, key)
        if line:
            par = self.doc.add_paragraph(style="Quote")
            add_runs(par, self.P["identity"]["character"]["name"] + ": ", bold=True)
            add_runs(par, line)

    def picture(self, path, alt, width_cm):
        from docx.shared import Cm
        par = self.doc.add_paragraph()
        shape = par.add_run().add_picture(str(path), width=Cm(width_cm))
        shape._inline.docPr.set("descr", alt)

    def web(self, label, key, alt):
        """a link to a published page, its QR code and the line under the code; a missing link stays a marker"""
        from docx_rtl import add_hyperlink, add_runs
        url = self.urls.get(key, "")
        par = self.doc.add_paragraph()
        if not url:
            add_runs(par, label + ": ", bold=True)
            add_runs(par, "[[link:%s]]" % key)
            return
        add_hyperlink(par, url, label)
        png = self.assets / ("qr-%s.png" % key.replace("_", "-"))
        png.write_bytes(qr_png(url))
        self.picture(png, alt, 4.0)
        self.p("امسح الرمز بكاميرا الجوال", style="Caption")

    def bullets(self, items):
        for item in items:
            self.p("• " + item)

    def steps(self, items):
        for i, s in enumerate(items):
            self.p("%d. %s" % (i + 1, s))

    # ---- tables
    def table(self, rows, widths, head=True):
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from docx.shared import Cm
        from docx_rtl import add_runs, rtl_table
        t = self.doc.add_table(rows=len(rows), cols=len(rows[0]))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        rtl_table(t)
        for r, cells in enumerate(rows):
            for c, text in enumerate(cells):
                cell = t.rows[r].cells[c]
                cell.width = Cm(widths[c])
                add_runs(cell.paragraphs[0], str(text), bold=(head and r == 0) or (not head and c == 0))
        return t

    def tpack(self, card):
        self.h2("بطاقة TPACK (للمعلّم)")
        self.table([(label, card.get(k, "")) for k, label in TPACK_LABELS if card.get(k)], [5.0, 11.6], head=False)

    def roles(self, activity):
        self.h2("دور المعلّم")
        self.bullets(activity.get("teacher", []))
        self.h2("دور التلميذ")
        self.bullets(activity.get("student", []))


def build(project):
    from docx_rtl import add_runs
    P = load_project(project)
    b = Book(P, project)
    s, L, idt = P["student"], P["lesson"], P["identity"]
    ranges, low, high = path_ranges(P)

    # 01 cover (calibre may add the cover picture before it; these are the cover's words)
    b.h1("cover")
    b.p("%s · %s" % (L["subject"], L["grade"]), bold=True)
    b.p("الدرس %s: %s" % (L["lesson_number"], L["lesson_title"]))
    for label, value in (("إعداد الطالب", s["name"]), ("الرقم الجامعي", s["id"]), ("الشعبة", s["section"]),
                         ("التخصص", s.get("major", "")), ("المقرر", "%s %s" % (s["course_code"], s["course_name"])),
                         ("إشراف", s["instructor"]), ("المؤسسة", "%s، %s" % (s["college"], s["university"])),
                         ("الفصل الدراسي", "%s %s" % (s["semester"], s["year"]))):
        if value:
            b.labelled(label, value)
    b.end_page("cover")

    # 02 assignment
    a = dict(DEFAULT_ASSIGNMENT, **P.get("assignment", {}))
    b.h1("assignment")
    b.index_link()
    b.labelled("عنوان التكليف", a["title"])
    b.labelled("شرح مبسط", a["text"])
    b.labelled("المقرر", "%s %s" % (s["course_code"], s["course_name"]))
    b.labelled("موعد التسليم", s["due"])
    b.end_page("assignment")

    # 03 lesson
    b.h1("lesson")
    b.index_link()
    b.table([("المادة", L["subject"]), ("الصف", L["grade"]), ("الوحدة", L["unit"]),
             ("الدرس", "%s: %s" % (L["lesson_number"], L["lesson_title"])), ("الكتاب المدرسي", L["textbook"]),
             ("الصفحات", L["pages"])], [4.6, 12.0], head=False)
    for i, img in enumerate(L.get("textbook_images", [])):
        path = (b.project / img) if not Path(img).is_absolute() else Path(img)
        if path.exists():
            b.picture(path, "صفحة من الكتاب المدرسي: درس %s (%d)" % (L["lesson_title"], i + 1), 11.5)
    b.end_page("lesson")

    # 04 objective
    o = P["objective"]
    b.h1("objective")
    b.index_link()
    b.say("objective")
    b.p(o["text"], bold=True)
    b.labelled("مستوى الهدف", "%s (الفعل: %s)" % (o["level"], o["verb"]))
    smart = o.get("smart", {})
    names = [("S", "محدد"), ("M", "قابل للقياس"), ("A", "قابل للتحقيق"), ("R", "مرتبط بالدرس"), ("T", "محدد بزمن")]
    b.table([("%s (%s)" % (ar, k), smart[k]) for k, ar in names if smart.get(k)], [4.6, 12.0], head=False)
    b.end_page("objective")

    # 05 index
    b.h1("index")
    for name, key in PAGES:
        if key not in ("cover", "index"):
            b.link_to(key)
    b.end_page("index")

    # 06 learner guide
    b.h1("guide")
    b.index_link()
    b.say("guide")
    b.steps(P.get("guide", []))
    b.end_page("guide")

    # 07 pretest
    pt = P["pretest"]
    b.h1("pretest")
    b.index_link()
    b.say("pretest")
    b.p("%d سؤالاً من السهل إلى الصعب، لكل سؤال %d درجات، والمجموع 100." % (len(pt["questions"]), pt.get("points_each", 5)))
    b.web("ابدأ الاختبار", "pretest", "رمز QR يفتح الاختبار التشخيصي")
    b.h2("ماذا يقيس الاختبار؟")
    rows = [("#", "النوع", "المعرفة أو المهارة السابقة", "أرقام الأسئلة", "الدرجة")]
    rows += [(n, kind, text, " و ".join(str(q) for q in qs), m) for n, kind, text, qs, m in unit_rows(P)]
    b.table(rows, [1.0, 2.0, 8.6, 2.8, 2.2])
    b.h2("درجتي ومساري")
    b.p("اكتب درجتك هنا")
    b.p("[[box:score]]")
    for p in sorted(P["paths"], key=lambda x: x["n"]):
        b.link_to("path%d" % p["n"], "%s: المسار %s (%s)" % (ranges[p["n"]], ORDINAL[p["n"]], p["name"]))
    if P.get("pretest_tpack"):
        b.tpack(P["pretest_tpack"])
    b.end_page("pretest")

    # 08-10 paths
    content_head = {1: "ماذا سأتعلّم؟", 2: "على ماذا سأتدرّب؟", 3: "ماذا سأكتشف؟"}
    for p in sorted(P["paths"], key=lambda x: x["n"]):
        n, key, act = p["n"], "path%d" % p["n"], p["activity"]
        b.h1(key)
        b.index_link()
        b.p("المستوى: %s · لمن درجته %s" % (p["level"], ranges[n]), bold=True)
        b.say(key)
        b.h2(content_head.get(n, "ماذا سأتعلّم؟"))
        b.table([("#", content_head.get(n, "ماذا سأتعلّم؟"), "المعرفة أو المهارة")] +
                [(i + 1, c["what"], unit_label(P, c["unit"])) for i, c in enumerate(p["content"])], [1.0, 8.6, 7.0])
        b.h2("النشاط: " + act["title"])
        b.labelled("التقنية", act.get("tech_label", ""))
        b.labelled("الاستراتيجية", act.get("strategy", ""))
        b.p("خطوات النشاط", bold=True)
        b.steps(act.get("steps", []))
        b.web("ابدأ النشاط", key + "_activity", "رمز QR يفتح نشاط %s" % act["title"])
        b.roles(act)
        b.h2("التقييم: " + p.get("assessment", {}).get("title", "تقييم المسار"))
        b.web("ابدأ التقييم", key + "_assessment", "رمز QR يفتح تقييم المسار %s" % ORDINAL[n])
        par = b.doc.add_paragraph()
        add_runs(par, "إذا أتقنت التقييم فانتقل إلى ")
        b.link_to("goal", "واجهة الهدف", par=par)
        b.p("مسارات أخرى", bold=True)
        for other in sorted(P["paths"], key=lambda x: x["n"]):
            if other["n"] != n:
                b.link_to("path%d" % other["n"])
        if p.get("tpack"):
            b.tpack(p["tpack"])
        b.end_page(key)

    # 11 goal interface
    g = P["goal"]
    ga = g["activity"]
    b.h1("goal")
    b.index_link()
    b.say("goal")
    b.h2("هدفنا")
    b.p(o["text"], bold=True)
    b.h2("النشاط: " + ga["title"])
    b.labelled("التقنية", ga.get("tech_label", ""))
    b.labelled("الاستراتيجية", ga.get("strategy", ""))
    b.p("خطوات النشاط", bold=True)
    b.steps(ga.get("steps", []))
    b.web("ابدأ النشاط بالواقع المعزز", "goal_activity", "رمز QR يفتح نشاط الهدف بالواقع المعزز")
    b.roles(ga)
    b.h2("التقييم: " + g.get("assessment", {}).get("title", "تقييم الهدف"))
    b.web("ابدأ التقييم", "goal_assessment", "رمز QR يفتح تقييم الهدف")
    if g.get("tpack"):
        b.tpack(g["tpack"])
    b.p("العودة إلى المسارات", bold=True)
    for p in sorted(P["paths"], key=lambda x: x["n"]):
        b.link_to("path%d" % p["n"])
    b.end_page("goal")

    # 12 lesson plan (its full page comes from the lesson plan builder, pasted in Sigil)
    b.h1("plan")
    b.index_link()
    b.table([("البند", "التفاصيل")] + plan_lines(P), [4.6, 12.0])
    if b.urls.get("plan"):
        b.web("خطة الدرس كاملة", "plan", "رمز QR يفتح خطة الدرس")
    b.end_page("plan")

    # 13 references (APA 7)
    from docx_rtl import add_ltr_paragraph
    b.h1("references")
    b.index_link()
    for ref in P.get("references", []):
        add_ltr_paragraph(b.doc, ref["apa"])
        if ref.get("used_for"):
            b.p("استُعمل في: " + ref["used_for"], style="Caption")
    if P.get("ai_disclosure"):
        b.h2("استعمال الذكاء الاصطناعي")
        b.p(AI_LINE)
    b.end_page("references")

    core = b.doc.core_properties
    core.title = idt["book_title"]
    core.author = s["name"]
    core.language = "ar-BH"
    core.comments = ""
    out = b.project / "book" / "word" / "book.generated.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    b.doc.save(out)
    print("saved %s (%d KB): %d pages, %d paragraphs, %d tables, %d pictures"
          % (out, out.stat().st_size // 1024, b.pages, len(b.doc.paragraphs), len(b.doc.tables), len(b.doc.inline_shapes)))
    return out


# ---------------------------------------------------------------- the check
def check(project, path):
    P = load_project(project)
    t = titles(P)
    z = zipfile.ZipFile(path)
    x = z.read("word/document.xml").decode("utf8")
    styles = z.read("word/styles.xml").decode("utf8")
    core = z.read("docProps/core.xml").decode("utf8") if "docProps/core.xml" in z.namelist() else ""
    paras = re.findall(r"<w:p[ >].*?</w:p>", x, re.S)

    def text_of(p):
        return "".join(re.findall(r"<w:t[^>]*>([^<]*)<", p)).replace("&amp;", "&")
    problems = []
    h1 = [text_of(p) for p in paras if re.search(r'w:pStyle w:val="(?:Heading1|1)"', p)]
    wanted = [t[k] for _, k in PAGES]
    if h1 != wanted:
        problems.append("the Heading 1 list is not the thirteen pages in order:\n      found    %s\n      expected %s" % (h1, wanted))
    breaks = len(re.findall(r'<w:br w:type="page"/>', x)) + x.count("<w:pageBreakBefore/>")
    if breaks != 12:
        problems.append("expected 12 page breaks (one after each page but the last), found %d" % breaks)
    bookmarks = {n for n in re.findall(r'<w:bookmarkStart[^>]*w:name="([^"]+)"', x) if not n.startswith("_")}
    if bookmarks != {k for _, k in PAGES}:
        problems.append("bookmarks differ from the page names: %s" % sorted(bookmarks ^ {k for _, k in PAGES}))
    for p in paras:                       # each bookmark sits on its page's Heading 1
        for name in re.findall(r'<w:bookmarkStart[^>]*w:name="([^"_][^"]*)"', p):
            if not re.search(r'w:pStyle w:val="(?:Heading1|1)"', p):
                problems.append("bookmark %s is not on a Heading 1" % name)
    anchors = re.findall(r'<w:hyperlink [^>]*w:anchor="([^"]+)"', x)
    for a in sorted(set(anchors) - bookmarks):
        problems.append("an internal link points to no bookmark: " + a)
    for key in sorted({k for _, k in PAGES} - {"cover", "index"} - set(anchors)):
        problems.append("no link leads to the page: " + key)
    if "index" not in anchors:
        problems.append("no page links back to the index")
    # Arabic in the three places calibre reads
    lang = re.search(r"<w:rPrDefault>.*?<w:lang ([^>]*)/>", styles, re.S)
    val = re.search(r'w:val="([^"]+)"', lang.group(1)).group(1) if lang and 'w:val="' in lang.group(1) else ""
    bidi = re.search(r'w:bidi="([^"]+)"', lang.group(1)).group(1) if lang and 'w:bidi="' in lang.group(1) else ""
    core_lang = re.search(r"<dc:language>([^<]*)</dc:language>", core)
    if not val.startswith("ar"):
        problems.append("the default language (w:lang w:val) is %r, not Arabic: calibre would write lang=\"en\"" % val)
    if not bidi.startswith("ar"):
        problems.append("the right-to-left language (w:lang w:bidi) is %r, not Arabic" % bidi)
    if not (core_lang and core_lang.group(1).startswith("ar")):
        problems.append("the document language property is not Arabic (File > Info > Properties)")
    if "<w:bidi/>" not in x.split("<w:sectPr")[-1]:
        problems.append("the section is not right to left")
    outside = re.sub(r"<w:tbl>.*?</w:tbl>", "", x, flags=re.S)
    for p in re.findall(r"<w:p[ >].*?</w:p>|<w:p(?: [^>]*)?/>", outside, re.S):
        if not text_of(p).strip() and "<w:drawing>" not in p and 'w:type="page"' not in p:
            problems.append("an empty paragraph (a blank line made with Enter)")
            break
    if "headerReference" in x or "footerReference" in x:
        problems.append("a header or a footer")
    if "wp:anchor" in x:
        problems.append("a floating picture (set it to In Line with Text)")
    pictures = x.count("<w:drawing>")
    alts = [a for a in re.findall(r'<wp:docPr [^>]*descr="([^"]*)"', x) if a.strip()]
    if len(alts) != pictures:
        problems.append("%d pictures, but only %d with alternative text" % (pictures, len(alts)))
    whole = "\n".join(text_of(p) for p in paras)
    markers = re.findall(r"\[\[([a-z]+):([a-z0-9_]+)\]\]", whole)
    pages_marked = [n for k, n in markers if k == "page"]
    if pages_marked != [k for _, k in PAGES]:
        problems.append("page markers [[page:...]] missing or out of order: %s" % pages_marked)
    for m in re.finditer(r"\[\[[^\]]*\]\]", whole):
        if not re.fullmatch(r"\[\[[a-z]+:[a-z0-9_]+\]\]", m.group(0)):
            problems.append("a marker with letters the checks cannot see (lowercase, digits and _ only): " + m.group(0))
    missing_links = [n for k, n in markers if k == "link"]
    print("checked %s: %d Heading 1, %d page breaks, %d bookmarks, %d internal links, %d pictures, language %s / %s / %s"
          % (Path(path).name, len(h1), breaks, len(bookmarks), len(anchors), pictures, val, bidi,
             core_lang.group(1) if core_lang else "none"))
    for n in missing_links:
        problems.append("web link not filled in yet: [[link:%s]]" % n)
    for lp in link_problems(P):
        if not lp.startswith("no web link") and lp not in problems:
            problems.append(lp)
    if problems:
        for i, p in enumerate(problems, 1):
            print("%d. %s" % (i, p))
        return 1
    print("OK")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default=".")
    ap.add_argument("cmd", nargs="?", default="build", choices=["build", "check"])
    ap.add_argument("file", nargs="?")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    if a.cmd == "check":
        saved = project / "book" / "word" / "book.docx"
        path = Path(a.file) if a.file else (saved if saved.exists() else project / "book" / "word" / "book.generated.docx")
        sys.exit(check(project, path))
    out = build(project)
    sys.exit(check(project, out))


if __name__ == "__main__":
    main()
