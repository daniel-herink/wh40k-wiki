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

CLASSES = {"melee", "thrown", "pistol", "basic", "heavy", "mounted", "vehicle", "launcher", "exotic", "n/a",
           "placed explosive", "basic [plasma]"}   # last: DW Emperor's Chosen p65 Storm of Vass
# Values the books really print that the shape checks below would otherwise flag (all checked against the PDFs):
#   Class "Melee (Force)" (DW Emperor's Chosen p42); Range "—/8m", "—/10m" melee/thrown (BC Binding Contacts,
#   RT Faith and Coin), "3d10m" (RT Into the Storm Bomb Squig), "Psy Rating x 2m" (RT Navis Primer); Dam
#   "special" / "… per round" / footnoted "1d10+5†E"; Clip "20 (×3)", "5 (×2)", "--"; Rld "Full (each)", "1/2"
#   (DW Emperor Protects bow); AP "Varies", "5 (4 on Head)", "7 (Legs 5)", "20,000†" (the Refractor Field's
#   Cost column mis-headed as AP in DH1 Inquisitor's Handbook p182 is a real printing quirk, left as printed).
CHECKS = {
    "Class": lambda v: v in ("—", "–", "n/a") or re.fullmatch(r"†+", v or "") or v and all(
        p.strip().strip("†‡*").lower() in CLASSES for p in re.split(r"[,/]| or ", re.sub(r"\s*\(Force\)", "", v))
        if p.strip()),
    "Range": lambda v: re.fullmatch(r"(\d[\d,.]*\s*[–-]\s*\d[\d,.]*\s*k?m|\d[\d,.]*\s*k?m|SB\s*[x×]\s*\d+m?|\d+\s*[x×]\s*SB|—|–|-|\*|†+|Special|\d+\s*m\s*/\s*\d+\s*m"
                                    r"|[—–-]\s*/\s*\d+\s*m|\d*d\d+\s*m|WPB\s*[x×]\s*\d+\s*m|Psy Rating\s*[x×]\s*\d+\s*m|\d+\s*[–-]\s+\d+\s*m)\*?†*", v or ""),
    "RoF": lambda v: re.fullmatch(r"(S|–|-|—)\s*/+\s*(\d+|–|-|—)?\s*/\s*(\d+|–|-|—)?\*?†*|—|–|-|\*|†+|Special†*", v or ""),
    "Dam": lambda v: re.fullmatch(r"(\d*[dD]\d+†*(\s*[+–-]\s*\d+)?(\s*[xX×]\s*\d+)?|\d+|—|–|\*|†+|[Ss]pecial|Var\.?|Varies|SB.*)\s*†*\s*([IREX]( or [IREX])?)?\s*\*?\s*†*"
                                  r"(\s*\(.*\)|\s+per round)?", v or ""),
    "Pen": lambda v: re.fullmatch(r"\d+(\(\d+\))?\*?†*|—|–|-|\*+|†+|Special|Var\.?|Varies|\d+\s*\(\d+\)|\d*d\d+", v or ""),
    "Clip": lambda v: re.fullmatch(r"\d+\s*(\(×\d+\))?\*?†*|—|–|-|--|∞|\*|†+|Special|N/A", v or ""),
    "Rld": lambda v: re.fullmatch(r"(\d+\s*)?(Full|Half|Free)(\s*\(each\))?†*|—|–|-|\*|†+|Special|N/A|\d/\d", v or "")
    or (v or "").replace("\xad", "") in ("—", "–"),
    "AP": lambda v: re.fullmatch(r"\d+\(\d+\)/\d+\(\d+\)|\+?\d+(\s*/\s*\d+)*\s*(AP)?\*?†*(\s*\((\d+ on \w+|\w+ \d+|\d+)\))?|—|–|†+|Varies|[\d,]+†", v or ""),
}


# Forms only these fan books use (checked against the pages 2026-12-23). Per book, so the official books keep the strict check.
FAN_FORMS = {
    "dh1-40k-wepons-compilation": {"Range": r"30", "Class": r"Heavy \(SP\)", "RoF": r"-/1d5/2d10"},
    "dh1-bolters-v2-2": {"Dam": r"by bolt", "Pen": r"by bolt"},                       # set by the ammunition
    "dh1-las-weapons3": {"Dam": r"by magazine", "Pen": r"by magazine", "Clip": r".*(?:[Ll]aspack|Sabot-rack|[Ll]asgenerator|micro-charge)(?: \(MP\))?"},
    "dh1-power-armour3": {"AP": r"\d+ \([a-z, ]+\)(?:; \d+ \([a-z, ]+\))*"},
    "dw-the-emperor-s-angels-8-10-2018": {"Dam": r"As grenade", "Pen": r"As grenade"},      # Ironclad Assault Launcher
    "ow-aces-and-eagles": {"Range": r"\d+m \(\d+ AU\)|10km", "RoF": r"S/–/X", "Clip": r"X|—", "Dam": r"†|6d10 E††", "Pen": r"†"},      # X: any number of bombs
    "rt-eldar-character-guide": {"Class": r"Special", "Range": r"Psy Rating x2"},
    "rt-fear-and-loathing-1-5-2": {"Class": r"(?:Crisis|Hazard|Riptide|Riptide Secondary|Primary|Missile)(?:, Riptide Secondary)?", "Range": r"Melee", "RoF": r"\d/-/-",
                                   "AP": r"Head, Body 8 Arms, Legs 7", "Dam": r"210\+5E"},      # Dam: misprint for 2d10+5E, noted in the table file
    "rt-legends-of-the-expanse-2-9-18": {"Range": r"500|Melee", "Dam": r"-"},      # printed without m; launchers whose damage is that of the ammunition
    "rt-the-fringe-is-yours": {"Class": r"Knight|Armiger|Moirax|Missile", "Range": r"Melee|(?:\d+m < )?Target(?: < \d+m)?|\d+m < Target|30m - 300m"},
}

PRINTED_BLANK = {
    ("dh1-ascension", 138, "Digital Explosive"): ("Clip", "Rld"),
    ("dw-outerreach", 125, "Harp of Dissonance"): ("Clip", "Rld"),
    ("dh1-the-lost-dataslate-the-lathe-worlds-companion", 9, "EMP Torpedo"): ("Dam",),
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
                # melee rows in a ranged-style table print no Range/RoF/Clip/Rld (DW Living Errata p12 Tyranid
                # melee, DW Outer Reach p125); a few rows print a cell blank (checked: DH1 Ascension p138 Digital
                # Explosive Clip/Rld, DW Outer Reach p125 Harp of Dissonance Clip/Rld, DH1 Lost Dataslate p9 EMP
                # Torpedo Dam)
                melee = (cells.get("Class") or "").lower().startswith("melee")
                blank = PRINTED_BLANK.get((doc["slug"], t["page"], cells.get("Name")), ())
                failed = [c for c, ok in CHECKS.items() if c in t["header"] and not ok(cells.get(c, ""))
                          and not re.fullmatch(FAN_FORMS.get(doc["slug"], {}).get(c, r"(?!)"), cells.get(c) or "")
                          and not (not cells.get(c) and (c in blank or (melee and c in ("Range", "RoF", "Clip", "Rld"))))]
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
