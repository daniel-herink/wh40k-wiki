#!/usr/bin/env python3
"""build_manifest.py — Inventory the Warhammer 40k RPG collection and draft an extraction manifest.

Scans every file under --collection-dir, probes each PDF's text layer with PyMuPDF, classifies it
(game line, book type, authority, include/skip, priority), and writes:

  <output>                  machine-readable manifest (JSON list, one record per file)
  <output>.summary.txt      human-readable summary for review

Classification is rule-based on file NAME patterns (not folder names: e.g. "Only War/Sheets and
Supplements" holds the real sourcebook Shield of Humanity). Per-file overrides go in OVERRIDES.

Usage:
  python scripts/build_manifest.py --collection-dir ../Warhammer_40k --output data/extraction_manifest.json
"""

import argparse
import concurrent.futures
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

LINE_BY_FOLDER = {
    "Dark Heresy - First Edition": "dh1",
    "Dark Heresy - Second Edition": "dh2",
    "Rogue Trader": "rt",
    "Deathwatch": "dw",
    "Black Crusade": "bc",
    "Only War": "ow",
}

# Order matters: first match wins. (regex on lowercased relative path, book_type, include)
RULES = [
    (r"advanced_dark_heresy_2\.5/", "sheet", False),           # fan cell/character sheets, no rules text
    (r"fillable|form fillable|\(writable\)|writable", "sheet", False),
    (r"character sheet|charactersheet|squad sheet|pc sheet|ship sheet|record-sheet|"
     r"planetary characteristic sheet|colony tracking|achievement point tracker|character folio|"
     r"sheet by ader40k|grey-knight-character-sheet|ascension-character-sheet", "sheet", False),
    (r"handout|briefings", "handout", False),
    (r"screen|gmscreen", "gm-screen", False),
    (r"jericho reach map|shattered-hope-map", "map", False),
    (r"official-rt-names|mementos|timeline", "handout", False),
    (r"\.(exe|jar|xls|xlsm|png|txt)$", "tool", False),
    (r"fan-made/|fan content/", "fan", True),
    (r"errata|faq", "errata", True),
    (r"core ?rulebook|corerulebook", "core", True),
    (r"adventures/|scenarios/|additional characters|extra characters|"
     r"edge_of_darkness|shattered-hope|sh-extra-characters", "adventure", True),
    (r"creatures anathema|koronus ?bestiary|markofthexenos|enemies of the imperium|"
     r"enemies (within|without|beyond)\.pdf|edtiion - enemies within", "bestiary", True),
    (r"game ?master'?s ?kit|gamemaster's kit", "gm-kit", True),
    (r".", "supplement", True),
]

# Per-file overrides: relative path -> dict of fields to force.
OVERRIDES = {
    # reprints of published stat lines, correctness unknown: no source for anything (user, 2026-12-26)
    "Dark Heresy - First Edition/Fan-made/40K Wepons Compilation.pdf": {"include": False},
    "Dark Heresy - First Edition/Fan-made/40k Ammunitions and Upgrades.pdf": {"include": False},
    "Dark Heresy - First Edition/Fan-made/40k Weapons and Ammo Descriptions.pdf": {"include": False},
    # Fan-made lore primer (no rules content) — user: skip
    # home-made sheets without publisher credits, left out on the user's decision
    "Dark Heresy - Second Edition/DH 2E - Character Creation Tables.pdf": {"authority": "fan", "include": False},
    "Dark Heresy - Second Edition/DH 2E - Random Character Background Tables.pdf": {"authority": "fan", "include": False},
    # reprints of Rogue Trader tables, page images only (user, 2026-12-30)
    "Rogue Trader/Fan-Made/Gamemaster Screen Additional Tables (5-16-17).pdf": {"book_type": "gm-screen", "authority": "fan", "include": False},
    "Warhammer-40k-Bible.pdf": {"line": "misc", "book_type": "lore", "authority": "fan", "include": False},
    # In-universe lore/background only, no game material (user checked the book) — skip
    "Only War/Sheets and Supplements/The_Imperial_Infantryman_s_Uplifting_Primer.pdf": {"book_type": "lore", "include": False},
    # Introductory/demo adventures that live outside an Adventures/ folder
    "Deathwatch/Deathwatch - Ultramarines Extra Characters.pdf": {"book_type": "adventure"},
    # Slug fixes (filename typos / odd stems)
    "Dark Heresy - Second Edition/Dark Heresy Second Edtiion - Enemies Within.pdf": {"slug": "dh2-enemies-within"},
    "Dark Heresy - First Edition/Scenarios/Demo/Dark_Heresy_Edge_of_Darkness.pdf": {"slug": "dh1-edge-of-darkness"},
}

PRIORITY = {"core": 1, "errata": 2, "supplement": 2, "bestiary": 2, "gm-kit": 3, "adventure": 4,
            "lore": 8, "fan": 9}


def classify(rel: str) -> dict:
    low = rel.lower()
    name = Path(low).name
    top = rel.split("/", 1)[0]
    rec = {"line": LINE_BY_FOLDER.get(top, "misc")}
    for pat, btype, inc in RULES:
        # Rules containing "/" are folder rules; all others test the filename only, so a folder
        # like "Character sheets and supplements/" can't make its contents look like sheets.
        target = low if "/" in pat else name
        if re.search(pat, target):
            rec.update(book_type=btype, include=inc)
            break
    rec["authority"] = {"fan": "fan", "errata": "errata"}.get(rec["book_type"], "official")
    rec.update(OVERRIDES.get(rel, {}))
    if rec["authority"] == "fan":
        rec.setdefault("tags", []).append("fan-made")
    rec["priority"] = PRIORITY.get(rec["book_type"], 99) if rec["include"] else None
    return rec


def slugify(rel: str, line: str) -> str:
    stem = Path(rel).stem
    stem = re.sub(r"\.pdf$", "", stem, flags=re.I)
    stem = re.sub(r"^(wh40k - dh20 - )?(dark heresy( second edition| 2e| 2nd edition)?|rogue ?trader|"
                  r"deathwatch|black crusade|only war|dh 2e|warhammer 40\.000)\s*[-_]*\s*", "", stem, flags=re.I)
    stem = re.sub(r"^(roguetrader_|igp\d+_?)", "", stem, flags=re.I)
    s = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")
    return f"{line}-{s or 'book'}"


def probe_pdf(path: str) -> dict:
    """Text-layer probe: page count, sampled chars/page, OCR-font signal, producer."""
    try:
        import fitz
        doc = fitz.open(path)
        n = doc.page_count
        idx = sorted({int(n * f) for f in (0.1, 0.25, 0.4, 0.55, 0.7, 0.85)} & set(range(n))) or list(range(n))
        chars = [len(doc[i].get_text().strip()) for i in idx]
        fonts = {f[3] for i in idx for f in doc.get_page_fonts(i)}
        meta = doc.metadata or {}
        doc.close()
        avg = sum(chars) // max(1, len(chars))
        ocr_font = any("glyphless" in (f or "").lower() for f in fonts)
        empty = sum(1 for c in chars if c < 50)
        if avg > 200 and empty <= 1:
            cat = "OCR-LAYER" if ocr_font else "TEXT"
        elif avg > 20:
            cat = "SPARSE"
        else:
            cat = "NONE"
        return {"pages": n, "avg_chars": avg, "sample_chars": chars, "text_category": cat,
                "creator": meta.get("creator", ""), "producer": meta.get("producer", ""), "error": None}
    except Exception as e:  # noqa: BLE001 — report every per-file failure, keep scanning
        return {"pages": 0, "avg_chars": 0, "sample_chars": [], "text_category": "ERROR",
                "creator": "", "producer": "", "error": str(e)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--collection-dir", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    root = args.collection_dir.resolve()
    files = sorted(p for p in root.rglob("*") if p.is_file())
    records = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        rec = {"path": rel, "size_mb": round(p.stat().st_size / 1048576, 1), **classify(rel)}
        rec.setdefault("slug", slugify(rel, rec["line"]))
        records.append(rec)

    to_probe = [r for r in records if r["include"] and r["path"].lower().endswith(".pdf")]
    print(f"{len(records)} files, probing {len(to_probe)} included PDFs with {args.workers} workers", flush=True)
    with concurrent.futures.ProcessPoolExecutor(args.workers) as ex:
        for r, res in zip(to_probe, ex.map(probe_pdf, [str(root / r["path"]) for r in to_probe])):
            r.update(res)
            if args.verbose:
                print(f"  {res['text_category']:9} {res['pages']:4}p {res['avg_chars']:5}c  {r['path']}", flush=True)

    # slug collisions are a manifest bug — surface them
    slug_counts = Counter(r["slug"] for r in records if r["include"])
    for r in records:
        if r["include"] and slug_counts[r["slug"]] > 1:
            r["slug_collision"] = True

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(records, indent=1, ensure_ascii=False) + "\n")

    inc = [r for r in records if r["include"]]
    lines = [f"Collection: {root}", f"Files: {len(records)}   included: {len(inc)}   skipped: {len(records) - len(inc)}", ""]
    lines.append("Skipped by type: " + ", ".join(f"{k}={v}" for k, v in
                                                 sorted(Counter(r["book_type"] for r in records if not r["include"]).items())))
    lines.append("Included text layers: " + ", ".join(f"{k}={v}" for k, v in
                                                       sorted(Counter(r.get("text_category") for r in inc).items())))
    lines.append(f"Included pages: {sum(r.get('pages', 0) for r in inc)}")
    collisions = [r["path"] for r in records if r.get("slug_collision")]
    if collisions:
        lines.append(f"SLUG COLLISIONS: {collisions}")
    lines.append("")
    by_line = defaultdict(list)
    for r in inc:
        by_line[r["line"]].append(r)
    for line in ["dh1", "dh2", "rt", "dw", "bc", "ow", "misc"]:
        rs = sorted(by_line.get(line, []), key=lambda r: (r["priority"], r["path"]))
        if not rs:
            continue
        lines.append(f"== {line} ({len(rs)} books, {sum(r.get('pages', 0) for r in rs)} pages)")
        for r in rs:
            flag = "" if r.get("text_category") == "TEXT" else f"  <-- {r.get('text_category')}"
            lines.append(f"  P{r['priority']} {r['book_type']:10} {r.get('pages', 0):4}p {r.get('avg_chars', 0):5}c/p  "
                         f"{r['slug']:45} {Path(r['path']).name}{flag}")
        lines.append("")
    lines.append("== Skipped")
    for r in records:
        if not r["include"] and "Advanced_Dark_Heresy" not in r["path"]:
            lines.append(f"  {r['book_type']:10} {r['path']}")
    adh = sum(1 for r in records if "Advanced_Dark_Heresy" in r["path"])
    lines.append(f"  sheet      Dark Heresy - First Edition/Advanced_Dark_Heresy_2.5/*  ({adh} files)")
    summary = args.output.with_suffix(".summary.txt")
    summary.write_text("\n".join(lines) + "\n")
    print(f"wrote {args.output} and {summary}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
