"""build_chapter_pages.py -- entities/chapters/: the Space Marine Chapters of Deathwatch: what a character gets from his Chapter, Demeanour, combat doctrine, Pasts,
Primarch's Curse and Oath; the Codex Chapters, the smaller successors and the Legion of the Damned.

CHAPTERS names every passage by book, page and first words; each has to fit exactly once, or the build stops. A passage that ends in the middle of a sentence goes on
with the next one. Pasts come from data/chapter_pasts.json (read from the page images, checked against the text layer) and, for the six Chapters of the Core Rulebook,
from data/ocr_tables/dw-corerulebook.md. histories, home worlds and notable members are left out on purpose.
CURSES and PASTS_AT are used by build_corruption_pages.py and build_character_pages.py, whose pages link here.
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
from page_io import write_page  # noqa: E402

C, R, FF, H = "dw-corerulebook", "dw-ritesofbattle", "dw-firstfounding", "dw-honourthechapter"
# rules, dem(eanour): (name, page, first words); doctrine, curse: [(page, first words)]; more: (book, page) of additional Pasts; oath: (book, page, name)
CHAPTERS = {
    "Black Templars": dict(book=C, rules=(41, "Black Templars Space Marines perform"), dem=("Zealous", 41, "Zealous is a Demeanour"), doctrine=[(40, "In battle, the Black Templars seek"), (41, "Central to each Black Templar’s")],
                           curse=("Burn the Witch", 281, "BURN THE WITCH (BLACK TEMPLARS)"), pasts=(30, "1–4"), more=(H, 16), oath=(H, 17, "Oath of the Endless Crusade"), ranks=["emperors-champion", "sword-brother"]),
    "Blood Angels": dict(book=C, rules=(44, "The Blood Angels’ battle honours"), dem=("The Red Thirst", 44, "The Red Thirst is a Demeanour"), doctrine=[(44, "The Blood Angels adhere closely"), (44, "upon the eve of his destruction")],
                         curse=("Black Rage", 281, "BLACK RAGE (BLOOD ANGELS)"), pasts=(30, "1–5"), more=(FF, 46), oath=(FF, 46, "Oath of Hope"), ranks=["furioso-dreadnought", "librarian-dreadnought", "sanguinary-priest"]),
    "Dark Angels": dict(book=C, rules=(47, "The Space Marines of the Dark Angels"), dem=("Sons of the Lion", 47, "Sons of The Lion is a Demeanour"), doctrine=[(46, "With the breakup of the Space Marine Legions")],
                        curse=("The Secret", 281, "THE SECRET (DARK ANGELS)"), pasts=(30, "1–6"), more=(FF, 53), oath=(FF, 54, "Oath of Vengeance"), ranks=["deathwing-terminator", "ravenwing-veteran"]),
    "Space Wolves": dict(book=C, rules=(50, "Space Wolves are renowned"), dem=("The Sons of Russ", 50, "The Sons of Russ is a Demeanour"),
                         doctrine=[(49, "The Space Wolves have a very different"), (49, "Wolf progresses through"), (50, "The Space Wolves’ combat doctrine"), (50, "thrill of close combat")],
                         curse=("Curse of the Wulfen", 281, "CURSE OF THE WULFEN (SPACE WOLVES)"), pasts=(31, "1–7"), more=(FF, 66), oath=(FF, 67, "Oath of the Wolf-King"), ranks=["wolf-priest", "wolf-scout"]),
    "Storm Wardens": dict(book=C, rules=(53, "Storm Wardens value strength"), dem=("Aspire to Glory", 53, "Aspire to Glory is a Demeanour"), doctrine=[(52, "The traditions of the Chapter mirror")],
                          curse=("Thirst for Glory", 282, "THIRST FOR GLORY (STORM WARDENS)"), pasts=(31, "1–8"), more=(H, 26), oath=(H, 26, "Oath of the Final Duel"), ranks=["tempest-blade"]),
    "Ultramarines": dict(book=C, rules=(55, "The Ultramarines often serve"), dem=("Honour the Codex", 55, "Honour the Codex is a Demeanour"), doctrine=[(55, "As befits the Chapter of Roboute")],
                         curse=("Pride of Ultramar", 282, "PRIDE OF ULTRAMAR (ULTRAMARINES)"), pasts=(31, "1–9"), more=(FF, 75), oath=(FF, 75, "Oath of Duty"), ranks=["honour-guard", "tyrannic-war-veteran"]),
    "Imperial Fists": dict(book=R, rules=(47, "Imperial Fists are renowned"), dem=("Sons of Dorn", 47, "Sons of Dorn is a Demeanour"), doctrine=[(48, "The Imperial Fists adhere to the doctrines"), (48, "stubbornness has meant")],
                           curse=("Death Before Dishonour", [(49, "All Space Marines are the product"), (50, "Level 2 (Beware Hubris)")]), pasts=49, oath=(FF, 57, "Masters of the Craft")),
    "Iron Hands": dict(book=FF, rules=(10, "Iron Hands characters combine"), dem=("Iron and Hate", 10, "Iron and Hate is a Demeanour"), doctrine=[(11, "In battle, the Battle-Brothers of the Iron Hands"), (11, "For example, when an Iron Hands")],
                       curse=("Steel Over Flesh", [(12, "It is said that the bitter rage"), (12, "The Battle-Brother must take a Challenging")]), pasts=11),
    "Raven Guard": dict(book=FF, rules=(17, "Raven Guard characters are skilled"), dem=("Son of Night", 17, "Son of Night is a Demeanour"),
                        doctrine=[(16, "The Raven Guard are masters of stealth"), (17, "sudden, overwhelming attack"), (17, "Tactically, the Raven Guard")], curse=("Lure of the Shadows", [(18, "The Raven Guard’s demeanour heavily")]), pasts=18),
    "Salamanders": dict(book=FF, rules=(23, "Salamanders characters are renowned"), dem=("The Promethean Cult", 23, "The Promethean Cult is a Demeanour"),
                        doctrine=[(23, "The Salamanders utilise the combat"), (23, "The Chapter fields relatively few"), (24, "own ammunition on the eve")], curse=("Unyielding", [(25, "With a culture that emphasises")]), pasts=24),
    "White Scars": dict(book=FF, rules=(30, "White Scars characters are renowned"), dem=("Son of the Steppes", 30, "Son of the Steppes is a Demeanour"),
                        doctrine=[(31, "Though wild and savage"), (31, "their discipline is legendary"), (32, "returns to the steppes")], curse=("Chogorian Savagery", [(32, "It is unknown whether"), (32, "by 3 or more degrees")]), pasts=31),
    "Blood Ravens": dict(book=H, rules=(30, "Blood Ravens characters have"), dem=("Secrets of the Dark", 30, "Secrets of the Dark is a Demeanour"),
                         doctrine=[(30, "The Blood Ravens identify themselves"), (30, "information thoroughly analysed"), (31, "At times, the Blood Ravens")],
                         curse=("Deepening Mysteries", [(31, "The Blood Ravens do not know"), (32, "continued survival given him"), (32, "If the Blood Ravens Player Character")]), pasts=31),
    "Red Scorpions": dict(book=H, rules=(38, "Red Scorpions characters are"), dem=("Path of the Pure", 38, "Path of the Pure is a Demeanour"),
                          doctrine=[(37, "The Red Scorpions are dedicated believers"), (38, "identifying the most apt"), (38, "In spite of their obsession"), (39, "iconography and wargear")],
                          curse=("Divine Purity", [(39, "The Red Scorpions hold themselves"), (40, "cannot believe that they")]), pasts=39),
    "Marines Errant": dict(book=H, rules=(46, "The Marines Errant are a valourous"), dem=("Shepherd of Assets", 46, "Shepherd of Assets is a Demeanour"),
                           doctrine=[(46, "As a proud Successor"), (47, "would dare to battle"), (47, "from their countless crusades")], curse=("Crusader’s Call", [(47, "The Marines Errant are devoted servants"), (48, "Though it means the Chapter")]), pasts=47),
    "Flesh Tearers": dict(book=H, rules=(54, "The Flesh Tearers have a bloody"), dem=("Unquenchable Thirst", 54, "Unquenchable Thirst is a Demeanour"),
                          doctrine=[(54, "As with all aspects"), (54, "behind, as many sergeants"), (55, "eliminate any foes")], curse=("Dark Rage", [(55, "Like the Blood Angels and many"), (56, "Tearer Battle-Brother knows")]), pasts=55, old=(64, "Character Creation: Flesh Tearers")),
    "Crimson Fists": dict(book=H, rules=(62, "The Crimson Fists are a Second Founding"), dem=("Favoured of the Deathwatch", 62, "Favoured of the Deathwatch is a Demeanour"),
                          doctrine=[(62, "When the Crimson Fists Chapter was formed"), (62, "Their millennia of active")],
                          curse=("Only Honour in Death", [(63, "Like their founding Chapter, the Crimson"), (63, "this can come too late"), (64, "Level 3 (Unto Death)")]), pasts=63, old=(68, "Character Creation: Crimson Fist")),
    "Howling Griffons": dict(book=H, rules=(70, "Strict adherents to the Codex"), dem=("Glorious Tradition", 70, "That the Battle-Brothers of the Howling"), doctrine=[(70, "When preparing for an engagement"), (71, "its necessity, while")],
                             curse=("Cursing the Word", [(71, "In the year 220.M38"), (71, "Chapter Master Orlando"), (72, "seek out the hated")]), pasts=71),
    "Novamarines": dict(book=H, rules=(78, "From their far flung home world"), dem=("Void Wanderers", 78, "Void Wanderers is a Demeanour"),
                        doctrine=[(78, "The Novamarines Chapter stays"), (79, "In spite of their extensive"), (79, "In the same way that the Chapter’s")], curse=("Revile the Xenos", [(80, "While all Space Marines have hatred"), (80, "Level 3 (Foes Eternal)")]), pasts=79,
                        old=(57, "Character Creation: Novamarines")),
    "Raptors": dict(book=H, rules=(85, "The Raptors have had a long"), dem=("A History of Pragmatism", 85, "A History of Pragmatism is a Demeanour"), doctrine=[(85, "Flexibility and willingness"), (86, "the fog of war")],
                    curse=("Grim Determination", [(86, "Raptors are as intensely loyal"), (87, "as it is an acceptance")]), pasts=86),
    "Carcharodons": dict(book=H, rules=(93, "Carcharodon characters transition"), dem=("Watchful for Weakness", 93, "Watchful for Weakness is a Demeanour"),
                         doctrine=[(94, "Those few who observe"), (95, "Carcharodon forces hit"), (95, "of the assault. The Carcharodons")], curse=("Chill of the Void", [(95, "The Carcharodons are an insular"), (96, "addition, the Battle-Brother tends")]), pasts=95),
}
# progenitor -> [(Chapter, book, page, first words)]
SUCCESSORS = {
    "Ultramarines": [("White Consuls", R, 57, "Character Creation: White"), ("Black Consuls", R, 58, "Character Creation: Black"), ("Mortifactors", R, 59, "Character Creation: Mortifactors"), ("Genesis Chapter", R, 59, "Character Creation: Genesis")],
    "Dark Angels": [("Consecrators", R, 61, "Character Creation: Consecrators"), ("Angels of Redemption", R, 61, "Character Creation: Angels"), ("Angels of Absolution", R, 62, "Character Creation: Angels"),
                    ("Angels of Vengeance", H, 107, "Angels of Vengeance characters are"), ("Disciples of Caliban", H, 108, "Disciples of Caliban characters are"), ("Guardians of the Covenant", H, 109, "Guardians of the Covenant characters are")],
    "Blood Angels": [("Lamenters", R, 64, "Character Creation: Lamenters"), ("Blood Drinkers", R, 65, "Character Creation: Blood"), ("Knights of Blood", R, 66, "Character Creation: Knights"),
                     ("Angels Encarmine", H, 104, "Angels Encarmine characters are"), ("Angels Sanguine", H, 105, "Angels Sanguine Battle-Brothers are"), ("Angels Vermillion", H, 106, "The Angels Vermillion are a Blood Angels")],
    "Imperial Fists": [("Hammers of Dorn", R, 69, "Character Creation: Hammer"), ("Subjugators", R, 69, "Character Creation: Subjugators")],
    "Iron Hands": [("Sons of Medusa", H, 113, "Sons of Medusa characters can be")],
    "Codex Chapters": [(n, H, p, s) for n, p, s in (
        ("Doom Eagles", 110, "Battle-Brothers drawn"), ("Fire Angels", 111, "While it is known that the Fire Angels"), ("Silver Skulls", 112, "Battle-Brothers drawn from the Silver"), ("Knights of the Raven", 112, "Battle-Brothers drawn from the Knights"),
        ("Fire Hawks", 114, "Battle-Brothers drawn"), ("Astral Claws", 115, "Astral Claws characters are"), ("Exorcists", 116, "The identity of the Exorcists"), ("Fire Lords", 117, "Battle-Brothers drawn"), ("Minotaurs", 118, "Battle-Brothers drawn from the Minotaurs"),
        ("Star Phantoms", 118, "Battle-Brothers drawn from the Star"), ("Invaders", 119, "Battle-Brothers drawn"))],
}
FIX = [("closequarters", "close-quarters"), ("Killteam", "Kill-team"), ("xenosridden", "xenos-ridden"), ("illtempered", "ill-tempered"), ("inured", "inured"), ("squadmates", "squad-mates"), ("evergreater", "ever-greater"), ("oneon-one", "one-on-one")]
ROLES = re.compile(r"(?<=[.:;)a-z]) ?(?=(?:Bonus (?:Talents?|Skills?|Trait)|Restrictions?|Starting Gear|Implants|Prerequisite|Effects?|Squad Mode Abilities): )")
LABELS = r"Bonus (?:Talents?|Skills?|Trait)|Restrictions?|Starting Gear|Implants|Prerequisite|Effects?|Squad Mode Abilities|Example"
SUCC_LABEL = re.compile(r"(?<=[.!]) (?=(?:[A-Z][\w’-]+)(?:,? (?:of|the|to|in|a|is|Only|Form|[A-Z][\w’-]+)){0,7}: [A-Z])")
OATH = re.compile(r"This Oath may|In addition to having|Prerequisite|Effect|Squad Mode Abilities|angelic mien|rituals of oath")


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("’", "")).strip("-")


def anchor(h):
    return re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")


def curse_link(name):
    """For the insanity page: the Curse of a Chapter, linked."""
    n = CHAPTERS[name]["curse"][0]
    return f"[{n}](../chapters/{slug(name)}.md#{anchor(f'Primarch’s Curse: {n}')})"


# hyphens lost at the end of a line; used by build_dw_rules.py too
HYPHENS = {"Killteam": "Kill-team", "battleprayers": "battle-prayers", "bikemounted": "bike-mounted", "hypnoindoctrination": "hypno-indoctrination", "illfortune": "ill-fortune", "largecalibre": "large-calibre", "lesserknown": "lesser-known",
           "longterm": "long-term", "standardissue": "standard-issue", "wellrounded": "well-rounded", "mindwiped": "mind-wiped", "manmade": "man-made", "outof-Turn": "out-of-Turn", "singlehandedly": "single-handedly", "thatstood": "that stood", "ingame": "in-game", "longdead": "long-dead"}


def hyphens(x):
    return re.sub(r"\b(" + "|".join(HYPHENS) + r")(?=s?\b)", lambda m: HYPHENS[m[1]], x)


def clean(x):
    x = hyphens(x)
    x = x.replace("Skill,, ", "Skill, ").replace("players’s", "player’s")
    for a, b in FIX:
        x = x.replace(a, b)
    return re.sub(r" +", " ", x).strip()


class Books:
    def __init__(self, raw, meta):
        self.rows = {b: paragraphs(raw, meta[b]) for b in (C, R, FF, H)}

    def pick(self, b, page, start):
        n = [x for p, x in self.rows[b] if p == page and x.startswith(start)]
        if len(n) != 1:
            raise SystemExit(f"{b} p. {page}: {start!r} found {len(n)} times")
        return clean(n[0])

    def under(self, b, page, heading, last=None):
        """The paragraphs below a heading, up to the next one."""
        rows = self.rows[b]
        at = [i for i, (p, x) in enumerate(rows) if p == page and x.startswith("#") and heading.lower() in x.lower()]
        if len(at) != 1:
            raise SystemExit(f"{b} p. {page}: heading {heading!r} found {len(at)} times")
        out = []
        for p, x in rows[at[0] + 1:]:
            if x.startswith("#") or p > (last or page):
                break
            out.append(clean(x))
        return out


def joined(xs):
    out = []
    for x in xs:
        if out and not re.search(r"[.!?:”)]$", out[-1]):
            out[-1] += " " + x
        else:
            out.append(x)
    if out and not re.search(r"[.!?”)]$", out[-1]):
        raise SystemExit(f"passage ends in the middle of a sentence: ...{out[-1][-90:]!r}")
    return out


def roles(x):
    return [re.sub(rf"^({LABELS}): ", r"**\1:** ", y.strip()) for y in ROLES.split(x) if y.strip()]


def levels(xs):
    t = re.sub(r" ?(?<![\w-])(Level [123](?: \([^)]*\))?): ?", r"\n\n**\1:** ", "\n\n".join(joined(xs)))
    if [m for m in re.findall(r"\*\*Level (\d)", t)] != ["1", "2", "3"]:
        raise SystemExit(f"Primarch’s Curse without its three levels: {t[:90]!r}")
    return [y.strip() for y in t.split("\n\n") if y.strip()]


def table(rows, die):
    out = [f"| {die} | Past Experience |", "|---|---|"]
    for i, r in enumerate(rows, 1):
        r = re.sub(r'"([^"]*)"', r"“\1”", r)
        m = re.match(r"([^:]{3,50}): ?(.*)$", r)
        out.append(f"| {i} | **{m[1].strip()}:** {m[2]} |")
    return out + [""]


def core_pasts(data, number):
    t = (data / "ocr_tables" / f"{C}.md").read_text()
    m = re.search(rf"(?ms)^## p\d+ \| Table {number}: [^\n]*\n+(.*?)(?=^## |\Z)", t)
    rows = [x for x in m[1].split("\n") if x.startswith("|")]
    if len(rows) != 7:
        raise SystemExit(f"Table {number}: {len(rows) - 2} rows")
    return [re.sub(r"^\| (\d) \| ([^|:*]{3,50}): ?", r"| \1 | **\2:** ", x) for x in rows] + [""]


def brief(x):
    """The benefits for the overview: without page numbers, doubled commas and the remarks in brackets that belong to the rules."""
    x = re.sub(r" \(see page \d+\)", "", x).replace(",,", ",").replace("players’s", "player’s")
    return re.sub(r"(?<![\w–])-(?=\d)", "–", x)


def names(books, b, pages):
    """The d10 table of names; the text layer breaks some names in two."""
    for p, x in books.rows[b]:
        m = re.match(r"1? ?d ?10 (?:Result|Roll) Name (1 .*)$", x) if p in pages else None
        if m:
            found = [y.replace(" ", "") for y in re.split(r" ?\b(?:10|[1-9]) (?=[A-Z])", " " + m[1]) if y.strip()]
            if len(found) != 10:
                raise SystemExit(f"{b} p. {p}: names {found}")
            return p, ["| 1d10 | Name |", "|---|---|", *(f"| {i} | {n} |" for i, n in enumerate(found, 1)), ""]
    return None, []


def ps(xs):
    return [z for y in xs for z in (y, "")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    data = args.manifest.parent
    bk, today = Books(args.raw_dir, meta), datetime.date.today().isoformat()
    pasts = json.loads((data / "chapter_pasts.json").read_text())
    label = lambda b: source_label({"slug": b, "line": "dw"}, meta)  # noqa: E731

    def cite(b, pages):
        pages, spans = sorted(set(pages)), []
        for p in pages:
            if spans and p - spans[-1][1] <= 1:
                spans[-1][1] = p
            else:
                spans.append([p, p])
        return [f"_Source: {label(b)}, p. " + ", ".join(f"{a}–{z}" if z > a else str(a) for a, z in spans) + "_", ""]

    def front(title, s, src, kind="chapter"):
        return ["---", f"title: {json.dumps(title, ensure_ascii=False)}", f"slug: {s}", f"type: {kind}", f"created: {today}", f"updated: {today}", "lines: [dw]", f"tags: [{kind}, line-dw]", "sources:",
                *(f'  - "dw/{b} p{p}"' for b, p in sorted(set(src))), "---", "", f"# {title}", ""]

    def write(s, lines):
        write_page(args.out / "chapters" / f"{s}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).rstrip() + "\n")

    trappings = (args.out / "chapter-trappings" / "chapter-trappings.md").read_text()
    index, additional = [], 0
    for name, c in CHAPTERS.items():
        b, s, src = c["book"], slug(name), []
        links = [("Chapter Advances", f"../alternate-ranks/{s}-chapter-advances-dw.md"), ("Solo and Squad Mode abilities", f"../mode-abilities/{s}-solo-and-squad-mode-abilities-dw.md"), ("psychic powers", f"../psychic-disciplines/{s}-powers.md"),
                 *((r.replace("-", " ").title().replace("Emperors", "Emperor’s"), f"../alternate-ranks/{r}-dw.md") for r in c.get("ranks", []))]
        there = [(t, u) for t, u in links if (args.out / "chapters" / u).resolve().exists()]
        if [t for t, u in links if (t, u) not in there] not in ([], ["psychic powers"]) or f"\n## {name}\n" not in trappings:
            raise SystemExit(f"{name}: pages missing: {set(links) - set(there)}")
        there.insert(3, ("Chapter Trappings", f"../chapter-trappings/chapter-trappings.md#{s}"))
        body = ["**See also:** " + ", ".join(f"[{t}]({u})" for t, u in there), ""]
        dem, dp, ds = c["dem"]
        rules = re.sub(rf"(?i) (?:DEMEANOUR: )?{re.escape(dem.replace('The Promethean', 'the Promethean'))}$", "", bk.pick(b, *c["rules"]))
        body += ["## Characters of the Chapter", "", *ps(roles(rules))]
        body += [f"## Demeanour: {dem}", "", *ps(joined([bk.pick(b, dp, ds)])), "## Combat Doctrine", "", *ps(joined([bk.pick(b, p, x) for p, x in c["doctrine"]]))]
        used = [c["rules"][0], dp, *(p for p, _ in c["doctrine"])]
        body += ["## Pasts", "", "Choose one, or roll 1d5.", ""]
        if isinstance(c["pasts"], tuple):
            body += core_pasts(data, c["pasts"][1])
            used.append(c["pasts"][0])
        else:
            t = pasts[name]
            if (t["book"], t["page"], len(t["rows"])) != (b, c["pasts"], 5):
                raise SystemExit(f"{name}: Pasts {t['book']} p. {t['page']}, {len(t['rows'])} rows")
            body += table(t["rows"], "1d5")
            used.append(c["pasts"])
        curse = c["curse"][0]
        if b == C:
            text = bk.under(C, c["curse"][1], c["curse"][2], 282)
            used += [281, 282] if name == "Space Wolves" else [c["curse"][1]]
        else:
            text = [bk.pick(b, p, x) for p, x in c["curse"][1]]
            used += [p for p, _ in c["curse"][1]]
        block = [f"## Primarch’s Curse: {curse}", "", "When it sets in is described under [Primarch’s Curse](../corruption-and-mutation/insanity.md#primarchs-curse).", "", *ps(levels(text))]
        np, nt = names(bk, b, range(min(used) - 1, max(used[:4]) + 3)) if b != C else (None, [])
        if nt:
            block += ["## Names", "", *nt]
            used.append(np)
        body += block + cite(b, used)
        src += [(b, p) for p in used]
        if c.get("more"):
            t = pasts[name]
            if (t["book"], t["page"]) != c["more"] or len(t["rows"]) != 5:
                raise SystemExit(f"{name}: additional Pasts")
            body += ["## Additional Pasts", "", *table(t["rows"], "1d5"), *cite(*[t["book"], [t["page"]]])]
            src.append(c["more"])
            additional += 1
        if c.get("oath"):
            ob, op, on = c["oath"]
            xs = [x for x in bk.under(ob, op, on) if OATH.match(x)]
            t = [y for x in joined(xs) if x for y in roles(x)] if re.search(r"[.]$", xs[-1]) else [y for x in joined([*xs[:-1], xs[-1] + "."]) for y in roles(x)]
            if sum(y.startswith(("**Prerequisite", "**Effect", "**Squad Mode")) for y in t) != 3:
                raise SystemExit(f"{name}: Oath incomplete: {[y[:40] for y in t]}")
            body += [f"## Oath: {on}" if not on.startswith("Oath") else f"## {on}", "", "How Oaths work is described under [Oath-Taking](../rules/missions.md#oath-taking-dw).", "", *ps(t), *cite(ob, [op])]
            src.append((ob, op))
        if c.get("old"):
            body += [f"## Older rules ({label(R)})", "", f"Rites of Battle came out before Honour the Chapter and treats the {name} as a successor Chapter:", "", *ps(successor(bk.pick(R, *c["old"]))), *cite(R, [c["old"][0]])]
            src.append((R, c["old"][0]))
        write(s, front(name, s, src) + body)
        gain = re.search(r"(?:following benefits|gains): ?(.*?)(?=\. |\.$|$)", rules)
        index.append(f"| [{name}]({s}.md) | {brief(gain[1])} | {dem} | {curse} | {label(b)}, p. {c['rules'][0]} |")

    # Codex Chapters
    t = pasts["Codex Chapters"]
    if len(t["rows"]) != 10:
        raise SystemExit("Codex Chapter Pasts")
    body = ["**See also:** [Codex Chapter Advances](../alternate-ranks/codex-chapter-advances-dw.md), [Solo and Squad Mode abilities](../mode-abilities/codex-solo-and-squad-mode-abilities-dw.md), [Codex powers](../psychic-disciplines/codex-powers.md), [Successor Chapters](successor-chapters.md), [Chapter Creation](../character-creation/chapter-creation-dw.md)", "",
            "## Creating a Codex Deathwatch Space Marine", "", *ps(joined(bk.under(H, 100, "Codex Character Creation Rules"))), *ps(joined(bk.under(H, 100, "CREATING A CODEX DEATHWATCH")))]
    for n, h in ((1, "Generate Characteristics"), (2, "Select Chapter"), (3, "Select Speciality"), (4, ""), (5, "Starting Equipment"), (6, "Giving Characters Life"), (7, "Play Deathwatch")):
        if n == 4:
            body += ["### Stage 4: Movement, Wounds, Fate, and Experience Points", "", bk.pick(H, 100, "STAGE 4:").split(" POINTS ", 1)[1], ""]
        else:
            body += [f"### Stage {n}: {h}", "", *ps(joined([x for x in bk.under(H, 100, f"STAGE {n}:") if not x.startswith("STAGE 4")]))]
    body += ["## Pasts", "", "Roll 1d10.", "", *table(t["rows"], "1d10"), "## Demeanours", "", *ps(bk.under(H, 101, "# DEMEANOURS"))]
    for d in ("Individual", "Aloof", "Aspire to Glory", "True Sons"):
        body += [f"**{d}:** " + " ".join(bk.under(H, 101, f"CODEX DEMEANOUR: {d}")), ""]
    general = [x for p, x in bk.rows[H] if p == 102 and x.startswith("The DEATHWATCH Core Rulebook provides rules for the various")]
    body += ["## Primarch’s Curse: The Strong Are Strongest Alone", "", *ps(general), *ps(levels(["" + bk.pick(H, 102, "The Battle-Brothers of the Adeptus Astartes are the champions"), bk.pick(H, 102, "stretch even the prodigious")])), *cite(H, range(100, 104))]
    write("codex-chapters", front("Codex Chapters", "codex-chapters", [(H, p) for p in range(100, 104)]) + body)

    # smaller successors
    body = ["Successor Chapters with a page of their own: [Crimson Fists](crimson-fists.md), [Flesh Tearers](flesh-tearers.md), [Novamarines](novamarines.md) and the other Chapters of Honour the Chapter; see [Chapters](chapters.md).", "",
            "## Creating a Successor Chapter Character", "", *ps(joined(bk.under(R, 53, "CREATING A SUCCESSOR CHAPTER"))), *cite(R, [53])]
    src = [(R, 53)]
    for prog, rows in SUCCESSORS.items():
        s = slug(prog)
        body += [f"## Successors of the {prog}" if prog != "Codex Chapters" else "## Chapters that use the Codex rules", "", f"Base rules: [{prog}]({s}.md).", ""]
        for n, b, p, start in rows:
            body += [f"### {n}", "", *ps(successor(bk.pick(b, p, start))), *cite(b, [p])]
            src.append((b, p))
    write("successor-chapters", front("Successor Chapters", "successor-chapters", src) + body)

    # Legion of the Damned
    P = lambda p, x: bk.pick(H, p, x)  # noqa: E731
    prof = P(121, "WS BS S T Ag Int")
    m = re.match(r"WS BS S T Ag Int Per WP Fel ((?:\S+ ){9})Movement: † Wounds: \+10 (Skills: .*?)(†Agility, .*)$", prof)
    parts = [re.sub(r"^(Skills|Talents|Traits|Armour|Weapons): ", r"**\1:** ", y) for y in re.split(r"(?<=\.) (?=(?:Talents|Traits|Armour|Weapons): )", m[2].strip())]
    body = [*ps(joined([P(120, "The Legion of the Damned is a mysterious")])), "## The Legion of the Damned in Deathwatch", "", *ps(joined([P(120, "The Legion of the Damned are included")])), "### Prerequisites", "", *ps(joined([P(120, "There is only one prerequisite")])),
            "### Aid Unlooked For", "", *ps(joined([P(120, "The exact manner in which"), P(121, "Master approves the intervention"), P(121, "The Game Master should consider"), P(122, "In addition to the randomly")])),
            "### Profile", "", "| WS | BS | S | T | Ag | Int | Per | WP | Fel |", "|---|---|---|---|---|---|---|---|---|", "| " + " | ".join(m[1].split()) + " |", "", "**Movement:** †", "", "**Wounds:** +10", "", *ps(parts), m[3], "",
            "### Role-Playing a Legion of the Damned Space Marine", "", *ps(joined([P(122, "Taking on the role"), P(122, "body (or at least")])), *cite(H, range(120, 123))]
    write("legion-of-the-damned", front("Legion of the Damned", "legion-of-the-damned", [(H, p) for p in range(120, 123)]) + body)

    small = sorted(f"| [{n}](successor-chapters.md#{anchor(n)}) | [{prog}]({slug(prog)}.md) | {label(b)}, p. {p} |" for prog, rows in SUCCESSORS.items() for n, b, p, _ in rows)
    body = ["The Space Marine Chapters a Battle-Brother of the Deathwatch can come from. How a character is made is described under [Character Creation (DW)](../character-creation/character-creation-dw.md).", "", "## Chapters", "",
            "| Chapter | Benefits | Demeanour | Primarch’s Curse | Source |", "|---|---|---|---|---|", *sorted(index), "",
            "## Successor Chapters", "", f"These {len(small)} smaller Chapters share one page, [Successor Chapters](successor-chapters.md), which also has the rules for creating a successor character.", "",
            "| Chapter | Base rules | Source |", "|---|---|---|", *small, "", "## Other Chapters", "",
            "- [Codex Chapters](codex-chapters.md): rules for a character of any Chapter that follows the Codex Astartes",
            "- [Legion of the Damned](legion-of-the-damned.md): taking over a Legionnaire when a Battle-Brother has died", "- [Chapter Creation](../character-creation/chapter-creation-dw.md): inventing a Chapter"]
    write("chapters", front("Chapters", "chapters", [(b, 1) for b in ()], "index")[:-6] + ["sources:", *(f'  - "dw/{b}"' for b in (C, R, FF, H)), "---", "", "# Chapters", ""] + body)
    print(f"{len(CHAPTERS)} Chapters, {sum(map(len, SUCCESSORS.values()))} smaller successors, {additional} tables of additional Pasts")
    return 0


def successor(x):
    x = re.sub(r" [A-Z’' ]+ ADVENTURE SEEDS?$", "", x).removeprefix("Character Creation: ")
    x = x.replace("presented on page 99", "on [Codex Chapters](codex-chapters.md)")
    first, *rest = SUCC_LABEL.split(x)
    return [y for part in [first, *(re.sub(r"^([^:]{3,60}): ", r"**\1:** ", z) for z in rest)] for y in roles(part)]


if __name__ == "__main__":
    sys.exit(main())
