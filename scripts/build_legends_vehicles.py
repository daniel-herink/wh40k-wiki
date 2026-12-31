"""build_legends_vehicles.py -- RT Legends of the Expanse (fan), chapter 6: Only War vehicles for use in Rogue Trader.

The book repeats the profiles of Only War. Each vehicle page gets one short section: the values that differ, the availability
and the special rules that are not those of the page, in the words of the book. Runs after build_vehicle_pages.py and can be
repeated. A vehicle or rule that is not recognised stops the build.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_io import write_page  # noqa: E402

BOOK, LABEL = "rt-legends-of-the-expanse-2-9-18", "RT Legends of the Expanse (2-9-18)"
HEAD = "## Rogue Trader – Legends of the Expanse (fan)"
PAGE = {"Chimera Armoured Transport": "chimera", "Tauros Assault Vehicles": "tauros-assault-vehicle"}
SPEEDS = ["Tactical Speed", "Cruising Speed", "Manoeuvrability", "Structural Integrity", "Size"]
FIELDS = ["Type", *SPEEDS, "Armour", "Crew", "Carrying Capacity"]
# rule of the book -> the vehicle trait that says the same; quoted only if the page lacks the trait
SAME = {"Enhanced Motive Systems": "Enhanced Motive Systems", "Extremely Volatile": "Extremely Volatile", "Reinforced Hull": "Reinforced Armour", "Ponderous": "Ponderous",
        "Open Topped": "Open-Topped", "Open-Topped": "Open-Topped", "Amphibious": "Amphibious", "Immobile": "Immobile"}
# rule of the book -> trait it replaces; always quoted
OTHER = {"Reliable": "Rugged", "Command and Control": "Command and Control", "Damage Control": "Damage Control", "Super-Heavy": "Super-Heavy", "Sentry": "Sentry",
         "Improved Reinforced Hull": "Reinforced Armour", "Anti-Air": "Anti-Air", "Burrower": "Burrower"}
OWN = ["Repair Winch", "Towing", "Noxious Fuel", "Problematic Targeting", "Artillery Towing", "Modular Weapon Mount", "Firing Ports", "Remote Controlled", "Limited Attacks",
       "Sustained Fire", "Gyroscopic Stabilization", "Reinforced Turret", "Rocket Ordinance", "Multi-Spectral Auspex", "Automated Logis Engine"]
NAME = re.compile(r"(?:● )?\b(?<!Improved )(" + "|".join(sorted(map(re.escape, [*SAME, *OTHER, *OWN, "Ground Vehicle"]), key=len, reverse=True)) + r"): ")
SILENT = {"Enclosed", "Tracked Vehicle", "Wheeled Vehicle"}                    # the book never names these
# compared by hand with the page (2026-12-31): the crew that differs, and additions to the weapons
CREW = {"Hydra Flak Tank", "Shadowsword"}
WEAPONS = {"Tarantula Sentry Gun": "Weapons are assumed to have a Preysense Sight and a Targeter."}
# two bullets of p. 122 printed into each other
FIX = [("the result may be re-rolled, but ● Ground Vehicle: This vehicle follows the rules for ground vehicles the second result stands. Putting out fires in this vehicle is a free action.",
        "the result may be re-rolled, but the second result stands. Putting out fires in this vehicle is a free action. ● Ground Vehicle: This vehicle follows the rules for ground vehicles")]


def flat(s):
    return re.sub(r"[^a-z0-9+-]", "", s.lower().replace("–", "-").replace("−", "-"))


def vehicles(text):
    """[(name, page, fields, availability, [(rule, text)], whole section)]"""
    text = text[text.index("##### Atlas Recovery Vehicle"):text.index("Vehicle Weapons\n\nThis section contains")]
    out = []
    page = 101
    for sec in re.split(r"(?m)^(?=##### (?!Weapons|Special Rules|Baneblade \(Cont))", text):
        name = sec.split("\n")[0].lstrip("# ")
        here = page
        page = int((re.findall(r"<!-- page (\d+) -->", sec) or [page])[-1])
        sec = re.sub(r"<!-- page \d+ -->\s*", "", sec)
        if "##### Special Rules" not in sec:
            if sec.strip():
                raise SystemExit(f"{BOOK}: no rules under {name!r}")
            continue
        profile = " ".join(re.search(r"(?s)Type:.*?Carrying Capacity:[^\n#]*", sec)[0].split())
        f = {k: v.strip() for k, v in re.findall("(" + "|".join(FIELDS) + "): ?(.*?)(?=(?:" + "|".join(FIELDS) + "):|$)", profile)}
        rules = " ".join(sec.split("##### Special Rules")[1].split())
        for a, b in FIX:
            rules = rules.replace(a, b)
        m = re.search(r"Availability: ((?:Extremely |Very )?Rare|(?:Near )?Unique(?:, Best Craftsmanship)?|Average)\b", rules)
        if not m:
            raise SystemExit(f"{name}: no availability")
        rules = rules[:m.start()].strip()                   # behind it stands the description of the next vehicle
        at = list(NAME.finditer(rules))
        if not at or at[0].start():
            raise SystemExit(f"{name}: rules not read: {rules[:80]!r}")
        got = [(a[1], rules[a.end():z.start() if z else len(rules)].strip()) for a, z in zip(at, at[1:] + [None])]
        if any("●" in x for _, x in got):
            raise SystemExit(f"{name}: a rule is not in the lists: {got}")
        out.append((name, here, f, m[1], got))
    return out


def on_page(text):
    """The Only War profile of a page: values by field, and the vehicle traits."""
    row = re.search(r"(?m)^\| Tactical Speed \| Cruising Speed \| Manoeuvrability \| Structural Integrity \| Size \|\n\|[-|]+\|\n\| (.*) \|$", text)[1].split(" | ")
    a = re.search(r"(?m)^\| Armour \| (\d+) \| (\d+) \| (\d+) \|$", text)
    traits = re.search(r"(?m)^\*\*Vehicle traits:\*\* (.*)$", text)[1]
    names = [re.sub(r"\s*\(.*|†", "", x).strip() for x in re.split(r", (?![^(]*\))", re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", traits))]
    return {**dict(zip(SPEEDS, row)), "Armour": f"Front {a[1]}, Side {a[2]}, Rear {a[3]}"}, names


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    found = vehicles((args.raw_dir / "rt" / BOOK / f"{BOOK}-full.md").read_text())
    if len(found) != 24:
        raise SystemExit(f"{len(found)} vehicles instead of 24")
    index = args.out / "vehicles/vehicles.md"
    table = re.sub(rf"(?m)^.*\| {re.escape(LABEL)}, p\. \d+ \(fan\) \|\n", "", index.read_text())
    differ = 0
    for name, page, f, avail, rules in found:
        slug = PAGE.get(name) or re.sub(r"[^a-z]+", "-", name.lower())
        path = args.out / f"vehicles/{slug}.md"
        text = re.sub(rf"(?ms)^{re.escape(HEAD)}\n.*?(?=^## |^<!-- errata -->|\Z)", "", path.read_text())
        have, traits = on_page(text)
        points, blank = [], []
        for k, v in have.items():
            if not f.get(k):
                blank.append(k)
            elif flat(f[k]) != flat(v) and not {flat(f[k]), flat(v)} <= {"na", "none"}:
                points.append(f"- **{k}:** {re.sub(r'^-', '–', f[k])}, not {v}")
        differ += bool(points)
        if name in CREW:
            points.append(f"- **Crew:** {f['Crew']}")
        points.append(f"- **Availability:** {avail}")
        if name in WEAPONS:
            points.append(f"- **Weapons:** {WEAPONS[name]}")
        if blank:
            points.append(f"- {', '.join(blank)}: left blank in the book")
        quoted, named = [], set()
        for r, x in rules:
            trait = SAME.get(r) or OTHER.get(r)
            named.add(trait)
            if r == "Ground Vehicle" or r in SAME and trait in traits:
                continue
            quoted += [f"**{r}:** {x}", ""]
        lacks = [x for x in traits if x not in named | SILENT]
        if lacks:
            points.append(f"- Not named in the book: {', '.join(lacks)}")
        out = [HEAD, "", "_Fan-made material._", "", "The Only War profile, for use in Rogue Trader, except:", "", *points, ""]
        if quoted:
            out += ["### Special rules in this book", "", *quoted]
        out += [f"_Source: {LABEL}, p. {page} (fan)_", ""]
        a, mark, z = text.partition("<!-- errata -->")
        text = a.rstrip() + "\n\n" + "\n".join(out) + (f"\n{mark}{z}" if mark else "")
        top, rest = text.split("\n---\n", 1)
        if f"rt/{BOOK} p" not in top:
            top += f'\n  - "rt/{BOOK} p{page}"'
            top = re.sub(r"(?m)^lines: \[(.*)\]$", lambda m: m[0] if "rt" in m[1].split(", ") else f"lines: [rt, {m[1]}]", top)
            top = re.sub(r"(?m)^tags: \[(.*)\]$", lambda m: "tags: [" + ", ".join(dict.fromkeys([*m[1].split(", "), "line-rt", "fan-made"])) + "]", top)
        write_page(path, (top + "\n---\n" + rest).rstrip() + "\n")
        rows = [m for m in re.finditer(rf"(?m)^\| \[[^\]]*\]\({slug}\.md\) \| .*\n", table)]
        if not rows:
            raise SystemExit(f"{slug}: not in the list of vehicles")
        title = re.match(r"\| (\[[^\]]*\]\([^)]*\))", rows[-1][0])[1]
        table = table[:rows[-1].end()] + f"| {title} | RT | {f['Type']} | {f['Structural Integrity']} | {LABEL}, p. {page} (fan) |\n" + table[rows[-1].end():]
    write_page(index, table)
    print(f"{len(found)} vehicles with a section for {LABEL}, {differ} with other values")
    return 0


if __name__ == "__main__":
    sys.exit(main())
