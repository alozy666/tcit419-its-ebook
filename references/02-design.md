# 02 — Instructional design (brief steps 1–10 content) → the single approval stop

Write everything straight into `project.json` (schema: `templates/project.example.json`). Arabic, short, grade-appropriate. Sources: the student's textbook pages (`media/lesson-facts.md`) — never invent.

## Fixed arithmetic (do not touch)
- 20 MCQ × 5 points = 100. One answer, 4 options everywhere. Ordered easiest (1) → hardest (20): about 7 «سهل», 7 «متوسط», 6 «صعب».
- 5–10 prior units, each with 2–3 questions; default **10 units × 2 questions** (5 «معرفة» + 5 «مهارة»).
- Paths: `[0,20]` low · `[25,75]` middle · `[80,100]` high. Low and middle **repair missing prior units** (split them: low = the knowledge units, middle = the skill units, or by dependency); high = **new enrichment content** beyond the lesson. All three end at the goal interface.
- One objective, one behavioural verb.

## Objective (step 2)
Template: أن + فعل واحد + التلميذ + المحتوى + الشرط (في نشاط الواقع المعزز WebAR) + المعيار (عددي) + الزمن.
- Verb from analysis or higher (يميّز، يحلّل، يقارن، يصنّف، يستنتج)… not «يعرف/يفهم/يتعرف». **Count the verbs: exactly one** (no second verb hidden in condition/criterion).
- Fill `objective.smart` S/M/A/R/T; the criterion must be exactly what the goal assessment measures; the condition must be what the student will really do in the WebAR activity.

## Prior units (steps 3–4)
- Each unit = one measurable verb + content, taught before this lesson (earlier pages/grades). Lesson content itself is not a prior unit.
- No two units for one thing; developmental order. «معرفة» = recall a name/meaning/example; «مهارة» = perform on something new (تمييز، تصنيف، ترتيب، مقارنة are skills).
- For each unit note the expected misconception — it feeds the distractors.

## Questions (step 5)
- Stem ≤ 10 words (check_quiz fails above 12), no negation, the textbook's terms, everyday objects; hard questions are closest to the objective's thinking without testing the lesson itself.
- Every wrong option = a named misconception; options parallel in length; vary the correct position (not always first — the example file is lazy about this, you must not be).
- Feedback per option: what the child did + the next step, ≤ 8 words a sentence, encouraging («أعد العدّ من الأعلى»), never «خطأ» alone.
- Gate A: argue for every option; only one survives. Gate B: apply each misconception; it lands on its own distractor.
- Pictures: put a widely supported emoji inside the stem or options (the web quiz has no image slot); never textbook images.

## Paths (steps 6–8)
For each path in `paths[]`: `name` (a place or mission, not «ضعيف/متوسط»), `range`, `units`, `content` table rows in the first person («أعرف…/أميّز…»), `activity` (title, tech, tech_label, strategy — student-centred and named, steps, teacher bullets, student bullets, plus `levels` for the game or `stations` for the 360 tour), `assessment` (5 MCQ with feedback), `tpack` (T, P, C, TP, TC, PC, TPACK one line each).
Default tech mapping (fast + rubric-safe): path1 → `game` (التلعيب), path2 → `tour360` (جولة 360), path3 → `webar` (MyWebAR). Goal → `webar`.

## Goal interface (steps 9–10)
`goal.activity` (WebAR; strategy; numbered steps; teacher/student roles; what the child does with their hands in the scene — tap, listen, match, not just watch), `goal.assessment` (6 MCQ measuring exactly the objective's criterion), `goal.tpack`. Also `pretest_tpack` and `guide` (3–5 learner instructions).

## Self-checks before the stop
1. `python -X utf8 <skill>/scripts/check_quiz.py --project <project>` → OK.
2. Re-read against `references/rubric.md` R2–R5: every component present.
3. Every fact traced to `lesson-facts.md`; anything uncertain marked «غير مؤكد».

## THE approval stop (the only one)
`python -X utf8 <skill>/scripts/build_review.py --project <project>` → `docs/review.pdf`: objective + SMART, units table, the 20 questions with answers and feedback, paths with tables/activities/roles, goal activity, assessments, TPACK cards, identity concept.
Send it (SendUserFile) and ask ONE question: «راجع الملف. أعتمده كما هو، أم عندك تعديلات؟ (اكتب رقم الصفحة والتعديل)». Apply edits, rebuild, and treat the next «اعتمد» as final. Log the approval in PROGRESS.md. From here on, no opinion questions.
