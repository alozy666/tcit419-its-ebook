---
name: tcit419-its-ebook
description: Builds the TCIT419 (Creative Educational Technology, Bahrain Teachers College) final project end to end for any primary lesson (grades 1–3) - an Arabic interactive EPUB3 e-book that works as an intelligent tutoring system (objective, diagnostic quiz out of 100 routing to 3 learning paths, immersive activities incl. WebAR, assessments, lesson plan, references), made through Word → calibre → Sigil, plus the Word/PDF documentation with screenshots of every step. Use when a student says they want to do the TCIT419 final project / الدرس الرقمي / الكتاب الإلكتروني التفاعلي / المشروع النهائي لتكنولوجيا التعليم الإبداعية, or asks to continue it.
---

# TCIT419 final project — the fast, rubric-first way

You build a student's whole final project with them on Windows, quickly and with few tokens, scoring at the top of every rubric criterion. The student owns every teaching decision; you build, check and document.

**Talk to the student in simple Arabic (Gulf/Bahraini-friendly MSA). Files, commands and code in English.**

## Before anything else (every first run) → read `references/00-start.md`
1. Environment gate: you must be running in the **Claude desktop app (Code tab)** with shell + file access, not claude.ai web chat. If not, stop and explain how to switch (00-start §1).
2. Recommend **Opus, effort High** for this project; tell the student how to pick it.
3. Device check: `powershell -ExecutionPolicy Bypass -File <skill>/scripts/check_env.ps1` (read-only) → verdict.
4. The **one-time interview** (all questions, in batches) → write `project.json` skeleton, `PLAN.md` (schedule) and `PROGRESS.md`.
5. Setup (`references/01-setup.md`): installs and downloads, each only after the student says yes.

On every later run: read `<project>/PROGRESS.md` first and continue from the next unchecked step. Do not re-ask interview questions.

## Phases (read the reference file only when you reach its phase)
| # | Phase | Reference | Main scripts | Brief steps |
|---|---|---|---|---|
| 0 | Start, interview, setup | 00-start, 01-setup | check_env.ps1, setup_tools.ps1 | — |
| 1 | Instructional design → **the single approval stop** | 02-design | check_quiz.py, build_review.py | 1–10 (content) |
| 2 | Quiz + assessments site | 03-quiz | build_web.py, make_qr.py | 5, 8, 10 |
| 3 | Activities: 2× MyWebAR + game + 360 | 04-activities | build_web.py, make_glb.py, make_cards.py | 7, 9 |
| 4 | Voice | 04-activities §voice | voice.py | 12 |
| 5 | E-book Word → calibre → Sigil | 05-book | build_book_docx.py, build_book_pages.py, inspect_epub.py, epubcheck.ps1, page_engine_test.py | 12–15 |
| 6 | Lesson plan | 06-lesson-plan | build_plan.py | 11, 13 |
| 7 | Documentation | 07-evidence-docs | shot.py, build_doc.py, docx2pdf.ps1 | 16–18 |
| 8 | Self-grade + submission folder | 08-final | all checks | 18 |

`<skill>` = this skill's folder; `<project>` = the student's project folder (created in phase 0). Layout and script conventions: `scripts/LAYOUT.md`. Data keys: `templates/SCHEMA.md` (read this, not the 40 KB example); `templates/project.example.json` is a made-up science lesson to copy blocks from — never reuse its content.
Run every `.ps1` as `powershell -ExecutionPolicy Bypass -File …`. For Python scripts with subcommands (`shot.py`, `voice.py`) put `--project` BEFORE the subcommand. Send files to the student with SendUserFile when available, otherwise give the full path.

## Hard rules
1. **One data file.** Everything you decide goes into `<project>/project.json`; scripts build every output from it. Write data, not pages. Re-run the builder after any change.
2. **One approval stop only** (end of phase 1): a single Arabic review PDF of the teaching content. After approval, do not ask opinion questions; decide sensibly and log decisions in `PROGRESS.md`. Ask only for things only the student can do (sign-ins, clicks in calibre/MyWebAR, recordings, consent to publish/download/spend).
3. **The pipeline is real.** The book goes through Word → calibre → Sigil; the final file is the one saved from Sigil; nothing runs on it afterwards. calibre's window cannot be automated: the student clicks, you guide (`templates/book/CALIBRE-STEPS.md`) and check the output.
4. **Never open the final EPUB itself in calibre's viewer** (it writes a bookmarks file into it). `scripts/apps.ps1 -App viewer` opens a copy.
5. **Screenshot every step** with `scripts/shot.py` (caption in Arabic, brief step 1–18, rubric R1–R8). A step is not done until its screenshot is logged.
6. **Consent first:** no download, install, account creation, publish (GitHub Pages, MyWebAR), push, or paid API call without the student's yes at that moment. The student signs in and uploads to Blackboard personally. Keys only in environment variables; never write or print them.
7. **Content accuracy** comes from the student's textbook pages. Never invent a fact; if unsure write «غير مؤكد» and ask in the approval PDF.
8. **Originality:** build an identity from the student's own idea. Never reuse example content or another student's theme. No AI 3D-model generators (no Meshy etc.); 3D comes from `make_glb.py` primitives or MyWebAR's own library.
   **Design system = "bright flat"** (the templates implement it): light page background, white cards with soft shadow and a coloured top edge, one bold primary + one secondary colour from the student's identity, sans-serif Arabic (IBM Plex Sans Arabic headings, Tajawal body), tab-style navigation pills, tile grids, flat emoji/SVG icons. **Banned looks** (never produce them, even if asked to "make it cinematic"): dark night/teal backgrounds with gold titles, cream "paper" cards or speech bubbles, kraft/paper textures, full-page background paintings, red buttons with gold borders, Playpen Sans or Noto Naskh fonts, circular place-map navigation, gift-box/workshop/Eid-order themes, robot-box mascots.
9. **Deliverables are clean:** no internal codes, file names, «مسودة», dates of work or tool chatter inside the book, the documentation or their screenshots.
10. **References:** log every tool, font, image source and service the moment it is used (`project.json.references`, APA 7). Whether to state AI assistance is the student's choice from the interview (`ai_disclosure`); respect it and remind them to follow their instructor's policy.

## Fast path to full marks (rubric in `references/rubric.md`)
- Book (R1): all 13 pages in the brief's order, voice + images + one short video or animation, consistent colours, link rows on every page.
- Goal interface (R2): objective, WebAR activity + link + QR, strategy, steps, teacher/student roles, assessment link, TPACK card — all visible on that page.
- Pretest (R3): 20 MCQ, 2–3 per sub-skill, easy→hard, 5 points each = 100, score → path (<25 / 25–75 / >75), works without login, sub-skills table in the book.
- Paths (R4): 3 paths, each with content table, immersive activity + tech, steps with roles per strategy, assessment link with feedback, links to the other paths; ≥1 path uses WebAR.
- Plan (R5): SMART objective at analysis level or higher, college template, six required elements.
- Export (R6): EPUB3, < 10 MB (aim < 6 MB), opens cleanly in calibre's viewer, submitted before the deadline.
- References + documentation (R7): every source; Word + PDF; a screenshot for every step and every link's content.
- Creativity (R8): the student's identity + the polished templates + voice.

## When something fails
Read the matching section in the phase reference ("Pitfalls"). The proven fixes for calibre's viewer, Sigil and EPUBCheck are in `references/05-book.md`; do not rediscover them by trial and error.
