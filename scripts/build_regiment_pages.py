#!/usr/bin/env python3
"""build_regiment_pages.py -- entities/regiments/NAME-ow.md: the ready-made regiments of Only War, and an index.

One page per regiment from data/ow_regiments.json. The rules box and the list of creation choices stand in the middle of the
running text in the books; they are taken out and put on top. A rule or heading that is not found stops the build.
The hand-written notes of Hammer of the Emperor come from data/ow_notes.json (scripts/read_tilted_notes.py).

Usage: python scripts/build_regiment_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_background_pages import linker, names  # noqa: E402
from build_item_pages import not_official, slugify, source_label  # noqa: E402
from build_origin_pages import front, join, load, spaced  # noqa: E402
from build_talent_pages import key, title as nice  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FOLDER, ERRATA = "regiments", "ow-only-war-living-errata-v1-0-hqfin"
RULES = ["Characteristic Modifiers", "Starting Aptitudes", "Starting Skills", "Starting Talents", "Starting Traits", "Wounds", "Standard Regimental Kit", "Favoured Weapons"]
RULE = r"Characteristic Modifiers|Starting Aptitudes?|Starting Skills|Start?ing Talents|Starting Traits|(?:Starting )?Wounds|Standard Regimental Kit|Favoured Weapons?"
CHOICE = re.compile(r"(Home World|Commanding Officer|Regiment Type|Doctrines|Drawback|Standard Regimental Kit|Total Cost): ")
SAME = {"Starting Aptitude": "Starting Aptitudes", "Staring Talents": "Starting Talents", "Starting Wounds": "Wounds", "Favoured Weapon": "Favoured Weapons"}
UNFINISHED = re.compile(r"[^.!?:”\"…)]$")


def cut(text, pattern):
    """"Label: text Label: text" -> [(label, text)]; what stands before the first label is dropped."""
    at = list(pattern.finditer(text))
    return [(m[1], text[m.end():n.start() if n else len(text)].strip()) for m, n in zip(at, at[1:] + [None])]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    every = json.loads((ROOT / "data/ow_regiments.json").read_text())["regiments"]
    notes = json.loads((ROOT / "data/ow_notes.json").read_text())
    today, books, pages, folder = dt.date.today().isoformat(), {}, {}, args.out / FOLDER

    def paras(b):
        if b not in books:
            books[b] = load(args.raw_dir, meta[b])
        return books[b]
    lab = lambda b: source_label({"slug": b, "line": meta[b]["line"]}, meta) + not_official({"slug": b}, meta)      # noqa: E731
    cite = lambda b, p, q: f"_Source: {lab(b)}, p. {p}" + (f"–{q}" if q != p else "") + "_"                          # noqa: E731
    slug = lambda n: slugify(n) + "-ow"                                                                             # noqa: E731
    talents, traits = names(args.out / "talents"), names(args.out / "traits")
    for c in ("Strength", "Toughness"):
        traits[f"Unnatural {c}"] = traits["Unnatural Characteristic"]
    talent, trait, world = linker(talents), linker(traits), linker({**names(args.out / "home-worlds"), "Ogryn world": "../home-worlds/ogryn-world.md"})

    def options(*files):
        """Links to the options on the regiment creation pages, which have to be built before."""
        t = {}
        for f in files:
            for h in re.findall(r"(?m)^### (.*)$", (args.out / "regiment-creation" / f"{f}.md").read_text()):
                t[h] = f"../regiment-creation/{f}.md#" + re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-")
        for n, real in (("Drop Infantry", "Drop Troops"), ("Rough Riders", "Rough Rider Regiment"), ("Rough Rider", "Rough Rider Regiment"), ("Iconoclast", "Iconoclasts"), ("Close-Quarters Battle", "Close Quarters Battle")):
            if real in t:                                    # as the regiments' own pages write them
                t[n] = t[real]
        return linker(t)
    chosen = {"Home World": world, "Commanding Officer": options("commanding-officers"), "Regiment Type": options("regiment-types"),
              "Doctrines": options("training-doctrines", "special-equipment-doctrines"), "Drawback": options("drawbacks")}

    points = {}                                              # (page, anchor) -> cost, from the tables of the creation pages
    for f in ("commanding-officers", "regiment-types", "training-doctrines", "special-equipment-doctrines", "drawbacks"):
        for a, c in re.findall(r"(?m)^\| \[[^\]]+\]\(#([^)]+)\) \| (\d+)", (args.out / "regiment-creation" / f"{f}.md").read_text()):
            points[f, a] = -int(c) if f == "drawbacks" else int(c)

    def total(ch):
        """What the choices cost by the creation rules."""
        n = int(re.match(r"\d+", ch.get("Standard Regimental Kit", "0"))[0])
        for h, v in ch.items():
            if h == "Home World":
                w = re.search(r"\]\(\.\./home-worlds/([^)]+)\)", world(v))
                n += int(re.search(r"(?s)\n## Only War\n.*?\*\*Cost:\*\* (\d+)", (args.out / "home-worlds" / w[1]).read_text())[1])
            elif h in chosen:
                links = re.findall(r"regiment-creation/([\w-]+)\.md#([^)]+)\)", chosen[h](v))
                if len(links) != (v.count(", ") + 1 if h == "Doctrines" else 1):
                    raise SystemExit(f"choice without a page: {h}: {v}")
                n += sum(points[x] for x in links)
        return n

    for e in every:
        name, b = e["name"], e["book"]
        mine = [n for n in notes if n["book"] == b and e["first"] <= n["page"] <= e["last"]]
        drop = {(n["page"], d) for n in mine for d in n["drop"]}
        text = "\n".join(x for p, x in paras(b) if e["first"] <= p <= e["last"] and (p, x[:60]) not in drop)
        for a, new in e.get("edit", []):
            if text.count(a) != 1:
                raise SystemExit(f"{name}: edit found {text.count(a)} times: {a!r}")
            text = text.replace(a, new)
        xs = text.split("\n")
        if "start" in e:
            n = next(n for n, x in enumerate(xs) if x.startswith("#") and key(x) == key(e["start"])) + 1
        else:
            n = 0
            while xs[n].startswith("## "):
                n += 1
            if key("".join(xs[:n])).removeprefix("the") != key(name):
                raise SystemExit(f"{name}: title not read: {xs[:n]}")
        quote = []
        if not e.get("noquote"):
            c = e.get("credit", 1)
            who = " ".join(xs[n + 1:n + 1 + c])
            if not xs[n].startswith("“") or not re.match(r"[–—]", who):
                raise SystemExit(f"{name}: quote not read: {xs[n][:60]!r} {who[:60]!r}")
            quote = [xs[n], "", re.sub(r"^[–—]\s*", "–", re.sub(r"(?<=\.) [A-Z]$", "", who)), ""]
            n += 1 + c
        parts, rules, choices, skip = [["", []]], "", "", False
        stop = key(e["stop"]) if "stop" in e else None
        i = n
        while i < len(xs):
            x = xs[i]
            i += 1
            if x.startswith("#"):
                h = x.lstrip("# ")
                skip = "Inscribed" in h
                if stop and key(h) == stop:
                    break
                if not skip and not re.match(r"(.* )?Regiment Rules$|Creating the ", h, re.I) or "Verhastites" in h or "Belladon" in h:
                    parts.append([h, []])
            elif skip:
                continue
            elif "Characteristic Modifiers:" in x:
                if rules:
                    raise SystemExit(f"{name}: two rules boxes")
                rules = " ".join([x] + xs[i:i + e.get("more", 0)])
                i += e.get("more", 0)
            elif x.startswith("The rules ") and "Home World: " in x:
                if choices:
                    raise SystemExit(f"{name}: two lists of choices")
                choices = x
            else:                                            # a paragraph that starts in the middle of a sentence belongs to the one a box cut off
                to = parts[-1][1]
                if re.match(r"[a-z(]", x) and not (to and UNFINISHED.search(to[-1])):
                    to = next((q[1] for q in reversed(parts) if q[1] and UNFINISHED.search(q[1][-1])), to)
                to.append(x)
        pattern = re.compile("(" + RULE + "".join("|" + re.escape(t) for t in e["traits"]) + r"):\s?")
        got = [(SAME.get(h, h), re.sub(r"\+ (?=\d)", "+", v)) for h, v in cut(rules, pattern)]
        f = dict(got)
        own = [(h, v) for h, v in got if h in e["traits"]]
        need = set(RULES) - {"Starting Aptitudes", "Starting Traits", "Wounds"}
        if len(f) != len(got) or need - set(f) or len(own) != len(e["traits"]):
            raise SystemExit(f"{name}: rules not read: {[h for h, _ in got]}")
        ch = dict(cut(choices, CHOICE))
        if {"Home World", "Commanding Officer", "Regiment Type", "Total Cost"} - set(ch):
            raise SystemExit(f"{name}: choices not read: {list(ch)}")
        e.update(f=f, ch=ch)
        sum_, printed = total(ch), int(re.match(r"\d+", ch["Total Cost"])[0])
        if sum_ != printed and e.get("total_differs") != sum_:
            raise SystemExit(f"{name}: choices cost {sum_}, book says {printed}")
        title = f"{name} (OW)"
        out = front(title, slug(name), "ow-regiment", ["regiment"], ["ow"], [f"ow/{b} p{p}" for p in range(e["first"], e["last"] + 1)] + ([f"ow/{ERRATA}"] if e.get("errata") else []), today)
        out += [f"# {title}", "", f"Only War [regiment]({FOLDER}.md)" + (f". The rules are those of the {e['unit']}." if e["unit"] != name else "."), "", "## Rules", ""]
        for h in RULES:
            if h in f:
                v = talent(f[h]) if h == "Starting Talents" else trait(f[h]) if h == "Starting Traits" else f[h]
                out += [f"**{h}:** {v}", ""]
        if own:
            out += ["## Special rules", ""] + [y for h, v in own for y in (f"### {h}", "", v, "")]
        out += ["## How it was created", "", "| Choice | Selected |", "|---|---|"] + [f"| {h} | {chosen[h](v) if h in chosen else v} |" for h, v in ch.items()] + [""]
        if sum_ != printed:
            out += [f"_Note: the book prints a total of {printed}, but these choices cost {sum_} by the creation rules._", ""]
        out += [cite(b, e["first"], e["last"]), ""]
        if e.get("errata"):
            hits = []
            for a in e["errata"]:
                hit = next(((p, x) for p, x in paras(ERRATA) if x.startswith(a)), None)
                if not hit:
                    raise SystemExit(f"{name}: not in the errata: {a!r}")
                hits.append(hit)
            out += ["## Errata", ""] + spaced([x for _, x in hits]) + [cite(ERRATA, hits[0][0], hits[-1][0]), ""]
        out += ["## Description", ""] + quote
        for h, ps in parts:
            if h:
                h = nice(h) if h.isupper() else h
                out += [f"### {re.sub(r'(?<=[0-9])(St|Nd|Rd|Th)\b', lambda m: m[0].lower(), h)}", ""]
            out += spaced(join(ps))
        for m in mine:
            out += [f"### Note printed on p. {m['page']}", ""] + [y for x in m["text"] for y in ("> " + x, ">")][:-1] + [""]
        pages[folder / f"{slug(name)}.md"] = out + [cite(b, e["first"], e["last"]), ""]

    out = front("Regiments (OW)", FOLDER, "index", ["regiment", "index"], ["ow"], [f"ow/{b} p{p}" for b, p in sorted({(e["book"], e["first"]) for e in every})], today)
    out += ["# Regiments (OW)", "", "Ready-made regiments. All characters of a group belong to the same one. To make your own, see [Regiment Creation](../regiment-creation/regiment-creation.md).", "", "| Regiment | Characteristics | Type | Home world | Favoured weapons | Source |", "|---|---|---|---|---|---|"]
    for e in every:
        short = lambda h: re.split(r", but |, all", e["ch"][h])[0]                                                  # noqa: E731
        out.append(f"| [{e['name']}]({slug(e['name'])}.md) | {e['f']['Characteristic Modifiers'].rstrip('.')} | {short('Regiment Type')} | {world(short('Home World'))} | {e['f']['Favoured Weapons'].rstrip('.')} | {lab(e['book'])}, p. {e['first']} |")
    pages[folder / f"{FOLDER}.md"] = out + [""]

    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)                # only now: a failed check leaves the old pages alone
    for f_, x in pages.items():
        write_page(f_, re.sub(r"\n{3,}", "\n\n", "\n".join(x)).rstrip() + "\n", previous.get(f_))
    print(f"{len(every)} regiments and 1 index page")
    return 0


if __name__ == "__main__":
    sys.exit(main())
