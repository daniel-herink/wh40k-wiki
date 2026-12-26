"""build_corruption_pages.py -- entities/corruption-and-mutation/: mutations, malignancies and Corruption Points, one page each,
one section per game line. Other pages link here through rule_links.py.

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
        if p > (last or page) or re.match(r"Table \d", x):
            break
        if drop and re.match(drop, x):
            continue
        if out and re.match(r"[a-z]", x):
            out[-1] += " " + x
        else:
            out.append(x)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    today = datetime.date.today().isoformat()
    text = {b: paragraphs(args.raw_dir, meta[b]) for b in (DH1, RT, DW, BC, OW, DH2)}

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

    folder = args.out / FOLDER
    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)
    for slug, (title, lines, sources, out) in pages.items():
        head = ["---", f"title: {json.dumps(title)}", f"slug: {slug}", "type: rules", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]",
                f"tags: [rules, corruption, {', '.join('line-' + x for x in lines)}]", "sources:"] + [f'  - "{meta[b]["line"]}/{b} p{p}"' for b, p in sources] + ["---", "", f"# {title}", ""]
        f = folder / f"{slug}.md"
        write_page(f, "\n".join(head + out).rstrip() + "\n", previous.get(f))
    print(f"{len(pages)} pages of rules, {len(TABLES)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
