"""build_inquisition.py -- DH2 Inquests, Explications, radical services, Profane Objects, Xenos Relics, cults and clues: entities/inquisition/ with an index.

SPEC gives, for each page, the stretches of the books in page order. Tables come from data/inquisition_tables.json (read by position) and stand behind the
paragraph named in TABLE_AT; their rows are taken out of the running text. Every repair of the text (TEXT, FIX) has to fit exactly once, or the build stops.
--check writes nothing and prints outline and leftovers.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_dark_arts import bare, labelled  # noqa: E402
from build_item_pages import LINE_NAMES, source_label  # noqa: E402
from build_rules_pages import QUOTE, md, name_of, stretch, table_md  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import write_page  # noqa: E402

EW, EO, EB = BOOKS = ["dh2-enemies-within", "dh2-enemies-without", "dh2-enemies-beyond"]
BOOK = {EW: "Enemies Within", EO: "Enemies Without", EB: "Enemies Beyond"}
# page -> (title, contents, [(book, page, first heading, page, heading it stops at; None: the end of the page before)])
SPEC = {
    "inquests": ("Inquests", "preparing, prosecuting and resolving an Inquest, clue values, complications, rewards, two examples", [(EW, 63, "Inquests", 73, None)]),
    "explications": ("Explications", "research: preparation, complexity, tests and progress, Breakthroughs, benefits", [(EO, 66, "Explications", 71, None)]),
    "radical-services": ("Radical Services", "the Radical path, services for hire, radical peers, consequences for Subtlety", [(EW, 73, "The Radical Path", 79, None), (EO, 71, "The Radical Path", 76, None)]),
    "profane-objects": ("Profane Objects", "eleven cursed objects of the Askellon Sector", [(EW, 53, "Profane Objects", 58, None)]),
    "xenos-relics": ("Xenos Relics", "eight alien relics of the Askellon Sector", [(EO, 60, "Xenos Relics", 64, None)]),
    "creating-cults": ("Creating Cults", "background, leader, equipment, activities and focus of worship of a cult", [(EW, 128, "Creating Cults", 134, None)]),
    "clues-by-ordo": ("Clues by Ordo", "physical, informational, correlational and unnatural clues in Hereticus, Xenos and Malleus investigations",
                      [(EW, 139, "Hereticus Investigations", 142, None), (EO, 145, "Xenos Clues and Leads", 147, None), (EB, 143, "Malleus Clues and Leads", 146, None)]),
}
BY_BOOK = {"radical-services", "clues-by-ordo"}              # the books use the same headings: each names its book
CLUES = "[Exploration and Investigation](../rules/exploration-and-investigation.md)"
SEE = {
    "inquests": f"{CLUES} for clues and leads in general, [Clues by Ordo](clues-by-ordo.md), [Explications](explications.md), [Influence and Subtlety](../rules/influence-and-subtlety.md)",
    "explications": f"[Inquests](inquests.md), [Xenos Relics](xenos-relics.md), {CLUES}",
    "radical-services": "[Influence and Subtlety](../rules/influence-and-subtlety.md), [Requisition](../rules/requisition.md), [Creating Cults](creating-cults.md)",
    "profane-objects": "[Unholy Relics and Wards](../dark-arts/unholy-relics-and-wards.md), [Xenos Relics](xenos-relics.md)",
    "xenos-relics": "[Profane Objects](profane-objects.md), [Explications](explications.md)",
    "creating-cults": "[Radical Services](radical-services.md) for cults as peers, [Clues by Ordo](clues-by-ordo.md)",
    "clues-by-ordo": f"{CLUES} for clues and leads in general, [Inquests](inquests.md)",
}
TITLES = {"The theric Cube": "The Ætheric Cube"}
LOW = re.compile(r"(?i)preparation|prosecution|rewards")     # parts of an example Inquest
RUN_IN = re.compile(r"(?i)(questing for the profane|using the object|using the relic)")
# table -> first words of the paragraph it stands behind
TABLE_AT = {
    f"{EW} 2-7": "The GM assigns an Investigation point value", f"{EW} 2-8": "No investigation ever goes off", f"{EW} 2-9": "For completing an Inquest", f"{EW} 2-10": "Radicals often call on",
    f"{EW} 2-11": "In the eyes of many Witch Hunters", f"{EW} 3-1": "Few things influence a cult", f"{EW} 3-2": "Few things influence a cult", f"{EW} 3-3": "The leader of a cult shapes", f"{EW} 3-4": "The leader of a cult shapes",
    f"{EW} 3-5": "While cultists attempt", f"{EW} 3-6": "While cultists attempt", f"{EW} 3-7": "Cults do not simply", f"{EW} 3-8": "Cults do not simply", f"{EW} 3-9": "At this point the Game Master",
    f"{EO} 2-8": "Once the Acolytes select a subject", f"{EO} 2-9": "Upon successfully completing", f"{EO} 2-10": "These services are obtained using",
}
ELSEWHERE = {f"{EO} 2-7"}                                    # on gear/weapon-upgrades.md, by data/rule_boxes.json
# text: (book, page, pattern, replacement); an empty paragraph goes
TEXT = [
    (EW, 53, r"After his death th while banishing a foul Daemon in the 36 Millennia", "After his death while banishing a foul Daemon in the 36th Millennia"),
    (EW, 54, r"from the planet th Kul late in the 38 Millennia", "from the planet Kul late in the 38th Millennia"), (EW, 55, r"barelyperceptible", "barely-perceptible"), (EW, 73, r"overlysimplistic", "overly-simplistic"),
    (EW, 71, r"^(#+ .*flowers—) ", r"\1"), (EW, 72, r"^(#+ .*kAppellAx—) ", r"\1"),
    *[(EW, p, rf"^{a} (?=[A-Z])", f"**{b}:** ") for p in (71, 72) for a, b in (("obJeCtive", "Objective"), ("requirements", "Requirements"), ("leAd investigAtor", "Lead investigator"))],
    *[(EW, p, rf"^{a} revelAtion— ?{n} investigAtion points ?", f"**{b} Revelation—{n} Investigation points:** ")
      for p, a, b, n in ((71, "first", "First", "300"), (71, "seCond", "Second", "600"), (72, "first", "First", "200"), (72, "seCond", "Second", "400"), (72, "third", "Third", "600"), (72, "fourth", "Fourth", "900"), (72, "fifth", "Fifth", "1,200"))],
    (EO, 67, r"^Example$", ""), (EO, 67, r"^(?=In the course of an investigation, an unknown)", "**Example:** "), (EO, 69, r"^Example$", ""), (EO, 69, r"^(?=With the nest of xenos)", "**Example:** "),
    (EO, 70, r"^Example$", ""), (EO, 70, r"^(?=After twelve more hours)", "**Example:** "), (EO, 72, r"^Exotek (?=Exoteks are)", "#### Exotek\n"),
]
# page: (words, words): repairs that only show once the paragraphs are joined
FIX = {"radical-services": [("of non- Imperial", "of non-Imperial")]}
CAP = re.compile(r"(?:#+ )?Table \d+ ?[–-] ?\d+\b(?!.*[a-z]\.$)")


def repaired(rows, book):
    for b, page, rx, new in TEXT:
        if b == book:
            n = [i for i, (p, x) in enumerate(rows) if p == page and re.search(rx, x)]
            if len(n) != 1:
                raise SystemExit(f"{book} p. {page}: {rx!r} found {len(n)} times")
            rows[n[0]:n[0] + 1] = [(page, y.strip()) for y in re.sub(rx, new, rows[n[0]][1]).split("\n") if y.strip()]
    out = []
    for p, x in rows:
        if RUN_IN.fullmatch(x.lstrip("# ")) and x.startswith("#"):       # one of the same three headings under every object
            x = f"**{x.lstrip('# ').lower().capitalize()}:**"
        elif m := re.match(r"(Hunting for|Using) the Relic (?=[A-Z])", x):
            x = f"**{m[1]} the relic:** {x[m.end():]}"
        out.append((p, x))
    return out


def in_table(x, tables, book, page):
    """A row, a cell or a heading row of a table on this page."""
    w = set(re.findall(r"\w+", x.lower()))
    for k, t in tables.items():
        if k.split()[0] == book and t["page"] == page:
            for _, head, rows in t["parts"]:
                hw = set(re.findall(r"\w+", " ".join([*head, *t.get("printed_head", [])]).lower()))
                if w <= hw or any(w <= set(re.findall(r"\w+", " ".join(r).lower())) or len(bare(x)) > 12 and any(bare(x) in bare(c) for c in r) for r in rows):
                    return True
    return False


def shown(t):
    """The name in front of a colon is bold."""
    return {**t, "parts": [[s, h, [[re.sub(r"^([A-Z][^:]{2,40}):", r"**\1:**", c) for c in r] for r in rows]] for s, h, rows in t["parts"]]}


def section(rows, book, spec, tables, tag, used, left):
    body, seen, parts = [], [], []
    a, first, z, stop = spec
    for p, level, h, xs in stretch(rows, book, a, first, z, stop):
        if parts and h.lower() != "equipment" and (CAP.match(h) or in_table(h, tables, book, p)):
            left.append((book, p, h))
            parts[-1][3].extend(xs)
        else:
            parts.append([p, level, h, list(xs)])
    for n, (p, level, h, xs) in enumerate(parts):
        keep, tabs = [], []
        for q, x in xs:
            if CAP.match(x) or QUOTE.fullmatch(x) or not re.search(r"[A-Za-z]", x) or in_table(x, tables, book, q):
                left.append((book, q, x))
                continue
            keep.append(x)
            seen.append(q)
            tabs += [k for k, s in TABLE_AT.items() if k.split()[0] == book and x.startswith(s)]
        level = 3 if n == 0 or level < 4 else 5 if LOW.fullmatch(h) and book == EW else 4
        body += [f"{'#' * level} {TITLES.get(h) or name_of(h)} ({tag})", ""]
        for x in mended(keep):
            body += [z for y in ([x] if x.startswith("**") else labelled(x)) for z in (y, "")]
        for k in tabs:
            used.append(k)
            seen.append(tables[k]["page"])
            body += table_md(k.split()[1], shown(tables[k]))
    return body, seen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    text = {b: repaired(paragraphs(args.raw_dir, meta[b]), b) for b in BOOKS}
    tables = json.loads((args.manifest.parent / "inquisition_tables.json").read_text())
    today, used, left, pages = datetime.date.today().isoformat(), [], [], {}

    def front(title, slug, kind, src):
        return ["---", f"title: {json.dumps(title)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", "lines: [dh2]",
                f"tags: [rules, inquisition{', index' if kind == 'index' else ''}, line-dh2]", "sources:", *src, "---", "", f"# {title}", ""]
    for slug, (title, _, spec) in SPEC.items():
        body, src = [f"## {LINE_NAMES['dh2']}", ""], []
        for b, *s in spec:
            part, seen = section(text[b], b, s, tables, f"DH2, {BOOK[b]}" if slug in BY_BOOK else "DH2", used, left)
            src += [f'  - "dh2/{b} p{p}"' for p in sorted(set(seen))]
            body += [*part, f"_Source: {source_label({'slug': b, 'line': 'dh2'}, meta)}, p. {min(seen)}–{max(seen)}_", ""]
        body = "\n".join(body)
        for old, new in FIX.get(slug, []):
            if body.count(old) != 1:
                raise SystemExit(f"{slug}: {old!r} found {body.count(old)} times")
            body = body.replace(old, new)
        pages[slug] = [*front(title, slug, "rules", src), f"**See also:** {SEE[slug]}", "", body]
    pages["inquisition-rules"] = [*front("Inquisition Rules", "inquisition-rules", "index",      # creature-categories/ has a page "inquisition"
                                         [f'  - "dh2/{b}"' for b in BOOKS]), "Rules of Dark Heresy (2nd ed.) for the work of the Inquisition.", "",
                            *md(["Page", "Contents", "Source"], [[f"[{t}]({s}.md)", c, ", ".join(dict.fromkeys(BOOK[x[0]] for x in sp))] for s, (t, c, sp) in SPEC.items()])]
    if sorted(used) != sorted(set(tables) - ELSEWHERE):
        raise SystemExit(f"tables without a place, or placed twice: {sorted(set(tables) - ELSEWHERE ^ set(used))} {[k for k in used if used.count(k) > 1]}")
    for s, ls in pages.items():
        t = re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n"
        if args.check:
            print(f"\n## {s} {len(t)} | " + " | ".join(re.findall(r"(?m)^#{2,5} .*", t)))
        else:
            write_page(args.out / "inquisition" / f"{s}.md", t)
    if args.check:
        print("\nLEFT OUT", *(f"{b[4:]} {p} {x[:110]}" for b, p, x in left), sep="\n")
    print(f"{len(pages) - 1} pages on the Inquisition and an index, {len(used)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
