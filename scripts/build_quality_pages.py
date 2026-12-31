"""build_quality_pages.py -- entities/qualities/: one page per weapon or armour quality, the craftsmanship rules, and an index.

The core rulebooks are read heading by heading (CORE); definitions in other books are listed in data/qualities.json. Laid out like the
talent pages: the rules of the earliest official source, then every source whose text differs. The links to these pages: quality_links.py.

Usage: python scripts/build_quality_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime
import difflib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import LINE_NAMES, LINE_ORDER, order_key, source_label  # noqa: E402
from build_talent_pages import render, whole_sentences  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402
from quality_links import DATA, FOLDER, NAMES, SQ, slug  # noqa: E402

CORE = {"dh1-core-rulebook": (129, 131), "rt-corerulebook": (116, 118), "dw-corerulebook": (143, 145), "bc-core-rulebook": (149, 153), "ow-core-rulebook": (170, 174), "dh2-core-rulebook": (146, 151)}
BOXES = re.compile(r"(?i)special qualities$|craftsmanship|^using weapons|^table|weapon noise|galaxy of guns|weapons and talents|currencies|recharging power")
MOVED = {("rt-corerulebook", "they must succeed on a second Agility Test"): "Flame", ("bc-core-rulebook", "The weapon also uses three times"): "Maximal"}
HALL = ("Hallucinogenic Effects", ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"], ["Bugsbugs", "My hands", "They.re coming", "Nobody can", "I can fly", "They.ve got it", "They got me", "I.ll take", "I.m only", "The worms"])
FIELD = ["Insignificant:", "Minor Disruption:", "Major Disruption:", "Dead Zone:", "Prolonged Dead Zone:"]
HAY = ("Haywire Field Effects", ["1–2", "3–4", "5–6", "7–8", "9–10"], FIELD)
TABLES = [("dh1-core-rulebook", 130, "Table 5–6", "Overheats", ("Weapon Overheating", ["1–5", "6–8", "9–10"], ["The firer must make", "The firer takes 1d10", "The weapon explodes"])),
          ("dh1-the-lathe-worlds", 62, "TABLE 2–8", "Haywire", ("Haywire Field Strengths", *HAY[1:])), ("bc-core-rulebook", 151, "Table 5-1", "Hallucinogenic", HALL), ("bc-core-rulebook", 152, "Table 5–2", "Haywire", HAY),
          ("ow-core-rulebook", 171, "Table 6-7", "Hallucinogenic", HALL), ("ow-core-rulebook", 172, "Table 6– 8", "Haywire", HAY), ("dh2-core-rulebook", 147, "### Table 5–3", "Hallucinogenic", HALL), ("dh2-core-rulebook", 148, "### Table 5–4", "Haywire", HAY)]
# tables of lines that have no such quality, but roll on the table for grenades, poisons and powers: (book, page, start, heading, printed title, rolls)
D100 = ["01–10", "11–20", "21–30", "31–40", "41–50", "51–60", "61–70", "71–80", "81–90", "91–00"]
HALL_OLD = [("dh1-core-rulebook", 138, "#### Table 5–8", "Hallucinogen Effects (DH1)", "Table 5–8: Hallucinogen Effects"), ("rt-corerulebook", 127, "Bugsbugs", "Hallucinogen Effects (RT)", "Table 5–5: Hallucinogen Effects")]
CRAFT = [("dh1-core-rulebook", "Weapons", 129, "Poor: These cheaply", "#"), ("dh1-core-rulebook", "Armour", 145, "Poor: Badly fitted", "#"), ("rt-corerulebook", "Weapons", 116, "All the weapons detailed here", "they must"), ("rt-corerulebook", "Armour", 138, "All the types of armour", "#"),
         ("dw-corerulebook", "Weapons", 148, "All weapon listings portray", "#"), ("dw-corerulebook", "Armour", 166, "All the types of armour detailed", "#"), ("bc-core-rulebook", "General", 147, "Craftsmanship represents the quality", "#"), ("bc-core-rulebook", "Ranged weapons", 148, "Poor: Shoddy", "#"),
         ("bc-core-rulebook", "Melee weapons", 148, "Poor: Lax", "#"), ("bc-core-rulebook", "Armour", 148, "Poor: Badly", "#"), ("ow-core-rulebook", "Ranged weapons", 168, "Poor: Shoddy", "Table"), ("ow-core-rulebook", "Melee weapons", 168, "Poor: Lax", "#"), ("ow-core-rulebook", "Armour", 168, "Poor: Badly", "#"),
         ("dh2-core-rulebook", "General", 142, "The overall quality of a device", "#"), ("dh2-core-rulebook", "Ranged weapons", 143, "Poor: Shoddy", "#"), ("dh2-core-rulebook", "Melee weapons", 143, "Poor: Lax", "#"), ("dh2-core-rulebook", "Armour", 143, "Poor: Badly", "#")]


def alike(a, b):
    """Same rules? Page and table numbers do not count; any other number, or more than two words added or dropped in one place, does."""
    def words(t):
        t = re.sub(r"(?i)\(see [^()]*\)|\bpages? \d+|\btable \d+ ?[–-] ?\d+", "", t).lower().replace("parenthesis", "parentheses")
        return re.findall(r"[a-z’]+|[+–-]?\d+(?:d\d+)?", t)
    a, b = words(a), words(b)
    for op, i, j, k, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal" and (re.search(r"\d", " ".join(a[i:j] + b[k:n])) or abs((j - i) - (n - k)) > 2 or max(j - i, n - k) > 4):
            return False
    return True


def table(rows, book, page, start, spec):
    """The numbers of these tables stand apart from their rows in the text: rows are found by their first words. -> (markdown, indices)"""
    title, labels, firsts = spec
    a = next(i for i, (p, x) in enumerate(rows) if p == page and x.startswith(start))
    z = a + 1
    while z < len(rows) and rows[z][0] == page and not rows[z][1].startswith("#") and not rows[z][1].startswith("The weapon also uses three"):
        z += 1
    text = " ".join(x for _, x in rows[a:z] if not re.fullmatch(r"[\d–-]+", x))
    at, pos = [], 0
    for f in firsts:
        m = re.search(rf"(?<!As ){f}", text[pos:])
        if not m:
            raise SystemExit(f"{book} p. {page}: row {f!r} not found")
        at.append(pos + m.start())
        pos += m.end()
    out = [f"**{title}**", "", "| Roll | Effect |", "|---|---|"]
    for n, (label, i, j) in enumerate(zip(labels, at, at[1:] + [len(text)])):
        x = text[i:j].strip()
        x = re.sub(r"(?<=[.!?)]) \d+[–-]\d+$", "", x).replace("/ ", "/")         # the number of the next row
        x = re.sub(rf" (?:{label.replace('–', '[–-]')})(?= )", "", x, count=1)
        out.append(f"| {label} | {x} |")
    return "\n".join(out), range(a, z)


def core(book, rows):
    """[(name, page, [text])] of a core rulebook."""
    a, z = CORE[book]
    tables, used = {}, set()
    for b, page, start, name, spec in TABLES:
        if b == book:
            tables[name], r = table(rows, book, page, start, spec)
            used |= set(r)
    out, now, on, quote = [], None, False, False
    for i, (p, x) in enumerate(rows):
        if not a <= p <= z:
            continue
        if x.startswith("#"):
            h = x.lstrip("# ")
            if not on:
                on = bool(re.search(r"(?i)weapon special qualities", h))
                continue
            if h.lower() == "las weapons":
                break
            if h.lower() == "example" and now:
                now[2].append("Example:")
                continue
            now = None
            if not BOXES.search(h):
                name = NAMES.get(SQ.sub("", re.sub(r"(?i) ?\(x\)", "", h).lower()))
                if not name:
                    raise SystemExit(f"{book} p. {p}: {h!r} is not in data/qualities.json")
                now = (name, p, [])
                out.append(now)
            continue
        if not on or i in used:
            continue
        to = next((n for (b, s), n in MOVED.items() if b == book and x.startswith(s)), None)
        if to:
            next(o for o in out if o[0] == to)[2].append(x)
            continue
        quote = quote or x.startswith("“")
        if quote:
            quote = "”" not in x
            continue
        if now and not re.match(r"Table \d", x):
            if x.startswith("|"):                            # DW: the table of Haywire stands under Recharge
                next(o for o in out if o[0] == "Haywire")[2].append("**Haywire Field Effects**\n\n" + x.replace("| |", "|\n|"))
            else:
                now[2].append(x)
    for name, _, text in out:
        if name in tables:
            text.append(tables[name])
    return [(n, p, [re.sub(r"^Example: ", "**Example:** ", y) for y in whole_sentences(join_example(t))]) for n, p, t in out]


def join_example(t):
    out = []
    for x in t:
        if out and out[-1] == "Example:":
            out[-1] += " " + x
        else:
            out.append(x)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    cache = {}

    def load(b):
        if b not in cache:
            cache[b] = paragraphs(args.raw_dir, meta[b])
        return cache[b]
    apps = {}

    def add(name, book, page, text):
        if not text or not all(text):
            raise SystemExit(f"{name} ({book} p. {page}): no text")
        r = meta[book]
        apps.setdefault(name, []).append({"name": name, "printed": name, "text": text, "page": page, "slug": book, "line": r["line"], "authority": r["authority"], "priority": r["priority"]})
    for b in CORE:
        for name, page, text in core(b, load(b)):
            add(name, b, page, text)
    for e in DATA["supplements"]:
        rows = load(e["book"])
        hits = [i for i, (p, x) in enumerate(rows) if p == e["page"] and e["start"] in x]
        if not hits:
            raise SystemExit(f"{e['name']}: {e['book']} p. {e['page']}: {e['start']!r} not found")
        i = hits[0]
        x = rows[i][1]
        x = x[x.index(e["start"]):]
        if e.get("end"):
            if e["end"] not in x:
                raise SystemExit(f"{e['name']}: {e['book']}: end {e['end']!r} not found")
            x = x[:x.index(e["end"])]
        elif not e.get("whole"):                       # whole: the paragraph is complete, though it has no full stop
            while not re.search(r"[.!?)”]$", x):      # cut by a column or page
                i += 1
                x += " " + rows[i][1]
        for page, start in e.get("more", []):          # [[page, first words]]: paragraphs that belong to it further on
            x += " " + next(y for p, y in rows if p == page and y.startswith(start))
        for a, b in e.get("fix", []):                  # damage of the extraction
            if a not in x:
                raise SystemExit(f"{e['name']}: {e['book']}: {a!r} not found")
            x = x.replace(a, b)
        x = x.removeprefix(e["name"] + ": ")
        text = [x]
        for b, page, start, name, spec in TABLES:
            if (b, name) == (e["book"], e["name"]):
                text.append(table(rows, b, page, start, spec)[0])
        add(e["name"], e["book"], e["page"], text)
    if set(apps) != set(DATA["names"]):
        raise SystemExit(f"names without a definition or not listed: {set(apps) ^ set(DATA['names'])}")
    today = datetime.date.today().isoformat()
    folder = args.out / FOLDER
    previous = snapshot([folder])
    pages = {}
    for name, xs in apps.items():
        xs.sort(key=order_key)
        kind = "armour" if name.endswith("(Armour)") else "weapon"
        intro = [f"Quality of: {'armour' if kind == 'armour' else 'weapons'}.", ""]
        if name in ("Primitive", "Primitive (Armour)"):
            o = "Primitive" if kind == "armour" else "Primitive (Armour)"
            intro += [f"See also: [{o}]({slug(o)}.md).", ""]
        if (trait := args.out / f"traits/{slug(name).removesuffix('-quality')}.md").exists():
            intro += [f"Trait of the same name: [{name}](../traits/{trait.name}).", ""]
        pages[f"{slug(name)}.md"] = render(name, xs, slug(name), meta, today, "quality", [f"{kind}-quality"], intro, alike)

    out, src = [], []
    for b, page, start, head, title in HALL_OLD:
        t = table(load(b), b, page, start, (title, D100, HALL[2]))[0]
        out += [f"### {head}", "", t, "", f"_Source: {source_label({'slug': b, 'line': meta[b]['line']}, meta)}, p. {page}_", ""]
        src.append(f'  - "{meta[b]["line"]}/{b} p{page}"')
    p = pages["hallucinogenic-quality.md"]
    for old, new in (("lines: [bc,", "lines: [dh1, rt, bc,"), ("weapon-quality, line-bc", "weapon-quality, line-dh1, line-rt, line-bc"), ("sources:\n", "sources:\n" + "\n".join(src) + "\n"),
                     ("Quality of: weapons.\n", "Quality of: weapons.\n\nDark Heresy (1st ed.) and Rogue Trader have no quality of this name. Their [Hallucinogen Grenade](../gear/grenades-and-missiles.md#hallucinogen-grenade) and other items and "
                      "powers roll on a table of their own: [DH1](#hallucinogen-effects-dh1), [RT](#hallucinogen-effects-rt).\n")):
        if p.count(old) != 1:
            raise SystemExit(f"Hallucinogenic: {old!r} found {p.count(old)} times")
        p = p.replace(old, new)
    pages["hallucinogenic-quality.md"] = p.rstrip() + "\n\n## Tables without the quality\n\n" + "\n".join(out)

    def front(title, s, kind, src, lines):
        return ["---", f"title: {title}", f"slug: {s}", f"type: {kind}", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]", "tags: [" + ", ".join(["quality", *(f"line-{x}" for x in lines)]) + "]", "sources:", *(f'  - "{x}"' for x in dict.fromkeys(src)), "---", "", f"# {title}", ""]
    body, src, last = [], [], None
    for b, what, page, start, end in CRAFT:
        rows, line = load(b), meta[b]["line"]
        i = next(n for n, (p, x) in enumerate(rows) if p == page and x.startswith(start))
        z = next(n for n in range(i + 1, len(rows)) if rows[n][1].startswith(("#", end)))
        text = re.sub(r"(?<=[.!?:]) (?=(?:Common|Good|Best|Exceptional|Master(?:-Crafted)?|Poor): )", "\n", " ".join(x for _, x in rows[i:z]))
        if line != last:
            body += [f"## {LINE_NAMES[line]}", ""]
        last = line
        body += [f"### {what} ({line.upper()})", ""]
        body += [y for x in text.split("\n") for y in (re.sub(r"^(Common|Good|Best|Exceptional|Master(?:-Crafted)?|Poor): ", r"**\1:** ", x), "")]
        body += [f"_Source: {source_label({'slug': b, 'line': line}, meta)}, p. {page}_", ""]
        src.append(f"{line}/{b} p{page}")
    pages["craftsmanship.md"] = "\n".join(front("Craftsmanship", "craftsmanship", "quality-rules", src, LINE_ORDER) + ["What Poor, Good and Best craftsmanship (in Deathwatch: Exceptional and Master-Crafted) do to weapons and armour. What craftsmanship does to price, Availability and Requisition is on [Availability, Craftsmanship and Money](../rules/availability.md) and [Requisition](../rules/requisition.md).", ""] + body)
    out = front("Weapon and armour qualities", FOLDER, "index", [f"{a['line']}/{a['slug']}" for xs in apps.values() for a in xs], LINE_ORDER)
    out += ["The words in the Special column of a weapon. A number in brackets, as in Blast (3), is the value called X in the rules. Rules for Poor, Good and Best items: [Craftsmanship](craftsmanship.md).", ""]
    for head, test in (("Official books", lambda xs: any(a["authority"] != "fan" for a in xs)), ("Fan-made", lambda xs: all(a["authority"] == "fan" for a in xs))):
        out += [f"## {head}", "", "| Quality | Game lines |", "|---|---|"] + [f"| [{n}]({slug(n)}.md) | {', '.join(x.upper() for x in LINE_ORDER if any(a['line'] == x for a in xs))} |" for n, xs in sorted(apps.items()) if test(xs)] + [""]
    pages[f"{FOLDER}.md"] = "\n".join(out)
    shutil.rmtree(folder, ignore_errors=True)
    for f, t in pages.items():
        write_page(folder / f, t.rstrip() + "\n", previous.get(folder / f, ""))
    print(f"{len(apps)} qualities from {sum(map(len, apps.values()))} definitions, craftsmanship and an index")
    return 0


if __name__ == "__main__":
    sys.exit(main())
