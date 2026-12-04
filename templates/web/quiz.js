/* One engine for the diagnostic pretest (index.html) and the short assessments (assessment.html?id=goal|path1|path2|path3).
   One question per screen, feedback for the chosen option (text from project.json), progress bar, result.
   Pretest: score = points_each x correct answers, then the path whose range holds the score. */
(function () {
  "use strict";
  var U = window.UI, S = U.data, $ = U.$, ID = S.identity || {};
  var LET = ["أ", "ب", "ج", "د", "هـ", "و"];
  var MODE = document.body.getAttribute("data-mode");
  var set;

  if (MODE === "pretest") {
    set = {
      kind: "pretest", title: S.pretest.title, questions: S.pretest.questions, points: S.pretest.points_each, shuffle: S.pretest.shuffle,
      kicker: S.lesson ? S.lesson.subject + " · " + S.lesson.grade : "", lead: S.lesson ? "قبل درس «" + S.lesson.lesson_title + "»" : ""
    };
  } else {
    var id = (U.param("id") || "goal").toLowerCase();
    var a = (S.assessments || {})[id];
    if (!a) { $("start").hidden = true; $("missing").hidden = false; return; }
    set = { kind: "assessment", id: id, title: a.title, questions: a.questions, points: 0, back: a.back, kicker: a.kicker, lead: a.lead, messages: a.messages || {}, shuffle: a.shuffle };
  }
  document.title = set.title + " · " + (ID.book_title || "");
  var total = set.questions.length;
  var maxScore = set.points * total;
  var state = { i: 0, answers: [], order: [] };

  /* ---------- start screen ---------- */
  var who = ID.character && ID.character.name;
  $("s-emoji").textContent = ID.emoji || "⭐";
  $("s-who").textContent = ID.emoji || "⭐";
  $("s-kicker").textContent = set.kicker || "";
  $("s-title").textContent = set.title;
  $("s-lead").textContent = set.lead || "";
  $("s-hello").textContent = set.kind === "pretest"
    ? (who ? "أهلاً! أنا " + who + ". " : "أهلاً! ") + "اقرأ كل سؤال واضغط على الإجابة. بعد كل إجابة ترى هل أصبت ولماذا."
    : (who ? "أحسنت يا بطل! أنا " + who + ". " : "أحسنت! ") + "لنتأكد مما تعلّمت بأسئلة قصيرة.";
  var facts = set.kind === "pretest"
    ? [[U.ar(total), "سؤالاً"], [U.ar(set.points), "درجات للسؤال"], [U.ar(maxScore), "الدرجة الكاملة"]]
    : [[U.ar(total), "أسئلة"], ["١", "سؤال في كل شاشة"], ["✓", "تغذية راجعة"]];
  facts.forEach(function (f) { var li = U.el("li"); li.appendChild(U.el("b", "", f[0])); li.appendChild(document.createTextNode(f[1])); $("s-facts").appendChild(li); });
  U.muteButton($("mute"));
  $("q-rider").textContent = ID.emoji || "⭐";
  $("listen").innerHTML = U.ICON.speaker.replace('class="off"', 'class="off" style="display:none"') + "<span>استمع</span>";
  $("listen").setAttribute("aria-label", "استمع إلى السؤال");

  function show(id) {
    ["start", "quiz", "result"].forEach(function (s) { $(s).hidden = s !== id; });
    window.scrollTo(0, 0);
  }
  $("go").addEventListener("click", function () { start(); });
  $("again").addEventListener("click", function () { U.stopVoice(); start(); });

  function start() {
    state = { i: 0, answers: [], order: [] };
    set.questions.forEach(function (q) {
      var idx = q.options.map(function (_, k) { return k; });
      state.order.push(set.shuffle ? U.shuffle(idx) : idx);
    });
    show("quiz");
    render();
  }

  /* ---------- question ---------- */
  function render() {
    var q = set.questions[state.i];
    $("q-count").innerHTML = "السؤال <b>" + U.ar(state.i + 1) + "</b> من " + U.ar(total);
    $("q-points").textContent = set.kind === "pretest" ? U.ar(set.points) + " درجات" : "";
    var pct = (state.i / total) * 100;
    $("q-fill").style.width = pct + "%";
    $("q-rider").style.insetInlineStart = pct + "%";
    $("q-level").textContent = q.level || set.title;
    $("stem").textContent = q.stem;
    var hasAudio = q.audio && q.audio.stem;
    var lb = $("listen");
    lb.hidden = !(hasAudio || U.canSpeak());
    if (hasAudio) lb.removeAttribute("data-tts-only"); else lb.setAttribute("data-tts-only", "");
    var box = $("options"); box.innerHTML = "";
    state.order[state.i].forEach(function (k, pos) {
      var b = U.el("button", "opt");
      b.type = "button"; b.dataset.k = k;
      b.innerHTML = '<span class="letter" aria-hidden="true">' + LET[pos] + '</span><span class="txt"></span><span class="mark" aria-hidden="true"></span>';
      b.querySelector(".txt").textContent = q.options[k];
      b.setAttribute("aria-label", LET[pos] + "، " + q.options[k]);
      b.addEventListener("click", function () { choose(k); });
      box.appendChild(b);
    });
    $("sheet").hidden = true;
    var card = $("q-card"); card.style.animation = "none"; void card.offsetWidth; card.style.animation = "";
    $("stem").focus({ preventScroll: true });
    if (hasAudio) U.say(q.audio.stem);
  }
  $("listen").addEventListener("click", function () {
    var q = set.questions[state.i];
    U.say(q.audio && q.audio.stem, q.stem, true);
  });

  function choose(k) {
    var q = set.questions[state.i];
    if (state.answers.length > state.i) return;
    var ok = k === q.answer;
    state.answers.push({ q: state.i, unit: q.unit, chosen: k, ok: ok });
    Array.prototype.forEach.call($("options").children, function (b) {
      var j = +b.dataset.k;
      b.disabled = true;
      if (j === k) { b.classList.add(ok ? "right" : "wrong"); b.querySelector(".mark").innerHTML = ok ? U.ICON.check : U.ICON.cross; }
      else if (!ok && j === q.answer) { b.classList.add("reveal"); b.querySelector(".mark").innerHTML = U.ICON.check; }
      else b.classList.add("dim");
    });
    if (ok) U.sfx.right(); else U.sfx.wrong();
    var sh = $("sheet");
    sh.className = "sheet" + (ok ? "" : " is-wrong");
    $("fb-badge").innerHTML = ok ? U.ICON.check : U.ICON.cross;
    $("fb-title").textContent = ok ? "إجابة صحيحة" : "ليست هذه";
    $("fb-text").textContent = (q.feedback && q.feedback[k]) || "";
    if (!ok && q.options[q.answer]) $("fb-text").textContent += " الإجابة الصحيحة: " + q.options[q.answer] + ".";
    $("next-label").textContent = state.i === total - 1 ? "النتيجة" : "التالي";
    sh.hidden = false;
    $("q-fill").style.width = ((state.i + 1) / total) * 100 + "%";
    $("q-rider").style.insetInlineStart = ((state.i + 1) / total) * 100 + "%";
    var fb = q.audio && q.audio.fb && q.audio.fb[k];
    if (fb) U.say(fb);
    $("next").focus({ preventScroll: true });
  }
  $("next").addEventListener("click", function () {
    if (state.answers.length <= state.i) return;
    if (state.i < total - 1) { state.i += 1; render(); window.scrollTo(0, 0); }
    else result();
  });

  /* ---------- result ---------- */
  function ring(value, max) {
    var c = 2 * Math.PI * 86, arc = $("r-arc");
    arc.style.strokeDasharray = c;
    arc.style.strokeDashoffset = c;
    void arc.getBoundingClientRect();
    requestAnimationFrame(function () { arc.style.strokeDashoffset = c * (1 - (max ? value / max : 0)); });
    var num = $("r-score"), t0 = performance.now(), dur = U.reduced() ? 1 : 1200;
    (function tick(now) {
      var k = Math.min(1, (now - t0) / dur);
      num.textContent = U.ar(Math.round(value * (1 - Math.pow(1 - k, 3))));
      if (k < 1) requestAnimationFrame(tick);
    })(t0);
  }
  function pathFor(score) {
    var ps = S.paths || [];
    for (var k = 0; k < ps.length; k++) if (score >= ps[k].range[0] && score <= ps[k].range[1]) return ps[k];
    return ps[score < 25 ? 0 : score <= 75 ? 1 : ps.length - 1];
  }
  function result() {
    var right = state.answers.filter(function (a) { return a.ok; }).length;
    $("sheet").hidden = true;
    show("result");
    var missed = $("r-missed"); missed.innerHTML = "";
    if (set.kind === "pretest") {
      var score = right * set.points, p = pathFor(score);
      ring(score, maxScore);
      $("r-ring").setAttribute("aria-label", "درجتك " + score + " من " + maxScore);
      $("r-emoji").textContent = ID.emoji || "⭐";
      $("r-label").textContent = "مسارك: " + U.pathLabel(p);
      $("r-name").textContent = p.name;
      $("r-say").textContent = score > 75 ? "رائع! أنت جاهز لتحدٍّ أكبر." : score >= 25 ? "جميل! سنقوّي مهاراتك خطوة خطوة." : "لا بأس! سنبدأ معاً من الأساس.";
      $("r-book-main").textContent = "افتح في الكتاب: " + U.pathLabel(p);
      $("r-book-sub").textContent = "«" + p.name + "»";
      $("r-book").onclick = function () { U.backToBook(p.page); };
      var list = $("r-paths"); list.innerHTML = "";
      S.paths.forEach(function (x) {
        var li = U.el("li", x.n === p.n ? "me" : "");
        if (x.n === p.n) { li.setAttribute("data-here", "مسارك"); li.setAttribute("aria-current", "true"); }
        li.appendChild(U.el("b", "", x.name));
        li.appendChild(U.el("small", "", "من " + U.ar(x.range[0]) + " إلى " + U.ar(x.range[1])));
        list.appendChild(li);
      });
      var seen = {};
      state.answers.forEach(function (a) {
        if (a.ok || seen[a.unit]) return;
        seen[a.unit] = true;
        missed.appendChild(U.el("li", "", (S.units && S.units[a.unit]) || a.unit));
      });
      if (score > 75) U.confetti();
    } else {
      ring(right, total);
      $("r-of").textContent = "من " + U.ar(total);
      $("r-ring").setAttribute("aria-label", right + " إجابات صحيحة من " + total);
      $("r-emoji").textContent = right === total ? "🏆" : (ID.emoji || "⭐");
      var m = set.messages, frac = right / total;
      $("r-name").textContent = frac === 1 ? "ممتاز!" : frac >= 0.6 ? "أحسنت!" : "محاولة جميلة!";
      $("r-say").textContent = frac === 1 ? (m.high || "أجبت عن كل الأسئلة إجابة صحيحة.")
        : frac >= 0.6 ? (m.mid || "أجبت عن أكثر الأسئلة إجابة صحيحة. راجع ما أخطأت فيه.")
        : (m.low || "راجع الصفحة مع معلمك ثم أعد المحاولة.");
      $("r-book-main").textContent = "ارجع إلى الكتاب";
      $("r-book-sub").textContent = set.back ? "«" + set.back + "»" : "";
      $("r-book").onclick = function () { U.backToBook(set.back || "الكتاب"); };
      state.answers.forEach(function (a) { if (!a.ok) missed.appendChild(U.el("li", "", set.questions[a.q].stem)); });
      if (frac >= 0.6) U.confetti();
    }
    $("r-teacher").hidden = !missed.children.length;
    U.sfx.win();
  }
})();
