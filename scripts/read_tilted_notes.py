#!/usr/bin/env python3
"""read_tilted_notes.py -- data/ow_notes.json: hand-written and typed notes that Only War (and three bestiaries of other lines) prints at a slight angle.

The normal extraction reads the page in horizontal bands and mixes the lines of such a note. Here the letters are put in
order along the angle of the note itself.

Usage: python scripts/read_tilted_notes.py --manifest data/extraction_manifest.json --raw-dir raw --collection-dir ../Warhammer_40k
"""
import argparse
import json
import math
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_origin_pages import load  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
H, S, K, A, M, R = "ow-hammer-of-the-emperor", "ow-shield-of-humanity", "rt-thekoronusbestiary", "dh1-creatures-anathema", "dw-markofthexenos", "dw-jerichoreach"
TM, MC, CO = "TreasureMap", "MonotypeCorsiva", "Courier"
NOTES = [(H, 8, TM), (H, 16, TM), (H, 28, TM), (H, 51, TM), (H, 54, TM), (H, 56, CO), (H, 68, "SnellRoundhand"), (H, 72, CO), (H, 80, TM), (H, 84, TM), (H, 84, "Apple-Chancery"), (H, 91, TM),
         (S, 8, TM), (S, 9, MC), (S, 13, MC), (S, 45, CO), (S, 48, MC), (S, 52, MC), (S, 57, CO), (S, 61, MC), (S, 77, MC), (S, 82, CO), (S, 86, MC), (S, 89, MC), (S, 93, MC), (S, 98, "DominicanItalic"), (S, 99, MC),
         (K, 79, CO),
         *((A, p, "AquilineTwo") for p in (8, 11, 25, 32, 41, 47, 53, 55, 60, 65, 68, 88, 90, 106, 117, 119, 122, 123, 130)), (A, 62, "AcademyEngraved"), (A, 84, "ColumbusMT"), (A, 96, "CupandTalon"),
         (M, 23, MC), (M, 25, MC), (M, 52, "ColumbusMT-Italic"), (M, 96, MC),
         (R, 176, MC, -2.0, 4.0), (R, 177, MC), (R, 179, MC), (R, 186, "Besafe"), (R, 207, CO)]      # numbers: two notes on one page, each at its own angle
BODY = re.compile(r"Columbus|Celestia|REQUIEM")
# read off the page images
FIX = {(H, 80): [("Lord-Colonel Xanatov IVFusilier Kharno Lobb - 17th Platoon, E Company Fusilier", "93rd Landunder Gunners Form A.47.B4.9001. By Order Of: Lord-Colonel Xanatov IV. Trooper for Processing: Fusilier Kharno Lobb - 17th Platoon, E Company. Purpose: Commendation.\n\nFusilier")],
       (H, 84): [("back fi dith fuel line It’s usually between at least two of the smoking parts, but", "back to finding the fuel line. It’s usually between at least two of the smoking parts, but [the note runs off the page here]")],
       (S, 98): [("Commissar, reetings to you", "Commissar,\n\nGreetings to you")],
       (M, 96): [("for its grisly trade.", "for its grisly trade.\n\n–Inquisitor Barnabas")],
       (R, 176): [("342815.M41 My", "342815.M41\n\nMy"), ("346815.M41 Lord", "346815.M41\n\nLord")],
       (R, 177): [("345815.M41 Dear", "345815.M41\n\nDear")],
       (R, 179): [("A Genestealer horde was", "++Deathwatch++ Ordo Xenos. Record 094-01665-875-0132/DA9:56:01C/ADDENDUM 3E. Field Report, 9846814.M41. Battle Brother Aelianus.\n\nA Genestealer horde was")],
       (R, 207): [("Field Commands Analysts", "Field Commands\n\nAnalysts")]}


def read(page, font, only=None):
    cs = []
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if font in s["font"]:
                    angle, last = round(math.degrees(math.atan2(l["dir"][1], l["dir"][0])), 1), None
                    if only is not None and angle != only:
                        continue
                    for c in s["chars"]:
                        x, y = c["origin"]
                        if last and last[2] == "f" and c["c"] in "fil":      # may be a ligature: keep it right behind the f
                            x, y = last[0] + 0.15, last[1]
                        last = (x, y, c["c"], s["size"], angle)
                        cs.append(last)
    if not cs:
        return []
    a = math.radians(Counter(c[4] for c in cs).most_common(1)[0][0])
    co, si = math.cos(a), math.sin(a)
    lines = []
    for v, n, u, c, size in sorted((-x * si + y * co, n, x * co + y * si, c, size) for n, (x, y, c, size, _) in enumerate(cs)):
        if lines and abs(lines[-1][0] - v) < size * 0.42:
            lines[-1][1].append((round(u, 1), n, c))         # n: the letters of a ligature stand at one place
        else:
            lines.append([v, [(round(u, 1), n, c)]])
    return [[v, min(u for u, _, c in r if c.strip()), unicodedata.normalize("NFKC", "".join(c for _, _, c in sorted(r))).strip()]
            for v, r in lines if any(c.strip() for _, _, c in r)]


def paragraphs(lines):
    """A line starts a new paragraph when the line before it ends a sentence well before the right edge."""
    full = max(len(x) for _, _, x in lines)
    out, before = [], ""
    for _, _, x in lines:
        if not out or re.match(r"[-–—]\s?[A-Z]|\w+: ", x) or (re.search(r"[.!?:”]$", before) and len(before) < full * 0.86) or re.match(r"Daily Investigation", before):
            out.append(x)
        elif out[-1].endswith("-") and x[:1].islower() and not re.search(r"\s-$", out[-1]):
            out[-1] = out[-1][:-1] + x
        else:
            out[-1] += ("" if re.search(r"\w-$", out[-1]) else " ") + x
        before = x
    return [re.sub(r"\s+", " ", x) for x in out]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--collection-dir", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    out, unused = [], {(k, a) for k, v in FIX.items() for a, _ in v}
    letters = lambda x: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", x).lower())                          # noqa: E731
    docs = {b: fitz.open(args.collection_dir / meta[b]["path"]) for b in (H, S, K, A, M, R)}
    raw = {b: load(args.raw_dir, meta[b]) for b in (H, S, K, A, M, R)}
    for book, page, font, *angles in NOTES:
        pg = docs[book][page - 1]
        found = [read(pg, font, a) for a in angles or [None]]
        if not all(found):
            raise SystemExit(f"{book} p{page}: no text in {font}")
        text = "\n\n".join("\n\n".join(paragraphs(x)) for x in found)
        for a, new in FIX.get((book, page), []):
            if a in text:
                text = text.replace(a, new)
                unused.discard(((book, page), a))
        # paragraphs of the normal extraction that come from the note: no run of their letters stands in the body text
        # (Creatures Anathema and Mark of the Xenos use many typefaces: there everything that is not the note itself counts as body)
        level = lambda l: abs(l["dir"][1]) < 0.01                                                                   # noqa: E731
        is_body = (lambda l, f: level(l) or font not in f) if book in (A, M, R) else (lambda l, f: BODY.search(f))
        body = letters("".join(s["text"] for b in pg.get_text("dict", flags=fitz.TEXT_PRESERVE_LIGATURES | fitz.TEXT_PRESERVE_WHITESPACE)["blocks"] for l in b.get("lines", []) for s in l["spans"] if is_body(l, s["font"])))
        def share(y):
            at = range(0, max(1, len(y) - 13), 5)
            return sum(y[n:n + 14] in body for n in at) / len(at)
        drop = [x[:60] for p, x in raw[book] if p == page and (y := letters(x)) and share(y) < 0.3]
        out.append({"book": book, "page": page, "text": text.split("\n\n"), "drop": drop})
    if unused:
        raise SystemExit(f"fixes not used: {unused}")
    (ROOT / "data/ow_notes.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(len(out), "notes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
