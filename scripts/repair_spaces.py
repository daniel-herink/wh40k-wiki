#!/usr/bin/env python3
"""repair_spaces.py -- remove stray spaces inside words, in the prose of every book (raw/LINE/BOOK/BOOK-full.md)

  ligature  "benef icial" -> "beneficial": the font leaves a gap after ff/fi/fl. Joined when the whole word is known.
  hyphen    "Battle- Brother" -> "Battle-Brother": a line break after a hyphen. "two- and three-" is left alone.
            A word broken at the line end ("Climb- ing") loses the hyphen too.
  spaced    "t h a n" -> "than": letter-spaced type. Joined only when the result is a known word.
  piece     "effe ct" -> "effect": one piece is (nearly) never a word anywhere, the joined word is common.
Known word = found in the prose of the whole corpus, so a book need not print the word whole itself
(extract_prose.fix_split_ligatures() only knows its own book). Table rows are not touched.
Handwriting-style notes with spaces in nearly every word ("rines o f the Imp erium") are only partly repaired.

Usage: python scripts/repair_spaces.py --raw-dir raw [--apply] [--report FILE]     (extract_prose.py runs it by itself)
"""
import argparse
import collections
import functools
import re
from pathlib import Path

LIG = re.compile(r"\b([A-Za-z]*f) ([fil][a-z]*)\b")
HYPHEN = re.compile(r"(?<=[A-Za-z])- (?!(?i:and|or|to|nor|but|as|the|in|a|is|of|not|on|I)\b)(?=[A-Za-z])")
APOSTROPHE = re.compile(r"(?<=[a-z][’']) s\b(?! [a-z] )")          # "the user’ s blood"
SPACED = re.compile(r"(?<![A-Za-z’'])[A-Za-z](?: [a-z]){3,}(?![A-Za-z’'])")
PAIR = re.compile(r"(?<![A-Za-z’'-])(?=([A-Za-z]+) ([a-z]+)(?![A-Za-z’'-]))")


def vocabulary(raw_dir: Path) -> collections.Counter:
    v = collections.Counter()
    for f in raw_dir.glob("*/*/*-full.md"):
        v.update(re.findall(r"[a-z]+", f.read_text().lower()))
    return v


@functools.lru_cache(maxsize=1)
def cached_vocabulary(raw_dir: Path) -> collections.Counter:
    return vocabulary(raw_dir)


def repair_text(text: str, v: collections.Counter) -> tuple[str, collections.Counter]:
    done = collections.Counter()

    def lig(m):
        a, b = m[1].lower(), m[2].lower()
        known = v[a + b] >= 2 and min(v[a], v[b]) * 2 < v[a + b]
        # rare words ("rif lemen", "sanctif ies"): neither half is a word
        if (known or (max(v[a], v[b]) <= 30 and not a.endswith("proof") and b != "improv")) and a not in ("of", "if", "off", "half", "self"):
            done[f"ligature: {m[0]}"] += 1
            return m[1] + m[2]
        return m[0]

    def spaced(m):
        w = m[0].replace(" ", "")
        if v[w.lower()] < 5:
            if m[0][:2] in ("a ", "A ", "I ") and v[w[1:].lower()] >= 5:
                return m[0][:2] + w[1:]
            return m[0]
        done[f"spaced: {m[0]}"] += 1
        return w

    def hyphen(m):
        a = re.search(r"[A-Za-z]+$", m.string[:m.start()])[0]
        b = re.match(r"[A-Za-z]+", m.string[m.end():])[0]
        # a word broken at the line end ("Climb- ing"): a half that is no word, and the whole is one
        broken = b.islower() and v[(a + b).lower()] >= 5 and min(v[a.lower()], v[b]) * 4 < v[(a + b).lower()]
        done[f"{'broken' if broken else 'hyphen'}: {a}- {b}"] += 1
        return "" if broken else "-"

    def pieces(line):
        out, at = [], 0
        for m in PAIR.finditer(line):
            a, b = m[1].lower(), m[2].lower()
            if m.start() < at or v[a + b] < 20 or a in ("and", "be", "a", "i", "heat", "food"):   # real words before a rare one
                continue
            if min(v[a], v[b]) <= 6 and v[a + b] > 20 * min(v[a], v[b]):
                done[f"piece: {m[1]} {m[2]}"] += 1
                out.append(line[at:m.end(1)])
                at = m.end(1) + 1
        return "".join(out) + line[at:]

    lines = []
    for ln in text.split("\n"):
        if not ln.startswith(("|", "<!--")):
            ln = SPACED.sub(spaced, LIG.sub(lig, ln))
            ln, n = APOSTROPHE.subn("s", ln)
            if n:
                done["apostrophe"] += n
            ln = pieces(HYPHEN.sub(hyphen, ln))
        lines.append(ln)
    return "\n".join(lines), done


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--report", type=Path)
    a = ap.parse_args()
    v, total = vocabulary(a.raw_dir), collections.Counter()
    for f in sorted(a.raw_dir.glob("*/*/*-full.md")):
        old = f.read_text()
        new, done = repair_text(old, v)
        total += done
        if a.apply and new != old:
            f.write_text(new)
    kinds = collections.Counter()
    for k, n in total.items():
        kinds[k.split(":")[0]] += n
    print("stray spaces:", dict(kinds))
    if a.report:
        a.report.write_text("\n".join(f"{n:5}  {k}" for k, n in sorted(total.items(), key=lambda x: (x[0].split(":")[0], -x[1]))) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
