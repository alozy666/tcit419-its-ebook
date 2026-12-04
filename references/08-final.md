# 08 — Self-grade and submission

## Self-grade (honest, criterion by criterion)
For R1–R8 in `references/rubric.md`, write a table: expected score, evidence (page/file/screenshot), and what would lose marks. If any component is missing, fix it now (it is cheaper than losing a band). Prefer an independent read: spawn a subagent with only the rubric and the three files, ask it to grade strictly.

## Final checks (from the submission folder)
1. Copy: `book/out/book.epub` (= the file saved from Sigil) → `submission/<COURSE>-Final-<ID>-ebook.epub`; `docs/documentation.docx` and `.pdf` → `submission/...-documentation.docx|pdf`. Compare SHA-256 with the originals.
2. `inspect_epub.py --final --strict` and `epubcheck.ps1` on the submission EPUB: 0 FAIL / 0 errors; size < 10 MB; no `META-INF/calibre_bookmarks.txt`.
3. PDF opens (page count), docx zip is valid.
4. Every link: `curl` → 200 (skip MyWebAR to save views; the student opens those once on a phone).
5. Explorer screenshot of `submission/` with sizes (brief step 18).
6. Git commit; tell the student to keep a backup copy (USB/cloud).

## Tell the student (Arabic, short)
- The three files and their sizes.
- **They upload to Blackboard themselves**, in the assignment's place, before the deadline, and check that the files appear.
- Open the two WebAR links on their phone a few days before grading; avoid extra views.
- If they used any API key, revoke it after the project.
