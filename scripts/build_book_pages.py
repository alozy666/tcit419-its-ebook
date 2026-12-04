# -*- coding: utf-8 -*-
"""The book's designed pages (pasted in Sigil over calibre's pages) and a test EPUB to look at them.

    python -X utf8 <skill>/scripts/build_book_pages.py --project <dir>

Writes <project>/book/sigil-inbox/ in Sigil's own folders:
  Text/01-cover.xhtml ... 13-references.xhtml   one file a page, named as the pages are renamed in Sigil. Each page keeps
                                               the bookmark id of the Word manuscript on its h1 (id="id_<name>"), so the
                                               links calibre made from Word still land on it.
  Styles/book.css  Misc/book.js (ASCII only)   the "bright flat" design, coloured from identity.palette, with the two
                                               families of identity.fonts (heading, body) and identity.emoji
  Images/  (QR codes, textbook pages)  Audio/ (<project>/audio/<id>.mp3 when it exists)  Fonts/ (optional, see below)
and packs <project>/book/out/test-book.epub (EPUB 3, Arabic, right to left) and runs inspect_epub.py on it.
The test book is only for looking (page_engine_test.py) and for EPUBCheck: the book you hand in is the one saved
from Sigil after the Word > calibre > Sigil steps.

Fonts: if <project>/tools/fonts holds the families named in identity.fonts as .ttf files (for example
IBMPlexSansArabic-Bold.ttf, Tajawal-Regular.ttf, Tajawal-Bold.ttf) and fontTools is installed, each is cut down to the
letters the book uses and embedded; otherwise the pages fall back to the reader's fonts ('Segoe UI', Tahoma).
Every page works with JavaScript off: plain links, <details> for feedback, all three path tiles always visible.
"""
import argparse
import hashlib
import html
import io
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.dom import minidom

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
import build_book_docx as D  # noqa: E402

TEMPLATES = SKILL / "templates" / "book"
TECH_EMOJI = {"game": "🎮", "tour360": "🧭", "webar": "📱"}
NO_SOUND = "هذا القارئ لا يشغّل الصوت."
FALLBACK = '"Segoe UI", Tahoma, "Arial", sans-serif'


# ---------------------------------------------------------------- colours
def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexc(c):
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(v)))) for v in c)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return hexc([a[i] + (b[i] - a[i]) * t for i in range(3)])


def luminance(h):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb(h)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def readable(color, on, target=4.5, toward="#000000"):
    """the colour itself, or the nearest shade of it toward black (or white) that reads on `on`"""
    t, c = 0.0, color
    while contrast(c, on) < target and t < 1:
        t += 0.05
        c = mix(color, toward, t)
    return c


def tokens(P):
    p = dict({"bg": "#F3F7FB", "surface": "#FFFFFF", "ink": "#1B2430", "text_on_bg": "#1B2430", "accent": "#1F8A5B",
              "accent_ink": "#FFFFFF", "accent2": "#FF7A59", "ok": "#1F8A5B", "bad": "#D64545"}, **P["identity"].get("palette", {}))
    p.setdefault("accent2", p["accent"])
    a2ink = p["ink"] if contrast(p["ink"], p["accent2"]) >= contrast("#FFFFFF", p["accent2"]) else "#FFFFFF"
    return {
        "bg": p["bg"], "surface": p["surface"], "ink": p["ink"], "text": p["text_on_bg"],
        "accent": p["accent"], "accent_ink": p["accent_ink"], "accent2": p["accent2"], "accent2_ink": a2ink,
        "accent_soft": mix(p["surface"], p["accent"], 0.13), "accent2_soft": mix(p["surface"], p["accent2"], 0.14),
        "accent_text": readable(p["accent"], p["surface"]), "accent2_text": readable(p["accent2"], mix(p["surface"], p["accent2"], 0.14)),
        "muted": readable(mix(p["ink"], p["surface"], 0.38), p["surface"]),
        "ok": p["ok"], "bad": p["bad"], "ok_soft": mix(p["surface"], p["ok"], 0.15), "bad_soft": mix(p["surface"], p["bad"], 0.12),
        "line": mix(p["surface"], p["ink"], 0.13), "link": readable(mix(p["accent"], "#1A56B0", 0.5), p["surface"]),
    }


# ---------------------------------------------------------------- text helpers
def esc(s):
    return html.escape(str(s), quote=False)


def att(s):
    return html.escape(str(s), quote=True)


def nums(s):
    """a lesson number such as 2-1 keeps its first number on the right, as the textbook prints it"""
    return re.sub(r"(?<![\d.])(\d+)-(\d+)(?![\d.])", r"\1&#8207;-&#8207;\2", s)


def t(s):
    return nums(esc(s))


def plain_text(xhtml):
    return html.unescape(re.sub(r"<[^>]+>", " ", xhtml))


# ---------------------------------------------------------------- the pages
class Pages:
    def __init__(self, P, project):
        self.P, self.project = P, Path(project)
        self.T = D.titles(P)
        self.urls = D.urls(P)
        self.files = {}          # path inside OEBPS -> bytes (pictures, sound)
        self.char = P["identity"]["character"]
        self.emoji = P["identity"].get("emoji", "⭐")
        self.ranges, self.low, self.high = D.path_ranges(P)
        self.paths = sorted(P["paths"], key=lambda p: p["n"])
        self.sec = 0

    def icon_of(self, key):
        if key == "pretest":
            return "📝"
        if key == "goal":
            return "🎯"
        for p in self.paths:
            if key == "path%d" % p["n"]:
                return TECH_EMOJI.get(p["activity"].get("tech"), self.emoji)
        return None

    # ---- pieces
    def tabs(self, here):
        items = [("index", "الفهرس"), ("pretest", "الاختبار")] + [("path%d" % p["n"], "المسار %d" % p["n"]) for p in self.paths] + [("goal", "الهدف")]
        out = []
        for key, label in items:
            if key == here:
                out.append('<span class="tab on">%s</span>' % label)
            else:
                out.append('<a class="tab" href="%s">%s</a>' % (D.FILE[key], label))
        return '    <div class="tabs">%s</div>' % "".join(out)

    def h1(self, key):
        return '<h1 id="id_%s" title="%s">%s</h1>' % (key, att(self.T[key]), t(self.T[key]))

    def head(self, key, icon, eyebrow="", lead="", alt=False):
        return ('    <div class="head%s"><span class="icon" aria-hidden="true">%s</span><div class="txt">%s%s%s</div></div>'
                % (" alt" if alt else "", icon, '<p class="eyebrow">%s</p>' % t(eyebrow) if eyebrow else "", self.h1(key),
                   '<p class="lead">%s</p>' % t(lead) if lead else ""))

    def h2(self, text, tag=""):
        self.sec += 1
        return '    <h2><span class="sec">%d</span><span>%s%s</span></h2>' % (self.sec, t(text), ' <span class="tag">%s</span>' % esc(tag) if tag else "")

    def say(self, key):
        line = D.voice_line(self.P, key)
        if not line:
            return ""
        mp3 = self.project / "audio" / ("%s.mp3" % key)
        audio, cls, play = "", "", ""
        if mp3.exists():
            self.files["Audio/%s.mp3" % key] = mp3.read_bytes()
            cls, play = " has-voice", '<span class="play" aria-hidden="true">▶</span>'
            audio = ('\n        <audio class="voice" controls="controls" preload="none"><source src="../Audio/%s.mp3" type="audio/mpeg"/>%s</audio>'
                     % (key, NO_SOUND))
        return ('    <div class="say%s"><span class="icon" aria-hidden="true">%s</span>\n'
                '      <div class="txt"><p class="who">%s%s</p><p class="line">%s</p>%s</div></div>'
                % (cls, self.emoji, esc(self.char["name"]), play, t(line), audio))

    def video(self, key):
        """project.json "videos": {"goal": {"file": "media/video/goal.mp4", "caption": "..."}} -> an inline H.264 video
        (CSS sizing only: EPUBCheck refuses width="100%"; calibre's viewer plays MP4/H.264)."""
        v = (self.P.get("videos") or {}).get(key)
        if not v:
            return ""
        path = Path(v["file"]) if Path(v["file"]).is_absolute() else self.project / v["file"]
        if not path.exists():
            return '    <p class="soon">[[video:%s]]</p>' % key
        name = "%s.mp4" % key
        self.files["Video/" + name] = path.read_bytes()
        cap = '<p class="note">%s</p>' % t(v["caption"]) if v.get("caption") else ""
        return ('    <div class="card"><video controls="controls" preload="metadata" style="width:100%%;max-width:100%%;height:auto;display:block;margin:0 auto">'
                '<source src="../Video/%s" type="video/mp4"/>%s</video>%s</div>' % (name, "العارض لا يشغّل الفيديو.", cap))

    def launch(self, label, key, alt):
        url = self.urls.get(key, "")
        if not url:
            return '    <p class="soon">%s: [[link:%s]]</p>' % (esc(label), key)
        name = "qr_%s.png" % key
        self.files["Images/" + name] = D.qr_png(url, scale=8)
        return ('    <div class="launch"><a class="btn" href="%s">%s</a>\n'
                '      <div class="qr"><img src="../Images/%s" alt="%s"/><p>%s</p></div></div>'
                % (att(url), esc(label), name, att(alt), "امسح الرمز بكاميرا الجوال"))

    def steps(self, items, start=1):
        rows = "".join('\n      <li><span class="num">%d</span><span>%s</span></li>' % (start + i, t(s)) for i, s in enumerate(items))
        return '    <ol class="steps">%s\n    </ol>' % rows

    def pairs(self, rows):
        body = "\n".join("      <tr><th>%s</th><td>%s</td></tr>" % (t(k), t(v)) for k, v in rows if v)
        return '    <table class="grid rows">\n%s\n    </table>' % body

    def facts(self, items):
        return '    <div class="facts">%s</div>' % "".join("<span>%s</span>" % t(i) for i in items if i)

    def tpack(self, card):
        rows = [(label, card.get(k, "")) for k, label in D.TPACK_LABELS]
        return self.h2("بطاقة TPACK", "للمعلّم") + "\n" + self.pairs(rows)

    def roles(self, act):
        out = []
        for i, (label, key) in enumerate((("دور المعلّم", "teacher"), ("دور التلميذ", "student"))):
            if act.get(key):
                out.append('      <div class="role%s"><p class="lbl">%s</p><ul>%s</ul></div>'
                           % (" alt" if i else "", label, "".join("<li>%s</li>" % t(x) for x in act[key])))
        return self.h2("الأدوار") + '\n    <div class="roles">\n%s\n    </div>' % "\n".join(out)

    def tile(self, key, title, small="", cls=""):
        icon = self.icon_of(key) or self.emoji
        return ('<a class="tile%s" href="%s"><span class="icon" aria-hidden="true">%s</span><span class="txt"><b>%s</b>%s</span></a>'
                % (cls, D.FILE[key], icon, t(title), "<small>%s</small>" % t(small) if small else ""))

    def path_tiles(self, here):
        tiles = []
        for p in self.paths:
            key = "path%d" % p["n"]
            if key != here:
                tiles.append(self.tile(key, "المسار %s" % D.ORDINAL[p["n"]], p["name"], " alt"))
        if here != "goal":
            tiles.append(self.tile("goal", "واجهة الهدف", self.P["goal"]["activity"].get("title", ""), " go wide"))
        return '    <div class="tiles">%s</div>' % "".join(tiles)

    @staticmethod
    def screen(inner, cls=""):
        return '  <div class="screen%s">\n%s\n  </div>' % (cls, inner)

    def page(self, key, screens, script=True):
        js = '<script type="text/javascript" src="../Misc/book.js"></script>\n' if script else ""
        src = ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
               '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="ar" xml:lang="ar" dir="rtl">\n'
               '<head>\n  <title>%s</title>\n  <link href="../Styles/book.css" rel="stylesheet" type="text/css"/>\n</head>\n'
               '<body>\n<div class="page">\n%s\n</div>\n%s</body>\n</html>\n'
               % (esc(self.T[key]), "\n\n".join(s for s in screens if s), js))
        self.sec = 0
        return not_in_toc(src)

    # ---- the thirteen pages
    def cover(self):
        s, L = self.P["student"], self.P["lesson"]
        rows = [("إعداد الطالب", s["name"]), ("الرقم الجامعي", s["id"]), ("الشعبة", s["section"]),
                ("المقرر", "%s %s" % (s["course_code"], s["course_name"])), ("إشراف", s["instructor"]),
                ("المؤسسة", "%s، %s" % (s["college"], s["university"])), ("الفصل الدراسي", "%s %s" % (s["semester"], s["year"]))]
        card = "".join('<p><b>%s:</b> %s</p>' % (esc(k), t(v)) for k, v in rows if v)
        inner = "\n".join([
            '    <div class="stripes"><span>&#160;</span><span class="b">&#160;</span><span class="c">&#160;</span></div>',
            '    <span class="icon" aria-hidden="true">%s</span>' % self.emoji,
            '    <p class="eyebrow">%s · %s</p>' % (t(L["subject"]), t(L["grade"])),
            '    ' + self.h1("cover"),
            '    <p class="lead">%s</p>' % t("الدرس %s: %s" % (L["lesson_number"], L["lesson_title"])),
            self.say("hello"),
            '    <div class="card info">%s</div>' % card,
        ])
        return self.page("cover", [self.screen(inner, " cover")])

    def assignment(self):
        a = dict(D.DEFAULT_ASSIGNMENT, **self.P.get("assignment", {}))
        s = self.P["student"]
        inner = "\n".join([
            self.tabs("assignment"), self.head("assignment", "📋", "%s · %s" % (s["course_code"], s["course_name"])),
            '    <div class="card"><p class="lbl">عنوان التكليف</p><p class="big">%s</p>' % t(a["title"]),
            '      <p class="lbl">شرح مبسط</p><p>%s</p></div>' % t(a["text"]),
            '    <div class="card alt"><p class="lbl">موعد التسليم</p><p><span dir="ltr">%s</span></p></div>' % esc(s["due"]),
        ])
        return self.page("assignment", [self.screen(inner)], script=False)

    def lesson(self):
        L = self.P["lesson"]
        rows = [("المادة", L["subject"]), ("الصف", L["grade"]), ("الوحدة", L["unit"]),
                ("الدرس", "%s: %s" % (L["lesson_number"], L["lesson_title"])), ("الكتاب المدرسي", L["textbook"]), ("الصفحات", L["pages"])]
        screens = [self.screen("\n".join([self.tabs("lesson"), self.head("lesson", "📚", L["subject"], L["lesson_title"]),
                                          self.say("lesson"), self.pairs(rows)]))]
        for i, img in enumerate(L.get("textbook_images", [])):
            path = Path(img) if Path(img).is_absolute() else self.project / img
            if not path.exists():
                continue
            name = "textbook_%d.jpg" % (i + 1)
            self.files["Images/" + name] = jpeg(path)
            alt = "صفحة من الكتاب المدرسي: درس %s (%d)" % (L["lesson_title"], i + 1)
            screens.append(self.screen('    <p class="shot"><img src="../Images/%s" alt="%s"/></p>\n    <p class="source">%s، %s</p>'
                                       % (name, att(alt), t(L["textbook"]), t(L["pages"]))))
        return self.page("lesson", screens)

    def objective(self):
        o = self.P["objective"]
        smart = o.get("smart", {})
        names = [("S", "محدد"), ("M", "قابل للقياس"), ("A", "قابل للتحقيق"), ("R", "مرتبط بالدرس"), ("T", "محدد بزمن")]
        s1 = "\n".join([self.tabs("objective"), self.head("objective", self.emoji, self.P["lesson"]["lesson_title"]),
                        self.say("objective"), '    <div class="goal"><p>%s</p></div>' % t(o["text"])])
        s2 = "\n".join([self.h2("مستوى الهدف"), self.facts(["المستوى: " + o.get("level", ""), "الفعل: " + o.get("verb", "")]),
                        self.h2("هدف ذكي (SMART)"), self.pairs([("%s (%s)" % (ar, k), smart.get(k, "")) for k, ar in names])])
        screens = [self.screen(s1), self.screen(s2)]
        qs = self.P.get("goal", {}).get("assessment", {}).get("questions", [])
        if qs:
            q = qs[0]
            fb = q.get("feedback", [""] * len(q["options"]))
            opts = []
            for i, option in enumerate(q["options"]):
                right = i == q["answer"]
                opts.append('    <details class="opt %s" name="objq"><summary>%s</summary><p class="fb">%s%s</p></details>'
                            % ("right" if right else "retry", t(option), "✅ " if right else "🔁 ", t(fb[i] if i < len(fb) else "")))
            screens.append(self.screen("\n".join([self.h2("سؤال سريع"), '    <p class="question">%s</p>' % t(q["stem"]),
                                                  '    <div class="quiz">'] + opts + ['    </div>',
                                                  '    <p class="note">اضغط إجابة لترى التعليق عليها.</p>'])))
        return self.page("objective", screens)

    def index(self):
        tiles, n = [], 0
        for name, key in D.PAGES:
            if key in ("cover", "index"):
                continue
            n += 1
            icon = self.icon_of(key)
            cls = " wide" if key in ("pretest", "goal") else ""
            cls += " alt" if key.startswith("path") else ""
            tiles.append('      <a class="tile%s" href="%s"><span class="icon" aria-hidden="true">%s</span><span class="txt"><b>%s</b></span></a>'
                         % (cls, D.FILE[key], icon or n, t(self.T[key])))
        inner = "\n".join([self.tabs("index"), self.head("index", "🗂️", self.P["identity"]["book_title"]),
                           '    <div class="tiles">\n%s\n    </div>' % "\n".join(tiles)])
        return self.page("index", [self.screen(inner)], script=False)

    def guide(self):
        g = self.P.get("guide", [])
        screens = [self.screen("\n".join([self.tabs("guide"), self.head("guide", "🧑‍🎓", "قبل أن تبدأ"), self.say("guide"), self.steps(g[:5])]))]
        if len(g) > 5:
            screens.append(self.screen(self.steps(g[5:], start=6)))
        return self.page("guide", screens)

    def pretest(self):
        pt = self.P["pretest"]
        lead = "%d سؤالاً · %d درجات لكل سؤال · المجموع 100" % (len(pt["questions"]), pt.get("points_each", 5))
        s1 = "\n".join([self.tabs("pretest"), self.head("pretest", "📝", "التقييم الأولي", lead), self.say("pretest"),
                        self.launch("ابدأ الاختبار", "pretest", "رمز QR يفتح الاختبار التشخيصي")])
        rows = ["      <tr><th>#</th><th>المعرفة أو المهارة السابقة</th><th>الأسئلة</th><th>الدرجة</th></tr>"]
        for n, kind, text, qs, marks in D.unit_rows(self.P):
            rows.append('      <tr><td class="c">%d</td><td>%s <span class="tag">%s</span></td><td class="c">%s</td><td class="c">%d</td></tr>'
                        % (n, t(text), esc(kind), " و ".join(str(q) for q in qs), marks))
        s2 = "\n".join([self.h2("ماذا يقيس الاختبار؟"), '    <table class="grid small">\n%s\n    </table>' % "\n".join(rows)])
        tiles = []
        for p in self.paths:
            key = "path%d" % p["n"]
            tiles.append(self.tile(key, self.T[key], "درجتك " + self.ranges[p["n"]], " wide" + (" alt" if p["n"] == 2 else "")).replace(
                '<a class="tile', '<a data-path="%s" class="tile' % key, 1))
        s3 = "\n".join([
            self.h2("درجتي ومساري"),
            '    <p class="note">بعد الاختبار اضغط المسار الذي يناسب درجتك.</p>',
            '    <div class="scorebox" hidden="hidden"><button type="button" data-step="-5">−</button>'
            '<input type="text" inputmode="numeric" maxlength="3" dir="ltr" aria-label="درجتي"/><button type="button" data-step="5">+</button></div>',
            '    <p class="scorehint" hidden="hidden">اكتب درجتك فيضيء مسارك.</p>',
            '    <div class="tiles routes" data-low="%d" data-high="%d">%s</div>' % (self.low, self.high, "".join(tiles)),
        ])
        screens = [self.screen(s1), self.screen(s2), self.screen(s3)]
        if self.P.get("pretest_tpack"):
            screens.append(self.screen(self.tpack(self.P["pretest_tpack"])))
        return self.page("pretest", screens)

    def path(self, p):
        n, key, act = p["n"], "path%d" % p["n"], p["activity"]
        head = {1: "ماذا سأتعلّم؟", 2: "على ماذا سأتدرّب؟", 3: "ماذا سأكتشف؟"}.get(n, "ماذا سأتعلّم؟")
        s1 = "\n".join([self.tabs(key), self.head(key, self.icon_of(key), "المسار %s · %s" % (D.ORDINAL[n], p["level"]),
                                                  "لمن درجته %s" % self.ranges[n], alt=True), self.say(key)])
        rows = ["      <tr><th>#</th><th>%s</th></tr>" % esc(head)]
        for i, c in enumerate(p["content"]):
            rows.append('      <tr><td class="c">%d</td><td>%s<span class="sub">%s</span></td></tr>' % (i + 1, t(c["what"]), t(D.unit_label(self.P, c["unit"]))))
        s1 += "\n" + "\n".join([self.h2(head), '    <table class="grid">\n%s\n    </table>' % "\n".join(rows)])
        s3 = "\n".join([self.h2("النشاط: " + act["title"]), self.facts([act.get("tech_label", ""), act.get("strategy", "")]),
                        self.steps(act.get("steps", [])), self.launch("ابدأ النشاط", key + "_activity", "رمز QR يفتح نشاط %s" % act["title"])])
        vid = self.video(key)
        if vid:
            s3 += "\n" + vid
        s4 = self.roles(act)
        s5 = "\n".join([self.h2(p.get("assessment", {}).get("title", "تقييم المسار")),
                        self.launch("ابدأ التقييم", key + "_assessment", "رمز QR يفتح تقييم المسار %s" % D.ORDINAL[n]),
                        '    <p class="note">إذا أتقنت التقييم فانتقل إلى <a href="%s">واجهة الهدف</a>.</p>' % D.FILE["goal"],
                        self.path_tiles(key)])
        screens = [self.screen(s1), self.screen(s3), self.screen(s4), self.screen(s5)]
        if p.get("tpack"):
            screens.append(self.screen(self.tpack(p["tpack"])))
        return self.page(key, screens)

    def goal(self):
        g = self.P["goal"]
        ga = g["activity"]
        s1 = "\n".join([self.tabs("goal"), self.head("goal", "🎯", "واجهة الهدف", ga.get("tech_label", "")), self.say("goal"),
                        self.h2("هدفنا"), '    <div class="goal"><p>%s</p></div>' % t(self.P["objective"]["text"])])
        steps = ga.get("steps", [])
        launch = self.launch("ابدأ النشاط بالواقع المعزز", "goal_activity", "رمز QR يفتح نشاط الهدف بالواقع المعزز")
        s3 = "\n".join([self.h2("النشاط: " + ga["title"]), self.facts([ga.get("tech_label", ""), ga.get("strategy", "")]),
                        self.steps(steps[:5])] + ([launch] if len(steps) <= 5 else []))
        s3b = "\n".join([self.steps(steps[5:], start=6), launch]) if len(steps) > 5 else ""
        vid = self.video("goal")
        s4 = (vid + "\n" if vid else "") + self.roles(ga)
        s5 = "\n".join([self.h2(g.get("assessment", {}).get("title", "تقييم الهدف")),
                        self.launch("ابدأ التقييم", "goal_assessment", "رمز QR يفتح تقييم الهدف"),
                        '    <p class="note">لم تتقن بعد؟ ارجع إلى مسارك وتدرّب ثم حاول من جديد.</p>', self.path_tiles("goal")])
        screens = [self.screen(s1), self.screen(s3)] + ([self.screen(s3b)] if s3b else []) + [self.screen(s4), self.screen(s5)]
        if g.get("tpack"):
            screens.append(self.screen(self.tpack(g["tpack"])))
        return self.page("goal", screens)

    def plan(self):
        parts = [self.tabs("plan"), self.head("plan", "🗓️", self.P["lesson"]["lesson_title"]), self.pairs(D.plan_lines(self.P))]
        if self.urls.get("plan"):
            parts.append(self.launch("خطة الدرس كاملة", "plan", "رمز QR يفتح خطة الدرس"))
        return self.page("plan", [self.screen("\n".join(parts), " long")], script=False)

    def references(self):
        refs = []
        for r in self.P.get("references", []):
            m = re.match(r"(.*?)\s*(https://\S+)$", r["apa"])
            text = esc(m.group(1) if m else r["apa"])
            link = ' <a class="web" href="%s">%s</a>' % (att(m.group(2)), esc(m.group(2))) if m else ""
            refs.append('      <p class="ref" dir="ltr">%s%s</p>' % (text, link))
            if r.get("used_for"):
                refs.append('      <p class="use">استُعمل في: %s</p>' % t(r["used_for"]))
        parts = [self.tabs("references"), self.head("references", "🔖", "APA 7"), '    <div class="refs">\n%s\n    </div>' % "\n".join(refs)]
        if self.P.get("ai_disclosure"):
            parts.append(self.h2("استعمال الذكاء الاصطناعي") + '\n    <div class="card alt"><p>%s</p></div>' % esc(D.AI_LINE))
        return self.page("references", [self.screen("\n".join(parts), " long")], script=False)

    def all(self):
        out = {"01-cover": self.cover(), "02-assignment": self.assignment(), "03-lesson": self.lesson(), "04-objective": self.objective(),
               "05-index": self.index(), "06-guide": self.guide(), "07-pretest": self.pretest()}
        for p, name in zip(self.paths, ("08-path1", "09-path2", "10-path3")):
            out[name] = self.path(p)
        out["11-goal"] = self.goal()
        out["12-plan"] = self.plan()
        out["13-references"] = self.references()
        assert list(out) == [n for n, _ in D.PAGES]
        return out


def not_in_toc(src):
    """Sigil builds its table of contents from the headings: only each page's h1 goes in (under its title attribute);
    every smaller heading carries the class Sigil leaves out."""
    def fix(m):
        tag, attrs = m.group(1), m.group(2)
        if 'class="' in attrs:
            return "<%s%s>" % (tag, attrs.replace('class="', 'class="sigil_not_in_toc ', 1))
        return '<%s class="sigil_not_in_toc"%s>' % (tag, attrs)
    return re.sub(r"<(h[2-6])((?:\s[^>]*)?)>", fix, src)


def jpeg(path, width=1200, quality=80):
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if im.width > width:
        im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=quality, optimize=True)
    return b.getvalue()


# ---------------------------------------------------------------- fonts
WEIGHTS = {"thin": 100, "extralight": 200, "light": 300, "regular": 400, "medium": 500, "semibold": 600, "bold": 700,
           "extrabold": 800, "black": 900}


def find_family(project, family, wanted):
    """{weight: file} for the weights in `wanted` (nearest available) of one family in <project>/tools/fonts"""
    root = Path(project) / "tools" / "fonts"
    if not root.exists() or not family:
        return {}
    compact = family.replace(" ", "")
    have = {}
    for f in root.rglob("*.ttf"):
        stem = f.stem
        if not stem.lower().startswith(compact.lower() + "-"):
            continue
        w = WEIGHTS.get(stem.split("-", 1)[1].lower().replace(" ", ""))
        if w:
            have.setdefault(w, f)
    out = {}
    for w in wanted:
        if not have:
            break
        best = min(have, key=lambda x: (abs(x - w), -x))
        out[best] = have[best]          # the file's own weight, so the reader never fakes bold from a regular face
    return out


def subset_font(src, text):
    try:
        from fontTools import subset
    except ImportError:
        return None
    import logging
    logging.getLogger("fontTools").setLevel(logging.ERROR)     # tables it does not subset are simply dropped
    extra = [0xA0, 0xAB, 0xBB, 0x60C, 0x61B, 0x61F, 0x640, 0x670] + list(range(0x621, 0x653)) + list(range(0x660, 0x66E)) + \
        list(range(0x200C, 0x2010)) + list(range(0x20, 0x7F))
    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.hinting = False
    opts.name_IDs = ["*"]
    opts.notdef_outline = True
    font = subset.load_font(str(src), opts)
    sub = subset.Subsetter(opts)
    sub.populate(text=text, unicodes=extra)
    sub.subset(font)
    b = io.BytesIO()
    subset.save_font(font, b, opts)
    return b.getvalue()


# ---------------------------------------------------------------- write, check, pack
def write_inbox(P, project):
    project = Path(project)
    inbox = project / "book" / "sigil-inbox"
    pages = Pages(P, project)
    text = pages.all()
    files = {"Text/%s.xhtml" % n: s.encode("utf-8") for n, s in text.items()}
    files.update(pages.files)
    notes = []
    fonts = dict({"heading": "IBM Plex Sans Arabic", "body": "Tajawal"}, **P["identity"].get("fonts", {}))
    every = " ".join(plain_text(s) for s in text.values())
    rules, embedded, no_tools = [], {}, False
    for role, alias, wanted in (("heading", "Book Heading", [700]), ("body", "Book Body", [400, 700])):
        found = find_family(project, fonts[role], wanted)
        if not found:
            notes.append("fonts: %s not found in tools/fonts (e.g. %s-Regular.ttf), so the reader's fonts are used for the %s"
                         % (fonts[role], fonts[role].replace(" ", ""), role))
            continue
        for weight, src in sorted(found.items()):
            data = subset_font(src, every)
            if data is None:
                no_tools = True
                break
            name = "%s_%d.ttf" % (role, weight)
            files["Fonts/" + name] = data
            rules.append('@font-face { font-family: "%s"; font-weight: %d; font-style: normal; src: url("../Fonts/%s") format("truetype"); }'
                         % (alias, weight, name))
            embedded[role] = alias
        if no_tools:
            break
    if no_tools:
        notes.append("fonts: fontTools is not installed (pip install fonttools), so the reader's fonts are used")
        files = {k: v for k, v in files.items() if not k.startswith("Fonts/")}
        rules, embedded = [], {}

    def stack(role):
        return ('"%s", ' % embedded[role] if role in embedded else "") + '"%s", %s' % (fonts[role], FALLBACK)
    css = (TEMPLATES / "book.css").read_text(encoding="utf-8")
    css = css.replace("/*@@FONTS@@*/", "\n".join(rules)).replace("@@HEAD@@", stack("heading")).replace("@@BODY@@", stack("body"))
    for k, v in tokens(P).items():
        css = css.replace("@@%s@@" % k, v)
    left = re.findall(r"@@\w+@@", css)
    if left:
        raise SystemExit("book.css template has unknown tokens: %s" % sorted(set(left)))
    files["Styles/book.css"] = css.encode("utf-8")
    files["Misc/book.js"] = (TEMPLATES / "book.js").read_bytes()
    if inbox.exists():
        shutil.rmtree(inbox)
    for rel, data in files.items():
        dst = inbox / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    return files, notes, inbox


def check(files):
    problems = []
    names = set(files)
    used = set()
    ids = {}
    for rel in sorted(n for n in files if n.startswith("Text/")):
        ids[rel] = set(re.findall(r'\sid="([^"]+)"', files[rel].decode("utf-8")))
    for rel in sorted(n for n in files if n.startswith("Text/")):
        src = files[rel].decode("utf-8")
        try:
            minidom.parseString(files[rel])
        except Exception as e:      # noqa: BLE001
            problems.append("%s is not well-formed: %s" % (rel, e))
        if "&nbsp;" in src:
            problems.append("%s: &nbsp; (EPUB 3 takes &#160;)" % rel)
        if 'dir="rtl"' not in src.split("<head>")[0]:
            problems.append("%s: no dir=\"rtl\" on <html>" % rel)
        if re.search(r"<(?:img|video|iframe)[^>]*\swidth=\"\d+%\"", src):
            problems.append("%s: a width=\"..%%\" attribute (EPUBCheck RSC-005: size it in CSS)" % rel)
        if "<iframe" in src:
            problems.append("%s: an iframe (EPUBCheck and the viewer refuse them: use a link)" % rel)
        key = [k for n, k in D.PAGES if "Text/%s.xhtml" % n == rel][0]
        first_h1 = re.search(r"<h1[^>]*>", src)
        if not first_h1 or 'id="id_%s"' % key not in first_h1.group(0):
            problems.append("%s: its h1 does not carry id=\"id_%s\" (the links calibre made from Word would break)" % (rel, key))
        levels = [int(x) for x in re.findall(r"<h([1-6])\b", src)]
        if levels.count(1) != 1 or any(b > a + 1 for a, b in zip(levels, levels[1:])):
            problems.append("%s: headings do not step down one level at a time from a single h1: %s" % (rel, levels[:12]))
        for ref in re.findall(r'(?:src|href|poster)="([^"]+)"', src):
            if ref.startswith("https://"):
                continue
            if ref.startswith("http:"):
                problems.append("%s: a link that is not https: %s" % (rel, ref))
                continue
            target, _, frag = ref.partition("#")
            path = ("Text/" + target) if "/" not in target else target.replace("../", "")
            if not target:
                path = rel
            used.add(path)
            if path not in names:
                problems.append("%s points to a missing file: %s" % (rel, ref))
            elif frag and frag not in ids.get(path, set()):
                problems.append("%s points to a missing id: %s" % (rel, ref))
        if re.search(r"\b[UQ]\d+\b", plain_text(src)):
            problems.append("%s: an internal code such as U3 is visible" % rel)
    js = files["Misc/book.js"]
    if not js.isascii():
        problems.append("Misc/book.js must be ASCII only (the viewer reads scripts with another encoding)")
    css = re.sub(r"/\*.*?\*/", "", files["Styles/book.css"].decode("utf-8"), flags=re.S)
    if re.search(r"(?<![-a-z])direction\s*:|unicode-bidi", css):
        problems.append("direction or unicode-bidi in book.css (EPUBCheck CSS-001)")
    for mt in re.finditer(r"([^{}]*)\{[^}]*vertical-align:\s*(?:top|bottom|sub|super)[^}]*\}", css):
        if not re.search(r"\b(?:th|td)\b", mt.group(1)):
            problems.append("vertical-align top/bottom/sub/super outside a table cell (the viewer opens such links as footnotes): " + mt.group(1).strip())
    if not re.search(r"(?<![.\w-])table\s*\{[^}]*font-size:\s*1em[^}]*line-height:\s*inherit", css):
        problems.append("no `table { font-size: 1em; line-height: inherit }` rule (the viewer's quirks mode)")
    for mt in re.finditer(r"([^{}]*)\{([^}]*overflow:\s*hidden[^}]*)\}", css):
        problems.append("overflow: hidden in book.css (a tall box is then never split between columns): " + mt.group(1).strip())
    for ref in re.findall(r'url\("\.\./([^"]+)"\)', css):
        used.add(ref)
        if ref not in names:
            problems.append("book.css points to a missing file: " + ref)
    idle = sorted(n for n in names if n.split("/")[0] in ("Images", "Audio", "Fonts") and n not in used)
    if idle:
        problems.append("files no page uses: " + ", ".join(idle))
    return problems


TYPES = {"xhtml": "application/xhtml+xml", "css": "text/css", "js": "application/javascript", "jpg": "image/jpeg",
         "jpeg": "image/jpeg", "png": "image/png", "mp3": "audio/mpeg", "mp4": "video/mp4", "ttf": "font/ttf"}


def epub(P, files, out):
    T = D.titles(P)
    title = P["identity"]["book_title"]
    h = hashlib.md5(("tcit419-test-book|" + title).encode("utf-8")).hexdigest()
    uid = "urn:uuid:%s-%s-%s-%s-%s" % (h[:8], h[8:12], h[12:16], h[16:20], h[20:32])
    items = []
    for rel in sorted(files):
        props = []
        if rel.startswith("Text/"):
            src = files[rel].decode("utf-8")
            if "<script" in src or re.search(r"\son[a-z]+=", src) or "<form" in src:
                props.append("scripted")
            if "<svg" in src:
                props.append("svg")
        items.append('    <item id="%s" href="%s" media-type="%s"%s/>'
                     % (re.sub(r"[^A-Za-z0-9_.-]", "_", "f_" + rel.replace("/", "_")), rel, TYPES[rel.rsplit(".", 1)[1]],
                        ' properties="%s"' % " ".join(props) if props else ""))
    items.append('    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>')
    refs = "\n".join('    <itemref idref="f_Text_%s.xhtml"/>' % n for n, _ in D.PAGES)
    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    opf = ('<?xml version="1.0" encoding="utf-8"?>\n'
           '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="ar" dir="rtl">\n'
           '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
           '    <dc:identifier id="uid">%s</dc:identifier>\n    <dc:title>%s</dc:title>\n    <dc:creator>%s</dc:creator>\n'
           '    <dc:language>ar</dc:language>\n    <meta property="dcterms:modified">%s</meta>\n  </metadata>\n'
           '  <manifest>\n%s\n  </manifest>\n  <spine page-progression-direction="rtl">\n%s\n  </spine>\n</package>\n'
           % (uid, esc(title), esc(P["student"]["name"]), modified, "\n".join(items), refs))
    lis = "\n".join('      <li><a href="Text/%s.xhtml">%s</a></li>' % (n, esc(T[k])) for n, k in D.PAGES)
    nav = ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
           '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="ar" xml:lang="ar" dir="rtl">\n'
           '<head>\n  <title>%s</title>\n</head>\n<body>\n  <nav epub:type="toc" id="toc">\n    <h1>المحتويات</h1>\n    <ol>\n%s\n    </ol>\n  </nav>\n</body>\n</html>\n'
           % (esc(title), lis))
    container = ('<?xml version="1.0" encoding="UTF-8"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
                 '  <rootfiles>\n    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>\n  </rootfiles>\n</container>\n')
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", container, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf", opf, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav, compress_type=zipfile.ZIP_DEFLATED)
        for rel, data in files.items():
            stored = rel.endswith((".mp3", ".mp4", ".jpg", ".jpeg", ".png"))
            z.writestr("OEBPS/" + rel, data, compress_type=zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default=".")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    P = D.load_project(project)
    files, notes, inbox = write_inbox(P, project)
    problems = check(files)
    out = project / "book" / "out" / "test-book.epub"
    epub(P, files, out)
    kinds = {}
    for rel, data in files.items():
        kinds[rel.split("/")[0]] = kinds.get(rel.split("/")[0], 0) + len(data)
    print("wrote %s (%d files) and %s (%.2f MB)" % (inbox, len(files), out, out.stat().st_size / 1048576))
    print("  " + " · ".join("%s %.0f KB" % (k, v / 1024) for k, v in sorted(kinds.items())))
    for n in notes:
        print("  note: " + n)
    # rubric R1 wants sound, image and video used well: warn (not fail) while any is missing
    media_warn = []
    if kinds.get("Audio", 0) == 0:
        media_warn.append("no voice clips (audio/<id>.mp3): R1 multimedia is weaker; see 04-activities §D")
    if kinds.get("Video", 0) == 0:
        media_warn.append("no video (project.json videos): add a short screen recording of a WebAR activity (05-book)")
    if not any(k.startswith("Images/textbook_") for k in files):
        media_warn.append("no textbook page image (lesson.textbook_images): the brief asks for an image of the lesson page")
    for w in media_warn:
        print("  WARNING: " + w)
    # the test book through the same inspection as the final book
    r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "inspect_epub.py"), str(out), "--final"],
                       capture_output=True, text=True, encoding="utf-8")
    print("\n".join("  " + line for line in r.stdout.strip().splitlines()))
    m = re.search(r"result: (\d+) FAIL", r.stdout)
    if not m:
        problems.append("inspect_epub.py did not finish: " + r.stderr.strip()[-400:])
    else:
        for line in r.stdout.splitlines():
            if line.strip().startswith("FAIL"):
                problems.append("inspect_epub: " + line.strip()[5:].strip())
    for lp in D.link_problems(P):
        problems.append(lp)
    if problems:
        for i, p in enumerate(problems, 1):
            print("%d. %s" % (i, p))
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
