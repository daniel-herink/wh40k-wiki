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
from page_io import snapshot, write_page  # noqa: E402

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
LIBRARIAN = """| Technique | Description | Page |
|---|---|---|
| Inspire | Bolster your comrades against pinning and fear. | 190 |
| Augury | Read the Emperor’s Tarot to divine hints of the future. | 192 |
| Reading | Sense a creature’s aura to gain insight into their nature. | 193 |
| Avenger | Summon a flaming avatar of death to incinerate an area. | 194 |
| Iron Arm | Your arm is sheathed in a field of psychic energy, and you may ward off enemy attacks. | 194 |
| Short Range Telepathy | You can communicate mind-to-mind. | 191 |
| Smite | Conjure lethal bolts of lightning to blast your enemies. | 195 |"""
FIELD = re.compile(r"(?=\bStarting (?:Skills|Talents|Traits?|Gear|Rank):)")
# talent names misspelt in the tables (shown as printed, linked to the right page)
MISSPELT = {"Good Repuatation (Ecclesiarchy)": "Good Reputation", "Heightened Sense (Sight)": "Heightened Senses",
            "Hip Shooter": "Hip Shooting", "Lightningl Reflexes": "Lightning Reflexes", "Totall Recall": "Total Recall",
            "Heavy Weapons Training": "Heavy Weapon Training"}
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
        if p.startswith(("#", "<!--", "|")) or len(p) < 25:
            continue
        if out and out[-1][-1:].isalnum() and p[0].islower():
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


class Talents:
    def __init__(self, out):
        self.at, self.missing = {}, {}
        for f in sorted((out / "talents").glob("*.md")):
            t = f.read_text()
            a = re.search(r"(?m)^aliases: (\[.*\])$", t)
            for n in (json.loads(a[1]) if a else []):
                self.at.setdefault(key(n), f.name)
        for f in sorted((out / "talents").glob("*.md")):
            self.at[key(json.loads(re.search(r"(?m)^title: (.*)$", f.read_text())[1]))] = f.name

    def link(self, name, where):
        plain = re.sub(r"\s*(\+ ?\d+|\(?x ?\d+\)?|[†‡*]+|\b\d+)\s*$", "", name).strip()
        base = re.sub(r"\s*\(.*", "", plain)
        for n in (name, plain, base, MISSPELT.get(plain, ""), MISSPELT.get(base, "")):
            if key(n) in self.at:
                return f"[{md_cell(name)}](../talents/{self.at[key(n)]})"
        self.missing.setdefault(plain, set()).add(where)
        return md_cell(name)


def advance_table(t, talents, where):
    out = ["| Advance | Cost | Type | Prerequisites |", "|---|---|---|---|"]
    for r in t["rows"]:
        kind = TYPES.get(r.get("Type", ""), r.get("Type", ""))
        name = talents.link(r["Advance"], where) if kind == "Talent" else md_cell(r["Advance"])
        out.append(f"| {name} | {md_cell(r['Cost'])} | {md_cell(kind) or '—'} | {md_cell(r.get('Prerequisites') or '') or '—'} |")
    return out + ([""] + [t["note"]] if t.get("note") else [])


def characteristic_table(t):
    head = ["Characteristic", "Simple", "Intermediate", "Trained", "Expert"]
    return ["| " + " | ".join(head) + " |", "|---|---|---|---|---|"] + \
        ["| " + " | ".join(md_cell(r[h]) for h in head) + " |" for r in t["rows"]]


def page(name, book, noun, pages, body, today):
    r = book.r
    title = f"{name} ({r['line'].upper()})"
    slug = slugify(title)
    head = ["---", f"title: {json.dumps(title, ensure_ascii=False)}", f"slug: {slug}", "type: career", f"created: {today}",
            f"updated: {today}", f"lines: [{r['line']}]", f"tags: [career, {noun}, line-{r['line']}]", "sources:"]
    head += [f'  - "{r["line"]}/{r["slug"]} p{p}"' for p in pages] + ["---", "", f"# {title}", ""]
    return slug, "\n".join(head + body).rstrip() + "\n"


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

    folder = args.out / "careers"
    taken = {f.stem for f in args.out.rglob("*.md") if f.parent.name != "careers"}
    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)
    for slug, text in made:
        if slug in taken or (folder / f"{slug}.md").exists():
            raise SystemExit(f"slug used twice: {slug}")
        write_page(folder / f"{slug}.md", text, previous.get(folder / f"{slug}.md"))
    left = [f"{b.slug} p{t['page']} {t['title'][:70]}" for b in (dh1, rt, dw) for i, t in enumerate(b.tables) if i not in b.used]
    miss = [f"{n}: {', '.join(sorted(w))}" for n, w in sorted(talents.missing.items())]
    args.review.write_text("Talents in career tables without a talent page\n\n" + "\n".join(miss)
                           + "\n\nAdvance tables of the core books on no career page\n\n" + "\n".join(left) + "\n")
    print(f"{len(made)} career pages; {len(miss)} talent names without a page, {len(left)} tables unused -> {args.review}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
