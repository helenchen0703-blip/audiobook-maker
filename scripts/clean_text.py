#!/usr/bin/env python3
"""Step 2: page JSON -> clean running text (book.txt).

Removes running headers, footers and page numbers by position, drops OCR noise from
illustrations, rejoins wrapped lines into paragraphs (Chinese without spaces, English
with hyphenation repaired), and marks larger-type lines as headings:

    ## [p24] 第一章 为什么约会要定界线

Usage:
    python3 scripts/clean_text.py work/pages work/book.txt
    python3 scripts/clean_text.py work/pages --show 24          # print page 24's lines with positions
    python3 scripts/clean_text.py work/pages work/book.txt --top 0.1 --bottom 0.9 \
        --skip 1-10,22 --fixes fixes.tsv

--top/--bottom: lines above/below these fractions of the page height are dropped
                (headers, footers, page numbers). Use --show to pick the values.
--skip:         pages to leave out (cover, copyright, table of contents, illustrations).
--fixes:        tab-separated "wrong<TAB>right" pairs applied to the final text.
"""
import argparse, glob, json, os, re, statistics, sys

CJK = re.compile(r"[㐀-鿿]")
PUNCT_END = tuple("。！？；：…”’」』）)!?.:;\"'")


def parse_pages(spec):
    out = set()
    for part in filter(None, (spec or "").split(",")):
        a, _, b = part.partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return out


def load_words():
    try:
        return {w.strip().lower() for w in open("/usr/share/dict/words")}
    except OSError:
        return set()


WORDS = load_words()


def known(w):
    w = w.lower()
    cands = {w, w[:-1], w[:-2], w[:-3], w[:-3] + "e", w[:-2] + "e", w[:-3] + "y", w[:-4], w[:-4] + "e"}
    return any(c in WORDS for c in cands if len(c) >= 2)


def is_noise(t):
    """OCR of pictures: few real letters or words."""
    s = t.replace(" ", "")
    if not s:
        return True
    cjk = len(CJK.findall(s))
    if cjk >= max(2, len(s) * 0.4):
        return False
    letters = sum(c.isalpha() for c in s)
    words = re.findall(r"[A-Za-z’']{2,}", t)
    real = [w for w in words if re.fullmatch(r"[A-Za-z][a-z’']+|[A-Z]+", w)]
    if len(s) <= 3:
        return not (s.isdigit() is False and s.isalpha() and (cjk or s.lower() in ("a", "i", "o")))
    return letters < 0.6 * len(s) or len(real) < max(1, 0.6 * len(words))


def rows_of(lines):
    """Group fragments on the same visual row; handle drop caps."""
    caps = [l for l in lines if l["h"] >= 0.038 and len(l["t"].strip()) <= 2 and CJK.search(l["t"])]
    rest = sorted((l for l in lines if l not in caps), key=lambda l: l["y"] + l["h"] / 2)
    rows = []
    for l in rest:
        c = l["y"] + l["h"] / 2
        if rows and abs(rows[-1]["c"] - c) < 0.007:
            r = rows[-1]
            if l["x"] > r["x"]:
                r["t"] += ("" if CJK.search(r["t"][-1:] + l["t"][:1]) else " ") + l["t"]
                r["right"] = max(r["right"], l["x"] + l.get("w", 0))
            else:
                r["t"] = l["t"] + r["t"]; r["x"] = l["x"]
            r["h"] = max(r["h"], l["h"])
        else:
            rows.append(dict(l, c=c, right=l["x"] + l.get("w", 0)))
    for cap in caps:
        near = [r for r in rows if r["x"] > cap["x"] and abs(r["y"] - cap["y"]) < 0.02]
        if near:
            r = min(near, key=lambda r: abs(r["y"] - cap["y"]))
            r["t"] = cap["t"].strip() + r["t"]; r["x"] = cap["x"]; r["cap"] = True
            i = rows.index(r)
            if i + 1 < len(rows):
                rows[i + 1]["cont"] = True     # second line sits indented beside the drop cap
    return rows


def join(prev, t):
    if not prev:
        return t
    if re.search(r"[A-Za-z]-$", prev):
        head = re.search(r"([A-Za-z]+)-$", prev).group(1)
        m = re.match(r"[A-Za-z]+", t)
        tail = m.group(0) if m else ""
        if known(head + tail) or not (known(head) and known(tail)):
            return prev[:-1] + t
        return prev + t
    if CJK.search(prev[-1:]) or CJK.search(t[:1]) or prev.endswith("—") or t.startswith("—"):
        return prev + t
    return prev + " " + t


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pages"); ap.add_argument("out", nargs="?")
    ap.add_argument("--top", type=float, default=0.07)
    ap.add_argument("--bottom", type=float, default=0.93)
    ap.add_argument("--skip", default="")
    ap.add_argument("--fixes")
    ap.add_argument("--show", type=int)
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(a.pages, "*.json")))
    if a.show:
        d = json.load(open(os.path.join(a.pages, f"{a.show:03d}.json")))
        print(f"page {a.show} ({d.get('source')}):  y = distance from top, h = line height")
        for l in sorted(d["lines"], key=lambda l: l["y"]):
            print(f"  y={l['y']:.3f} h={l['h']:.3f} x={l['x']:.2f} | {l['t']}")
        return
    if not a.out:
        sys.exit("give an output file, or --show N")
    skip = parse_pages(a.skip)

    paras = []   # [kind, text, page]
    cur = None

    def flush():
        nonlocal cur
        if cur and cur[1].strip():
            paras.append(cur)
        cur = None

    for f in files:
        d = json.load(open(f)); p = d["page"]
        if p in skip:
            continue
        lines = [l for l in d["lines"] if a.top < l["y"] < a.bottom and l["t"].strip() and not is_noise(l["t"])]
        if not lines:
            continue
        rows = rows_of(lines)
        long_rows = [r for r in rows if len(r["t"]) >= 18]
        med_h = statistics.median([r["h"] for r in long_rows]) if long_rows else 0.02
        left = min((r["x"] for r in long_rows), default=min(r["x"] for r in rows))
        right = statistics.median([r["right"] for r in long_rows]) if long_rows else 0.85
        width = max(right - left, 0.2)
        for i, r in enumerate(rows):
            t = r["t"].strip()
            if r["h"] >= med_h * 1.3 and len(t) <= 40 and not r.get("cap") and not t.endswith((",", "，")):
                if cur and cur[0] == "h" and cur[2] == p:
                    cur[1] += " " + t
                else:
                    flush(); cur = ["h", t, p]
                continue
            prev = rows[i - 1] if i else None
            indented = r["x"] > left + 0.02 and not r.get("cont")
            short_prev = prev is not None and (prev["right"] - left) < 0.75 * width and prev["t"].rstrip().endswith(PUNCT_END)
            if cur is None or cur[0] == "h" or r.get("cap") or indented or short_prev:
                flush(); cur = ["p", t, p]
            else:
                cur[1] = join(cur[1], t)
    flush()

    fixes = []
    if a.fixes:
        for ln in open(a.fixes):
            if "\t" in ln and not ln.startswith("#"):
                x, y = ln.rstrip("\n").split("\t", 1); fixes.append((x, y))
    with open(a.out, "w") as fo:
        for kind, text, p in paras:
            for x, y in fixes:
                text = text.replace(x, y)
            text = re.sub(r"[ \t]+", " ", text)
            fo.write(f"## [p{p}] {text}\n" if kind == "h" else text + "\n")
    n_h = sum(1 for k, *_ in paras if k == "h")
    print(f"{len(paras) - n_h} paragraphs, {n_h} headings -> {a.out}")
    print("Next: check the '## ' heading lines, then run split_chapters.py")


if __name__ == "__main__":
    main()
