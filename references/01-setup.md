# 01 — Setup: programs, accounts, keys

Show the student ONE list of what is missing (from check_env), with the official link and size, and ask once: «أنزّل/أثبّت هذه؟». Install only what they approve.

## Programs (official sources only)
| Program | Why | Get it |
|---|---|---|
| Microsoft Word (Office) | Required by the brief; also makes the PDFs | Student's own / university Office 365 |
| calibre (latest) | Word → EPUB3 | https://calibre-ebook.com/download_windows (installer) or `winget install calibre.calibre` |
| Sigil 2.x | Final EPUB editing and saving | https://github.com/Sigil-Ebook/Sigil/releases or `winget install Sigil-Ebook.Sigil` |
| Python 3.12 | Runs the builders | https://www.python.org/downloads/ or `winget install Python.Python.3.12` (tick "Add to PATH") |
| Git | Local versions + GitHub Pages | `winget install Git.Git` |
| Chrome or Edge | Previews, link checks, Arabic text cards | usually present |

Then, inside the project folder (no installer; only `-Pip` touches the user's Python):
`powershell -ExecutionPolicy Bypass -File <skill>/scripts/setup_tools.ps1 -Project <project> -List` → shows EPUBCheck, portable Java 21, the IBM Plex Sans Arabic + Tajawal fonts (OFL), portable ffmpeg with sizes. After the yes: same command with `-EpubCheck -Jre -Font -Ffmpeg`, then `-Pip` for the Python packages (python-docx, Pillow, lxml, segno, fonttools, pywin32).

Re-run `check_env.ps1` (programs, Python packages) and check that `tools/epubcheck`, `tools/jre`, `tools/fonts` and `tools/ffmpeg` now exist.

## Accounts (the student signs in; you never type passwords)
- **GitHub** (free): hosts the quiz, assessments, game and 360 tour on GitHub Pages — links that open without login. If they have no account: they create it themselves at github.com. Publishing uses `gh` (GitHub CLI, `winget install GitHub.cli`, then the student runs `gh auth login` in the terminal) or GitHub Desktop.
- **MyWebAR** (free Creator plan): 5 projects, **100 views per year for the whole account**, 100 MB, its Text tool cannot show Arabic. Two projects are needed (goal + one path).
- **ElevenLabs** (optional, paid): only if chosen. Key goes in an environment variable for the command (`$env:EL_KEY="..."` in the student's own terminal, or passed inline by you without echoing). Never stored in files.

## Privacy rules to tell the student once
- Screenshots show the program window only; no e-mail, account pages or payment screens.
- Their name and ID appear only in the book cover, the documentation and the plan — never on public web pages (quiz/game/360 show the lesson only).
- Crop file paths from window titles (`shot.py --crop-title`).

Log every program in `project.json.references` (APA 7, «used_for»). Mark phase 0 done in PROGRESS.md, commit, go to `02-design.md`.
