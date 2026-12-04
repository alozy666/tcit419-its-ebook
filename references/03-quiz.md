# 03 — Quiz and assessment pages (brief steps 5, 8, 10)

One build writes every web page from `project.json`:
`python -X utf8 <skill>/scripts/build_web.py --project <project>` → `<project>/site/`
- `index.html` diagnostic quiz (20 questions, feedback, score /100, routes to the path by range).
- `assessment.html?id=goal|path1|path2|path3` assessments with feedback.
- `game.html?path=N` and `tour360.html?path=N` (phase 3 uses the same build).

## Preview and check
- `python -m http.server 8420 --directory <project>/site` (run in background), open `http://localhost:8420/` in the browser pane; also check a phone-sized viewport (412×900).
- Click through: one wrong and one right answer, finish, see score and path; try scores in each band (e.g. 15/50/90).
- Screenshot the quiz start, a feedback state, the result screen, each assessment (brief steps 5, 8, 10; rubric R3, R4, R2).

## Publish on GitHub Pages (consent required)
Ask once: «أنشر صفحات الاختبار والأنشطة على GitHub Pages؟ ستكون عامة بلا اسمك». Then:
1. `gh repo create <repo-name> --public --source <project>/site --push` (the student must have run `gh auth login`), or create the repo in GitHub Desktop.
2. Settings → Pages → Branch `main` / root (or `gh api -X POST repos/<user>/<repo>/pages -f "source[branch]=main" -f "source[path]=/"`).
3. Wait ~1 minute, then `curl -s -o NUL -w "%{http_code}" https://<user>.github.io/<repo>/` → 200 for every page.
4. Write the base URL into `project.json.links.site_base`, rebuild, push again.
Updates later: rebuild → commit → push (consent for each publish batch).

## QR codes
`python -X utf8 <skill>/scripts/make_qr.py --url <link> --out <project>/media/qr/<name>.png` for every link that goes into the book (quiz, 3 activities, 4 assessments, 2 WebAR). The book builder also makes them automatically from `project.json.links`.

## Pitfalls
- Never put student names or IDs on these public pages.
- Keep every page under ~2 MB; images compressed; no autoplay sound.
- GitHub Pages caches for minutes: re-check with `?v=2` after an update.
- A page that works locally but 404s online: case-sensitive file names on GitHub.
