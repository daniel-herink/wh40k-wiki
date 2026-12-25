#!/usr/bin/env python3
"""build_regiment_option_pages.py -- entities/regiment-creation/: the options for creating an Only War regiment.

One page per type of option (officers, regiment types, training doctrines, special equipment doctrines, drawbacks) with every
option in full, plus pages for the standard kit, mixed regiments and the creation rules. Home worlds have their own pages.
Each option's cost is checked against the cost table of its book; a difference has to be listed in COST_DIFFERS.

Usage: python scripts/build_regiment_option_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_background_pages import linker, names  # noqa: E402
from build_item_pages import not_official, slugify, source_label  # noqa: E402
from build_origin_pages import front, join, load, section, spaced  # noqa: E402
from build_talent_pages import key, title as nice  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CORE, HAMMER, SHIELD, ERRATA = "ow-core-rulebook", "ow-hammer-of-the-emperor", "ow-shield-of-humanity", "ow-only-war-living-errata-v1-0-hqfin"
FOLDER = "regiment-creation"
# type -> (title, what the index says, [(book, first page, last page, heading before, heading after, caption of the cost table)])
TYPES = {
    "commanding-officers": ("Commanding Officers", "Choose one.", [(CORE, 64, 64, "COMMANDING OFFICER", None, "Table 2–2")]),
    "regiment-types": ("Regiment Types", "Choose one. It counts as one of the three doctrines.", [
        (CORE, 65, 66, "REGIMENT TYPE", None, "Table 2–3"), (HAMMER, 41, 42, "Regiment Types", "Training Doctrines", "Table 1–2"), (SHIELD, 33, 34, "Regiment Types", "Training Doctrines", "Table 1–2")]),
    "training-doctrines": ("Training Doctrines", "Optional. No more than three doctrines in total, the regiment type included.", [
        (CORE, 67, 67, "TRAINING DOCTRINES", None, "Table 2–4"), (HAMMER, 42, 43, "Training Doctrines", None, "Table 1–3"), (SHIELD, 34, 35, "Training Doctrines", None, "Table 1–3")]),
    "special-equipment-doctrines": ("Special Equipment Doctrines", "Optional. No more than three doctrines in total, the regiment type included.", [
        (CORE, 68, 68, "SPECIAL EQUIPMENT DOCTRINES", None, "Table 2–5"), (HAMMER, 44, 44, "Special Equipment Doctrines", None, "Table 1–4"), (SHIELD, 36, 37, "Special Equipment Doctrines", "NEW REGIMENTAL DRAWBACKS", "Table 1–4")]),
    "drawbacks": ("Regimental Drawbacks", "Optional. One drawback, which gives extra points.", [
        (HAMMER, 45, 48, "REGIMENTAL DRAWBACKS", None, "Table 1–5"), (SHIELD, 37, 39, "NEW REGIMENTAL DRAWBACKS", None, "Table 1–5")]),
}
LABELS = {"Cost": "Cost", "Regiment Points": "Regiment Points", "Characteristics": "Characteristics", "Starting Skills": "Starting Skills", "Starting Skill": "Starting Skills",
          "Starting Talents": "Starting Talents", "Starting Talent": "Starting Talents", "Talents": "Starting Talents", "Starting Aptitude": "Starting Aptitude", "Aptitude": "Starting Aptitude",
          "Standard Regimental Kit": "Standard Kit", "Standard Kit": "Standard Kit", "Special": "Special"}
OWN = ["Untimely Inquiries", "Beyond Redemption", "Code of Honour", "Seeking Redemption", "Dead Soldiers Walking", "Pride Over Life", "Orders of Fools", "Survivor’s Guilt", "Last Survivors", "Bad Reputation",
       "Overworked and Underfed", "Mental Trauma", "Limited Numbers", "Unwilling", "In the Shadows of the Ecclesiarchy’s Light", "Hopelessly Primitive", "Waste of Resources", "The Touch of the Warp",
       "Enemies of the Imperium", "Officially Nonexistent", "Lost Time"]                                              # names of the drawbacks' own rules
LABEL = re.compile(r"(?:^|(?<= ))(" + "|".join(re.escape(x) for x in sorted([*LABELS, *OWN], key=len, reverse=True)) + r"): ?(?=\S)")
COST_DIFFERS = {"Scarred by Loss": (2, 4)}                   # entry, table: both are printed so (Hammer of the Emperor p48, p45)
ORDER = ["Cost", "Regiment Points", "Characteristics", "Starting Aptitude", "Starting Skills", "Starting Talents", "Standard Kit", "Special"]
KIT = re.compile(r"(?P<item>(?:Improve|Replace|Add) .+?) (?P<cost>\d{1,2})(?= (?:Improve|Replace|Add|May|Penitent|Combat Drugs|Sharpshooters|GM’s)|$)(?P<limit> (?:May only be taken (?:once|twice)\.?|Penitent regiments|Combat Drugs doctrine|Sharpshooters doctrine|GM’s Discretion))?")
KIT_FIX = [("to 5 Good Craftsmanship", "to Good Craftsmanship 5"), ("to Best 10 Craftsmanship", "to Best Craftsmanship 10"),
           ("with a combat Line Infantry, Light Infantry, 10 shotgun (Main Weapon) and 4 clips Siege Infantry or Drop Infantry", "with a combat shotgun (Main Weapon) and 4 clips 10")]     # cells of two lines
KIT_LIMIT = {"combat shotgun": "Line Infantry, Light Infantry, Siege Infantry or Drop Infantry"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    notes = {(n["book"], n["page"]): n for n in json.loads((ROOT / "data/ow_notes.json").read_text())}
    books = {b: [(p, x) for p, x in load(args.raw_dir, meta[b]) if x[:60] not in notes.get((b, p), {}).get("drop", [])] for b in (CORE, HAMMER, SHIELD, ERRATA)}
    today, pages, folder = dt.date.today().isoformat(), {}, args.out / FOLDER
    lab = lambda b: source_label({"slug": b, "line": meta[b]["line"]}, meta) + not_official({"slug": b}, meta)      # noqa: E731
    cite = lambda b, p, q: f"_Source: {lab(b)}, p. {p}" + (f"–{q}" if q != p else "") + "_"                          # noqa: E731
    talent = linker(names(args.out / "talents"))

    def errata(start):
        hit = [(p, x) for p, x in books[ERRATA] if x.startswith(start)]
        if len(hit) != 1:
            raise SystemExit(f"errata: {len(hit)} paragraphs start with {start!r}")
        return hit[0]

    def page(slug, title, intro, body, sources):
        pages[folder / f"{slug}.md"] = front(title, slug, "ow-regiment-creation", ["regiment-creation"], ["ow"], [f"ow/{b} p{p}" for b, p in sources], today) + [f"# {title}", ""] + intro + body

    def costs(sec, caption, where):
        n = next((n for n, (_, x) in enumerate(sec) if x.startswith(caption + ":")), None)
        if n is None:
            raise SystemExit(f"{where}: no {caption}")
        row = re.sub(r"^.*?(?:Cost|Extra Points) ", "", sec[n + 1][1])
        return n, {key(a): (a, int(c)) for a, c in re.findall(r"(\D+?) (\d+)(?: |$)", row)}

    index = {}
    for slug, (title, hint, parts) in TYPES.items():
        body, table, sources, seen = [], [], [], set()
        for b, first, last, start, stop, caption in parts:
            where = f"{title}, {b}"
            sec = section(books[b], first, last, start, stop)
            n, listed = costs(sec, caption, where)
            intro, entries, cur = [x for _, x in sec[:n]], [], None
            for p, x in sec[n + 2:]:
                if x.startswith("#"):
                    if key(x) not in listed:
                        if len(entries) == len(listed):
                            break                            # the next part of the chapter
                        raise SystemExit(f"{where}: heading not in the table: {x!r}")
                    cur = [listed[key(x)][0], p, p, []]
                    entries.append(cur)
                elif cur:
                    cur[2] = p
                    cur[3].append(x)
                else:
                    intro.append(x)
            if [key(e[0]) for e in entries] != [k for k in listed] and {key(e[0]) for e in entries} != set(listed):
                raise SystemExit(f"{where}: not found: {set(listed) - {key(e[0]) for e in entries}}")
            body += [f"## {lab(b)}", ""] + spaced([y for x in join(intro) for y in re.split(r"(?<=”) (?=[–—])", x)])
            for name, p, q, xs in entries:
                text = "\n".join(join(xs))
                at = list(LABEL.finditer(text.replace("\n", " ")))
                flat = text.replace("\n", " ")
                lead, got = (flat[:at[0].start()].strip() if at else ""), []
                for m, z in zip(at, at[1:] + [None]):
                    got.append([m[1], flat[m.end():z.start() if z else len(flat)].strip()])
                f, own, foot = {}, [], ""
                for h, v in got:
                    if h in OWN:
                        own.append((h, v))
                        continue
                    h = LABELS[h]
                    if h in f:
                        raise SystemExit(f"{where}: {name}: {h} twice")
                    f[h] = v
                for h in list(f):                            # "† When selecting this ..." belongs under the rules
                    if (m := re.search(r" ?†\s?When selecting ", f[h])):
                        f[h], foot = f[h][:m.start()], f[h][m.start():].strip()
                points = f.get("Cost", f.get("Regiment Points", ""))
                m = re.fullmatch(r"(\d+)(?: points?)?\.?( ?†)?", points)
                c = listed[key(name)][1]
                if not m or not lead:
                    raise SystemExit(f"{where}: {name}: not read: {points!r} {lead[:60]!r}")
                if int(m[1]) != c and COST_DIFFERS.get(name) != (int(m[1]), c):
                    raise SystemExit(f"{where}: {name}: costs {m[1]}, table says {c}")
                if name in seen:
                    raise SystemExit(f"{title}: {name} twice")
                seen.add(name)
                body += [f"### {name}", ""]
                for h in ORDER:
                    if h in f:
                        v = talent(f[h]) if h == "Starting Talents" else f[h]
                        if h in ("Cost", "Regiment Points"):
                            h, v = ("Cost" if h == "Cost" else "Extra points"), m[1] + (" †" if m[2] else "") + (f" here, {c} in the table on p. {first}" if int(m[1]) != c else "")
                        body += [f"**{h}:** {v}", ""]
                body += [y for h, v in own for y in (f"**{h}:** {v}", "")] + ([foot, ""] if foot else [])
                if name == "Scarred by Loss":
                    body += ["_Note: 2 is the value the book itself uses. The Belladon 81st (p. 32) take this drawback, and their printed total of 12 is only right with 2 points._", ""]
                if name == "Vanguard":
                    ep, ex = errata("Standard Regimental Kit (Vanguard Doctrine)")
                    body += [f"**Errata:** {ex}", "", cite(ERRATA, ep, ep), ""]
                    sources.append((ERRATA, ep))
                body += [lead, "", cite(b, p, q), ""]
                sources += [(b, y) for y in range(p, q + 1)]
                given = "; ".join(filter(None, [f.get("Characteristics", "").rstrip("."), f.get("Starting Aptitude", "") and "Aptitude: " + f["Starting Aptitude"], f.get("Starting Skills", "").rstrip("."), talent(f.get("Starting Talents", "").rstrip(".")),
                                                "standard kit" if "Standard Kit" in f else "", "special rule" if "Special" in f and slug != "drawbacks" else "", ", ".join(h for h, _ in own)]))
                table.append((name, f"{m[1]} or {c}" if int(m[1]) != c else str(c), given, b, p))
        head = ["| Option | " + ("Extra points" if slug == "drawbacks" else "Cost") + " | Gives | Source |", "|---|---|---|---|"]
        rows = [f"| [{n}](#{re.sub(r'[^a-z0-9 -]', '', n.lower()).replace(' ', '-')}) | {c} | {g} | {lab(b)}, p. {p} |" for n, c, g, b, p in table]
        page(slug, f"{title} (OW)", [f"Part of [regiment creation]({FOLDER}.md). {hint}", "", "## At a glance", ""] + head + rows + [""], body, sources)
        index[slug] = (title, hint, len(table), min(int(c.split(" ")[0]) for _, c, *_ in table), max(int(c.split(" ")[-1]) for _, c, *_ in table))

    # standard kit
    sec = section(books[CORE], 69, 70, "STANDARD REGIMENTAL GUARDSMAN KIT", None)
    n = next(n for n, (_, x) in enumerate(sec) if x.startswith("Table 2–6"))
    row = re.sub(r"^Item or Upgrade Cost Limitations ", "", " ".join(x for _, x in sec[n + 1:]))
    for a, new in KIT_FIX:
        if row.count(a) != 1:
            raise SystemExit(f"kit table: {row.count(a)} times {a!r}")
        row = row.replace(a, new)
    items = [(m["item"], m["cost"], (m["limit"] or "").strip() or next((v for k, v in KIT_LIMIT.items() if k in m["item"]), "")) for m in KIT.finditer(row)]
    if re.sub(r"\s", "", KIT.sub("", row)) or len(items) != 48:
        raise SystemExit(f"kit table: {len(items)} rows, left over: {KIT.sub('', row).split()[:20]}")
    body = []
    for _, x in sec[:n]:
        if x.startswith("#"):
            body.append(f"## {x.lstrip('# ')}")
        elif "• " in x:
            intro, *bullets = x.split(" • ")
            body += [intro] + ["\n".join("- " + y for y in bullets)]
        else:
            body.append(x)
    ex = [errata(s) for s in ("Additional Equipment (page 68)", "Table 2–6: Additional Standard Kit Items (page 69): The Item or Upgrade entry that reads “Add one Favoured Basic",
                              "Table 2–6: Additional Standard Kit Items (page 69): The Item or Upgrade entry that reads “Add one Favoured Heavy", "Question: How does a character determine all of the items",
                              "Question: If a regiment is created with two or more options that replace", "Question: Some prebuilt Regiments have Standard")]
    shown = [re.sub(r"\s*\b(Question|Answer): ", lambda m: ("\n\n" if m.start() else "") + f"**{m[1]}:** ", re.sub(r"^Table 2–6: Additional Standard Kit Items \(page 69\):", "Additional standard kit items (page 69):", x)) for _, x in ex]
    page("standard-kit", "Standard Regimental Kit (OW)", [f"Part of [regiment creation]({FOLDER}.md).", ""],
         spaced(join(body)) + ["## Additional standard kit items", "", "| Item or upgrade | Cost | Limitations |", "|---|---|---|"] + [f"| {a} | {c} | {x or '—'} |" for a, c, x in items]
         + ["", cite(CORE, 69, 70), "", "## Errata and FAQ", ""] + spaced(shown) + [cite(ERRATA, ex[0][0], ex[-1][0]), ""],
         [(CORE, 69), (CORE, 70)] + [(ERRATA, p) for p, _ in ex])

    # mixed regiments
    def prose(sec, level):
        return spaced(join([f"{level} {nice(x.lstrip('# ')) if x.lstrip('# ').isupper() else x.lstrip('# ')}" if x.startswith("#") else x for _, x in sec]))
    note = notes[(HAMMER, 51)]
    body = ["## Rules", ""] + prose(section(books[HAMMER], 49, 51, "Mixed Regiments", None), "###") + [cite(HAMMER, 49, 51), ""]
    body += ["### Note printed on p. 51", ""] + [y for x in note["text"] for y in ("> " + x, ">")][:-1] + ["", cite(HAMMER, 51, 51), ""]
    body += ["## Abhumans and other auxiliaries", ""] + prose(section(books[SHIELD], 40, 41, "Forces in Only War", None), "###") + [cite(SHIELD, 40, 41), ""]
    page("mixed-regiments", "Mixed Regiments (OW)", [f"Part of [regiment creation]({FOLDER}.md).", ""], body, [(HAMMER, p) for p in (49, 50, 51)] + [(SHIELD, 40), (SHIELD, 41)])

    # index with the general rules
    worlds = sorted((f for f in (args.out / "home-worlds").glob("*.md") if re.search(r"(?m)^lines: \[.*\bow\b", f.read_text()) and "type: home-world\n" in f.read_text()), key=lambda f: f.name)
    title_of = lambda f: json.loads(re.search(r"(?m)^title: (.*)$", f.read_text())[1])                               # noqa: E731
    out = ["A new regiment has 12 points to spend. Points left over add 2 points each to the 30 for additional standard kit.", "", "| Step | Options | Cost | Rule |", "|---|---|---|---|"]
    out.append(f"| 1. Home world or origin | {', '.join(f'[{title_of(f)}](../home-worlds/{f.name})' for f in worlds)} | see the page | Choose one. |")
    for n, (s, (t, hint, count, lo, hi)) in enumerate(index.items(), 2):
        out.append(f"| {n}. {t} | [{count} options]({s}.md) | {'gives ' if s == 'drawbacks' else ''}{lo}–{hi} | {hint} |")
    out += ["| 7. Standard kit | [Standard Regimental Kit](standard-kit.md) | 30 points of its own | Universal kit, kit from doctrines, one favoured basic and one favoured heavy weapon, additional items. |", "",
            "Two or more regiments merged into one: [Mixed Regiments](mixed-regiments.md). Ready-made regiments: [Regiments](../regiments/regiments.md).", "", "## Rules", ""]
    first = [(p, x) for p, x in books[CORE] if p == 59]
    a = next(i for i, (_, x) in enumerate(first) if x.startswith("#### A MILLION"))
    c = next(i for i, (_, x) in enumerate(first) if x.startswith("long and bloody"))
    d = next(i for i, (_, x) in enumerate(first) if x.startswith("## CREATING"))
    top = first[1:a] + [first[c]] + first[d:] + first[a:c]   # the box stands in the middle of a sentence
    if len(top) != len(first) - 1:
        raise SystemExit("p59: paragraphs lost")
    out += prose(top, "###") + [cite(CORE, 59, 59), "", "### Training and doctrines", ""]
    out += prose([x for x in section(books[CORE], 65, 65, "TRAINING AND DOCTRINES", "REGIMENT TYPE")], "###") + [cite(CORE, 65, 65), "", "## Finishing touches", ""]
    out += prose(section(books[CORE], 71, 71, "FINISHING TOUCHES", None), "###") + [cite(CORE, 71, 71), ""]
    page(FOLDER, "Regiment Creation (OW)", [], out, [(CORE, 59), (CORE, 65), (CORE, 71)])

    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)                # only now: a failed check leaves the old pages alone
    for f_, x in pages.items():
        write_page(f_, re.sub(r"\n{3,}", "\n\n", "\n".join(x)).rstrip() + "\n", previous.get(f_))
    print(f"{len(pages)} pages: " + ", ".join(f"{v[2]} {k}" for k, v in index.items()) + f", {len(items)} kit items")
    return 0


if __name__ == "__main__":
    sys.exit(main())
