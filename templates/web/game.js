/* game.html?path=N : levels from project.json (paths[].activity.levels), three kinds:
     choose  drag (or tap) the right tiles onto the target; tiles with ok:false bounce back
     sort    drag each tile into its bin (or tap the tile, then the bin)
     order   put the tiles in order; the data lists them in the right order, the page shuffles them
   Pointer events: one code path for touch, mouse and pen. Buttons also work from the keyboard. */
(function () {
  "use strict";
  var U = window.UI, S = U.data, $ = U.$, ID = S.identity || {};
  var EMO = ID.emoji || "⭐";
  var n = parseInt(U.param("path"), 10);
  var paths = S.paths || [];
  var P = paths.filter(function (p) { return p.n === n && p.activity && p.activity.levels; })[0]
       || (isNaN(n) ? paths.filter(function (p) { return p.activity && p.activity.levels; })[0] : null);
  U.muteButton($("mute"));
  if (!P) { $("intro").hidden = true; $("missing").hidden = false; return; }
  var A = P.activity, LV = A.levels, total = LV.length;
  var KIND = { choose: "اختر", sort: "صنّف", order: "رتّب" };
  var state = { lv: 0, stars: [], miss: 0, done: 0, need: 1, sel: null };
  window.GAME = state; // for testing in the browser console

  document.title = A.title + " · " + (ID.book_title || "");
  $("i-emoji").textContent = EMO; $("i-who").textContent = EMO; $("g-emoji").textContent = EMO;
  $("i-kicker").textContent = U.pathLabel(P) + " · " + P.name;
  $("i-title").textContent = A.title;
  $("i-lead").textContent = U.ar(total) + " مراحل، وفي كل مرحلة ثلاث نجوم.";
  var who = ID.character && ID.character.name;
  $("i-hello").textContent = (who ? "أنا " + who + "! " : "") + "أكمل المراحل واجمع النجوم. هيا نبدأ!";
  ["اسحب كل بطاقة إلى مكانها، أو اضغط عليها ثم على المكان.", "إذا أخطأت ترجع البطاقة، فجرّب مرة أخرى.", "أنهِ المراحل كلها لتجمع النجوم."]
    .forEach(function (t) { $("i-how").appendChild(U.el("li", "", t)); });
  $("h-stars-of").textContent = "من " + U.ar(total * 3);
  $("go").addEventListener("click", function () { $("intro").hidden = true; $("play").hidden = false; begin(0); });

  /* ---------- growing companion ---------- */
  function growth() {
    var frac = Math.min(1, (state.lv + (state.need ? state.done / state.need : 0)) / total);
    var c = 2 * Math.PI * 44, arc = $("g-arc");
    arc.style.strokeDasharray = c; arc.style.strokeDashoffset = c * (1 - frac);
    var s = 0.55 + 0.6 * frac;
    var e = $("g-emoji"); e.style.transform = "scale(" + s + ")"; e.parentNode.style.setProperty("--s", s);
    var g = e.parentNode; g.classList.remove("bump"); void g.offsetWidth; g.classList.add("bump");
  }
  function hud() {
    $("h-level").textContent = "المرحلة " + U.ar(state.lv + 1) + " من " + U.ar(total);
    $("h-stars").textContent = U.ar(state.stars.reduce(function (a, b) { return a + b; }, 0));
    var dots = $("h-dots"); dots.innerHTML = "";
    for (var k = 0; k < total; k++) dots.appendChild(U.el("li", k < state.lv ? "done" : k === state.lv ? "now" : ""));
  }
  function say(msg, cls) { var s = $("l-say"); s.textContent = msg; s.className = "say" + (cls ? " " + cls : ""); }

  /* ---------- tiles and drag ---------- */
  function tile(item, i) {
    var b = U.el("button", "tile");
    b.type = "button"; b.dataset.i = i;
    b.setAttribute("aria-pressed", "false");
    b.innerHTML = '<span class="emoji" aria-hidden="true"></span><span></span>';
    b.firstChild.textContent = item.emoji || "";
    b.lastChild.textContent = item.label;
    b.setAttribute("aria-label", item.label);
    drag(b);
    return b;
  }
  var dropFn = null; // (tileEl, dropEl) => void, set per level
  var tapFn = null;  // (tileEl) => void
  function drag(el) {
    el.addEventListener("pointerdown", function (e) {
      if (e.button > 0 || el.classList.contains("placed") || el.classList.contains("spent")) return;
      var id = e.pointerId, sx = e.clientX, sy = e.clientY, ghost = null, hot = null, r = el.getBoundingClientRect();
      function at(x, y) { var t = document.elementFromPoint(x, y); return t && t.closest("[data-drop]"); }
      function move(ev) {
        if (ev.pointerId !== id) return;
        if (!ghost && Math.hypot(ev.clientX - sx, ev.clientY - sy) > 8) {
          ghost = el.cloneNode(true); ghost.classList.add("drag-ghost"); ghost.removeAttribute("aria-pressed");
          ghost.style.width = r.width + "px"; ghost.style.height = r.height + "px";
          document.body.appendChild(ghost); el.classList.add("lifted");
        }
        if (ghost) {
          ev.preventDefault();
          ghost.style.left = ev.clientX - r.width / 2 + "px"; ghost.style.top = ev.clientY - r.height / 2 + "px";
          var h = at(ev.clientX, ev.clientY);
          if (h !== hot) { if (hot) hot.classList.remove("hot"); hot = h; if (hot) hot.classList.add("hot"); }
        }
      }
      function up(ev) {
        if (ev.pointerId !== id) return;
        window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); window.removeEventListener("pointercancel", up);
        if (hot) hot.classList.remove("hot");
        if (ghost) {
          ghost.remove(); el.classList.remove("lifted");
          var d = ev.type === "pointerup" ? at(ev.clientX, ev.clientY) : null;
          if (d) dropFn(el, d);
        } else if (ev.type === "pointerup") tapFn(el);
      }
      window.addEventListener("pointermove", move, { passive: false });
      window.addEventListener("pointerup", up);
      window.addEventListener("pointercancel", up);
    });
    // keyboard (Enter / Space): click with detail 0
    el.addEventListener("click", function (e) { if (e.detail === 0) tapFn(el); });
  }
  function select(el) {
    if (state.sel) state.sel.setAttribute("aria-pressed", "false");
    state.sel = el && el !== state.sel ? el : null;
    if (state.sel) state.sel.setAttribute("aria-pressed", "true");
    document.querySelectorAll(".drop").forEach(function (d) { d.classList.toggle("ready", !!state.sel); });
  }
  function dropTarget(el, label) {
    el.classList.add("drop"); el.setAttribute("data-drop", "");
    el.setAttribute("role", "button"); el.tabIndex = 0;
    el.setAttribute("aria-label", label);
    function go() { if (state.sel) { var t = state.sel; select(null); dropFn(t, el); } else say("اختر بطاقة أولاً، ثم اضغط هنا."); }
    el.addEventListener("click", function (e) { if (!e.target.closest(".tile")) go(); });
    el.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } });
  }
  function nope(el, msg) {
    state.miss += 1; U.sfx.wrong(); say(msg, "bad");
    el.classList.remove("no"); void el.offsetWidth; el.classList.add("no");
    setTimeout(function () { el.classList.remove("no"); }, 500);
  }
  function placed(el, into) {
    select(null);
    el.classList.add("placed"); el.setAttribute("aria-pressed", "false"); el.disabled = true;
    into.appendChild(el); U.sfx.right();
    state.done += 1; growth();
    if (state.done >= state.need) setTimeout(levelDone, 650);
  }

  /* ---------- levels ---------- */
  function begin(k) {
    state.lv = k; state.miss = 0; state.done = 0; state.sel = null;
    var L = LV[k], board = $("board");
    board.innerHTML = ""; say("");
    $("l-kind").textContent = KIND[L.type] || "";
    $("l-prompt").textContent = L.prompt;
    var lvl = $("level"); lvl.style.animation = "none"; void lvl.offsetWidth; lvl.style.animation = "";
    var pool = U.el("div", "pool"); pool.setAttribute("aria-label", "البطاقات");
    var items = L.items.map(function (it, i) { return { it: it, i: i }; });

    if (L.type === "choose") {
      var target = U.el("div", "target");
      var head = U.el("div", "target-head");
      head.innerHTML = '<span class="emoji" aria-hidden="true"></span><span>اسحب البطاقات المناسبة إلى هنا</span>';
      head.firstChild.textContent = EMO;
      var got = U.el("div", "got");
      target.appendChild(head); target.appendChild(got);
      dropTarget(target, "المكان المناسب");
      board.appendChild(target); board.appendChild(pool);
      state.need = L.items.filter(function (x) { return x.ok; }).length;
      dropFn = function (el, d) {
        if (d !== target) return;
        var it = L.items[+el.dataset.i];
        if (it.ok) { placed(el, got); say("نعم! «" + it.label + "» صحيح.", "good"); }
        else nope(el, "«" + it.label + "» ليس منها. جرّب غيره.");
      };
      tapFn = function (el) { dropFn(el, target); };
    } else if (L.type === "sort") {
      var bins = U.el("div", "bins");
      bins.style.gridTemplateColumns = "repeat(" + L.bins.length + ", 1fr)";
      var binEls = L.bins.map(function (name, bi) {
        var b = U.el("div", "bin"); b.dataset.bin = bi;
        b.appendChild(U.el("h3", "", name));
        var g = U.el("div", "got"); b.appendChild(g); b._got = g;
        dropTarget(b, "سلة " + name);
        bins.appendChild(b);
        return b;
      });
      board.appendChild(pool); board.appendChild(bins);
      state.need = L.items.length;
      dropFn = function (el, d) {
        var bin = d.closest(".bin"); if (!bin) return;
        var it = L.items[+el.dataset.i];
        if (+bin.dataset.bin === it.bin) { placed(el, bin._got); say("أحسنت! «" + it.label + "» في «" + L.bins[it.bin] + "».", "good"); }
        else nope(el, "«" + it.label + "» ليس في «" + L.bins[+bin.dataset.bin] + "». جرّب السلة الأخرى.");
      };
      tapFn = function (el) { select(el); if (state.sel) say("الآن اضغط على السلة المناسبة."); };
      void binEls;
    } else if (L.type === "order") {
      var slots = U.el("div", "slots drop");
      var slotEls = L.items.map(function (_, si) {
        if (si) { var ar = U.el("span", "arrow", "←"); ar.setAttribute("aria-hidden", "true"); slots.appendChild(ar); }
        var s = U.el("div", "slot"); s.appendChild(U.el("span", "n", U.ar(si + 1)));
        slots.appendChild(s); return s;
      });
      slots.classList.remove("drop");
      dropTarget(slots, "مكان الترتيب");
      board.appendChild(slots); board.appendChild(pool);
      state.need = L.items.length;
      var mark = function () { slotEls.forEach(function (s, si) { s.classList.toggle("next", si === state.done); }); };
      mark();
      dropFn = function (el, d) {
        if (!d.closest(".slots")) return;
        var i = +el.dataset.i;
        if (i === state.done) { var s = slotEls[state.done]; placed(el, s); mark(); say(state.done < state.need ? "صحيح! ماذا يأتي بعده؟" : "رتّبتها كلها!", "good"); }
        else nope(el, state.done === 0 ? "ليس هذا أولاً. ما الذي يأتي في البداية؟" : "ليس بعدُ. ما الذي يأتي الآن؟");
      };
      tapFn = function (el) { dropFn(el, slots); };
    }
    var order = U.shuffle(items);
    if (L.type === "order" && order.every(function (o, j) { return o.i === j; }) && order.length > 1) order.reverse();
    order.forEach(function (o) { pool.appendChild(tile(o.it, o.i)); });
    hud(); growth();
  }

  function levelDone() {
    var L = LV[state.lv];
    var st = state.miss === 0 ? 3 : state.miss <= 2 ? 2 : 1;
    state.stars[state.lv] = st;
    if (L.type === "choose") document.querySelectorAll(".pool .tile").forEach(function (t) { t.classList.add("spent"); });
    hud(); U.sfx.win();
    var last = state.lv === total - 1;
    if (last) return finish();
    var ov = U.el("div", "overlay"), dlg = U.el("div", "dialog");
    dlg.setAttribute("role", "dialog"); dlg.setAttribute("aria-modal", "true"); dlg.setAttribute("aria-labelledby", "lv-done");
    var h = U.el("h2", "", "أنهيت المرحلة " + U.ar(state.lv + 1) + "!"); h.id = "lv-done";
    var stars = U.el("div", "stars"); stars.setAttribute("aria-label", st + " نجوم من 3");
    for (var k = 0; k < 3; k++) stars.appendChild(U.el("span", k < st ? "on" : "", "⭐"));
    var btn = U.el("button", "btn block", "المرحلة التالية ←"); btn.type = "button";
    dlg.appendChild(stars); dlg.appendChild(h); dlg.appendChild(U.el("p", "", L.win || "أحسنت!")); dlg.appendChild(btn);
    ov.appendChild(dlg); document.body.appendChild(ov);
    if (st === 3) U.confetti(1600);
    btn.focus();
    btn.addEventListener("click", function () { ov.remove(); begin(state.lv + 1); window.scrollTo(0, 0); });
  }

  function finish() {
    state.lv = total; state.need = 1; state.done = 1; growth();
    var sum = state.stars.reduce(function (a, b) { return a + b; }, 0);
    var ov = U.el("div", "overlay"), dlg = U.el("div", "dialog");
    dlg.setAttribute("role", "dialog"); dlg.setAttribute("aria-modal", "true"); dlg.setAttribute("aria-labelledby", "end-t");
    var big = U.el("span", "emoji end-emoji", EMO); big.setAttribute("aria-hidden", "true");
    var h = U.el("h2", "", "أكملت «" + A.title + "»!"); h.id = "end-t";
    var last = LV[total - 1];
    var row = U.el("div", "row");
    var back = U.el("button", "btn block", "ارجع إلى الكتاب"); back.type = "button";
    var again = U.el("button", "btn block ghost", "العب مرة أخرى"); again.type = "button";
    row.appendChild(back); row.appendChild(again);
    dlg.appendChild(big); dlg.appendChild(h);
    dlg.appendChild(U.el("p", "", last.win || ""));
    dlg.appendChild(U.el("p", "total", "⭐ " + U.ar(sum) + " من " + U.ar(total * 3)));
    dlg.appendChild(row);
    ov.appendChild(dlg); document.body.appendChild(ov);
    U.confetti(3200);
    back.focus();
    back.addEventListener("click", function () { U.backToBook(P.page); });
    again.addEventListener("click", function () { ov.remove(); state.stars = []; begin(0); window.scrollTo(0, 0); });
    $("h-level").textContent = "أكملت المراحل كلها";
    Array.prototype.forEach.call($("h-dots").children, function (d) { d.className = "done"; });
  }
})();
