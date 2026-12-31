#!/usr/bin/env python3
"""build_background_pages.py -- entities/background-packages/SLUG.md: one page per Dark Heresy background package, plus an index.

What to read is in data/background_packages.json (pages, headings, careers and home worlds that may take it). A heading or
paragraph that is not found stops the build. build_career_pages.py and build_origin_pages.py call links() for the links back.

Usage: python scripts/build_background_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_item_pages import not_official, slugify, source_label  # noqa: E402
from build_talent_pages import key  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FOLDER, INDEX = "background-packages", "background-packages"
RULES = ("dh1-the-inquisitor-s-handbook", 27)
SPELT = {"Unshakable Faith": "Unshakeable Faith"}
HEAD = re.compile(r"(Career|Home World|Package Cost|Cost|Requirements?|Special): ?")


def packages(out):
    """data/background_packages.json with a slug each; a name that another page has gets "-background"."""
    taken = {f.stem for f in out.rglob("*.md") if f.parent.name != FOLDER} | {INDEX}
    packs = json.loads((ROOT / "data/background_packages.json").read_text())
    for p in packs:
        s = slugify(p["name"])
        p["slug"] = s + ("-background" if s in taken else "")
    return packs


def links(out, kind, name):
    """Links back from the page of a career or home world ("careers" / "worlds")."""
    return [f"[{p['name']}](../{FOLDER}/{p['slug']}.md)" for p in sorted(packages(out), key=lambda p: slugify(p["name"])) if name in p[kind]]


def names(folder):
    """{title: link} of the entries in a folder; general rules pages (using-talents.md, title without quotes) are not entries"""
    out = {}
    for f in folder.glob("*.md"):
        head = f.read_text().split("\n---", 1)[0]
        if "\ntype: rules\n" not in head:
            title = re.search(r"(?m)^title: (.*)$", head)[1]
            out[json.loads(title) if title.startswith('"') else title] = f"../{folder.name}/{f.name}"
    return out


def linker(table):
    pat = re.compile(r"(?<![\w\[])(" + "|".join(re.escape(n) for n in sorted(table, key=len, reverse=True)) + r")(?![\w\]])")

    def go(text):
        seen = set()

        def one(m):
            if m[1] in seen:
                return m[0]
            seen.add(m[1])
            return f"[{m[1]}]({table[m[1]]})"
        return pat.sub(one, text)
    return go


def paragraphs(sec):
    """Join what a column or page break cut in two."""
    out = []
    for x in sec:
        short = out and HEAD.match(out[-1]) and len(out[-1]) < 100                     # "Requirements: Void Born Homeworld"
        if out and not short and not re.search(r"[.!?:”\"…]$", out[-1]) and not out[-1].startswith(("#", "–", "—")) and not x.startswith("#") and not HEAD.match(x):
            out[-1] += " " + x
        else:
            out.append(x)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    from build_origin_pages import load, section, spaced
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    today, folder, books, pages = dt.date.today().isoformat(), args.out / FOLDER, {}, {}
    packs = packages(args.out)
    talents = names(args.out / "talents")
    talents.update({a: talents[b] for a, b in SPELT.items() if b in talents and a not in talents})
    talent, trait = linker(talents), linker(names(args.out / "traits"))

    def paras(b):
        if b not in books:                                   # The Inquisitor's Handbook: page number at the end of a page
            books[b] = [(p, re.sub(rf" {p - 1}$", "", x)) for p, x in load(args.raw_dir, meta[b])]
        return books[b]
    lab = lambda b: source_label({"slug": b, "line": meta[b]["line"]}, meta) + not_official({"slug": b}, meta)      # noqa: E731
    cite = lambda b, p, q: f"_Source: {lab(b)}, p. {p}" + (f"–{q}" if q != p else "") + "_"                          # noqa: E731
    career = lambda n: f"[{n}](../careers/{slugify(n)}-dh1.md)"                                                     # noqa: E731
    world = lambda n: f"[{n}](../home-worlds/{slugify(n)}.md)"                                                      # noqa: E731

    def rule(label, text):
        if label.startswith(("Talent", "Additional Talent")):
            return talent(text)
        if label.startswith("Trait"):
            return trait(text)
        return " ".join(talent(s) if re.search(r"\b[Tt]alents?\b", s) else trait(s) if re.search(r"\b[Tt]raits?\b", s) else s for s in re.split(r"(?<=[.!?]) (?=[A-Z])", text))

    def effects(text):
        """"Skills: ... Talents: ..." -> [(label, text)]"""
        at = list(re.finditer(r"(?:^|(?<=[.!?:)] )|(?<=[.!?]” ))([A-Z][\w’' \-]{2,40}\??(?: \(Trait\))?): ?(?=\S)", text))
        at = [m for m in at if not re.match(r"Roll once|The character gains|You may never", m[1])]          # sentences, not labels
        if not at or at[0].start() > 0:
            raise SystemExit(f"effects not read: {text[:200]!r}")
        return [(m[1], text[m.end():n.start() if n else len(text)].strip()) for m, n in zip(at, at[1:] + [None])]

    for e in packs:
        b, name, facts, boxes, text = e["book"], e["name"], {}, [], []
        if e.get("fan"):
            sec = [x for p, x in paras(b) if e["first"] <= p <= e["last"]]
            n = next(i for i, x in enumerate(sec) if x.startswith("New Background Package:"))
            m = re.match(r"New Background Package: .+? Cost: (\d+) ((?:Additional )?Skills \(Choose \d\)): (.+?) ((?:Additional )?Talents \(Choose \d\)): (.+?) Gear: (.+?) Special: (.+)$", sec[n])
            if not m:
                raise SystemExit(f"{name}: package not read")
            facts["Cost"] = f"{m[1]} xp"
            got = [(m[2], m[3]), (m[4], m[5]), ("Gear", m[6]), ("Special", m[7])]
            own = {key(name), key(name) + "s", key(e.get("title", name))}                    # the title, printed anywhere on the page
            text = [x for x in sec[:n] if key(x) not in own]
            i = next(i for i, x in enumerate(text) if x.startswith("–"))                    # who said the quote runs into the text
            rest = " ".join(text[i:i + 3])
            if not rest.startswith(e["credit"]):
                raise SystemExit(f"{name}: credit not found: {rest[:120]!r}")
            quote = " ".join(text[:i])
            text = [quote if quote.startswith("“") else "“" + quote, e["credit"], rest[len(e["credit"]):].strip()] + text[i + 3:]
            for h in e["heads"]:
                text[text.index(h)] = "#### " + h
            text = paragraphs(text)
        else:
            sec = [x for _, x in section(paras(b), e["first"], e["last"], e["start"], e["stop"])]
            for a in e.get("drop", []):
                n = next((i for i, x in enumerate(sec) if x.startswith(a)), None)
                if n is None:
                    raise SystemExit(f"{name}: drop not found: {a!r}")
                del sec[n]
            if e.get("cut"):                                 # a table given in the data
                i, j = (next(i for i, x in enumerate(sec) if x.startswith(a)) for a in e["cut"])
                del sec[i:j + 1]
            parts, cur = {"": []}, ""
            for x in sec:
                if x.startswith("#"):
                    cur = key(x)
                    if cur != "effects" and cur not in {key(h) for h in e.get("boxes", {})}:
                        raise SystemExit(f"{name}: unexpected heading {x!r}")
                    parts[cur] = []
                else:
                    parts[cur].append(x)
            for x in paragraphs(parts[""]):
                while m := HEAD.match(x):
                    k = m[1].replace("Package ", "")
                    v = re.match(r"\d+ ?xp\.?" if k == "Cost" else r".*?(?= (?:Package )?Cost:| Special:| Requirements?:|$)", x[m.end():], re.I)
                    facts[k] = re.sub(r"(\d+) ?xp\.?", r"\1 xp", v[0], flags=re.I).strip()
                    x = x[m.end() + v.end():].strip()
                if x:
                    text.append(x)
            fx = " ".join(parts["effects"])
            m = re.match(r"Apply all of the following(?: \w+)? to (?:your|the) character\s*[:.]?-? ?", fx)
            if not m or "Cost" not in facts:
                raise SystemExit(f"{name}: no effects or cost: {fx[:80]!r} {facts}")
            got = effects(fx[m.end():])
            boxes = [(t, " ".join(parts[key(h)])) for h, t in e.get("boxes", {}).items()]
        e["cost"], e["said"] = facts["Cost"], facts.get("Career", "")
        e["need"] = ", ".join(map(world, e["worlds"])) or "—"
        e["who"] = ", ".join(map(career, e["careers"])) or ("not stated" if e.get("fan") else (e["said"].rstrip(".") if e["said"] and not re.search("(?i)home", e["said"]) else "Any"))
        e["labels"] = [k for k, _ in got]
        tags = ["background-package"] + (["fan-made"] if e.get("fan") else [])
        out = ["---", f"title: {json.dumps(name, ensure_ascii=False)}", f"slug: {e['slug']}", "type: background-package", f"created: {today}", f"updated: {today}", "lines: [dh1]",
               f"tags: [{', '.join(tags + ['line-dh1'])}]", "sources:"] + [f'  - "dh1/{b} p{p}"' for p in range(e["first"], e["last"] + 1)] + ["---", "", f"# {name}", ""]
        if e.get("fan"):
            out += [f"> **Fan-made:** this package is not from an official rulebook. It appears only in {lab(b)}.", ""]
        out += [f"Dark Heresy [background package]({INDEX}.md), chosen at character creation and paid for with starting experience.", "", "## Requirements", "",
                f"- **Cost:** {e['cost']}", f"- **Career:** {e['who']}"] + ([f"- **Home world:** {e['need']}"] if e["worlds"] else []) + ([f"- **Special:** {rule('', facts['Special'])}"] if facts.get("Special") else [])
        out += ["", "## Effects", ""]
        for k, v in got:
            if "•" in v:
                a, *items = [x.strip() for x in v.split("•")]
                out += [f"**{k}:** {rule(k, a)}", ""] + [f"- {rule(k, x)}" for x in items] + [""]
            else:
                out += [f"**{k}:** {rule(k, v)}", ""]
        for t in e.get("tables", []):
            out += [f"### {t['title']}", "", "| " + " | ".join(t["head"]) + " |", "|" + "---|" * len(t["head"])] + ["| " + " | ".join(r) + " |" for r in t["rows"]] + [""]
        for t, x in boxes:
            a, *items = [y.strip() for y in x.split("•")]
            out += [f"### {t}", "", rule("", a), ""] + [f"- {y}" for y in items] + ([""] if items else [])
        out += ["## Background", ""] + spaced([y for x in text for y in re.split(r"(?<=”) (?=[–—])", x)]) + [cite(b, e["first"], e["last"])]
        pages[folder / f"{e['slug']}.md"] = out

    b, p = RULES
    sec = [x for q, x in paras(b) if q == p]
    i = next(i for i, x in enumerate(sec) if x.startswith("The following section details"))
    j = max(i for i, x in enumerate(sec) if key(x) == "usingbackgroundpackages")
    k = next(i for i, x in enumerate(sec) if key(x).startswith("adeptsknowledge"))
    rules = paragraphs([x for x in sec[i:j] if not x.startswith("#")] + [x for x in sec[j + 1:k]])
    out = ["---", 'title: "Background Packages"', f"slug: {INDEX}", "type: index", f"created: {today}", f"updated: {today}", "lines: [dh1]", "tags: [background-package, index, line-dh1]", "sources:",
           f'  - "dh1/{b} p{p}"', "---", "", "# Background Packages", "", "Optional packages for Dark Heresy characters, one per character.", ""]
    for bk in dict.fromkeys(e["book"] for e in packs):
        out += [f"## {lab(bk)}", "", "| Package | Cost | Career | Home world |", "|---|---|---|---|"]
        out += [f"| [{e['name']}]({e['slug']}.md) | {e['cost']} | {e['who']} | {e['need']} |" for e in packs if e["book"] == bk] + [""]
    out += ["See also [Survivor of the Red Cages](../campaign-packages/survivor-of-the-red-cages-dh1.md), a campaign package that can also be used as a background package.", "",
            "## Using background packages", ""] + spaced(rules) + [cite(b, p, p)]
    pages[folder / f"{INDEX}.md"] = out

    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)                # only now: a failed check leaves the old pages alone
    for f, x in pages.items():
        write_page(f, "\n".join(x).rstrip() + "\n", previous.get(f))
    print(f"{len(packs)} background packages and an index")
    print("effect labels:", ", ".join(sorted({k for e in packs for k in e["labels"]})))
    return 0


if __name__ == "__main__":
    sys.exit(main())
