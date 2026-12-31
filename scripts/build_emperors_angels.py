"""build_emperors_angels.py -- DW The Emperor's Angels (fan): training packages, advanced specialities, hulls and two pages of variant rules.

Writes pages in entities/deeds/, alternate-ranks/, starship-hulls/ and variant-rules/ and adds them to the indexes there. Talents, armour,
weapons and upgrades come from the general builders. The advance tables are images in the book: data/emperors_angels.json. Of the reprinted
Rogue Trader starship and warp rules (p. 35-103) only the changes are given; each is checked against the text of its page. p. 8 repeats
Rites of Battle p. 100. Runs after build_flyer_rules.py.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_career_pages import Talents, advance_table, key  # noqa: E402
from build_item_pages import slugify, source_label  # noqa: E402
from build_origin_pages import front, join, load, spaced  # noqa: E402
from page_io import heading_anchor, write_page  # noqa: E402

PARTS = "../starship-components/"
FACILITIES, CARGO = PARTS + "additional-facilities.md", PARTS + "cargo-and-passenger-compartments.md"
# Component, page on the wiki, Rogue Trader, this book, page, words that must stand on that page
CHANGED = [
    ("Cargo Hold and Lighter Bay", CARGO, "+50 Achievement Points, Trade or Criminal objective", "+1 Renown on completing a Trade or Reinforcement objective", 52, "Trade or Reinforcement objective, the players earn an additional 1 Renown"),
    ("Compartmentalised Cargo Hold", CARGO, "+100 Achievement Points, Trade objective", "+1 Renown on completing a Trade objective", 52, "working toward a Trade objective, the players earn an additional 1 Renown"),
    ("Main Cargo Hold", CARGO, "+125 Achievement Points, Trade objective", "+1 Renown on completing a Trade or Resupply objective", 52, "Trade or Resupply objective, the players earn an additional 1 Renown"),
    ("Luxury Passenger Quarters", CARGO, "+100 Achievement Points, Trade, Criminal or Creed objective", "+1 Renown on completing an objective with passengers of note aboard", 52, "transporting passengers of note, the players earn an additional 1 Renown"),
    ("Barracks", CARGO, "+100 Achievement Points, Military objective", "+1 Renown on completing a combat related objective", 52, "completing combat related objectives, the players earn 1 additional Renown"),
    ("Brig", CARGO, "+25 Achievement Points, where prisoners are useful", "+1 Renown on completing such an objective", 93, "the players earn 1 additional Renown upon completing that objective"),
    ("Munitorium", FACILITIES, "+25 Achievement Points, Military objective", "+25 Requisition per mission", 53, "an additional 25 points of requisition per mission"),
    ("Temple-shrine to the God Emperor", FACILITIES, "+100 Achievement Points, Creed objective", "+1 Renown on completing an objective with the Ecclesiarchy or other Astartes", 53, "1 Additional Renown when completing objective with the Ecclesiarchy or other Astartes"),
    ("Trophy Room", FACILITIES, "+50 Achievement Points, Exploration, Trade or Criminal objective", "the crew’s Renown counts as 5 higher for notoriety", 53, "treat their Renown as 5 points higher for the purpose of determining notoriety"),
    ("Observation Dome", FACILITIES, "+50 Achievement Points, Exploration objective", "+1 Renown on completing an Exploration objective", 53, "Exploration objective, the players receive 1 additional Renown"),
]
# the bonus is left out, nothing takes its place: Component, page, bonus in Rogue Trader, page of this book
DROPPED = [("R–50 Auspex Multi-band", PARTS + "auger-arrays.md", "+50, Exploration objective", 45), ("BG-15 Assault Scanners", PARTS + "auger-arrays.md", "+50, Military objective", 49),
           ("Flight Command Bridge", PARTS + "ships-bridges.md", "+25, Trade objective with small craft", 49), ("Stygies-pattern Bombardment Cannons", PARTS + "macrobatteries.md", "+50, Military objective against a planet", 77),
           ("Cloudmining Facility", FACILITIES, "+50 to an ongoing Endeavour", 95), ("Manufactorum", FACILITIES, "+10, Trade objective", 95),
           ("Plasma Scoop", FACILITIES, "+5 (+25 by the errata), objective that moves or transports something", 96), ("Spacedock Piers", FACILITIES, "+100, Trade objective", 96)]
COST = [("Supplemental, 1 SP; Essential, no extra SP", "Scarce", "9–14"), ("Supplemental, 2 SP; Essential, +1 SP", "Rare", "15–20"), ("Supplemental, 3 SP; Essential, +2 SP", "Very Rare", "21–30"),
        ("Archeotech", "Extremely Rare", "31–50"), ("Xenotech", "Near Unique", "51–70")]            # p. 38, two tables that are images
FIELD = re.compile(r"(?:(?<=\s)|^)(Rank|Restriction|Renown|Cost|New Signature Wargear|New Honou?r Awarded|New Honour|Special|Starting Skills|Starting Talents|Hull Type|Dimensions|Mass|Crew|Accel|Speed|Detection|Armour|Space|"
                   r"Manoeuvrability|Hull Integrity|Turret Rating|Weapon Capacity|Ship Points|Special Ability - Servitor Assisted Systems): ?")
HULL_ROW = [("Speed", "Speed"), ("Man.", "Manoeuvrability"), ("Det.", "Detection"), ("Hull Int.", "Hull Integrity"), ("Armour", "Armour"), ("Turrets", "Turret Rating"), ("Space", "Space"), ("SP", "Ship Points"), ("Weapon capacity", "Weapon Capacity")]
HULLS = [("Space Marine Battle Barge", 39), ("Space Marine Strike Cruiser", 39), ("Hunter Class Destroyer", 40), ("Gladius Class Frigate", 40), ("Nova Class Frigate", 41)]
CAREERS = {"Apothecary": "apothecary-dw", "Assault Marine": "assault-marine-dw", "Devastator": "devastator-marine-dw", "Tactical Marine": "tactical-marine-dw"}


def md(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(str, r)) + " |" for r in rows), ""]


def fields(text, first):
    """(text in front, {label: value}); the first label is given, as "Rank" or "Cost" may also stand in the background"""
    at = [m for m in FIELD.finditer(text) if m.start() >= text.index(first + ":")]
    return text[:at[0].start()].strip(), {m[1]: text[m.end():n.start() if n else len(text)].strip() for m, n in zip(at, [*at[1:], None])}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    data = json.loads((args.manifest.parent / "emperors_angels.json").read_text())
    book, today = data["book"], datetime.date.today().isoformat()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    label, talents, rows = source_label({"slug": book, "line": "dw"}, meta), Talents(args.out), load(args.raw_dir, meta[book])
    for f in ("linear-penetration-x", "eviscerating-shots-x", "wide-reaching-devastation-x"):
        if not (args.out / "talents" / f"{f}.md").exists():
            raise SystemExit(f"no page talents/{f}.md")
        talents.at[key(f[:-2].replace("-", " "))] = f"{f}.md"
    if not (args.out / "talents/stalwart-defence.md").exists():
        raise SystemExit("no page talents/stalwart-defence.md")
    talents.at.setdefault(key("Stalwart Defense"), "stalwart-defence.md")                 # American spelling in this book
    src = lambda *ps: ", ".join([f"{label}, p. {'–'.join(map(str, ps))} (fan)"])          # noqa: E731
    cite = lambda *ps: f"_Source: {src(*ps)}_"                                            # noqa: E731

    def section(page, head):
        """paragraphs under a heading of the page; the background's own source is taken out: (paragraphs, source)"""
        hit = [i for i, (p, x) in enumerate(rows) if p == page and x.startswith("#") and x.lstrip("# ") == head]
        if len(hit) != 1:
            raise SystemExit(f"p. {page}: {len(hit)} headings {head!r}")
        xs, origin = [], None
        for p, x in rows[hit[0] + 1:]:
            if p != page or x.startswith("#"):
                break
            if x.startswith("Source Disclaimer:"):
                m = re.search(r"(?:taken|comes?) from (.+?)\.?$", x)
                origin = m[1] if m else None
            elif x != "Column 2":
                xs.append(x)
        if not xs:
            raise SystemExit(f"p. {page}: nothing under {head!r}")
        return join(xs), origin

    def need(page, words):
        flat = lambda s: re.sub(r"\s+", " ", s).lower()                                   # noqa: E731
        if flat(words) not in flat(" ".join(x for p, x in rows if p == page)):
            raise SystemExit(f"p. {page}: not on the page: {words!r}")

    def save(folder, slug, title, kind, tags, pages, body, note=True):
        head = front(title, slug, kind, [*tags, "fan-made"], ["dw"], [f"dw/{book} p{p}" for p in pages], today)
        head.insert(head.index("sources:"), "authority: fan")
        head += [f"# {title}", ""] + ([f"> **Fan-made:** this is not from an official rulebook. It appears only in {label}.", ""] if note else [])
        write_page(args.out / folder / f"{slug}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(head + body)).rstrip() + "\n")

    def extend(path, before, block, line=False):
        """put a block in front of a heading (None: at the end) and name the book among the sources"""
        x = path.read_text()
        if f"dw/{book}" in x:
            raise SystemExit(f"{path.name}: already has this book; build the page again first")
        if before is None:
            x = x.rstrip() + "\n" + ("" if line else "\n") + "\n".join(block).rstrip() + "\n"
        elif x.count(f"\n{before}\n") == 1:
            x = x.replace(f"\n{before}\n", "\n" + "\n".join(block).rstrip() + f"\n\n{before}\n")
        else:
            raise SystemExit(f"{path.name}: no {before!r}")
        x = x.replace("\n---\n\n# ", f'\n  - "dw/{book}"\n---\n\n# ', 1)
        m = re.search(r"(?m)^lines: \[(.*)\]$", x)
        if "dw" not in m[1].split(", "):
            x = x.replace(m[0], f"lines: [{m[1]}, dw]", 1)
            x = re.sub(r"(?m)^(tags: \[.*)\]$", r"\1, line-dw]", x, count=1)
        write_page(path, x)

    def background(xs, origin):
        return ["## Background", "", *spaced(xs), *([f"Background text taken from {origin}, according to the book.", ""] if origin else [])]

    # training packages
    packs = []
    for page, head in [(p, x.lstrip("# ")) for p, x in rows if 4 <= p <= 6 and re.match(r"#+ New Deed/Distinction", x)]:
        name = re.sub(r"^New Deed/Distinction:? ", "", head)
        xs, origin = section(page, head)
        i = next(i for i, x in enumerate(xs) if re.search(r"Cost: ?500 ?XP", x))
        lead, f = fields(xs[i], "Cost")
        after = xs[i + 1:]
        m = re.match(r"(Rapid Reload) (Both the 8th and 9th Companies .+)$", f.get("Starting Talents", ""))      # no full stop in between
        if m:
            f["Starting Talents"], after = m[1], [m[2], *after]
        if set(f) != {"Cost", "Starting Skills", "Starting Talents"}:
            raise SystemExit(f"{name}: read {sorted(f)}")
        skills = f["Starting Skills"].replace("[(Trade (Shipwright) or Pilot (Choose One)] and", "Trade (Shipwright) or Pilot (Choose One);").replace("Drive(", "Drive (")
        talent = talents.link(f["Starting Talents"].replace(" (See Below)", ""), name)
        slug = slugify(name) + "-deed"
        save("deeds", slug, name, "deed", ["deed", "distinction"], [page],
             ["Training package for Deathwatch. It can be bought as a [Deed](deeds.md) at character creation, or later as a [Distinction](../distinctions/distinctions.md) after training with such a company in play.", "",
              "## Requirements", "", "- **Cost:** 500 xp", "", "## Effects", "", f"**Skills:** {skills}", "", f"**Talents:** {talent}", "", *background([*xs[:i], *([lead] if lead else []), *after], origin), cite(page)])
        packs.append([f"[{name}]({slug}.md)", "500 xp", skills, talent, src(page)])
    if len(packs) != 10:
        raise SystemExit(f"{len(packs)} training packages instead of 10")
    need(4, "purchased as BOTH Deeds at character creation and Distinctions later")
    extend(args.out / "deeds/deeds.md", "## About Deeds", ["## Training packages (fan-made)", "", "Each can be bought as a Deed at character creation or later as a Distinction. They stand for basic training; Alternate Ranks give more.", "",
                                                          *md(["Package", "Cost", "Skills", "Talents", "Source"], packs)])
    extend(args.out / "distinctions/distinctions.md", "## Creating New Marks of Distinction", [f"**Fan-made:** ten [training packages](../deeds/deeds.md#{heading_anchor('Training packages (fan-made)')}) can be bought as Distinctions."])

    # advanced specialities
    for s in data["specialities"]:
        xs, origin = section(s["page"], s["name"])
        lead, f = fields(" ".join(xs), "Rank")
        if not {"Rank", "Cost"} <= set(f):
            raise SystemExit(f"{s['name']}: read {sorted(f)}")
        limit = " or ".join(f"[{c}](../careers/{CAREERS[c]}.md)" if c in CAREERS else c for c in f.get("Restriction", "").split(" or ") if c)
        body = ["Advanced Speciality for Deathwatch.", "", "## Description", "", lead, "", *([f"Background text taken from {origin}, according to the book.", ""] if origin else []), "## Requirements", "",
                f"- **Rank:** {f['Rank']}", *([f"- **Restriction:** {limit}"] if limit else []), *([f"- **Renown:** {f['Renown']}"] if "Renown" in f else []), f"- **Cost:** {int(f['Cost'].replace(',', '')):,} xp", "", "## Benefits", ""]
        for k, v in f.items():
            if k in ("New Signature Wargear", "New Honour", "Special"):
                body += [f"**{k}:** {v}", ""]
        if s["name"] == "Centurion":
            armour = [f"[{c} Configuration](../armour/centurion-armor-{c.lower()}-configuration.md)" for c in ("Assault", "Devastator")]
            body += [f"**Centurion Armor:** {', '.join(armour)}", ""]
        table = [{"Advance": n + ("", " +10", " +20")[i], "Cost": str(c), "Type": "Skill", "Prerequisites": ("", n, n + " +10")[i]} for n, *cs in s["ranks"] for i, c in enumerate(cs)]
        table += [{"Advance": a, "Cost": c, "Type": k, "Prerequisites": "" if q == "-" else q} for a, c, k, q in s["rows"]]
        title = f"{s['name']} (DW)"
        body += ["## Advances", "", *advance_table({"rows": table}, talents, title), "", *(y for n in s.get("notes", []) for y in (f"_{n}_", "")), cite(*sorted({s["page"], s["table"]}))]
        save("alternate-ranks", slugify(title), title, "alternate-rank", ["advanced-speciality"], sorted({s["page"], s["table"]}), body)

    # hulls
    index = []
    for name, page in HULLS:
        xs, origin = section(page, name)
        text = " ".join(xs).split(" Author’s Note:")[0]
        lead, f = fields(text, "Hull Type")
        lost = [k for _, k in HULL_ROW if k not in f] + [k for k in ("Dimensions", "Mass", "Crew", "Accel", "Special Ability - Servitor Assisted Systems") if k not in f]
        if lost:
            raise SystemExit(f"{name}: not read: {lost}")
        kind, extra = re.match(r"([A-Z][a-z]+(?: [A-Z][a-z]+)?)(?: \((.+)\))?$", f["Hull Type"]).groups()
        shown = name.replace(" Class ", "-class ")
        cells = [f[k] for _, k in HULL_ROW]
        body = [f"**Hull type:** [{kind}](starship-hulls.md)<br>**Race:** Space Marine", "", "Use with [Astartes Starships](../variant-rules/astartes-starships.md).", "", "## Profile", "",
                *md(["Source", "Page", "Hull type", *(h for h, _ in HULL_ROW)], [[label, page, kind, *cells]]),
                *([f"{extra}.", ""] if extra else []), *(f"- **{h}:** {f[k]}" for h, k in (("Dimensions", "Dimensions"), ("Mass", "Mass"), ("Crew", "Crew"), ("Acceleration", "Accel"))), "",
                "The author calls dimensions, mass and acceleration guesses.", "", "## Special rules", "", f"**Servitor Assisted Systems:** {f['Special Ability - Servitor Assisted Systems']}", "",
                "## Description", "", lead, "", *([f"Background text taken from {origin}, according to the book.", ""] if origin else []), cite(page)]
        slug = slugify(shown)
        save("starship-hulls", slug, shown, "starship-hull", ["starship-hull", slugify(kind), "space-marine"], [page], body)
        index.append([f"[{shown}]({slug}.md)", kind, *cells, f"{label}, p. {page}"])
    need(41, "Sword Class Frigate (Rogue Trader Core Rulebook), the Cobra Class Destroyer (Into the Storm), and the Firestorm Class Frigate (Into the Storm)")
    old = [("sword-class-frigate", "Sword-class Frigate"), ("cobra-class-destroyer", "Cobra-class Destroyer"), ("firestorm-class-frigate", "Firestorm-class Frigate")]
    extend(args.out / "starship-hulls/starship-hulls.md", "### Special rules of fan-made hulls",
           ["### Space Marine", "", *md(["Hull", "Hull type", *(h for h, _ in HULL_ROW), "Source"], index),
            "Chapters also use the " + ", ".join(f"[{n}]({s}.md)" for s, n in old) + ". With an Astartes crew these too gain Servitor Assisted Systems: reduce all Crew Population and Morale losses by 2, minimum 0.", "", cite(41)])

    # starships: changes only
    for *_, page, words in CHANGED:
        need(page, words)
    for name, _, _, page in DROPPED:
        need(page, name.split("-pattern")[0])
        if re.search(r"Achievement|Endeavour Points", " ".join(x for p, x in rows if p == page)):
            raise SystemExit(f"p. {page}: has points after all")
    for page, words in ((38, "total the number of Ship Points for all components and multiply by 3"), (38, "multiply the base hull cost by 3 and purchase components individually"), (72, "by losing 1 Renown and making a Routine (+20) Charm Test"),
                        (76, "Very Hard or Extremely Hard Requisition Purchase"), (81, "may provide an addition 1 Renown at the end of a mission"), (103, "Stage 5: Hard (-20) Scrutiny + Detection")):
        need(page, words)
    rules, nav = "../starship-rules/", "../navigators/warp-navigation.md"
    part = lambda n, to: f"[{n}]({to}#{heading_anchor(n)})"                               # noqa: E731
    for n, to, *_ in [*CHANGED, *DROPPED]:
        if f"\n## {n}\n" not in (args.out / "variant-rules" / to).resolve().read_text():
            raise SystemExit(f"{to}: no heading {n!r}")
    body = [f"> **Fan-made variant rules** for Deathwatch, from {label}. The book reprints the starship and warp rules of Rogue Trader; this page lists only what it changes.", "",
            f"**Rules this builds on:** [Building a Starship]({rules}building-a-starship.md), [Starship Combat]({rules}starship-combat.md), [Starship Components]({PARTS}starship-components.md), [Warp Navigation]({nav})", "",
            f"**Hulls:** {', '.join(re.sub(r'[(]', '(../starship-hulls/', r[0], count=1) for r in index)}", "",
            "## Buying a Ship", "", "Ships cost [Requisition](../rules/requisition.md#requisition-dw). Either multiply the Ship Points of the whole ship by 3, or multiply those of the hull by 3 and buy the Components one by one:", "",
            *md(["Component", "Availability", "Requisition"], COST), "A Competent Crew (30) is included. An Incompetent Crew (20) takes 5 Ship Points off the total; a Crack Crew (40) adds 5, a Veteran Crew (50) adds 15.", "", cite(38), "",
            "## Components", "", "Power, Space, SP and all effects not named here are those of Rogue Trader.", "", *md(["Component", "Rogue Trader", "The Emperor’s Angels", "Page"], [[part(n, to), a, b, p] for n, to, a, b, p, _ in CHANGED]),
            "These lose their bonus to Achievement Points, and the book gives nothing in its place:", "", *md(["Component", "Bonus in Rogue Trader", "Page"], [[part(n, to), a, p] for n, to, a, p in DROPPED]),
            "The book does not use the errata for two lances: the Titanforge Lance Battery is open to all ships (p. 54), and the Voidsunder Lance Battery has Strength 1 (p. 92).", "",
            "## Running the Ship", "", *md(["Rule", "Rogue Trader", "The Emperor’s Angels", "Page"], [
                [f"[Restoring Morale]({rules}crew-population-and-morale.md#replenishing-morale-and-crew-population)", "lose 50 Achievement Points", "lose 1 Renown", 72],
                [f"[Extended Repairs]({rules}space-travel-and-repairs.md#extended-repairs), for every 5 Hull Integrity", "Acquisition Test at –10; after a failure wait 1d5 weeks or go elsewhere", "Very Hard or Extremely Hard Requisition purchase (GM’s choice); wait or go elsewhere once Requisition runs out", 76],
                [f"[Support Craft and Aeronautica]({rules}torpedoes-attack-craft-and-nova-cannons.md)", "+25 Achievement Points for each point of launch bay Strength", "+1 Renown at the end of a mission, at the GM’s discretion", 81]]),
            "Some reprinted passages still speak of Achievement Points or Acquisition Tests, such as Finances in Arrears (p. 43), low Crew Population (p. 73) and the Manufactorum (p. 95). The GM has to convert those.", "",
            "## Warp Travel Without a Navigator", "", "Space Marines with the right Skills can guide the ship with powerful Archeotech. The stages stay the same; only the Tests change.", "",
            *md([f"[Stage]({nav})", "Rogue Trader, with errata", "The Emperor’s Angels"], [
                ["One: duration of passage", "Navigation (Warp), difficulty set by the GM", "Challenging (+0) Navigation (Warp)"],
                ["Two: locating the Astronomican", "Ordinary (+10) Awareness", "Challenging (+0) Scrutiny + Detection, ±10 for each degree of success or failure in Stage One"],
                ["Three: charting the course", "Ordinary (+10) Navigation (Warp)", "Challenging (+0) Navigation (Warp)"],
                ["Four: steering the vessel", "Navigation (Warp), ±10 for each degree in Stage Two, and the difficulty of the passage", "Challenging (+0) Navigation (Warp), ±10 for each degree in Stage Two"],
                ["Five: leaving the warp", "Hard (–20) Navigation (Warp)", "Hard (–20) Scrutiny + Detection"]]), cite(103)]
    save("variant-rules", "astartes-starships", "Astartes Starships", "rules", ["rules", "variant-rules"], sorted({38, 41, 72, 76, 81, 103, *(c[4] for c in CHANGED), *(d[3] for d in DROPPED)}), body, note=False)

    # house rules
    one = lambda page, head: spaced(section(page, head)[0])                               # noqa: E731
    beyond = section(104, "Beyond Rank 8")[0]
    more = section(104, "Chapter 5: Legendary Astartes")[0]
    adv = section(105, "Space Marine Additional Attribute Advances")[0]
    costs = re.findall(r"\b(Cheap|Average|Expensive) (\d{4}) (\d{4})\b", " ".join(x for p, x in rows if p == 105))
    if [c[0] for c in costs] != ["Cheap", "Average", "Expensive"]:
        raise SystemExit(f"p. 105: advances not read: {costs}")
    adv = [x for x in re.split(r"(?=\b(?:Cheap|Average|Expensive) Advances are)|(?=These advances are available)", " ".join(adv)) if x.startswith(("Cheap Adv", "Average Adv", "Expensive Adv", "These adv"))]
    if len(adv) != 4:
        raise SystemExit(f"p. 105: {len(adv)} paragraphs on the kinds of advance")
    body = [f"> **Fan-made variant rules** for Deathwatch, from {label}. Each rule can be used without the others.", "", "**See also:** [Astartes Starships](astartes-starships.md)", "",
            "## Fate Points", "", "Official rules: [Fate Points](../rules/fate-points.md#deathwatch).", "", "### Spending Fate Points", "", *one(3, "New Rule: Spending Fate Points"),
            "### Heroic Endurance", "", *one(3, "New Fate Point Usage: Heroic Endurance"), "### Awarding Fate Points", "", *one(3, "Awarding Fate Points:A Consideration"), cite(3), "",
            "## Beyond Rank 8", "", "Official rules: [Advancement](../character-creation/advancement-dw.md#completing-all-the-ranks).", "", *spaced(beyond), *spaced(re.sub(r"^(Example|Note): ", r"**\1:** ", x) for x in more), cite(104), "",
            "### Characteristic Advances Beyond Expert", "", *one(105, "Additional Attributes Advances"), *md(["Advance", "Heroic", "Master"], [[a, f"{int(b):,}", f"{int(c):,}"] for a, b, c in costs]), *spaced(x.strip() for x in adv),
            "### Librarians", "", *one(105, "Librarian"), cite(105), "",
            "## Eye of Vengeance", "", f"Changes the Talent {talents.link('Eye of Vengeance', 'house rules')}.", "", *one(105, "Eye of Vengeance"),
            "## Solo Modes in Squad Mode", "", "Official rules: [Cohesion, Solo Mode and Squad Mode](../rules/cohesion-and-modes.md).", "", *one(105, "Using Solo Modes in Squad Modes"), cite(105)]
    save("variant-rules", "deathwatch-house-rules", "Deathwatch House Rules", "rules", ["rules", "variant-rules"], [3, 104, 105], body, note=False)
    extend(args.out / "variant-rules/variant-rules.md", None, [
        f"| [Astartes Starships](astartes-starships.md) | cost, rewards and warp travel in the Rogue Trader starship rules, for use in Deathwatch | Requisition and Renown instead of Profit Factor and Achievement Points | {label} (fan) |",
        f"| [Deathwatch House Rules](deathwatch-house-rules.md) | parts of the rules on Fate Points, advancement and Solo Mode | several re-rolls, play beyond Rank 8 | {label} (fan) |"], line=True)

    # links from the official pages
    for title, slug, paths in (("Deathwatch House Rules", "deathwatch-house-rules", ["rules/fate-points", "character-creation/advancement-dw", "talents/eye-of-vengeance"]),
                               ("Astartes Starships", "astartes-starships", ["starship-rules/building-a-starship", "starship-rules/crew-population-and-morale", "starship-rules/space-travel-and-repairs", "navigators/warp-navigation", *(f"starship-hulls/{s}" for s, _ in old)])):
        for p in paths:
            path = args.out / f"{p}.md"
            x, to = path.read_text(), f"[{title}](../variant-rules/{slug}.md)"
            if to in x:
                continue
            if "**Variant rules (fan-made):**" in x:
                x = re.sub(r"(?m)^(\*\*Variant rules \(fan-made\):\*\* .*)$", lambda m: f"{m[1]}, {to}", x, count=1)
            else:
                x = re.sub(r"(?m)^(# .*)$", lambda m: f"{m[1]}\n\n**Variant rules (fan-made):** {to}", x, count=1)
            write_page(path, x)
    if talents.missing:
        print("no page for:", ", ".join(sorted(talents.missing)))
    print(f"{len(packs)} training packages, {len(data['specialities'])} advanced specialities, {len(index)} hulls, 2 pages of variant rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
