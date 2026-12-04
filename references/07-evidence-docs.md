# 07 — Screenshots and the documentation file (brief steps 16–18)

## Screenshot protocol (all phases)
- Before a step: `python -X utf8 <skill>/scripts/shot.py --project <project> prepare --proc <exe> --size 1400x1000` (sizes the window; before opening menus).
- After it: `python -X utf8 <skill>/scripts/shot.py --project <project> snap --proc <exe> --step <1-18> --rubric <R1-R8> --slug <english-slug> --caption "<وصف عربي قصير لما تُظهره اللقطة>" [--crop-title]`.
- calibre: the student does the step and says «صوّر»; then `snap` only (no prepare). Browser pages: screenshot from the browser pane or headless Chrome, then `shot.py --project <project> clip --app chrome.exe --file <png> --step … --rubric … --slug … --caption …`.
- Program window only; no e-mail, accounts, payment, other tabs. Retakes get a new number (never overwrite). Setup shots: `--include no`.
- Minimum set: every brief step 1–18 has ≥ 1 screenshot; every link (quiz, 4 assessments, game, 360, 2 WebAR) has a screenshot of its **content**, tagged `--tag link:<key>` (keys: pretest, path1_activity, path1_assessment, … goal_activity, goal_assessment) so the links table cites the right figure; Word, calibre (each settings page), Sigil (each stage), the viewer (each page).
- Check coverage any time: `python -X utf8 <skill>/scripts/build_doc.py --project <project> --no-pdf` prints a warning for every step or link without a screenshot.

## The documentation file
`python -X utf8 <skill>/scripts/build_doc.py --project <project>` → `docs/documentation.docx` and `.pdf` (+ self-check; Word updates the TOC and figure numbers, saves, writes the PDF via docx2pdf.ps1).
Contents: cover (student, course, project data) · contents · student and project data + short summary (+ AI statement only if `ai_disclosure` is true) · one chapter per brief step 1–18 with its data tables and numbered figures · links table with the figure number of each link's content · references (APA 7).
- Each file ≤ 25 MB (Word re-compresses pictures inside the PDF; ~250 screenshots ≈ 18 MB docx / 25 MB PDF).
- The check refuses internal codes, file names and work notes in the text and captions.
Warnings (a step or link without a screenshot) do not stop the build: fix every one before submission. Send both files to the student to page through; apply notes; rebuild.
