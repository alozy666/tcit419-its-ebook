# 04 — Activities (brief steps 7, 9) and voice (step 12)

## A. Game (path 1) and 360 tour (path 2) — no student effort
Filled from `paths[].activity.levels` / `.stations` by `build_web.py` (same build as the quiz). Make the content rich: 3–4 game levels (choose / sort / order) and 5 tour stations, each tied to one path unit. Preview, screenshot each level/station + the completion screen (brief step 7, R4), publish with the quiz.

## B. MyWebAR — goal activity + path 3 (the student clicks, you prepare)
Free Creator plan: 5 projects, **100 views/year for the whole account** (every QR scan counts; test in the editor's Preview), 100 MB, watermark. **The editor autosaves and every save is live on the public link** — keep unfinished objects hidden (Visible toggle) and never save a wrong link.

### Prepare assets (you, before the student opens the editor)
- 3D models: `python -X utf8 <skill>/scripts/make_glb.py --spec <project>/media/webar/<name>.json --out <project>/media/webar/<name>.glb` builds flat-shaded GLB from primitives (box, cylinder, cone, sphere, pyramid, prism, plane) with colours, names and simple composites (e.g. a plant = cylinder stem + sphere leaves + cone roots). < 1 MB each. Or use MyWebAR's own Shapes/3D library. **No AI model generators.**
- Arabic words: MyWebAR's Text tool cannot render Arabic → `python -X utf8 <skill>/scripts/make_cards.py --project <project> --cards media/webar/cards.json --out media/webar/cards` renders transparent PNG cards (Chrome headless) in the identity colours: title banner, objective, 3–5 step cards, part labels, buttons «استمع» «التقييم».
- Voice clips (section D) for each part/instruction.
- The assessment link (from phase 2) for an "Open a Webpage on Click" button.

### Steps the student does (as taught; screenshot each, brief step 9 for goal / 7 for path 3, R2/R4)
1. mywebar.com → sign in → **Create New Project → AR in the Real World**.
2. Editor tour: Objects (left) · scene (centre) · Properties (right) · top bar ⇅ / QR / Preview / Publish.
3. **3D Model → + → Upload** the GLB → choose **Use Original**.
4. **Image → + → Upload** each card → **Alpha Transparency** → Next. Images arrive lying flat: set **Rotation X = 0**.
5. Position and Scale: Position, Rotation, **Scale All** (the editor normalises every object to 1 unit on its largest side; scene width ≈ 4 units looks right on phones).
6. Events: **Add Action** → *Play a Sound on Click* (upload MP3) on each part label/part · *Rotate Object on Click* · *Open a Webpage on Click* on the «التقييم» card (paste the full link, Target Blank) · optional *Show/Hide Object on Click* for step cards.
7. Light Source: one warm directional + soft ambient.
8. **Preview → Launch** (computer camera may be blocked; fine) → **Publish** (with the student's yes) → copy the **Direct Link** (`https://mywebar.com/p/...`) — that link goes in the book; make our own QR from it (`make_qr.py`).
9. Dashboard → ••• → **Edit Cover**: 648×378 JPG in the identity (make it with make_cards.py).
10. ⇅ **Export Project** (keep the JSON in `media/webar/`).
11. Test once on a phone. Put the link into `project.json.links.goal_webar` / `path3_webar`; rebuild web + book.
Keep the click target rule: the object closest to the camera receives the tap — do not put big transparent images in front of clickable ones.

### WebAR for any subject (not only 3D shapes)
MyWebAR events are simple (sound, rotate, show/hide, open page): the scene is for exploring with the hands (tap a word/part → hear it, show its card), and the **objective's criterion is measured by the assessment page** opened from the in-scene «التقييم» button. Write the objective's condition accordingly («في نشاط الواقع المعزز» + the assessment). Language lessons: 3D letters/words = coloured boxes with PNG word cards on them; science: models from primitives; maths: solids.

## C. Fallback (when tech fails in class)
Put a one-line fallback in `activity.fallback` (printed cards / the textbook page). Add a short screen recording of each MyWebAR activity (the student records the phone screen; ≤ 20 s; compress: `ffmpeg -i in.mp4 -vf scale=540:-2 -c:v libx264 -crf 28 -pix_fmt yuv420p -movflags +faststart -c:a aac -b:a 64k media/video/<name>.mp4`) so the book shows the activity even if views run out.

## D. Voice
- `python -X utf8 <skill>/scripts/voice.py --project <project> list` prints the numbered lines (10–25 short sentences: welcome, instructions, part names, praise) from `project.json.voice.lines`.
- **Phone mode (default):** the student reads all lines in order in ONE recording, ~2 s silence between, quiet room, phone 20 cm away; sends the file (WhatsApp to self → save in `media/`). Then `voice.py --project <project> cut --in media/<file>` → `audio/<id>.mp3` (mono, 48 kbps). If the segment count is wrong it prints what it found: try `--min-silence 0.7` or `--noise -30`; otherwise ask for one new recording of all lines with longer pauses.
- **ElevenLabs mode:** `voice.py --project <project> eleven --voice <voice_id>` with `EL_KEY` in the environment (consent for the spend first). Log the service and voice in references.
- Total audio budget for the book ≤ 2 MB.
