"""build_starship_rules.py -- the starship rules of Rogue Trader in entities/starship-rules/, and an index.

SPEC gives, for each page, the stretches of the books that go on it (as in build_rules_pages.py, whose helpers it uses). Tables come from
data/rule_tables.json and stand where their caption stands. --check writes nothing and prints the outline, what is left out, and paragraphs that look cut.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import source_label  # noqa: E402
from build_rules_pages import CAP, QUOTE, md, name_of, sq, stretch, table_md  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import write_page  # noqa: E402

CR, IS, BK, LE, GK = BOOKS = ["rt-corerulebook", "rt-intothestorm", "rt-battlefleetkoronus", "rt-lure-of-the-expanse", "rt-thegamemasterskit-sourcebook"]
# page -> (title, contents, [(book, page, first heading, page, heading it stops at)])
SPEC = {
    "building-a-starship": ("Building a Starship", "characteristics, hull types, Components, construction, craftsmanship, facilities",
                            [(CR, 190, "Anatomy of a Starship", 194, "Hulls"), (BK, 18, "Component Craftsmanship and Facilities", 21, "New Starship Hulls")]),
    "complications-and-backgrounds": ("Complications and Backgrounds", "machine spirit oddities, past histories, background packages", [(CR, 198, "Complications", 200, None), (IS, 154, "Ship Background", 157, None)]),
    "starship-combat": ("Starship Combat", "rounds, manoeuvres, boarding, Extended Actions, shooting", [(CR, 213, "Starship Combat", 221, "Damage and Defences")]),
    "starship-damage": ("Starship Damage", "void shields, armour, Critical Hits, crippled ships, fire, depressurisation", [(CR, 221, "Damage and Defences", 225, "Crew Population and Morale")]),
    "torpedoes-attack-craft-and-nova-cannons": ("Torpedoes, Attack Craft and Nova Cannons", "torpedo types, launch bays, fighters, bombers, assault boats, nova cannons", [(BK, 7, "Torpedoes", 18, "Component Craftsmanship and Facilities")]),
    "crew-population-and-morale": ("Crew Population and Morale", "losses, mutiny, recruiting, life aboard, teleportariums", [(CR, 225, "Crew Population and Morale", 227, "Space Travel Outside of Combat"), (IS, 149, "Serving Aboard a", 152, "New Starship")]),
    "space-travel-and-repairs": ("Space Travel and Repairs", "stellar phenomena, long voyages, Extended Repairs", [(CR, 227, "Space Travel Outside of Combat", 230, None)]),
    "squadrons-and-npc-starships": ("Squadrons and NPC Starships", "squadrons, orders, simpler damage, setting up battles", [(BK, 113, "Squadrons", 119, "Waging War"), (BK, 75, "Xenos Starship Components", 75, "The Orks")]),
    "ork-starships": ("Ork Starships", "Components, weapons, random upgrades, special rules, klans", [(BK, 75, "The Orks", 80, None)]),
    "eldar-starships": ("Eldar Starships", "wraithbone ships, holofields, webway, weapons, special rules", [(BK, 85, "The Eldar", 88, None), (LE, 141, "Eldar Components", 142, None)]),
    "stryxis-starships": ("Stryxis Starships", "Components, weapons, special rules", [(BK, 96, "The Stryxis", 97, "Stryxis Xebec")]),
    "rakgol-starships": ("Rak’Gol Starships", "Components, weapons, special rules", [(BK, 98, "The Rak’Gol", 99, "Rak’Gol Butcher")]),
    "chaos-starships": ("Chaos Starships", "reavers in the Expanse, Karrad Vall, the Saynay Clan", [(BK, 103, "Chaos Reavers", 105, None)]),
    "yuvath-starships": ("Yu’vath Starships", "gravity sails, energy-arc, rupture cannon", [(GK, 27, "Yu’vath Warp Technology", 28, None)]),
}

# Text the two-column layout puts under the wrong heading: (book, page, how it starts) -> heading it belongs to
MOVE = [(CR, 215, "Skill Tests to perform. However", "Manoeuvre Actions"), (CR, 216, "opposed Challenging (+0) Detection+Scrutiny", "Disengage"), (CR, 221, "twice the range), the shot", "WEAPONS AND SHOOTING"),
        (CR, 221, "1 automatic point of damage", "WEAPONS AND SHOOTING"), (CR, 222, "remain Crippled", "Crippled Ships"), (CR, 226, "If the mutineers win any", "CREW POPULATION AND MORALE"), (CR, 229, "For every full five points", "EXTENDED REPAIRS"),
        (BK, 8, "Before the weapons can be fired", "Launching Torpedoes"), (BK, 8, "Torpedoes are different than", "Launching Torpedoes"),
        (BK, 9, "Any torpedoes which are not shot down", "Launching Torpedoes"), (BK, 12, "simultaneously is equal to", "Launch Bay Preparation"), (BK, 12, "The craft contained within", "Launch Bay Preparation"),
        (BK, 12, "• Aeronautica (small craft", "Launch Bay Preparation"), (BK, 14, "opponent did, none of", "Attacking with Fighters"), (BK, 17, "an inaccurate shot may", "Firing the Nova Cannon"),
        (BK, 17, "An accurate Nova Cannon", "Firing the Nova Cannon"), (BK, 19, "shipyard, docks operated", "Installing Components"), (IS, 151, "or perform their duties", "Families and Dynasties"), (BK, 87, "close to a desired target", "Corsair Ships")]
# boxes whose heading is not marked as one: (book, page, start of the text) -> heading
BOX = {(CR, 192, "There are, of course, more hull types"): "What About Battleships?", (CR, 220, "There are many other types of weapons"): "What About Torpedoes?", (BK, 12, "Not every starship has dedicated"): "Ships Without Launch Bays"}
# a heading at the end of the paragraph before
TAIL = {(BK, 12, " ships wiThouT lAuNch bAys"): "", (BK, 17, " Torpedoes"): "Torpedoes", (BK, 17, " NovA cANNoNs"): "Nova Cannons", (BK, 17, " smAll crAfT"): "Small Craft",
        (LE, 141, " Aconite Solar Sails"): "Aconite Solar Sails", (LE, 141, " Eldar Starcannon Cluster Battery"): "Eldar Starcannon Cluster Battery"}
# rules run on in one paragraph: each gets a line of its own
RULES = re.compile(r"(?:^|(?<=[.:)]) )(?=(?:Loadz uv Boyz|Da Big Red Button|Not Proppa|Unreliable Gunz|Torpedo Ammunition|Orky Tek|Da Klanz|Master Starfarers|Path of the Warrior|Limited Crew|Dedicated Crew|Sailing On The Solar Winds|Supreme Manoeuvrability"
                   r"|Holographic Cloaking|Eldar Defensive Doctrine|Superior Accuracy|Pulsed Fire|Self-Guided Targeting|Defensive Holofield|Forth Eye Currents|Sights Unseen|Ghost-light|Unwieldy|Unshielded|Rad fumes|Warhead Swarm|Beam Cluster|Spinal Weapon|Warp Munitions)(?: \([^)]*\))?: )")
PROFILE = re.compile(r"Type Strength Damage Crit Rating Range (\w+) (\S+) (\S+) (\S+) (\S+)")
ELDAR = "Eldar Components Appropriate Hull Type Power Space Aconite Solar Sails Frigate 50 generated 0 Starcannon Cluster Battery All ships 5 3 Holo Field All Ships 8 4"
NOISE = re.compile(r"(?i)(?:(?:diagram 8–\d|fore|aft|port|starboard) ?)+|What about (?:battleships|torpedoes)\?|Entrusted aboard Naval.*|To my daughter, the Lady Igraine.*|I have since learned this is a long-standing.*|Your somewhat bemused mother.*")      # diagram labels; a letter
TABLE_AT = {f"{CR} 8-9": "NPC Actions", f"{CR} 8-10": "Manoeuvre Actions", f"{CR} 8-11": "Extended Actions", f"{CR} 8-12": "Critical Hits", f"{CR} 8-13": "CREW POPULATION AND MORALE", f"{CR} 8-14": "CREW POPULATION AND MORALE", f"{BK} 1-1": "Torpedo Types", f"{BK} 1-2": "Guidance Systems and Modifications", f"{BK} 1-6": "Installing Components", f"{BK} 1-7": "Facilities of the Expanse", f"{BK} 3-1": "Upgrades", f"{BK} 3-2": "Upgrades"}
NAMES = {"THULIAN EXPLORA TORVE SSEL": "Thulian Explorator Vessel", "RE AVEROF THE UNBEHOLDEN REACHES": "Reaver of the Unbeholden Reaches", "Starship": "Serving Aboard a Starship", "Packages": "Ship Background Packages", "YU ’VATH GRAVITY SAILS": "Yu’vath Gravity Sails", "VOID-SKEIN RUPTURECANNON": "Void-Skein Rupture Cannon"}
TRAITS = re.compile(r" (?=(?:Manoeuvrability|Detection|Void Shields|Armour|Hull Integrity|Power Generation|Space|Turret Rating|Weapon Capacity|SP): )")


def arranged(rows, book, done):
    """The paragraphs of a book with MOVE, BOX and TAIL applied"""
    rows, bold = [(p, x) for p, x in rows if x.startswith("#") or not NOISE.fullmatch(x)], None
    out = []
    for p, x in rows:
        x = re.sub(r"\bRogue TRadeR\b", "Rogue Trader", x).replace("BaTTlefleeT KoRonuS", "Battlefleet Koronus")
        x = re.sub(r"\bInTo The SToRm\b", "Into the Storm", x, flags=re.I) if "SToRm" in x else x
        x = x.replace("grant the torpedo a Table 1–2: Torpedo Availability Torpedo Rating", "grant the torpedo a Torpedo Rating")
        if (book, p) == (LE, 141):
            if x == "Holo Field" or x.startswith("Table 3-3"):
                continue
            x = re.sub(r"^(?=A Holo Field is)", "**Holo Field:** ", x)
            if x == ELDAR:
                x = "| Eldar Components | Appropriate Hull Type | Power | Space |\n|---|---|---|---|\n| Aconite Solar Sails | Frigate | 50 generated | 0 |\n| Starcannon Cluster Battery | All ships | 5 | 3 |\n| Holo Field | All Ships | 8 | 4 |"
                done.add(ELDAR)
        if m := PROFILE.fullmatch(x):
            x = "| Type | Strength | Damage | Crit Rating | Range |\n|---|---|---|---|---|\n| " + " | ".join(m.groups()) + " |"
        if (book, p) == (BK, 97) and x.startswith("when used has a 40 percent"):      # stands below the next heading
            out.insert(len(out) - 1, (p, x))
            done.add("when used")
            continue
        if bold and not x.startswith("#"):
            x, bold = f"**{bold}:** {x}", None
        for (b, q, t), name in TAIL.items():
            if (b, q) == (book, p) and x.endswith(t) and not x.startswith("#"):
                x, bold = x[:-len(t)], name
                done.add(t)
        for (b, q, t), name in BOX.items():
            if (b, q) == (book, p) and x.startswith(t):
                done.add(t)
                back = next(y for _, y in reversed(out) if y.startswith("#"))
                out += [(p, f"#### {name}"), (p, x), (p, back + "\0")]      # the text goes on under the heading before
                break
        else:
            out.append((p, x))
    return out


def listed(x):
    """Bullets run on in one paragraph -> a list"""
    if x.startswith("Speed: Speed measures"):
        return [re.sub(r"^([^:]+):", r"**\1:**", y) for y in TRAITS.split(x)]
    if RULES.search(x):
        return [y for r in RULES.split(x) if r for y in (listed(re.sub(r"^([^:]+:)", r"**\1**", r)) if RULES.match(r) else [r])]
    a, *bs = re.split(r"\s*•\s*", x)
    if bs and " The specifics of using Support Craft" in bs[-1]:      # the paragraph after the list
        bs[-1], rest = bs[-1].split(" The specifics", 1)
        return ([a] if a else []) + ["\n".join("- " + y for y in bs), "The specifics" + rest]
    return ([a] if a else []) + (["\n".join("- " + y for y in bs)] if bs else [])


def gathered(parts, book, done, moves=MOVE):
    """[(page, level, heading, paragraphs)] of one stretch, moved text and tables in their places"""
    by, res = {}, []
    for p, level, h, xs in parts:
        if h.endswith("\0"):
            by[sq(h)][3].extend(xs)
            continue
        res.append((p, level, h, xs))
        by.setdefault(sq(h), res[-1])
    for b, q, start, to in moves:
        if b == book and sq(to) in by:
            for part in res:
                for item in [i for i in part[3] if i[0] == q and i[1].startswith(start)]:
                    part[3].remove(item)
                    by[sq(to)][3].append(item)
                    done.add(start)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    done = set()
    text = {b: arranged(paragraphs(args.raw_dir, meta[b]), b, done) for b in BOOKS}
    tables = json.loads((args.manifest.parent / "rule_tables.json").read_text())
    today, pages, used, left, odd = datetime.date.today().isoformat(), {}, set(), [], []
    words = {}
    for k, t in tables.items():
        words.setdefault((k.split()[0], t["page"]), set()).update(re.findall(r"\w+", " ".join([t["title"], "table", *(c for _, h, rs in t["parts"] for r in [h, *rs] for c in r), *t["notes"]]).lower()))
    for slug, (title, _, spec) in SPEC.items():
        body, src = [], []
        for b, a, first, z, stop in spec:
            seen, again = [], b in [s[0] for s in spec[:spec.index((b, a, first, z, stop))]]
            body += [] if again else [f"## {source_label({'slug': b, 'line': 'rt'}, meta)}", ""]
            for p, level, h, xs in gathered(stretch(text[b], b, a, first, z, stop), b, done):
                keep, tabs = [], [f"{b} {m[1]}-{m[2]}"] if (m := CAP.match(h)) else []
                for q, x in xs:
                    if m := CAP.match(x):
                        tabs.append(f"{b} {m[1]}-{m[2]}")
                        continue
                    w = re.findall(r"\w+", x.lower())
                    if w and (b, q) in words and sum(y in words[b, q] for y in w) >= 0.97 * len(w) or QUOTE.fullmatch(x) or len(x) < 4 or x.startswith("Fleet Communiqué"):
                        left.append((b[3:9], q, x))
                        continue
                    keep.append(x)
                    seen.append(q)
                    if x[0].islower() or not re.search(r"[.!?:”)]$", x):
                        odd.append((slug, q, h, x))
                keep = [y for x in mended(keep) for y in listed(x)]
                tabs = [k for k in tabs if k in tables and k not in used and k not in TABLE_AT] + [k for k, to in TABLE_AT.items() if k.startswith(b) and sq(to) == sq(h) and k not in used and slug != "squadrons-and-npc-starships"]
                if keep or tabs:
                    body += ([] if CAP.match(h) else [f"{'###' if level < 4 else '####'} {NAMES.get(h) or name_of(h).replace("Rak’gol", "Rak’Gol")}", ""]) + [y for x in keep for y in (x, "")]
                for k in tabs:
                    used.add(k)
                    seen.append(tables[k]["page"])
                    body += table_md(k.split()[1], tables[k])
            lo, hi = min(seen), max(seen)
            body += [f"_Source: {source_label({'slug': b, 'line': 'rt'}, meta)}, p. {lo}" + (f"–{hi}" if hi > lo else "") + "_", ""]
            src += [f'  - "rt/{b} p{p}"' for p in sorted(set(seen))]
        pages[slug] = "\n".join(["---", f"title: {json.dumps(title)}", f"slug: {slug}", "type: rules", f"created: {today}", f"updated: {today}", "lines: [rt]", "tags: [rules, starship, line-rt]", "sources:", *src, "---", "", f"# {title}", "", *body])
    from build_rt_rules import STARSHIP_INDEX as RT_INDEX    # the pages of build_rt_rules.py
    pages["starship-rules"] = "\n".join(["---", 'title: "Starship Rules"', "slug: starship-rules", "type: index", f"created: {today}", f"updated: {today}", "lines: [rt]", "tags: [rules, starship, index, line-rt]", "sources:", *(f'  - "rt/{b}"' for b in BOOKS), "---", "",
                                         "# Starship Rules", "", *md(["Page", "Contents"], [[f"[{t}]({s}.md)", c] for s, (t, c) in {**{s: (t, c) for s, (t, c, _) in SPEC.items()}, **RT_INDEX}.items()])])
    lost = {s for _, _, s, _ in MOVE} | {k[2] for k in (*BOX, *TAIL)} | {ELDAR, "when used"}
    if lost - done or set(TABLE_AT) - used:
        raise SystemExit(f"not found: {lost - done} {set(TABLE_AT) - used}")
    if args.check:
        for s, t in pages.items():
            print(f"\n## {s} {len(t)} | " + " | ".join(re.findall(r"(?m)^#{2,4} (.+)$", t)))
        print("\nTABLES WITHOUT A PLACE", sorted(k for k in set(tables) - used if re.match(r"rt-(?:corerulebook 8|battlefleet)", k)))
        print("\nLOOKS CUT", *(f"{s[:12]} p{q} [{h[:26]}] {x[:75]} … {x[-60:]}" for s, q, h, x in odd), sep="\n")
        print("\nLEFT OUT", *(f"{b} p{q} {x[:120]}" for b, q, x in left), sep="\n")
    else:
        for s, t in pages.items():
            write_page(args.out / "starship-rules" / f"{s}.md", re.sub(r"\n{3,}", "\n\n", t).rstrip() + "\n")
    print(f"{len(pages) - 1} pages of starship rules, and an index")
    return 0


if __name__ == "__main__":
    sys.exit(main())
