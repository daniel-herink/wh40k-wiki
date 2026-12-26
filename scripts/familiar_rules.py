"""familiar_rules.py -- Psychic Familiars (RT The Navis Primer, p. 109-113) for build_power_pages.py, and links to their features.

The roll ranges stand inside the text of their rows, as in build_corruption_pages.py: every range and every name must be found.
"""
import re

BOOK = "rt-the-navis-primer"
PAGE = "psychic-familiars"
TABLES = {
    "Temperament": (111, "4–8", "Wanderer|Independent|Cowardly|Intelligent|Inquisitive|Aggressive|Stubborn|Unsound Mind|Paranoid|Loyal",
                    "01–10 11–20 21–30 31–40 41–50 51–60 61–70 71–80 81–90 91–100"),
    "Distinctive Features": (112, "4–9", "Disturbing Appearance|Additional Head|Wings|Additional Limbs|Unnatural Senses|Mutant|Slimy|Venomous|Toxic Blood|Mechanical|Fine Specimen|Agile|"
                             "Heightened Senses|Strong|Tough|Big Teeth|Rugged Hide|Grossly Fat|Regeneration|Unnatural",
                             "01–05 06–10 11–15 16–20 21–25 26–30 31–35 36–40 41–45 46–50 51–55 56–60 61–65 66–70 71–75 76–80 81–85 86–90 91–95 96–100"),
    "Psychic Features": (113, "4–10", "Lightning Rod|Empathic|Telepathic Relay|Sin-Eater|Boosted Psy-Focus|Warded|Psychic Reservoir|Psy-Detector|Psy-Capable|Attuned",
                         "01–10 11–20 21–30 31–40 41–50 51–60 61–70 71–80 81–90 91–100"),
}
FIELDS = ["Movement", "Wounds", "Armour", "Total TB", "Skills", "Talents", "Traits", "Weapons"]


def link(text):
    """"Aggressive, Big Teeth, Lightning Rod, Unnatural (Toughness)." -> every feature links to its table."""
    where = {n: t for t, (_, _, names, _) in TABLES.items() for n in names.split("|")}
    out = []
    for x in text.rstrip(". ").split(", "):
        name = re.sub(r" \(.*", "", x)
        if name not in where:
            raise SystemExit(f"Familiar Features: {name!r} is in no table")
        out.append(f"[{name}](../psychic-rules/{PAGE}.md#{where[name].lower().replace(' ', '-')}){x[len(name):]}")
    return ", ".join(out)


def body(rows, between, by_starts, talents_and_traits):
    """The page as lines, without front matter and source."""
    on = lambda p: [x for q, x in rows if q == p]                                                               # noqa: E731
    para = lambda xs: [y for x in xs for y in (x, "")]                                                          # noqa: E731

    def sec(page, head, title, deep="##"):
        return [f"{deep} {title}", ""] + para(between(rows, page, head))
    out = para([x for x in between(rows, 109, "Psychic Familiars") if not x.startswith(("“", "–"))])
    out += sec(109, "FAMILIARS IN THE KORONUS EXPANSE", "Familiars in the Koronus Expanse") + sec(109, "CONTROLLING FAMILIARS", "Controlling Familiars")
    out += sec(109, "Linked Minds", "Linked Minds", "###") + sec(110, "Familiars and Psykers", "Familiars and Psykers", "###")
    out += sec(110, "CREATING A FAMILIAR", "Creating a Familiar") + sec(110, "TEMPLATES", "Templates", "###")
    p110 = on(110)
    for name in ("Flying Creature", "Slithering Creature", "Walking Creature"):
        k = p110.index(f"#### {name}")
        intro, _, head, values, text = p110[k + 1:k + 6]
        v = values.split()
        if not head.startswith("#### WS BS") or len(v) != 9:
            raise SystemExit(f"familiar template {name}: not read")
        out += [f"#### {name}", "", intro, "", "| " + " | ".join(head.removeprefix("#### ").split()) + " |", "|" + "---|" * 9, "| " + " | ".join(v) + " |", ""]
        for y in re.split(rf" (?=(?:{'|'.join(FIELDS)}): )", text):
            a, b = y.split(": ", 1)
            out += [f"**{a}:** {b.rstrip('. ')}", ""]
    out += sec(110, "Other Creatures", "Other Creatures", "####") + sec(111, "AVAILABILITY", "Availability", "###")
    p111 = on(111)
    i, j = p111.index("Quality Capability Overview Availability"), next(n for n, x in enumerate(p111) if x.startswith("Table 4–8"))
    cells = p111[i + 1:j]
    if len(cells) != 12:
        raise SystemExit("Table 4-7: not read")
    out += ["_Printed as Table 4–7._", "", "| Quality | Capability overview | Availability |", "|---|---|---|"]
    for a in range(0, 12, 3):
        q = next(x for x in cells[a + 1:a + 3] if x in ("Poor", "Common", "Good", "Best"))
        out.append(f"| {q} | {cells[a]} | {next(x for x in cells[a + 1:a + 3] if x != q)} |")
    out += [""]
    for title, (page, number, names, rolls) in TABLES.items():
        xs, names = on(page), names.split("|")
        start = {"Temperament": "While a Familiar may", "Distinctive Features": "A Familiar’s distinctive", "Psychic Features": "Psychic features are"}[title]
        rule = next(x for x in on(111) + on(112) if x.startswith(start))
        rule = re.sub(r" (Poor|Common|Good|Best) Craftsmanship: ", r"\n- **\1 Craftsmanship:** ", rule).replace("\n- ", "\n\n- ", 1)
        first = next(n for n, x in enumerate(xs) if x.startswith(names[0] + ":"))
        last = next((n for n, x in enumerate(xs) if n > first and x.startswith("#")), len(xs))
        text = re.sub(r"(?<=\S) :", ":", re.sub(r"(\d)- (\d)", r"\1-\2", " ".join(xs[first:last]))).replace("Unnatural:Something", "Unnatural: Something")
        for a, b in ((" .", "."), ("sa cs", "sacs"), ("1d1 0", "1d10"), ("un likely", "unlikely"), ("1d5 +5", "1d5+5"), ("TRADERCore", "TRADER Core")):
            text = text.replace(a, b)
        table = by_starts(text, [re.escape(n) + ":" for n in names], rolls.split(), title)
        out += [f"### {title}", ""] + para([rule]) + [f"_Printed as Table {number}._", ""] + table
    out += ["## Example Familiars", "", "[Vaporian Glass Hawk](../creatures/vaporian-glass-hawk.md), [Tusk-Born Wyrd Squig](../creatures/tusk-born-wyrd-squig.md)", ""]
    out = [re.sub(r"Table 4–7: Familiar Availabil\w+ below", "[Table 4–7](#availability) below", x) for x in out]
    return [x if x.startswith("#") else talents_and_traits(x) for x in out]
