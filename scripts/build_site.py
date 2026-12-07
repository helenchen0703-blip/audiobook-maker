#!/usr/bin/env python3
"""Step 5: chapters + audio (+ optional guides) -> a self-contained player website.

Usage:
    python3 scripts/build_site.py --book book.json --chapters work/chapters \
        --audio work/audio --out site
    # with a short guide (summary / study notes) for each chapter:
    python3 scripts/build_site.py --book book.json --chapters work/chapters --audio work/audio \
        --guides work/guides --guide-audio work/guide_audio --out site

book.json (all fields optional except title):
    {
      "title": "My Book", "subtitle": "…", "author": "…", "credit": "Read by …",
      "lang": "zh-CN",
      "sections": [{"at": 0, "title": "Part One", "sub": "…"}],
      "colors": {"band": "#3b2c5e", "band2": "#2e2249", "accent": "#e6b64c"},
      "note": "Footer text"
    }

Track titles come from the chapter file names ("03 Chapter Three.txt" -> "Chapter Three").
A guide is matched to a chapter by the same file name. The site folder can be opened
directly, served by any static host (GitHub Pages, Netlify), or published elsewhere.
"""
import argparse, glob, hashlib, html, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "player", "template.html")


def duration(path):
    return round(float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--book", required=True); ap.add_argument("--chapters", required=True)
    ap.add_argument("--audio", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--guides"); ap.add_argument("--guide-audio")
    a = ap.parse_args()

    book = json.load(open(a.book))
    os.makedirs(os.path.join(a.out, "audio"), exist_ok=True)
    tracks = []
    for i, f in enumerate(sorted(glob.glob(os.path.join(a.chapters, "*.txt")))):
        name = os.path.splitext(os.path.basename(f))[0]
        title = name.split(" ", 1)[1] if " " in name and name.split(" ", 1)[0].isdigit() else name
        mp3 = os.path.join(a.audio, name + ".mp3")
        if not os.path.exists(mp3):
            sys.exit(f"missing audio for chapter '{name}': {mp3}")
        shutil.copyfile(mp3, os.path.join(a.out, "audio", f"m{i:02d}.mp3"))
        t = {"t": title, "m": duration(mp3), "g": "", "gd": 0}
        if a.guides:
            gtxt = os.path.join(a.guides, name + ".txt")
            if os.path.exists(gtxt):
                t["g"] = open(gtxt).read().strip()
                gmp3 = os.path.join(a.guide_audio or "", name + ".mp3")
                if a.guide_audio and os.path.exists(gmp3):
                    shutil.copyfile(gmp3, os.path.join(a.out, "audio", f"g{i:02d}.mp3"))
                    t["gd"] = duration(gmp3)
        tracks.append(t)
        print(f"{i:02d} {t['m']:5d}s {'+ guide ' + str(t['gd']) + 's' if t['gd'] else ''} {title}")

    if not tracks:
        sys.exit("no chapter files found")
    data = {k: book.get(k, "") for k in ("title", "subtitle", "author", "credit", "note")}
    data.update(sections=book.get("sections", []), colors=book.get("colors", {}), tracks=tracks,
                key="abook-" + hashlib.md5(book["title"].encode()).hexdigest()[:10])
    page = open(TEMPLATE).read()
    page = page.replace("<html lang=\"zh-CN\">", f"<html lang=\"{html.escape(book.get('lang', 'zh-CN'))}\">")
    page = page.replace("<title>Audiobook</title>", f"<title>{html.escape(book['title'])}</title>")
    page = page.replace("/*BOOK*/{}", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    open(os.path.join(a.out, "index.html"), "w").write(page)
    total = sum(t["m"] + t["gd"] for t in tracks)
    print(f"{len(tracks)} tracks, {total // 60} min -> {a.out}/index.html")


if __name__ == "__main__":
    main()
