"""build_traitor_legions.py -- DW The Traitor Legions (fan): playing a Traitor Marine with the Deathwatch rules.

Writes entities/chapters/ (one page per Legion: benefits, advances, Primarch's Curse), entities/mode-abilities/ (Solo and Squad
Mode, one page per Legion) and entities/character-creation/traitor-marines-dw.md; adds the Legions to the index of the Chapters and
to the page on insanity. The advance tables are images in the book: data/traitor_legions.json. Weapons, powers and the Talent come
from the general builders. The histories (p. 33-58) are left out on purpose, as for the Chapters. Runs after build_chapter_pages.py.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_career_pages import Talents, advance_table  # noqa: E402
from build_chapter_pages import anchor, levels  # noqa: E402
from build_item_pages import slugify, source_label  # noqa: E402
from page_io import write_page  # noqa: E402

FIX = [("fastmoving", "fast-moving"), ("non- Night", "non-Night"), ("Sorceror", "Sorcerer"), ("Reknown", "Renown"), ("exceding", "exceeding"), ("Legionnaires may additional", "Legionnaires may gain additional"),
       ("Traitor Legions is has the", "Traitor Legions has the"), ("have an Legion", "have a Legion"), ("drawbacks in regards to demons", "drawbacks in regards to daemons")]
ABILITY = re.compile(r"(Solo Mode|Squad Attack Pattern|(?:Squad|Chapter) Defensive (?:Pattern|Stance))(?: Ability)?: (.+?) (?:Type: (\w+) )?(?:Action: ([\w ]+?) )?"
                     r"(?:Cost: (\d+) Sustained: (Yes|No)|Required Rank: (\d)) Effects?:\s*")
# Specialization of the book -> Deathwatch Speciality
SPECIALITIES = {"Chirurgeon": "Apothecary", "Raptor": "Assault Marine", "Havoc": "Devastator", "Sorcerer": "Librarian", "Traitor Marine": "Tactical Marine", "Warpsmith": "Techmarine"}


def spaced(xs):
    return [z for x in xs for z in (x, "")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    data = json.loads((args.manifest.parent / "traitor_legions.json").read_text())
    book, today = data["book"], datetime.date.today().isoformat()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    label, talents = source_label({"slug": book, "line": "dw"}, meta), Talents(args.out)
    md = (args.raw_dir / "dw" / book / f"{book}-full.md").read_text()
    pages = {}
    for p, body in re.findall(r"(?s)<!-- page (\d+) -->(.*?)(?=<!-- page \d+ -->|\Z)", md):
        xs = []
        for x in (y.strip() for y in body.split("\n\n")):
            if not x or x.startswith("#"):
                continue
            x = x.removeprefix("● ")
            # a sentence that goes on in the next column; an entry with a label of its own ("Specialization: ...") is a new one
            cont = xs and not re.search(r"[.!?:”)]$", xs[-1]) and not re.match(r"[A-Z][\w /-]{2,50}:", x)
            if cont:
                xs[-1] += " " + x
            else:
                xs.append(x)
        for a, b in FIX:
            xs = [x.replace(a, b) for x in xs]
        pages[int(p)] = xs

    def cite(*ps):
        return f"_Source: {label}, p. {', '.join(map(str, ps))} (fan)_"

    def one(page, start):
        got = [x for x in pages[page] if x.startswith(start)]
        if len(got) != 1:
            raise SystemExit(f"p. {page}: {start!r} found {len(got)} times")
        return got[0]

    def write(folder, slug, title, kind, tags, ps, body):
        head = ["---", f"title: {json.dumps(title, ensure_ascii=False)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", "lines: [dw]",
                f"tags: [{', '.join(tags)}, line-dw, fan-made]", "authority: fan", "sources:", *(f'  - "dw/{book} p{p}"' for p in ps), "---", "", f"# {title}", "",
                f"> **Fan-made:** this is not from an official rulebook. It appears only in {label}.", ""]
        write_page(args.out / folder / f"{slug}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(head + body)).rstrip() + "\n")

    creation, index, curses = "../character-creation/traitor-marines-dw.md", [], []
    for g in data["legions"]:
        name, slug = g["name"], slugify(g["name"])
        shown = name.replace("'", "’")
        title = f"{name} Solo and Squad Mode Abilities (DW)"
        modes = slugify(title)

        # Solo and Squad Mode
        found = []
        for x in pages[g["modes"]]:
            m = ABILITY.match(x)
            if m:
                found.append([m, [x[m.end():]] if x[m.end():] else []])
            elif found:
                found[-1][1].append(x)
        if [bool(m[7]) for m, _ in found] != [True, False, False]:
            raise SystemExit(f"{name}: abilities read: {[m[2] for m, _ in found]}")
        out = [f"Special to Traitor Marines of the [{shown}](../chapters/{slug}.md). The abilities open to every Chapter are on [Codex](codex-solo-and-squad-mode-abilities-dw.md).", ""]
        solo = found[0][0]
        out += ["## Solo Mode", "", "| Ability | Type | Required Rank |", "|---|---|---|", f"| {solo[2]} | {solo[3] or solo[4] or '—'} | {solo[7]} |", ""]
        for i, (m, xs) in enumerate(found):
            if i == 1:
                out += ["## Squad Mode", "", "| Ability | Kind | Action | Cohesion cost | Sustained |", "|---|---|---|---|---|",
                        *(f"| {n[2]} | {'Attack Pattern' if 'Attack' in n[1] else 'Defensive Stance'} | {n[4]} | {n[5]} | {n[6]} |" for n, _ in found[1:]), ""]
            parts = re.split(r"\s*\bImprovements?:\s*", "\n".join(xs))
            if len(parts) != 2 or not all(y.strip() for y in parts):
                raise SystemExit(f"{name}, {m[2]}: {len(parts) - 1} times 'Improvement'")
            better = [y.strip() for y in parts[1].split("\n") if y.strip()]
            out += [f"### {m[2]}", "", *spaced(y.strip() for y in parts[0].split("\n") if y.strip()), "**Improvement:**", "", *(f"- {y}" for y in better), "", cite(g["modes"]), ""]
        write("mode-abilities", modes, title, "mode-abilities", ["solo-mode", "squad-mode", "traitor-legion"], [g["modes"]], out)

        # the Legion
        rows = []
        for skill, *costs in g["ranks"]:
            for n, c in enumerate(costs):
                rows.append({"Advance": skill + ("", " +10", " +20")[n], "Cost": str(c), "Type": "Skill", "Prerequisites": ("", skill, skill + " +10")[n]})
        rows += [{"Advance": a, "Cost": f"{int(c):,}" if c.isdigit() else c, "Type": k, "Prerequisites": "" if q == "-" else q} for a, c, k, q in g["rows"]]
        gain = re.sub(r"[^,]+$", lambda m: " " + talents.link(m[0].strip(), name), re.sub(r"\([^)]*\)", lambda m: m[0].replace(",", ";"), g["start"])).replace("; ", ", ")
        page, curse = g["curse"]
        text = one(page, f"{shown}: {curse} Level 1").split(f"{curse} ", 1)[1]
        full = f"Primarch’s Curse: {curse}"
        body = [f"**See also:** [Creating a Traitor Marine]({creation}), [Solo and Squad Mode abilities](../mode-abilities/{modes}.md)", "",
                "## Characters of the Legion", "", f"**Starting abilities:** {gain}", "", cite(g["page"]), "",
                "## Advances", "", f"For Traitor Marines of this Legion, whatever their Speciality. See also the [Space Marine and Deathwatch advances](../careers/space-marine-advances-dw.md), with the [changes for Traitor Marines]({creation}#advances).", "",
                *advance_table({"rows": rows}, talents, name), "", cite(g["page"]), ""]
        used = [g["page"], page]
        if name == "Thousand Sons":
            body += ["**Psy Rating (+1):** " + one(53, "Special Ability: Psy Rating +1").split("+1 ", 1)[1], "", "**Psychic Technique (x2)** (called Psychic Power (x2) in the text): " + one(53, "Special Talent: Psychic Power (x2)").split("(x2) ", 1)[1], "", cite(53), ""]
            used.append(53)
        body += [f"## {full}", "", "When it sets in is described under [Primarch’s Curse](../corruption-and-mutation/insanity.md#primarchs-curse).", "", *spaced(levels([text])), cite(page)]
        write("chapters", slug, name, "chapter", ["traitor-legion"], sorted(used), body)
        index.append(f"| [{name}]({slug}.md) | {gain} | {curse} | {label}, p. {g['page']} (fan) |")
        curses.append(f"| {name} | [{curse}](../chapters/{slug}.md#{anchor(full)}) |")

    # creating a Traitor Marine
    body = ["How to make a Chaos Space Marine with the rules of Deathwatch. Everything not named here works as described under [Character Creation (DW)](character-creation-dw.md). For Chaos Space Marines in Black Crusade, see [Character Creation (BC)](character-creation-bc.md).", "",
            "## Steps", ""]
    for start, title in (("1. Generate Characteristics", ""), ("2. Select Traitor Legion", ""), ("3. Select Specialty", ""), ("4. Wounds, Fate, and Starting Experience", ""), ("5. Giving Characters Life", "")):
        body += [f"**{start}:** {one(32, start)[len(start):].strip()}", ""]
    body += [cite(32), "", "## Traitor Legions", "", "| Legion | Starting abilities | Primarch’s Curse |", "|---|---|---|", *(re.sub(r"\]\(([\w-]+\.md)\)", r"](../chapters/\1)", x.rsplit(" | ", 1)[0], count=1) + " |" for x in index), "",
             "## Starting Skills, Talents and Traits", "", one(60, "Every member of the Traitor Legions"), ""]
    for start in ("Starting Skills:", "Starting Talents:", "Starting Traits:", "Hypno Conditioning", "Crusade Training", "Space Marine Implants Game Rules"):
        body += [f"**{start.rstrip(':')}:** {one(60, start)[len(start):].strip()}", ""]
    body += [cite(60), "", "## Specialities and Starting Gear", "", one(61, "Selecting a Specialization"), "", "| Specialization | Skills, abilities and advances of | Starting gear |", "|---|---|---|"]
    for n, as_ in SPECIALITIES.items():
        m = re.match(rf"Specialization: {n} Starting Skills/Abilities: As {as_} Advancements: As {as_} Starting Gear: (.*?) Quick Reference: ", one(61, f"Specialization: {n} "))
        target = args.out / "careers" / f"{slugify({'Devastator': 'Devastator Marine'}.get(as_, as_))}-dw.md"
        if not m or not target.exists():
            raise SystemExit(f"Specialization not read, or no page: {n} / {target}")
        body.append(f"| {n} | [{as_}](../careers/{target.name}) | {m[1]} |")
    body += ["", cite(61), "", "## Advances", "", one(62, "Beyond specializations"), ""]
    for start in ("General Space Marine Advance Changes:", "Deathwatch Advance Changes:"):
        body += [f"**{start.rstrip(':')}:** {one(62, start)[len(start):].strip()}", ""]
    body += ["The advances of each Legion are on its page.", "", "## Other Rules", ""]
    for start in ("Gear:", "Renown and Requisition", "Squad Mode and Solo Mode", "Alternate Ranks"):
        body += [f"**{start.rstrip(':')}:** {one(62, start)[len(start):].strip()}", ""]
    body += [cite(62)]
    write("character-creation", "traitor-marines-dw", "Traitor Marines (DW)", "rules", ["rules", "character-creation", "traitor-legion"], [32, 60, 61, 62], body)

    # links from the official pages
    path = args.out / "chapters" / "chapters.md"
    x = path.read_text()
    block = "\n".join(["## Traitor Legions (fan-made)", "", f"For playing a Chaos Space Marine with the Deathwatch rules; see [Traitor Marines (DW)]({creation}).", "", "| Legion | Starting abilities | Primarch’s Curse | Source |", "|---|---|---|---|", *index, "", ""])
    if x.count("## Other Chapters\n") != 1:
        raise SystemExit("chapters.md: no 'Other Chapters'")
    x = x.replace("## Other Chapters\n", block + "## Other Chapters\n").replace("\n---\n\n# ", f'\n  - "dw/{book}"\n---\n\n# ', 1)
    write_page(path, x)
    path = args.out / "corruption-and-mutation" / "insanity.md"
    x = path.read_text()
    m = re.search(r"The Curse of each Chapter is on its page:\n\n(?:\|.*\n)+", x)
    if not m:
        raise SystemExit("insanity.md: table of Curses not found")
    if "Traitor Legions (fan-made)" not in x:
        add = "\n".join(["", f"The Traitor Legions (fan-made, {label}) have Curses too:", "", "| Legion | Primarch’s Curse |", "|---|---|", *curses, ""])
        write_page(path, x[:m.end()] + add + x[m.end():])
    path = args.out / "character-creation" / "character-creation-dw.md"
    x = path.read_text()
    if "traitor-marines-dw.md" not in x:
        x, n = re.subn(r"(?m)^(See also: .*?)\.?$", r"\1, [Traitor Marines (DW)](traitor-marines-dw.md) (fan-made).", x, count=1)
        if n != 1:
            raise SystemExit("character-creation-dw.md: no 'See also'")
        write_page(path, x)
    path = args.out / "character-creation" / "character-creation.md"
    x = path.read_text()
    if "traitor-marines-dw.md" not in x:
        x, n = re.subn(r"(\[Chapter Creation\]\(chapter-creation-dw\.md\))", r"\1, [Traitor Marines](traitor-marines-dw.md) (fan-made)", x, count=1)
        if n != 1:
            raise SystemExit("character-creation.md: no link to Chapter Creation")
        write_page(path, x)
    if talents.missing:
        print("no page for:", ", ".join(sorted(talents.missing)))
    print(f"{len(index)} Traitor Legions, {len(index)} mode pages, 1 page on character creation")
    return 0


if __name__ == "__main__":
    sys.exit(main())
