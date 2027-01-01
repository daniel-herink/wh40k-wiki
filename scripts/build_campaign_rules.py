"""build_campaign_rules.py -- ground wars (Battlefleet Koronus), and the World Generator, planetside adventures and colonies of Stars of Inequity:
entities/ground-wars/, world-generator/, planetside-adventures/ and colonies/, each with an index.

SPEC, MOVE and TABLE_AT work as in build_starship_rules.py, whose helpers it uses. Tables come from data/rule_tables.json; four that its reader cannot take
are read from the text here. --check writes nothing and prints the outline, what is left out, and paragraphs that look cut.
"""
import argparse
import datetime
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import slugify, source_label  # noqa: E402
from build_rules_pages import CAP, QUOTE, md, name_of, sq, stretch, table_md  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from build_starship_rules import gathered, listed  # noqa: E402
from page_io import write_page  # noqa: E402

BK, SI = BOOKS = ["rt-battlefleetkoronus", "rt-stars-of-inequity"]
# folder -> (title of the index, {page: (title, contents, [(book, page, first heading, page, heading it stops at)])})
SPEC = {
    "ground-wars": ("Ground Wars", {
        "reasons-for-war": ("Reasons for War", "conquest, faith, xenocide, defence, proxy wars, profiteering, the Trader Militant", [(BK, 119, "Waging War", 122, "Ground Wars")]),
        "raising-an-army": ("Raising an Army", "unit types and characteristics, formations, tech levels, troop quality, equipment, transport", [(BK, 122, "Ground Wars", 129, "Dogs of War")]),
        "mercenaries": ("Mercenaries", "contracts, the Brotherhood, working as a mercenary", [(BK, 129, "Dogs of War", 130, "Large-Scale Warfare")]),
        "large-scale-warfare": ("Large-Scale Warfare", "Strategic Rounds, orders, terrain, attacks, losses, planetary bombardment, Flash-points", [(BK, 130, "Large-Scale Warfare", 138, "Warfare Endeavours")]),
        "warfare-endeavours": ("Warfare Endeavours", "goals, objectives, sizes of war, war targets, victory", [(BK, 138, "Warfare Endeavours", 141, None)]),
    }),
    "world-generator": ("World Generator", {
        "world-generator-overview": ("World Generator: Overview", "what it is for, the steps in short", [(SI, 7, "Chapter I: World Generator", 9, "System Creation")]),
        "system-creation": ("System Creation", "System Features, stars and Solar Zones, System Elements, travel within a System", [(SI, 9, "System Creation", 20, "Planet Creation")]),
        "planet-creation": ("Planet Creation", "Body, Gravity, Orbital Features, Atmosphere, Climate, Habitability, Landmasses, extreme temperatures", [(SI, 20, "Planet Creation", 25, "Environments")]),
        "territories-and-landmarks": ("Territories and Landmarks", "Base Terrain, Territory Traits, Landmarks", [(SI, 25, "Environments", 28, "RESOURCES"), (SI, 33, "LANDMARKS", 35, "NATIVE SPECIES")]),
        "resources": ("Planetary Resources", "Abundance and depletion, archeotech caches, minerals, organic compounds, xenos ruins", [(SI, 28, "RESOURCES", 33, "LANDMARKS")]),
        "native-species": ("Native Species", "Bestial Archetypes and Natures, adaptations, regional variants", [(SI, 35, "NATIVE SPECIES", 36, "Apex Predator"), (SI, 39, "ENVIRONMENTAL ADAPTATIONS", 40, "INHABITANTS")]),
        "inhabitants": ("Inhabitants", "Development; Eldar, humans, Kroot, Orks, Rak’Gol and other xenos", [(SI, 40, "INHABITANTS", 52, None)]),
    }),
    "planetside-adventures": ("Planetside Adventures", {
        "planetary-encounters": ("Planetary Encounters and Profit Motives", "planning an adventure, six tables of adventure seeds", [(SI, 53, "Chapter II: Planetside Adventures", 59, "Encounter Sites")]),
        "encounter-sites": ("Encounter Sites", "derelict vessels, death zones, lost cities, warrens, xenoform biomes, oases, caverns, jungles, Chaos-scarred regions, warzones: dangers and rewards", [(SI, 59, "Encounter Sites", 73, "Local Phenomena")]),
        "local-phenomena": ("Local Phenomena", "weather, cursed earth, gravity and celestial phenomena", [(SI, 73, "Local Phenomena", 75, "Planetside Complications")]),
        "planetside-complications": ("Planetside Complications", "ten complications, tomb traps, links to the enemies", [
            (SI, 75, "Planetside Complications", 77, "STRANDED ORK"), (SI, 78, "MARKED FOR DEATH", 78, "DEATH CULT ASSASSIN"), (SI, 79, "SCOUNDRELS!", 79, "GENESTEALER"), (SI, 81, "HUNTER AND PREY", 81, "SANGER KRIN"),
            (SI, 81, "TOMB OF THE ANCIENTS", 83, "WS BS S T Ag Int Per WP Fel")]),
        "treasure-generator": ("Treasure Generator", "type and origin of a treasure, archeotech, xenos and cursed items, craftsmanship, quirks", [(SI, 84, "Treasure Generator", 94, "Explorer’s Equipment")]),
    }),
    "colonies": ("Colonies", {
        "colonies-overview": ("Colonies: Overview", "what a colony costs and brings, the steps in short", [(SI, 99, "Chapter III: Populating the Expanse", 101, None)]),
        "founding-a-colony": ("Founding a Colony", "investment, contracts, charter, supplies, foundation", [(SI, 101, "The Colonial Endeavour", 104, None)]),
        "colony-characteristics-and-types": ("Colony Characteristics and Types", "Size, Complacency, Order, Productivity, Piety; research, mining, ecclesiastical and agricultural colonies; harvesting", [(SI, 104, "Colonial Structure", 107, None)]),
        "colony-leaders": ("Colony Leaders", "leadership, representatives, nepotism, personalities", [(SI, 107, "COLONIAL LEADERSHIP", 111, None), (SI, 112, "PLAYING REPRESENTATIVES", 112, "Cardinal Karolin Szarkos")]),
        "colony-upgrades": ("Colony Upgrades", "infrastructure and support upgrades", [(SI, 113, "Colony Upgrades", 118, None)]),
        "colony-events": ("Colony Events", "fortune, calamity, failure cascade", [(SI, 118, "Calamity and Fortune", 121, None)]),
        "outsourcing-objectives": ("Outsourcing Objectives", "hirelings, orders, success and failure", [(SI, 121, "Outsourcing Objectives", 124, None)]),
    }),
}
MOVE = [(BK, 120, "Due to the nature of the Imperial Creed", "War of Faith"), (BK, 120, "The Warrant of Trade is a potent", "the Trader Militant"), (BK, 125, "for combat. These unit", "Unit Characteristics"),
        (BK, 126, "formation sizes in the Calixis", "Units and Formations"), (BK, 126, "Battalion (Squadron)", "Units and Formations"), (BK, 127, "of their elements are combat", "Units and Formations"),
        (BK, 128, "he pays for and runs", "Sacrificing Quality for Cost"), (BK, 130, "sometimes violent, personalities", "the Mercenary Contract"), (BK, 133, "unit is treated as Surprised", "Feint"),
        (BK, 133, "When units move through", "Terrain and Cover"), (BK, 134, "themselves and their machines", "Forced March"), (BK, 136, "Social Challenge. A Medium", "Flash-points"), (BK, 138, "mess, they can pass", "Mopping Up"),
        (SI, 103, "of Profit Factor, to reflect", "Drafting the Charter"), (SI, 106, "Additionally, Research Mission", "Research Mission"),
        (SI, 12, "sentient xenos. During", "STARFARERS"), (SI, 24, "At the GM’s discretion, a Planet that", "HABITABILITY")]
TABLE_AT = {f"{BK} 4-2": ("raising-an-army", "Unit Characteristics"), f"{BK} 4-3": ("raising-an-army", "Unit Characteristics"), f"{BK} 4-4": ("raising-an-army", "Unit Types"), f"{BK} 4-7": ("warfare-endeavours", "War Endeavour Sizes"),
            f"{SI} 3-1": ("founding-a-colony", "The Initial Investment"), f"{SI} 3-7": ("colony-upgrades", "Infrastructure Upgrades"),
            **{f"{SI} {n}": (page, to) for page, at in {
                "system-creation": {"1-1": "System Features", "1-2": "Star Creation", "1-3": "System Elements", "1-4": "Derelict Station", "1-5": "Starship Graveyard"},
                "planet-creation": {"1-6": "Body", "1-7": "Gravity", "1-8": "Orbital Features", "1-9": "Atmosphere", "1-10": "Atmosphere", "1-11": "Climate", "1-12": "Habitability"},
                "territories-and-landmarks": {"1-13": "Territories", "1-14": "Base Terrain", "1-15": "Territory Traits", "1-23": "Landmarks"},
                "resources": {"1-16": "Resources", "1-17": "Resources", "1-18": "Resources", "1-19": "Resources", "1-20": "Minerals", "1-21": "Organic Compounds", "1-22": "Xenos Ruins"},
                "native-species": {"1-24": "Bestial Archetypes", "1-25": "Bestial Archetypes"}, "inhabitants": {"1-26": "Inhabitants", "1-27": "Development"},
                "planetary-encounters": {"2-1": "Selecting a Profit Motive", "2-2": "Lost Treasures", "2-3": "Undiscovered Worlds", "2-4": "Imperial Interests", "2-5": "Mapping the Void", "2-6": "Holy Pilgrimage", "2-7": "Ancient Glories"},
                "encounter-sites": {"2-8": "Encounter Sites", "2-9": "Derelict Vessels", "2-10": "Death Zones", "2-11": "Lost Cities", "2-12": "Warrens and Hollows", "2-13": "Xenoform Biome", "2-14": "Hidden Oases", "2-15": "Caverns", "2-16": "Jungles",
                                    "2-17": "Chaos-Scarred Regions", "2-18": "Ancient Warzone Regions"},
                "local-phenomena": {f"2-{n}": "Local Phenomena" for n in (19, 20, 21, 22)}, "planetside-complications": {"2-23": "Planetside Complications"},
                "treasure-generator": {"2-24": "Treasure Type", "2-25": "Melee Weapons", "2-26": "Ranged Weapons", "2-27": "Armour", "2-28": "Gear and Tools", "2-29": "Ship Components", "2-30": "Origins", "2-31": "Archeotech", "2-32": "From Alien Hands",
                                       "2-33": "Twisted Omens", "2-34": "Origins", "2-35": "Origins"}}.items() for n, to in at.items()}}
# headings of Stars of Inequity that belong to a table: (page, heading)
FRAGMENT = {(15, "Inner Cauldron"), (16, "1d00 Roll Station Type"), (20, "Rocky Planets 1d10 Roll Body"), (21, "Gas Giants"), (35, "Apex Predators")}
RUN_ON = re.compile(r" (ASSESSING AND SURVEYING|IN-SYSTEM TRAVEL|NIGHTMARE GLOBE|TEMPORAL SINK|LIGHTNING SPIRE|STASIS TRAP)$")       # a heading at the end of the paragraph before
# page -> headings that have the ones after them below them
PARENTS = {"inhabitants": ["Development", "Species", "Eldar", "Humans", "Kroot", "Orks", "Rak’Gol", "Xenos (Other)"], "resources": ["Archeotech Cache", "Minerals", "Organic Compounds", "Xenos Ruins"],
           "territories-and-landmarks": ["Territories", "Base Terrain", "Territory Traits", "Landmarks"], "planetside-complications": ["Perils and Pitfalls"]}
RUN_IN = {"encounter-sites", "treasure-generator"}           # pages with labels in the running text
WORD = r"[A-Z][\w’'-]*"
RUN_LABEL = re.compile(rf"(?:^|(?<=[.!?”):]) )(?=(?!While ){WORD}(?: (?:of|the|and|in|or|to|from|for|a|on|with|{WORD})){{0,5}}: ?[A-Z])")
SEE = {("native-species", "Bestial Archetypes"): ("Profiles and Bestial Natures", ["creatures/apex-predator", "creatures/behemoth", "creatures/ptera-beast", "creatures/shadowed-stalker", "creatures/venomous-terror"]),
       ("planetside-complications", "The Green Menace"): ("Profiles", ["creatures/stranded-ork", "creatures/gretchin-headhunter", "creatures/huntin-squig"]),
       ("planetside-complications", "Marked for Death"): ("Profiles", ["creatures/death-cult-assassin", "creatures/hired-gunslinger"]), ("planetside-complications", "Devouring Infection"): ("Profiles", ["creatures/genestealer", "creatures/broodlord"]),
       ("planetside-complications", "Hunter and Prey"): ("Profile", ["npcs/sanger-krin"]), ("planetside-complications", "Rak’Gol Scouts"): ("Profile", ["creatures/rakgol-scout"])}
ABUNDANCE = "The book sometimes calls Table 1–18 “Table 1–19: Resource Abundance” or “Mineral Abundance”; its Table 1–19 is Resource Depletion."
HANDWRITTEN = "ations t Regul"                               # an equipment list in handwriting, letters out of order in the text layer
REGULATIONS = [("", ["Let it be known that an Imperial infantryman must carry all of these items on his person at all times. Although they are in his possession, they remain the property of the most holy God-Emperor. The soldier must protect his kit with his life. "
                     "Damage to or loss of any items, especially His Radiance's holy weapons and armour, will result in strict disciplinary actions up to and including execution.", "Departmento Munitorium Memorandum VMMMDCCCLXXXVIII"]),
               ("Uniform and Armour", ["Regimental Combat Uniform", "4x Undershirts", "5x Pairs Socks", "5x Pairs Undergarments", "Greatcoat", "Inclement Weather Coveralls", "Combat Boots and Laces", "Blessed Flak Armour", "Load-Bearing Gear", "Leg Gaiters",
                                       "Internal Frame Rucksack", "Blessed Helmet with Micro-bead"]),
               ("Arms, Ammunition, and Weapon Maintenance Items", ["Blessed Standard Issue Lasgun", "4x Spare Clips", "Bayonet/Combat Knife with Sheath", "Auto-pistol or Las-Pistol (officers only) w/4x spare clips and holster", "4x Frag Grenades",
                                                                   "Weapon Maintenance Kit"]),
               ("Field Tools", ["Entrenching Tool", "Hand axe", "Multi-purpose Tool Kit", "Standard Issue Lamp-pack"]),
               ("Personal Effects", ["4x Sandbags", "Mess Kit", "Medi-pack", "Canteen", "Canvas Sack", "Bed Roll", "Field Glasses", "Gas Mask", "Spare Boot Laces", "Rations", "Dog Tags", "Tent with all accessories (per two men)", "Whistle",
                                     "Imperial Infantryman's Uplifting Primer", "Adhesive Tape", "Fire Starter", "Grooming Kit"])]      # read from the page image
SIMPLE = " large-SCale CoMBat SiMPliFied"                    # heading at the end of the paragraph before
LABELS = ["Light Infantry", "Medium Infantry", "Heavy Infantry", "Light Cavalry", "Medium Cavalry", "Heavy Cavalry", "Light Mechanised", "Medium Mechanised", "Heavy Mechanised", "Light Armour", "Medium Armour", "Heavy Armour", "Light AA", "Medium AA",
          "Heavy AA", "Light Artillery", "Medium Artillery", "Heavy Artillery", "Light Air Forces", "Medium Air Forces", "Heavy Air Forces", "Power", "Unit Strength", "Morale", "Movement", "Company (Flight)", "Battalion (Squadron)", "Brigade (Wing)",
          "Division (Air Division)", "Army or Crusade", "Feral", "Feudal", "Industrial", "Technological", "Modern", "Conscript", "Tithed", "Professional", "Veteran", "Elite", "Satrap", "Judge", "Cardinal", "Colonist Representative", "Military Commander", "Dynasty Member"]
ALT = "|".join(re.escape(x) for x in LABELS)
LABEL = re.compile(rf"(?:^|(?<=[.!]) |(?<=Criminal) |(?<=Creed) |(?<=Themes: Military) )(?=(?:{ALT}): [A-Z])")
AFTER = re.compile(r" (?=The following are some example Flash-points|Due to the wide variety of possibilities|Note: The canny player|While these large units may have)")
CLUED = [(r"^Forests 1d100 Roll Territory Trait .*Plains 1d100 Roll Territory Trait 01–10 Broken Ground$", ""), (r"^1d10 Roll Bestial Nature 1–2 Adapted .*Potent Toxins$", ""),
         (r"^Rocky Planets 1d10 Roll Gravity Orbital Features$", ""), (r"^Rocky Planets 1d100 Roll Orbital Feature 45 or lower .*orbit\.$", ""),      # copies of tables that stand on the page
         (r"\bTest(or|and|to)\b", r"Test \1"), (r"\ba(Challenging|Hard)\b", r"a \1"), (r"\bCommandor\b", "Command or"), (r"Rogue TRadeR(?: CoRe)?", "Rogue Trader"), (r"InTo The sToRm", "Into the Storm"), (r"baTTlefleeT koRonus", "Battlefleet Koronus"), (r"deaThwaTCh", "Deathwatch")]
EVENTS = {
    119: ("3-8", "Fortuitous Events", "Fortuitous Event", ["While preparing", "A very rich", "A famous and", "Battlefleet Koronus takes", "A cruiser-size", "One of the beasts", "A Mechanicus Explorator", "A clerical error", "Ancient, pre-Imperial", "As work proceeds"]),
    120: ("3-9", "Calamitous Events", "Calamitous Event", ["The planet’s star", "Sabotage in one", "Some natural resource", "A deadly, fast", "Agents of Chaos", "A rogue asteroid", "A freak Warp storm", "A massive, uncontrolled", "The Colony is invaded", "As work proceeds"]),
}
SIZES = "The table gives other totals than the text, which asks for 1,200, 1,800 and 2,400 Achievement Points; both are as printed."


def clean(x):
    for a, b in CLUED:
        x = re.sub(a, b, x)
    return x


def events(rows, page):
    num, title, head, starts = EVENTS[page]
    out, rolls = [], []
    for x in [x for p, x in rows if p == page][2:]:
        if re.fullmatch(r"\d+(?: or higher)?", x):
            rolls.append(x)
        elif len(out) < len(starts) and x.startswith(starts[len(out)]):
            out.append(x)
        else:
            out[-1] = re.sub(r"(?<=non-) ", "", out[-1] + " " + x)
    if len(out) != 10 or rolls != [str(n) for n in range(1, 10)] + ["10 or higher"]:
        raise SystemExit(f"{SI} p. {page}: {len(out)} events, rolls {rolls}")
    return [f"**Table {num.replace('-', '–')}: {title}**", "", *md(["1d10 Roll", head], [[a, clean(b)] for a, b in zip(rolls, out)])]


def quality(rows):
    """Tables 4-5 and 4-6"""
    on = lambda q, s: next(x for p, x in rows if p == q and x.startswith(s))               # noqa: E731
    a = re.findall(r"([A-Z][a-z]+) ([+-]\d+) (\d+) (\d+)", on(127, "Troop Quality Acquisition").split("Base Morale ")[1])
    b = re.findall(r"(Poor|Common|Good) ‘?([+-]?\d\S*)", on(128, "Quality Morale Modifier"))
    if len(a) != 5 or len(b) != 3:
        raise SystemExit(f"tables 4-5 and 4-6: {a} {b}")
    return {("raising-an-army", "Men of Quality"): (127, ["**Table 4–5: NPC Troop Quality**", "", *md(["Troop Quality", "Acquisition Modifier", "Skills and Characteristics", "Base Morale"], a)]),
            ("raising-an-army", "Sacrificing Quality for Cost"): (128, ["**Table 4–6: Gear Quality Morale Modifiers**", "", *md(["Quality", "Morale Modifier"], b)])}


def regulations(rows):
    """The equipment list; its letters are compared with those of the scrambled text layer"""
    layer = next(x for p, x in rows if p == 129 and x.startswith("t carry all"))
    count = lambda s: Counter(re.findall(r"[a-z0-9]", s.lower()))                         # noqa: E731
    a, b = count(" ".join(y for g, xs in REGULATIONS for y in [g, *xs])), count(layer)
    if sum(((a - b) + (b - a)).values()) > 4:
        raise SystemExit(f"equipment list: only on the page {a - b}, only in the text layer {b - a}")
    (_, intro), *groups = REGULATIONS
    return ["### 484th Regulation Equipment", "", *(y for x in intro for y in (x, "")), *(y for g, xs in groups for y in (f"**{g}:** {', '.join(xs)}", ""))]


def starting(rows):
    """The starting Characteristics of the four types, which the book gives in running text"""
    heads, out, now = {"researchmission": "Research Mission", "miningandindustry": "Mining and Industry", "ecclesiastical": "Ecclesiastical", "agricultural": "Agricultural"}, [], None
    for p, x in rows:
        if 105 <= p <= 106:
            if x.startswith("#"):
                now = heads.get(sq(x), now)
            elif m := re.search(r"Size (\d); Complacency (\d); Productivity (\d); Order (\d); Piety (\d)", x):
                cost = re.search(r"(1d5\+\d) Profit Factor", x)
                out.append([f"[{now}](#{now.lower().replace(' ', '-')})", cost[1], *m.groups()])
    if len(out) != 4 or len({r[0] for r in out}) != 4:
        raise SystemExit(f"starting Characteristics: {out}")
    return ["**Starting Characteristics** (collected from the text below)", "", *md(["Colony Type", "Profit Factor to found", "Size", "Complacency", "Productivity", "Order", "Piety"], out)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    tables = json.loads((args.manifest.parent / "rule_tables.json").read_text())
    raw, text, done = {b: paragraphs(args.raw_dir, meta[b]) for b in BOOKS}, {}, set()
    for b in BOOKS:
        text[b], skip = [], False
        for p, x in raw[b]:
            if x.startswith("#"):
                skip = b == BK and HANDWRITTEN in x
            elif skip and x.startswith("Over the long aeons"):      # the chapter goes on after the list
                skip = False
            if skip or b == SI and p in EVENTS or b == BK and x.startswith(("Quality Morale Modifier Poor", "Troop Quality Acquisition Modifier")):
                continue
            if b == SI and (p, x.lstrip("# ")) in FRAGMENT or b == SI and p == 41 and x == "#### Eldar" or b == SI and p == 83 and x.startswith("Movement: "):
                continue
            if b == SI and p == 15 and x.startswith("1d100 Roll System Element"):
                continue
            if b == SI and (m := RUN_ON.search(x)):
                text[b] += [(p, clean(x[:m.start()])), (p, f"#### {m[1]}")]
                continue
            tail = b == BK and x.endswith(SIMPLE)
            text[b] += [(p, clean(x[:-len(SIMPLE)] if tail else x))] + ([(p, "#### Large-Scale Combat Simplified")] if tail else [])
    today, pages, used, left, odd = datetime.date.today().isoformat(), {}, set(), [], []
    label = lambda b: source_label({"slug": b, "line": "rt"}, meta)                      # noqa: E731
    extra = quality(raw[BK])
    extra["raising-an-army", "Standard Issue Gear"] = (129, regulations(raw[BK]))
    extra["warfare-endeavours", "War Endeavour Sizes"] = (140, [SIZES, ""])
    extra["resources", "Resources"] = (28, [ABUNDANCE, ""])
    name = lambda s: re.search(r"(?m)^# (.+)$", (args.out / f"{s}.md").read_text())[1]     # noqa: E731
    for at, (word, to) in SEE.items():
        extra[at] = (None, [f"**{word}:** " + ", ".join(f"[{name(s)}](../{s}.md)" for s in to), ""])
    extra["colony-characteristics-and-types", "Colony Types"] = (105, starting(raw[SI]))
    words = {}
    for k, t in tables.items():
        words.setdefault((k.split()[0], t["page"]), set()).update(re.findall(r"\w+", " ".join([t["title"], "table", *(c for _, h, rs in t["parts"] for r in [h, *rs] for c in r), *t["notes"]]).lower()))

    def front(title, slug, kind, src, tag):
        return ["---", f"title: {json.dumps(title)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", "lines: [rt]", f"tags: [{tag}, line-rt]", "sources:", *src, "---", "", f"# {title}", ""]

    for folder, (_, spec) in SPEC.items():
        for slug, (title, _, stretches) in spec.items():
            body, seen, book, under = [], set(), stretches[0][0], False
            for b, a, first, z, stop in stretches:
                for p, level, h, xs in gathered(stretch(text[b], b, a, first, z, stop), b, done, MOVE):
                    keep, tabs = [], [f"{b} {m[1]}-{m[2]}"] if (m := CAP.match(h)) else []
                    for q, x in xs:
                        if (m := CAP.match(x)) and len(x) < 90:
                            tabs.append(f"{b} {m[1]}-{m[2]}")
                            continue
                        w = re.findall(r"\w+", x.lower())
                        if w and (b, q) in words and sum(y in words[b, q] for y in w) >= 0.97 * len(w) or QUOTE.fullmatch(x) or re.match(r"[–—] ?[A-Z]", x) and len(x) < 140 or len(x) < 4 or x == "1d00 Roll Result":
                            left.append((b[3:9], q, x))
                            continue
                        keep.append(x)
                        seen.add(q)
                    keep = [y for x in mended(keep) for s in LABEL.split(x) if s for t in AFTER.split(s) for y in listed(re.sub(rf"^({ALT}):(?= [A-Z])", r"**\1:**", t))]
                    if slug in RUN_IN:
                        keep = [re.sub(r"^([^:]{3,60}): ?", r"**\1:** ", y) if RUN_LABEL.match(y) else y for x in keep for y in RUN_LABEL.split(x) if y]
                    odd += [(slug, p, h, x) for x in keep if x[0].islower() or not re.search(r"[.!?:”)]$", x)]
                    tabs = [k for k in tabs if k in tables and k not in used and k not in TABLE_AT] + [k for k, (s, to) in TABLE_AT.items() if s == slug and sq(to) == sq(h) and k not in used]
                    hs = [sq(x) for x in PARENTS.get(slug, [])]
                    under = level >= 4 and (under or sq(h) in hs)
                    body += [f"{'##' if level < 4 else '####' if under and sq(h) not in hs else '###'} {name_of(h).replace('Dig in', 'Dig In').replace('Rak’gol', 'Rak’Gol').replace('Step Iii', 'Step III').replace('Step Ii', 'Step II').rstrip(':')}", "", *(y for x in keep for y in (x, ""))] if keep or tabs or level < 4 else []
                    for k in tabs:
                        used.add(k)
                        seen.add(tables[k]["page"])
                        body += table_md(k.split()[1], tables[k])
                    for (s, to), (q, lines) in list(extra.items()):
                        if s == slug and sq(to) == sq(h):
                            body += lines + [""]
                            seen |= {q} if q else set()
                            del extra[s, to]
            if slug == "colony-events":
                body += ["## Events", "", *events(raw[SI], 119), "", *events(raw[SI], 120), ""]
                seen |= {119, 120}
            if slug == "colony-leaders":
                people = ["prefectus-primus-marlya-sindegrosse", "high-councillor-olayo-jurchen", "brigadier-barnabus-scheltrum", "cardinal-karolin-szarkos"]
                body += ["## Sample Representatives", "", *(f"- [{re.search(r'(?m)^# (.+)$', (args.out / 'npcs' / f'{s}.md').read_text())[1]}](../npcs/{s}.md)" for s in people), ""]
            body.append(f"_Source: {label(book)}, p. {min(seen)}–{max(seen)}_")
            pages[folder, slug] = "\n".join([*front(title, slug, "rules", [f'  - "rt/{book} p{p}"' for p in sorted(seen)], f"rules, {folder}"), *body])
    for folder, (title, spec) in SPEC.items():
        book = next(iter(spec.values()))[2][0][0]
        pages[folder, folder] = "\n".join([*front(title, folder, "index", [f'  - "rt/{book}"'], f"rules, {folder}, index"), *md(["Page", "Contents"], [[f"[{t}]({s}.md)", c] for s, (t, c, _) in spec.items()])])
    # mentions of a table of Stars of Inequity link to the section it stands in; the title decides, since the book gets some numbers wrong
    where, titles = {}, {}
    for (f, s), t in pages.items():
        head = ""
        for line in t.split("\n"):
            if m := re.match(r"#+ (.+)", line):
                head = m[1]
            elif f != "ground-wars" and (m := re.match(r"\*\*Table (\d–\d+): (.+)\*\*$", line)):
                where[m[1]] = titles[sq(m[2])] = (f, s, slugify(head))
    for f, s in [k for k in pages if k[0] != "ground-wars"]:
        def link(m):
            to = next((titles[k] for k in (sq(m[2] or "")[:n] for n in range(len(sq(m[2] or "")), 3, -1)) if k in titles), None) or where.get(m[1])
            if not to:
                return m[0]
            path = "" if to[:2] == (f, s) else f"{to[1]}.md" if to[0] == f else f"../{to[0]}/{to[1]}.md"
            return f"[Table {m[1]}]({path}#{to[2]})" + (m[0][len(f"Table {m[1]}"):])
        pages[f, s] = "\n".join(x if x.startswith(("#", "**Table", "The book sometimes")) else re.sub(r"\bTable ([123]–\d+)(: [A-Z](?:(?!Table )[\w’ -])*)?", link, x) for x in pages[f, s].split("\n"))
        for phrase, to in (("Resources on page 27", "world-generator/resources"), ("Native Species on page 34", "world-generator/native-species"), ("Treasure Generator", "planetside-adventures/treasure-generator"), ("World Generator", "world-generator/world-generator")):
            if to != f"{f}/{s}" and not (to.endswith("world-generator") and f == "world-generator"):
                path = f"{to.split('/')[1]}.md" if to.startswith(f + "/") else f"../{to}.md"
                pages[f, s] = re.sub(rf"(?m)^(?![#|]|title)(.*?)(?<![\[\w]){phrase}", lambda m: f"{m[1]}[{phrase}]({path})", pages[f, s], count=1)
    lost, mine = {s for _, _, s, _ in MOVE} - done, {k for k in tables if k.startswith(SI) or re.match(rf"{BK} 4-[2-7]$", k)}
    if lost or extra or mine - used:
        raise SystemExit(f"not placed: {lost} {list(extra)} {mine - used}")
    if args.check:
        for (_, s), t in pages.items():
            print(f"\n## {s} {len(t)} | " + " | ".join(re.findall(r"(?m)^#{2,4} (.+)$", t)))
        print("\nLOOKS CUT", *(f"{s[:14]} p{q} [{h[:26]}] {x[:80]} … {x[-70:]}" for s, q, h, x in odd), sep="\n")
        print("\nLEFT OUT", *(f"{b} p{q} {x[:130]}" for b, q, x in left), sep="\n")
    else:
        for (f, s), t in pages.items():
            write_page(args.out / f / f"{s}.md", re.sub(r"\n{3,}", "\n\n", t).rstrip() + "\n")
    print(f"{len(pages) - len(SPEC)} pages on ground wars, worlds, planetside adventures and colonies, and {len(SPEC)} indexes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
