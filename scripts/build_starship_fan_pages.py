"""build_starship_fan_pages.py -- fan-made starship Components, attack craft and rules, on pages of their own, never mixed with official numbers.

entities/starship-components/fan-made-components.md (Fear and Loathing, The Fringe Is Yours, Eldar Character Guide) and
entities/starship-rules/fan-made-starship-rules.md (Eldar ship construction, abilities by race, custom ships). Run after build_starship_pages.py and
build_starship_rules.py: it adds a link to the index of each folder. Stops if a word of the source is on neither page.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import slugify, source_label  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import heading_anchor, write_page  # noqa: E402

FL, FR, EG = BOOKS = ["rt-fear-and-loathing-1-5-2", "rt-the-fringe-is-yours", "rt-eldar-character-guide"]
KEYS = ["Power", "Space", "SP", "Str", "Dam", "Crit", "Range", "Speed", "Terminal Pen", "Cap", "Availability"]
HEADS = ["Power", "Space", "SP", "Strength", "Damage", "Crit Rating", "Range", "Speed", "Terminal Penetration", "Capacity", "Availability"]
PAIR = r"(Power|Space|SP|Str|Dam|Crit|Range|Speed|Terminal Pen|Cap|Availability): ((?:Extremely|Very) Rare|Near Unique|\S+)"
KIND = r"(?:Macrobattery|Macrocannon|Lance|Torpedo Tubes|Nova Cannon|Supplemental)(?: \(Broadside\))?"
RUN = re.compile(r"(?:Ships: (?P<ships>[^:]+?)\.? )?(?P<run>(?:" + PAIR.replace("(Power", "(?:Power").replace("((?:Ex", "(?:(?:Ex") + r"(?: |$)){2,})")
CRAFT = re.compile(r"([A-Z][A-Z ]+?) Craft Rating: (\S+) Speed: (\d+) Squad Size: (\d+) Class: (Fighter|Bomber|Assault Boat) Availability: (Extremely Rare|Very Rare|Near Unique|Rare)(?: (.+))?$")
NEW = re.compile(r"(?<=[.!)]) (?=[A-Z][^.:;()|]{2,40}: )|(?<=SP: \+\d) (?=[A-Z])|(?<=slot) (?=Quantum Shielding: )|(?<=Rating) (?=(?:Defensive Holofield|Gone with the Blastwave): )|(?<=Protocols) (?=Dynastic Fury: )|(?<=\.) (?=War in Heaven Protocols$)")
LABEL = re.compile(r"^([A-Z][^.:;()|]{1,45}):(?= )")
BARE = {"Quantum Shield Projector I (Raiders)", "Quantum Shield Projector II (Cruisers, Light Cruisers)", "Gravitic Launcher I (Frigates)", "Gravitic Launcher II (Cruisers, Light Cruisers)", "Plasma Torpedo", "Sonic Torpedo"}
VERSION = re.compile("|".join(re.escape(b) for b in sorted(BARE, key=len, reverse=True)))


def name_of(s):
    s = re.sub(r"[A-Za-z’']+", lambda m: m[0][0].upper() + m[0][1:].lower(), s)
    return re.sub(r"\bZfr\b", "ZFR", re.sub(r"\b(Of)\b", "of", s))


def row(xs):
    return "| " + " | ".join(xs) + " |"


def table(head, rows):
    return [row(head), "|" + "---|" * len(head), *(row(r) for r in rows), ""]


def lined(x):
    return [LABEL.sub(r"**\1:**", y) for y in NEW.split(x) if y]


def parts(rows, book):
    """[{group, name, pages, text, stats: [(version, ships, {key: value})]}], [attack craft]"""
    out, craft, group, on = [], [], None, book == FR
    for p, x in rows:
        if book == FR and not 155 <= p <= 157 or book == FL and not 108 <= p <= 120:
            continue
        if x.startswith("## ") or x.startswith("### ") and "SHIP COMPONENTS" not in x:
            on = book == FR
            if book == FR:
                out.append(dict(group="The Fringe Is Yours", name="", pages=[p], text=[], stats=[]))
            continue
        if "SHIP COMPONENTS" in x:
            on, group = True, "Tau" if p < 111 else "Eldar" if p < 116 else "Necron"
            out.append(dict(group=group, name="", pages=[p], text=[], stats=[]))
            continue
        if not on:
            continue
        if m := CRAFT.match(x):
            craft.append((group, p, name_of(m[1]), *m.groups()[1:]))
            continue
        if x.startswith("#### ") or re.fullmatch(r"[A-Z][A-Z -]+", x):
            out.append(dict(group=group or "The Fringe Is Yours", name=name_of(x.lstrip("# ")), pages=[p], text=[], stats=[]))
            continue
        out[-1]["pages"].append(p)
        out[-1]["text"].append(x)
    for c in out:
        text, version = [], ""
        for x in mended([x for x in c["text"]]):
            at = 0
            for m in RUN.finditer(x):
                before, last = x[at:m.start()].strip(), version if at else ""
                if not before and text and (v := VERSION.search(text[-1])) and v.end() == len(text[-1]):      # the name stands in the paragraph before
                    before, last = text.pop(), ""
                if v := list(VERSION.finditer(before)):
                    version, before = v[-1][0], (before[:v[-1].start()] + before[v[-1].end():]).strip()
                c["stats"].append((version, m["ships"] or "–", dict(re.findall(PAIR, m["run"]))))
                at = m.end()
                if before:
                    text.append(f"{last}: {before}" if last else before)
            if x[at:].strip():
                text.append(x[at:].strip() if not (at and version) or VERSION.fullmatch(x[at:].strip()) or x[at:].strip().startswith("Torpedo Availability") else f"{version}: {x[at:].strip()}")
        c["type"], c["text"] = "–", []
        for x in text:                                       # the type of the Component stands unmarked before or behind its rules
            for rx in (rf"(?:^|(?<=[.!] ))({KIND}) (?=[A-Z][A-Za-z ]+: )", rf"(?:^|(?<=[.!] )|(?<=Fire )|(?<=Deflagrate ))({KIND})$"):
                if m := re.search(rx, x):
                    c["type"], x = m[1], (x[:m.start()] + x[m.end():]).strip()
            c["text"] += [x] if x else []
    return out, craft


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    text, today = {b: paragraphs(args.raw_dir, meta[b]) for b in BOOKS}, datetime.date.today().isoformat()
    label = lambda b: source_label({"slug": b, "line": "rt"}, meta)                      # noqa: E731

    def cite(b, ps):
        return f"_Source: {label(b)}, p. {min(ps)}" + (f"–{max(ps)}" if max(ps) > min(ps) else "") + "_"

    def front(title, slug, kind, src, tags):
        return ["---", f"title: {json.dumps(title)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", "lines: [rt]", f"tags: [{', '.join(tags)}, fan-made, line-rt]", "sources:",
                *(f'  - "rt/{b} p{p}"' for b, p in sorted(set(src))), "---", "", f"# {title}", "", "_Fan-made material._", ""]

    # Components
    comps, craft = [], []
    for b in (FL, FR):
        cs, k = parts(text[b], b)
        comps += [dict(c, book=b) for c in cs]
        craft += [(b, *x) for x in k]
    named = [c for c in comps if c["name"] and c["name"] != "Strike Craft"]
    guide = [(p, [[y.strip() for y in r.strip(" |").split("|")] for r in re.split(r"(?<=\|) (?=\|)", x)]) for p, x in text[EG] if p == 79 and x.startswith("| Component")]
    if len(named) != 33 or len(craft) != 11 or len(guide) != 2:
        raise SystemExit(f"{len(named)} Components, {len(craft)} attack craft, {len(guide)} tables: {[c['name'] for c in named]}")
    out = front("Fan-Made Starship Components", "fan-made-components", "starship-components", [(c["book"], p) for c in comps for p in c["pages"]] + [(x[0], x[2]) for x in craft] + [(EG, 79)], ["starship-component"])
    out += ["## Comparison", ""]
    lines = [[f"[{c['name']}](#{heading_anchor(c['name'])})" + (f" ({v})" if v else ""), c["group"], c["type"], s, *(d.get(k, "–") for k in KEYS[:7]), f"{label(c['book'])}, p. {c['pages'][-1]}"] for c in named for v, s, d in c["stats"] or [("", "–", {})]]
    out += table(["Component", "Group", "Type", "Hull types", *HEADS[:7], "Source"], lines)
    for g in dict.fromkeys(c["group"] for c in comps):
        mine = [c for c in comps if c["group"] == g]
        out += [f"## {g}", ""]
        for c in mine:
            if c["name"] and c["name"] != "Strike Craft":
                out += [f"### {c['name']}", ""] + ([f"**Type:** {c['type']}", ""] if c["type"] != "–" else [])
                if c["stats"]:
                    use = [k for k in KEYS if any(k in d for _, _, d in c["stats"])]
                    many, hull = any(v for v, _, _ in c["stats"]), any(s != "–" for _, s, _ in c["stats"])
                    out += table([*(["Version"] if many else []), *(["Hull types"] if hull else []), *(HEADS[KEYS.index(k)] for k in use)], [[*([v] if many else []), *([s] if hull else []), *(d.get(k, "–") for k in use)] for v, s, d in c["stats"]])
            elif c["name"]:
                out += [f"### Attack craft ({g})", ""]
            out += [y for x in c["text"] for z in lined(re.sub(r"^- ", "– ", x)) for y in (z, "")]
            if c["name"] == "Strike Craft":
                ks = [k for k in craft if k[1] == g]
                out += table(["Craft", "Craft Rating", "Speed", "Squadron size", "Class", "Availability"], [list(k[3:9]) for k in ks])
                out += [y for k in ks if k[9] for y in (f"**{k[3]}.** {k[9]}", "")]
        out += [cite(mine[0]["book"], [p for c in mine for p in c["pages"]] + [k[2] for k in craft if k[1] == g]), ""]
    out += ["## Eldar Character Guide", ""]
    xs = [(p, x) for p, x in text[EG] if p == 79 and not x.startswith(("#", "|"))]
    for p, x in xs:
        if x.startswith("Eldar Starship Components –"):
            _, t = guide.pop(0)
            out += [f"### {x.split('– ')[1]} (Eldar Character Guide)", "", *table(t[0], t[2:])]
        else:
            h = next((h for h in ("Essential Ship Components", "Supplemental Components", "Macrocannons", "Lances", "Landing Bay and Torpedo Tubes") if x.startswith(h + " ")), None)
            out += [f"**{h}:** {x[len(h) + 1:]}" if h else x, ""]
    out += [cite(EG, [79]), ""]
    first = "\n".join(out)

    # Rules
    out = front("Fan-Made Starship Rules", "fan-made-starship-rules", "rules", [(EG, 72), (EG, 73), (FL, 121), *((FR, p) for p in (158, 159, 160))], ["rules", "starship"])
    out += ["## Eldar ships", "", "The guide also repeats the Eldar rules of [Battlefleet Koronus](eldar-starships.md) (p. 69–72, 74).", ""]
    xs = [x for p, x in text[EG] if p == 72 and x.startswith(("Traversing the Webway", "Conventional Warp Travel"))] + [x for p, x in text[EG] if p == 73 and not x.startswith("#")]
    xs = [re.sub(r" 73$", "", x) for x in mended(xs)]
    out += [y for x in xs for y in (re.sub(r"^(Traversing the Webway|Supplemental Component Notes) ", r"**\1:** ", LABEL.sub(r"**\1:**", x)), "")] + [cite(EG, [72, 73]), "", "## Abilities by race", ""]
    for p, x in text[FL]:
        if p != 121 or x.startswith("### "):
            continue
        if x.startswith("#"):
            out += [f"### {name_of(x.lstrip('# '))}", ""]
        elif x.startswith("Roll Result"):
            out += table(["Roll", "Result"], re.findall(r"(\d\+?) ([A-Z].*?)(?= \d\+? [A-Z]|$)", x[12:]))
        else:
            out += [re.sub(r"^([^–.]{3,45}?) [–-] ", r"**\1:** ", x), ""]
    out += [cite(FL, [121]), "", "## Custom starships", ""]
    cls = ["Transport", "Raider", "Frigate", "Lt. Cruiser", "Cruiser", "Battlecruiser", "Grand Cruiser", "Battleship"]
    xs = [(p, x) for p, x in text[FR] if 158 <= p <= 160 and x not in ("## Custom Starship", "## Creation", "P")]
    xs = [(p, "P" + x if x.startswith("orting over") else re.sub(r"^- ", "– ", x)) for p, x in xs]
    for p, x in xs:
        if x.startswith("#"):
            out += [f"### {name_of(x.lstrip('# '))}" + (" (Second Table)" if p == 159 and x.endswith("SPEED") else ""), ""]
        elif x.startswith("BFG Class"):
            m = re.match(r"BFG Class (RPG \S+) Margin " + " ".join(rf"{re.escape(c)} (-?\d+) (\d+)" for c in cls) + r"(?: ([A-Z ]+?) (?=[A-Z][a-z])(.+))?$", x)
            if not m:
                raise SystemExit(f"table not read: {x[:120]}")
            g = m.groups()
            out += table(["BFG Class", g[0], "Margin"], [[c, g[1 + 2 * n], g[2 + 2 * n]] for n, c in enumerate(cls)])
            out += [f"### {name_of(g[17])}", "", g[18], ""] if g[17] else []
        else:
            out += [x, ""]
    out += [cite(FR, [158, 159, 160]), ""]
    second = "\n".join(out)

    words = lambda s: re.findall(r"[a-z0-9]+", s.lower())                                # noqa: E731
    have = set(words(first + second))
    src = [(b, p, x) for b, a, z in ((FL, 114, 115), (FL, 119, 121), (FR, 155, 160), (EG, 73, 73), (EG, 79, 79)) for p, x in text[b] if a <= p <= z]
    if lost := {(b[3:9], p, w) for b, p, x in src for w in words(x) if w not in have} - {("the-fr", 158, "orting"), ("the-fr", 158, "creation"), ("eldar-", 73, "constructing")} - {(b[3:9], p, w) for b, p, _ in src for w in ("str", "dam", "squad", "pen", "cap")}:      # headings and column labels written out
        lost = {t for t in lost if not (t[0] == "fear-a" and t[1] == 114)}                # hulls, on their own pages
        if lost:
            raise SystemExit(f"words lost: {sorted(lost)[:40]}")
    write_page(args.out / "starship-components" / "fan-made-components.md", re.sub(r"\n{3,}", "\n\n", first).rstrip() + "\n")
    write_page(args.out / "starship-rules" / "fan-made-starship-rules.md", re.sub(r"\n{3,}", "\n\n", second).rstrip() + "\n")
    for folder, slug, title in (("starship-components", "fan-made-components", "Fan-made Components and attack craft"), ("starship-rules", "fan-made-starship-rules", "Fan-made starship rules")):
        f = args.out / folder / f"{folder}.md"
        t = f.read_text()
        if f"({slug}.md)" not in t:
            write_page(f, t.rstrip() + f"\n\n## Fan-made\n\n- [{title}]({slug}.md)\n")
    print(f"{len(named)} fan-made Components, {len(craft)} attack craft, 2 pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
