"""build_variant_rules.py -- entities/variant-rules/: fan rules that replace a whole class of official equipment, a page for each document.

The two documents (Las Weapons, Bolters v2.2) take Damage and Penetration from the magazine or bolt, not from the weapon, so their weapons are no items of their own:
build_item_pages.py leaves out the books of data/variant_rules.json. Stats come from raw/.../tables, texts from the prose; the swap tables are in data/variant_rules.json.
Runs after build_item_pages.py and build_quality_pages.py; adds a link to the official weapon pages.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_rules_pages import md  # noqa: E402
from page_io import heading_anchor, write_page  # noqa: E402

LAS, BOLT = "dh1-las-weapons3", "dh1-bolters-v2-2"
PAGES = {LAS: ("unified-las-weapons", "Unified Las Weapons", "Las Weapons", "las weapons"), BOLT: ("unified-bolt-weapons", "Unified Bolt Weapons", "Bolters v2.2", "bolt weapons")}
QUALITY = r"(?:Extra Hefty|Hefty|Unreliable|Reliable|Armoured|Inaccurate|Accurate|Tripod|Flak plate|Recharge|Scatter|Overheats|Setting selector)"
WORKED = "_Damage and Pen are worked out here from the magazine or bolt; the document does not print them with the weapon._"


class Book:
    def __init__(self, raw, meta, slug):
        self.slug, self.label = slug, PAGES[slug][2]
        self.rows = list(paragraphs(raw, meta[slug]))
        d = raw / meta[slug]["line"] / slug / "tables"
        self.items = [{**r["cells"], "page": t["page"], "table": t["title"]} for t in json.loads((d / f"{slug}-tables.json").read_text())["tables"] for r in t["rows"]]
        self.text = {e["name"]: e["text"] for e in json.loads((d / f"{slug}-descriptions.json").read_text())["descriptions"] if e.get("text")}
        self.shown = set()

    def find(self, page, start):
        hit = [x for p, x in self.rows if p == page and start in x]
        if len(hit) != 1:
            raise SystemExit(f"{self.slug} p. {page}: {len(hit)} paragraphs with {start!r}")
        return hit[0][hit[0].index(start):]

    def cut(self, page, start, *stops):
        """the text from start, in pieces that begin at each stop; the last piece runs to the end of the paragraph"""
        x, out = self.find(page, start), []
        for s in stops:
            i = x.find(s, 1)
            if i < 0:
                raise SystemExit(f"{self.slug} p. {page}: {s!r} not found")
            out.append(x[:i].strip())
            x = x[i:]
        return [*out, x.strip()]

    def some(self, want):
        got = [r for r in self.items if want(r)]
        self.shown |= {r["Name"] for r in got}
        return got

    def cite(self, *pages):
        return ["", f"_Source: DH1 {self.label}, p. {'–'.join(str(p) for p in pages)} (fan)_", ""]


def tidy(v):
    v = re.sub(r"(?<=\d)(?=E\b|X\b|I\b)", " ", v)
    v = re.sub(r"(?<=[\dS/])-(?=/|$)|(?<=^)-(?=/)", "–", v) if re.fullmatch(r"[\dS/-]+", v) else v
    return re.sub(r"(?<=\d)(?=kg)", " ", re.sub(r"(?<=\d)(?=Full)", " ", v))


def special(v):
    """qualities first, with commas; notes behind a semicolon"""
    v = re.sub(r"(?<=[a-z])\.(?=[A-Z])", ". ", v)
    m = re.match(rf"((?:{QUALITY}(?:[.,;] *|$))*)(.*)$", v)
    names = re.findall(QUALITY, m[1])
    note = m[2].strip()
    return "; ".join(x for x in (", ".join(names), note) if x and x != "–") or "–"


def las_page(b, swaps):
    packs = {r["Name"]: r for r in b.some(lambda r: r["table"] == "Las Ammunition")}
    def damage(r):
        pack = next((n for n in sorted(packs, key=len, reverse=True) if r["Clip"].startswith(n)), None)
        if r["Clip"] == "Multi-Lasgenerator":                       # the document calls it Heavy Multi-Lasgenerator in the list
            pack = "Heavy Multi-Lasgenerator"
        if r["Clip"] == "Heavy Pistol Sabot-rack":
            pack = "Heavy Pistol Laspack"
        return (tidy(packs[pack]["Dam"]), packs[pack]["Pen"]) if pack else ("not given", "not given")
    out = ["## How It Works", "",
           "The magazine sets Damage and Penetration, not the weapon. The weapon sets range, rate of fire, reload, qualities and how many shots each pull of the trigger drains from the magazine.", "",
           "1. Take a weapon from [Weapons](#weapons).", "2. See which magazine it takes. Damage, Penetration and capacity are those of the magazine, under [Magazines](#magazines).",
           "3. Each shot drains 1 from the capacity, or 2 where the Drain column says so.", "",
           "So a laspistol always does the damage of a Pistol Laspack, and a lasgun that takes the Heavy Laspack (Lucius No.98) hits as hard as a hellgun.", "", "## Magazines", ""]
    rows = [[f"**{n}**", tidy(r["Dam"]), r["Pen"], r["Special"].removeprefix("Capacity "), tidy(r["Wt"]), r["Cost"], r["Availability"]] for n, r in packs.items() if "Sabot" not in n]
    out += [*md(["Magazine", "Damage", "Pen", "Capacity (shots)", "Wt", "Cost", "Availability"], rows), "### Sabot Racks", "",
            *md(["Rack", "Holds", "Wt", "Cost", "Availability"], [[f"**{n}**", r["Special"].removeprefix("Capacity "), tidy(r["Wt"]), r["Cost"], r["Availability"]] for n, r in packs.items() if "Sabot" in n]),
            b.text["Sabot Rack"], "", "The pistol, heavy pistol and heavy racks work the same way for their own laspacks and weapons.", *b.cite(6, 7), "### Notes on Magazines", ""]
    for n in ("Needle Pistol Laspack", "Needle Laspack", "Lasgenerator (MP)", "Multi-Lasgenerator (MP)", "Heavy Lasgenerator", "Heavy Multi-Lasgenerator"):
        out += [f"**{n}:** {b.text[n]}", ""]
    out += [*b.cite(7, 8), "### Recharging", ""]
    rack = b.some(lambda r: r["Name"] == "Recharge Rack")[0]
    ways, r1, link, = b.cut(8, "Most las magazines are", "Recharge Rack Capacity", "Direct power outlet linkage")
    ways = ways.split(" 1. Via")[0]
    tech = b.find(9, "Tech Priests are also")
    if "Exposure to energy radiation" in tech:
        tech, heat, sun = b.cut(9, "Tech Priests are also", "Exposure to energy radiation", "Exposure to sunlight")
    else:
        heat, sun = b.find(9, "Any for of radiant"), b.find(9, "Most laspacks can be recharged")
    strip = lambda x, h: x.removeprefix(h).strip()                                                                  # noqa: E731
    out += [ways, "", f"- **Recharge rack** (40 laspacks of any type; {rack['Wt']}, cost {rack['Cost']}, {rack['Availability']}): {b.text['Recharge Rack']}",
            f"- **Direct power outlet:** {strip(link, 'Direct power outlet linkage')} {tech}", f"- **Energy radiation:** {strip(heat, 'Exposure to energy radiation')}", f"- **Sunlight:** {strip(sun, 'Exposure to sunlight')}", *b.cite(8, 9)]
    named = lambda r: r["page"] >= 10                                                                               # noqa: E731
    out += ["## Weapons", "", WORKED.replace("the magazine or bolt", "the magazine"), ""]
    head = ["Weapon", "Range", "RoF", "Magazine", "Drain", "Damage", "Pen", "Rld", "Special", "Wt", "Cost", "Availability"]

    def row(r):
        sp = r["Special"].replace("; uses 2 charges per shot", "")
        return [f"**{r['Name']}**", r["Range"], tidy(r["RoF"]), r["Clip"], "2" if sp != r["Special"] else "1", *damage(r), tidy(r["Rld"]), special(sp), tidy(r["Wt"]), r["Cost"], r["Availability"]]
    for cls, h in (("Pistol", "Pistols"), ("Basic", "Basic Weapons"), ("Heavy", "Heavy Weapons")):
        out += [f"### {h}", "", *md(head, [row(r) for r in b.some(lambda r: r.get("Class") == cls and not named(r))])]
    out += ["The Digital Laser runs on an internal charge that never empties, and the document gives no Damage or Penetration for it.", *b.cite(3, 6), "### Named Patterns", "", *md(head, [row(r) for r in b.some(lambda r: "Class" in r and named(r))]), *b.cite(10, 11),
            "### Descriptions", ""]
    for r in b.items:
        if "Class" in r and r["Name"] in b.text:
            t = b.text[r["Name"]].rstrip(",").strip()
            out += [f"#### {r['Name']}", "", t + ("" if re.search(r"[.!?’”]$", t) else "."), *b.cite(r["page"])]
    out += swaps + ["## Special Rules", "", "### Setting Selector", ""]
    intro, std, hot, cutter, heat = b.cut(9, "Certain lasweapons incorporate", "Standard shot The", "Hot shot The", "Cutter beam The", "Heat beam The")
    glow = b.find(10, "Glow beam The")
    low = b.find(10, "Alternately, the power")
    low = low.split("Glow beam The")[0].strip()
    intro = intro.split(" 1. Standard shot")[0]
    glow = glow.replace("30° rd cone", "30° cone").replace("1/3 the", "1/3rd the")
    hot = re.sub(r"with the following effects; .*", "with the following effects: Damage +1, Penetration +1, Range +10%, Magazine drain +1 per shot; the weapon loses any Reliable quality.", hot)
    heat = re.sub(r"This has the following effect: .*?\*Overheat\. ", "Class Basic, Range 3m, RoF S/–/–, Damage 1d10, Pen 0, drain 5 per shot, Flame, Overheat. Overheat: ", heat)
    for h, x in (("Standard shot", std), ("Hot shot", hot), ("Cutter beam", cutter), ("Heat beam", heat + " " + low), ("Glow beam", glow)):
        intro += f"\n- **{h}:** {x.removeprefix(h).strip()}"
    out += [intro.replace("\n", "\n\n", 1), *b.cite(9, 10), "### Signs of Las Fire", ""]
    three = b.cut(2, "This beam has three", "2. As the air", ) + [b.cut(2, "3. It creates", "Lasweapons inflict damage")[0]]
    out += ["\n".join([three[0].replace(" 1. ", "\n\n1. "), three[1], three[2]]), *b.cite(2)]
    stop = b.cut(9, "The weapon must be deployed", "Wt:", "Flak plate")
    out += qualities(b, 9, stop, ["Hefty", "Extra Hefty"])
    return out, [2, *range(3, 12)]


def qualities(b, page, tripod, names):
    text = {"Hefty": b.find(page, "Firing the weapon imposes -10BS"), "Extra Hefty": b.find(page, "Firing the weapon imposes -15BS"), "Tripod": f"{tripod[0]} {tripod[1]}", "Flak Plate": tripod[2].removeprefix("Flak plate").strip()}
    if "Armoured" in names:
        text["Armoured"] = b.find(page, "Counts as 1AP")
    slug = lambda n: n.lower().replace(" ", "-")                                                                    # noqa: E731
    return ["### Weapon Qualities", "", *md(["Quality", "Rule"], [[f"[{n}](../qualities/{slug(n)}-quality.md)", re.sub(r"imposes -", "imposes –", x).replace("flak plat ", "flak plate ")] for n, x in text.items()]), *b.cite(page)]


def bolt_page(b, swaps):
    bolts = b.some(lambda r: r["table"] == "Bolt Ammunition")
    out = ["## How It Works", "", "The bolt sets Damage and Penetration, not the weapon. The weapon sets calibre, range, rate of fire, reload and qualities.", "",
           "1. Take a weapon from [Weapons](#weapons) and note its calibre, 0.75 or 1.00.", "2. Load it with a bolt of that calibre from [Bolts](#bolts): Damage, Penetration and special effects are those of the bolt.",
           "3. Choose a magazine from [Magazines and Belts](#magazines-and-belts); it sets the capacity.", "",
           "So every 0.75 weapon, from bolt pistol to storm bolter, does the same damage with the same bolt.", "",
           "The document gives none of these weapons the Tearing quality, which the official errata (v3.0) add to the bolt weapons of the Core Rulebook. It does not say whether its own weapons should have it.", "", "## Bolts", ""]
    for cal, w, p in (("0.75", "0.25 kg", 12), ("1.00", "0.5 kg", 13)):
        rows = [[f"**{r['Name'].split(' (')[0]}**", tidy(r["Dam"]), r["Pen"], re.sub(r"Blast\(", "Blast (", r["Special"]), r["Cost"], r["Availability"]] for r in bolts if f"({cal})" in r["Name"]]
        rows[0][0] += " (standard)"
        out += [f"### Calibre {cal}", "", f"Weight: {w} for 10 bolts.", "", *md(["Bolt", "Damage", "Pen", "Special", "Cost", "Availability"], rows), *b.cite(p)]
    mags = b.some(lambda r: r["table"].startswith("Bolt Magazines"))
    out += ["## Magazines and Belts", "", *md(["Magazine", "Capacity", "Effect on the weapon", "Wt", "Cost", "Availability"], [[f"**{r['Name']}**", *(lambda c: (c[0].removeprefix("Capacity "), (c[1].rstrip(".") if len(c) > 1 else "–")))(r["Special"].split(". ", 1)), r["Wt"], r["Cost"], r["Availability"]] for r in mags])]
    for r in mags:
        if r["Name"] in b.text:
            out += [f"**{r['Name']}:** {b.text[r['Name']]}", ""]
    out += [*b.cite(10, 11), "## Weapons", "", WORKED.replace("the magazine or bolt", "the standard (dense core) bolt"), ""]
    std = {c: next((tidy(r["Dam"]), r["Pen"]) for r in bolts if r["Name"] == f"Dense Core Bolt ({c})") for c in ("0.75", "1.00")}
    head = ["Weapon", "Class", "Range", "RoF", "Calibre", "Damage", "Pen", "Rld", "Special", "Wt", "Cost", "Availability"]
    for title, h in (("Bolt Pistols", "Bolt Pistols"), ("Boltguns", "Boltguns"), ("Storm Bolters", "Storm Bolters"), ("Bolt Sniper Rifles", "Bolt Sniper Rifles"), ("Heavy Bolters", "Heavy Bolters")):
        rows = []
        for r in b.some(lambda r: r["table"] == title):
            sp, cal = re.match(r"(.*?)\.? ?Calibre (\S+)$", r["Special"]).groups()
            rows.append([f"**{r['Name']}**", r["Class"], r["Range"], tidy(r["RoF"]), cal, *std[cal], tidy(r["Rld"]), special(sp), tidy(r["Wt"]), r["Cost"], r["Availability"]])
        out += [f"### {h}", "", *md(head, rows)]
        if title == "Bolt Sniper Rifles":
            out += ["The Astartes sniper rifle is Mk.VII in the table (p. 16) and Mk.VIII in the text (p. 8).", ""]
    out += [*b.cite(15, 16), *swaps, "## Special Rules", ""]
    b.some(lambda r: r["Name"] == "Heavy Bolter Tripod")
    out += qualities(b, 14, b.cut(14, "The weapon must be deployed", "Wt:", "Flak plate"), ["Armoured"])
    size, cover = b.find(17, "Miniscule"), b.find(17, "Light Wood")
    out += ["## Range, Size and Cover", "", "General modifiers by another author at the end of the document. They hold for every ranged weapon and do not depend on the rules above.", "", "### Weapon Ranges", "",
            *md(["Range", "Distance", "Skill modifier", "Damage modifier"], [["Point-blank", "Up to 3m", "+30", "–"], ["Short", "Half Range", "+10", "–"], ["Standard", "Standard Range", "0", "–"], ["Long", "2x Range", "–10", "–"], ["Extreme", "3x Range", "–30", "–"], ["Maximum", "10x Range", "–50", "All damage is halved"]]),
            b.find(17, "Most weapons can fire"), "", "### Size Modifiers", "", *md(["Size", "Skill modifier"], [[m[1].strip(), m[2].replace("-", "–")] for m in re.finditer(r"(.+?\)) ([+-]?\d+)(?: |$)", size)]),
            "### Cover Types", "", *md(["Cover", "AP"], [[m[1].strip(), m[2]] for m in re.finditer(r"(.+?) (\d+)(?: |$)", cover)]), *b.cite(17)]
    return out, [*range(4, 18)]


def swap_table(b, data, weapons):
    known = {r["Name"] for r in b.items}
    out = ["## Swap Table", "", "Which weapon to take in place of an official Dark Heresy (1st ed.) one. **This matching was made for the wiki; the document has none.**", ""]
    pages = {}

    def link(name, page):
        t = (weapons / f"{page}.md").read_text()
        a = heading_anchor(name)
        there = {heading_anchor(h) for h in re.findall(r"(?m)^## (.+)$", t)}
        title = re.search(r"(?m)^# (.+)$", t)[1]
        if a not in there and heading_anchor(title) != a:
            raise SystemExit(f"variant_rules.json: {name} is not on weapons/{page}.md: {sorted(there)}")
        pages[page] = 1
        return f"[{name}](../weapons/{page}.md{'#' + a if a in there else ''})"
    rows = []
    for name, page, to, why in data["swaps"]:
        if bad := [x for x in to if x not in known]:
            raise SystemExit(f"variant_rules.json: not in the document: {bad}")
        rows.append([link(name, page), " or ".join(to), why])
    out += [*md(["Official weapon", "Replace with", "Reason"], rows), "**No clear counterpart:** " + ", ".join(link(*g) for g in data["gaps"]) + ". The Game Master decides: leave them out, or use the nearest weapon of the same class.", ""]
    return out, list(pages)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    data = json.loads((args.manifest.parent / "variant_rules.json").read_text())
    today = datetime.date.today().isoformat()
    folder = args.out / "variant-rules"
    folder.mkdir(parents=True, exist_ok=True)

    def front(title, slug, kind, src):
        return ["---", f"title: {json.dumps(title)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", "lines: [dh1]", "tags: [rules, variant-rules, fan-made, line-dh1]", "authority: fan", "sources:", *src, "---", "", f"# {title}", ""]
    every = []
    for book, (slug, title, label, what) in PAGES.items():
        b = Book(args.raw_dir, meta, book)
        swaps, pages = swap_table(b, data[book], args.out / "weapons")
        body, used = (las_page if book == LAS else bolt_page)(b, swaps)
        if lost := {r["Name"] for r in b.items} - b.shown:
            raise SystemExit(f"{book}: not on the page: {sorted(lost)}")
        src = [f'  - "dh1/{book} p{p}"' for p in used]
        every += [f'  - "dh1/{book}"']
        other = next(v for k, v in PAGES.items() if k != book)
        intro = [f"> **Fan-made variant rules** for Dark Heresy (1st ed.), from DH1 {label}. Use them in place of the official {what}, not mixed with them. They work with or without [{other[1]}]({other[0]}.md).", ""]
        text = "\n".join([*front(title, slug, "rules", src), *intro, *body])
        write_page(folder / f"{slug}.md", re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n")
        note = f"**Variant rules (fan-made):** [{title}](../variant-rules/{slug}.md)"
        for path in [*(args.out / "weapons" / f"{p}.md" for p in pages), *(args.out / "qualities" / f"{q}-quality.md" for q in ("hefty", "extra-hefty", "tripod", "flak-plate", "setting-selector" if book == LAS else "armoured"))]:
            t = path.read_text()
            if f"variant-rules/{slug}.md" not in t:
                if "**Variant rules (fan-made):**" in t:
                    t = re.sub(r"(?m)^(\*\*Variant rules \(fan-made\):\*\* .*)$", lambda m: f"{m[1]}, [{title}](../variant-rules/{slug}.md)", t, count=1)
                else:
                    t = re.sub(r"(?m)^(# .*)$", lambda m: f"{m[1]}\n\n{note}", t, count=1)
                write_page(path, t)
    rows = [[f"[{t}]({s}.md)", f"all official {w}", {LAS: "Damage and Penetration come from the laspack", BOLT: "Damage and Penetration come from the bolt and its calibre"}[k], f"DH1 {n} (fan)"] for k, (s, t, n, w) in PAGES.items()]
    write_page(folder / "variant-rules.md", "\n".join([*front("Variant Rules", "variant-rules", "index", every), "Fan-made rules that replace a whole part of the official ones. Each page stands alone: use it instead of what it replaces, or not at all.", "", *md(["Page", "Replaces", "Main change", "Source"], rows)]).rstrip() + "\n")
    print(f"{len(PAGES)} pages of variant rules and an index")
    return 0


if __name__ == "__main__":
    sys.exit(main())
