"""build_psychic_rules_pages.py -- general psychic rules in entities/psychic-rules/: using-psychic-powers.md, psychic-phenomena.md, psykers.md, an index.

Runs after build_power_pages.py, which writes psychic-attacks.md and psychic-familiars.md in the same folder.
Every heading, cell and roll range has to be found on its page, or the build stops. --check writes nothing.
"""
import argparse
import datetime
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import LINE_NAMES, source_label  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import page_title, write_page  # noqa: E402

DH1, RT, DW, BC, OW, DH2 = BOOKS = ["dh1-core-rulebook", "rt-corerulebook", "dw-corerulebook", "bc-core-rulebook", "ow-core-rulebook", "dh2-core-rulebook"]
sq = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())                                                              # noqa: E731
# (page, heading as printed, title); "=" in front of the title: the text goes on under the title before it
USING = {
    DH1: [(161, "Measuring Psychic Ability", ""), (161, "Psykers In Dark Heresy", "Psy Rating"), (161, "Am I A Psyker?", ""), (162, "BILITIES A", "Using Psychic Abilities"), (163, "Psychic-Foci", ""), (165, "Overbleed", ""), (165, "Sustaining Psychic Abilities", ""),
          (165, "Sustaining Multiple Powers", ""), (165, "Cumulative Effects", ""), (165, "Detecting Psychic Powers", ""), (165, "Minor Psychic Powers", ""), (165, "The Psychic Disciplines", ""), (165, "Discipline Mastery", "")],
    RT: [(157, "Psychic Ability", ""), (158, "Starting Psy Rating", ""), (158, "Psychic Techniques", ""), (158, "Using Psychic Techniques", ""), (158, "and Psychic Techniques", "Unnatural Characteristics and Psychic Techniques"), (158, "Pushing Psychic Techniques", ""),
         (158, "Focus Power", ""), (159, "Sustaining Multiple Powers", ""), (159, "Cumulative Effects", ""), (159, "Range and Line of Sight", ""), (159, "Opposed Tests and Multiple Targets", ""), (159, "Detecting Psychic Techniques", ""), (159, "of Soul Binding", "Astropaths and the Protection of Soul Binding"),
         (159, "Psychic Disciplines", ""), (160, "Psychic Techniques", "Learning Techniques"), (160, "Discipline Mastery", ""), (160, "Power Scale", "")],
    DW: [(185, "Psychic Powers in Deathwatch", ""), (185, "Psy Ratings", ""), (186, "Using Psychic Powers", ""), (186, "Power Level", ""), (186, "Focus Power Test", ""), (187, "Sustaining Psychic Powers", ""), (187, "Cumulative Effects", ""), (187, "Range and Line of Sight", ""),
         (187, "and Psychic Powers", "Unnatural Characteristics and Psychic Powers"), (187, "Opposed Tests and Multiple Targets", ""), (187, "Detecting Psychic Powers", ""), (190, "Gaining Psychic Powers", ""), (190, "Power Format", ""), (193, "NPC and Enemy Psykers", "")],
    BC: [(206, "Psychic Powers in Black Crusade", ""), (206, "Psy Ratings", ""), (207, "Using Psychic Powers", ""), (207, "Psychic Strength", ""), (208, "Paths to Power", ""), (208, "Blasphemous Incantation", ""), (208, "Corpus Conversion", ""), (209, "Profane Symbols", ""), (209, "Sacrifice", ""),
         (209, "Unnatural Willpower", ""), (209, "Focus Power Test", ""), (209, "Sustaining Psychic Powers", ""), (210, "Cumulative Effects", ""), (210, "Range and Line of Sight", ""), (210, "Corruption", "Corruption Powers"), (210, "Detecting Psychic Powers", ""), (213, "Aligned Powers", ""), (213, "Power Format", "")],
    OW: [(224, "Psychic Powers in Only War", ""), (224, "Psy Ratings", ""), (224, "Using Psychic Powers", ""), (224, "Psychic Strength", ""), (226, "Focus Power Test", ""), (226, "Resisting Enemy Psychic Powers", ""), (226, "Psy Rating in Psychic Powers", ""), (226, "Sustaining Psychic Powers", ""),
         (226, "Cumulative Effects", ""), (226, "Range and Line of Sight", ""), (226, "Detecting Psychic Powers", "")],
    DH2: [(194, "Psy Ratings", ""), (194, "Psy Rating Advances", ""), (195, "Psychic Disciplines", ""), (195, "Using Psychic Powers", ""), (195, "Step 1: Determine Psychic Strength", ""), (195, "Pushing", ""), (195, "Step 2: Make Focus Power Test", ""), (196, "Opposed Focus Power Tests", ""),
          (196, "Resisting Enemy Psychic Powers", ""), (196, "Step 3: Resolve Power Results", ""), (196, "Range and Line of Sight", ""), (196, "Cumulative Effects", ""), (196, "Detecting Psychic Powers", ""), (199, "Psy Ratings in Psychic Powers", ""), (199, "Sustaining Psychic Powers", ""),
          (200, "Gaining Psychic Powers", ""), (200, "Discipline Trees", ""), (200, "Power Format", "")],
}
PHENOMENA = {DH1: [(162, "Psychic Phenomena", ""), (164, "Perils of the Warp", "")], RT: [(160, "Psychic Phenomena", "")], DW: [(187, "Perils of the Warp", "")], BC: [(211, "Psychic Phenomena", "")], OW: [(227, "Psychic Phenomena", "")], DH2: [(196, "Psychic Phenomena", "")]}
KINDS = {
    DH1: [(159, "Types of Psyker", ""), (159, "Astropaths", ""), (159, "Imperial Psykers", ""), (159, "Navigators", ""), (159, "Sacrifices", ""), (160, "Latent Psykers", ""), (161, "Sorcerers", ""), (161, "Untouchables", "")],
    RT: [(155, "Imperial Sanctioned Psykers", ""), (156, "Navigators", ""), (156, "Latent Psykers", ""), (156, "Sacrifices", ""), (157, "Renegade Psykers", ""), (157, "Sorcerers", ""), (157, "The Scholastica Psykana", ""), (157, "Xenos Psykers", ""), (157, "Untouchables", "")],
    DW: [(181, "Psykers in the Imperium", ""), (182, "Scholastica Psykana", ""), (182, "Sanctioned Psykers", ""), (182, "Astropaths", ""), (182, "Disciples of the Dark Gods", ""), (182, "Xenos Psykers", ""), (183, "Space Marine Librarians", ""), (183, "Selection and Training", ""), (183, "Role within the Chapter", ""),
         (184, "Armour and Markings", ""), (184, "The Librarium", ""), (184, "Librarian Ranks", ""), (184, "Lexicanium", ""), (184, "Codiciers", ""), (184, "Epistolaries", ""), (184, "The Chief Librarian", ""), (185, "Codex Librarians", ""), (185, "Black Templars", ""), (185, "Space Wolves", ""),
         (185, "and Speciality Ranks", "Librarian Titles and Speciality Ranks")],
    BC: [(205, "Psykers in the 41st Millennium", ""), (206, "Children of the Warp", ""), (206, "Slaves of the Corpse-Emperor", ""), (206, "Xenos Psykers", ""), (206, "Living Anathema", "")],
    OW: [(223, "Psykers in the Imperial Guard", ""), (223, "Scholastica Psykana", ""), (224, "The Enemy", "")],
    DH2: [(193, "Psykers in the Imperium", ""), (194, "The Roles of Psykers", ""), (194, "Astropaths", ""), (194, "Primaris Psykers", ""), (194, "Unsanctioned Psykers", ""), (194, "Psykers and the Inquisition", "")],
}
F, S = "Make a Focus Power Test, counting Psy Rating as half normal. No chance to manifest Psychic Phenomena.", "+10 to all rolls on the Psychic Phenomena Table, decrease Psy Rating by 1 per power."
DBL = "If the psyker rolls doubles during a Focus Power Test, roll on the Psychic Phenomena Table (see page {})"
BAD = " The psyker is not affected by the result, though those around him may be, unless the result causes Perils of the Warp."
OWB = " The psyker is not affected by the result unless the result causes Perils of the Warp, though those around him may be."
T2 = "Table 6–2: Psychic Phenomena (see page 196)"
STRENGTH = {                                                 # read from the page images: (page, title, goes under, rows)
    DH1: (161, "Table 6–1: Scholastica Psykana Calixis", "Psy Rating", [["Psy Rating", "Telekine", "Telepath/Diviner", "Biomancer", "Pyromancer"], ["1", "Grammatican", "The Crimson Aeon", "Novice Carnate", "Ignis"], ["2", "Rhetorite", "The Golden Aeon", "Novice Sanguis", "Cauterite"],
        ["3", "Dilectate", "The Silver Aeon", "Novice Cognate", "Pyrist"], ["4", "Trigmestus", "The Hermetic Aeon", "Novice Tuitus", "Cinorator"], ["5", "Quadrivite", "The Silent Aeon", "Novice Spiritus", "Incandate"], ["6", "Iptissimus", "The Spectral Aeon", "Novice Tenebrae", "Crematist"]]),
    RT: (158, "Table 6–1: Psychic Strength", "Using Psychic Techniques", [["Class of Psyker", "Fettered (Psy Rating/2)", "Unfettered (Psy Rating)", "Push (Psy Rating +1 to +3/+4)", "Sustaining Multiple Powers"],
        ["Astropaths and other Sanctioned Psykers", "No check, the power is activated.", DBL.format(160) + ".", "Make a check against the Psychic Phenomena Table at +5 per +1 rating desired, up to a maximum of +3/+15.", "+10 to all rolls on the Psychic Phenomena Table"],
        ["Renegade Psykers And Sorcerers", "No check, the power is activated.", DBL.format(160) + ", add +5 per Psy Rating used.", "Make a check against the Psychic Phenomena Table at +10 per +1 rating desired, up to a maximum of +4/+40.", "+10 to all rolls on the Psychic Phenomena Table"]]),
    BC: (207, "Table 6–1: Psychic Strength", "Psychic Strength", [["Class of Psyker", "Fettered (Psy Rating/2)", "Unfettered (Psy Rating)", "Push (Psy Rating +1 to +3/+4)", "Sustaining Powers"],
        ["Bound: Chaos Space Marine sorcerers, Librarians, and sanctioned mortal psykers such as Astropaths.", F, DBL.format(160) + ".", "May add up to +3 to Psy Rating when Pushing. Roll on the Psychic Phenomena Table, adding +10 to the total.", S],
        ["Unbound: Wyrds, renegade psykers and mortal sorcerers", F, DBL.format(160) + ", adding +10 to the total.", "May add up to +5 to Psy Rating. Make a check against the Psychic Phenomena Table at +5 per +1 rating desired, up to a maximum of +5/+25.", S],
        ["Daemonic: psychic daemons, Daemonhosts, and daemon princes", "May not use powers at the fettered level.", DBL.format(160) + ", adding +10 to the total." + BAD,
         "May add up to +4 to Psy Rating. Make a check against the Psychic Phenomena Table at +10 per +1 rating desired, up to a maximum of +4/+40." + BAD, S + BAD]]),
    OW: (225, "Table 7–1: Psychic Strength", "Psychic Strength", [["Class of Psyker", "Fettered (Psy Rating/2)", "Unfettered (Psy Rating)", "Push (Psy Rating +1 to +3/+4/+5)", "Sustaining Powers"],
        ["Bound: Sanctioned Psykers and Astropaths, sorcerers, Librarians, and Chaos Space Marines", F, DBL.format(227) + ".", "May add up to +3 to Psy Rating when Pushing. Roll on the Psychic Phenomena Table, adding +10 to the total.", S],
        ["Unbound: Wyrds, renegade psykers and mortal sorcerers", F, DBL.format(227) + ", adding +10 to the total.", "May add up to +5 to Psy Rating. Roll on the Psychic Phenomena Table at +5 per +1 PR added, up to a maximum of +25.", S],
        ["Daemonic: psychic daemons, Daemonhosts, and daemon princes", "May not use powers at the Fettered level.", DBL.format(227) + ", adding +10 to the total." + OWB,
         "May add up to +4 to Psy Rating. Roll on the Psychic Phenomena Table at +10 per +1 PR added, up to a maximum of +40." + OWB, S + OWB]]),
    DH2: (196, "Table 6–1: Psychic Strength", "Pushing", [["Class of Psyker", "Normal Strength (Psy Rating or Lower)", "Push (Psy Rating +2/3/4)", "Sustaining Powers"],
        ["Bound: Sanctioned psykers, Astropaths, sorcerers, Librarians, Chaos Space Marines, and xenos psykers", f"If the psyker rolls doubles during a Focus Power test, he must roll on {T2}.", f"Can add up to +2 PR. If the psyker rolls anything but doubles during Focus Power test, roll on {T2}.",
         f"+10 to all rolls on {T2}, decrease psy rating by 1 per power."],
        ["Unbound: Wyrds, unsanctioned psykers, and mortal sorcerers", f"If the psyker rolls doubles during a Focus Power test, roll on {T2} adding +10 to the total.", f"Can add up to +4 to PR. Roll on {T2} at +5 per +1 PR added, up to a maximum of +20.",
         f"+10 to all rolls on {T2}, decrease psy rating by 1 per power."],
        ["Daemonic: Psychic Daemons, Daemonhosts, and Daemon Princes", f"If the psyker rolls doubles during a Focus Power test, roll on {T2}, adding +10 to the total. He is not affected unless it causes Perils of the Warp, though those around him might be.",
         f"Can add up to +3 to PR. Roll on {T2} at +10 per +1 PR added, up to a maximum of +30. He is not affected unless it causes Perils of the Warp, though those around him might be.",
         f"+10 to all rolls on {T2}, decrease psy rating by 1 per power. He is not affected by the result unless the result causes Perils of the Warp, though those around him might be."]]),
}
P1 = "01–03 04–05 06–08 09–11 12–14 15–17 18–20 21–23 24–26 27–29 30–32 33–35 36–38 39–41 42–44 45–47 48–50 51–53 54–56 57–59 60–62 63–65 66–68 69–71 72–74 75+"
N1 = ("Dark Foreboding|Warp Echo|Unholy Stench|Mind Warp|Hoarfrost|Aura of Taint|Memory Worm|Spoilage|Haunting Breeze|Veil of Darkness|Distorted Reflections|Breath Leech|Daemonic Mask|Unnatural Decay|Spectral Gale|Bloody Tears|"
      "The Earth Protests|Actinic Discharge|Warp Ghosts|Falling Upwards|Banshee Howl|The Furies|Shadow of the Warp|Tech Scorn|Warp Madness|Perils of the Warp")
P2 = "01–05 06–09 10–13 14–18 19–24 25–30 31–38 39–46 47–55 56–58 59–67 68–72 73–78 79–82 83–86 87–90 91–99 00"
N2 = ("The Gibbering|Warp Burn|Psychic Concussion|Psy Blast|Soul Sear|Locked In|Chronological Incontinence|Psychic Mirror|Warp Whispers|Vice Versa|Dark Summoning|Rending the Veil|Blood Rain|Cataclysmic Blast|Mass Possession|Reality Quake|Grand Possession|Annihilation")
ROLLS = {                                                    # (page, title, names, ranges); DW holds its tables as tables
    DH1: [(163, "Table 6–2: Psychic Phenomena", N1.replace("Unholy Stench|Mind Warp|Hoarfrost|Aura of Taint", "Ethereal Stench|Mounting Paranoia|Grave Chill|Unnatural Aura").replace("Reflections", "Reflection").replace("Actinic", "Psy"),
           P1.replace("01–03 04–05 06–08 09–11", "1–3 3–5 6–8 9–11").replace("54–56", "5–56")),
          (164, "Table 6–3: Perils of the Warp", N2.replace("Psy Blast", "Psy-Blast").replace("Rending the Veil", "Ethereal Storm").replace("Reality Quake|Grand Possession|Annihilation", "The Surly Bonds of Earth|Daemonhost|Warp Feast"),
           P2.replace("56–58 59–67", "56–61 62–67").replace(" 00", " 100"))],
    RT: [(161, "Table 6–2: Psychic Phenomena", N1.replace("Actinic", "Psy"), P1), (162, "Table 6–3: Perils of the Warp", N2.replace("Psy Blast", "Psy-Blast").replace("Grand Possession|Annihilation", "Lost to the Warp|Destruction"), P2)],
    DW: [(188, "Table 6–1: Psychic Phenomena", None, None), (189, "Table 6–2: Perils of the Warp", None, None)],
    BC: [(211, "Table 6–2: Psychic Phenomena", N1, P1), (212, "Table 6–3: Perils of the Warp", N2, P2)],
    OW: [(228, "Table 7–2: Psychic Phenomena", N1, P1), (229, "Table 7–3: Perils of the Warp", N2, P2)],
    DH2: [(197, "Table 6–2: Psychic Phenomena", N1, P1), (198, "Table 6–3: Perils of the Warp", N2.replace("Mass Possession", "Mass Incursion").replace("Grand Possession", "Grand Incursion"), P2.replace(" 00", " 100+"))],
}
ERRATA = {                                                   # (book, page, first words, number of paragraphs)
    DH1: [("dh1-darkheresy-errata-v3-0", 9, "The first paragraph in the Using Psychic Powers section", 1)],
    RT: [("rt-errata-v-1-4-hq", 4, "Using Psychic Techniques (page 157):", 1), ("rt-errata-v-1-4-hq", 4, "Focus Power (page 157):", 7)],
    DW: [("dw-living-errata-v1-1", 3, "Example (page 185):", 1), ("dw-living-errata-v1-1", 3, "Focus Power Test (page 185):", 1), ("dw-living-errata-v1-1", 4, "Psychic Powers and Righteous Fury (page 186):", 1)],
    BC: [("bc-errata-english-cs3-hq", 3, "Psychic Strength (page 207):", 1)],
}
DROP = re.compile(r"[“‘].*|— Scholastica Psykana aphorism\. T|hoirs C thic .*|[–—-] ?[A-Z][^.]*\.?$|W$|T$|th [–—].*|Table \d.*|Roll Effect.*|EXAMPLE$|D100 .*")


def md(rows, first="---"):
    return ["| " + " | ".join(rows[0]) + " |", "|" + f"{first}|" * len(rows[0]), *("| " + " | ".join(r) + " |" for r in rows[1:]), ""]


def bold(x):
    return re.sub(r"^((?:Bound|Unbound|Daemonic)):", r"**\1:**", x)


def cells(rows, book):
    """The table of STRENGTH, after a check of every cell against its page; and the paragraphs it is made of."""
    page, title, _, t = STRENGTH[book]
    on = [x for p, x in rows if p == page]
    text = sq(" ".join(on))
    for c in (c for r in t[1:] for c in r):
        c2 = [c] if sq(c) in text else re.split(r"(?<=\.) (?=The psyker is not|He is not)|(?<=:) ", c)
        if gone := [x for x in c2 if sq(x) not in text]:
            raise SystemExit(f"{book} p. {page}, {title}: not on the page: {gone}")
    whole = sq(" ".join(c for r in t for c in r))
    parts = {x for x in on if not x.startswith("#") and len(x) < 420 and (sq(x) in whole or sq(re.sub(r"^.*?Sustaining Powers ", "", x)) in whole)}
    return title, [[bold(c) for c in r] for r in t], parts


def section(rows, page, heading, junk):
    """Paragraphs under a heading up to the next one; examples stay with the rule."""
    at = [n for n, (p, x) in enumerate(rows) if p == page and x.startswith("#") and sq(x) == sq(heading)]
    if not at:
        raise SystemExit(f"p. {page}: no heading {heading!r}")
    out, last, example = [], page, False
    for p, x in rows[at[-1] + 1:]:
        if x.startswith("#"):
            if sq(x) == "example":
                example = True
                continue
            break
        if x == "EXAMPLE":
            example = True
            continue
        if re.match(r"(?:1–3 |Roll Effect 01–05 )?(?:Dark Foreboding|The Gibbering): ", x):       # the roll tables follow
            break
        if DROP.fullmatch(x) or x in junk or x.startswith(("|", "encompass, but there are many more")):      # the last one: see below
            continue
        out.append(("**Example:** " if example else "") + x)
        example, last = False, p
    if sq(heading) == "npcandenemypsykers":                  # DW: the sidebar's text stands further down, the end of Augury in its place
        out = [x for p, x in rows if p == page and x.startswith("The majority of the powers presented in this chapter")]
    if out and out[-1].endswith("that Discipline may"):      # RT: goes on behind the sidebar on Astropaths
        out[-1] += " " + next(x for p, x in rows if p == page + 1 and x.startswith("encompass, but"))
        last = page + 1
    if not out:
        raise SystemExit(f"p. {page}: nothing under {heading!r}")
    return out, last


def steps(xs):
    """Run-in lists ("• Fettered: ... • Push: ...", "Step 1: ...", "Name: ... Action: ...") get lines of their own."""
    out = []
    for x in xs:
        x = re.sub(r" (?=Step [123]: )", " • ", x)
        x = re.sub(r"(?:^|(?<=\.) )(?=(?:Biomancy|Divination|Pyromancy|Telekinetics|Telekinesis|Telepathy): The art)", " • ", re.sub(r"(?:^|\s)[-•] (?=(?:Divination|Telekinesis|Telepathy): The art)", " ", x))
        x = x.replace(" Each psyker using the rules in this Chapter", "\n\nEach psyker using the rules in this Chapter")
        head, *items = re.split(r"\s*• ?", x)
        out += [head] if head else []
        if items:
            items = [i.strip() for i in items if i.strip()]
            out.append("\n".join("- " + re.sub(r"^((?:Step \d: )?[A-Z][^:.]{2,60}(?:\([^)]*\))?):", r"**\1:**", i) for i in items))
    return out


FIELD = re.compile(r"(?:^|(?<=[.”):] ))((?:Alternate Names|Name|Value|Prerequisites?|Action|Focus Power(?: Test)?|Range|Sustained|Subtype|Opposed|Description|Effects?|Special|Psychic Phenomena)): (?=[A-Z])")


def fields(xs):
    text = " ".join(xs)
    at = list(FIELD.finditer(text))
    if len(at) < 3:
        return xs
    return [text[:at[0].start()].strip(), "\n".join(f"- **{m[1]}:** {text[m.end():n.start() if n else len(text)].strip()}" for m, n in zip(at, at[1:] + [None]))]


def roll_table(rows, book, page, title, names, rolls):
    on = [x for p, x in rows if p == page]
    i = next(n for n, x in enumerate(on) if sq(x).startswith(sq(title)))
    if not names:
        t = next(x for x in on[i:] if x.startswith("|"))
        r = [[c.strip() for c in y.strip().strip("|").split("|")] for y in re.sub(r"\s*\| \|", " |\n|", t).split("\n")]
        return [["Roll", "Effect"]] + [[a, re.sub(r"^([^:]{3,40}): ?", r"**\1:** ", b)] for a, b in r[2:]]
    names, rolls = names.split("|"), rolls.split()
    start = next(n for n, x in enumerate(on) if n >= i and re.search(rf"{re.escape(names[0])}: ?", x))
    text = re.sub(r"^.*?Roll Effect ", "", " ".join(x for x in on[start:] if not x.startswith("#")))
    if book == BC and title.endswith("Phenomena"):
        text = " ".join(x for x in on[start:] if not x.startswith("#"))
    for r in rolls:
        a, _, b = r.partition("–")
        rx = rf"(?<![\w–-]){a} ?[–-] ?{b}(?![\w–-]) ?" if b else rf"(?<![\w–(+-]){re.escape(r)}(?![\w+]) ?"
        text, n = re.subn(rx, "", text)
        if n != 1:
            raise SystemExit(f"{book} {title}: range {r} found {n} times")
    cuts = []
    for n in names:
        m = next((m for m in re.finditer(rf"{re.escape(n)}: ?", text) if not cuts or m.start() > cuts[-1][0]), None)
        if not m:
            raise SystemExit(f"{book} {title}: no {n}")
        cuts.append((m.start(), m.end()))
    if text[:cuts[0][0]].strip():
        raise SystemExit(f"{book} {title}: text in front of the first row: {text[:cuts[0][0]]!r}")
    out = [["Roll", "Effect"]]
    for r, n, (_, a), z in zip(rolls, names, cuts, [c[0] for c in cuts[1:]] + [len(text)]):
        x = re.sub(r"\s+", " ", text[a:z]).strip().replace(" )", ")").replace(" ,", ",").replace(" .", ".").replace("Testor", "Test or").replace("Hde is", "He is")
        out.append([r, f"**{n}:** {x}"])
    return out


NAVIS = "rt-the-navis-primer"
ASTRO = {                                                    # read from the page images: (page, title, goes under, rows)
    "2–15": (44, "Table 2–15: Astropathic Signals and Broadcasts", "THE PROJECTION", [["Time", "Distance to Recipient", "Required PR", "Base Difficulty (Focused)", "Base Difficulty (Broadcast)"], ["Instant", "Orbit", "2", "Routine (+20)", "Challenging (+0)"],
        ["1d5 Rounds", "Nearby Solar", "2", "Ordinary (+10)", "Difficult (–10)"], ["1d10 Rounds", "Distant Solar", "3", "Challenging (+0)", "Hard (–20)"], ["1d10 Minutes", "Nearby System", "6", "Difficult (–10)", "Very Hard (–30)"],
        ["1d5 Hours", "Sub Sector", "10", "Hard (–20)", "Arduous (–40)"], ["1d5 Weeks", "Sector", "15", "Very Hard (–30)", "Punishing (–50)"], ["1d5 Months", "Segmentum", "18", "Arduous (–40)", "Hellish (–60)"]]),
    "2–16": (45, "Table 2–16: Warp Effects", "Warp Effects", [["1d100", "Result"],
        ["01–07", "The Astropath remains in calm repose except for the odd twitching finger, a nervous tick above the eye, or drip of spittle from his slack mouth."],
        ["08–14", "The Astropath sweats an unusual substance: blood, honey, stinking pus, fragrant oil, sour milk, or some other unexpected secretion."],
        ["15–21", "The Astropath vomits a torrent of anomalous objects from his screaming mouth: for example, a swarm of tiny insects or maggots, a clatter of metal objects such as pins or razors, a flood of gore (not his own), or a seemingly endless flow of long human hair. Anyone else who witnesses this bizarre occurrence must make a Routine (+20) Willpower Test or gain 1 Insanity Point."],
        ["22–28", "The Astropath’s body lifts itself up and begins dancing liked a crazed marionette. Unless he is secured by others, he suffers 1d5–2 Fatigue (to a minimum of 0) as soon as he emerges from his trance."],
        ["29–35", "The Astropath claws at his own flesh, screams blasphemous invective, and gnashes his teeth wildly. Unless he is stopped, he suffers 1d5 Rending Damage that is not reduced by Armour or Toughness Bonus by the time he emerges from his trance."],
        ["36–42", "The Astropath’s flesh erupts in pustules and boils and his body writhes as though in agony. When he emerges from his trance, he suffers a –10 penalty to all Toughness Tests he makes for the next 1d10 days, representing the effects of this mysterious illness."],
        ["43–49", "The Astropath’s body jerks to its feet and begins flinging itself at walls, smashing into nearby objects as though to dash itself to pieces. Unless restrained, the Astropath suffers 1d10 Impact Damage that is not reduced by Armour or Toughness Bonus by the time he emerges from his trance."],
        ["50–56", "The Astropath yells out a stream of gibberish in an unknown tongue. Any character listening to the entire diatribe can attempt an Arduous (–40) Logic Test to try to work out the general meaning of the words, but the effort might take a toll on his sanity and he must also take a Fear Test against a Fear Rating of 0 (Disturbing). The GM should decide the meaning, but the words are usually some sort of prophecy that might help or hinder the Explorers as he sees fit."],
        ["57–63", "The Astropath’s features seem to melt into a horrific parody of a human face. Anyone witnessing this event must make a Fear Test against a Fear Rating of 2 (Horrifying). The Astropath’s features return to normal as soon as he emerges from his meditation."],
        ["64–75", "The Astropath’s muscles contort in weird angles. His head might slowly swivel 360 degrees, his arms or legs might twist as though he had no bones, his torso might arch until he is literally bent double. Anyone else witnessing these supernatural contortions must take a Fear Test against a Fear Rating of 0 (Disturbing). The Astropath suffers 1d5 Rending Damage that is not reduced by Armour or Toughness Bonus and 1d5 Fatigue as soon as he emerges from his meditation."],
        ["76–00", "The Astropath’s body begins to rise and levitates on the spot, lifting 1d5 metres off the ground as Warp energy pours from his blind eyes and screaming mouth. The Astropath drops when he emerges from his trance, and may suffer falling Damage unless lowered gently to the floor by others (see page 261 of the ROGUE TRADER Core Rulebook), but anyone who touches the Astropath while he is in this state must make a Hard (–20) Willpower Test or gain 1d5 Insanity Points."]]),
    "2–17": (46, "Table 2–17: Message Coherency", "Coherency", [["Test Results", "Coherency of Astrotelepathic Message"], ["2+ Degrees of Success", "The message is crystal clear. The recipient Astropath gains a +10 bonus to his test to decipher the message."], ["1 Degree of Success", "The message is clear."],
        ["Success", "The message is understandable, but a few concepts might be slightly confusing. The recipient Astropath suffers a –5 penalty to his Test to decipher the message."],
        ["Failure", "The message can be understood only by careful analysis. The recipient Astropath suffers a –10 penalty to his Test to decipher the message and adds 1d5 hours to the time he must spend to decipher it."],
        ["1 Degree of Failure", "The message is garbled and very difficult to interpret. The recipient Astropath suffers a –20 penalty to his Test to decipher the message and adds 1d5 hours to the time he must spend to decipher it."],
        ["2+ Degrees of Failure", "The message is almost impossible to understand and requires great effort to unpick the conflicting interpretations. The recipient Astropath suffers a –30 penalty to his Test to decipher the message and adds 1d10 hours to the time he must spend to decipher it."]]),
    "2–18": (46, "Table 2–18: Message Interception", "Interception", [["Results of Opposed Test", "Effect on Message"],
        ["Interceptor wins by 2+ Degrees of Success", "The interceptor decodes the message and understands it completely. He (or she, or it) either simply destroys the message or corrupts it, changing as much of the contents as he sees fit."],
        ["Interceptor wins by 1 Degree of Success", "The interceptor only partially understands the message, and either ensures that it never reaches the intended recipient or changes part of the message as he sees fit."],
        ["Interceptor wins", "The interceptor does not understand the message, but still ensures that the intended recipient never receives it."], ["Interceptor loses", "No effect."],
        ["Interceptor loses by 2-3 Degrees of Failure", "The sender is alerted to the interceptor’s presence, and may make a Challenging (+0) Perception Test to learn something about the would-be interceptor’s identity."],
        ["Interceptor loses by 4+ Degrees of Failure", "The sender becomes aware of the interceptor, and may make a Routine (+20) Perception Test to learn something about the would-be interceptor’s identity and his general position (if he is in the Materium) or make an Opposed Willpower Test against the interceptor. If the sender wins the Opposed Test, he inflicts 1d5 + Willpower Bonus Energy Damage on the interceptor, ignoring Armour and Toughness Bonus."]]),
    "2–19": (47, "Table 2–19: Deciphering The Message", "Deciphering the Signal", [["Test Results", "Time Required/Other Effects"], ["2+ Degrees of Success", "1d5 hours; the message is clear"], ["1 Degree of Success", "1d10 hours; the message is clear"],
        ["Success", "2d10 hours; the message is mostly clear with only a few pieces lost"], ["Failure", "2d10 hours; the receiver only understands 1/2 of the message"], ["1 Degree of Failure", "2d10 hours; the receiver only understands 1/4 of the message"],
        ["2+ Degrees of Failure", "1d10 hours; the Astropath cannot decipher the meaning of the message"]]),
    "2–20": (47, "Table 2–20: First Responders", "MAYDAY! MAYDAY!", [["1d100 Roll", "Time Elapsed", "Recipient is..."], ["01-10", "1d5 months", "...in a nearby segmentum"], ["11-25", "1d5 weeks", "...in a nearby sector"], ["26-40", "1d5 hours", "...in a nearby sub-sector"],
        ["41-60", "1d10 minutes", "...in a nearby system"], ["61-80", "1d10 Rounds", "...in a distant solar system"], ["81-100", "1d5 Rounds", "...in a nearby solar system"], ["101+", "Instant", "...in the same orbit"]]),
}


def astropathic(rows):
    """The Navis Primer p. 43-47 -> markdown lines. What stands in a table on the page has to have the same letters as ASTRO."""
    parts, table, got = [], False, {p: "" for p in (44, 45, 46, 47)}
    start = next(n for n, (p, x) in enumerate(rows) if p == 43 and x == "## A Beacon in the Void")
    for p, x in rows[start:]:
        if p > 47:
            break
        if x.startswith("#"):
            table = False
            parts.append((x.startswith("## "), x.lstrip("# "), []))
            continue
        table = table or bool(re.match(r"Table 2–\d\d: ", x))
        late = x.startswith("The Astropath remains in calm repose")      # the rows of Table 2-16 stand under "Warp Effects"
        table = table or late
        if x.startswith("he is in a dire situation"):        # goes on behind the tables and the sidebar
            next(xs for _, h, xs in parts if h == "Broadcast Messages").append(x)
        elif x.startswith("Power Test for Astral Telepathy"):
            parts[-1][2].append(x)
        elif table:
            got[p] += x
        else:
            parts[-1][2].append(x)
    for p, text in got.items():
        want = "".join(t + "".join(c for r in rs for c in r) for q, t, _, rs in ASTRO.values() if q == p)
        a, b = Counter(sq(text)), Counter(sq(want))
        if a != b:
            raise SystemExit(f"{NAVIS} p. {p}: letters differ from the page: page has more {dict(a - b)}, table has more {dict(b - a)}")
    out, used = [], set()
    for big, h, xs in parts:
        name = "Mayday! Mayday!" if h.startswith("MAYDAY") else h.title().replace(" Of ", " of ").replace(" The ", " the ") if h.isupper() else h
        if out:
            out += [("## " if big or h.isupper() and not h.startswith("MAYDAY") else "### ") + name, ""]
        out += [y for x in mended(xs) for y in (x, "")]
        for k, (_, t, under, rs) in ASTRO.items():
            if under == h:
                used.add(k)
                out += [f"**{t}**", ""] + md(rs)
    if len(used) != len(ASTRO):
        raise SystemExit(f"tables without a place: {set(ASTRO) - used}")
    return out


OW_PERILS = "../creatures/weirdboy.md#perils-of-the-waaagh-table-11-1"


def waaagh(rows, tables):
    """The Navis Primer p. 59-60 -> markdown lines. The rolls stand apart from their results on the page, so the tables are read from the page
    images (data/waaagh_tables.json); they have to have the same letters as the page."""
    intro = [next(x for p, x in rows if p == 59 and x.startswith(s)) for s in ("The powers of Weirdboyz are unpredictable", "accumulated power can find no other")]
    out = [" ".join(intro), ""]
    for t in tables:
        got = sq("".join(x for p, x in rows if p == t["page"] and x not in intro and not x.startswith("#")))
        got += t.get("not_in_text", "")                      # printed on the page, but missing in the text of the PDF
        want = sq(t["title"] + "Roll Effect" + "".join(c for r in t["rows"] for c in r))
        a, b = Counter(got), Counter(want)
        if a != b:
            raise SystemExit(f"{NAVIS} p. {t['page']}: letters differ from the page: page has more {dict(a - b)}, table has more {dict(b - a)}")
        out += [f"### {t['heading']} (RT)", "", f"**{t['title']}**", ""]
        out += md([["Roll", "Effect"], *([r, f"**{n}:** {x}"] for r, n, x in t["rows"])])
    text = "\n".join(out)
    for old, new in (("the Deff Wave Psychic", "the [Deff Wave](../psychic-powers/deff-wave.md) Psychic"), ("2d10 Squigs", "2d10 [Squigs](../creatures/squig.md)")):
        if text.count(old) != 1:
            raise SystemExit(f"{NAVIS}: {old!r} found {text.count(old)} times")
        text = text.replace(old, new)
    return text.split("\n")


EXCESS = "bc-tome-of-excess"
RANDOM = [(DH1, 150, "Table 5–15: Random Psychic Powers", 36), (EXCESS, 43, "Table 2–7: Random Psychic Powers", 18), (OW, 200, "Table 6–22: Spook Effects", 25), (DH2, 175, "Table 5–16: Spook Effects", 25)]
NO_POWER = {(DH1, "Enhance Phenomena"), (DH1, "Time Skip")}      # in the table, but the book describes no such power


def random_powers(text, meta, folder, cite):
    """The tables that give a random power (Spook, Wyrds) -> markdown lines; every power is linked to its page."""
    plain = lambda n: sq(unicodedata.normalize("NFKD", n))                                 # noqa: E731  "Déjà vu"
    at = {}
    for f in sorted(folder.glob("*.md")):
        t = f.read_text()
        lines = re.search(r"(?m)^lines: \[(.*)\]$", t)[1].split(", ")
        also = re.search(r"(?m)^aliases: (\[.*\])$", t)
        for n in [re.sub(r" \(.*\)$", "", page_title(t)), *(json.loads(also[1]) if also else [])]:
            for x in lines:
                at.setdefault((x, plain(n)), set()).add(f.name)
    out = []
    for b, p, title, count in RANDOM:
        on = [x for q, x in text[b] if q == p]
        i = next(n for n, x in enumerate(on) if sq(x) == sq(title))
        end = next((n for n in range(i + 1, len(on)) if on[n].startswith("#")), len(on))
        rows = re.findall(r"(\d+)[–-](\d+) (.+?)(?= \d+[–-]\d+ |$)", " ".join(on[i + 1:end]))
        last = 0
        for a, z, _ in rows:                                 # the ranges have to follow each other from 1 to 100
            if int(a) != last + 1:
                raise SystemExit(f"{b} {title}: {a} after {last}")
            last = int(z) or 100
        if len(rows) != count or last != 100:
            raise SystemExit(f"{b} {title}: {len(rows)} rows, up to {last}")
        table, line = [["Roll", "Power"]], meta[b]["line"]
        for a, z, n in rows:
            hit = at.get((line, plain(n)), set())
            if len(hit) != 1 and not re.match(r"Roll |Pick |Gain ", n) and (b, n) not in NO_POWER:
                raise SystemExit(f"{b} {title}: {n!r} has the pages {hit}")
            table.append([f"{a}–{z}", f"[{n}](../psychic-powers/{hit.pop()})" if len(hit) == 1 else n + "†" * ((b, n) in NO_POWER)])
        out += [f"## {LINE_NAMES[line]}", "", f"### {title.split(': ')[1]} ({line.upper()})", "", f"**{title}**", "", *md(table)]
        out += ["† The book has no description of this power.", ""] if any(b == x for x, _ in NO_POWER) else []
        out += [cite(b, p, p), ""]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    text = {b: paragraphs(args.raw_dir, meta[b]) for b in [*BOOKS, EXCESS, *{e[0] for v in ERRATA.values() for e in v}]}
    today, folder = datetime.date.today().isoformat(), args.out / "psychic-rules"
    cite = lambda b, a, z: f"_Source: {source_label({'slug': b, 'line': meta[b]['line']}, meta)}, p. {a}" + (f"–{z}" if z > a else "") + "_"      # noqa: E731
    pages = {}

    def page(slug, title, intro, spec):
        body, src = [], []
        for b in BOOKS:
            tag, seen = meta[b]["line"].upper(), []
            body += [f"## {LINE_NAMES[meta[b]['line']]}", ""]
            table = cells(text[b], b) if b in STRENGTH else None
            for p, h, name in spec[b]:
                xs, last = section(text[b], p, h, table[2] if table else ())
                xs, name = mended(xs), name or h
                xs = fields(xs) if name == "Power Format" else steps(xs)
                seen += [p, last]
                body += [f"### {name} ({tag})", ""] + [y for x in xs for y in (x, "")]
                if slug == "using-psychic-powers" and table and STRENGTH[b][2] == name:
                    body += [f"**{table[0]}**", ""] + md(table[1])
                    seen.append(STRENGTH[b][0])
            if slug == "psychic-phenomena":
                for p, t, names, rolls in ROLLS[b]:
                    body += [f"### {t.split(': ')[1]} Table ({tag})", "", f"**{t}**", ""] + md(roll_table(text[b], b, p, t, names, rolls))
                    seen.append(p)
            body += [cite(b, min(seen), max(seen)), ""]
            src += [f'  - "{meta[b]["line"]}/{b} p{p}"' for p in sorted(set(seen))]
            for n, (e, p, start, count) in enumerate(ERRATA.get(b, []) if slug == "using-psychic-powers" else []):
                at = [i for i, (q, x) in enumerate(text[e]) if q == p and x.startswith(start)]
                if len(at) != 1:
                    raise SystemExit(f"{e} p. {p}: {start!r} found {len(at)} times")
                body += [f"### Errata ({tag})", ""] if n == 0 else []
                body += [y for _, x in text[e][at[0]:at[0] + count] for y in (x, "")] + [cite(e, p, p), ""]
                src.append(f'  - "{meta[e]["line"]}/{e} p{p}"')
        lines = [meta[b]["line"] for b in BOOKS]
        pages[slug] = "\n".join(["---", f"title: {json.dumps(title)}", f"slug: {slug}", "type: psychic-rules", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", f"tags: [psychic-rules, {', '.join('line-' + x for x in lines)}]",
                                 "sources:", *dict.fromkeys(src), "---", "", f"# {title}", "", *intro, "", *body])
    page("using-psychic-powers", "Using Psychic Powers", ["**See also:** [Psychic Phenomena and Perils of the Warp](psychic-phenomena.md), [Psychic Attacks](psychic-attacks.md), [Psykers](psykers.md)"], USING)
    page("psychic-phenomena", "Psychic Phenomena and Perils of the Warp", ["**See also:** [Using Psychic Powers](using-psychic-powers.md). Ork Weirdboyz roll on tables of their own: [Perils of Da Waaagh!](perils-of-da-waaagh.md)"], PHENOMENA)
    page("psykers", "Psykers", ["Kinds of psyker and their place in the galaxy. The rules are on [Using Psychic Powers](using-psychic-powers.md)."], KINDS)
    pages["astropathic-messages"] = "\n".join(["---", 'title: "Astropathic Messages"', "slug: astropathic-messages", "type: psychic-rules", f"created: {today}", f"updated: {today}", "lines: [rt]", "tags: [psychic-rules, line-rt]", "sources:",
                                             *(f'  - "rt/{NAVIS} p{p}"' for p in range(43, 48)), "---", "", "# Astropathic Messages", "", "**See also:** [Using Psychic Powers](using-psychic-powers.md), [Psychic Phenomena and Perils of the Warp](psychic-phenomena.md)", "",
                                             *astropathic(paragraphs(args.raw_dir, meta[NAVIS])), cite(NAVIS, 43, 47)])
    pages["perils-of-da-waaagh"] = "\n".join(["---", 'title: "Perils of Da Waaagh!"', "slug: perils-of-da-waaagh", "type: psychic-rules", f"created: {today}", f"updated: {today}", "lines: [rt]", "tags: [psychic-rules, line-rt]", "sources:",
                                             *(f'  - "rt/{NAVIS} p{p}"' for p in (59, 60)), "---", "", "# Perils of Da Waaagh!", "", "The tables Ork Weirdboyz roll on instead of Psychic Phenomena and Perils of the Warp.", "",
                                             "**See also:** [Weirdboy Waaagh!](../psychic-disciplines/weirdboy-waaagh.md), [Da Power of Waaagh!](../talents/da-power-of-waaagh.md), [Psychic Phenomena and Perils of the Warp](psychic-phenomena.md)", "",
                                             f"Other game lines: Only War has [one table of its own]({OW_PERILS}), which replaces only Perils of the Warp. Black Crusade has no table; doubles cause [‘Eadbang](../creatures/weirdboy.md#black-crusade), a hit to the head.", "",
                                             "## Rogue Trader", "", *waaagh(paragraphs(args.raw_dir, meta[NAVIS]), json.loads((args.manifest.parent / "waaagh_tables.json").read_text())), cite(NAVIS, 59, 60)])
    pages["random-psychic-powers"] = "\n".join(["---", 'title: "Random Psychic Powers"', "slug: random-psychic-powers", "type: psychic-rules", f"created: {today}", f"updated: {today}", "lines: [dh1, bc, ow, dh2]",
                                               "tags: [psychic-rules, line-dh1, line-bc, line-ow, line-dh2]", "sources:", *(f'  - "{meta[b]["line"]}/{b} p{p}"' for b, p, _, _ in RANDOM), "---", "", "# Random Psychic Powers", "",
                                               "Tables for a randomly gained power. The drug [Spook](../gear/drugs.md#spook) uses all four; a [Wyrd](../background-packages/wyrd.md) (DH1) rolls on the first.", "",
                                               *random_powers(text, meta, args.out / "psychic-powers", cite)])
    lines = [meta[b]["line"] for b in BOOKS]
    index = [("Using Psychic Powers", "using-psychic-powers", "DH1, RT, DW, BC, OW, DH2", "Psy Rating, Focus Power, power levels, sustaining, detecting"), ("Psychic Phenomena and Perils of the Warp", "psychic-phenomena", "DH1, RT, DW, BC, OW, DH2", "both tables of each game line"),
             ("Perils of Da Waaagh!", "perils-of-da-waaagh", "RT", "the tables Ork Weirdboyz roll on, from The Navis Primer"),
             ("Random Psychic Powers", "random-psychic-powers", "DH1, BC, OW, DH2", "tables for the drug Spook and for Wyrds"),
             ("Psychic Attacks", "psychic-attacks", "BC, OW, DH2", "Bolt, Barrage, Storm and Blast"), ("Psychic Familiars", "psychic-familiars", "RT", "familiars from The Navis Primer"), ("Astropathic Messages", "astropathic-messages", "RT", "sending, intercepting and deciphering messages, from The Navis Primer"), ("Astropathic Dedications", "astropathic-dedications", "RT", "choirs an Astropath has served in, options at character creation, from The Navis Primer"), ("Psykers", "psykers", "DH1, RT, DW, BC, OW, DH2", "kinds of psyker")]
    pages["psychic-rules"] = "\n".join(["---", 'title: "Psychic Rules"', "slug: psychic-rules", "type: index", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", "tags: [psychic-rules, index]", "sources:", *(f'  - "{meta[b]["line"]}/{b}"' for b in BOOKS), "---", "",
                                        "# Psychic Rules", "", *md([["Page", "Game lines", "Contents"], *([f"[{t}]({s}.md)", g, c] for t, s, g, c in index)])])
    if not args.check:
        for s, t in pages.items():
            write_page(folder / f"{s}.md", re.sub(r"\n{3,}", "\n\n", t).rstrip() + "\n")
    print(f"{len(pages)} pages of general psychic rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
