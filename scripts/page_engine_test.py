# -*- coding: utf-8 -*-
"""Paint one page of the book in calibre's own browser engine and save it screen by screen (no window is opened).

    python -X utf8 <skill>/scripts/page_engine_test.py <page.xhtml> <output folder> <name> [width] [height] [viewer] [flow] [nojs] [open]

Run it with ordinary Python: it finds calibre-debug.exe (Program Files, Program Files (x86), the registry's App Paths,
the PATH, or --calibre-debug <exe>) and runs itself inside calibre. calibre's own settings are not touched: the engine
runs with a throwaway settings folder in %TEMP% (or --profile <dir>).

The page is loaded off-screen in Qt WebEngine, the engine behind calibre's e-book viewer; calibre itself is not started.
  paged (default)  the page is cut into screens side by side, as the viewer's paged mode does (CSS columns one screen
                   wide); one picture a screen: <name>-paged-NN.png. Shows where a block is torn between two screens.
  viewer           the width and height are those of the viewer's page area (its window less the title bar and the
                   20px margins): the columns are counted and sized as the viewer does (one for every 35 rem of width,
                   40px between them), one picture a turn of the page. A window of 1400x1000 is "1346 921 viewer".
  flow             the page scrolls down; one picture a screen: <name>-flow-NN.png
  nojs             JavaScript off, as in Sigil's preview and in readers that block scripts
  open             every <details> opened before the pictures (to see the answers and the feedback)
A report (<name>-report.json) lists the size, the pictures that did not load, the fonts and every link.

What the viewer's window does and a normal browser does not (seen in the viewer itself), and that this test copies:
  - the viewer shows a page in quirks mode: a table there does not take the size of the text around it. The test adds
    the browser's quirks rule for tables before the book's own styles, so a table that forgets
    `table { font-size: 1em; line-height: inherit; ... }` is painted as the viewer paints it.
  - the viewer rewrites the styles when it opens a book: a page break becomes a break of its columns ("breaks" in the
    report counts them; a negative number: they could not be read).
Not covered: the viewer's own window, its margins and its font-size setting. Look at those in the viewer itself
(on a COPY of the book: apps.ps1 -App viewer).
"""
import json
import os
import sys

try:
    from calibre.gui2 import must_use_qt      # present only when running inside calibre-debug.exe
    INSIDE = True
except ImportError:
    INSIDE = False


# ---------------------------------------------------------------- outside calibre: find calibre-debug.exe and hand over
def find_calibre_debug():
    names = []
    for var in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            names.append(os.path.join(base, "Calibre2", "calibre-debug.exe"))
            names.append(os.path.join(base, "Programs", "Calibre2", "calibre-debug.exe"))
    try:
        import winreg
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for key in (r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\calibre.exe",
                        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths\calibre.exe"):
                try:
                    with winreg.OpenKey(hive, key) as k:
                        exe = winreg.QueryValue(k, None).strip('"')
                        names.append(os.path.join(os.path.dirname(exe), "calibre-debug.exe"))
                except OSError:
                    pass
    except ImportError:
        pass
    import shutil
    on_path = shutil.which("calibre-debug")
    if on_path:
        names.append(on_path)
    for n in names:
        if os.path.isfile(n):
            return n
    return None


def hand_over():
    import subprocess
    import tempfile
    args = sys.argv[1:]
    exe = profile = None
    if "--calibre-debug" in args:
        i = args.index("--calibre-debug")
        exe = args[i + 1]
        del args[i:i + 2]
    if "--profile" in args:
        i = args.index("--profile")
        profile = args[i + 1]
        del args[i:i + 2]
    if len(args) < 3:
        print(__doc__)
        sys.exit(2)
    exe = exe or find_calibre_debug()
    if not exe:
        sys.exit("calibre-debug.exe was not found. Install calibre (https://calibre-ebook.com/download) or pass --calibre-debug <exe>.")
    env = dict(os.environ)
    env["CALIBRE_CONFIG_DIRECTORY"] = profile or os.path.join(tempfile.gettempdir(), "tcit419-calibre-engine")
    os.makedirs(env["CALIBRE_CONFIG_DIRECTORY"], exist_ok=True)
    # absolute paths: calibre-debug may start in another folder
    args = [os.path.abspath(args[0]), os.path.abspath(args[1])] + args[2:]
    sys.exit(subprocess.call([exe, os.path.abspath(__file__)] + args, env=env))


if not INSIDE:
    if __name__ == "__main__":
        hand_over()
    sys.exit(0)

# ---------------------------------------------------------------- inside calibre-debug.exe
must_use_qt(headless=True)

from qt.core import QEventLoop, QTimer, QUrl  # noqa: E402
from qt.webengine import QWebEnginePage, QWebEngineSettings, QWebEngineView  # noqa: E402

args = [a for a in sys.argv[1:] if not a.endswith("page_engine_test.py")]
PAGE, OUT, NAME = args[0], args[1], args[2]
nums = [int(a) for a in args[3:] if a.isdigit()]
WIDTH = nums[0] if nums else 950
HEIGHT = nums[1] if len(nums) > 1 else 1000
FLOW, NOJS, OPEN, VIEWER = "flow" in args, "nojs" in args, "open" in args, "viewer" in args
MAX_SHOTS = 40
os.makedirs(OUT, exist_ok=True)

page = QWebEnginePage()
view = QWebEngineView()
view.setPage(page)
view.resize(WIDTH, HEIGHT)
view.show()
page.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
if NOJS:
    page.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, False)


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def js(code):
    loop, box = QEventLoop(), []
    page.runJavaScript(code, lambda v: (box.append(v), loop.quit()))
    QTimer.singleShot(8000, loop.quit)
    loop.exec()
    return box[0] if box else None


def load():
    loop = QEventLoop()
    page.loadFinished.connect(lambda ok: loop.quit())
    page.load(QUrl.fromLocalFile(os.path.abspath(PAGE)))
    QTimer.singleShot(15000, loop.quit)
    loop.exec()
    wait(1500)


load()
if NOJS:      # the engine still runs what the test injects; only the page's own scripts are off
    page.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
raw = js("""(function () {
  var fonts = [];
  try { document.fonts.forEach(function (f) { fonts.push(f.family.replace(/"/g, '') + ' ' + f.weight + ': ' + f.status); }); } catch (e) {}
  return JSON.stringify({
    width: document.documentElement.clientWidth,
    height: document.documentElement.scrollHeight,
    overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    images: Array.from(document.images).map(function (i) { return [i.getAttribute('src'), i.complete && i.naturalWidth > 0]; }),
    links: Array.from(document.querySelectorAll('a[href]')).map(function (a) { return a.getAttribute('href'); }),
    fonts: fonts,
    scripted: !!document.querySelector('.page.js'),
    screens: document.querySelectorAll('.screen').length
  });
})()""")
report = json.loads(raw) if raw else {"images": [], "links": [], "height": 0, "overflowX": 0, "fonts": [], "scripted": None, "screens": 0}
report["mode"] = "flow" if FLOW else ("viewer" if VIEWER else "paged")
js("""(function () {
  var st = document.createElementNS('http://www.w3.org/1999/xhtml', 'style');
  st.textContent = 'table { font-size: medium; line-height: normal; font-weight: normal; font-style: normal; text-align: start; white-space: normal; }';
  document.head.insertBefore(st, document.head.firstChild);
})()""")
# the viewer rewrites the book's styles when it opens it: a page break becomes a break of its own columns
report["breaks"] = js("""(function () {
  var n = 0;
  function walk(r) {
    if (r.cssRules) { Array.from(r.cssRules).forEach(walk); }
    if (!r.style) { return; }
    ['breakBefore', 'breakAfter'].forEach(function (k) {
      if (['page', 'always', 'left', 'right'].indexOf(r.style[k]) >= 0) { r.style[k] = 'column'; n += 1; }
    });
  }
  Array.from(document.styleSheets).forEach(function (ss) { try { Array.from(ss.cssRules).forEach(walk); } catch (e) { n = -1000; } });
  return n;
})()""")
wait(300)
if OPEN:
    js("Array.from(document.querySelectorAll('details')).forEach(function (d) { d.setAttribute('open', 'open'); })")
    wait(300)

if not FLOW:
    cols, gap, col = 1, 0, WIDTH
    if VIEWER:                      # as read_book.paged_mode.layout() of the viewer does it
        cols, gap = max(1, min(WIDTH // (35 * 16), 20)), 40
        if cols > 1:
            over = (WIDTH + gap) % cols
            gap += cols - over if over else 0
            col = (WIDTH + gap) // cols - gap
    turn = (col + gap) * cols
    report["columns"], report["column"], report["gap"] = cols, col, gap
    js("""(function () {
      var W = %d, H = %d, C = %d, G = %d, b = document.body, h = document.documentElement;
      h.style.height = H + 'px'; h.style.overflow = 'hidden';
      b.style.width = W + 'px'; b.style.height = H + 'px'; b.style.maxHeight = H + 'px'; b.style.margin = '0'; b.style.padding = '0';
      b.style.columnWidth = C + 'px'; b.style.columnGap = G + 'px'; b.style.columnFill = 'auto';
      b.style.boxSizing = 'content-box'; b.style.overflowWrap = 'break-word';
    })()""" % (WIDTH, HEIGHT, col, gap))
    wait(900)
    total = js("Math.ceil((document.documentElement.scrollWidth + %d) / %d)" % (gap, turn)) or 1
    report["pictures"] = total
    for i in range(min(total, MAX_SHOTS)):
        js("document.documentElement.scrollLeft = -%d" % (i * turn))        # a right-to-left page runs to the left
        wait(350)
        view.grab().save(os.path.join(OUT, "%s-%s-%02d.png" % (NAME, report["mode"], i + 1)))
else:
    total = -(-report["height"] // HEIGHT)
    report["pictures"] = total
    for i in range(min(total, MAX_SHOTS)):
        js("window.scrollTo(0, %d)" % (i * HEIGHT))
        wait(350)
        view.grab().save(os.path.join(OUT, "%s-flow-%02d.png" % (NAME, i + 1)))

with open(os.path.join(OUT, NAME + "-report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
missing = [s for s, ok in report["images"] if not ok]
not_loaded = [f for f in report["fonts"] if not f.endswith("loaded")]
print("%s %s %dx%d: %d pictures for %d screens, %d images (%d missing), %d fonts (%d not loaded), script %s, %d links"
      % (NAME, report["mode"], WIDTH, HEIGHT, report["pictures"], report["screens"], len(report["images"]), len(missing),
         len(report["fonts"]), len(not_loaded), report["scripted"], len(report["links"])))
