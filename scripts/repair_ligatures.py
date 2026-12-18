#!/usr/bin/env python3
"""repair_ligatures.py — restore ff/fi/fl/ffi/ffl ligatures missing from a PDF's text layer.

Some PDFs (DH2 Enemies Within) drop ligature glyphs entirely: "suffers" extracts as "sufers", "Difficult to find"
as "Diicult to ind". The glyphs are absent, so no extractor setting recovers them. This repairs the prose by
dictionary: a word that is NOT in the vocabulary of the rest of the corpus, but becomes a corpus word when one
ligature (ff, fi, fl, ffi, ffl) is inserted at one position, is replaced by that word. Only an unambiguous single
candidate is applied; ambiguous and unmatched words are reported, never guessed.

Vocabulary: every word occurring >= MIN_COUNT times in the other books' prose (so a typo elsewhere can't validate).

Usage:
    python scripts/repair_ligatures.py --raw-dir raw --only dh2-enemies-within [--apply] [--report FILE]
Without --apply it only reports. extract_prose.py runs this automatically for books with "ligature_repair": true
in data/extraction_manifest.json.
"""

import argparse
import collections
import glob
import re
import sys
from pathlib import Path

LIGS = ("ffi", "ffl", "ff", "fi", "fl")
# What a dropped ligature leaves behind, measured on DH2 Enemies Within: the leading f's vanish and the last letter
# stays ("suffers" -> "sufers", "find" -> "ind", "influences" -> "inluences", "difficult" -> "diicult" [ffi -> i]).
# So the repair inserts "f" or "ff" in front of an f/i/l (or a doubled-f remnant), never anything else.
INSERTS = ("ff", "f")
MIN_COUNT = 3
# a word that is itself in the vocabulary is only replaced when the repaired form is this many times more common
# ("ind" 29 vs "find", "irst" 6 vs "first" - both remnants of the same defect in other books - but not "low" vs
# "flow" or "of" vs "off")
DOMINANCE = 200
WORD = re.compile(r"[A-Za-z][a-z]+|[A-Z]+(?![a-z])")


def vocabulary(raw_dir: Path, exclude: set[str]) -> collections.Counter:
    vocab = collections.Counter()
    for f in glob.glob(str(raw_dir / "*" / "*" / "*-full.md")):
        if Path(f).parent.name in exclude:
            continue
        vocab.update(w.lower() for w in WORD.findall(Path(f).read_text(errors="replace")))
    return vocab


def candidates(w: str, vocab: collections.Counter) -> set[str]:
    lw = w.lower()
    out = set()
    for i in range(0, len(lw)):
        if lw[i] not in "fil":
            continue
        for ins in INSERTS:
            c = lw[:i] + ins + lw[i:]
            if vocab[c] >= MIN_COUNT and any(lig in c[i:i + len(ins) + 1] for lig in LIGS):
                out.add(c)
    return out


def match_case(src: str, repl: str) -> str:
    if src.isupper() and len(src) > 1:
        return repl.upper()
    if src[:1].isupper():
        return repl[:1].upper() + repl[1:]
    return repl


def repair_text(text: str, vocab: collections.Counter) -> tuple[str, collections.Counter, collections.Counter]:
    fixed, ambiguous = collections.Counter(), collections.Counter()
    cache: dict[str, str | None] = {}

    def sub(m):
        w = m.group(0)
        lw = w.lower()
        if len(lw) < 2:
            return w
        if lw not in cache:
            c = sorted(candidates(w, vocab), key=lambda x: -vocab[x])
            r = None
            if c and (len(c) == 1 or vocab[c[0]] >= 10 * vocab[c[1]]):
                r = c[0]
            elif c:
                ambiguous[f"{w} -> {'/'.join(c)}"] += 1
            if r and vocab[lw] and vocab[r] < DOMINANCE * vocab[lw]:
                r = None          # the printed word is a real word in its own right
            cache[lw] = r
        r = cache[lw]
        if r is None:
            return w
        fixed[f"{w} -> {r}"] += 1
        return match_case(w, r)

    out = WORD.sub(sub, text)
    return out, fixed, ambiguous


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--only", nargs="+", required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    vocab = vocabulary(args.raw_dir, set(args.only))
    lines = []
    for slug in args.only:
        fs = glob.glob(str(args.raw_dir / "*" / slug / f"{slug}-full.md"))
        if not fs:
            print(f"{slug}: not found", file=sys.stderr)
            continue
        f = Path(fs[0])
        text = f.read_text()
        out, fixed, amb = repair_text(text, vocab)
        lines.append(f"{slug}: {sum(fixed.values())} words repaired ({len(fixed)} distinct), "
                     f"{sum(amb.values())} ambiguous left as printed")
        lines += [f"  fixed {n:4}  {k}" for k, n in fixed.most_common()]
        lines += [f"  AMBIG {n:4}  {k}" for k, n in amb.most_common()]
        if args.apply:
            f.write_text(out)
    print("\n".join(lines[:1] + [l for l in lines[1:] if not l.startswith("  ")]))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text("\n".join(lines) + "\n")
    else:
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
