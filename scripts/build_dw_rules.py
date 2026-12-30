"""build_dw_rules.py -- further rules of Deathwatch: Renown and Honours, support assets, Heroic Legacies, Oaths, followers in entities/rules/, the history of power armour
in entities/armour/, and additions to pages of other scripts (ADD), so it runs after those.

SPEC gives, for each page, the stretches of the books in page order; a line of text between them is printed as it is. A stretch is (book, page, first heading, page, heading
to stop at); "-" in front of the first heading leaves that heading out. Tables come from data/dw_tables.json and stand behind the paragraph named in TABLE_AT; their rows are
taken out of the running text. Every repair (TEXT, MOVE) has to fit exactly once, or the build stops. --check writes nothing and prints outline and leftovers.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_black_crusade import rows_of  # noqa: E402
from build_chapter_pages import CHAPTERS, anchor, hyphens, slug as chapter_slug  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_dark_arts import labelled  # noqa: E402
from build_dh1_rules import add  # noqa: E402
from build_inquisition import in_table  # noqa: E402
from build_item_pages import LINE_NAMES, source_label  # noqa: E402
from build_rt_rules import CAP, DROP, PAGE_END, with_sources  # noqa: E402
from build_rules_pages import QUOTE, md, name_of, sq, stretch  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import write_page  # noqa: E402

C, R, FF, E, J, O, M, N = "dw-corerulebook", "dw-ritesofbattle", "dw-firstfounding", "dw-emperorschosen", "dw-jerichoreach", "dw-outerreach", "dw-markofthexenos", "dw-nemesisincident"
BOOKS = [C, R, FF, E, J, O, M, N]
OATHS, PACKAGES = "oaths", "packages"                         # stand for the list of all Oaths and for the eight Heroic Legacy Packages
SPEC = {
    "renown-and-honours": ("rules", "Renown and Honours", "earning, losing and using Renown; the 12 Honours and new ones", [
        "How Renown opens up equipment is on [Requisition](requisition.md#renown-dw), the Renown for Missions on [Missions](missions.md#renown-rewards-dw).",
        (R, 201, "Renown", 205, "Honours"), (R, 205, "Honours", 213, "Requisition")]),
    "support-assets": ("rules", "Support Assets", "Navy, Guard, Inquisition and Astartes support, bought with Requisition; the assets of the three salients", [
        (R, 215, "-Imperial Assets", 226, "Advanced Solo and Squad Mode"), (J, 32, "Crusade Assets: Acheros Salient", 34, None), (J, 90, "Crusade Assets: Canis Salient", 92, "Canis Salient Campaigns"), (J, 169, "Crusade Assets: Orpheus Salient", 171, "Hive Fleet Dagon")]),
    "heroic-legacies": ("rules", "Heroic Legacies", "Roles, Formations and Manoeuvres for an experienced Kill-team; eight packages", [
        (E, 79, "-Heroic Legacies", 96, "Heroic Legacy Packages"), (E, 96, "Heroic Legacy Packages", 96, "NAME XP COST"), PACKAGES]),
    "oaths": ("rules", "Oaths", "Oaths of the salients and of the Dead Cabal; a list of all Oaths", [
        "How a Kill-team takes an Oath is on [Missions](missions.md#oath-taking-dw).", OATHS,
        (J, 30, "Acheros Oaths", 32, "Crusade Assets: Acheros Salient"), (J, 88, "Canis Oaths", 90, "Crusade Assets: Canis Salient"), (J, 150, "Orpheus Oaths", 152, "Orpheus Salient Campaigns"), (O, 34, "Oaths and Demeanours", 35, "Demeanour: Spectre of Death")]),
    "followers": ("rules", "Followers", "background and frontline followers, creating, improving and replacing them", [(FF, 106, "-Followers", 114, None)]),
    "power-armour-history": ("armour", "Power Armour History", "", [
        "The Marks themselves are on [Astartes Power Armour](astartes-power-armour.md).", (C, 162, "Power Armour History", 163, None),
        (R, 153, "Choosing Your Power Armour", 153, "Going Without a Helmet"), (R, 154, "Further History Tables", 157, None), (R, 153, "Going Without a Helmet", 154, "Further History Tables")]),
}
INDEX = {s: (t, c) for s, (f, t, c, _) in SPEC.items() if f == "rules"}
SEE = {
    "renown-and-honours": "[Requisition](requisition.md), [Missions](missions.md), [Support Assets](support-assets.md)",
    "support-assets": "[Requisition](requisition.md), [Renown and Honours](renown-and-honours.md), [Missions](missions.md)",
    "heroic-legacies": "[Cohesion, Solo Mode and Squad Mode](cohesion-and-modes.md), [Oaths](oaths.md)",
    "oaths": "[Missions](missions.md), [Heroic Legacies](heroic-legacies.md), [Space Marine Chapters](../chapters/chapters.md)",
    "followers": "[Hordes](hordes.md), [Minions](minions.md), [Space Marine Chapters](../chapters/chapters.md)",
    "power-armour-history": "[Astartes Power Armour](astartes-power-armour.md), [Character Creation (DW)](../character-creation/character-creation-dw.md)",
}
BC_PART, END = r"\n## Black Crusade\n", PAGE_END
# additions: (page, what they stand in front of, heading of the addition, level of the headings in it, stretches)
ADD = [
    ("character-creation/character-creation-dw", r"\n### Nature\n", "The table, three further ones and the Marks of armour are on [Power Armour History](../armour/power-armour-history.md).", 3, []),
    ("rules/hordes", BC_PART, "### Advanced Horde Rules (DW)", 4, [(M, 131, "-Using Hordes in Deathwatch", 134, "New Horde Traits")]),
    ("rules/mass-combat", BC_PART, "## Deathwatch", 3, [(M, 138, "Massed Battles", 144, None), (J, 45, "Massed Battles as Settings", 45, "Tactical Displays"), (J, 48, "Large Scale Turning Points", 49, None)]),
    ("rules/requisition", r"\n## Dark Heresy \(2nd ed\.\)\n", "### Requisition in Missions (DW)", 4, [(R, 213, "-Requisition", 215, "Imperial Assets")]),
    ("rules/cohesion-and-modes", END, "### Advanced Solo and Squad Mode (DW)", 4, [(R, 226, "-Advanced Solo and Squad Mode", 228, None)]),
    ("rules/conversion-between-game-lines", BC_PART, "## Deathwatch", 3, [(R, 70, "Joint Operations", 73, "The Compact of Verronus")]),
    ("rules/missions", END, "### Mission Complication: Chapter Mystery (DW)", 4, [(N, 5, "-New Mission Complication: Chapter Mystery", 5, "An Enigma of the Flesh")]),
    ("vehicle-rules/driving-and-vehicle-combat", r"\n## Only War\n", "#### Titan Critical Hit Chart (Table 4-3, DW)", 5, [f"TABLE {R} 4-3"]),
    ("character-creation/demeanours-dw", END, "## Demeanours of the Salients and the Dead Cabal", 3, [
        (J, 23, "Acheros Demeanours", 25, "Acheros Solo Modes"), (J, 81, "Canis Demeanours", 83, "Canis Solo Modes"), (J, 143, "Orpheus Demeanours", 145, "Orpheus Solo Modes"), (O, 35, "Demeanour: Spectre of Death", 36, "Dead Cabal Relics")]),
    ("character-creation/character-creation-dw", r"\n## Stage 4: ", "## Space Marine Abilities", 3, [(C, 37, "-Space Marine Abilities", 38, None)]),
]
# text: (book, page, pattern, replacement); "\n" cuts, "⏎" is a line break inside a table, an empty paragraph goes
WS = "| WS | BS | S | T | Ag | Int | Per | WP | Fel |⏎|---|---|---|---|---|---|---|---|---|⏎| "
TEXT = [
    (FF, 109, r"^#### Ws Bs.*$", ""), (FF, 109, r"^\(10\) \(10\) 50.*$", WS + "50 | — | 50 (10) | 50 (10) | 50 | 20 | 50 | 30 | –– |"), (FF, 109, r"^i$", ""),
    (FF, 112, r"^#### Ws Bs.*$", ""), (FF, 112, r"^25 25 30 30 30 20 40 20 20$", WS + "25 | 25 | 30 | 30 | 30 | 20 | 40 | 20 | 20 |"),
    (R, 72, r"^#### PSYCHIC POWERS IN$", "#### Psychic Powers in Deathwatch and Dark Heresy"), (R, 72, r"^DEATHWATCH AND DARK HERESY$", ""),
    (E, 82, r"^“Strike hard, strike fast.*?litany (?=The following nine)", ""), (J, 90, r"^## Crusade Assets$", "## Crusade Assets: Canis Salient"), (J, 169, r"^## Crusade Assets$", "## Crusade Assets: Orpheus Salient"),
    (J, 32, r"^## Crusade Forces$", "## Crusade Assets: Acheros Salient"), (J, 48, r"^## usInG turnInG POInts$", "## Using Large Scale Turning Points"),
    (R, 154, r"^Table 5– ?12 on page 162 in the.*$", ""), (R, 154, r"^## Power Armour History$", "## Further History Tables"), (R, 221, r"^Th orne Agent Cell 60 —$", ""), (E, 97, r"^veteran Kill-team is one", "A veteran Kill-team is one"),
    (J, 48, r"^## Large Scale Turning Points T$", "## Large Scale Turning Points"), (J, 48, r"^he massive battles", "The massive battles"),
    (J, 48, r" and exAmple helping to secure an Imperial victory\. The GM is", " and helping to secure an Imperial victory.\n**Example:** The GM is"),
    (FF, 110, r" or fewer if he eXaMple wants some of them to have Skill Mastery\. He selects Awareness, One of the GM’s players wants to acquire a Follower for his Concealment, Dodge, Silent Move, and Tracking \+10\. Battle-Brother, a Chapter Serf",
     " or fewer if he wants some of them to have Skill Mastery. He selects Awareness, Concealment, Dodge, Silent Move, and Tracking +10.\nOne of the GM’s players wants to acquire a Follower for his Battle-Brother, a Chapter Serf"),
    (M, 132, r"^in addition to the tactics", "In addition to the tactics"),
    (R, 70, r"^THE FEAST OF BLADES$", ""), (R, 70, r"^Because many of the Imperial Fists Successors.*$", ""),
]
# move: (book, page, first words, page, first words of the paragraph it goes behind; "+": it goes on in the middle of the sentence)
MOVE = [
    (FF, 111, "(which cannot take a Characteristic", 111, "+More than anything else, Traits"),
    (J, 48, "The massive battles that consume", 48, "## Large Scale Turning Points"), (FF, 110, "One of the GM’s players wants", 110, "Though Followers follow the same"),
    (M, 139, "poor quality, or suffering", 139, "+The easiest way for the GM"), (M, 139, "The Kill-team is in the vanguard", 139, "The easiest way for the GM"), (M, 139, "Regardless of the style", 139, "#### eye oF the storM"),
    (M, 141, "When running a combat between", 140, "• Defence is the first digit"), (M, 141, "Using the same example as above", 140, "• Defence is the first digit"), (M, 141, "A Magnitude 30 Horde of Imperial", 140, "• Defence is the first digit"),
    (R, 204, "he is putting into helping them", 204, "+The word of a well respected"), (R, 221, "(ranged or melee) carried by", 220, "+While the Adeptus Astartes and the Deathwatch have"),
]
CASE = {"In the Name of the God-Emperor...": "‘In the Name of the God-Emperor...’"}
TABLE_AT = {
    f"{C} 5-12": "Every suit of power armour is unique",
    f"{R} 3-9": "When generating your Deathwatch character", f"{R} 3-10": "The Deathwatch Rulebook allows you to roll up", f"{R} 5-1": "Renown is typically earned", f"{R} 5-2": "In rare instances, a Battle-Brother",
    f"{R} 5-3": "By far the bulk of the Imperium", f"{R} 5-4": "No other force within the Imperium", f"{R} 5-5": "The Inquisition often works hand", f"{R} 5-6": "The Adeptus Astartes maintains close ties",
    f"{R} 5-7": "Solo Mode abilities are either", f"{J} 1-2": "The Acheros Salient is a particularly", f"{J} 2-2": "The Deathwatch can call upon", f"{J} 3-3": "The Deathwatch seldom work",
    f"{J} 1-1": "When facing the threats of Chaos", f"{J} 2-1": "As Space Marines engage the xenos", f"{J} 3-1": "Hive Fleet Dagon’s advance into",
}
BEHIND = {f"{R} 3-10": [f"{R} 3-11", f"{R} 3-12", f"{R} 3-13"]}      # tables that follow another one
PARTS = r"(?:Cost|Prerequisites?|Effects?|Squad Mode Abilities|Requirements|Cohesion Threshold|Execution Test|Movement|Wounds|Skills|Talents|Traits|Weapons|Armour|Gear|Loyalty)"
BOLD = re.compile(rf"(?:^|(?<=[.\d\w)] ))(?<!special )((?:Starting )?{PARTS}): (?=\S)")
TITLES = [(r"(?i)\bdeathwatch (?=rulebook|core rulebook)", "Deathwatch "), (r"(?i)\bmark of the xenos\b", "Mark of the Xenos")]     # small capitals
KEEP = re.compile(rf"{PARTS}: |\*\*|\| WS")
REVERSED = re.compile(r"”[^“”]*”")                             # The Emperor's Chosen opens quotes with the closing mark
LABELS = {"description": "Description", "benefits": "Benefits"}


def repaired(rows, book, text=None, move=None):
    """The paragraphs of a book after the repairs; build_ow_rules.py gives its own lists."""
    text, move = TEXT if text is None else text, MOVE if move is None else move

    def at(page, start, what):
        n = [i for i, (p, x) in enumerate(rows) if p == page and x.startswith(start)]
        if len(n) != 1:
            raise SystemExit(f"{book} p. {page}: {what}: {start!r} found {len(n)} times")
        return n[0]
    for b, page, rx, new in text:
        if b == book:
            n = [i for i, (p, x) in enumerate(rows) if p == page and re.search(rx, x)]
            if len(n) != 1:
                raise SystemExit(f"{book} p. {page}: {rx!r} found {len(n)} times")
            rows[n[0]:n[0] + 1] = [(page, y.strip()) for y in re.sub(rx, new, rows[n[0]][1]).split("\n") if y.strip()]
    for b, page, first, to, behind in move:
        if b == book:
            _, x = rows.pop(at(page, first, "move"))
            k = at(to, behind.lstrip("+"), "behind")
            if behind[0] == "+":
                rows[k] = (rows[k][0], rows[k][1] + " " + x)
            else:
                rows.insert(k + 1, (page, x))
    out = []
    for p, x in rows:
        for a, new in TITLES:
            x = re.sub(a, new, x)
        out.append((p, hyphens(x)))
    return out


def glued(x, tables, book, page):
    """Text of a table whose cells run together or whose words are cut: nearly all its letters, in pieces of ten, are in one table of the page."""
    n = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    w = n(x)
    for k, t in tables.items():
        if k.split()[0] == book and t["page"] == page and len(w) > 9:
            have = n(" ".join([t["title"], *t["head"], *(c for r in t["rows"] for c in r), *t["notes"]]))
            pieces = [w[i:i + 10] for i in range(0, len(w) - 9, 10)]
            if sum(y in have for y in pieces) >= 0.6 * len(pieces):
                return True
    return False


def heading(h):
    h = re.sub(r"(?<=\d)Xp\b", " XP", name_of(h.replace("’S", "’s")))
    h = re.sub(r"(?<=: )[a-z]", lambda m: m[0].upper(), h)
    return CASE.get(h.strip("‘’"), h)


def paragraph(x):
    if x.startswith("|"):
        return [x.replace("⏎", "\n")]
    if m := re.match(r"Activation Test: (.*?Tests?(?:††)?\.) (?=\S)", x):
        return [f"**Activation Test:** {m[1]}", *paragraph(x[m.end():])]
    cuts = [m.start() for m in BOLD.finditer(x)]
    if cuts and "•" not in x:
        parts = [x[a:z].strip() for a, z in zip([0, *cuts], [*cuts, len(x)])]
        return [BOLD.sub(r"**\1:** ", y, count=1) if BOLD.match(y) else y for y in parts if y]
    return labelled(x)


def shown_table(key, t, used):
    used.append(key)
    out = [f"**Table {key.split()[1].replace('-', '–')}: {t['title']}**", "", *md(t["head"], t["rows"]), *(y for x in t["notes"] for y in (x, ""))]
    return out


def section(rows, spec, tables, tag, used, left, base, at=None, behind=None, shape=None):
    book, a, first, z, stop = spec
    at, behind, shape = TABLE_AT if at is None else at, BEHIND if behind is None else behind, shape or paragraph
    bare, first = first.startswith("-"), first.lstrip("-")
    suffix, body, seen, parts = f" ({tag})" if tag else "", [], [], []
    for p, level, h, xs in stretch(rows, book, a, first, z, stop):
        s = sq(h)
        if parts and CAP.match(h):
            left.append((book, p, h))
            parts[-1][3].extend(xs)
        elif parts and (s == "example" or s in LABELS):
            label = LABELS.get(s, "Example")
            parts[-1][3].extend([(q, (f"**{label}:** " if i == 0 else "") + x) for i, (q, x) in enumerate(xs)])
        else:
            parts.append([p, level, h, list(xs)])
    top = parts[0][1]
    deeper = 0 if bare and all(level > 2 for _, level, _, _ in parts[1:]) else 1
    for n, (p, level, h, xs) in enumerate(parts):
        keep = []
        for q, x in xs:
            if not KEEP.match(x) and (glued(x, tables, book, q) or REVERSED.fullmatch(x) or x.startswith("|") or CAP.match(x) or QUOTE.fullmatch(x) or DROP.fullmatch(x) or in_table(x, tables, book, q) or rows_of(x, tables, book, q)):
                left.append((book, q, x))
            else:
                keep.append((q, x))
                seen.append(q)
        if not (n == 0 and bare):
            body += [f"{'#' * min(6, base + (deeper if level > 2 and top <= 2 and n else 0))} {heading(h)}{suffix}", ""]
        for x in mended([x for _, x in keep]):
            for y in shape(x):
                body += [y, ""]
            for k in [k for k, s in at.items() if k.split()[0] == book and x.startswith(s) and k not in used]:
                for key in [k, *behind.get(k, [])]:
                    seen.append(tables[key]["page"])
                    body += shown_table(key, tables[key], used)
    return body, seen


def cited(book, seen, meta, line="dw"):
    pages = sorted(set(seen))
    spans = [[pages[0], pages[0]]]
    for p in pages[1:]:
        if p - spans[-1][1] <= 1:
            spans[-1][1] = p
        else:
            spans.append([p, p])
    return f"_Source: {source_label({'slug': book, 'line': line}, meta)}, p. " + ", ".join(f"{a}–{z}" if z > a else str(a) for a, z in spans) + "_"


def all_oaths():
    core = ["Oath of the Astartes", "Oath to the Emperor", "Oath of Glory", "Oath of Knowledge", "Oath of Loyalty", "Oath of the Weapon"]
    here = {"Acheros Salient": ["Oath of Purity", "Oath of Vengeance", "Oath of the Watchguard", "Oath of Zeal"], "Canis Salient": ["Oath of Denial", "Oath of Adherence", "Oath of Resolution", "Oath of Xenocide"],
            "Orpheus Salient": ["Oath for the Fallen", "Oath of Cleansing", "Oath of Illumination", "Oath of Preservation"], "Dead Cabal": ["Oath of Ignorance", "Oath of Inhumanity"]}
    rows = [["Any Kill-team", ", ".join(f"[{o}](missions.md#{anchor(o)}-dw)" for o in core)], ["With a Heroic Legacy", "[Oath of Legacy](heroic-legacies.md#the-oath-of-legacy-dw)"],
            *([w, ", ".join(f"[{o}](#{anchor(o)}-dw)" for o in os)] for w, os in here.items())]
    for n in sorted(CHAPTERS):
        if "oath" in CHAPTERS[n]:
            o = CHAPTERS[n]["oath"][2]
            rows.append([n, f"[{o}](../chapters/{chapter_slug(n)}.md#{anchor(o if o.startswith('Oath') else 'Oath: ' + o)})"])
    return ["### All Oaths", "", *md(["For", "Oaths"], rows)]


def packages(rows, tables, used, left):
    body, seen = [], []
    link = lambda x: re.sub(r"^(.*?)( \(\d+xp\))?$", lambda m: (f"[{m[1]}](#{anchor(m[1])}-dw)" if m[1] not in ("Squad Leader", "Bearer of Signals") else m[1]) + (m[2] or "").replace("xp", " XP"), x)
    for k, t in tables.items():
        if "legacy" not in k:
            continue
        used.append(k)
        p = t["page"]
        text = []
        for q, x in rows:
            if q == p or p == 97 and q == 98 and x.startswith("have reached the pinnacle"):
                if len(x) > 160 and not x.startswith(("#", "|")):
                    text.append(x)
                    seen.append(q)
                elif not x.startswith("#"):
                    left.append((E, q, x))
        lists = t["lists"]
        body += [f"#### {t['title']} (DW)", "", f"**Cost:** {t['cost']} for each member of the Kill-team", ""]
        body += [y for x in mended(text) for y in (x, "")]
        free = lambda xs: ", ".join(link(x) for x in xs if "xp" not in x)
        locked = lambda xs: ", ".join(link(x) for x in xs if "xp" in x)
        body += md(["", "Automatic", "Locked (cost to unlock)"], [[a, free(xs), locked(xs)] for a, xs in lists.items()])
        if "Bearer of Signals" in str(lists):
            body += ["The book prints “Bearer of Signals” here; there is no such Role. [Bearer of Shields](#bearer-of-shields-dw) is the likely meaning, since Herald of Signals is listed as a locked Role.", ""]
    return body, seen


def written(spec, text, tables, meta, used, left, tag="DW", base=3):
    body, src = [], []
    plain = {k: {**t, "parts": [("", t["head"], t["rows"])]} for k, t in tables.items() if "rows" in t}
    run = []
    for i, s in enumerate(spec):
        if s == OATHS:
            body += all_oaths()
            continue
        if isinstance(s, str) and s.startswith("TABLE "):
            k = s[6:]
            book, seen, part = k.split()[0], [tables[k]["page"]], shown_table(k, tables[k], used)
        elif s == PACKAGES:
            book = E
            part, seen = packages(text[E], tables, used, left)
        elif isinstance(s, str):
            body += [s, ""]
            continue
        else:
            book = s[0]
            part, seen = section(text[book], s, plain, tag, used, left, base)
        body += part
        run += seen
        src += [f'  - "dw/{book} p{p}"' for p in sorted(set(seen))]
        later = spec[i + 1] if i + 1 < len(spec) else None
        if later is None or not (later == PACKAGES or later[0] == book):
            body += [cited(book, run, meta), ""]
            run = []
    return body, src


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", type=Path, help="write the pages into this folder instead, and print outline and leftovers")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    text = {b: repaired(paragraphs(args.raw_dir, meta[b]), b) for b in BOOKS}
    tables = json.loads((args.manifest.parent / "dw_tables.json").read_text())
    today, used, left, pages, blocks = datetime.date.today().isoformat(), [], [], {}, []
    for slug, (folder, title, _, spec) in SPEC.items():
        body, src = written(spec, text, tables, meta, used, left)
        pages[f"{folder}/{slug}"] = ["---", f"title: {json.dumps(title)}", f"slug: {slug}", "type: rules", f"created: {today}", f"updated: {today}", "lines: [dw]", "tags: [rules, line-dw]", "sources:", *dict.fromkeys(src), "---", "",
                                     f"# {title}", "", f"**See also:** {SEE[slug]}", "", f"## {LINE_NAMES['dw']}", "", *body]
    for page, front_of, head, base, spec in ADD:
        body, src = written(spec, text, tables, meta, used, left, "DW" if page.startswith("rules/") else "", base)
        while body and not body[-1]:
            body.pop()
        blocks.append((page, front_of, [head, "", *body], src))
    if sorted(used) != sorted(tables):
        raise SystemExit(f"tables without a place, or placed twice: {sorted(set(tables) ^ set(used))} {[k for k in used if used.count(k) > 1]}")
    for s, ls in {**pages, **{f"add-{p}": b for p, _, b, _ in blocks}}.items():
        heads = [x for x in ls if x.startswith("#")]
        if twice := sorted({x for x in heads if heads.count(x) > 1}):
            print(f"{s}: headings twice: {twice}")
    if args.check:
        args.check.mkdir(parents=True, exist_ok=True)
        for s, ls in {**pages, **{f"add-{p}": b for p, _, b, _ in blocks}}.items():
            t = re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n"
            (args.check / (s.replace("/", "_") + ".md")).write_text(t)
            print(f"\n## {s} {len(t)} | " + " | ".join(re.findall(r"(?m)^#{2,6} .*", t)))
        print("\nLEFT OUT", *(f"{b[3:]} {p} {x[:110]}" for b, p, x in left), sep="\n")
    else:
        for s, ls in pages.items():
            write_page(args.out / f"{s}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n")
        for page, front_of, b, src in blocks:
            add(args.out / f"{page}.md", None, front_of, b)
            with_sources(args.out / f"{page}.md", src, "dw")
    print(f"{len(pages)} pages of further DW rules, {len(blocks)} additions, {len(tables)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
