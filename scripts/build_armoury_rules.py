"""build_armoury_rules.py -- the general rules of the Armoury chapters of all six lines, and the remaining player-facing rules of Dark Heresy (2nd ed.):
weapons/using-weapons.md, force-fields/using-force-fields.md, traits/using-traits.md, gear/services.md, additions to pages of other scripts (so it runs after those), and the tables
of the four Character Creation Supplements (data/dh2_supplements.json) on the pages of the home worlds and backgrounds.

A part is (heading, [pieces]); a piece is (book, page, first words of a paragraph[, words the text begins with, words it ends in front of]), a line of text, or T(name) for a table of
data/armoury_tables.json. First words have to fit exactly one paragraph of the page, or the build stops. A paragraph that ends without a full stop goes on in the next piece.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_dh1_rules import add  # noqa: E402
from build_dw_rules import cited, hyphens  # noqa: E402
from build_item_pages import LINE_NAMES  # noqa: E402
from build_ow_rules import see_also  # noqa: E402
from build_rt_rules import PAGE_END as END  # noqa: E402
from build_rt_rules import with_sources  # noqa: E402
from build_rules_pages import md  # noqa: E402
from page_io import write_page  # noqa: E402

D1, R, DW, BC, OW, D2 = "dh1-core-rulebook", "rt-corerulebook", "dw-corerulebook", "bc-core-rulebook", "ow-core-rulebook", "dh2-core-rulebook"
EW, EB, SR, CS, TE = "dh2-enemies-without", "dh2-enemies-beyond", "rt-the-soul-reaver", "dh2-character-creation-supplement", "bc-tome-of-excess"
SHORT = {"dh1": "DH1", "rt": "RT", "dw": "DW", "bc": "BC", "ow": "OW", "dh2": "DH2"}


class T(str):
    """the name of a table"""


THROW, JAM = "Throwing grenades requires", "Whenever a jam results"
GRENADES = lambda b, p: ("Throwing Grenades", [(b, p, THROW), (b, p, JAM)])  # noqa: E731
PAGES = {
    "weapons/using-weapons": ("Using Weapons", "[Weapon Qualities](../qualities/qualities.md), [Craftsmanship](../qualities/craftsmanship.md), [Weapon Upgrades](../gear/weapon-upgrades.md), [Ammunition](../gear/ammunition.md), "
                              "[Grenades and Missiles](../gear/grenades-and-missiles.md), [Combat Actions](../rules/combat-actions.md)", {
        "dh1": [("Using Weapons Without a Talent", [(D1, 131, "Many of the weapons described")]), ("Recharging Power Packs", [(D1, 133, "A reason for the large number", "", "", "rendered useless.")]),
                ("Explosive Mishaps", [(D1, 138, JAM), T("mishaps-dh1")]), ("Weapon Upgrades", [(D1, 142, "Weapons can be given upgrades"), (D1, 142, "The cost and availability of each")]), ("Ammo", [(D1, 143, "Without ammo a gun")])],
        "rt": [("Using Weapons Without a Talent", [(R, 117, "Many of the weapons described")]), ("Recharging Power Packs", [(R, 118, "A reason for the large number")]),
               ("Firing Plasma Weapons", [(R, 124, "Plasma weapons can be used"), (R, 124, "Maximal setting, plasma")]), GRENADES(R, 127)],
        "dw": [GRENADES(DW, 152), ("Ammunition", [(DW, 159, "The xenos hordes faced")]), ("Special Issue Ammunition", [(DW, 160, "Tactical flexibility is paramount")])],
        "bc": [("Using Weapons Untrained", [(BC, 149, "If a character does not posses")]), ("Exotic Weapons", [(BC, 161, "Some weapons defy")]), GRENADES(BC, 161),
               ("Modifying Weapons", [(BC, 169, "In addition to varying levels"), (BC, 170, "them cheaper and easier")]), ("Weapon Upgrades", [(BC, 170, "Weapon upgrades improve"), (BC, 170, "Example: Nick wants")]),
               ("Weapon Downgrades", [(BC, 171, "Weapon downgrades limit"), (BC, 172, "a weapon a character can choose"), (BC, 172, "Example: Looking for")]),
               ("Ammunition", [(BC, 173, "Ammunition is as vital")]), ("Rule of Three", [(BC, 173, "Keeping track of exactly")]), ("Standard Ammunition", [(BC, 173, "Unless the GM specifically")]),
               ("Special Ammunition", [(BC, 173, "A variety of specialised ammo")])],
        "ow": [("Exotic Weapons", [(OW, 185, "Many weapons are not only")]), GRENADES(OW, 185), ("Weapon Customisation", [(OW, 191, "Through training and deployment"), (OW, 191, "implements the modification")]),
               ("Ammunition", [(OW, 193, "Without ammunition, a gun")]), ("Recharging Power Packs", [(OW, 193, "A reason for the large number")])],
        "dh2": [("Weapons and Talents", [(D2, 151, "The weapons of DARK HERESY")]), ("Weapon Noise", [(D2, 149, "The discharge of bullets"), T("noise-dh2")]), ("A Galaxy of Guns", [(D2, 150, "As large as Askellon")]),
                ("Bolter Combi-Weapons", [(D2, 152, "Combi-weapons combine")]), ("Recharging Las Power Packs", [(D2, 155, "One of the reasons las weapons")]),
                ("Throwing Grenades", [(D2, 159, THROW)]), ("Fumbling Grenades and Duds", [(D2, 159, JAM)]), ("Melee Weapons", [(D2, 159, "Despite the power of ranged")]),
                ("Weapon Modifications", [(D2, 163, "Even with the untold billions")]), ("Applying Personal Modifications", [(D2, 163, "Some characters may wish")]),
                ("Removing and Re-Using Modifications", [(D2, 163, "A character can also recover")]), ("Custom Ammunition", [(D2, 166, "Imperial ranged weapons are")]),
                ("Xenos Weapons", [(EW, 44, "Unless specified otherwise, using")]), ("Modifying and Repairing Xenos Equipment", [(EW, 44, "The inner workings of most"), (EW, 44, "first need to make"), (EW, 44, "Eldar) test before")]),
                ("Orkish Weapons", [(EW, 88, "Simply put, Ork weapons"), (EW, 88, "All normal Ork ranged")])]}),
    "force-fields/using-force-fields": ("Using Force Fields", "[Using Armour](../armour/using-armour.md), [Craftsmanship](../qualities/craftsmanship.md)", {
        "dw": [("Force Fields", [(DW, 167, "Astartes power armour comprises"), (DW, 167, "is also a highly guarded")]), ("Field Rules", [(DW, 167, "A character may only benefit")])],
        "bc": [("Force Fields", [(BC, 179, "There are many situations"), T("overload-bc")])], "ow": [("Force Fields", [(OW, 197, "There are many situations"), T("overload-ow")])],
        "dh2": [("Force Fields", [(D2, 169, "While physical armour is"), (D2, 170, "Fields can also overload"), T("overload-dh2")])]}),
    "traits/using-traits": ("Using Traits", "[Using Talents](../talents/using-talents.md)", {
        "dw": [("Traits", [(DW, 131, "Skills and Talents represent")])], "bc": [("Traits", [(BC, 140, "Skills and Talents represent"), (BC, 140, "The rules for each trait")])],
        "ow": [("Traits", [(OW, 155, "Skills and Talents represent"), (OW, 155, "The rules for each Trait")])],
        "dh2": [("Traits", [(D2, 135, "Life exists in many forms")]), ("Acquiring Traits", [(D2, 135, "Traits cannot be purchased")]), ("Trait Descriptions", [(D2, 135, "The rules for each trait")])]}),
    "gear/services": ("Services", "[Requisition](../rules/requisition.md), [Availability](../rules/availability.md), [Injury and Healing](../rules/injury-and-healing.md), [Medicae](../skills/medicae-skill.md)", {
        "dh1": [("Services", [(D1, 153, "Services indicate those"), (D1, 153, "Because of the near limitless"), (D1, 153, "Accommodation: Covering"), (D1, 153, "Provisions: This includes"), (D1, 153, "Transportation: All manner"),
                              (D1, 153, "The cost of a service"), T("services-dh1")]),
                ("Medical Care", [(D1, 153, "Acolytes are going to get"), (D1, 153, "Type: This indicates"), (D1, 153, "Cost: This is how much"), (D1, 153, "Availability: Good doctors"), (D1, 153, "Effect: To work out"), T("medical-dh1")])],
        "dh2": [("Services", [(D2, 179, "Services represent the many"), (D2, 180, "Accommodations: This covers"), T("services-dh2")]),
                ("Travel Through the Void", [(D2, 180, "The eradication of heresy"), T("ships-dh2"), (D2, 180, "Travel to dangerous")]), ("Medical Care", [(D2, 180, "Service to the Emperor is"), T("medical-dh2")]),
                ("Rites of Sanctity", [(EB, 48, "When arrayed before"), (EB, 48, "The following new Services")]), ("Sanctification", [(EB, 48, "Sanctification of a weapon")]), ("Purified Construction", [(EB, 48, "Purified Construction is")])]}),
}
CYB = {
    "dh1": [("Cybernetics", [(D1, 154, "Bionic implants and"), (D1, 154, "Thanks to superstition"), (D1, 154, "All mechadendrite")]),
            ("Bionic Replacement Limbs and Body Parts", [(D1, 154, "Bionic replacement limbs are"), (D1, 154, "Replacement and additional"), (D1, 154, "Note that bonuses")]),
            ("Attaching Bionics and Implants", [(D1, 154, "Implants and bionics are"), (D1, 154, "If a character can find")])],
    "rt": [("Cybernetics", [(R, 148, "Bionic implants and")]), ("Bionic Replacement Limbs and Body Parts", [(R, 148, "Bionic replacement limbs are"), (R, 149, "do. So for example")]),
           ("Attaching Bionics and Implants", [(R, 153, "Implants and bionics are")]), ("Bionics and Craftsmanship", [(R, 153, "The Craftsmanship of individual")])],
    "dw": [("Cybernetics", [(DW, 177, "Usually Battle-Brothers are"), (DW, 178, "Tests made using"), T("cybernetics-dw")])],
    "bc": [("Cybernetics", [(BC, 189, "Mankind has been replacing"), (BC, 189, "without several bionic")]), ("Attaching Bionics and Implants", [(BC, 190, "Simply acquiring implants")]),
           ("Bionic Replacement Limbs and Body Parts", [(BC, 190, "Bionic replacement limbs are")]), ("Implant Systems", [(BC, 190, "The human body is")])],
    "ow": [("Cybernetics", [(OW, 205, "Bionic implants and")]), ("Bionic Replacement Limbs and Body Parts", [(OW, 205, "Bionic replacement limbs are")]), ("Bionics and Craftsmanship", [(OW, 210, "The Craftsmanship of individual")])],
    "dh2": [("Cybernetics", [(D2, 181, "Cybernetics are a highly"), (D2, 181, "Due to superstition")]), ("Bionic Replacements", [(D2, 181, "Bionic replacement limbs are")]), ("Bionics and Craftsmanship", [(D2, 185, "The craftsmanship of individual")])],
}
DRUGS = {
    "rt": [("Excessive Drug Use", [(R, 143, "When the same drug")]), ("Dark Eldar Combat Drugs", [(SR, 117, "Though they drastically"), (SR, 117, "a new drug. Whether"),
           "This concerns " + ", ".join(f"[{n}](#{re.sub('[^a-z]+', '-', n.lower().replace(chr(39), ''))})" for n in ("Accelerai", "Corpse Obmulen", "Eviscerine", "Murder's Boon", "Shudderstep", "Soul Echo")) + "."])],
    "dw": [("Drugs of the Adeptus Astartes", [(DW, 173, "Common combat drugs such")])], "bc": [("Excessive Drug Use and Addiction", [(BC, 183, "When the same drug")]), ("Drugs of Tome of Excess", [(TE, 42, "The drugs in this section are")])],
    "ow": [("Excessive Drug Use and Addiction", [(OW, 200, "When the same drug")])],
    "dh2": [("Excessive Drug Use and Addiction", [(D2, 174, "When the same drug")]), ("Crafting and Applying Yanthian Drugs", [(EW, 102, "Out of the millions"), (EW, 102, "Those Acolytes wishing"), (EW, 102, "These drugs have basic"),
             (EW, 102, "as part of this crafting"), (EW, 102, "applying them (no matter"), (EW, 102, "— Challenging (+0)"),
             "This concerns [Absolla Root](#absolla-root), [Windreth Vines](#windreth-vines), [Hypoletta Seeds](#hypoletta-seeds) and [Dusk Leaf](#dusk-leaf)."])],
}
POISONS = [("Dark Eldar Poisons", [(SR, 118, "The Dark Eldar are experts"), (SR, 118, "may be employed as alternative"), (SR, 118, "The Dark Eldar love to")])]
FAITH = {"holy-light": ("Holy Light: ", " Seal of Purity: "), "seal-of-purity": ("Seal of Purity: ", " Wrath of the Righteous: "), "wrath-of-the-righteous": ("Wrath of the Righteous: ", " Hand of the Emperor: "),
         "hand-of-the-emperor": ("Hand of the Emperor: ", " The Unforgiving Blade: "), "the-unforgiving-blade": ("The Unforgiving Blade: ", "")}
RC = [("Arco-Flagellant", "arco-flagellant", "dh2-enemies-within", 41), ("Callidus Assassin", "callidus-assassin", EW, 42), ("Culexus Assassin", "culexus-assassin", EB, 39), ("Deathwatch Space Marine", "deathwatch-space-marine", D2, 298),
      ("Eldar Ranger", "eldar-ranger", EW, 43), ("Eversor Assassin", "eversor-assassin", D2, 299), ("Grey Knights Space Marine", "grey-knight-space-marine", D2, 300), ("Kroot Mercenary", "kroot-mercenary", EW, 43),
      ("Ork Freeboota", "freeboota", EW, 43), ("Penitent Engine", "penitent-engine", "dh2-enemies-within", 42), ("Rogue Trader", "rogue-trader", EW, 43), ("Sister of Battle Canoness", "sister-of-battle-canoness", D2, 297),
      ("Sslyth Mercenary", "sslyth-dark-eldar", EW, 43), ("Thrice-Bound Daemonhost", "thrice-bound-daemonhost", EB, 40)]
# (page, item, in front of, heading, line, level of the headings, tag them with the line, parts)
ADD = [
    ("armour/using-armour", None, r"\n## Black Crusade\n", "### Damaging Power Armour (DW)", "dw", 4, True, [("", [(DW, 164, "Once a Battle-Brother"), T("power-dw")])]),
    ("armour/using-armour", None, r"\n## Only War\n", "### Power Armour Sub-Systems (BC)", "bc", 4, True, [
        ("", [(BC, 176, "Power armour is more than"), (BC, 176, "millennia ago")]), ("General Power Armour Sub-Systems", [(BC, 176, "The following sub-systems can be a part of any")]),
        ("Legion Power Armour Sub-Systems", [(BC, 176, "The following sub-systems can be a part of Legion"), (BC, 177, "the wearer’s vital signs")]), ("Power Armour Customization", [(BC, 177, "Unique is the suit"), T("customization-bc")])]),
    ("rules/requisition", None, END, "#### Location Modifiers (DH2)", "dh2", 4, True, [("", [(D2, 144, "The worlds of the Imperium")]), ("Trading in Items", [(D2, 144, "When attempting to obtain")]), ("“The Emperor Provides...”", [(D2, 144, "A player might decide")])]),
    ("rules/movement", None, END, "#### Gravity (DH2)", "dh2", 5, True, [("", [(D2, 251, "While the Imperium’s")]), ("Low Gravity Worlds", [(D2, 251, "On worlds with low")]), ("High Gravity Worlds", [(D2, 251, "On worlds with high")]),
                                                                          ("Zero Gravity", [(D2, 251, "Characters in DARK HERESY")])]),
    ("creature-categories/beasts-and-monsters", None, END, "### Plantlife", "dh2", 4, False, [("Boneweed", [(D2, 404, "Found primarily on the agri-world")]), "For the parasitic fungus mind-mould see [Diseases](../gear/diseases.md#mind-mould)."]),
]
KIND = [("build", "Build"), ("age", "Age"), ("colouration", "Colouration"), ("quirks", "Physical Quirks"), ("superstitions", "Superstitions"), ("mementos", "Home World Mementos")]
LABEL = re.compile(r"(?:^|(?<=[.!?)] ))((?:Accommodations?|Provisions|Transportation|Type|Example|Cost|Availability|Effect|Plant Physiology|Banemind)): (?=[A-Z])")
SMALL = [("DARK HERESY", "Dark Heresy"), ("BLACK CRUSADE", "Black Crusade"), ("ROGUE TRADER", "Rogue Trader"), ("DEATHWATCH", "Deathwatch"), ("ONLY WAR", "Only War"), ("spacecombat", "space combat")]


def shape(x):
    """run-in headings of the grenade rules go, labels become bold, lists become lists"""
    x = re.sub(r" (?:WheN a gReNade “jams”|WHEN A GRENADE “JAMS”|FUMBLING GRENADES AND DUDS)$", "", x)
    x = x.replace("mechanical st implant", "mechanical implant").replace("in the 41 Millennium", "in the 41st Millennium")      # the raised letters of "41st" from the line above
    for a, b in SMALL:
        x = x.replace(a, b)
    if x.startswith("Example: "):
        return ["**Example:** " + x[9:]]
    if "•" in x:
        return [x]                                    # page_io.py makes the list
    cuts = [m.start() for m in LABEL.finditer(x)]
    return [LABEL.sub(r"**\1:** ", y, count=1) for y in (x[a:z].strip() for a, z in zip([0, *cuts], [*cuts, len(x)])) if y]


class Books:
    def __init__(self, raw, meta, tables):
        self.raw, self.meta, self.tables, self.rows, self.used = raw, meta, tables, {}, set()

    def piece(self, book, page, first, begin="", end="", last=""):
        """One paragraph; `last`: all lines from there to the one with these words."""
        rows = self.rows.setdefault(book, paragraphs(self.raw, self.meta[book]))
        hit = [i for i, (p, x) in enumerate(rows) if p == page and x.startswith(first)]
        if len(hit) != 1:
            raise SystemExit(f"{book} p. {page}: {first!r} found {len(hit)} times")
        x = rows[hit[0]][1]
        if last:
            i = hit[0]
            while not x.endswith(last):
                i += 1
                if rows[i][0] != page or rows[i][1].startswith("#"):
                    raise SystemExit(f"{book} p. {page}: no end {last!r}")
                x += " " + rows[i][1]
        if begin:
            a = x.index(begin) + len(begin)
            x = x[a:x.index(end, a) if end else len(x)]
        return hyphens(x.strip())

    def table(self, name):
        t = self.tables[name]
        self.used.add(name)
        return [*([f"**{t['title']}**", ""] if t.get("title") else []), *md(t["head"], t["rows"])]

    def parts(self, spec, base, tag):
        """-> (lines, {book: pages}); a source line stands where the book changes, and at the end"""
        body, src, run, open_ = [], {}, [], ""
        now = None

        def close():
            if run:
                body.extend([cited(now, run, self.meta, now.split("-")[0]), ""])
                run.clear()
        for part in spec:
            head, pieces = ("", [part]) if isinstance(part, str) else part
            first = next((p[0] for p in pieces if not isinstance(p, str)), now)
            if first != now:
                close()
                now = first
            if head:
                body += [f"{'#' * base} {head}{f' ({tag})' if tag else ''}", ""]
            for p in pieces:
                if isinstance(p, T):
                    body += self.table(p)
                    if "page" in self.tables[p]:                   # not on the page of the text
                        run.append(self.tables[p]["page"])
                        src.setdefault(now, []).append(self.tables[p]["page"])
                elif isinstance(p, str):
                    body += [p, ""]
                else:
                    x = self.piece(*p)
                    run.append(p[1])
                    src.setdefault(p[0], []).append(p[1])
                    x = f"{open_} {x.lstrip('— ')}" if open_ else x
                    open_ = "" if re.search(r"[.!?:”)]$|JAMS”$|DUDS$|jams”$", x) else x
                    if not open_:
                        body += [z for y in shape(x) for z in (y, "")]
            if open_:
                raise SystemExit(f"{head}: ends without a full stop: {open_[-60:]!r}")
        close()
        return body, src


def sources(src):
    return [f'  - "{b.split("-")[0]}/{b} p{p}"' for b, ps in src.items() for p in sorted(set(ps))]


def by_line(books, lines, level, base, head=lambda x: LINE_NAMES[x]):
    body, src = [], []
    for line, spec in lines.items():
        part, s = books.parts(spec, base, SHORT[line])
        body += [f"{'#' * level} {head(line)}", "", *part]
        src += sources(s)
    return body, src


def reinforcements(books):
    rows, src = [], {}
    for name, slug, book, page in RC:
        texts = [x for p, x in paragraphs(books.raw, books.meta[book]) if p == page and "Influence Minimum:" in x and (page != 43 or f" {name} reinforcement" in x)]
        if len(texts) != 1:
            raise SystemExit(f"Reinforcement Character {name}: {len(texts)} texts")
        m = re.search(r"Influence Minimum: (\d+) Influence Cost: (\d+)(?: Peer \((.+?)\) talent (?:lowers|reduces) Influence Cost by (1d5|\d+))?", texts[0])
        special = f"Peer ({m[3].replace('Asssass', 'Assass')}) lowers the Cost by {m[4]}" if m[3] else "needs Forbidden Lore (Daemonology) at the Trained level; gives 1d5 Corruption points"
        rows.append([f"[{name}](../creatures/{slug}.md)", m[1], m[2], special + ("; uses the NPC profile, with 2 Fate points" if page == 43 else ""), f"{books.meta[book]['short']}, p. {page}"])
        src.setdefault(book, []).append(page)
    text, more = books.parts([("", [(EB, 68, "A Daemonhost’s Influence minimum"), (EB, 68, "For guidelines for Influence")])], 5, "")
    for b, ps in more.items():
        src.setdefault(b, []).extend(ps)
    return ["### Ready-Made Reinforcement Characters (DH2)", "", *md(["Character", "Influence Minimum", "Influence Cost", "Special", "Source"], rows), "#### Daemonhosts as Reinforcement Characters (DH2)", "", *books.table("daemonhosts-dh2"), *text], src


def supplement(kinds, tables, meta, level):
    body, seen = [], {}
    for k, title in kinds:
        t = tables[k]
        rows = [[re.sub(r"^([^:]{3,40}): ", r"**\1:** ", c) if k == "superstitions" else c for c in r] for r in t["rows"]]
        body += [f"{'#' * level} {title}", "", *md(t["head"], rows)]
        seen.setdefault(t["book"], []).append(t["page"])
    for b, ps in seen.items():
        body += [cited(b, ps, meta, "dh2"), ""]
    return body, seen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    data = args.manifest.parent
    books = Books(args.raw_dir, meta, json.loads((data / "armoury_tables.json").read_text()))
    for b in {b for _, _, b, _ in RC}:
        meta[b]["short"] = re.match(r"_Source: (.*), p\. 1_", cited(b, [1], meta, "dh2"))[1]
    today, out = datetime.date.today().isoformat(), args.out
    done = 0

    def put(page, item, front_of, block, src, line):
        nonlocal done
        while not block[-1]:
            block.pop()
        with_sources(out / f"{page}.md", src, line)      # first: the links of a page depend on its lines
        add(out / f"{page}.md", item, front_of, block)
        done += 1
    for page, (title, see, lines) in PAGES.items():
        body, src = by_line(books, lines, 2, 3)
        text = ["---", f"title: {title}", f"slug: {page.split('/')[1]}", "type: rules", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", f"tags: [rules, {', '.join(f'line-{x}' for x in lines)}]", "sources:",
                *dict.fromkeys(src), "---", "", f"# {title}", "", f"**See also:** {see}", "", *body]
        write_page(out / f"{page}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(text)).rstrip() + "\n")
    first_item = lambda page, skip: next(rf"\n## {re.escape(h)}\n" for h in re.findall(r"(?m)^## (.+)$", (out / f"{page}.md").read_text()) if not h.startswith(skip))  # noqa: E731
    body, src = by_line(books, CYB, 3, 4)
    put("gear/cybernetics", None, first_item("gear/cybernetics", "Rules for"), ["## Rules for Cybernetics", "", *body], src, "dh1")
    body, src = by_line(books, DRUGS, 2, 3, lambda x: f"Rules for Drugs ({SHORT[x]})")
    put("gear/drugs", None, first_item("gear/drugs", "Rules for"), body, src, "rt")
    body, src = books.parts(POISONS, 3, "RT")
    put("gear/poisons", "Rules for Poisons", None, body, sources(src), "rt")
    for page, item, front_of, head, line, base, tagged, spec in ADD:
        body, src = books.parts(spec, base, SHORT[line] if tagged else "")
        put(page, item, front_of, [head, "", *body], sources(src), line)
    for slug, (a, z) in FAITH.items():
        p = (D2, 297, "As a Free Action, a character with a Faith Talent")
        block = ["### Dark Heresy (2nd ed.)", "", "Printed with the Reinforcement Character [Sister of Battle Canoness](../creatures/sister-of-battle-canoness.md); the book names no prerequisites.", ""]
        block += [*([books.piece(*p, "", "")[:books.piece(*p).index(" Holy Light: ")], ""] if slug != "seal-of-purity" else []), books.piece(*p, a, z), "", cited(D2, [297], meta, "dh2")]
        put(f"talents/{slug}", None, None, block, [f'  - "dh2/{D2} p297"'], "dh2")
    body, src = reinforcements(books)
    put("rules/reinforcement-characters", None, END, body, sources(src), "dh2")
    sup = json.loads((data / "dh2_supplements.json").read_text())
    for slug, tables in sup["home-worlds"].items():
        body, src = supplement(KIND, tables, meta, 4)
        put(f"home-worlds/{slug}", "Dark Heresy (2nd ed.)", None, ["### Appearance, superstitions and mementos", "", "How to use these tables: [Character Creation (DH2)](../character-creation/character-creation-dh2.md#tables-for-appearance-superstitions-and-mementos-dh2).", "", *body], sources(src), "dh2")
    for slug, tables in sup["backgrounds"].items():
        body, src = supplement([("mementos", "Background mementos")], tables, meta, 2)
        put(f"backgrounds/{slug}", None, None, body, sources(src), "dh2")
    name = lambda f, s: re.search(r"(?m)^# (.+)$", (out / f"{f}/{s}.md").read_text())[1].replace(" (DH2)", "")  # noqa: E731
    links = lambda f: ", ".join(f"[{name(f, s)}](../{f}/{s}.md#{'appearance-superstitions-and-mementos' if f == 'home-worlds' else 'background-mementos'})" for s in sorted(sup[f]))  # noqa: E731
    body, src = books.parts([("", [(CS, 4, "he following is an assortment")]), f"**Home worlds:** {links('home-worlds')}.", f"**Backgrounds:** {links('backgrounds')}.",
                             ("Appearance", [(CS, 4, "Appearance encompasses all")]), ("Home World Superstitions", [(CS, 8, "The following selections")]), ("Home World Mementos", [(CS, 12, "Often an Acolyte"), (CS, 12, "While most mementos")]),
                             ("Background Mementos", [(CS, 14, "Acquired whilst in service"), (CS, 14, "Like Home World Mementos")])], 4, "DH2")
    body[0] = "T" + body[0]                # the first letter is an ornament
    put("character-creation/character-creation-dh2", None, r"\n### Twist of Destiny", ["### Tables for appearance, superstitions and mementos (DH2)", "", *body], sources(src), "dh2")
    if gone := set(books.tables) - books.used:
        raise SystemExit(f"armoury_tables.json: tables without a place: {sorted(gone)}")
    see_also(out / "gear/weapon-upgrades.md", ["[Using Weapons](../weapons/using-weapons.md)"])
    see_also(out / "gear/ammunition.md", ["[Using Weapons](../weapons/using-weapons.md)"])
    see_also(out / "gear/grenades-and-missiles.md", ["[Using Weapons](../weapons/using-weapons.md)"])
    print(f"{len(PAGES)} pages of general rules on equipment and Traits, {done} additions, {len(books.used)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
