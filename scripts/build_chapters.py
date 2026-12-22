#!/usr/bin/env python3
"""build_chapters.py — Page range of every chapter in every book -> data/chapters.json.

link_descriptions.py pairs a table's items with descriptions from the same chapter, so it needs to know where
chapters start. Three sources, in order of trust:

  1. footer   the running title printed in the page margin ("145 / V: Armoury", "Chapter V: Armoury")
  2. heading  a "Chapter V: ..." heading in the extracted prose (contents pages are skipped)
  3. toc      PDF bookmarks named "Chapter V: ..."

Chapter numbers must rise through the book; a start that breaks the order is dropped and reported. Books with no
chapters (short companions, adventures) become one chapter. data/chapter_overrides.json ({slug: {"IV": page}})
adds or corrects starts by hand.

Usage:
  python scripts/build_chapters.py --manifest data/extraction_manifest.json --collection-dir ../Warhammer_40k \
      --raw-dir raw --out data/chapters.json
"""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import fitz

ROMAN = {r: i + 1 for i, r in enumerate(
    "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX".split())}
FOOTER_RE = re.compile(r"^(?:\d{1,3}\s+)?(?:chapter\s+)?([IVX]+)\s*:\s*\S.{2,60}$", re.I)
CHAPTER_RE = re.compile(r"\bchapter\s+([IVX]+|\d{1,2})\s*(?::|$)", re.I)
PAGE_RE = re.compile(r"^<!-- page (\d+) -->\s*$", re.M)


def number(s: str) -> int | None:
    return int(s) if s.isdigit() else ROMAN.get(s.upper())


def footer_chapters(doc) -> dict[int, int]:
    """page -> chapter number, from short lines in the top or bottom 9% of the page."""
    out = {}
    for i, page in enumerate(doc):
        h = page.rect.height
        for x0, y0, x1, y1, text, *_ in page.get_text("blocks"):
            if y1 < 0.09 * h or y0 > 0.91 * h:
                for ln in [" ".join(text.split())] + text.split("\n"):
                    m = FOOTER_RE.match(" ".join(ln.split()))
                    if m and number(m.group(1)):
                        out[i + 1] = number(m.group(1))
    return out


def starts_from_footers(pages: dict[int, int]) -> dict[int, int]:
    """First page of each chapter seen on at least two pages. The opening page often has no footer, so a chapter
    may really start a page or two earlier; headings and bookmarks refine that."""
    by = defaultdict(list)
    for p, c in sorted(pages.items()):
        by[c].append(p)
    return {c: ps[0] for c, ps in by.items() if len(ps) >= 2}


def heading_starts(md: Path) -> dict[int, list[int]]:
    parts = PAGE_RE.split(md.read_text(errors="replace"))[1:]
    found = defaultdict(list)
    for i in range(0, len(parts), 2):
        hits = [number(m.group(1)) for ln in parts[i + 1].split("\n") if ln.startswith("#")
                for m in [CHAPTER_RE.search(ln)] if m]
        if len(set(hits)) == 1 and hits[0]:      # a page listing several chapters is a contents page
            found[hits[0]].append(int(parts[i]))
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--collection-dir", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    fitz.TOOLS.mupdf_display_errors(False)
    op = args.manifest.parent / "chapter_overrides.json"
    overrides = json.loads(op.read_text()) if op.exists() else {}
    result = {}
    for r in json.loads(args.manifest.read_text()):
        md = args.raw_dir / r["line"] / r["slug"] / f"{r['slug']}-full.md"
        pdf = args.collection_dir / r["path"]
        if not r["include"] or not md.exists() or not pdf.exists():
            continue
        doc = fitz.open(pdf)
        foot = starts_from_footers(footer_chapters(doc))
        heads = heading_starts(md)
        toc = {number(m.group(1)): p for _, t, p in doc.get_toc() for m in [CHAPTER_RE.search(" ".join(t.split()))]
               if m and p > 0}
        starts, how, dropped = {}, {}, []
        for c in sorted({c for c in set(foot) | set(heads) | set(toc) if c}):
            f = foot.get(c)
            # a heading or bookmark up to 4 pages before the first footer is the chapter's opening page
            near = [p for p in heads.get(c, []) + ([toc[c]] if c in toc else []) if f and 0 <= f - p <= 4]
            if f:
                starts[c], how[c] = min(near + [f]), "footer"
            elif heads.get(c) and heads[c][-1] > 8:
                starts[c], how[c] = heads[c][-1], "heading"
            elif c in toc:
                starts[c], how[c] = toc[c], "toc"
        for c, p in overrides.get(r["slug"], {}).items():
            starts[number(c)], how[number(c)] = p, "override"
        last = 0
        for c in sorted(starts):
            if starts[c] <= last and how[c] != "override":
                dropped.append((c, starts.pop(c)))
            else:
                last = starts[c]
        order = sorted(starts)
        chapters = [{"chapter": c, "start": starts[c], "source": how[c],
                     "end": starts[order[i + 1]] - 1 if i + 1 < len(order) else len(doc)}
                    for i, c in enumerate(order)]
        if not chapters:
            chapters = [{"chapter": 0, "start": 1, "end": len(doc), "source": "whole book"}]
        elif chapters[0]["start"] > 1:
            chapters.insert(0, {"chapter": 0, "start": 1, "end": chapters[0]["start"] - 1, "source": "front matter"})
        result[r["slug"]] = chapters
        gaps = [n for n in range(1, max(order, default=0) + 1) if n not in starts]
        print(f"{r['slug'][:48]:48} " + " ".join(f"{c['chapter']}:{c['start']}{c['source'][0]}" for c in chapters)
              + (f"   MISSING {gaps}" if gaps else "") + (f"   DROPPED {dropped}" if dropped else ""))
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
