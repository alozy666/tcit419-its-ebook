"""Render Arabic text cards as transparent PNGs (MyWebAR's Text tool cannot show Arabic) and the MyWebAR cover.

Usage:
  python -X utf8 make_cards.py --project . --cards cards.json --out media/webar/cards
  python -X utf8 make_cards.py --project . --cover --out media/webar      (648x378 cover from identity)

cards.json: [{"id": "banner", "text": "ركّب نبتتك", "kind": "banner"},
             {"id": "step1", "text": "١. اضغط على الجذر", "kind": "card"},
             {"id": "btn_quiz", "text": "التقييم", "kind": "button", "emoji": "✅"}]
kinds: banner (1200x360) · card (1000x360) · label (700x220) · button (700x260). Optional "w","h","sub" (second line).
Colours come from project.json identity.palette; font = IBM Plex Sans Arabic / Tajawal from <project>/tools/fonts (else Google Fonts).
--cards is looked up as given, then inside the project folder.
Uses headless Chrome or Edge.
"""
import argparse
import html
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SIZES = {"banner": (1200, 360), "card": (1000, 360), "label": (700, 220), "button": (700, 260)}


def find_browser():
    for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]:
        if Path(p).exists():
            return p
    for name in ("chrome", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    sys.exit("Chrome or Edge not found")


def font_css(project):
    fdir = project / "tools" / "fonts"
    fonts = sorted(fdir.glob("IBMPlexSansArabic*Bold*.ttf")) or sorted(fdir.glob("Tajawal*Bold*.ttf"))
    if fonts:
        return f"@font-face{{font-family:'Card';src:url('{fonts[0].resolve().as_uri()}');}}", "'Card'"
    return "@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@700&display=block');", "'IBM Plex Sans Arabic'"


def page(card, pal, fcss, fam, w, h):
    kind = card.get("kind", "card")
    bg = {"banner": pal["accent"], "button": pal.get("accent2", pal["accent"])}.get(kind, pal["surface"])
    ink = pal.get("accent_ink", "#FFFFFF") if kind in ("banner", "button") else pal["ink"]
    edge = pal.get("accent2", pal["accent"]) if kind in ("card", "label") else "rgba(255,255,255,.35)"
    size = card.get("font", {"banner": 120, "card": 84, "label": 80, "button": 92}[kind])
    emoji = f"<span class='e'>{html.escape(card['emoji'])}</span>" if card.get("emoji") else ""
    sub = f"<div class='s'>{html.escape(card['sub'])}</div>" if card.get("sub") else ""
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>
{fcss}
html,body{{margin:0;background:transparent;}}
.c{{box-sizing:border-box;width:{w}px;height:{h}px;border-radius:{min(h // 4, 60)}px;background:{bg};color:{ink};
font-family:{fam},'Segoe UI',sans-serif;font-weight:700;display:flex;flex-direction:column;align-items:center;justify-content:center;
border-top:18px solid {edge};box-shadow:0 10px 24px rgba(20,40,60,.18);text-align:center;padding:0 40px;line-height:1.35}}
html,body{{padding:0 0 30px}}
.t{{font-size:{size}px;display:flex;gap:28px;align-items:center}} .e{{font-size:{int(size * 0.9)}px}}
.s{{font-size:{int(size * 0.5)}px;opacity:.85;margin-top:6px}}
</style></head><body><div class="c"><div class="t">{emoji}<span>{html.escape(card['text'])}</span></div>{sub}</div></body></html>"""


def shoot(browser, html_text, out, w, h, tmp):
    src = tmp / (out.stem + ".html")
    src.write_text(html_text, encoding="utf-8")
    h = h + 30 if out.stem != "cover" else h  # room for the soft shadow
    subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={w},{h}",
                    "--default-background-color=00000000", "--virtual-time-budget=4000",
                    f"--screenshot={out.resolve()}", src.resolve().as_uri()], check=True, capture_output=True, timeout=60)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=".")
    ap.add_argument("--cards")
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    project = Path(a.project)
    data = json.loads((project / "project.json").read_text(encoding="utf-8"))
    pal = data["identity"]["palette"]
    out_dir = project / a.out
    out_dir.mkdir(parents=True, exist_ok=True)
    browser = find_browser()
    fcss, fam = font_css(project)
    made = []
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        if a.cover:
            card = {"id": "cover", "kind": "banner", "text": data["identity"]["book_title"],
                    "sub": data["goal"]["activity"]["title"], "emoji": data["identity"].get("emoji", ""), "font": 64}
            p = out_dir / "cover.png"
            shoot(browser, page(card, pal, fcss, fam, 648, 378), p, 648, 378, tmp)
            from PIL import Image  # MyWebAR wants a JPG cover
            im = Image.open(p).convert("RGBA")
            flat = Image.new("RGB", im.size, pal["bg"])
            flat.paste(im, mask=im.split()[3])
            jpg = out_dir / "cover.jpg"
            flat.save(jpg, quality=90)
            made += [p, jpg]
        if a.cards:
            cp = Path(a.cards) if Path(a.cards).exists() else project / a.cards
            for card in json.loads(cp.read_text(encoding="utf-8-sig")):
                w, h = card.get("w", SIZES[card.get("kind", "card")][0]), card.get("h", SIZES[card.get("kind", "card")][1])
                p = out_dir / f"{card['id']}.png"
                shoot(browser, page(card, pal, fcss, fam, w, h), p, w, h, tmp)
                made.append(p)
    bad = [p for p in made if not p.exists() or p.stat().st_size < 1000]
    for p in made:
        print(p, f"{p.stat().st_size // 1024} KB" if p.exists() else "MISSING")
    if bad:
        sys.exit("problems: " + ", ".join(str(b) for b in bad))
    print("OK  (look at the PNGs before uploading)")


if __name__ == "__main__":
    main()
