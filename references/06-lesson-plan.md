# 06 — Lesson plan (brief steps 11, 13)

`python -X utf8 <skill>/scripts/build_plan.py --project <project>` → `plan/lesson-plan.docx` + `.pdf` (Word, hidden instance) and a self-check.

The college template (landscape, RTL, red banners) with these blocks: general info (year, semester, date, subject, duration, day/time, school, teacher, class) · lesson info (prior knowledge = the units, new concepts, materials, competencies/21st-century skills) · warm-up · introduction · content table (time / objective + Bloom level / materials & strategies / teacher and student procedures / assessment) · closing.

The brief's six required elements must all be inside the content table:
1. prior skills and knowledge (+ the diagnostic quiz),
2. the objective,
3. the three path activities — each with teacher role, student role, technology + link, strategy,
4. each path's assessment (link),
5. the goal WebAR activity — roles, link, strategy,
6. the goal assessment (link).

Fill missing plan data in `project.json.plan` (warm-up, intro, closing, materials, times summing to the duration). Date/day/school come from interview item 8 (empty only if the student said so).

Inside the book: page 12 shows a short summary of the plan + a link/QR to the PDF hosted with the site (build_plan.py copies the PDF to `site/plan.pdf`; publish the site again; the book links to `<site_base>plan.pdf`) — the brief allows the plan as a link; it must sit before the references.
Screenshots: the plan in Word (2–3 pages, `word_view.ps1`), the PDF, the plan page in the book (brief steps 11, 13; R5).

Pitfalls: bold Sakkal Majalla opens gaps inside words in Word → the script uses a safe font; "keep with next" inside table cells pushes rows to the next page → not used.
