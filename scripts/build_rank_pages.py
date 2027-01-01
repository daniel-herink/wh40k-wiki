#!/usr/bin/env python3
"""build_rank_pages.py -- entities/alternate-ranks/SLUG.md: alternate ranks, advanced specialities, elite advance
packages, cell directives and DW Chapter advances; one page each, linked to the careers that can take them.

An entry starts at its own heading (HEADS where the book spells it differently) and runs to its advance table, or on
to the page with its requirements. Talents and traits described in it have pages of their own and are only linked.
Tables already on a career page are left out. build_career_pages.py calls collect() for the links back.

Usage: python scripts/build_rank_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_item_pages import slugify, source_label  # noqa: E402
from build_talent_pages import key  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

CHAPTERS = {"Black Templars", "Blood Angels", "Dark Angels", "Space Wolves", "Storm Wardens", "Ultramarines", "Iron Hands",
            "Raven Guard", "Salamanders", "White Scars", "Blood Ravens", "Red Scorpions", "Marines Errant", "Flesh Tearers",
            "Crimson Fists", "Howling Griffons", "Novamarines", "Raptors", "Carcharodons", "Codex", "Imperial Fists"}
CELLS = {"Hereticus Retinue", "Firebrands", "Iron Evangelists", "Sanction Wardens", "Deferred Executions", "Hive Gang",
         "Interdepartmental Co-operation", "Task Force", "Carta Extremis Hunters", "Reliquary Retrieval Strike Team",
         "Scholariate Fatestalkers", "Ordo Malleus Retinue"}
ELITE = {"Verminspeaker", "Red Redemptionist", "Nascent Psyker", "Cistron", "Sworn Radical",
         "Mark of the Phaenonite", "Agent of the Throne", "Glimpse From Beyond", "Cybork", "Archmagos", "Imperial Knight"}
NAMES = {"Frateris Miliitia": "Frateris Militia", "Suffering marshal": "Suffering Marshal", "Codex": "Codex Chapters",
         "Haarlock Legacy Survivor": "Survivor of the Red Cages",
         "Acuitor Mech Assassin": "Acuitor Mech-Assassin", "Agent of the Lords Dragon": "Agent of the Lords Dragon",
         "Colchite Servo Master": "Colchite Servo-Master", "Glimpse From Beyond": "Glimpse from Beyond"}
# heading as printed (letters only) where it differs from the table's title
HEADS = {"Frateris Miliitia": "fraterismilitia", "Reliquary Retrieval Strike Team": "reliquaryretreivalstriketeam",
         "Haarlock Legacy Survivor": "haarlocklegacyelitecampaignpackage", "Maletek Stalker": "maltekstalker",
         "Cult of the Pure Form": "cultofthepureform", "Imperial Knight": "knightsquestoris"}
START = {("dw-firstfounding", "Furioso Dreadnought"): 40,
         ("rt-the-navis-primer", "Acolyte of Abraxas"): 66, ("rt-the-navis-primer", "Colchite Servo Master"): 73,
         ("dh1-haarlock-s-legacy-01-tattered-fates", "Haarlock Legacy Survivor"): 68,
         ("dh1-the-lathe-worlds", "Cult of the Pure Form"): 43}
LABEL = r"(?:Required Careers?|Required Experience|Required Spent Experience|Alternate Rank|Rank Requirement|Requirements?|" \
        r"Other [Rr]equirements|Prerequisites|Restrictions?|Advance Cost|Induction Cost|Cost|Benefits?|Effects?|Special|" \
        r"Starting (?:Skills|Talents|Traits|Gear|Equipment|Wealth)|Monthly Income|Income|Equipment|Issued Gear|Note|" \
        r"Characteristic Advancements|Additional Requirements)"
NEED = re.compile(r"(?:Required Careers?|Required Experience|Required Spent Experience|Restrictions?|Requirements?|Induction Cost|Advance Cost)\s*:")
# packages without an advance table: book -> (name, first page, last page, heading where the entry ends)
NO_TABLE = {
    "dw-firstfounding": [("Librarian Dreadnought", 43, 43, None)],
    "dw-honourthechapter": [("Emperor’s Champion", 14, 15, None)],
    "dh1-the-inquisitor-s-handbook": [("Cybernetic Resurrection", 88, 88, None)],
    "dh1-the-radical-s-handbook": [("Daemon Vessel", 67, 69, "daemonictalents")],
    "dh1-the-lathe-worlds": [("Discordant", 55, 56, "ontherun")],
    "rt-the-navis-primer": [("Hexicar", 84, 84, None), ("Void-Mad Prophet", 85, 85, None), ("Untouchable", 85, 86, None)],
    "rt-intothestorm": [("Rite of Duplessence", 107, 108, None), ("Sanctioned Xenos", 108, 109, "9ogue")],
    "rt-the-fringe-is-yours": [("C’tand Master", 78, 80, None)],
    "rt-necron-character-guide-6-22-17": [("Restored Protocols", 66, 66, None), ("Destroyer Lord", 67, 67, None), ("Flayed One", 67, 68, "chapter9")],
}
# entries that go on after the page of their table: (last page, heading where they end)
LAST = {("rt-necron-character-guide-6-22-17", "Cryptek"): (59, None), ("dw-ritesofbattle", "Black Shield"): (104, None), ("dw-ritesofbattle", "Deathwatch Dreadnought"): (113, None),
        ("dw-ritesofbattle", "Deathwatch Kill-Marine"): (126, None), ("dw-ritesofbattle", "Deathwatch Watch Captain"): (130, None),
        ("dw-outerreach", "Dead Station Vigilant"): (31, None), ("dw-firstfounding", "Furioso Dreadnought"): (43, None),
        ("dh1-the-lathe-worlds", "Calixian Malatek"): (39, None), ("rt-the-fringe-is-yours", "Magos Dominus"): (82, None),
        ("rt-the-fringe-is-yours", "Archmagos"): (84, None), ("rt-the-fringe-is-yours", "Imperial Knight"): (105, None),
        ("rt-the-fringe-is-yours", "Shas’o High Commander"): (56, None), ("rt-the-fringe-is-yours", "Kor’o Supreme Admiral"): (58, None)}
# paragraphs the column layout tore apart: entry -> (start of the second half, start of the first half)
JOINS = {"Imperial Knight": ("Iqta’dar, Jagirdar", "As a Noble gains experience"), "Arch Exorcist": ("the servants of the archenemy", "The senior members"), "Calixian Xeno-Arcanist": ("the Imperium’s ban", "from alien races"),
         "Deathwing Terminator": ("stage of each mission", "The Dark Angels are known"), "Feral Warrior": ("regiments are quickly", "While the unnumbered"),
         "Reclaimator": ("of breaker-ships", "In the Calixis Sector, Reclaimators"), "Xenographer": ("heart of an Ork", "Arch-Militant intends"),
         "Dead Station Vigilant": ("and methods of such attacks", "Members of the Dead Cabal must"),
         "Untouchable": ("other such august agencies", "A handful of extremely rare")}
# a table that runs together as text: first words -> the table
AS_TABLE = {"1–3 Scrounge 10+1d10": "**Table 2–3: Cult-Stalker Income**\n\n| D10 | Result | Earnings |\n|---|---|---|\n| 1–3 | Scrounge | 10+1d10 |\n| 4–5 | Confidence | 20+FB d10 |\n| 6–7 | Exort | 25+SB d10 |\n"
            "| 8–9 | Embezzle | 35+IB d10 |\n| 10 | Luck | 50+FP d10 |\n\nFB = Fellowship Bonus, AB = Agility Bonus, IB = Intelligence Bonus, FP = Fate Points, SB = Strength Bonus"}
CAPITAL = {"t began with a single Missionary": "I", "n the treacherous Koronus Expanse": "I"}       # drop capital missing in the text layer
# words of a "Required Career" line -> careers of that line
ALSO = {"rt": {"Tau Fire Warrior": ["Fire Warrior"], "Any Dark Eldar": ["Kabalite Warrior", "Wych"], "Ork Freeboota": ["Ork Freebooter"],
               "Path of the Seer": ["Path of the Seer"]},
        "dh1": {"Guardsmen": ["Guardsman"], "Arbitrators": ["Arbitrator"]}, "dw": {}}


def shifted(s):
    """Headings in a font whose letters are stored 15 codes low ("2UgR_TVd" is "Advances")."""
    if not re.search(r"[`\\\]_\x11]", s):
        return s
    return "".join(chr(ord(c) + 15) if 0x11 <= ord(c) < 0x70 else c for c in s.replace(" ", ""))


def table_name(t):
    t = re.sub(r"(?i)^table [\d–—-]+\s*:?\s*", "", t)
    t = re.sub(r"(?i)\s*(chapter\s*)?advance(ment)?s?\s*$", "", t)
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", t).strip().removeprefix("Rank ")


def letters(s):
    return re.sub(r"[^a-z0-9]", "", shifted(s.lstrip("# ")).lower()).replace("deathwatch", "")


def tidy(h):
    if re.match(r"Ability: |Harbinger of ", h.lstrip("# ")):          # names, as printed
        return h.lstrip("# ")
    h = re.sub(r"\s*\((talent|trait)\)", "", h.lstrip("# "), flags=re.I)
    return h[:1].upper() + h[1:].lower()


def collect(manifest, raw, on_career_pages):
    """[{name, title, slug, kind, book, pages, table, paras, careers}] for every table that no career page uses."""
    out = []
    for r in json.loads(manifest.read_text()):
        f = raw / r["line"] / r["slug"] / "tables" / f"{r['slug']}-advances.json"
        if not r["include"] or not f.exists():
            continue
        md = (f.parent.parent / f"{r['slug']}-full.md").read_text()
        paras = [(int(p), x.strip()) for p, body in re.findall(r"(?s)<!-- page (\d+) -->(.*?)(?=<!-- page \d+ -->|\Z)", md)
                 for x in body.split("\n\n") if x.strip()]
        found = []
        tables = json.loads(f.read_text())["tables"]
        for i, t in enumerate(tables):
            if t["kind"] != "advances" or (r["slug"], i) in on_career_pages:
                continue
            raw_name = table_name(t["title"])
            short = raw_name.replace("Deathwatch ", "") if r["line"] == "dw" else raw_name
            e = {"name": NAMES.get(raw_name, raw_name), "key": raw_name, "book": r, "table": t, "at": None,
                 "kind": "chapter-advances" if raw_name in CHAPTERS else "cell-directive" if raw_name in CELLS
                 else "elite-advance" if raw_name in ELITE else "advanced-speciality" if r["line"] == "dw" else "alternate-rank",
                 "chars": [c for c in tables if c["kind"] == "characteristics" and 0 <= t["page"] - c["page"] <= 1
                           and key(short)[:9] in key(c["title"])]}
            if raw_name == "Haarlock Legacy Survivor":
                e["kind"] = "campaign-package"
            if r["slug"] == "dw-ritesofbattle" and 41 <= t["page"] <= 43:
                e["kind"] = "custom-chapter"
            if e["kind"] not in ("chapter-advances", "custom-chapter"):
                want = HEADS.get(raw_name, letters(raw_name))
                near = [(n, p, x) for n, (p, x) in enumerate(paras) if x.startswith("#") and t["page"] - 3 <= p <= t["page"]]
                first = START.get((r["slug"], raw_name))
                hit = [n for n, p, x in near if letters(x) == want and p >= (first or 0)]
                if raw_name == "Furioso Dreadnought":        # described under the heading "Librarian Dreadnought"
                    hit = [n for n, p, x in near if p == first and letters(x) == "librariandreadnought"]
                hit = hit or [a[0] for a, b in zip(near, near[1:]) if letters(a[2]) + letters(b[2]) == want]
                hit = hit or [n for n, p, x in near if len(letters(x)) > 4 and (letters(x) in want or want in letters(x))
                              and not re.match(r"#+ (table|becoming|talent|new|playing)", x, re.I)]
                if not hit and first:
                    hit = [n for n, (p, _) in enumerate(paras) if p == first]
                if not hit:
                    raise SystemExit(f"{r['slug']}: no heading for {raw_name!r} (table p{t['page']})")
                e["at"] = hit[0]
            found.append(e)
        for name, first, last, stop in NO_TABLE.get(r["slug"], []):
            at = next((n for n, (p, x) in enumerate(paras) if first <= p <= last and x.startswith("#") and letters(x).removeprefix("the").removesuffix("s")
                       == letters(name).removesuffix("s")), None)
            if at is None:
                raise SystemExit(f"{r['slug']}: no heading for {name!r}")
            found.append({"name": name.replace("’", "'"), "key": name, "book": r, "table": None, "at": at, "chars": [], "last": (last, stop),
                          "kind": "advanced-speciality" if r["line"] == "dw" else "elite-advance"})
        order = sorted(e["at"] for e in found if e["at"] is not None)
        for e in found:
            e["paras"] = []
            if e["at"] is not None:
                nxt = next((n for n in order if n > e["at"]), len(paras))
                last, stop_at = e.get("last") or LAST.get((r["slug"], e["key"])) or (e["table"]["page"], None)
                mine = [(p, x) for p, x in paras[e["at"]:nxt] if p <= last]
                if not any(NEED.search(x) for _, x in mine):         # the requirements stand on the page after the table
                    mine = [(p, x) for p, x in paras[e["at"]:nxt] if p <= last + 1]
                stop = next((n for n, (_, x) in enumerate(mine) if re.match(r"(?i)#+ (additional rules|player handout)", x)), None)
                if stop_at:
                    stop = next((n for n, (_, x) in enumerate(mine) if n and x.startswith("#") and letters(x).startswith(stop_at)), None)
                    if stop is None:
                        raise SystemExit(f"{e['key']}: end {stop_at!r} not found")
                e["paras"] = mine[:stop]
                if e["key"] in JOINS:
                    b, a = (next(n for n, (_, x) in enumerate(e["paras"]) if x.startswith(w)) for w in JOINS[e["key"]])
                    e["paras"][a] = (e["paras"][a][0], e["paras"][a][1] + " " + e["paras"][b][1])
                    del e["paras"][b]
                e["paras"] = [(p, next((c + x for w, c in CAPITAL.items() if x.startswith(w)), x)) for p, x in e["paras"]]
                e["paras"] = [(p, next((v for w, v in AS_TABLE.items() if x.startswith(w)), x)) for p, x in e["paras"]]
                if e["kind"] == "campaign-package":             # the rules for using such a package stand on the page before
                    n = next(n for n, (_, x) in enumerate(paras) if x.startswith("#") and letters(x) == "usingelitecampaignpackages")
                    e["paras"] += [(paras[n][0], "#### How the package is used"), paras[n + 1]]
        # the Ludmillan Dictates (Red Redemptionist) are printed at the foot of the page where Nascent Psyker begins
        red, psy = (next((e for e in found if e["key"] == k), None) for k in ("Red Redemptionist", "Nascent Psyker"))
        if red and psy:
            at = next(n for n, (_, x) in enumerate(psy["paras"]) if x.startswith("#") and "Ludmillan Dictates" in x)
            end = next(n for n, (_, x) in enumerate(psy["paras"]) if n > at and x.startswith("#"))
            red["paras"] = red["paras"] + psy["paras"][at:end]
            psy["paras"] = psy["paras"][:at] + psy["paras"][end:]
        for e in found:
            e["pages"] = sorted({p for p, _ in e["paras"]} | ({e["table"]["page"]} if e["table"] else set()) | {c["page"] for c in e["chars"]})
        out += found
    return out


def careers_of(e, titles):
    """Careers named in the entry's "Required Career" line (not those after "except"); titles: career titles."""
    line = e["book"]["line"]
    text = " ".join(x for _, x in e["paras"])
    m = re.search(r"Required Careers?\s*:\s*(.*?)(?=\s*(?:Alternate Rank|Rank Requirement|Other [Rr]equirements|Required (?:Spent )?Experience|"
                  r"Starting |Special|Advance Cost|Benefits|Restrictions|Income|Issued)\b|$)", text)
    if line == "dw":
        m = re.search(r"Requirements:\s*(.{0,260})", text)
        pos = re.sub(r"(?i)(cannot|may not) be [^.]*", "", m[1]) if m else ""
        pos = pos.split("Cost:")[0]
    else:
        pos = re.split(r"(?i)\bexcept\b|\bwho are no longer\b", m[1][:300])[0] if m else ""
    names = [n for n in titles.get(line, []) if re.search(rf"\b{re.escape(n)}s?\b", pos, re.I)]
    for k, v in ALSO[line].items():
        if re.search(rf"\b{re.escape(k)}\b", pos):
            names += [n for n in v if n not in names]
    return sorted(set(names))


def give_titles(entries, taken):
    for e in entries:
        e["title"] = f"{e['name']} ({e['book']['line'].upper()})"
        if e["kind"] == "chapter-advances":
            e["title"] = f"{e['name']} Chapter Advances (DW)" if e["name"] != "Codex Chapters" else "Codex Chapter Advances (DW)"
    seen = {}
    for e in sorted(entries, key=lambda e: e["book"]["authority"] == "fan"):
        if e["title"] in seen or slugify(e["title"]) in taken:
            fan = e["book"]["authority"] == "fan" and slugify(e["title"]) not in taken      # a career of that name: say what this is
            what = "fan" if fan else e["kind"].replace("-", " ")
            e["title"] = f"{e['name']} ({e['book']['line'].upper()}, {what})"
        seen[e["title"]] = e
        e["slug"] = slugify(e["title"])


def rejoin(xs):
    """Join paragraphs that the page layout broke in mid-sentence; a drop capital goes back on its word."""
    out = []
    for x in xs:
        if out and re.fullmatch(r"[A-Z]", out[-1]) and x[0].islower():
            out[-1] += x
        elif out and x[0].islower() and not re.search(r"[.!?:”]$", out[-1]):
            out[-1] += " " + x
        else:
            out.append(x)
    return [x for x in out if not re.fullmatch(r"[A-Z](?: [a-z])?", x)]


def body_of(e, talents):
    """(description, requirement lines, own sections, links to talents and traits described in the entry)"""
    desc, need, sections, links, where, skip, last_need = [], [], [], [], "desc", False, False
    title = letters(e["key"])
    for n, (p, x) in enumerate(e["paras"]):
        if n == 0 and x.startswith("#"):                 # the entry's own heading, however it is worded
            continue
        if x.startswith(("<!--", "|")) or re.match(r"(Advance|Name) Cost\b|Characteristic Simple", x) \
                or re.search(r"Advances?$|Advancement$", x) and len(x) < 80:
            continue
        if re.fullmatch(r"[A-Z][A-Z ’'-]{5,40}", x) and key(x) in talents.at:       # a talent's name without a heading (The Fringe is Yours)
            x = "#### " + x
        if x.startswith("#"):
            h = x.lstrip("# ")
            bare = re.sub(r"(?i)^(new )?(talent|trait)s?:\s*|\s*\((exarch )?(talent|trait)\)", "", h)
            if h.startswith("Advance Cost Type"):
                continue
            if letters(h) in (title, "") or letters(h) in title and len(letters(h)) > 3 or re.match(r"(?i)table \d", h):
                skip = False
                continue
            to = talents.at.get(key(bare)) or talents.traits.get(key(bare))
            if to:
                links.append((talents.names[to], ("../talents/" if key(bare) in talents.at else "../traits/") + to))
                skip = True
                continue
            skip = False
            if re.match(r"(?i)(becoming|taking|playing|prerequisites|using)\b", h) or re.fullmatch(r"(?i)(new )?talents?( and (gear|traits))?", h):
                where = "become"
                continue
            where = "own"
            sections.append([tidy(shifted(h)), []])
            continue
        if skip and (x.startswith("Restriction:") or not NEED.match(x)):      # "Restriction:" belongs to the trait
            continue
        rows = re.findall(r"\b\d[\d ]{1,5} (?:S|T|Skill|Talent)\b", x)       # rows of the table left in the text
        if len(rows) > 1 or rows and len(x) < 120 or re.match(r"Table \d", x) and len(x) < 90:
            continue
        # rows and headers of an advance table, one per paragraph (The Lathe Worlds)
        if len(x) < 120 and re.search(r"(?<!Weapon )(?<!Ballistic )\b(?:Skill|Talent) \d[\d ,]{1,5}(?: |$)|Advances Advance Cost Type\b", x) and not re.search(r"[.!?]$", x) \
                or re.fullmatch(r"(?:Weapon Skill|Ballistic Skill|Strength|Toughness|Agility|Intelligence|Perception|Willpower|Fellowship)(?: (?:N/A|\d[\d,]*)){3,}", x):
            continue
        # cut before each label; finditer takes the longest one ("Other Requirements", not "Requirements")
        cuts = [0] + [m.start() for m in re.finditer(rf"\b{LABEL}\s*:", x)] + [len(x)]
        asks = False
        for q in (x[a:b] for a, b in zip(cuts, cuts[1:])):
            q = re.sub(rf"(?<=[.)]) (?:{p}|{p - 1}|{p - 2})$", "", q.strip())        # the page number, read as part of the text
            if not q:
                continue
            # a requirement broken off by the line or column end goes on in the next paragraph
            if need and last_need and re.fullmatch(r"[A-Z](?: [a-z])?", q):          # a drop capital in between
                continue
            if need and last_need and not re.match(rf"{LABEL}\s*:", q) and (
                    q[0].islower() and not re.search(r"[.!?)]$", need[-1]) or re.match(r"\*\*Note:\*\* [^.]*$", need[-1]) or re.search(r"(,|\b(?:the|a|an|of|and|or|to|in|for|with))$", need[-1])):
                need[-1] += " " + q
                continue
            last_need = False
            asks = asks or bool(NEED.match(q)) or bool(re.match(r"(Cost|Alternate Rank|Rank Requirement|Other [Rr]equirements)\s*:", q))
            if re.match(rf"{LABEL}\s*:", q) and (asks or where != "own"):
                last_need = True
                need.append(re.sub(rf"^({LABEL})\s*:\s*", r"**\1:** ", q))
            elif where == "own":
                sections[-1][1].append(q)
            else:
                desc.append(q)
    return rejoin(desc), need, [[h, rejoin(xs)] for h, xs in sections if xs], links


def main() -> int:
    from build_career_pages import Talents, advance_table, characteristic_table, career_tables, description
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--review", type=Path, default=Path("logs/rank_review.txt"))
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    talents, today = Talents(args.out), dt.date.today().isoformat()
    used, titles = career_tables(args.out)
    entries = collect(args.manifest, args.raw_dir, used)
    taken = {f.stem for f in args.out.rglob("*.md") if f.parent.name not in ("alternate-ranks", "campaign-packages")}
    custom = [e for e in entries if e["kind"] == "custom-chapter"]
    entries = [e for e in entries if e["kind"] != "custom-chapter"]
    give_titles(entries, taken)
    previous = snapshot([args.out / "alternate-ranks", args.out / "campaign-packages"])
    for d in ("alternate-ranks", "campaign-packages"):
        shutil.rmtree(args.out / d, ignore_errors=True)
    review = []

    def write(title, slug, kind, r, pages, body):
        fan = r["authority"] == "fan"
        label = source_label({"slug": r["slug"], "line": r["line"]}, meta)
        campaign = kind == "campaign-package"
        folder = args.out / ("campaign-packages" if campaign else "alternate-ranks")
        head = ["---", f"title: {json.dumps(title, ensure_ascii=False)}", f"slug: {slug}", f"type: {'campaign-package' if campaign else 'alternate-rank'}", f"created: {today}",
                f"updated: {today}", f"lines: [{r['line']}]", f"tags: [{kind}, line-{r['line']}{', fan-made' if fan else ''}]"]
        head += (["authority: fan"] if fan else []) + ["sources:"] + [f'  - "{r["line"]}/{r["slug"]} p{p}"' for p in pages]
        head += ["---", "", f"# {title}", ""]
        if fan:
            head += [f"> **Fan-made:** this is not from an official rulebook. It appears only in {label}.", ""]
        text = "\n".join(head + body + [f"_Source: {label}, p. {', '.join(map(str, pages))}_"]).rstrip() + "\n"
        text = re.sub(r"(?<=[a-z]) (?=[,;] )", "", text).replace(" ougness ", " Toughness ")
        if (folder / f"{slug}.md").exists() or slug in taken:
            raise SystemExit(f"slug used twice: {slug}")
        write_page(folder / f"{slug}.md", text, previous.get(folder / f"{slug}.md"))

    for e in entries:
        r, body = e["book"], []
        if e["kind"] == "campaign-package":
            body += ["An Elite Campaign Package, tied to the adventure Tattered Fates (The Haarlock Legacy, part 1): open to Acolytes who survive it, at no xp cost, "
                     "and to new characters who join the campaign after it.", ""]
        if e["kind"] == "chapter-advances":
            body += ["For Space Marines of this Chapter, whatever their Speciality. See also the "
                     "[Space Marine and Deathwatch advances](../careers/space-marine-advances-dw.md).", ""]
            modes = f"{slugify(e['name'].removesuffix(' Chapters'))}-solo-and-squad-mode-abilities-dw.md"
            if (args.out / "mode-abilities" / modes).exists():
                body += [f"Solo and Squad Mode abilities: [{e['name']}](../mode-abilities/{modes}).", ""]
        desc, need, sections, links = body_of(e, talents)
        names = careers_of(e, titles)
        if desc:
            body += ["## Description", ""] + [z for x in description(desc, re.compile(r"$^")) for z in (x, "")]
        if e["kind"] not in ("chapter-advances", "campaign-package"):
            body += ["## Requirements", ""]
            body += [z for x in need for z in (x, "")] if need else ["_None found in the source text._", ""]
            if not need:
                review.append(f"no requirements: {r['slug']} p{e['pages'][-1]} {e['name']}")
        if names:
            body += ["Careers: " + ", ".join(f"[{n}](../careers/{slugify(titles[r['line']][n])}.md)" for n in names) + ".", ""]
        if links:
            body += ["Talents and traits introduced here: " + ", ".join(f"[{n}]({to})" for n, to in links) + ".", ""]
        for h, xs in sections:
            if re.match(r"(?i)ws bs s t ag int", h):           # characteristics row: "(14) * * 70 –– 35 * * * *" (Unnatural bonus above S)
                v = re.sub(r"[()]", "", xs[0]).split()
                bonus, v = v[0], v[1:]
                v[2] = f"{v[2]} ({bonus})"
                if len(v) != 9:
                    raise SystemExit(f"{e['name']}: profile {xs[0]!r}")
                body += ["## Profile", "", "| WS | BS | S | T | Ag | Int | Per | WP | Fel |", "|" + "---|" * 9,
                         "| " + " | ".join(z.replace("*", "\\*").replace("––", "–") for z in v) + " |", "", "\\* Uses the pilot's own characteristics. The number in brackets is the Strength Bonus (Unnatural Strength).", ""]
                continue
            body += [f"{'###' if h.startswith('Ability: ') else '##'} {h}", ""] + [z for x in xs for z in (x, "")]
        for c in e["chars"]:
            body += ["## Characteristic advances", ""] + characteristic_table(c) + [""]
        if e["table"]:
            body += ["## Advances", ""] + advance_table(e["table"], talents, e["title"]) + [""]
        else:
            body += ["_This package has no advance table of its own._", ""]
        write(e["title"], e["slug"], e["kind"], r, e["pages"], body)
    if custom:
        body = ["Advance tables for a Chapter of the players' own making (Rites of Battle). Which table to use, and everything else about making a Chapter, is on [Chapter Creation](../character-creation/chapter-creation-dw.md#custom-chapter-advance-tables).", ""]
        for e in custom:
            body += [f"## {e['name']}", ""] + advance_table(e["table"], talents, e["name"]) + [""]
        write("Custom Chapter Advances (DW)", "custom-chapter-advances-dw", "chapter-advances", custom[0]["book"],
              sorted({e["table"]["page"] for e in custom}), body)
    miss = [f"{n}: {', '.join(sorted(w))}" for n, w in sorted(talents.missing.items())]
    args.review.write_text("\n".join(review) + "\n\nTalents without a page\n\n" + "\n".join(miss) + "\n")
    kinds = {}
    for e in entries:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    print(f"{len(entries) + bool(custom)} rank pages {kinds}; {len(review)} without requirements, {len(miss)} talent names without a page -> {args.review}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
