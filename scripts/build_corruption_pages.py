"""build_corruption_pages.py -- entities/corruption-and-mutation/: mutations, malignancies, Corruption Points, fear, insanity, the
Gifts of the Gods (BC) and the Path of Damnation (DH1), one page each, one section per game line. Other pages link here through rule_links.py.

The roll ranges stand inside or behind the text of their rows in the extracted text; they were checked by position in the PDFs.
Every range and every name must be found, or the build stops.
"""
import argparse
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_item_pages import source_label  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402
import rule_links  # noqa: E402

FOLDER = "corruption-and-mutation"
SHORT = {"dh1": "DH1", "rt": "RT", "dw": "DW", "bc": "BC", "ow": "OW", "dh2": "DH2"}
DH1, RT, DW, BC, OW, DH2 = "dh1-core-rulebook", "rt-corerulebook", "dw-corerulebook", "bc-core-rulebook", "ow-core-rulebook", "dh2-core-rulebook"
MAL = ("Palsy|Dark-hearted|Ill-fortuned|Skin Afflictions|Night Eyes|Morbid|Witch-mark|Fell Obsession|Hatred|Irrational Nausea|Wasted Frame|Night Terrors|"
       "Poor Health|Distrustful|Malign Sight|Ashen Taste|Bloodlust|Blackouts|Strange Addiction")
MAL_ROLLS = "01–10 11–15 16–20 21–22 23–25 26–30 31–33 34–45 46–50 51–55 56–60 61–63 64–70 71–75 76–80 81–83 84–90 91–93 94–00"
SHORT_MAL = MAL.replace("|Hatred", "")                       # OW and DH2 print 18 rows, without Hatred
TABLES = {                                                   # (book, page, table): (names, ranges)
    (DH1, 335, "Table 12-3: Minor Mutations"): ("Grotesque|Tough Hide|Misshapen|Feels No Pain|Brute|Nightsider|Big Eyes|Malformed hands|Tox Blood|Wyrdling|Roll on Table 12-4",
                                                "01–20 21–30 31–40 41–50 51–60 61–70 71–80 81–85 86–89 90–99 100"),
    (DH1, 336, "Table 12-4: Major Mutations"): ("Vile Deformity|Aberration|Degenerate Mind|Ravaged Body|Clawed/Fanged|Necrophage|Corrupted Flesh|Vile Alacrity|Hideous Strength|"
                                                "Multiple Appendages|Worm|Nightmarish|Malleable|Winged|Corpulent|Corrosive Bile|Hellspawn",
                                                "01–25 26–35 36–40 41–50 51–60 61–65 66–70 71–75 76–80 81–85 86–90 91–92 93–94 95–96 97–98 99 00"),
    (DH1, 240, "Table 8–8: Malignancies"): (MAL, MAL_ROLLS),
    (RT, 301, "Table 10–8: Malignancies"): (MAL, MAL_ROLLS),
    (RT, 370, "Table 14–3: Mutations"): ("Grotesque|Tough Hide|Misshapen|Feels No Pain|Brute|Nightsider|Mental Regressive|Malformed Hands|Tox Blood|Hulking|Wyrdling|Vile Deformity|"
                                         "Aberration|Degenerate Mind|Ravaged Body|Clawed/Fanged|Necrophage|Corrupted Flesh|Venomous|Hideous Strength|Multiple Appendages|Worm|"
                                         "Nightmarish|Malleable|Winged|Corpulent|Shadow Kin|Corrosive Bile|Hellspawn",
                                         "01–05 06–10 11–15 16–20 21–25 26–30 31–35 36–40 41–45 46–50 51–55 56–59 60–63 64–67 68–71 71–74 75–78 79–81 82–85 86–89 90–91 92–93 94 95 96 97 98 99 0"),
    (OW, 309, "Table 9-9: Malignancies"): (SHORT_MAL, "1–10 11–15 16–20 21–22 26–30 31–33 34–45 46–50 51–55 56–60 61–63 64–70 71–75 76–80 81–83 84–90 91–93 94–00"),
    (DH2, 291, "Table 8–15: Malignancies"): (SHORT_MAL, "01–10 11–15 16–20 21–25 26–30 31–33 34–45 46–50 51–55 56–60 61–63 64–70 71–75 76–80 81–83 84–90 91–93 94–100"),
    (DH2, 293, "Table 8–16: Mutations"): ("Bestial Hide|Unnatural Arms|Sightless Orbs|Swollen Brute|Deathsight|Cursed Fleshmetal|Razor Fangs|Excessive Legs|Wings|Serpentine Tail|"
                                          "Searing Blood|Witch-Curse|Bone-Blades|Cannibalistic Urge|Corrupted Flesh|It Will Not Die!|Warp Gaze|Warp Regeneration|The Warp Made Manifest",
                                          "01–06 07–11 12–17 18–25 26–30 31–36 37–43 44–49 50–54 55–60 61–69 70–77 78–84 85–89 90–92 93–94 95–97 98–99 100"),
}
# single numbers also stand in the rules themselves: the words around them
AROUND = {(RT, "94"): r"(?<=Fear 3 )94 ", (RT, "95"): r"(?<=as one- )95 ", (RT, "96"): r"(?<=Trait at a )96 ", (RT, "97"): r"(?<=no longer )97 ", (RT, "98"): r"(?<=into the )98 ",
          (RT, "99"): r" 99(?= Hellspawn)", (RT, "0"): r"(?<=Fear \(2\), )0 ", (DH2, "100"): r"(?<=He gains the )100 "}
TRACK = [("01–30", "Tainted", "+0", "—"), ("31–60", "Soiled", "–10", "First Test"), ("61–90", "Debased", "–20", "Second Test"), ("91–99", "Profane", "–30", "Third Test")]


def paragraphs(raw, rec):
    """As paras() in dev_helpers.py."""
    md = (raw / rec["line"] / rec["slug"] / f"{rec['slug']}-full.md").read_text()
    return [(int(p), " ".join(x.replace("‟", "’").replace("„", "‘").split())) for p, b in re.findall(r"(?s)<!-- page (\d+) -->(.*?)(?=<!-- page \d+ -->|\Z)", md)
            for x in b.split("\n\n") if x.strip() and not x.strip().startswith("<!--")]


def table(rows, book, page, title):
    names, rolls = (x.split(s) for x, s in zip(TABLES[book, page, title], ("|", " ")))
    if len(names) != len(rolls):
        raise SystemExit(f"{title} ({book}): {len(names)} names, {len(rolls)} ranges")
    on = [x for p, x in rows if p == page]
    i = next(n for n, x in enumerate(on) if x.lstrip("# ") == title)
    text = " ".join(x for x in on[i + 1:] if not x.startswith("#") and not re.match(r"(?:For every 10|Corruption Points \(CP\)|a doom to be avoided|A character’s Corruption|Havelock has)", x))
    text = re.sub(r"^(?:Roll|D100 ROLL|Roll D100) (?:Effect|EFFECT|MUTATION|Mutation) ", "", text)
    if title.startswith("Table 12-3"):
        text = re.sub(r" 100 (?=Roll on Table 12-4)", " ", text)
    for r in rolls:
        if title.startswith("Table 12-3") and r == "100":
            continue
        rx = AROUND.get((book, r)) or rf"(?<![\w–(-]){r}(?![\w–)-]) ?"
        text, n = re.subn(rx, "", text)
        if n != 1:
            raise SystemExit(f"{title} ({book}): range {r} found {n} times")
    text = re.sub(r"(?<=[a-z])- (?=(?:quarter|filled)\b)", "-", text)
    cuts = []
    for name in names:
        found = [m.start() for m in re.finditer(re.escape(name) + ("" if name.startswith("Roll on") else ": "), text)]
        found = [x for x in found if not cuts or x > cuts[-1]]
        if not found:
            raise SystemExit(f"{title} ({book}): no {name}")
        cuts.append(found[0])
    if text[:cuts[0]].strip():
        raise SystemExit(f"{title} ({book}): text in front of the first row: {text[:cuts[0]]!r}")
    body = [text[a:z].strip().replace("ifine", "fine").replace("damage )", "damage)").replace("character ’s", "character’s") for a, z in zip(cuts, cuts[1:] + [len(text)])]
    return ["| Roll | Effect |", "|---|---|"] + [f"| {r} | {x if x.startswith('Roll on') else re.sub(r'^([^:]{3,40}):', r'**\1:**', x)} |" for r, x in zip(rolls, body)] + [""]


def between(rows, page, start, last=None, stop=None, drop=None):
    """The paragraphs under a heading, up to the next heading or the one named."""
    k = next((n for n, (p, x) in enumerate(rows) if p == page and x.startswith("#") and x.lstrip("# ").lower() == start.lower()), None)
    if k is None:
        raise SystemExit(f"no heading {start!r} on p. {page}")
    out = []
    for p, x in rows[k + 1:]:
        if x.startswith("#"):
            if x.lstrip("# ").lower() == start.lower():      # chapter headings stand in the text twice
                continue
            break
        if p > (last or page) or re.match(r"Table \d|CP Total Degree of", x):
            break
        if drop and re.match(drop, x):
            continue
        if out and (re.match(r"[a-z]", x) or re.match(r"60 Insanity points, and", x)):
            out[-1] += " " + x
        else:
            out.append(re.sub(r"^((?:Disturbing|Frightening|Horrifying|Terrifying) \([^)]*\)) (?=[A-Z])", r"• \1: ", x))
    return out


RADICAL = "dh1-the-radical-s-handbook"
SHOCK = ["The character is badly startled", "Fear grips the character", "Reeling with shock", "The character is frozen", "Panic grips", "(?:Fainting dead away|The character faints dead away)", "Totally overcome",
         "The character laughs hysterically", "The (?:creature or )?character (?:crumples|slumps)", "The character’s mind (?:completely )?(?:snaps|breaks)", "The character is so (?:affected|overcome)"]
SHOCK_ROLLS = "01–20 21–40 41–60 61–80 81–100 101–120 121–130 131–140 141–160 161–170 171+".split()
TRAUMA = ["The character becomes withdrawn", "The character must compulsively", "The character is constantly fearful", "The character suffers from a temporary", "The character reacts to", "The character suffers vivid",
          "The character is struck dumb", "Extremely distressed", "The character (?:temporarily becomes|suffers a fit of) hyster", "The character becomes completely"]
TRAUMA_ROLLS = "01–40 41–70 71–100 101–120 121–130 131–140 141–150 151–160 161–170 171+".split()
GODS = ("Khorne", "Slaanesh", "Nurgle", "Tzeentch")
DISORDERS = {"Tzeentch": (279, "8–5", "Obsessive Cleanliness|Conspiracy Theorist|Rule of Nine|Dark Magiks|Self Improvement"), "Nurgle": (280, "8–6", "Entropy|Self-Mortification|Garrulous|Slovenly|A Touch of Plague"),
             "Slaanesh": (280, "8–7", "Unspeakable Urge|Irenic|Absolute Pleasure|Secretive|Perfectionist"), "Khorne": (280, "8–8", "Blind Hatred|Frenzy|Blood Soaked|Abstemious|Dead Inside")}


def by_starts(text, starts, rolls, what):
    """Rows of a table set as sentences: every row is known by its first words, every range is taken out of the text once."""
    for r in rolls:
        a, _, b = r.partition("–")
        rx = rf"(?<![\w–(-])0?{int(a)} ?[–-] ?{b}(?![\w–-]) ?" if b else rf"(?<![\w–-]){r[:-1]}’?\+ ?"
        text, n = re.subn(rx, "", text)
        if n != 1:
            raise SystemExit(f"{what}: range {r} found {n} times")
    cuts = []
    for x in starts:
        m = next((m for m in re.finditer(x, text) if not cuts or m.start() > cuts[-1]), None)
        if not m:
            raise SystemExit(f"{what}: no row {x!r}")
        cuts.append(m.start())
    if text[:cuts[0]].strip():
        raise SystemExit(f"{what}: text in front of the first row: {text[:cuts[0]]!r}")
    body = [re.sub(r"\s+", " ", text[a:z]).strip() for a, z in zip(cuts, cuts[1:] + [len(text)])]
    return ["| Roll | Result |", "|---|---|"] + [f"| {r} | {re.sub(r'^([A-Z][^:.]{3,30}):', r'**\1:**', x)} |" for r, x in zip(rolls, body)] + [""]


def pipes(x):
    """A table that the text already holds as "| a | b | |---|---| | c | d |"."""
    return re.sub(r" \| \| ", " |\n| ", re.sub(r"\| \|---", "|\n|---", re.sub(r"---\| \|", "---|\n|", x))).split("\n") + [""]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    today = datetime.date.today().isoformat()
    text = {b: paragraphs(args.raw_dir, meta[b]) for b in (DH1, RT, DW, BC, OW, DH2, RADICAL)}

    def cite(b, pages):
        return [f"_Source: {source_label({'slug': b, 'line': meta[b]['line']}, meta)}, p. {pages}_", ""]

    def paras(xs):
        return [y for x in xs for y in (x, "")]

    def tab(b, page, title):
        number, name = re.fullmatch(r"Table ([\d–-]+): (.*)", title).groups()
        return [f"### {name} ({SHORT[meta[b]['line']]})", "", f"_Printed as Table {number.replace('-', '–')}._", ""] + table(text[b], b, page, title)

    def track(b, name, end):
        rows = [f"| {' | '.join(r)} |" for r in TRACK] + [f"| {end[0]} | {end[1]} | — | — |"]
        return [f"### {name}", "", "| Corruption Points | Degree of Corruption | Malignancy Test | Mutation |", "|---|---|---|---|"] + rows + [""]

    pages = {}
    # ---------- mutations
    out = ["Changes of the body, by pollution or by the Warp. How a character comes to a mutation differs between the game lines; Black Crusade uses the Gifts of the Gods instead.", ""]
    out += [f"## {SHORT['dh1']}", ""] + paras([x for p, x in text[DH1] if p == 335 and x.startswith("One of the most pervasive")])
    out += ["### Gaining Mutations", ""] + paras(between(text[DH1], 335, "Gaining Mutations")) + paras(between(text[DH1], 335, "Mutation"))
    out += tab(DH1, 335, "Table 12-3: Minor Mutations") + tab(DH1, 336, "Table 12-4: Major Mutations")
    out += ["### Mutation from Corruption", ""] + paras([x for p, x in text[DH1] if p == 240 and x.startswith("A character’s Corruption Points total")]) + cite(DH1, "240, 335–336")
    out += [f"## {SHORT['rt']}", ""] + paras(between(text[RT], 369, "Mutations")) + ["### Gaining Mutations", ""] + paras(between(text[RT], 369, "GAINING MUTATIONS"))
    k = max(n for n, (p, x) in enumerate(text[RT]) if p == 369 and x.lstrip("# ").lower() == "mutation")
    out += paras([text[RT][k + 1][1]]) + tab(RT, 370, "Table 14–3: Mutations")
    out += ["The book prints 71 in two rows (68–71 and 71–74).", ""]
    out += ["### Mutation from Corruption", ""] + paras([next(x for p, x in text[RT] if p == 300 and x.startswith("A character’s Corruption Points total")) + " " + next(x for p, x in text[RT] if p == 301)]) + cite(RT, "300–301, 369–370")
    out += [f"## {SHORT['ow']}", ""] + paras(between(text[OW], 310, "MUTATION")) + cite(OW, "310")
    out += [f"## {SHORT['dh2']}", ""] + paras(between(text[DH2], 292, "mutation")) + tab(DH2, 293, "Table 8–16: Mutations") + cite(DH2, "292–293")
    pages["mutations"] = ("Mutations", ["dh1", "rt", "ow", "dh2"], [(DH1, 240), (DH1, 335), (DH1, 336), (RT, 300), (RT, 301), (RT, 369), (RT, 370), (OW, 310), (DH2, 292), (DH2, 293)], out)
    # ---------- malignancies
    out = ["Scars of body and soul, rolled when a character fails a Malignancy Test.", ""]
    for b, page, test, title, shown in ((DH1, 239, "The Malignancy Test", "Table 8–8: Malignancies", "239–240"), (RT, 300, "THE MALIGNANCY TEST", "Table 10–8: Malignancies", "300–301"),
                                        (OW, 310, "THE MALIGNANCY TEST", "Table 9-9: Malignancies", "309–310"), (DH2, 291, "the malignanCy test", "Table 8–15: Malignancies", "291")):
        at = next(k[1] for k in TABLES if k[0] == b and k[2] == title)
        out += [f"## {SHORT[meta[b]['line']]}", "", "### The Malignancy Test", ""] + paras([x for x in between(text[b], page, test) if x.startswith("For every 10")]) + tab(b, at, title)
        if b == OW:
            out += ["The book has no row for 23–25.", ""]
        out += cite(b, shown)
    pages["malignancies"] = ("Malignancies", ["dh1", "rt", "ow", "dh2"], [(DH1, 239), (DH1, 240), (RT, 300), (RT, 301), (OW, 309), (OW, 310), (DH2, 291)], out)
    # ---------- Corruption Points
    out = ["How characters gain Corruption Points and what follows from them.", ""]
    threats = ["Warp Shock", "Rending the Veil", "Sorcery", "Blasphemous Lore", "Dark Deeds", "Vile Persuasion"]
    see = "What follows: [Malignancies](malignancies.md#{0}), [Mutations](mutations.md#{0})."
    for b, page, a in ((DH1, 239, 239), (RT, 300, 300)):
        line = meta[b]["line"]
        out += [f"## {SHORT[line]}", ""] + paras(between(text[b], a, "Corruption", drop=r"ORRUPTION")) + ["### Corruption Points", ""] + paras([next(x for p, x in text[b] if p == page and re.match(r"(?:All Acolytes sooner|Corruption Points \(CP\))", x))])
        out += ["### Moral Threats", ""] + paras(between(text[b], page, "Moral Threats"))
        for t in threats:
            body = between(text[b], page, t)
            if b == RT and t == "Warp Shock":
                body = [body[0] + " " + next(x for p, x in text[RT] if p == 300 and x.startswith("Corruption Points inflicted on him"))]
            if b == RT and t == "Warp Shock" or b == DH1 or t != "Warp Shock":
                out += paras([f"**{t}:** {body[0]}"] + body[1:])
        out += track(b, "The Corruption Track (Table 8–7)" if b == DH1 else "The Corruption Track (Table 10–7)", ("00" if b == DH1 else "0", "Damned—Character removed from play"))
        out += [see.format(line), ""] + cite(b, "239" if b == DH1 else "299–300")
    out += [f"## {SHORT['dw']}", ""] + paras(between(text[DW], 283, "CORRUPTION"))
    for h in ("Corruption and Space Marines", "Corrupting NPCs", "Sources of Corruption"):
        out += [f"### {h}", ""] + paras([re.sub(r" (?=Should a human ally)", "\n\n", re.sub(r" • ", "\n- ", x)) for x in between(text[DW], 283, h)])
    for t in threats:
        if any(p == 283 and x.lstrip("# ").lower() == t.lower() for p, x in text[DW]):
            out += paras([f"**{t}:** {between(text[DW], 283, t)[0]}"])
    out += cite(DW, "283")
    first = next(x for p, x in text[OW] if p == 309 and x.startswith("The corrupting taint of Chaos"))
    out += [f"## {SHORT['ow']}", ""] + paras([first + " " + next(x for p, x in text[OW] if p == 309 and x.startswith("a doom to be avoided"))])
    out += ["### Corruption Points", ""] + paras([next(x for p, x in text[OW] if p == 309 and x.startswith("Corruption Points (CP)"))])
    moral = between(text[OW], 310, "MORAL THREATS")[0]
    out += ["### Moral Threats", ""] + paras(re.split(r" (?=\*\*)", re.sub(rf"(?<=[.:)] )({'|'.join(threats)}):", r"**\1:**", moral)))
    out += track(OW, "Corruption Track (Table 9–10)", ("100+", "Damned—Character is removed from play")) + [see.format("ow"), ""] + cite(OW, "309–310")
    out += [f"## {SHORT['dh2']}", ""] + paras(between(text[DH2], 290, "CorruPtion")) + ["### Corruption Points", ""] + paras(between(text[DH2], 290, "CorruPtion Points"))
    out += track(DH2, "The Corruption Track (Table 8–14)", ("100+", "Damned—Character is removed from play. Only in death can your soul be redeemed."))
    out += ["### Roleplaying Corruption", ""] + paras([x.replace("failing to st withstand", "failing to withstand").replace("in the 41 Millennium", "in the 41st Millennium") for x in between(text[DH2], 292, "rolePlaying CorruPtion")]) + ["### Removing Corruption", ""] + paras(between(text[DH2], 292, "removing CorruPtion"))
    out += [see.format("dh2"), ""] + cite(DH2, "290–292")
    pages["corruption-points"] = ("Corruption Points", ["dh1", "rt", "dw", "ow", "dh2"], [(DH1, 239), (RT, 299), (RT, 300), (DW, 283), (OW, 309), (OW, 310), (DH2, 290), (DH2, 291), (DH2, 292)], out)

    def on(b, *ps):
        return [x for p, x in text[b] if p in ps]

    def pick(b, page, start):
        return next(x for x in on(b, page) if x.startswith(start))

    def upto(xs, first, last):
        """The paragraphs from the one that starts with `first` to the one that starts with `last`."""
        i = next(n for n, x in enumerate(xs) if re.match(first, x))
        j = next(n for n, x in enumerate(xs) if n >= i and re.match(last, x))
        return xs[i:j + 1]

    def no_heads(xs):
        return [x for x in xs if not x.startswith("#")]

    def secs(b, page, heads, last=None):
        """[(heading in the book, title on the page)] -> sections"""
        o = []
        for h, t in heads:
            o += ([f"### {t}", ""] if t else []) + paras([re.sub(r" (?=\*\*)", "\n\n", x) for x in between(text[b], page, h, last or page)])
        return o

    # ---------- fear
    out = ["Fear Tests, their difficulty and what happens when they fail. The Trait of creatures that cause it: [Fear](../traits/fear.md).", ""]
    levels = ["Fear (1) Disturbing", "Fear (2) Frightening", "Fear (3) Horrifying", "Fear (4) Terrifying"]
    difficulty = {DH1: "Nightwing, Revenant, Synofian Bore Worm|Carnosaur, Dusk Stalker, Murder Gholam|Incarnate Daemon, Astral Spectre, Psychneuein|The King in Rags and Tatters",
                  RT: "Rak’Gol Marauder|Ebon Geist|Yu’vath Bone Warden|The Walking Nightmare"}

    def fear(b, page, number, extra=None):
        head = ["Degree of Fear", "Test modifier"] + ([extra[0]] if extra else [])
        rows = [[a, m] for a, m in zip(levels, ("+0", "–10", "–20", "–30"))]
        for r, x in zip(rows, extra[1] if extra else []):
            r.append(x)
        seen = " ".join(on(b, page))
        for x in [y for r in (extra[1] if extra else []) for y in re.findall(r"[\w’]+", r)]:
            if x not in seen:
                raise SystemExit(f"fear, {b}: {x!r} is not on p. {page}")
        return [f"### Fear Test Difficulties ({SHORT[meta[b]['line']]})", "", f"_Printed as Table {number}._", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + [f"| {' | '.join(r)} |" for r in rows] + [""]

    def shock(b, number, xs, note):
        name = SHORT[meta[b]["line"]]
        return [f"### The Shock Table ({name})", "", f"_Printed as Table {number}._ {note}", ""] + by_starts(" ".join(xs), SHOCK, SHOCK_ROLLS, f"shock, {b}")
    add10 = "Roll 1d100 and add 10 for every Degree of Failure."
    out += [f"## {SHORT['dh1']}", ""] + paras([pick(DH1, 233, "Fear comes into effect")]) + ["### Degrees of Fear", ""] + paras([pick(DH1, 233, "Some things are clearly")]) + fear(DH1, 233, "8–3", ("Example adversaries", difficulty[DH1].split("|")))
    out += secs(DH1, 233, [("Failing the Fear Test", "Failing the Fear Test"), ("Shock and snapping out of it", "Shock and Snapping out of It")])
    out = [x for x in out if not x.startswith(("“As the mind", "spirit, as death", "the immortal, such"))]
    out += shock(DH1, "8-4", [pick(DH1, 234, "01–20")], add10) + secs(DH1, 234, [("Very Bad Things", "Very Bad Things")]) + cite(DH1, "233–234")
    out += [f"## {SHORT['rt']}", ""] + paras(between(text[RT], 296, "FEAR")) + secs(RT, 296, [("degRees of feaR", "Degrees of Fear")]) + fear(RT, 295, "10–3", ("Example adversaries", difficulty[RT].split("|")))
    out += secs(RT, 296, [("faIlINg the feaR test", "Failing the Fear Test"), ("shock aNd sNaPPINg out of It", "Shock and Snapping out of It")])
    out += shock(RT, "10–4", upto(on(RT, 295), "The character is badly", r"171\+"), add10) + secs(RT, 296, [("VeRY Bad thINgs", "Very Bad Things")]) + cite(RT, "295–296")
    marines = no_heads(upto(on(DW, 278), "Space Marines do not deal", "Fear the creature possesses"))
    out += [f"## {SHORT['dw']}", ""] + paras(between(text[DW], 278, "FEAR")) + ["### And They Shall Know No Fear", ""] + paras([re.sub(r" • ", "\n- ", " ".join(marines))])
    out += secs(DW, 279, [("DEGREES OF FEAR", "Degrees of Fear")]) + fear(DW, 278, "9–6") + secs(DW, 279, [("FAILING THE FEAR TEST", "Failing the Fear Test"), ("SHOCK AND SNAPPING OUT OF IT", "Shock and Snapping out of It")])
    out += ["### The Shock Table (DW)", "", f"_Printed as Table 9–7._ {add10}", ""] + pipes(pick(DW, 278, "| Roll | Result |")) + secs(DW, 279, [("VERY BAD THINGS", "Very Bad Things")]) + cite(DW, "278–279")
    first = on(BC, 278)
    out += [f"## {SHORT['bc']}", ""] + paras([pick(BC, 278, "Fear comes into effect") + " " + pick(BC, 278, "event or creature is.")]) + fear(BC, 278, "8–3", ("Test modifier, Heretics", ["+10", "+0", "–10", "–20"]))
    out += ["### Harbingers of Doom", ""] + paras([pick(BC, 278, "Heretics in BLACK CRUSADE")]) + secs(BC, 279, [("FAILING THE FEAR TEST", "Failing the Fear Test"), ("SHOCK AND SNAPPING OUT OF IT", "Shock and Snapping out of It")])
    out += shock(BC, "8–4", [x.removeprefix("Roll Result ") for x in upto(first, "Roll Result 01–20", "The character is so overcome")], add10) + secs(BC, 279, [("FEAR GUIDELINES", "Fear Guidelines")]) + cite(BC, "278–279")
    out += [f"## {SHORT['ow']}", ""] + paras(between(text[OW], 306, "FEAR")) + secs(OW, 306, [("DEGREES OF FEAR", "Degrees of Fear")]) + fear(OW, 306, "9-6")
    out += secs(OW, 306, [("FAILING THE FEAR TEST", "Failing the Fear Test"), ("SHOCK AND SNAPPING OUT OF IT", "Shock and Snapping out of It")])
    lost = no_heads(upto(on(OW, 305), "The character is badly", "The character is so overcome"))
    k = next(n for n, x in enumerate(lost) if x.startswith("The character crumples"))
    if "161-170" not in " ".join(lost):                      # the range is missing in the text of the book; the row is not
        lost.insert(k, "161-170")
    out += shock(OW, "9-5", lost, add10) + secs(OW, 306, [("VERY BAD THINGS", "Very Bad Things")]) + cite(OW, "305–306")
    out += [f"## {SHORT['dh2']}", ""] + paras(between(text[DH2], 286, "fear")) + secs(DH2, 286, [("degrees of fear", "Degrees of Fear")]) + fear(DH2, 286, "8–10")
    out += secs(DH2, 286, [("failing the fear test", "Failing the Fear Test")]) + secs(DH2, 287, [("shoCk and snaPPing out of it", "Shock and Snapping out of It")])
    out += shock(DH2, "8–11", upto(on(DH2, 288), "01–20", "The character is so overcome"), "Roll 1d100 and add 10 for every degree of failure after the first.") + secs(DH2, 287, [("very bad things", "Very Bad Things")]) + cite(DH2, "286–288")
    pages["fear-tests"] = ("Fear Tests", ["dh1", "rt", "dw", "bc", "ow", "dh2"], [(DH1, 233), (DH1, 234), (RT, 295), (RT, 296), (DW, 278), (DW, 279), (BC, 278), (BC, 279), (OW, 305), (OW, 306), (DH2, 286), (DH2, 287), (DH2, 288)], out)

    # ---------- insanity
    out = ["How characters gain Insanity Points, and the traumas and disorders that follow.", ""]
    mad = [("0–9", "Stable", "n/a", "None"), ("10–39", "Unsettled", "+10", "—"), ("40–59", "Disturbed", "+0", "1st—Minor (at 40)"), ("60–79", "Unhinged", "–10", "2nd—Severe (at 60)"), ("80–99", "Deranged", "–20", "3rd—Acute (at 80)")]

    def madness(b, number, end="Terminally Insane—character retires from play"):
        return ["### The Insanity Track", "", f"_Printed as Table {number}, in steps of ten._", "", "| Insanity Points | Degree of Madness | Trauma modifier | Disorder |", "|---|---|---|---|"] + [f"| {' | '.join(r)} |" for r in mad] + [f"| 100+ | {end} | — | — |", ""]

    def trauma(b, number, xs, note=add10):
        return [f"### Mental Traumas ({SHORT[meta[b]['line']]})", "", f"_Printed as Table {number}._ {note}", ""] + by_starts(" ".join(xs), TRAUMA, TRAUMA_ROLLS, f"traumas, {b}")

    def named(x):                                            # "Examples ...: Fear of the Dead: ... Fear of Insects: ..."
        return re.sub(r"(?<=[.:]) (Fear of the Dead|Fear of Insects|Kleptomania|Self-Mortification|Dead Comrade|Dead Acolyte|Flashbacks|Invulnerability|Righteousness): ", r"\n\n**\1:** ", x)

    def disorders(b, first, heads):
        o = ["### Types of Mental Disorder", ""] + paras(between(text[b], first[0], first[1]))
        for page, h, t, deep in heads:
            body = paras([named(x) for x in between(text[b], page, h, page)])
            o += [f"**{t}:** {body[0]}"] + body[1:] if deep else [f"#### {t}", ""] + body
        return o
    kinds = [(238, "Obsession/Compulsion", "Obsession/Compulsion", 0), (238, "Kleptomania", "Kleptomania", 1), (238, "Self-Mortification", "Self-Mortification", 1), (238, "Visions and Voices", "Visions and Voices", 0),
             (238, "Dead Comrade", "Dead Comrade", 1), (238, "Flashbacks", "Flashbacks", 1), (238, "Delusion", "Delusion", 0), (238, "Invulnerability", "Invulnerability", 1), (238, "Righteousness", "Righteousness", 1), (238, "Horrific Nightmares", "Horrific Nightmares", 0)]
    out += [f"## {SHORT['dh1']}", ""] + paras([x for x in on(DH1, 235) if x.startswith(("Characters in Dark Heresy are", "In Dark Heresy these dangers"))]) + secs(DH1, 235, [("Degrees of Madness", "Degrees of Madness")]) + madness(DH1, "8–5")
    out += secs(DH1, 235, [("Mental Trauma", "Mental Trauma"), ("Gaining Mental Disorders", "Gaining Mental Disorders")]) + trauma(DH1, "8–6", upto(on(DH1, 236), "01–40", "be gently led"))
    out += secs(DH1, 236, [("The Severity of Disorders", "The Severity of Disorders")])
    out += disorders(DH1, (236, "Types of Mental Disorder"), [(236, "The Flesh is Weak!", "The Flesh is Weak!", 0), (236, "Phobia", "Phobia", 0), (236, "Fear of the Dead", "Fear of the Dead", 1), (236, "Fear of Insects", "Fear of Insects", 1)] + kinds)
    out += secs(DH1, 238, [("Only the Insane Shall Prosper…", "Only the Insane Shall Prosper")])
    out += ["### Removing Insanity Points", ""] + paras([pick(DH1, 238, "With the GMs permission"), pick(DH1, 238, "• Prayer, fasting")]) + cite(DH1, "235–238")
    out += [f"## {SHORT['rt']}", ""] + paras(between(text[RT], 297, "Going Insane")) + secs(RT, 297, [("DEGREES OF MADNESS", "Degrees of Madness")]) + madness(RT, "10–5")
    out += secs(RT, 297, [("MENTAL TRAUMA", "Mental Trauma"), ("GAINING MENTAL DISORDERS", "Gaining Mental Disorders")]) + trauma(RT, "10–6", upto(on(RT, 298), "The character becomes withdrawn", r"171\+"))
    out += secs(RT, 298, [("DISORDERS AND THEIR SEVERITY", "The Severity of Disorders")])
    rk = [(299, h, t, d) for _, h, t, d in kinds if t != "Horrific Nightmares"]
    out += disorders(RT, (298, "TYPES OF MENTAL DISORDER"), [(298, "the flesh Is Weak!", "The Flesh is Weak!", 0), (298, "PhoBIa", "Phobia", 0), (298, "feaR of the dead", "Fear of the Dead", 1), (299, "feaR of INsects", "Fear of Insects", 1)] + rk + [(299, "hoRRIfIc NIghtmaRes", "Horrific Nightmares", 0)])
    out += secs(RT, 298, [("oNlY the INsaNe shall PRosPeR…", "Only the Insane Shall Prosper")]) + secs(RT, 299, [("REMOVING INSANITY POINTS FROM A CHARACTER", "Removing Insanity Points")]) + cite(RT, "297–299")
    out += [f"## {SHORT['dw']}", "", "Battle-Brothers roll for Battle Trauma and their Primarch’s Curse instead of mental traumas and disorders.", ""] + paras(between(text[DW], 279, "INSANITY")) + secs(DW, 279, [("INSANITY POINTS", "Insanity Points")])
    out += ["### The Insanity Track (DW)", "", "_Printed as Table 9–8._", ""] + pipes(pick(DW, 279, "| Insanity Points |")) + secs(DW, 280, [("INSANITY TESTS", "Insanity Tests")])
    out += ["### Battle Trauma", "", "_Printed as Table 9–9._", ""] + pipes(pick(DW, 280, "| Roll | Battle Trauma |"))
    for h, t in (("BATTLE RAGE", "Battle Rage"), ("EAR OF THE EMPEROR", "Ear of the Emperor"), ("ANCESTRAL SPIRITS", "Ancestral Spirits"), ("RIGHTEOUS CONTEMPT", "Righteous Contempt"), ("ENDLESS REDEMPTION", "Endless Redemption")):
        body = paras(between(text[DW], 280, h))
        out += [f"**{t}:** {body[0]}"] + body[1:]
    out += ["### Primarch’s Curse", ""] + paras(between(text[DW], 281, "PRIMARCH’S CURSE"))
    for page, h, t in ((281, "BURN THE WITCH (BLACK TEMPLARS)", "Burn the Witch (Black Templars)"), (281, "BLACK RAGE (BLOOD ANGELS)", "Black Rage (Blood Angels)"), (281, "THE SECRET (DARK ANGELS)", "The Secret (Dark Angels)"),
                       (281, "CURSE OF THE WULFEN (SPACE WOLVES)", "Curse of the Wulfen (Space Wolves)"), (282, "THIRST FOR GLORY (STORM WARDENS)", "Thirst for Glory (Storm Wardens)"), (282, "PRIDE OF ULTRAMAR (ULTRAMARINES)", "Pride of Ultramar (Ultramarines)")):
        body = " ".join(between(text[DW], page, h, 282))
        out += [f"#### {t}", ""] + paras(re.sub(r" ?(Level [123] \([^)]*\)):", r"\n\n**\1:**", body).strip().split("\n\n"))
    out += ["### Removing Insanity Points", ""] + paras([pick(DW, 283, "With the GM’s permission")]) + cite(DW, "279–283")
    out += [f"## {SHORT['bc']}", ""] + paras(between(text[BC], 279, "INSANITY")[:1])
    after = {"Tzeentch": None, "Nurgle": "Table 8–7", "Slaanesh": "Table 8–8", "Khorne": None}
    for g in GODS:
        page, number, names = DISORDERS[g]
        xs = on(BC, page)
        i = next(n for n, x in enumerate(xs) if re.match(rf"{names.split('|')[0]}:", x))
        j = next((n for n, x in enumerate(xs) if after[g] and x.startswith(after[g])), len(xs))
        rows = by_starts(" ".join(no_heads(xs[i:j])).replace("individauls", "individuals"), [x + ":" for x in names.split("|")], "00–20 21–40 41–60 61–80 81–100".split(), f"disorders of {g}")
        out += [f"### Disorders: Followers of {g}", "", f"_Printed as Table {number}._", ""] + [x.replace("| 00–20 |", "| 0–20 |") for x in rows]
    out += cite(BC, "279–280")
    ok = [(307, "Phobia", "Phobia", 0), (308, "Obsession/Compulsion", "Obsession/Compulsion", 0), (308, "Visions and Voices", "Visions and Voices", 0), (308, "Delusion", "Delusion", 0), (308, "Horrific Nightmares", "Horrific Nightmares", 0)]
    out += [f"## {SHORT['ow']}", ""] + paras(between(text[OW], 306, "INSANITY")) + secs(OW, 306, [("DEGREES OF MADNESS", "Degrees of Madness")]) + madness(OW, "9-7")
    out += secs(OW, 307, [("MENTAL TRAUMA", "Mental Trauma"), ("GAINING MENTAL DISORDERS", "Gaining Mental Disorders")])
    xs = upto(on(OW, 308), "The character becomes withdrawn", r"171\+")
    if any(re.match("The character reacts to", x) for x in xs):
        raise SystemExit("traumas, OW: the row 121–130 is there after all")
    body = by_starts(" ".join(xs), TRAUMA[:4] + TRAUMA[5:], TRAUMA_ROLLS[:4] + TRAUMA_ROLLS[5:], "traumas, OW")
    out += ["### Mental Traumas (OW)", "", f"_Printed as Table 9-8._ {add10}", ""] + body + ["The book has no row for 121–130.", ""]
    out += secs(OW, 307, [("Disorders and Their Severity", "The Severity of Disorders")]) + disorders(OW, (307, "Types of Mental Disorders"), ok)
    out += secs(OW, 307, [("ONLY THE INSANE SHALL PROSPER...", "Only the Insane Shall Prosper")]) + secs(OW, 308, [("REMOVING INSANITY POINTS FROM A CHARACTER", "Removing Insanity Points")]) + cite(OW, "306–308")
    dk = [(289, "Phobia", "Phobia", 0), (289, "obsession/ComPulsion", "Obsession/Compulsion", 0), (290, "visions and voiCes", "Visions and Voices", 0), (290, "delusion", "Delusion", 0), (290, "horrifiC nightmares", "Horrific Nightmares", 0)]
    out += [f"## {SHORT['dh2']}", ""] + paras([x.replace("horrors st of the 41 Millennium", "horrors of the 41st Millennium") for x in between(text[DH2], 287, "insanity")]) + secs(DH2, 288, [("degrees of madness", "Degrees of Madness")])
    out += madness(DH2, "8–12", "Terminally Insane—character retires from play. Your service will be remembered.")
    out += secs(DH2, 288, [("mental trauma", "Mental Trauma"), ("gaining mental disorders", "Gaining Mental Disorders")])
    out += trauma(DH2, "8–13", upto(on(DH2, 289), "The character becomes withdrawn", r"171\+"), "Roll 1d100 and add 10 for every degree of failure after the first.") + secs(DH2, 288, [("disorders and their severity", "The Severity of Disorders")])
    out += disorders(DH2, (289, "tyPes of mental disorders"), dk) + ["**The Flesh is Weak:** " + pick(DH2, 289, "The Flesh is Weak: ").split(": ", 1)[1], ""]
    out += secs(DH2, 290, [("only the insane shall ProsPer...", "Only the Insane Shall Prosper"), ("removing insanity", "Removing Insanity Points")]) + cite(DH2, "287–290")
    pages["insanity"] = ("Insanity", ["dh1", "rt", "dw", "bc", "ow", "dh2"], [(DH1, 235), (DH1, 236), (DH1, 238), (RT, 297), (RT, 298), (RT, 299), (DW, 279), (DW, 280), (DW, 281), (DW, 282), (DW, 283), (BC, 279), (BC, 280),
                         (OW, 306), (OW, 307), (OW, 308), (DH2, 287), (DH2, 288), (DH2, 289), (DH2, 290)], out)

    # ---------- the Path of Damnation
    rad = lambda p, s: pick(RADICAL, p, s)                                                                      # noqa: E731
    out = ["Optional rules that replace the mutations of the Corruption Track in Dark Heresy.", ""]
    out += [f"## {SHORT['dh1']}", ""] + paras([rad(74, "The rules for corruption in Dark Heresy")])
    out += ["### Alternative Corruption Track", "", "_Printed as Table 2–2._", "", "| Corruption Points | Malignancy Test | The Path of Damnation |", "|---|---|---|", "| 01–30 | +0 | Touched |", "| 31–60 | –10 | Imperiled |", "| 61–90 | –20 | Tainted |",
            "| 91–99 | –30 | Unhallowed |", "| 0 | — | Damned—Character removed from play |", ""]
    out += ["### Imperiled", ""] + paras([rad(74, "The weight of terrible knowledge")])
    out += ["| Roll | Result |", "|---|---|"] + [f"| {r} | {re.sub(r'^([^:]+):', r'**\1:**', rad(74, s))} |" for r, s in (("1–5", "Horror’s Companion"), ("6–9", "Forbidden Lore: "), ("10", "The Proposition"))] + [""]
    out += ["### Tainted", ""] + paras([rad(75, "The warp is in you now")]) + ["| Roll | Result |", "|---|---|"]
    for r, s in (("1–5", "Stigmata"), ("6–9", "Dark Channelling"), ("10", "Possession")):
        x = rad(75, s)
        if r != "10":
            x, n = re.subn(rf" {r}(?= )", "", x)
            if n != 1:
                raise SystemExit(f"Path of Damnation: {r} found {n} times")
        out.append(f"| {r} | {re.sub(r'^([^:]+):', r'**\1:**', x)} |")
    out += ["", "### Unhallowed", ""] + paras([rad(75, "The power of the warp suffuses")]) + cite(RADICAL, "74–75")
    pages["path-of-damnation"] = ("Path of Damnation", ["dh1"], [(RADICAL, 74), (RADICAL, 75)], out)

    # ---------- Gifts of the Gods
    bc = [(p, x) for p, x in text[BC] if 291 <= p <= 304]
    boxes = ("GM GUIDANCE: INVENTING MUTATIONS", "REVERSING GIFTS AND AFFLICTIONS", "MUTATIONS AND TIME", "CHAOS CAN BE PRETTY CHAOTIC SOMETIMES…")
    start = next(n for n, (p, x) in enumerate(bc) if x == "#### ADDICTION")
    entries, box, god, cur = {None: []}, {b: [] for b in boxes}, None, None
    single = {}                                              # tables of the chapter, by number
    pending = None
    for p, x in bc[start:]:
        h = x.lstrip("# ")
        if m := re.match(r"Table:? 9-(\d)", h):
            pending = int(m[1])
            continue
        if x.startswith("## "):
            god = next((g for g in GODS if h == f"REWARDS OF {g.upper()}"), "all" if h.startswith("Rewards") else god)
            entries[god], cur = [], entries.setdefault(god, [])
            cur = entries[god]
            cur.append(["", []])
            continue
        if x.startswith("#### "):
            if h in boxes:
                box[h].append(None)                          # its text follows, now or after the end of the entry it interrupts
                continue
            cur = entries[god]
            cur.append([h, []])
            continue
        if pending and re.match(r"D100 Roll|\d", x):
            single.setdefault(pending, []).append(x)
            continue
        if x.startswith("Use this table when"):
            single.setdefault(pending, []).append(x)
            continue
        hit = next((b for b, s in ((boxes[0], "The Gifts, Rewards, and Afflictions described"), (boxes[1], "It is possible, indeed quite likely"), (boxes[2], "It is assumed that any mutations"), (boxes[3], "Chaos is a gloriously anarchic")) if x.startswith(s)), None)
        if hit:
            box[hit] = [x]
            continue
        body = entries[god][-1][1]
        if body and re.match(r"[a-z]", x):
            opened = [q for q in reversed([q for q in entries[god]]) if q[1] and not re.search(r"[.!?)”:]$", q[1][-1])]
            (opened[0] if opened else entries[god][-1])[1][-1] += " " + x
        else:
            body.append(x)
    if any(b in (None, [None], []) or b[0] is None for b in box.values()):
        raise SystemExit(f"gifts: box without text: {[k for k, v in box.items() if not v or v[0] is None]}")

    def title(h):
        h = re.sub(r"(?<=’)S\b", "s", " ".join(w if w in ("OF",) else w[:1] + w[1:].lower() for w in h.split())).replace(" OF ", " of ")
        return re.sub(r"-([a-z])", lambda m: "-" + m[1].upper(), h).replace(" And ", " and ").replace(" The ", " the ")
    anchor = lambda h: re.sub(r"[^a-z0-9]+", "-", h.lower().replace("’", "")).strip("-")                       # noqa: E731

    def roll_table(n, head, link=None):
        xs = " ".join(x for x in single[n] if not x.startswith("Use this"))
        xs = re.sub(r"D100 Roll (?:Gift Received|Reward Received|Limb|Creature) ?", "", xs)
        found = re.findall(r"(?<!\S)(\d+(?:-\d+)?) (.*?)(?= \d+(?:-\d+)? [A-Z]|$)", xs)
        found = sorted(((int(r.split("-")[0]), r, v.strip()) for r, v in found))
        ends = [int(r.split("-")[-1]) for _, r, _ in found]
        if ends[-1] not in (100, 10) or any(a[0] != b + 1 and (n, a[0]) != (6, 56) for a, b in zip(found[1:], ends)):
            raise SystemExit(f"Table 9-{n}: ranges with a gap: {[r for _, r, _ in found]}")
        return [f"| {'1d10' if ends[-1] == 10 else '1d100'} | {head} |", "|---|---|"] + [f"| {r.replace('-', '–')} | {link(v) if link else v} |" for _, r, v in found] + [""]
    gifts = [q for q in entries[None] if q[0]]
    known = {rule_links.SQ.sub("", q[0].lower()): title(q[0]) for q in gifts}
    linked = []

    def to_gift(v):
        k = rule_links.SQ.sub("", v.lower())
        k = {"illusionofnormalcy": "illusionofnormality"}.get(k, k)
        if k not in known:
            raise SystemExit(f"Table 9-1: no text for {v!r}")
        linked.append(k)
        return f"[{v}](#{anchor(known[k])})"

    def entry(h, body, deep="####"):
        x = " ".join(body)
        parts = re.split(rf"(?<=[.!?)]) (?=(?:{'|'.join(GODS)}): )", x)
        return [f"{deep} {h}", ""] + paras(parts[:1]) + [re.sub(r"^(\w+):", r"- **\1:**", y) for y in parts[1:]] + ([""] if parts[1:] else [])
    intro = no_heads(upto([x for p, x in text[BC] if p == 291], "Eventually, a character will", "Eventually, a character will"))
    out = ["In Black Crusade a character who passes a point on the Corruption Track rolls for a Gift of the Gods, not for mutations or malignancies.", ""]
    out += [f"## {SHORT['bc']}", ""] + paras(intro) + ["### The Corruption Track", ""] + paras(between(text[BC], 290, "THE CORRUPTION TRACK"))
    out += ["### Gifts of the Gods Table", "", "_Printed as Table 9-1._", ""] + roll_table(1, "Gift received", to_gift)
    if set(known) != set(linked):
        raise SystemExit(f"gifts without a roll: {set(known) - set(linked)}")
    out += ["### The Gifts", ""]
    for h, body in sorted(gifts, key=lambda q: title(q[0])):
        out += entry(title(h), body)
    for n, t, head in ((2, "Limb Table", "Limb"), (3, "Bodily Location Table", "Location"), (4, "Random Creatures", "Creature")):
        out += [f"### {t}", "", f"_Printed as Table 9-{n}._", ""] + paras([x for x in single[n] if x.startswith("Use this")]) + roll_table(n, head)
    out += ["### Rewards of the Dark Gods", ""] + paras(entries["all"][0][1])
    for g, n in (("Khorne", 7), ("Slaanesh", 5), ("Nurgle", 6), ("Tzeentch", 8)):
        mine = {rule_links.SQ.sub("", q[0].lower()): q for q in entries[g] if q[0]}
        name_of = {k: title(q[0]) + (f" ({g})" if title(q[0]) in ("Daemonic Name", "Daemon Weapon") else "") for k, q in mine.items()}
        out += [f"### Rewards of {g}", ""] + paras(entries[g][0][1]) + [f"_Printed as Table 9-{n}._", ""] + roll_table(n, "Reward received", lambda v: f"[{v}](#{anchor(name_of[rule_links.SQ.sub('', v.lower())])})")
        out += ["The book prints 56 in two rows.", ""] if n == 6 else []
        for k, (h, body) in mine.items():
            out += entry(name_of[k], body)
    out += ["### Services to Chaos and Failings", "", "How the points are gained: [Corruption Points](corruption-points.md#bc).", ""]
    for b in boxes:
        out += [f"### {title(b.replace('GM GUIDANCE: ', '')).rstrip('…')}", ""] + paras(box[b])
    out += cite(BC, "290–304")
    pages["gifts-of-the-gods"] = ("Gifts of the Gods", ["bc"], [(BC, p) for p in range(290, 305)], out)
    # ---------- Corruption Points of Black Crusade, in front of Only War
    b_ = paras([" ".join([x for x in between(text[BC], 289, "Corruption") if not x.startswith(("“", "–"))])]) + ["### Corruption Points", ""] + paras([" ".join(between(text[BC], 289, "CORRUPTION POINTS") + [pick(BC, 290, "has performed in the name")])])
    b_ += secs(BC, 290, [("THE CORRUPTION TRACK", "The Corruption Track"), ("SERVICES TO CHAOS", "Services to Chaos"), ("SERVICES TO THE CHAOS POWERS", "Services to the Chaos Powers")])
    for g in GODS:
        b_ += [f"**{g}:** " + " ".join(between(text[BC], 290, f"Characters Embracing {g}")), ""]
    b_ += secs(BC, 291, [("THE PRICE OF FAILURE", "The Price of Failure"), ("FAILING THE CHAOS POWERS", "Failing the Chaos Powers"), ("EXCESSIVE INFAMY", "Excessive Infamy")]) + secs(BC, 290, [("CORRUPTION AND THE COMMON CITIZEN", "Corruption and the Common Citizen")])
    b_ += ["What follows: [Gifts of the Gods](gifts-of-the-gods.md).", ""] + cite(BC, "289–291")
    t_, l_, s_, o_ = pages["corruption-points"]
    i = o_.index(f"## {SHORT['ow']}")
    pages["corruption-points"] = (t_, ["dh1", "rt", "dw", "bc", "ow", "dh2"], s_[:4] + [(BC, 289), (BC, 290), (BC, 291)] + s_[4:], o_[:i] + [f"## {SHORT['bc']}", ""] + b_ + o_[i:])

    # ---------- Daemon Princes and their gifts
    TOD, EB = "bc-tome-of-decay", "dh2-enemies-beyond"
    for b in (TOD, EB):
        text[b] = paragraphs(args.raw_dir, meta[b])

    def lists(xs):
        """"... abilities: • Aura of Pestilence: All mortals ..." -> a list"""
        return paras([re.sub(r"\n- (?!He )([A-Z][^:\n]{3,40}): ", r"\n- **\1:** ", re.sub(r" ?• ", "\n- ", x)).replace("\n- ", "\n\n- ", 1) for x in xs])

    def tod(page, head, title=None, deep="###", last=None):
        return [f"{deep} {title or head}", ""] + lists(between(text[TOD], page, head, last))
    # sentences the page layout tore apart
    T = text[TOD]
    i = next(n for n, (p, x) in enumerate(T) if p == 66 and x.startswith("Upon his ascension"))
    j = next(n for n, (p, x) in enumerate(T) if p == 66 and x == "page 70).")
    T[i:j + 1] = [(66, " ".join(x for _, x in T[i:j + 1]).replace("(see Dark Endowment page 70)", "(see [Daemonic Gifts](daemonic-gifts.md#bc))"))]
    i = next(n for n, (p, x) in enumerate(T) if p == 66 and x.startswith("retain any benefits of bionic"))
    tail = T.pop(i)[1]
    i = next(n for n, (p, x) in enumerate(T) if p == 66 and x.endswith("a Daemon Prince does not"))
    T[i] = (66, T[i][1] + " " + tail)
    i = next(n for n, (p, x) in enumerate(T) if p == 67 and x.startswith("The following is a list of appropriate Daemons"))
    minions = T.pop(i)[1]
    out = ["Mortals raised to daemonhood by a Chaos God. Profiles: [Daemon Prince](../creatures/daemon-prince.md). Their powers: [Daemonic Gifts](daemonic-gifts.md).", ""]
    out += [f"## {SHORT['bc']}", ""] + paras([x for x in between(T, 64, "Apotheosis") if not x.startswith(("“", "–", "Lord of the"))])
    out += tod(64, "BECOMING A DAEMON PRINCE", "Becoming a Daemon Prince") + tod(65, "DAEMON PRINCE CHARACTERS", "Daemon Prince Characters")
    for h in ("Daemonic Stature", "Daemon Prince Special Rules", "Daemonic Presence", "Daemon Prince of Khorne", "Daemon Prince of Nurgle", "Daemon Prince of Slaanesh"):
        out += tod(65, h, deep="####")
    for h in ("Daemon Prince of Tzeentch", "Daemon Princes and Gear", "Psychic Daemon Princes", "Apotheosis and Gifts of the Gods"):
        out += tod(66, h, deep="####")
    out += tod(67, "Daemonic Minions", deep="####") + tod(67, "Acquiring Daemonic Minions", deep="####") + lists([minions])
    out += tod(67, "ADVANCING AS A DAEMON PRINCE", "Advancing as a Daemon Prince") + tod(67, "Favour", deep="####")

    def favour(page, first_, number, title, head, amounts):
        xs = [x for p, x in T if p == page]
        k = next(n for n, x in enumerate(xs) if x.startswith(first_))
        o, act = [f"##### {title}", "", f"_Printed as Table {number}._", "", f"| {head} | Favour |", "|---|---|"], None
        for x in xs[k:]:
            if re.fullmatch(r"[\d–+]+ Favour", x):
                o.append(f"| {act} | {x.removesuffix(' Favour')} |")
            elif x.startswith("#"):
                break
            else:
                act = x.removeprefix(first_).strip()
        if len(o) - 6 != amounts:
            raise SystemExit(f"Table {number}: {len(o) - 6} rows")
        return o + [""]
    out += tod(68, "Gaining Favour", deep="####") + favour(68, "Act Glorifying Chaos Gain", "3–1", "Favour Rewards", "Act glorifying Chaos", 5)
    for g in GODS:
        out += [f"**{g}:** " + " ".join(between(T, 68, f"Daemon Prince of {g}")), ""]
    out += tod(69, "Favour From Compacts", deep="####") + tod(69, "Losing Favour", deep="####") + favour(69, "Failure in the Eyes of One’s Patron Loss", "3–2", "Loss of Favour", "Failure in the eyes of one’s patron", 3)
    out += tod(69, "Using Favour", deep="####") + tod(69, "Dismissing Gifts", deep="####") + tod(69, "DAEMON PRINCES IN BLACK CRUSADE", "Daemon Princes in Black Crusade")
    for h in ("Playing a Daemon Prince", "Daemon Princes and Other Heretics", "The Great Game", "Banishment"):
        out += tod(70, h, deep="####")
    out += cite(TOD, "64–70")
    E_ = text[EB]
    k = next(n for n, (p, x) in enumerate(E_) if p == 129 and "Marks of Chaos Each Daemon Prince" in x)
    marks = E_[k][1].split("Marks of Chaos ", 1)[1]
    for a, z in (("Daemon Princes of Slaanesh gain a sinuous grace", "serving the Dark Prince gain"), ("In addition, Daemon Princes of Nurgle may either", "psychic powers selected from the Biomancy")):
        i = next(n for n, (p, x) in enumerate(E_) if p == 130 and x.startswith(a))
        j = next(n for n, (p, x) in enumerate(E_) if p == 130 and x.startswith(z))
        E_[i:j + 1] = [(130, " ".join(x for _, x in E_[i:j + 1]))]
    i = next(n for n, (p, x) in enumerate(E_) if p == 129 and x.lstrip("# ") == "Creating a Daemon Prince")
    out += [f"## {SHORT['dh2']}", "", "### Creating a Daemon Prince", ""] + paras([E_[i + 1][1]]) + ["### Marks of Chaos", ""] + paras([marks])
    for g in ("Khorne", "Tzeentch", "Nurgle", "Slaanesh"):
        out += [f"#### {g} (DH2)", ""] + paras(between(E_, 130, g))
    out += ["### Archetypes of Power", ""] + paras(between(E_, 130, "Archetypes of Power"))
    for h in ("Corruptor", "Master of Prophecy", "Warbringer", "Vainglorious"):
        out += [f"#### {h}", ""] + paras(between(E_, 131, h))
    out += cite(EB, "129–131")
    pages["daemon-princes"] = ("Daemon Princes", ["bc", "dh2"], [(TOD, p) for p in range(64, 71)] + [(EB, p) for p in (129, 130, 131)], out)

    out = ["Powers that only a Daemon Prince can have. How to become one, and how Favour is earned: [Daemon Princes](daemon-princes.md).", ""]
    out += [f"## {SHORT['bc']}", ""] + paras([x for x in between(T, 71, "Dark Endowment") if not x.startswith(("“", "–"))]) + ["### Costs", "", "_Printed as Tables 3–3 and 3–4._", "", "| Gift | God | Favour |", "|---|---|---|"]
    kinds_ = {"Unaligned": "Unaligned", "Khornate": "Khorne", "Slaaneshi": "Slaanesh", "Nurglesque": "Nurgle", "Tzeentchian": "Tzeentch"}
    costs = {}
    for p in (71, 73):
        x = next(x for q, x in T if q == p and re.match(r"(?:Unaligned|Nurglesque) Daemonic Gifts Gift Cost", x))
        for kind, body in re.findall(r"(\w+) Daemonic Gifts Gift Cost (.*?)(?= \w+ Daemonic Gifts Gift Cost|$)", x):
            for n, v in re.findall(r"([A-Z][^\d]*?) (\d+)", body):
                costs[n] = (kinds_[kind], v)
                out.append(f"| [{n}](#{anchor(n)}) | {kinds_[kind]} | {v}{'†' if n == 'Immortal Power' else ''} |")
    if len(costs) != 26:
        raise SystemExit(f"Daemonic Gifts: {len(costs)} costs")
    out += ["", "† Per Trait, or times the value of X: see the text.", ""]
    i = next(n for n, (p, x) in enumerate(T) if p == 71 and x.startswith("Daemonic Flight Two massive"))
    T[i:i + 1] = [(71, "#### Daemonic Flight"), (71, T[i][1].removeprefix("Daemonic Flight "))]
    table_ = next(x for p, x in T if p == 74 and x.startswith("| Name | Class"))
    note_ = next(x for p, x in T if p == 74 and x.startswith("†These weapons never"))
    current = None
    for n, (g, v) in costs.items():
        if g != current:
            head = {"Unaligned": "UNALIGNED GIFTS", "Khorne": "KHORNATE GIFTS", "Slaanesh": "SLAANESHI GIFTS", "Nurgle": "NURGLESQUE GIFTS", "Tzeentch": "TZEENTCHIAN GIFTS"}[g]
            page = next(p for p, x in T if x == f"## {head}")
            out += [f"### {head.capitalize()}", ""] + paras(between(T, page, head))
            current = g
        page = next(p for p, x in T if p in (71, 72, 73, 74) and x.lower() == f"#### {n}".lower())
        body = [x for x in between(T, page, n) if not x.startswith(("†These weapons", "|"))]
        body = [re.sub(r" (Khorne|Slaanesh|Nurgle|Tzeentch): (?=[A-Z])", r"\n- **\1:** ", x).replace("\n- ", "\n\n- ", 1) if n == "Armour of Chaos" else re.sub(r" (?=†+[A-Z])", "\n\n", x) for x in body]
        out += [f"#### {n}", "", f"**Cost:** {v} Favour", ""] + paras(body)
        if n in ("Hellfire Gaze", "Soul Shrive", "Death’s Hand", "Spectral Blade"):
            out += [f"Profile: [{n}](../weapons/{ {'Hellfire Gaze': 'hellfire-gaze', 'Soul Shrive': 'soul-shrive', 'Death’s Hand': 'deaths-hand', 'Spectral Blade': 'spectral-blade'}[n]}.md)", ""]
    for n, x in enumerate(out):                              # "select a single Reward of Khorne ... from the following list: ..."
        if m := re.search(r"single Reward of (\w+) .*?from the following list: ([^.]*)\.", x):
            names_ = []
            for y in m[2].split(", "):
                full = f"{y} ({m[1]})" if y in ("Daemonic Name", "Daemon Weapon") else y
                if not any(z == f"#### {full}" for z in pages["gifts-of-the-gods"][3]):
                    raise SystemExit(f"Daemonic Gifts: no reward {full!r}")
                names_.append(f"[{y}](gifts-of-the-gods.md#{anchor(full)})")
            out[n] = x.replace(m[2], ", ".join(names_))
    out += ["### Daemonic Gift Weapon Profiles", "", "_Printed as Table 3–5._", ""] + pipes(table_) + paras([note_]) + cite(TOD, "71–74")
    out += [f"## {SHORT['dh2']}", ""] + paras(between(E_, 131, "Daemonic Gifts")) + ["### Gifts", "", "| Gift | Only for |", "|---|---|"]
    mine = [(m[1], m[2]) for p, x in E_ if p == 132 and (m := re.fullmatch(r"#### (.+?)(?: \((\w+)-only\))?", x))]
    ids = {n: f"{n} (DH2)" if n in costs else n for n, _ in mine}
    out += [f"| [{n}](#{anchor(ids[n])}) | {g or 'any god'} |" for n, g in mine] + [""]
    for n, g in mine:
        out += [f"#### {ids[n]}", ""] + ([f"**Only for:** {g}", ""] if g else []) + paras(between(E_, 132, n + (f" ({g}-only)" if g else "")))
    out += cite(EB, "131–132")
    pages["daemonic-gifts"] = ("Daemonic Gifts", ["bc", "dh2"], [(TOD, p) for p in range(71, 75)] + [(EB, 131), (EB, 132)], out)

    # ---------- links: talents and traits everywhere, the other pages of this folder where a table is named
    unlinked = []
    for slug, (t_, l_, s_, o_) in pages.items():
        new, now = [], ""
        for x in "\n".join(o_).split("\n"):
            now = x[3:].lower() if x.startswith("## ") else now
            if not x.startswith(("#", "_Source")):
                x = re.sub(r"Table \d+[–-]\d+: Fear Test Difficulties", lambda m: f"[{m[0]}](#fear-test-difficulties-{now})", x)
                x = rule_links.talents_and_traits(x, unlinked)
                for rx, to in rule_links.TABLES:
                    f, _, a = to.partition("#")
                    if f == f"{slug}.md" and (not a or "Archetype" in rx):
                        continue
                    x = rule_links.once(x, rx, f"#{a}" if f == f"{slug}.md" else to) if not x.startswith("_Printed as") else x
            new.append(x)
        pages[slug] = (t_, l_, s_, new)
    if unlinked:
        print("no page for:", ", ".join(sorted(set(unlinked))))

    folder = args.out / FOLDER
    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)
    for slug, (title, lines, sources, out) in pages.items():
        head = ["---", f"title: {json.dumps(title)}", f"slug: {slug}", "type: rules", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]",
                f"tags: [rules, corruption, {', '.join('line-' + x for x in lines)}]", "sources:"] + [f'  - "{meta[b]["line"]}/{b} p{p}"' for b, p in sources] + ["---", "", f"# {title}", ""]
        f = folder / f"{slug}.md"
        write_page(f, "\n".join(head + out).rstrip() + "\n", previous.get(f))
    print(f"{len(pages)} pages of rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
