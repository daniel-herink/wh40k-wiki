"""build_using_rules.py -- the general rules at the start of the Skills, Talents and Armour chapters of the six core rulebooks: skills/using-skills.md, talents/using-talents.md,
armour/using-armour.md, one section per game line, in the words of the books. The rules for Tests are on rules/tests.md, the costs on the pages on advancement, the
craftsmanship of armour on qualities/craftsmanship.md; the summary tables of Talents are left out, since every Talent has a page.

ONLY names, for pages with large tables in the running text, the paragraphs that are kept. Everything else works as in build_ow_rules.py.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_dw_rules import repaired  # noqa: E402
from build_item_pages import LINE_NAMES  # noqa: E402
from build_ow_rules import outline, see_also, twice, written  # noqa: E402
from page_io import write_page  # noqa: E402

D1, R, DW, BC, OW, D2, EI = "dh1-core-rulebook", "rt-corerulebook", "dw-corerulebook", "bc-core-rulebook", "ow-core-rulebook", "dh2-core-rulebook", "ow-enemies-of-the-imperium"
BOOKS = [D1, R, DW, BC, OW, D2, EI]
SPEC = {
    "using-skills": ("skills", "Using Skills", "**See also:** [Skills](skills.md), [Tests](../rules/tests.md), [Crafting](crafting.md)", {
        "dh1": [(D1, 97, "-Skills", 98, "Table 3-1: Skills")],
        "rt": [(R, 75, "-Chapter III: Skills", 76, None), (R, 77, "SKILL DESCRIPTORS", 78, None)],
        "dw": [(DW, 93, "-Chapter III: Skills", 94, None), (DW, 95, "ADVANCED SKILLS", 95, "Skill Descriptions")],
        "bc": [(BC, 91, "USING SKILLS", 91, "SKILL TESTS"), (BC, 92, "UNTRAINED SKILL USE", 94, "Skill Descriptions")],
        "ow": [(OW, 113, "USING SKILLS", 113, "SKILL TESTS"), (OW, 114, "UNTRAINED SKILL USE", 116, None)],
        "dh2": [(D2, 95, "using skills", 98, None)]}),
    "using-talents": ("talents", "Using Talents", "**See also:** [Using Skills](../skills/using-skills.md); the cost of Talents is on the pages on advancement: " + ", ".join(
        f"[{n}](../character-creation/advancement-{x}.md)" for x, n in (("dh1", "DH1"), ("rt", "RT"), ("dw", "DW"), ("bc", "BC"), ("ow", "OW"), ("dh2", "DH2"))), {
        "dh1": [(D1, 111, "-Talents", 112, None)], "rt": [(R, 91, "-Chapter IV: Talents", 92, None)], "dw": [(DW, 109, "-Chapter IV: Talents & Traits", 110, None)],
        "bc": [(BC, 115, "USING TALENTS", 116, None), (BC, 118, "TALENT TIERS AND CATEGORIES", 119, None)],
        "ow": [(OW, 137, "USING TALENTS", 139, None), (OW, 140, "SPECIALIST TALENTS", 141, None), (EI, 136, "VETERAN TALENTS", 137, None)],
        "dh2": [(D2, 120, "-talents", 122, None)]}),
    "using-armour": ("armour", "Using Armour", "**See also:** [Craftsmanship](../qualities/craftsmanship.md), [Armour Upgrades](../gear/armour-upgrades.md), [Injury and Healing](../rules/injury-and-healing.md)", {
        "dh1": [(D1, 145, "-Armour", 145, "Armour Craftsmanship"), (D1, 145, "Mixing Armour", 145, "Primitive Armour")],
        "rt": [(R, 138, "-Armour", 138, "aRmouR cRaftsmaNshIP"), (R, 138, "mIXINg aRmouR", 139, None)],
        "dw": [(DW, 161, "-Armour", 161, "ASTARTES POWER ARMOUR")],
        "bc": [(BC, 174, "-Armour", 174, "PRIMITIVE ARMOUR")], "ow": [(OW, 196, "-Armour", 196, "PRIMITIVE ARMOUR")], "dh2": [(D2, 168, "-armour", 169, "basiC armour")]}),
}
ONLY = {
    (BC, 94): ["Character learns new Skills", "Simply knowing a Skill"], (BC, 118): ["Not all Talents", "some Talents have Prerequisites", "Several Talents require"],
    (OW, 138): ["Not all Talents", "cost. In addition"], (OW, 140): ["Several Talents are not", "specifically listed", "Several Talents require"],
    (D2, 121): ["Not all talents", "Several talents are not", "group or organization", "Several talents require"], (D2, 168): ["Armour provides Armour points", "Some kinds of armour"],
    (EI, 136): ["Veteran Talents are special", "It is a harsh truth", "To reflect this level", "The Game Master is ultimately", "Although Veteran Talents"],
}
gone = lambda b, p, *rxs: [(b, p, rf"^{rx}$", "") for rx in rxs]  # noqa: E731
TEXT = [
    *gone(D1, 97, "## AINING KILLS G S", "## SKILL MASTERY", "## BASIC SKILLS", "## ADVANCED SKILLS", "## Skill Descriptions"), (D1, 97, r"^## ASIC & B DVANCED KILLS A S$", "## Basic and Advanced Skills"),
    (D1, 98, r"ruined all of the Skill Groups materials", "ruined all of the materials"),
    *gone(D1, 111, "## GAINING TALENTS", "## TALENT GROUPS", "## PREREQUISITES", "## alents T", "Descriptions of the various Talents follow\\.", "Talent Name Prerequisite Benefit Air of Authority.*"), *gone(D1, 145, "RMOUR A"),
    (DW, 109, r"^–from an address to the 10th Company by Cadmus Gracchus, Imperial Fists Chaplain$", ""), (BC, 174, r"\(see Availability, page 306\)\.by 1\.", "(see Availability, page 306)."),
    (OW, 115, r" Table 4-1: Skill Ranks$", ""), (D2, 96, r"individual skill descriptions time and skill tests$", "individual skill descriptions."), (R, 91, r"genetic abilities , and", "genetic abilities, and"),
    (BC, 92, r"^Example: Nick is taking", "Nick is taking"), (BC, 94, r"^## SKILL RANKS$", "#### Skill Ranks"),
    *gone(EI, 136, "## Talents", "## COMMENDATIONS"), (EI, 136, r"^## Veteran$", ""),
    (R, 75, r"^#### (Gaining Skills)$", "## Gaining Skills"), (R, 91, r"^#### (Gaining Talents)$", "## Gaining Talents"), (DW, 109, r"^#### (Gaining Talents)$", "## Gaining Talents"),
    (D2, 96, r"^The amount of time required for a skill test may vary", "#### Time and Skill Tests\nThe amount of time required for a skill test may vary"),
    (D2, 120, r"^DARK HERESY character’s talents", "A Dark Heresy character’s talents"), *gone(D2, 120, "## Chapter IV: Talents and Traits", "119 SucceSS.*"),
    (D2, 120, r"that make them st better than the average inhabitant of the 41 Millennium", "that make them better than the average inhabitant of the 41st Millennium"),
]
MOVE = [(D2, 120, "A Dark Heresy character’s talents", 120, "#### talents")]
RANKS = {f"{BC} 3-1": "Simply knowing a Skill", f"{OW} 4-1": "Simply knowing a Skill", f"{D2} 3-1": "Simply knowing a skill"}
NOTE = {("using-armour", "dw"): "The Core Rulebook has no rule for wearing several pieces of armour on the same location."}

# the entries of an armour table explained; the books run them together
LABEL = re.compile(r"(?<![\w(])(Armour Type|(?:Location\(s\) )?Covered|AP \(Armour [Pp]oints\)|Wt \(Weight\)|[Kk]g \(Kilograms\)|Req \(Requisition\)|Renown|Cost|Max Ag|Weight|Availability): (?=[A-Z])")


def shape(x):
    if x.startswith("•"):
        return ["\n".join("- " + y.strip() for y in x.split("•") if y.strip())]
    if m := re.match(r"(Example|For example): ?(.*)$", x, re.S):
        return [f"**{m[1]}:** {m[2]}"]
    cuts = [m.start() for m in LABEL.finditer(x)]
    return [LABEL.sub(r"**\1:** ", y, count=1) for y in (x[a:z].strip() for a, z in zip([0, *cuts], [*cuts, len(x)])) if y]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", type=Path, help="write the pages into this folder instead, and print outline and leftovers")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    every = json.loads((args.manifest.parent / "ow_tables.json").read_text())
    tables = {k: every[k] for k in RANKS}
    text, used, left, pages, today = {}, [], [], {}, datetime.date.today().isoformat()
    for b in BOOKS:
        rows = repaired(paragraphs(args.raw_dir, meta[b]), b, TEXT, MOVE)
        text[b] = []
        found = {(p, w): 0 for (bb, p), ws in ONLY.items() if bb == b for w in ws}
        for p, x in rows:
            starts = ONLY.get((b, p))
            hit = [w for w in starts or [] if x.startswith(w)]
            for w in hit:
                found[p, w] += 1
            if starts is None or x.startswith("#") or hit:
                text[b].append((p, x))
            else:
                left.append((b, p, x))
        if bad := [k for k, n in found.items() if n != 1]:
            raise SystemExit(f"{b}: found not exactly once: {bad}")
    for slug, (folder, title, see, lines) in SPEC.items():
        body, src = [], []
        for line, spec in lines.items():
            part, s = written(spec, text, tables, meta, used, left, at=RANKS, behind={}, how=shape)
            if n := NOTE.get((slug, line)):
                part += [n, ""]
            part = re.sub(r" ?Location\(s\)\n+\*\*Covered:\*\*", "\n\n**Location(s) Covered:**", "\n".join(part))
            part = re.sub(r"(?m)^#{3,} .*\n+(?=_Source: )", "", part).split("\n")      # a heading with nothing under it
            body += [f"## {LINE_NAMES[line]}", "", *part]
            src += s
        pages[f"{folder}/{slug}"] = ["---", f"title: {title}", f"slug: {slug}", "type: rules", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", f"tags: [rules, {', '.join(f'line-{x}' for x in lines)}]",
                                     "sources:", *dict.fromkeys(src), "---", "", f"# {title}", "", see, "", *body]
    if sorted(used) != sorted(tables):
        raise SystemExit(f"tables without a place, or placed twice: {sorted(set(tables) ^ set(used))}")
    twice(pages)
    if args.check:
        outline(args.check, pages, left)
    else:
        for s, ls in pages.items():
            write_page(args.out / f"{s}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n")
        for line in LINE_NAMES:
            see_also(args.out / f"character-creation/advancement-{line}.md", ["[Using Skills](../skills/using-skills.md)", "[Using Talents](../talents/using-talents.md)"])
    print(f"{len(pages)} pages on using Skills, Talents and armour")
    return 0


if __name__ == "__main__":
    sys.exit(main())
