"""build_necron_guide.py -- RT Necron Character Guide (fan): vehicles, starship rules and Components.

The book repeats four vehicles of The Outer Reach. Each vehicle page gets one short section with the values and rules that differ, in the
words of the book. The ship rules (p. 47) go on the page of fan-made starship rules, the Components (p. 46, 48-49) on that of fan-made
Components. Career, ranks, hulls, talents and gear come from the general builders. Runs after build_legends_vehicles.py and can be repeated.
A value or rule that is not recognised stops the build.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_origin_pages import join, load, spaced  # noqa: E402
from page_io import write_page  # noqa: E402

BOOK, LABEL = "rt-necron-character-guide-6-22-17", "RT Necron Character Guide (6-22-17)"
HEAD = "## Rogue Trader – Necron Character Guide (fan)"
SHIPS = "## Necron ships (Necron Character Guide)"
PARTS = "## Necron Character Guide"
VEHICLES = {"Annihilation Barge": (39, 40), "Catacomb Command Barge": (40, 41), "Doomsday Ark": (42, 42), "Ghost Ark": (43, 43)}
FIELDS = ["Type", "Size", "Tactical Speed", "Cruising Speed", "Manoeuvrability", "Structural Integrity", "Armour", "Crew", "Carrying", "Rarity", "Weapons"]
RULES = ["Repair Barge", "Skimmer", "Open-topped", "Quantum Shielding", "Living Metal", "Chariot of Ire", "Symbiotic Repair"]
REWORDED = {("Catacomb Command Barge", "Quantum Shielding")}                 # other words, the same rule
NOTES = {"Doomsday Ark": {"Manoeuvrability": " (so printed; probably a misprint for +20)"}}
WEAPONS = {"Ghost Ark": "the book gives no range for the Gauss Flayer Arrays"}      # compared by hand
SHIP_RULES = ["Necrodermic Interface", "Accellerated Communications", "Necrodermic Maintenance", "Ship Status Protocols", "Reactive Necrodermis", "Reactionless Drives", "Phase Generators"]
# Component -> pages with the statistics it borrows
BORROWS = {"Reactionless Drive Generator": ["plasma-drives"], "Dolmen Gate Generator": ["warp-engines"], "Gauss Deflection Field": ["gellar-fields"], "Reactive Metal Hull": ["void-shields"],
           "Necron Bridge": ["ships-bridges"], "Necron Recharge Stations": ["life-sustainers"], "Necron Stasis Chambers": ["crew-quarters"], "Necron Sensor Array": ["auger-arrays"],
           "Sepulchre": ["additional-facilities#broadband-hymn-casters"], "Lightning Arc": ["macrobatteries"], "Star Pulse Generator": ["lances"], "Gauss Particle Whip": ["lances"],
           "Portal": ["archeotech-components#teleportarium"], "Torpedoes and Landing Bays": ["torpedo-tubes", "landing-bays"]}


def flat(s):
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"[^a-z0-9+-]", "", s.lower().replace("–", "-").replace("−", "-"))


def split(text, names, where):
    """"A: text B: text" -> {A: text, B: text}; every name in the text once."""
    at = list(re.finditer(r"(?<![\w-])(" + "|".join(map(re.escape, names)) + r"): ?", text))
    if not at or len({m[1] for m in at}) != len(at):
        raise SystemExit(f"{where}: not read: {[m[1] for m in at]}")
    return {m[1]: text[m.end():n.start() if n else len(text)].strip() for m, n in zip(at, [*at[1:], None])}


def without(text, head):
    return re.sub(rf"(?ms)^{re.escape(head)}\n.*?(?=^## |^<!-- errata -->|\Z)", "", text)


def sourced(text, pages):
    top, rest = text.split("\n---\n", 1)
    top += "".join(f'\n  - "rt/{BOOK} p{p}"' for p in pages if f'"rt/{BOOK} p{p}"' not in top)
    top = re.sub(r"(?m)^lines: \[(.*)\]$", lambda m: m[0] if "rt" in m[1].split(", ") else f"lines: [rt, {m[1]}]", top)
    top = re.sub(r"(?m)^tags: \[(.*)\]$", lambda m: "tags: [" + ", ".join(dict.fromkeys([*m[1].split(", "), "line-rt", "fan-made"])) + "]", top)
    return top + "\n---\n" + rest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    rows = load(args.raw_dir, {"line": "rt", "slug": BOOK})
    cite = lambda p: f"_Source: {LABEL}, p. {p} (fan)_"                                   # noqa: E731

    # vehicles
    index = args.out / "vehicles/vehicles.md"
    table = re.sub(rf"(?m)^.*\| {re.escape(LABEL)}, p\. [\d–]+ \(fan\) \|\n", "", index.read_text())
    names = list(VEHICLES)
    for name, (a, z) in VEHICLES.items():
        i = next(i for i, (_, x) in enumerate(rows) if x.lstrip("# ") == name and x.startswith("#"))
        ends = [k for k, (_, x) in enumerate(rows) if k > i and x.startswith("#") and (x.lstrip("# ") in names or x.startswith("## "))]
        xs = [x for _, x in rows[i + 1:ends[0]]]
        k = xs.index("##### Special Rules")
        profile = " ".join(xs[:k])
        f = split(profile[profile.index("Type: Skimmer"):], FIELDS, name)
        got = split(" ".join(xs[k + 1:]), RULES, name)
        if set(f) != set(FIELDS):
            raise SystemExit(f"{name}: fields {set(FIELDS) ^ set(f)}")
        slug = name.lower().replace(" ", "-")
        path = args.out / f"vehicles/{slug}.md"
        text = without(path.read_text(), HEAD)
        dw = text.split("\n## Deathwatch\n")[-1]
        row = re.search(r"(?m)^\| Tactical Speed \| Cruising Speed \| Manoeuvrability \| Structural Integrity \| Size \|\n\|[-|]+\|\n\| (.*) \|$", dw)[1].split(" | ")
        arm = re.search(r"(?m)^\| Armour \| (\d+) \| (\d+) \| (\d+) \|$", dw)
        have = dict(zip(["Tactical Speed", "Cruising Speed", "Manoeuvrability", "Structural Integrity", "Size"], row))
        have |= {"Type": re.search(r"(?m)^\*\*Type:\*\* (.*)$", dw)[1], "Armour": f"Front {arm[1]}, Side {arm[2]}, Rear {arm[3]}",
                 "Crew": re.search(r"(?m)^\*\*Crew:\*\* (.*)$", dw)[1], "Carrying": re.search(r"(?m)^\*\*Carrying Capacity:\*\* (.*)$", dw)[1]}
        points = [f"- **{'Carrying Capacity' if q == 'Carrying' else q}:** {f[q]}, not {v}{NOTES.get(name, {}).get(q, '')}" for q, v in have.items() if flat(f[q]) != flat(v)]
        points.append(f"- **Availability:** {f['Rarity']}")
        if name in WEAPONS:
            points.append(f"- **Weapons:** {WEAPONS[name]}")
        rules = dict(re.findall(r"(?m)^\*\*(" + "|".join(RULES) + r"):\*\* (.*)$", dw))
        if set(rules) != set(got):
            raise SystemExit(f"{name}: rules {set(rules) ^ set(got)}")
        quoted = []
        for r, x in got.items():
            old = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", rules[r])
            if flat(x) == flat(old) or (name, r) in REWORDED:
                continue
            quoted += [f"**{r}**, further: {x[len(old):].strip()}" if x.startswith(old) else f"**{r}:** {x}", ""]
        p = f"{a}–{z}" if z > a else str(a)
        out = [HEAD, "", "_Fan-made material._", "", "The Deathwatch profile, for use in Rogue Trader, except:", "", *points, ""]
        out += ["### Special rules in this book", "", *quoted] if quoted else []
        front, mark, tail = text.partition("<!-- errata -->")
        text = front.rstrip() + "\n\n" + "\n".join([*out, cite(p)]) + "\n" + (f"\n{mark}{tail}" if mark else "")
        write_page(path, sourced(text, range(a, z + 1)).rstrip() + "\n")
        old = list(re.finditer(rf"(?m)^\| \[[^\]]*\]\({slug}\.md\) \| .*\n", table))
        if not old:
            raise SystemExit(f"{slug}: not in the list of vehicles")
        table = table[:old[-1].end()] + f"| [{name}]({slug}.md) | RT | {f['Type']} | {f['Structural Integrity']} | {LABEL}, p. {p} (fan) |\n" + table[old[-1].end():]
    write_page(index, table)

    def under(page, head):
        i = next((i for i, (p, x) in enumerate(rows) if p == page and x.startswith("##### ") and x[6:] == head), None)
        if i is None:
            raise SystemExit(f"p. {page}: no heading {head!r}")
        end = next(k for k in range(i + 1, len(rows)) if rows[k][0] != page or rows[k][1].startswith("#"))
        return join([x for _, x in rows[i + 1:end]])

    def put(path, head, before, body, pages):
        text = without(path.read_text(), head).rstrip() + "\n"
        block = "\n".join([head, "", "_Fan-made material._", "", *body]).rstrip()
        if before:
            if text.count(f"\n{before}\n") != 1:
                raise SystemExit(f"{path.name}: no {before!r}")
            text = text.replace(f"\n{before}\n", f"\n{block}\n\n{before}\n")
        else:
            text += "\n" + block + "\n"
        write_page(path, sourced(text, pages))

    # rules of ships
    lead, *rest = under(47, "Necron Starship Special Rules")
    got = split(lead, SHIP_RULES, "p. 47")
    if set(got) != set(SHIP_RULES):
        raise SystemExit(f"p. 47: rules {set(got) ^ set(SHIP_RULES)}")
    body = [f"Hulls: {', '.join(f'[{n}](../starship-hulls/{s}.md)' for n, s in (('Cairn', 'cairn-class-tombship'), ('Scythe', 'scythe-hull'), ('Shroud', 'shroud'), ('Jackal', 'jackal'), ('Dirge', 'dirge')))}. "
            "Components: [Necron Character Guide](../starship-components/fan-made-components.md#necron-character-guide).", "", "All Necron ships are subject to these rules:", "",
            *spaced(f"**{k}:** {v}" for k, v in got.items()), *spaced(rest), "### Traversing the Webway (Necrons)", "",
            *spaced(re.sub(r"^(Conventional Warp Travel): ", r"**\1:** ", x) for x in under(47, "Traversing the Webway")), cite(47)]
    put(args.out / "starship-rules/fan-made-starship-rules.md", SHIPS, "## Custom starships", body, [47])

    # Components
    folder, body, used = args.out / "starship-components", [], set()

    def part(name, xs):
        used.add(name)
        links = []
        for to in BORROWS[name]:
            page, _, anchor = to.partition("#")
            t = (folder / f"{page}.md").read_text()
            shown = re.search(r"(?m)^# (.+)$", t)[1]
            if anchor:
                shown = next((h for h in re.findall(r"(?m)^## (.+)$", t) if re.sub(r"[^a-z0-9]+", "-", h.lower()).strip("-") == anchor), None)
                if not shown:
                    raise SystemExit(f"{page}: no {anchor}")
            links.append(f"[{shown}]({page}.md{'#' + anchor if anchor else ''})")
        return [f"**{name}:** {' '.join(xs)} (Statistics: {', '.join(links)}.)", ""]

    p48 = [x for p, x in rows if p == 48]
    i = 1
    while i < len(p48):
        x = p48[i]
        if x.startswith("#"):
            body += part(x.lstrip("# "), [p48[i + 1]])
            i += 1
        elif (m := re.match(r"([A-Z][\w ]+): ", x)) and m[1] in BORROWS:
            body += part(m[1], [x[m.end():]])
        else:
            body += [re.sub(r"^(Essential Components?(?: Notes)?): ", r"**\1:** ", x), ""]
        i += 1
    body += ["**Supplemental Components:** " + " ".join(under(49, "Supplemental Components")), ""]
    for h in [x[6:] for p, x in rows if p == 49 and x.startswith("##### ")][1:]:
        body += part(h, under(49, h)) if h in BORROWS else [f"**{h}:** {' '.join(under(49, h))}", ""]
    craft = [x.split("Necron Attack Craft: ")[1] for p, x in rows if p == 46 and "Necron Attack Craft: " in x]
    if len(craft) != 1 or used != set(BORROWS):
        raise SystemExit(f"Components: {used ^ set(BORROWS)}, attack craft {len(craft)}")
    body += [f"**Attack craft:** {craft[0]}", "", cite("46, 48–49")]
    put(folder / "fan-made-components.md", PARTS, None, body, [46, 48, 49])
    print(f"{len(VEHICLES)} vehicles with a section for {LABEL}, {len(SHIP_RULES)} ship rules, {len(used)} Components")
    return 0


if __name__ == "__main__":
    sys.exit(main())
