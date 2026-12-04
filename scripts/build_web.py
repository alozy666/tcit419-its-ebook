# -*- coding: utf-8 -*-
"""Build the web pages (pretest, assessments, game, 360 tour) from project.json into <project>/site/.

    python -X utf8 scripts/build_web.py --project <dir>

What it does
  1. reads <project>/project.json and checks what the pages need (numbered problems, exit code 1);
  2. copies templates/web/* (hand-written HTML/CSS/JS, no build step) into <project>/site/;
  3. copies optional voice clips from <project>/audio/ into site/audio/ (names below);
  4. writes site/data.js with only the data the pages need (no student name, id or plan);
  5. checks the result (every local file a page loads exists, nothing personal in the site) and prints OK.

Pages (open them from the book; site_base comes from links.site_base in project.json)
  index.html                       the diagnostic pretest (20 questions, score, path)
  assessment.html?id=goal|path1..  short assessment after an activity
  game.html?path=N                 the game of a path whose activity has "levels"
  tour360.html?path=N              the 360 tour of a path whose activity has "stations"  (?flat=1 = cards view)

Optional voice clips in <project>/audio/ (MP3, made by voice.py or recorded): a clip is used only if it exists.
  pretest_q01.mp3 .. pretest_q20.mp3      question read aloud      pretest_q01_f0.mp3 ..  feedback of option 0..3
  goal_q01.mp3, path1_q01.mp3 ...         assessment questions     goal_q01_f0.mp3 ...
  path2_s01.mp3 ...                       360 station questions    path2_s01_f0.mp3 ...
Without clips, the "listen" button uses the device's Arabic voice when it has one.

Allowed packages only (standard library here). Never publishes or pushes anything.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL / "templates" / "web"
ORD = ["الأول", "الثاني", "الثالث", "الرابع", "الخامس"]
PAGES = ["index.html", "assessment.html", "game.html", "tour360.html",
         "common.css", "common.js", "quiz.js", "game.css", "game.js", "tour360.css", "tour360.js"]
PALETTE_KEYS = ["bg", "surface", "ink", "text_on_bg", "accent", "accent_ink", "ok", "bad"]  # + optional accent2
DEFAULT_FONTS = {"heading": "IBM Plex Sans Arabic", "body": "Tajawal"}
# weights Google Fonts serves for these Arabic families (asking for a weight a family lacks breaks the whole request)
FONT_WEIGHTS = {"IBM Plex Sans Arabic": "400;600;700", "Tajawal": "400;500;700;800", "Cairo": "400;600;700",
                "Almarai": "400;700;800", "Readex Pro": "400;600;700", "Noto Kufi Arabic": "400;600;700",
                "Baloo Bhaijaan 2": "400;600;700", "Changa": "400;600;700", "El Messiri": "400;600;700"}


def fonts_url(fonts):
    fams = []
    for name in dict.fromkeys([fonts["heading"], fonts["body"]]):
        w = FONT_WEIGHTS.get(name)
        fams.append("family=" + name.replace(" ", "+") + (f":wght@{w}" if w else ""))
    return "https://fonts.googleapis.com/css2?" + "&".join(fams) + "&display=swap"


# ---------------------------------------------------------------- colour
def _rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def _lum(h):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    x, y = _lum(a), _lum(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


HEX = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


# ---------------------------------------------------------------- checks of the data
def check_mcq(q, where, problems, n_options=None):
    if not isinstance(q, dict):
        problems.append(f"{where}: ليس سؤالاً (كائن JSON)")
        return
    if not str(q.get("stem") or q.get("question") or "").strip():
        problems.append(f"{where}: نص السؤال فارغ")
    opts = q.get("options")
    if not isinstance(opts, list) or len(opts) < 2:
        problems.append(f"{where}: البدائل ناقصة")
        return
    if n_options and len(opts) != n_options:
        problems.append(f"{where}: عدد البدائل {len(opts)} والمطلوب {n_options}")
    if any(not str(o).strip() for o in opts):
        problems.append(f"{where}: بديل فارغ")
    if len(set(map(str, opts))) != len(opts):
        problems.append(f"{where}: بديلان متطابقان")
    ans = q.get("answer")
    if not isinstance(ans, int) or isinstance(ans, bool) or not 0 <= ans < len(opts):
        problems.append(f"{where}: رقم الإجابة الصحيحة (answer) غير صالح، ويبدأ العدّ من 0")
    fb = q.get("feedback")
    if not isinstance(fb, list) or len(fb) != len(opts):
        problems.append(f"{where}: التغذية الراجعة يجب أن تكون واحدة لكل بديل ({len(opts)})")
    elif any(not str(f).strip() for f in fb):
        problems.append(f"{where}: تغذية راجعة فارغة لبديل")


def check_levels(levels, where, problems):
    if not isinstance(levels, list) or not levels:
        problems.append(f"{where}: لا توجد مراحل (levels) للعبة")
        return
    for i, lv in enumerate(levels, 1):
        w = f"{where} المرحلة {i}"
        t = lv.get("type")
        items = lv.get("items") or []
        if t not in ("choose", "sort", "order"):
            problems.append(f"{w}: نوع المرحلة يجب أن يكون choose أو sort أو order")
            continue
        if not str(lv.get("prompt", "")).strip():
            problems.append(f"{w}: نص المهمة (prompt) فارغ")
        if len(items) < 2:
            problems.append(f"{w}: تحتاج بطاقتين على الأقل")
        if any(not str(it.get("label", "")).strip() for it in items):
            problems.append(f"{w}: بطاقة بلا اسم (label)")
        if t == "choose":
            oks = [it.get("ok") for it in items]
            if any(not isinstance(o, bool) for o in oks):
                problems.append(f"{w}: كل بطاقة تحتاج ok: true أو false")
            elif not any(oks):
                problems.append(f"{w}: لا توجد بطاقة صحيحة (ok: true)")
            elif all(oks):
                problems.append(f"{w}: كل البطاقات صحيحة؛ أضف بطاقة خاطئة واحدة على الأقل")
        elif t == "sort":
            bins = lv.get("bins") or []
            if len(bins) < 2:
                problems.append(f"{w}: تحتاج سلتين على الأقل (bins)")
            used = set()
            for j, it in enumerate(items, 1):
                b = it.get("bin")
                if not isinstance(b, int) or isinstance(b, bool) or not 0 <= b < len(bins):
                    problems.append(f"{w} البطاقة {j}: رقم السلة (bin) غير صالح، ويبدأ العدّ من 0")
                else:
                    used.add(b)
            if bins and len(used) < len(bins):
                problems.append(f"{w}: سلة لا تذهب إليها أي بطاقة")
        elif t == "order" and len(items) > 6:
            problems.append(f"{w}: الترتيب أطول من 6 بطاقات لا يتسع في شاشة الجوال")


def validate(pj):
    problems = []
    ident = pj.get("identity") or {}
    pal = ident.get("palette") or {}
    for k in PALETTE_KEYS:
        if not HEX.match(str(pal.get(k, ""))):
            problems.append(f"identity.palette.{k}: لون غير صالح (مثل #1E2A22)")
    if "accent2" in pal and not HEX.match(str(pal["accent2"])):
        problems.append("identity.palette.accent2: لون غير صالح")
    if all(HEX.match(str(pal.get(k, ""))) for k in PALETTE_KEYS):
        for fg, bg in (("text_on_bg", "bg"), ("ink", "surface")):
            c = contrast(pal[fg], pal[bg])
            if c < 4.5:
                problems.append(f"identity.palette: تباين {fg} على {bg} = {c:.2f} وأقل من 4.5")
        # button text is large and bold (WCAG large text: 3:1); the pages also darken accent until 4.5:1
        c = contrast(pal["accent_ink"], pal["accent"])
        if c < 3:
            problems.append(f"identity.palette: تباين accent_ink على accent = {c:.2f} وأقل من 3؛ اختر لوناً أغمق للأزرار")
    fonts = ident.get("fonts") or {}
    for k in ("heading", "body"):
        v = fonts.get(k)
        if v is not None and not re.match(r"^[A-Za-z0-9 ]{2,40}$", str(v)):
            problems.append(f"identity.fonts.{k}: اسم خط Google Fonts بالإنجليزية فقط (مثل Tajawal)")
    if not str(ident.get("book_title", "")).strip():
        problems.append("identity.book_title فارغ")
    if not str(ident.get("emoji", "")).strip():
        problems.append("identity.emoji فارغ")

    pre = pj.get("pretest") or {}
    qs = pre.get("questions") or []
    pts = pre.get("points_each")
    if len(qs) != 20:
        problems.append(f"pretest: عدد الأسئلة {len(qs)} والمطلوب 20")
    for i, q in enumerate(qs, 1):
        check_mcq(q, f"pretest السؤال {i}", problems, n_options=4)
    if not isinstance(pts, int) or pts <= 0:
        problems.append("pretest.points_each يجب أن يكون عدداً صحيحاً موجباً")
        pts = None
    elif len(qs) and pts * len(qs) != 100:
        problems.append(f"pretest: الدرجة الكاملة {pts * len(qs)} وليست 100")

    paths = pj.get("paths") or []
    if len(paths) != 3:
        problems.append(f"paths: عدد المسارات {len(paths)} والمطلوب 3")
    ns = [p.get("n") for p in paths]
    if sorted(ns) != list(range(1, len(paths) + 1)):
        problems.append("paths: أرقام المسارات (n) يجب أن تكون 1 و 2 و 3")
    for p in paths:
        r = p.get("range")
        if not (isinstance(r, list) and len(r) == 2 and all(isinstance(x, int) for x in r) and r[0] <= r[1]):
            problems.append(f"المسار {p.get('n')}: المدى (range) يجب أن يكون [من، إلى]")
    if pts and all(isinstance(p.get("range"), list) and len(p["range"]) == 2 for p in paths):
        for s in range(0, 101, pts):
            hit = [p.get("n") for p in paths if p["range"][0] <= s <= p["range"][1]]
            if len(hit) != 1:
                problems.append(f"الدرجة {s}: " + ("لا يغطيها أي مسار" if not hit else f"يغطيها أكثر من مسار {hit}"))
    for p in paths:
        w = f"المسار {p.get('n')}"
        if not str(p.get("name", "")).strip():
            problems.append(f"{w}: الاسم فارغ")
        act = p.get("activity") or {}
        tech = act.get("tech")
        if tech == "game" or "levels" in act:
            check_levels(act.get("levels"), f"{w} (اللعبة)", problems)
        if tech == "tour360" or "stations" in act:
            st = act.get("stations") or []
            if len(st) < 3:
                problems.append(f"{w} (جولة 360): تحتاج 3 محطات على الأقل")
            if len(st) > 8:
                problems.append(f"{w} (جولة 360): أكثر من 8 محطات تزدحم حول التلميذ")
            for j, s in enumerate(st, 1):
                check_mcq(s, f"{w} المحطة {j}", problems)
                if not str(s.get("title", "")).strip():
                    problems.append(f"{w} المحطة {j}: العنوان فارغ")
        aq = (p.get("assessment") or {}).get("questions") or []
        if not 5 <= len(aq) <= 6:
            problems.append(f"{w} (التقييم): {len(aq)} أسئلة والمطلوب 5 أو 6")
        for j, q in enumerate(aq, 1):
            check_mcq(q, f"{w} التقييم السؤال {j}", problems)
    gq = ((pj.get("goal") or {}).get("assessment") or {}).get("questions") or []
    if not 5 <= len(gq) <= 6:
        problems.append(f"تقييم الهدف: {len(gq)} أسئلة والمطلوب 5 أو 6")
    for j, q in enumerate(gq, 1):
        check_mcq(q, f"تقييم الهدف السؤال {j}", problems)
    return problems


# ---------------------------------------------------------------- data for the pages
def same_answer(questions):
    """the data puts every right answer in one position: let the page shuffle the options"""
    a = [q.get("answer") for q in questions]
    return len(a) > 1 and len(set(a)) == 1


def audio_for(prefix, n_opts, audio_dir, site_audio, copied):
    out = {}
    src = audio_dir / f"{prefix}.mp3"
    if src.is_file():
        out["stem"] = "audio/" + src.name
        copied.append(src)
    fb = []
    for k in range(n_opts):
        f = audio_dir / f"{prefix}_f{k}.mp3"
        fb.append("audio/" + f.name if f.is_file() else "")
        if f.is_file():
            copied.append(f)
    if any(fb):
        out["fb"] = fb
    return out or None


def mcq(q, prefix, audio_dir, site_audio, copied, extra=()):
    d = {"stem": q.get("stem") or q.get("question"), "options": q["options"], "answer": q["answer"], "feedback": q["feedback"]}
    for k in extra:
        if k in q:
            d[k] = q[k]
    a = audio_for(prefix, len(q["options"]), audio_dir, site_audio, copied)
    if a:
        d["audio"] = a
    return d


def site_data(pj, audio_dir, site_audio, copied):
    ident = pj["identity"]
    lesson = pj.get("lesson") or {}
    pre = pj["pretest"]
    data = {
        "identity": {"book_title": ident["book_title"], "emoji": ident["emoji"], "palette": ident["palette"],
                     "fonts": {**DEFAULT_FONTS, **(ident.get("fonts") or {})},
                     "character": {"name": (ident.get("character") or {}).get("name", "")}},
        "lesson": {k: lesson.get(k, "") for k in ("subject", "grade", "lesson_title")},
        "units": {u["id"]: u["text"] for u in pj.get("units") or [] if "id" in u},
        "pretest": {"title": pre.get("title") or "الاختبار التشخيصي", "points_each": pre["points_each"],
                    "shuffle": same_answer(pre["questions"]),
                    "questions": [mcq(q, f"pretest_q{i:02d}", audio_dir, site_audio, copied, ("unit", "level"))
                                  for i, q in enumerate(pre["questions"], 1)]},
        "paths": [],
        "assessments": {},
    }
    for p in sorted(pj["paths"], key=lambda x: x["n"]):
        n = p["n"]
        label = "المسار " + (ORD[n - 1] if n <= len(ORD) else str(n))
        page = f"{label}: {p['name']}"
        act = p.get("activity") or {}
        a = {"title": act.get("title", ""), "tech": act.get("tech", ""), "tech_label": act.get("tech_label", "")}
        if act.get("levels"):
            a["levels"] = act["levels"]
        if act.get("stations"):
            shuffle = same_answer(act["stations"])
            a["stations"] = []
            for j, s in enumerate(act["stations"], 1):
                d = mcq(s, f"path{n}_s{j:02d}", audio_dir, site_audio, copied, ("title", "emoji"))
                d["question"] = d.pop("stem")
                d["shuffle"] = shuffle
                a["stations"].append(d)
        if act.get("environment"):
            a["environment"] = act["environment"]
        data["paths"].append({"n": n, "name": p["name"], "level": p.get("level", ""), "range": p["range"], "page": page, "activity": a})
        asm = p.get("assessment") or {}
        data["assessments"][f"path{n}"] = {
            "title": asm.get("title") or "تقييم " + label, "kicker": "تقييم " + label, "lead": p["name"], "back": page,
            "shuffle": same_answer(asm["questions"]), "messages": asm.get("messages") or {},
            "questions": [mcq(q, f"path{n}_q{i:02d}", audio_dir, site_audio, copied) for i, q in enumerate(asm["questions"], 1)]}
    goal = pj.get("goal") or {}
    gasm = goal.get("assessment") or {}
    gtitle = (goal.get("activity") or {}).get("title", "")
    data["assessments"]["goal"] = {
        "title": gasm.get("title") or "تقييم الهدف", "kicker": "تقييم نشاط الهدف", "lead": gtitle,
        "back": ("نشاط الهدف: " + gtitle) if gtitle else "نشاط الهدف",
        "shuffle": same_answer(gasm["questions"]), "messages": gasm.get("messages") or {},
        "questions": [mcq(q, f"goal_q{i:02d}", audio_dir, site_audio, copied) for i, q in enumerate(gasm["questions"], 1)]}
    return data


# ---------------------------------------------------------------- build + self-check
def main():
    ap = argparse.ArgumentParser(description="Build the quiz, assessment, game and 360 pages from project.json")
    ap.add_argument("--project", default=".", help="the student's project folder (holds project.json)")
    args = ap.parse_args()
    proj = Path(args.project).resolve()
    pj_path = proj / "project.json"
    if not pj_path.is_file():
        print(f"1. لا يوجد project.json في {proj}")
        return 1
    try:
        pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        print(f"1. project.json ليس JSON صالحاً: السطر {e.lineno}، العمود {e.colno}: {e.msg}")
        return 1

    problems = validate(pj)
    if problems:
        for i, p in enumerate(problems, 1):
            print(f"{i}. {p}")
        print("لم يُبنَ الموقع: أصلح ما سبق ثم أعد التشغيل.")
        return 1

    site = proj / "site"
    site.mkdir(exist_ok=True)
    fonts = {**DEFAULT_FONTS, **((pj.get("identity") or {}).get("fonts") or {})}
    furl = fonts_url(fonts).replace("&", "&amp;")
    for name in PAGES:
        if name.endswith(".html"):
            html = (TEMPLATES / name).read_text(encoding="utf-8")
            html = re.sub(r'(<link rel="stylesheet" data-fonts href=")[^"]*(")', lambda m: m.group(1) + furl + m.group(2), html)
            (site / name).write_text(html, encoding="utf-8")
        else:
            shutil.copyfile(TEMPLATES / name, site / name)
    audio_dir = proj / "audio"
    site_audio = site / "audio"
    copied = []
    data = site_data(pj, audio_dir, site_audio, copied)
    if copied:
        site_audio.mkdir(exist_ok=True)
        for f in copied:
            shutil.copyfile(f, site_audio / f.name)
    js = ("/* Generated by build_web.py from project.json. Edit project.json and build again, not this file. */\n"
          "window.SITE = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n")
    (site / "data.js").write_text(js, encoding="utf-8")
    nojekyll = site / ".nojekyll"
    if not nojekyll.exists():
        nojekyll.write_text("", encoding="utf-8")

    # ---- self-check of what was written
    out = []
    for name in PAGES + ["data.js"]:
        if not (site / name).is_file():
            out.append(f"site/{name} لم يُكتب")
    for html in ("index.html", "assessment.html", "game.html", "tour360.html"):
        text = (site / html).read_text(encoding="utf-8")
        for ref in re.findall(r'(?:src|href)="([^"]+)"', text):
            if re.match(r"^(https?:)?//", ref) or ref.startswith("#"):
                continue
            if not (site / ref.split("?")[0]).is_file():
                out.append(f"{html} يطلب {ref} وهو غير موجود في site/")
    d = data
    if len(d["pretest"]["questions"]) != 20:
        out.append("data.js: أسئلة الاختبار ليست 20")
    for q in d["pretest"]["questions"]:
        if len(q["options"]) != 4 or len(q["feedback"]) != 4 or not 0 <= q["answer"] < 4:
            out.append("data.js: سؤال في الاختبار بلا أربعة بدائل وتغذية راجعة لكل بديل")
            break
    games = [p["n"] for p in d["paths"] if p["activity"].get("levels")]
    tours = [p["n"] for p in d["paths"] if p["activity"].get("stations")]
    pts = d["pretest"]["points_each"]
    for s in range(0, 101, pts):
        if sum(1 for p in d["paths"] if p["range"][0] <= s <= p["range"][1]) != 1:
            out.append(f"data.js: الدرجة {s} لا تذهب إلى مسار واحد")
    student = pj.get("student") or {}
    secrets = [str(student.get(k, "")).strip() for k in ("name", "id")]
    secrets = [s for s in secrets if len(s) >= 3]
    for f in site.rglob("*"):
        if f.suffix.lower() in (".html", ".js", ".css", ".json"):
            t = f.read_text(encoding="utf-8", errors="ignore")
            for s in secrets:
                if s in t:
                    out.append(f"{f.relative_to(proj)} فيه بيانات الطالب الشخصية؛ لا تُنشر على الويب")

    base = str((pj.get("links") or {}).get("site_base", "")).strip()
    if not base or "USERNAME" in base:
        base = ""
    print(f"site: {site}")
    print("الصفحات:")
    print(f"  الاختبار التشخيصي   {base}index.html")
    for k in ["goal"] + [f"path{p['n']}" for p in d["paths"]]:
        print(f"  {d['assessments'][k]['kicker']:<20} {base}assessment.html?id={k}")
    for n in games:
        print(f"  لعبة المسار {n:<9} {base}game.html?path={n}")
    for n in tours:
        print(f"  جولة 360 للمسار {n:<4} {base}tour360.html?path={n}")
    print(f"  مقاطع صوت منسوخة: {len(copied)}")
    if out:
        for i, p in enumerate(out, 1):
            print(f"{i}. {p}")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
