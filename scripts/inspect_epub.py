# -*- coding: utf-8 -*-
"""Read-only inspection of an EPUB (never modifies it). Used after calibre and after Sigil.

    python -X utf8 <skill>/scripts/inspect_epub.py book/calibre/book.epub                  (calibre stage: leftovers are expected)
    python -X utf8 <skill>/scripts/inspect_epub.py book/out/book.epub --final              (book saved from Sigil: stricter)
    python -X utf8 <skill>/scripts/inspect_epub.py book/out/book.epub --final --strict     (exit code 1 when a FAIL line is printed)

It reports what the course rules care about: EPUB 3, Arabic language and right-to-left on every page,
page direction, nav, file names, missing files, manifest properties, CSS that EPUBCheck rejects, things the
calibre viewer blocks, size. With --final a page without dir="rtl" or with a leftover [[marker]] is a FAIL.
EPUBCheck remains the authority on validity: <skill>/scripts/epubcheck.ps1.
"""
import posixpath
import re
import sys
import zipfile
from pathlib import Path
from urllib.parse import unquote

from lxml import etree

NS = {"opf": "http://www.idpf.org/2007/opf", "dc": "http://purl.org/dc/elements/1.1/",
      "c": "urn:oasis:names:tc:opendocument:xmlns:container", "x": "http://www.w3.org/1999/xhtml",
      "epub": "http://www.idpf.org/2007/ops"}
XHTML = "{http://www.w3.org/1999/xhtml}"
SVG = "{http://www.w3.org/2000/svg}"
XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
JS_TYPES = ("application/javascript", "text/javascript", "application/ecmascript", "text/ecmascript")
LIMIT = 10 * 1024 * 1024
MODAL = re.compile(r"(?<![\w.$])(?:window\.)?(alert|confirm|prompt)\s*\(")

fails, warns = [], []


def fail(msg):
    fails.append(msg)
    print("  FAIL ", msg)


def warn(msg):
    warns.append(msg)
    print("  WARN ", msg)


def ok(msg):
    print("  ok   ", msg)


def local(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def check_css(text, where, folder, names, final):
    """direction / unicode-bidi (EPUBCheck CSS-001), position: fixed, and url() targets."""
    css = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    if re.search(r"(?<![-\w])direction\s*:", css) or re.search(r"(?<![-\w])unicode-bidi\s*:", css):
        fail(f"{where}: uses direction / unicode-bidi (EPUBCheck CSS-001); use the dir attribute")
    if re.search(r"position\s*:\s*fixed", css):
        warn(f"{where}: position: fixed")
    imports = re.findall(r"@import\s+(?:url\()?\s*[\"']?([^\"')\s;]+)", css)
    for raw in re.findall(r"url\(([^)]*)\)", css) + imports:
        url = raw.strip().strip("\"'").strip()
        if not url or url.startswith("#") or re.match(r"[a-z][a-z0-9+.-]*:", url, re.I):
            continue
        target = posixpath.normpath(posixpath.join(folder, unquote(url.split("#")[0].split("?")[0])))
        if target not in names:
            fail(f"{where}: url() points to a missing file: {url}")


def main(path, strict=False, final=False):
    path = Path(path)
    size = path.stat().st_size
    z = zipfile.ZipFile(path)
    names = z.namelist()
    print("==", path.name, "(final book)" if final else "(calibre stage)", "==")
    (ok if size < LIMIT else fail)(f"size {size:,} bytes ({size / 1048576:.2f} MB), limit 10 MB")
    first = z.infolist()[0]
    (ok if first.filename == "mimetype" and first.compress_type == 0 else fail)("mimetype is first and stored")
    # calibre's viewer writes the reading position into the EPUB it opens: such a file is no longer the one Sigil saved
    if "META-INF/calibre_bookmarks.txt" in names:
        (fail if final else warn)("META-INF/calibre_bookmarks.txt: calibre's viewer opened this very file and wrote into it"
                                  " (copy the book again from the file Sigil saved; open copies in the viewer)")
    elif final:
        ok("the viewer has not written into the file")

    opf_path = etree.fromstring(z.read("META-INF/container.xml")).find(".//c:rootfile", NS).get("full-path")
    base = posixpath.dirname(opf_path)
    opf = etree.fromstring(z.read(opf_path))
    version = opf.get("version")
    (ok if version and version.startswith("3") else fail)(f"package version {version}")
    title = opf.findtext(".//dc:title", namespaces=NS)
    langs = [e.text for e in opf.findall(".//dc:language", NS)]
    print("  info  title:", title, "| creator:", opf.findtext(".//dc:creator", namespaces=NS), "| language:", langs)
    (ok if langs and langs[0].lower().startswith("ar") else fail)("dc:language is Arabic")
    spine = opf.find("opf:spine", NS)
    ppd = spine.get("page-progression-direction")
    (ok if ppd == "rtl" else fail)(f"spine page-progression-direction = {ppd}")

    manifest = {}
    for item in opf.findall("opf:manifest/opf:item", NS):
        href = unquote(item.get("href"))
        full = posixpath.normpath(posixpath.join(base, href))
        manifest[full] = item
        if full not in names:
            fail(f"manifest item missing from the file: {href}")
    listed = set(manifest)
    for n in names:
        if n.endswith("/") or n == "mimetype" or n.startswith("META-INF/") or n == opf_path:
            continue
        if n not in listed:
            warn(f"file not in the manifest: {n}")
        leaf = posixpath.basename(n)
        if not re.fullmatch(r"[a-z0-9._-]+", leaf):
            (warn if final else print)(f"file name is not lowercase ASCII without spaces: {n}" if final else f"  info  file name to fix in Sigil: {n}")

    cover = [f for f, it in manifest.items() if "cover-image" in (it.get("properties") or "").split()]
    print("  info  cover image:", posixpath.basename(cover[0]) if cover else "none")

    nav_items = [f for f, it in manifest.items() if "nav" in (it.get("properties") or "").split()]
    if nav_items:
        nav = etree.fromstring(z.read(nav_items[0]))
        toc = nav.xpath('//x:nav[@epub:type="toc"]', namespaces=NS)
        entries = toc[0].xpath(".//x:a", namespaces=NS) if toc else []
        (ok if entries else fail)(f"nav document {posixpath.basename(nav_items[0])} with {len(entries)} entries")
    else:
        fail("no nav document (properties=\"nav\")")

    id_to_file = {it.get("id"): f for f, it in manifest.items()}
    order = [id_to_file.get(ref.get("idref")) for ref in spine.findall("opf:itemref", NS)]
    print("  info  spine:", " > ".join(posixpath.basename(f or "?") for f in order))

    by_type = {}
    for f, it in manifest.items():
        if f in names:
            mt = it.get("media-type")
            kind = "text+code" if mt in ("application/xhtml+xml", "text/css") + JS_TYPES else mt.split("/")[0]
            by_type[kind] = by_type.get(kind, 0) + z.getinfo(f).file_size
    print("  info  bytes by kind (uncompressed):", ", ".join(f"{k} {v:,}" for k, v in sorted(by_type.items())))

    for f, it in manifest.items():
        if f not in names:
            continue
        mt = it.get("media-type")
        leaf = posixpath.basename(f)
        folder = posixpath.dirname(f)
        if mt in JS_TYPES:
            code = z.read(f).decode("utf-8", "replace")
            # drop block comments but keep their line breaks, so the reported line numbers stay right
            code = re.sub(r"/\*.*?\*/", lambda m: chr(10) * m.group(0).count(chr(10)), code, flags=re.S)
            for i, line in enumerate(code.splitlines(), 1):
                if MODAL.search(re.sub(r"//.*$", "", line)):
                    warn(f"{leaf}:{i}: calls alert/confirm/prompt (blocked in the calibre viewer)")
            continue
        if mt == "text/css":
            check_css(z.read(f).decode("utf-8", "replace"), leaf, folder, names, final)
            continue
        if mt != "application/xhtml+xml":
            continue

        raw = z.read(f).decode("utf-8")
        try:
            doc = etree.fromstring(raw.encode("utf-8"))
        except etree.XMLSyntaxError as err:
            fail(f"{leaf}: not well-formed: {err}")
            continue
        root_lang = doc.get("lang") or doc.get(XML_LANG)
        body = doc.find("x:body", NS)
        direction = doc.get("dir") or (body.get("dir") if body is not None else None)
        if not (root_lang or "").startswith("ar"):
            fail(f"{leaf}: <html> lang is {root_lang!r}")
        if direction != "rtl":
            (fail if final else warn)(f"{leaf}: no dir=\"rtl\" on <html> or <body>" + ("" if final else " (added in Sigil)"))

        english = scripted = has_svg = has_iframe = 0
        modal_hits = []
        for el in doc.iter():
            if not isinstance(el.tag, str):
                continue                                   # comments and processing instructions
            name = local(el.tag)
            if (el.get("lang") or el.get(XML_LANG) or "").lower().startswith("en") and el is not doc:
                english += 1
            if el.tag == XHTML + "form":
                scripted += 1
            if el.tag == XHTML + "script" and (el.get("type") or "text/javascript").split(";")[0].strip().lower() in JS_TYPES + ("module",):
                scripted += 1                              # a data block such as type="application/json" does not count
            if el.tag == SVG + "svg":
                has_svg += 1
            if el.tag == XHTML + "iframe":
                has_iframe += 1
            if el.tag == XHTML + "script" and el.text and MODAL.search(el.text):
                modal_hits.append("inline script")
            if el.tag == XHTML + "style" and el.text:
                check_css(el.text, leaf + " <style>", folder, names, final)
            for attr, value in el.attrib.items():
                a = local(attr)
                if a.startswith("on") and len(a) > 2:
                    scripted += 1
                    if MODAL.search(value):
                        modal_hits.append(a + "=")
                elif a == "style":
                    check_css(value, leaf + " style=", folder, names, final)
                elif a in ("src", "href", "poster", "data") or attr == XLINK_HREF:
                    if re.match(r"[a-z][a-z0-9+.-]*:", value, re.I) or value.startswith("#") or not value.strip():
                        if value.lower().startswith("http:"):
                            warn(f"{leaf}: non-https link {value}")
                        continue
                    target = posixpath.normpath(posixpath.join(folder, unquote(value.split("#")[0].split("?")[0])))
                    if target not in names:
                        fail(f"{leaf}: points to a missing file: {value}")
        if english:
            warn(f"{leaf}: {english} elements marked lang=\"en\" (calibre copies Word's language)")
        if re.search(r'class="(?:calibre|block_|text_|table_|td_|list_)\d*"', raw):
            print(f"  info  {leaf}: still has calibre classes")
        if "calibre_pb_" in raw:
            print(f"  info  {leaf}: still has a calibre page-break leftover")
        markers = re.findall(r"\[\[[a-z]+:[a-z0-9_]+\]\]", raw)
        if markers:
            (fail if final else print)(f"{leaf}: placeholder left in the page: {markers}" if final else f"  info  {leaf}: placeholders to replace in Sigil: {markers}")
        props = set((it.get("properties") or "").split())
        # EPUBCheck: 'scripted' for a script element, a form element or an on...= handler; 'svg' for inline SVG.
        if bool(scripted) != ("scripted" in props):
            fail(f"{leaf}: script/form/handler present = {bool(scripted)}, but properties = {sorted(props) or 'none'}")
        if bool(has_svg) != ("svg" in props):
            fail(f"{leaf}: inline SVG present = {bool(has_svg)}, but properties = {sorted(props) or 'none'}")
        if modal_hits:
            warn(f"{leaf}: calls alert/confirm/prompt in {sorted(set(modal_hits))} (blocked in the calibre viewer)")
        if has_iframe:
            warn(f"{leaf}: has an iframe (the calibre viewer sandbox and EPUBCheck reject remote frames)")

    print(f"== result: {len(fails)} FAIL, {len(warns)} WARN ==")
    return 1 if (strict and fails) else 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(args[0], strict="--strict" in sys.argv, final="--final" in sys.argv))
