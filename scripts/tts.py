#!/usr/bin/env python3
"""Step 4: every .txt in a folder -> one MP3 each (same name).

Two engines:
  edge  Microsoft neural voices through the edge-tts package (natural, needs internet;
        the text is sent to Microsoft). pip install edge-tts
  say   macOS built-in voices (offline, nothing leaves your Mac; more robotic).

Long texts are cut into ~1500-character pieces, each piece is retried on network
errors, and finished pieces are cached, so an interrupted run just picks up again.

Usage:
    python3 scripts/tts.py work/chapters work/audio --voice zh-CN-XiaoxiaoNeural
    python3 scripts/tts.py work/chapters work/audio --voice en-US-AndrewNeural
    python3 scripts/tts.py work/chapters work/audio --engine say --voice Tingting
    edge-tts --list-voices        # all edge voices;   say -v '?'   # all macOS voices
"""
import argparse, asyncio, glob, os, shutil, subprocess, sys

MAX = 1500


def chunks(text):
    pieces = []
    for para in [p for p in text.split("\n") if p.strip()]:
        while len(para) > MAX:
            cut = max(para.rfind("。", 0, MAX), para.rfind(". ", 0, MAX), para.rfind("！", 0, MAX),
                      para.rfind("？", 0, MAX)) + 1 or MAX
            pieces.append(para[:cut]); para = para[cut:].lstrip()
        if para:
            pieces.append(para)
    out, cur = [], ""
    for p in pieces:
        if cur and len(cur) + len(p) + 1 > MAX:
            out.append(cur); cur = ""
        cur += p + "\n"
    if cur.strip():
        out.append(cur)
    return out


async def edge_piece(text, voice, rate, path, sem):
    import edge_tts
    async with sem:
        for attempt in range(8):
            try:
                await edge_tts.Communicate(text, voice, rate=rate).save(path + ".tmp")
                os.replace(path + ".tmp", path); return
            except Exception as e:
                print(f"    retry {os.path.basename(path)} ({attempt + 1}): {str(e)[:70]}", flush=True)
                await asyncio.sleep(3 * (attempt + 1))
    raise RuntimeError("gave up on " + path)


def say_piece(text, voice, rate, path):
    aiff = path[:-4] + ".aiff"
    cmd = ["say", "-o", aiff] + (["-v", voice] if voice else []) + (["-r", str(rate)] if rate else [])
    subprocess.run(cmd, input=text.encode(), check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", aiff, "-codec:a", "libmp3lame", "-q:a", "5", path], check=True)
    os.remove(aiff)


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--engine", choices=["edge", "say"], default="edge")
    ap.add_argument("--voice", default="zh-CN-XiaoxiaoNeural")
    ap.add_argument("--rate", default="", help="edge: e.g. +10%% or -10%%;  say: words per minute, e.g. 180")
    ap.add_argument("--parallel", type=int, default=2)
    a = ap.parse_args()
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is needed: brew install ffmpeg")
    os.makedirs(a.out, exist_ok=True)
    work = os.path.join(a.out, ".pieces")
    sem = asyncio.Semaphore(a.parallel)
    files = sorted(glob.glob(os.path.join(a.src, "*.txt")))
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        final = os.path.join(a.out, name + ".mp3")
        if os.path.exists(final):
            print("skip (exists)", name); continue
        parts = chunks(open(f).read())
        wd = os.path.join(work, name); os.makedirs(wd, exist_ok=True)
        paths = [os.path.abspath(os.path.join(wd, f"{k:03d}.mp3")) for k in range(len(parts))]
        todo = [(t, p) for t, p in zip(parts, paths) if not (os.path.exists(p) and os.path.getsize(p) > 1000)]
        if a.engine == "edge":
            await asyncio.gather(*(edge_piece(t, a.voice, a.rate or "+0%", p, sem) for t, p in todo))
        else:
            for t, p in todo:
                say_piece(t, a.voice, a.rate, p)
        lst = os.path.join(wd, "list.txt")
        open(lst, "w").write("".join(f"file '{p}'\n" for p in paths))
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                        "-c", "copy", final], check=True)
        print(f"done {name} ({len(parts)} pieces)", flush=True)
    shutil.rmtree(work, ignore_errors=True)
    print("all done ->", a.out)


if __name__ == "__main__":
    asyncio.run(main())
