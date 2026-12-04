# Layout and conventions (for the scripts)

## Student project folder (created at setup; every script takes `--project <dir>`, default = current dir)
```
<project>/
  project.json            the single data file (schema = templates/project.example.json)
  PROGRESS.md  PLAN.md    progress log and schedule
  site/                   web pages published on GitHub Pages (quiz, assessments, game, tour360)
  media/                  student-provided images, voice recordings (raw), textbook page images
  audio/                  cut/compressed MP3 clips (voice.py)
  book/word/              book.generated.docx (script) -> book.docx (saved from Word by the student)
  book/calibre/           calibre output (EPUB3)
  book/sigil-inbox/       XHTML/CSS/JS/images/audio/fonts to paste/add in Sigil
  book/out/               final EPUB copy for checks; _view/ = throwaway copies opened in the viewer
  plan/                   lesson plan docx/pdf
  docs/                   documentation docx/pdf
  evidence/raw/           screenshots; evidence/index.csv = their log
  submission/             the three final files only
  tools/                  epubcheck/, jre/, fonts/ (downloaded by setup_tools.ps1)
```

## Rules for every script
- Python 3.10+, run as `python -X utf8 <skill>/scripts/<name>.py --project <dir> ...`. Allowed packages: python-docx, Pillow, lxml, segno, fonttools, pywin32. Windows only.
- Read data only from `project.json`; never hard-code a lesson, a student, a mascot or a link.
- Arabic RTL everywhere; Arabic text in UI, English file names (lowercase, no spaces).
- Every builder ends with a self-check and prints `OK` or a numbered list of problems (exit code 1). WARNINGs (missing optional media/screenshots) keep exit 0 but must be cleared before submission.
- Subcommand scripts (`shot.py`, `voice.py`): `--project` goes before the subcommand.
- Never publish, push, upload, sign in, or open the final EPUB in calibre's viewer (it writes into the file).
- Keys (e.g. ElevenLabs) only from environment variables; never write or print them.
- Deliverables contain no internal codes, file names or tracking words.

## evidence/index.csv (UTF-8 with BOM)
`id,brief_step,seq,timestamp,app,window_title,caption_ar,rubric_item,file,include_in_doc,tag`
- `id` = `S<step2>-<seq3>-<slug>`, `brief_step` 1–18, `rubric_item` R1–R8, `include_in_doc` yes|no|appendix.
