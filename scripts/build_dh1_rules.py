"""build_dh1_rules.py -- further rules of Dark Heresy (1st ed.): contacts and alter egos, resources, the power of faith, relics (entities/rules/), ascended
characters (entities/character-creation/), poisons (entities/gear/), and additions to pages of other scripts (ADD), so it runs after those.

EXTRA is written by build_rules_pages.py: Influence, investigations, passage in space. SPEC gives, for each page, the stretches of the books in page order.
Tables come from data/dh1_tables.json and stand behind the paragraph named in TABLE_AT; their rows are taken out of the running text. Every repair
(TEXT, MOVE) has to fit exactly once, or the build stops. --check writes nothing and prints outline and leftovers.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_black_crusade import rows_of  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_dark_arts import labelled  # noqa: E402
from build_inquisition import in_table, shown  # noqa: E402
from build_item_pages import LINE_NAMES, source_label  # noqa: E402
from build_rules_pages import QUOTE, md, name_of, sq, stretch, table_md  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import write_page  # noqa: E402

C1, AS, IH, RH, BJ, BM, DM, GM = BOOKS = ["dh1-core-rulebook", "dh1-ascension", "dh1-the-inquisitor-s-handbook", "dh1-the-radical-s-handbook", "dh1-book-of-judgement",
                                          "dh1-blood-of-martyrs", "dh1-daemon-hunter", "dh1-game-master-s-kit"]
# page -> (folder, title, contents, [(book, page, first heading, page, heading it stops at; None: the end of the page before) or a line of text])
SPEC = {
    "contacts-and-alter-egos": ("rules", "Contacts and Alter Egos", "false identities; creating, buying, using and losing contacts", [(IH, 216, "Alter Egos", 225, None)]),
    "resources-dh1": ("rules", "Resources (DH1)", "one-off help from shady people and places: Resource Tests, unwanted attention, the price, ready-made Resources", [(RH, 133, "Resources", 141, None)]),
    "the-power-of-faith": ("rules", "The Power of Faith", "gaining and using Faith Talents, burning Fate, duration, martyrdom", [
        (BM, 101, "The Power of Faith", 104, None), "The Talents: [Pure Faith](../talents/pure-faith.md) and [Faith Talents](../talents/faith-talents.md).", (IH, 51, "The Power of Faith", 51, "Pure Faith (Talent)")]),
    "relics-and-anointed-weapons": ("rules", "Relics and Anointed Weapons", "holy relics of the Calixis Sector and their powers; creating Anointed Weapons", [(BM, 128, "Calixian Relics", 132, None), (DM, 78, "Anointed Weapons", 80, None)]),
    "ascended-characters-dh1": ("character-creation", "Ascended Characters (DH1)", "", [
        (AS, 9, "Throne Agents?", 14, "Influence and Acquisition"), (AS, 14, "Expanded Test Difficulties", 15, "Measuring Influence"), (AS, 19, "Pocket Money and Monthly Incomes", 20, None), (AS, 21, "Forming a Team of Agents", 27, None),
        (AS, 29, "Step One: Choosing Your Path", 31, None), (AS, 105, "Paragon Talents", 105, "Basic Weapons Expertise")]),
}
INDEX = {s: (t, c) for s, (f, t, c, _) in SPEC.items() if f == "rules"}
EXTRA = {
    "influence-and-subtlety": [(AS, 14, "Influence and Acquisition", 14, "Expanded Test Difficulties"), (AS, 15, "Measuring Influence", 19, "Pocket Money and Monthly Incomes"), (AS, 111, "Talents of Influence", 113, "Enemy"),
                               (AS, 114, "The Balance of Influence of Inquisitor Glavius Wroth", 114, "Rival"), (AS, 114, "Reputation and Power", 115, "Acolyte Network")],
    "exploration-and-investigation": [(BJ, 81, "Using An Investigation", 96, None)],
    "availability": [(IH, 160, "Catching a Ride", 161, None)],
}
SEE = {
    "contacts-and-alter-egos": "[Resources](resources-dh1.md), [Influence and Subtlety](influence-and-subtlety.md), [Peer](../talents/peer.md)",
    "resources-dh1": "[Contacts and Alter Egos](contacts-and-alter-egos.md), [Availability, Craftsmanship and Money](availability.md)",
    "the-power-of-faith": "[Faith Talents](../talents/faith-talents.md), [Fate Points](fate-points.md), [Relics and Anointed Weapons](relics-and-anointed-weapons.md)",
    "relics-and-anointed-weapons": "[The Power of Faith](the-power-of-faith.md), [Unholy Relics and Wards](../dark-arts/unholy-relics-and-wards.md)",
    "ascended-characters-dh1": "[Advancement (DH1)](advancement-dh1.md), [Influence and Subtlety](../rules/influence-and-subtlety.md), [Mastered Skills](../skills/mastered-skills.md), [Fate Points](../rules/fate-points.md)",
}
# additions: (page, item heading or None for the whole page, what they stand in front of, heading of the addition, stretch, tables)
ADD = [
    ("weapons/callophean-psy-engine", None, None, "### Using the Psy-Engine", (RH, 190, "Using the Psy-Engine", 191, "Melee Weapons")),
    ("gear/tools", "Immateria Ward", None, "#### Protections of an Immateria Ward", (RH, 193, "Protections of an Immateria Ward", 193, "Malygrisian Bioforging")),
    ("gear/tools", "Malygrisian Bioforging", None, "#### Effects of Bioforging", (RH, 193, "Effects of Bioforging", 194, "Murder-Cogitator")),
    ("gear/tools", "Murder-Cogitator", None, "#### Using a Murder-Cogitator", (RH, 194, "Using a Murder-Cogitator", 194, "Prognosticaon")),
    ("gear/tools", "Prognosticaon", None, "#### Employing the Prognosticaon", (RH, 194, "Employing the Prognosticaon", 195, "From the Journals of Inquisitor Felroth Gelt, 780.M41")),
    ("gear/tools", "Speculum Umbrae", None, "#### Calling Upon the Dead", (RH, 196, "Calling Upon the Dead", 196, "Shade of the Speculum Profile")),
    ("gear/other-gear", "Magnacles", None, "#### Restraining a Target", (BJ, 70, "CuFF em’", 71, None)),
    ("gear/drugs", None, r"\n## ", "## Rules for Drugs (DH1)", (RH, 160, "Drugs", 160, "Forbidden Drugs"), (C1, 149, "Excessive Drug Use", 149, "Frenzon (Drug)")),
    ("skills/wrangling-skill", None, r"\n## Rogue Trader\n", "### Training beasts (The Radical's Handbook)", (RH, 141, "Beasts", 142, "Beasts of the Calixis Sector")),
    ("creatures/cyber-mastiff", None, r"\n## Black Crusade\n", "### Orders to Cyber-Constructs", (BJ, 73, "CyBer-ConstruCt use", 74, None)),
    ("talents/lord-of-domains", None, None, "### Domains", (AS, 117, "Domains", 118, "Member of the Tyrantine Cabal")),
    ("talents/mnemonic-purging", None, None, "### Removing a memory", (AS, 122, "Removing a memory", 123, None)),
]
BEHIND = {"#### Calling Upon the Dead": "What the roll brings, and the profile of the shades: [Shade of the Speculum](../creatures/shade-of-the-speculum.md)."}
ELSEWHERE = {(BM, 102): r"talent: pure faith"}               # headings whose text stands on another page
FOLD = re.compile(r"(?i)example")
# text: (book, page, pattern, replacement); an empty paragraph goes
TEXT = [
    (AS, 10, r"^Vindicare Assassin Characteristic Advance Scheme$", "**Vindicare Assassin Characteristic Advance Scheme**\n| Characteristic | Heroic | Master |¶|---|---|---|¶| Weapon Skill | 1,500 | 2,000 |"),
    (AS, 10, r"^Characteristic Heroic Master$", ""), (AS, 10, r"^Weapon Skill 1,500 2,000$", ""), (AS, 19, r"^#### Pocket Money$", "#### Pocket Money and Monthly Incomes"), (AS, 19, r"^#### and Monthly Incomes$", ""),
    (AS, 18, r" Peers and Enemies$", ""), (AS, 18, r"^(?=Obviously, Influence is)", "#### Peers and Enemies\n"), (AS, 18, r" Appearance$", ""), (AS, 18, r"^(?=Though no Inquisitor)", "#### Appearance\n"),
    (AS, 18, r" Social Skills$", ""), (AS, 18, r"^(?=Just as appearances)", "#### Social Skills\n"),
    (AS, 24, r"^#### The High Reaper$", ""), (AS, 24, r"^#### of the Moritat$", ""), (AS, 24, r"^The Moritat are a secretive.*$", ""), (AS, 25, r"bottomup", "bottom-up"),
    (AS, 26, r"^Number of Sound Career.*$", ""), (AS, 26, r"^Table 2–1: Sound Constitution Advances$", "**Table 2–1: Sound Constitution Advances**\n| Career | Number of Sound Constitution Advances |¶|---|---|¶| Adept | 6 |¶| Arbitrator | 8 |¶| Assassin | 6 |¶| Cleric | 8 |¶"
     "| Guardsman | 9 |¶| Imperial Psyker | 5 |¶| Scum | 7 |¶| Tech Priest | 8 |¶| Adepta Sororitas | 9 |"),
    (AS, 30, r"^#### The Adeptus Mechanicus and$", "#### The Adeptus Mechanicus and the Inquisition"), (AS, 30, r"^#### the Inquisition$", ""),
    (AS, 117, r"^#### Lord of Domains$", "#### Domains"), (AS, 117, r"^Career: Hierophant, Inquisitor, Interrogator, Sage, Primaris Pysker$", ""), (AS, 117, r"^The character has holdings on.*$", ""),
    (AS, 122, r"^(?=If the test is passed, the memory)", "#### Removing a memory\n"), (AS, 122, r"any attendant disorders$", "any attendant disorders."),
    (IH, 218, r" 217$", ""), (IH, 219, r"^## ontacts C$", ""), (RH, 136, r"^#### Turning Resources$", "#### Turning Resources into Contacts"), (RH, 136, r"^#### into Contacts$", ""),
    (IH, 51, r"^† You may take this Talent up to two times.*$", ""),
    (BM, 101, r"^(?=Both players and GMs should note)", "#### Faith and The Inquisitor’s Handbook\n"), (BM, 103, r" Name: The title", "\nName: The title"),
    (BJ, 81, r"investigationhea", "investigation hea"), (RH, 194, r"^(?=A Challenging \(\+0\) Tech-Use Test is required)", "#### Using a Murder-Cogitator\n"), (GM, 32, r"kill its victims mid-$", "kill its victims mid-word"), (GM, 32, r"^word while speaking", "while speaking"), (BM, 101, r"THe INQuIsITor’s HaNDbook", "The Inquisitor’s Handbook"), (AS, 25, r"41- 43", "41-43"), (IH, 223, r"Reliability \.", "Reliability."),
]
# move: (book, page, first words, page, first words of the paragraph it goes behind; "+": it goes on in the middle of the sentence)
MOVE = [
    (AS, 17, "Requisitioning services must take", 17, "Sometimes an Inquisitor may require"), (AS, 18, "Conversely, every degree of failure", 17, "A Throne Agent inevitably finds"),
    (AS, 19, "Before making the test, the Throne Agent", 19, "The most successful Throne Agents"), (IH, 224, "Whenever a player uses a dangerous contact", 224, "Some contacts are just hazardous"),
    (BJ, 90, "whatever the GM has planned", 90, "+Once the time spent equals"),
]
# table -> first words of the paragraph it stands behind
TABLE_AT = {
    f"{AS} 1-1": "The Expanded Rank Table in this", f"{AS} 1-2": "A Throne Agent has survived", f"{AS} 1-3": "In Ascension, characters face", f"{AS} 1-4": "In Dark Heresy, Influence is typically", f"{AS} 1-5": "To make an Influence Test for requisitioning",
    f"{AS} 1-6": "To make an Influence Test for requisitioning", f"{AS} 1-7": "To make an Influence Test for requisitioning", f"{AS} 1-8": "Requisitioning services must take", f"{AS} 4-2": "Paragon Talents may be gained",
    f"{AS} 4-3": "Organisations of the Adeptus Terra are", f"{AS} 4-4": "In addition to the countless", f"{AS} 4-5": "The Talents in this section represent how", f"{AS} 4-6": "The table above presents", f"{AS} 4-8": "If the test is passed, the memory",
    f"{IH} 5-4": "Finding passage can sometimes", f"{IH} 5-5": "Once you have secured passage", f"{IH} 9-1": "Whether gained through play", f"{RH} 4-1": "The result of the Resource Test", f"{RH} 4-2": "On the other side of the coin",
    f"{RH} 4-3": "Once the creature is broken", f"{RH} psy-engine": "A militant warded against", f"{DM} 3-7": "Anointed weapons are beacons", f"{DM} 3-8": "In addition to its potency",
    f"{BJ} 4-1": "This portion of the investigation", f"{BJ} 4-2": "At this point, the GM may wish", f"{BJ} 4-3": "Now that you have a perpetrator", f"{BJ} 4-4": "The Acolytes now have a reason", f"{BJ} 4-5": "Establishing the scene where",
    f"{BJ} 4-6": "Establishing the scene where", f"{BJ} 4-7": "Table 4-7: Investigation Clues contain", f"{BJ} 4-8": "Each Investigation Event has an associated", f"{BJ} 4-9": "Complications are challenges",
    f"{BJ} 4-10": "Failing the Investigation Test by five", f"{BJ} 4-11": "Plot Points are challenges",
}
FRONT_OF = {f"{AS} 4-6"}                                     # "the table above"
CAP = re.compile(r"(?:#+ )?Table \d+ ?[–-] ?\d+\b(?!.*[a-z]\.$)")
DROP = re.compile(r"[—–] ?[A-Z].{3,110}|[“\"].*[”\"] ?[—–-] ?.{3,60}|[“\"][^”\"]*[”\"]|\W*\d*\W*|\d[\d–-]+|\w|\* See Below|† Cost .*|Roll (?:Effect|Result)|Advance Cost Type Prerequisites|(?:† )?.{5,60} [123]00 [ST] .*|–?From .*")


def repaired(rows, book):
    def at(page, start, what):
        n = [i for i, (p, x) in enumerate(rows) if p == page and x.startswith(start)]
        if len(n) != 1:
            raise SystemExit(f"{book} p. {page}: {what}: {start!r} found {len(n)} times")
        return n[0]
    for b, page, rx, new in TEXT:
        if b == book:
            n = [i for i, (p, x) in enumerate(rows) if p == page and re.search(rx, x)]
            if len(n) != 1:
                raise SystemExit(f"{book} p. {page}: {rx!r} found {len(n)} times")
            rows[n[0]:n[0] + 1] = [(page, y.strip().replace("¶", "\n")) for y in re.sub(rx, new, rows[n[0]][1]).split("\n") if y.strip()]
    for b, page, first, to, behind in MOVE:
        if b == book:
            _, x = rows.pop(at(page, first, "move"))
            k = at(to, behind.lstrip("+"), "behind")
            if behind[0] == "+":
                rows[k] = (rows[k][0], rows[k][1] + " " + x)
            else:
                rows.insert(k + 1, (page, x))
    out = []
    for p, x in rows:                                        # headings set twice
        if not (x.startswith("#") and out and out[-1][1].startswith("#") and sq(out[-1][1]) == sq(x)):
            out.append((p, x))
    return out


def paragraph(x):
    if m := re.match(r"Cost: (.{1,22}?) (?=Special:|The |If )", x):
        return [f"**Cost:** {m[1]}", *labelled(x[m.end():])]
    parts = re.split(r"(?:^|(?<=[.!]) )(?=(?:Resource Test Modifiers?|Price/Cost|Prerequisites): )", x)
    if len(parts) > 1:
        return [re.sub(r"^(Resource Test Modifiers?|Price/Cost|Prerequisites):", r"**\1:**", y) for y in parts if y]
    return [x] if x.startswith(("|", "**")) else labelled(x)


def section(rows, book, spec, tables, tag, used, left, base=3):
    body, seen, parts = [], [], []
    a, first, z, stop = spec
    skip, points = False, False
    drop = {**tables, f"{BJ} clues": {**tables[f"{BJ} 4-7"], "page": 89}}
    for p, level, h, xs in stretch(rows, book, a, first, z, stop):
        if (rx := ELSEWHERE.get((book, p))) and re.fullmatch(rx, h.lower()):
            left += [(book, q, x) for q, x in [(p, "# " + h), *xs]]
        elif parts and CAP.match(h):
            left.append((book, p, h))
            parts[-1][3].extend(xs)
        elif parts and FOLD.fullmatch(h):
            parts[-1][3].extend([(q, ("**Example:** " if i == 0 else "") + x) for i, (q, x) in enumerate(xs)])
        elif parts and points and level == 4:                # plot points of the Skills: a paragraph each
            parts[-1][3].extend([(q, (f"**{name_of(h)}:** " if i == 0 else "") + x) for i, (q, x) in enumerate(xs)])
        else:
            points = book == BJ and h.lower() == "plot points"
            parts.append([p, level, h, list(xs)])
    for n, (p, level, h, xs) in enumerate(parts):
        keep, tabs = [], []
        for q, x in xs:
            mine = x.startswith(("**", "| "))
            if not mine and (CAP.match(x) or QUOTE.fullmatch(x) or DROP.fullmatch(x) or in_table(x, drop, book, q) or rows_of(x, drop, book, q)) or x.startswith("| Name"):
                left.append((book, q, x))
                continue
            keep.append(x)
            seen.append(q)
            tabs += [k for k, s in TABLE_AT.items() if k.split()[0] == book and x.startswith(s) and k not in used + tabs]
        if base:
            body += [f"{'#' * (base if n == 0 or level < 4 else base + 1)} {name_of(h)}" + (f" ({tag})" if tag else ""), ""]
        elif n:
            body += [f"**{name_of(h)}**", ""]
        out = []
        for k in tabs:
            used.append(k)
            seen.append(tables[k]["page"])
            num = k.split()[1]
            out += table_md(num, shown(tables[k])) if num != "psy-engine" else [*md(*tables[k]["parts"][0][1:]), *tables[k]["notes"], ""]
        above = [x for k in tabs if k in FRONT_OF for x in out]
        body += above
        for x in mended(keep):
            body += [z for y in paragraph(x) for z in (y, "")]
        body += [] if above else out
    return body, seen


def cited(book, seen, meta):
    pages = sorted(set(seen))
    spans = [[pages[0], pages[0]]]
    for p in pages[1:]:
        if p - spans[-1][1] <= 1:
            spans[-1][1] = p
        else:
            spans.append([p, p])
    return f"_Source: {source_label({'slug': book, 'line': 'dh1'}, meta)}, p. " + ", ".join(f"{a}–{z}" if z > a else str(a) for a, z in spans) + "_"


def written(spec, text, tables, meta, used, left, tag="DH1", base=3):
    body, src, run = [], [], []
    for i, s in enumerate(spec):
        if isinstance(s, str):
            body += [s, ""]
            continue
        part, seen = section(text[s[0]], s[0], s[1:], tables, tag, used, left, base)
        body += part
        run += seen
        src += [f'  - "dh1/{s[0]} p{p}"' for p in sorted(set(seen))]
        later = next((x for x in spec[i + 1:] if not isinstance(x, str)), None)
        if later is None or later[0] != s[0]:
            body += [cited(s[0], run, meta), ""]
            run = []
    return body, src


def load(raw_dir, meta, data):
    return {b: repaired(paragraphs(raw_dir, meta[b]), b) for b in BOOKS}, json.loads((data / "dh1_tables.json").read_text())


def extra_rules(slug, raw_dir, meta, data):
    """The further DH1 part of a page of general rules, for build_rules_pages.py -> (lines, source lines)"""
    text, tables = load(raw_dir, meta, data)
    body, src = written(EXTRA[slug], text, tables, meta, [], [])
    return body, list(dict.fromkeys(src))


def poisons(text, tables, meta, today, page):
    rules, seen = section(text[GM], GM, (31, "Toxins", 32, None), tables, "", [], [], 3)
    rows = tables[f"{GM} 2-6"]["parts"][0][2]
    items, cur = [], None
    for p, x in text[GM]:
        if p == 32:
            if m := re.match(r"(?:#+ )?(.+?) \((Instant|Swift|Slow)/([^/]+)/(.+)\)$", x):
                cur = [m[1], m[2], m[3].replace("-", "–"), m[4], []]
                items.append(cur)
            elif cur and not CAP.match(x) and not x.startswith(("|", "†", "#")):
                cur[4].append(x)
    if len(items) != len(rows) or any(sq(i[0])[:4] != sq(r[0])[:4] for i, r in zip(items, rows)):
        raise SystemExit(f"poisons: {[i[0] for i in items]} and {[r[0] for r in rows]} do not fit")
    link = lambda n: f"[{n}](#{re.sub('[^a-z0-9]+', '-', n.lower().replace('’', '').replace(chr(39), '')).strip('-')})"  # noqa: E731
    # the poisons of the item tables are on the page already (build_item_pages.py); their entries stay as they are
    head, *old = re.split(r"(?m)^(?=## )", re.sub(r"(?s)\n<!-- errata -->\n\n## Errata.*", "", page.read_text()))
    ours = {"Rules for Poisons", *(r[0] for r in rows)}
    listed = dict(re.findall(r"(?m)^\| \[(.+?)\]\(#.*?\) \| ([^|]+?) \|", head))
    entries = {n: b.rstrip().split("\n") + [""] for b in old if (n := b.split("\n", 1)[0][3:]) not in ours}
    lines = [x for x in LINE_NAMES if x == "dh1" or x in re.search(r"(?m)^lines: \[(.*)\]$", head)[1].split(", ")]
    books = sorted({f'  - "dh1/{GM}"', *re.findall(r'(?m)^  - "[^" ]+"$', head)})
    table = {**{n: f"| {link(n)} | {listed[n]} | | | |" for n in entries}, **{r[0]: f"| {link(r[0])} | DH1 | {i[1]} | {i[2]} | {i[3]} |" for i, r in zip(items, rows)}}
    page_top = ["---", 'title: "Poisons"', "slug: gear/poisons", "type: gear-category", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", "tags: [gear, poisons]", "sources:", *books, "---", "", "# Poisons", "",
           "Toxins that are used on someone else. Speed, Strength and Effect are terms of Dark Heresy (1st ed.), explained below; the poisons of the other lines have their rules in their entries. "
           "Related: [Drugs](drugs.md), [Consumables](consumables.md), [Diseases](diseases.md), [Toxic](../qualities/toxic-quality.md).", "",
           "| Item | Lines | Speed | Strength | Effect |", "|---|---|---|---|---|", *(table[n] for n in sorted(table, key=str.lower)), "",
           "## Rules for Poisons", "", *rules, cited(GM, seen, meta), ""]
    for i, r in zip(items, rows):
        out = entries.setdefault(r[0], [])
        alias = re.search(r"“(.+?)”", i[0])
        out += [f"## {r[0]}", "", "| Source | Page | Authority | Cost (one dose) | Availability |", "|---|---|---|---|---|", f"| {source_label({'slug': GM, 'line': 'dh1'}, meta)} | 32 | official | {r[1]} | {r[2]} |", "",
                f"**Speed:** {i[1]}<br>**Strength:** {i[2]}<br>**Effect:** {i[3]}", "", *([f"Also known as “{alias[1].lower().capitalize()}”.", ""] if alias else []), "### Description", "", f"#### {LINE_NAMES['dh1']}", "", *(z for y in mended(i[4]) for z in (y, "")), cited(GM, [32], meta), ""]
    return page_top + [x for n in sorted(entries, key=str.lower) for x in entries[n]]


def add(path, item, front_of, block):
    """Put a block into a page of another script: at the end of an item, or in front of a heading. A block from an earlier run is replaced."""
    t = path.read_text()
    head, last = block[0], [x for x in block if x][-1]
    if (i := t.find("\n" + head + "\n")) >= 0:
        j = t.index("\n" + last + "\n", i) + len(last) + 2
        t = t[:i].rstrip("\n") + "\n" + t[j:]
    a = 0
    if item:
        a = t.index(f"\n## {item}\n") + 1
    if front_of:
        k = re.search(front_of, t[t.index("\n# "):]).start() + t.index("\n# ")
    else:
        ends = [m.start() for rx in ([r"\n## "] if item else [r"\n## Table notes", r"\n## Errata"]) + [r"\n<!-- errata"] if (m := re.search(rx, t[a:]))]
        k = a + min(ends, default=len(t) - a)
    write_page(path, re.sub(r"\n{3,}", "\n\n", t[:k].rstrip() + "\n\n" + "\n".join(block).rstrip() + "\n" + ("\n" + t[k:].lstrip("\n") if t[k:].strip() else "")))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    text, tables = load(args.raw_dir, meta, args.manifest.parent)
    today, used, left, pages = datetime.date.today().isoformat(), [f"{GM} 2-6"], [], {}
    for slug, (folder, title, _, spec) in SPEC.items():
        body, src = written(spec, text, tables, meta, used, left)
        pages[f"{folder}/{slug}"] = ["---", f"title: {json.dumps(title)}", f"slug: {slug}", "type: rules", f"created: {today}", f"updated: {today}", "lines: [dh1]", "tags: [rules, line-dh1]", "sources:", *dict.fromkeys(src), "---", "",
                                     f"# {title}", "", f"**See also:** {SEE[slug]}", "", f"## {LINE_NAMES['dh1']}", "", *body]
    pages["gear/poisons"] = poisons(text, tables, meta, today, args.out / "gear/poisons.md")
    extra = {f"extra: {s}": written(spec, text, tables, meta, used, left)[0] for s, spec in EXTRA.items()}
    blocks = []
    for page, item, front_of, head, *spec in ADD:
        base = 3 if head.startswith("## ") else 0
        body, src = written(spec, text, tables, meta, used, left, "", base)
        *body, last = [x for x in body if x or True][:-1]
        blocks.append((page, item, front_of, [head, "", *body, *([BEHIND[head], ""] if head in BEHIND else []), last]))
    if sorted(used) != sorted(tables):
        raise SystemExit(f"tables without a place, or placed twice: {sorted(set(tables) ^ set(used))} {[k for k in used if used.count(k) > 1]}")
    for s, ls in {**pages, **(extra if args.check else {})}.items():
        t = re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n"
        if args.check:
            print(f"\n## {s} {len(t)} | " + " | ".join(re.findall(r"(?m)^#{2,5} .*", t)))
        else:
            write_page(args.out / f"{s}.md", t)
    if args.check:
        for page, item, _, b in blocks:
            print(f"\n++ {page} {item or ''} | {len(chr(10).join(b))} |", " / ".join(x[:70] for x in b if x))
        print("\nLEFT OUT", *(f"{b[4:]} {p} {x[:100]}" for b, p, x in left), sep="\n")
    else:
        for page, item, front_of, b in blocks:
            add(args.out / f"{page}.md", item, front_of, b)
    print(f"{len(pages)} pages of further DH1 rules, {len(blocks)} additions, {len(tables)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
