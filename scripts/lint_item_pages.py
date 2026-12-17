#!/usr/bin/env python3
"""lint_item_pages.py — Structural checks over generated item / gear-category pages.

  1. Frontmatter parses as YAML and has title, slug, type, sources, lines
  2. Every in-page anchor link [x](#anchor) resolves to a heading on that page
  3. Every stats table has at least one data row, and rows have the header's column count
  4. No extraction junk in descriptions: "Table N–M:", "Chapter X:", control chars, split ligatures
  5. Slugs are unique across entities/

Usage:  python scripts/lint_item_pages.py --entities entities
Exit 1 on any problem.
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

JUNK = [(re.compile(r"\bTable \d+\s*[–-]\s*\d+:"), "table caption"),
        # running page footer ("Chapter V: armoury" / "V: Armoury"), not in-text cross references ("see Chapter VII:")
        (re.compile(r"(?<!see )(?<!in )\bChapter [IVXL]+:\s*[Aa]rmou?ry\b"), "chapter footer"),
        (re.compile(r"[\x00-\x08\x0b-\x1f\ufffd]"), "control char"),
        (re.compile(r"\b(frie|fgiht|fniely|confnied|f leet|fi led)\b"), "ligature damage")]


def anchor(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", h.lower().replace("'", "").replace("’", "")).strip("-")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entities", type=Path, required=True)
    args = ap.parse_args()
    problems, slugs, n = [], Counter(), 0
    for f in sorted(args.entities.rglob("*.md")):
        n += 1
        t = f.read_text()
        rel = f.relative_to(args.entities)
        m = re.match(r"^---\n(.*?)\n---\n", t, re.S)
        if not m:
            problems.append(f"{rel}: no frontmatter")
            continue
        try:
            fm = yaml.safe_load(m.group(1))
        except yaml.YAMLError as e:
            problems.append(f"{rel}: frontmatter YAML error: {str(e).splitlines()[0]}")
            continue
        for k in ("title", "slug", "type", "sources", "lines"):
            if not fm.get(k):
                problems.append(f"{rel}: missing frontmatter {k}")
        slugs[fm.get("slug")] += 1
        heads = {anchor(h) for h in re.findall(r"^#{1,6} (.+)$", t, re.M)}
        for a in re.findall(r"\]\(#([^)]+)\)", t):
            if a not in heads:
                problems.append(f"{rel}: anchor #{a} has no heading")
        for tbl in re.findall(r"((?:^\|.*\|\n)+)", t, re.M):
            rows = tbl.strip("\n").split("\n")
            if len(rows) < 3:
                problems.append(f"{rel}: table without data rows")
                continue
            ncol = rows[0].count("|") - rows[0].count("\\|")
            for r in rows[2:]:
                if r.count("|") - r.count("\\|") != ncol:
                    problems.append(f"{rel}: table row column count mismatch: {r[:60]}")
        body = t[m.end():]
        for rx, what in JUNK:
            for hit in rx.finditer(body):
                problems.append(f"{rel}: {what}: …{body[max(0, hit.start() - 30):hit.end() + 10]!r}")
    for s, c in slugs.items():
        if c > 1:
            problems.append(f"duplicate slug {s} ({c} pages)")
    print(f"{n} pages checked, {len(problems)} problems")
    for p in problems[:60]:
        print("  " + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
