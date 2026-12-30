"""build_deed_pages.py -- Deathwatch Deeds (entities/deeds/, one page each and an index) and Chapter Trappings (entities/chapter-trappings/, one page).

Distinctions (entities/distinctions/, one page): Rites of Battle p. 90-98.
Deeds: Rites of Battle p. 75-89, and three "new deeds" in other books. Trappings: SECTIONS. A heading, cost or effect that is not found stops the build.
"""
import argparse
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_background_pages import linker, names  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import slugify, source_label  # noqa: E402
from build_rules_pages import name_of  # noqa: E402
from page_io import heading_anchor, snapshot, write_page  # noqa: E402

RITES = "dw-ritesofbattle"
GROUPS = ["Chapter Deeds", "Campaign Deeds", "Valorous Deeds", "Speciality Deeds", "Deeds of Disdain"]
BOXES = {"USES FOR CHAPTER DEEDS": "", "ADVENTURE SEEDS FOR CAMPAIGN DEEDS": "", "ADVENTURE SEEDS FOR DEEDS OF DISDAIN": "",        # sidebar -> its deed; "": on the index
         "WHISPERS OF RUIN TO COME": "ACHEROS SALIENT: THE SPECTRE OF VANITY", "CREATING A RELIC": "RECLAIMING THE LOST"}
BACK = {"there is no place in the Jericho Reach": "CRUSADE REINFORCEMENT"}                # text behind a sidebar -> the deed it goes on with
NEW = [("dw-achilusassault", 24, "The Lord Militant’s Favour", 4), ("dw-achilusassault", 35, "Scout of the Reach", 4), ("dw-jerichoreach", 135, "Commended by General Curas", 1)]
LABELS = "Characteristics|Skills|Talents|Insanity Points|Corruption Points|Squad Mode|Wounds|Gear|Fate Points|Honours|Special Note|Special|Combat|Kill Markers|Missions|Bionics"
SECTIONS = [("dw-corerulebook", 170, 171, "Chapter Trappings", None), (RITES, 52, 52, "Imperial Fists Chapter Trappings", "Imperial Fists"), ("dw-firstfounding", 14, 14, "Iron Hands Chapter Trappings", "Iron Hands"),
            ("dw-firstfounding", 20, 20, "Raven Guard Chapter Trappings", "Raven Guard"), ("dw-firstfounding", 27, 27, "Salamanders Chapter Trappings", "Salamanders"), ("dw-firstfounding", 35, 35, "White Scars Chapter Trappings", "White Scars"),
            ("dw-firstfounding", 105, 105, "Chapter Trappings", None), *(("dw-honourthechapter", p, p + (p == 89), t, c) for p, t, c in (
                (34, "Blood Raven Trappings", "Blood Ravens"), (42, "Red Scorpions Trappings", "Red Scorpions"), (50, "Marines Errant Trappings", "Marines Errant"), (58, "Flesh Tearers Trappings", "Flesh Tearers"),
                (66, "Crimson Fists Trappings", "Crimson Fists"), (74, "Howling Griffons Trappings", "Howling Griffons"), (82, "Novamarines Trappings", "Novamarines"), (89, "Raptors Trappings", "Raptors"),
                (97, "Carcharodons Chapter Trappings", "Carcharodons")))]
WEAPONS = {"Ceremonial Sword", "Sacris Claymore", "Duelling Tulwar"}
SPELT = {"Second-In-Command": "Second-in-Command", "Acheros Salient: the Spectre of Vanity": "Acheros Salient: The Spectre of Vanity"}
sq = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())                                       # noqa: E731


def joined(xs):
    """Join what a column or page break cut in two."""
    out = []
    for x in xs:
        if out and not re.search(r"[.!?:”)]$", out[-1]) and not re.match(r"[–—] ?[A-Z]", out[-1]):      # who said the quote: a paragraph of its own
            out[-1] += ("" if out[-1].endswith("Battle-") else " ") + x
        else:
            out.append(x)
    return out


def split_labels(text):
    at = list(re.finditer(rf"(?:^|(?<= ))({LABELS}): ", text))
    if not at or at[0].start():
        raise SystemExit(f"effects not read: {text[:120]!r}")
    return [(m[1], text[m.end():n.start() if n else len(text)].strip()) for m, n in zip(at, [*at[1:], None])]


def duel(xs):
    """Table 2-1: each number stands behind its text, the 5 is missing (page image)."""
    rows = [x for x in xs if not x.isdigit()]
    if len(rows) != 5 or [x for x in xs if x.isdigit()] != list("1234"):
        raise SystemExit(f"Table 2-1 not read: {xs}")
    for a, b in (("bea ten", "beaten"), ("rever sal", "reversal"), ("Wolves )", "Wolves)"), ("Rulebook )", "Rulebook)")):
        rows = [r.replace(a, b) for r in rows]
    return [f"| {n} | {r} |" for n, r in enumerate(rows, 1)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    today, text = datetime.date.today().isoformat(), {b: paragraphs(args.raw_dir, meta[b]) for b in {RITES, *(n[0] for n in NEW), *(s[0] for s in SECTIONS)}}
    talent = linker(names(args.out / "talents"))
    label = lambda b: source_label({"slug": b, "line": "dw"}, meta)                      # noqa: E731
    cite = lambda b, ps: f"_Source: {label(b)}, p. {min(ps)}" + (f"–{max(ps)}" if max(ps) > min(ps) else "") + "_"      # noqa: E731

    def front(title, slug, kind, src, tags):
        return ["---", f"title: {json.dumps(title, ensure_ascii=False)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", "lines: [dw]", f"tags: [{tags}, line-dw]",
                "sources:", *(f'  - "dw/{b} p{p}"' for b, p in sorted(set(src))), "---", "", f"# {title}", ""]

    def who(kind, v):
        def one(m):
            f = f"careers/{slugify(m[0])}{'-marine' if m[0] == 'Devastator' else ''}-dw.md" if kind == "Speciality" else f"mode-abilities/{slugify(m[0])}-solo-and-squad-mode-abilities-dw.md"
            if not (args.out / f).exists():
                raise SystemExit(f"no page for {kind} {m[0]!r}")
            return f"[{m[0]}](../{f})"
        return re.sub(r"[A-Z][a-z]+(?: [A-Z][a-z]+)*", one, v)

    # Rites of Battle: heading -> paragraphs
    parts, group, cur, on, order = {}, None, None, False, []
    for p, x in text[RITES]:
        if not 75 <= p <= 89:
            continue
        if x.startswith("#"):
            h = x.lstrip("# ").strip()
            if h in GROUPS:
                group = cur = h
            elif sq(h) == "effects":
                cur = (order[-1][0], "effects")
            elif h in BOXES or h in ("USING DEEDS", "EXAMPLE", "Deeds", "Chapter II: The Call of War"):
                cur = h
            else:
                cur = h
                order.append((h, group))
            parts.setdefault(cur, [])
            continue
        to = next((d for a, d in BACK.items() if x.startswith(a)), cur)
        parts[to].append((p, x))
    deeds = []
    for h, g in order:
        body, fx = parts[h], parts[(h, "effects")]
        ps, xs = [p for p, _ in body + fx], [x for _, x in body]
        table = []
        if h == "RITUAL DUEL FIGHTER":
            i = next(i for i, x in enumerate(xs) if x.startswith("Table 2–1"))
            j = next(i for i, x in enumerate(xs) if x.startswith("You have fought one of these duels"))
            table = ["**Table 2–1: Ritual Duel Results**", "", "| d5 Roll | Effect |", "|---|---|", *duel(xs[i + 2:j]), ""]
            xs = xs[:i] + xs[j:]
        xs = joined(xs)
        m = re.match(r"(?:(Chapter|Speciality): (.+?) )?Cost: ?(Free|\d+ ?xp(?: \(300 xp[^)]*\))?)( and must be Rank 2 or higher)? ", xs[0], re.I)
        if not m:
            raise SystemExit(f"{h}: cost not read: {xs[0][:90]!r}")
        xs[0] = xs[0][m.end():]
        f = " ".join(x for _, x in fx)
        if table:
            got = [("", f)]
        else:
            k = re.match(r"Apply all of the following changes to your character: ", f)
            if not k:
                raise SystemExit(f"{h}: effects not read: {f[:90]!r}")
            got = split_labels(f[k.end():])
        need = [(m[1].capitalize(), who(m[1].capitalize(), m[2]))] if m[1] else []
        need += [("Rank", "2 or higher")] if m[4] else []
        box = [(b, parts[b]) for b, d in BOXES.items() if d == h]
        deeds.append(dict(name=SPELT.get(name_of(h), name_of(h)), group=g, book=RITES, pages=ps + [p for _, b in box for p, _ in b], cost=re.sub(r"(\d) ?xp", r"\1 xp", m[3]), need=need, effects=got, table=table, text=xs, boxes=[(name_of(b), joined([x for _, x in y])) for b, y in box]))
    for b, page, name, n in NEW:
        xs = [x for p, x in text[b] if p == page]
        i = next(i for i, x in enumerate(xs) if x.startswith("A Deed is a special benefit"))
        m = re.match(r"A Deed is .*?BATT[Ll][Ee]\. Cost: (\d+) ?xp(?:\nPrerequisites?: (.+?)\n| )(.+?) Effects:\s(.+)$", "\n".join(xs[i:i + n]), re.S | re.I)
        if not m:
            raise SystemExit(f"{name}: not read")
        deeds.append(dict(name=name, group="Deeds from other books", book=b, pages=[page], cost=f"{m[1]} xp", need=[("Prerequisites", m[2])] if m[2] else [], effects=[("", m[4].replace("RiTes of BATTle", "Rites of Battle"))], table=[], text=[m[3]], boxes=[]))
    if len(deeds) != 31:                                     # 7 + 7 + 5 + 6 + 3 in Rites of Battle, 3 in other books
        raise SystemExit(f"{len(deeds)} deeds, expected 31")

    folder, pages = args.out / "deeds", {}
    for d in deeds:
        d["slug"] = slugify(d["name"]) + "-deed"
        out = front(d["name"], d["slug"], "deed", [(d["book"], p) for p in d["pages"]], "deed")
        out += [f"Deathwatch [Deed](deeds.md), bought with starting experience at character creation. A character can have only one. Group: {d['group']}.", "", "## Requirements", "", f"- **Cost:** {d['cost']}", *(f"- **{k}:** {v}" for k, v in d["need"]), "", "## Effects", ""]
        for k, v in d["effects"]:
            out += [f"**{k}:** {talent(v) if k == 'Talents' else v}" if k else talent(v), ""]
        out += [*d["table"], "## Background", "", *(y for x in d["text"] for y in (x, ""))]
        for t, xs in d["boxes"]:
            out += [f"## {t}", "", *(y for x in xs for y in (re.sub(r" (Example: )", r"\n\n**Example:** ", x), ""))]
        pages[folder / f"{d['slug']}.md"] = out + [cite(d["book"], d["pages"])]
    intro = [x for _, x in parts["Deeds"]][2:]
    out = front("Deeds", "deeds", "index", [(d["book"], p) for d in deeds for p in d["pages"]] + [(RITES, 75)], "deed, index") + ["Optional events in the past of a Deathwatch character, bought at character creation.", ""]
    for g in [*GROUPS, "Deeds from other books"]:
        out += [f"## {g}", "", *(y for p, x in parts.get(g, []) for y in (x, "")), "| Deed | Cost | Requirements | Effects on |", "|---|---|---|---|"]
        out += [f"| [{d['name']}]({d['slug']}.md) | {d['cost']} | {'; '.join(v if k in ('Chapter', 'Speciality', 'Prerequisites') else f'{k} {v}' for k, v in d['need']) or '—'} | {', '.join(k for k, _ in d['effects'] if k) or 'see page'} |" for d in deeds if d["group"] == g] + [""]
    out += ["## About Deeds", "", *(y for x in intro for y in (x, "")), "## Using Deeds", "", *(y for _, x in parts["USING DEEDS"] for y in (x, "")), *(y for _, x in parts["EXAMPLE"] for y in ("**Example:** " + x, ""))]
    for b in [b for b, d in BOXES.items() if not d]:
        out += [f"## {name_of(b)}", "", *(y for x in joined([x for _, x in parts[b]]) for y in (x, ""))]
    pages[folder / "deeds.md"] = out + [cite(RITES, [75, 89])]

    # Chapter Trappings
    by, src, intro = {}, [], {}
    for b, a, z, start, chapter in SECTIONS:
        on, item = False, None
        for p, x in text[b]:
            if not a <= p <= z:
                continue
            if x.startswith("#"):
                h = x.lstrip("# ").strip()
                if x.startswith("## "):
                    on = sq(h) == sq(start)
                    item = None
                elif on:
                    n = name_of(h)
                    m = re.match(r"(.+?) \((.+)\)$", n)
                    if not m and not chapter:
                        raise SystemExit(f"{b} p. {p}: no Chapter for {n!r}")
                    item = dict(name=m[1] if m else n, book=b, pages=[], text=[])
                    by.setdefault(chapter or m[2], []).append(item)
                continue
            if on:
                src.append((b, p))
                if item:
                    item["pages"].append(p)
                    item["text"].append(x)
                else:
                    intro.setdefault((b, chapter), []).append(x)
    missing = [s for s in SECTIONS if s[4] and s[4] not in by]
    if missing:
        raise SystemExit(f"no trappings found: {missing}")
    out = front("Chapter Trappings", "chapter-trappings", "gear-category", src, "gear, chapter-trapping")
    out += [*(y for x in intro[("dw-corerulebook", None)] for y in (x, "")), cite("dw-corerulebook", [170]), "", "| Chapter | Trappings |", "|---|---|"]
    out += [f"| {c} | {', '.join(f'[{i['name']}](#{heading_anchor(i['name'])})' for i in its)} |" for c, its in sorted(by.items())] + [""]
    for c, its in sorted(by.items()):
        out += [f"## {c}", ""]
        for (b, ch), xs in intro.items():                    # rules of their own; "The following items are Chapter Trappings ..." is not one
            if ch == c and not xs[0].startswith("The following"):
                out += [*(y for x in xs for y in (x, "")), cite(b, its[0]["pages"]), ""]
        for i in its:
            out += [f"### {i['name']}", "", *(y for x in joined(i["text"]) for y in (x, ""))]
            if i["name"] in WEAPONS:
                f = f"weapons/{slugify(i['name'])}.md"
                if not (args.out / f).exists():
                    raise SystemExit(f"no page {f}")
                out += [f"Weapon profile: [{i['name']}](../{f})", ""]
            out += [cite(i["book"], i["pages"]), ""]
    trap = args.out / "chapter-trappings"
    pages[trap / "chapter-trappings.md"] = out

    # Distinctions
    secs = []
    for p, x in text[RITES]:
        if 90 <= p <= 98:
            if x.startswith("#"):
                secs.append((x.lstrip("# ").strip(), x.startswith("## "), [], []))
            else:
                secs[-1][2].append(x)
                secs[-1][3].append(p)
    marks, known, where, rules = [], [], None, []
    for h, top, xs, ps in secs:
        n = name_of(h)
        if top:
            where = n
        if top or where not in ("Command Marks", "Combat Marks", "Determination Marks", "Example Distinctions"):
            rules.append((n, top, joined(xs)))
            continue
        t = " ".join(joined(xs))
        if where == "Example Distinctions":
            m = re.match(r"(.+) (To earn this Distinction .+?) Cost: (\d+) xp Marks of Distinction: (.+)$", t)
            known.append((n, *m.groups()))
        else:
            m = re.match(r"Cost: (\d+) xp (.+)$", t)
            marks.append((n, where, int(m[1]), m[2]))
    if (len(marks), len(known)) != (27, 5):                  # nine Marks in each of three groups
        raise SystemExit(f"Distinctions: {len(marks)} marks, {len(known)} examples; expected 27 and 5")
    para = lambda xs: [y for x in xs for y in (x, "")]                                   # noqa: E731
    out = front("Distinctions and Marks of Distinction", "distinctions", "rules", [(RITES, p) for p in range(90, 99)], "distinction")
    for n, top, xs in rules:
        if n in ("Command Marks", "Combat Marks", "Determination Marks", "Example Distinctions", "Creating New Marks of Distinction"):
            continue
        out += [f"{'##' if top else '###'} {n}", ""] if n not in ("Distinctions", "Example") else []
        out += ["**Example:** " + xs[0], "", *para(xs[1:])] if n == "Example" else para(xs)
    out += ["| Mark | Group | Cost |", "|---|---|---|", *(f"| [{n}](#{heading_anchor(n)}) | {g} | {c} xp |" for n, g, c, _ in marks), ""]
    lead = {n: xs for n, _, xs in rules}
    for g in ("Command Marks", "Combat Marks", "Determination Marks"):
        out += [f"## {g}", "", *para(lead[g])]
        for n, w, c, t in marks:
            out += [f"### {n}", "", f"**Cost:** {c} xp", "", t, ""] if w == g else []
    out += ["## Creating New Marks of Distinction", "", *para(lead["Creating New Marks of Distinction"]), "## Example Distinctions", "", *para(lead["Example Distinctions"])]
    link = lambda v: re.sub("|".join(sorted((re.escape(m[0]) for m in marks), key=len, reverse=True)), lambda m: f"[{m[0]}](#{heading_anchor(m[0])})", v)      # noqa: E731
    for n, t, need, c, ms in known:
        total = sum(m[2] for m in marks if re.search(re.escape(m[0]), ms))
        if total != int(c):
            print(f"note: {n} costs {c} xp as printed, its Marks add up to {total}")
        out += [f"### {n}", "", f"**Cost:** {c} xp", "", f"**Marks of Distinction:** {link(ms)}", "", need, "", t, ""]
    dist = args.out / "distinctions"
    pages[dist / "distinctions.md"] = out + [cite(RITES, [90, 98])]

    back = {}                                                # page -> its Deeds and Trappings; page_io.py adds them
    for d in deeds:
        for k, v in d["need"]:
            for f in re.findall(r"\(\.\./([^)]+)\.md\)", v) if k in ("Chapter", "Speciality") else []:
                back.setdefault(f, []).append(f"[{d['name']}](../deeds/{d['slug']}.md)")
    back = {f: "**Deeds:** " + ", ".join(x) for f, x in back.items()}
    for n, _, need, _, _ in known:
        c = re.search(r"member of the (.+?) Chapter", need)[1]
        f = f"mode-abilities/{slugify(c)}-solo-and-squad-mode-abilities-dw"
        back[f] = "<br>".join(x for x in (back.get(f), f"**Distinction:** [{n}](../distinctions/distinctions.md#{heading_anchor(n)})") if x)
    for c in by:
        f = f"mode-abilities/{slugify(c)}-solo-and-squad-mode-abilities-dw"
        if not (args.out / f"{f}.md").exists():
            raise SystemExit(f"no page for {c}")
        back[f] = "<br>".join(x for x in (back.get(f), f"**Trappings:** [{c}](../chapter-trappings/chapter-trappings.md#{heading_anchor(c)})") if x)
    (args.manifest.parent / "deed_links.json").write_text(json.dumps(back, ensure_ascii=False, indent=1, sort_keys=True) + "\n")

    previous = snapshot([folder, trap, dist])
    for f in (folder, trap, dist):
        shutil.rmtree(f, ignore_errors=True)
    for f, x in pages.items():
        write_page(f, re.sub(r"\n{3,}", "\n\n", "\n".join(x)).rstrip() + "\n", previous.get(f))
    print(f"{len(deeds)} deeds and an index; {sum(map(len, by.values()))} Chapter Trappings of {len(by)} Chapters")
    return 0


if __name__ == "__main__":
    sys.exit(main())
