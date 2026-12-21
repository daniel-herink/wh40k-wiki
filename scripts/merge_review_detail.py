#!/usr/bin/env python3
"""Expand logs/item_merge_review.txt into a side-by-side review sheet.

For every near-duplicate pair, print each name's wiki location, its stat rows (source book + page + values) and
the first part of its description, so the pair can be judged without opening the pages.

    merge_review_detail.py --entities entities --review logs/item_merge_review.txt --out logs/merge_review_detail.md

Or, for hand-picked pairs with a suggestion and a "Decision:" line each:
    merge_review_detail.py --entities entities --pairs data/bc_astartes_review_pairs.json --out docs/NAME.md
--pairs refuses to overwrite an existing file, since it may hold the user's decisions.
"""
import argparse
import json
import re
from pathlib import Path

PAIR_RE = re.compile(r"^(\w[\w-]*)\s+([\d.]+)\s+(['\"])(.+?)\3\s+vs\s+(['\"])(.+?)\5\s*$")
SNIPPET = 400


def index_entities(root: Path) -> dict[str, list[dict]]:
    """name -> [{where, rows, desc}] from item pages (title) and gear category pages (## sections)."""
    idx: dict[str, list[dict]] = {}
    for f in sorted(root.rglob("*.md")):
        text = f.read_text()
        rel = f.relative_to(root).as_posix()
        if "type: gear-category" in text[:400]:
            parts = re.split(r"^## (?!#)(.+)$", text, flags=re.M)
            for i in range(1, len(parts), 2):
                idx.setdefault(parts[i].strip(), []).append(entry(f"{rel} § {parts[i].strip()}", parts[i + 1],
                                                                  "### Description"))
        else:
            m = re.search(r'^title: "(.*)"', text, re.M)
            if m:
                idx.setdefault(m.group(1), []).append(entry(rel, text, "## Description"))
    return idx


def entry(where: str, body: str, desc_head: str) -> dict:
    stats, _, desc = body.partition(desc_head)
    rows = [ln for ln in stats.splitlines() if ln.startswith("|")]
    desc_lines = [ln for ln in desc.splitlines()
                  if ln.strip() and not ln.startswith(("#", "_Source", "Same text in"))]
    srcs = re.findall(r"^_Source: (.+?)_$", desc, re.M)
    return {"where": where, "rows": rows, "desc": " ".join(desc_lines)[:SNIPPET], "desc_src": srcs[:1]}


def render(name: str, idx) -> list[str]:
    hits = idx.get(name)
    if not hits:
        return [f"**{name}**: not found in entities (renamed since the log was written?)", ""]
    out = []
    for h in hits:
        out += [f"**{name}**  ({h['where']})", ""]
        out += h["rows"] or ["(no stat table)"]
        out.append("")
        if h["desc"]:
            out += [f"> {h['desc']}{'…' if len(h['desc']) >= SNIPPET else ''}"
                    + (f"  _({h['desc_src'][0]})_" if h["desc_src"] else ""), ""]
        else:
            out += ["> (no description linked)", ""]
    return out


def render_pairs(doc: dict, idx) -> tuple[str, int, list[str]]:
    out, n, missing = [f"# {doc['title']}", "", doc["intro"], ""], 0, []
    for sec in doc["sections"]:
        out += [f"## {sec['title']} ({len(sec['pairs'])})", ""]
        if sec.get("intro"):
            out += [sec["intro"], ""]
        for x, y, note in sec["pairs"]:
            n += 1
            missing += [m for m in (x, y) if m not in idx]
            out += [f"### {n}. {x}  vs  {y}", "", f"{note}.", "", "Decision: ", ""]
            out += render(x, idx) + render(y, idx) + ["---", ""]
    return "\n".join(out) + "\n", n, missing


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entities", type=Path, required=True)
    ap.add_argument("--review", type=Path)
    ap.add_argument("--pairs", type=Path, help="JSON of hand-picked pairs (see module docstring)")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--groups", type=Path, help="optional: 'group<TAB>a<TAB>b' lines to section the output")
    a = ap.parse_args()
    if not (a.review or a.pairs):
        ap.error("one of --review / --pairs is required")
    idx = index_entities(a.entities)
    if a.pairs:
        if a.out.exists():
            ap.error(f"{a.out} exists and may hold decisions; choose another name")
        text, n, missing = render_pairs(json.loads(a.pairs.read_text()), idx)
        a.out.write_text(text)
        print(f"{n} pairs -> {a.out}; names not found: {missing or 'none'}")
        return 0
    pairs = [m.groups() for ln in a.review.read_text().splitlines() if (m := PAIR_RE.match(ln))]
    groups: dict[tuple[str, str], str] = {}
    order: list[str] = []
    if a.groups:
        for ln in a.groups.read_text().splitlines():
            if ln.strip() and not ln.startswith("#"):
                g, x, y = ln.split("\t")
                groups[(x, y)] = g
                if g not in order:
                    order.append(g)
    order.append("Other")
    out = ["# Near-duplicate review", "",
           "Each pair: where it lives in the wiki, its stat rows (book, page, values), and the opening of its",
           "description. Nothing here is merged; merging = one line in data/aliases.json.", ""]
    n = 0
    for g in order:
        sel = [p for p in pairs if groups.get((p[3], p[5]), "Other") == g]
        if not sel:
            continue
        out += [f"## {g} ({len(sel)})", ""]
        for kind, score, _, x, _, y in sel:
            n += 1
            out += [f"### {n}. {x}  vs  {y}   [{kind}, similarity {score}]", ""]
            out += render(x, idx) + render(y, idx) + ["---", ""]
    a.out.write_text("\n".join(out) + "\n")
    print(f"{n} pairs -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
