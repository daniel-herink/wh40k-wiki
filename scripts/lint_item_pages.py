#!/usr/bin/env python3
"""lint_item_pages.py — Structural checks over generated item / gear-category pages.

  1. Frontmatter parses as YAML and has title, slug, type, sources, lines
  2. Every link resolves to a page, and its #anchor to a heading there, by the rule of the Markdown viewers
  3. Every stats table has at least one data row, and rows have the header's column count
  4. No extraction junk in descriptions: "Table N–M:", "Chapter X:", control chars, split ligatures
  5. Slugs are unique across entities/
  6. (report only, not a failure) possible description bleed: another item's run-in heading absorbed into a
     description -> logs/description_bleed_review.txt

Usage:  python scripts/lint_item_pages.py --entities entities
Exit 1 on any problem.
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

from page_io import heading_anchor

# pages of rules in folders of items: their text names tables and chapters
RULE_PAGES = {"skills/crafting.md", "skills/using-skills.md", "talents/using-talents.md", "armour/using-armour.md", "vehicle-rules/mounts-and-mounted-combat.md", "weapons/using-weapons.md", "force-fields/using-force-fields.md", "traits/using-traits.md", "gear/services.md"}
JUNK = [(re.compile(r"(?<!\bon)(?<!\bconsult)(?<!\bsee)(?<!\bin)(?<!\bfrom)(?<!\bto)(?<!\bby)(?<!\bper)(?<!\buse)(?<!\buses)(?<!\bof)(?<!\bor)(?<!\band)(?<!\bthe)(?<!\bboth)(?<!\beither)(?<!\bhelp you along,)(?<!\bUse)(?<!\busing)(?<!\bwith)(?<!\bexhaustive list,)(?<!\btrying to discern;)(?<!\bextend its range\.)(?<!\bmodify appropriately\.)(?<!\ba look at)(?<!\bon table)(?<!: Under)(?<!the GM refers)\s\bTable \d+\s*[–—-]\s*\d+:(?![^.|]{3,110}?(?:\(see |,? (?:on )?page \d))"), "table caption"),  # not cross-refs
        # running page footer ("Chapter V: armoury" / "V: Armoury"), not in-text cross references ("see Chapter VII:")
        (re.compile(r"(?<![Ss]ee )(?<!in )(?<!from )\bChapter [IVXL]+:\s*[Aa]rmou?ry\b"), "chapter footer"),
        (re.compile(r"\b(Name|Item|Upgrade|Service|Drug|Consumable) (Class|Cost|Wt\.?|Location\(s\)|Locations|Availability|Can Upgrade)"
                    r" (?=[A-Z])"), "table header in text"),
        (re.compile(r"[\x00-\x08\x0b-\x1f\ufffd]"), "control char"),
        (re.compile(r"\b(frie|fgiht|fniely|confnied|f leet|fi led)\b"), "ligature damage")]


def anchors(text: str) -> set[str]:
    """All anchors of a page; a repeated heading gets -1, -2 ..."""
    seen, out = Counter(), set()
    for h in re.findall(r"^#{1,6} (.+)$", text, re.M):
        a = heading_anchor(h)
        out.add(f"{a}-{seen[a]}" if seen[a] else a)
        seen[a] += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entities", type=Path, required=True)
    ap.add_argument("--bleed-report", type=Path, default=Path("logs/description_bleed_review.txt"))
    args = ap.parse_args()
    problems, slugs, n, heads = [], Counter(), 0, {}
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
        for to, a in re.findall(r"\]\((?!https?:)([^)#\s]*)(?:#([^)\s]+))?\)", t):
            there = (f.parent / to).resolve() if to else f.resolve()
            if not there.exists():
                problems.append(f"{rel}: link to a missing page: {to}")
            elif a and there.suffix == ".md":
                if there not in heads:
                    heads[there] = anchors(there.read_text())
                if a not in heads[there]:
                    problems.append(f"{rel}: {to}#{a}: no such heading")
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
        quoted = "" if rel.parts[0] == "errata" else re.sub(r"<!-- errata -->.*?<!-- /errata -->", "", body, flags=re.S)      # errata name the tables they correct
        for rx, what in JUNK:
            for hit in () if (rel.as_posix() in RULE_PAGES or rel.parts[0] in ("rules", "starship-rules", "ground-wars", "colonies", "world-generator", "planetside-adventures", "navigators", "character-creation", "dark-arts", "inquisition")) and what in ("table caption", "chapter footer") else rx.finditer(quoted if what == "table caption" else body):      # the rules refer to tables and chapters in running text
                problems.append(f"{rel}: {what}: …{hit.string[max(0, hit.start() - 30):hit.end() + 10]!r}")
    for s, c in slugs.items():
        if c > 1:
            problems.append(f"duplicate slug {s} ({c} pages)")
    bleed = find_bleed(args.entities)
    args.bleed_report.parent.mkdir(parents=True, exist_ok=True)
    args.bleed_report.write_text(
        "Possible description bleed: another item's name starts a sentence inside this item's description\n"
        "(the next item's run-in heading may have been absorbed). Review by hand; not auto-fixed.\n\n"
        + "\n".join(bleed) + "\n")
    print(f"{n} pages checked, {len(problems)} problems, {len(bleed)} possible description bleeds "
          f"-> {args.bleed_report}")
    for p in problems[:60]:
        print("  " + p)
    return 1 if problems else 0


def item_titles(entities: Path) -> list[str]:
    """Every item name: page titles of item pages plus ## headings on gear category pages."""
    names = set()
    for f in entities.rglob("*.md"):
        t = f.read_text()
        m = re.search(r'^title: "(.*)"$', t, re.M)
        if m and "type: gear-category" not in t:
            names.add(m.group(1))
        if "type: gear-category" in t:
            names |= set(re.findall(r"^## (.+)$", t, re.M))
    return sorted((n for n in names if len(n) >= 4), key=len, reverse=True)


def find_bleed(entities: Path) -> list[str]:
    """Flag description paragraphs where another item's name appears right after a sentence end and is followed
    by a capitalised word: "...thus created. Choke Designed primarily for..." That is the shape of an absorbed
    run-in heading. Mentions inside a sentence ("...like a lasgun, the...") don't match."""
    names = item_titles(entities)
    alt = "|".join(re.escape(n) for n in names)
    # name matched case-insensitively (DH2 small caps: "shield", "Choke"); the following word must be a real
    # capitalised sentence start, so the lookahead is case-sensitive. A name followed by "Test(s)" is a skill
    # test in the rules text ("Medicae Tests to heal Damage...", BC Tome of Excess p39 membrane dagger), not a
    # run-in heading.
    rx = re.compile(rf"(?<=[.!?”\"]\s)({alt})\s+(?=(?-i:(?!Tests?\b)[A-Z][a-z]))", re.I)
    out = []
    for f in sorted(entities.rglob("*.md")):
        rel = f.relative_to(entities)
        text = f.read_text()
        tm = re.search(r'^title: "(.*)"$', text, re.M)
        own = tm.group(1).lower() if tm and "type: gear-category" not in text else None
        section = None
        for line in text.split("\n"):
            if line.startswith("## "):
                section = line[3:]
            if not line or line[0] in "#|_-" or line.startswith("**"):
                continue
            self_name = (own or (section or "")).lower()
            for m in rx.finditer(line):
                hit = m.group(1).lower()
                # the item's own name (or part of it: "Power armour" on Legion Power Armour) is not a bleed
                if hit in self_name or self_name in hit:
                    continue
                out.append(f"{rel} [{section}]: …{line[max(0, m.start() - 50):m.end() + 40]}…")
    return out


if __name__ == "__main__":
    sys.exit(main())
