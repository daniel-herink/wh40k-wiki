"""build_errata.py -- the official errata and FAQ documents: data/errata.json for the overlay, and entities/errata/ with every entry of each document.

Entries are read by errata_reader.py; data/errata_places.json says which pages each one concerns (key: line, page and first words; empty: no page of the
wiki has the rule). An entry without a key there stops the build. At the end every place is checked: the text has to stand on its page.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import errata_overlay  # noqa: E402
import errata_reader  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import LINE_NAMES, LINE_ORDER, source_label  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import write_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIELDS = r"Rng|RoF|Dmg|Pen|Clip|Rld|Wt|Avl|Special"
GROX = ("| Wounds | WS | BS | S | T | Ag | Int | Per | WP | Fel | Ifl |\n|---|---|---|---|---|---|---|---|---|---|---|\n| 36 | 34 | — | 46 (5) | 49 (7) | 37 | 04 | 40 | 21 | — | — |\n\n"
        "**Movement:** Half 8, Full 16, Charge 24, Run 48\n\n**Threat:** 20\n\n**Armour:** none, total defence 7\n\n"
        "| Weapon | Class | Rng | RoF | Dmg | Pen | Clip | Rld | Wt | Avl | Special |\n|---|---|---|---|---|---|---|---|---|---|---|\n| Horns and Claws | Melee | — | — | 2d10+5 (I); 5 is SB | 0 | — | — | — | — | Tearing |")      # read from the page image
VEHICLE = re.compile(r"(FRONT|SIDE|REAR|Cruising Speed|Tactical Speed|Manoeuvrability|Size|Avl|Carrying Capacity|Integrity|Threat|Crew|Vehicle Traits): ")


def weapon(xs):
    """The lines of a DH2 weapon card -> table. "SB" is printed small beside the damage (page images) and says what the bonus is made of: "+4" with "1+SB" at SB 3. The text layer has it in front of Rng."""
    t = " ".join(x.strip("*") for x in xs)
    m = re.match(r"(?:Class (Melee|Pistol|Basic|Heavy) (.*?)|(.*?) Class (Melee|Pistol|Basic|Heavy)) (?:(\d?[+=]?SB) )?Rng ", t)
    if not m:
        return None
    v = {k: x.strip() for k, x in re.findall(rf"\b({FIELDS}):? (.*?)(?= (?:{FIELDS}):? |$)", t[m.end() - 4:])}
    v["Dmg"] = re.sub(r" ?\+ ?", "+", v["Dmg"]) + (f"; {re.search(r'[+] ?(\d+)', v['Dmg'])[1]} is {m[5].replace('=', '+')}" if m[5] else "")
    cols = FIELDS.split("|")
    return "| Weapon | Class | " + " | ".join(cols) + " |\n" + "|---" * (len(cols) + 2) + f"|\n| {m[2] or m[3]} | {m[1] or m[4]} | " + " | ".join(v.get(c) or "—" for c in cols) + " |"


def shaped(e):
    xs = e["text"]
    first = xs[0]
    if first.startswith("Grox (page 401)"):
        return f"{first}\n\n{GROX}\n\n{xs[-1]}"
    if "Adepta Sororitas Ranks on page 42" in first:
        rows = [re.match(r"(?:ADEPTA SORORITAS )?(\w+)(?: RANKS)? XP Level: (.+)", x) for x in xs[1:]]
        return first + "\n\n| Rank | XP level |\n|---|---|\n" + "\n".join(f"| {m[1]} | {m[2]} |" for m in rows)
    if first.startswith("Setting Requisition"):
        rows = re.findall(r"(Each \w+ Objective) (\+\d+)", xs[2])
        return f"{first}\n\n{xs[1]}\n\n| Objective/Difficulty | Requisition |\n|---|---|\n" + "\n".join(f"| {a} | {b} |" for a, b in rows)
    if first.startswith("Appendix I"):
        return "**Appendix I: Combat Talents**\n\n" + "\n\n".join(mended(xs[1:]))
    if any(re.search(r"\bRoF\b", x) for x in xs[1:]):
        cards, now = [], []
        body = [x for x in xs[1:] if not x.startswith("Replace the Traits")]
        tail = [x for x in xs[1:] if x.startswith("Replace the Traits")]
        for x in body:
            now.append(x)
            if "Special:" in x:
                cards.append(weapon(now))
                now = []
        if now or None in cards:
            raise SystemExit(f"weapon card not read: {first[:60]} {now}")
        return "\n\n".join([first, *cards, *tail])
    if any(x.startswith("Cruising Speed") for x in xs):
        t = " ".join(xs[1:])
        at = list(VEHICLE.finditer(t))
        name = {"FRONT": "Front armour", "SIDE": "Side armour", "REAR": "Rear armour"}
        return f"{first}\n\n**{t[:at[0].start()].strip()}**\n\n" + "\n".join(f"- **{name.get(m[1], m[1])}:** {t[m.end():n.start() if n else len(t)].strip()}" for m, n in zip(at, at[1:] + [None]))
    out = []
    for x in mended(xs):
        x = re.sub(r"(?<=[.”]) (?=Certain powers allow a psyker to establish)", "\n\n", x)
        x = re.sub(r"^(?:(Concerning .*?): )?Question: (.*?) Answer: ", lambda m: (f"{m[1]}:\n\n" if m[1] else "") + f"**Question:** {m[2]}\n\n**Answer:** ", x, flags=re.S)
        out.append(x)
    return "\n\n".join(out)


APPENDIX = [                                                 # DW Living Errata p. 10-14: (page, title, footnotes by mark), in the order of the document
    (10, "Table 5–5: Ranged Weapons", {"†": "For additional weapons beyond standard issue", "††": "Profile is for the primary bolter. Secondary weapon has RoF: S/–/– and Clip: 1, with all other statistics as per the weapon’s entry."}),
    (11, "Table 5–5: Ranged Weapons, Continued", {"†††": "Varies with ammunition"}),
    (11, "Table 5–8: Melee Weapons", {"†": "Chainfists and Power Fists double the wielder’s Strength Bonus when adding to Melee Damage.", "††": "Only Techmarines are entrusted with this weapon.", "†††": "For additional weapons beyond standard issue"}),
    (12, "Table 5–6: Grenades and Missiles", {"†": "Frag and krak grenades are standard issue; frag and krak missile supplies are included with any missile launcher. Requisition value is only for evaluating requests deemed “excessive”."}),
    (12, "Table 13–2: Tau Weapons", {}),
    (12, "Table 13–3: Tyranid Weapons", {}),
    (13, "Rites of Battle, Table 3–2: Ranged Weapons", {"†": "To organic targets only. This weapon deals no damage to inorganic targets.", "††": "These weapons cannot be requisitioned and are unique to the Ultramarines in service to Deathwatch. Other Deathwatch Space Marines may only come into possession of one of these weapons through role-playing.", "†††": "Varies with ammunition"}),
    (14, "Rites of Battle, Table 3–4: Melee Weapons", {}),
    (14, "Rites of Battle, Table 3–5: Mines, Grenades, and Missiles", {"†": "Only vs. plant life", "††": "The Inhalation Grernade can be loaded with any form of gas or toxin the GM feels is appropriate."}),
]
OPTION = "This section presents a modified set of weapon statistics for Deathwatch, and is intended to offer Game Masters an option to speed up combat by reducing the number of dice rolled."


def grid(rows):
    return "\n".join(["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0]), *("| " + " | ".join(r) + " |" for r in rows[1:])])


def appendix(rows):
    """Appendix I of the DW Living Errata -> [(page, title, notes, header, rows)]"""
    start = next(n for n, (p, x) in enumerate(rows) if x.lstrip("# ") == errata_reader.STOP["dw"])
    rows = rows[start:]
    words = errata_overlay.plain(" ".join(x for _, x in rows))
    tables = [(p, x) for p, x in rows if x.startswith("|")]
    if [p for p, _ in tables] != [p for p, _, _ in APPENDIX] or OPTION not in [x for _, x in rows]:
        raise SystemExit("DW Living Errata, Appendix I: other tables than expected")
    out = []
    for (page, x), (_, title, notes) in zip(tables, APPENDIX):
        if gone := [n for n in notes.values() if errata_overlay.plain(n) not in words]:
            raise SystemExit(f"DW Living Errata p. {page}: footnotes not on the page: {gone}")
        c = [y.strip() for y in re.sub(r"\s+", " ", x).strip().strip("|").split("|")]
        n = c.index("")
        body = []
        for r in (c[k:k + n] for k in range(2 * (n + 1), len(c), n + 1)):
            if r[0].startswith("**"):
                if "Table" not in r[0]:
                    body.append(r)
                continue
            if not r[-1] and (m := re.fullmatch(r"(N/A|30/45) (N/A|–|Distinguished)", r[-2])):      # two cells run together; read from the page image
                r[-2:] = m.groups()
            r = [re.sub(r"(?<=\)) (?=[A-Z])", ", ", y) if i == c.index("Special") else y for i, y in enumerate(r)]
            body.append([y or "—" for y in r])
        out.append((page, title, notes, c[:n], body))
    return out


def noted(notes, rows):
    marks = {m for r in rows for y in r for m in re.findall("†+", y)}
    if marks - set(notes):
        raise SystemExit(f"no footnote for {marks - set(notes)}: {rows[0]}")
    return "\n\n".join(f"{k} {v}" for k, v in notes.items() if k in marks)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    places = json.loads((ROOT / "data/errata_places.json").read_text())
    label = lambda b: source_label({"slug": b, "line": meta[b]["line"]}, meta)                                  # noqa: E731
    today, overlay, used, lists = datetime.date.today().isoformat(), {}, set(), {}
    for line, doc in errata_reader.DOCS.items():
        for e in errata_reader.read(line, paragraphs(args.raw_dir, meta[doc])):
            base = key = f"{line} p{e['p']} {e['text'][0][:70]}"
            n = 2
            while key in used:
                key, n = f"{base} #{n}", n + 1
            if key not in places:
                raise SystemExit(f"not in data/errata_places.json: {key!r}")
            used.add(key)
            text = shaped(e)
            cite = f"_Source: {label(doc)}, p. {e['p']}" + (f"–{e['to']}" if e["to"] > e["p"] else "") + "_"
            first = e["text"][1] if e["text"][0].startswith("**") and len(e["text"]) > 1 else e["text"][0]
            for x in places[key]:
                page, _, item = x.partition("#")
                overlay.setdefault(page, []).append({"item": item, "line": line, "key": first[:110], "text": text, "cite": cite, "source": f"{line}/{doc} p{e['p']}"})
            lists.setdefault(line, []).append(e | {"shaped": text, "places": places[key], "cite": cite})
    if gone := set(places) - used:
        raise SystemExit(f"in data/errata_places.json, but not in the documents: {sorted(gone)[:5]}")
    weapons = json.loads((ROOT / "data/errata_weapons.json").read_text())
    doc, seen = errata_reader.DOCS["dw"], set()
    tables = appendix(paragraphs(args.raw_dir, meta[doc]))
    for p, title_, notes, header, rows in tables:
        for r in rows:
            if r[0].startswith("**"):
                continue
            name = r[0].replace("†", "")
            seen.add(name)
            page, _, item = weapons[name].partition("#")
            text = "\n\n".join(x for x in ("**Optional profile with fewer dice** (the GM decides whether to use this set):", grid([header, r]), noted(notes, [r])) if x)
            overlay.setdefault(page, []).append({"item": item, "line": "dw", "key": " ".join(r), "text": text, "cite": f"_Source: {label(doc)}, p. {p}_", "source": f"dw/{doc} p{p}"})
    if seen != set(weapons):
        raise SystemExit(f"data/errata_weapons.json: differs from Appendix I: {sorted(seen ^ set(weapons))}")
    (ROOT / "data/errata.json").write_text(json.dumps(overlay, ensure_ascii=False, indent=1) + "\n")
    errata_overlay._data = overlay
    bad = []
    for page, es in overlay.items():
        f = args.out / f"{page}.md"
        if not f.exists():
            bad.append(f"no page {page}")
            continue
        write_page(f, f.read_text())
        have = errata_overlay.plain(f.read_text())
        bad += [f"{page}: {e['key'][:60]}" for e in es if errata_overlay.plain(e["key"]) not in have]
    if bad:
        raise SystemExit("errata not on their pages:\n" + "\n".join(bad))
    folder = args.out / "errata"
    title = lambda p: re.search(r'(?m)^title: "?(.*?)"?$', (args.out / f"{p}.md").read_text())[1]              # noqa: E731
    head = lambda t, s, kind, lines, src: ["---", f"title: {json.dumps(t)}", f"slug: {s}", f"type: {kind}", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", f"tags: [errata, {', '.join('line-' + x for x in lines)}]",      # noqa: E731
                                           "sources:", *(f'  - "{x}"' for x in src), "---", "", f"# {t}", ""]
    rows = []
    for line in LINE_ORDER:
        if line not in lists:
            continue
        es, doc = lists[line], errata_reader.DOCS[line]
        slug, name = f"errata-{line}", f"Errata and FAQ: {LINE_NAMES[line]}"
        out = head(name, slug, "errata", [line], [f"{line}/{doc} p{p}" for p in sorted({e["p"] for e in es} | (set(range(10, 15)) if line == "dw" else set()))])
        out += [f"Every entry of the {label(doc)}. **On:** names the pages of the wiki that quote it; an entry without it concerns a rule the wiki has no page for.", ""]
        for kind, h in (("errata", "Errata"), ("faq", "Frequently asked questions")):
            part = [e for e in es if e["kind"] == kind]
            for book in dict.fromkeys(e["book"] for e in part):
                out += [f"## {h}: {label(book)}", ""]
                for e in (e for e in part if e["book"] == book):
                    out += [e["shaped"], ""]
                    if e["places"]:
                        out += ["**On:** " + ", ".join(f"[{(x.partition('#')[2] or title(x)).replace('[', '(').replace(']', ')')}](../{x.partition('#')[0]}.md)" for x in e["places"]), ""]
                out += [f"_Source: {label(doc)}, p. {min(e['p'] for e in part if e['book'] == book)}–{max(e['to'] for e in part if e['book'] == book)}_", ""]
        if line == "dw":
            out += ["## Appendix I: Deathwatch Weapons", "", OPTION, "", "These tables use the Proven quality.", ""]
            for p, t, notes, header, trs in tables:
                linked = [r if r[0].startswith("**") else [f"[{r[0]}](../{weapons[r[0].replace('†', '')].partition('#')[0]}.md)", *r[1:]] for r in trs]
                out += [f"### {t}", "", grid([header, *linked]), "", noted(notes, trs), ""]
            out += [f"_Source: {label(doc)}, p. 10–14_", ""]
        write_page(folder / f"{slug}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(out)).rstrip() + "\n")
        rows.append(f"| [{LINE_NAMES[line]}]({slug}.md) | {label(doc)} | {len(es)} | {sum(bool(e['places']) for e in es)} |")
    out = head("Errata and FAQ", "errata", "index", [x for x in LINE_ORDER if x in lists], [f"{x}/{errata_reader.DOCS[x]}" for x in LINE_ORDER if x in lists])
    out += ["The printed rules of the wiki stay as they are; the corrections stand on the pages they concern, and all of them here.", "", "| Game line | Document | Entries | Quoted on other pages |", "|---|---|---|---|", *rows]
    write_page(folder / "errata.md", "\n".join(out) + "\n")
    print(f"{len(used)} entries, {sum(bool(v) for v in places.values())} placed; {len(seen)} optional weapon profiles; {len(overlay)} pages with errata, {len(rows)} errata pages and an index")
    return 0


if __name__ == "__main__":
    sys.exit(main())
