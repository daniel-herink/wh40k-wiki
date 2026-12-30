"""build_gm_additions.py -- the additions of the GM tools to pages of other scripts (docs/PLAN.md, GM tools); runs after those, build_campaigns.py included.

Uses the parts of build_armoury_rules.py: (heading, [(book, page, first words of a paragraph) or T(table)]). The treasures of Hostile Acquisitions come in through data/items_without_table.json.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_armoury_rules import Books, T, sources  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_dh1_rules import add  # noqa: E402
from build_rt_rules import PAGE_END as END  # noqa: E402
from build_rt_rules import with_sources  # noqa: E402
from page_io import write_page  # noqa: E402

DH, EB, EO, AA, D2 = "dh1-daemon-hunter", "dh2-enemies-beyond", "dh2-enemies-without", "dw-achilusassault", "dh2-core-rulebook"
SAMPLES = ["Bone Ague", "Creeping Buboes", "Eye Rot", "Ochre Pox", "Grey Fever", "The Shakes"]      # in the order of the page
# (page, in front of, heading, line, level of the headings, tag, parts)
ADD = [
    ("gear/diseases", END, "## Diseases and Infections (DH1)", "dh1", 3, "DH1", [
        ("", [(DH, 100, "The galaxy is filled")]), ("Characteristics of a Disease", [(DH, 100, "Virulence Rating: This is")]), ("Initial Infection", [(DH, 100, "This is the initial point")]),
        ("Stage One", [(DH, 100, "After the incubation period")]), ("Stage Two", [(DH, 100, "The character makes another")]), ("Stage Three", [(DH, 100, "The character makes a final")]),
        ("Medicae and Contagion", [(DH, 100, "A character may attempt a")]), ("Sample Diseases", [T("diseases")])]),
    ("dark-arts/true-names-and-sacred-numbers", END, "### Daemonic Names (DH2)", "dh2", 4, "DH2", [("", [(EB, 135, "Daemons may adopt a variety"), (EB, 135, "Table 3–1: Daemonic Names on"), T("names")])]),
    ("dark-arts/true-names-and-sacred-numbers", END, "### Sacred Numbers (DH2)", "dh2", 4, "DH2", [
        ("", [(EB, 136, "Each of the four Chaos Gods")]), ("Khorne", [(EB, 136, "Sacred Number: 8")]), ("Tzeentch", [(EB, 136, "Sacred Number: 9"), (EB, 136, "can re-roll one of the dice")]), ("Nurgle", [(EB, 136, "Sacred Number: 7")]),
        ("Slaanesh", [(EB, 136, "Sacred Number: 6")])]),
    ("corruption-and-mutation/daemon-princes", r"\n### Creating a Daemon Prince\n", "### Born of a Mortal Soul (DH2)", "dh2", 4, "", [("", [(EB, 129, "Alone among the endless"), (EB, 129, "Foes of a Daemon Prince"), (EB, 129, "• As a mortal")])]),
    ("campaigns/nemeses", END, "### Returning Daemons (DH2)", "dh2", 4, "", [("", [(D2, 418, "As immortal creatures")])]),
    ("navigators/warp-routes", END, "## Warp Routes of the Askellon Sector (DH2)", "dh2", 3, "DH2", [
        ("", [(EO, 134, "Travelling between different"), (EO, 134, "Within the Askellon Sector"), (EO, 134, "When the Acolytes are travelling"), T("routes")]),
        ("Planning a Voyage", [(EO, 135, "When the Acolytes travel to"), (EO, 135, "To help plot"), (EO, 135, "The GM should feel free"), (EO, 135, "Of special note")]),
        ("Travel Within a System", [(EO, 136, "Travel though realspace"), (EO, 136, "While usually not as")])]),
    ("psychic-rules/psychic-phenomena", r"\n### Psychic Phenomena Table \(DW\)\n", "### Psykers and the Hadex Anomaly (DW)", "dw", 4, "", [("", [(AA, 84, "The radiance of the Hadex")])]),
    ("rules/support-assets", END, "### Seeing Through the Eyes of Wrath (DW)", "dw", 4, "", [("", [(AA, 107, "A Deathwatch Techmarine PC"), T("eyes")])]),
]
LABELS = re.compile(r"(?:^|(?<=[.!?)] ))(Virulence Rating|Incubation Period|Characteristic Damage|Time Distortions|Resisting the Lamentation Wave|Sacred Number): ")


def disease_rows(text):
    """the six samples: name, then a paragraph of labels; the names stand at the end of the paragraph before"""
    rows = re.findall(r"Virulence Rating: (\d) Incubation Period: (.+?) Characteristic Damage: (.+?) Effect: (.+?\.)(?= [\w ]+$|$)", text, flags=re.M)
    if len(rows) != len(SAMPLES):
        raise SystemExit(f"sample diseases: {len(rows)}")
    return [[f"**{n}**", *r] for n, r in zip(SAMPLES, rows)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    rows = {b: paragraphs(args.raw_dir, meta[b]) for b in (DH, EB)}
    page = [x for p, x in rows[DH] if p == 100]
    names = [m.groups() for p, x in rows[EB] if p == 136 and (m := re.match(r"(\d\d–\d\d) (-\S+) (-\S+) (-\S+) (-\S+)$", x))]
    if len(names) != 20:
        raise SystemExit(f"daemonic names: {len(names)} rows")
    tables = {
        "diseases": {"head": ["Disease", "Virulence", "Incubation", "Characteristic Damage", "Effect"], "rows": disease_rows("\n".join(page))},
        "names": {"title": "Table 3–1: Daemonic Names", "page": 136, "head": ["1d100 Roll", "Khorne Daemons", "Tzeentch Daemons", "Nurgle Daemons", "Slaanesh Daemons"], "rows": [list(r) for r in names]},
        "routes": {"title": "Table 3–1: Expected Warp Route Durations", "head": ["Destination", "Grand Processional", "Tributary Path", "Lesser Route", "Uncharted"], "rows": [
            ["A nearby system", "2–3 days", "7–15 days", "10–15 days", "1d10 days"], ["Within same sub-sector", "5–10 days", "20–30 days", "15–30 days", "3d10 days"],
            ["Within nearby sub-sector", "15–25 days", "1–2 months", "2–3 months", "1d5 months"], ["The far side of the sector", "30–40 days", "2–4 months", "4–7 months", "2d5 months"]]},
        "eyes": {"head": ["Degrees of Success", "Result"], "rows": [
            ["1", "The Techmarine is able to access the local nodes, gaining spy-logs of all individuals that work or pass through the immediate locale."],
            ["2", "The Techmarine finds details of all individuals within a district of a city, or within a region if he is searching within a sparsely populated area."],
            ["3 or more", "The Techmarine gains access to the entire planetary network, and can see through any spy-lens and access any archival data core."]]},
    }
    books = Books(args.raw_dir, meta, tables)
    # run-in headings in small capitals at the end of a paragraph go
    heads = r" (?:Disease aND iNfecTioN characTerisTics|INITIAL INFECTION|sTaGe (?:oNe|Two|Three)|meDicae aND coNTaGioN)$"
    books.rows[DH] = [(p, re.sub(heads, "", x).replace("Characterstic", "Characteristic").replace("cumulative -10", "cumulative –10") if p == 100 else x) for p, x in rows[DH]]
    for slug, front_of, head, line, base, tag, spec in ADD:
        body, src = books.parts(spec, base, tag)
        block = [head, ""]
        for x in body:
            cuts = [m.start() for m in LABELS.finditer(x)] if not x.startswith(("|", "•", "#", "**")) else []
            block += [z for a, b in zip([0, *cuts], [*cuts, len(x)]) if x[a:b].strip() for z in (LABELS.sub(r"**\1:** ", x[a:b].strip(), count=1), "")] if cuts else [x]
        while not block[-1]:
            block.pop()
        path = args.out / f"{slug}.md"
        with_sources(path, sources(src), line)
        add(path, None, front_of, block)
    path = args.out / "gear/diseases.md"                  # the samples in the list at the top
    t = path.read_text()
    m = re.search(r"(\| Item \| Lines \|\n\|---\|---\|\n)((?:\|.*\n)+)", t)
    index = {x for x in m[2].splitlines()} | {f"| [{n}](#sample-diseases-dh1) | DH1 |" for n in SAMPLES}
    write_page(path, t.replace(m[2], "\n".join(sorted(index, key=lambda x: x.lower())) + "\n"))
    path = args.out / "navigators/warp-routes.md"         # no longer about the Koronus Expanse alone
    write_page(path, path.read_text().replace('title: "Warp Routes of the Koronus Expanse"', 'title: "Warp Routes"').replace("\n# Warp Routes of the Koronus Expanse\n", "\n# Warp Routes\n"))
    print(f"{len(ADD)} additions of the GM tools, {len(books.used)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
