# 00 — Start: environment, device, interview, schedule

Goal: after this file the student never has to answer an opinion question again until the single approval stop.

## 1. Environment gate (do first, silently if it passes)
- Pass = you can run PowerShell/Bash and read/write local files (e.g. `powershell -Command "$PSVersionTable.PSVersion"` works).
- Fail (claude.ai in a browser, phone app, no tools) → stop and say in Arabic:
  > هذا السكل يحتاج تطبيق Claude على الحاسوب (Windows)، تبويب **Code**، لأنه يبني الملفات ويشغّل البرامج على جهازك. نزّل التطبيق من claude.ai/download، سجّل الدخول، افتح تبويب Code، اختر مجلداً فارغاً للمشروع، ثم اكتب: «ابدأ مشروع TCIT419».
- Not Windows → stop: the scripts (Word automation, screenshots) are Windows-only.

## 2. Model and effort
Tell the student once: «للحصول على أفضل نتيجة اختر النموذج **Opus** وجهد **High** من قائمة النموذج أسفل مربع الكتابة». Mention that their plan's usage limits may pause work; PROGRESS.md lets any new session continue.

## 3. Device check
`powershell -ExecutionPolicy Bypass -File <skill>/scripts/check_env.ps1 -Project <project>`
- Explain the verdict in 3–5 simple lines. Blockers: not Windows 10/11 64-bit, RAM < 8 GB (warn < 16), < 10 GB free, no Microsoft Word (needed: the brief requires Word, and Word makes the PDFs).
- If «لا يكفي»: say exactly what to change (free disk, use a college PC with Word…) and stop.

## 4. The interview (one round, then never again)
Send ONE Arabic message with a numbered form to fill (free-text items), then use AskUserQuestion for the choice items (max 4 per call). First create the project folders (§6, without screenshots yet), then save answers straight into `<project>/project.json` (keys: `templates/SCHEMA.md`; copy the example's structure and empty its content).

**Form (free text)** — ask them to copy, fill and send back:
1. الاسم الكامل · الرقم الجامعي · الشعبة · التخصص
2. اسم الدكتور · السنة والفصل الدراسي · موعد التسليم كما في بلاك بورد
3. الدرس: المادة · الصف (1–3) · الوحدة · رقم الدرس وعنوانه · صفحات الكتاب
4. أرفق: صور صفحات الدرس من كتاب الطالب (أو ملف PDF)، وملف التكليف من بلاك بورد
5. فكرتك للهوية بجملة (شخصية؟ مكان؟ قصة؟) — أو اكتب «اقترح لي»
6. حساب GitHub (اسم المستخدم فقط) إن وُجد · هل عندك حساب MyWebAR؟
7. كم ساعة تستطيع العمل يومياً؟ ومن أي يوم تبدأ؟
8. لخطة الدرس: التاريخ واليوم والوقت واسم المدرسة — أو اكتب «اتركها فارغة» أو «لا ينطبق»

**Choice questions (AskUserQuestion):**
- Voice: «أسجّل بصوتي بالجوال (مستحسن، مجاني)» / «ElevenLabs (عندي مفتاح)» / «بلا صوت».
- AI disclosure in the documentation: «يُذكر باختصار (مستحسن، حسب سياسة الدكتور)» / «لا يُذكر».
- Strategy preference for the goal activity: «تعاوني بمجموعات (مستحسن)» / «فردي» / «اقترح الأنسب».
- Identity: if they wrote «اقترح لي», offer 3 contrasting concepts (name + one line each + primary/secondary colour), built from the lesson topic — never a gift-box/robot/Eid-order theme, never the example's seed theme. Every concept lives inside the "bright flat" design system (SKILL.md rule 8): the identity changes colours, emoji, character and wording — not the banned looks.

Decide yourself, never ask: GitHub repo name = `tcit419-<lesson-slug>`; book cover = `make_cards.py --project <project> --cover --out media` then use `media/cover.jpg` (or the student's own image if they sent one); MyWebAR objects = from the approved activity.

After the attachments arrive:
- Read the assignment file and compare with `references/rubric.md`. If numbers differ (questions count, ranges, page order, size, deadline), **the student's file wins**: note the difference in PROGRESS.md and adapt.
- Read the textbook pages; extract the lesson facts you will rely on into `<project>/media/lesson-facts.md` (your own words, page numbers).

## 5. Time estimate and schedule
Typical total ≈ 14 working hours (12–18), done in sessions:

| Phase | Hours |
|---|---|
| Start + setup | 1.5 |
| Design + approval | 1.5 |
| Quiz + assessments | 1 |
| Activities (2× MyWebAR + game + 360) | 3.5 |
| Voice | 0.5 |
| E-book (Word → calibre → Sigil) | 3 |
| Lesson plan | 1 |
| Documentation | 1 |
| Final check + submission | 1 |

Adjust: +2 h if Word/calibre/Sigil are new to the student or the device is slow; +1 h for lessons with many images. Divide by the student's daily hours, end at least **2 days before the deadline**, and write `<project>/PLAN.md` (date → phases). Tell them the plan in 3 lines.

## 6. Create the project
- Folder layout from `scripts/LAYOUT.md` (create the folders).
- `project.json` (filled interview data), `PLAN.md`, `PROGRESS.md` (checklist of phases 0–8 and the decisions log).
- `git init` (local only) if Git exists — commit at the end of each phase.
- Screenshots start after setup (shot.py needs Python + pywin32).
Then go to `01-setup.md`.
