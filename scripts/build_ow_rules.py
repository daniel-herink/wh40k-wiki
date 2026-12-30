"""build_ow_rules.py -- further rules of Only War: Orders, Formations, medals in entities/rules/, variant equipment patterns in entities/gear/, and additions to pages of other
scripts (ADD), so it runs after those. The page on mounts comes from build_vehicle_pages.py with the rules of Black Crusade; the Only War part is added here.

SPEC and ADD work as in build_dw_rules.py: a stretch is (book, page, first heading, page, heading to stop at); "-" in front of the first heading leaves that heading out.
Tables come from data/ow_tables.json. Every repair (TEXT, BLOCK, MOVE) has to fit exactly once, or the build stops. --check writes the pages to another folder and prints
outline and leftovers.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_chapter_pages import anchor  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_dark_arts import labelled  # noqa: E402
from build_dh1_rules import add  # noqa: E402
from build_dw_rules import CASE, cited, heading, repaired, section  # noqa: E402
from build_item_pages import LINE_NAMES  # noqa: E402
from build_rt_rules import PAGE_END as END  # noqa: E402
from build_rt_rules import with_sources  # noqa: E402
from build_rules_pages import md, sq  # noqa: E402
from page_io import write_page  # noqa: E402

C, H, S, E, G, D2 = "ow-core-rulebook", "ow-hammer-of-the-emperor", "ow-shield-of-humanity", "ow-enemies-of-the-imperium", "ow-game-master-s-kit", "dh2-core-rulebook"
BOOKS = [C, H, S, E, G, D2]
SHORT = {"dh1": "DH1", "rt": "RT", "dw": "DW", "bc": "BC", "ow": "OW", "dh2": "DH2"}
ORDERS = "orders"                                             # stands for the table of all Orders
MOUNTS = ["Aethexe", "Grox", "Horse", "Krieg Death Rider Horse", "Marru", "Mukaali", "Ucernox", "Ursir", "Venumex"]
TRAITS = ["Bred for War", "Enduring", "Irritable", "Loyal", "Paralytic Venom", "Placid", "Skittish", "Terrain Master", "Wiry"]
SPEC = {
    "orders": ("rules", "Orders", "Basic, Veteran, Sweeping and Attack Orders; Orders for Enginseers, Priests, Ogryns, Ratlings and Servitors", [
        "How Comrades act and which Generic Orders everyone has is on [Comrades](comrades.md).", ORDERS, (H, 107, "New Orders", 111, None), (S, 111, "Orders by Training", 119, "New Comrades")]),
    "formations": ("rules", "Formations", "enemy squads that act as one unit, their Commands and those of five factions", [(E, 125, "-Formations", 136, None)]),
    "medals-and-honours": ("rules", "Medals and Honours", "Imperial and campaign honours, Kill Markers, regimental awards and their Squad bonuses", [
        (C, 295, "-MEDALS AND HONOURS", 297, None), (E, 136, "COMMENDATIONS", 136, "Veteran"), (E, 140, "Medals and Honours of the Front", 145, None)]),
    "variant-equipment-patterns": ("gear", "Variant Equipment Patterns", "", [(H, 128, "-Variant Equipment Patterns", 133, None)]),
}
INDEX = {s: (t, c) for s, (f, t, c, _) in SPEC.items() if f == "rules"}
SEE = {
    "orders": "[Comrades](comrades.md), [Combat Actions](combat-actions.md)",
    "formations": "[Hordes](hordes.md), [Orks](../creature-categories/orks.md), [Dark Eldar](../creature-categories/dark-eldar.md), [Chaos](../creature-categories/chaos.md)",
    "medals-and-honours": "[Missions](missions.md), [Logistics](logistics.md), [Renown and Honours](renown-and-honours.md)",
    "variant-equipment-patterns": "[Weapon Upgrades](weapon-upgrades.md), [Craftsmanship](../qualities/craftsmanship.md), [Logistics](../rules/logistics.md)",
}
CASE["Bring it Down!"] = "Bring It Down!"
DH2_PART = r"\n## Dark Heresy \(2nd ed\.\)\n"
# additions: (page, item, what they stand in front of, heading of the addition, level of the headings in it, stretches)
ADD = [
    ("vehicle-rules/mounts-and-mounted-combat", None, END, "## Only War", 3, [
        (H, 133, "Mounted Combat", 138, "MOUNT TRAITS"), (H, 143, "CREATING NEW MOUNTS", 144, None),
        "**Mounts with a page:** " + ", ".join(f"[{m}](../creatures/{anchor(m)}.md)" for m in MOUNTS), "**Traits of Mounts:** " + ", ".join(f"[{t}](../traits/{anchor(t)}.md)" for t in TRAITS)]),
    ("rules/comrades", None, END, "### Creating a Comrade (OW)", 3, [(C, 111, "-CREATING A COMRADE", 112, None)]),
    ("rules/comrades", None, END, "### New Comrades (OW)", 3, [(S, 119, "-New Comrades", 126, "Extended")]),
    ("rules/logistics", None, END, "### Mission Assignment Gear (OW)", 4, [(C, 166, "-MISSION ASSIGNMENT GEAR", 167, "EQUIPMENT CRAFTSMANSHIP")]),
    ("rules/logistics", None, END, "### Command Structure (OW)", 4, [(G, 29, "-Command Structure", 32, None)]),
    ("rules/missions", None, END, "## Only War", 3, [(C, 297, "-Missions", 300, None)]),
    ("rules/mass-combat", None, END, "## Only War", 3, [(C, 302, "RUNNING MASSIVE BATTLES", 304, None)]),
    ("rules/conversion-between-game-lines", None, END, "## Only War", 3, [(C, 311, "Using Only War with Other Games", 314, None)]),
    ("gear/other-gear", "Integrated Weapon Components", None, "### Rules for Integrated Weapons (OW)", 4, [(S, 126, "-Integrated Weapons Rules", 127, None)]),
    ("creature-categories/orks", None, DH2_PART, "### Ork Clans", 4, [(E, 61, "-Ork Clans", 68, None)]),
    ("creature-categories/chaos", None, DH2_PART, "### Marks of Chaos for Enemies", 4, [
        "These Marks are for the enemies of an Only War campaign. For player characters see [Gifts of the Gods](../corruption-and-mutation/gifts-of-the-gods.md) and [Advancement (BC)](../character-creation/advancement-bc.md#marks-of-chaos).",
        (E, 121, "-MARKS OF CHAOS", 123, "CHAOS REWARDS")]),
    ("creature-categories/chaos", None, DH2_PART, "### Chaos Rewards for Enemies", 4, [(E, 123, "-CHAOS REWARDS", 124, None)]),
    ("skills/crafting", None, END, "## Only War", 3, [(C, 116, "-CRAFTING", 117, None)]),
    ("skills/crafting", None, END, "## Dark Heresy (2nd ed.)", 3, [(D2, 98, "-Crafting", 99, None)]),
]
FORMATIONS = "[Formations](../rules/formations.md) (OW)"
LINKS = {
    "gear/weapon-upgrades": ["[Variant Equipment Patterns](variant-equipment-patterns.md) (OW)"], "rules/logistics": ["[Variant Equipment Patterns](../gear/variant-equipment-patterns.md)"], "skills/crafting": ["[Using Skills](using-skills.md)"],
    "creature-categories/orks": [FORMATIONS], "creature-categories/dark-eldar": [FORMATIONS], "creature-categories/chaos": [FORMATIONS], "creature-categories/tau-empire": [FORMATIONS],
    "creature-categories/outlaws-and-renegades": [FORMATIONS], "rules/hordes": ["[Formations](formations.md) (OW)"], "rules/comrades": ["[Orders](orders.md)"], "rules/missions": ["[Medals and Honours](medals-and-honours.md) (OW)"],
    "corruption-and-mutation/gifts-of-the-gods": ["[Marks of Chaos for enemies](../creature-categories/chaos.md#marks-of-chaos-for-enemies) (OW)"],
    "character-creation/advancement-bc": ["[Marks of Chaos for enemies](../creature-categories/chaos.md#marks-of-chaos-for-enemies) (OW)"],
}
WS = "| WS | BS | S | T | Ag | Int | Per | WP | Fel |⏎|---|---|---|---|---|---|---|---|---|⏎| "
up = lambda b, p, *hs: [(b, p, rf"^#### {re.escape(h)}$", f"## {h}") for h in hs]  # noqa: E731  a heading with others under it
# text: (book, page, pattern, replacement); "\n" cuts, "⏎" is a line break inside a table, an empty paragraph goes
TEXT = [
    (S, 111, r"^## NEW ORDERS$", "## Orders by Training"), (S, 111, r"^#### Sweeping Orders$", ""), (S, 111, r"^Sweeping Orders are usually the purview.*$", ""), (S, 111, r"^Sweeping Orders affect all Comrades.*$", ""),
    *up(E, 129, "Manoeuvre Commands", "Attack Commands"), *up(E, 130, "Tactical Commands", "Allied Formations"), *up(E, 131, "Controlling Formations", "Severan Dominate Commands"), *up(E, 132, "Ork Commands"),
    *up(E, 133, "Dark Eldar Commands"), *up(E, 134, "Kroot Mercenary Commands"), *up(E, 135, "Chaos Warband Commands"),
    *up(C, 295, "IMPERIAL HONOURS"), *up(C, 296, "CAMPAIGN HONOURS", "CREATING REGIMENTAL AWARDS"), (C, 296, r" THE SHIELD OF SACROUS$", "\n#### The Shield of Sacrous"),
    (E, 140, r"^## Medals and Honours of$", "## Medals and Honours of the Front"), (E, 140, r"^## the Front$", ""),
    *up(E, 142, "Against the Severan Rebellion", "Against the Ork Menace"), *up(E, 143, "Against Xenos Designate Eldar", "Against Xenos Designate Kroot"), *up(E, 144, "Assorted Recidivists and Heretics"),
    (H, 128, r"^## Variant Equipment$", "## Variant Equipment Patterns"), (H, 128, r"^## Patterns$", ""),
    (H, 133, r"^## Mounted$", "## Mounted Combat"), (H, 133, r"^## Combat$", ""), (H, 143, r"^WS BS S T Ag Int Per WP Fel$", ""), (H, 143, r"^20 01 30 30 30 10 25 20 10$", WS + "20 | 01 | 30 | 30 | 30 | 10 | 25 | 20 | 10 |"),
    (S, 124, r" For the purpose of carrying out Attack Orders with its main", "\nFor the purpose of carrying out Attack Orders with its main"), (S, 125, r"^### ervitor ern Task.*$", ""),
    (C, 167, r"a case often demolition charges, a case often gas masks", "a case of ten demolition charges, a case of ten gas masks"), (C, 298, r"^THEY KNEW WE WERE COMING\.\.\. ", "#### They Knew We Were Coming...\n"),
    *up(C, 303, "BATTLE EVENTS ARCHETYPES", "VICTORY AND DEFEAT"),
    *((C, 311, rf"^#### {a}$", f"#### {b} in Only War") for a, b in (("DARK HERESY", "Dark Heresy"), ("ROGUE TRADER", "Rogue Trader"), ("DEATHWATCH", "Deathwatch"))), (C, 312, r"^#### BLACK CRUSADE$", "#### Black Crusade in Only War"),
    *((C, 312, rf"^#### {a}$", f"#### Only War in {b}") for a, b in (("DARK HERESY", "Dark Heresy"), ("ROGUE TRADER", "Rogue Trader"), ("DEATHWATCH", "Deathwatch"))), (C, 313, r"^#### BLACK CRUSADE$", "#### Only War in Black Crusade"),
    (S, 126, r"Penetration by \+2\. Upgrading a weapon", "Penetration by +2.\nUpgrading a weapon"),
    (E, 131, r"Ranged Attack,, Overseer", "Ranged Attack, the Overseer"), (E, 65, r"^Deathskulls$", ""), (E, 63, r"handto-hand", "hand-to-hand"), (E, 67, r"selfrespecting", "self-respecting"),
    (C, 116, r"^#### TABLE 4-2: CRAFTING ITEMS$", ""), *((C, 116, rf"^{h}$", f"#### {h}") for h in ("CRAFTING SKILLS", "MATERIALS", "TIME")),
]
# block: (book, page, a heading, how many paragraphs belong to it, page, first words of the row it goes in front of; "" = the end of the page)
BLOCK = [
    (S, 111, "#### Attack Orders", 3, 111, "## ENGINSEER ORDERS"), (S, 122, "#### Praetorian Servitor Chassis", 0, 122, "Minimum Logistics Rating: +20"), (S, 122, "#### Praetorian Servitor Chassis", 3, 122, "#### Servitor Patterns"),
    (E, 61, "#### GM Advice: Using Bad Moons", 3, 62, "## BLOOD AXES"), (E, 65, "#### GM Advice: Using Deathskulls", 3, 65, "## SNAKEBITES"), (E, 66, "#### GM Advice: Using Snakebites", 3, 66, "## GOFFS"),
    (E, 67, "#### GM Advice: Using Goffs", 3, 67, ""), (E, 122, "#### GM Advice: Using the Worshippers of Nurgle", 3, 122, "#### The Mark of Slaanesh"), (D2, 98, "### Crafting", 0, 98, "It is possible—with the right skills"),
]
MOVE = [(S, 122, "Comrades. Certain Servitor Patterns", 122, "+• All Servitor Comrades"), (E, 122, "unending sacrilege", 122, "+Slaanesh is the Prince")]
CARRY = [(E, range(61, 68)), (E, range(121, 123)), (H, range(136, 137))]     # sidebars whose run-in headings stand at the end of the paragraph before
RUN_IN = re.compile(r"(?<=[.!?)]) (Combat Tactics|Strategy|Tactics|Engagement|Thrown|Crushed)$")
TABLE_AT = {
    f"{H} 3-4": "In the same way as Skills and Talents", f"{S} 3-4": "In the same way as Skills and Talents", f"{H} 3-21": "Once the item has been chosen", f"{H} 3-22": "After the requisite rolls", f"{H} 3-28": "Mounts have Toughness Bonuses",
    f"{S} 3-10": "• Ogryn Comrades are extremely", f"{S} 3-11": "• Ratling Comrades are adept", f"{S} 3-12": "• All Servitor Comrades", f"{E} 3-1": "When a champion of Chaos",
    f"{C} 6-3": "When the characters are briefed", f"{C} 9-2": "In order to recognize the best place", f"{C} 9-3": "Coordinating a unit in a pitched", f"{C} 9-11": "Some of the most common mechanical",
    f"{C} 4-2": "Creating an item takes time", f"{D2} 3-2": "Creating an item takes time",
}
BEHIND = {f"{H} 3-22": [f"{H} 3-{n}" for n in range(23, 28)], f"{C} 6-3": [f"{C} 6-4", f"{C} 6-5"], f"{C} 9-11": [f"{C} 9-{n}" for n in (12, 13, 14)]}
ELSEWHERE = {f"{D2} 3-1", "bc-core-rulebook 3-1", f"{C} 4-1"}                                     # tables of build_using_rules.py
SUB = r"(?:Attack|Concentration|Melee|Movement|Ranged)"
SUBS = rf"{SUB}(?:, {SUB})*"
LAB = re.compile(r"(?:^|(?<=[.\w)+!?] ))((?:Minimum Logistics Rating|Default Servitor Directive|(?<!Default )Servitor Directive Advances|Details|Awarded For|Squad Bonus|Appearance|Clan Bonus|Effects?|Prerequisites?|Aptitudes|"
                 r"(?:Skill|Talent|Trait|Weapon Quality|Ranged Attack) Options)): (?=\S)")


def shape(x):
    if x.startswith("|"):
        return [x.replace("⏎", "\n")]
    if m := re.match(rf"Type: (.+?) Subtype: ({SUBS}) (.*)$", x, re.S):
        return [f"**Type:** {m[1]}", f"**Subtype:** {m[2]}", *shape(m[3])]
    if m := re.match(rf"Action: (.+?) Subtype: ({SUBS}) Description: ?(.*)$", x, re.S):
        return [f"**Action:** {m[1]}", f"**Subtype:** {m[2]}", *shape(m[3])]
    if m := re.match(r"Passive (?:Description|Effect):+ ?(.*)$", x, re.S):
        return ["**Action:** Passive", m[1]]
    if m := re.match(r"Type: ([^:]+?)(?: Order: (\w+))?$", x):
        return [f"**Type:** {m[1]}"] + ([f"**Order:** {m[2]}"] if m[2] else [])
    cuts = [m.start() for m in LAB.finditer(x)]
    if cuts and "•" not in x:
        parts = [x[a:z].strip() for a, z in zip([0, *cuts], [*cuts, len(x)])]
        return [z for y in parts if y for z in ([LAB.sub(r"**\1:** ", y, count=1)] if LAB.match(y) else shape(y) if y.startswith("Type: ") else [y])]
    return labelled(x)


def in_order(rows, book, block=None, carry=None):
    """Sidebars go to the end of the section they belong to; run-in headings go to the paragraph they stand over."""
    out = list(rows)
    for b, page, head, n, to, before in BLOCK if block is None else block:
        if b != book:
            continue
        i = [k for k, (p, x) in enumerate(out) if p == page and x == head]
        if len(i) != 1:
            raise SystemExit(f"{book} p. {page}: block {head!r} found {len(i)} times")
        part = out[i[0]:i[0] + n + 1]
        del out[i[0]:i[0] + n + 1]
        k = [k for k, (p, x) in enumerate(out) if p == to and x.startswith(before)]
        if not k or before and len(k) != 1:
            raise SystemExit(f"{book} p. {to}: {before!r} found {len(k)} times")
        at = k[0] if before else k[-1] + 1
        out[at:at] = [(to, x) for _, x in part]
    for b, pages in CARRY if carry is None else carry:
        for k, (p, x) in enumerate(out):
            if b == book and p in pages and (m := RUN_IN.search(x)):
                out[k] = (p, x[:m.start()])
                q, y = out[k + 1]
                out[k + 1] = (q, f"**{m[1]}:** {y}")
    return out


def order_entries(rows, tables):
    """The Orders of both books, from their entries -> [(name, for whom, type, prerequisites, aptitudes, benefit)]"""
    out = []
    for book, a, z in ((H, 108, 110), (S, 111, 119)):
        group = "Everyone"
        text = [(p, x) for p, x in rows[book] if a <= p <= z]
        for i, (p, x) in enumerate(text):
            if x.startswith("## "):
                group = {"ENGINSEER ORDERS": "Enginseers", "PRIEST ORDERS": "Priests", "OGRYN ORDERS": "Ogryns", "RATLING ORDERS": "Ratlings", "SERVITOR DIRECTIVES": "Servitor Comrades"}.get(x[3:], group)
            name = next((n for n in tables[ORDERS][book]["rows"] if x.startswith("#### ") and sq(n) == sq(x)), None)
            if not name:
                continue
            f = {}
            for _, y in text[i + 1:]:
                if y.startswith("#"):
                    break
                if (m := re.match(r"(Type|Prerequisites?|Aptitudes): (.*)$", y)) and m[1][:4] not in f:
                    f[m[1][:4]] = m[2]
            if len(f) != 3:
                raise SystemExit(f"{book} p. {p}: Order {name} has only {list(f)}")
            kind = re.sub(r" ?Order: (\w+)$", "", f["Type"]).replace("Order (", "(").strip()
            sort = m[1] if (m := re.search(r"Order: (\w+)$", f["Type"])) else ""
            kind = f"{sort} {kind}" if sort and sort not in kind else kind
            out.append((name, group, kind.strip("()") if kind.startswith("(") else kind, re.sub(r" \(see page.*?\)", "", f["Prer"]), f["Apti"], tables[ORDERS][book]["rows"][name]))
    n = sum(len(t["rows"]) for t in tables[ORDERS].values())
    if len(out) != n:
        raise SystemExit(f"{len(out)} of {n} Orders: {[k for t in tables[ORDERS].values() for k in t['rows'] if k not in [o[0] for o in out]]}")
    return out


def without_overview(rows, book, tables, entries):
    """Take the pieces of the overview tables of Orders out of the running text."""
    if book not in tables[ORDERS]:
        return rows
    n = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())  # noqa: E731
    known = " ".join(n(" ".join(e[3:4])) for e in entries) + " " + " ".join(n(e[0]) for e in entries) + " " + " ".join(n(e[4].replace(",", "")) for e in entries)
    benefits = " ".join(n(e[5]) for e in entries)
    out = []
    for p, x in rows:
        w = n(x)
        junk = False
        if (book, p) in {(H, 108), *((S, q) for q in range(112, 118))} and len(x) < 200 and not x.startswith("#") and not re.match(r"(Type|Prerequisites?|Aptitudes|Effect|Table)\b", x):
            junk = bool(re.match(r"(?:(?:Basic|Veteran|Sweeping|Attack) )?Order\b(?! is|, )", x)) or w in known or any(w[i:i + 14] in benefits for i in range(max(1, len(w) - 13)) if len(w) > 13) \
                or bool(re.search(r"Fellowship Leadership|Ballistic Skill (?:Tech|Offence|Finesse)|Aptitude 1|^Comrade Player|^Ag 40, Ratling|^Combat Reflexes", x))
        if not junk:
            out.append((p, x))
        else:
            DROPPED.append((book, p, x))
    return out


DROPPED = []


def all_orders(entries):
    rows = [[f"[{n}](#{anchor(heading(n))}-ow)", g, k, p, a, b] for n, g, k, p, a, b in entries]
    return ["### All Orders", "", *md(["Order", "For", "Type", "Prerequisites", "Aptitudes", "Benefit"], rows)]


def written(spec, text, tables, meta, used, left, entries=(), tag=None, base=3, at=None, behind=None, how=None):
    """[stretches and lines of text] -> (lines, source lines); a source line stands behind the last stretch of each book."""
    body, src, run = [], [], []
    plain = {k: {**t, "parts": [("", t["head"], t["rows"])]} for k, t in tables.items() if "rows" in t}
    for i, s in enumerate(spec):
        if s == ORDERS:
            body += all_orders(entries)
            continue
        if isinstance(s, str):
            body += [s, ""]
            continue
        book = s[0]
        line = book.split("-")[0]
        part, seen = section(text[book], s, plain, SHORT[line] if tag is None else tag, used, left, base, TABLE_AT if at is None else at, BEHIND if behind is None else behind, how or shape)
        body += part
        run += seen
        src += [f'  - "{line}/{book} p{p}"' for p in sorted(set(seen))]
        later = next((x for x in spec[i + 1:] if not isinstance(x, str)), None)
        if later is None or later[0] != book:
            body += [cited(book, run, meta, line), ""]
            run = []
    return body, src


def see_also(path, links):
    """Links to pages of this script under the title of a page of another script; not twice."""
    t = path.read_text()
    new = [x for x in links if x not in t]
    if not new:
        return
    if m := re.search(r"(?m)^\*\*See also:\*\* .*$", t):
        t = t[:m.end()].rstrip(".") + ", " + ", ".join(new) + t[m.end():]
    else:
        t = re.sub(r"(?m)^(# .*)$", lambda m: m[1] + "\n\n**See also:** " + ", ".join(new), t, count=1)
    write_page(path, t)


def outline(check, sheets, left):
    check.mkdir(parents=True, exist_ok=True)
    for s, ls in sheets.items():
        t = re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n"
        (check / (s.replace("/", "_") + ".md")).write_text(t)
        print(f"\n## {s} {len(t)} | " + " | ".join(re.findall(r"(?m)^#{2,6} .*", t)))
    print("\nLEFT OUT", *(f"{b} {p} {x[:110]}" for b, p, x in left), sep="\n")


def twice(sheets):
    for s, ls in sheets.items():
        heads = [x for x in ls if x.startswith("#")]
        if more := sorted({x for x in heads if heads.count(x) > 1}):
            print(f"{s}: headings twice: {more}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", type=Path, help="write the pages into this folder instead, and print outline and leftovers")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    tables = json.loads((args.manifest.parent / "ow_tables.json").read_text())
    text = {}
    for b in BOOKS:
        own = {q for bb, q, *_ in TEXT if bb == b}
        rows = repaired(paragraphs(args.raw_dir, meta[b]), b, [t for t in TEXT if t[0] == b], []) if own else paragraphs(args.raw_dir, meta[b])
        text[b] = repaired(in_order(rows, b), b, [], MOVE)
    entries = order_entries(text, tables)
    text = {b: without_overview(rows, b, tables, entries) for b, rows in text.items()}
    today, used, left, pages, blocks = datetime.date.today().isoformat(), [], list(DROPPED), {}, []
    for slug, (folder, title, _, spec) in SPEC.items():
        body, src = written(spec, text, tables, meta, used, left, entries)
        pages[f"{folder}/{slug}"] = ["---", f"title: {json.dumps(title)}", f"slug: {slug}", "type: rules", f"created: {today}", f"updated: {today}", "lines: [ow]", "tags: [rules, line-ow]", "sources:", *dict.fromkeys(src), "---", "",
                                     f"# {title}", "", f"**See also:** {SEE[slug]}", "", f"## {LINE_NAMES['ow']}", "", *body]
    for page, item, front_of, head, base, spec in ADD:
        body, src = written(spec, text, tables, meta, used, left, tag="" if page.startswith("creature") else None, base=base)
        while body and not body[-1]:
            body.pop()
        blocks.append((page, item, front_of, [head, "", *body], src))
    missing = set(tables) - {ORDERS} - ELSEWHERE
    if sorted(used) != sorted(missing):
        raise SystemExit(f"tables without a place, or placed twice: {sorted(missing ^ set(used))} {[k for k in used if used.count(k) > 1]}")
    sheets = {**pages, **{f"add-{p}-{i}": b for i, (p, _, _, b, _) in enumerate(blocks)}}
    twice(sheets)
    if args.check:
        outline(args.check, sheets, left)
    else:
        for s, ls in pages.items():
            write_page(args.out / f"{s}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n")
        for page, item, front_of, b, src in blocks:
            add(args.out / f"{page}.md", item, front_of, b)
            with_sources(args.out / f"{page}.md", src, re.match(r'  - "(\w+)/', src[0])[1])
        for page, links in LINKS.items():
            see_also(args.out / f"{page}.md", links)
    print(f"{len(pages)} pages of further OW rules, {len(blocks)} additions, {len(entries)} Orders, {len(tables) - 1} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
