/* Shared helpers for every page: theme from project.json (window.SITE, written by build_web.py), Arabic digits,
   sounds, recorded or device voice, confetti, toast. No sign-in, nothing sent anywhere. */
(function () {
  "use strict";
  var S = window.SITE || {};
  var ID = S.identity || {};
  var P = ID.palette || {};
  var U = (window.UI = {});

  U.$ = function (id) { return document.getElementById(id); };
  U.el = function (tag, cls, txt) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (txt != null) e.textContent = txt;
    return e;
  };
  U.param = function (name) {
    var m = new RegExp("[?&]" + name + "=([^&#]*)").exec(location.search);
    return m ? decodeURIComponent(m[1]) : null;
  };
  U.ar = function (n) { return String(n).replace(/[0-9]/g, function (d) { return "٠١٢٣٤٥٦٧٨٩"[d]; }); };
  U.ORD = ["الأول", "الثاني", "الثالث", "الرابع", "الخامس"];
  U.pathLabel = function (p) { return "المسار " + (U.ORD[p.n - 1] || U.ar(p.n)); };
  U.reduced = function () { return window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches; };
  U.shuffle = function (arr) {
    var a = arr.slice();
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  };
  U.ICON = {
    check: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
    cross: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/></svg>',
    speaker: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4z"/><path class="on" d="M16 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12"/><path class="off" d="M16.5 9.5l5 5M21.5 9.5l-5 5"/></svg>'
  };

  /* ---------- colour maths (WCAG contrast) ---------- */
  function rgb(h) {
    h = String(h || "").replace("#", "");
    if (h.length === 3) h = h.replace(/./g, "$&$&");
    var n = parseInt(h, 16);
    return isNaN(n) ? [0, 0, 0] : [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }
  function hex(c) { return "#" + c.map(function (v) { return ("0" + Math.round(Math.max(0, Math.min(255, v))).toString(16)).slice(-2); }).join(""); }
  function mix(a, b, t) { var x = rgb(a), y = rgb(b); return hex([0, 1, 2].map(function (i) { return x[i] + (y[i] - x[i]) * t; })); }
  function lum(h) {
    return rgb(h).map(function (v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); })
      .reduce(function (s, v, i) { return s + v * [0.2126, 0.7152, 0.0722][i]; }, 0);
  }
  function contrast(a, b) { var x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); }
  function rgba(h, a) { var c = rgb(h); return "rgba(" + c.join(",") + "," + a + ")"; }
  /* move fg toward black or white until it reads on bg */
  function ensure(fg, bg, min) {
    if (contrast(fg, bg) >= min) return fg;
    var to = lum(bg) > 0.4 ? "#000000" : "#ffffff";
    for (var t = 0.1; t <= 1.001; t += 0.1) { var c = mix(fg, to, t); if (contrast(c, bg) >= min) return c; }
    return to;
  }
  U.color = { mix: mix, contrast: contrast, ensure: ensure, rgba: rgba, lum: lum };

  /* ---------- theme ---------- */
  var C = {
    bg: P.bg || "#f3f7fb", surface: P.surface || "#ffffff", ink: P.ink || "#1b2430", onBg: P.text_on_bg || P.ink || "#1b2430",
    accent: P.accent || "#1f8a5b", accentInk: P.accent_ink || "#ffffff", accent2: P.accent2 || "#ff7a59",
    ok: P.ok || "#1f8a5b", bad: P.bad || "#d64545"
  };
  /* the primary colour that carries white (accent_ink) text: darkened just enough to reach 4.5:1 */
  function darkenFor(bgc, fg, min) {
    if (contrast(fg, bgc) >= min) return bgc;
    var to = lum(fg) > 0.5 ? "#000000" : "#ffffff";
    for (var t = 0.04; t <= 1.001; t += 0.04) { var c = mix(bgc, to, t); if (contrast(fg, c) >= min) return c; }
    return to;
  }
  C.accentBtn = darkenFor(C.accent, C.accentInk, 4.5);
  U.C = C;
  var F = ID.fonts || {};
  function applyTheme() {
    var r = document.documentElement.style;
    var okTint = mix(C.surface, C.ok, 0.12), badTint = mix(C.surface, C.bad, 0.12);
    var aTint = mix(C.surface, C.accent, 0.12), a2Tint = mix(C.surface, C.accent2, 0.16);
    var v = {
      "--bg": C.bg, "--surface": C.surface, "--ink": ensure(C.ink, C.surface, 7), "--on-bg": ensure(C.onBg, C.bg, 7),
      "--accent": C.accent, "--accent-btn": C.accentBtn, "--accent-ink": C.accentInk,
      "--accent2": C.accent2, "--accent2-ink": ensure(C.ink, a2Tint, 7), "--accent2-tint": a2Tint,
      "--ok": C.ok, "--bad": C.bad, "--ok-tint": okTint, "--bad-tint": badTint, "--accent-tint": aTint,
      "--line": mix(C.surface, C.ink, 0.11), "--soft": mix(C.bg, C.ink, 0.04),
      "--ok-text": ensure(C.ok, okTint, 4.5), "--bad-text": ensure(C.bad, badTint, 4.5), "--accent-text": ensure(C.accent, C.bg, 4.5),
      "--muted": ensure(mix(C.ink, C.surface, 0.3), C.bg, 4.5), "--scrim": rgba(C.ink, 0.45)
    };
    if (F.heading) v["--head"] = '"' + F.heading + '", "Segoe UI", Tahoma, system-ui, sans-serif';
    if (F.body) v["--body"] = '"' + F.body + '", "Segoe UI", Tahoma, system-ui, sans-serif';
    Object.keys(v).forEach(function (k) { r.setProperty(k, v[k]); });
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", C.bg);
  }
  applyTheme();

  /* brand chip + floating emoji decoration */
  U.brand = function () {
    document.querySelectorAll("[data-brand]").forEach(function (b) {
      b.innerHTML = "";
      var e = U.el("span", "emoji", ID.emoji || "⭐"); e.setAttribute("aria-hidden", "true");
      b.appendChild(e); b.appendChild(U.el("b", "", ID.book_title || ""));
    });
    var deco = U.$("deco");
    if (deco && !deco.children.length) {
      // two flat soft circles in the two brand colours
      [[-90, 70, 260, mix(C.bg, C.accent, 0.10)], [78, 62, 300, mix(C.bg, C.accent2, 0.12)]].forEach(function (s) {
        var i = U.el("i");
        i.style.cssText = "inset-inline-start:" + s[0] + "px;top:" + s[1] + "%;width:" + s[2] + "px;height:" + s[2] + "px;background:" + s[3];
        if (s[0] > 0) { i.style.insetInlineStart = "auto"; i.style.insetInlineEnd = "-110px"; i.style.top = "8%"; }
        deco.appendChild(i);
      });
    }
  };

  /* ---------- short sounds made in the browser (no files) ---------- */
  var actx = null, muted = false;
  try { muted = localStorage.getItem("site-muted") === "1"; } catch (e) { /* storage blocked: keep sound on */ }
  U.isMuted = function () { return muted; };
  U.setMuted = function (m) {
    muted = m;
    try { localStorage.setItem("site-muted", m ? "1" : "0"); } catch (e) { /* ignore */ }
    if (m) U.stopVoice();
  };
  function tone(freqs, dur, type, vol) {
    if (muted) return;
    try {
      actx = actx || new (window.AudioContext || window.webkitAudioContext)();
      var t = actx.currentTime;
      freqs.forEach(function (f, i) {
        var o = actx.createOscillator(), g = actx.createGain();
        o.type = type || "sine"; o.frequency.value = f;
        g.gain.setValueAtTime(0.0001, t + i * dur);
        g.gain.exponentialRampToValueAtTime(vol || 0.12, t + i * dur + 0.02);
        g.gain.exponentialRampToValueAtTime(0.0001, t + (i + 1) * dur + 0.12);
        o.connect(g); g.connect(actx.destination);
        o.start(t + i * dur); o.stop(t + (i + 1) * dur + 0.15);
      });
    } catch (e) { /* no audio: silent */ }
  }
  U.sfx = {
    right: function () { tone([660, 880], 0.09, "triangle", 0.14); },
    wrong: function () { tone([300, 220], 0.12, "sine", 0.10); },
    drop: function () { tone([520], 0.06, "triangle", 0.10); },
    win: function () { tone([523, 659, 784, 1046], 0.11, "triangle", 0.14); }
  };
  U.muteButton = function (btn) {
    if (!btn) return;
    btn.innerHTML = U.ICON.speaker;
    btn.setAttribute("aria-label", "الصوت");
    btn.setAttribute("aria-pressed", muted ? "false" : "true");
    btn.addEventListener("click", function () {
      U.setMuted(!muted);
      btn.setAttribute("aria-pressed", muted ? "false" : "true");
    });
  };

  /* ---------- voice: a recorded clip if the project has one, otherwise the device's Arabic voice ---------- */
  var player = new Audio(), arVoice = null;
  player.preload = "auto";
  function pickVoice() {
    if (!("speechSynthesis" in window)) return;
    var vs = speechSynthesis.getVoices().filter(function (v) { return /^ar/i.test(v.lang); });
    arVoice = vs[0] || null;
    document.querySelectorAll("[data-tts-only]").forEach(function (b) { b.hidden = !arVoice; });
  }
  if ("speechSynthesis" in window) { pickVoice(); speechSynthesis.onvoiceschanged = pickVoice; }
  U.canSpeak = function () { return !!arVoice; };
  U.stopVoice = function () {
    player.pause();
    if ("speechSynthesis" in window) speechSynthesis.cancel();
  };
  /* src: recorded clip (may be empty); text: what the device voice reads when there is no clip */
  U.say = function (src, text, force) {
    U.stopVoice();
    if (muted && !force) return;
    if (src) {
      player.src = src;
      var p = player.play();
      if (p && p.catch) p.catch(function () {});
    } else if (text && arVoice && force) {
      var u = new SpeechSynthesisUtterance(text);
      u.voice = arVoice; u.lang = arVoice.lang; u.rate = 0.85;
      speechSynthesis.speak(u);
    }
  };

  /* ---------- confetti (skipped when the device asks for reduced motion) ---------- */
  U.confetti = function (ms) {
    if (U.reduced()) return;
    var cv = U.el("canvas"); cv.setAttribute("aria-hidden", "true");
    cv.style.cssText = "position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:70";
    document.body.appendChild(cv);
    var dpr = Math.min(window.devicePixelRatio || 1, 2), W = innerWidth, H = innerHeight;
    cv.width = W * dpr; cv.height = H * dpr;
    var g = cv.getContext("2d"); g.scale(dpr, dpr);
    var cols = [C.accent, C.accent2, C.ok, mix(C.accent, "#ffffff", 0.4), mix(C.accent2, "#ffffff", 0.35), mix(C.accent, C.accent2, 0.5)];
    var bits = [];
    for (var i = 0; i < 140; i++) {
      bits.push({ x: W / 2 + (Math.random() - 0.5) * 80, y: H * 0.35, vx: (Math.random() - 0.5) * 13, vy: -Math.random() * 13 - 4,
        s: 6 + Math.random() * 7, r: Math.random() * 6, vr: (Math.random() - 0.5) * 0.4, c: cols[i % cols.length], round: i % 3 === 0 });
    }
    var t0 = performance.now(), dur = ms || 2600;
    (function frame(now) {
      var k = now - t0;
      g.clearRect(0, 0, W, H);
      bits.forEach(function (b) {
        b.vy += 0.32; b.vx *= 0.99; b.x += b.vx; b.y += b.vy; b.r += b.vr;
        g.save(); g.translate(b.x, b.y); g.rotate(b.r); g.globalAlpha = Math.max(0, 1 - k / dur);
        g.fillStyle = b.c;
        if (b.round) { g.beginPath(); g.arc(0, 0, b.s / 2, 0, 6.3); g.fill(); } else g.fillRect(-b.s / 2, -b.s / 4, b.s, b.s / 2);
        g.restore();
      });
      if (k < dur) requestAnimationFrame(frame); else cv.remove();
    })(t0);
  };

  /* ---------- toast ---------- */
  var toastTimer = null;
  U.toast = function (msg, ms) {
    var t = U.$("toast");
    if (!t) { t = U.el("div", "toast"); t.id = "toast"; t.setAttribute("role", "status"); document.body.appendChild(t); }
    t.textContent = msg; t.hidden = false;
    t.style.animation = "none"; void t.offsetWidth; t.style.animation = "";
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.hidden = true; }, ms || 3200);
  };

  /* back to the book: a web page cannot open a page inside the e-book, so it says which page to open */
  U.backToBook = function (pageName) {
    U.toast("ارجع إلى الكتاب وافتح صفحة «" + pageName + "».", 5200);
    try { if (window.opener) window.close(); } catch (e) { /* stay */ }
  };

  U.data = S;
  document.addEventListener("DOMContentLoaded", function () { U.brand(); });
  if (document.readyState !== "loading") U.brand();
})();
