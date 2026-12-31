#!/usr/bin/env python3
"""extract_advances.py -- career advance tables (Advance | Cost | Type | Prerequisites) and characteristic advance
tables (Characteristic | Simple | Intermediate | Trained | Expert) of every included book, read by position.

The prose extractor flattens these tables into one run of text. Here the header words give the column edges (as in
extract_tables.py, whose glyph_rows() also removes ghost copies), and each cell goes to the column it starts in.
Tables that are images in the PDF come from data/ocr_tables/SLUG.md and SLUG-extra.md.

Output: raw/LINE/BOOK/tables/BOOK-advances.json: {"tables": [{page, kind: advances|characteristics, title, rows}]}.
A row that looks wrong (no cost, unknown type, empty name) is kept, marked "check", and printed with -v.

Usage: extract_advances.py --manifest data/extraction_manifest.json --collection-dir ../Warhammer_40k --raw-dir raw
                           [--only SLUG ...] [-v]
"""
import argparse
import json
import re
from pathlib import Path

import fitz

from extract_tables import cells_of, glyph_rows, words_of

ROOT = Path(__file__).resolve().parent.parent
ADV = ["Advance", "Cost", "Type", "Prerequisites"]
CHAR = ["Characteristic", "Simple", "Intermediate", "Trained", "Expert"]
ASCENDED = ["Characteristic", "Heroic", "Master"]          # DH1 Ascension, ranks 9-16
WORDS = {"advance": "Advance", "name": "Advance", "heroic": "Heroic", "master": "Master", "advances": "Advance", "cost": "Cost", "type": "Type", "prerequisite": "Prerequisites",
         "prerequisites": "Prerequisites", "characteristic": "Characteristic", "simple": "Simple",
         "intermediate": "Intermediate", "trained": "Trained", "expert": "Expert"}
# titles that are not above their table (margin, page before, or a damaged text layer): book -> page -> titles in order
TITLES = {
    "dh1-core-rulebook": {
        46: ["Archivist Advances", "Scrivener Advances"],
        47: ["Scribe Advances", "Inditor Advances"],
        48: ["Chirurgeon Advances", "Scholar Advances"],
        49: ["Lexographer Advances", "Loremaster Advances", "Comptroller Advances"],
        50: ["Logister Advances", "Magister Advances", "Sage Advances"],
        52: ["Trooper Advances", "Enforcer Advances"],
        53: ["Regulator Advances", "Investigator Advances"],
        54: ["Arbitrator Advances", "Intelligencer Advances"],
        55: ["Magistrate Advances", "Justicar Advances"],
        56: ["Proctor Advances", "Marshal Advances", "Lord Marshal Advances"],
        58: ["Sell-Steel Advances", "Shadesman Advances"],
        59: ["Nighthawk Advances", "Secluse Advances"],
        60: ["Assassin Advances", "Death Adept Advances"],
        61: ["Freeblade Advances", "Nihilator Advances", "Imperator-Mortis Advances"],
        62: ["Assassin at Marque Advances", "Assassin Palatine Advances"],
        64: ["Novice Advances", "Initiate Advances"],
        65: ["Priest Advances", "Preacher Advances"],
        66: ["Cleric Advances", "Confessor Advances"],
        67: ["Exorcist Advances", "Bishop Advances", "Zealot Advances"],
        68: ["Hierophant Advances", "Redemptionist Advances"],
        70: ["Conscript Advances", "Guard Advances"],
        71: ["Armsman Advances", "Sergeant Advances"],
        72: ["Veteran Advances", "Assault Veteran Advances", "Lieutenant Advances"],
        73: ["Scout Advances", "Shock Trooper Advances", "Captain Advances", "Marksman Advances"],
        74: ["Storm Trooper Advances", "Commander Advances", "Sniper Advances"],
        76: ["Sanctionite Advances", "Neonate Advances"],
        77: ["Aspirant Advances", "Savant-Warrant Advances"],
        78: ["Savant Militant Advances", "Scholar Medicae Advances"],
        79: ["Scholar Materium Advances", "Lieutenant-Savant Advances"],
        80: ["Scholar Arcanum Advances", "Savant Adjunct Advances"],
        81: ["Scholar Obscurus Advances", "Scholar Empyrean Advances"],
        82: ["Preceptor-Savant Advances"],
        84: ["Dreg Advances", "Outcast Advances"],
        85: ["Outlaw Advances", "Renegade Advances", "Rogue Advances"],
        86: ["Cutter Advances", "Stubjack Advances"],
        87: ["Gang Lord Advances", "Fixer Advances"],
        88: ["Shark Advances", "Charlatan Advances"],
        90: ["Technographer Advances"],
        91: ["Mech-Wright Advances", "Electro-Priest Advances"],
        92: ["Enginseer Advances", "Tech-Priest Advances"],
        93: ["Technomancer Advances", "Cyber Seer Advances"],
        94: ["Magos Advances", "Mech-Deacon Advances"],
        95: ["Omniprophet Advances", "Magos Errant Advances"],
    },
    "rt-the-fringe-is-yours": {46: ["Rank 7 Air Caste Sky Captain Advances", "Rank 8 Air Caste Sky Captain Advances"],
                               49: ["Rank 3 Water Caste Ambassador Advances", "Rank 4 Water Caste Ambassador Advances"]},
    "dh1-the-inquisitor-s-handbook": {
        47: ["Nunciate Advances", "Hospitaller Advances"], 48: ["Curia Advances", "Almoness Advances"],
        84: ["Tyrantine Shadow Agent"], 89: ["Red Redemptionist"], 91: ["Nascent Psyker"],
        56: ["Black Priest of Maccabeus"], 57: ["Bonded Emissary"], 59: ["Calixian Xeno-Arcanist"],
        62: ["Chaliced Commissariat Operative"], 64: ["Feral Warrior"], 65: ["Legate Investigator"],
        68: ["Malfian Bloodsworn"], 70: ["Mechanicus Secutor"], 74: ["Metallican Gunslinger"], 76: ["Moritat Reaper"],
        78: ["Reclaimator"], 80: ["Sister Oblatia"], 82: ["Templar Calix of the Scholastia Psykana"],
        86: ["Warden of the Divisio Immoralis"]},
    "dh1-the-radical-s-handbook": {
        44: ["Forsaken Priest"], 46: ["Heretek Savant"], 50: ["Imperial Diviner"], 52: ["Malefic Scholar"],
        54: ["Maletek Stalker"], 56: ["Mortiurge"], 58: ["Penal Legionnaire"], 60: ["Sin Eater"],
        62: ["Tainted Psyker"], 64: ["Warp Dabbler"], 66: ["Sworn Radical"], 73: ["Mark of the Phaenonite"]},
    "dh1-blood-of-martyrs": {q: [f"Rank {n} Battle Sister Advances" for n in ns]
                             for q, ns in ((82, (1, 2)), (83, (3, 4)), (84, (5, 6)), (85, (7, 8)))},
    "dw-ritesofbattle": {108: ["Deathwatch Chaplain Advances"], 112: ["Deathwatch Dreadnought Advances"],
                         120: ["Deathwatch Forge Master Advances"]},
    "dh1-creatures-anathema": {71: ["Verminspeaker"]},
    "dh1-haarlock-s-legacy-01-tattered-fates": {68: ["Haarlock Legacy Survivor"]},
}
# rows the page prints without a cost (joined to a neighbour by the wrapped-line rule), or with cells astray:
# (book, page) -> {name as read: rows [advance, cost, type, prerequisites]}. "—" as cost: none printed.
FIXES = {
    ("dh1-daemon-hunter", 120): {"Power Well Warp Bane": [["Power Well", "250", "Talent", "Psy Rating 2"],
                                                          ["Warp Bane", "—", "—", "—"]]},
    ("dw-ritesofbattle", 112): {"Cleanse and Purify Crushing Blow": [["Cleanse and Purify", "1000", "Talent", "—"],
                                                                     ["Crushing Blow", "1000", "Talent", "—"]]},
    ("rt-fear-and-loathing-1-5-2", 16): {
        "Dodge +20 Drive (Skimmer)": [["Dodge +20", "200", "Skill", "Dodge +10"], ["Drive (Skimmer)", "—", "—", "—"]],
        "Gamble Scrutiny +20": [["Gamble", "—", "—", "—"], ["Scrutiny +20", "200", "Skill", "Scrutiny +10"]]},
    ("rt-fear-and-loathing-1-5-2", 20): {
        "Dodge Logic +10": [["Dodge", "—", "—", "—"], ["Logic +10", "200", "Skill", "Logic"]]},
    ("rt-fear-and-loathing-1-5-2", 21): {
        "Dodge +10 Forbidden Lore (Archeotech) +20": [
            ["Dodge +10", "—", "—", "Dodge"],
            ["Forbidden Lore (Archeotech) +20", "200", "Skill", "Forbidden Lore (Archeotech) +10"]]},
    ("rt-fear-and-loathing-1-5-2", 22): {
        "Navigate (Surface) +10 Pilot (Flyer)": [["Navigate (Surface) +10", "200", "Skill", "Navigate (Surface)"],
                                                 ["Pilot (Flyer)", "—", "—", "—"]],
        "Heavy Weapons Training (Choose One) Infused Knowledge": [
            ["Heavy Weapons Training (Choose One)", "500", "Talent", "—"], ["Infused Knowledge", "—", "—", "Int 40"]],
        "Pilot (Flyer) +10 Pilot (Spacecraft)": [["Pilot (Flyer) +10", "200", "Skill", "Pilot (Flyer)"],
                                                 ["Pilot (Spacecraft)", "—", "—", "—"]]},
    ("dh1-core-rulebook", 54): {"Secret Tongue (Administratum)": [
        ["Secret Tongue (Administratum)", "300", "S", "Common Lore (Administratum), Peer (Government)"]]},
    ("dh1-the-radical-s-handbook", 64): {"See page": []},          # a footnote
    ("dh1-the-radical-s-handbook", 54): {
        "Implantation* (The Inquisitor’s Handbook": [
            ["Chain Knives Implantation* (The Inquisitor’s Handbook page 124)", "200", "—", "Special"]],
        "Implantation* (Dark Heresy Rulebook page": [
            ["Power Blades Implantation* (Dark Heresy Rulebook page 139)", "400", "—", "Special"]]},
}
RIGHT = {("dh1-the-lathe-worlds", 54): 290}      # body text stands right beside the table
STATS = {"weapon skill", "ballistic skill", "strength", "toughness", "agility", "intelligence", "perception",
         "willpower", "fellowship"}
COST = re.compile(r"[-–]?\d{1,2},?\d{3}|[-–]?\d{2,3}|Varies\*?|[-–—]")
TYPE = re.compile(r"(?i)(S|T|Tr|(\w+ )?(Skill|Talent|Trait|Special|Order|Power|Psychic Power|Characteristic)s?( Group)?)\W*")


def squash(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower())


def headers(row):
    """[(kind, [(x, column)])] for every table header in a row; two tables can stand side by side."""
    hits = [(x0, WORDS[squash(w)]) for x0, _, w in words_of(row) if squash(w) in WORDS]
    out = []
    for names, kind, least in ((ADV, "advances", 3), (CHAR, "characteristics", 5),
                               (ASCENDED, "characteristics", 3)):
        starts = [i for i, h in enumerate(hits) if h[1] == names[0]]
        for a, b in zip(starts, starts[1:] + [len(hits)]):
            cols = [h for h in hits[a:b] if h[1] in names]
            got = [c for _, c in cols]
            # Tau Character Guide p13 prints "Simple Trained Intermediate Expert" over costs that rise left to right
            if kind == "characteristics" and got == ["Characteristic", "Simple", "Trained", "Intermediate", "Expert"]:
                cols = [(x, n) for (x, _), n in zip(cols, names)]
                got = names
            if got == [n for n in names if n in got] and len(cols) >= least:
                out.append((kind, cols))
    return out


def unshift(s: str) -> str:
    """Titles in a font whose letters are stored 15 codes low ("2UgR_TVd" is "Advances")."""
    if "\x11" not in s and "UgR_TV" not in s:
        return s
    return " ".join("".join("–" if c == "¶" else chr(ord(c) + 15) if 0x11 <= ord(c) < 0x70 else c
                            for c in s.replace(" ", "")).split())


def in_columns(row, cols, right):
    cells = {c: "" for _, c in cols}
    parts = [list(c[:3]) for c in cells_of(row)]
    # brackets drawn as pieces of their own over the gap left for them ("Common Lore Administratum +20", "(", ")")
    for q in [q for q in parts if q[2] in "()"]:
        host = next((h for h in parts if h is not q and h[0] < q[0] <= h[1] + 1 and len(h[2]) > 3), None)
        if host:
            parts.remove(q)
            host.append(q)
    for h in parts:
        if len(h) > 3:
            inside = [g for g in row if h[0] - .1 <= g["x0"] <= h[1] + 1]
            h[2] = re.sub(r"\( | \)", lambda m: m[0].strip(), " ".join(w for _, _, w in words_of(inside)))
    for x0, x1, text, *_ in parts:
        if x0 < cols[0][0] - 8 or x0 > right:
            continue
        i = 0
        for k, (x, _) in enumerate(cols):
            if x0 >= x - 6 or (k and x1 - x0 < 34 and (x0 + x1) / 2 >= x - 4):
                i = k
        cells[cols[i][1]] = f"{cells[cols[i][1]]} {text}".strip()
    return cells


def split_values(c):
    """Name, cost and type printed in one PDF cell ("Awareness 100 Skill")."""
    if not c.get("Cost"):
        m = re.fullmatch(r"(.+?) (\d{1,2},?\d{3}|\d{3})(?: (S|T|Skill|Talent|Trait))?", c["Advance"])
        if m:
            c["Advance"], c["Cost"] = m[1], m[2]
            c["Type"] = c.get("Type") or m[3] or ""
    m = re.fullmatch(r"(\d[\d,]*) (\S.*)", c.get("Cost", ""))
    if m and TYPE.fullmatch(m[2]):
        c["Cost"], c["Type"] = m[1], m[2]
    m = re.fullmatch(r"(S|T|Skill|Talent|Trait) (.+)", c.get("Type", ""))
    if m and not c.get("Prerequisites") and not TYPE.fullmatch(c["Type"]):
        c["Type"], c["Prerequisites"] = m[1], m[2]
    return c


def title_above(rows, i, x0, right, slug=""):
    """The nearest line of text above the header, inside the table's width."""
    y = rows[i][0]
    # DH1 core: the rank's name stands in the margin, level with the header ("Archivist" / "Advances")
    side = [(yy, " ".join(c[2] for c in cells_of(r) if x0 - 145 <= c[0] and c[1] < x0)) for yy, r in rows if -8 <= yy - y <= 34]
    side = [s for _, s in side if s]
    if side and len(side[0]) < 24 and re.fullmatch(r"[A-Z][\w-]+( [A-Z][\w-]+)?", side[0]) and slug == "dh1-core-rulebook":
        side[0:] = [side[0] + ("" if "Advances" in " ".join(side[:2]) else " Advances")] + side[1:]
    for n in range(1, len(side) + 1):
        if re.search(r"Advances$", " ".join(side[:n])) and len(" ".join(side[:n])) < 50:
            return " ".join(side[:n])
    for yy, row in reversed(rows[:i]):
        if y - yy > 48:
            break
        t = " ".join(c[2] for c in cells_of(row) if x0 - 45 <= c[0] <= right)
        if len(squash(t)) > 5 and not re.match(r"Advance Cost|N/A", t):
            return unshift(t)
    return ""


def page_tables(page, pno, slug=""):
    rows, out = glyph_rows(page), []
    heads = [(i, k, cols) for i, (_, r) in enumerate(rows) for k, cols in headers(r)]
    # a header printed twice in a row (Ascension p94) counts once
    heads = [h for h in heads if not any(g[1] == h[1] and 0 < rows[g[0]][0] - rows[h[0]][0] < 16
                                         and abs(g[2][0][0] - h[2][0][0]) < 5 for g in heads)]
    for i, kind, cols in heads:
        beside = [c[0][0] for j, _, c in heads if abs(rows[j][0] - rows[i][0]) < 60 and c[0][0] > cols[-1][0]]
        right = min(beside) - 9 if beside else page.rect.width - 28
        right = RIGHT.get((slug, pno), right)
        stop = min([rows[j][0] for j, _, c in heads if j > i and abs(c[0][0] - cols[0][0]) < 60], default=1e9)
        t = {"page": pno, "kind": kind, "title": title_above(rows, i, cols[0][0], right, slug), "rows": []}
        last, loose = rows[i][0], []
        for y, r in rows[i + 1:]:
            if y >= stop - 1 or y - last > 34:
                break
            c = in_columns(r, cols, right)
            if not any(c.values()):
                continue
            if kind == "characteristics":
                if c["Characteristic"].lower() in STATS:
                    t["rows"].append(c)
                    last = y
                elif t["rows"]:
                    break
                continue
            if set("".join(c.values())) <= set("†‡* "):          # a raised footnote mark on a line of its own
                continue
            c = split_values(c)
            if COST.fullmatch(c.get("Type", "")) and TYPE.fullmatch(c.get("Cost", "")):
                c["Cost"], c["Type"] = c["Type"], c["Cost"]       # printed under the wrong heads (Lathe Worlds p51)
            if COST.fullmatch(c.get("Cost", "")) and (c["Advance"] or c.get("Type") or loose):
                t["rows"].append({**c, "_y": y})
            elif c["Advance"][:1] in ("*", "†"):
                t["note"] = " ".join(v for v in c.values() if v)
                break
            elif c.get("Cost") or len(c["Advance"]) > 48 or re.match(r"Rank \d|Table \d", c["Advance"]):
                break
            else:
                loose.append((y, c))
            last = y
        # the lines of a wrapped cell are centred on the row's cost line: each goes to the nearest cost line
        for r in t["rows"]:
            if kind == "characteristics":
                break
            mine = [(y, c) for y, c in loose if abs(y - r["_y"]) < 15
                    and min(t["rows"], key=lambda q: abs(q["_y"] - y)) is r]
            for k in cols and [n for _, n in cols]:
                bits = sorted([(y, c[k]) for y, c in mine if c.get(k)] + ([(r["_y"], r[k])] if r.get(k) else []))
                r[k] = " ".join(v for _, v in bits)
        for r in t["rows"]:
            r.pop("_y", None)
            if kind == "advances" and (not r["Advance"] or ("Type" in r and not TYPE.fullmatch(r["Type"]))
                                       or r["Advance"].count("(") != r["Advance"].count(")")):
                r["check"] = True
        fix = FIXES.get((slug, pno), {})
        t["rows"] = [q for r in t["rows"] for q in ([dict(zip(ADV, x)) for x in fix[r["Advance"]]]
                                                    if r.get("Advance") in fix else [r])]
        if t["rows"] and (kind == "advances" or len(t["rows"]) > 1):      # one: the words stood in running text
            out.append(t)
    return out


def image_tables(slug):
    out = []
    for f in (ROOT / "data/ocr_tables" / f"{slug}{s}.md" for s in ("", "-extra")):
        for m in re.finditer(r"(?ms)^## p(\d+) \| ([^\n]+)\n(.*?)(?=^## p|\Z)", f.read_text() if f.exists() else ""):
            g = [[c.strip() for c in l.strip().strip("|").split("|")] for l in m[3].split("\n")
                 if l.startswith("|") and not l.startswith("|---")]
            head = [WORDS.get(squash(h), h) for h in g[0]] if g else []
            kind = "advances" if head[:2] == ADV[:2] else "characteristics" if head[:2] in (CHAR[:2], ASCENDED[:2]) else None
            if kind:
                note = re.search(r"(?m)^[*†‡][^\n]+$", m[3])
                out.append({"page": int(m[1]), "kind": kind, "title": m[2], "image": True,
                            "rows": [dict(zip(head, r)) for r in g[1:]], **({"note": note[0]} if note else {})})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--collection-dir", required=True)
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    for b in json.load(open(a.manifest)):
        if not b["include"] or (a.only and b["slug"] not in a.only):
            continue
        folder = Path(a.raw_dir) / b["line"] / b["slug"]
        if not (folder / f"{b['slug']}-full.md").exists():
            continue
        doc = fitz.open(Path(a.collection_dir) / b["path"])
        tables = [t for p in doc if b["line"] == "dw" or re.search(r"(?i)c\s*o\s*s\s*t|s\s*i\s*m\s*p|heroic", p.get_text()) for t in page_tables(p, p.number + 1, b["slug"])]
        for pno, names in TITLES.get(b["slug"], {}).items():
            for t, name in zip([t for t in tables if t["page"] == pno and t["kind"] == "advances"], names):
                t["title"] = name
        # a page read from its image replaces what the text layer gave for the same kind of table
        img = image_tables(b["slug"])
        done = {(t["page"], t["kind"]) for t in img}
        tables = sorted([t for t in tables if (t["page"], t["kind"]) not in done] + img, key=lambda t: t["page"])
        f = folder / "tables" / f"{b['slug']}-advances.json"
        if not tables:
            f.unlink(missing_ok=True)
            continue
        f.parent.mkdir(exist_ok=True)
        f.write_text(json.dumps({"book": b["slug"], "tables": tables}, indent=1, ensure_ascii=False) + "\n")
        bad = [(t["page"], r) for t in tables for r in t["rows"] if r.get("check")]
        print(f"{b['slug']}: {len(tables)} tables, {sum(len(t['rows']) for t in tables)} rows, {len(bad)} to check, "
              f"{sum(not t['title'] for t in tables)} untitled", flush=True)
        if a.v:
            for p, r in bad:
                print("   p", p, {k: v for k, v in r.items() if k != "check"})


if __name__ == "__main__":
    main()
