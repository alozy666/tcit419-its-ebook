# -*- coding: utf-8 -*-
"""Right-to-left helpers for python-docx, shared by the skill's Word builders (book, lesson plan, documentation).

    python -X utf8 docx_rtl.py        runs the self-test of the Arabic/Latin run splitter

python-docx has no API for Arabic layout, so these functions write the WordprocessingML directly:
  set_document_rtl   Arabic as the document language + right-to-left section
  style_rtl          paragraph style: <w:bidi/> + complex-script font, size and bold
  add_runs           text split into Arabic (right-to-left) runs and Latin (left-to-right) runs
  add_ltr_paragraph  a wholly left-to-right paragraph (English reference entries, code)
  add_hyperlink      external link
  add_bookmark / add_internal_link   link target and link inside the document
  add_field          a Word field (PAGE, SEQ, TOC ...) with a visible fallback result
  rtl_table          right-to-left column order for a table
"""
import re

from docx.enum.table import WD_TABLE_DIRECTION
from docx.enum.text import WD_COLOR_INDEX
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

# children of <w:pPr> that must come AFTER <w:bidi/> (ECMA-376 order)
AFTER_BIDI = ("w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing",
              "w:mirrorIndents", "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment",
              "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr",
              "w:pPrChange")
# children of <w:sectPr> that must come AFTER <w:bidi/>
AFTER_SECT_BIDI = ("w:rtlGutter", "w:docGrid", "w:printerSettings", "w:sectPrChange")

# A Latin stretch starts with a Latin letter, a digit or an opening bracket and ends with a Latin
# letter, a digit or a closing bracket. Spaces and ASCII punctuation BETWEEN Latin words stay inside
# it (so "calibre (Version 9.18) [Computer software]. https://x.y" is one left-to-right run), while
# punctuation and spaces at its edges go to the neighbouring Arabic run.
_IN = r"A-Za-z0-9 \t.,:;!?/_\-()\[\]'\"&@#%+=*<>~|\\"
LATIN = re.compile(r"[A-Za-z0-9\[(][%s]*[A-Za-z0-9\])]|[A-Za-z0-9]" % _IN)
ARABIC = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")


NUMBER = re.compile(r"\d+(?:[.,:/\-]\d+)*%?")      # 9.18, 23:59, 7-2, 50% stay whole; "6, 8, 12" stays three numbers


def split_runs(text):
    """[(chunk, is_rtl)] in logical order.

    Text between backticks is literal left-to-right text and becomes ONE run, unchanged and without the
    backticks: use it for XPath, options, paths, file endings and expressions (`//h:h1`, `--strict`, `.epub`,
    `../Images/a.png`, `6 + 12 = 18`), whose leading symbols would otherwise drift to the Arabic side.
    """
    if "`" in text:
        pieces = []
        for i, part in enumerate(text.split("`")):
            if not part:
                continue
            if i % 2:
                pieces.append((part, False))
            else:
                pieces.extend(_split_plain(part))
        return pieces
    return _split_plain(text)


def _split_plain(text):
    pieces, pos = [], 0
    for m in LATIN.finditer(text):
        start, end = m.start(), m.end()
        if not re.search(r"[A-Za-z]", m.group(0)):
            # digits and punctuation only: do not glue separate numbers into one left-to-right run
            if text[end:end + 1] == "%":            # keep the percent sign with its number
                end += 1
            for n in NUMBER.finditer(text, start, end):
                if n.start() > pos:
                    pieces.append((text[pos:n.start()], True))
                pieces.append((n.group(0), False))
                pos = n.end()
            continue
        # a bracket at the edge stays in the Latin run only when its partner is inside the run too;
        # otherwise it belongs to the Arabic text around it (keeps "(ص146–147)" correctly paired)
        while end - start > 1 and text[end - 1] in ")]":
            closing = text[end - 1]
            opening = "(["[")]".index(closing)]
            if text[start:end].count(closing) > text[start:end].count(opening):
                end -= 1
            else:
                break
        while end - start > 1 and text[start] in "([":
            opening = text[start]
            closing = ")]"["([".index(opening)]
            if text[start:end].count(opening) > text[start:end].count(closing):
                start += 1
            else:
                break
        chunk = text[start:end].rstrip(" \t")
        end = start + len(chunk)
        if not re.search(r"[A-Za-z0-9]", chunk):       # brackets only: leave them with the Arabic text
            continue
        if start > pos:
            pieces.append((text[pos:start], True))
        pieces.append((chunk, False))
        pos = end
    if pos < len(text):
        pieces.append((text[pos:], True))
    return pieces


def _set_cs_size(rPr, size):
    """Complex-script (Arabic) font size: python-docx only writes the Latin <w:sz>."""
    node = rPr.find(qn("w:szCs"))
    if node is None:
        node = OxmlElement("w:szCs")
        sz = rPr.find(qn("w:sz"))
        if sz is not None:
            sz.addnext(node)
        else:
            rPr.append(node)
    node.set(qn("w:val"), str(int(round(size * 2))))


def set_document_rtl(doc, lang="ar-BH"):
    """Arabic in all THREE places calibre reads: the document language property, and both language slots of the
    default run properties (w:val, which calibre copies into lang="...", and w:bidi); plus a right-to-left section.
    Without them calibre writes lang="en" on every page even when Languages is set to Arabic in calibre."""
    if not lang.startswith("ar"):
        lang = "ar-BH"
    rpr = doc.styles.element.find(qn("w:docDefaults")).find(qn("w:rPrDefault")).find(qn("w:rPr"))
    node = rpr.find(qn("w:lang"))
    if node is None:
        node = OxmlElement("w:lang")
        rpr.append(node)
    node.set(qn("w:val"), lang)
    node.set(qn("w:bidi"), lang)
    # calibre takes the book language from this document property first (dc:language, lang on <html>,
    # right-to-left spine); a run whose w:lang differs from it gets a stray lang="..." attribute.
    doc.core_properties.language = lang
    for sect in doc.sections:
        if sect._sectPr.find(qn("w:bidi")) is None:
            sect._sectPr.insert_element_before(OxmlElement("w:bidi"), *AFTER_SECT_BIDI)


def style_rtl(style, font, size, bold=False, color=None):
    pPr = style.element.get_or_add_pPr()
    if pPr.find(qn("w:bidi")) is None:
        pPr.insert_element_before(OxmlElement("w:bidi"), *AFTER_BIDI)
    rPr = style.element.get_or_add_rPr()
    fonts = rPr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rPr.insert(0, fonts)
    for attr in list(fonts.attrib):          # theme fonts would override ours
        if "heme" in attr:
            del fonts.attrib[attr]
    for slot in ("w:ascii", "w:hAnsi", "w:cs"):
        fonts.set(qn(slot), font)
    style.font.size = Pt(size)
    _set_cs_size(rPr, size)
    style.font.bold = bold                   # Latin text
    style.font.cs_bold = bold                # Arabic text takes its weight from w:bCs
    if color is not None:
        style.font.color.rgb = RGBColor(*color)


def _format_run(run, rtl, bold=False, italic=False, color=None, size=None, highlight=None):
    font = run.font
    if rtl:
        font.rtl = True
    if bold:
        font.bold = True
        font.cs_bold = True
    if italic:
        font.italic = True
        font.cs_italic = True
    if color:
        font.color.rgb = RGBColor(*color)
    if size:
        font.size = Pt(size)
        _set_cs_size(run._r.get_or_add_rPr(), size)
    if highlight:
        font.highlight_color = getattr(WD_COLOR_INDEX, str(highlight).upper())   # python-docx puts it in schema order


def add_runs(par, text, **fmt):
    for chunk, rtl in split_runs(text):
        _format_run(par.add_run(chunk), rtl, **fmt)
    return par


def add_ltr_paragraph(doc, text, style=None, **fmt):
    """A paragraph that reads left to right as a whole (an English APA entry, a file path, code)."""
    par = doc.add_paragraph(style=style)
    pPr = par._p.get_or_add_pPr()
    node = OxmlElement("w:bidi")
    node.set(qn("w:val"), "0")
    pPr.insert_element_before(node, *AFTER_BIDI)
    _format_run(par.add_run(text), False, **fmt)
    return par


def _link_run(text):
    run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    under = OxmlElement("w:u")
    under.set(qn("w:val"), "single")
    rPr.append(color)                        # schema order inside w:rPr: color, u, then rtl
    rPr.append(under)
    if ARABIC.search(text):
        rPr.append(OxmlElement("w:rtl"))
    run.append(rPr)
    t = OxmlElement("w:t")
    t.text = text
    run.append(t)
    return run


def add_hyperlink(par, url, text=None):
    r_id = par.part.relate_to(url, RT.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    link.append(_link_run(text or url))
    par._p.append(link)


_BOOKMARK_ID = [0]


def add_bookmark(par, name):
    """Make the paragraph a link target (what Word stores for 'Place in This Document').
    Use ASCII names: calibre turns the bookmark into id="id_<name>"."""
    _BOOKMARK_ID[0] += 1
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(_BOOKMARK_ID[0]))
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(_BOOKMARK_ID[0]))
    p = par._p
    p.insert(1 if p.find(qn("w:pPr")) is not None else 0, start)
    p.append(end)


def add_internal_link(par, anchor, text):
    """Internal hyperlink to a bookmark: the workshop's way of branching without writing code."""
    link = OxmlElement("w:hyperlink")
    link.set(qn("w:anchor"), anchor)
    link.append(_link_run(text))
    par._p.append(link)


def add_field(par, instruction, result="", **fmt):
    """Insert a complex field. `result` is what shows until Word updates the field."""
    def char(kind):
        run = par.add_run()
        node = OxmlElement("w:fldChar")
        node.set(qn("w:fldCharType"), kind)
        run._r.append(node)
    char("begin")
    run = par.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " " + instruction + " "
    run._r.append(instr)
    char("separate")
    for chunk, rtl in split_runs(result):    # the fallback text may be Arabic
        _format_run(par.add_run(chunk), rtl, **fmt)
    char("end")


def rtl_table(table):
    """Columns run right to left (python-docx writes <w:bidiVisual/> at its legal position)."""
    table.table_direction = WD_TABLE_DIRECTION.RTL
    return table


SELF_TEST = [
    # (text, expected runs as "L<...>" / "R<...>")
    ("مِنْ Word إِلَى Calibre ثُمَّ Sigil.", ["R<مِنْ >", "L<Word>", "R< إِلَى >", "L<Calibre>", "R< ثُمَّ >", "L<Sigil>", "R<.>"]),
    ("Goyal, K. (2026). calibre (Version 9.18) [Computer software]. https://calibre-ebook.com",
     ["L<Goyal, K. (2026). calibre (Version 9.18) [Computer software]. https://calibre-ebook.com>"]),
    ("المحاضر، أ. (2025). ورشة الكتاب [فيديو]. YouTube.", ["R<المحاضر، أ. (>", "L<2025>", "R<). ورشة الكتاب [فيديو]. >", "L<YouTube>", "R<.>"]),
    ("الدرس 2-1 (ص40–41) في EPUB 3.", ["R<الدرس >", "L<2-1>", "R< (ص>", "L<40>", "R<–>", "L<41>", "R<) في >", "L<EPUB 3>", "R<.>"]),
    ("الأعداد 6, 8, 12 مرتبة", ["R<الأعداد >", "L<6>", "R<, >", "L<8>", "R<, >", "L<12>", "R< مرتبة>"]),
    ("نسبة 50% من 100", ["R<نسبة >", "L<50%>", "R< من >", "L<100>"]),
    ("السؤال 1: ماذا يحتاج النبات؟", ["R<السؤال >", "L<1>", "R<: ماذا يحتاج النبات؟>"]),
    ("الصق `//h:h1` في الخانة", ["R<الصق >", "L<//h:h1>", "R< في الخانة>"]),
    ("الخيار `--strict` والامتداد `.epub`", ["R<الخيار >", "L<--strict>", "R< والامتداد >", "L<.epub>"]),
    ("[[audio:intro]]", ["L<[[audio:intro]]>"]),
    ("تدريب (مثال) فقط", ["R<تدريب (مثال) فقط>"]),
    ("ملف (book.epub) جاهز", ["R<ملف >", "L<(book.epub)>", "R< جاهز>"]),
]


if __name__ == "__main__":
    bad = 0
    for text, expected in SELF_TEST:
        got = [("R" if rtl else "L") + "<" + chunk + ">" for chunk, rtl in split_runs(text)]
        if got != expected:
            bad += 1
            print("DIFFERENT:", text, "\n   got     ", got, "\n   expected", expected)
    print("docx_rtl self-test: %d of %d strings split as expected" % (len(SELF_TEST) - bad, len(SELF_TEST)))
    raise SystemExit(1 if bad else 0)
