#!/usr/bin/env python3
"""Step 3: book.txt -> one text file per chapter (chapters/00 前言.txt, 01 第一章 ….txt).

A heading line ("## [p24] 第一章 …") that matches --chapter starts a new chapter.
A heading that matches --part (e.g. 第一篇 / Part One) is read at the start of the
next chapter. Other headings stay in the text as ordinary paragraphs.
Everything before the first chapter heading is dropped (cover, copyright, contents).

Usage:
    python3 scripts/split_chapters.py work/book.txt work/chapters
    python3 scripts/split_chapters.py work/book.txt work/chapters \
        --chapter '^(序|前言|第.+章|后记)' --part '^第.+篇' --stop '如欲得知|About the Author'

You can always edit the chapter files by hand afterwards: the file name (after the
number) becomes the chapter title in the player.
"""
import argparse, os, re

DEFAULT_CHAPTER = r"^(序|自序|代序|前言|引言|楔子|第[一二三四五六七八九十百零〇\d]+[章回节]|后记|结语|总结|尾声|" \
                  r"Preface|Introduction|Prologue|Chapter\s+\w+|Epilogue|Afterword)"
DEFAULT_PART = r"^(第[一二三四五六七八九十\d]+[篇部卷]|Part\s+\w+|Book\s+\w+)"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("book"); ap.add_argument("outdir")
    ap.add_argument("--chapter", default=DEFAULT_CHAPTER, help="regex for chapter headings")
    ap.add_argument("--part", default=DEFAULT_PART, help="regex for part/section headings")
    ap.add_argument("--stop", help="regex: drop everything from the first paragraph that matches")
    a = ap.parse_args()
    chap_re, part_re = re.compile(a.chapter, re.I), re.compile(a.part, re.I)
    stop_re = re.compile(a.stop) if a.stop else None

    chapters, cur, parts = [], None, []
    for raw in open(a.book).read().split("\n"):
        if not raw.strip():
            continue
        m = re.match(r"^## \[p(\d+)\] (.*)$", raw)
        if m:
            title = re.sub(r"\s+", " ", m.group(2)).strip()
            if part_re.search(title) and not chap_re.search(title):
                parts.append(title); continue
            if chap_re.search(title):
                cur = {"title": title, "body": [t + "。" if CJK(t) else t + "." for t in parts + [title]]}
                parts = []; chapters.append(cur); continue
            raw = title
        if stop_re and stop_re.search(raw):
            head = stop_re.split(raw, 1)[0].strip()
            if cur and head:
                cur["body"].append(head)
            break
        if cur is not None:
            cur["body"].append(raw)

    os.makedirs(a.outdir, exist_ok=True)
    for i, c in enumerate(chapters):
        safe = re.sub(r'[\\/:*?"<>|]', "", c["title"])[:40].strip()
        path = os.path.join(a.outdir, f"{i:02d} {safe}.txt")
        open(path, "w").write("\n".join(c["body"]) + "\n")
        print(f"{i:02d}  {sum(len(x) for x in c['body']):6d} chars  {c['title']}")
    if not chapters:
        print("No chapter headings matched. Look at the '## ' lines in the book file and pass --chapter.")


def CJK(t):
    return re.search(r"[㐀-鿿]", t) is not None


if __name__ == "__main__":
    main()
