# -*- coding: utf-8 -*-
"""Content rules for the questions in project.json (the diagnostic pretest, the path ranges, the assessments).

    python -X utf8 scripts/check_quiz.py --project <dir>

Problems (numbered, exit code 1):
  - the pretest has exactly 20 questions, each with 4 options, a valid answer index (counted from 0)
    and one feedback sentence per option;
  - there are 5 to 10 sub-units (units), every question names one of them, and every unit has 2 or 3 questions;
  - the questions go from easy to hard: the level (سهل / متوسط / صعب) never goes down;
  - every stem is 12 words or fewer;
  - points_each is 5 and the path ranges are exactly [0,20], [25,75], [80,100];
  - the goal assessment and each path assessment have 5 or 6 well-formed questions.
Warnings (printed, do not fail): a stem that starts with a negative («ليس»، «لا»، «غير»), every right answer of a set
in the same position, an assessment stem longer than 12 words.
"""
import argparse
import json
import sys
from pathlib import Path

LEVELS = {"سهل": 0, "متوسط": 1, "صعب": 2}
NEGATIVE = ("ليس", "ليست", "لا", "غير")
RANGES = [[0, 20], [25, 75], [80, 100]]
MAX_WORDS = 12


def words(s):
    return [w for w in str(s).replace("…", " ").split() if any(ch.isalnum() for ch in w)]


def check_question(q, where, problems, warnings, n_options=None, stem_rule="problem"):
    stem = str(q.get("stem", "")).strip()
    if not stem:
        problems.append(f"{where}: نص السؤال فارغ")
    else:
        n = len(words(stem))
        if n > MAX_WORDS:
            (problems if stem_rule == "problem" else warnings).append(f"{where}: نص السؤال {n} كلمة، والحد {MAX_WORDS}")
        first = stem.split()[0].strip("«»\"'():،.؟?!")
        if first in NEGATIVE:
            warnings.append(f"{where}: يبدأ السؤال بنفي «{first}»؛ الأفضل صياغته بالإثبات")
    opts = q.get("options")
    if not isinstance(opts, list) or len(opts) < 2:
        problems.append(f"{where}: البدائل ناقصة")
        return
    if n_options and len(opts) != n_options:
        problems.append(f"{where}: {len(opts)} بدائل والمطلوب {n_options}")
    if any(not str(o).strip() for o in opts):
        problems.append(f"{where}: بديل فارغ")
    if len(set(map(str, opts))) != len(opts):
        problems.append(f"{where}: بديلان متطابقان")
    a = q.get("answer")
    if not isinstance(a, int) or isinstance(a, bool) or not 0 <= a < len(opts):
        problems.append(f"{where}: رقم الإجابة (answer) غير صالح؛ يبدأ العدّ من 0 وأكبره {len(opts) - 1}")
    fb = q.get("feedback")
    if not isinstance(fb, list) or len(fb) != len(opts):
        problems.append(f"{where}: التغذية الراجعة {len(fb) if isinstance(fb, list) else 0} والمطلوب واحدة لكل بديل ({len(opts)})")
    elif any(not str(f).strip() for f in fb):
        problems.append(f"{where}: تغذية راجعة فارغة")


def same_position(qs, where, warnings):
    a = [q.get("answer") for q in qs]
    if len(a) > 1 and len(set(a)) == 1:
        warnings.append(f"{where}: كل الإجابات الصحيحة في الموضع نفسه ({a[0] + 1 if isinstance(a[0], int) else a[0]})؛"
                        " صفحة الويب ستخلط البدائل، لكن الأفضل تنويع موضعها في البيانات")


def main():
    ap = argparse.ArgumentParser(description="Check the pretest, path ranges and assessments in project.json")
    ap.add_argument("--project", default=".", help="the student's project folder (holds project.json)")
    args = ap.parse_args()
    pj_path = Path(args.project).resolve() / "project.json"
    if not pj_path.is_file():
        print(f"1. لا يوجد {pj_path}")
        return 1
    try:
        pj = json.loads(pj_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        print(f"1. project.json ليس JSON صالحاً: السطر {e.lineno}، العمود {e.colno}: {e.msg}")
        return 1
    problems, warnings = [], []

    # ---- units
    units = pj.get("units") or []
    ids = [u.get("id") for u in units]
    if not 5 <= len(units) <= 10:
        problems.append(f"units: {len(units)} مهارات فرعية، والمطلوب من 5 إلى 10")
    if len(set(ids)) != len(ids):
        problems.append("units: معرّف مكرر (id)")

    # ---- pretest
    pre = pj.get("pretest") or {}
    qs = pre.get("questions") or []
    if len(qs) != 20:
        problems.append(f"pretest: {len(qs)} سؤالاً، والمطلوب 20 بالضبط")
    count = {i: 0 for i in ids}
    last = -1
    for n, q in enumerate(qs, 1):
        w = f"الاختبار السؤال {n}"
        check_question(q, w, problems, warnings, n_options=4)
        u = q.get("unit")
        if u not in count:
            problems.append(f"{w}: المهارة «{u}» ليست في units")
        else:
            count[u] += 1
        lv = q.get("level")
        if lv not in LEVELS:
            problems.append(f"{w}: المستوى «{lv}» يجب أن يكون سهل أو متوسط أو صعب")
        else:
            if LEVELS[lv] < last:  # compared with the question just before it: one message per drop
                problems.append(f"{w}: المستوى «{lv}» بعد سؤال أصعب منه؛ رتّب الأسئلة من السهل إلى الصعب")
            last = LEVELS[lv]
    for u, c in count.items():
        if not 2 <= c <= 3:
            problems.append(f"المهارة {u}: لها {c} أسئلة، والمطلوب 2 أو 3")
    same_position(qs, "الاختبار", warnings)

    # ---- points and path ranges
    pts = pre.get("points_each")
    if pts != 5:
        problems.append(f"pretest.points_each = {pts}، والمطلوب 5 (20 سؤالاً × 5 = 100)")
    paths = sorted(pj.get("paths") or [], key=lambda p: p.get("n", 0))
    got = [p.get("range") for p in paths]
    if got != RANGES:
        problems.append(f"مدى المسارات {got}، والمطلوب {RANGES} (منخفض أقل من 25، متوسط 25–75، مرتفع أكبر من 75)")

    # ---- assessments
    sets = [("تقييم الهدف", ((pj.get("goal") or {}).get("assessment") or {}).get("questions") or [])]
    for p in paths:
        sets.append((f"تقييم المسار {p.get('n')}", (p.get("assessment") or {}).get("questions") or []))
    for name, aq in sets:
        if not 5 <= len(aq) <= 6:
            problems.append(f"{name}: {len(aq)} أسئلة، والمطلوب 5 أو 6")
        for n, q in enumerate(aq, 1):
            check_question(q, f"{name} السؤال {n}", problems, warnings, stem_rule="warning")
        same_position(aq, name, warnings)

    for w in warnings:
        print(f"تنبيه: {w}")
    if problems:
        for i, p in enumerate(problems, 1):
            print(f"{i}. {p}")
        return 1
    print("OK" + (f" (مع {len(warnings)} تنبيهات)" if warnings else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
