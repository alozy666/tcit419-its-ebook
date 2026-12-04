"""Evidence screenshots: capture an application's window (with its menus and dialogs) and log it.

Every step of the project leaves a PNG in <project>/evidence/raw/ and a row in <project>/evidence/index.csv
(UTF-8 with BOM). The documentation builder (build_doc.py) reads that file.

The capture covers the program's main window AND its open menus / dialogs / drop-down lists (Windows keeps
them as separate windows), by grabbing the screen rectangle that holds all of them.

Usage (run from the project folder, or pass --project <dir>)
  # 1. put the window at a fixed size BEFORE opening any menu or dialog
  python -X utf8 <skill>/scripts/shot.py prepare --proc WINWORD.EXE --size 1400x1000

  # 2. do the step, then capture and log it
  python -X utf8 <skill>/scripts/shot.py snap --proc WINWORD.EXE --step 12 --slug word-heading1 \
      --caption "تطبيق نمط Heading 1 على عنوان الصفحة في Word" --rubric R1

  # other targets
  ... snap --proc chrome.exe --title "<part of the tab title>" --trim 0,122,0,0 ...   (cuts Chrome's bars)
  ... snap --proc Sigil.exe --crop-title ...      (cuts the title bar, which shows the file path)
  ... snap --full ...                             (whole screen)
  ... list --proc Sigil.exe                       (show the windows that match)

  # a picture you took yourself with Win+Shift+S (it is on the clipboard), or a saved image file
  ... clip --app calibre.exe --step 15 --slug calibre-epub3 --caption "..." --rubric R1 [--file shot.png]

calibre.exe: only `snap` (reads pixels) and `clip`. The student arranges and operates calibre's window;
`prepare` and `--raise` are refused for it.

Common process names: WINWORD.EXE, calibre.exe, ebook-viewer.exe, Sigil.exe, chrome.exe, msedge.exe,
explorer.exe, POWERPNT.EXE.
"""
import argparse
import csv
import ctypes
import datetime
import os
import re
import sys
import time
from ctypes import wintypes

try:
    import win32con
    import win32gui
    import win32process
    from PIL import Image, ImageGrab
except ImportError as exc:  # pragma: no cover
    raise SystemExit("missing package (%s). Install: python -m pip install --user pywin32 Pillow" % exc.name)

FIELDS = ["id", "brief_step", "seq", "timestamp", "app", "window_title", "caption_ar", "rubric_item", "file",
          "include_in_doc", "tag"]
RUBRIC = re.compile(r"^R[1-8](;R[1-8])*$")

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # real pixels on scaled screens
except Exception:
    pass

_dwm = ctypes.windll.dwmapi
_k32 = ctypes.windll.kernel32
_u32 = ctypes.windll.user32
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                            ctypes.POINTER(wintypes.DWORD)]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]

# The student arranges and operates these windows; the tool only reads their pixels.
HANDS_OFF = ("calibre.exe",)


class Paths:
    def __init__(self, project):
        self.project = os.path.abspath(project)
        self.raw = os.path.join(self.project, "evidence", "raw")
        self.index = os.path.join(self.project, "evidence", "index.csv")


# ------------------------------------------------------------------ windows
def exe_of(hwnd):
    _tid, pid = win32process.GetWindowThreadProcessId(hwnd)
    h = _k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return "", pid
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value), pid
        return "", pid
    finally:
        _k32.CloseHandle(h)


def is_cloaked(hwnd):
    val = ctypes.c_int(0)
    _dwm.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(val), ctypes.sizeof(val))  # DWMWA_CLOAKED
    return val.value != 0


def bounds(hwnd):
    rect = wintypes.RECT()
    ok = _dwm.DwmGetWindowAttribute(wintypes.HWND(hwnd), 9, ctypes.byref(rect), ctypes.sizeof(rect))
    if ok == 0 and rect.right > rect.left:  # DWMWA_EXTENDED_FRAME_BOUNDS: without the invisible resize border
        return rect.left, rect.top, rect.right, rect.bottom
    return win32gui.GetWindowRect(hwnd)


def top_windows():
    out = []

    def cb(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and not win32gui.IsIconic(hwnd) and not is_cloaked(hwnd):
            l, t, r, b = bounds(hwnd)
            if r - l > 1 and b - t > 1:
                exe, pid = exe_of(hwnd)
                out.append({"hwnd": hwnd, "exe": exe, "pid": pid, "title": win32gui.GetWindowText(hwnd),
                            "cls": win32gui.GetClassName(hwnd), "rect": (l, t, r, b)})
        return True

    win32gui.EnumWindows(cb, None)
    return out


def find_main(proc, title, cls, pid=0):
    """The program's main window: the front-most of its large, unowned windows."""
    cands = []
    for w in top_windows():
        if w["exe"].lower() != proc.lower():
            continue
        if pid and w["pid"] != pid:
            continue
        if title and title.lower() not in w["title"].lower():
            continue
        if cls and cls.lower() != w["cls"].lower():
            continue
        if not cls and proc.lower() == "explorer.exe" and w["cls"] != "CabinetWClass":
            continue  # not the desktop or the taskbar
        if win32gui.GetWindow(w["hwnd"], win32con.GW_OWNER):
            continue  # owned windows are dialogs and pop-ups
        l, t, r, b = w["rect"]
        cands.append(((r - l) * (b - t), w))
    if not cands:
        return None
    biggest = max(c[0] for c in cands)
    for area, w in cands:  # EnumWindows goes front to back
        if area >= 0.3 * biggest:
            return w
    return cands[0][1]


def bring_to_front(hwnd):
    flags = win32con.SWP_NOMOVE | win32con.SWP_NOSIZE
    try:
        fg = win32gui.GetForegroundWindow()
        cur_tid = _k32.GetCurrentThreadId()
        fg_tid = win32process.GetWindowThreadProcessId(fg)[0] if fg else 0
        if fg and exe_of(fg)[0].lower() in HANDS_OFF:
            fg_tid = 0
        if fg_tid and fg_tid != cur_tid:
            _u32.AttachThreadInput(cur_tid, fg_tid, True)
        try:
            win32gui.BringWindowToTop(hwnd)
            win32gui.SetForegroundWindow(hwnd)
        finally:
            if fg_tid and fg_tid != cur_tid:
                _u32.AttachThreadInput(cur_tid, fg_tid, False)
    except Exception:
        pass
    try:
        win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0, flags)
        win32gui.SetWindowPos(hwnd, win32con.HWND_NOTOPMOST, 0, 0, 0, 0, flags)
    except Exception:
        pass


DESKTOP_CLASSES = ("Progman", "WorkerW")


def covered_by_other(main, wins, box):
    """True if a window of another program lies inside the rectangle that will be captured."""
    l, t, r, b = box
    ours = {w["hwnd"] for w in wins}
    inset, step = 24, 100
    if r - l <= 2 * inset or b - t <= 2 * inset:
        xs, ys = [(l + r) // 2], [(t + b) // 2]
    else:
        xs = list(range(l + inset, r - inset, step)) + [r - inset]
        ys = list(range(t + inset, b - inset, step)) + [b - inset]
    for y in ys:
        for x in xs:
            try:
                top = win32gui.WindowFromPoint((x, y))
                if not top:
                    continue
                root = win32gui.GetAncestor(top, 2)  # GA_ROOT
                if root in ours or win32gui.GetAncestor(top, 3) in ours:  # GA_ROOTOWNER
                    continue
                if win32gui.GetClassName(root) in DESKTOP_CLASSES:
                    continue
                return True
            except Exception:
                continue
    return False


def family(main):
    """The main window plus its dialogs, menus and pop-ups."""
    out = [main]
    for w in top_windows():
        if w["hwnd"] == main["hwnd"] or w["pid"] != main["pid"]:
            continue
        root = win32gui.GetAncestor(w["hwnd"], 3)  # GA_ROOTOWNER
        if root == main["hwnd"] or w["cls"] == "#32768":  # #32768 = a menu
            out.append(w)
    return out


def union(rects):
    return min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects)


def title_bar_height(hwnd):
    """Height of the title bar in pixels: the gap between the window's top and its client area, or, for
    programs that draw their own title bar (Word, Chrome, Edge), a default scaled to the screen DPI."""
    l, t, _r, _b = bounds(hwnd)
    pt = wintypes.POINT(0, 0)
    _u32.ClientToScreen(wintypes.HWND(hwnd), ctypes.byref(pt))
    gap = pt.y - t
    try:
        dpi = _u32.GetDpiForWindow(wintypes.HWND(hwnd)) or 96
    except Exception:
        dpi = 96
    if gap >= 12:
        return gap
    return round(32 * dpi / 96)


def refuse_control(proc, what):
    if proc and proc.lower() in HANDS_OFF:
        raise SystemExit("%s is not done for %s: arrange that window yourself, then run snap (without --raise), "
                         "which only reads the screen." % (what, proc))


# ------------------------------------------------------------------ log
def read_rows(P):
    if not os.path.exists(P.index):
        return []
    with open(P.index, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def same_as_earlier(P, img, rows, last=12):
    """id of a recent capture with exactly the same pixels (a snip that was not retaken), or ''."""
    data = img.tobytes()
    for row in reversed(rows[-last:]):
        try:
            with Image.open(os.path.join(P.project, row.get("file", ""))) as old:
                if old.size == img.size and old.convert("RGB").tobytes() == data:
                    return row.get("id", "")
        except Exception:
            continue
    return ""


def save_and_log(P, img, a, app, title):
    os.makedirs(P.raw, exist_ok=True)
    lo, hi = img.convert("L").getextrema()
    if lo == hi:
        print("WARNING: the capture is one flat colour (blank). Check the window and retake.")
    rows = read_rows(P)
    step = int(a.step)
    seq = 1 + sum(1 for r in rows if str(r.get("brief_step", "")).strip() == str(step))
    slug = re.sub(r"[^a-z0-9]+", "-", a.slug.lower()).strip("-") or "shot"
    base = "S%02d-%03d-%s" % (step, seq, slug)
    path = os.path.join(P.raw, base + ".png")
    suffix = ord("b")
    while os.path.exists(path):  # never overwrite an earlier capture
        path = os.path.join(P.raw, "%s-%s.png" % (base, chr(suffix)))
        suffix += 1
    rel = os.path.relpath(path, P.project).replace("\\", "/")
    row = {
        "id": os.path.splitext(os.path.basename(path))[0], "brief_step": step, "seq": seq,
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"), "app": app, "window_title": title,
        "caption_ar": a.caption.strip(), "rubric_item": a.rubric, "file": rel, "include_in_doc": a.include,
        "tag": a.tag,
    }
    new = not os.path.exists(P.index) or os.path.getsize(P.index) == 0
    # open the log BEFORE writing the picture: if it is locked (open in Excel) nothing is saved,
    # so a picture never exists without its row
    try:
        fh = open(P.index, "a", encoding="utf-8-sig" if new else "utf-8", newline="")
    except PermissionError:
        raise SystemExit("evidence/index.csv is open in another program (Excel?). Close it and retake.")
    with fh:
        img.save(path, optimize=True)
        wr = csv.DictWriter(fh, fieldnames=FIELDS)
        if new:
            wr.writeheader()
        wr.writerow(row)
    print("saved %s  (%dx%d)  id=%s" % (rel, img.width, img.height, row["id"]))


# ------------------------------------------------------------------ commands
def cmd_list(a):
    for w in top_windows():
        if a.proc and w["exe"].lower() != a.proc.lower():
            continue
        l, t, r, b = w["rect"]
        print("%-18s pid=%-6d %-30s %5dx%-5d at (%d,%d) owned=%s  %s" % (
            w["exe"], w["pid"], w["cls"][:30], r - l, b - t, l, t,
            bool(win32gui.GetWindow(w["hwnd"], win32con.GW_OWNER)), w["title"][:60]))


def cmd_prepare(a):
    refuse_control(a.proc, "prepare")
    main = find_main(a.proc, a.title, a.cls, a.pid)
    if not main:
        raise SystemExit("no window found for " + a.proc)
    w, h = (int(x) for x in a.size.lower().split("x"))
    hwnd = main["hwnd"]
    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
    time.sleep(0.2)
    win32gui.MoveWindow(hwnd, a.x, a.y, w, h, True)
    bring_to_front(hwnd)
    time.sleep(0.4)
    print("prepared", main["exe"], "->", bounds(hwnd))


def cmd_snap(a, P):
    time.sleep(a.delay)
    app, title = "screen", ""
    if a.full:
        img = ImageGrab.grab(all_screens=False)
    elif a.region:
        x, y, w, h = (int(v) for v in a.region.split(","))
        img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
    else:
        if not a.proc:
            raise SystemExit("name the program with --proc (or use --full / --region)")
        if a.raise_window:
            refuse_control(a.proc, "--raise")
        main = find_main(a.proc, a.title, a.cls, a.pid)
        if not main:
            raise SystemExit("no window found for %s (title filter: %r). See: shot.py list --proc %s"
                             % (a.proc, a.title, a.proc))
        if a.raise_window:
            bring_to_front(main["hwnd"])
            time.sleep(0.6)
        wins = [main] if a.main_only else family(main)
        raw = union([w["rect"] for w in wins])
        m = _u32.GetSystemMetrics
        vx, vy, vw, vh = m(76), m(77), m(78), m(79)  # the virtual screen
        box = (max(raw[0], vx), max(raw[1], vy), min(raw[2], vx + vw), min(raw[3], vy + vh))
        if box != raw:
            print("WARNING: the window is partly off-screen; move it fully onto the screen (or run prepare). "
                  "Capturing the visible part.")
        if a.crop_title is not None:
            cut = a.crop_title if a.crop_title > 0 else title_bar_height(main["hwnd"])
            main_top = main["rect"][1]
            box = (box[0], max(box[1], main_top + cut), box[2], box[3])
            print("title bar cut: %d px (pass --crop-title <px> to change it)" % cut)
        if a.trim:
            tl, tt, tr, tb = (int(v) for v in a.trim.split(","))
            box = (box[0] + tl, box[1] + tt, box[2] - tr, box[3] - tb)
        if box[2] - box[0] < 20 or box[3] - box[1] < 20:
            raise SystemExit("the area to capture is too small: %s" % (box,))
        if covered_by_other(main, wins, box):
            print("WARNING: another window is inside the captured area. Uncover the window "
                  "(or use --raise when no menu is open) and retake.")
        img = ImageGrab.grab(bbox=box, all_screens=True)
        app, title = main["exe"], main["title"]
        if a.crop_title is not None:
            title = ""  # the title often holds the file path
        print("windows captured: %d  region: %s" % (len(wins), box))
    save_and_log(P, img, a, app, title)


def cmd_clip(a, P):
    if a.file:
        with Image.open(a.file) as src:
            img = src.copy()
    else:
        img = ImageGrab.grabclipboard()
    if img is None or isinstance(img, list):
        raise SystemExit("no picture on the clipboard: take it with Win+Shift+S first (a copied FILE does not count), "
                         "or pass --file <image>")
    img = img.convert("RGB")
    earlier = same_as_earlier(P, img, read_rows(P))
    if earlier and not a.same_ok:
        raise SystemExit("this picture is identical to %s: the new snip was probably not taken. Take it again, "
                         "or pass --same-ok if the repeat is intended." % earlier)
    save_and_log(P, img, a, a.app, "")


def main():
    p = argparse.ArgumentParser(description="Evidence screenshots for the TCIT419 project")
    p.add_argument("--project", default=".", help="project folder (default: current folder)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def target(sp):
        sp.add_argument("--proc", default="", help="process name, e.g. Sigil.exe")
        sp.add_argument("--title", default="", help="text the window title must contain")
        sp.add_argument("--cls", default="", help="exact window class (rarely needed)")
        sp.add_argument("--pid", type=int, default=0, help="process id, when the program has two windows")

    def log_fields(sp):
        sp.add_argument("--step", "--brief-step", dest="step", required=True, type=int, choices=range(1, 19),
                        metavar="1-18", help="step of the assignment (1-18) this picture proves")
        sp.add_argument("--slug", required=True, help="short English name, e.g. sigil-add-audio")
        sp.add_argument("--caption", required=True, help="Arabic caption for the documentation file")
        sp.add_argument("--rubric", required=True, help="rubric item(s): R1 .. R8, several as R3;R7")
        sp.add_argument("--include", default="yes", choices=["yes", "no", "appendix"])
        sp.add_argument("--tag", default="", help="free label, e.g. setup, or link:path1_activity")

    sp = sub.add_parser("list", help="show the windows of a program")
    target(sp)
    sp.set_defaults(fn=lambda a, P: cmd_list(a))

    sp = sub.add_parser("prepare", help="restore, move and resize a window before capturing")
    target(sp)
    sp.add_argument("--size", default="1400x1000")
    sp.add_argument("--x", type=int, default=40)
    sp.add_argument("--y", type=int, default=20)
    sp.set_defaults(fn=lambda a, P: cmd_prepare(a))

    sp = sub.add_parser("snap", help="capture a window (with its menus and dialogs) and log it")
    target(sp)
    sp.add_argument("--full", action="store_true", help="the whole primary screen")
    sp.add_argument("--region", default="", help="x,y,w,h in screen pixels")
    sp.add_argument("--main-only", action="store_true", help="ignore dialogs and menus")
    sp.add_argument("--crop-title", nargs="?", type=int, const=0, default=None, metavar="PX",
                    help="cut the title bar (it shows file paths); a number sets its height in pixels")
    sp.add_argument("--trim", default="", help="pixels to cut: left,top,right,bottom")
    sp.add_argument("--raise", dest="raise_window", action="store_true",
                    help="bring the window to the front first (not while a menu is open)")
    sp.add_argument("--delay", type=float, default=0.8, help="seconds to wait before capturing")
    log_fields(sp)
    sp.set_defaults(fn=cmd_snap)

    sp = sub.add_parser("clip", help="save the picture on the clipboard (Win+Shift+S) or a saved image")
    sp.add_argument("--app", required=True, help="program shown in the picture, e.g. calibre.exe")
    sp.add_argument("--file", default="", help="take the picture from this image file instead of the clipboard")
    sp.add_argument("--same-ok", action="store_true", help="save even if it equals a recent capture")
    log_fields(sp)
    sp.set_defaults(fn=cmd_clip)

    a = p.parse_args()
    if hasattr(a, "rubric") and not RUBRIC.match(a.rubric.replace(" ", "")):
        raise SystemExit("--rubric must be R1 .. R8 (several: R3;R7), got %r" % a.rubric)
    if hasattr(a, "rubric"):
        a.rubric = a.rubric.replace(" ", "")
    if not os.path.isdir(a.project):
        raise SystemExit("project folder not found: " + a.project)
    a.fn(a, Paths(a.project))


if __name__ == "__main__":
    if sys.platform != "win32":
        raise SystemExit("Windows only")
    main()
