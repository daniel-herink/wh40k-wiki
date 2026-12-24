#!/usr/bin/env python3
"""build_origin_pages.py -- home worlds and Rogue Trader Origin Path choices.

  entities/home-worlds/SLUG.md     one page per home world, a section per game line, full text of its traits; named worlds that
                                   change a standard type (Volg, Hrax) stand on the page of that type
  entities/home-worlds/home-world-traits.md   index of every home world trait
  entities/origin-path/SLUG.md     one page per choice, and one index page per stage

What to read is in data/home_worlds.json and data/origin_path.json. A label, heading or paragraph that is not found stops the build.

Usage: python scripts/build_origin_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_item_pages import LINE_NAMES, LINE_ORDER, LINE_SHORT, md_cell, not_official, slugify, source_label  # noqa: E402
from build_talent_pages import key  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STAGES = ["Home World", "Birthright", "Lure of the Void", "Trials and Travails", "Motivation", "Career"]


def load(raw, rec):
    md = (raw / rec["line"] / rec["slug"] / f"{rec['slug']}-full.md").read_text()
    return [(int(p), " ".join(x.split())) for p, b in re.findall(r"(?s)<!-- page (\d+) -->(.*?)(?=<!-- page \d+ -->|\Z)", md)
            for x in b.split("\n\n") if x.strip() and not x.strip().startswith("<!--")]


def section(paras, first, last, start, stop):
    """Paragraphs between two headings (compared by letters only), without the headings themselves."""
    out, on = [], False
    for p, x in paras:
        if not first <= p <= last:
            continue
        head = key(x) if x.startswith("#") else None
        if head == key(start):
            on = True                                        # printed twice in some books: start again
            out = []
            continue
        if on and stop and head == key(stop):
            break
        if on:
            out.append((p, x))
    if not out:
        raise SystemExit(f"section not found: {start!r} p{first}-{last}")
    return out


def join(xs):
    """Join paragraphs that a column or page break cut in two."""
    out = []
    for x in xs:
        if out and not re.search(r"[.!?:”\"]$", out[-1]) and not out[-1].startswith(("#", "–", "—")) and not x.startswith("#"):
            out[-1] += " " + x
        else:
            out.append(x)
    return out


def by_label(text, labels, where):
    """"Intro. Label: text Label: text" -> (intro, {label: text})."""
    at = []
    for lab in labels:
        m = re.search(rf"(?:^|(?<= )){re.escape(lab)}:? (?=\S)", text)
        if not m:
            raise SystemExit(f"{where}: label not found: {lab!r}")
        at.append((m.start(), m.end(), lab))
    at.sort()
    return text[:at[0][0]].strip(), {lab: text[e:n[0] if n else len(text)].strip() for (_, e, lab), n in zip(at, at[1:] + [None])}


class Links:
    def __init__(self, out):
        self.t = {}
        for f in (out / "talents").glob("*.md"):
            self.t[json.loads(re.search(r"(?m)^title: (.*)$", f.read_text())[1])] = f"../talents/{f.name}"
        self.re = re.compile(r"(?<![\w\[])(" + "|".join(re.escape(n) for n in sorted(self.t, key=len, reverse=True)) + r")(?![\w\]])")

    def __call__(self, text):
        """Link talent names, only in sentences that speak of talents."""
        seen = set()

        def one(m):
            if m[1] in seen:
                return m[0]
            seen.add(m[1])
            return f"[{m[1]}]({self.t[m[1]]})"
        return "".join(self.re.sub(one, s) if re.search(r"\b[Tt]alents?\b", s) else s for s in re.split(r"(?<=[.!?]) (?=[A-Z])|(?<=\n)", text) for s in [s + " "]).strip()


def front(title, slug, kind, tags, lines, sources, today):
    return ["---", f"title: {json.dumps(title)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]",
            f"tags: [{', '.join(tags + ['line-' + x for x in lines])}]", "sources:"] + [f'  - "{s}"' for s in dict.fromkeys(sources)] + ["---", ""]


def spaced(xs):
    return [y for x in xs for y in (x, "")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    worlds = json.loads((ROOT / "data/home_worlds.json").read_text())
    path = json.loads((ROOT / "data/origin_path.json").read_text())
    today, link, books = dt.date.today().isoformat(), Links(args.out), {}
    dirs = [args.out / "home-worlds", args.out / "origin-path"]
    previous, pages, traits, all_sources = snapshot(dirs), {}, [], []

    def paras(b):
        if b not in books:
            books[b] = load(args.raw_dir, meta[b])
        return books[b]
    lab = lambda b: source_label({"slug": b, "line": meta[b]["line"]}, meta) + not_official({"slug": b}, meta)      # noqa: E731
    cite = lambda b, *p: f"_Source: {lab(b)}, p. {p[0]}" + (f"–{p[-1]}" if p[-1] != p[0] else "") + "_"             # noqa: E731

    for w in worlds:
        slug, sources, body, rows, local = slugify(w["name"]), [], [], [], []
        entries = sorted(w["entries"], key=lambda e: LINE_ORDER.index(meta[e["book"]]["line"]))
        for e in entries:
            b, line = e["book"], meta[e["book"]]["line"]
            where = f"{w['name']} {b}"
            sec = [(p, x) for p, x in section(paras(b), e["first"], e["last"], e["start"], e.get("stop"))]
            pp = [e["first"], max(p for p, _ in sec)]
            sources += [f"{line}/{b} p{p}" for p in range(pp[0], pp[1] + 1)]
            for a, new in e.get("fix", {}).items():
                if not any(a in x for _, x in sec):
                    raise SystemExit(f"{where}: fix not found: {a!r}")
                sec = [(p, x.replace(a, new)) for p, x in sec]
            # headings -> parts
            parts, name, moved = {"": []}, "", set()
            for _, x in sec:
                if x.startswith("#"):
                    name = x.lstrip("# ")
                    parts.setdefault(name, [])
                elif not any(x.startswith(s) for s in e.get("skip", [])):
                    to_part = next((h for a, h in e.get("move", {}).items() if x.startswith(a)), name)      # text a page break put under another heading
                    parts[to_part].append(x)
                    moved |= {a for a in e.get("move", {}) if x.startswith(a)}
            if moved != set(e.get("move", {})):
                raise SystemExit(f"{where}: move not found: {set(e['move']) - moved}")
            find = lambda h: next((join(v) for k, v in parts.items() if key(k) == key(h)), None)      # noqa: E731, B023
            rules, tr, about = [], [], []
            if "rules" in e:                                 # rules in one paragraph with run-in labels
                intro, got = by_label(" ".join(find(e["rules"])), e["labels"] + e["traits"], where)
                about_chars = [intro]
                rules = [(k, got[k]) for k in e["labels"]]
                tr = [(k, got[k]) for k in e["traits"]]
                if key(e["rules"]) == "":
                    first = find("")
                    n = next(n for n, x in enumerate(first) if e["labels"][0] + ":" in x)
                    about, about_chars = [], spaced_quote(first[:n]) + [first[n].split(e["labels"][0] + ":")[0].strip()]
            else:
                about_chars = find(e["characters"]) if e.get("characters") else []
                for t in e["traits"]:
                    v = find(t)
                    if v is None:
                        raise SystemExit(f"{where}: trait not found: {t!r}")
                    tr.append((t, "\n\n".join(re.sub(r"^(Benefit|Penalty|Effect):", r"**\1:**", x) for x in v)))
                for k, h in e.get("rule_heads", {}).items():
                    v = find(h)
                    if v is None:
                        raise SystemExit(f"{where}: heading not found: {h!r}")
                    rules.append((k, " ".join(v)))
            if e.get("bonus"):                               # DH2: "Name: text" under Home World Bonus
                n, v = " ".join(find("home world bonus")).split(": ", 1)
                tr.append((n, v))
            rules += [(k, v) for k, v in e.get("typed", {}).items()]
            order = ["characteristic", "startingskills", "skills", "aptitude", "startingwounds", "fate", "startingfate", "recommended", "cost", "randomhome", "randomcareer"]
            rules.sort(key=lambda r: next(n for n, o in enumerate(order) if key(r[0]).startswith(o)))
            out = [f"## {LINE_NAMES[line]}", "", "### Rules", ""]
            for k, v in rules:
                out += [f"**{k}:** {link(v)}", ""]
            if e.get("grid"):
                out += ["| " + " | ".join(e["grid"][0]) + " |", "|" + "---|" * len(e["grid"][0])] + ["| " + " | ".join(r) + " |" for r in e["grid"][1:]] + [""]
            for n, v in tr:
                out += [f"#### {n}", "", "\n\n".join(link(x) for x in v.split("\n\n")), ""]
                traits.append((n, w["name"], slug + ".md", line, v))
            if e.get("careers"):
                out += [f"### {e['careers_head']}", ""]
                for c in e["careers"]:
                    f = args.out / "careers" / f"{slugify(c)}-{line}.md"
                    out += [(f"- **[{c}](../careers/{f.name}):** " if f.exists() else f"- **{c}:** ") + " ".join(find(c))]
                out += [""]
            out += ["### Life and background", ""]
            if e.get("rules") != "":                         # "": the rules stand in the opening text, already split above
                out += spaced(spaced_quote(join(parts[""])))
            for h in e.get("about", []):
                v = find(h)
                if v is None:
                    raise SystemExit(f"{where}: heading not found: {h!r}")
                out += [f"#### {e.get('names', {}).get(h, h)}", ""] + spaced(v)
            if about_chars:
                out += ([f"#### {e.get('characters_name', 'Characters')}", ""] if e.get("about") else []) + spaced(about_chars)
            out += [cite(b, *pp), ""]
            body += out
            rows.append((lab(b), pp, e["summary"]))
        for v in sorted(w.get("local", []), key=lambda v: LINE_ORDER.index(meta[v["book"]]["line"])):
            b, line = v["book"], meta[v["book"]]["line"]
            sec = section(paras(b), v["first"], v["last"], v["start"], v.get("stop"))
            pp = [v["first"], max(p for p, _ in sec)]
            sources += [f"{line}/{b} p{p}" for p in range(pp[0], pp[1] + 1)]
            parts, name = {"": []}, ""
            for _, x in sec:
                if x.startswith("#"):
                    name = x.lstrip("# ")
                    parts.setdefault(name, [])
                else:
                    parts[name].append(re.sub(r"(?<=[.!?\]]) \d{2,3}$", "", x))       # page number at the end of the last column
            find = lambda h: next((join(x) for k, x in parts.items() if key(k) == key(h)), None)      # noqa: E731, B023
            anchor = f"{slug}.md#{slugify(v['name'] + ' ' + LINE_SHORT[line])}"
            local += [f"### {v['name']} ({LINE_SHORT[line]})", "", f"**Changes:** {v['changes']}", ""]
            if v.get("bonus"):
                text = " ".join(x for k in parts for x in parts[k])
                i, j = text.find(v["bonus"] + ":"), text.find(v["end"])
                if i < 0 or j < i:
                    raise SystemExit(f"{v['name']}: bonus text not found")
                t = text[i + len(v["bonus"]) + 1:j + len(v["end"])].strip()
                local += [f"#### {v['bonus']}", "", link(t), ""]
                traits.append((v["bonus"], v["name"], anchor, line, t))
            else:
                for n in v["traits"]:
                    t = find(n)
                    if t is None:
                        raise SystemExit(f"{v['name']}: trait not found: {n!r}")
                    t = "\n\n".join(re.sub(r"(?:^| )(Effects?):", r"\n\n**\1:**", x).strip() for x in t)
                    t = re.sub(r"\s*• ", "\n\n- ", t)
                    t = re.sub(r"(Table) (?=The Acolyte reduces)|(?<=Rulebook\)\.) (?=The Acolyte reduces)", "\n\n", t)
                    local += [f"#### {n}", "", "\n\n".join(link(x) for x in t.split("\n\n")), ""]
                    if not n.endswith(" Skills"):
                        traits.append((n, v["name"], anchor, line, t))
                for h, n in v["about"].items():
                    t = find(h)
                    if t is None:
                        raise SystemExit(f"{v['name']}: heading not found: {h!r}")
                    local += ([f"#### {n}", ""] if n else ["#### Background", ""]) + spaced(t)
            local += [cite(b, *pp), ""]
        all_sources += sources
        lines = [x for x in LINE_ORDER if any(s.startswith(x + "/") for s in sources)]
        cols = list(dict.fromkeys(k for _, _, s in rows for k in s))
        out = front(w["name"], slug, "home-world", ["home-world"], lines, sources, today)
        out += [f"# {w['name']}", "", "## At a glance", "", "| Source | Page | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
        out += [f"| {s} | {p[0]}–{p[1]} | " + " | ".join(md_cell(r.get(c, "")) for c in cols) + " |" for s, p, r in rows] + [""]
        if local:
            names = [f"[{v['name']}](#{slugify(v['name'] + ' ' + LINE_SHORT[meta[v['book']]['line']])})" for v in sorted(w["local"], key=lambda v: LINE_ORDER.index(meta[v["book"]]["line"]))]
            out += ["Named worlds that change these rules: " + ", ".join(names) + ".", ""]
        out += body + (["## Named worlds", "", "Each uses the rules above for its game line, with the changes given here.", ""] + local if local else [])
        pages[dirs[0] / f"{slug}.md"] = out

    # index of traits
    lines = [x for x in LINE_ORDER if any(t[3] == x for t in traits)]
    out = front("Home World Traits", "home-world-traits", "index", ["home-world", "index"], lines, all_sources, today)
    out += ["# Home World Traits", "", "Every trait a home world gives. The full text is on the page of the home world.", "", "| Trait | Home world | Game line |", "|---|---|---|"]
    merged = {}
    for n, world, slug, line, _ in traits:
        merged.setdefault((n, world, slug), []).append(line)
    for (n, world, slug), ls in sorted(merged.items(), key=lambda t: (key(t[0][0]), t[0][1])):
        out.append(f"| {n} | [{world}]({slug}) | {', '.join(LINE_SHORT[x] for x in LINE_ORDER if x in ls)} |")
    pages[dirs[0] / "home-world-traits.md"] = out

    # Origin Path
    built = {key(c["name"]) for c in path["choices"]}
    built_worlds = {key(w["name"]) for w in worlds}

    def to(n):
        n0 = n.split(" (")[0]
        if key(n0) in built:
            return f"[{n}]({slugify(n0)}.md)"
        return f"[{n}](../home-worlds/{slugify(n0)}.md)" if key(n0) in built_worlds else n
    chart = path["chart"]
    for c in path["choices"]:
        b, stage = c["book"], c["stage"]
        sec = section(paras(b), c["first"], c["last"], c["start"], c.get("stop"))
        pp = [sec[0][0], sec[-1][0]]
        intro, got = by_label(" ".join(join([x for _, x in sec])), ["Effect"], c["name"])
        at = [n for n, cell in enumerate(chart[stage]) if c["name"] in cell]
        n = STAGES.index(stage)
        def fits(st):
            """[(core choice, Into the Storm alternatives)] one can combine with this choice: same place or one beside it."""
            return [(to(chart[st][k][0]), ", ".join(to(x) for x in chart[st][k][1:]) or "—")
                    for k in sorted({k for a in at for k in (a - 1, a, a + 1) if 0 <= k < len(chart[st])})]      # noqa: B023
        same = [x for a in at for x in chart[stage][a] if x != c["name"]]
        out = front(c["name"], slugify(c["name"]), "origin-path", ["origin-path", slugify(stage)], ["rt"], [f"rt/{b} p{p}" for p in range(pp[0], pp[1] + 1)] , today)
        out += [f"# {c['name']}", "", f"Origin Path stage: [{stage}]({slugify(stage)}.md)", "", "## Effect", "", link(got["Effect"]), "", "## Background", ""] + spaced([intro])
        out += [cite(b, *pp), "", f"## Where {c['name']} fits on the Origin Path", "",
                f"You can only combine {c['name']} with these choices, unless your GM allows a free choice.", "",
                "| Stage | Core Rulebook | Into the Storm alternative |", "|---|---|---|"]
        for k, words in ((n - 1, "you can come from"), (n + 1, "you can take next")):
            if 0 <= k < len(STAGES) and STAGES[k] in chart:
                out += [f"| {STAGES[k] + ' ' + words if not r else ''} | {x} | {y} |" for r, (x, y) in enumerate(fits(STAGES[k]))]
        out += [""] + ([f"Can be replaced by: {', '.join(to(x) for x in same)}, a choice from {lab('rt-intothestorm')} for the same place on the chart.", ""] if same else [])
        out += [f"_Source: {lab('rt-corerulebook')}, p. 16–17; {lab('rt-intothestorm')}, p. 17_", ""]
        pages[dirs[1] / f"{slugify(c['name'])}.md"] = out
    for st in path["stages"]:
        sec = section(paras(st["book"]), st["page"], st["page"], st["start"], st["stop"])
        out = front(st["name"], slugify(st["name"]), "index", ["origin-path", "index"], ["rt"], [f"rt/{st['book']} p{st['page']}", "rt/rt-corerulebook p17", "rt/rt-intothestorm p17"], today)
        out += [f"# {st['name']}", "", "A stage of the Rogue Trader Origin Path.", ""] + spaced(join([x for _, x in sec])) + [cite(st["book"], st["page"]), "", "## Choices", "",
                "In the order of the chart. From one stage to the next you may go to the choice straight below or to one beside it.", "", "| Place | Core Rulebook | Into the Storm |", "|---|---|---|"]
        out += [f"| {k} | {to(cell[0])} | {', '.join(to(x) for x in cell[1:]) or '—'} |" for k, cell in enumerate(chart[st["name"]], 1)]
        out += ["", f"_Source: {lab('rt-corerulebook')}, p. 16–17; {lab('rt-intothestorm')}, p. 17_", ""]
        pages[dirs[1] / f"{slugify(st['name'])}.md"] = out

    for d in dirs:                                           # only now: a failed check leaves the old pages alone
        shutil.rmtree(d, ignore_errors=True)
    for f, out in pages.items():
        write_page(f, "\n".join(out).rstrip() + "\n", previous.get(f))
    print(f"{len(worlds)} home world pages, {len(merged)} traits in the index, {len(path['choices'])} Origin Path choices, {len(path['stages'])} stage pages")
    return 0


def spaced_quote(xs):
    """Keep who said the quote on a line of its own."""
    return [y for x in xs for y in re.split(r"(?<=”) (?=[–—])", x)]


if __name__ == "__main__":
    sys.exit(main())
