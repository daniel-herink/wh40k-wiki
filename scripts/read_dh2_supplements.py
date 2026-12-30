"""read_dh2_supplements.py -- the d100 tables of the four Dark Heresy 2 Character Creation Supplements, read by the position of the words -> data/dh2_supplements.json.

The text layer runs the columns together; the positions are exact. Every table has to cover 01-100 without a gap and to have a text in every cell, or the script stops.
{"home-worlds": {slug: {kind: {"book", "page", "head", "rows"}}}, "backgrounds": {slug: ...}}
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import fitz

STORY = {("dh2-enemies-beyond-character-creation-supplement", 8)}      # a story stands to the right of the table
ROLL = re.compile(r"^(\d\d)\s?[–-]\s?(\d{2,3})$")
CORE = ["feral-world", "forge-world", "highborn", "hive-world", "shrine-world", "void-born"]
BOOKS = {
    "dh2-character-creation-supplement": None,
    "dh2-enemies-within-character-creation-supplement": (["agri-world", "feudal-world", "frontier-world"], ["adepta-sororitas-dh2", "mutant-dh2"]),
    "dh2-enemies-without-character-creation-supplement": (["death-world", "garden-world", "research-station"], ["heretek-dh2", "imperial-navy-dh2", "rogue-trader-fleet-dh2"]),
    "dh2-enemies-beyond-character-creation-supplement": (["daemon-world", "penal-colony", "quarantine-world"], ["exorcised-dh2"]),
}
BUILD, COLOUR = ["d100 Roll", "Build", "Male", "Female"], ["d100 Roll", "Skin", "Hair", "Eyes"]


def layout(book):
    """[(page, kind, pages below each other: the pages or worlds side by side, cells of each)] in the order of the tables on the page"""
    if BOOKS[book]:
        w, b = BOOKS[book]
        return [*((3, "build", [x], 3) for x in w), (3, "age", w, 1), *((4, "colouration", [x], 3) for x in w), (4, "quirks", w, 1), (5, "superstitions", w[:1], 1), *((6, "superstitions", [x], 1) for x in w[1:]),
                (7, "mementos", w, 1), (8, "mementos", b, 1)]
    pairs = [CORE[i:i + 2] for i in (0, 2, 4)]
    return [*((4, "build", x, 3) for x in pairs), (5, "age", CORE, 1), *((6, "colouration", x, 3) for x in pairs), (7, "quirks", CORE, 1),
            *((p, "superstitions", [x], 1) for p, x in zip((8, 9, 10, 10, 11, 11), CORE)), (12, "mementos", CORE[:3], 1), (13, "mementos", CORE[3:], 1),
            (14, "mementos", ["adeptus-administratum-dh2", "adeptus-arbites-dh2", "adeptus-astra-telepathica-dh2"], 1),
            (15, "mementos", ["adeptus-mechanicus-dh2", "adeptus-ministorum-dh2", "imperial-guard-dh2", "outcast-dh2"], 1)]


def tables_of(page, story=False):
    """The words of a page -> tables, each a list of (roll, y, words); a new table starts where the rolls start again at 01."""
    words = [(w[0], (w[1] + w[3]) / 2, w[2], w[4]) for w in page.get_text("words")]
    middle = page.rect.width / 2
    if story:
        words = [w for w in words if w[0] < middle - 5]
    if any(x > middle and ROLL.match(t) for x, _, _, t in words):      # two columns of tables
        return [t for half in (0, 1) for t in tables_in([w for w in words if (w[0] > middle) == bool(half)])]
    return tables_in(words)


def tables_in(words):
    rolls = sorted((y, x, t) for x, y, _, t in words if ROLL.match(t))
    groups = []
    for r in rolls:
        if r[2].startswith("01"):
            groups.append([])
        groups[-1].append(r)
    out = []
    for g in groups:
        rows = {r: [] for r in g}
        gap = min(b[0] - a[0] for a, b in zip(g, g[1:]))
        for x, y, x1, t in words:
            r = min(g, key=lambda r: abs(r[0] - y))
            if x > r[1] + 15 and abs(r[0] - y) <= max(gap / 2 + 1, 7):
                rows[r].append((x, y, x1, t))
        out.append(rows)
    return out


def grid(rows, n, where):
    """Cut the words of each row into n cells; a column begins where the pieces of most rows begin."""
    starts = Counter()
    for ws in rows.values():
        for y in {round(w[1]) for w in ws}:
            line = sorted(w for w in ws if round(w[1]) == y)
            for a, b in zip([None, *line], line):
                if a is None or b[0] - a[2] > 6:
                    starts[round(b[0])] += 1
    cols = []
    for x, _ in starts.most_common():
        if all(abs(x - c) > 12 for c in cols):
            cols.append(x)
        if len(cols) == n:
            break
    cols.sort()
    if len(cols) != n:
        raise SystemExit(f"{where}: {len(cols)} columns, not {n}")
    out = []
    for (y, x, roll), ws in rows.items():
        cells = [[] for _ in cols]
        for w in ws:
            cells[max((i for i, c in enumerate(cols) if c <= w[0] + 4), default=0)].append(w)
        out.append([roll.replace("-", "–"), *(" ".join(w[3] for w in sorted(c, key=lambda w: (round(w[1]), w[0]))) for c in cells)])
    return out


def whole(rows, where):
    at = 0
    for r in rows:
        a, b = map(int, ROLL.match(r[0]).groups())
        if a != at + 1 or any(not c for c in r[1:]) and a != 97:
            raise SystemExit(f"{where}: {r}")
        at = b
    if at != 100:
        raise SystemExit(f"{where}: ends at {at}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--collection-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("data/dh2_supplements.json"))
    args = ap.parse_args()
    man = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    data = {"home-worlds": {}, "backgrounds": {}}
    for book in BOOKS:
        doc, queue = fitz.open(args.collection_dir / man[book]["path"]), {}
        for page, kind, who, each in layout(book):
            where = f"{book} p. {page} {kind} {who}"
            if page not in queue:
                queue[page] = tables_of(doc[page - 1], (book, page) in STORY)
            if not queue[page]:
                raise SystemExit(f"{where}: no table left")
            rows = queue[page].pop(0)
            last = [r for r in rows if kind == "quirks" and r[2].startswith("97")]
            twice = " ".join(w[3] for r in last for w in sorted(rows.pop(r), key=lambda w: (round(w[1]), w[0])))
            g = grid(rows, len(who) * each, where)
            for i, slug in enumerate(who):
                part = [[r[0], *r[1 + i * each:1 + (i + 1) * each]] for r in g]
                if twice:
                    part.append(["97–100", twice])
                whole(part, where)
                head = {"build": BUILD, "colouration": COLOUR, "age": ["d100 Roll", "Age"], "quirks": ["d100 Roll", "Quirk"], "superstitions": ["d100 Roll", "Belief"], "mementos": ["d100 Roll", "Memento"]}[kind]
                data["backgrounds" if slug.endswith("-dh2") else "home-worlds"].setdefault(slug, {})[kind] = {"book": book, "page": page, "head": head, "rows": part}
        if left := {p: len(q) for p, q in queue.items() if q}:
            raise SystemExit(f"{book}: tables without a place {left}")
    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    print({k: len(v) for k, v in data.items()}, sum(len(t["rows"]) for f in data.values() for s in f.values() for t in s.values()), "rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
