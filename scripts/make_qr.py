# -*- coding: utf-8 -*-
"""A QR code picture for a link (for the book, the lesson plan or a printed card).

    python -X utf8 scripts/make_qr.py --url <https://...> --out <file.png> [--project <dir>] [--scale 24]

Black on white, error correction M, a quiet border of 4 modules. The picture is then read back: the centre of every
module is sampled from the PNG and compared with the code Segno makes for the same link, so a picture that does not
carry the link stops here. A relative --out is taken inside --project (default: the current folder).
Packages: segno, Pillow.
"""
import argparse
import sys
from pathlib import Path

import segno
from PIL import Image

BORDER = 4


def draw(url, out, scale):
    qr = segno.make(url, error="m", micro=False)
    out.parent.mkdir(parents=True, exist_ok=True)
    qr.save(str(out), scale=scale, border=BORDER, dark="#000000", light="#ffffff")
    im = Image.open(out).convert("L")
    rows = [list(r) for r in qr.matrix]
    n = len(rows)
    problems = []
    if im.size != ((n + 2 * BORDER) * scale,) * 2:
        problems.append(f"مقاس الصورة {im.size} لا يطابق {n} وحدة")
    bad = 0
    for y in range(n):
        for x in range(n):
            px = im.getpixel(((x + BORDER) * scale + scale // 2, (y + BORDER) * scale + scale // 2))
            if (px < 128) != bool(rows[y][x]):
                bad += 1
    if bad:
        problems.append(f"{bad} وحدة في الصورة لا تطابق الرمز")
    return qr, n, im.size, problems


def main():
    ap = argparse.ArgumentParser(description="Make a QR code PNG for a link and check it")
    ap.add_argument("--url", required=True)
    ap.add_argument("--out", required=True, help="PNG file (relative = inside --project)")
    ap.add_argument("--project", default=".")
    ap.add_argument("--scale", type=int, default=24, help="pixels per module (default 24)")
    args = ap.parse_args()
    problems = []
    if not args.url.lower().startswith(("http://", "https://")):
        problems.append("الرابط يجب أن يبدأ بـ https://")
    if "USERNAME" in args.url:
        problems.append("الرابط ما زال فيه USERNAME من المثال")
    if not args.out.lower().endswith(".png"):
        problems.append("ملف الناتج يجب أن يكون .png")
    if args.scale < 4:
        problems.append("--scale أقل من 4 بكسل للوحدة لا يُقرأ مطبوعاً")
    if problems:
        for i, p in enumerate(problems, 1):
            print(f"{i}. {p}")
        return 1
    out = Path(args.out)
    if not out.is_absolute():
        out = Path(args.project).resolve() / out
    qr, n, size, problems = draw(args.url, out, args.scale)
    print(f"{out}  {size[0]}x{size[1]} px، الإصدار {qr.version}، {n}x{n} وحدة")
    if problems:
        for i, p in enumerate(problems, 1):
            print(f"{i}. {p}")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
