#!/usr/bin/env python3
"""build_creature_pages.py -- entities/creatures/NAME.md: creatures with their profiles, and an index by group.

From data/creatures.json (The Koronus Bestiary) and data/creature_entries.json (Creatures Anathema, Mark of the Xenos; profiles
read by creature_profile.py). Entries with the same title share a page; named individuals go to entities/npcs/. Reads profiles of the older game lines: a row of nine characteristics, the raised bonuses in brackets
in front of it, and one paragraph of labelled fields. Weapons become a table. Each profile is checked: every field present, each
bonus on a characteristic it fits, every word of the weapons on the page. Anything not recognised stops the build.

Usage: python scripts/build_creature_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_background_pages import names  # noqa: E402
from build_item_pages import LINE_NAMES, LINE_ORDER, not_official, slugify, source_label  # noqa: E402
from build_origin_pages import front, load, spaced  # noqa: E402
from build_talent_pages import key, title as nice  # noqa: E402
import creature_categories  # noqa: E402
import familiar_rules  # noqa: E402
import dh2_creatures  # noqa: E402
from creature_profile import assemble, parse, split_rows  # noqa: E402
from page_io import heading_anchor, page_title, snapshot, write_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FOLDER = "creatures"
CHARS = ["WS", "BS", "S", "T", "Ag", "Int", "Per", "WP", "Fel"]
LONG = {"Strength": "S", "Toughness": "T", "Agility": "Ag", "Intelligence": "Int", "Perception": "Per", "Willpower": "WP", "Fellowship": "Fel"}
STAT = re.compile(r"(?i)#+ WS BS S T Ag Int Per WP Fel$")
VARIANT = re.compile(r"(?:(?<=[.!?:] )|(?<=[.!?][)”] ))([A-Z][\w’'-]*!?(?: (?:[A-Z][\w’'-]*!?|of|and|the|to|for|in|Nor)){0,5}(?: \(\d+\))?): (?=[A-Z]|\+\d)")
LABELS = r"Movement|Move|Wounds|Armour|Total TB|Skills|Talents|Psychic Powers \(Psy Rating \d+\)|Traits|Weapons|Gear"
FIELD = re.compile(rf"(?:^|(?<=\s))(?:(?P<label>{LABELS}) ?: ?|(?P<mark>†+) ?(?!(?:{LABELS}) ?:)(?P<note>[A-Z][^:†]{{2,45}}): )")
RULE = re.compile(r"(?:^|(?<=[.!?] ))((?:[A-Z][\w’'-]*!?)(?: (?:[A-Z][\w’'-]*!?|of|and|the|to|Nor)){0,5}): (?=[A-Z])")
UNFINISHED = re.compile(r"[^.!?:”\"…)]$")
NATURAL = {"claw", "claws", "teeth", "fangs", "fist", "fists", "bite", "hooves", "wings", "tendrils"}
SPELLED = {"naturalweapon": "naturalweapons", "improvednaturalweapon": "improvednaturalweapons", "bladmaster": "blademaster", "stuffofnightmares": "thestuffofnightmares", "autostabalised": "autostabilised", "autostabilized": "autostabilised", "assassinsstrike": "assassinstrike",
           "basicweaponstraining": "basicweapontraining", "masterchirugeon": "masterchirurgeon", "warpweapon": "warpweapons", "unshakablefaith": "unshakeablefaith", "exoticweaponstraining": "exoticweapontraining", "meleeweaponstraining": "meleeweapontraining",
           "heightenedsense": "heightenedsenses", "flier": "flyer", "naturalarmor": "naturalarmour", "eaterofthedead": "eatersofthedead"}


RUN_ON = re.compile(r"(?<=[.!?”)…] )((?:[\w’'()-]+ ){0,5}[\w’'()-]+)$")


def book_names(x):
    for a, new in (("rogue traDer", "Rogue Trader"), ("Dark heresy", "Dark Heresy"), ("creatures anatheMa", "Creatures Anathema"), ("Into the storM", "Into the Storm")):
        x = x.replace(a, new)
    return x


TABLE = "Table data "                                        # a table kept as one paragraph until the page is written


def table_lines(x):
    head, *body = json.loads(x[len(TABLE):-1])
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in body]


def dh1_core_rows(rows):
    """Dark Heresy core rulebook: numbers on the line of the characteristics, picture captions between the paragraphs."""
    out = []
    plain = lambda x: re.sub(r"^the|s$", "", key(re.sub(r"(?i) profile$", "", x)))                                 # noqa: E731
    at_ = lambda a, page, inside="": next(n for n, (p, x) in enumerate(rows) if p == page and x.startswith(a) and inside in x)      # noqa: E731
    # p. 343: the Preacher's characteristics stand inside the Merchant Magnate, the end of his description too
    at = lambda a: next(n for n, (p, x) in enumerate(rows) if p == 343 and x.startswith(a))                        # noqa: E731
    head, stat, end = at("#### Ministorum Preacher Profile"), at("#### WS BS S T Ag Int Per WP Fel 20 20"), at("make up the body")
    moved = [rows[end], rows[head], (343, rows[stat][1].removesuffix(" Merchant Magnate Profile"))]
    rows = [(343, "#### Merchant Magnate Profile") if n == stat else r for n, r in enumerate(rows) if n not in (head, end)]
    k = at("To countless billions") + 1
    rows[k:k] = moved
    # p. 347: changes to a victim's characteristics, not a profile
    k = next(n for n, (p, x) in enumerate(rows) if p == 347 and x.startswith("### WS BS") and "-10" in x)
    names_, nums = "WS BS S T Ag Int Per WP Fel".split(), rows[k][1].split()[-9:]
    rows[k] = (347, ", ".join(f"{a} {b.replace('-', '–') if b != '–' else '—'}" for a, b in zip(names_, nums)) + ".")
    # p. 341: the Heretek's profile is set line by line
    a = at_("Movement", 341, "Chem-Use (Int),")
    z = next(n for n in range(a, len(rows)) if "Threat Rating" in rows[n][1])
    rows[a:z + 1] = [(341, " ".join(x for _, x in rows[a:z + 1]))]
    # p. 339 and 350: sayings set in the middle of a page; they go to the introductions
    for page, first, end_, before in ((339, "“What foes are we", "the great and noble", (337, "#### Arbitrator")), (350, "“Contact with alien", "mind wonderfully", (350, "#### Beast of Burden"))):
        a, z = at_(first, page), at_(end_, page)
        quote = " ".join(x for _, x in rows[a:z + 1])
        del rows[a:z + 1]
        rows.insert(next(n for n, r in enumerate(rows) if r == before), (before[0], quote))
    # p. 356-358: the Daemonhost generator
    new = []
    for p, x in rows:
        if 356 <= p <= 358:
            if m := re.match(r"(?:#+ )?Table (12-[5-8]): (.*)$", x):
                x = f"#### {m[2]} (Table {m[1]})"
            elif re.match(r"Roll (?:Effect|Result) ", x):
                cells = re.split(r" ?(\d\d–\d\d) ", x)
                x = TABLE + json.dumps([["Roll", cells[0].removeprefix("Roll ")]] + [list(c) for c in zip(cells[1::2], cells[2::2])], ensure_ascii=False) + "."
            elif x.startswith("Characteristics Unbound"):
                x = x.removeprefix("Characteristics Unbound Once-Bound Twice-Bound Thrice-Bound ")
                found = re.findall(r"([A-Z][A-Za-z ]+?(?: \([A-Za-z]+\))?) ((?:\d\S* ?){4})", x)
                x = TABLE + json.dumps([["Characteristics", "Unbound", "Once-Bound", "Twice-Bound", "Thrice-Bound"]] + [[n, *v.split()] for n, v in found], ensure_ascii=False) + "."
            elif x.startswith("The Method Creating"):
                new.append((p, "#### The Method"))
                x = x.removeprefix("The Method ")
            elif x.startswith("Stage One: Roll"):
                new += [(p, "- " + y.replace(":Gen", ": Gen")) for y in re.split(r" (?=Stage \w+:)", x)]
                continue
            elif x.startswith("Stage Six:"):
                new.append((p, "#### Stage Six: Skills, Talents and Traits"))
                x = x.removeprefix("Stage Six: Skills, Talents and Traits ")
        new.append((p, x))
    # chapter headings are in the text twice: "Animals & Vermin", "ANIMALS & VERMIN"
    rows = [r for n, r in enumerate(new) if not (n and r[1].startswith("## ") and new[n - 1][1].startswith("## ") and key(r[1]) == key(new[n - 1][1]))]
    # p. 392: the numbers of the Skae-Thing are out of order in the text; these are read from the page
    rows = [(p, x.replace("48 20 50 58 53 50 60 55 53", "48 20 55 53 50 58 53 50 60")) if p == 392 else (p, x) for p, x in rows]
    heads = {(p, plain(x)) for p, x in rows if x.startswith("#") and not re.search(r"(?i) profile$", x)}
    for n, (p, x) in enumerate(rows):
        if m := re.match(r"(#+ WS BS S T Ag Int Per WP Fel) (.+)$", x):
            out += [(p, m[1]), (p, m[2])]
        elif re.fullmatch(r"(\(\d+\) ?)+", x) and out:
            out[-1] = (p, x.strip() + " " + out[-1][1])
        elif not x.startswith("#") and len(x) < 40 and any((q, plain(x)) in heads for q in (p - 1, p, p + 1)):
            continue
        elif not x.startswith("#") and len(x) < 40 and n + 1 < len(rows) and re.search(r"(?i) profile$", rows[n + 1][1]) and plain(x) == plain(rows[n + 1][1]):
            out.append((p, "#### " + x))
        else:
            out.append((p, x))
    return out


DW_LOOSE = ["dw-achilusassault", "dw-arkoflostsouls", "dw-emperorprotects", "dw-emperorschosen", "dw-fallingstar", "dw-finalsanction", "dw-firstfounding", "dw-jerichoreach", "dw-oblivionsedge", "dw-outerreach", "dw-risingtempest", "dw-ritesofbattle"]           # these print special rules without a dagger


RT_LOOSE = ["rt-the-fringe-is-yours", "rt-dark-frontier", "rt-edgeoftheabyss", "rt-faithandcoin", "rt-forsaken-bounty", "rt-hostileacquisitions", "rt-intothestorm", "rt-lure-of-the-expanse", "rt-lure-of-the-expanse-traitor-s-nexus", "rt-shedding-light", "rt-stars-of-inequity", "rt-taucharacterguide", "rt-the-navis-primer", "rt-the-soul-reaver", "rt-thegamemasterskit-sourcebook", "rt-twilight-crusade", "rt-warpstorm-1-the-frozen-reaches", "rt-warpstorm-2-citadel-of-skulls", "rt-warpstorm-3-fallen-suns"]      # these print special rules without a dagger


DH1_LOOSE = ["dh1-dark-heresy-apocrypha-vehicles", "dh1-apostasy-gambit-1-the-black-sepulchre", "dh1-apostasy-gambit-2-church-of-the-damned", "dh1-apostasy-gambit-3-the-chaos-commandment", "dh1-ascension", "dh1-blood-of-martyrs", "dh1-book-of-judgement", "dh1-daemon-hunter", "dh1-disciples-of-the-dark-gods", "dh1-edge-of-darkness", "dh1-game-master-s-kit", "dh1-haarlock-s-legacy-01-tattered-fates", "dh1-haarlock-s-legacy-02-damned-cities", "dh1-haarlock-s-legacy-03-dead-stars", "dh1-purge-the-unclean", "dh1-shattered-hope-big", "dh1-the-inquisitor-s-handbook", "dh1-the-lathe-worlds", "dh1-the-lost-dataslate-the-lathe-worlds-companion", "dh1-the-radical-s-handbook"]


def dh1_repairs(b, rows):
    """Dark Heresy supplements: numbered footnotes, sights printed behind the brackets of a weapon, boxes in the middle of a text."""
    if b == "dh1-dark-heresy-apocrypha-vehicles":            # the raised number of the Scrag-Bear has no brackets
        rows = [(p, x.replace("WP Fel 8 33", "WP Fel (8) 33")) for p, x in rows]
    rows = split_rows(rows)

    def at(page, start):
        return next(n for n, (p, x) in enumerate(rows) if p == page and x.startswith(start))
    for n, (p, x) in enumerate(rows):                        # "20 20 30 30 30 20 30 30 3 0", "... 25 – –"
        if re.fullmatch(r"[\d()_*–—\- ]{15,}", x):
            rows[n] = (p, re.sub(r"(\d) (\d)$", r"\1\2", re.sub(r"[–—] [–—]$", "––", x)))
    def rolled(page, first, last_, title, ranges, names):    # rows of a table set as sentences, the ranges inside or behind them
        i, j = at(page, first), at(page, last_)
        text = " ".join(x for _, x in rows[i:j + 1])
        for r in ranges:
            text, n = re.subn(rf"(?<![\w–-]){re.escape(r)}(?![\w–-]) ?", "", text)
            if n != 1:
                raise SystemExit(f"{title}: {r} found {n} times")
        cuts = [text.index(n + (":" if not n.startswith(("Cat", "The ")) else "")) for n in names] + [len(text)]
        table = [["Roll", "Result"]] + [[r.replace("-", "–"), text[x:y].strip()] for r, x, y in zip(ranges, cuts, cuts[1:])]
        return i, j, [(page, "#### " + title), (page, TABLE + json.dumps(table, ensure_ascii=False) + ".")]
    if b == "dh1-disciples-of-the-dark-gods":
        i = at(159, "Table 4-9: Revelation Made Flesh")      # its title stands in front of the Spawn of Chaos, its rows behind the profile
        del rows[i:i + 2]
        i, j, new = rolled(159, "Beast with a Thousand Eyes: ", "Mutating Touch: ", "Revelation Made Flesh (Table 4–9)", ["01-20", "21-32", "33-48", "49-60", "61-79", "80-93", "94-99", "00"],
                           ["Beast with a Thousand Eyes", "Psychic Scream", "Repulsion", "Relentless Change", "Hydra", "Fire Born", "Warp Ghost", "Mutating Touch"])
        rows[i:j + 1] = new
        i, j, new = rolled(57, "Witch Lord: ", "81–00", "Shrouded Mutations (Table 2–5)", ["1–20", "21–40", "41–60", "61–80", "81–00"], ["Witch Lord", "Unholy Terror", "Protean", "Dark Conduit", "Mergeant"])
        rows[i - 2:j + 1] = new
    if b == "dh1-haarlock-s-legacy-02-damned-cities":
        i, j, new = rolled(65, "Twisted: ", "91-00", "Risen Mutations (Table 3–1)", ["01–20", "21-40", "41-60", "61-80", "81-90", "91-00"], ["Twisted", "Hungry", "Poison Bile", "Brute", "Death Scream", "Dark Fire"])
        rules = rows.pop(j + 1)[1].replace("*Psychic Static:", "Psychic Static:").replace("**The Risen’s Fear Trait", "Fear: The Risen’s Fear Trait")
        rows[i - 2:j + 1] = new
        k = at(65, "Movement: 2/4/6/8 Wounds: 25")           # the special rules go on behind the table
        rows[k] = (65, rows[k][1].replace("Fear 1 (Disturbing)**", "Fear 1 (Disturbing)").replace("Psychic Static*", "Psychic Static") + " " + rules)
    if b == "dh1-the-radical-s-handbook":
        i, j = at(196, "Catastrophic discharges"), at(196, "The Speculum fails to work")
        text, rest = rows[j][1].split(" 31+ ")
        rows[j:j + 1] = [(196, text), (196, "31+ " + rest)]
        table = [["Roll", "Result"]] + [[r, re.sub(rf" {r}(?= )", "", rows[i + n][1])] for n, r in enumerate(("01–10", "11–21", "21–30"))] + [["31+", rest]]
        if any(r in t for r, t in table[1:4]):
            raise SystemExit("Speculum Umbrae: ranges not read")
        rows[i:j + 2] = [(196, "#### Activating the Speculum Umbrae"), (196, TABLE + json.dumps(table, ensure_ascii=False) + ".")]
    head = "#### WS BS S T Ag Int Per WP Fel"
    if b == "dh1-the-inquisitor-s-handbook":                 # two profiles side by side on p. 142
        i, j = at(142, "#### Janus Simulacra Profile"), at(142, "Movement: 4/8/12/24 Wounds: 20")
        t = rows[i:j + 1]
        text = next(r for r in t if r[1].startswith("While the more commonly"))
        first = next(r for r in t if r[1].startswith("Movement: 3/6/9/18 Wounds: 12"))
        rows[i:j + 1] = [t[0], (142, head), (142, "30 30 40 50 30 20 30 35 20"), first, (142, "#### Praetorian Battle-Servitor"), text,
                         (142, "#### Praetorian Battle Servitor Profile"), (142, head), (142, "(10) (10) 40 40 50 50 30 20 30 40 05"), (142, re.sub(r" 141$", "", t[-1][1]))]
    if b == "dh1-game-master-s-kit":                         # the end of the profile of Smeed and Smoot stands in front of it
        i, j = at(16, "Talents: Basic Weapon Training (SP). Armour: Flak vest"), at(16, "Movement: 3/6/9/18 Wounds: 10 Skills: Awareness (Per), Barter")
        t = rows[i:j + 1]
        rows[i:j + 1] = [(16, "#### Smeed and Smoot"), t[1], (16, "#### Smeed and Smoot Profile"), (16, head), (16, "20 32 22 27 30 44 37 35 47"),
                         (16, t[-1][1] + " " + t[0][1].removesuffix(" Smeed and Smoot Profile"))]
    if b == "dh1-shattered-hope-big":
        i = at(27, "Bloated and malformed")                  # the description stands inside the profile
        text = rows.pop(i)
        rows.insert(at(27, "#### Plaguebearer") + 1, text)
        for n in range(1, len(rows)):                        # "Main Profile" under the name of the creature
            if rows[n][1] == "Main Profile":
                name = next(x for _, x in reversed(rows[:n]) if x.startswith("#"))
                rows[n] = (rows[n][0], "#### " + name.lstrip("# ") + " Profile")
        rows = [(p, x.replace("4/6/12; Wounds", "4/6/12 Wounds")) for p, x in rows]
    if b == "dh1-purge-the-unclean":                         # "K" / "ronis directs the Acolytes": an initial, and the chapter heading between title and text
        i = at(44, "ronis directs the Acolytes")
        rows[i] = (44, "K" + rows[i][1])
        rows = [r for r in rows if r[0] != 44 or r[1] not in ("K", "## its Price", "## ITS RICE P K")]
    if b == "dh1-purge-the-unclean":                         # two profiles side by side: both tables first, then both texts
        i, j = at(89, "#### Lithorg & Marbrosa Profile"), at(89, "Movement: 4/8/12/24 Wounds: 12 Skills: Concealment")
        t = rows[i:j + 1]
        head = "#### WS BS S T Ag Int Per WP Fel"
        rows[i:j + 1] = [t[0], (89, head), (89, "(8) 28 18 48 45 25 15 24 23 10"), t[-2], t[1], t[2], (89, head), (89, "(8) 42 46 31 32 45 33 37 31 27"), t[-1]]
    if b == "dh1-the-radical-s-handbook":                    # "Forced Marching" / "or Running in Narrative Time"
        i = at(142, "Movement: 6/12/18/36 Wounds: 12")
        rows[i] = (142, rows[i][1] + " " + rows.pop(i + 1)[1])
    if b == "dh1-blood-of-martyrs":                          # the dash stands under BS in the book
        i = at(123, "(8) (8) — 40")
        rows[i] = (123, "(8) (8) 40 — 40 40 40 10 20 40 ––")
    if b == "dh1-disciples-of-the-dark-gods":                # "They will not start any trouble, except" / "in pursuit of their goal"
        i = at(206, "These are two middle-aged")
        j = at(208, "in pursuit of their goal")
        rows[i] = (206, rows[i][1] + " " + rows[j][1])
        del rows[j]
    if b == "dh1-haarlock-s-legacy-01-tattered-fates":
        i = at(64, "Movement: 3/6/9/18 Wounds: 10")
        rows[i] = (64, rows[i][1] + " " + rows.pop(i + 1)[1])
        i, j = at(65, "#### New Traits"), at(65, "or faction that has supplied")
        box, rest = rows[i:j], rows[j]
        rows[i - 1] = (65, rows[i - 1][1] + " " + rest[1])
        del rows[i:j + 1]
        k = at(66, "#### Venomous Lady")                     # the traits of the Spindle-maw
        rows[k:k] = box
    out = []
    for p, x in rows:
        x = re.sub(r"†+ ?includes (?=Strength)", "† Includes ", x)
        if "Weapons: " in x:
            x = re.sub(r"\*+Includes Strength Bonus", "† Includes Strength Bonus", x).replace(")*", ")")
            x = re.sub(r"(\(1d\d+[+\d]*†?) Primitive\)", r"\1; Primitive)", x)
        if re.search(r"(?:Traits|Weapons|Talents): ", x):
            x = re.sub(r"(?<=[.)]) (?:[1-4] )+(?=(?:Traits|Talents|Weapons|Gear|Armour): )", " ", x)
            x = re.sub(r"(?<=[.)]) [1-4] (?=[A-Z][^.:;]{2,50}: )", " † ", x)
            # footnote numbers in the lists of traits and talents only: "1 Hand Cannon Clip" is a quantity
            x = re.sub(r"\b(?:Traits|Talents): .*?(?=\b(?:Armour|Weapons|Gear|Skills): |$)",
                       lambda m: re.sub(r"(?:(?<=, )|(?<=Unnatural )|(?<= or ))(?:[1-4] )+(?=[A-Z])", "", m[0]), x)
            x = re.sub(r"((?:[A-Z]|(?<=[,:] )[a-z])[\w’ -]*?) (\([^()]*\)) ((?:fitted|loaded) with (?:an? )?[\w -]+?)(?=[,.] )", r"\1 \3 \2", x)
        if re.search(r"(?:As|as) (?:Killer|Denizen|above)\b", x):         # a variant: the note stays with its weapons
            x = x.replace("† Includes Strength Bonus.", "Includes Strength Bonus.")
        out.append((p, x))
    return out


def weapon_options(x):
    """"One trooper in ten has one of the following Basic weapons: • Flamer (...) • ..." -> "or Flamer (...) or ...", the sentence as a rule."""
    if "Weapons: " not in x or "•" not in x:
        return x
    a = x.index("Weapons: ")
    z = x.index(" Gear: ", a) if " Gear: " in x[a:] else len(x)
    w, told = x[a:z], []
    x_ = re.compile(r"(\w[\w -]*) \((Heavy|Basic)?;? ?(\d+m); (S/[^;]*); Fires either Frag or Krak (Grenades|Missiles); (\S+ X); Pen (\d+); (Blast \(\d+\)) or (\S+ X); Pen (\d+); Clip (\d+) of each type; Rld ([^);]*)(; [^)]*)?\)")

    def ammo(m):
        kind = f"{m[2]}; " if m[2] else ""
        more = (m[13] or "").removeprefix("; ")
        return (f"{m[1]} with Frag {m[5]} ({kind}{m[3]}; {m[4]}; {m[6]}; Pen {m[7]}; Clip {m[11]}; Rld {m[12]}; {m[8]}{', ' + more if more else ''}) or "
                f"{m[1]} with Krak {m[5]} ({kind}{m[3]}; {m[4]}; {m[9]}; Pen {m[10]}; Clip {m[11]}; Rld {m[12]}{'; ' + more if more else ''})")
    if x_.search(w):
        told.append("Launchers fire either Frag or Krak ammunition; the clip holds that number of each type.")
        w = x_.sub(ammo, w)
    w = re.sub(r"(•[^:•(]*): \(", r"\1 (", w)                # "• Legion Heavy Bolter: (150m; ...)"

    def lead(m):
        told.append(m[1].strip().rstrip(":").replace("Weapons", "weapons") + ": " + ", ".join(re.sub(r" with Frag \w+$", "", y) for y in re.findall(r"• ([^(•]*?) \(", m[2])) + ".")
        return ", or " + re.sub(r"\.? ?• ?", " or ", m[2].strip().removeprefix("•").strip()).rstrip(". ")
    w = re.sub(r"[.,]? ((?:Alternatively, |At the GM’s discretion, |One |The Skitarii has )[^•]*?:) (•.*?)(?=\.? (?:Alternatively, |In addition, )|\.?$)", lead, w)
    w = w.replace("Weapons:, or ", "Weapons: ").replace("Pistol 10m", "Pistol; 10m")
    if m := re.search(r" In addition, the Skitarii(?: each)? have a personal sidearm—either a (.*?), and one melee weapon\. This is either a (.*)$", w):
        told.append("In addition, the Skitarii have a personal sidearm and one melee weapon.")
        w = f"{w[:m.start()]}, and either {m[1].replace('or a ', 'or ')}, and either {m[2]}"
    w = re.sub(r"(?<=\d)Full", " Full", w)
    return x[:a] + w.rstrip(". ") + "." + x[z:].rstrip() + (" † Choice of weapons: " + " ".join(told) if told else "")


def rt_repairs(b, rows):
    """Rogue Trader supplements: names printed as running text, and lines in the wrong order."""
    rows = list(rows)

    def at(page, start, nth=0):
        return [n for n, (p, x) in enumerate(rows) if p == page and x.startswith(start)][nth]
    if b == "rt-the-fringe-is-yours":                        # name, characteristics and fields run together in one paragraph
        out = []
        for p, x in rows:
            m = re.match(r"([A-Z][\w '’-]+?) WS BS S T Ag Int Per WP Fel ((?:(?:\d+|-) ){8}(?:\d+|-))(?: (?=Movement)|$)", x) if 114 <= p <= 120 or p == 137 else None
            if m:
                out += [(p, f"#### {m[1]} Profile"), (p, "#### WS BS S T Ag Int Per WP Fel"), (p, m[2].replace("-", "–"))]
                x = x[m.end():]
            if (114 <= p <= 120 or p == 137) and x:
                x = re.sub(r"\bArmor: ", "Armour: ", x)
                x = re.sub(r"(?<=Total TB: )(\d+) (Atomantic Shielding) \((PR35.*?)\)(?= Skills|$)", r"\1 †\2: \3.", x)
                x = re.sub(r"^(Atomantic Shielding) \((PR35.*?)\)(?= Skills)", r"†\1: \2.", x)
                x = x.replace("††Rad Furnace", "†Rad Furnace").replace("Rad Furnace††", "Rad Furnace†").replace("Berserk Charge ), ", "Berserk Charge, ").replace("(Melee) ,", "(Melee),").replace("Basicclass", "Basic-class")
                x = x.replace("†Programmed Behavior (Stratos-Automata Augment):", "†Stratos-Automata Augment:")
                x = re.sub(r"(Weapons: )(Twin-Linked Mauler Bolt Cannon, Hellex Plasma Mortar), (Two Big Fucking Fists) \(1d10\+18I, Pen 12\)", r"\1\3 (1d10+18 I; Pen 12), \2", x)      # the numbers belong to the fists only
                x = re.sub(r"^(Thanatar-(?:Calix|Cynis) Siege Automata) (?=[A-Z])", r"**\1:** ", x)
                x = re.sub(r"^Weapons: (?=.*Big Fucking Fist)", "**Weapons:** ", x)
                if x.startswith("In addition, the Scyllax"):  # goes on with the Rad Furnace
                    out[-1] = (p, out[-1][1] + " " + x)
                    continue
            if x:
                out.append((p, x))
        rows = out
        for start, name, page in (("Scyllax Guardian Automata are often", "SCYLLAX", 120), ("Vorax Battle Automata, being", "VORAX", 118), ("Castellax Battle Automata are very", "CASTELLAX", 118),
                                  ("Arlatax Automata can be", "ARLATAX", 119), ("Vultarax Stratos-Automata can equip", "VULTARAX", 120)):
            x = rows.pop(at(121, start))[1]                  # weapon options, printed in front of the weapons
            i = at(page, f"#### {name}-CLASS")
            j = next(n for n in range(i + 1, len(rows)) if rows[n][1].startswith("#") and not re.search(r"Profile$|WS BS S T", rows[n][1]))
            rows[j:j] = [(page, "#### Weapon Options (p. 121)"), (page, x)]
    if b == "rt-warpstorm-3-fallen-suns":                    # "GARVIN DERLETH More information on Garvin Derleth can be found on page 20."
        out = []
        for p, x in rows:
            m = re.match(r"((?:[A-ZÛ’-]{2,} )+)(PROFILE )?(?=(?:More information on|These empty suits) )", x) if p >= 59 else None
            if m:
                out.append((p, "#### " + m[1].strip()))
                x = x[m.end():]
            out.append((p, x))
        rows = out
        i, j = at(66, "#### ELDAR WRAITHCANNON"), at(67, "Movement: 4/8/12/24 Wounds: 20 Talents: Exotic")
        profile = rows.pop(j)
        rows.insert(i, (66, profile[1]))
        i, j = at(66, "Movement: 5/10/15/30 Wounds: 20 Skills: Acrobatics (Ag) +10, Awareness (Per), Climb (S), Demolition"), at(66, "(Int), Tracking (Int).")
        rows[i] = (66, rows[i][1] + " " + rows[j][1])
        del rows[j]
    elif b == "rt-the-soul-reaver":
        i = at(120, "SALAINE MORN, ARCHON")
        rows[i:i + 1] = [(120, "#### SALAINE MORN, ARCHON OF THE KABAL OF THE SHADOWED THORNS"), (120, rows[i][1].split("SHADOWED THORNS ", 1)[1])]
        for n, (p, x) in enumerate(rows):                    # two kinds of movement
            x = x.replace("Movement (Walking: ", "Movement (Walking): ")
            if m := re.match(r"Movement \(Walking\): (\S+) (Wounds: \d+ )?Movement \((\w+)\): (\S+) (Wounds: \d+ )?", x):
                rows[n] = (p, f"Movement: {m[1]} (Walking), {m[4]} ({m[3]}) {m[2] or m[5]}" + x[m.end():])
    elif b == "rt-twilight-crusade":
        i = at(103, "#### (10) Captain Hesteron")
        rows[i] = (103, "(10) 50 50 32 37 57 44 48 44 30")
        i = at(103, "Despite his oaths")
        rows.insert(i + 1, (103, "#### Captain Hesteron"))
        i = at(90, "#### Force Fields")                      # a box in the middle of the life of Silberthorne
        j = at(90, "The following months were")
        del rows[i:j]
        for page, first, last_ in ((91, "Movement: 4/8/12/24 Wounds: 14", "Melee Weapon Training (Power, Shock"), (104, "Movement: 3/6/9/18 Wounds: 16", "lucky charm"),
                                   (90, "Fearing the raid was", "untempered."), (104, "k at the Imperial", "superiors knew existed")):
            hit = [n for n, (p, x) in enumerate(rows) if p == page and x.startswith(first)]
            if not hit:
                continue
            i, j = hit[0], at(page, last_)
            rows[i:j + 1] = [(page, " ".join(x for _, x in rows[i:j + 1]))]
    if b == "rt-stars-of-inequity":
        i = at(83, "Movement: 8/16/24/48 Wounds: 19")        # the profile stands in front of its characteristics
        rows[i:i + 3] = [(83, "#### Rak’Gol Scout"), rows[i + 1], rows[i + 2], rows[i]]
        for name in ("Prefectus Primus Marlya Sindegrosse", "High Councillor Olayo Jurchen"):
            i = at(111, name + ", ")
            rows[i:i + 1] = [(111, f"#### {name} (introduction)"), rows[i]]
    elif b == "rt-the-navis-primer":                         # the Plaguebearer stands between the halves of two powers
        decay = rows.pop(at(142, "The Daemon makes a Focus Power Test to exude"))
        rows.insert(at(142, "#### PLAGUEBEARER"), decay)
        text = rows.pop(at(142, "These servants of Nurgle"))
        rows.insert(at(142, "#### PLAGUEBEARER") + 1, text)
        end = rows.pop(at(143, "feeble state prior"))
        n = at(142, "Focus Power Time: Full Action Focus Power Test: Willpower Range: 10m")
        rows[n] = (142, rows[n][1] + " " + end[1])
    elif b == "rt-edgeoftheabyss":
        i = at(144, "#### Monster Profile", 1)
        rows[i] = (144, "#### Badb Ra Profile")
    if b == "rt-warpstorm-1-the-frozen-reaches":             # profiles that go on on the next page or in the next paragraph
        for page, start, more in ((62, "Movement: 3/6/9/18 Wounds: 10", "Krak Grenades;"), (63, "Movement: 3/6/9/18 Wounds: 14", "Bulging Biceps"), (63, "Movement: 3/6/9/18 Wounds: 12", "Armour: Naval Flak")):
            i = at(page, start)
            if rows[i + 1][1].startswith(more):
                rows[i] = (page, rows[i][1] + " " + rows[i + 1][1])
                del rows[i + 1]
    return [(p, weapon_options(x)) for p, x in rows]


def dw_repairs(b, rows):
    """Deathwatch supplements: text that the layout put in the wrong order."""
    rows = list(rows)

    def at(page, start):
        return next(n for n, (p, x) in enumerate(rows) if p == page and x.startswith(start))
    if b == "dw-ritesofbattle":                              # footnotes of the grenade table beside the psyber-raven, and the box behind it
        rows = [(p, x) for p, x in rows if not (p == 148 and re.match(r"\*+ ?(?:Only vs\. plant|The Inhalation)", x)) and not (p == 149 and x.startswith("Mk1 “Thunder”"))]
    if b == "dw-game-master-s-kit":                          # headings and two introductions are missing in the text layer; read from the page images
        stats = "#### WS BS S T Ag Int Per WP Fel"
        i, j = at(16, "Although the Delirium Trellises"), at(16, "Movement: 6/12/24/48")
        x = rows[j][1].replace("Survival (Int) +10 † †† Talents: Assassin Strike, Death from Above ,", "Survival (Int) +10 Talents: Assassin Strike†, Death from Above††,")
        x = x.replace("† The half Move taken", "† Assassin Strike: The half Move taken").replace("†† The Kroot may Charge", "† Death from Above: The Kroot may Charge").replace("††,", "†,")
        rows[i:j + 1] = [(16, "#### Regressed Kroot"), rows[i], (16, "#### Regressed Kroot Carnivore Profile"), (16, stats), rows[j - 1], (16, x)]
        i, j = at(23, "#### iniTiaTE"), at(23, "Movement: 5/10/15/30")
        text = ("Dane is young for a member of the Deathwatch, as his membership is adjunct to Captain Jaresh. He is aware of his unusual position in their ranks, and is eager to prove himself to senior Battle-Brothers, "
                "and particularly to his Captain. He has an inquisitive mind that retains and analyses whatever information others impart to him.")
        rows[i:j + 2] = [(23, "#### Initiate Dane of the Black Templars"), (23, text), (23, "#### Initiate Dane Profile"), (23, stats), rows[j - 1], (23, rows[j][1].replace("Armour Astartes", "Armour: Astartes")),
                         (23, "#### Thunderhawk Armament")]
        i, j = at(23, "#### vEsPid"), at(23, "Movement: 4/8/16/32")
        text = ("The Vespid are a flying alien race covered in a tough exo-skeleton of chitin, which armours even their wings. They are universally loyal to the Tau, and completely integrated to their Empire. Although no direct "
                "encounters with Vespids are written into this scenario, they are very prevalent on Baraban. A variety of actions (or additions by the GM) could bring the Kill-team into conflict with these xenos agents of the Tau, "
                "and their profiles are provided here for convenience.")
        x = rows[j][1].replace("Armour Natural", "Armour: Natural").replace("Locations) † Weapons: Neutron Blaster (", "Locations) Weapons: Neutron Blaster† (").replace("† A neutron blaster", "† Neutron Blaster: A neutron blaster")
        rows[i:j + 1] = [(23, "#### Vespid Stingwing"), (23, text), (23, "#### Vespid Stingwing Profile"), (23, stats), rows[j - 1], (23, x)]
    if b == "dw-emperorprotects":
        for start in ("tosses him into", "who makes flesh contact"):           # the end of an encounter with a Toxic Dweller
            del rows[at(117, start)]
        i = at(134, "Weapon Training (Las, SP), Psy Rating (6)")
        j = at(134, "Movement: 4/8/12/24")
        rows[j] = (134, rows[j][1] + " " + rows[i][1])
        del rows[i]
        i = at(134, "#### MiSSion failed")
        del rows[i:i + 2]
        i, j = at(91, "Movement: 3/6/9/18"), at(92, "Weapons: Flayer Rifle")
        cult = rows[j][1].removeprefix("Weapons: ").replace("(200m S", "(200m; S").replace("; † Clip", "; Clip").replace("(45m S", "(45m; S").replace("Recharge, †† Tearing", "Recharge, Tearing").replace("); ", "), or ")
        cult = cult.replace("† In addition", "† Flayer Rifle: In addition").replace("†† Attacks", "† Wraithblade: Attacks")
        k_ = next(n for n, (p, x) in enumerate(rows) if p == 135 and "Weapons: The Skitarii has a single" in x)      # a list to choose from
        x = rows[k_][1]
        a, z = x.index("Weapons: The Skitarii"), x.index("Gear: Skitarii flak")
        w = x[a:z].replace("Weapons: The Skitarii has a single Basic or Heavy ranged weapon built into his arm or body. Choose: • ", "Weapons: One of ").replace(" • ", ", or ").replace("2Full", "2 Full").replace("3Full", "3 Full").replace("Unblanaced", "Unbalanced")
        w = w.replace("Automatic Grenade Launcher (Heavy; 60m; S/2/–; Fires either Frag or Krak Grenades; 2d10 X; Pen 0; Blast (4) or 2d10+4 X; Pen 6; Clip 20 of each type; Rld 3 Full)", "Automatic Grenade Launcher with Frag Grenades (Heavy; 60m; S/2/–; 2d10 X; Pen 0; Clip 20; Rld 3 Full; Blast (4)) or Automatic Grenade Launcher with Krak Grenades (Heavy; 60m; S/2/–; 2d10+4 X; Pen 6; Clip 20; Rld 3 Full)")
        w = w.replace(" In addition, the Skitarii each have a personal sidearm—either a ", ", and either Hellpistol".removesuffix("Hellpistol")).replace("or a Shotpistol (Pistol 10m", "or Shotpistol (Pistol; 10m").replace(", and one melee weapon. This is either a ", ", and either ").rstrip() + ". "
        note = "† Built-in weapons: The Skitarii has a single Basic or Heavy ranged weapon built into his arm or body. In addition, the Skitarii each have a personal sidearm and one melee weapon. The Automatic Grenade Launcher fires either Frag or Krak Grenades and has a clip of 20 of each type."
        rows[k_] = (135, x[:a] + w + x[z:].rstrip() + " " + note)
        rows[i] = (91, rows[i][1].replace("S/3/10 1d10", "S/3/10; 1d10").replace("S/3/– 1d10", "S/3/–; 1d10").replace("). A select few cultists are gifted with the eldritch cult weapons listed below.", "), or ") + cult + " † Cult weapons: A select few cultists are gifted with the eldritch cult weapons (Flayer Rifle, Particle Emitter and Wraithblade).")
        del rows[j]
    elif b == "dw-jerichoreach":                             # letters printed beside the special rules
        i, j = at(202, "Distress Call: Jove"), at(202, "attack. This attack damage")
        letter = rows[i][1].split(" ATT: ")
        rows[i:j + 1] = [rows[j], (202, "#### " + letter[0]), (202, "ATT: " + letter[1])]
        i, j = at(194, "Classification: Achilus Crusade Code Scarlet"), at(194, "they impact with the ground")
        rows[i:j + 1] = [rows[j], (194, "#### Xenos Landing Pods"), rows[i]]
        i = at(181, "Personal Log Author")
        rows[i:i] = [(181, "#### The Last Days of Prandium")]
        i = at(204, "Status Report: Unidentified")
        letter = rows[i][1].split(" ATT: ")
        rows[i:i + 1] = [(204, "#### " + letter[0]), (204, "ATT: " + letter[1])]
    elif b == "dw-outerreach":
        i, j = at(124, "Table 3–1: Cryptek Disciplines"), at(124, "#### Harbinger of Destruction")
        found = [x.replace("56-80 heads", "heads").split(": ", 1) for _, x in rows[i:j] if x.startswith("Harbinger")]
        rolls = {"Despair": "01–15", "Destruction": "16–40", "Eternity": "41–55", "Storm": "56–80", "Transmogrification": "81–00"}      # read off the page
        table = [["d100 roll", "Discipline"]] + [[rolls[n.split()[-1]], f"{n}: {v}"] for n, v in found]
        del rows[i:j]
        k = at(123, "#### Harbinger of Despair")             # the table first, then the disciplines
        rows[k:k] = [(123, "#### Disciplines (Table 3–1)"), (123, TABLE + json.dumps(table, ensure_ascii=False) + ".")]
        del rows[at(125, "Table 3–2: Cryptek Weapons")]
        k = at(125, "| Name")
        weapons = [["Name", "Class", "Range", "RoF", "Dam", "Pen", "Clip", "Rld", "Special"]]
        cells = [x.strip() for x in rows[k][1].strip().strip("|").split("|")]
        cells = [cells[n:n + 9] for n in range(0, len(cells), 10)]                      # nine cells and the gap between two rows
        for c in cells[2:]:
            if len(c) == 9 and "**" not in c[0]:
                page = slugify(re.sub(r" \(.*", "", c[0]))
                weapons.append([re.sub(r"^[^(]*[^( ]", lambda m: f"[{m[0]}](../weapons/{page}.md)", c[0])] + [re.sub(r"(?<=\d)(?=[RIEX]$)", " ", x) if x not in ("", "–") else "—" for x in c[1:]])
        if len(weapons) != 8:
            raise SystemExit(f"Cryptek Weapons: {len(weapons) - 1} rows read")
        del rows[k]
        k = at(126, "A large staff enclosing") + 1
        rows[k:k] = [(126, "#### Cryptek Weapons (Table 3–2)"), (126, TABLE + json.dumps(weapons, ensure_ascii=False) + ".")]
        for start, end_ in (("## Dreams of the darkness", "more rekin dled"), ("## When the empty star", "## the edge of night")):       # a prophecy, set line by line
            i, j = at(20, start), at(20, end_)
            rows[i:j + 1] = [(20, "“" + " ".join(x.lstrip("# ") for _, x in rows[i:j + 1]).replace("rekin dled", "rekindled") + "”")]
    return rows


def ow_repairs(b, rows):
    """Only War supplements: headings, profiles and lines that the layout put in the wrong order."""
    rows = list(rows)

    def at(page, start, nth=0):
        return [n for n, (p, x) in enumerate(rows) if p == page and x.startswith(start)][nth]

    def move(page, start, before, count=1, nth=0):
        i = at(page, start)
        block = rows[i:i + count]
        del rows[i:i + count]
        j = at(page, before, nth)
        rows[j:j] = block
    if b == "ow-eleventh-hour":
        move(30, "Weapons: Slugga (Pistol; 20m; S/3/-; 1d10+4; Clip 18; Reload Full) and Big", "#### Bonespite Ork Boy", nth=1)
        i = at(30, "The core of the Ork")
        intro = rows.pop(i)
        rows.insert(at(30, "#### Bonespite Ork Boy", 1), (30, "#### Bonespite Ork Boyz (introduction)"))
        rows.insert(at(30, "#### Bonespite Ork Boyz (introduction)") + 1, intro)
    elif b == "ow-game-master-s-kit":
        i, j = at(25, "9 50 50"), at(25, "Move: 9/18")
        veth = [(25, "WS BS S T Ag Int Per WP Fel"), rows[i], rows[j]]
        del rows[j], rows[i]
        k = at(25, "#### Lord Kalkus Veth")
        rows[k + 1:k + 1] = veth
        i = at(25, "#### General Harvax")
        scarus = [(25, "#### General Harvax Scarus (Master)")] + rows[i + 1:i + 4]
        del rows[i:i + 4]
        k = at(25, "## Lord Kalkus Veth")
        rows[k:k] = scarus                                   # behind the text about him
    elif b == "ow-salvaging-solace":
        move(17, "#### Using Tyranid", "Tyranid Warriors are not", 2)
        i = at(17, "#### WS BS")
        rows[i] = (17, "WS BS S T Ag Int Per WP Fel")
        rows.insert(at(17, "WS BS", 1), (17, "#### Tyranid Warrior (Master)"))
        i = at(17, "#### Using Tyranid")                      # behind the introduction of the Tyranid Warrior
        box = rows[i:i + 2]
        del rows[i:i + 2]
        k = at(17, "—; Living Ammunition") + 1
        rows[k:k] = box
    elif b == "ow-no-surrender":
        i = at(123, "Severan Dominate Shock Trooper (Troop)")
        rows[i] = (123, "#### Severan Dominate Shock Trooper (Troop)")
        rows[i + 1] = (123, "WS BS S T Ag Int Per WP Fel")
    elif b == "ow-enemies-of-the-imperium":
        move(79, "†Ghostplate Armour", "#### GM Advice: Using an Archon")
        move(79, "Thanks to years", "## KABALITE TRUEBORN", 4)     # the Archon's tactics stand behind the next heading
        for page, start in ((80, "• Good Craftsmanship splinter pistol"), (89, "• Shredder"), (90, "• Shredder")):      # the weapons to choose from
            hit = [n for n, (p, x) in enumerate(rows) if p == page and x.startswith(start)]
            if hit:
                i = hit[0]
                options = re.sub(r"\) (?=Gear: )", "). ", re.sub(r",? ?• ", ", or ", rows[i][1].removeprefix("• ")))
                rows[i - 1] = (rows[i - 1][0], rows[i - 1][1] + " " + options)
                del rows[i]
        move(50, "Bosses are judged", "#### GM Advice: Using a Warboss", 3)
        move(54, "#### GM Advice: Using Nobz", "Nobz are able to rule")
    out = []
    for p, x in rows:
        tail = re.search(r"(?<=[.!?”)]) (Engagement|Combat Tactics|Tactics|Strategy|Strategies|Nightmarish Power|Swifter than Thought|Slaughterer’s Contempt|Unnatur\w+ [A-Z]\w+)$", x) if b == "ow-enemies-of-the-imperium" else None
        if b == "ow-enemies-of-the-imperium" and x in ("Engagement", "Combat Tactics", "Tactics", "Strategy", "Strategies"):
            x = "#### " + x
        if tail:
            x = x[:tail.start()]
        # "Armour: Mega-armour Total TB: 9 (Body 14, ...)": the second line of the armour stands behind the next field
        x = re.sub(r"Armour: ([^:]*?),? Total TB: (\d+) (\([A-Z][^)]*\d\)|(?:chest plate|and Flak Kilt) \([^)]*\))\.?", lambda m: f"Armour: {m[1]}{', ' if m[3].startswith('and ') else ' '}{m[3]}. Total TB: {m[2]}.", x)
        out.append((p, x))
        if tail:
            out.append((p, "#### " + tail[1]))
    return out


def bc_ow_rows(rows):
    """Black Crusade and Only War core rulebooks: the row of characteristics is no heading, and may carry the name of the next creature."""
    out, waiting = [], None
    for p, x in rows:
        m = re.match(r"(?:#+ )?WS BS (?:S )?T Ag Int Per WP(?: Fel)?(?: Inf)?(?: (.+\)))?$", x)
        if m:
            if waiting and not out[-1][1].startswith("#"):
                out.append((p, "#### " + waiting))
                waiting = None
            waiting = m[1] or waiting
            x = "#### WS BS S T Ag Int Per WP Fel"
        if out and not x.startswith("#") and not out[-1][1].startswith("#") and re.match(r"Weapons: |\d+d\d+", out[-1][1]) and re.search(r"[;,]$", out[-1][1]):
            out[-1] = (out[-1][0], out[-1][1] + " " + x)     # weapons set line by line
            continue
        if x.startswith("Phokulozortis, Daemon Prince of Tzeentch The "):
            out.append((p, "#### Phokulozortis, Daemon Prince of Tzeentch"))
            x = x.removeprefix("Phokulozortis, Daemon Prince of Tzeentch ")
        if out and x.startswith("†") and (out[-1][1].startswith("|") or out[-1] == (p, "")):
            out.append((p, ""))                              # footnotes of a table of weapons: they belong to the weapon pages
            continue
        head = None                                          # a heading stuck to the end of the paragraph before
        if h := re.search(r" (MAKE IT WORK \(TRAIT\)|MIGHT MAKES RIGHT \(TRAIT\)|MOB RULE \(TRAIT\)|FRAZZLE|WARPATH|ZZAP|INFAMY FOR NPCS)$", x):
            x, head = x[:h.start()], "#### " + h[1]
        out.append((p, x))
        if head:
            out.append((p, head))
    a = next((n for n, (_, x) in enumerate(out) if x.startswith("Table 11–1: Perils of the Waaagh")), None)
    if a is not None:                                        # Only War p. 370: the numbers of the rolls stand inside the results
        z = next(n for n in range(a, len(out)) if out[n][1].startswith("#"))
        table, page = [["Roll", "Effect"]], out[a][0]
        for _, x in out[a + 2:z]:
            roll = re.search(r" ?\b(\d\d–\d{2,3})\b ?", x)
            if roll and roll[0].strip() == x:
                table[-1][0] = x
            else:
                table.append([roll[1] if roll else "", (x[:roll.start()] + " " + x[roll.end():]).strip() if roll else x])
        if any(not r[0] for r in table):
            raise SystemExit("Perils of the Waaagh: a result without a roll")
        out[a:z] = [(page, "#### Perils of the Waaagh! (Table 11–1)"), (page, TABLE + json.dumps(table, ensure_ascii=False) + ".")]
    return out


def headings_apart(x):
    """Mark of the Xenos: small-capital headings ("shaManIC powers (traIt)") stuck to the end of the paragraph before."""
    m = RUN_ON.search(x)
    return [x[:m.start()].strip(), "#### " + m[1]] if m and not x.startswith("#") and re.search(r"[a-z][A-Z]", m[1]) else [x]


# Names in the profiles that differ from the title of the page they belong to. Checked by hand: the Ethereal's Honour Blade,
# the Eldar Missile Launcher and the Loxatl Flechette blaster are other weapons than the pages with similar names.
WEAPON_PAGES = {
    # plasma grenades: so far only Eldar carry them
    "Plasma Grenades": "gear/grenades-and-missiles.md#eldar-plasma-grenade", "Blind Grenades": "gear/grenades-and-missiles.md#blind-grenade", "frag grenades": "gear/grenades-and-missiles.md#frag-grenade", "krak grenade": "gear/grenades-and-missiles.md#krak-grenade", "krak grenades": "gear/grenades-and-missiles.md#krak-grenade", "stun grenades": "gear/grenades-and-missiles.md#stun-grenade", "Guass Blaster": "gauss-blaster", "demolition charges": "gear/tools.md#demolition-charge",
    "Tau Pulse Rifle": "pulse-rifle", "Infernus Pistol": "inferno-pistol", "Astartes Bolter": "astartes-bolter-godwyn", "neutron blaster": "vespid-neutron-blaster", "power claw": "power-klaw", "powersword": "eldar-power-sword",
    "Plasma Rifle": "plasma-rifle-tau-battlesuit", "missile pod": "missile-pod-tau-battlesuit", "Smart Missile System": "smart-missile-system-tau-battlesuit", "Broadside Railgun": "broadside-railgun",
    "Ion Cannon": "ion-cannon", "Noise Marine Blastmaster": "blastmaster-hail-of-noise", "Noise Marine Doom Siren": "doom-siren", "Noise Marine Sonic Blaster": "sonic-blaster", "Astartes Chain Axe": "chain-axe",
    "Conversion Beamer": "astartes-conversion-beamer", "Digi-Laser": "digital-weapons", "Eviscerator Chainblade": "eviscerator", "Plasma Cannon": "plasma-cannon", "Howler Rifle": "howler-rifle",
    "Devourer": "devourer", "Kroot Gun": "kroot-gun", "Kroot Bolt Thrower": "kroot-bolt-thrower", "Plasma Gun": "plasma-gun", "Meltagun": "meltagun", "Flamer": "flamer", "Shoota": "shoota", "snazzguns": "snazzgun",
    "laspistol": "laspistol", "Lasgun": "lasgun", "Hand cannon": "hand-cannon", "Burst cannon": "burst-cannon-tau-battlesuit", "Pulse Rifle": "pulse-rifle", "Pulse Carbine": "pulse-carbine", "Pulse Carbines": "pulse-carbine", "Bolt pistol": "bolt-pistol", "Autopistol": "autopistol", "shuriken pistol": "shuriken-pistol", "Chainsword": "chainsword", "Lash Whip": "lash-whip", "Bonesword": "bonesword", "Plasma Pistol": "plasma-pistol"}
ARMOUR_PAGES = {
    "XV-8 Crisis Suit": "xv8-crisis-battlesuit", "XV8 Crisis Suit": "xv8-crisis-battlesuit", "Crisis Battlesuit": "xv8-crisis-battlesuit", "XV-88 Broadside Suit": "xv88-broadside-battlesuit", "Broadside Battlesuit": "xv88-broadside-battlesuit",
    "Astartes Power Armour": "astartes-power-armour", "Corrupted power armour": "astartes-power-armour", "Aspect Armour": "eldar-aspect-armour", "Flak armour": "flak-armour", "Flak cloak": "flak-armour.md#flak-cloak",
    "Flak jacket": "flak-armour.md#flak-jacket", "mesh vest": "mesh-vest", "‘Eavy Armour": "eavy-armor", "Xeno Mesh": "xeno-mesh", "Xeno-mesh": "xeno-mesh", "Xeno–mesh armour": "xeno-mesh", "Gang Leathers": "gang-leathers"}


def link_names(text, table, folder):
    """Link the first mention of each name of the table inside the text."""
    seen = set()

    def one(m):
        to = next(v for k, v in table.items() if k.lower() == m[0].lower())
        if to in seen:
            return m[0]
        seen.add(to)
        return f"[{m[0]}](../{'' if '/' in to else folder + '/'}{to if '.md' in to else to + '.md'})"
    return re.sub(r"(?<![\w-])(?:" + "|".join(re.escape(k) for k in sorted(table, key=len, reverse=True)) + r")(?!\w)", one, text, flags=re.I)


POWER_LINES = {}                                             # page of a power -> its game lines


def cybernetics():
    """name of an augmentation -> (its entry on the page of cybernetics, its game lines)"""
    out = {}
    for x in re.split(r"(?m)^## ", (ROOT / "entities/gear/cybernetics.md").read_text())[1:]:
        name = x.split("\n")[0].strip()
        for n in (name, name + "s"):
            out.setdefault(n, (f"gear/cybernetics.md#{heading_anchor(name)}", {y.lower() for y in re.findall(r"(?m)^\| (DH1|DH2|RT|DW|BC|OW) ", x)}))
    return out


def power_pages():
    """name of a psychic power (or, failing that, of a discipline) -> its page"""
    out = {}
    for folder in ("psychic-powers", "psychic-disciplines"):
        for g in sorted((ROOT / "entities" / folder).glob("*.md")):
            t = g.read_text()
            names = [page_title(t)]
            if m := re.search(r"(?m)^aliases: (\[.*\])$", t):
                names += json.loads(m[1])
            for n in names:
                out.setdefault(re.sub(r" \([^)]*\)$", "", n).replace("'", "’").lower(), f"../{folder}/{g.name}")
            POWER_LINES[f"../{folder}/{g.name}"] = re.search(r"(?m)^lines: \[(.*)\]", t)[1].split(", ")
    return out


POWERS = power_pages()
CYBER = cybernetics()
POWER_NAME = re.compile(r"(?<![\w’-])(?:" + "|".join(re.escape(k) for k in sorted(POWERS, key=len, reverse=True)) + r")(?![\w’-])(?! (?!Powers?\b|Disciplines?\b|Psychic\b)[A-Z])", re.I)


def link_powers(text, line):
    """Link the powers in the field "Psychic Powers". A power needs rules for this game line on its page."""
    m = re.match(r"(\*\*(?:Psychic Powers?|Psychic Techniques|Disciplines):\*\*)(.*)$", text, re.S)
    if not m:
        return text

    def one(k):
        to = POWERS[k[0].lower()]
        return f"[{k[0]}]({to})" if k[0][0].isupper() and ("disciplines" in to or line in POWER_LINES[to]) else k[0]
    return m[1] + POWER_NAME.sub(one, m[2])


def power_block(name, text, line):
    """A psychic power printed with a creature, laid out like the powers on their own pages. The fields differ between the game lines."""
    m = re.fullmatch(r"Action: (?P<Action>.*?)(?: Focus Power: (?P<Focus>.*?))?(?: Opposed: (?P<Opposed>.*?))? Range: (?P<Range>.*?) Sustain(?:ed)?: (?P<Sustained>.*?) Description: (?P<body>.*)", text, re.S)
    if not m:
        return None
    cells = [("Focus Power" if k == "Focus" else k, v) for k, v in m.groupdict().items() if k != "body" and v]
    body = m["body"]
    if m["Focus"]:
        body = re.sub(r"\bPsychic (Bolt|Barrage|Blast|Storm)\b", lambda k: f"[{k[0]}](../psychic-rules/psychic-attacks.md#psychic-{k[1].lower()}-{line})", body, count=1)
    name = re.sub(r"(?i)^psychic power: ", "", name)
    to = POWERS.get(name.replace("'", "’").lower())
    if to and "disciplines" not in to and line not in POWER_LINES[to]:
        to = None                                            # that page has no rules for this game line
    return [f"### {name}", "", "| " + " | ".join(k for k, _ in cells) + " |", "|" + "---|" * len(cells), "| " + " | ".join(v for _, v in cells) + " |", "", body, ""] + ([f"Power page: [{name}]({to})", ""] if to else [])


def split_rules(text):
    """"... text. Traits: a, b. Some Rule: ..." -> one paragraph each, the names in bold"""
    rx = re.compile(r"(?:^|(?<=[.!?”)] ))([A-Z‘][\w’'!-]*(?: (?:of|the|as|and|in|for|to|on|[A-Z‘][\w’'!-]*)){0,5}(?: \(X\))?): (?=[A-Z]|\dd\d|\+\d)")
    text = re.sub(r"(Char: [^.:]*?) (?=(?:Skills|Traits): )", r"\1. ", text)
    hits = list(rx.finditer(text))
    if not hits or len({m[1] for m in hits}) < len(hits):     # the same name twice: speakers of a dialogue
        return [text]
    return [y for y in [text[:hits[0].start()].strip()] if y] + [f"**{m[1]}:** {text[m.end():z.start() if z else len(text)].strip()}" for m, z in zip(hits, hits[1:] + [None])]


def link_creatures(text, own, by_title):
    """Link the creatures a special rule names. One-word names (Immortal, Prisoner) are also common words: only in lists of followers."""
    if not text.startswith("**"):
        return text
    followers = re.match(r"\*\*(?:Minions?|Retinue)\b", text)
    names = {}
    for t, es in by_title.items():
        if t != own and (" " in t or followers):
            for y in (t, t + "s", re.sub(r"y$", "ies", t), re.sub(r"man$", "men", t)):
                names.setdefault(y, f"../{'npcs' if es[0]['kind'] == 'npc' else 'creatures'}/{slugify(t)}.md")
    if to := names.get("Flesh Hound of Khorne"):
        names.setdefault("Flesh Hound", to)
        names.setdefault("Flesh Hounds", to)
    for y in (own, own + "s"):                               # "Tyranid Warrior" inside "Tyranid Warrior Prime" is no other creature
        names[y] = None
    seen = {None}

    def one(m):
        if m[1] or names[m[2]] in seen:                      # inside a link already
            return m[0]
        seen.add(names[m[2]])
        return f"[{m[2]}]({names[m[2]]})"
    head, body = re.match(r"(\*\*.*?\*\*)(.*)$", text, re.S).groups()
    return head + re.sub(r"(\[[^\]]*\]\([^)]*\))|(?<![\w-])(" + "|".join(re.escape(k) for k in sorted(names, key=len, reverse=True)) + r")(?![\w-])", one, body)


def split_top(text, seps=","):
    """Split at separators outside brackets."""
    out, depth, cur = [], 0, ""
    for c in text:
        depth += (c == "(") - (c == ")")
        if c in seps and depth <= 0:
            out.append(cur)
            cur = ""
        else:
            cur += c
    return [x.strip() for x in out + [cur] if x.strip()]


DICE = r"\d*d\d+(?: ?[+–-] ?\d+)?\*?"
LOOSE = [("pen", r"pen(?:etration)?[: ]*(\d+|special|[–—-])"), ("clip", r"(?:clip|shots)[: ]*(\d+|special|unlimited|[–—-])"), ("rld", r"(?:reload|rld)[: -]*((?:\d+ ?)?(?:full|half)|special|[–—-])|((?:\d+ ?)?(?:full|half))"),
         ("class", r"(ranged|melee|basic|pistol|heavy|thrown)"), ("range", r"(\d+ ?m)"), ("dam", rf"(?:(?:dam(?:age)?|dmg|damgae)[: ]*)?({DICE}(?: ?\[?[RIEX]\]?)?)|({DICE} [RIEX] ?\+ ?\d+)|(?:dam(?:age)?|dmg) (special|[–—-])")]


def loose_cells(x, c):
    """Numbers in a less usual form ("clip 8", "Clip12", "25 m", "Full", "1d10+4: Pen 0") go into the cells that are still free -> what is left for Special."""
    if m := re.fullmatch(rf"(?i)((?:damgae: )?{DICE}(?: [RIEX])?|heavy|basic): (pen \d+|\d+m|primitive)", x) or re.fullmatch(rf"({DICE}) (Primitive|Power Field)", x):
        return loose_cells(m[1], c) + loose_cells(m[2], c)
    for k, rx in LOOSE:
        if (m := re.fullmatch(rf"(?i){rx}", x)) and not c[k]:
            v = next(y for y in m.groups() if y)
            if k in ("rld", "class") or v.lower() in ("special", "unlimited"):
                v = re.sub(r"(?<=\d)(?=[FH])", " ", re.sub(r"[a-z]+", lambda w: w[0].capitalize(), v.lower()))
            elif k == "range":
                v = v.replace(" ", "").lower()
            elif k == "dam":
                v = re.sub(r"^(\S+) ([RIEX]) ?\+ ?(\d+)$", r"\1+\3 \2", v)
                v = re.sub(r" ?([+–-]) ?(?=\d)", lambda s: s[1].replace("-", "–"), re.sub(r"[\[\]]", "", v))
            c[k] = "—" if v in ("–", "-") else v
            return []
    one = r"\d*d\d+(?: ?[+–-] ?\d*)?(?:\+(?:SB|Psy Rating))? ?[RIEX](?:/[RIEX])*"
    if not c["dam"] and re.fullmatch(rf"{one}(?:(?: or |/){one})*", x):      # "1d10+5+SB R", "1d10+5 E or 1d10+9 E", "2d10+16 I/R/E"
        c["dam"] = x
        return []
    if not c["dam"] and (m := re.fullmatch(rf"([A-Za-z][A-Za-z ]+): ({one})", x)):      # "counts as power blades: 1d10+7 E"
        c["dam"] = m[2]
        return [m[1]]
    if not c["class"] and x == "Basic/Melee":
        c["class"] = x
        return []
    return [x]


def weapon_cells(name, inside):
    """"Slugga", "20m; S/3/-; 1d10+4 I; Pen 0; ..." -> cells of the table."""
    c = dict.fromkeys(("class", "range", "rof", "dam", "pen", "clip", "rld"), "")
    special = []
    inside = re.sub(r"\b(Pen|Clip):? ?(\d+),? ", r"\1 \2; ", re.sub(r"(?<=\d)D(?=\d)", "d", inside).replace("†", "")) if re.search(r"Pen: |\dD\d|Pen \d+ [A-Z][a-z]", inside) else inside
    inside = re.sub(r"(\d*d\d+(?:\+\d+)? [RIEX]) (?=[A-Z][a-z])", r"\1; ", inside)
    inside = re.sub(r"\] (?=[A-Z])", "], ", inside.removeprefix("melee) ("))       # "Primitive [8] Toxic"
    inside = re.sub(r"\b(Pen|Clip|Reload|Rld): ?(?=[\d—–NF])", r"\1 ", inside)
    inside = re.sub(r"\b(Clip \S+) (?=(?:Rld|Reload)\b)", r"\1; ", inside)
    inside = re.sub(r"\b(Clip|Reload|Rld) ?[–—-](?=[,;]|$)", r"\1 —", inside)
    for x in split_top(inside.replace("−", "–"), ";,"):
        if x in ("—", "–"):
            continue
        if m := re.fullmatch(r"(?:Pen) (.+)", x):
            k, v = "pen", m[1]
        elif m := re.fullmatch(r"(?:Clip|Shots) (.+)", x):
            k, v = "clip", m[1]
        elif m := re.fullmatch(r"(?:Reload|Rld):? (.+)", x):
            k, v = "rld", m[1]
        elif re.fullmatch(r"(?:Range:? )?(?:\d+m?|special)", x):
            k, v = "range", re.sub(r"^Range:? ", "", x)
        elif re.fullmatch(r"[S\d–—-]+ ?/ ?[\d–—-]+ ?/ ?[\d–—-]*", x):
            k, v = "rof", re.sub(r"[—-]", "–", x.replace(" ", ""))
        elif re.fullmatch(r"(?:Dam |each )?\d*[dD]\d+ ?(?:[+–] ?\d+)? ?(?:(?:choose )?[RIEX](?: or [RIEX])*)?|Damage Special", x):
            k, v = "dam", re.sub(r"(?<=\d)(?=[RIEX]$)", " ", re.sub(r" ?\+ ?", "+", x.removeprefix("Damage ").removeprefix("Dam ").replace("D", "d") if x != "Damage Special" else "Special"))
        elif re.fullmatch(r"Basic|Pistol|Heavy|Melee|Thrown|Exotic Melee|Melee/Thrown|Melee or Thrown|Mounted|Vehicle", x):
            k, v = "class", x
        else:
            special += loose_cells(x, c)
            continue
        if c[k]:
            raise SystemExit(f"weapon {name}: {k} twice in {inside!r}")
        c[k] = "—" if v == "–" else v
    c["rld"] = re.sub(r"(?<=\d)(?=[FH](?:ull|alf)$)", " ", c["rld"])
    return [name.rstrip(":"), *c.values(), ", ".join(special)]


CHOICE = re.compile(r"\b(?:either|or|one of)\b")
STATS = re.compile(r" ?\((?=[^()]*(?:\d[dD]\d|Pen\b|\d+m\b|Special\b))(?:[^()]|\([^()]*\))*\)")
EXTRA = re.compile(r"^If equipped with a howdah, then (?=a )|^Particularly flash Nobz might have (?=.* instead)| will be mounted$|(?<=\)) instead$")
COUNT = re.compile(r"^\| (?:\d+d\d+|\d+x?|one|two|three|four|brace of) (?:linked )?(?=[\[A-Za-z])", re.I)
DRONE = "counts as one Tau Pulse Carbine with the twin-linked Quality"
LEAD = re.compile(r"^(?:(?:and|or|plus|either|an?|a pair of|pair of|one|two|\d+|may replace their .*? with)\b ?)+(?=[\[A-Za-z(])")


INSIDE = r"\(((?:[^()]|\([^()]*\))*)\)"
NAME = r"([A-Za-z][\w’'†-]*(?: [\w’'†-]+)*?)"


def modes(text):
    """A weapon with two modes becomes two entries, each with its name and the mode: "Staff of Light (Ranged) (...), Staff of Light (Melee) (...)"."""
    bare = lambda n: re.sub(r"^(?:(?:or|and|either|an?) )+", "", n)                                             # noqa: E731
    text = re.sub(rf"{NAME} \((Ranged|Melee)\) {INSIDE},? (?:and|or) \((Ranged|Melee)\) {INSIDE}", lambda m: f"{m[1]} ({m[2]}) ({m[3]}), {bare(m[1])} ({m[4]}) ({m[5]})", text)
    text = re.sub(rf"{NAME} \(Ranged: ((?:[^()]|\([^()]*\))*)\),? and \(Melee: ((?:[^()]|\([^()]*\))*)\)", lambda m: f"{m[1]} (Ranged) ({m[2]}), {bare(m[1])} (Melee) (Melee; {m[3]})", text)
    text = re.sub(rf"{NAME} \(((?:Basic|Pistol|Heavy);[^()]*?) or Melee; ([^()]*)\)", lambda m: f"{m[1]} (Ranged) ({m[2]}), {bare(m[1])} (Melee) (Melee; {m[3]})", text)
    text = re.sub(rf"{NAME} \(High(?: Setting)?[:—] ?([^()]*?)(?: or |/)Low(?: Setting)?[:—] ?([^()]*)\)", lambda m: f"{m[1]} (High Setting) ({m[2]}), {bare(m[1])} (Low Setting) ({m[3]})", text)
    return re.sub(rf"{NAME} \(([^()]*?), \[Melee\] ([^()]*)\)", lambda m: f"{m[1]} (Ranged) ({m[2]}), {bare(m[1])} (Melee) (Melee; {m[3]})", text)


def weapon_choice(text, link):
    """Where the book lets one choose: its own list first, without the numbers, then the numbers of every weapon by name."""
    if re.match(r"(?:See|As|Any two of the weapons)\b|[^(]* (?:are|fights)\b", text) and not STATS.search(text):
        return [f"**Weapons:** {text.rstrip('. ')}", ""]                                                        # a sentence, no weapon
    printed, text = text, modes(text)
    plain = re.sub(r"\s+([,.;])", r"\1", STATS.sub("", text)).strip()
    plain = re.sub(r" \((?:Ranged|Melee|High Setting|Low Setting)\), [^,.;()]+ \((?:Ranged|Melee|High Setting|Low Setting)\)", "", plain)
    # words that belong to the list, not to the name of a weapon
    text = text.replace("one of the following choices: ", "")
    text = re.sub(r"^Varies\. (?=[A-Z])", "", text)
    text = re.sub(r",? plus any weapons installed by the servitor’s Master", "", text)
    text = re.sub(r"\. Some Spyders may also wield an? ", ", ", text)
    text = re.sub(r",? (?:may instead use weapons as needed|or weapons the victim used)(?=[.,]|$)", "", text)      # stands in the list above the table
    text = re.sub(r"\. Some Boss’ have (Snazzguns) instead \(", r", \1 (", text)
    text = re.sub(r",? and when armed to repel boarders either ", ", ", text)
    text = re.sub(r"combat equipped variants also have (?=heavy)", "", text)
    text = re.sub(r"([Rr]ipper gun) used in melee \(", r"\1 (Melee) (", text)
    text = re.sub(r"^[A-Z][^.;:()]*? (?:one of the following|the following|one of these) weapons: ", "", text)
    text = re.sub(r"[.;,] (?:[A-Z][^.;:()]*? (?:one of the following|the following|one of these) weapons: |Either power fist may be replaced with one of the following[:;] )", ", ", text)
    text = re.sub(r"\b(?:[Oo]ne|[Aa]ny two) of the following:? |\b[Oo]ne of (?=[A-Z])|\beach of which can contain ", "", text)
    text = re.sub(r"\. One in (?:five|ten)\b[^().]*? (?:equipped with|armed with|can carry) an? ", ", ", text)
    text = re.sub(r"\bwhich can be joined together to form a two[- ]handed weapon", "demi-klaives, joined together", text).replace("demi-klaives, joined", "demi-klaives joined")
    if not CHOICE.search(re.sub(r"\([^()]*\)", "", plain)):
        old = weapon_block(text, link)
        new = [COUNT.sub("| ", re.sub(r"^\| and (?=[\[A-Za-z])", "| ", x)).replace(DRONE, "Twin-linked") for x in old]
        return new if new == old and text == printed else [f"**Weapons:** {plain.rstrip('. ')}", ""] + new      # the number carried stands in the list only
    rows = []
    for x in weapon_block(text, link, one_table=True):
        if x.startswith("| Varies |") or re.fullmatch(r"\| (?:or )?any single weapon [^|]*\|(?: — \|)+", x):
            continue
        x = COUNT.sub("| ", x)
        cell = x.split(" | ")[0].removeprefix("| ")
        if x.startswith("| "):
            x = "| " + LEAD.sub("", EXTRA.sub("", cell)) + x[len(cell) + 2:]
        rows.append(x)
    return [f"**Weapons:** {plain.rstrip('. ')}", ""] + rows


def weapon_block(text, link, one_table=False):
    """Rows for "Name (numbers)", plain text for whole sentences between them."""
    out, rows = [], []

    def flush():
        if rows:
            used = [n for n in range(9) if n in (0, 4, 5) or any(r[n] for r in rows)]
            head = ["Weapon", "Class", "Range", "RoF", "Damage", "Pen", "Clip", "Reload", "Special"]
            out.extend(["| " + " | ".join(head[n] for n in used) + " |", "|" + "---|" * len(used)] + ["| " + " | ".join(r[n] or "—" for n in used) + " |" for r in rows] + [""])
            rows.clear()
    text = re.sub(r"(?<=\w), \((?=\d+m)", " (", text.strip())                             # "Lasgun, (100m; ..."
    while text:
        m = re.match(r"([A-Z][^.()]*(?:\([^()]*\)[^.()]*)*?(?: weapons?| options)?): (?=[A-Za-z])", text)
        if m and re.search(r"\b(?:may|can|following weapons)\b", m[1]):              # "He may also take one of the following ranged weapons:"
            if not one_table:
                flush()
                out.extend([m[1] + ":", ""])
            text = text[m.end():]
            continue
        parts = split_top(text, ",;")
        head = parts[0]
        if "(" not in head and re.match(r"[A-Za-z]", head) and "†" not in head:      # "Bite, claws, tiny knives (2d10 R)": one attack
            k = next((k for k, y in enumerate(parts) if "(" in y), None)
            if k and all(re.match(r"[A-Za-z]", y) and "†" not in y for y in parts[:k]):
                head = text[:text.index(parts[k]) + len(parts[k])]
        # a sentence after the last weapon
        s = re.search(r"(?<=[)\w])\. (?=[A-Z])", head)
        rest = text[text.index(head) + len(head):].lstrip(" ,;")
        if s:
            rest, head = head[s.end():] + ((", " + rest) if rest else ""), head[:s.start()]
        for one in re.split(r"(?<=\)) (?=(?:or|and) |[A-Z][a-z]+(?: (?:and|[A-Z][a-z]+))* \(\d+d\d)", head.rstrip(". ")):
            if tail := re.fullmatch(r"(.*?) ?(\(.*\d*d\d.*\)) (with .*|will be mounted)", one):        # "Plasma Pistol (30m; ...) with Red-Dot Laser Sight"
                one = f"{tail[1]} {tail[3]} {tail[2]}"
            one = re.sub(r"(\([^()]*\dd\d[^()]*\)) \(with [^()]*\)$", r"\1", one)         # "(... Gyro-Stabilised) (with integral Markerlight ...)": stands in the list
            m = re.fullmatch(r"(.*?\([^()]*\)) \(((?:[^()]|\([^()]*\))*)\)", one) or re.fullmatch(r"(.*?) ?\((.*)\)", one)
            if re.match(r"Many |He |The |A victim |Some |Select |When |This |These |Each |Any (?!two)", one) and not (m and re.search(r"\d+m|\dd\d", m[2])):
                flush()
                if one_table:
                    return out
                out.extend([head + ("; " + rest if rest else "") + ("" if (head + rest).endswith(".") else "."), ""])
                return out
            only = re.match(r"((?:or |and )?\([A-Z][a-z]+ only\)) (.*) \((.*)\)$", one)
            if only:
                rows.append(weapon_cells(f"{only[1]} {link(only[2])}", only[3]))
            elif m and (two := re.fullmatch(r"(.*\d*d\d.*?) or (\d+m; .*)", m[2])):         # one weapon, struck or shot with
                rows.append(weapon_cells(link(m[1]) + " (Melee)", two[1]))
                rows.append(weapon_cells(link(m[1]) + " (Ranged)", two[2]))
            elif m and (two := re.fullmatch(r"(.*), \[Melee\] (.*)", m[2])):              # a rifle with blades
                rows.append(weapon_cells(link(m[1]), two[1]))
                rows.append(weapon_cells("or, in melee", two[2]))
            elif m and re.search(r"\d[dD]\d|Special|d|^Thrown;|^\d+m;|^SBx3;", m[2]):
                rows.append(weapon_cells(link(m[1]), m[2]))
            else:
                rows.append([link(one)] + [""] * 8)
        text = rest
    flush()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--review", type=Path, default=Path("logs/creature_review.txt"))
    ap.add_argument("--list-problems", action="store_true", help="try every entry, list those that cannot be read, write nothing")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    every = json.loads((ROOT / "data/creatures.json").read_text())["creatures"]
    more = json.loads((ROOT / "data/creature_entries.json").read_text())
    maxims = {key(x) for x in more["maxims"]}
    raw_notes = json.loads((ROOT / "data/ow_notes.json").read_text())
    def load_rows(b):
        rows = load(args.raw_dir, meta[b])
        if meta[b]["line"] in ("bc", "ow"):
            return bc_ow_rows(ow_repairs(b, rows))
        if meta[b]["line"] == "dw":
            return dw_repairs(b, rows)
        if meta[b]["line"] == "rt":
            return rt_repairs(b, rows)
        if b in DH1_LOOSE:
            return dh1_repairs(b, rows)
        return dh1_core_rows(rows) if b == "dh1-core-rulebook" else rows

    notes = {(n["book"], n["page"]): n["text"] for n in raw_notes}
    drops = {(n["book"], n["page"], d) for n in raw_notes for d in n["drop"]}
    today, folder, books, pages, review = dt.date.today().isoformat(), args.out / FOLDER, {}, {}, []
    lab = lambda b: source_label({"slug": b, "line": meta[b]["line"]}, meta) + not_official({"slug": b}, meta)      # noqa: E731
    cite = lambda b, p, q: f"_Source: {lab(b)}, p. {p}" + (f"–{q}" if q != p else "") + "_"                          # noqa: E731
    keys = lambda d: {key(re.sub(r" \((?:Trait|Talent)\)$", "", n)): t for n, t in names(args.out / d).items()}      # noqa: E731
    talents, traits, weapons = keys("talents"), keys("traits"), keys("weapons")
    taken = {p.stem: p for p in args.out.rglob("*.md") if p.parent not in (folder, args.out / "npcs", args.out / creature_categories.FOLDER)}
    sizes, done = {}, []

    def listed(text, first, second, noted, where):
        """Link each entry of a list of talents or traits; those explained on the page itself stay plain."""
        out = []
        for x in split_top(text.rstrip(". ")):
            m = re.match(r"([^(†]*?)\s*(\(.*|†.*|[+–]?\d+)?$", x)
            k = key(m[1])
            k = SPELLED.get(k, k)
            if not (first.get(k) or second.get(k)) and (n := re.match(r"(Fear|Natural Armou?r|Unnatural \w+) (x?\d+.*)$", x)):      # "Fear 2 (Frightening)"
                m, k = n, key(n[1].replace("Armor", "Armour"))
            if k.startswith("unnatural") and k.removeprefix("unnatural") in {c.lower() for c in LONG}:
                k = "unnaturalcharacteristic"
            to = first.get(k) or second.get(k)
            if "†" in x or k in noted or x == "None":
                out.append(x)
            elif to:
                out.append(f"[{m[1]}]({to})" + (" " + m[2] if m[2] else ""))
            else:
                review.append(f"{where}: no page for {x!r}")
                out.append(x)
        return ", ".join(out)

    def fields_linked(x, where):
        """"**Talents:** Add Foresight, Step Aside." inside a description: the names link like those of a profile."""
        m = re.match(r"\*\*(Talents|Traits):\*\* ((?:Add )?)(.*)$", x)
        if not m:
            return x
        first, second = (talents, traits) if m[1] == "Talents" else (traits, talents)
        return f"**{m[1]}:** {m[2]}{listed(m[3], first, second, set(), where)}."

    def weapon_link(name):
        if m := re.fullmatch(r"(.*?)(†*) (\((?:Ranged|Melee|High Setting|Low Setting)\))", name):
            return f"{weapon_link(m[1])}{m[2]} {m[3]}"
        m = re.fullmatch(r"((?:or |and |one |two |an? |either |brace of |\d )*)(.*?)(†*)", name)
        if key(m[2]) in NATURAL:
            return name                                      # the creature's own claws, not the weapon of that name
        to = weapons.get(key(m[2])) or weapons.get(key(m[2]).removesuffix("s"))
        return f"{m[1]}[{m[2]}]({to}){m[3]}" if to else link_names(name, WEAPON_PAGES, "weapons")

    def profile(e, nums, text, where):
        raised, vals = re.match(r"((?:\(\d+\) )*)(.*)$", nums).groups()
        raised, vals = [int(x) for x in re.findall(r"\d+", raised)], vals.split()
        if len(vals) != 9:
            raise SystemExit(f"{where}: characteristics not read: {nums!r}")
        f, own, hits = {}, [], list(FIELD.finditer(text))
        for m, z in zip(hits, hits[1:] + [None]):
            v = text[m.end():z.start() if z else len(text)].strip()
            if m["label"]:
                h = {"Move": "Movement"}.get(m["label"], m["label"])
                if h in f:
                    raise SystemExit(f"{where}: {h} twice")
                f[h] = v
            else:
                own.append((m["mark"], m["note"], v))
        if {"Movement", "Wounds", "Armour", "Total TB", "Skills", "Talents", "Traits", "Weapons"} - set(f) or text[:hits[0].start()].strip():
            raise SystemExit(f"{where}: fields not read: {list(f)}")
        return render(e, raised, vals, f, own, where)

    def render(e, raised, vals, f, own, where):
        times = {LONG[a]: int(b) for a, b in re.findall(r"Unnatural (\w+) \([x×](\d)\)", f.get("Traits", "")) if a in LONG}
        bonus = e.get("bonus", {})
        if list(bonus.values()) != raised:
            raise SystemExit(f"{where}: raised numbers {raised}, data/creatures.json has {bonus}")
        for c, n in bonus.items():
            v = int(vals[CHARS.index(c)])
            if c in times and n != v // 10 * times[c]:
                review.append(f"{where}: {c} {v} (x{times[c]}) should give {v // 10 * times[c]}, printed {n}")
        tb = bonus.get("T", int(vals[3]) // 10 if vals[3].isdigit() else 0)
        if "Total TB" in f and str(tb) != f["Total TB"]:
            review.append(f"{where}: Total TB {f['Total TB']}, but the Toughness row gives {tb}")
        cells = [v.replace("––", "—").replace("–", "—") if not v.isdigit() else v + (f" ({bonus[c]})" if c in bonus else "") for c, v in zip(CHARS, vals)]
        noted = {key(n) for _, n, _ in own}
        out = ["| " + " | ".join(CHARS) + " |", "|" + "---|" * 9, "| " + " | ".join(cells) + " |", ""]
        if e.get("tier"):                                    # Deathwatch's Troops, Elite and Master stand where Dark Heresy has its Threat Rating
            f["Threat Rating"] = e["tier"].removesuffix("s")
        e["threat"] = f.get("Threat Rating", "—").rstrip(". ")
        for h, v in f.items():
            if h == "Weapons":
                continue
            if h in ("Talents", "Traits"):                   # "(Tau Pulse Weapons) Furious Assault": the comma is missing in the book
                v = re.sub(r"(\([^()]*\)) (?=[A-Z])", r"\1, ", v)
            if h == "Talents":
                v = listed(v, talents, traits, noted, where)
            elif h == "Traits":
                v = listed(v, traits, talents, noted, where)
            elif h in ("Armour", "Gear", "Threat Rating"):
                v = v.rstrip(". ")
                if h != "Threat Rating":
                    v = link_names(v, ARMOUR_PAGES, "armour")
            if h in ("Gear", "Cybernetics"):
                v = link_names(v, {n: to for n, (to, ls) in CYBER.items() if meta[e["book"]]["line"] in ls}, "gear")
            out += [f"**{h}:** {v.rstrip('. ') if h == 'Skills' else v}", ""]
        if (v := f.get("Weapons", "").rstrip(". ")) in ("None", "See below"):
            out += [f"**Weapons:** {v}", ""]
            f["Weapons"] = ""
        w = weapon_choice(f["Weapons"], weapon_link) if f.get("Weapons") else []
        have = re.sub(r"[^a-z0-9]", "", re.sub(r"\]\([^)]*\)", "]", " ".join(w)).lower())
        for t in re.findall(r"[A-Za-z0-9]+", re.sub(r"(?i)\b(?:pen|clip|reload|rld|damgae|dmg)(?=[\d:\W])[: -]*|(?<=\d) (?=m\b)", " ", re.sub(r"(?i)\b(pen|clip|reload|rld)(?=\d)|(?<=\d) (?=m\b)", lambda m: m[0] + " " if m[0].strip() else "", f.get("Weapons", "")))):
            if t.lower() not in have and t not in ("Reload", "Rld", "Clip", "Shots", "Damage", "Range") and not (t in ("Ranged", "Melee", "and", "or", "High", "Low", "Setting") and modes(f["Weapons"]) != f["Weapons"]) and not (t == "or" and re.search(r"d\d[^()]* or \d+m; ", f["Weapons"])):
                raise SystemExit(f"{where}: lost from the weapons: {t!r}")
        out += w
        f_ = {"Wounds": "—", "Movement": "—", **f}
        sizes[e["name"]] = (f_["Wounds"], f_["Movement"])
        e["row"] = cells + [f_["Wounds"].rstrip("."), f_["Movement"].rstrip("."), f.get("Armour", "—").rstrip(". ")]
        rules = [y for mark, n, v in own for y in [f"**{mark}{n}:** " + v.split(" • ")[0].split(" •")[0], ""] + ([*("- " + b for b in re.split(r" ?• ?", v)[1:]), ""] if "•" in v else [])]
        return out, rules

    for e in every:
        b = e["book"]
        if b not in books:
            books[b] = load_rows(b)
        P, name = books[b], e["name"]
        head = lambda text, a: next((n for n, (p, x) in enumerate(P) if n >= a and x.startswith("#") and key(x) == key(text)), None)      # noqa: E731
        i = head(e.get("start", name), next(n for n, (p, _) in enumerate(P) if p == e["page"]))
        j = head(e["stop"], i + 1)
        if i is None or j is None:
            raise SystemExit(f"{name}: start or stop not found")
        # the profile's own heading may repeat the name of the next section: only stop at the section itself
        rows = [(p, x) for p, x in P[i + 1:j] if p <= e.get("last", 10**6) and (b, p) not in notes]
        where = f"{name}, {lab(b)} p. {e['page']}"
        for a, new in e.get("edit", []):
            at = [n for n, (_, x) in enumerate(rows) if (x == a[1:] if a[0] == "=" else a in x)]      # "=": the whole paragraph
            if len(at) != 1:
                raise SystemExit(f"{where}: edit found {len(at)} times: {a!r}")
            rows[at[0]] = (rows[at[0]][0], new if a[0] == "=" else rows[at[0]][1].replace(a, new))
        first, last = P[i][0], rows[-1][0]
        parts, rules, prof, shared = [["", []]], [], None, []
        if "common" in e:
            c = head(e["common"][0], next(n for n, (p, _) in enumerate(P) if p == e["page"]))
            shared = [x for _, x in P[c + 1:head(e["common"][1], c + 1)]]
        for a in range(len(rows) - 1):                       # "–Name of the speaker I" + "have heard": the I opens the next paragraph
            if re.match(r"[–—-]", rows[a][1]) and rows[a][1].endswith(" I") and re.match(r"[a-z]", rows[a + 1][1]):
                rows[a], rows[a + 1] = (rows[a][0], rows[a][1][:-2]), (rows[a + 1][0], "I " + rows[a + 1][1])
        n, special = 0, False
        while n < len(rows):
            p, x = rows[n]
            nxt = rows[n + 1][1] if n + 1 < len(rows) else ""
            n += 1
            if x.startswith("#") and STAT.match(nxt):
                body, m = [], n + 2
                while m < len(rows) and not rows[m][1].startswith("#"):
                    body.append(rows[m][1])
                    m += 1
                if key(x) in {key(w) for w in e.get("without", [])}:
                    n = m
                    continue
                if key(x) != key(e.get("profile", name)) or prof:
                    raise SystemExit(f"{where}: unexpected profile {x!r}")
                prof, own = profile(e, rows[n + 1][1], " ".join(body), where)
                rules += own
                at, n = p, m
            elif x.startswith("#") and e.get("ship") and nxt.startswith("Hull: "):
                prof, at = [], p
                while not rows[n][1].startswith(("#", "†")):
                    a, v = rows[n][1].split(": ", 1)
                    prof += [f"**{a}:** {v}", ""]
                    sizes[name] = (f"{v} hull integrity" if a == "Hull Integrity" else sizes.get(name, ("—",))[0], "ship rules")
                    n += 1
                rules += [f"**{rows[n][1].split(': ', 1)[0]}:** {rows[n][1].split(': ', 1)[1]}", ""]
                n += 1
            elif x.startswith("#"):
                special = key(x) == "specialrules"
                if not special:
                    h = x.lstrip("# ")
                    parts.append([nice(h) if h.isupper() else h, []])
            elif special:
                at_ = list(RULE.finditer(x))
                if not at_ or at_[0].start():
                    raise SystemExit(f"{where}: special rules not read: {x[:80]!r}")
                for m, z in zip(at_, at_[1:] + [None]):
                    v, *bullets = re.split(r" ?• ?", x[m.end():z.start() if z else len(x)].strip())
                    rules += [f"**{m[1]}:** {v}", ""] + ([*("- " + y for y in bullets), ""] if bullets else [])
            else:
                to = parts[-1][1]
                if re.match(r"[a-z(]", x):                   # goes on where a page, column or box cut the text
                    if not (to and UNFINISHED.search(to[-1])):
                        to = next((q[1] for q in reversed(parts) if q[1] and UNFINISHED.search(q[1][-1])), None)
                    if to is None:
                        raise SystemExit(f"{where}: loose end: {x[:80]!r}")
                    to[-1] += " " + x
                elif to and UNFINISHED.search(to[-1]) and not re.match(r"[–—-]", to[-1]) and not re.match(r"[“–—-]", x):
                    to[-1] += " " + x                        # cut before a capital: "a seemingly crippled" + "Eldar ship"
                else:
                    to.append(x)
        if prof is None:
            raise SystemExit(f"{where}: no profile")
        title = e.get("title", name)
        slug = slugify(title)
        if slug in taken or folder / f"{slug}.md" in pages:
            raise SystemExit(f"{title}: file name taken by {taken.get(slug)}; give the entry another title")
        e["title"], e["slug"] = title, slug
        used, tables, text = e.get("notes", []), [], []
        for t, h, body in e.get("tables", []):
            tables += [f"### {t}", "", "| " + " | ".join(h) + " |", "|" + "---|" * len(h)] + ["| " + " | ".join(r) + " |" for r in body] + [""]
        if e.get("ship"):
            prof = prof + ["_This creature is printed with a starship profile and uses the rules for starships._", ""]
        parts[0][1][:0] = shared
        for h, ps in parts:
            if h and not ps:
                raise SystemExit(f"{where}: empty section {h!r}")
            text += ([f"### {h}", ""] if h else []) + spaced([y for x in ps for y in re.split(r"(?<=”) (?=[–—])", x)])
        for p in used:
            text += [f"### Note printed on p. {p}", ""] + [y for x in notes[b, p] for y in ("> " + x, ">")][:-1] + [""]
        if e.get("split"):                                   # rules and fields run together
            prof, rules, text = ([z for y in ys for z in ([y] if not y or y.startswith(("|", "#", ">", "_")) else [w for v in split_rules(y) for w in (v if y in prof else fields_linked(v, where), "")][:-1])] for ys in (prof, rules, text))
        e.update(first=first, last=last, at=at, body_prof=prof, body_rules=rules, body_tables=tables, body_text=text)
        done.append(e)

    def other(e, starts):
        """An entry of Creatures Anathema or Mark of the Xenos -> its profile, rules and text."""
        b, line = e["book"], meta[e["book"]]["line"]
        P, where = books[b], f"{e['title']}, {lab(e['book'])} p. {e['page']}"
        i = first_row(e)
        ends = [n for n in starts[b] if n > i]
        if "stop" in e:
            ends.append(next(n for n in range(i + 1, len(P)) if P[n][1].startswith("#") and key(P[n][1]) == key(e["stop"])))
        own_head = i + 1 < len(P) and STAT.match(P[i + 1][1])       # the entry starts at the heading of its profile
        rows = [r for r in P[i + (0 if own_head else 1):min(ends, default=len(P))]]
        for a, new in e.get("edit", []):
            at = [n for n, (_, x) in enumerate(rows) if (x == a[1:] if a[0] == "=" else a in x)]      # "=": the whole paragraph
            if len(at) != 1:
                raise SystemExit(f"{where}: edit found {len(at)} times: {a!r}")
            rows[at[0]] = (rows[at[0]][0], new if a[0] == "=" else rows[at[0]][1].replace(a, new))
        rows = [(p, y) for p, x in rows for y in x.replace("\u00ad", "").split("\n") if y.strip()]       # an edit may set a heading apart
        if b == "dw-markofthexenos":
            rows = [(p, y) for p, x in rows for y in headings_apart(book_names(x))]
        rows = [(p, x) for p, x in rows if p <= e.get("last", 10**6) and not re.fullmatch(r"-{4,}", x) and (b, p, x[:60]) not in drops and key(x) not in maxims and not re.fullmatch(r"\d+|i", x)]
        if "from" in e:                                      # the section starts with text about something else
            rows = rows[next(n for n, (_, x) in enumerate(rows) if x.startswith(e["from"])):]
        if "until" in e:
            rows = rows[:next(n for n, (_, x) in enumerate(rows) if x.startswith(e["until"]))]
        for h in e.get("skip", []):                          # a box about something else
            a = next(n for n, (_, x) in enumerate(rows) if x.startswith("#") and key(x) == key(h))
            z = next((n for n in range(a + 1, len(rows)) if rows[n][1].startswith("#")), len(rows))
            del rows[a:z]
        last = max([p for p, _ in rows])
        stats = [n for n, (_, x) in enumerate(rows) if STAT.match(x)]
        plain = lambda x: key(re.sub(r"(?i)\s*(\([^)]*\))?\s*profile(\s*\([^)]*\))?$|\s*\([^)]*\)$", "", x))                       # noqa: E731
        mine = next(n for n in stats if plain(rows[n - 1][1]) == plain(e["profile"])) if e["profile"] else None
        seen_sizes = []
        text_rows, rules, prof, at = [], [], [], rows[mine][0] if e["profile"] else e["page"]
        if not e["profile"]:                                 # a creature that uses the profile of another, such as the Bruul Parasite
            sizes[e["name"]], e["row"], e["threat"] = ("—", "—"), ["—"] * 12, e.get("rating") or e.get("tier", "—").removesuffix("s")
        cut_ = [n - 1 for n in stats] + [len(rows)]
        text_rows += rows[:cut_[0]]
        for k, n in enumerate(stats):
            block = rows[n + 2:cut_[k + 1]]
            stage = next((x for x in e.get("stages", []) if key(x[1]) == key(rows[n - 1][1])), None)
            if stage:                                        # several profiles of one creature: a stage ends at the next heading
                z = next((m for m, r in enumerate(block) if r[1].startswith("#")), len(block))
                block, after = block[:z], block[z:]
            t, rest = assemble(block, line)
            if stage:
                rest += after
            if n != mine and not stage:                                    # another creature of the same section: only its general text stays
                own_part = False
                for r in rest:
                    if r[1].startswith("#"):
                        own_part = key(r[1]) == "specialrules" or any(plain(r[1]) == plain(rows[m - 1][1]) for m in stats if m != mine)
                    if not own_part:
                        text_rows.append(r)
                continue
            f, own, foot, pre = parse(t, loose="dw" if b in DW_LOOSE else line in ("bc", "ow") or b in RT_LOOSE or b in DH1_LOOSE)
            if "Wounds" not in f and "Magnitude" in f:        # a Horde: its Magnitude stands in the place of the Wounds
                f = {("Wounds" if h == "Magnitude" else h): (f"Magnitude {v}" if h == "Magnitude" else v) for h, v in f.items()}
            if pre or {"Movement", "Wounds", *([] if stage or e.get("no_skills") else ["Skills"])} - set(f) - set(e.get("lacks", [])):
                raise SystemExit(f"{where}: fields not read: {list(f)} {pre[:60]!r}")
            for h in ("Talents", "Traits"):                  # "(x2) Unnatural Toughness": the comma is missing in the book
                if h in f:
                    f[h] = re.sub(r"(\([x×]\d\))\.? (?=[A-Z])", r"\1, ", f[h])
            raised, vals = re.match(r"((?:\(\d+\) )*)(.*)$", rows[n + 1][1]).groups()
            raised, vals = [int(x) for x in re.findall(r"\d+", raised)], vals.split()
            if "chars" in e:                                 # measured by position: the row is damaged in the text
                raised, vals = list(e.get("bonus", {}).values()), e["chars"]
            if "infamy" in e:
                f = {"Infamy": e["infamy"], **f}
            if len(vals) != 9:
                raise SystemExit(f"{where}: characteristics not read: {vals}")
            if stage and len(stage) > 2:                     # its own raised numbers
                e["bonus"] = stage[2]
            one, _ = render(e, raised, vals, f, [("", a, v) for a, v in own], where)
            one += [y for x in foot for y in (f"_{x}_", "")]
            if stage:
                seen_sizes.append(sizes[e["name"]])
                sizes[e["name"]] = tuple(" / ".join(dict.fromkeys(x.rstrip(".") for x in xs)) for xs in zip(*seen_sizes))
                common = next((m for m, y in enumerate(one) if y.startswith("**") and not re.match(r"\*\*(Movement|Wounds)", y)), None)
                if e.get("common") and common:
                    one[common:common] = [f"### {e['common']}", ""]
                one = [f"### {stage[0]}", ""] + one
            prof += one
            rules += [[a, v] for a, v in own]
            text_rows += rest
        if marks := e.get("labels"):                         # run-in labels of those sections: a paragraph each; a heading set in the text; a footnote with the name it belongs to
            Q = []
            for p, x in P:
                if p in {q for q, _ in e["also"]}:
                    if h := next((h for _, h in e["also"] if x.startswith(h + " ")), None):
                        Q.append((p, "#### " + h))
                        x = x[len(h) + 1:]
                    if m := re.search(r"([A-Z][\w’ -]+)†(?=[,.]).* †([A-Z].*)$", x):
                        x = x[:m.start(2) - 1].rstrip().replace("†", "") + f" {m[1].strip()}: {m[2]}"
                        marks = [*marks, m[1].strip()]
                    parts_ = re.split(rf" (?=(?:{'|'.join(map(re.escape, marks))}): )|^(?=(?:{'|'.join(map(re.escape, marks))}): )", x)
                    Q += [(p, re.sub(rf"^({'|'.join(map(re.escape, marks))}):", r"**\1:**", re.sub(r"^(Skills: .*),$", r"\1.", y))) for y in parts_ if y]
                else:
                    Q.append((p, x))
            P = Q
        for p, head in e.get("also", []):                    # a section about this creature printed elsewhere in the book
            k = next(n for n, (q, x) in enumerate(P) if q == p and x.startswith("#") and key(x) == key(head))
            text_rows.append(P[k])
            for r in P[k + 1:]:
                if r[1].startswith("#") or r[0] > p + 1 or r[1] == "A":
                    break
                text_rows.append(r)
                if re.search(r"profiles? can be found on page \S+$", r[1]):      # the end of an introduction; the adventure goes on behind it
                    break
        if e.get("shared"):                                  # sub-sections about one of the other creatures
            others, keep, skip = {plain(rows[m - 1][1]) for m in stats if m != mine}, [], False
            for r in text_rows:
                if r[1].startswith("#"):
                    skip = plain(r[1]) in others
                if not skip:
                    keep.append(r)
            text_rows = keep
        behind = []
        marked, text_rows = text_rows, []                    # "... text. † Frenzy: A Crotalid ..." and "... text. † As normal, ...": footnotes behind other text
        for p, x in marked:
            if x.startswith(("#", "|")) or not re.search("[†‡¥]", x):
                text_rows.append((p, x))
                continue
            for y in re.split(r"(?<=[.!?)]) (?=†+ ?[A-Z])", re.sub("[‡¥]", "†", x)):
                own = y.startswith("†")
                y = re.sub(r"\s+([,.;)])", r"\1", re.sub(r"\s*†+\s*", " ", y)).strip()
                m = re.match(r"([A-Z][^.:;]{2,45}): (.*)$", y, re.S) if own else None
                if m:
                    behind.append([m[1], m[2]])
                elif own and y:                              # a footnote without a name stands under the profile
                    prof += [f"_{y}_", ""]
                elif y:
                    text_rows.append((p, y))
        parts, special = [["", []]], False
        for p, x in text_rows:
            if re.match(r"#+ [–-]", x):                      # a signature set as a heading
                x = "–" + x.lstrip("# –-")
            if x.startswith("|") or re.match(r"Table \d", x):
                review.append(f"{where}: left out, see the item pages: {x[:60]!r}")
                continue
            if x.startswith("#"):
                h = x.lstrip("# ")
                special = key(h) == "specialrules"
                if not special:
                    parts.append([nice(h.upper()) if re.search(r"[a-z][A-Z]", h) or h.isupper() or h.islower() else h, []])
                continue
            first_rule = RULE.match(x)
            if special and (first_rule or rules):
                if first_rule:
                    hits = list(RULE.finditer(x))
                    rules += [[m[1], x[m.end():z.start() if z else len(x)].strip()] for m, z in zip(hits, hits[1:] + [None])]
                else:
                    bare = next((q for q in parts if q[0] and not q[1]), None)
                    if bare and not UNFINISHED.search(rules[-1][1]):
                        bare[1].append(x)                    # the text of a heading that the layout put in front of the rules
                    else:
                        rules[-1][1] += " " + x
                continue
            special = False
            to = parts[-1][1]
            if re.match(r"[a-z(]", x):
                spots = [(q[1], len(q[1]) - 1) for q in reversed(parts) if q[1]] + [(r, 1) for r in reversed(rules + behind)]
                hit = next(((c, k) for c, k in spots if UNFINISHED.search(c[k])), None)
                if not hit:
                    raise SystemExit(f"{where}: loose end on p. {p}: {x[:80]!r}")
                hit[0][hit[1]] += " " + x
            elif to and len(to[-1]) > 95 and not re.match(r"[–—]\s?\w", to[-1]) and UNFINISHED.search(to[-1]) and not re.match(r"[“–—-]", x):
                to[-1] += " " + x
            else:
                to.append(x)
        rules += behind
        if line in ("dh1", "rt", "dw"):                      # rules run together
            apart = []
            for a, v in rules:
                v = re.sub(r"(?<=\w) :", ":", v)
                hits = [m for m in VARIANT.finditer(v) if m.start() and m[1] not in LABELS.split("|") and (v[m.start() - 2] != ":" or re.search(r"\bfollowing\b[^.:]*: $", v[:m.start()]))]
                apart.append([a, v[:hits[0].start()].strip() if hits else v])
                item = "- " if hits and re.search(r"\bfollowing\b[^.:]*:$|following changes\b[^.:]*\.$", apart[-1][1]) else ""      # variants: a list under the rule that introduces them
                apart += [[item + m[1], v[m.end():z.start() if z else len(v)].strip()] for m, z in zip(hits, hits[1:] + [None])]
            for n in range(1, len(apart)):
                if apart[n - 1][0].startswith("- ") and re.fullmatch(r"Adrenal Glands|Toxin Sacs|Regeneration \(\d+\)|Poison", apart[n][0]):
                    apart[n][0] = "- " + apart[n][0]
            rules = apart
        empty = [h for h, ps in parts if h and not ps]
        if empty:
            review.append(f"{where}: headings without text left out: {empty}")
        return prof, [y for a, v in rules for y in ([f"**{a}**", ""] + weapon_choice(v.rstrip(". "), weapon_link) if a in ("Slugga Boy", "Shoota Boy", "Loota Boy", "Burna Boy", "Forgefiend Options") else [f"- **{a[2:]}:** {v}", ""] if a.startswith("- ") else [f"**{a}:** {v}", ""])], [x for x in parts if x[1]], at, last

    def first_row(e):
        hit = [n for n, (p, x) in enumerate(books[e["book"]]) if p == e["page"] and x.startswith("#") and x.lstrip("# ") == e["start"]]
        if not hit:
            raise SystemExit(f"{e['title']}: no heading {e['start']!r} on p. {e['page']} of {e['book']}")
        return hit[0]

    for r in done:
        r["kind"] = "creature"
    for e in more["creatures"]:
        if e["book"] not in books:
            books[e["book"]] = load_rows(e["book"])
    for b, p, a, after in more["moves"]:                     # the end of a sentence that the layout put into another section
        P = books[b]
        here, there = p if isinstance(p, list) else (p, p)
        i, j = (next(n for n, (q, x) in enumerate(P) if q == pp and x.startswith(y)) for y, pp in ((a, here), (after, there)))
        P[j] = (there, P[j][1] + " " + P[i][1])
        del P[i]
    starts, problems = {}, []
    for e in more["creatures"]:
        starts.setdefault(e["book"], set()).add(first_row(e))
    for e in more["creatures"]:
        e["name"] = f"{e['book']}|{e['title']}"
        try:
            prof, rules, parts, at, last = other(e, starts)
        except (SystemExit, StopIteration, ValueError, AttributeError) as err:
            if not args.list_problems:
                raise
            problems.append(f"PROBLEM {e['title']} | {e['book']} p. {e['page']} | {type(err).__name__} {str(err)[:300]}")
            continue
        b, text = e["book"], []
        nest = {key(h): n for n, hs in e.get("nest", {}).items() for h in hs}
        powers = False                                       # powers stand one level below the heading "Psychic Powers"
        for h, ps in parts:
            more = int(nest.get(key(h or ""), 0))
            if h and ps and (block := power_block(h, ps[0], meta[b]["line"])):
                rest = [y for x in ps[1:] for y in (x, "")]  # the rest of the text, in front of the link to the power page
                k = len(block) - (2 if block[-2].startswith("Power page: ") else 0)
                seg, more = block[:k] + rest + block[k:], more or int(powers)
            else:
                powers = bool(re.search(r"(?i)psychic powers?$", h or ""))
                if e.get("split") or re.search(r"(?i)adventure seeds?$", h or ""):      # rules and fields run together in the description
                    ps = [fields_linked(y, f"{e['title']}, {b} p. {e['page']}") for x in ps for y in split_rules(x)]
                seg = ([f"### {h}", ""] if h else []) + spaced([y for x in ps for y in re.split(r"(?<=”) (?=[–—])", x)])
            text += [re.sub(r"^(?=### )", "#" * more, y) for y in seg]
        used = [p for p in range(e["page"], last + 1) if (b, p) in notes]
        for p in used:
            text += [f"### Note printed on p. {p}", ""] + [y for x in notes[b, p] for y in ("> " + x, ">")][:-1] + [""]
        if b in DW_LOOSE or b == "rt-hostileacquisitions":   # small capitals come out as mixed case: "WArsmith koros"
            text = [f"### {nice(y[4:].rstrip(':').lstrip('+ ').upper())}".replace("Lxxxiii", "LXXXIII") if y.startswith("### ") and re.search(r"[a-z][A-Z]|^### [a-z+]|:$|Lxxxiii", y) else y for y in text]
        text = [z for y in text for z in (table_lines(y) if y.startswith(TABLE) else [y])]
        rules = ["**Familiar Features:** " + familiar_rules.link(y.removeprefix("**Familiar Features:** ")) if y.startswith("**Familiar Features:** ") else y for y in rules]
        e.update(slug=slugify(e["title"]), first=e["page"], last=last, at=at, body_prof=prof, body_rules=rules, body_text=text)
        done.append(e)

    seen_text = {}

    def texts(b):                                            # the text of a book as letters only, and its words
        if b not in seen_text:
            t = " ".join(x for _, x in load(args.raw_dir, meta[b]))
            seen_text[b] = (re.sub(r"[^a-z]", "", t.lower()), set(re.findall(r"[A-Za-z’'-]+", t)))
        return seen_text[b]
    cyber = {n: to for n, (to, ls) in CYBER.items() if "dh2" in ls}
    more_done, more_problems = dh2_creatures.entries(ROOT, texts, (listed, talents, traits, weapon_link, link_names, cyber, slugify, review))
    problems += more_problems
    if more_problems and not args.list_problems:
        raise SystemExit("\n".join(more_problems))
    for e in more_done:
        sizes[e["name"]] = (e["row"][9], e["row"][10])
    done += more_done
    if args.list_problems:
        print("\n".join(problems) or "no problems")
        return

    def cite_all(x):
        """The pages of the description, with those of sections printed elsewhere in the book."""
        more = sorted({p for p, _ in x.get("also", [])} - set(range(x["first"], x["last"] + 1)))
        line = cite(x["book"], x["first"], x["last"])
        return re.sub(r"_$", "".join(f", {p}" for p in more) + "_", line) if more else line

    by_title = {}
    for e in done:
        by_title.setdefault(e["title"], []).append(e)
    for title, es in by_title.items():
        es.sort(key=lambda e: (LINE_ORDER.index(meta[e["book"]]["line"]), "core" not in e["book"]))
        e, d = es[0], args.out / ("npcs" if es[0]["kind"] == "npc" else FOLDER)
        group = next((x["group"] for x in es if x["kind"] == "creature" and "body_tables" in x), e["group"])
        for x in es:
            x["group"] = group
        slug, lines = e["slug"], [meta[x["book"]]["line"] for x in es]
        if slug in taken or d / f"{slug}.md" in pages or len({x["book"] for x in es}) != len(es) or len({x["kind"] for x in es}) > 1:
            raise SystemExit(f"{title}: file name taken by {taken.get(slug)}, two entries of one book, or both creature and named character")
        # several books of one game line: the heading and the first table name the book too
        twice = {x for x in lines if lines.count(x) > 1}
        if len({meta[x["book"]]["authority"] == "fan" for x in es}) > 1:     # official and fan-made on one page: say which is which
            twice |= {meta[x["book"]]["line"] for x in es if meta[x["book"]]["authority"] == "fan"}
        line_of = {x["book"]: meta[x["book"]]["line"] for x in es}
        head_of = {b: LINE_NAMES[n] + (f" – {lab(b).split(' ', 1)[1]}" if n in twice else "") for b, n in line_of.items()}
        lines = list(dict.fromkeys(lines))
        src = [f"{meta[x['book']]['line']}/{x['book']} p{p}" for x in es for p in sorted({*range(x["first"], x["last"] + 1), *x.get("notes", []), *(p for p, _ in x.get("also", []))})]
        out = front(title, slug, e["kind"], [e["kind"], slugify(group)], lines, src, today)
        fan = all(meta[x["book"]]["authority"] == "fan" for x in es)
        if fan:                                              # as on the other pages that only fan books have
            out = [re.sub(r"^(tags: \[.*)\]$", r"\1, fan-made]\nauthority: fan", y) for y in out]
        out += [f"# {title}", "", *([f"> **Fan-made:** this creature is not from an official rulebook. It appears only in {' and '.join(source_label({'slug': b, 'line': meta[b]['line']}, meta) for b in dict.fromkeys(x['book'] for x in es))}.", ""] if fan else []),
                f"**Group:** [{group}](../{creature_categories.FOLDER}/{slugify(group)}.md)", ""]
        if len(es) > 1:
            out += ["## At a glance", "", "| Game line | " + " | ".join(CHARS) + " | Wounds | Movement | Armour | Threat Rating |", "|" + "---|" * 14]
            out += [f"| {lab(x['book']) if line_of[x['book']] in twice else line_of[x['book']].upper()} | " + " | ".join(x["row"] + [x["threat"]]) + " |" for x in es]
            out += ["", "A number in brackets is the characteristic bonus printed in the book, where it is not simply the tens digit.", ""]
        for x in es:
            deep = "#" if len(es) > 1 else ""
            sub = lambda ls: [re.sub(r"^(?=###+ )", deep, y) for y in ls]                                           # noqa: E731
            if not x["body_prof"] and not x["body_rules"]:   # text only, such as the Daemonhost generator
                out += ([f"## {head_of[x['book']]}", ""] if deep else []) + sub(x["body_text"]) + [cite_all(x), ""]
                continue
            out += ([f"## {head_of[x['book']]}", ""] if deep else []) + [f"{deep}## {'Profile' if x['body_prof'] else 'Rules'}", ""] + [link_creatures(y, title, by_title) if y.startswith("**Retinue:") else link_powers(y, meta[x["book"]]["line"]) for y in x["body_prof"]]
            if x["body_rules"]:
                out += sub(["### Special rules", ""]) + [link_powers(link_creatures(y, title, by_title), meta[x["book"]]["line"]) for y in x["body_rules"]]
            out += sub(x.get("body_tables", [])) + [cite(x["book"], x["at"], x["at"]), ""] + ([f"{deep}## Description", ""] + sub(x["body_text"]) + [cite_all(x), ""] if x["body_text"] else [])
        for h in [y.lstrip("# ") for y in out if re.match(r"#+ .*\(Table \d+–\d+\)$", y)]:                # a table on this page that the text names
            name, a, z = re.fullmatch(r"(.*) \(Table (\d+)–(\d+)\)", h).groups()
            plain_h = f"{name} (Table {a}-{z})"                                                             # with a hyphen every reader makes the same anchor of it
            anchor = re.sub(r"[^\w\- ]", "", plain_h.lower()).replace(" ", "-")
            out = [y.replace(h, plain_h) if y.startswith("#") else y for y in out]
            rx = re.compile(rf"(?<!\[)\bTable:? {a}[–-] ?{z}\b(?:: {re.escape(name)})?(?!\))")
            out = [y if y.startswith(("#", "|", "_Source")) else rx.sub(lambda m: f"[{m[0]}](#{anchor})", y, count=1) for y in out]
        pages[d / f"{slug}.md"] = out

    for kind, index, head, intro in (("creature", FOLDER, "Creatures", "Creatures and kinds of opponents, sorted by group. Named individuals are under [Named characters](../npcs/npcs.md)."),
                                     ("npc", "npcs", "Named characters", "Named individuals with a profile of their own, sorted by group. Kinds of creatures and opponents are under [Creatures](../creatures/creatures.md).")):
        mine = [es for es in by_title.values() if es[0]["kind"] == kind]
        flat = [e for es in mine for e in es]
        out = front(head, index, "index", [kind, "index"], sorted({meta[e["book"]]["line"] for e in flat}), sorted({f"{meta[e['book']]['line']}/{e['book']}" for e in flat}), today)
        out += [f"# {head}", "", intro, ""]
        for g in dict.fromkeys(es[0]["group"] for es in mine):
            out += [f"## {g}", "", f"About this group: [{g}](../{creature_categories.FOLDER}/{slugify(g)}.md)", "", "| Name | Game line | Threat Rating | Wounds | Movement | Source |", "|---|---|---|---|---|---|"]
            for es in mine:
                if es[0]["group"] == g:
                    out += [f"| [{e['title']}]({e['slug']}.md) | {meta[e['book']]['line'].upper()} | {e.get('threat', '—')} | {sizes[e['name']][0].rstrip('.')} | {sizes[e['name']][1].rstrip('.')} | {lab(e['book'])}, p. {e['page']} |" for e in es]
            out.append("")
        pages[args.out / index / f"{index}.md"] = out

    def load_book(b):
        if b not in books:
            books[b] = load_rows(b)
        return [(p, y) for p, x in books[b] for y in (headings_apart(book_names(x)) if b == "dw-markofthexenos" else [x])]

    ours = (folder, args.out / "npcs", args.out / creature_categories.FOLDER)
    pages.update(creature_categories.pages(ROOT, args.out, books, load_book, meta, by_title, maxims, drops, (front, spaced, nice, key, slugify, cite, LINE_NAMES, LINE_ORDER, today)))
    previous = snapshot(list(ours))
    for d in ours:
        shutil.rmtree(d, ignore_errors=True)                 # only now: a failed check leaves the old pages alone
    for f_, x in pages.items():
        write_page(f_, re.sub(r"\n{3,}", "\n\n", "\n".join(x).replace("¶", "\n")).rstrip() + "\n", previous.get(f_))
    review += [f"category pages, p. {p}: joined {a!r} + {b!r}" for p, a, b in creature_categories.joined]
    args.review.write_text("\n".join(review) + "\n")
    print(f"{sum(es[0]['kind'] == 'creature' for es in by_title.values())} creatures, {sum(es[0]['kind'] == 'npc' for es in by_title.values())} named characters, {sum(len({meta[x['book']]['line'] for x in es}) > 1 for es in by_title.values())} in several game lines, 2 index pages; {len(review)} remarks -> {args.review}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
