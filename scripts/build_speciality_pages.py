#!/usr/bin/env python3
"""build_speciality_pages.py -- entities/specialities/NAME-ow.md: specialities and advanced specialities of Only War, and an index.

From data/ow_specialities.json. The rules and advances stand in boxes in the middle of the running text; they are put on top.
Notes printed at an angle come from data/ow_notes.json (scripts/read_tilted_notes.py). Anything not recognised stops the build.

Usage: python scripts/build_speciality_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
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
CORE, HAMMER, SHIELD, ERRATA = "ow-core-rulebook", "ow-hammer-of-the-emperor", "ow-shield-of-humanity", "ow-only-war-living-errata-v1-0-hqfin"
FOLDER = "specialities"
FIELD = re.compile(r"(Prerequisite Speciality|Characteristic Bonus|(?:Starting|New) Aptitudes|Starting Skills|(?:Starting|New) Talents|Starting Traits|Specialist Equipment|Wounds): ")
UNFINISHED = re.compile(r"[^.!?:”\"…)]$")
low = lambda h: re.sub(r"(?<=[0-9])(St|Nd|Rd|Th)\b|(?<=['‘’])(Ead|Un)\b|(?<=-)At(?=-)", lambda m: m[0].lower(), h).rstrip(".")     # noqa: E731


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    every = json.loads((ROOT / "data/ow_specialities.json").read_text())["entries"]
    notes = json.loads((ROOT / "data/ow_notes.json").read_text())
    books = {b: load(args.raw_dir, meta[b]) for b in (CORE, HAMMER, SHIELD, ERRATA)}
    today, pages, folder = dt.date.today().isoformat(), {}, args.out / FOLDER
    lab = lambda b: source_label({"slug": b, "line": meta[b]["line"]}, meta) + not_official({"slug": b}, meta)      # noqa: E731
    cite = lambda b, p, q: f"_Source: {lab(b)}, p. {p}" + (f"–{q}" if q != p else "") + "_"                          # noqa: E731
    slug = lambda n: slugify(n) + "-ow"                                                                             # noqa: E731
    talents, traits = names(args.out / "talents"), names(args.out / "traits")
    for c in ("Strength", "Toughness"):
        traits[f"Unnatural {c}"] = traits["Unnatural Characteristic"]
    for n, real in (("Unshakable Faith", "Unshakeable Faith"), ("Weapon-Tech", "Weapon-Tech"), ("Surefoot Pathfinder", "Surefoot Wayfinder")):
        talents[n] = next(t for k, t in talents.items() if key(k) == key(real))
    talent, trait = linker(talents), linker(traits)
    by_key = {key(n): t for n, t in talents.items()}
    own = {e["name"]: f"{slug(e['name'])}.md" for e in every}

    for e in every:
        name, b = e["name"], e["book"]
        mine = [n for n in notes if n["book"] == b and e["first"] <= n["page"] <= e["last"]]
        drop = {(n["page"], d) for n in mine for d in n["drop"]}
        text = "\n".join(x for p, x in books[b] if e["first"] <= p <= e["last"] and (p, x[:60]) not in drop)
        for a, new in e.get("edit", []):
            if text.count(a) != 1:
                raise SystemExit(f"{name}: edit found {text.count(a)} times: {a!r}")
            text = text.replace(a, new)
        xs = text.split("\n")
        n = 0
        while xs[n].startswith("## "):
            n += 1
        if key("".join(xs[:n])) != key(name):
            raise SystemExit(f"{name}: title not read: {xs[:n]}")
        xs = xs[n:]
        q = next(i for i, x in enumerate(xs) if x.startswith("“"))
        c = next(i for i, x in enumerate(xs) if re.match(r"[–—][A-Z]", x))
        c = range(c, c + e.get("credit", 1))
        quote = [xs[q], "", re.sub(r"^—", "–", " ".join(xs[i] for i in c)), ""]
        xs = [x for i, x in enumerate(xs) if i != q and i not in c]

        parts, rules, special, advances, intro = [["", []]], "", [], [], []
        mode, i = "text", 0
        while i < len(xs):
            x, after = xs[i], xs[i + 1] if i + 1 < len(xs) else ""
            i += 1
            h, k = x.lstrip("# "), key(x)
            if re.match(r"Table 3-\d+: ", x):                # its cells follow up to the end of the page
                if "advances" not in e:
                    raise SystemExit(f"{name}: unexpected table")
                break
            if x.startswith("#"):
                if k in ("startingaptitudestalents", "andmodifiers", "aptitudesandequipment"):
                    mode = "rules"
                elif re.search(r"(comrade|specialist|commissar|stormtrooper)advances$", k):
                    mode = "advances"
                elif b == CORE and mode == "advances" or after.startswith("Type: ") or k == "psyrating":
                    advances.append([low(nice(h)) if h.isupper() else h, []])
                    mode = "advance"
                elif b == CORE and mode == "advance":
                    advances.append([low(nice(h)), []])
                elif b == CORE:
                    special.append([nice(h.split(":")[-1].strip()), []])
                    mode = "special"
                else:
                    parts.append([low(nice(h)) if h.isupper() else h, []])
                    mode = "text"
            elif re.match(r"Prerequisite Speciality: |New Aptitudes: |Characteristic Bonus: ", x):
                if rules:
                    raise SystemExit(f"{name}: two rules boxes")
                rules, mode = x, "text"
            elif after.startswith("Type: ") and len(x) < 60:                        # Shield of Humanity: titles are not headings
                advances.append([x, []])
                mode = "advance"
            elif mode == "advances":
                intro.append(x)
            elif mode == "advance" and (b == CORE or not advances[-1][1]):
                advances[-1][1].append(x)
            elif mode == "special":
                special[-1][1].append(x)
            else:
                to = parts[-1][1]
                if re.match(r"[a-z(]", x) and not (to and UNFINISHED.search(to[-1])) or mode == "advance":
                    to = next((r[1] for r in reversed(parts) if r[1] and UNFINISHED.search(r[1][-1])), to)
                to.append(x)
        at = list(FIELD.finditer(rules))
        f = {m[1]: rules[m.end():z.start() if z else len(rules)].strip() for m, z in zip(at, at[1:] + [None])}
        need = {"Specialist Equipment"} | ({"Characteristic Bonus", "Starting Aptitudes", "Starting Skills", "Starting Talents", "Wounds"} if b == CORE else {"New Aptitudes", "New Talents"} | ({"Prerequisite Speciality"} if b == SHIELD else set()))
        if need - set(f) or len(at) != len(f) or not advances or any(not v for _, v in advances + special):
            raise SystemExit(f"{name}: not read: {need - set(f)} {[a for a, _ in advances]} {[a for a, _ in special]}")
        e["f"], e["adv"] = f, []
        kind = {"Guardsman": "Guardsman speciality", "Support Specialist": "Support Specialist speciality", "Advanced": "advanced speciality"}[e["group"]]
        title = f"{name} (OW)"
        out = front(title, slug(name), "ow-speciality", ["speciality", slugify(e["group"])], ["ow"], [f"ow/{b} p{p}" for p in range(e["first"], e["last"] + 1)] + ([f"ow/{ERRATA}"] if e.get("errata") else []), today)
        out += [f"# {title}", "", f"Only War [{kind}]({FOLDER}.md).", "", "## Rules", ""]
        if b == HAMMER:
            out += ["**Open to:** Guardsmen, not Support Specialists", ""]
        for h, v in f.items():
            v = talent(v) if "Talents" in h else trait(v) if "Traits" in h else v
            if h == "Prerequisite Speciality":
                v = f"[{v}]({own[v]})"
            out += [f"**{h}:** {v.replace(' + ', '+') if h == 'Wounds' else v}", ""]
        if special:
            out += ["## Special rules", ""] + [y for h, v in special for y in [f"### {h}", ""] + spaced(join(v))]
        out += ["## Comrade advances" if b != SHIELD else "## Specialist advances", ""] + spaced(join(intro))
        for h, v in advances:
            v = join(v)
            m = re.match(r"Type: (.*?) Cost: (\d+ xp) Effect: (.*)$", v[0])
            if m:
                out += [f"### {h}", "", f"**Type:** {m[1]}", "", f"**Cost:** {m[2]}", "", m[3], ""] + spaced(v[1:])
                e["adv"].append(f"{h} ({m[2]})")
            elif h == "Psy Rating":
                m = re.match(r"Cost: (200 xp x PR†) (.*)$", v[0])
                out += [f"### {h}", "", f"**Cost:** {m[1]}", ""] + [m[2].replace(" †The", "\n\n†The"), ""] + spaced(v[1:])
                e["adv"].append(f"{h} ({m[1].rstrip('†')})")
            else:
                raise SystemExit(f"{name}: advance not read: {h}: {v[0][:80]!r}")
        if e.get("advances"):
            out += ["## Recommended advances", "", "† may already come with the speciality.", "", "| Advance | Type | Prerequisites |", "|---|---|---|"]
            for a, t, _, pre in e["advances"]:
                to = by_key.get(key(re.sub(r"\s*\(.*|†", "", a))) if t == "Talent" else None
                if t == "Talent" and not to:
                    raise SystemExit(f"{name}: no talent page: {a}")
                out.append(f"| {f'[{a.rstrip(chr(8224))}]({to})' + ('†' if a.endswith('†') else '') if to else a} | {t} | {pre or '—'} |")
            out += [""]
        out += [cite(b, e["first"], e["last"]), ""]
        if e.get("errata"):
            hits = []
            for a in e["errata"]:
                hit = next(((p, x) for p, x in books[ERRATA] if x.startswith(a)), None)
                if not hit:
                    raise SystemExit(f"{name}: not in the errata: {a!r}")
                hits.append((hit[0], re.sub(r"\s*\b(Question|Answer): ", lambda m: ("\n\n" if m.start() else "") + f"**{m[1]}:** ", hit[1])))
            out += ["## Errata and FAQ", ""] + spaced([x for _, x in hits]) + [cite(ERRATA, hits[0][0], hits[-1][0]), ""]
        out += ["## Description", ""] + quote
        for h, ps in parts:
            out += ([f"### {h}", ""] if h else []) + spaced(join(ps))
        for m in mine:
            out += [f"### Note printed on p. {m['page']}", ""] + [y for x in m["text"] for y in ("> " + x, ">")][:-1] + [""]
        pages[folder / f"{slug(name)}.md"] = out + [cite(b, e["first"], e["last"]), ""]

    out = front("Specialities (OW)", FOLDER, "index", ["speciality", "index"], ["ow"], [f"ow/{CORE} p76", f"ow/{HAMMER} p54", f"ow/{SHIELD} p44"], today)
    out += ["# Specialities (OW)", ""]
    for g, head in (("Guardsman", "Guardsmen"), ("Support Specialist", "Support Specialists")):
        out += [f"## {head}", "", "| Speciality | Bonus | Aptitudes | Wounds | Advances | Source |", "|---|---|---|---|---|---|"]
        out += [f"| [{e['name']}]({own[e['name']]}) | {e['f']['Characteristic Bonus'].rstrip('.')} | {e['f']['Starting Aptitudes'].rstrip('.')} | {e['f']['Wounds'].replace(' ', '')} | {', '.join(e['adv'])} | {lab(CORE)}, p. {e['first']} |" for e in every if e["group"] == g] + [""]
    out += ["## Advanced specialities", "", "| Speciality | Open to | New aptitudes | Advances | Source |", "|---|---|---|---|---|"]
    for e in every:
        if e["group"] == "Advanced":
            p = e["f"].get("Prerequisite Speciality")
            out.append(f"| [{e['name']}]({own[e['name']]}) | {f'[{p}]({own[p]})' if p else 'Guardsmen'} | {e['f']['New Aptitudes'].rstrip('.')} | {', '.join(e['adv'])} | {lab(e['book'])}, p. {e['first']} |")
    out += ["", "## General rules", ""]
    for b, p, start, heads in ((CORE, 76, "Stage 2: Choose Speciality", []), (HAMMER, 54, "Gaining Advanced Specialities", ["Switch to an Advanced Speciality", "Switch to Another Eligible Speciality", "Dedication to one’s Current Speciality"]),
                               (SHIELD, 44, "Gaining Advanced Specialities", ["Switch to an Advanced Speciality", "Switch to Another Eligible Speciality", "Dedication to Current Speciality"])):
        out += [f"### {'Choosing a speciality' if b == CORE else 'Gaining advanced specialities: ' + lab(b)}", ""]
        xs = [x for q, x in books[b] if q == p]
        i = next(i for i, x in enumerate(xs) if x.startswith("#") and key(x) == key(start)) + 1
        got = []
        for x in xs[i:]:
            if x.startswith("#") and b != CORE:
                break
            for h in heads:
                x = re.sub(rf"(?:^| ){re.escape(h)}$", f"\n#### {h}", x)
            got += [nice(y.lstrip("# ")).join(("#### ", "")) if y.startswith("## ") else y for y in x.split("\n") if y]
        if sum(y.startswith("#### ") for y in got) != (2 if b == CORE else 3):
            raise SystemExit(f"{b} p{p}: headings not read: {[y for y in got if y.startswith('#')]}")
        out += spaced(join(got)) + [cite(b, p, p), ""]
    pages[folder / f"{FOLDER}.md"] = out

    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)                # only now: a failed check leaves the old pages alone
    for f_, x in pages.items():
        write_page(f_, re.sub(r"\n{3,}", "\n\n", "\n".join(x)).rstrip() + "\n", previous.get(f_))
    print(f"{len(every)} specialities and 1 index page")
    return 0


if __name__ == "__main__":
    sys.exit(main())
