"""build_generators.py -- entities/generators/: the GM's generators of all lines, one page each, and an index (layout approved by the user, docs/GM_TOOLS_LAYOUT.md).

A stretch is (book, page, first heading, page, heading it stops at or None for the end of that page). The text comes from raw/, the tables from data/generator_tables.json (read from the
page images where the text layer is scrambled) or, for The Koronus Bestiary, from raw/ itself. --check DIR writes the pages there and prints what is left out and what looks cut.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_dw_rules import cited, hyphens  # noqa: E402
from build_ow_rules import see_also  # noqa: E402
from build_rules_pages import QUOTE, md, name_of, sq  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import heading_anchor, write_page  # noqa: E402

DH, GK, KB, RG, AL, EO, EI, CA = ("dh1-daemon-hunter", "dh1-game-master-s-kit", "rt-thekoronusbestiary", "rt-thegamemasterskit-sourcebook", "dw-arkoflostsouls", "dh2-enemies-without", "dh2-enemies-within",
                                  "dh1-creatures-anathema")
# page: (title, contents, see also, [stretches])
PAGES = {
    "daemon-generator": ("Daemon Generator", "daemons by type and patron: characteristics, manifestations, gifts, weaknesses (DH1)", "[Daemonhosts](../dark-arts/daemonhosts.md), [Daemon Princes](../corruption-and-mutation/daemon-princes.md)",
                         [(DH, 85, "Daemonic Entity Creation", 98, None)]),
    "xenos-creature-generator": ("Xenos Creature Generator", "sentient xenos races and alien animals (DH1)", "[Flora and Fauna Generator](flora-and-fauna-generator.md), [Primitive Xenos Generator](primitive-xenos-generator.md)",
                                 [(GK, 23, "Creating Your", 29, None)]),
    "flora-and-fauna-generator": ("Flora and Fauna Generator", "plants and beasts of alien worlds, with the list of species traits (RT)", "[Native Species](../world-generator/native-species.md), [Primitive Xenos Generator](primitive-xenos-generator.md), [Xenos Creature Generator](xenos-creature-generator.md)",
                                  [(KB, 127, "Chapter IV: Xenos Generator", 136, "Primitive Xenos Generator"), (KB, 140, "Species Trait Listing", 145, None)]),
    "primitive-xenos-generator": ("Primitive Xenos Generator", "primitive xenos: physiology, communication, social structure (RT)", "[Species traits](flora-and-fauna-generator.md#species-trait-listing), [Inhabitants](../world-generator/inhabitants.md)",
                                  [(KB, 136, "Primitive Xenos Generator", 140, "Species Trait Listing")]),
    "space-hulk-generator": ("Space Hulk Mission Generator", "steps 1–5: scale, objectives, subplots, calamities, encounters (DW)", "[Space Hulk Interiors](space-hulk-interiors.md) (steps 6–11), [Missions](../rules/missions.md)",
                             [(AL, 93, "Chapter IV: Space Hulk Mission Generator", 103, "STEP 6: GENERATE LIFE FORMS")]),
    "space-hulk-interiors": ("Space Hulk Interiors", "steps 6–11: life forms, hulls, architecture, environments, Warp effects, discoveries (DW)", "[Space Hulk Mission Generator](space-hulk-generator.md) (steps 1–5)",
                             [(AL, 103, "STEP 6: GENERATE LIFE FORMS", 117, None)]),
    "quick-star-system-generator": ("Quick Star System Generator", "a star system in four rolls (RT)", "[System Creation](../world-generator/system-creation.md), the full system of the World Generator",
                                    [(RG, 28, "STAR SYSTEM GENERATION", 29, None)]),
    "starship-encounter-generator": ("Starship Encounter Generator", "enemy starships: hull, Components, weapons (RT)", "[Starship Hulls](../starship-hulls/starship-hulls.md), [Starship Components](../starship-components/starship-components.md)",
                                     [(RG, 30, "Adgecsacj", 31, None)]),
    "xenos-remnants": ("Xenos Remnants", "ruins, artefacts, xenobiology, forbidden knowledge, each with a plot seed (DH2)", "[Xenos Relics](../inquisition/xenos-relics.md), [Treasure Generator](../planetside-adventures/treasure-generator.md)", [(EO, 137, "Remnants of the Xenos", 141, None)]),
    "sub-plots": ("Sub-Plots", "reprisal, investigation, acquisition, infiltration and combat sub-plots, twists (DH2)", "[Creating Cults](../inquisition/creating-cults.md), [Exploration and Investigation](../rules/exploration-and-investigation.md)", [(EI, 134, "heresies within heresies", 138, None)]),
    "adversary-upgrades": ("Adversary Upgrades", "random abilities and equipment for a stronger enemy (DH1)", "[Hordes](../rules/hordes.md)", [(CA, 143, "Above Average Adversaries", 144, None)]),
}
ELSEWHERE = [("[World Generator](../world-generator/world-generator.md)", "systems, planets, resources, inhabitants (RT)"), ("[Treasure Generator](../planetside-adventures/treasure-generator.md)", "treasures (RT)"),
             ("[Planetary Encounters](../planetside-adventures/planetary-encounters.md)", "encounters on a planet (RT)"), ("[Creating Cults](../inquisition/creating-cults.md)", "cults (DH2)"), ("[Daemonhosts](../dark-arts/daemonhosts.md)", "daemonhosts (DH1, DH2)")]
# table -> heading it goes under, where the caption of the text layer is not in the right place or is scrambled
UNDER = {"daemon-1": "STAGE ONE: DAEMON TYPE", "daemon-2": "STAGE TWO: GENERATE CHARACTERISTICS", "daemon-3": "STAGE THREE: ALLEGIANCE", "daemon-4": "STAGE FIVE: MANIFESTATIONS", "daemon-5": "STAGE FIVE: MANIFESTATIONS",
         "daemon-6": "STAGE SEVEN: WEAKNESS", "daemon-7": "GIFTS OF THE RUINOUS POWERS", **{f"daemon-{n}": f"GIFTS OF {g}" for g, ns in (("SLAANESH", (8, 9, 10)), ("NURGLE", (11, 12, 13)), ("KHORNE", (14, 15, 16)), ("TZEENTCH", (17, 18, 19))) for n in ns},
         "xenos-1": "chArActeriSticS", "xenos-2": "phySicAl Form And Size", "xenos-3": "phySicAl Form And Size", "xenos-4": "clASSiFicAtion", "xenos-5": "diStinctive FeAtureS",
         "hulk-1": "SCALE, THREAT, AND CREATING MISSIONS", "hulk-2": "STEP 3: DETERMINE SUBPLOTS", "hulk-3": "STEP 4: GENERATE CALAMITIES", "hulk-4": "STEP 5: GENERATE ENCOUNTERS", "hulk-5": "STEP 5: GENERATE ENCOUNTERS",
         "hulk-6": "STEP 6: GENERATE LIFE FORMS", "hulk-7": "STEP 6: GENERATE LIFE FORMS", "hulk-8": "STEP 7: GENERATE HULL TYPES", "hulk-9": "STEP 8: GENERATE ARCHITECTURE & TECHNOLOGY", "hulk-10": "STEP 9: GENERATE ENVIRONMENTS",
         "hulk-11": "STEP 10: GENERATE WARP EFFECTS", "hulk-12": "STEP 11: GENERATE DISCOVERIES", "star-1": "STEP 1: THE STAR", "star-2": "STEP 2: CELESTIAL OBJECTS", "star-3": "STEP 3: INHABITANTS", "star-4": "STEP 4: STELLAR SECRETS",
         "ship-1": "Adgecsacj", "ship-2": "Adgecsacj", "ship-3": "Adgecsacj", "ship-4": "Adgecsacj", "remnants-2": "Select a Remnant Type", **{f"remnants-{n}": "Determine Specific Remnant" for n in (3, 4, 5, 6)},
         "plots-10": "step 1: seleCt threAt type", **{f"plots-{n}": "step 2: determine sub-plot" for n in (11, 12, 13, 14, 15)}, "plots-16": "step 3: Add A twist", "upgrades-1": "Above Average Adversaries", "upgrades-2": "Above Average Adversaries"}
# The Koronus Bestiary: number of the table -> (page, heading) it goes under
KB_UNDER = {1: (128, "FLORA GENERATION TABLES"), 2: (128, "FLORA GENERATION TABLES"), 3: (129, "SPECIES TRAITS"), 4: (132, "FAUNA GENERATION TABLES"), 5: (132, "FAUNA GENERATION TABLES"), 6: (135, "SPECIES TRAITS"), 7: (135, "SPECIES TRAITS"),
            8: (137, "SPECIES TRAITS"), 9: (137, "PHYSIOLOGY"), 10: (137, "PHYSIOLOGY"), 11: (137, "PRIMITIVE XENOS COMMUNICATIONS"), 12: (137, "PRIMITIVE XENOS SOCIAL STRUCTURES")}
PAGE_HEAD = {(KB, 129, "SPECIES TRAITS"): "Flora Species Traits", (KB, 135, "SPECIES TRAITS"): "Fauna Species Traits"}
# paragraph of the text layer that stands in the wrong place -> (book, page, its beginning, heading it belongs under)
MOVE = [(KB, 128, "Like Trap Flora", 127, "COMBATANTS"), (AL, 111, "breached, it provides", 111, "RADIOACTIVE"), (AL, 111, "As noted in the DEATHWATCH Core", 111, "ARMOUR BREACH!")]
# heading of the text layer -> heading of the page ("" = it goes, its text stays with the heading before)
HEAD = {"Adgecsacj": "Adversary Starship Generator", "DtacsYip 8enecatoc A": "", "The meThoD": "The Method", "reating our C Y wn enos O X reatures C U": "", "Creating Your": "Creating Your Own Xenos Creatures", "OwnXenos": "", "Creatures": "", "XENOS GENERATOR": "",
        "Chapter IV: Xenos Generator": "Introduction", "Chapter IV: Space Hulk Mission Generator": "Introduction", "FOUL AURA (SOPORIFIC)/ FOUL AURA (TOXIC)": "Foul Aura (Soporific) / Foul Aura (Toxic)",
        "THERMAL ADAPTATION (COLD)/ THERMAL ADAPTATION (HEAT)": "Thermal Adaptation (Cold) / Thermal Adaptation (Heat)", "FRAGMENTS OF ARCHEOTECH": "Fragment of Archeotech",
        "SUSPECTED STC FRAGMENT": "Suspected STC Fragment", "STEP 1: THE STAR": "Step 1: The Star"}
LEVEL = {"Slaanesh": 3, "Nurgle": 3, "Khorne": 3, "Tzeentch": 3, "GIFTS OF SLAANESH": 4, "GIFTS OF NURGLE": 4, "GIFTS OF KHORNE": 4, "GIFTS OF TZEENTCH": 4, "GIFTS OF THE RUINOUS POWERS": 3}
STATS = "WS BS S T Ag Int Per WP Fel"
LABEL = re.compile(r"(?:^|(?<=[.!?†)] )|(?<=: )|(?<= )(?=(?:Wounds|Armour|Skills|Talents|Traits): ))((?:Skills|Starting Skills|Starting Traits|Traits|Talents|Characteristics|Psy Rating|Weapons|Manifestations|Appearance|Wounds|Armour|Total TB|Movement|(?:Lesser|Herald|Greater)(?: and Herald)? Daemons|Heralds|Stage \w+)): ?(?=\S)")
TEXT = [      # (book, page, pattern, replacement)
    (KB, 127, r"^nnumerable alien", "Innumerable alien"), (KB, 127, r"^(–Imperial Proverb) I$", ""), (AL, 105, r"^roadly speaking", "Broadly speaking"), (AL, 105, r"(M36) B$", r"\1"), (RG, 28, r"orll", "roll"), (RG, 30, r"^GM can quickly", "A GM can quickly"),
    (RG, 30, r"diferent", "different"), (RG, 30, r"Componentsa re", "Components are"), (RG, 30, r"ofspace", "of space"), (RG, 30, r"remainings pace", "remaining space"), (RG, 30, r"aditional, unique Componen\.ts", "additional, unique Components."),
    (RG, 31, r"simplemodifications", "simple modifications"), (RG, 30, r"(Step \d:) ?(?=Roll|If)", r"\1 "), (RG, 30, r"^Table 2–\" NPC.*$", ""), (RG, 30, r"^Table 2–2 NPC.*$", ""), (RG, 31, r"^Table 2–\$: NPC.*$", ""),
    (RG, 31, r"^9 Teleportatrium$", ""), (RG, 28, r'^Table "–": TYe.*$', ""), (RG, 28, r'^Table "–2: .*$', ""), (RG, 29, r'^Table "–\$: .*$', ""), (RG, 29, r'^Table "–4: .*$', ""), (GK, 25, r"^1/2 S\.$", ""), (EI, 137, r"^EXAMPLE$", "**Example:**"),
    (AL, 104, r"^CHAOS SPACE MARINES, CULTISTS, AND RENEGADES ", ""),
]


def clean(rows, book):
    for b, page, rx, new in TEXT:
        if b == book:
            hit = [i for i, (p, x) in enumerate(rows) if p == page and re.search(rx, x)]
            if len(hit) != 1:
                raise SystemExit(f"{book} p. {page}: {rx!r} found {len(hit)} times")
            rows[hit[0]:hit[0] + 1] = [(page, y.strip()) for y in re.sub(rx, new, rows[hit[0]][1]).split("\n")]
    for b, page, start, at, head in MOVE:
        if b == book:
            i = next(i for i, (p, x) in enumerate(rows) if p == page and x.startswith(start))
            row = rows.pop(i)
            h = next(i for i, (p, x) in enumerate(rows) if p == at and x.startswith("#") and x.lstrip("# ") == head)
            rows.insert(next((i for i in range(h + 1, len(rows)) if rows[i][1].startswith("#")), len(rows)), row)
    if book == AL:
        i = next(i for i, (p, x) in enumerate(rows) if p == 104 and x.startswith("The lost and the damned represent"))
        rows.insert(i, (104, "#### CHAOS SPACE MARINES, CULTISTS, AND RENEGADES"))
    if book == KB:                                        # tables in the middle of a paragraph: to the section that uses them
        kept, moved, to = [], {}, None
        for p, x in rows:
            if m := re.match(r"Table 4–(\d+): ", x):
                to = KB_UNDER[int(m[1])] if len(x) < 100 else None
            elif not x.startswith(("|", "Rolls as printed")):
                to = None
            (moved.setdefault(to, []) if to else kept).append((p, x))
        rows, here = [], None
        for p, x in [*kept, (999, "# end")]:
            if x.startswith("#"):
                rows += moved.pop(here, [])
                here = (p, x.lstrip("# "))
            rows.append((p, x))
        rows.pop()
        if moved:
            raise SystemExit(f"tables without a place: {list(moved)}")
    return [(p, x) for p, x in rows if x]


def stretch(rows, book, a, first, z, stop):
    at = next((i for i, (p, x) in enumerate(rows) if p == a and x.startswith("#") and sq(x) == sq(first)), None)
    if at is None:
        raise SystemExit(f"{book} p. {a}: no heading {first!r}")
    out = []
    for i in range(at, len(rows)):
        p, x = rows[i]
        if p > z or stop and p == z and i > at and x.startswith("#") and sq(x) == sq(stop):
            return out
        out.append((p, x))
    return out


def shape(x):
    """run-in labels begin a line, lists become lists (page_io.py)"""
    if x.startswith("|") or "•" in x or x.startswith("**"):
        return [x]
    x = re.sub(r"(?<= )-(?=\d)", "–", x)
    cuts = sorted({m.start() for m in LABEL.finditer(x)} | {m.start() for m in re.finditer(r"(?<= )†+(?=[A-Z])", x)})
    return [LABEL.sub(r"**\1:** ", y, count=1) if LABEL.match(y) else y for y in (x[a:b].strip() for a, b in zip([0, *cuts], [*cuts, len(x)])) if y]


def in_tables(x, words):
    w = re.findall(r"[a-z0-9]{2,}", x.lower())
    return bool(w) and sum(y in words for y in w) >= 0.93 * len(w)


def page_body(stretches, raw, tables, meta, used, left):
    body, src = [], []
    for book, a, first, z, stop in stretches:
        rows = stretch(raw[book], book, a, first, z, stop)
        blocks, stats = [], False                         # [heading as in the raw text, level, [(page, paragraph)]]
        for p, x in rows:
            if x.startswith("#"):
                h = x.lstrip("# ")
                if h == STATS or re.match(r"Roll Result$|TABLE \d", h):
                    stats = h == STATS
                    continue
                if HEAD.get(h) == "" or re.match(r"Table \d", h) or p in (92, 94, 96, 98) and book == DH:
                    continue
                blocks.append([h, LEVEL.get(h, 2 if len(x) - len(x.lstrip("#")) < 3 else 3), []])
                continue
            if stats:
                v = x.replace("––", "—").split()
                if len(v) != 9:
                    raise SystemExit(f"{book} p. {p}: no profile: {x}")
                x, stats = "| " + " | ".join(STATS.split()) + " | ⏎|" + "---|" * 9 + " ⏎| " + " | ".join(v) + " |", False
            blocks[-1][2].append((p, x))
        mine = {k: t for k, t in tables.items() if t["book"] == book and a <= t["page"] <= z}
        words = {}
        for t in mine.values():
            for p in (t["page"], t["page"] - 1):
                words.setdefault(p, set()).update(re.findall(r"[a-z0-9]{2,}", " ".join([t["title"], *t["head"], *(c for r in t["rows"] for c in r)]).lower().replace("<br>", " ")))
        seen = set()
        for h, level, xs in blocks:
            keep = []
            for p, x in xs:
                grid = x.startswith("|")
                if m := re.match(r"Table (\d+)[–-](\d+)\b", x):
                    if len(x) < 100:
                        if book == KB:
                            keep.append((p, f"**{x}**"))
                        continue
                    del m
                if not grid and (QUOTE.fullmatch(x) or re.match(r"[–—] ?[A-Z]", x) and len(x) < 160 or len(x) < 5 or re.fullmatch(r"[\d\s–\-+*()$!\"]+", x)
                                 or book == DH and p in (92, 94, 96, 98) or book != KB and in_tables(x, words.get(p, set()))):
                    left.append((book, p, x))
                    continue
                keep.append((p, x))
                seen.add(p)
            text = mended([x for _, x in keep if not x.startswith(("|", "**Table"))]) if not any(x.startswith("|") for _, x in keep) else None
            if text is None:                              # tables keep their place between the paragraphs
                text, run = [], []
                for _, x in keep:
                    if x.startswith(("|", "**Table")):
                        text += [*mended(run), x]
                        run = []
                    else:
                        run.append(x)
                text += mended(run)
            title = next((PAGE_HEAD[k] for k in ((book, p, h) for p, _ in xs) if k in PAGE_HEAD), HEAD.get(h) or name_of(h))
            tabs = [k for k in mine if sq(UNDER[k]) == sq(h)]
            if not text and not tabs and level > 2:
                continue
            body += [f"{'#' * level} {title}", ""]
            for x in text:
                for y in shape(hyphens(x)):
                    body += [re.sub(r"\s*⏎\s*", "\n", re.sub(r"\| \|(?=[-\s]*-{3}|\s\d)", "|\n|", y)) if y.startswith("|") else y, ""]
            for k in tabs:
                t = mine[k]
                used.add(k)
                seen.add(t["page"])
                body += [f"**{t['title']}**", "", *md(t["head"], t["rows"]), *([t["note"], ""] if "note" in t else [])]
        body += [cited(book, sorted(seen), meta, book.split("-")[0]), ""]
        src += [f'  - "{book.split("-")[0]}/{book} p{p}"' for p in sorted(seen)]
    return body, src


def table_links(text):
    """'Table 4–6: Enemy Types on page 102' -> a link to the section the table stands in, on this page"""
    where, head = {}, ""
    for line in text.split("\n"):
        if m := re.match(r"#+ (.+)", line):
            head = m[1]
        elif m := re.match(r"\*\*Table (\d+–\d+)", line):
            where.setdefault(m[1], heading_anchor(head))
    rx = re.compile(r"\b[Tt]able (?:Table )?(\d+)[–-](\d+)\b")
    return "\n".join(x if x.startswith(("#", "**Table")) else rx.sub(lambda m: f"[Table {m[1]}–{m[2]}](#{where[f'{m[1]}–{m[2]}']})" if f"{m[1]}–{m[2]}" in where else m[0], x) for x in text.split("\n"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", type=Path)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    tables = json.loads((args.manifest.parent / "generator_tables.json").read_text())
    raw = {b: clean(paragraphs(args.raw_dir, meta[b]), b) for b in {s[0] for p in PAGES.values() for s in p[3]}}
    today, used, left, pages = datetime.date.today().isoformat(), set(), [], {}

    def front(title, slug, kind, lines, src):
        return ["---", f"title: {json.dumps(title)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", f"tags: [rules, generators, gm, {', '.join(f'line-{x}' for x in lines)}]",
                "sources:", *dict.fromkeys(src), "---", "", f"# {title}", ""]
    for slug, (title, _, see, stretches) in PAGES.items():
        body, src = page_body(stretches, raw, tables, meta, used, left)
        line = stretches[0][0].split("-")[0]
        pages[slug] = table_links("\n".join([*front(title, slug, "rules", [line], src), f"**See also:** {see}", "", *body]))
    if gone := set(tables) - used:
        raise SystemExit(f"tables without a place: {sorted(gone)}")
    lines = [x for x in ("dh1", "rt", "dw", "dh2") if any(s[0].startswith(x) for p in PAGES.values() for s in p[3])]
    pages["generators"] = "\n".join([*front("Generators", "generators", "index", lines, [f'  - "{s[0].split("-")[0]}/{s[0]}"' for p in PAGES.values() for s in p[3]]), "Tools for the Game Master: random tables and step-by-step methods.", "",
                                     *md(["Page", "Contents"], [[f"[{t}]({s}.md)", c] for s, (t, c, _, _) in PAGES.items()]), "## Generators in other sections", "", *md(["Page", "Contents"], [list(x) for x in ELSEWHERE])])
    out = args.check or args.out / "generators"
    out.mkdir(parents=True, exist_ok=True)
    for slug, t in pages.items():
        t = re.sub(r"\n{3,}", "\n\n", t).rstrip() + "\n"
        if args.check:
            (out / f"{slug}.md").write_text(t)
        else:
            write_page(out / f"{slug}.md", t)
    if args.check:
        (out / "left_out.txt").write_text("".join(f"{b} {p} {x}\n" for b, p, x in left))
        print("\nLOOKS CUT", *(f"{s}: {x[:70]} … {x[-60:]}" for s, t in pages.items() for x in t.split("---\n", 2)[2].split("\n\n") if not x.startswith(("#", "|", "_", "**", "- ", "•", "[")) and (x[0].islower() or not re.search(r"[.!?:”)…]$", x))), sep="\n")
    else:
        see_also(args.out / "world-generator/system-creation.md", ["[Quick Star System Generator](../generators/quick-star-system-generator.md)"])
        see_also(args.out / "world-generator/native-species.md", ["[Flora and Fauna Generator](../generators/flora-and-fauna-generator.md)"])
        see_also(args.out / "rules/missions.md", ["[Space Hulk Mission Generator](../generators/space-hulk-generator.md)"])
    print(f"{len(PAGES)} generators and an index, {len(used)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
