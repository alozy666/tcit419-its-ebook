# 05 — The e-book: Word → calibre → Sigil (brief steps 12–15)

The brief requires the three programs; the documentation must show each. Pages, in this order (13 files): 01 cover (course + student data) · 02 assignment info · 03 lesson data (subject, grade, unit, lesson, textbook pages + images) · 04 objective · 05 index · 06 learner guide · 07 pretest (link + QR, units × questions table, links to 3 paths) · 08–10 paths (content table, activity + roles, tech link/QR, assessment link, links to the other paths and the goal) · 11 goal interface (objective, WebAR activity + link/QR, strategy, steps, roles, assessment link, TPACK) · 12 lesson plan · 13 references.

## 1. Word (script, then the student saves from Word)
- `python -X utf8 <skill>/scripts/build_book_docx.py --project <project>` → `book/word/book.generated.docx` (+ `check`).
  Arabic is set in all three places (document language, w:lang, w:bidi) — otherwise calibre writes `lang="en"`. One Heading 1 per page + page break; internal links = Word bookmarks (come out as `#id_<name>`); placeholders `[[page:...]]` mark where Sigil pages go.
- The student opens it in Word, looks through (screenshot: Navigation pane with the 13 headings), **File → Save As** `book/word/book.docx`. Screenshot.

## 2. calibre (student's hands — the app blocks automation)
Follow `templates/book/CALIBRE-STEPS.md` with the student, one step per message, screenshot after each («صوّر» → `shot.py snap --proc calibre.exe ...`): Add books → Edit metadata (title, author, **Languages: Arabic**, cover image) → Convert books → **EPUB**, Look & Feel → Filter style information: Fonts + Colors, DOCX input → do not autodetect cover, **EPUB output → EPUB version 3** (default is 2!) → Save to disk → `book/calibre/`.
Check: `python -X utf8 <skill>/scripts/inspect_epub.py <calibre epub>` (lang ar, 13 pages, version 3).

## 3. Sigil (designed pages pasted in; the final file is saved here)
- For R1 (multimedia) give the book one or two short videos: `project.json.videos` = `{"goal": {"file": "media/video/goal.mp4", "caption": "…"}}` (a phone screen recording of the WebAR activity, compressed as in 04-activities §C).
- `python -X utf8 <skill>/scripts/build_book_pages.py --project <project>` → `book/sigil-inbox/` (Text, Styles, Misc/book.js, Images, Audio, Video, Fonts) + test book `book/out/test-book.epub` (already checked). Look at 2–3 pages rendered: `page_engine_test.py <page.xhtml> <out> <name> 1346 921 viewer`.
- `powershell -ExecutionPolicy Bypass -File <skill>/scripts/apps.ps1 -App sigil -File <calibre epub>`; the student follows `templates/book/SIGIL-STEPS.md`: rename pages (01-cover.xhtml…), Tools → Restructure Epub to Sigil Norm, Add Existing Files (CSS, JS, images, audio, video, fonts), paste each page in Code View (keep each h1 `id_<name>`), Tools → Epub3 Tools → Update Manifest Properties, Tools → Table of Contents → Generate, Metadata Editor (title, author, language ar), **F7** (must be clean), **Save**. Screenshot each.
- Copy the saved file to `book/out/book.epub`, then:
  `python -X utf8 <skill>/scripts/inspect_epub.py book/out/book.epub --final --strict` (0 FAIL) and `powershell -ExecutionPolicy Bypass -File <skill>/scripts/epubcheck.ps1 -Project <project> -Epub book/out/book.epub` (0 errors). `build_book_pages.py` also prints WARNINGs for missing voice, video or textbook image (R1): fix them before Sigil.
- Viewer check (copy only): `apps.ps1 -App viewer -File book/out/book.epub` — every page, every link, audio plays, 1 and 2 columns. Screenshots for step 12/15.
- Any later fix: edit in `sigil-inbox` → paste in Sigil → F7 → Save → copy → check again. Never edit the EPUB outside Sigil.

## 4. Proven rules (do not rediscover)
**calibre viewer**
- Renders in quirks mode: tables don't inherit font → `table{font-size:1em;line-height:inherit;font-weight:inherit;font-style:inherit}` (in book.css).
- No `overflow:hidden` on boxes that may exceed a column (they get cut, not split). Headings `break-after: avoid`.
- Inline links with `vertical-align: top|bottom|sub|super` open as footnote pop-ups → link rows are flex.
- Feedback without JS: only `<details>`; `:checked` + sibling, `:has()`, `:target` do not repaint. JS changes do repaint.
- JS: sandboxed (no alert, forms, iframes, location changes; navigate with `a.click()`); `localStorage` per book; **book.js must be ASCII only** (Arabic text lives in the HTML).
- The viewer paints its own colour on `body`: put page colours on `<div class="page">`.
- It writes `META-INF/calibre_bookmarks.txt` into any EPUB it opens → always view a copy.
- Columns ≈ window width / 560 px; design for one narrow column; no fixed heights/100vh.
- MP3 audio and H.264 MP4 video play.
**EPUBCheck**
- `dir="rtl"` in the HTML, never CSS `direction`/`unicode-bidi`.
- No `width="100%"` attributes on img/video (use CSS). No iframes (YouTube = link). `&#160;` not `&nbsp;`.
- `properties="scripted"` only for pages with `<script>`/`on…`/`<form>`; `svg` for inline SVG (Sigil's Update Manifest Properties sets them).
- Java fails on Arabic paths → epubcheck.ps1 maps a temporary drive letter.
**Sigil 2.8.x**
- Replacing an existing audio file via Add Existing Files crashes before saving → delete it in Book Browser first, then add the new file with the same name, save.
- Pasted pages must keep their `id_<name>` bookmark on the h1 or Word's links break (RSC-012).
**Size**: < 10 MB required, aim < 6 MB (images ≤ 1200 px JPEG q80, audio 48 kbps mono, video ≤ 3 MB 960×540 CRF 28).
