#!/usr/bin/env python3
"""extract_talents.py -- talents of every included book -> raw/LINE/BOOK/tables/BOOK-talents.json

A talent is a heading followed by its rules text. Two ways to recognise one:
  1. the heading says so, on any page: "Beast Hunter (Talent)", "NEW TALENT: Siegecraft"
  2. the heading stands in a range listed in RANGES: the talent chapters and lists. Headings there that are not
     talents (sidebars, section titles) are in SKIP; "label" ranges take only headings followed by a label line, "below" ranges those with a Tier
     line under the description.
Label lines (Tier, Prerequisites, Talent Groups/Specialisations, Aptitudes, ...) become fields, the rest the text.

Usage: python scripts/extract_talents.py --manifest data/extraction_manifest.json --raw-dir raw [--dry-run]
"""
import argparse
import json
import re
from pathlib import Path

RANGES = {      # slug: [(first page, last page, "all" | "label")]
    "dh1-core-rulebook": [(114, 123, "all")],
    "dh1-ascension": [(105, 123, "label")],
    "dh1-blood-of-martyrs": [(104, 112, "all")],
    "dh1-disciples-of-the-dark-gods": [(27, 27, "label")],
    "dh1-the-lathe-worlds": [(57, 58, "label")],
    "dh2-core-rulebook": [(89, 90, "all"), (93, 93, "all"), (124, 134, "all")],
    "dh2-enemies-without": [(64, 65, "label")],
    "dh2-enemies-within": [(39, 40, "all"), (58, 59, "label")],
    "dh2-enemies-beyond": [(37, 37, "all"), (38, 38, "below"), (61, 62, "all")],
    "rt-corerulebook": [(95, 109, "all")],
    "rt-intothestorm": [(51, 52, "label"), (64, 66, "label")],
    "rt-the-navis-primer": [(55, 57, "label")],
    "rt-taucharacterguide": [(9, 11, "label")],
    "rt-the-soul-reaver": [(101, 102, "label")],
    "rt-twilight-crusade": [(113, 113, "label")],
    "dw-corerulebook": [(114, 130, "all")],
    "bc-core-rulebook": [(119, 135, "all")],
    "rt-eldar-character-guide": [(42, 44, "label")],
    "bc-tome-of-excess": [(53, 53, "label"), (64, 66, "label")],
    "ow-core-rulebook": [(141, 154, "all")],
    "ow-hammer-of-the-emperor": [(97, 106, "label")],
    "ow-shield-of-humanity": [(103, 110, "label")],
    "ow-enemies-of-the-imperium": [(137, 139, "label")],
    "ow-aces-and-eagles": [(18, 25, "label")],
    "rt-legends-of-the-expanse-2-9-18": [(61, 75, "all")],
    "rt-necron-character-guide-6-22-17": [(71, 74, "all")],
    "dw-the-traitor-legions-2-9-18": [(50, 50, "label")],
    "dw-the-emperor-s-angels-8-10-2018": [(6, 6, "label"), (7, 7, "all"), *((p, p, "all") for p in (10, 12, 14, 17, 19, 21, 23, 25, 27))],
}
SKIP = {"talent descriptions", "new talents", "specialist talents", "powers within and without", "the powers of askellon", "talents",
        "the pillars of the imperium", "untouchable talents", "emperor's sign", "emperor's mercy", "emperor's wrath",
        "sister of battle talents", "sister of battle special rules", "experience cost", "prerequisites",
        "instant changes", "equipment", "unlocked advances", "new elite advance: sister of battle",
        "new elite advance: astropath", "astropath talents", "astropath special rules", "to scourge the daemon", "s", "new grey knight talents",
        "inquisitor", "becoming an inquisitor", "inquisitor talents", "inquisitor special rules"}
# A talent outside RANGES is a box on a career page; only its first paragraph is rules text, the next ones are the
# page's own text. Boxes with more: which paragraphs to keep.
KEEP = {("rt-legends-of-the-expanse-2-9-18", "wisdom of the greater good (x)"): [0], ("dh2-core-rulebook", "warp disruption"): [0, 1], ("rt-eldar-character-guide", "wraithbone manipulation"): [0],
        ("dh1-ascension", "touched by the fates"): [0], ("dh1-humanity-s-shield-5-6-17", "radiant presence"): [0],
        ("dh1-the-radical-s-handbook", "anima aura"): [1], ("dh1-the-radical-s-handbook", "aetheric resonator"): [0],
        ("dh1-the-radical-s-handbook", "visons of the abyss"): [0], ("dh1-the-radical-s-handbook", "warped psyker"): [0],
        ("dw-jerichoreach", "tyranid hunter"): [0], ("rt-lure-of-the-expanse", "touched by the fates"): [0],
        ("rt-stars-of-inequity", "touched by the fates"): [0], ("rt-the-fringe-is-yours", "cybork supremacy"): [0],
        ("dh1-ascension", "ascended psychic power"): [0, 4], ("dh1-the-lathe-worlds", "luminen barrier"): [0],
        ("dh1-ascension", "excommunicate traitoris (talent of reputation and power)"): [0],
        ("bc-tome-of-excess", "horde minion of chaos"): [0, 3],
        ("rt-intothestorm", "prophetic dreams"): [0, 3, 4, 5, 6, 7, 8, 9, 10, 11],
        ("dh1-daemon-hunter", "daemonym (minor, lesser, and greater)"): [0, 1, 2, 3],
        ("dh1-the-inquisitor-s-handbook", "pure faith"): [0, 1], ("dh1-the-inquisitor-s-handbook", "purge the unclean"): [0, 1],
        ("dh1-the-inquisitor-s-handbook", "divine ministration"): [0, 1],
        ("dh1-the-inquisitor-s-handbook", "wrath of the righteous"): [0, 1],
        ("dh1-the-inquisitor-s-handbook", "blessed radiance"): [0, 1], ("dh1-the-radical-s-handbook", "sorcerer"): [0, 1],
        ("dw-firstfounding", "mentor"): [0, 1], ("dw-firstfounding", "tyrannic war stratagem"): [0, 1],
        ("dw-ritesofbattle", "forging the bond"): [0, 1], ("rt-edgeoftheabyss", "sorcerous power"): [0, 2],
        ("rt-hostileacquisitions", "take them alive"): [0, 1], ("rt-hostileacquisitions", "combat flair"): [0, 1]}
KEEP_BOOKS = {"rt-the-dark-kin-soul-reaver-companion": [0, 1], "rt-taucharacterguide": [0, 1]}
# text that stands elsewhere on the page: starts of its paragraphs, in order
PIECES = {("dh1-ascension", "wide correspondence"): ["Career: Hierophant, Inquisitor, Judge, Sage", "The character communicates widely",
                                                    "The character may ask a"],
          ("bc-core-rulebook", "cursed heirloom"): ["Tier: 1", "Prerequisite: None", "Passed down through the ages", "1d5 once for the item"],
          ("dw-ritesofbattle", "siegecraft"): ["The Adeptus Astartes of the Imperial Fists"],
          ("dh1-the-radical-s-handbook", "power of the warp"): ["The power of the warp flows", "active the character is"],
          ("rt-the-navis-primer", "unhallowed discovery"): ["Prerequisites: Intelligence 40, Integrated", "By integrating"],
          ("rt-the-navis-primer", "corrupted charge"): ["Prerequisites: Intelligence 45, 2+", "Some Acolytes of Abraxas"]}
# difficulty tables the text layer flattens (DW: drawn as an image), typed from the book
DIFFICULTY = ["Ordinary (+10)", "Challenging (+0)", "Difficult (–10)", "Hard (–20)", "Very Hard (–30)"]
_LATER = ["Simple Power Cell, Illuminator", "Weapon Charge Pack, Data Slate, Bridge Terminal",
          "Hotshot Charge Pack, Shuttle Electronics, Servo-Skull", "Lascannon Charge Pack, Servitor, Bridge Hololith",
          "Ship’s Cogitator Core, Reactor Machine Spirit, Xenos Tech"]
TABLES = {("dh1-core-rulebook", "luminen charge"): [
              "Chemical battery, glow globe.", "Las gun charge pack, data-slate, personal heater.",
              "Overcharge pack, air conditioning unit, servoskull.", "Land speeder engine, lascannon charge pack, servitor.",
              "Industrial press, cogitator engine, xenos tech."],
          ("dh1-ascension", "electro illumination"): [
              "Chemical Battery, Glow Globe", "Las Gun Charge Pack, Data Slate, Personal Heater",
              "Overcharge Pack, Air Conditioning Unit, Servo-skull", "Land Speeder Engine, Las Cannon Charge Pack, Servitor",
              "Industrial Press, Cogitator Engine, Xenos Tech"],
          ("rt-corerulebook", "luminen charge"): _LATER, ("dw-corerulebook", "luminen charge"): _LATER}
# rules text printed on the same line as the label
BODY = re.compile(r"\s+(?=(?:Effect:|Note:|The Sword Brother’s hate|Madness has entirely|Similar to the Explorator|"
                  r"Flesh is not a weakness|Intensive training allows|Innovation and study))")
JUNK = re.compile(r"^(?:.{0,40}\bAdvances|(?:Name|Advance) Cost Type.*|[^A-Za-z]{1,4}|\d+|.{0,40}Difficulty)$", re.S)
SUB = {"example"}                  # a heading inside the talent before it
SAY = [re.compile(r"^\W*(?:new )?talents?\s*:\s*(.+)$", re.I), re.compile(r"^\W*(.+?)\s*\((?:exarch )?talents?\)\W*$", re.I)]
LABELS = {"tier": "tier", "prerequisite": "prerequisites", "pre-requisite": "prerequisites", "prequisite": "prerequisites",
          "requirement": "prerequisites", "required career": "career", "talent group": "groups", "specialisation": "groups",
          "aptitude": "aptitudes", "category": "groups", "replaces": "replaces", "alignment": "alignment", "career": "career"}
LABEL = re.compile(r"^\W*(" + "|".join(LABELS) + r")s?\s*:\s*", re.I)
PAGE = re.compile(r"(?m)^<!-- page (\d+) -->\s*$")


def plain(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("‘", "'")).strip().lower()


def paragraphs(md: Path) -> list[tuple[int, str]]:
    t = PAGE.split(md.read_text())
    return [(int(t[i]), q.strip()) for i in range(1, len(t), 2) for q in re.split(r"\n\s*\n", t[i + 1]) if q.strip()]


def talent_name(head: str) -> str | None:
    for rx in SAY:
        m = rx.match(head)
        if m:
            return m[1].strip(" *")
    return None


def bare_heading(ps, i) -> bool:
    """A heading the prose extractor left as plain text: a short line without a full stop, then a label line."""
    q = ps[i][1]
    return (not q.startswith(("#", "|", "<")) and len(q) < 60 and not q.rstrip().endswith((".", ",")) and not LABEL.match(q)
            and ": " not in q and q[:1].isalpha() and i + 1 < len(ps) and bool(LABEL.match(ps[i + 1][1])))


def add(rec: dict, q: str) -> None:
    """File one paragraph under its label, or as rules text."""
    m = LABEL.match(q)
    if not m or LABELS[m[1].lower()] in rec:
        rec["text"].append(q)
        return
    value, *rest = BODY.split(q[m.end():].strip(), maxsplit=1)
    rec[LABELS[m[1].lower()]] = value.strip()
    rec["text"] += rest


def grey_knights(ps) -> list[dict]:
    """DH1 Daemon Hunter p121: each talent's name was left at the end of the paragraph before it."""
    names = ["Warp Bane", "Brotherhood of Psykers", "Psy-weapon Attunement", "Focus of the Justicar", "Feared by the Warp"]
    i = next(n for n, (p, q) in enumerate(ps) if p == 121 and plain(q.lstrip("# ")) == "new grey knight talents")
    out, intro = [], ps[i + 1][1][:-len(names[0])].strip()
    for n, name in enumerate(names):
        if not plain(ps[i + 1 + n][1]).endswith(plain(name)):
            raise SystemExit(f"grey_knights: {name} not found")
        text = ps[i + 2 + n][1]
        if n + 1 < len(names):
            text = text[:-len(names[n + 1])].rstrip()
        out.append({"name": name, "page": 121, "text": [intro, text]})
    return out


NAMES = json.loads((Path(__file__).resolve().parent.parent / "data/talent_names.json").read_text())
MARK = "#### \u2020named "        # put in front of a name from NAMES
STOP = re.compile(r"Special: If The Lathe Worlds|From the Journals of|Should have remembered that semicolon|Profiles? for ")


def mark_names(slug: str, ps: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Turn each name listed in data/talent_names.json into a heading of its own."""
    for page, names in NAMES.get(slug, {}).items():
        for name in names:
            def bare(q):
                return plain(q.lstrip("# "))
            here = [n for n, (p, q) in enumerate(ps) if p == int(page) and not q.startswith(MARK)]
            same = [n for n in here if bare(ps[n][1]) == plain(name)]
            n = next((n for n in same if ps[n][1].startswith("#")), same[0] if same else None)
            if n is None:
                n = next((n for n in here if ps[n][1].startswith(name + " ")), None)
            if n is None:
                n = next((n for n in here if ps[n][1].endswith(" " + name)), None)
            if n is None:
                raise SystemExit(f"talent_names.json: {slug} p{page} {name!r} not found")
            q, head = ps[n][1], (int(page), MARK + name)
            if bare(q) == plain(name):
                new = [head]
            elif q.startswith(name + " "):
                new = [head, (int(page), q[len(name):].strip())]
            else:
                new = [(int(page), q[:-len(name)].strip()), head]
            ps[n:n + 1] = new
    return ps


def extract(slug: str, md: Path) -> list[dict]:
    ps, out = paragraphs(md), []
    if slug == "dh1-daemon-hunter":
        out += grey_knights(ps)
    ps = mark_names(slug, ps)
    i = 0
    while i < len(ps):
        page, q = ps[i]
        i += 1
        if not q.startswith("#") and not bare_heading(ps, i - 1):
            continue
        named = q.startswith(MARK)
        head = re.sub(r"\s+", " ", q[len(MARK):] if named else q.lstrip("# ")).strip()
        if plain(head) == "new talent:" and i < len(ps) and ps[i][1].startswith("#"):      # the name is the next heading
            head = "New Talent: " + ps[i][1].lstrip("# ")
            i += 1
        said = talent_name(head)
        mode = next((m for a, b, m in RANGES.get(slug, ()) if a <= page <= b), None)
        labelled = i < len(ps) and LABEL.match(ps[i][1])
        if named:
            mode = "all"
        if mode == "below" and i + 1 < len(ps) and ps[i + 1][1].startswith("Tier:"):
            mode = "all"
        if not said and not (mode == "all" or (mode == "label" and labelled)) or plain(head) in SKIP | SUB:
            continue
        rec = {"name": (said or head).rstrip(" :"), "page": page, "text": []}
        while i < len(ps):
            p2, q2 = ps[i]
            if q2.startswith("#"):
                if plain(q2.lstrip("# ")) in SUB:
                    rec["text"].append("**Example:**")
                    i += 1
                    continue
                break
            if bare_heading(ps, i) or (named and STOP.match(q2)):
                break
            if q2.startswith(("|", "<!--")) or re.match(r"Table [\dA-Z]+\s*[–—-]\s*\d+", q2) or p2 > page + 1:
                break
            if i + 1 < len(ps) and ps[i + 1][1].startswith("<!-- table: ocr"):      # the caption of a pictured table
                break
            i += 1
            if not JUNK.match(q2):
                add(rec, q2)
        if named and rec["text"] and "prerequisites" not in rec:        # "(Prerequisite: WS 40)", "(WS40, Wrangling +20) The ..."
            m = re.match(r"\((WS ?\d[^)]*)\)\s*", rec["text"][0])
            if m:
                rec["prerequisites"], rec["text"][0] = m[1], rec["text"][0][m.end():]
        if q.startswith("#") and rec.get("prerequisites", "").endswith(")") and rec["prerequisites"].count(")") > rec["prerequisites"].count("("):
            rec["prerequisites"] = rec["prerequisites"][:-1]
        key = (slug, plain(rec["name"]))
        if key in PIECES:
            rec = {"name": rec["name"], "page": page, "text": []}
            for start in PIECES[key]:
                found = [q3 for p3, q3 in ps if page <= p3 <= page + 1 and q3.startswith(start)]
                if not found or (len(found) != 1 and not LABEL.match(start)):
                    raise SystemExit(f"PIECES {key}: {start!r} found {len(found)} times")
                add(rec, found[0])
        elif mode is None or key in KEEP:
            keep = KEEP.get(key) or KEEP_BOOKS.get(slug, [0])
            rec["text"] = [t for n, t in enumerate(rec["text"]) if n in keep]
        if key in TABLES:                      # between the first paragraph and the closing one
            rec["text"] = [rec["text"][0], "| Difficulty | Example |\n|---|---|\n" + "\n".join(
                f"| {a} | {b} |" for a, b in zip(DIFFICULTY, TABLES[key])), rec["text"][-1]]
        if key == ("dw-corerulebook", "signature wargear (master)"):      # its table is drawn as an image (data/ocr_tables)
            rec["text"].append("\n".join(x for p3, q3 in ps if p3 == page and q3.startswith("| Effect | Applies to |")
                                         for x in q3.split("\n")))
        if slug != "dh1-ascension":            # elsewhere "Required Career" belongs to the career beside the box
            rec.pop("career", None)
        if key == ("ow-core-rulebook", "sure strike") and "prerequisites" not in rec:      # misprinted label
            rec["prerequisites"] = rec.pop("groups")
        if key == ("dh1-ascension", "touched by the fates"):      # the next entry's name
            rec["text"][0] = rec["text"][0].removesuffix(" Improved Natural Weapons (Trait)")
        if rec["text"]:                        # page number run onto the last line
            rec["text"][-1] = re.sub(r"(?<=[.!?]) \d{1,3}$", "", rec["text"][-1])
        out.append(rec)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    total = 0
    for r in json.loads(a.manifest.read_text()):
        md = a.raw_dir / r["line"] / r["slug"] / f"{r['slug']}-full.md"
        if not r["include"] or not md.exists():
            continue
        recs = extract(r["slug"], md)
        if not recs:
            continue
        total += len(recs)
        print(f"{r['slug']} [{r['authority']}]: {len(recs)}")
        if not a.dry_run:
            f = md.parent / "tables" / f"{r['slug']}-talents.json"
            f.parent.mkdir(exist_ok=True)
            f.write_text(json.dumps({"slug": r["slug"], "talents": recs}, indent=1, ensure_ascii=False) + "\n")
    print("TOTAL", total)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
