# -*- coding: utf-8 -*-
"""Voice lines of the book: from ONE phone recording to one small MP3 per line.

The lines are in project.json -> voice.lines ([{"id": "hello", "text": "..."}]). The student records all of them in
one go on the phone, in order, with a pause of about 2 seconds between lines. This script cuts the recording on
the silences and writes <project>/audio/<id>.mp3 (mono, 24 kHz, 48 kbps, loudness normalised).

    python -X utf8 <skill>/scripts/voice.py --project <dir> list
        print the script to read, with the recording instructions
    python -X utf8 <skill>/scripts/voice.py --project <dir> cut --in media/voice.m4a [--lines] [--force]
        [--noise -35] [--min-silence 1.0] [--pad 0.15]
        cut the recording; refuses (and lists what it found) when the number of pieces is not the number of lines
    python -X utf8 <skill>/scripts/voice.py --project <dir> eleven --voice <voice_id> [--model eleven_multilingual_v2]
        [--only id1,id2] [--force]
        optional: generate each line with the ElevenLabs text-to-speech API. The key is read from the environment
        variable EL_KEY only (never printed or stored). It uses the student's own ElevenLabs credits.

ffmpeg is taken from PATH or from <project>/tools/ffmpeg (setup_tools.ps1 -Ffmpeg).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

SAMPLE_RATE, BITRATE = 24000, "48k"
LOUDNORM = "loudnorm=I=-16:TP=-1.5:LRA=11"
MIN_PIECE = 0.25          # seconds: shorter sounds (a click, a breath) are not a line
ID_OK = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


# ------------------------------------------------------------------ project
def load_lines(project):
    pj = project / "project.json"
    if not pj.exists():
        raise SystemExit("project.json not found in " + str(project))
    data = json.loads(pj.read_text(encoding="utf-8"))
    lines = (data.get("voice") or {}).get("lines") or []
    problems = []
    seen = set()
    for i, ln in enumerate(lines, 1):
        lid, text = str(ln.get("id", "")), str(ln.get("text", "")).strip()
        if not ID_OK.match(lid):
            problems.append("line %d: id %r must be lowercase English letters, digits, - or _" % (i, lid))
        if lid in seen:
            problems.append("line %d: id %r is used twice" % (i, lid))
        seen.add(lid)
        if not text:
            problems.append("line %d (%s): the text is empty" % (i, lid))
    if not lines:
        problems.append("project.json has no voice.lines")
    if problems:
        raise SystemExit("\n".join("%d. %s" % (k, p) for k, p in enumerate(problems, 1)))
    return lines


def find_ffmpeg(project, name="ffmpeg"):
    exe = shutil.which(name)
    if exe:
        return exe
    local = project / "tools" / "ffmpeg"
    if local.is_dir():
        for p in local.rglob(name + ".exe"):
            return str(p)
    raise SystemExit("%s not found: install it on PATH, or run setup_tools.ps1 -Ffmpeg" % name)


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def duration_of(ffmpeg, path):
    out = run([ffmpeg, "-hide_banner", "-i", str(path)]).stderr
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", out)
    if not m:
        raise SystemExit("could not read the length of " + str(path))
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def encode(ffmpeg, src, dst, start=None, end=None):
    """One clip: cut (optional), loudness normalise, mono 24 kHz 48 kbps MP3."""
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
    if start is not None:
        cmd += ["-ss", "%.3f" % start, "-to", "%.3f" % end]
    cmd += ["-i", str(src), "-af", LOUDNORM, "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "libmp3lame",
            "-b:a", BITRATE, str(dst)]
    r = run(cmd)
    if r.returncode != 0:
        raise SystemExit("ffmpeg failed on %s:\n%s" % (dst.name, r.stderr[-800:]))


# ------------------------------------------------------------------ list
def cmd_list(a, project):
    lines = load_lines(project)
    print("اقرأ الجمل التالية بالترتيب في تسجيل واحد على هاتفك (تطبيق المسجّل):")
    print("- في غرفة هادئة، والهاتف على بعد شبر من فمك.")
    print("- اسكت ثانيتين تقريباً بين كل جملة والتي بعدها، ولا تسكت داخل الجملة أكثر من نصف ثانية.")
    print("- إن أخطأت في جملة: اسكت ثانيتين ثم أعد التسجيل كله من جديد (لا تكرر الجملة وحدها).")
    print("- انقل الملف إلى مجلد media في المشروع، ثم: voice.py cut --in media/<الملف>")
    print()
    for i, ln in enumerate(lines, 1):
        print("%2d. [%s]  %s" % (i, ln["id"], ln["text"]))
    print()
    print("%d lines. Read them in this order, with a ~2 s pause between lines." % len(lines))


# ------------------------------------------------------------------ cut
def speech_pieces(ffmpeg, src, noise_db, min_silence):
    """[(start, end)] of the sounding parts, from ffmpeg's silencedetect."""
    total = duration_of(ffmpeg, src)
    # every silence of 0.2 s or more is found; the long ones (>= min_silence) separate lines, and short ones count
    # only at the very start and end of the recording (they are trimmed away)
    r = run([ffmpeg, "-hide_banner", "-nostats", "-i", str(src), "-af",
             "silencedetect=noise=%sdB:d=0.2" % noise_db, "-f", "null", "-"])
    silences, start = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start:\s*(-?\d+(?:\.\d+)?)", line)
        if m:
            start = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end:\s*(\d+(?:\.\d+)?)", line)
        if m and start is not None:
            silences.append((start, float(m.group(1))))
            start = None
    if start is not None:
        silences.append((start, total))  # the recording ends in silence
    edge = 0.05
    silences = [(s, e) for s, e in silences if e - s >= min_silence or s <= edge or e >= total - edge]
    pieces, pos = [], 0.0
    for s, e in silences:
        if s - pos > 0:
            pieces.append((pos, s))
        pos = e
    if total - pos > 0:
        pieces.append((pos, total))
    return [(s, e) for s, e in pieces if e - s >= MIN_PIECE], total


def cmd_cut(a, project):
    lines = load_lines(project)
    src = Path(a.input)
    if not src.is_absolute():
        src = (project / src) if (project / src).exists() else Path.cwd() / src
    if not src.exists():
        raise SystemExit("recording not found: " + str(src))
    ffmpeg = find_ffmpeg(project)
    pieces, total = speech_pieces(ffmpeg, src, a.noise, a.min_silence)
    if len(pieces) != len(lines):
        print("The recording (%.1f s) has %d sounding pieces, but project.json has %d lines." % (total, len(pieces), len(lines)))
        print("Pieces found (start - end, seconds):")
        for i, (s, e) in enumerate(pieces, 1):
            print("  %2d. %7.2f - %7.2f  (%.2f s)" % (i, s, e, e - s))
        print("Nothing was written. Re-record with a clear ~2 s pause between lines and no long pause inside a line,")
        print("or adjust: --min-silence (now %.2f s; larger if lines were split) --noise (now %s dB; e.g. -30 in a noisy room)."
              % (a.min_silence, a.noise))
        sys.exit(1)
    out_dir = project / "audio"
    out_dir.mkdir(parents=True, exist_ok=True)
    existing = [ln["id"] for ln in lines if (out_dir / (ln["id"] + ".mp3")).exists()]
    if existing and not a.force:
        raise SystemExit("these clips already exist in audio/: %s\nPass --force to replace them." % ", ".join(existing))
    rows = []
    for ln, (s, e) in zip(lines, pieces):
        start, end = max(0.0, s - a.pad), min(total, e + a.pad)
        dst = out_dir / (ln["id"] + ".mp3")
        encode(ffmpeg, src, dst, start, end)
        rows.append((ln["id"], duration_of(ffmpeg, dst), dst.stat().st_size, ln["text"]))
    print_table(rows)


def print_table(rows):
    print("%-18s %8s %8s  %s" % ("id", "seconds", "KB", "text"))
    for lid, sec, size, text in rows:
        print("%-18s %8.2f %8.1f  %s" % (lid, sec, size / 1024, text[:50]))
    print("OK: %d clips in audio/ (mono, %d Hz, %s, loudness -16 LUFS)" % (len(rows), SAMPLE_RATE, BITRATE))


# ------------------------------------------------------------------ ElevenLabs (optional)
def cmd_eleven(a, project):
    key = os.environ.get("EL_KEY", "").strip()
    if not key:
        raise SystemExit("set the environment variable EL_KEY to your ElevenLabs API key first (it is never printed)")
    lines = load_lines(project)
    if a.only:
        want = {x.strip() for x in a.only.split(",") if x.strip()}
        unknown = want - {ln["id"] for ln in lines}
        if unknown:
            raise SystemExit("unknown line id(s): " + ", ".join(sorted(unknown)))
        lines = [ln for ln in lines if ln["id"] in want]
    out_dir = project / "audio"
    raw_dir = project / "media" / "voice_raw"
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    try:
        ffmpeg = find_ffmpeg(project)
    except SystemExit:
        ffmpeg = None
        print("ffmpeg not found: the clips are saved as ElevenLabs sends them (not re-encoded or normalised).")
    rows = []
    for ln in lines:
        dst = out_dir / (ln["id"] + ".mp3")
        if dst.exists() and not a.force:
            print("skip %s (already in audio/; --force to regenerate)" % ln["id"])
            continue
        url = "https://api.elevenlabs.io/v1/text-to-speech/%s?output_format=mp3_44100_128" % urllib.request.quote(a.voice, safe="")
        body = json.dumps({"text": ln["text"], "model_id": a.model}).encode("utf-8")
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                audio = resp.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300].replace(key, "***")
            raise SystemExit("ElevenLabs refused line %s: HTTP %d %s" % (ln["id"], exc.code, detail))
        except urllib.error.URLError as exc:
            raise SystemExit("could not reach ElevenLabs: %s" % exc.reason)
        raw = raw_dir / (ln["id"] + ".mp3")
        raw.write_bytes(audio)
        if ffmpeg:
            encode(ffmpeg, raw, dst)
            sec = duration_of(ffmpeg, dst)
        else:
            shutil.copyfile(raw, dst)
            sec = 0.0
        rows.append((ln["id"], sec, dst.stat().st_size, ln["text"]))
    if rows:
        print_table(rows)
    else:
        print("OK: nothing to generate")


def main():
    p = argparse.ArgumentParser(description="Voice lines: cut one recording into clips, or generate them")
    p.add_argument("--project", default=".", help="project folder (default: current folder)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("list", help="print the script to read")
    sp.set_defaults(fn=cmd_list)
    sp = sub.add_parser("cut", help="cut one recording into one MP3 per line")
    sp.add_argument("--in", dest="input", required=True, help="the recording (.m4a, .mp3, .wav ...)")
    sp.add_argument("--lines", action="store_true", help="cut by project.json voice.lines (the default)")
    sp.add_argument("--noise", type=float, default=-35, help="silence threshold in dB (default -35)")
    sp.add_argument("--min-silence", type=float, default=1.0, help="shortest pause between lines, seconds (default 1.0)")
    sp.add_argument("--pad", type=float, default=0.15, help="seconds of air kept before and after each line")
    sp.add_argument("--force", action="store_true", help="replace clips that already exist")
    sp.set_defaults(fn=cmd_cut)
    sp = sub.add_parser("eleven", help="optional: generate the lines with ElevenLabs (env EL_KEY)")
    sp.add_argument("--voice", required=True, help="ElevenLabs voice id")
    sp.add_argument("--model", default="eleven_multilingual_v2")
    sp.add_argument("--only", default="", help="comma-separated line ids")
    sp.add_argument("--force", action="store_true", help="regenerate clips that already exist")
    sp.set_defaults(fn=cmd_eleven)
    a = p.parse_args()
    project = Path(a.project).resolve()
    if not project.is_dir():
        raise SystemExit("project folder not found: " + str(project))
    a.fn(a, project)


if __name__ == "__main__":
    main()
