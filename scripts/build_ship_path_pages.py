#!/usr/bin/env python3
"""build_ship_path_pages.py -- entities/ship-and-warrant-path/: the Rogue Trader Ship and Warrant Path (Into the Storm p34-45).

One page per choice, an index page per stage, and a page with the general rules and the chart. The chart is in
data/ship_path.json; the build stops when its numbers differ from the text or a heading is not known.

Usage: python scripts/build_ship_path_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_item_pages import not_official, slugify, source_label  # noqa: E402
from build_origin_pages import front, join, load, spaced  # noqa: E402
from build_talent_pages import key  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FOLDER = MAIN = "ship-and-warrant-path"
POINTS = re.compile(r"\s*Ship Points: (\d+)\s+Profit Factor: (\d+)\s*(.*)$", re.S)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    d = json.loads((ROOT / "data/ship_path.json").read_text())
    b, stages, today, folder = d["book"], d["stages"], dt.date.today().isoformat(), args.out / FOLDER
    taken = {p.stem for p in args.out.rglob("*.md") if p.parent != folder}
    lab = lambda x: source_label({"slug": x, "line": meta[x]["line"]}, meta) + not_official({"slug": x}, meta)      # noqa: E731
    cite = lambda ps: f"_Source: {lab(b)}, p. {min(ps)}" + (f"–{max(ps)}" if max(ps) != min(ps) else "") + "_"     # noqa: E731
    chart_source = f"_Source: {lab(b)}, p. 34–35; names corrected by {lab(d['errata']['book'])}, p. {d['errata']['page']}_"

    # headings -> [(page, paragraph)]
    choices = {key(c[1]): c[1] for s in stages for c in s["row"]}
    heads = {**choices, **{key(s["name"]): s["name"] for s in stages}, **{key(k): v for k, v in d["boxes"].items()}}
    parts, cur, names = {"rules": []}, "rules", []
    unused = set(d["fix"])
    for p, x in load(args.raw_dir, meta[b]):
        if not 34 <= p <= 45 or p == 35:
            continue
        for a, new in d["fix"].items():
            if a in x:
                x, unused = x.replace(a, new), unused - {a}
        k = key(x) if x.startswith("#") else ""
        if k in heads:
            cur = heads[k]
            parts[cur] = []
        elif x.startswith("#") and cur != "rules":
            raise SystemExit(f"p{p}: unexpected heading {x!r}")
        else:
            parts[cur].append((p, x))
    for frm, start, to in d["back"]:                         # text that a box interrupts
        n = next((n for n, (_, x) in enumerate(parts[d["boxes"][frm]]) if x.startswith(start)), None)
        if n is None:
            raise SystemExit(f"not found: {start!r}")
        parts[to] += parts[d["boxes"][frm]][n:]
        del parts[d["boxes"][frm]][n:]
    if unused or set(heads.values()) - set(parts):
        raise SystemExit(f"unused fixes {unused}, headings not found {set(heads.values()) - set(parts)}")

    slug = lambda n: slugify(n) + ("-warrant-path" if slugify(n) in taken else "")                                  # noqa: E731
    to = lambda n: f"[{n}]({slug(n)}.md)"                                                                          # noqa: E731
    pages = {}
    for r, s in enumerate(stages):
        near = lambda row, at: [c for c in row if abs(c[0] - at) <= 1]                                             # noqa: E731
        special = {}
        for at, name, sp, pf in s["row"]:
            ps = sorted({p for p, _ in parts[name]})
            m = POINTS.search("\n\n".join(join([x for _, x in parts[name]])))
            if not m or (int(m[1]), int(m[2])) != (sp, pf):
                raise SystemExit(f"{name}: points {m and m.groups()} are not {sp}, {pf} as on the chart")
            text = m.string[:m.start()].strip().split("\n\n")
            special[name] = m[3].strip()
            out = front(name, slug(name), "ship-path", [FOLDER, slugify(s["name"])], ["rt"], [f"rt/{b} p{p}" for p in sorted({*ps, 35})], today)
            out += [f"# {name}", "", f"[Ship and Warrant Path]({MAIN}.md) stage: {to(s['name'])}", "", "## Effect", "", f"- **Ship Points:** {sp}", f"- **Profit Factor:** {pf}"]
            out += ([f"- **Special:** {special[name]}"] if special[name] else []) + ["", "## Background", ""] + spaced(text) + [cite(ps), ""]
            out += [f"## Where {name} fits on the path", "", "| Stage | Choices |", "|---|---|"]
            if r:
                out.append(f"| {to(stages[r - 1]['name'])}: you can come from | {', '.join(to(c[1]) for c in near(stages[r - 1]['row'], at))} |")
            if r + 1 < len(stages):
                out.append(f"| {to(stages[r + 1]['name'])}: you can take next | {', '.join(to(c[1]) for c in near(stages[r + 1]['row'], at))} |")
            old = d["chart_names"].get(name)
            out += [""] + ([f"The chart (p. 35) prints this choice as “{old}”. The errata corrects the name to {name}.", ""] if old else []) + [chart_source, ""]
            pages[folder / f"{slug(name)}.md"] = out
        ps = sorted({p for p, _ in parts[s["name"]]})
        out = front(s["name"], slug(s["name"]), "index", [FOLDER, "index"], ["rt"], [f"rt/{b} p{p}" for p in [*ps, 35]], today)
        out += [f"# {s['name']}", "", f"Stage {r + 1} of {len(stages)} of the [Ship and Warrant Path]({MAIN}.md).", ""] + spaced(join([x for _, x in parts[s["name"]]])) + [cite(ps), ""]
        out += ["## Choices", "", "In the order of the chart, left to right.", "", "| Choice | Ship Points | Profit Factor | Special |", "|---|---|---|---|"]
        out += [f"| {to(n)} | {sp} | {pf} | {special[n] or '—'} |" for _, n, sp, pf in s["row"]] + ["", chart_source, ""]
        pages[folder / f"{slug(s['name'])}.md"] = out

    rules = parts["rules"]
    i = next(i for i, (_, x) in enumerate(rules) if x.startswith("“"))                                             # after the chapter title
    names = {"EXAMPLE": "Example", "PROFIT FACTOR": "Profit Factor", "USING THE PATH": "Using the path", "STARTING PROFIT": "Starting Profit", "SHIP POINTS": "Ship Points"}
    text = []
    for x in join([x for _, x in rules[i:]]):
        if x.startswith("#"):
            x = "### " + names[x.lstrip("# ")]
        text += re.split(r"(?<=”) (?=[–—])", x)
    out = front("Ship and Warrant Path", MAIN, "index", [FOLDER, "index"], ["rt"], [f"rt/{b} p{p}" for p in (34, 35, 36, 44)], today)
    out += ["# Ship and Warrant Path", "", "How a Rogue Trader group sets its starting Ship Points and Profit Factor. Make one choice in each stage, from top to bottom.", "", "## Chart", "",
            "From one stage to the next you may go to the choice straight below or to one beside it. SP is Ship Points, PF is Profit Factor.", ""]
    span = range(min(c[0] for s in stages for c in s["row"]), max(c[0] for s in stages for c in s["row"]) + 1)
    out += ["| Stage |" + " |" * len(span), "|---|" + "---|" * len(span)]
    for s in stages:
        row = {c[0]: c for c in s["row"]}
        out.append(f"| **{to(s['name'])}** | " + " | ".join(f"{to(row[k][1])}<br>SP {row[k][2]}, PF {row[k][3]}" if k in row else "" for k in span) + " |")
    out += ["", chart_source, "", "## Rules", ""] + spaced(text) + [cite([34]), ""]
    for h in d["boxes"].values():
        lvl = "###" if h.startswith("Option") else "##"
        out += [f"{lvl} {h}", ""] + spaced(join([x for _, x in parts[h]]))
        if h.startswith(("Archeotech", "Option 3")):
            out += [cite([p for p, _ in parts[h]]), ""]
    pages[folder / f"{MAIN}.md"] = out

    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)                # only now: a failed check leaves the old pages alone
    for f, x in pages.items():
        write_page(f, "\n".join(x).rstrip() + "\n", previous.get(f))
    print(f"{len(choices)} choices, {len(stages)} stage pages, 1 rules page")
    return 0


if __name__ == "__main__":
    sys.exit(main())
