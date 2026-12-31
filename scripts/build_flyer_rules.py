"""build_flyer_rules.py -- OW Aces and Eagles (fan): aerial combat, the pilot specialities and the options for a fighter regiment.

Writes entities/variant-rules/aerial-combat.md and three pages in entities/specialities/; adds sections to the pages of
entities/regiment-creation/ and links to the flyers. Talents, items, qualities and flyers come from the general builders.
Runs after build_variant_rules.py. A paragraph of its pages that reaches no page stops the build.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_background_pages import linker, names  # noqa: E402
from build_origin_pages import front, join, load, spaced  # noqa: E402
from page_io import heading_anchor, write_page  # noqa: E402

BOOK, LABEL = "ow-aces-and-eagles", "OW Aces and Eagles"
FIX = [("th - Col. Bishop, 717 Fighter Wing The Rogue", "– Col. Bishop, 717th Fighter Wing\nThe Rogue"), ("st All combat flyers in the 41 Milennium", "All combat flyers in the 41st Milennium"),
       ("- Cpt. Rissc commenting on the death of the White Harbinger The basic", "– Cpt. Rissc commenting on the death of the White Harbinger\nThe basic"), ("- Jek Tono Porkins", "– Jek Tono Porkins"),
       ("boys.” - Last vox transmission of Lt. Grilude The outcome", "boys.”\n– Last vox transmission of Lt. Grilude\nThe outcome"), ("Vey Hard", "Very Hard"),
       ("make your choice.” - Cpt. Syyl", "make your choice.” – Cpt. Syyl"), ("a powerful force in the st 41 Millennium", "a powerful force in the 41st Millennium"), ("as determined by table 1.", "as determined by the table below.")]
TALENT_FIX = [("Weapon-Training(", "Weapon Training ("), ("Weapon-Training", "Weapon Training"), ("Iron-Jaw", "Iron Jaw"), ("Tank-Hunter", "Tank Hunter")]
FIELD = re.compile(r"(Characteristic Bonus|Characteristics|Cost|Starting Aptitudes|Starting Skills?|Starting Talents?|Starting Equipment|Starting Kit|Standard Equipment|Aces High|Special|Wounds): ")
REGIMENT = {"regiment-types": ["Fighter-Wing"], "training-doctrines": ["Anti-Armor", "Interceptors", "Reconnaissance", "Night Operations"], "special-equipment-doctrines": ["Ground Attack", "Stealth"]}


def cite(a, z=None):
    return f"_Source: {LABEL}, p. {a}{f'–{z}' if z and z != a else ''} (fan)_"


class Text:
    def __init__(self, raw, rec):
        self.rows, self.used = [], set()
        for p, x in load(raw, rec):
            for a, b in FIX:
                x = x.replace(a, b)
            self.rows += [(p, y) for y in x.split("\n")]

    def under(self, page, head, stop=1):
        """(last page, paragraphs) under a heading, up to the next one, over a page break"""
        hits = [i for i, (p, x) in enumerate(self.rows) if p == page and x.startswith("#") and x.lstrip("# ") == head]
        if len(hits) != 1:
            raise SystemExit(f"{BOOK} p. {page}: {len(hits)} headings {head!r}")
        i = hits[0]
        self.used.add(i)
        out = []
        while (i := i + 1) < len(self.rows) and not self.rows[i][1].startswith("#"):
            self.used.add(i)
            out.append(self.rows[i])
        return out

    def missing(self, a, z, but):
        return [(p, x[:70]) for i, (p, x) in enumerate(self.rows) if a <= p <= z and i not in self.used and x.lstrip("# ") not in but]


def body(rows):
    """paragraphs as Markdown: bullets as a list, tables whole, a cut sentence joined"""
    out = []
    for x in join([x for _, x in rows]):
        out.append("- " + x[2:] if x.startswith("• ") else re.sub(r"\| (?=\|)", "|\n", x) if x.startswith("| ") else x)
    return re.sub(r"(?m)^(- .*)\n\n(?=- )", r"\1\n", "\n\n".join(out)).split("\n\n")


def fields(text):
    at = list(FIELD.finditer(text))
    return text[:at[0].start()].strip(), {m[1]: text[m.end():z.start() if z else len(text)].strip() for m, z in zip(at, at[1:] + [None])}


def aerial(t):
    """[(level, title, first page, rows)]"""
    plan = [(2, "Basics", 10, "Aerial Combat"), (2, "Maneuvers", 11, None), *((3, h, 11, None) for h in ("Speed-up/Stall", "Tight Turn", "Immelmann Turn", "Sideslip")), (3, "Jink", 12, None), (3, "On His Tail", 12, None), (3, "Combining Maneuvers", 12, None),
            (3, "Strafing Run", 32, "Maneuver: Strafing Run"), (2, "Other Actions", 12, None), (3, "Dodge (Reaction)", 12, None), (3, "Eject (Reaction)", 12, None), (3, "Lock-On (Full Action)", 13, None),
            (2, "Perils of Flight", 14, None), (3, "G-Force", 14, None), (3, "Stalls", 14, None), (3, "Collisions", 14, None), (3, "Damage", 14, None), (3, "Blindness", 15, None),
            (2, "Dances of Death", 15, None), (3, "Stage I: Detection", 15, None), (4, "Sensors", 15, None), (3, "Stage II: Closing", 16, None), (4, "Tactics", 16, None), (5, "Drive", 16, None), (5, "Flank", 16, None), (5, "Feint", 17, None), (5, "Tactics table", 17, None),
            (4, "Alternative Tactics", 17, None), (5, "Stealth", 17, None), (5, "Flee", 17, None), (3, "Stage III: Attack", 18, None),
            (2, "Flyers", 26, None), (2, "Weapons and Mounts", 31, "Weapons"), (3, "Twin-Linked", 31, None), (3, "Attacking With Gunners", 32, None), (3, "Attacking with Bombs", 37, None),
            (2, "Flight Gear", 39, None), (3, "Customizations", 42, None), (3, "Insignia and Nose Art", 45, None), (3, "What Difference Does it Make?", 46, "Make?"), (2, "Useful Talents of Other Books", 18, "Old Talents")]
    got = [(lv, title, page, t.under(page, head or title)) for lv, title, page, head in plan]
    by = {x[1]: x[3] for x in got}
    # the box "Collisions" stands between the two halves of "Damage"
    tail = by["Collisions"].pop()
    if not tail[1].startswith("including hit locations"):
        raise SystemExit(f"{BOOK}: damage not read: {tail}")
    by["Damage"].append(tail)
    return got


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    rec = next(r for r in json.loads(args.manifest.read_text()) if r["slug"] == BOOK)
    t, today = Text(args.raw_dir, rec), datetime.date.today().isoformat()
    link = linker(names(args.out / "talents"))

    def talents(v):
        for a, b in TALENT_FIX:
            v = v.replace(a, b)
        return link(v)

    def save(path, lines):
        write_page(path, re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).rstrip() + "\n")

    def head(title, slug, kind, tags, pages):
        x = front(title, slug, kind, [*tags, "fan-made"], ["ow"], [f"ow/{BOOK} p{p}" for p in pages], today)
        x.insert(x.index("sources:"), "authority: fan")
        return [*x, f"# {title}", ""]

    # aerial combat
    parts = aerial(t)
    out = head("Aerial Combat", "aerial-combat", "rules", ["rules", "variant-rules"], [*range(10, 19), 26, 31, 32, 37, 39, 42, 43, 45, 46])
    out += [f"> **Fan-made variant rules** for Only War, from {LABEL}. By its own account a version of the aerial combat rules of Rogue Trader: Into the Storm with small changes, for whole campaigns of pilots.", "",
            "**Official rules:** [Driving and Vehicle Combat](../vehicle-rules/driving-and-vehicle-combat.md#aerial-combat-rt)", "",
            "**Also from this book:** [pilot specialities](../specialities/specialities.md#fan-made-specialities), [Fighter-Wing regiment](../regiment-creation/regiment-types.md#fighter-wing), [flyers](../vehicles/vehicles.md#aircraft-and-attack-craft), "
            "[missiles and rockets](../weapons/flyer-missiles-and-rockets.md), [bombs](../weapons/flyer-bombs.md), [flight gear, customizations and insignia](../gear/vehicle-upgrades.md), [Guided](../qualities/guided-quality.md) weapons", ""]
    for lv, title, page, rows in parts:
        xs = body(rows)
        if title == "Useful Talents of Other Books":
            tables = [x for _, x in rows[1:]]                # the overview of the talents, on two pages
            if len(tables) != 2 or not all(x.startswith("| Talent |") for x in tables):
                raise SystemExit(f"{BOOK} p. 18: {len(tables)} paragraphs behind the list of talents")
            split = [[y.strip() for y in re.sub(r"\| (?=\|)", "|\n", x).split("\n")] for x in tables]
            overview = split[0] + split[1][2:]
            pages = {re.sub(r"[^a-z]", "", n.lower()): to for n, to in names(args.out / "talents").items()}
            new = [re.sub(r"^\| ([^|]+) \|", lambda m: f"| [{m[1]}]({pages[re.sub(r'[^a-z]', '', m[1].lower())]}) |", y) if n > 1 else y for n, y in enumerate(overview)]
            if len(new) != 29:
                raise SystemExit(f"{BOOK} p. 19: {len(new) - 2} talents instead of 27")
            out += ["## Talents for Pilots", "", "Unless otherwise stated, Operate (Aeronautica) is a prerequisite for each of them (p. 18).", "", *new, "", cite(19, 20), ""]
            rows = rows[:1]
            intro, lst = rows[0][1].split(": ", 1)          # not from xs: the list has no full stop, so join() adds the table to it
            official = {re.sub(r"[^a-z]", "", n.lower()): (n, to) for n, to in names(args.out / "talents").items()}
            same = {"armormonger": "armourmonger", "lighteningreflexes": "lightningreflexes", "weapontech": "weapontech", "heightenedsensessight": "heightenedsenses"}
            words, found = lst.split(), []
            while words:                                     # the list is printed without commas
                for n in range(min(5, len(words)), 0, -1):
                    k = re.sub(r"[^a-z]", "", "".join(words[:n]).lower())
                    if (k := same.get(k, k)) in official:
                        found.append((f"[{official[k][0]}]({official[k][1]})" + (" (Sight)" if k == "heightenedsenses" else "")))
                        words = words[n:]
                        break
                else:
                    raise SystemExit(f"{BOOK} p. 18: talent not known: {' '.join(words[:5])}")
            xs = [intro + ":", ", ".join(found) + "."]
        out += [f"{'#' * lv} {title}", "", *spaced(xs), *([cite(page, rows[-1][0]), ""] if rows else [])]
    folder = args.out / "variant-rules"
    save(folder / "aerial-combat.md", out)
    index = folder / "variant-rules.md"
    x = index.read_text().rstrip() + f"\n| [Aerial Combat](aerial-combat.md) | aerial combat of Rogue Trader and Deathwatch, for use in Only War | maneuvers, G-force, dogfights in three stages | {LABEL} (fan) |\n"
    x = x.replace("lines: [dh1]", "lines: [dh1, ow]").replace("fan-made, line-dh1]", "fan-made, line-dh1, line-ow]").replace("\n---\n\n# ", f'\n  - "ow/{BOOK}"\n---\n\n# ', 1)
    write_page(index, x)

    # specialities
    rows = []
    for name, a, own, page in (("Flight Leader", 6, "Flight Leader Talents", 7), ("Hotshot Ace", 8, "Hotshot Ace Talents", 8), ("Support Pilot", 9, "Support Pilot Talents", 9)):
        lead, f = fields(" ".join(x for _, x in t.under(a, name)))
        if set(f) != {"Characteristic Bonus", "Starting Aptitudes", "Starting Skills", "Starting Talents", "Starting Equipment", "Wounds"}:
            raise SystemExit(f"{name}: not read: {sorted(f)}")
        slug, adv = f"{name.lower().replace(' ', '-')}-ow", []
        out = head(f"{name} (OW)", slug, "ow-speciality", ["speciality"], range(a, page + 1))
        out += [f"> **Fan-made:** this speciality is not from an official rulebook. It appears only in {LABEL}.", "", "Only War [speciality](specialities.md) for a [Fighter-Wing](../regiment-creation/regiment-types.md#fighter-wing) regiment. Rules for flyers: [Aerial Combat](../variant-rules/aerial-combat.md).", "", "## Rules", ""]
        out += [y for h, v in f.items() for y in (f"**{h}:** {talents(v) if h == 'Starting Talents' else v}", "")]
        out += ["## Talents of the speciality", "", *spaced([x for _, x in t.under(page, own)])]
        i = next(i for i, (p, x) in enumerate(t.rows) if p == page and x.lstrip("# ") == own)
        for p, x in t.rows[i + 1:]:
            if p != page or x.startswith("#### "):
                break
            if x.startswith("##### "):
                h = x.lstrip("# ")
                m = re.match(r"Type: (.*?) Cost: (\d+ xp)\.? Effect: (.*)$", " ".join(y for _, y in t.under(page, h)))
                if not m:
                    raise SystemExit(f"{name}: talent not read: {h}")
                adv.append(f"{h} ({m[2]})")
                out += [f"### {h}", "", f"**Type:** {m[1]}", "", f"**Cost:** {m[2]}", "", m[3], ""]
        out += [cite(a, page), "", "## Description", "", lead, "", cite(a)]
        save(args.out / "specialities" / f"{slug}.md", out)
        rows.append(f"| [{name}]({slug}.md) | {f['Characteristic Bonus']} | {f['Starting Aptitudes'].rstrip('.')} | {f['Wounds']} | {', '.join(adv)} | {LABEL}, p. {a} (fan) |")
    index = args.out / "specialities/specialities.md"
    new = "\n".join(["## Fan-made specialities", "", "For pilots, see [Aerial Combat](../variant-rules/aerial-combat.md).", "", "| Speciality | Bonus | Aptitudes | Wounds | Talents | Source |", "|---|---|---|---|---|---|", *rows, "", ""])
    x = index.read_text()
    if x.count("## General rules\n") != 1:
        raise SystemExit("specialities.md: general rules not found")
    write_page(index, x.replace("## General rules\n", new + "## General rules\n").replace("\n---\n\n# ", f'\n  - "ow/{BOOK} p6"\n---\n\n# ', 1))

    # regiment options
    where = {"Fighter-Wing": 4, "Anti-Armor": 4, "Interceptors": 5, "Reconnaissance": 5, "Night Operations": 5, "Ground Attack": 5, "Stealth": 6}
    index = args.out / "regiment-creation/regiment-creation.md"
    top = index.read_text()
    intro = t.under(4, "Training Doctrines")
    for slug, opts in REGIMENT.items():
        path = args.out / "regiment-creation" / f"{slug}.md"
        x, add, glance = path.read_text(), [f"## {LABEL} (fan)", ""], []
        if slug != "regiment-types":
            add += spaced([intro[0][1].split("85 kills ")[1]]) + [cite(4), ""]
        last = 4
        for n in opts:
            got = t.under(where[n], n)
            lead, f = fields(" ".join(y for _, y in got))
            last = max(last, got[-1][0])
            title = n if f"\n### {n}\n" not in x else f"{n} (Aces and Eagles)"
            f = {{"Starting Skill": "Starting Skills", "Starting Talent": "Starting Talents"}.get(h, h): v for h, v in f.items()}
            f["Cost"] = re.match(r"\d+", f["Cost"])[0]
            f = {h: talents(v) if h == "Starting Talents" else v for h, v in f.items()}
            add += [f"### {title}", "", *(y for h, v in f.items() for y in (f"**{h}:** {v}", "")), lead, "", cite(where[n], got[-1][0]), ""]
            gives = "; ".join(filter(None, [f.get("Characteristics", ""), f.get("Starting Skills", ""), f.get("Starting Talents", ""), "standard kit" if {"Starting Kit", "Standard Equipment"} & set(f) else "", "special rule" if {"Special", "Aces High"} & set(f) else ""]))
            glance.append(f"| [{title}](#{heading_anchor(title)}) | {f['Cost']} | {gives} | {LABEL}, p. {where[n]} (fan) |")
        lines = x.rstrip().split("\n")
        end = next(i for i, y in enumerate(lines) if y.startswith("|---"))
        while lines[end + 1].startswith("|"):
            end += 1
        x = "\n".join(lines[:end + 1] + glance + lines[end + 1:] + ["", *add]).rstrip() + "\n"
        write_page(path, x.replace("\n---\n\n# ", "".join(f'\n  - "ow/{BOOK} p{p}"' for p in range(4 if slug != "special-equipment-doctrines" else 5, last + 1)) + "\n---\n\n# ", 1))
        top, n = re.subn(rf"(\[\d+ options\]\({slug}\.md\))", rf"\1, {len(opts)} of them fan-made", top)
        if n != 1:
            raise SystemExit(f"regiment-creation.md: no link to {slug}")
        top = re.sub(rf"\[(\d+) options\]\({slug}\.md\)", lambda m: f"[{int(m[1]) + len(opts)} options]({slug}.md)", top)
    write_page(index, top)

    # links to the variant from the official rules and from the flyers
    note = "**Variant rules (fan-made):** [Aerial Combat](../variant-rules/aerial-combat.md)"
    flyers = [f for f in (args.out / "vehicles").glob("*.md") if f"ow/{BOOK} p" in f.read_text() and f.stem != "vehicles"]
    if len(flyers) != 7:
        raise SystemExit(f"{len(flyers)} flyers instead of 7")
    for path in [args.out / "vehicle-rules/driving-and-vehicle-combat.md", args.out / "qualities/guided-quality.md", *flyers]:
        x = path.read_text()
        if note not in x:
            write_page(path, re.sub(r"(?m)^(# .*)$", lambda m: f"{m[1]}\n\n{note}", x, count=1))

    # everything from these pages has to be somewhere; the title page of a chapter and heads without text of their own are named here
    for a, z in ((4, 18), (31, 32)):
        lost = [x for x in t.missing(a, z, {"Equipment Doctrines", "Pilot Characters", "New Talents", "Adrenaline Rush", "Blind Spot", "New Trait: Guided (X)", "Weapon Profiles", "Las Weapons", "Long Barrel Lascannon", "Long Barrel Multi-Laser", "Imperial Navy Fighter Squadrons"})
                if not re.match(r"\"Fighting in the air|“Up there the world|“I won’t have|Tier: |Aptitudes: |Prerequisites: |An intense dog-fight|This pilot’s familiarity|Slower moving proj|A longer and heavier|This version of the multi", x[1])]
        if lost:
            raise SystemExit("not on a page:\n" + "\n".join(f"  p. {p}: {x}" for p, x in lost))
    print(f"aerial combat, {len(rows)} specialities, {sum(map(len, REGIMENT.values()))} regiment options, {len(flyers)} flyers linked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
