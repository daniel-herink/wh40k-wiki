#!/usr/bin/env python3
"""extract_traits.py -- traits of every included book -> raw/LINE/BOOK/tables/BOOK-traits.json

  1. RANGES: the trait chapters, where every heading is a trait except SKIP (not a trait) and SUB (part of the one before)
  2. data/trait_names.json: traits printed elsewhere, often run into a paragraph ("... in combat. Kroot Leap")
Each entry has a kind: creature, vehicle, mount, horde or daemon engine (KINDS; default creature).
  3. ASCENDED: the Ascended Traits of the DH1 Ascended Careers (kind "ascended", with the career and how it is gained)
Home world traits are not here: they belong to the home world pages.

Usage: python scripts/extract_traits.py --manifest data/extraction_manifest.json --raw-dir raw [--dry-run]
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_talents import JUNK, LABEL, LABELS, paragraphs, plain  # noqa: E402

RANGES = {
    "dh1-core-rulebook": [(330, 334, "creature")], "rt-corerulebook": [(365, 369, "creature")],
    "dw-corerulebook": [(131, 137, "creature")], "bc-core-rulebook": [(140, 145, "creature")],
    "ow-core-rulebook": [(155, 159, "creature"), (213, 215, "vehicle")],
    "dh2-core-rulebook": [(135, 140, "creature"), (188, 190, "vehicle")],
    "bc-tome-of-decay": [(53, 55, "daemon engine")], "dh1-dark-heresy-apocrypha-vehicles": [(9, 9, "vehicle")],
}
KINDS = {("dh2-core-rulebook", "bred for war"): "mount",
         ("bc-tome-of-blood", 49): "mount", ("bc-tome-of-blood", 71): "horde", ("bc-tome-of-blood", 116): "daemon engine",
         ("bc-tome-of-decay", 52): "daemon engine", ("bc-tome-of-decay", 56): "daemon engine", ("bc-tome-of-excess", 51): "minion", ("bc-tome-of-excess", 46): "mount", ("bc-tome-of-excess", 50): "minion",
         ("bc-tome-of-excess", 87): "daemon engine", ("bc-tome-of-fate", 82): "daemon engine", ("dw-finalsanction", 16): "horde",
         ("dw-jerichoreach", 238): "horde", ("dw-markofthexenos", 135): "horde", ("dw-markofthexenos", 136): "horde",
         ("dw-markofthexenos", 137): "horde", ("ow-final-testament", 145): "vehicle", ("ow-no-surrender", 140): "vehicle",
         ("ow-hammer-of-the-emperor", 138): "mount", ("ow-shield-of-humanity", 136): "vehicle",
         ("rt-twilight-crusade", 110): "daemon engine"}
NAMES = json.loads((Path(__file__).resolve().parent.parent / "data/trait_names.json").read_text())
MARK = "#### \u2020trait "
SKIP = {"traits", "trait descriptions", "rait t escriptions d", "acquiring traits", "vehicle traits", "threat rating",
        "threat designation", "grade of threat", "example", "examples of minions", "lesser minion", "minion", "greater minion",
        "unaligned traits", "khorne traits", "nurgle traits", "slaanesh traits", "tzeentch traits", "mutations",
        "gaining mutations", "mutation", "explorator abilities in game terms", "chapter xiv: adversaries & aliens"}
SUB = {"example", "the possession attack", "the effects of possession", "surviving possession", "casting off a body",
       "electro-graft", "electoo inductors", "respirator unit", "cyber-mantle", "potentia coil", "cranial circuitry"}
# Text interrupted by a table, box or page break: the starts of its paragraphs on this page or the next
_FEAR = "A creature with this Trait has an unnerving"
PIECES = {
    ("bc-tome-of-excess", "parasite"): ["The Minion is able to attach itself", "organism and influence its", "ability is evinced by", "for which it is a necessity", "but it might also be evinced", "cyber-constructs of Forge",
                                        "stranger entities. Usually", "creature is much smaller", "host organisms, no more", "Any successful attacks against the parasite"],
    ("dh1-something-other-than-human", "grudge-bearers"): ["Squats rarely forget", "Benefit: All Squats have"],
    ("dh1-something-other-than-human", "harrowing past"): ["The myriad Leagues", "Benefit: Squats start play"],
    ("bc-core-rulebook", "blind"): ["Blind creatures automatically", "take a –30 penalty to Weapon"],
    ("bc-core-rulebook", "fear (x)"): [_FEAR, "encounter, as shown on Table 4-7"],
    ("dh1-core-rulebook", "fear (variable)"): [_FEAR, "When a character encounters a creature", "+10 to the roll for every degree"],
    ("ow-core-rulebook", "fear (x)"): [_FEAR, "On a failure, the character must roll on Table 9–5"],
    ("rt-corerulebook", "fear (variable)"): [_FEAR, "When a character encounters a creature", "creature’s Trait. On a success"],
    ("rt-corerulebook", "incorporeal"): ["Incorporeal creatures are insubstantial", "when hiding inside something"],
    ("rt-corerulebook", "machine"): ["A creature with the Machine Trait", "breathe, are immune to the effects"],
    ("dw-corerulebook", "instinctive behaviour (tyranid)"): ["A Tyranid creature with this trait will", "or outnumbers them"],
    ("dh1-book-of-judgement", "blank slate"): ["Upon acquiring this Talent"],
    ("dh1-something-other-than-human", "larcenous"): ["Ratlings are inclined towards", "Benefit: Blather"],
    ("dh2-enemies-without", "kroot leap"): ["Kroot are skilled at making long", "target by making a Running", "of the Dark Heresy Core Rulebook), so",
                                            "enough room to land next"],
    ("bc-binding-contacts", "instinctive behaviour"): ["A Tyranid creature with this Trait is reduced"],
    ("ow-salvaging-solace", "instinctive behaviour"): ["A Tyranid creature with this Trait is reduced"],
    ("ow-final-testament", "flya"): ["Bommers behave in a decidedly"],
    ("rt-the-fringe-is-yours", "tinboy brute"): ["The Ork is beginning to come"],
    ("rt-the-navis-primer", "eldritch mastery"): ["The Eldar are a race with immense"]}
DROP = {("dw-corerulebook", "mechanicus implants"): "or outnumbers them", ("rt-corerulebook", "mechanicus implants"): "breathe, are immune",
        ("rt-corerulebook", "soul-bound"): "Size Modifier"}
KEEP = {("rt-eldar-character-guide", "eldritch mastery"): 5, ("bc-core-rulebook", "warp weapons"): 1, ("ow-core-rulebook", "warp weapons"): 1, ("dw-corerulebook", "warp weapon"): 1,
        ("dh2-core-rulebook", "stuff of nightmares"): 1, ("dh2-core-rulebook", "daemonic (x)"): 1,
        ("dh1-haarlock-s-legacy-01-tattered-fates", "improved natural weapons"): 1,
        ("dh1-haarlock-s-legacy-02-damned-cities", "improved natural weapons"): 1,              # then the footnote of the Daemon Shade, p. 59
        ("dh1-core-rulebook", "mechanicus implants"): 13,                                       # then the example of choosing a Career Path
        ("dh1-humanity-s-shield-5-6-17", "not quite human"): 2, ("dh1-humanity-s-shield-5-6-17", "clumsy"): 1,
        ("dh1-the-lathe-worlds", "improved natural weapons"): 1, ("dh1-the-lathe-worlds", "labourer build"): 1,
        ("dh2-enemies-beyond", "blessing of tzeentch"): 4, ("dh2-enemies-beyond", "soporific musk"): 4,
        ("bc-binding-contacts", "tyranid"): 1, ("ow-salvaging-solace", "tyranid"): 1, ("ow-no-surrender", "daemon engine"): 2,
        ("rt-shedding-light", "swarm"): 1, ("rt-warpstorm-1-the-frozen-reaches", "might makes right"): 1,
        ("rt-the-navis-primer", "mastermind"): 1, ("rt-the-navis-primer", "mindlinked"): 1, ("rt-the-navis-primer", "untouchable (x)"): 1,
        ("rt-intothestorm", "lostok augmentation"): 1, ("rt-intothestorm", "unholy insight"): 1}
# the next heading, run onto the end
CUT = re.compile(r"\s+(?:Living Ammunition \(New Weapon|Gauss \(New Weapon|THE POWER OF AN UNTOUCHABLE|LISSEN TA ME,|CRITICAL DAMAGE$|"
                 r"Starting Wounds:|Starting Skills:|35$|—$).*", re.S)
SIZE = re.compile(r"(Min[iu]scule|Puny|Weedy|Scrawny|Average|Hulking|Enormous|Massive|Immense|Monumental|Titanic)\s*(\(\d+\))?:?\s*"
                  r"([^–+\d]*?)\s*([–+]?\d+)\s+([–+]?\d+)\s+(?:AB|AgB)([–+]\d)?")
RATING = re.compile(r"(?:(\d) )?(Disturbing|Frightening|Horrifying|Terrifying)(?: \((\d)\))?\s+([–+-]?\d+)")


def chart(ps, page: int, name: str) -> str | None:
    ready = [q for p, q in ps if p == page and q.startswith("| Size |")]          # DW: from data/ocr_tables
    if ready and name.startswith("size"):
        return ready[0]
    return running_chart(ps, page, name)


def running_chart(ps, page: int, name: str) -> str | None:
    """The Size and Fear Rating tables, which the prose has as running text."""
    text = " ".join(q for p, q in ps if page - 1 <= p <= page + 1 and not q.startswith(("|", "<!--")))
    if name.startswith("size"):
        rows = list(dict.fromkeys(m.groups() for m in SIZE.finditer(text)))
        if len(rows) not in (7, 10):
            return None
        ex = any(r[2] for r in rows)
        out = ["| Size |" + (" Examples |" if ex else "") + " Modifier to hit | Concealment / Stealth | Base movement |",
               "|" + "---|" * (5 if ex else 4)]
        for n, v, e, hit, hide, mv in rows:
            out.append(f"| {n}{' ' + v if v else ''} |" + (f" {e.strip(' ()')} |" if ex else "")
                       + f" {hit} | {hide} | Agility Bonus{' ' + mv if mv else ''} |")
        return "\n".join(out)
    rows = list(dict.fromkeys(m.groups() for m in RATING.finditer(text)))
    if len(rows) != 4:
        return None
    return "\n".join(["| Fear Rating | Penalty |", "|---|---|"] + [f"| {a or c} ({n}) | {p.replace('-', '–')} |" for a, n, c, p in rows])


def tidy(rec: dict, slug: str, ps) -> dict:
    key = (slug, plain(rec["name"]))
    if key in PIECES:
        rec["text"] = []
        for start in PIECES[key]:
            found = [q for p, q in ps if rec["page"] <= p <= rec["page"] + 1 and plain(q).startswith(plain(start))]
            if len(found) != 1:
                raise SystemExit(f"PIECES {key}: {start!r} found {len(found)} times")
            rec["text"].append(found[0])
    if key in DROP:
        n = len(rec["text"])
        rec["text"] = [q for q in rec["text"] if not q.startswith(DROP[key])]
        if len(rec["text"]) == n:
            raise SystemExit(f"DROP {key}: not found")
    if key in KEEP:
        rec["text"] = rec["text"][:KEEP[key]]
    rec["text"] = [q for q in (CUT.sub("", q) for q in rec["text"]) if q and not q.startswith("Fear Rating Description")]
    if "core" in slug and rec["kind"] == "creature" and re.match(r"(size|fear)\b", key[1]):
        t = chart(ps, rec["page"], key[1])
        if t:
            rec["text"].append(t)
    rec["text"] = [q.replace("come in one often different", "come in one of ten different") for q in rec["text"]]
    # a run-in bullet list ("... for the Test: •Fettered: The psyker") becomes one line per bullet
    rec["text"] = [x for q in rec["text"] for x in re.sub(r"(?<=[.:)]) •\s*(?=[A-Z][a-z]+: )", "\0- ", q).split("\0")]
    m = re.match(r"(.*?Career) (Allows access.*)", rec.get("prerequisites", ""))       # RT Fear and Loathing p69
    if m:
        rec["prerequisites"], rec["text"] = m[1], [m[2]] + rec["text"]
    return rec


def find(q: str, name: str):
    """(rank, start, end) of a trait name in a paragraph; the lower the rank, the surer."""
    n = re.escape(name).replace(r"\ ", r"\s+").replace("’", "[’']")
    core = r"(?:new\s+(?:vehicle\s+)?trait:\s*|trait:\s*)?" + n + r"(?:\s*\((?:new\s+|special\s+)?trait\)|\s+trait\s*\(horde\))?:?"
    for rank, rx in enumerate((rf"^#*\s*{core}\s*$", rf"^[•†]*\s*{core}\s+(?=\S)", rf"(?<=\s){core}\s*$",
                               rf"(?<=\s)[•†]?\s*{core}(?<=:)\s", rf"(?<=\s){n}\s*\((?:new\s+)?trait\):?\s")):
        m = re.search(rx, q, re.I)
        if m:
            return rank, m.start(), m.end()
    return None


def mark_names(slug: str, ps: list) -> list:
    for page, names in NAMES.get(slug, {}).items():
        for name in names.split("|"):
            best = None
            for n, (p, q) in enumerate(ps):
                if p == int(page) and not q.startswith(MARK):
                    hit = find(q, name)
                    if hit and (best is None or hit[0] < best[0]):
                        best = (hit[0], n, hit[1], hit[2])
            if best is None:
                raise SystemExit(f"trait_names.json: {slug} p{page} {name!r} not found")
            _, n, a, b = best
            q = ps[n][1]
            ps[n:n + 1] = [(int(page), x) for x in (q[:a].strip(" •†"), MARK + name, q[b:].strip()) if x]
    return ps


def extract(slug: str, md: Path) -> list[dict]:
    ps, out, i = mark_names(slug, paragraphs(md)), [], 0
    while i < len(ps):
        page, q = ps[i]
        i += 1
        if not q.startswith("#"):
            continue
        named = q.startswith(MARK)
        head = re.sub(r"\s+", " ", q[len(MARK):] if named else q.lstrip("# ")).strip()
        kind = next((k for a, b, k in RANGES.get(slug, ()) if a <= page <= b), None)
        if not named and (kind is None or plain(head) in SKIP | SUB or plain(head).startswith("table ")):
            continue
        head = re.sub(r"(?i)^trait:\s*|\s*Trait Groups:.*", "", head)
        rec = {"name": head, "page": page, "text": [],
               "kind": KINDS.get((slug, plain(head))) or kind or KINDS.get((slug, page), "creature")}
        while i < len(ps):
            p2, q2 = ps[i]
            if p2 > page + 1 or q2.startswith(("|", "<!--")) or re.match(r"#*\s*Table [\dA-Z]+\s*[–—-]\s*\d+", q2, re.I):
                break
            if q2.startswith("#"):
                h2 = q2.lstrip("# ").strip()
                if plain(h2) not in SUB:
                    break
                rec["text"].append(f"**{h2}**")
                i += 1
                continue
            i += 1
            m = LABEL.match(q2)
            if m and LABELS[m[1].lower()] == "prerequisites" and "prerequisites" not in rec:
                rec["prerequisites"] = q2[m.end():].strip()
            elif not JUNK.match(q2):
                rec["text"].append(q2)
        if re.search(r"\(horde\)$", head, re.I):
            rec["kind"] = "horde"
        out.append(tidy(rec, slug, ps))
    return out


ASCENDED = {"dh1-ascension": 12, "dh1-heresy-begets-retribution-ascension-and-blood-of-martyrs-companion": 1}      # careers in the book
TABLE = re.compile(r"Rank \d+ .*Advances|Advance Cost|Characteristic Heroic|.*Characteristics? Advances$")


def ascended(slug: str, md: Path) -> list[dict]:
    """Traits under each "Ascended Traits" heading; advance tables of the same page stand between them."""
    ps, out, careers = paragraphs(md), [], 0
    for i, (page, q) in enumerate(ps):
        m = q.startswith("#### Ascended Traits") and re.match(r"(?:When you take up the path of the|Upon becoming a) (.+?),? (?:you automatically gain|the character gains)", ps[i + 1][1])
        if not m:
            continue
        careers += 1
        gained, rec = "automatic", None
        for p, x in ps[i + 2:]:
            if p > page + 1 or x.startswith("## ") or re.match(r"Rank 10 ", x):
                break
            if x.startswith("#"):
                head = x.lstrip("# ").strip()
                rec = None
                if head.startswith("Choose One"):
                    gained = "one of a choice"
                elif not head.startswith("New Weapon Quality"):
                    rec = {"name": head, "page": p, "text": [], "kind": "ascended", "career": m[1], "gained": gained}
                    out.append(rec)
            elif rec and not TABLE.match(x) and not x.startswith(("|", "<!--")):
                if rec["text"] and not re.search(r"[.!?:)”]$", rec["text"][-1]):
                    rec["text"][-1] += " " + x
                else:
                    rec["text"].append(x)
    if careers != ASCENDED[slug]:
        raise SystemExit(f"{slug}: {careers} careers with Ascended Traits, expected {ASCENDED[slug]}")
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
        recs = extract(r["slug"], md) + (ascended(r["slug"], md) if r["slug"] in ASCENDED else [])
        if not recs:
            continue
        total += len(recs)
        print(f"{r['slug']} [{r['authority']}]: {len(recs)}")
        if not a.dry_run:
            f = md.parent / "tables" / f"{r['slug']}-traits.json"
            f.parent.mkdir(exist_ok=True)
            f.write_text(json.dumps({"slug": r["slug"], "traits": recs}, indent=1, ensure_ascii=False) + "\n")
    print("TOTAL", total)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
