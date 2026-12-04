/* The book's optional layer. Without this file every page still works: each sentence of the character has its own
   player, the three path links are always there, and each answer of a question opens its own feedback.
   With it: (1) a press on the character's line plays the recorded voice; (2) the pupil types the pretest score and
   the book lights the link of the path (the limits come from data-low / data-high on .routes); (3) opening one answer
   of a question closes the other answers.
   ASCII ONLY: calibre's viewer reads external scripts with another encoding, so any Arabic letter written here would
   show as garbage. Arabic text stays in the HTML.
   The viewer keeps ONE window for the whole book and runs this file again on every page: the handlers are bound once
   a window, and every page is prepared when it arrives. No alert/confirm/prompt, no forms, no location changes. */
(function () {
  var KEY = 'book-score';

  function ready() { return !!document.body && document.body.getAttribute('data-book') === '1'; }
  function each(list, fn) { var i; for (i = 0; i < list.length; i++) { fn(list[i]); } }
  function hasClass(el, c) { return (' ' + el.className + ' ').indexOf(' ' + c + ' ') >= 0; }
  function addClass(el, c) { if (!hasClass(el, c)) { el.className = (el.className + ' ' + c).replace(/^\s+/, ''); } }
  function dropClass(el, c) { el.className = (' ' + el.className + ' ').replace(' ' + c + ' ', ' ').replace(/^\s+|\s+$/g, ''); }

  /* ---- the character's voice */
  function quiet(except) {
    each(document.querySelectorAll('.say'), function (t) {
      var a = t.querySelector('audio');
      if (t === except || !a) { return; }
      try { a.pause(); if (a.readyState > 0) { a.currentTime = 0; } } catch (e1) {}
      dropClass(t, 'speaking');
    });
  }

  function fallback(talk) {          /* the reader refused to play from the script: show the player itself */
    dropClass(talk, 'speaking');
    addClass(talk, 'novoice');
  }

  function speak(talk) {
    var a = talk.querySelector('audio');
    var p;
    if (!a) { return; }
    quiet(talk);
    if (!a.paused) {
      try { a.pause(); a.currentTime = 0; } catch (e2) {}
      dropClass(talk, 'speaking');
      return;
    }
    addClass(talk, 'speaking');
    a.onended = function () { dropClass(talk, 'speaking'); };
    try {
      p = a.play();
      if (p && p['catch']) { p['catch'](function () { fallback(talk); }); }
    } catch (e3) { fallback(talk); }
  }

  /* ---- the score box */
  function digits(s) {
    var out = '';
    var i, c;
    s = String(s);
    for (i = 0; i < s.length; i++) {
      c = s.charCodeAt(i);
      if (c >= 48 && c <= 57) { out += s.charAt(i); }
      else if (c >= 0x660 && c <= 0x669) { out += String(c - 0x660); }
      else if (c >= 0x6F0 && c <= 0x6F9) { out += String(c - 0x6F0); }
    }
    return out;
  }

  function showPath(box, save) {
    var input = box.querySelector('input');
    var routes = document.querySelector('.routes');
    var low = routes ? parseInt(routes.getAttribute('data-low'), 10) : 25;
    var high = routes ? parseInt(routes.getAttribute('data-high'), 10) : 75;
    var raw = digits(input.value);
    var n = raw === '' ? -1 : parseInt(raw, 10);
    var which = '';
    var hint = document.querySelector('.scorehint');
    if (n > 100) { n = 100; input.value = '100'; }
    if (n >= 0) { which = n < low ? 'path1' : (n <= high ? 'path2' : 'path3'); }
    each(document.querySelectorAll('.routes [data-path]'), function (r) {
      var mine = which !== '' && r.getAttribute('data-path') === which;
      dropClass(r, 'mine');
      dropClass(r, 'dim');
      if (which !== '') { addClass(r, mine ? 'mine' : 'dim'); }
    });
    if (hint) { if (which !== '') { hint.setAttribute('hidden', 'hidden'); } else { hint.removeAttribute('hidden'); } }
    if (save) { try { window.localStorage.setItem(KEY, n >= 0 ? String(n) : ''); } catch (e4) {} }
  }

  function step(box, by) {
    var input = box.querySelector('input');
    var raw = digits(input.value);
    var n = raw === '' ? (by > 0 ? by : 0) : parseInt(raw, 10) + by;
    if (n < 0) { n = 0; }
    if (n > 100) { n = 100; }
    input.value = String(n);
    showPath(box, true);
  }

  /* ---- one answer open at a time (for readers that do not know <details name>) */
  function onToggle(d) {
    var name = d.getAttribute('name');
    if (!d.open || !name) { return; }
    each(document.querySelectorAll('details[name="' + name + '"]'), function (o) {
      if (o !== d && o.open) { o.removeAttribute('open'); }
    });
    if (d.parentNode) { addClass(d.parentNode, 'answered'); }
  }

  /* ---- one handler for every click and every typed digit */
  function onClick(e) {
    var t = e.target;
    var b, talk, sum;
    if (!ready() || !t || !t.closest) { return; }
    b = t.closest('.scorebox button');
    if (b) { step(b.closest('.scorebox'), parseInt(b.getAttribute('data-step'), 10)); return; }
    sum = t.closest('summary');
    if (sum) { setTimeout(function () { onToggle(sum.parentNode); }, 0); return; }
    if (t.closest('audio') || t.closest('a')) { return; }
    talk = t.closest('.say');
    if (talk && hasClass(talk, 'has-voice') && !hasClass(talk, 'novoice')) { speak(talk); }
  }

  function onInput(e) {
    var box = e.target && e.target.closest ? e.target.closest('.scorebox') : null;
    if (ready() && box) { showPath(box, true); }
  }

  /* ---- each page as it arrives (the viewer wipes the attributes of body with every page) */
  function initPage() {
    var body = document.body;
    var box, saved;
    if (!body || !body.firstElementChild || body.getAttribute('data-book') === '1') { return; }
    body.setAttribute('data-book', '1');
    each(document.querySelectorAll('.page'), function (p) { addClass(p, 'js'); });
    box = document.querySelector('.scorebox');
    if (box) {
      box.removeAttribute('hidden');
      each(document.querySelectorAll('.scorehint'), function (h) { h.removeAttribute('hidden'); });
      try { saved = window.localStorage.getItem(KEY); } catch (e5) { saved = null; }
      if (saved) { box.querySelector('input').value = saved; showPath(box, false); }
    }
  }

  if (!window.__bookBound) {
    window.__bookBound = true;
    document.addEventListener('click', onClick, false);
    document.addEventListener('input', onInput, false);
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', initPage, false); }
  initPage();
  setTimeout(initPage, 300);
})();
