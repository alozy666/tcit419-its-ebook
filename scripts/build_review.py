"""The single approval sheet: all teaching content from project.json in one Arabic Word/PDF for the student to review.

Usage: python -X utf8 build_review.py --project <dir> [--no-pdf]
Writes <project>/docs/review.docx and review.pdf (via docx2pdf.ps1, Word). Prints OK or problems.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docx import Document                     # noqa: E402
from docx.shared import Pt, Cm                # noqa: E402
from docx_rtl import add_runs, rtl_table, set_document_rtl, style_rtl   # noqa: E402

LETTERS = "أبجد"
ORD = {1: "الأول", 2: "الثاني", 3: "الثالث"}


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=".")
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args()
    root = Path(a.project)
    P = json.loads((root / "project.json").read_text(encoding="utf-8"))
    accent = rgb(P["identity"]["palette"].get("accent", "#1F5FAF"))

    doc = Document()
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2)
    set_document_rtl(doc)
    style_rtl(doc.styles["Normal"], "Segoe UI", 12)
    for name, size in (("Title", 22), ("Heading 1", 16), ("Heading 2", 13)):
        style_rtl(doc.styles[name], "Segoe UI", size, bold=True, color=accent)

    def h(text, level=1):
        add_runs(doc.add_paragraph(style="Heading %d" % level if level else "Title"), text)

    def p(text, **fmt):
        return add_runs(doc.add_paragraph(), text, **fmt)

    def bullets(items):
        for it in items:
            add_runs(doc.add_paragraph(style="List Bullet"), it)

    def table(head, rows):
        t = doc.add_table(rows=1, cols=len(head))
        t.style = "Table Grid"
        rtl_table(t)
        for i, x in enumerate(head):
            add_runs(t.rows[0].cells[i].paragraphs[0], x, bold=True)
        for r in rows:
            cells = t.add_row().cells
            for i, x in enumerate(r):
                add_runs(cells[i].paragraphs[0], str(x))
        doc.add_paragraph()

    def questions(qs, with_unit=False):
        for i, q in enumerate(qs, 1):
            head = "%d. %s" % (i, q.get("stem") or q.get("question", ""))
            if with_unit:
                head += "   (%s · %s)" % (q.get("unit", ""), q.get("level", ""))
            p(head, bold=True)
            for k, opt in enumerate(q["options"]):
                mark = "  ✔" if k == q["answer"] else ""
                fb = q.get("feedback", [""] * 4)[k]
                p("   %s) %s%s — %s" % (LETTERS[k], opt, mark, fb))

    L, O = P["lesson"], P["objective"]
    h("ورقة مراجعة المحتوى التعليمي", 0)
    p("%s · %s · %s · الدرس %s: %s" % (L["subject"], L["grade"], L.get("unit", ""), L.get("lesson_number", ""), L["lesson_title"]))
    p("راجع كل صفحة. اكتب رقم الصفحة والتعديل، أو اكتب «اعتمد».", bold=True)

    h("١. الهوية")
    I = P["identity"]
    p("عنوان الكتاب: %s · الفكرة: %s · الشخصية: %s" % (I["book_title"], I.get("theme", ""), I.get("character", {}).get("name", "—")))

    h("٢. الهدف السلوكي")
    p(O["text"], bold=True)
    p("الفعل: %s · المستوى: %s" % (O.get("verb", ""), O.get("level", "")))
    table(["البند", "كيف يتحقق"], [(k, v) for k, v in O.get("smart", {}).items()])

    h("٣. المعارف والمهارات السابقة")
    qmap = {}
    for i, q in enumerate(P["pretest"]["questions"], 1):
        qmap.setdefault(q["unit"], []).append(str(i))
    table(["الرمز", "النوع", "المعرفة أو المهارة", "أسئلتها"],
          [(u["id"], u["kind"], u["text"], " و ".join(qmap.get(u["id"], []))) for u in P["units"]])

    h("٤. الاختبار التشخيصي (20 سؤالاً × 5 درجات)")
    questions(P["pretest"]["questions"], with_unit=True)

    for path in P["paths"]:
        A = path["activity"]
        h("٥. المسار %s: %s (%s، %d–%d)" % (ORD[path["n"]], path["name"], path["level"], path["range"][0], path["range"][1]))
        table(["الوحدة", "ماذا سأتعلم"], [(c["unit"], c["what"]) for c in path["content"]])
        p("النشاط: %s · التقنية: %s · الاستراتيجية: %s" % (A["title"], A.get("tech_label", A["tech"]), A["strategy"]), bold=True)
        h("الخطوات", 2); bullets(A["steps"])
        h("دور المعلم", 2); bullets(A["teacher"])
        h("دور التلميذ", 2); bullets(A["student"])
        if A.get("levels"):
            h("مراحل اللعبة", 2)
            bullets(["%s — %s" % (lv["prompt"], "، ".join(it["label"] for it in lv["items"])) for lv in A["levels"]])
        if A.get("stations"):
            h("محطات الجولة", 2)
            questions([{"stem": "%s: %s" % (s["title"], s["question"]), **s} for s in A["stations"]])
        h("تقييم المسار", 2); questions(path["assessment"]["questions"])
        h("بطاقة TPACK", 2); table(["العنصر", "الوصف"], list(path.get("tpack", {}).items()))

    G = P["goal"]
    h("٦. واجهة الهدف: %s" % G["activity"]["title"])
    p("التقنية: %s · الاستراتيجية: %s" % (G["activity"].get("tech_label", "WebAR"), G["activity"]["strategy"]), bold=True)
    h("الخطوات", 2); bullets(G["activity"]["steps"])
    h("دور المعلم", 2); bullets(G["activity"]["teacher"])
    h("دور التلميذ", 2); bullets(G["activity"]["student"])
    h("تقييم الهدف", 2); questions(G["assessment"]["questions"])
    h("بطاقة TPACK", 2); table(["العنصر", "الوصف"], list(G.get("tpack", {}).items()))
    h("٧. إرشادات التلميذ"); bullets(P.get("guide", []))

    out = root / "docs" / "review.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    print(out)
    if not a.no_pdf:
        ps = Path(__file__).resolve().parent / "docx2pdf.ps1"
        r = subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ps), "-Docx", str(out)])
        if r.returncode != 0 or not out.with_suffix(".pdf").exists():
            sys.exit("PDF failed (is Word installed?)")
        print(out.with_suffix(".pdf"))
    print("OK")


if __name__ == "__main__":
    main()
