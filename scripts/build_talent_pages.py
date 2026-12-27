#!/usr/bin/env python3
"""build_talent_pages.py -- entities/talents/SLUG.md from raw/LINE/BOOK/tables/BOOK-talents.json (extract_talents.py)

One page per talent; a talent taken in groups (Resistance (Cold), Weapon Training (Bolt)) is one page listing its
specialisations (user decision). Differences between game lines are shown on the page: a requirements table with a row
per source, then the rules text of the earliest official source, then each source whose text differs.
data/talent_aliases.json joins spelling variants; similar names are only reported, in logs/talent_merge_review.txt.

Usage: python scripts/build_talent_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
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
from build_item_pages import (LINE_NAMES, LINE_ORDER, REPRINT, display_heading, md_cell, order_key, slugify,  # noqa: E402
                              source_label, word_sim)
from page_io import snapshot, write_page  # noqa: E402

FIELDS = [("tier", "Tier"), ("prerequisites", "Prerequisites"), ("aptitudes", "Aptitudes"), ("alignment", "Alignment"),
          ("career", "Career"), ("replaces", "Replaces")]


FAN = json.loads((Path(__file__).resolve().parent.parent / "data/talent_fan_reprints.json").read_text())


def key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def title(name: str) -> str:
    name = re.sub(r"(?i)\b(tormentor) s\b", r"\1's", name)          # RT Soul Reaver: apostrophe missing in the text layer
    name = re.sub(r"(?i)\s*\(talent of reputation and power\)", "", name)
    name = re.sub(r"^\W*\*", "", name).replace("’", "'").replace("‘", "'")
    words = display_heading(name.lower()).split()
    small = {"a", "an", "and", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with", "is", "at"}
    out = [w.lower() if i and w.lower() in small else w for i, w in enumerate(words)]
    s = re.sub(r"-([a-z])", lambda m: "-" + m[1].upper(), " ".join(out)).rstrip(" :")
    s = {"One-On-One": "One-on-One", "Lock on": "Lock On"}.get(s, s)
    return s[:1].upper() + s[1:]


def whole_sentences(text: list[str]) -> list[str]:
    """Join a paragraph the column or page break cut in two."""
    out: list[str] = []
    for t in text:
        if out and not re.search(r"[.!?:;)”’\"*|]$", out[-1]) and not t.startswith(("|", "•", "Special:", "Talent Use:", "Effect:")):
            out[-1] += ("" if re.search(r"[a-z]-$", out[-1]) else " ") + t
        else:
            out.append(t)
    return out


def value(v: str | None) -> str:
    return (v or "").strip().rstrip(".:").strip()


def label(a, meta, multi) -> str:
    s = source_label(a, meta)
    return f"{s} (as {a['printed']})" if a["printed"] in multi else s


def cite(a, meta) -> str:
    """Source and page; a book that is not official says what it is: "RT The Fringe is Yours, p. 8 (fan)"."""
    return f"{source_label(a, meta)}, p. {a['page']}" + ("" if a["authority"] == "official" else f" ({a['authority']})")


def render(name, apps, slug, meta, today, noun="talent", tags=(), intro=(), alike=None) -> str:
    """Also used by build_trait_pages.py (noun="trait"; tags and intro: extra tags and lines under the title)
    and build_quality_pages.py (alike: its own test for "same text")."""
    alike = alike or (lambda a, b: word_sim(a, b) >= REPRINT)
    lines = sorted({a["line"] for a in apps}, key=LINE_ORDER.index)
    fan = all(a["authority"] == "fan" for a in apps)
    groups = [a for a in apps if value(a.get("groups"))]
    tags = [noun, *tags] + (["talent-group"] if groups else []) + [f"line-{x}" for x in lines] + (["fan-made"] if fan else [])
    srcs = list(dict.fromkeys(f"{a['line']}/{a['slug']} p{a['page']}" for a in apps))
    aka = sorted({a["printed"] for a in apps if key(a["printed"]) != key(name)})
    out = ["---", f"title: {json.dumps(name, ensure_ascii=False)}", f"slug: {slug}", f"type: {noun}", f"created: {today}",
           f"updated: {today}", f"lines: [{', '.join(lines)}]", f"tags: [{', '.join(tags)}]"]
    if fan:
        out.append("authority: fan")
    out += ["sources:"] + [f'  - "{x}"' for x in srcs]
    if aka:
        out.append("aliases: [" + ", ".join(json.dumps(x, ensure_ascii=False) for x in aka) + "]")
    out += ["---", "", f"# {name}", ""]
    if fan:
        books = list(dict.fromkeys(source_label(a, meta) for a in apps))
        out += [f"> **Fan-made:** this {noun} is not from an official rulebook. It appears only in {' and '.join(books)}.", ""]
    out += intro
    cols = [(f, h) for f, h in FIELDS if (f == "prerequisites" and noun == "talent") or any(value(a.get(f)) for a in apps)]
    out += ["## Requirements by game line" if cols else "## Sources", ""]
    out += ["| " + " | ".join(["Source", "Page", "Authority"] + [h for _, h in cols]) + " |", "|" + "---|" * (len(cols) + 3)]
    for a in apps:
        out.append(f"| {md_cell(label(a, meta, aka))} | {a['page']} | {a['authority']} |"
                   + "".join(f" {md_cell(value(a.get(f)))} |" for f, _ in cols))
    out.append("")
    if groups:
        out += ["## Specialisations", ""] + [f"- **{label(a, meta, aka)}:** {value(a['groups'])}" for a in groups] + [""]
    out += ["## Rules text", ""]
    shown = []               # [text, appearance, [sources with the same text]]
    for a in apps:
        text = " ".join(a["text"])
        if not text:
            continue
        if shown and a["slug"] in FAN.get(name, {}):
            shown[0][2].append(a)
            continue
        same = next((x for x in shown if x[1]["printed"] == a["printed"] and alike(x[0], text)), None)
        if same:
            same[2].append(a)
        else:
            shown.append([text, a, []])
    if not shown:
        out += ["_No rules text in source._", ""]
    per_line = [x[1]["line"] for x in shown]
    for n, (_, a, same) in enumerate(shown):
        if n or a["printed"] in aka:
            head = LINE_NAMES[a["line"]]
            if per_line.count(a["line"]) > 1:
                head += " – " + source_label(a, meta).split(" ", 1)[1]
            if a["printed"] in aka:
                head += f": {a['printed']}"
            if a["authority"] != "official":
                head += f" ({a['authority']})"
            out += [f"### {head}", ""]
        for t in a["text"]:
            out += [t, ""]
        out += [f"_Source: {cite(a, meta)}_", ""]
        if same:
            fan_copy = [b for b in same if b["slug"] in FAN.get(name, {})]
            exact = [b for b in same if b not in fan_copy]
            if exact:
                out += ["Same text in: " + "; ".join(cite(b, meta) for b in exact) + ".", ""]
            for b in fan_copy:
                out += [f"Reprinted in shorter form in {cite(b, meta)}. {FAN[name][b['slug']]}".rstrip(), ""]
    return "\n".join(out).rstrip() + "\n"


# Categories a career table sells as one advance ("Faith Talent"): page title -> (name in the tables, text, [(heading, {book: pages}, [more names])]).
# A talent belongs to a heading when one of its entries is printed on those pages.
CATEGORIES = {
    "Faith Talents": ("Faith Talent", "Career tables sell these as \"Faith Talent\": the character picks one whose prerequisites he meets. All of them require "
                      "[Pure Faith](pure-faith.md). The DH1 Inquisitor's Handbook and DH1 Blood of Martyrs each have their own set; Blood of Martyrs says "
                      "its rules stand alone, and that the GM may mix the two.",
                      [("Basis", {}, ["Pure Faith"]),
                       ("The Emperor's Sign (DH1 Blood of Martyrs)", {"dh1-blood-of-martyrs": (104, 105, 106)}, []),
                       ("The Emperor's Mercy (DH1 Blood of Martyrs)", {"dh1-blood-of-martyrs": (107, 108, 109)}, []),
                       ("The Emperor's Wrath (DH1 Blood of Martyrs)", {"dh1-blood-of-martyrs": (110, 111, 112)}, []),
                       ("DH1 The Inquisitor's Handbook", {"dh1-the-inquisitor-s-handbook": (52,)}, []),
                       ("Rogue Trader", {}, ["The Emperor Protects"])]),
    "Eldar Talents": ("Eldar Talent", "The Path of the Outcast and Path of the Seer tables sell these as \"Eldar Talent\". The guide's own list of Eldar "
                      "Talents is meant: any talent below whose prerequisites the character meets, and nearly all of them require an Eldar.",
                      [("RT Eldar Character Guide (fan)", {"rt-eldar-character-guide": (42, 43, 44)}, [])]),
}


def category_pages(pages, folder, previous, today):
    """entities/talents/faith-talents.md, eldar-talents.md; every member gets the category's tag. {talent key: tag}"""
    tags = {}
    for title_, (sold_as, text, parts) in CATEGORIES.items():
        slug, body, srcs, lines, fan = slugify(title_), [], [], [], True
        for head, books, names in parts:
            hit = [p for p in pages.values() if p["name"] in names or any(a["page"] in books.get(a["slug"], ()) for a in p["apps"])]
            if not hit or len(names) > len([p for p in hit if p["name"] in names]):
                raise SystemExit(f"{title_}: {head}: talents not found")
            body += [f"## {head}", ""]
            for p in sorted(hit, key=lambda p: p["name"]):
                apps = [a for a in p["apps"] if a["page"] in books.get(a["slug"], ())] or p["apps"]
                srcs += [f"{a['line']}/{a['slug']} p{a['page']}" for a in apps]
                lines += [a["line"] for a in apps]
                fan = fan and all(a["authority"] == "fan" for a in apps)
                body.append(f"- [{p['name']}]({p['slug']}.md) — {value(apps[0].get('prerequisites')) or 'no prerequisites'}")
                tags[key(p["name"])] = slug[:-1]
            body.append("")
        head = ["---", f"title: {json.dumps(title_)}", f"slug: {slug}", "type: talent-category", f"created: {today}", f"updated: {today}",
                f"lines: [{', '.join(sorted(set(lines), key=LINE_ORDER.index))}]", f"tags: [talent-category{', fan-made' if fan else ''}]"]
        head += (["authority: fan"] if fan else []) + ["sources:"] + [f'  - "{x}"' for x in dict.fromkeys(srcs)]
        head += [f"aliases: [{json.dumps(sold_as)}]", "---", "", f"# {title_}", "", text, ""]
        write_page(folder / f"{slug}.md", "\n".join(head + body).rstrip() + "\n", previous.get(folder / f"{slug}.md"))
    return tags


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--aliases", type=Path, default=Path("data/talent_aliases.json"))
    ap.add_argument("--review", type=Path, default=Path("logs/talent_merge_review.txt"))
    args = ap.parse_args()
    alias = {key(k): [v] if isinstance(v, str) else v for k, v in json.loads(args.aliases.read_text()).items() if k != "_comment"}
    meta, pages, used = {}, {}, set()
    for r in json.loads(args.manifest.read_text()):
        f = args.raw_dir / r["line"] / r["slug"] / "tables" / f"{r['slug']}-talents.json"
        if not r["include"] or not f.exists():
            continue
        meta[r["slug"]] = r
        for t in json.loads(f.read_text())["talents"]:
            printed = title(t["name"])
            if key(printed) in alias:
                used.add(key(printed))
            for name in alias.get(key(printed), [printed]):
                if name == f"{printed} (Ascension)":        # our own suffix, not a different printed name
                    printed = name
                pages.setdefault(key(name), {"name": name, "apps": []})["apps"].append(
                    {**t, "text": whole_sentences(t["text"]), "printed": printed, "line": r["line"], "slug": r["slug"], "authority": r["authority"], "priority": r["priority"]})
    unused = set(alias) - used - {key("Unshakable Faith")}
    if unused:
        print("WARNING unused aliases:", sorted(unused))
    taken = {p.stem for p in args.out.rglob("*.md") if p.parent.name not in ("talents", "traits")}
    folder = args.out / "talents"
    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)
    today = dt.date.today().isoformat()
    for p in pages.values():
        p["apps"].sort(key=order_key)
        slug = slugify(p["name"])
        slug += "-talent" if slug in taken else ""
        p["slug"] = slug
    tags = category_pages(pages, folder, previous, today)
    for k, p in pages.items():
        slug = p["slug"]
        path = folder / f"{slug}.md"
        write_page(path, render(p["name"], p["apps"], slug, meta, today, tags=[tags[k]] if k in tags else []), previous.get(path))
    ks = sorted(pages)
    near = [f"{pages[a]['name']}  |  {pages[b]['name']}" for i, a in enumerate(ks) for b in ks[i + 1:]
            if difflib.SequenceMatcher(None, a, b).ratio() >= 0.86]
    args.review.write_text("Talents with similar names (NOT merged). Add to data/talent_aliases.json to merge.\n\n" + "\n".join(near) + "\n")
    n = sum(len(p["apps"]) for p in pages.values())
    print(f"{len(pages)} talent pages from {n} entries in {len(meta)} books; "
          f"{sum(len({a['line'] for a in p['apps']}) > 1 for p in pages.values())} in 2+ lines; {len(near)} similar names -> {args.review}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
