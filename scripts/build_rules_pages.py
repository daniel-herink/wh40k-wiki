"""build_rules_pages.py -- general rules of the six core rulebooks in entities/rules/, and an index.

SPEC gives, for each page and book, the headings a stretch starts at and stops in front of; everything between them goes on the page. Tables come from
data/rule_tables.json (read_rule_tables.py) and stand where their caption stands; Deathwatch has its tables in the text. --check writes nothing and
prints the outline and every paragraph left out.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import LINE_NAMES, source_label  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import write_page  # noqa: E402

DH1, RT, DW, BC, OW, DH2 = BOOKS = ["dh1-core-rulebook", "rt-corerulebook", "dw-corerulebook", "bc-core-rulebook", "ow-core-rulebook", "dh2-core-rulebook"]
sq = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())                                                              # noqa: E731
# page -> (title, contents, {book: [(page, first heading, page, heading it stops at)]})
SPEC = {
    "tests": ("Tests", "skill and characteristic tests, degrees of success, difficulty, assistance", {
        DH1: [(183, "Tests A", 186, "Using Fate Points")], RT: [(231, "Tests", 234, "The Role of Fate")], DW: [(203, "Tests", 205, "The Role of Fate")],
        BC: [(36, "Tests", 39, "Movement")], OW: [(30, "Tests", 34, "The Role of Fate")], DH2: [(23, "Game Dice", 27, "Dark Heresy in Action")]}),
    "fate-points": ("Fate Points", "using, burning and gaining Fate Points", {
        DH1: [(186, "Using Fate Points", 187, "Investigation")], RT: [(234, "The Role of Fate", 235, "Combat")], DW: [(205, "The Role of Fate", 206, "Movement")],
        OW: [(34, "The Role of Fate", 34, "Movement")], DH2: [(294, "The Role of Fate", 295, "Reinforcement Characters")]}),
    "movement": ("Movement", "movement rates, climbing, jumping, swimming, carrying, lighting, flying, gravity", {
        DH1: [(213, "Movement", 218, None)], RT: [(265, "Movement", 271, "Profit Factor")], DW: [(206, "Movement", 212, "Cohesion")], BC: [(39, "Movement", 45, "Epic Destinies")],
        OW: [(34, "Movement", 40, None)], DH2: [(246, "Movement", 251, None)]}),
    "combat": ("Combat", "rounds and turns, surprise, initiative, kinds of action", {
        DH1: [(187, "Combat", 191, "Actions")], RT: [(235, "Combat", 239, "Action Descriptions")], DW: [(235, "Chapter VIII: Combat", 238, "Action Descriptions")],
        BC: [(233, "Chapter VII: Combat", 235, "Aim")], OW: [(241, "Chapter VIII: Combat", 243, "Aim")], DH2: [(216, "Structured Time", 219, "Aim")]}),
    "combat-actions": ("Combat Actions", "every action a character can take in combat", {
        DH1: [(191, "Actions", 195, "The Attack")], RT: [(239, "Action Descriptions", 245, "The Attack")], DW: [(238, "Action Descriptions", 245, "The Attack")],
        BC: [(235, "Aim", 241, "The Attack")], OW: [(243, "Aim", 250, "The Attack")], DH2: [(219, "Aim", 227, "The Attack")]}),
    "attacks": ("Attacks", "making an attack, hit locations, damage, Righteous Fury and Zealous Hatred, unarmed and two-weapon fighting", {
        DH1: [(195, "The Attack", 199, "Combat Circumstances")], RT: [(245, "The Attack", 247, "Combat Circumstances")], DW: [(245, "The Attack", 247, "Combat Circumstances")],
        BC: [(241, "The Attack", 246, "Combat Circumstances")], OW: [(250, "The Attack", 254, "Combat Circumstances")], DH2: [(227, "The Attack", 230, "Combat Circumstances")]}),
    "combat-circumstances": ("Combat Circumstances", "cover, range, size, darkness, pinning, weapon jams", {
        DH1: [(199, "Combat Circumstances", 201, "Injury")], RT: [(247, "Combat Circumstances", 251, "Injury A")], DW: [(247, "Combat Circumstances", 251, "Injury")],
        BC: [(246, "Combat Circumstances", 248, "Injury")], OW: [(254, "Combat Circumstances", 257, "Injury")], DH2: [(230, "Combat Circumstances", 233, "Injury")]}),
    "injury-and-healing": ("Injury and Healing", "damage, fatigue, conditions, fire, falling, suffocation, healing", {
        DH1: [(201, "Injury", 213, "Movement")], RT: [(251, "Injury A", 264, "Exploration")], DW: [(251, "Injury", 264, None)], BC: [(248, "Injury", 260, None)],
        OW: [(257, "Injury", 270, "Comrades in Combat")], DH2: [(233, "Injury", 246, "Movement")]}),
    "critical-damage": ("Critical Damage", "the critical effect tables: energy, explosive, impact and rending", {b: [] for b in BOOKS}),
    "hordes": ("Hordes", "large groups of enemies", {DW: [(359, "The Tiers of Enemies", 362, None)], BC: [(275, "Using Hordes", 277, "Interaction"), (349, "Hordes", 352, None)]}),
    "comrades": ("Comrades in Combat", "Comrades, cohesion and orders", {OW: [(270, "Comrades in Combat", 273, None)]}),
    "cohesion-and-modes": ("Cohesion, Solo Mode and Squad Mode", "Kill-team Cohesion and how the modes work", {DW: [(212, "Cohesion", 217, "Codex Abilities"), (220, "Squad Mode Abilities", 222, "Attack Patterns")]}),
    "missions": ("Missions", "briefings, oaths, objectives, complications, Requisition, Renown and other rewards", {DW: [(227, "Missions", 234, None), (270, "Rewards: The Mark of Duty", 276, "Interaction")]}),
    "profit-factor-and-acquisition": ("Profit Factor and Acquisition", "Profit Factor, Acquisition and Upkeep Tests, Influence", {RT: [(271, "Profit Factor", 277, "Endeavours")]}),
    "endeavours": ("Endeavours", "Endeavours, Achievement Points and Misfortunes", {RT: [(277, "Endeavours", 286, None)]}),
    "infamy": ("Infamy", "Infamy Points, obtaining items and services, hordes of followers", {BC: [(305, "Infamy", 310, None)]}),
    "logistics": ("Logistics", "Logistics Rating and Tests", {OW: [(162, "Regimental Logistics", 164, "Standard Regimental Guardsman Kit")]}),
    "requisition": ("Requisition", "availability, craftsmanship, damaged items and the Requisition test", {DH2: [(141, "Availability and Influence", 144, None)]}),
    "influence-and-subtlety": ("Influence and Subtlety", "gaining, losing and using Influence and Subtlety", {DH2: [(269, "Influence and Subtlety", 278, "Social Interaction")]}),
    "exploration-and-investigation": ("Exploration and Investigation", "Exploration Challenges, investigations, clues and leads", {
        DH1: [(187, "Investigation", 187, "Combat")], RT: [(264, "Exploration", 265, "Movement")], DH2: [(281, "Investigation", 286, "Fear, Madness, and Damnation")]}),
    "interaction": ("Interaction", "Interaction Skills, disposition, personalities", {DW: [(276, "Interaction", 277, "Fear and Damnation")], BC: [(277, "Interaction", 278, "Terror and Madness")], DH2: [(278, "Social Interaction", 281, "Investigation")]}),
    "narrative-time": ("Narrative Time and Encounters", "encounters, travel, downtime, starvation", {DH2: [(265, "Narrative Time", 269, "Influence and Subtlety")]}),
    "reinforcement-characters": ("Reinforcement Characters", "calling in powerful allies", {DH2: [(295, "Reinforcement Characters", 296, None)]}),
}
GARBLED = {"estS T": "Tests", "OF ATE F": "The Role of Fate", "OVEMENT M": "Movement", "IFTING L": "Moving and Lifting", "IGHTING L": "Lighting", "LYING F": "Flying", "OMBAT C": "Combat", "InINitITiIaAtTIiVvEe Actions": "Initiative",
           "NJURY I": "Injury", "NVESTIGATION I": "Investigation", "Injury A": "Injury", "Critical Damage CRITICAL DAMAGE": "Critical Damage", "Special Image SPECIAL DAMAGE": "Special Damage", "Other Actions The Attack": "Other Actions", "CONDITIONS AND SPECIAL": "Conditions and Special Damage", "FOR OTHERS": "Obtaining Items and Services for Others", "Low": "Low Altitude", "High": "High Altitude", "Hovering": "Hovering Altitude"}
SMALL = {"of", "and", "the", "in", "to", "a", "an", "for", "or", "on", "with", "from", "into", "as", "by", "at", "is", "it", "vs", "vs."}


def name_of(h):
    """Headings set in small capitals come out with letters in random case, those of DH1 with letters out of order."""
    if h in GARBLED:
        return GARBLED[h]
    w = re.sub(r"(?i)^chapter [ivx]+: ", "", h).lower().split()
    h = " ".join(x if x in SMALL and i else re.sub(r"[a-z]", lambda m: m[0].upper(), x, count=1) for i, x in enumerate(w))
    h = re.sub(r"(?<=[-—/(])[a-z]", lambda m: m[0].upper(), h)
    return re.sub(r"\b(Npcs?|Gm)\b", lambda m: m[0].upper().replace("S", "s"), h)


def md(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(r) + " |" for r in rows), ""]


def table_md(num, t):
    out = [f"**Table {num.replace('-', '–')}: {t['title']}**", ""]
    for sub, head, rows in t["parts"]:
        out += ([f"_{sub}_", ""] if sub else []) + md(head, rows)
    return out + [y for x in t["notes"] for y in (x, "")]


def unrolled(x):
    """A table printed on one line -> its lines, by the number of columns; cells may be empty."""
    n = re.search(r"\|((?: ?-{3,} ?\|)+)", x)[1].count("|")
    c = [y.strip() for y in x.strip().split("|")][1:]
    out = ["| " + " | ".join(c[i:i + n]) + " |" for i in range(0, len(c) - 1, n + 1)]
    if any(len(c[i:i + n]) != n for i in range(0, len(c) - 1, n + 1)):
        raise SystemExit(f"table does not divide by {n} columns: {x[:80]}")
    out[1] = "|" + "---|" * n
    return out


def stretch(rows, book, a, first, z, stop):
    """[(page, level, heading, paragraphs)] from the first heading to the stop."""
    at = [i for i, (p, x) in enumerate(rows) if p == a and x.startswith("#") and sq(x) == sq(first)]
    if not at:
        raise SystemExit(f"{book} p. {a}: no heading {first!r}: {[x for p, x in rows if p == a and x.startswith('#')]}")
    out = []
    for i in range(at[0], len(rows)):
        p, x = rows[i]
        if p > z or p == z and (stop is None or i > at[0] and x.startswith("#") and sq(x) == sq(stop)):
            return out
        if x.startswith("#"):
            out.append((p, len(x) - len(x.lstrip("#")), x.lstrip("# "), []))
        else:
            out[-1][3].append((p, x))
    return out


# Repairs of the text layer; each has to fit exactly once, or the build stops.
# head: (book, page, words to take out, title, first words of the paragraph the heading goes in front of)
HEAD = [
    (DH1, 193, "Stand/Mount (Half Action) ", "Stand/Mount (Half Action)", "You can get up if currently"), (DH1, 193, " Tactical Advance (Full Action)", "Tactical Advance (Full Action)", "You can move up to your Full Move rate"),
    (DH1, 193, " Dodge", "Dodge (Reaction)", "Dodge is a Basic Skill"), (DH1, 194, "Dodging Auto-Fire and Area Effect Attacks", "Dodging Auto-Fire and Area Effect Attacks", "Some attacks are more difficult to Dodge"),
    (DH1, 194, " Focus Power (Varies)", "Focus Power (Varies)", "This Action is used to manifest"), (DH1, 197, "Being Pinned ", "Being Pinned", "A Pinned character may only"), (DH1, 214, "Forced Marching", "Forced Marching", "There’s nothing stopping"),
    (DH2, 217, "steP 6: enCounter ends", "Step 6: Encounter Ends", "Continue to repeat Steps 4 and 5"), (DH2, 219, "aCtion desCriPtions ", "Action Descriptions", "These actions provide players"),
    (DH2, 221, "evading auto-fire, multiPle attaCks, and area effeCt attaCks ", "Evading Auto-Fire, Multiple Attacks, and Area Effect Attacks", "Some attacks—such as those made with"),
    (BC, 238, " LEAVING MELEE", "Leaving Melee", "If a character is engaged in melee with one or more"), (OW, 245, " LEAVING MELEE", "Leaving Melee", "If a character is engaged in melee with one or more"),
    (BC, 308, ": THE PERILS OF DEPENDENCE", "The Perils of Dependence", "When a Heretic makes an Infamy Test to obtain"),
    (OW, 271, " FEAR TESTS", "Fear Tests", "Comrades do not take Fear Tests"), (OW, 271, " PINNING TESTS", "Pinning Tests", "Comrades do not take Pinning Tests"),
    (OW, 271, " INSANITY AND CORRUPTION", "Insanity and Corruption", "Comrades do not track Insanity"), (OW, 271, " OTHER CIRCUMSTANCES", "Other Circumstances", "Many circumstances concerning a Comrade"),
]
# move: (book, page, first words of the first and of the last paragraph to move, page, first words of the paragraph they go behind)
MOVE = [
    (DH1, 200, "two to one, your Weapon Skill", "two to one, your Weapon Skill", 199, "You have an advantage when you and your allies"), (DH1, 211, "breath for a number of minutes", "Shawnmaker has a TB of 3 and 9 Wounds", 211, "There are many ways to suffocate"),
    (RT, 240, "to make the test. If the test succeeds", "to make the test. If the test succeeds", 239, "Type: Reaction Subtype: Movement Dodge"), (RT, 277, "an Opposed Test (see page 232). The GM", "an Opposed Test (see page 232). The GM", 277, "An Influence Test is a way"),
    (DW, 233, "orbit or behind the lines. The GM", "orbit or behind the lines. The GM", 232, "@FRIENDLY FIRE"),
    (DW, 232, "is required, the GM can roll", "is required, the GM can roll", 232, "No Mission goes according"),
    (BC, 238, "must do on his Turn is declare Grapple", "must do on his Turn is declare Grapple", 237, "Type: Half or Full Action Subtype: Attack, Melee This action is only used"),
    (BC, 242, "the attack is possible, follow", "the attack is possible, follow", 241, "The most common Action in combat"), (BC, 351, "axe (1d10+5) and, therefore", "axe (1d10+5) and, therefore", 351, "Any attack from a Horde that hits"),
    (BC, 308, "topic. This does not grant", "topic. This does not grant", 308, "Heretics may well find"), (BC, 309, "Alternatively, he can choose to decrease", "Alternatively, he can choose to decrease", 308, "The third way Heretics use Infamy"),
    (BC, 309, "If, however, a Heretic is killed", "If, however, a Heretic is killed", 309, "Alternatively, he can choose to decrease"),
    (OW, 271, "Comrades do not take Fear Tests", "Many circumstances concerning", 271, "The following are special situations"), (DH2, 270, "certain doom, or even sentencing", "certain doom, or even sentencing", 269, "Unlike other characteristics, players cannot"),
]
# text: (book, page, pattern, replacement); an empty paragraph goes
TEXT = [
    (DH1, 186, r"^th — Catechism of the Founding, Gunmetallicus 104\. A$", ""), (DH1, 191, r"^Each Location Second Third Fourth Fifth Additional Hit$", ""), (DH1, 211, r" ?Distance Fallen Damage .*$", ""),
    (RT, 251, r"^natural consequence", "A natural consequence"), (OW, 30, r"^he Test is the basic mechanic by which success or failure is Tdetermined", "The Test is the basic mechanic by which success or failure is determined"),
    (DH2, 278, r"^ierce warriors", "Fierce warriors"), (DH2, 276, r"^SKILL TEST SKILL TEST RESULT$", ""),
    (BC, 309, r"^Purchasing the services of a cruiser for a year\. Near Unique Gaining.*$", ""),
    (DW, 361, r"^#+ WS BS S T Ag Int Per WP Fel$", "| WS | BS | S | T | Ag | Int | Per | WP | Fel | |---|---|---|---|---|---|---|---|---| | 35 | 25 | 30 | 30 | 30 | 20 | 30 | 40 | 20 |"), (DW, 361, r"^35 25 30 30 30 20 30 40 20$", ""),
]
SCATTER = {DH1: 197, RT: 249, DW: 249, BC: 247, OW: 256, DH2: 231}      # page of the scatter diagram; positions from the page images
SUBTYPE = r"(?:Attack|Concentration|Melee|Movement|Miscellaneous|Ranged|Varies(?: by Power)?|or|and|\((?:Dodge|Parry)\))"


def repaired(rows, book):
    rows = [(p, re.sub(r"^st (.*?\b41) (?=[Mm]illennium)", r"\1st ", x)) for p, x in rows]

    def at(page, start, what):
        n = [i for i, (p, x) in enumerate(rows) if p in (page, page + 1) and x.startswith(start)]
        if len(n) != 1:
            raise SystemExit(f"{book} p. {page}: {what}: {start!r} found {len(n)} times")
        return n[0]
    for b, page, rx, new in TEXT:
        if b == book:
            n = [i for i, (p, x) in enumerate(rows) if p == page and re.search(rx, x)]
            if len(n) != 1:
                raise SystemExit(f"{book} p. {page}: {rx!r} found {len(n)} times")
            rows[n[0]] = (page, re.sub(rx, new.replace("\\", r"\\"), rows[n[0]][1]))
    for b, page, first, last, to, behind in MOVE:
        if b == book:
            i, j = at(page, first, "move"), at(page, last, "move")
            part = rows[i:j + 1]
            del rows[i:j + 1]
            if behind[0] == "@":                             # behind the last paragraph under this heading
                k = next(i for i, (p, x) in enumerate(rows) if p == to and x.lstrip("# ") == behind[1:])
                while not rows[k + 1][1].startswith("#"):
                    k += 1
            else:
                k = at(to, behind, "move behind")
            rows[k + 1:k + 1] = part
    for b, page, words, title, before in HEAD:
        if b == book:
            n = [i for i, (p, x) in enumerate(rows) if p == page and not x.startswith("#") and (x == words or words[0] == " " and x.endswith("." + words) or words[-1] == " " and x.startswith(words) or words[0] == ":" and x.endswith(words))]
            if len(n) != 1:
                raise SystemExit(f"{book} p. {page}: heading {words!r} found {len(n)} times")
            x = rows[n[0]][1]
            rows[n[0]] = (page, "" if x == words else x[len(words):] if words[-1] == " " else x[:-len(words)] + (":" if words[0] == ":" else ""))
            k = at(page, before, "heading in front of")
            rows.insert(k, (rows[k][0], "#### " + title))
    page, k = SCATTER[book], None
    for i, (p, x) in enumerate(rows):
        if p in (page - 1, page) and x.startswith("Sometimes, when flinging"):
            k = i
        if p == page:
            if re.fullmatch(r"(?i)#* ?(?:target|scatter diagram)|[\d –-]+(?: Scatter Diagram)?", x):
                rows[i] = (p, "")
    if k is None:
        raise SystemExit(f"{book} p. {page}: no text on scattering")
    rows.insert(k + 1, (page, f"| Scatter Diagram | | | |---|---|---| | 1 | 2 | 3 | | 4 | **Target** | 5 | | 6–7 | 8 | {'9–10' if book == DH2 else '9–0'} |"))
    if book == DH1:
        rows.insert(at(211, "Characters can fall off things", "table") + 1, (211, "Table 7-27: Falling Damage"))
    return [(p, x) for p, x in rows if x]


CRITICAL = {DH1: (203, 210), RT: (253, 260), DW: (253, 260), BC: (249, 256), OW: (259, 266), DH2: (235, 242)}      # pages with nothing but the critical effect tables
CAP = re.compile(r"(?:#+ )?Table (\d+)\s*[–—-]\s*(\d+)\b")
QUOTE = re.compile(r"[–—] ?[A-Z][^.]{3,120}\.?(?: [A-Z])?$|[“\"][^”]*”?(?: [–—].*)?$")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    text = {b: repaired(paragraphs(args.raw_dir, meta[b]), b) for b in BOOKS}
    tables = json.loads((args.manifest.parent / "rule_tables.json").read_text())
    today, folder, used, pages, left = datetime.date.today().isoformat(), args.out / "rules", {k for k, t in tables.items() if t["title"] == "Combat Actions"}, {}, []
    words = {}                                               # (book, page) -> words of its tables
    for k, t in tables.items():
        b = k.split()[0]
        words.setdefault((b, t["page"]), set()).update(re.findall(r"\w+", " ".join([t["title"], "table roll effect hit first second third fourth fifth each additional", *(c for _, h, rs in t["parts"] for r in [h, *rs] for c in r), *t["notes"]]).lower()))
    for slug, (title, _, spec) in SPEC.items():
        body, src, lines = [], [], []
        for b in BOOKS:
            if b not in spec:
                continue
            tag, seen = meta[b]["line"].upper(), []
            lines.append(meta[b]["line"])
            body += [f"## {LINE_NAMES[meta[b]['line']]}", ""]
            if slug == "critical-damage":
                for k, t in tables.items():
                    if k.startswith(b + " ") and "Critical Effects" in t["title"]:
                        used.add(k)
                        seen.append(t["page"])
                        body += [f"### {t['title']} ({tag})", ""] + table_md(k.split()[1], t)
                if b == DW:
                    for i, (p, x) in enumerate(text[b]):
                        if 252 <= p <= 261 and re.match(r"(?:#+ )?Table 8[–-]\d+: .*Critical", x):
                            tab = next(y for _, y in text[b][i + 1:i + 6] if y.startswith("|"))
                            seen.append(p)
                            body += [f"### {x.split(': ', 1)[1]} ({tag})", "", f"**{x.lstrip('# ')}**", "", *unrolled(tab), ""]
            if slug == "combat-actions":                      # the table in front; its caption stands in the middle of an action, or in the part before
                k = next((k for k, t in tables.items() if k.startswith(b + " ") and t["title"] == "Combat Actions"), None)
                body += [f"### Combat Actions Table ({tag})", ""]
                if k:
                    body += table_md(k.split()[1], tables[k])
                    seen.append(tables[k]["page"])
                else:
                    i = next(i for i, (p, x) in enumerate(text[b]) if re.match(r"(?:#+ )?Table 8[–-]1: Combat Actions", x))
                    tab = next(y for _, y in text[b][i + 1:i + 8] if y.startswith("| Action"))
                    body += ["**Table 8–1: Combat Actions**", "", *unrolled(tab), ""]
                    seen.append(text[b][i][0])
            for a, first, z, stop in spec[b]:
                example = False
                for p, level, h, xs in stretch(text[b], b, a, first, z, stop):
                    keep, tabs = [], []
                    if m := CAP.match(h):
                        tabs.append(f"{b} {m[1]}-{m[2]}")
                    for q, x in xs:
                        if CRITICAL[b][0] <= q <= CRITICAL[b][1]:
                            continue
                        if m := CAP.match(x):
                            tabs.append(f"{b} {m[1]}-{m[2]}")
                            if b == DW and not re.search("Critical Effects|: Combat Actions", x):
                                keep.append("**" + re.sub(r"(?<=\d)-(?=\d)", "–", x) + "**")
                            continue
                        if x.startswith("|"):
                            if "Critical Damage |" not in x[:40] and not (b == DW and x.startswith("| Action | Type | Subtype")):
                                keep.append(x)
                            continue
                        w = re.findall(r"\w+", x.lower())
                        if w and (b, q) in words and sum(y in words[b, q] for y in w) >= 0.97 * len(w) and not re.search(r"[a-z]{3}\. [A-Z].*[a-z]\.$", x) or QUOTE.fullmatch(x) or len(x) < 4:
                            left.append((b[:3], q, x))
                            continue
                        keep.append(x)
                        seen.append(q)
                    keep = [re.sub(rf"^Type: (.+?) (Subtypes?): ((?:{SUBTYPE}[,/]? ?)+)(?=[A-Z])", lambda m: f"**Type:** {m[1]}<br>**{m[2]}:** {m[3].strip()}\n\n", x) for x in keep]
                    if sq(h) == "example":
                        keep = [("**Example:** " if i == 0 else "") + x for i, x in enumerate(mended(keep))]
                        body += [y for x in keep for y in (*(unrolled(x) if x.startswith("|") else [x]), "")]
                    else:
                        keep = mended(keep)
                        if keep or [k for k in tabs if k in tables and k not in used and "Critical Effects" not in tables[k]["title"]]:
                            if not CAP.match(h):
                                body += [f"{'###' if level < 4 else '####'} {name_of(h)} ({tag})", ""]
                            for x in keep:
                                body += [*(unrolled(x) if x.startswith("|") else [x]), ""]
                    for k in tabs:
                        if k in tables and k not in used and "Critical Effects" not in tables[k]["title"]:
                            used.add(k)
                            seen.append(tables[k]["page"])
                            body += table_md(k.split()[1], tables[k])
            if not seen:
                raise SystemExit(f"{slug}: nothing from {b}")
            lo, hi = min(seen), max(seen)
            body += [f"_Source: {source_label({'slug': b, 'line': meta[b]['line']}, meta)}, p. {lo}" + (f"–{hi}" if hi > lo else "") + "_", ""]
            src += [f'  - "{meta[b]["line"]}/{b} p{p}"' for p in sorted(set(seen))]
        pages[slug] = "\n".join(["---", f"title: {json.dumps(title)}", f"slug: {slug}", "type: rules", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", f"tags: [rules, {', '.join('line-' + x for x in lines)}]",
                                 "sources:", *src, "---", "", f"# {title}", "", *body])
    lines = [meta[b]["line"] for b in BOOKS]
    index = md(["Page", "Game lines", "Contents"], [[f"[{t}]({s}.md)", ", ".join(meta[b]["line"].upper() for b in BOOKS if b in sp), c] for s, (t, c, sp) in SPEC.items()])
    pages["rules"] = "\n".join(["---", 'title: "General Rules"', "slug: rules", "type: index", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", "tags: [rules, index]", "sources:", *(f'  - "{meta[b]["line"]}/{b}"' for b in BOOKS), "---", "",
                                "# General Rules", "", *index])
    if args.check:
        for s, t in pages.items():
            print(f"\n## {s} {len(t)} | " + " | ".join(re.findall(r"(?m)^#{2,4} (.+)$", t)))
        print("\nTABLES WITHOUT A PLACE", sorted(set(tables) - used))
        print("\nLEFT OUT", *left, sep="\n")
    else:
        for s, t in pages.items():
            write_page(folder / f"{s}.md", re.sub(r"\n{3,}", "\n\n", t).rstrip() + "\n")
    print(f"{len(pages)} pages of general rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
