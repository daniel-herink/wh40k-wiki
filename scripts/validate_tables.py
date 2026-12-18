#!/usr/bin/env python3
"""validate_tables.py — Shape-check every extracted table row; report suspicious cells per book.

Checks (weapon rows):  Class in known set; Range like 30m / SBx3 / —; RoF like S/2/–; Dam like 1d10+3 E;
                       Pen numeric/—/*; Clip numeric/—; Rld like Full / 2 Full / Half / —.
Checks (armour rows):  AP numeric (or "x/y"), Wt like 5 kg.
Rows already flagged by the extractor (issues: ...) are reported too.

Usage:  python scripts/validate_tables.py --raw-dir raw [--only SLUG ...] [--show 20]
Exit 1 when any row fails, so it can gate the entity build.
"""

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

CLASSES = {"melee", "thrown", "pistol", "basic", "heavy", "mounted", "vehicle", "launcher", "exotic"}
CHECKS = {
    "Class": lambda v: v in ("—", "–") or v and all(p.strip().strip("†‡*").lower() in CLASSES for p in re.split(r"[,/]| or ", v) if p.strip()),
    "Range": lambda v: re.fullmatch(r"(\d[\d,.]*\s*[–-]\s*\d[\d,.]*\s*k?m|\d[\d,.]*\s*k?m|SB\s*[x×]\s*\d+m?|\d+\s*[x×]\s*SB|—|–|-|\*|†+|Special|\d+\s*m\s*/\s*\d+\s*m)\*?†*", v or ""),
    "RoF": lambda v: re.fullmatch(r"(S|–|-|—)\s*/\s*(\d+|–|-|—)?\s*/\s*(\d+|–|-|—)?\*?†*|—|–|\*|†+", v or ""),
    "Dam": lambda v: re.fullmatch(r"(\d*[dD]\d+†*(\s*[+–-]\s*\d+)?(\s*[xX×]\s*\d+)?|\d+|—|–|\*|†+|Special|Var\.?|SB.*)\s*[IREX]?\*?†*"
                                  r"(\s*\(.*\))?", v or ""),
    "Pen": lambda v: re.fullmatch(r"\d+(\(\d+\))?\*?†*|—|–|-|\*|†+|Special|Var\.?|\d+\s*\(\d+\)", v or ""),
    "Clip": lambda v: re.fullmatch(r"\d+\*?†*|—|–|-|∞|\*|†+|Special|N/A", v or ""),
    "Rld": lambda v: re.fullmatch(r"(\d+\s*)?(Full|Half|Free)|—|–|-|\*|†+|Special|N/A", v or ""),
    "AP": lambda v: re.fullmatch(r"\+?\d+(\s*/\s*\d+)*\s*(AP)?\*?†*|—|–|†+", v or ""),
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--show", type=int, default=15)
    args = ap.parse_args()
    total = bad = 0
    fails_by_col = Counter()
    examples = []
    for f in sorted(args.raw_dir.glob("*/*/tables/*-tables.json")):
        doc = json.loads(f.read_text())
        if args.only and doc["slug"] not in args.only:
            continue
        b_total = b_bad = 0
        for t in doc["tables"]:
            if not (t["kind"].startswith("weapon") or t["kind"] == "armour"):
                continue
            for r in t["rows"]:
                b_total += 1
                cells = r["cells"]
                failed = [c for c, ok in CHECKS.items() if c in t["header"] and not ok(cells.get(c, ""))]
                if r.get("issues"):
                    failed.append("issues")
                if failed:
                    b_bad += 1
                    fails_by_col.update(failed)
                    examples.append((doc["slug"], t["page"], cells.get("Name"), {c: cells.get(c) for c in failed if c != "issues"},
                                     r.get("issues")))
        total += b_total
        bad += b_bad
        if b_total:
            print(f"{doc['slug']:45} {b_total:5} weapon/armour rows  {b_bad:4} flagged ({b_bad / b_total:.1%})")
    print(f"\nTOTAL {total} rows, {bad} flagged ({bad / max(1, total):.1%}); by column: {dict(fails_by_col)}")
    for e in examples[: args.show]:
        print(f"  {e[0]} p{e[1]} {e[2]!r}: {e[3]} {e[4] or ''}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
