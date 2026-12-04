/* tour360.html?path=N : stand in the middle and turn around. The stations of paths[].activity.stations stand in a
   circle around the viewer; the camera never moves, the viewer only looks around (drag, or turn the phone).
   A-Frame cannot draw Arabic text, so station badges are drawn on a canvas, and every question is an HTML dialog.
   No WebGL (or the libraries do not load): the same stations as HTML cards. ?flat=1 forces that view. */
(function () {
  "use strict";
  var U = window.UI, S = U.data, $ = U.$, ID = S.identity || {}, C = U.C, col = U.color;
  var AFRAME_URLS = [
    "https://cdn.jsdelivr.net/npm/aframe@1.6.0/dist/aframe-v1.6.0.min.js",
    "https://aframe.io/releases/1.6.0/aframe.min.js"
  ];
  var ENV_URL = "https://cdn.jsdelivr.net/npm/aframe-environment-component@1.5.0/dist/aframe-environment-component.min.js";
  var RADIUS = 5, EYE = 1.6;
  var HEAD = '"' + ((ID.fonts && ID.fonts.heading) || "IBM Plex Sans Arabic") + '", "Segoe UI", Tahoma, sans-serif';
  var LET = ["أ", "ب", "ج", "د"];

  var n = parseInt(U.param("path"), 10);
  var paths = S.paths || [];
  var P = paths.filter(function (p) { return p.n === n && p.activity && p.activity.stations; })[0]
       || (isNaN(n) ? paths.filter(function (p) { return p.activity && p.activity.stations; })[0] : null);
  U.muteButton($("mute"));
  if (!P) { $("intro").hidden = true; $("missing").hidden = false; document.body.classList.add("is-flat"); return; }
  var A = P.activity, ST = A.stations, total = ST.length;
  var state = { done: ST.map(function () { return false; }), firstTry: 0, tried: ST.map(function () { return false; }), mode: null, open: -1 };
  window.TOUR = state; // for testing in the browser console
  document.title = A.title + " · " + (ID.book_title || "");

  /* angle of station k: the first straight ahead, the next ones to the left (the reading direction of Arabic) */
  function angle(k) { return -k * (2 * Math.PI / total); }

  /* ---------- intro ---------- */
  var EMO = ID.emoji || "⭐";
  $("i-emoji").textContent = EMO; $("f-emoji").textContent = EMO;
  $("i-kicker").textContent = U.pathLabel(P) + " · " + P.name;
  $("i-title").textContent = A.title; $("f-title").textContent = A.title;
  $("f-kicker").textContent = U.pathLabel(P) + " · " + P.name;
  $("i-lead").textContent = "أنت في وسط المكان، وحولك " + U.ar(total) + " محطات.";
  ["التفت حولك: اسحب الشاشة أو حرّك الجوال.", "اضغط على المحطة المضيئة لتفتح سؤالها.", "أجب عن المحطات كلها لتكمل الجولة."]
    .forEach(function (t) { $("i-how").appendChild(U.el("li", "", t)); });

  function webglOK() {
    try { var c = document.createElement("canvas"); return !!(window.WebGLRenderingContext && (c.getContext("webgl2") || c.getContext("webgl"))); }
    catch (e) { return false; }
  }
  var want3d = U.param("flat") !== "1" && webglOK();
  var ready = null;
  if (want3d) { ready = loadLibs(); ready.catch(function () { /* handled when the tour starts */ }); }
  else flat("هذا الجهاز لا يعرض المشهد ثلاثي الأبعاد، فهذه المحطات نفسها في بطاقات.");

  $("go").addEventListener("click", function () {
    $("intro").hidden = true;
    // iPhone asks for motion permission only after a tap
    try {
      if (window.DeviceOrientationEvent && typeof DeviceOrientationEvent.requestPermission === "function") DeviceOrientationEvent.requestPermission().catch(function () {});
    } catch (e) { /* no motion: drag still works */ }
    if (state.mode === "flat") { var first = document.querySelector(".st-card"); if (first) first.focus(); return; }
    $("loading").hidden = false;
    ready.then(build, function () { $("loading").hidden = true; flat("تعذّر تحميل المشهد ثلاثي الأبعاد، فهذه المحطات نفسها في بطاقات."); });
  });

  function loadScript(src) {
    return new Promise(function (res, rej) {
      var s = document.createElement("script"); s.src = src; s.crossOrigin = "anonymous";
      s.onload = res; s.onerror = function () { s.remove(); rej(new Error(src)); };
      document.head.appendChild(s);
    });
  }
  function loadLibs() {
    var p = loadScript(AFRAME_URLS[0]).catch(function () { return loadScript(AFRAME_URLS[1]); });
    return p.then(function () { return loadScript(ENV_URL).catch(function () { return null; }); })
      .then(function () { return document.fonts && document.fonts.load ? Promise.race([document.fonts.load("700 46px " + HEAD), new Promise(function (r) { setTimeout(r, 2500); })]) : null; });
  }

  /* ---------- the badge of a station, drawn on a canvas ---------- */
  function badge(k) {
    var cv = document.createElement("canvas"); cv.width = cv.height = 512;
    var g = cv.getContext("2d"), done = state.done[k], ring = done ? C.ok : C.accent2;
    g.clearRect(0, 0, 512, 512);
    var halo = g.createRadialGradient(256, 256, 170, 256, 256, 256);
    halo.addColorStop(0, col.rgba(ring, 0.45)); halo.addColorStop(1, col.rgba(ring, 0));
    g.fillStyle = halo; g.beginPath(); g.arc(256, 256, 256, 0, 7); g.fill();
    g.fillStyle = C.surface; g.beginPath(); g.arc(256, 256, 200, 0, 7); g.fill();
    g.lineWidth = 18; g.strokeStyle = ring; g.beginPath(); g.arc(256, 256, 200, 0, 7); g.stroke();
    g.textAlign = "center"; g.textBaseline = "middle";
    g.font = '150px "Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif';
    g.fillText(ST[k].emoji || EMO, 256, 222);
    g.direction = "rtl"; g.fillStyle = col.ensure(C.ink, C.surface, 7);
    var fs = 46, title = ST[k].title || "";
    do { g.font = "700 " + fs + "px " + HEAD; fs -= 2; } while (g.measureText(title).width > 330 && fs > 24);
    g.fillText(title, 256, 345);
    // number (or a tick when done) at the top
    g.direction = "ltr";
    var dotc = done ? C.ok : C.accent2;
    g.fillStyle = dotc; g.beginPath(); g.arc(256, 62, 46, 0, 7); g.fill();
    g.lineWidth = 8; g.strokeStyle = C.surface; g.stroke();
    var onRing = col.contrast(C.surface, dotc) >= col.contrast(C.ink, dotc) ? C.surface : C.ink;
    if (done) {
      g.strokeStyle = onRing; g.lineWidth = 12; g.lineCap = "round"; g.lineJoin = "round";
      g.beginPath(); g.moveTo(232, 64); g.lineTo(250, 82); g.lineTo(282, 46); g.stroke();
    } else {
      g.fillStyle = onRing; g.font = "700 50px " + HEAD; g.fillText(U.ar(k + 1), 256, 66);
    }
    return cv;
  }

  /* ---------- the 3D scene ---------- */
  var scene = null, cam = null, marks = [], dragMoved = 0;
  function envAttr() {
    if (A.environment) return A.environment;
    // a bright daytime scene: real daylight sky, soft hills and trees tinted with the brand colours
    return [
      "preset: default", "seed: 7", "skyType: atmosphere", "sunPosition: 0.35 1 -0.55",
      "horizonColor: " + col.mix(C.bg, "#ffffff", 0.3), "lighting: distant", "lightPosition: 0.35 1 -0.55",
      "shadow: false", "fog: 0.12", "flatShading: true",
      "ground: hills", "groundYScale: 2.5", "groundTexture: walkernoise",
      "groundColor: " + col.mix(C.accent, "#000000", 0.18), "groundColor2: " + col.mix(C.accent, "#ffffff", 0.12),
      "dressing: trees", "dressingAmount: 40", "dressingColor: " + col.mix(C.accent, "#000000", 0.3),
      "dressingScale: 1.2", "dressingVariance: 1 2 1", "grid: none", "playArea: 6"
    ].join("; ");
  }
  function build() {
    registerBadge();
    var host = $("scene-host");
    scene = document.createElement("a-scene");
    scene.setAttribute("renderer", "antialias: true; colorManagement: true");
    scene.setAttribute("vr-mode-ui", "enabled: false");
    scene.setAttribute("loading-screen", "enabled: false");
    scene.setAttribute("device-orientation-permission-ui", "enabled: false");
    scene.setAttribute("cursor", "rayOrigin: mouse; fuse: false");
    scene.setAttribute("raycaster", "objects: .hit; far: 40");
    scene.setAttribute("background", "color: " + C.bg);
    if (AFRAME.components.environment) {
      var env = document.createElement("a-entity"); env.setAttribute("environment", envAttr()); scene.appendChild(env);
    } else {
      var light = document.createElement("a-entity"); light.setAttribute("light", "type: hemisphere; color: #ffffff; groundColor: " + C.bg); scene.appendChild(light);
      var floor = document.createElement("a-circle"); floor.setAttribute("radius", "40"); floor.setAttribute("rotation", "-90 0 0");
      floor.setAttribute("color", col.mix(C.bg, C.ok, 0.4)); scene.appendChild(floor);
    }
    cam = document.createElement("a-entity");
    cam.setAttribute("camera", "fov: 70");
    cam.setAttribute("look-controls", "reverseMouseDrag: false; touchEnabled: true; magicWindowTrackingEnabled: true; pointerLockEnabled: false");
    cam.setAttribute("position", "0 " + EYE + " 0");
    scene.appendChild(cam);
    var calm = U.reduced();
    ST.forEach(function (s, k) {
      var a = angle(k), root = document.createElement("a-entity");
      root.setAttribute("position", (RADIUS * Math.sin(a)).toFixed(3) + " " + EYE + " " + (-RADIUS * Math.cos(a)).toFixed(3));
      root.setAttribute("rotation", "0 " + (-a * 180 / Math.PI).toFixed(2) + " 0");
      var face = document.createElement("a-entity");
      face.className = "hit"; face.setAttribute("station-badge", "k: " + k);
      if (!calm) face.setAttribute("animation__float", "property: position; from: 0 -0.06 0; to: 0 0.06 0; dir: alternate; loop: true; dur: " + (1600 + k * 170) + "; easing: easeInOutSine");
      root.appendChild(face);
      var beam = document.createElement("a-cylinder");
      beam.setAttribute("radius", "0.025"); beam.setAttribute("height", EYE - 0.7); beam.setAttribute("position", "0 " + (-(EYE - 0.7) / 2 - 0.7) + " 0");
      beam.setAttribute("material", "shader: flat; transparent: true; opacity: 0.55; color: " + C.accent2);
      root.appendChild(beam);
      var pad = document.createElement("a-ring");
      pad.setAttribute("radius-inner", "0.35"); pad.setAttribute("radius-outer", "0.5"); pad.setAttribute("rotation", "-90 0 0");
      pad.setAttribute("position", "0 " + (-EYE + 0.03) + " 0");
      pad.setAttribute("material", "shader: flat; transparent: true; opacity: 0.8; color: " + C.accent2);
      if (!calm) pad.setAttribute("animation__pulse", "property: scale; from: 0.8 0.8 0.8; to: 1.25 1.25 1.25; dir: alternate; loop: true; dur: 1100; easing: easeInOutSine");
      root.appendChild(pad);
      face.addEventListener("click", function () { if (dragMoved < 12) openStation(k); });
      face.addEventListener("mouseenter", function () { face.object3D.scale.set(1.12, 1.12, 1.12); scene.canvas && (scene.canvas.style.cursor = "pointer"); });
      face.addEventListener("mouseleave", function () { face.object3D.scale.set(1, 1, 1); scene.canvas && (scene.canvas.style.cursor = ""); });
      marks.push({ root: root, face: face, beam: beam, pad: pad });
      scene.appendChild(root);
    });
    host.appendChild(scene);
    scene.addEventListener("loaded", function () {
      $("loading").hidden = true;
      state.mode = "3d";
      $("radar").hidden = false; $("dock").hidden = false; $("hint").hidden = false;
      setTimeout(function () { $("hint").hidden = true; }, 7000);
      var cv = scene.canvas, sx = 0, sy = 0;
      cv.addEventListener("pointerdown", function (e) { sx = e.clientX; sy = e.clientY; dragMoved = 0; });
      cv.addEventListener("pointermove", function (e) { if (e.buttons || e.pointerType === "touch") dragMoved = Math.max(dragMoved, Math.hypot(e.clientX - sx, e.clientY - sy)); });
      dock(); radarLoop();
    });
    update();
  }
  function registerBadge() {
    if (AFRAME.components["station-badge"]) return;
    AFRAME.registerComponent("station-badge", {
      schema: { k: { type: "int" } },
      init: function () {
        var T = AFRAME.THREE;
        this.tex = new T.CanvasTexture(badge(this.data.k));
        if ("colorSpace" in this.tex) this.tex.colorSpace = T.SRGBColorSpace;
        this.tex.anisotropy = 4;
        var m = new T.MeshBasicMaterial({ map: this.tex, transparent: true, depthWrite: false, side: T.DoubleSide });
        this.el.setObject3D("mesh", new T.Mesh(new T.PlaneGeometry(1.35, 1.35), m));
      },
      redraw: function () { this.tex.image = badge(this.data.k); this.tex.needsUpdate = true; }
    });
  }

  /* heading on the radar + chips that turn the view to a station */
  function yaw() { return cam ? cam.object3D.rotation.y : 0; }
  function radarLoop() {
    var g = $("r-dots");
    (function frame() {
      var y = yaw(), html = "";
      ST.forEach(function (_, k) {
        var b = angle(k) + y, x = 50 + 34 * Math.sin(b), yy = 50 - 34 * Math.cos(b);
        html += '<circle class="dot" cx="' + x.toFixed(1) + '" cy="' + yy.toFixed(1) + '" r="7" fill="' + (state.done[k] ? C.ok : C.accent2) + '"/>';
      });
      g.innerHTML = html;
      requestAnimationFrame(frame);
    })();
  }
  function turnTo(k, then) {
    var lc = cam && cam.components["look-controls"];
    if (!lc || !lc.yawObject) return then && then();
    var from = lc.yawObject.rotation.y, to = -angle(k);
    var d = ((to - from + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
    var t0 = performance.now(), dur = U.reduced() ? 1 : 600, p0 = lc.pitchObject.rotation.x;
    (function step(now) {
      var t = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - t, 3);
      lc.yawObject.rotation.y = from + d * e;
      lc.pitchObject.rotation.x = p0 * (1 - e);
      if (t < 1) requestAnimationFrame(step); else if (then) then();
    })(t0);
  }
  function dock() {
    var d = $("dock"); d.innerHTML = "";
    ST.forEach(function (s, k) {
      var b = U.el("button", "chip" + (state.done[k] ? " done" : ""));
      b.type = "button"; b.setAttribute("aria-label", "المحطة " + (k + 1) + ": " + s.title + (state.done[k] ? "، تمّت" : ""));
      b.innerHTML = '<span class="emoji" aria-hidden="true"></span><span class="n" aria-hidden="true"></span>';
      b.firstChild.textContent = s.emoji || EMO;
      if (state.done[k]) b.lastChild.innerHTML = U.ICON.check; else b.lastChild.textContent = U.ar(k + 1);
      b.addEventListener("click", function () { turnTo(k, function () { openStation(k); }); });
      d.appendChild(b);
    });
  }

  /* ---------- flat fallback ---------- */
  function flat(note) {
    state.mode = "flat";
    document.body.classList.add("is-flat");
    $("flat").hidden = false; $("f-note").textContent = note;
    cards();
    update();
  }
  function cards() {
    var box = $("f-cards"); box.innerHTML = "";
    ST.forEach(function (s, k) {
      var b = U.el("button", "st-card" + (state.done[k] ? " done" : "")); b.type = "button";
      b.innerHTML = '<span class="emoji" aria-hidden="true"></span><span></span><small></small>';
      b.children[0].textContent = s.emoji || EMO;
      b.children[1].textContent = s.title;
      b.children[2].textContent = state.done[k] ? "✓ تمّت" : "المحطة " + U.ar(k + 1);
      b.addEventListener("click", function () { openStation(k); });
      box.appendChild(b);
    });
  }

  /* ---------- station dialog (HTML, so Arabic renders) ---------- */
  function update() {
    var c = state.done.filter(Boolean).length;
    $("count").textContent = U.ar(c) + " من " + U.ar(total);
    if (state.mode === "3d") {
      dock();
      marks.forEach(function (m, k) {
        var bc = m.face.components["station-badge"]; if (bc && bc.tex) bc.redraw();
        var colr = state.done[k] ? C.ok : C.accent2;
        m.beam.setAttribute("material", "color", colr); m.pad.setAttribute("material", "color", colr);
      });
    } else if (state.mode === "flat") cards();
  }
  var lastFocus = null;
  function openStation(k) {
    if (state.open >= 0) return;
    state.open = k; lastFocus = document.activeElement;
    var s = ST[k], ov = U.el("div", "overlay"), dlg = U.el("div", "dialog");
    dlg.setAttribute("role", "dialog"); dlg.setAttribute("aria-modal", "true"); dlg.setAttribute("aria-labelledby", "st-q");
    var em = U.el("span", "emoji big", s.emoji || EMO); em.setAttribute("aria-hidden", "true");
    dlg.appendChild(em);
    dlg.appendChild(U.el("p", "st-num", "المحطة " + U.ar(k + 1) + " · " + s.title));
    var q = U.el("h2", "", s.question); q.id = "st-q"; dlg.appendChild(q);
    var opts = U.el("div", "options"); opts.setAttribute("role", "group"); opts.setAttribute("aria-labelledby", "st-q");
    var fb = U.el("p", "fb"); fb.hidden = true; fb.setAttribute("aria-live", "polite");
    var closeBtn = U.el("button", "btn block ghost", "أغلق"); closeBtn.type = "button";
    var order = s.options.map(function (_, i) { return i; });
    if (s.shuffle) order = U.shuffle(order);
    order.forEach(function (i, pos) {
      var b = U.el("button", "opt"); b.type = "button"; b.dataset.k = i;
      b.innerHTML = '<span class="letter" aria-hidden="true">' + LET[pos] + '</span><span class="txt"></span><span class="mark" aria-hidden="true"></span>';
      b.querySelector(".txt").textContent = s.options[i];
      b.setAttribute("aria-label", LET[pos] + "، " + s.options[i]);
      b.addEventListener("click", function () { answer(i, b); });
      opts.appendChild(b);
    });
    dlg.appendChild(opts); dlg.appendChild(fb); dlg.appendChild(closeBtn);
    ov.appendChild(dlg); document.body.appendChild(ov);
    if (state.done[k]) { // already answered: show it solved
      Array.prototype.forEach.call(opts.children, function (b) { b.disabled = true; if (+b.dataset.k === s.answer) { b.classList.add("right"); b.querySelector(".mark").innerHTML = U.ICON.check; } else b.classList.add("dim"); });
      fb.hidden = false; fb.className = "fb good"; fb.textContent = s.feedback[s.answer] || "";
      closeBtn.textContent = "متابعة"; closeBtn.className = "btn block";
    }
    dlg.tabIndex = -1; dlg.style.outline = "none"; dlg.focus(); // focus the dialog, not an option (no option looks pre-chosen)
    if (s.audio && s.audio.stem) U.say(s.audio.stem);
    function answer(i, b) {
      var ok = i === s.answer;
      fb.hidden = false; fb.className = "fb " + (ok ? "good" : "bad");
      fb.textContent = s.feedback[i] || (ok ? "صحيح." : "حاول مرة أخرى.");
      if (s.audio && s.audio.fb && s.audio.fb[i]) U.say(s.audio.fb[i]);
      if (ok) {
        if (!state.tried[k]) state.firstTry += 1;
        state.done[k] = true; U.sfx.right();
        Array.prototype.forEach.call(opts.children, function (x) { x.disabled = true; if (x !== b) x.classList.add("dim"); });
        b.classList.add("right"); b.querySelector(".mark").innerHTML = U.ICON.check;
        closeBtn.textContent = state.done.every(Boolean) ? "أكمل الجولة ←" : "متابعة ←"; closeBtn.className = "btn block";
        closeBtn.focus();
        update();
      } else {
        state.tried[k] = true; U.sfx.wrong();
        b.disabled = true; b.classList.add("wrong"); b.querySelector(".mark").innerHTML = U.ICON.cross;
        fb.textContent += " جرّب الإجابة الأخرى.";
      }
    }
    function close() {
      ov.remove(); document.removeEventListener("keydown", esc); state.open = -1;
      if (lastFocus && lastFocus.focus) lastFocus.focus();
      if (state.done.every(Boolean) && !state.finished) finish();
    }
    function esc(e) { if (e.key === "Escape") close(); }
    closeBtn.addEventListener("click", close);
    ov.addEventListener("click", function (e) { if (e.target === ov) close(); });
    document.addEventListener("keydown", esc);
  }

  function finish() {
    state.finished = true;
    var ov = U.el("div", "overlay"), dlg = U.el("div", "dialog");
    dlg.setAttribute("role", "dialog"); dlg.setAttribute("aria-modal", "true"); dlg.setAttribute("aria-labelledby", "end-t");
    var em = U.el("span", "emoji big", "🏆"); em.setAttribute("aria-hidden", "true");
    var h = U.el("h2", "", "أكملت الجولة!"); h.id = "end-t";
    var stars = U.el("div", "stars");
    var st = state.firstTry === total ? 3 : state.firstTry >= total / 2 ? 2 : 1;
    stars.setAttribute("aria-label", st + " نجوم من 3");
    for (var k = 0; k < 3; k++) stars.appendChild(U.el("span", k < st ? "on" : "", "⭐"));
    var back = U.el("button", "btn block", "ارجع إلى الكتاب"); back.type = "button";
    var stay = U.el("button", "btn block ghost", "تجوّل مرة أخرى"); stay.type = "button";
    dlg.appendChild(em); dlg.appendChild(stars); dlg.appendChild(h);
    dlg.appendChild(U.el("p", "", "زرت المحطات " + U.ar(total) + " كلها، وأجبت من المحاولة الأولى عن " + U.ar(state.firstTry) + "."));
    dlg.appendChild(back); dlg.appendChild(stay);
    ov.appendChild(dlg); document.body.appendChild(ov);
    U.sfx.win(); U.confetti(3200);
    back.focus();
    back.addEventListener("click", function () { U.backToBook(P.page); });
    stay.addEventListener("click", function () { ov.remove(); });
  }
})();
