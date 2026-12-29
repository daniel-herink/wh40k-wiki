"""build_black_crusade.py -- Minions, Legacy Weapons, Daemon Engines, Compacts, social conflict, seduction, Glorifying Acts, mass combat and conversion
between game lines: entities/black-crusade/ with an index. EXTRA is written by build_rules_pages.py: the BC investigations and the advanced Horde rules.

SPEC gives, for each page, the stretches of the books in page order. Tables come from data/black_crusade_tables.json and stand behind the paragraph named
in TABLE_AT; their rows are taken out of the running text. Every repair (TEXT, MOVE) has to fit exactly once, or the build stops.
--check writes nothing and prints outline and leftovers.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_dark_arts import labelled  # noqa: E402
from build_inquisition import in_table, shown  # noqa: E402
from build_item_pages import LINE_NAMES, source_label  # noqa: E402
from build_rules_pages import QUOTE, md, name_of, sq, stretch, table_md  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import write_page  # noqa: E402

CB, TB, TD, TE, TF = BOOKS = ["bc-core-rulebook", "bc-tome-of-blood", "bc-tome-of-decay", "bc-tome-of-excess", "bc-tome-of-fate"]
BOOK = {CB: "Core Rulebook", TB: "Tome of Blood", TD: "Tome of Decay", TE: "Tome of Excess", TF: "Tome of Fate"}
T = "../talents/"
TALENTS = ["air-of-authority", "cold-hearted", "dark-oratory", "demagogue", "disturbing-voice", "eloquent", "implied-threat", "inspire-wrath", "mimic", "nerves-of-steel", "peer", "pity-the-weak", "polyglot", "unremarkable"]
# page -> (title, contents, [(book, page, first heading, page, heading it stops at; None: the end of the page before) or a line of text])
SPEC = {
    "minions": ("Minions", "creating, equipping, using, improving and replacing Minions; Horde Minions; Superior Minions", [
        f"The Talents: [Lesser Minion of Chaos]({T}lesser-minion-of-chaos.md), [Minion of Chaos]({T}minion-of-chaos.md), [Greater Minion of Chaos]({T}greater-minion-of-chaos.md), [Horde Minion of Chaos]({T}horde-minion-of-chaos.md), "
        f"[Superior Minion of Chaos]({T}superior-minion-of-chaos.md), [Minion Improvement]({T}minion-improvement.md).",
        (CB, 136, "Minions", 140, "Traits"), (TE, 48, "Expanded Minions", 53, None)]),
    "legacy-weapons": ("Legacy Weapons", "effects, starting and elevating, history, Patterns and abilities, ownership, Daemon Legacy Weapons, inheriting, naming, destroying", [(TB, 51, "Legacy Weapons", 62, None)]),
    "daemon-engines": ("Daemon Engines", "creating the shell, binding the Daemon, Daemon Engine Traits, Daemon Engines as Minions, critical hits", [
        (TD, 50, "Forging Daemon Engines", 52, "New Trait: Daemonforge"), (TD, 56, "Daemon Engine Minions", 57, None), (TD, 97, "DAEMON ENGINES", 98, None),
        (TB, 115, "Daemon Engines", 117, None), (TE, 86, "DAEMON ENGINES", 88, "Heldrake"), (TF, 81, "Daemon Engines", 82, "Æther Ray")]),
    "compacts": ("Compacts", "preparing, executing and completing a Compact; objectives, complications, rewards", [(CB, 270, "Compacts", 275, "Balance in the Game")]),
    "social-conflict": ("Social Conflict", "opposition, rounds, Overawe, several participants, crowds", [
        (TE, 61, "Social Encounters", 71, None), "The Talents have their use in a Social Conflict on their own pages: " + ", ".join(f"[{t.replace('-', ' ').title().replace('Of', 'of').replace('The', 'the')}]({T}{t}.md)" for t in TALENTS) + "."]),
    "seduction": ("Seduction", "Seduction Tests, when to use them, seducing fellow Heretics", [(TE, 74, "THE ART OF SEDUCTION", 76, "INFAMOUS ACQUISITIONS")]),
    "glorifying-acts": ("Glorifying Acts and Infamous Acquisitions", "acts that win the notice of the four gods, their rewards, limits to Infamy; acquisitions for the truly infamous", [
        (TE, 71, "Expanded Infamy Rules", 74, "THE ART OF SEDUCTION"), (TE, 76, "INFAMOUS ACQUISITIONS", 78, None)]),
    "mass-combat": ("Mass Combat", "narrative and formation methods, Combat Skill, Pivotal Events, Victory Points", [(TB, 72, "Mass Combats and Battles", 76, None)]),
    "conversion-between-game-lines": ("Conversion between Game Lines", "Black Crusade with Dark Heresy (1st ed.), Rogue Trader and Deathwatch, in both directions", [(CB, 281, "Using Black Crusade with other Games", 288, None)]),
}
EXTRA = {"exploration-and-investigation": [(TF, 70, "Investigation", 75, None)], "hordes": [(TB, 67, "Advanced Horde Rules", 72, None)]}
SEE = {
    "minions": "[Hordes](../rules/hordes.md), [Daemon Engines](daemon-engines.md), [Tainted Servitor](../creatures/tainted-servitor.md), [Alcian Saboteur](../creatures/alcian-saboteur.md)",
    "legacy-weapons": "[Daemon Weapons](../dark-arts/daemon-weapons.md), [Infamy](../rules/infamy.md)",
    "daemon-engines": "[Chaos Rituals](../dark-arts/chaos-rituals.md), [Ritual List](../dark-arts/ritual-list.md), [Minions](minions.md), [Daemon Engine](../traits/daemon-engine.md)",
    "compacts": "[Infamy](../rules/infamy.md), [Mass Combat](mass-combat.md)", "social-conflict": "[Interaction](../rules/interaction.md), [Seduction](seduction.md), [Infamy](../rules/infamy.md)",
    "seduction": "[Social Conflict](social-conflict.md), [Interaction](../rules/interaction.md)", "glorifying-acts": "[Infamy](../rules/infamy.md), [Compacts](compacts.md)",
    "mass-combat": "[Hordes](../rules/hordes.md), [Compacts](compacts.md)",
    "conversion-between-game-lines": "[Character Creation (BC)](../character-creation/character-creation-bc.md), [Infamy](../rules/infamy.md)",
}
# headings whose text stands on another page: (book, page) -> pattern; the text goes with the heading
ELSEWHERE = {(CB, 139): r"tainted servitor", (TE, 50): r"fanatic|monodevotant|mutant \(x\)|parasite", (TE, 51): r"sycophant", (TD, 52): r"new trait.*", (TB, 116): r"daemon engine traits", (TE, 87): r"daemon engine traits",
             **{(TE, p): r"talent descriptions|air of authority|cold hearted|dark oratory|demagogue|disturbing voice|eloquent|implied threat|inspire wrath|mimic|nerves of steel|peer|polygot|unremarkable" for p in (64, 65, 66)}}
# text: (book, page, pattern, replacement); an empty paragraph goes
TEXT = [
    (CB, 139, r"^#### TAINTED SERVITOR$", ""), (CB, 139, r"^After centuries drifting", ""), (TE, 48, r"^## Minions$", "## Expanded Minions"), (CB, 275, r"^## Completing a Compact A$", "## Completing a Compact"), (CB, 275, r"^Compact is completed once", "A Compact is completed once"),
    (CB, 285, r"^#### USING BLACK CRUSADE TO$", ""), (CB, 285, r"^#### GENERATE NPCS$", "#### Using Black Crusade to Generate NPCs"), (CB, 282, r"the the Trained", "the Trained"),
    (CB, 281, r"blood-$", "blood-soaked"), (CB, 281, r"^soaked warzones", "warzones"),
    (CB, 138, r"\(1- 10\), Machine", "(1-10), Machine"), (CB, 138, r"Size \(1- 10\)", "Size (1-10)"),
    (TE, 48, r"^## Expanded$", ""), (TE, 50, r"^Lesser Fanatic, Parasite, Sycophant$", "#### Further Traits of Lesser Minions\nFanatic, Parasite, Sycophant"), (TE, 50, r"^#### Normal$", "#### Further Traits of Normal Minions"), (TE, 50, r"^#### Greater$", "#### Further Traits of Greater Minions"),
    *[(CB, 138, rf"^#### {n}$", f"#### Traits of {n} Minions") for n in ("Lesser", "Normal", "Greater")], (TE, 50, r" (†The Phase Trait)", r"\n\1"),
    (TE, 51, r"^Any successful attacks against the parasite.*$", ""), (TE, 50, r"as listed on page 47\.", "as listed on page 47. Their rules are on their own pages: [Fanatic](../traits/fanatic.md), [Monodevotant](../traits/monodevotant.md), [Mutant (X)](../traits/mutant-minion.md), [Parasite](../traits/parasite.md), [Sycophant](../traits/sycophant.md)."),
    *[(TB, p, rf"^({n} Pattern Legacy Abilities) (?=The following)", r"## \1\n") for p, n in ((56, "Bellicose"), (57, "Vigilant"), (58, "Artful"), (58, "Merciless"), (59, "Versatile"))],
    (TB, 75, r"^#### Exa m ple$", "#### Example"), (TB, 61, r"^#### (?=Destroying)", "## "), (TB, 60, r"^#### (?=Daemon Legacy)", "## "), (TB, 59, r"^#### (?=Ownership)", "## "), (TB, 57, r"^#### (?=Legacy Weapons and Two)", "## "),
    (TB, 75, r"^Table 3–3: Victory Point Values Goal", ""), (TB, 74, r"^#### Combat Test Modifiers$", ""), (TB, 74, r"^#### Narrative$", "#### Pivotal Events in the Narrative Method"), (TB, 74, r"^#### Formation$", "#### Pivotal Events in the Formation Method"),
    (TE, 87, r"^#### Slaaneshi Daemon Engine Traits$", "#### Restrictions"), *[(TE, 87, rf"^{w}: .*$", "") for w in ("Sensory Overload", "Soporific Musk", "Whispers of Delusion")],
    (TE, 88, r"^of Fate and", "of Fate and"), (TE, 66, r"^Pity the Weak$", ""), (TE, 66, r"^The character despises those weaker.*$", ""), (TE, 66, r"^Prerequisite: Strength 35.*$", ""),
    (TE, 64, r"^(?=5\. Fellowship Test)", "#### Stages 5 to 8\n"), (TE, 69, r"^(?=Learning to control)", "#### Swaying a Crowd\n"), (TE, 69, r"pervious", "previous"),
    (TF, 73, r"^the Complexity and", "the Complexity and"),
]
# move: (book, page, first words, page, first words of the paragraph it goes behind; "+": it goes on in the middle of the sentence)
MOVE = [
    (CB, 138, "characteristic bonus). Minions which", 137, "+More than anything else, Traits"), (CB, 139, "Lesser Minion which became", 139, "+Unlike Heretics, Minions do not"), (CB, 272, "conceived the Compact", 272, "+Once the Scope and Primary"), (CB, 272, "The role of Anointed is one", 272, "#### DUTIES OF THE ANOINTED"),
    (CB, 281, "warzones for Heretics", 281, "+The BLACK CRUSADE roleplaying"), (CB, 282, "to a group of Heretics", 281, "+DARK HERESY deals"), (CB, 282, "of murder and corruption", 281, "+DARK HERESY deals"),
    (CB, 285, "in devotion to the warp rift", 285, "+worlds ripe for slaughter"),
    (TE, 49, "his mind in pursuit", 48, "+The default method of"), (TE, 49, "To generate Characteristics", 48, "The default method of"), (TE, 62, "there are also the contextual", 62, "+In a physical combat, it is"),
    (TE, 70, "how the player performed", 69, "+The speaker can now bid"), (TE, 70, "If the Heretic wins, then the crowd", 69, "The speaker can now bid"),
    (TB, 61, "with a suitable name", 61, "+With the aid of their Legacy"), (TF, 71, "introduction, an adversary", 71, "+An Investigation is often"), (TF, 73, "the Complexity and Base Time", 72, "+Each Investigation has an associated"),
]
# table -> first words of the paragraph it stands behind; "@": behind the last paragraph of that stretch
TABLE_AT = {
    f"{CB} 8-9": "one degree in either direction", f"{CB} 8-10": "one degree in either direction", f"{CB} 8-11": "one degree in either direction", f"{CB} 8-12": "The change to Unnatural Characteristics is",
    f"{TB} 2-6": "A Heretic who did not begin play", f"{TB} 2-7": "When a Legacy Weapon gains its first", f"{TB} 2-8": "With the aid of their Legacy",
    f"{TB} 3-1": "Each Formation is assigned", f"{TB} 3-2": "When two Formations come", f"{TB} 3-3": "Each Pivotal Event is worth", f"{TB} 3-4": "The Victory Point total", f"{TB} 3-5": "The Victory Point total", f"{TB} 3-8": "Daemon Engines are a bizarre",
    f"{TD} 2-8": "The Heretics must determine", f"{TD} 2-9": "In addition to the Traits all", f"{TD} 2-10": "In addition to the Traits all", f"{TD} 3-9": "As its cage suffers damage",
    f"{TE} 3-1": "Just like other tests in Black", f"{TE} 3-2": "Before the Heretics can tackle", f"{TE} 3-3": "Before the Heretics can tackle", **{f"{TE} 3-{n}": "The following tables describe" for n in (4, 5, 6, 7)},
    f"{TE} 3-8": "A Seduction Test is actually", f"{TE} 3-9": "All Daemon Engines have", f"{TF} 3-1": "Establishing where the Heretics", f"{TF} 3-2": "Each Investigation has an associated", f"{TF} 3-3": "Daemon engines are bizarre",
}
HT = "blood-soaked tide|disciplined|exemplary execution|fanatical devotion|fighting withdrawal|fire drill|overwhelming|regeneration|relentless|spawn"
ELSEWHERE[(TB, 71)] = rf"(?:{HT}) \(horde\)"
CAP = re.compile(r"(?:#+ )?Table \d+ ?[–-] ?\d+\b(?!.*[a-z]\.$)")
GODS = {"A Tail of Skulls": "Khorne", "Reality Bleeds": "Tzeentch", "Start the Plague": "Nurgle", "Burning the Saint": "Slaanesh"}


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
            old = rows[n[0]][1]
            text = "" if new == "" and not rx.endswith("$") else re.sub(rx, new, old)
            rows[n[0]:n[0] + 1] = [(page, y.strip()) for y in text.split("\n") if y.strip()]
    for b, page, first, to, behind in MOVE:
        if b == book:
            _, x = rows.pop(at(page, first, "move"))
            k = at(to, behind.lstrip("+"), "behind")
            if behind[0] == "+":
                rows[k] = (rows[k][0], rows[k][1] + " " + x)
            else:
                rows.insert(k + 1, (page, x))
    return rows


def paragraph(x):
    if m := re.match(r"Reward: (\d CP), ([\d+-]+(?: or \d)? Infamy) (?=[A-Z])", x):
        return [f"**Reward:** {m[1]}, {m[2]}", x[m.end():]]
    if m := re.match(r"Availability: (.+?) Craftmanship: (Best|Good|Common)( \(.*?\))? (?=[A-Z])", x):
        return [f"**Availability:** {m[1]}<br>**Craftsmanship:** {m[2]}{m[3] or ''}", x[m.end():]]
    if m := re.match(r"Prerequisite: (.+)$", x):
        return [f"**Prerequisite:** {m[1]}"]
    return [x] if "](../" in x else labelled(x)


def rows_of(x, tables, book, page):
    """Several rows of a table run together: nearly all words are in one table, and there is no running text."""
    w = re.findall(r"\w+", x.lower())
    for k, t in tables.items():
        if k.split()[0] == book and t["page"] == page:
            have = set(re.findall(r"\w+", " ".join([t["title"], *(c for s, h, rs in t["parts"] for r in [[s], h, *rs] for c in r)]).lower()))
            if sum(y in have for y in w) >= 0.97 * len(w):
                return True
    return False


def section(rows, book, spec, tables, tag, used, left):
    body, seen, parts = [], [], []
    a, first, z, stop = spec
    for p, level, h, xs in stretch(rows, book, a, first, z, stop):
        if (rx := ELSEWHERE.get((book, p))) and re.fullmatch(rx, h.lower()):
            left += [(book, q, x) for q, x in [(p, "# " + h), *xs]]
        elif parts and sq(h) == "example":
            parts[-1][3].extend([(q, ("**Example:** " if i == 0 else "") + x) for i, (q, x) in enumerate(xs)])
        elif parts and (CAP.match(h) or in_table(h, tables, book, p) and h != "Victory!" and book != TE):
            left.append((book, p, h))
            parts[-1][3].extend(xs)
        else:
            parts.append([p, level, h, list(xs)])
    for n, (p, level, h, xs) in enumerate(parts):
        keep, tabs = [], []
        for q, x in xs:
            if CAP.match(x) or QUOTE.fullmatch(x) or not re.search(r"[A-Za-z]", x) or x.startswith("|") or re.fullmatch(r"[–—] ?[A-Z].{3,90}|“[^”]*”", x) or not x.startswith(("**", "Prerequisite:")) and (in_table(x, tables, book, q) or rows_of(x, tables, book, q)):
                left.append((book, q, x))
                continue
            keep.append(x)
            seen.append(q)
            tabs += [k for k, s in TABLE_AT.items() if k.split()[0] == book and x.startswith(s) and k not in used + tabs]
        if h in GODS:
            body += [f"### Acts of {GODS[h]} ({tag})", ""]
        body += [f"{'###' if n == 0 or level < 4 else '####'} {name_of(h)} ({tag})", ""]
        for x in mended(keep):
            body += [z for y in ([x] if x.startswith("**") else paragraph(x)) for z in (y, "")]
        for k in tabs:
            used.append(k)
            seen.append(tables[k]["page"])
            body += table_md(k.split()[1], shown(tables[k]))
    return body, seen


def written(spec, text, tables, meta, used, left, by_book=False):
    """The stretches of a page -> (lines, source lines)"""
    body, src, run = [], [], []
    for i, s in enumerate(spec):
        if isinstance(s, str):
            body += [s, ""]
            continue
        part, seen = section(text[s[0]], s[0], s[1:], tables, f"BC, {BOOK[s[0]]}" if by_book else "BC", used, left)
        body += part
        run += seen
        src += [f'  - "bc/{s[0]} p{p}"' for p in sorted(set(seen))]
        later = next((x for x in spec[i + 1:] if not isinstance(x, str)), None)
        if later is None or later[0] != s[0]:
            pages = sorted(set(run))
            spans = [[pages[0], pages[0]]]
            for p in pages[1:]:
                if p - spans[-1][1] <= 1:
                    spans[-1][1] = p
                else:
                    spans.append([p, p])
            body += [f"_Source: {source_label({'slug': s[0], 'line': 'bc'}, meta)}, p. " + ", ".join(f"{a}–{z}" if z > a else str(a) for a, z in spans) + "_", ""]
            run = []
    return body, src


def load(raw_dir, meta, data):
    return {b: repaired(paragraphs(raw_dir, meta[b]), b) for b in BOOKS}, json.loads((data / "black_crusade_tables.json").read_text())


def extra_rules(slug, raw_dir, meta, data):
    """The BC part of a page of general rules, for build_rules_pages.py -> (lines, source lines)"""
    text, tables = load(raw_dir, meta, data)
    return written(EXTRA[slug], text, tables, meta, [], [])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    text, tables = load(args.raw_dir, meta, args.manifest.parent)
    today, used, left, pages = datetime.date.today().isoformat(), [], [], {}

    def front(title, slug, kind, src):
        return ["---", f"title: {json.dumps(title)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", "lines: [bc]",
                f"tags: [rules, black-crusade{', index' if kind == 'index' else ''}, line-bc]", "sources:", *src, "---", "", f"# {title}", ""]
    for slug, (title, _, spec) in SPEC.items():
        body, src = written(spec, text, tables, meta, used, left, slug == "daemon-engines")
        pages[slug] = [*front(title, slug, "rules", dict.fromkeys(src)), f"**See also:** {SEE[slug]}", "", f"## {LINE_NAMES['bc']}", "", *body]
    extra = {f"extra: {slug}": written(spec, text, tables, meta, used, left)[0] for slug, spec in EXTRA.items()}
    pages["black-crusade-rules"] = [*front("Black Crusade Rules", "black-crusade-rules", "index", [f'  - "bc/{b}"' for b in BOOKS]), "Rules that only Black Crusade has. Its rules for Infamy, Hordes, investigations and the Dark Gods are under "
                                    "[General Rules](../rules/rules.md), [Dark Arts](../dark-arts/dark-arts.md) and Corruption and Mutation.", "",
                                    *md(["Page", "Contents", "Source"], [[f"[{t}]({s}.md)", c, ", ".join(dict.fromkeys(BOOK[x[0]] for x in sp if not isinstance(x, str)))] for s, (t, c, sp) in SPEC.items()])]
    if sorted(used) != sorted(tables):
        raise SystemExit(f"tables without a place, or placed twice: {sorted(set(tables) ^ set(used))} {[k for k in used if used.count(k) > 1]}")
    for s, ls in {**pages, **(extra if args.check else {})}.items():
        t = re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n"
        if args.check:
            print(f"\n## {s} {len(t)} | " + " | ".join(re.findall(r"(?m)^#{2,5} .*", t)))
        else:
            write_page(args.out / "black-crusade" / f"{s}.md", t)
    if args.check:
        print("\nLEFT OUT", *(f"{b[3:]} {p} {x[:100]}" for b, p, x in left), sep="\n")
    print(f"{len(pages) - 1} pages of Black Crusade rules and an index, {len(used)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
