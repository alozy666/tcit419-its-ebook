# project.json — every key (read this; open project.example.json only to copy a block)

Keys English, values Arabic. ★ = required. Start a project by copying `project.example.json` and emptying its content.

| Key | Meaning |
|---|---|
| ★ student {name, id, section, major, course_code, course_name, instructor, college, university, year, semester, due} | cover, documentation, plan |
| ★ lesson {subject, grade, unit, lesson_number, lesson_title, textbook, pages, textbook_images[]} | images = paths under the project (JPG/PNG of the textbook page) |
| ★ identity {book_title, theme, character{name, description}, emoji, palette{bg, surface, ink, text_on_bg, accent, accent_ink, accent2, ok, bad}, fonts{heading, body}} | bright-flat only: light bg, white surface; accent with white text ≥ 4.5:1 |
| ★ objective {text, verb, level, smart{S,M,A,R,T}} | one verb |
| ★ units[] {id "U1", kind «معرفة»/«مهارة», text, bloom?} | 5–10; bloom (optional) = level shown in the plan |
| ★ pretest {title, points_each 5, questions[20] {unit, level سهل/متوسط/صعب, stem, options[4], answer 0–3, feedback[4]}} | |
| ★ paths[3] {n, name, level, range [lo,hi], units[], content[] {unit, what, bloom?}, activity, assessment {title, questions[5]}, tpack {T,P,C,TP,TC,PC,TPACK}} | |
| activity {title, tech game/tour360/webar, tech_label, strategy, steps[], teacher[], student[], fallback?, link?, levels[]? , stations[]?} | levels (game): {type choose/sort/order, prompt, items[{label, emoji, ok? / bin?}], bins? , win}; stations (360): {title, emoji, question, options[2], answer, feedback[2]} |
| ★ goal {activity (tech webar), assessment {title, questions[6]}, tpack} | |
| ★ pretest_tpack, guide[] | TPACK card of the test; 3–5 learner instructions |
| ★ links {site_base, goal_webar, path3_webar, plan?, <key>?} | site_base = GitHub Pages URL ending with /; any key below overrides a default: pretest, pathN_activity, pathN_assessment, goal_activity, goal_assessment, plan (default site_base + plan.pdf) |
| videos? {goal|pathN: {file, caption}} | short H.264 MP4 shown on that page |
| ★ plan {duration, date, day_time, school, materials[], new_concepts[], warmup, intro, closing, skills21[], competencies[]?, minutes{}?, logo_right?, logo_left?} | empty date/day/school allowed only if the student said so; logos = image paths (college logo) |
| assignment? {title, text} | page 02 wording (a default exists) |
| voice {mode phone/elevenlabs/none, lines[] {id, text}} | ids used by the book: hello, lesson, objective, guide, pretest, path1, path2, path3, goal (defaults exist); add more for WebAR/activities |
| ★ ai_disclosure | true/false, from the interview |
| ★ references[] {apa, used_for} | APA 7, every tool/font/service/image source |

Site URLs (single source: `build_book_docx.urls()`): pretest = site_base · game = game.html?path=N · 360 = tour360.html?path=N · assessments = assessment.html?id=pathN|goal · plan = plan.pdf.
Audio file names the web pages pick up from `<project>/audio/`: pretest_q01.mp3, pretest_q01_f0.mp3 (feedback of option 0), goal_q01.mp3, path2_s01.mp3 (station 1).
