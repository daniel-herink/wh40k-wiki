"""build_dark_arts.py -- daemon weapons, rituals, sorcery, daemonhosts, possession, true names, dark pacts and relics: entities/dark-arts/ with an index,
and the special rules of ten weapons (so it runs after build_item_pages.py). Sacrificing Infamy is prepared here for build_rules_pages.py.

SPEC gives, for each page and game line, the stretches of the books in page order. Tables come from data/dark_arts_tables.json, checked against the page
images, and stand where their caption stands. Rules that two DH1 books share are printed from The Radical's Handbook; what only Disciples of the Dark
Gods has is added. Every repair of the text has to fit exactly once, or the build stops. --check writes nothing and prints outline and leftovers.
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
from build_rules_pages import QUOTE, md, name_of, sq, stretch, table_md  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import write_page  # noqa: E402

C1, DD, RH = "dh1-core-rulebook", "dh1-disciples-of-the-dark-gods", "dh1-the-radical-s-handbook"
BC, GK, TB, TD, TE, TF = "bc-core-rulebook", "bc-game-master-s-kit", "bc-tome-of-blood", "bc-tome-of-decay", "bc-tome-of-excess", "bc-tome-of-fate"
C2, EB = "dh2-core-rulebook", "dh2-enemies-beyond"
BOOKS = [C1, DD, RH, BC, GK, TB, TD, TE, TF, C2, EB]
LINES = ["dh1", "bc", "dh2"]
W, T, D = "../weapons/", "../talents/", "../psychic-disciplines/"
# page -> (title, contents, {line: [(book, page, first heading, page, heading it stops at; None: the end of the page before) or a line of text]})
SPEC = {
    "daemon-weapons": ("Daemon Weapons", "using, attributes, creating and binding", {
        "dh1": [(RH, 180, "Daemon Weapons", 181, "Anguish"),
                f"The weapons: [Anguish]({W}anguish.md), [Gore Thirster]({W}gore-thirster.md), [Whisper of Delight]({W}whisper-of-delight.md), [Lash of Bitterness]({W}lash-of-bitterness.md), "
                f"[Mace of Judgement]({W}mace-of-judgement.md), [Midnight]({W}midnight.md), [Rot Giver]({W}rot-giver.md), [Hesht]({W}hesht.md), [Sceptre of a Thousand Moons]({W}sceptre-of-a-thousand-moons.md), [Spear of Countless Eyes]({W}spear-of-countless-eyes.md).",
                "_Disciples of the Dark Gods (p. 121–122) prints the same rules and the same two tables._"],
        "bc": [(BC, 195, "Daemon Weapons", 203, "GORESEEKER"),
               f"The weapons: [Goreseeker]({W}goreseeker.md), [Vilemaw]({W}vilemaw.md), [An’garrach]({W}angarrach.md), [Krz’at’tchal]({W}krzattchal-the-soulburner.md), [Nach’ra’ael the Hungering]({W}nachraael-the-hungering.md).",
               (TB, 42, "Optional New Rule: Unleash the Beast Within", 42, "Forgewhip")],
        "dh2": [(EB, 51, "Daemon Weapons", 55, None)]}),
    "chaos-rituals": ("Chaos Rituals", "performing rituals, the template, Daemonic Mastery, modifiers, failure, curses", {
        "dh1": [(RH, 163, "Chaos Rituals", 166, "Sample Chaos Ritual: Create Daemonic Familiar"),
                "### More from Disciples of the Dark Gods (DH1)", "_The template, the Daemonic Mastery Test and the Contempt of the Warp are the same in both books. Its list of modifiers is shorter and stops at 30._",
                (DD, 114, "The Malefic Powers", 115, "Using Rituals in Your Games")],
        "bc": [(BC, 229, "Rites and Rituals", 230, "EXAMPLE CHAOS RITUALS"), (TF, 64, "New Rites and Rituals", 64, "Rite of Sundering"), (TE, 57, "EXPANDED RITES & RITUALS TABLE", 57, "DARK PATRONAGE"),
               (TE, 55, "Curses", 55, "Rite of Fleshmoulding")],
        "dh2": [(EB, 60, "Daemonic Summoning", 61, None)]}),
    "ritual-list": ("Ritual List", "every ready-made ritual and curse", {
        "dh1": [(RH, 166, "Sample Chaos Ritual: Create Daemonic Familiar", 169, None), (DD, 116, "Example Chaos Ritual: Summon Incarnate Daemon (Bloodletter)", 116, "Breaking Mastery")],
        "bc": [(BC, 230, "EXAMPLE CHAOS RITUALS", 232, None), (GK, 28, "The Ritual of shackled destiny", 28, "the well OF OppOrtunity"), (TB, 62, "Bloodtide", 66, None), (TD, 49, "Unleash the Foetid Footman", 50, "Forging Daemon Engines"),
               (TE, 54, "Choking Darkness (Curse)", 55, "Curses"), (TE, 55, "Rite of Fleshmoulding", 57, "EXPANDED RITES & RITUALS TABLE"), (TF, 64, "Rite of Sundering", 68, None)]}),
    "sorcery": ("Sorcery", "how sorcery works, corruption, psykers who learn it", {
        "dh1": [(RH, 169, "Sorcery", 169, "Sorcerer (Talent)"), (RH, 171, "Malefic Witches and Warp Tainted Psykers", 171, "Major Arcana"),
                f"Talents: [Sorcerer]({T}sorcerer.md), [Master Sorcerer]({T}master-sorcerer.md), [Minor Arcana]({T}minor-arcana.md), [Major Arcana]({T}major-arcana.md), [Sublime Arts]({T}sublime-arts.md), [Fuelled by Flesh]({T}fuelled-by-flesh.md). "
                f"Powers: [Minor Arcana]({D}minor-arcana-discipline.md), [Major Arcana]({D}major-arcana-discipline.md).",
                "### More from Disciples of the Dark Gods (DH1)", "_Its game rules are the same, but they also allow the powers on p. 26 of that book as sorcery._", (DD, 117, "The Dark Art of Sorcery", 117, "Sorcery Game Mechanics")]}),
    "daemonhosts": ("Daemonhosts", "creating, binding and commanding a daemonhost", {
        "dh1": ["The daemonhost generator of the Core Rulebook, with an example, is on [Daemonhost](../creatures/daemonhost.md).", (RH, 185, "On the Creation of Daemonhosts", 189, None)],
        "dh2": [(EB, 63, "Daemonhosts", 69, None)]}),
    "possession-and-exorcism": ("Possession and Exorcism", "possessed characters, unleashing and mastering the daemon, exorcism", {
        "dh1": ["The attack itself and its effects are on [Possession](../traits/possession.md).", (RH, 70, "Exorcising the Daemon", 70, "Monster Beneath the Skin (Talent)"), (RH, 71, "The Exorcised", 73, None), (RH, 70, "Creating Your Own Daemonic Talents", 70, "Ruin Incarnate (Talent)")],
        "bc": [(TD, 57, "Possessed Heretics", 62, None)],
        "dh2": [(EB, 69, "Daemonic Possession and Exorcism", 73, None)]}),
    "true-names-and-sacred-numbers": ("True Names and Sacred Numbers", "learning and making up True Names, the number of each god", {
        "bc": [(TE, 59, "TRUE NAMES", 60, None), (TE, 58, "SACRED NUMBERS", 59, None)], "dh2": [(C2, 433, "true names", 434, None)]}),
    "dark-pacts": ("Dark Pacts", "striking a bargain, pacts and their boons, the price", {
        "dh1": [(C1, 242, "Servants of the Dark Gods", 246, None)], "bc": [(TE, 57, "DARK PATRONAGE", 58, None)], "dh2": [(EB, 73, "Dark Pacts", 77, None)]}),
    "unholy-relics-and-wards": ("Unholy Relics and Wards", "occult artefacts, pentagramatic wards, Daemonic Remnants", {
        "dh1": [(DD, 120, "Unhallowed Relics, Wards, and Weapons", 121, "Daemon Weapons"), (RH, 175, "Occult Artefacts and Daemon Weapons", 179, "Mech Spider Profile"), "The profile is on [Mech Spider](../creatures/mech-spider.md).",
                (RH, 179, "The Glory of the Emperor In the Light of Dawn", 180, None)],
        "dh2": [(EB, 49, "Daemonic Remnants", 51, None)]}),
}
SEE = {
    "daemon-weapons": "[Chaos Rituals](chaos-rituals.md), [Possession and Exorcism](possession-and-exorcism.md), [Ritual List](ritual-list.md)",
    "chaos-rituals": "[Ritual List](ritual-list.md), [True Names and Sacred Numbers](true-names-and-sacred-numbers.md), [Sorcery](sorcery.md), [Psychic Phenomena](../psychic-rules/psychic-phenomena.md)",
    "ritual-list": "[Chaos Rituals](chaos-rituals.md) for the rules, the modifiers and the price of failure",
    "sorcery": "[Chaos Rituals](chaos-rituals.md), [Dark Pacts](dark-pacts.md), [Using Psychic Powers](../psychic-rules/using-psychic-powers.md)",
    "daemonhosts": "[Chaos Rituals](chaos-rituals.md), [Possession and Exorcism](possession-and-exorcism.md)",
    "possession-and-exorcism": "[Daemonhosts](daemonhosts.md), [Ritual List](ritual-list.md), [Corruption Points](../corruption-and-mutation/corruption-points.md)",
    "true-names-and-sacred-numbers": "[Chaos Rituals](chaos-rituals.md)", "dark-pacts": "[Chaos Rituals](chaos-rituals.md), [Sorcery](sorcery.md)",
    "unholy-relics-and-wards": "[Daemon Weapons](daemon-weapons.md), [Chaos Rituals](chaos-rituals.md), [Profane Objects](../inquisition/profane-objects.md)",
}
# headings that are the first row of a table, or a second copy
FALSE = re.compile(r"(?i)roll d100 effect|† ?modifier condition|roll class of entity.*|roll attribute effect|ritual circumstance modifier|test result|characteristic|unleash|resist|the daemon")
# text: (book, page, pattern, replacement); an empty paragraph goes
TEXT = [
    (RH, 70, r"^active the character is subject.*$", ""), (RH, 163, r"^#### (?=Chaos Rituals$)", "## "), (RH, 164, r" Breaking Mastery$", ""), (RH, 164, r"^(?=Daemons are wilful)", "#### Breaking Mastery\n"),
    (RH, 167, r"^Assume one additional form.*$", "- **0–1 Degrees of Success:** Assume one additional form (Puny size or smaller), no extra powers."), (RH, 167, r"^0–1 Degrees of Success$", ""),
    (RH, 167, r"^(?=Assume two additional forms \(Puny size or smaller\), one)", "- **2–3 Degrees of Success:** "), (RH, 167, r"^2–3 Degrees of Success$", ""),
    (RH, 167, r"^(?=Assume two additional forms \(Puny size or smaller\) and)", "- **4+ Degrees of Success:** "), (RH, 167, r"^4\+ Degrees of Success$", ""),
    (RH, 168, r"^From the Journals of.*$", ""), (RH, 168, r"^In Tsareite Merov.*$", ""), (RH, 168, r"^As to the Tontine.*$", ""),
    (RH, 180, r"^In order wield", "In order to wield"), (RH, 187, r"^•Unbound.*$", "- Unbound Daemonhost: Ordinary (+10)\n- Once-bound Daemonhost: Challenging (+0)\n- Twice-bound Daemonhost: Difficult (–10)\n- Thrice-bound Daemonhost: Hard (–20)"),
    (RH, 187, r"oncebound", "once-bound"), (RH, 186, r"timeconsuming", "time-consuming"), (RH, 179, r"aboard a a spaceship", "aboard a spaceship"), (RH, 187, r"intende—", "intended—"), (RH, 188, r"^(#### Representing a Daemonhost)$", r"\1 in Dark Heresy"), (RH, 188, r"^#### in Dark Heresy$", ""),
    (RH, 175, r"^## Occult Artefacts and Daemon Weapons$", "## Occult Artefacts and Daemon Weapons"),
    (DD, 114, r"^## Chaos Rituals$", "## What Chaos Rituals Are"), (DD, 120, r"Warpimbued", "Warp-imbued"), (DD, 121, r"selfdestruct", "self-destruct"), (DD, 120, r"^\| Name \| Cost.*$", ""),
    (C1, 245, r"^#### Masters of Corruption$", ""), (C1, 245, r"^(?=Many are the Daemons)", "#### Masters of Corruption\n"), (C1, 243, r"^## Your Deal withDarkness$", ""),
    *[(BC, p, rf"^({g} WEAPON ATTRIBUTES) ", r"#### \1\n") for p, g in ((196, "UNALIGNED"), (197, "KHORNE"), (197, "NURGLE"), (199, "SLAANESH"), (199, "TZEENTCH"))],
    (BC, 201, r"^their savage desires\. \(binding", "their savage desires (binding"), (BC, 229, r"^#### (?=Rites and Rituals)", "## "), (BC, 202, r"^## (?=EXAMPLE DAEMON)", "## "),
    (TB, 42, r"^#### (?=Optional New Rule)", "## "), (TB, 42, r"^(?=Escaping the Steel Prison$|A Helping Hand$|An Empty Blade$)", "#### "),
    (TD, 59, r"^## POSSESSED HERETICS$", "## Life as a Possessed Heretic"), (TD, 57, r"^## Possessed$", "## Possessed Heretics"), (TD, 57, r"^## Heretics$", ""),
    (TE, 55, r"^#### (?=Curses$)", "## "), (TE, 55, r"^(?=Learning the Words$|Calling a Curse$|Curing a Curse$|Reap what you have Sown$)", "#### "),
    (EB, 50, r"^Using the Remnant (?=Anyone)", "#### Using the Remnant\n"), (EB, 50, r"nearby mortals\.\.", "nearby mortals."), (EB, 51, r"^Daemon weapon is an", "A Daemon weapon is an"), (EB, 51, r"^–Inquisitor Vullwrath A$", ""),
    (EB, 60, r"^### Daemonic Summoning$", ""), (EB, 60, r"^(?=Several Malefic Daemonology)", "## Daemonic Summoning\n"),
    (EB, 64, r"^† Unbound: Baneful.*$", "Unbound: Baneful Presence (X)†, Brutal Charge (3), Daemonic (4), Dark-sight, Deadly Natural Weapons (Claws)††, Fear (4), From Beyond, Hoverer (5)†††, Size (5), Stuff of Nightmares, Unnatural Strength (5)"),
    (EB, 64, r"^Once-Bound: Baneful.*$", "Once-Bound: Baneful Presence (X)†, Brutal Charge (3), Daemonic (4), Dark-sight, Deadly Natural Weapons (Claws)††, Fear (3), From Beyond, Hoverer (4)†††, Size (5), Stuff of Nightmares, Unnatural Strength (4)"),
    (EB, 64, r"^† Twice-Bound: Baneful.*$", "Twice-Bound: Baneful Presence (X)†, Brutal Charge (3), Daemonic (4), Dark-sight, Deadly Natural Weapons (Claws)††, Fear (3), From Beyond, Hoverer (3)†††, Size (5), Stuff of Nightmares, Unnatural Strength (4)"),
    (EB, 64, r"^† Thrice-Bound: Baneful.*$", "Thrice-Bound: Baneful Presence (X)†, Brutal Charge (3), Daemonic (4), Dark-sight, Deadly Natural Weapons (Claws)††, Fear (2), From Beyond, Hoverer (2)†††, Size (5), Stuff of Nightmares, Unnatural Strength (3)"),
    (EB, 69, r"fullblown", "full-blown"), (EB, 72, r"^### Roleplaying$", "#### Roleplaying Possession"), (EB, 72, r"^### Possession$", ""),
]
# move: (book, page, first words, page, first words of the paragraph it goes behind; "+": it goes on in the middle of the sentence)
MOVE = [
    (RH, 166, "required to spontaneously", 165, "+Researching and understanding"), (RH, 178, "time, only to reappear", 178, "+This small booklet"),
    (RH, 186, "a particular patron)", 186, "+and even less widely"), (RH, 186, "A proscribed tome", 186, "#### Proscribed Works"), (RH, 187, "day, especially if", 186, "+Once the pieces"), (RH, 187, "- Unbound Daemonhost", 186, "Once the pieces"),
    (RH, 187, "The GM should apply", 187, "- Unbound Daemonhost"), (RH, 188, "successful or not", 187, "+The GM should apply"), (RH, 188, "Now, the Acolyte", 187, "The GM should apply"),
    (DD, 115, "the fact that a particular", 114, "+In game terms"), (DD, 115, "the barriers between", 114, "+In game terms"), (C1, 245, "and they fashion", 245, "+The character must serve"),
    (GK, 31, "The Heretic must keep track", 31, "A warp energy simulacrum"), (TD, 61, "If the Heretic wins the Opposed", 61, "When the Daemon attempts to take"),
    (TE, 55, "sleep patterns", 54, "+Effects: If successful, the Curse’s target treats"), (TE, 55, "Bloodline Curse: The Heretic may", 54, "Effects: If successful, the Curse’s target treats"),
    (EB, 60, "as Daemonologists", 60, "+Several Malefic"), (EB, 60, "in the case of Daemon Princes", 60, "+Regardless, learning"), (EB, 60, "If the summoner knows", 60, "Conducting the ritual"),
    (EB, 60, "Should the summoner succeed", 60, "If the summoner knows"), (EB, 60, "Any character who participates", 60, "Should the summoner succeed"), (EB, 60, "Name, he receives", 60, "+The base difficulty"),
]
# tables whose caption stands elsewhere: (book, page, first words of the paragraph it goes behind, table)
PLACE = [(BC, 230, "Many factors both", "6-6"), (DD, 115, "@", "4-2"), (TE, 57, "The existing Rituals", "2-8"), (RH, 181, "@", "5-6"), (C1, 242, "Most who seek", "8-9"), (GK, 30, "The composition of a Heretic", "1-4")]
BOOK = {RH: "The Radical’s Handbook", DD: "Disciples of the Dark Gods", BC: "Core Rulebook", GK: "Game Master’s Kit", TB: "Tome of Blood", TD: "Tome of Decay", TE: "Tome of Excess", TF: "Tome of Fate"}
# weapons of The Radical's Handbook whose "Special Rules" stand under a heading of their own: heading -> page
SPECIAL = {"Anguish": "anguish", "Gore Thirster": "gore-thirster", "The Whispers of Delight": "whisper-of-delight", "The Lash of Bitterness": "lash-of-bitterness", "The Mace of Judgement": "mace-of-judgement", "Midnight": "midnight", "Rot Giver": "rot-giver",
           "Hesht: Granter of Vengeance": "hesht", "The Sceptre of Ten Thousand Moons": "sceptre-of-a-thousand-moons", "The Spear of Countless Eyes": "spear-of-countless-eyes"}
SAME = {(DD, "4-1"): (RH, "5-2"), (DD, "4-4"): (RH, "5-6"), (DD, "4-5"): (RH, "5-5")}          # printed from the Handbook
LOW = re.compile(r"(?i)boons|banes|containing the corruption|using the remnant|the lure of temptation")
CAP = re.compile(r"(?:#+ )?Table (\d+) ?[–-] ?(\d+)\b(?!.*[a-z]\.$)")
LABEL = re.compile(r"(?:^|(?<=[.!?)”…] ))((?:[A-Z][\w’-]+|\d)(?: (?:[\w’&-]+)){0,6}): (?=[A-Z“])")


def repaired(rows, book):
    def at(page, start, what):
        n = [i for i, (p, x) in enumerate(rows) if p == page and x.startswith(start)]
        if len(n) != 1:
            raise SystemExit(f"{book} p. {page}: {what}: {start!r} found {len(n)} times")
        return n[0]
    for b, page, rx, new in TEXT:
        if b == book:
            n = [i for i, (p, x) in enumerate(rows) if p == page and re.search(rx, x)]
            if len(n) != 1 and "$|" not in rx or not n:
                raise SystemExit(f"{book} p. {page}: {rx!r} found {len(n)} times")
            for i in reversed(n):
                rows[i:i + 1] = [(page, y) for y in re.sub(rx, new, rows[i][1]).split("\n#") if y] if "\n- " in new else [(page, y) for y in re.sub(rx, new, rows[i][1]).split("\n") if y]
    for b, page, first, to, behind in MOVE:
        if b == book:
            _, x = rows.pop(at(page, first, "move"))
            k = at(to, behind.lstrip("+"), "behind")
            if behind[0] == "+":
                rows[k] = (rows[k][0], rows[k][1] + " " + x)
            else:
                rows.insert(k + 1, (page, x))
    out = []
    for p, x in rows:                                        # double headings, first rows of tables
        if x.startswith("#") and (FALSE.fullmatch(x.lstrip("# ")) or out and out[-1][1].startswith("#") and sq(out[-1][1]) == sq(x)):
            continue
        out.append((p, x))
    return out


def bare(x):
    """Letters only: roll numbers stand anywhere in the rows of the text layer."""
    return re.sub(r"[^a-z]", "", x.lower())


def labelled(x):
    """Terms at the start of a sentence, with a colon -> a paragraph each, the term bold."""
    if x.startswith(("- ", "|", "**")):
        return [x]
    if x.count("•") > 1 or x.startswith("•"):
        first, *items = [y.strip() for y in x.split("•")]
        return ([*labelled(first)] if first else []) + ["\n".join("- " + re.sub(r"^([A-Z]\w+):", r"**\1:**", y) for y in items if y)]
    cuts = [m.start() for m in LABEL.finditer(x) if m[1] != "Note" and not re.search(r"Table|following", m[1])]
    parts = [x[a:z].strip() for a, z in zip([0, *cuts], [*cuts, len(x)])]
    return [LABEL.sub(r"**\1:** ", y, count=1) if (m := LABEL.match(y)) and not re.search(r"Table|following|^Note$", m[1]) else y for y in parts if y]


def section(rows, book, spec, tables, tag, used, left, labels, words, deeper=0, flat=False):
    body, seen = [], []
    a, first, z, stop = spec
    parts = []
    for p, level, h, xs in stretch(rows, book, a, first, z, stop):
        if CAP.match(h) and parts:                           # a caption set as a heading: the text behind it goes on with the part before
            parts[-1][3].extend([(p, h), *xs])
        else:
            parts.append([p, level, h, list(xs)])
    for n, (p, level, h, xs) in enumerate(parts):
        keep, tabs = [], []
        for q, x in xs:
            if m := CAP.match(x):
                tabs.append(f"{m[1]}-{m[2]}")
                continue
            w = re.findall(r"\w+", x.lower())
            if any(len(sq(x)) > 12 and bare(x) in c for c in words.get((book, q, "cells"), ())) or (not w or sum(y in words.get((book, q), ()) for y in w) >= 0.97 * len(w) and (len(x) < 60 or not re.search(r"[a-z]{3}\. [A-Z]", x) or re.search(r"\d–\d|\+\d\d", x[:200]))) and not x.startswith("- ") or QUOTE.fullmatch(x) \
                    or re.fullmatch(r"[—–] ?[A-Z].{3,120}|“[^”]*” ?[–—].{3,60}|\W*\d*\W*", x) or x.startswith("|"):
                left.append((book, q, x))
                continue
            keep.append(x)
            seen.append(q)
        for b, page, start, num in PLACE:
            if b == book and (start == "@" and n == len(parts) - 1 or any(q == page and x.startswith(start) for q, x in xs)):
                tabs.append(num)
        level = 3 if n == 0 or level < 4 else 5 if LOW.fullmatch(h) or book == BC and 196 <= p <= 200 and not re.search("(?i)attributes|preparation|creating|wrought", h) or book == TD and p == 60 and h != "Daemonic Manifestations" or book == EB and p == 66 and h in ("Khorne", "Tzeentch", "Nurgle", "Slaanesh") else 4
        level = 3 if flat else level + deeper
        body += [f"{'#' * level} {name_of(h)} ({tag})", ""]
        for x in mended(keep):
            ys = labelled(x)
            labels += [(book, m[1]) for y in ys if (m := re.match(r"\*\*(.+?):\*\*", y))]
            body += [z for y in ys for z in (y, "")]
        for num in dict.fromkeys(tabs):
            k = f"{book} {num}"
            if k in tables and k not in used:
                used.add(k)
                seen.append(tables[k]["page"])
                body += table_md(num, tables[k])
    return body, seen


def table_words(tables):
    """(book, page) -> the words of its tables; (book, page, "cells") -> the letters of each cell."""
    words = {}
    for k, t in tables.items():
        words.setdefault((k.split()[0], t["page"]), set()).update(re.findall(r"\w+", " ".join(["table roll d100 effect condition modifier attribute availability degrees of success information gained cp total", t["title"], *t["notes"],
                                                                  *(c for s, h, rs in t["parts"] for r in [[s], h, *rs] for c in r)]).replace("<br>", " ").lower()))
        words.setdefault((k.split()[0], t["page"], "cells"), []).extend(bare(c) for _, _, rs in t["parts"] for r in rs for c in r)
    return words


def sacrificing_infamy(raw_dir, meta, data):
    """The section for entities/rules/infamy.md, written by build_rules_pages.py -> (lines, source lines)."""
    tables = json.loads((data / "dark_arts_tables.json").read_text())
    part, seen = section(repaired(paragraphs(raw_dir, meta[GK]), GK), GK, (30, "inFAmy And COrruptiOn", 31, "end GaMe: The BlaCK CRusade"), tables, "BC", set(), [], [], table_words(tables))
    if f"**Table 1–4: {tables[GK + ' 1-4']['title']}**" not in part:
        raise SystemExit("sacrificing Infamy: its table has no place")
    return [*part, f"_Source: {source_label({'slug': GK, 'line': 'bc'}, meta)}, p. {min(seen)}–{max(seen)}_", ""], [f'  - "bc/{GK} p{p}"' for p in sorted(set(seen))]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    text = {b: repaired(paragraphs(args.raw_dir, meta[b]), b) for b in BOOKS}
    tables = json.loads((args.manifest.parent / "dark_arts_tables.json").read_text())
    words = table_words(tables)
    today, used, left, labels, pages = datetime.date.today().isoformat(), set(), [], [], {}
    for (b, n), (c, m) in SAME.items():
        used.add(f"{b} {n}")
        if f"{b} {n}" in tables and tables[f"{b} {n}"]["parts"] != tables[f"{c} {m}"]["parts"]:
            raise SystemExit(f"{b} {n} is not the same as {c} {m}")

    def cite(b, seen):
        lo, hi = min(seen), max(seen)
        return f"_Source: {source_label({'slug': b, 'line': meta[b]['line']}, meta)}, p. {lo}" + (f"–{hi}" if hi > lo else "") + "_"

    def front(title, slug, kind, lines, src):
        return ["---", f"title: {json.dumps(title)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]",
                f"tags: [rules, dark-arts{', index' if kind == 'index' else ''}, {', '.join('line-' + x for x in lines)}]", "sources:", *src, "---", "", f"# {title}", ""]
    for slug, (title, _, spec) in SPEC.items():
        body, src = [], []
        for ln in spec:
            body += [f"## {LINE_NAMES[ln]}", ""]
            run, deeper = [], 0                              # stretches of one book in a row share a source line
            for i, s in enumerate(spec[ln]):
                if isinstance(s, str):
                    body += [s, ""]
                    deeper = deeper or int(s.startswith("### More from"))
                    continue
                flat = slug == "ritual-list"
                part, seen = section(text[s[0]], s[0], s[1:], tables, f"{ln.upper()}, {BOOK[s[0]]}" if flat else ln.upper(), used, left, labels, words, deeper, flat)
                body += part
                run += seen
                src += [f'  - "{ln}/{s[0]} p{p}"' for p in sorted(set(seen))]
                later = next((x for x in spec[ln][i + 1:] if not isinstance(x, str)), None)
                if later is None or later[0] != s[0]:
                    body += [cite(s[0], run), ""]
                    run = []
        pages[slug] = [*front(title, slug, "rules", list(spec), dict.fromkeys(src)), f"**See also:** {SEE[slug]}", "", *body]
    from build_black_crusade import FOLDER, SPEC as BC_SPEC      # imported here: it uses this module
    more = [[f"[{t}]({s}.md)", "BC", c] for s, (t, c, _) in BC_SPEC.items() if FOLDER[s] == "dark-arts"]
    pages["dark-arts"] = [*front("Dark Arts", "dark-arts", "index", LINES, [f'  - "{meta[b]["line"]}/{b}"' for b in BOOKS if b != GK]),
                          *md(["Page", "Game lines", "Contents"], [[f"[{t}]({s}.md)", ", ".join(x.upper() for x in sp), c] for s, (t, c, sp) in SPEC.items()] + more)]
    used.add(f"{GK} 1-4")                                    # on rules/infamy.md
    weapons, rows = {}, text[RH]
    for h, slug in SPECIAL.items():
        i = next(i for i, (p, x) in enumerate(rows) if 181 <= p <= 184 and x.lstrip("# ") == h and x.startswith("#"))
        i = next(j for j in range(i + 1, len(rows)) if rows[j][1].startswith("#"))
        if rows[i][1] != "#### Special Rules":
            raise SystemExit(f"{h}: {rows[i][1]!r} instead of its special rules")
        j = next((j for j in range(i + 1, len(rows)) if rows[j][1].startswith("#")), len(rows))
        weapons[slug] = (" ".join(x for _, x in rows[i + 1:j]), [p for p, _ in rows[i + 1:j]])
        if not weapons[slug][0].endswith("."):
            raise SystemExit(f"{h}: special rules break off")
    if lost := set(tables) - used:
        raise SystemExit(f"tables without a place: {sorted(lost)}")
    if args.check:
        for s, ls in pages.items():
            print(f"\n## {s} {len(chr(10).join(ls))} | " + " | ".join(x for x in ls if re.match(r"#{2,5} ", x)))
        print("\nWEAPONS", *(f"{k} {v}" for k, v in weapons.items()), sep="\n")
        print("\nLABELS", sorted(set(labels)))
        print("\nLEFT OUT", *left, sep="\n")
    else:
        for s, ls in pages.items():
            write_page(args.out / "dark-arts" / f"{s}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n")
        for slug, (x, seen) in weapons.items():
            path = args.out / "weapons" / f"{slug}.md"
            t = re.sub(r"\n## Special rules\n.*?(?=\n## |\n<!-- errata|\Z)", "", path.read_text(), flags=re.S).rstrip() + "\n"
            k = min(i for i in (t.find("\n## Table notes"), t.find("\n<!-- errata"), len(t)) if i >= 0)
            write_page(path, t[:k].rstrip() + f"\n\n## Special rules\n\n{x}\n\n{cite(RH, seen)}\n" + t[k:])
    print(f"{len(pages)} pages of dark arts, {len(tables)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
