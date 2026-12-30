"""build_chapter_creation.py -- making a Space Marine Chapter (Deathwatch, Rites of Battle p. 9-44): two pages in entities/character-creation/.

chapter-creation-dw.md and trials-of-the-aspirant-dw.md. The Codex Demeanours of the same chapter go on demeanours-dw.md: build_character_pages.py asks for them here.
The tables were read from the page images (data/chapter_tables.json); on every page their letters and digits have to be the same as those of the text that is
left out for them. The advance tables (p. 41-43) are on alternate-ranks/custom-chapter-advances-dw.md. --check writes nothing and prints outline and leftovers.
"""
import argparse
import datetime
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import slugify, source_label  # noqa: E402
from build_rules_pages import QUOTE, md, name_of  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import heading_anchor, write_page  # noqa: E402

BOOK = "dw-ritesofbattle"
TABLES = Path(__file__).resolve().parent.parent / "data/chapter_tables.json"
RENAME = {"KNOWLEDGE OF SELF": "Knowledge of Self", "ESOTERIC BELEIFS": "Esoteric Beliefs", "Suffer Not The Works of Heretics": "Suffer Not the Works of Heretics", "See, But Don’t Be Seen": "See, But Don’t Be Seen",
          "Chapter I: Deathwatch Origins": "Deathwatch Origins"}
# (page, first words) -> section the text belongs to: sidebars and columns have separated them
MOVE = {(12, "constantly at war"): "Survival of the Fittest", (18, "the “pure” gene-seed"): "How Pure Is the Chapter’s Gene-seed?", (28, "Very little of the"): "Ocean", (28, "Habitable worlds are"): "Urban",
        (32, "sergeants who themselves"): "Lightning Strike", (32, "Protracted siege"): "Siege", (21, "Gene-seed Deficiencies normally"): "Gene-seed Deficiencies"}
AFTER = {"Ocean": "Ice", "Urban": "Wasteland", "Siege": "Thunderhawk Assault", "Legends of the Sky-Warriors": "Survival of the Fittest"}   # printed order
SIDEBAR = {"Legends of the Sky-Warriors"}
AT = {"1-1": "Why Was the Chapter Founded?", "1-2": "When Was the Chapter Founded?", "1-3": "How Pure Is the Chapter’s Gene-seed?", "1-4": "How Pure Is the Chapter’s Gene-seed?", "1-5": "Codex Demeanours", "1-6": "Gene-seed Deficiencies",
      "1-7": "Gene-seed Deficiencies", "1-8": "Chapter Flaws", "1-9": "Limited or Missing Zygotes", "1-10": "Characteristic Modifiers", "1-11": "Who Are the Chapter’s Heroes?", "1-12": "Who Are the Chapter’s Heroes?",
      "1-13": "What Type of Planet Is the Chapter’s Home World?", "1-14": "Home World Predominant Terrain", "1-15": "Relationship with Home World", "1-16": "How Closely Does the Chapter Follow the Codex Astartes?",
      "1-17": "How Closely Does the Chapter Follow the Codex Astartes?", "1-18": "Combat Doctrine", "1-19": "Solo Mode Abilities", "1-20": "Squad Mode Abilities", "1-21": "Squad Mode Abilities", "1-22": "Speciality Restrictions",
      "1-23": "Special Equipment", "1-24": "Beliefs", "1-25": "What Is the Current Status of Your Chapter?", "1-26": "Friends and Enemies", "1-27": "Friends and Enemies", "1-27b": "Chapter Name", "1-29": "Chapter Name", "1-30": "Custom Chapter Advance Tables"}
NO_CAPTION = {"1-23", "1-25"}                                # the caption is part of the picture
MISPRINT = {17: ("i", ""), 34: ("i", "u"), 37: ("", "10")}   # letters too many, letters missing: "Foiunded", "Sqiad"; the last roll of Table 1–25
# a new paragraph of the page that the text layer runs together with the one before
SPLIT = [
    (9, "Adventure Seed: Events from the "),
    (9, "Chapter: Many of the Trials are "),
    (9, "Demeanour Modification: No two S"),
    (9, "Description: The nature of the t"),
    (9, "In this part of RITES OF BATTLE,"),
    (10, "At the Trial’s completion, a suc"),
    (10, "Commonly, a Blood Duel Trial is "),
    (10, "Not all Blood Duels are to the d"),
    (10, "Some Trials are watched over clo"),
    (10, "The vast majority of Aspirants f"),
    (11, "A variation of the hunt requires"),
    (11, "At the conclusion of a Trial in "),
    (11, "This Trial requires the Aspirant"),
    (12, "Hive worlds often fall into this"),
    (12, "In most cases, the Space Marines"),
    (12, "Many Exposure Trials are impossi"),
    (12, "One particularly inventive varia"),
    (12, "Some Exposure Trials tests the A"),
    (13, "Another common variation of this"),
    (13, "Many Challenge Trials involve a "),
    (13, "Other Challenge Trials involve c"),
    (13, "Some Trials are far cruder; the "),
    (13, "There are hundreds—if not thousa"),
    (14, "Aside from endowing your charact"),
    (14, "This system is designed for thos"),
    (15, "Existing Space Marine Chapters m"),
    (15, "In the ten thousand years and mo"),
    (15, "Some players might start this pr"),
    (15, "This system has been designed to"),
    (16, "Chaos: The Space Marines harbour"),
    (16, "In the case of the founding of a"),
    (16, "Orks: Orks are said by some to o"),
    (16, "Other aliens: Humanity is far fr"),
    (16, "Rebels: Many regions of the Impe"),
    (16, "Sometimes, the Emperor’s Tarot g"),
    (17, "No one knows the exact date of e"),
    (18, "The rules for Ultramarines, Bloo"),
    (19, "Players are encouraged to cross-"),
    (21, "Chapters drawn from the gene-sto"),
    (22, "Chapter Flaws are generated as a"),
    (22, "The flaws presented here provide"),
    (25, "A Space Marine Chapter based on "),
    (25, "Space Marines residing on a Hive"),
    (25, "The extent to which the nature o"),
    (26, "Chapters utilising isolated, unp"),
    (26, "It is only those Civilised world"),
    (26, "Space Marine Chapters utilising "),
    (26, "Those Chapters that call a Death"),
    (27, "At the GM’s discretion, characte"),
    (27, "Because they tend to recruit fro"),
    (27, "Fleet-based Chapters recruit fro"),
    (27, "In addition, the size and status"),
    (27, "Note that while plenty of these "),
    (27, "Subsets of this category involve"),
    (30, "Determining how closely (or not)"),
    (31, "Some possible combat doctrines a"),
    (37, "A related point to consider is h"),
    (37, "At the GM’s discretion, the bodi"),
    (37, "Having some idea of how the Chap"),
    (37, "If the Chapter somehow has the s"),
    (37, "To determine which of these appl"),
    (39, "When inventing the name for your"),
    (40, "The pattern used by the new Chap"),
    (44, "By way of an example, here is a "),
    (44, "Next, Andy decided to roll on Ta"),
    (44, "The Chapter’s Beliefs proved to "),
    (44, "The first rolls indicated that t"),
    (44, "The next couple of rolls confirm"),
    (44, "The next roll was for the Chapte"),
    (44, "The next two rolls determined th"),
    (44, "The next two rolls would prove m"),
]
FIX = [("À gures", "figures"), ("selfconfidence", "self-confidence"), ("twoedged", "two-edged"), ("nullshielded", "null-shielded"), ("allimportant", "all-important"), ("hivecities", "hive-cities"), ("thousandkilometre", "thousand-kilometre"),
       ("fortyfirst", "forty-first"), ("lovehate", "love-hate"), ("socalled", "so-called"), ("noholds-barred", "no-holds-barred"), ("welldisguised", "well-disguised"), ("windscoured", "wind-scoured"), ("susan membrane", "sus-an membrane"),
       ("instead often ten-man", "instead of ten ten-man"), ("DEATHWATCH", "Deathwatch"), ("DARK HERESY", "Dark Heresy"), ("ROGUE TRADER", "Rogue Trader"), ("ASCENSION", "Ascension")]
NOTES = {"Custom Chapter Advance Tables": "The ten tables are on [Custom Chapter Advances](../alternate-ranks/custom-chapter-advances-dw.md).",
         "How Pure Is the Chapter’s Gene-seed?": "The Codex Demeanours of Table 1–5 are on [Demeanours](demeanours-dw.md#codex-demeanours).",
         "Solo Mode Abilities": "The abilities of existing Chapters are on the pages of each Chapter, for example [Codex Solo and Squad Mode Abilities](../mode-abilities/codex-solo-and-squad-mode-abilities-dw.md)."}
CAPTION = re.compile(r"Table ?1[–-] ?\d+ ?:")


def letters(s, digits=True):
    return re.sub(r"[^a-z0-9]" if digits else r"[^a-z]", "", s.lower().replace("ﬁ", "fi").replace("ﬂ", "fl"))


def heading(h):
    if h in RENAME:
        return RENAME[h]
    t = re.sub(r"\b(?:the|of|with)\b", lambda m: m[0].lower(), name_of(h), flags=re.I)
    t = t.replace("Gene-Seed", "Gene-seed").replace("Codex astartes", "Codex Astartes")
    t = re.sub(r"\b(is|it)\b", lambda m: m[0].capitalize(), t)
    t = t.replace(" your ", " Your ")
    return re.sub(r"(?:^|(?<=: ))[a-z]", lambda m: m[0].upper(), t)


def is_table(y, cells, whole):
    """A stretch of the text layer that belongs to a table of the page."""
    w = letters(y, False)
    if CAPTION.match(y) or not w or re.search(r"^[dD] ?1 ?0? ?0? ?[Rr]oll|^Roll Result|^Progenitor %|^1– 50 Ultra|^Ultramarines 10%", y):
        return True
    return w in cells or w[:14] in cells and w[-14:] in cells or w[5:25] in cells


def sections(raw, tabs):
    """[[page, level, title, [(page, text)]]] in printed order; checks the tables against the text."""
    out, used, moves, taken = [], set(), [], {}
    on = {}
    for n, t in tabs.items():
        on.setdefault(t["page"], []).append((n, t))
    body = {p: "|".join(letters(c, False) for _, t in ts for c in [*(c for r in t["rows"] for c in r), t["note"]]) for p, ts in on.items()}
    for p, x in raw:
        if not 9 <= p <= 44:
            continue
        y = x.lstrip("# ")
        if re.match(r"Advance Cost Type", y) or p in (41, 42, 43) and CAPTION.match(y) and not re.match(r"Table 1–30", y) or p == 43 or p == 42:
            continue
        if p in on and (CAPTION.match(y) or not x.startswith("#") and is_table(y, body[p], None)):
            taken.setdefault(p, []).append(y)
            continue
        if re.fullmatch(r"[\d –-]+", y):
            continue
        if x.startswith("#"):
            if (t := heading(y)) is not None:
                out.append([p, 2 if x.startswith("## ") else 3, t, []])
            continue
        if QUOTE.fullmatch(x) or re.match(r"–[A-Z]", x) and len(x) < 140 or x.startswith("“") and x.endswith("”") and x.count("“") == 1:
            continue
        for q, s in SPLIT:
            if q == p and s in x[1:]:
                used.add((q, s))
                x = x.replace(" " + s, "\n" + s, 1)
        k = next((k for k in MOVE if k[0] == p and x.startswith(k[1])), None)
        if k:
            used.add(k)
            moves.append((MOVE[k], p, x))
        else:
            out[-1][3] += [(p, y) for y in x.split("\n")]
    if miss := (set(SPLIT) | set(MOVE)) - used:
        raise SystemExit(f"does not fit: {sorted(miss)}")
    for p, ts in on.items():
        mine = Counter(letters(" ".join(("" if n in NO_CAPTION else f"Table {n.rstrip('b')} {t['title']} ") + " ".join([t["note"], *t["head"], *(c for r in t["rows"] for c in r)]) for n, t in ts)))
        layer = Counter(letters(" ".join(taken[p])))
        if (layer - mine, mine - layer) != tuple(Counter(c) for c in MISPRINT.get(p, ("", ""))):
            raise SystemExit(f"p. {p}: tables and text differ: {mine - layer} / {layer - mine}")
    for t, p, x in moves:
        s = [s for s in out if s[2] == t]
        if len(s) != 1:
            raise SystemExit(f"section {t!r} found {len(s)} times")
        s[0][3] += [(p, y) for y in x.split("\n")]
    for a, b in AFTER.items():
        s = next(s for s in out if s[2] == a)
        out.remove(s)
        out.insert(next(i for i, r in enumerate(out) if r[2] == b) + 1, s)
        if a in SIDEBAR:
            s[1] = 3
    for s in out:
        if s[2] in ("Characteristic Modifiers",):
            s[1] = 3
        if s[2].startswith("Character Notes"):
            s[1] = 4
    return out


def text_of(s):
    out = []
    for x in mended([x for _, x in s[3]]):
        for a, b in FIX:
            x = x.replace(a, b)
        first, *items = re.split(r"\s*•\s*", x)
        out += [first.strip()] if first.strip() else []
        if items:
            items = ["- " + re.sub(r"^([A-Z][A-Za-z ]{3,30}): ?", r"**\1:** ", i.strip()) for i in items]
            if out and out[-1].startswith("- "):
                out[-1] += "\n" + "\n".join(items)
            else:
                out.append("\n".join(items))
    return out


def body_of(secs, tabs, plain=False):
    """Page text of the sections; the source line closes each main section."""
    out, run = [], []
    for i, s in enumerate(secs):
        out += ["#" * s[1] + " " + s[2], ""] + [y for x in text_of(s) for y in (x, "")]
        run += [s[0], *(p for p, _ in s[3])]
        for n, t in tabs.items():
            if AT[n] == s[2]:
                out += [f"**Table {n.rstrip('b').replace('-', '–')}: {t['title']}**", ""] + ([f"_{t['note']}_", ""] if t["note"] else []) + md(t["head"], t["rows"]) + [""]
                run.append(t["page"])
        if NOTES.get(s[2]):
            out += [f"**Note:** {NOTES[s[2]]}", ""]
        if i + 1 == len(secs) or secs[i + 1][1] == 2:
            a, z = min(run), max(run)
            out += [f"_Source: {{label}}, p. {a}" + (f"–{z}" if z > a else "") + "_", ""]
            run = []
    return out


def load(raw_dir, meta):
    tabs = json.loads(TABLES.read_text())
    secs = sections(paragraphs(raw_dir, meta[BOOK]), tabs)
    if lost := [n for n, t in AT.items() if [s[2] for s in secs].count(t) != 1]:
        raise SystemExit(f"no section, or several, for tables {lost}: {[s[2] for s in secs]}")
    a, z = (next(i for i, s in enumerate(secs) if s[2] == t) for t in ("Codex Demeanours", "Gene-seed Deficiencies"))
    return secs[:a] + secs[z:], secs[a:z], tabs


def codex_demeanours(raw_dir, meta):
    """For demeanours-dw.md: (lines, pages)."""
    _, secs, tabs = load(raw_dir, meta)
    secs[0][1] = 2
    label = source_label({"slug": BOOK, "line": "dw"}, meta)
    return [x.replace("{label}", label) for x in body_of(secs, tabs)], sorted({p for s in secs for p, _ in s[3]} | {tabs["1-5"]["page"]})


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    secs, codex, tabs = load(args.raw_dir, meta)
    label, today = source_label({"slug": BOOK, "line": "dw"}, meta), datetime.date.today().isoformat()
    n = next(i for i, s in enumerate(secs) if s[2] == "Birth of a Chapter")
    for title, slug, part in (("Trials of the Aspirant (DW)", "trials-of-the-aspirant-dw", secs[:n]), ("Chapter Creation (DW)", "chapter-creation-dw", secs[n:])):
        body = [x.replace("{label}", label) for x in body_of(part, tabs)]
        pages = sorted({s[0] for s in part} | {p for s in part for p, _ in s[3]} | {t["page"] for k, t in tabs.items() if AT[k] in [s[2] for s in part]})
        main_ = [s[2] for s in part if s[1] == 2]
        heads = [slugify(x.lstrip("# ")) for x in body if x.startswith("#")]
        if len(set(heads)) != len(heads):
            raise SystemExit(f"{slug}: headings twice: {[h for h in heads if heads.count(h) > 1]}")
        intro = ["See also: [Character Creation (DW)](character-creation-dw.md), [Demeanours (DW)](demeanours-dw.md), " + ("[Chapter Creation (DW)](chapter-creation-dw.md)" if slug.startswith("trials") else "[Trials of the Aspirant (DW)](trials-of-the-aspirant-dw.md)") + ".", ""]
        if slug.startswith("chapter"):
            intro += ["**Sections:** " + " · ".join(f"[{t}](#{heading_anchor(t)})" for t in main_), ""]
        text = "\n".join(["---", f'title: "{title}"', f"slug: {slug}", "type: rules", f"created: {today}", f"updated: {today}", "lines: [dw]", "tags: [rules, character-creation, line-dw]", "sources:",
                          *(f'  - "dw/{BOOK} p{p}"' for p in pages), "---", "", f"# {title}", "", *intro, *body])
        if args.check:
            print(f"\n## {slug} {len(text)} | " + " | ".join(x for x in body if x.startswith(("#", "**Table"))))
            print("CUT", *(f"{s[2]}: {x[:70]} … {x[-50:]}" for s in part + (codex if slug.startswith("chapter") else []) for x in text_of(s) if x[0].islower() or not re.search(r"[.!?:”)…]$", x)), sep="\n")
        else:
            write_page(args.out / "character-creation" / f"{slug}.md", re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n")
    print("2 pages on Chapter creation and Trials (DW)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
