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
import unicodedata
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_background_pages import links as package_links  # noqa: E402
from build_dh2_pages import option_links  # noqa: E402
from build_item_pages import LINE_NAMES, LINE_ORDER, LINE_SHORT, md_cell, not_official, slugify, source_label  # noqa: E402
from build_talent_pages import key, title as nice  # noqa: E402
from page_io import heading_anchor, snapshot, write_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STAGES = ["Home World", "Birthright", "Lure of the Void", "Trials and Travails", "Motivation", "Career"]


def load(raw, rec):
    md = (raw / rec["line"] / rec["slug"] / f"{rec['slug']}-full.md").read_text()
    return [(int(p), " ".join(x.replace("‟", "’").replace("„", "‘").split())) for p, b in re.findall(r"(?s)<!-- page (\d+) -->(.*?)(?=<!-- page \d+ -->|\Z)", md)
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
        m = re.search(rf"(?:^|(?<= )){re.escape(lab)}: ?(?=\S)", text)
        if not m:
            raise SystemExit(f"{where}: label not found: {lab!r}")
        at.append((m.start(), m.end(), lab))
    at.sort()
    return text[:at[0][0]].strip(), {lab: text[e:n[0] if n else len(text)].strip() for (_, e, lab), n in zip(at, at[1:] + [None])}


BACKGROUND = r"(?:Adepta Sororitas|Adeptus (?:Administratum|Arbites|Astra Telepathica|Mechanicus|Ministorum)|Imperial Guard|Rogue Trader Fleet|Outcast|Mutant|Exorcised)"
DH2_RULES = re.compile(rf"(?i)characteristic modifiers (?P<c>.+?) fate threshold (?P<f>\d \(Emperor’s Blessing \d+\+\)) home world bonus (?P<b>.+?) (?:home world )?aptitude "
                       rf"(?P<a>(?:Weapon |Ballistic )?\w+) wounds .*?(?P<w>\d+\+1d5) wounds\.? recommended backgrounds (?P<r>{BACKGROUND}(?:, {BACKGROUND})*)"
                       rf"(?: random selection (?P<s>If using .+?\.)(?=\s[A-Z]|$))?")


def dh2_world(sec, where):
    """DH2: the rules box, cut into lines and mixed with headings -> [(label, text)], bonus, and the section without the box."""
    heads = [n for n, (_, x) in enumerate(sec) if x.startswith("#")]
    a = next((n for n in heads if key(sec[n][1]).endswith("rules")), None)
    if a is None:
        raise SystemExit(f"{where}: rules box not found")
    b = next((n for n in heads if n > a and (re.match(r"life|sample", key(sec[n][1])) or key(sec[n][1]).endswith("characters"))), len(sec))
    text, starts = "", []
    for _, x in sec[a + 1:b]:
        starts.append(len(text))
        text += x.lstrip("# ") + " "
    m = DH2_RULES.search(text.rstrip())
    if not m:
        raise SystemExit(f"{where}: rules box not read: {text[:300]!r}")
    rest = [sec[a + 1 + n] for n, at in enumerate(starts) if at >= m.end()]          # life text that goes on after the box
    rules = [("Characteristic modifiers", m["c"]), ("Fate threshold", m["f"]), ("Aptitude", m["a"]), ("Starting wounds", m["w"]), ("Recommended backgrounds", m["r"])]
    return rules + ([("Random home world", m["s"].replace("Table 2–1: Random Home World", "Table 2–1 (Random Home World)"))] if m["s"] else []), m["b"], sec[:a] + rest + sec[b:]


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


_slugify = slugify


def slugify(name):  # noqa: F811
    """Protégé -> protege, not prot-g."""
    return _slugify(unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode() if re.search(r"[À-ÿ]", name) else name)


TAKEN, STAGE_OF = set(), {}                                  # filled in main()


def choice_slug(name):
    """Endurance, Fear and Fortune are psychic powers too: such a page gets its stage in the file name."""
    return slugify(name) + (f"-{slugify(STAGE_OF[name])}" if slugify(name) in TAKEN and name in STAGE_OF else "")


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
    TAKEN.update(p.stem for p in args.out.rglob("*.md") if p.parent not in dirs)
    STAGE_OF.update({c["name"]: c["stage"] for c in path["choices"]})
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
            if e.get("start"):
                sec = section(paras(b), e["first"], e["last"], e["start"], e.get("stop"))
            else:                                            # a book without headings: whole pages, headings named in the data
                sec = [(p, x) for p, x in paras(b) if e["first"] <= p <= e["last"] or p in e.get("shared", [])]
            sec = [(p, re.sub(r"(?<=[.!?\]]) \d{1,2}$", "", x) if meta[b]["slug"] == "dh1-the-inquisitor-s-handbook" else x) for p, x in sec]      # page number
            sec = [(p, x) for p, x in sec if x not in e.get("drop", [])]          # running heads and page numbers
            for a, h in e.get("as_heads", {}).items():
                n = next((n for n, (_, x) in enumerate(sec) if x.startswith(a)), None)
                if n is None:
                    raise SystemExit(f"{where}: paragraph not found: {a!r}")
                sec[n:n + 1] = [(sec[n][0], "#### " + h)] + ([] if sec[n][1] == a else [sec[n]])
            pp = [e["first"], max(p for p, _ in sec)]
            sources += [f"{line}/{b} p{p}" for p in range(pp[0], pp[1] + 1)]
            for a, new in e.get("fix", {}).items():
                if not any(a in x for _, x in sec):
                    raise SystemExit(f"{where}: fix not found: {a!r}")
                sec = [(p, x.replace(a, new)) for p, x in sec]
            for h in e.get("heads", []):                     # a heading that runs into its paragraph
                n = next((n for n, (_, x) in enumerate(sec) if x.startswith(h + " ")), None)
                if n is None:
                    raise SystemExit(f"{where}: run-in heading not found: {h!r}")
                sec[n:n + 1] = [(sec[n][0], "#### " + h), (sec[n][0], sec[n][1][len(h) + 1:])]
            box = None
            if e.get("dh2"):
                sec = [(p, y) for p, x in sec for y in (re.split(r"(?<=[.!?]) (?=“)", x, maxsplit=1) if p == e["first"] and x is sec[0][1] else [x])]      # summary | quote
                box, bonus, sec = dh2_world(sec, where)
                heads2 = [x.lstrip("# ") for _, x in sec if x.startswith("#")]
                e["characters"] = next(h for h in heads2 if key(h).endswith("characters"))
                e["about"] = [h for h in heads2 if h != e["characters"]]
                e["names"] = {h: re.sub(r"\b(Iv|Ix|Iii|Ii)\b", lambda m: m[1].upper(), nice(h)) for h in e["about"]}
                got2 = dict(box)
                e["summary"] = {"Characteristics": got2["Characteristic modifiers"], "Starting wounds": got2["Starting wounds"], "Fate points": got2["Fate threshold"],
                                "Traits": bonus.split(": ", 1)[0], "Aptitude": got2["Aptitude"]}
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
                    tr.append((e.get("names", {}).get(t, t), "\n\n".join(re.sub(r" (Effect|Benefit): ", r"\n\n**\1:** ", re.sub(r"^(Benefit|Penalty|Effect):", r"**\1:**", x)) for x in v)))
                for k, h in e.get("rule_heads", {}).items():
                    v = find(h)
                    if v is None:
                        raise SystemExit(f"{where}: heading not found: {h!r}")
                    rules.append((k, " ".join(v)))
            if box:
                to = option_links("background")
                rules += [(k, ", ".join(f"[{x}]({to[x]})" for x in v.split(", "))) if k == "Recommended backgrounds" else (k, v) for k, v in box]
                tr.append(tuple(bonus.split(": ", 1)))
            rules += [(k, v) for k, v in e.get("typed", {}).items()]
            order = ["template", "characteristic", "startingskills", "skills", "startingtalents", "startingtraits", "startinggear", "aptitude", "startingwounds", "wounds", "fate", "startingfate", "recommended", "cost", "randomhome", "randomcareer", "inroguetrader"]
            rules.sort(key=lambda r: next(n for n, o in enumerate(order) if key(r[0]).startswith(o)))
            twice = sum(meta[x["book"]]["line"] == line for x in entries) > 1
            out = [f"## {LINE_NAMES[line]}" + (f": {lab(b)}" if twice else ""), "", "### Rules", ""]
            for k, v in rules:
                out += [f"**{k}:** {link(v)}", ""]
            if e.get("grid"):
                out += ["| " + " | ".join(e["grid"][0]) + " |", "|" + "---|" * len(e["grid"][0])] + ["| " + " | ".join(r) + " |" for r in e["grid"][1:]] + [""]
            for n, v in tr:
                out += [f"#### {n}", "", "\n\n".join(link(x) for x in v.split("\n\n")), ""]
                traits.append((n, w["name"], slug + ".md", line, v))
            for t in e.get("tables", []):
                out += [f"### {t['title']}", ""] + (spaced(find(t["intro"])) if t.get("intro") else [])
                out += ["| " + " | ".join(t["head"]) + " |", "|" + "---|" * len(t["head"])] + ["| " + " | ".join(r) + " |" for r in t["rows"]] + [""]
            if e.get("careers"):
                out += [f"### {e['careers_head']}", ""]
                for c in e["careers"]:
                    f = args.out / "careers" / f"{slugify(c)}-{line}.md"
                    out += [(f"- **[{c}](../careers/{f.name}):** " if f.exists() else f"- **{c}:** ") + " ".join(find(e.get("career_heads", {}).get(c, c)))]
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
            for a, h in v.get("move", {}).items():           # text a page break put under another heading
                k = next((k for k in parts if any(x.startswith(a) for x in parts[k])), None)
                if k is None:
                    raise SystemExit(f"{v['name']}: move not found: {a!r}")
                x = next(x for x in parts[k] if x.startswith(a))
                parts[k].remove(x)
                parts[h].append(x)
            find = lambda h: next((join(x) for k, x in parts.items() if key(k) == key(h)), None)      # noqa: E731, B023
            anchor = f"{slug}.md#{heading_anchor(v['name'] + ' ' + LINE_SHORT[line])}"
            local += [f"### {v['name']} ({LINE_SHORT[line]})", "", *([f"**Changes:** {v['changes']}", ""] if v.get("changes") else [])]
            if v.get("origin"):                              # a short text, then the rule
                x = join([x for k in parts for x in parts[k]])
                if len(x) < 2:
                    raise SystemExit(f"{v['name']}: rule not found")
                local += ["**Rules:** " + link(" ".join(x[1:])), "", x[0], ""]
            elif v.get("bonus"):
                text = " ".join(x for k in parts for x in parts[k])
                i = text.find(v["bonus"] + ":")
                j = text.find(v["end"], i)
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
        fan = all(meta[e["book"]]["authority"] == "fan" for e in entries)
        out = front(w["name"], slug, "home-world", ["home-world"] + (["fan-made"] if fan else []), lines, sources, today)
        out += [f"# {w['name']}", ""] + ([f"> **Fan-made:** this home world is not from an official rulebook. It appears only in {' and '.join(dict.fromkeys(lab(e['book']) for e in entries))}.", ""] if fan else [])
        out += ["## At a glance", "", "| Source | Page | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
        out += [f"| {s} | {p[0]}{f'–{p[1]}' if p[1] != p[0] else ''} | " + " | ".join(md_cell(r.get(c, "")) for c in cols) + " |" for s, p, r in rows] + [""]
        if local:
            names = [f"[{v['name']}](#{heading_anchor(v['name'] + ' ' + LINE_SHORT[meta[v['book']]['line']])})" for v in sorted(w["local"], key=lambda v: LINE_ORDER.index(meta[v["book"]]["line"]))]
            out += ["Named worlds that change these rules: " + ", ".join(names) + ".", ""]
        if w.get("see"):
            out += ["See also: " + ", ".join(f"[{n}]({slugify(n)}.md)" for n in w["see"]) + ".", ""]
        packs = package_links(args.out, "worlds", w["name"])
        if packs:
            out += ["Dark Heresy background packages that require this home world: " + ", ".join(packs) + ".", ""]
        out += body + (["## Named worlds", "", "Each uses the rules above for its game line, with the changes given here.", ""] + ([w["local_note"], ""] if w.get("local_note") else []) + local if local else [])
        pages[dirs[0] / f"{slug}.md"] = out

    # Dark Heresy: random home world and career
    rnd = json.loads((ROOT / "data/dh1_random_worlds.json").read_text())
    title = "Random Home World (Dark Heresy)"
    out = front(title, slugify(title), "index", ["home-world", "index"], ["dh1"], rnd["sources"], today)
    out += [f"# {title}", "", "Each later table replaces the one before it. Use the newest one your group has the books for.", ""]
    for t in rnd["tables"]:
        out += [f"## {t['title']}", "", "| " + " | ".join(t["head"]) + " |", "|" + "---|" * len(t["head"])]
        out += ["| " + " | ".join([f"[{r[0]}]({slugify(r[0])}.md)"] + r[1:]) + " |" for r in t["rows"]] + [""] + ([t["note"], ""] if t.get("note") else []) + [cite(t["book"], t["page"]), ""]
    pages[dirs[0] / f"{slugify(title)}.md"] = out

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
    chart = path["chart"]

    def to(n):
        if key(n) in built:
            return f"[{n}]({choice_slug(n)}.md)"
        if (args.out / "careers" / f"{slugify(n)}-rt.md").exists():
            return f"[{n}](../careers/{slugify(n)}-rt.md)"
        return f"[{n}](../home-worlds/{slugify(n)}.md)" if key(n) in built_worlds else n

    def places(name):
        """[(row number, place)] of a choice on the chart. Careers start one place to the left of the other rows."""
        return [(r, k - (st == "Career")) for r, st in enumerate(STAGES) for k, cell in enumerate(chart[st]) if name in cell]

    def fits(name, r, at):
        """Rows of the table for one place on the chart: same place, or one beside it, in the row before and the row after."""
        rows = []
        for k, words in ((r - 1, "you can come from"), (r + 1, "you can take next")):
            if not 0 <= k < len(STAGES):
                continue
            shift = STAGES[k] == "Career"
            near = [chart[STAGES[k]][x + shift] for x in (at - 1, at, at + 1) if 0 <= x + shift < len(chart[STAGES[k]])]
            rows += [f"| {STAGES[k] + ' ' + words if not n else ''} | {to(c[0])} | {', '.join(to(x) for x in c[1:]) or '—'} |" for n, c in enumerate(near)]
        return ["| Stage | Core Rulebook | Into the Storm alternative |", "|---|---|---|"] + rows + [""]

    chart_source = f"_Source: {lab('rt-corerulebook')}, p. 16–17; {lab('rt-intothestorm')}, p. 17_"
    costs = {}
    for c in path["choices"]:
        b, stage, name = c["book"], c["stage"], c["name"]
        sec = [(p, x) for p, x in section(paras(b), c["first"], c["last"], c["start"], c.get("stop"))]
        for a in c.get("skip", []):
            if not any(x.startswith(a) for _, x in sec):
                raise SystemExit(f"{name}: skip not found: {a!r}")
        sec = [(p, x) for p, x in sec if not any(x.startswith(a) for a in c.get("skip", []))]
        pp = [c["first"], sec[-1][0]]
        out = front(name, choice_slug(name), "origin-path", ["origin-path", slugify(stage)], ["rt"], [f"rt/{b} p{p}" for p in range(pp[0], pp[1] + 1)], today)
        out += [f"# {name}", "", f"Origin Path stage: [{stage}]({slugify(stage)}.md)", ""]
        if c.get("options"):
            heads = {key(h): h for h in c["options"]}
            parts, cur = {"": []}, ""
            for _, x in sec:
                if x.startswith("#"):
                    cur = key(x)
                    if cur not in heads:
                        raise SystemExit(f"{name}: unexpected heading {x!r}")
                    parts[cur] = []
                else:
                    parts[cur].append(x)
            opts = []
            for k, h in heads.items():
                m = re.match(r"(.*?) ?Cost: (\d+) ?xp\.? Effects?: (.*)$", " ".join(parts.get(k, [])))
                if not m:
                    raise SystemExit(f"{name}: option not read: {h!r}")
                opts.append((h, m[2], re.sub(r" (Special): ", r"\n\n**\1:** ", m[3]), m[1]))
            costs[name] = [int(o[1]) for o in opts]
            out += ["Pick one of these options and pay its cost from your starting experience.", "", "| Option | XP cost |", "|---|---|"]
            out += [f"| [{h}](#{heading_anchor(h)}) | {xp} |" for h, xp, _, _ in opts] + [""]
            for h, xp, eff, text in opts:
                out += [f"## {h}", "", f"**Cost:** {xp} xp", "", "**Effect:** " + "\n\n".join(link(x) for x in eff.split("\n\n")), "", text, ""]
            out += ["## Background", ""] + spaced(join(parts[""]))
        else:
            table = []
            n = next((n for n, (_, x) in enumerate(sec) if x.startswith("Table 1–2")), None)
            if n is not None:                                # Pride: each item is printed before its d100 range
                rows, sec = [x for _, x in sec[n + 1:] if x != "1d100 Item"], sec[:n]
                if len(rows) != 10 or not all(re.fullmatch(r"\d\d–\d\d", x) for x in rows[1::2]):
                    raise SystemExit(f"{name}: heirloom table not read")
                table = ["### Heirloom Items (Table 1–2)", "", "| 1d100 | Item |", "|---|---|"] + \
                        [f"| {r} | {re.sub(r'^([^:]+):', r'**\1:**', x)} |" for x, r in zip(rows[::2], rows[1::2])] + [""]
            intro, got = by_label(" ".join(x for _, x in sec), c.get("labels", ["Effect"]), name)
            out += ["## Effect", ""]
            for k, v in got.items():
                v = re.sub(r"\s*•\s*([^:•]+):", r"\n- **\1:**", v)
                v = "\n".join(link(x) for x in v.split("\n")).replace("\n- ", "\n\n- ", 1)
                out += [v if k == "Effect" else f"**{k}:** {v}", ""]
            out += table + ([f"**Errata:** {c['errata']['text']}", "", cite(c["errata"]["book"], c["errata"]["page"]), ""] if c.get("errata") else [])
            out += ["## Background", "", intro, ""]
        out += [cite(b, *pp), "", f"## Where {name} fits on the Origin Path", ""]
        at = places(name)
        if stage == "Lineage":
            out += ["Lineage is optional and stands outside the chart. You can combine it with any other choice.", "", f"_Source: {lab(b)}, p. 29–30_", ""]
        elif name == "Fear":
            out += ["Fear can take the place of any other Motivation, so it combines with every choice.", "", f"_Source: {lab(b)}, p. 17 and 28_", ""]
        else:
            if not at:
                raise SystemExit(f"{name}: not on the chart")
            its = b == "rt-intothestorm"
            out += [f"You can only combine {name} with these choices, unless your GM allows a free choice." +
                    (" It can stand in two places on the chart, and each place has its own choices." if len(at) > 1 else ""), ""]
            for r, k in at:
                if its:
                    out += [f"**In the place of {to(chart[STAGES[r]][k][0])}:**", ""]
                out += fits(name, r, k)
            other = [x for r, k in at for x in chart[STAGES[r]][k] if x != name]
            if not its:
                out += [f"Into the Storm alternative for the same place: {', '.join(to(x) for x in other)}.", ""]
            out += ([c["note"], ""] if c.get("note") else []) + [chart_source, ""]
        pages[dirs[1] / f"{choice_slug(name)}.md"] = out
    for st in path["stages"]:
        name = st["name"]
        out = front(name, choice_slug(name), "index", ["origin-path", "index"], ["rt"],
                    [f"rt/{x['book']} p{x['page']}" for x in st["intro"]] + ([] if name == "Lineage" else ["rt/rt-corerulebook p17", "rt/rt-intothestorm p17"]), today)
        out += [f"# {name}", "", st["lead"], ""]
        if name == "Lineage":
            out += ["## Choices", "", "| Choice | XP cost |", "|---|---|"]
            for c in path["choices"]:
                if c["stage"] == name:
                    out.append(f"| {to(c['name'])} | {min(costs[c['name']])}–{max(costs[c['name']])} |")
            out += [""]
        else:
            out += ["## Choices", "", "In the order of the chart. From one stage to the next you may go to the choice straight below or to one beside it.", "",
                    "| Place | Core Rulebook | Into the Storm alternative |", "|---|---|---|"]
            out += [f"| {k} | {to(cell[0])} | {', '.join(to(x) for x in cell[1:]) or '—'} |" for k, cell in enumerate(chart[name], 1)]
            out += ["", "The Core Rulebook choices are free. Those from Into the Storm cost xp.", ""]
            out += [f"{to('Fear')} (Into the Storm) can replace any of these.", ""] if name == "Motivation" else []
            out += [chart_source, ""]
        for x in st["intro"]:
            sec = section(paras(x["book"]), x["page"], x.get("last", x["page"]), x["start"], x["stop"])
            out += [f"## {'About this stage' if x['book'] == 'rt-corerulebook' or name == 'Lineage' else 'The Into the Storm choices'}", ""]
            out += spaced([re.sub(r"^#+ (.*)$", lambda m: "### " + m[1].capitalize(), y) for y in join([y for _, y in sec])]) + [cite(x["book"], x["page"], x.get("last", x["page"])), ""]
        pages[dirs[1] / f"{choice_slug(name)}.md"] = out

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
