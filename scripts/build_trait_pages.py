#!/usr/bin/env python3
"""build_trait_pages.py -- entities/traits/SLUG.md from raw/LINE/BOOK/tables/BOOK-traits.json (extract_traits.py)

One page per trait, laid out like the talent pages (build_talent_pages.render). A trait with a value or a variable part
(Fear (X), Unnatural Characteristic (X), Size) is one page (user decision). A trait of vehicles, mounts, hordes, minions
or daemon engines that shares its name with another kind's trait gets its own page: "Amphibious (Vehicle)".

Usage: python scripts/build_trait_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import difflib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_item_pages import order_key, slugify  # noqa: E402
from build_talent_pages import key, render, title, whole_sentences  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

BRACKET = re.compile(r"\s*\((?:x|variable|horde|tyranid|daemonic shield)\)$", re.I)
APPLIES = {"vehicle": "vehicles", "mount": "mounts", "horde": "Hordes", "minion": "Minions", "daemon engine": "Daemon Engines"}


def page_name(name: str, kind: str) -> str:
    """The title when several kinds share a name; the creature trait keeps the plain name."""
    return name if kind == "creature" or key(name) == key(kind) else f"{name} ({kind.title()})"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--aliases", type=Path, default=Path("data/trait_aliases.json"))
    ap.add_argument("--review", type=Path, default=Path("logs/trait_merge_review.txt"))
    args = ap.parse_args()
    alias = {key(k): v for k, v in json.loads(args.aliases.read_text()).items() if k != "_comment"}
    meta, pages, used = {}, {}, set()
    for r in json.loads(args.manifest.read_text()):
        f = args.raw_dir / r["line"] / r["slug"] / "tables" / f"{r['slug']}-traits.json"
        if not r["include"] or not f.exists():
            continue
        meta[r["slug"]] = r
        for t in json.loads(f.read_text())["traits"]:
            printed = title(BRACKET.sub("", t["name"]))
            name = alias.get(key(printed), printed)
            if key(printed) in alias:
                used.add(key(printed))
            if re.sub(r"\W|s$", "", name.lower()) == re.sub(r"\W|s$", "", printed.lower()):
                printed = name                       # hyphen or plural only: not worth an "as printed" note
            pages.setdefault((key(name), t["kind"]), {"name": name, "apps": []})["apps"].append(
                {**t, "text": whole_sentences(t["text"]), "printed": printed, "line": r["line"], "slug": r["slug"],
                 "authority": r["authority"], "priority": r["priority"]})
    if set(alias) - used:
        print("WARNING unused aliases:", sorted(set(alias) - used))
    kinds: dict[str, set] = {}
    for k, kind in pages:
        kinds.setdefault(k, set()).add(kind)
    taken = {p.stem for p in args.out.rglob("*.md") if p.parent.name != "traits"}
    talents = {key(m[1]): p.name for p in (args.out / "talents").glob("*.md")
               for m in [re.search(r'(?m)^title: "(.*)"$', p.read_text())] if m}
    folder = args.out / "traits"
    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)
    today = dt.date.today().isoformat()
    names = {}
    for (k, kind), p in pages.items():
        name = p["name"]
        if len(kinds[k]) > 1:
            for a in p["apps"]:
                if a["printed"] == name:
                    a["printed"] = page_name(name, kind)
            name = page_name(name, kind)
        names[name] = p
        p["apps"].sort(key=order_key)
        slug = slugify(name)
        slug += "-trait" if slug in taken else ""
        intro = [f"Applies to: {APPLIES[kind]}.", ""] if kind in APPLIES else []
        if kind == "ascended":
            if len(p["apps"]) > 1:                           # same name, other rules: say whose they are
                for a in p["apps"]:
                    a["text"] = [f"**{a['career']}:** {a['text'][0]}", *a["text"][1:]]
            who = [f"[{a['career']}](../careers/{slugify(a['career'])}-dh1.md) ({a['gained']})" for a in p["apps"]]
            intro += ["Ascended Trait of: " + ", ".join(who) + ".", ""]
        others = [n for n in sorted(kinds[k]) if n != kind]
        if others:
            links = []
            for o in others:
                n = page_name(p["name"], o)
                s = slugify(n)
                links.append(f"[{n}]({s + ('-trait' if s in taken else '')}.md)")
            intro += ["Trait of the same name with other rules: " + ", ".join(links) + ".", ""]
        if k in talents:
            intro += [f"Some books print this as a talent: [{p['name']}](../talents/{talents[k]}).", ""]
        path = folder / f"{slug}.md"
        if path.exists():
            raise SystemExit(f"two pages for {path}")
        write_page(path, render(name, p["apps"], slug, meta, today, "trait", [f"{kind.replace(' ', '-')}-trait"], intro),
                   previous.get(path))
    ks = sorted(names)
    near = [f"{a}  |  {b}" for i, a in enumerate(ks) for b in ks[i + 1:]
            if difflib.SequenceMatcher(None, key(a), key(b)).ratio() >= 0.8]
    args.review.write_text("Traits with similar names (NOT merged). Add to data/trait_aliases.json to merge.\n\n" + "\n".join(near) + "\n")
    n = sum(len(p["apps"]) for p in pages.values())
    print(f"{len(pages)} trait pages from {n} entries in {len(meta)} books; "
          f"{sum(len({a['line'] for a in p['apps']}) > 1 for p in pages.values())} in 2+ lines; {len(near)} similar names -> {args.review}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
