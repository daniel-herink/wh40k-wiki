#!/usr/bin/env python3
"""build_career_pages.py -- entities/careers/SLUG.md: one page per career (DH1, RT) or speciality (DW).

Page: description, starting package, special abilities, characteristic costs, rank chart, one table per rank.
Titles carry the line, "Tech-Priest (DH1)": careers of the same name share nothing between lines (user decision).
Advance tables come from raw/LINE/BOOK/tables/BOOK-advances.json (extract_advances.py), the rest from BOOK-full.md.
Talents link to their pages; talents without a page are listed in --review.

Usage: python scripts/build_career_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_item_pages import md_cell, slugify, source_label  # noqa: E402
from build_talent_pages import key  # noqa: E402
from page_io import heading_anchor, page_title, snapshot, write_page  # noqa: E402

DH1_XP = ["0–499", "500–999", "1,000–1,999", "2,000–2,999", "3,000–5,999", "6,000–7,999", "8,000–9,999", "10,000–14,999"]
RT_XP = ["5,000–6,999", "7,000–9,999", "10,000–12,999", "13,000–16,999", "17,000–20,999", "21,000–24,999",
         "25,000–29,999", "30,000–34,999"]
DW_XP = ["13,000–16,999", "17,000–20,999", "21,000–24,999", "25,000–29,999", "30,000–34,999", "35,000–39,999",
         "40,000–44,999", "45,000–49,999"]
# DH1 rank charts (images; read by eye): career -> (page, [names at rank 1, 2, ...]); a branch keeps its place in the list
DH1 = {
    "Adept": (45, ["Archivist", "Scrivener", "Scribe", "Inditor|Chirurgeon", "Scholar", "Lexographer|Comptroller",
                   "Loremaster|Logister", "Magister|Sage"]),
    "Arbitrator": (51, ["Trooper", "Enforcer", "Regulator", "Investigator", "Arbitrator", "Proctor|Intelligencer",
                        "Marshal|Magistrate", "Lord Marshal|Justicar"]),
    "Assassin": (57, ["Sell-Steel", "Shadesman", "Nighthawk", "Secluse", "Assassin", "Death Adept|Freeblade",
                      "Nihilator|Assassin at Marque", "Imperator-Mortis|Assassin Palatine"]),
    "Cleric": (63, ["Novice", "Initiate", "Priest", "Preacher", "Cleric", "Confessor|Exorcist", "Bishop|Zealot",
                    "Hierophant|Redemptionist"]),
    "Guardsman": (69, ["Conscript", "Guard", "Armsman", "Sergeant", "Veteran", "Assault Veteran|Lieutenant|Scout",
                       "Shock Trooper|Captain|Marksman", "Storm Trooper|Commander|Sniper"]),
    "Imperial Psyker": (75, ["Sanctionite", "Neonate", "Aspirant", "Savant Militant|Scholar Materium",
                             "Savant-Warrant|Scholar Medicae", "Lieutenant-Savant|Scholar Arcanum",
                             "Savant Adjunct|Scholar Obscurus", "Preceptor-Savant|Scholar Empyrean"]),
    "Scum": (83, ["Dreg", "Outcast", "Outlaw", "Renegade", "Rogue", "Cutter|Fixer", "Stubjack|Shark",
                  "Gang Lord|Charlatan"]),
    "Tech-Priest": (89, ["Technographer", "Mech-Wright", "Electro-Priest", "Enginseer", "Tech-Priest",
                         "Technomancer|Mech-Deacon", "Cyber Seer|Omniprophet", "Magos|Magos Errant"]),
}
RT = {"Rogue Trader": 41, "Arch-militant": 45, "Astropath Transcendent": 49, "Explorator": 53, "Missionary": 57,
      "Navigator": 61, "Seneschal": 65, "Void-master": 69}
DW = {"Apothecary": 69, "Assault Marine": 73, "Devastator Marine": 77, "Librarian": 81, "Tactical Marine": 85,
      "Techmarine": 89}
# a table the text layer runs together, in its place
LIBRARIAN = """| Technique | Description | Printed page |
|---|---|---|
| Inspire | Bolster your comrades against pinning and fear. | 190 |
| Augury | Read the Emperor’s Tarot to divine hints of the future. | 192 |
| Reading | Sense a creature’s aura to gain insight into their nature. | 193 |
| Avenger | Summon a flaming avatar of death to incinerate an area. | 194 |
| Iron Arm | Your arm is sheathed in a field of psychic energy, and you may ward off enemy attacks. | 194 |
| Short Range Telepathy | You can communicate mind-to-mind. | 191 |
| Smite | Conjure lethal bolts of lightning to blast your enemies. | 195 |"""
# careers of supplements: name -> (book, description pages, package page, rank page span, name in the table titles)
OTHER = {
    "Kroot Mercenary": ("rt-intothestorm", [53], 53, (54, 56), None),
    "Ork Freebooter": ("rt-intothestorm", [67], 67, (68, 70), None),
    "Ork Weirdboy": ("rt-the-navis-primer", [61], 61, (62, 64), None),
    "Kabalite Warrior": ("rt-the-soul-reaver", [103], 103, (104, 107), None),
    "Wych": ("rt-the-dark-kin-soul-reaver-companion", [3], 3, (4, 7), None),
    "Fire Warrior": ("rt-taucharacterguide", [12], 12, (13, 17), None),
    "Path of the Outcast": ("rt-eldar-character-guide", [28], 29, (30, 33), "The Path of the Outcast"),
    "Path of the Seer": ("rt-eldar-character-guide", [35], 36, (37, 40), "The Path of the Seer"),
    "Cadre Fireblade": ("rt-fear-and-loathing-1-5-2", [9], 9, (10, 13), None),
    "Pathfinder": ("rt-fear-and-loathing-1-5-2", [14], 14, (15, 18), None),
    "Combat Engineer": ("rt-fear-and-loathing-1-5-2", [19], 19, (20, 23), None),
    "Eldar Corsair": ("rt-fear-and-loathing-1-5-2", [28], 28, (29, 32), "Corsair"),
    "Nemesor": ("rt-fear-and-loathing-1-5-2", [38], 38, (39, 41), None),
    "Cryptek": ("rt-fear-and-loathing-1-5-2", [42], 42, (43, 45), None),
    "Deathmark": ("rt-fear-and-loathing-1-5-2", [46], 46, (47, 49), None),
    "Vargard": ("rt-fear-and-loathing-1-5-2", [50], 50, (51, 53), None),
    "Triarch Praetorian": ("rt-fear-and-loathing-1-5-2", [54], 54, (55, 57), "Praetorian"),
    "Aeldari Harlequin": ("rt-the-fringe-is-yours", [10], 10, (11, 14), "Harlequin"),
    "Saurus Scar Veteran": ("rt-the-fringe-is-yours", [20], 20, (21, 24), "Scar Veteran"),
    "Skink Oracle": ("rt-the-fringe-is-yours", [27], 27, (28, 31), None),
    "Air Caste Sky Captain": ("rt-the-fringe-is-yours", [42], 42, (43, 46), None),
    "Water Caste Ambassador": ("rt-the-fringe-is-yours", [47], 47, (48, 51), None),
}
# Legends of the Expanse (fan): careers with ranks 1-11, name -> first page; and ranks 9-11 for careers of other books, name -> page
LEGENDS = "rt-legends-of-the-expanse-2-9-18"
LEGENDS_NEW = {"Adepta Sororitas": 5, "Arbitrator": 13, "Assassin": 21}
LEGENDS_RANKS = {"Rogue Trader": 30, "Arch-militant": 32, "Astropath Transcendent": 34, "Explorator": 36, "Missionary": 38, "Navigator": 40,
                 "Seneschal": 42, "Void-master": 44, "Kabalite Warrior": 48, "Wych": 50, "Kroot Mercenary": 52, "Ork Freebooter": 54,
                 "Ork Weirdboy": 56, "Fire Warrior": 58}
LEGENDS_XP = ["35,000–39,999", "40,000–44,999", "45,000–49,999"]
# Necron Character Guide (fan): one career with ranks 1-11; the base values of p. 25 are a picture
NECRON, NECRON_BASE = "rt-necron-character-guide-6-22-17", [25, 25, 30, 30, 20, 25, 20, 25, 25]
# DH1 Ascension careers (ranks 9-16): name -> first page; the Palatine is in Heresy Begets Retribution
ASCENDED = {"Crusader": 51, "Death Cult Assassin": 55, "Desperado": 59, "Hierophant": 63, "Interrogator": 67, "Judge": 71,
            "Magos": 75, "Primaris Psyker": 79, "Sage": 83, "Storm Trooper": 87, "Vindicare Assassin": 91, "Inquisitor": 95}
SORORITAS = ["Novice", "Cantus", "Constantia", "Dialogous|Hospitaller|Militant", "Famula|Curia|Elohiem",
             "Nunciate|Almoness|Celestian", "Superior", "Legatine"]      # rank chart, Inquisitor's Handbook p43
FIELD = re.compile(r"(?=\bStarting (?:Skills|Talents|Traits?|Gear|Rank):)")
# talent names misspelt in the tables (shown as printed, linked to the right page)
MISSPELT = {"Good Repuatation (Ecclesiarchy)": "Good Reputation", "Heightened Sense (Sight)": "Heightened Senses",
            "Hip Shooter": "Hip Shooting", "Lightningl Reflexes": "Lightning Reflexes", "Totall Recall": "Total Recall",
            "Heavy Weapons Training": "Heavy Weapon Training", "Disciple of Shaimesh": "Disciple of Shiamesh",
            "Favored by the Warp": "Favoured by the Warp", "Goos Reputation": "Good Reputation",
            "Heightened Sense": "Heightened Senses", "Infused Knoweledge": "Infused Knowledge",
            "Master Chirugeon": "Master Chirurgeon", "Resisitance": "Resistance", "Unarmed Mastery": "Unarmed Master",
            "Warp Affinnity": "Warp Affinity", "Basic Weapon Expertise": "Basic Weapons Expertise (Ascension)",
            "Heavy Weapon Expertise": "Heavy Weapons Expertise (Ascension)",
            "Melee Weapons Expertise": "Melee Weapon Expertise (Ascension)", "Berzerker": "Berserker",
            "Ear of the Lord Sector": "The Ear of the Lord Sector", "Heroic Leader": "Heroic Leadership",
            "Transcendent Hatred": "Transcendent Hate", "Transendent Hate": "Transcendent Hate",
            "Unarmed Ascendent Mastery": "Unarmed Ascendant Mastery", "Exotic Weapons Training": "Exotic Weapon Training",
            "Armor of Contempt": "Armour of Contempt", "Autosangine": "Autosanguine", "Deadey Shot": "Deadeye Shot",
            "Good Repuation": "Good Reputation", "Lightening Reflexes": "Lightning Reflexes", "Mediation": "Meditation",
            "Orothoproxy": "Orthoproxy", "Pistol Weapons Training": "Pistol Weapon Training",
            "Strong Mind": "Strong Minded", "Unparralled Proficiency": "Unparalleled Proficiency",
            "The Reaping New Talent, see sidebar.": "The Reaping",
            "Annuva Powa": "Annuva Power", "Lotsa Powa!": "Lotsa Power", "Discipline of the Old Ones": "Disciplines of the Old Ones",
            "Gravity Wave Projector": "Gravity Wave Projection", "Master and Commander": "Master & Commander", "Hulking": "Size",
            "Minor Daemonym": "Daemonym", "Lesser Daemonym": "Daemonym", "Greater Daemonym": "Daemonym",
            "Scourge Augmentations": "Scourge Augmentation", "Street Fighter": "Street Fighting", "Sicarius Training": "Sicarius Tutoring",
            "Exotic Weapon Proficiency": "Exotic Weapon Training", "Auto-Stabilized": "Auto-Stabilised",
            "Talented Pilot": "Talented", "Reistance": "Resistance", "Da Orkier Da Origins...": "Da Orkier Da Originz...", "Sound Constution": "Sound Constitution", "Additional Pilot Mastery": "Additional Pilot Mastery (x3)",
            "Additional Reaction": "Additional Reaction (X)", "Persistent Pain": "Persistent Pain (X)",
            "Wisdom of the Greater Good": "Wisdom of the Greater Good (X)"}
# printed name -> the talent meant; the tables show the right name (user decision 2026-12-23)
RENAMED = {"Ferocious Assault": "Furious Assault"}
TYPES = {"S": "Skill", "T": "Talent"}


class Book:
    def __init__(self, raw, r):
        self.r, self.slug = r, r["slug"]
        folder = raw / r["line"] / r["slug"]
        md = (folder / f"{self.slug}-full.md").read_text()
        self.pages = {int(p): t for p, t in re.findall(r"(?s)<!-- page (\d+) -->(.*?)(?=<!-- page \d+ -->|\Z)", md)}
        self.tables = json.loads((folder / "tables" / f"{self.slug}-advances.json").read_text())["tables"]
        self.used = set()

    def table(self, kind, title, pages):
        hits = [i for i, t in enumerate(self.tables) if t["kind"] == kind and t["page"] in pages
                and (title is None or key(t["title"]) == key(title))]
        if len(hits) != 1:
            raise SystemExit(f"{self.slug}: {len(hits)} tables {kind} {title!r} on {list(pages)}")
        self.used.add(hits[0])
        return self.tables[hits[0]]

    def prose(self, page):
        return [p.strip() for p in self.pages[page].split("\n\n") if p.strip()]


def squash(s):
    return re.sub(r"[^a-z]", "", s.lower())


def description(paras, stop):
    """Whole paragraphs of the introduction: no headings, drop-cap scraps, rank chart or table text."""
    out = []
    for p in paras:
        if stop.search(p):
            break
        if p.startswith(("#", "<!--", "|", "Table ")) or re.match(r"(Starting [\w ]+|Dark Eldar|Gear|Talents):", p):
            continue
        p = re.sub(r"(?<=[.”]) [A-Z]$", "", p)                      # a drop capital left at the end of the line above
        cut = out and re.search(r"(?:[a-z,]|Orders)$", out[-1]) and not re.match(r"[–—-]|\W*$", out[-1])
        joins = out and (cut or re.search(r"[\w,’—-]$", out[-1]) and p[0].islower()) and not re.match(r"[–—“\"-]", p)
        if len(p) < 25 and not joins:
            continue
        if joins:
            out[-1] += " " + p
        else:
            out.append(p)
    return out


def package(text):
    text = re.sub(r"(?s)\n#+ Table .*?(?=\n\s*Starting \w+:)", "\n", text)      # DH1 p25: Table 1-4 stands in the Arbitrator entry
    return [re.sub(r"^(Starting \w+:)\s*", r"**\1** ", " ".join(x.split())) for x in FIELD.split(text) if x.strip()]


def abilities(paras):
    """Paragraphs under the special ability heading; quotations set beside them are left out."""
    out, quote = [], False
    for p in paras:
        if quote or p.startswith("“"):
            quote = not p.startswith(("–", "—"))
            continue
        if p.startswith("#"):
            out.append("#### " + p.lstrip("# "))
        elif not p.startswith("<!--"):
            out.append(p)
    return out


# "Gun Drone Certification": permission to use an item, sold as an advance (user decision 2026-12-23: link the item)
CERTIFIED = {"Command Link Drone": "Command-Link Drone", "Shield Drone": "MV-52 Shield Drone", "XV-15 Stealth Suit": "XV-15 Stealth Armor",
             "XV-22": "XV-22-05 Commander Armor"}


class Talents:
    def __init__(self, out):
        self.gear = {key(h): f"gear/{f.name}#{heading_anchor(h)}" for f in sorted((out / "gear").glob("*.md"))
                     for h in re.findall(r"(?m)^## (.+)$", f.read_text())}
        self.gear |= {key(page_title(f.read_text())): f"armour/{f.name}" for f in sorted((out / "armour").glob("*.md"))}
        self.at, self.missing = {}, {}
        self.traits = {key(page_title(f.read_text())): f.name
                       for f in sorted((out / "traits").glob("*.md"))}
        for f in sorted((out / "talents").glob("*.md")):
            t = f.read_text()
            a = re.search(r"(?m)^aliases: (\[.*\])$", t)
            for n in (json.loads(a[1]) if a else []):
                self.at.setdefault(key(n), f.name)
        for f in sorted((out / "talents").glob("*.md")):
            self.at[key(page_title(f.read_text()))] = f.name

        self.names = {f.name: page_title(f.read_text())
                      for d in ("traits", "talents") for f in (out / d).glob("*.md")}

    def link(self, name, where):
        cert = re.match(r"(.+?) Certification\b", name)
        if cert and key(CERTIFIED.get(cert[1], cert[1])) in self.gear:
            return f"[{md_cell(name)}](../{self.gear[key(CERTIFIED.get(cert[1], cert[1]))]})"
        plain = re.sub(r"\s*(\+ ?\d+|\(?x ?\d+\)?|[†‡*]+|\b\d+)\s*$", "", name).strip()
        base = re.sub(r"\s*\(.*", "", plain)
        for n in (name, plain, base, f"{base} (Ascension)", MISSPELT.get(plain, ""), MISSPELT.get(base, "")):
            if key(n) in self.at:
                return f"[{md_cell(name)}](../talents/{self.at[key(n)]})"
        for n in (plain, base, MISSPELT.get(plain, ""), "Unnatural Characteristic" if base.startswith("Unnatural ") else ""):
            if key(n) in self.traits:
                return f"[{md_cell(name)}](../traits/{self.traits[key(n)]})"
        self.missing.setdefault(plain, set()).add(where)
        return md_cell(name)


def advance_table(t, talents, where):
    for r in t["rows"]:                                # a footnote read as part of the last row
        m = re.fullmatch(r"(.+?) (You may take this Talent .+)", r["Advance"])
        if m:
            r["Advance"], t["note"] = m[1] + "†", "† " + m[2]
    out = ["| Advance | Cost | Type | Prerequisites |", "|---|---|---|---|"]
    for r in t["rows"]:
        r["Advance"] = RENAMED.get(r["Advance"], r["Advance"])
        kind = TYPES.get(r.get("Type", ""), r.get("Type", ""))
        name = talents.link(r["Advance"], where) if re.search("Talent|Trait", kind) or " Certification" in r["Advance"] else md_cell(r["Advance"])
        out.append(f"| {name} | {md_cell(r['Cost'])} | {md_cell(kind) or '—'} | {md_cell(r.get('Prerequisites') or '') or '—'} |")
    return out + ([""] + [t["note"]] if t.get("note") else [])


def characteristic_table(t):
    head = [h for h in ("Characteristic", "Simple", "Intermediate", "Trained", "Expert", "Heroic", "Master") if h in t["rows"][0]]
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + \
        ["| " + " | ".join(md_cell(r[h]) for h in head) + " |" for r in t["rows"]]


def page(name, book, noun, pages, body, today, meta=None):
    r = book.r
    fan = r["authority"] == "fan"
    title = f"{name} ({r['line'].upper()})"
    slug = slugify(title)
    head = ["---", f"title: {json.dumps(title, ensure_ascii=False)}", f"slug: {slug}", "type: career", f"created: {today}",
            f"updated: {today}", f"lines: [{r['line']}]",
            f"tags: [career, {noun}, line-{r['line']}{', fan-made' if fan else ''}]"] + (["authority: fan"] if fan else []) + ["sources:"]
    if fan:
        label = source_label({"slug": book.slug, "line": r["line"]}, meta)
        body = [f"> **Fan-made:** this career is not from an official rulebook. It appears only in {label}.", ""] + body
    head += [f'  - "{r["line"]}/{r["slug"]} p{p}"' for p in pages] + ["---", "", f"# {title}", ""]
    text = "\n".join(head + body).rstrip() + "\n"
    text = re.sub(r"(?<=[a-z]) (?=[,;] )", "", text).replace("t h e ", "the ")      # stray spaces in the text layer
    return slug, text


def career_tables(out):
    """Tables used by the career pages, {(book, index)}, and {line: {career: page title}} (written by main())."""
    d = json.loads((Path(__file__).resolve().parent.parent / "logs/career_tables.json").read_text())
    return {(b, i) for b, i in d["used"]}, d["titles"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--review", type=Path, default=Path("logs/career_review.txt"))
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    dh1, rt, dw = (Book(args.raw_dir, meta[s]) for s in ("dh1-core-rulebook", "rt-corerulebook", "dw-corerulebook"))
    talents, today, made = Talents(args.out), dt.date.today().isoformat(), []

    def src(book, pages):
        a = {"slug": book.slug, "line": book.r["line"]}
        return f"_Source: {source_label(a, meta)}, p. {', '.join(map(str, pages))}_"

    def ranks(book, titles, xps, pages, where):
        out = []
        for n, (names, xp) in enumerate(zip(titles, xps), 1):
            for t in names:
                tab = book.table("advances", t["find"], pages)
                out += [f"### {t['head']}", "", f"Rank {n}, {xp} xp" + (f". {t['note']}" if t.get("note") else "."), ""]
                out += advance_table(tab, talents, where) + [""]
        return out

    # ---- Dark Heresy 1
    start = "\n\n".join(dh1.pages[p] for p in (25, 26, 27, 28))
    starts = [p for p, _ in DH1.values()] + [96]
    for i, (name, (p, chart)) in enumerate(DH1.items()):
        span = range(p, starts[i + 1])
        m = re.search(rf"(?s)(?<![A-Z-]){name.upper()}\n(.*?Starting Rank:[^\n]*)", start)
        if not m:
            raise SystemExit(f"no starting package for {name}")
        block, where = m[1], f"{name} (DH1)"
        sp = next(q for q in (25, 26, 27, 28) if block[:block.index("Starting Skills")].strip()[-60:] in dh1.pages[q])
        first = block.index("Starting Skills:")
        pack = package(block[first:])
        body = ["## Description", ""]
        for x in description(dh1.prose(p), re.compile(r"XP Level:")):
            body += [x, ""]
        body += [src(dh1, [p]), "", "## Starting package", ""]
        for x in pack:
            if not x.startswith("**Starting Rank"):
                body += [x, ""]
        if name == "Imperial Psyker":
            j = start.index("All starting Psykers begin")
            body += ["**Starting Psychic Powers:** " + start[j:start.index("\n\n", j)], "",
                     "**Trait:** Sanctioned Psyker (roll on Table 1–5: Sanctioning Side Effects, p. 27).", ""]
        body += [src(dh1, [sp]), "", "## Characteristic advances", ""]
        body += characteristic_table(dh1.table("characteristics", None, span)) + ["", "## Ranks", "",
                                                                                "| Rank | XP | Name |", "|---|---|---|"]
        groups = [c.split("|") for c in chart]
        body += [f"| {n} | {xp} | {' or '.join(g)} |" for n, (g, xp) in enumerate(zip(groups, DH1_XP), 1)] + [""]
        titles = []
        for k, g in enumerate(groups):
            nxt = groups[k + 1] if k + 1 < len(groups) else []
            row = []
            for j, n in enumerate(g):
                to = [nxt[j]] if len(nxt) == len(g) and nxt else nxt
                row.append({"find": f"{n} Advances", "head": n, "note": f"Leads to {' or '.join(to)}." if to else ""})
            titles.append(row)
        body += ranks(dh1, titles, DH1_XP, span, where)
        body += [src(dh1, [f"{span[1]}–{span[-1]}"])]
        made.append(page(name, dh1, "career-path", [sp, *span], body, today))

    # ---- Rogue Trader
    ab, cur = {}, None
    for x in rt.prose(73):
        if x.startswith("#"):
            cur = squash(x)
            ab[cur] = []
        elif cur:
            ab[cur].append(x)
    for name, p in RT.items():
        text = "\n\n".join(rt.prose(p + 1))
        pack = text[text.index("Starting Skills:"):]
        pack = pack[:pack.index("\n\n" + name + " Characteristic")]
        special = [v for k, v in ab.items() if k.startswith(squash(name))]
        if len(special) != 1:
            raise SystemExit(f"RT special ability: {name} {list(ab)}")
        body = ["## Description", ""]
        for x in description(rt.prose(p), re.compile(r"$^")):
            body += [x, ""]
        body += [src(rt, [p]), "", "## Starting package", ""]
        for x in package(pack):
            body += [x, ""]
        body += [src(rt, [p + 1]), "", "## Special abilities", ""]
        for x in special[0]:
            body += [x, ""]
        body += [src(rt, [73]), "", "## Characteristic advances", ""]
        body += characteristic_table(rt.table("characteristics", f"{name} Characteristic Advances", [p + 1])) + ["", "## Ranks", ""]
        titles = [[{"find": f"Rank {n} {name} Advances", "head": f"Rank {n}"}] for n in range(1, 9)]
        body += ranks(rt, titles, RT_XP, range(p + 1, p + 4), f"{name} (RT)") + [src(rt, [f"{p + 1}–{p + 3}"])]
        made.append(page(name, rt, "career-path", [p, p + 1, p + 2, p + 3, 73], body, today))

    # ---- Deathwatch
    shared = "space-marine-advances-dw"
    for name, p in DW.items():
        full = f"Deathwatch {name}"
        paras = dw.prose(p + 1)
        cut = next(i for i, x in enumerate(paras) if re.match(r"#+ (STARTING SKILLS|SPECIAL ABILITY)", x))
        end = next(i for i, x in enumerate(paras) if x == f"{full} Characteristic Advances")
        body = ["## Description", ""]
        for x in description(dw.prose(p) + paras[:cut], re.compile(r"$^")):
            body += [x, ""]
        body += [src(dw, [p, p + 1]), "", "## Starting skills and special abilities", ""]
        done = False
        for x in abilities(paras[cut:end]):
            if x.startswith("#"):
                x = "### " + x.lstrip("# ").capitalize() if x.lstrip("# ").isupper() else x
            if name == "Librarian" and x == "Name Description Page":
                body += [LIBRARIAN, ""]
                done = True
            if not done:
                body += [x, ""]
        body += [src(dw, [p + 1]), "", "## Characteristic advances", ""]
        body += characteristic_table(dw.table("characteristics", f"{full} Characteristic Advances", [p + 1]))
        body += ["", "## Ranks", "", f"A {name} also buys from the [Space Marine and Deathwatch advances]({shared}.md) of his "
                 "Rank, and from the advances of his own Chapter.", ""]
        titles = [[{"find": f"Rank {n} {full} Advances", "head": f"Rank {n}"}] for n in range(1, 9)]
        body += ranks(dw, titles, DW_XP, range(p + 1, p + 4), f"{name} (DW)") + [src(dw, [f"{p + 1}–{p + 2}"])]
        made.append(page(name, dw, "speciality", [p, p + 1, p + 2], body, today))
    body = ["Every Deathwatch Space Marine of the right Rank may buy these, whatever his Speciality.", ""]
    for what in ("General Space Marine", "Deathwatch"):
        body += [f"## {what} advances", ""]
        titles = [[{"find": f"Rank {n} {what} Advances", "head": f"{what} Rank {n}"}] for n in range(1, 9)]
        body += ranks(dw, titles, DW_XP, range(61, 67), "Space Marine Advances (DW)")
    made.append(page("Space Marine Advances", dw, "speciality", range(61, 67), body + [src(dw, ["61–66"])], today))

    # ---- supplements
    books = {}

    def book(slug):
        return books.setdefault(slug, Book(args.raw_dir, meta[slug]))

    def start_fields(paras):
        """The "Starting ...:" paragraphs, with what follows a field printed as a paragraph of its own."""
        text = "\n\n".join(re.sub(r"^NOTE:", "Note:", x) for x in paras if re.match(r"(Starting [\w ]+|NOTE):", x))
        text = re.sub(r"(?<!\n)\s*\bStarting Trait:", "\n\nStarting Traits:", text)
        return [re.sub(r"^(Starting [\w ]+:)\s*", r"**\1** ", " ".join(x.split()))
                for x in re.split(r"(?=\bStarting (?:Skills|Talents|Traits|Gear|Wounds|Fate Points|Wealth):)|(?=\bMonthly Income:)", text) if x.strip()]

    for name, (slug, desc, pack, span, tabname) in OTHER.items():
        b, tabname = book(slug), tabname or name
        text = [x for q in desc for x in b.prose(q)]
        body = ["## Description", ""]
        for x in description(text, re.compile(r"$^")):
            body += [x, ""]
        body += [src(b, desc), "", "## Starting package", ""]
        fields = [re.sub(r"^.*?(?=Starting Skills:)", "", x) if "Starting Skills:" in x[:220] else x for x in b.prose(pack)]
        found = start_fields(fields)
        if not any("Starting Gear" in x for x in found):
            raise SystemExit(f"no starting package: {name}")
        for x in found:
            body += [x, ""]
        body += [src(b, [pack]), ""]
        pages = range(span[0], span[1] + 1)
        char = [i for i, t in enumerate(b.tables) if t["kind"] == "characteristics" and t["page"] == span[0]]
        body += ["## Characteristic advances", ""]
        if char:
            b.used.add(char[0])
            body += characteristic_table(b.tables[char[0]]) + [""]
        else:
            body += ["_The source gives no table of characteristic costs for this career._", ""]
        titles = [[{"find": f"{tabname} Rank {n}" if slug == "rt-eldar-character-guide" else f"Rank {n} {tabname} Advances",
                    "head": f"Rank {n}"}] for n in range(1, 9)]
        body += ["## Ranks", ""] + ranks(b, titles, RT_XP, pages, f"{name} (RT)") + [src(b, [f"{span[0]}–{span[1]}"])]
        made.append(page(name, b, "career-path", sorted({*desc, pack, *pages}), body, today, meta))

    # ---- Legends of the Expanse
    leg = book(LEGENDS)

    def optional_advances(name):
        """The Unnatural Characteristics of p. 46, sold at ranks 9-11 if the GM allows them."""
        text = " ".join(re.sub(r"^#+ ", "", x) for x in leg.prose(46))
        m = re.search(rf"(?i)\b{re.escape(name)}(?: Optional Advances)?:? (Rank 9: .*?Rank 11: [^)]*\) ?\d+)", text)
        rows = re.findall(r"Rank (\d+): (.*?\)) ?(\d+)", m[1]) if m else []
        if [r[0] for r in rows] != ["9", "10", "11"]:
            raise SystemExit(f"{name}: optional advances of p. 46 not read")
        return ["#### Optional advances", "", "Only if the GM allows them: the book warns that they may unbalance the game.", "",
                "| Rank | Advance | Cost |", "|---|---|---|"] + \
            [f"| {n} | {talents.link(a, f'{name} (RT)')} | {c} |" for n, a, c in rows] + ["", src(leg, [46]), ""]

    for name, first in LEGENDS_NEW.items():
        paras = leg.prose(first) + leg.prose(first + 1)
        cut = next(i for i, x in enumerate(paras) if "begin play with the following" in x)
        body = ["## Description", ""]
        for x in description(paras[:cut], re.compile(r"$^")):
            body += [x, ""]
        fields, special = paras[cut + 1].split("Special Ability:")
        body += [src(leg, [first, first + 1]), "", "## Starting package", ""]
        for x in start_fields([fields]):
            body += [x, ""]
        body += [src(leg, [first + 1]), "", "## Special abilities", "", re.sub(r"^([^:]+:)", r"**\1**", special.strip()), "", src(leg, [first + 1]), ""]
        span = range(first + 2, first + 8)
        body += ["## Characteristic advances", ""] + characteristic_table(leg.table("characteristics", f"{name} Characteristic Advances", span))
        titles = [[{"find": f"{name} Rank {n}", "head": f"Rank {n}"}] for n in range(1, 12)]
        body += ["", "## Ranks", ""] + ranks(leg, titles, RT_XP + LEGENDS_XP, span, f"{name} (RT)") + [src(leg, [f"{span[0]}–{span[-1]}"]), ""]
        body += [x.replace("#### ", "## ") for x in optional_advances(name)]
        made.append(page(name, leg, "career-path", [*range(first, first + 8), 46], body, today, meta))

    for name, p in LEGENDS_RANKS.items():
        k = next(i for i, (_, text) in enumerate(made) if page_title(text) == f"{name} (RT)")
        slug, text = made[k]
        span = [p, p + 1]
        char = [t for t in leg.tables if t["kind"] == "characteristics" and t["page"] == p]
        if len(char) != 1:
            raise SystemExit(f"{name}: {len(char)} characteristic tables on p. {p}")
        leg.used.add(leg.tables.index(char[0]))
        label = source_label({"slug": LEGENDS, "line": "rt"}, meta)
        body = ["", "## Ranks 9–11 (fan)", "", f"> **Fan-made:** these ranks are not from an official rulebook. They appear only in {label}.", "",
                "### Additional characteristic advances", "", "Each gives a further +5, bought after those above.", ""]
        body += characteristic_table(char[0]) + [""]
        for n, xp in zip((9, 10, 11), LEGENDS_XP):
            tab = leg.table("advances", f"{name} Rank {n}", span)
            body += [f"### Rank {n}", "", f"Rank {n}, {xp} xp.", ""] + advance_table(tab, talents, f"{name} (RT)") + [""]
        if name == "Missionary":                             # a note on the page image, p. 39
            body += ["**Special Rule:** the Missionary qualifies for the [Augmenticist](../alternate-ranks/augmenticist-rt.md) Alternate Career Rank (see Into the Storm) "
                     "at the normal Rank Restrictions and Prerequisites. This is in effect even before Expanded Ranks.", ""]
        body += [src(leg, [f"{p}–{p + 1}"]), ""]
        if p < 46:
            body += [x.replace("#### ", "### ") for x in optional_advances(name)]
        a, z = text.split("---\n\n# ", 1)
        a += "".join(f'  - "rt/{LEGENDS} p{q}"\n' for q in ([*span, 46] if p < 46 else span))
        made[k] = (slug, a + "---\n\n# " + z.rstrip() + "\n" + "\n".join(body).rstrip() + "\n")

    # ---- Necron Character Guide
    nec, name = book(NECRON), "Reawakened Necron"

    def under(p, start, stop=None):
        """The paragraphs of a page behind the heading start, up to the heading stop; halves joined."""
        xs = [x for x in nec.prose(p) if not x.startswith(("<!--", "|"))]
        a = next(i for i, x in enumerate(xs) if x.lstrip("# ") == start) + 1
        z = next(i for i, x in enumerate(xs) if x.lstrip("# ") == stop) if stop else len(xs)
        out = []
        for x in xs[a:z]:
            if out and not x.startswith("#") and not out[-1].startswith("#") and not re.search(r"[.!?:”)]$", out[-1]):
                out[-1] += " " + x
            else:
                out.append(x)
        return out

    def fields_of(xs, names):
        rx = "|".join(names)
        return [z for x in xs for y in re.split(rf"(?<!\w)(?=(?:{rx}): )", x) if y.strip() for z in (re.sub(rf"^({rx}):", r"**\1:**", y.strip()), "")]

    head, make = "Chapter 4: Creating Reawakened Necron Explorers", "Creating Reawakened Necron Explorers"
    body = ["## Description", "", *(z for x in under(23, head, make) for z in (x, "")), src(nec, [23]), "", "## Creating a Reawakened Necron", ""]
    body += [z for x in under(23, make) for y in re.split(r" (?=3\. Finally)", x) for z in (y, "")] + [src(nec, [23]), "", "## Long Forgotten Memories", ""]
    body += [z for x in under(24, "Long Forgotten Memories") for z in ("### " + x.lstrip("# ") if x.startswith("#") else x, "")] + [src(nec, [24]), ""]
    xs = under(25, "Reawakened Necron Characteristics", "Unacclimatized Sentience")
    k = next(i for i, x in enumerate(xs) if x.startswith("Starting Wounds:"))
    body += ["## Starting characteristics", "", *(z for x in xs[:k] for z in (x, "")), "| WS | BS | S | T | Ag | Int | Per | WP | Fel |", "|" + "---|" * 9,
             "| " + " | ".join(map(str, NECRON_BASE)) + " |", "", *fields_of(xs[k:k + 2], ["Starting Wounds", "Starting Fate Points"]), "## Starting package", ""]
    body += fields_of(xs[k + 2:], ["Skills", "Talents", "Traits", "Gear"]) + ["## Unacclimatized Sentience", ""]
    body += fields_of(under(25, "Unacclimatized Sentience"), ["Insanity Points", "Corruption Points", "Ambulatory Metal"]) + [src(nec, [25]), ""]
    body += ["## Characteristic advances", ""] + characteristic_table(nec.table("characteristics", f"{name} Characteristic Advances", [26]))
    body += ["", "At ranks 9–11, each a further +5:", ""] + characteristic_table(nec.table("characteristics", "Necron Additional Attribute Advances", [69]))
    titles = [[{"find": f"{name} Rank {n}", "head": f"Rank {n}"}] for n in range(1, 12)]
    body += ["", src(nec, [26, 69]), "", "## Ranks", ""] + ranks(nec, titles, RT_XP + LEGENDS_XP, [26, 27, 28, 29, 69, 70], f"{name} (RT)") + [src(nec, ["26–29", "69–70"]), ""]
    made.append(page(name, nec, "career-path", [*range(23, 30), 69, 70], body, today, meta))

    trait_pages = {key(page_title(t).removesuffix(" (Ascended)")): f.name for f in sorted((args.out / "traits").glob("*.md"))
                   for t in [f.read_text()] if "ascended-trait" in t}

    def ascended(name, b, first, last):
        paras = [(q, x) for q in range(first, last + 1) for x in b.prose(q)]
        i = next(k for k, (_, x) in enumerate(paras) if re.match(r"#+ Starting Skills, Talents", x))
        j = next(k for k, (_, x) in enumerate(paras) if re.match(r"#+ Ascended Traits", x))
        body = ["An Ascended Career: a DH1 character takes it up at Rank 9.", "", "## Description", ""]
        for x in description([x for _, x in paras[:i]], re.compile(r"$^")):
            body += [x, ""]
        body += [src(b, sorted({q for q, _ in paras[:i]})), "", "## Starting talents and gear", ""]
        pack = " ".join(x for _, x in paras[i + 1:j] if not x.startswith("#"))
        for x in re.split(r"(?=\b(?:Skills|Talents|Gear):)", " ".join(pack.split())):
            if x.strip():
                body += [re.sub(r"^(\w+:)", r"**\1**", x.strip()), ""]
        body += [src(b, [paras[i][0]]), "", "## Ascended traits", ""]
        end = None
        for k, (q, x) in enumerate(paras[j + 1:], j + 1):
            if re.match(r"Advance Cost|Characteristic Heroic", x):
                continue
            if re.match(r"(Rank \d+ |#+ Rank \d)", x) or re.search(r"Characteristics? Advances$|^Advances$", x) or x.startswith(("|", "<!--")):
                continue
            if x.startswith("#"):
                x = x.lstrip("# ")
                x = "### " + (f"[{x}](../traits/{trait_pages[key(x)]})" if key(x) in trait_pages else x)
            body += [x, ""]
            end = q
        body += [src(b, sorted({paras[j][0], end})), "", "## Characteristic advances", ""]
        char = [t for t in b.tables if t["kind"] == "characteristics" and first <= t["page"] <= last + 1]
        if len(char) != 1:
            raise SystemExit(f"{name}: {len(char)} characteristic tables")
        b.used.add(b.tables.index(char[0]))
        body += characteristic_table(char[0]) + ["", "## Ranks", ""]
        for n in range(9, 17):
            parts = [t for t in b.tables if re.match(rf"Rank {n} {name} Advances", t["title"])]
            if not parts:
                raise SystemExit(f"{name}: no Rank {n}")
            for t in parts:
                b.used.add(b.tables.index(t))
            whole = {"rows": [r for t in parts for r in t["rows"]], **({"note": parts[-1]["note"]} if parts[-1].get("note") else {})}
            body += [f"### Rank {n}", "", f"Rank {n}, {DW_XP[n - 9]} xp.", ""] + advance_table(whole, talents, f"{name} (DH1)") + [""]
        lastp = max(t["page"] for t in b.tables if re.match(rf"Rank 16 {name} Advances", t["title"]))
        body += [src(b, [f"{char[0]['page']}–{lastp}"])]
        made.append(page(name, b, "ascended-career", range(first, lastp + 1), body, today, meta))

    asc = book("dh1-ascension")
    for name, first in ASCENDED.items():
        ascended(name, asc, first, first + 1)
    ascended("Palatine", book("dh1-heresy-begets-retribution-ascension-and-blood-of-martyrs-companion"), 6, 7)

    # ---- Adepta Sororitas (Inquisitor's Handbook) and Battle Sister (Blood of Martyrs)
    ih, bm, dhn = book("dh1-the-inquisitor-s-handbook"), book("dh1-blood-of-martyrs"), book("dh1-daemon-hunter")
    body = ["Blood of Martyrs has another version of this career: [Battle Sister](battle-sister-dh1.md).", "", "## Description", ""]
    for x in description(ih.prose(42) + ih.prose(43), re.compile(r"XP Level:")):
        body += [re.sub(r" T$", "", x), ""]
    body += [src(ih, [42, 43]), "", "## Starting package", ""]
    for x in start_fields(ih.prose(43)):
        body += [x, ""]
    body += [src(ih, [43]), "", "## Characteristic advances", ""]
    body += characteristic_table(ih.table("characteristics", None, [44])) + ["", "## Ranks", "", "| Rank | XP | Name |", "|---|---|---|"]
    groups = [g.split("|") for g in SORORITAS]
    body += [f"| {n} | {xp} | {' or '.join(g)} |" for n, (g, xp) in enumerate(zip(groups, DH1_XP), 1)] + [""]
    titles = []
    for k, g in enumerate(groups):
        nxt = groups[k + 1] if k + 1 < len(groups) else []
        titles.append([{"find": f"{n} Advances", "head": n, "note": f"Leads to {' or '.join([nxt[j]] if len(nxt) == len(g) else nxt)}." if nxt else ""}
                       for j, n in enumerate(g)])
    body += ranks(ih, titles, DH1_XP, range(44, 52), "Adepta Sororitas (DH1)") + [src(ih, ["44–51"])]
    made.append(page("Adepta Sororitas", ih, "career-path", range(42, 52), body, today, meta))

    body = ["The Inquisitor’s Handbook has another version of this career: [Adepta Sororitas](adepta-sororitas-dh1.md).", "", "## Description", ""]
    for x in description(bm.prose(81), re.compile(r"$^")):
        body += [x, ""]
    body += [src(bm, [81]), "", "## Starting package", ""]
    for x in start_fields(bm.prose(81)):
        body += [x, ""]
    body += [src(bm, [81]), "", "## Characteristic advances", ""]
    body += characteristic_table(bm.table("characteristics", None, [82])) + ["", "## Ranks", ""]
    body += ranks(bm, [[{"find": f"Rank {n} Battle Sister Advances", "head": f"Rank {n}"}] for n in range(1, 9)], DH1_XP,
                  range(82, 86), "Battle Sister (DH1)") + [src(bm, ["82–85"])]
    made.append(page("Battle Sister", bm, "career-path", range(81, 86), body, today, meta))

    # ---- Grey Knight: a general career, psychic training and a choice of specialisation, each with ranks 1-8
    body = ["## Description", ""]
    for x in description(dhn.prose(113), re.compile(r"Given their skill and level")):
        body += [x, ""]
    training = next(x for x in dhn.prose(109) if "Starting Skills:" in x)
    training = training[training.index("Characteristics: The Grey Knight"):]
    body += [src(dhn, [113]), "", "## Starting package", ""]
    for x in re.split(r"(?=Starting (?:Skills|Talents|Traits):)", training):
        body += [re.sub(r"^((?:Starting )?\w+:)", r"**\1**", x.strip()), ""]
    wounds = next(x for x in dhn.prose(110) if x.startswith("Grey Knights then determine"))
    body += [wounds, "", next(x for x in dhn.prose(110) if x.startswith("Grey Knights begin play with a total")), "",
             next(x for x in dhn.prose(110) if x.startswith("All of a Grey Knight's equipment")), "", src(dhn, [109, 110]), ""]
    body += ["## Characteristic advances", ""] + characteristic_table(dhn.table("characteristics", None, [114])) + [""]
    spec = {"Strike Squad Grey Knight": (123, "Strike Squad Grey Knight"), "Purgation Squad Grey Knight": (125, "Purgation Squad Grey Knight"),
            "Grey Knight Purifier": (127, "Grey Knight Purifier")}
    sections = [("General career", "Grey Knight Career", (114, 117), None), ("Psychic training", "Grey Knight Psychic Training", (120, 121), None)]
    sections += [(f"Specialisation: {k}", v[1], (v[0] + 1, v[0] + 1), v[0]) for k, v in spec.items()]
    for head, tabname, (a, z), text in sections:
        body += [f"## {head}", ""]
        if text:
            for x in dhn.prose(text):
                if x.lstrip("# ").lower() == tabname.lower():
                    continue
                if x.startswith("#"):
                    h = x.lstrip("# ")
                    x = "### " + h[:1].upper() + h[1:].lower()
                body += [x, ""]
            body += [src(dhn, [text]), ""]
        titles = []
        for n in range(1, 9):
            find = f"Rank {n} {tabname} Advances"
            if n == 6 and tabname.startswith("Strike"):          # titled "Grey Knight Space Marine" in the book
                find = "Rank 6 Grey Knight Space Marine Advances"
            titles.append([{"find": find, "head": f"{head.split(': ')[-1]}, Rank {n}"}])
        body += ranks(dhn, titles, DW_XP, range(a, z + 1), "Grey Knight (DH1)") + [src(dhn, [a if a == z else f"{a}–{z}"]), ""]
    made.append(page("Grey Knight", dhn, "career-path", range(109, 129), body, today, meta))

    folder = args.out / "careers"
    taken = {f.stem for f in args.out.rglob("*.md") if f.parent.name != "careers"}
    previous = snapshot([folder])
    every = (dh1, rt, dw, *books.values())
    titles = {}
    for slug, text in made:
        full = page_title(text)
        if not full.startswith("Space Marine Advances"):
            titles.setdefault(full.rsplit("(", 1)[1][:-1].lower(), {})[full.rsplit(" (", 1)[0]] = full
    Path("logs/career_tables.json").write_text(json.dumps({"used": sorted((b.slug, i) for b in every for i in b.used), "titles": titles}, indent=1, ensure_ascii=False) + "\n")
    from build_background_pages import links
    from build_rank_pages import careers_of, collect, give_titles
    ranks_ = [e for e in collect(args.manifest, args.raw_dir, {(b.slug, i) for b in every for i in b.used}) if e["kind"] != "custom-chapter"]
    give_titles(ranks_, {f.stem for f in args.out.rglob("*.md") if f.parent.name not in ("careers", "alternate-ranks", "campaign-packages")} | {m[0] for m in made})
    shutil.rmtree(folder, ignore_errors=True)            # only now: a book that fails to load leaves the old pages alone
    back = {}
    for e in ranks_:
        for n in careers_of(e, titles):
            back.setdefault(titles[e["book"]["line"]][n], []).append(f"[{e['name']}](../{'campaign-packages' if e['kind'] == 'campaign-package' else 'alternate-ranks'}/{e['slug']}.md)" + (" (fan)" if e["book"]["authority"] == "fan" else ""))
    for slug, text in made:
        full = page_title(text)
        if full in back:
            text = text.rstrip() + "\n\n## Alternate ranks\n\nThese name this career in their requirements; ranks open to any career are not listed.\n\n" \
                + "\n".join(f"- {x}" for x in sorted(back[full])) + "\n"
        packs = links(args.out, "careers", full.removesuffix(" (DH1)")) if full.endswith(" (DH1)") else []
        if packs:
            text = text.rstrip() + "\n\n## Background packages\n\nThese name this career in their requirements; packages open to any career are in the [list](../background-packages/background-packages.md).\n\n" \
                + "\n".join(f"- {x}" for x in packs) + "\n"
        if slug in taken or (folder / f"{slug}.md").exists():
            raise SystemExit(f"slug used twice: {slug}")
        write_page(folder / f"{slug}.md", text, previous.get(folder / f"{slug}.md"))
    left = [f"{b.slug} p{t['page']} {t['title'][:70]}" for b in (dh1, rt, dw, *books.values()) for i, t in enumerate(b.tables) if i not in b.used]
    miss = [f"{n}: {', '.join(sorted(w))}" for n, w in sorted(talents.missing.items())]
    args.review.write_text("Talents in career tables without a talent page\n\n" + "\n".join(miss)
                           + "\n\nAdvance tables of these books on no career page\n\n" + "\n".join(left) + "\n")
    print(f"{len(made)} career pages; {len(miss)} talent names without a page, {len(left)} tables unused -> {args.review}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
