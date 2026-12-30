#!/usr/bin/env python3
"""build_archetype_pages.py -- entities/archetypes/NAME-bc.md: the archetypes of Black Crusade, and an index with the starting abilities.

One page per archetype from data/bc_archetypes.json. The rules box stands in the middle of the running text in the books; it is
taken out and put on top. The rules are as printed; what the errata replaces is marked and quoted under them.
A rule, heading or correction that is not found stops the build.

Usage: python scripts/build_archetype_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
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
from build_talent_pages import key  # noqa: E402
from page_io import heading_anchor, snapshot, write_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CORE, ERRATA, FOLDER = "bc-core-rulebook", "bc-errata-english-cs3-hq", "archetypes"
FIELDS = ["Characteristic Bonus", "Starting Skills", "Starting Talents", "Starting Traits", "Starting Gear", "Wounds"]
FIELD = re.compile(r"(Characteristic Bonus|Starting Skills|Starting Talents|Starting Traits?|(?<=\. )Traits|Starting Gear|Wounds): ")
LABEL = re.compile(r"(?:^|(?<=[.!?”:] ))((?:The |A |An )?[A-Z][\w’'\-]*(?:,? (?:of|the|and|to|in|for|a|from|[A-Z0-9][\w’'\-]*))*): ")
ALIGN = re.compile(r"[^.]*\bbegins? play (?:as |aligned to |allied to |Aligned to )?(the Chaos God of their choice or Unaligned|Unaligned|Khorne|Nurgle|Slaanesh|Tzeentch)\b[^.]*\.?$")


def labelled(text):
    """"Label: text Label: text" -> [(label or "", text)]."""
    at = list(LABEL.finditer(text))
    out = [("", text[:at[0].start()].strip() if at else text)]
    return [x for x in out + [(m[1], text[m.end():n.start() if n else len(text)].strip()) for m, n in zip(at, at[1:] + [None])] if x[1]]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    data = json.loads((ROOT / "data/bc_archetypes.json").read_text())
    today, books, pages, folder = dt.date.today().isoformat(), {}, {}, args.out / FOLDER

    def paras(b):
        return books.setdefault(b, None) or books.update({b: load(args.raw_dir, meta[b])}) or books[b]
    lab = lambda b: source_label({"slug": b, "line": meta[b]["line"]}, meta) + not_official({"slug": b}, meta)      # noqa: E731
    cite = lambda b, p, q: f"_Source: {lab(b)}, p. {p}" + (f"–{q}" if q != p else "") + "_"                          # noqa: E731
    slug = lambda n: slugify(n) + "-bc"                                                                             # noqa: E731
    talents, traits = names(args.out / "talents"), names(args.out / "traits")
    for c in ("Agility", "Strength", "Toughness", "Willpower"):          # one page for all characteristics
        traits[f"Unnatural {c}"] = traits["Unnatural Characteristic"]
    traits["The Quick and The Dead"] = traits["The Quick and the Dead"]
    talents.pop("Psychic Power", None)                       # "Psychic Powers chosen from ..." is not that talent
    by_key = {key(n): t for n, t in talents.items()}
    for n, real in (("Weapon Tech", "Weapon-Tech"), ("Armour Monger", "Armour-Monger"), ("Armour-Monger", "Armour-Monger"), ("Counter-Attack", "Counter Attack"), ("Two Weapon Wielder", "Two-Weapon Wielder"),
                    ("Mechadendrite Training", "Mechadendrite Use"), ("Blasphemous Incantations", "Blasphemous Incantation")):                 # spellings of these books
        talents[n] = by_key[key(real)]
    talent, trait = linker(talents), linker(traits)

    def corrections(starts):
        got = []
        for a in starts:
            hit = next(((p, x) for p, x in paras(ERRATA) if x.startswith(a)), None)
            if not hit:
                raise SystemExit(f"not in the errata: {a!r}")
            got.append((hit[0], re.sub(r"\s*\b(Question|Answer): ", lambda m: ("\n\n" if m.start() else "") + f"**{m[1]}:** ", hit[1])))
        return spaced([x for _, x in got]) + [f"_Source: {lab(ERRATA)}, p. {', '.join(str(p) for p in sorted({p for p, _ in got}))}_", ""]

    advanced = {}
    for b, p in data["advanced"].items():
        text = " ".join(x for q, x in paras(b) if q == p)
        m = [re.search(rf"{who}[^.]*? additional (3,?600|4,?600) (?:experience points|XP)", text, re.I) for who in ("Chaos Space Marine", r"Human characters")]
        if not all(m):
            raise SystemExit(f"{b}: experience of the advanced archetypes not found")
        advanced[b] = {"Chaos Space Marine": m[0][1], "Human": m[1][1]}
        if [v.replace(",", "") for v in advanced[b].values()] != ["3600", "4600"]:
            raise SystemExit(f"{b}: {advanced[b]}")

    for e in data["entries"]:
        name, b = e["name"], e["book"]
        text = "\n".join(x for p, x in paras(b) if e["first"] <= p <= e["last"])
        for a, new in e.get("edit", []):
            if text.count(a) != 1:
                raise SystemExit(f"{name}: edit found {text.count(a)} times: {a!r}")
            text = text.replace(a, new)
        xs = text.split("\n")
        n = 0                                                # the title, one or more headings
        while xs[n].startswith("## "):
            n += 1
        if key("".join(xs[:n])) != key(name):
            raise SystemExit(f"{name}: title not read: {xs[:n]}")
        quote = xs[n]
        who = " ".join(xs[n + 1:n + 1 + e.get("credit", 1)])
        if not re.match(r"[“*]", quote) or not re.match(r"[–—]", who):
            raise SystemExit(f"{name}: quote not read: {quote[:60]!r} {who[:60]!r}")
        xs = xs[n + 1 + e.get("credit", 1):]
        parts = {"Description": []}
        cur, rules, ability, want, table = parts["Description"], None, [], None, []
        for x in xs:
            if e.get("table") and x.startswith(e["table"]["from"]):
                cur = table
            if x.startswith("#"):
                h, k = x.lstrip("# "), key(x)
                if k.startswith("playinga"):
                    cur = parts["Playing"] = []
                elif k.endswith("inthevortex"):
                    cur = parts["Vortex"] = []
                elif re.fullmatch(r"(starting)?skillstalents(and)?gear|specialabilities", k) or key(name) in k or k in key(name) or k.rstrip("s") in key(name) or re.sub("magi$", "magos", k) in key(name):
                    pass                                     # headings of the box, and the first line of "... in the Vortex"
                elif want == "title":
                    ability.append([h.title().replace("’S", "’s"), None])
                    want = "text"
                elif k != "inthevortex":
                    raise SystemExit(f"{name}: unexpected heading {x!r}")
            elif re.fullmatch(r"Special Abilities:|a", x):                          # a: a stray letter on Tome of Decay p34
                pass
            elif "Starting Skills: " in x and " must be " in x[:90]:
                if rules:
                    raise SystemExit(f"{name}: two rules boxes")
                rules = x
                m = re.search(r"\s*(?:SPECIAL ABILITY: ?(.*)|Special Abilities)$", x)
                want = "list"
                if m:
                    rules = x[:m.start()]
                    if m[1]:
                        ability, want = [[m[1].title().replace(" To ", " to "), None]], "text"
                    elif "ABILITY" in m[0]:
                        want = "title"
            elif want == "text":
                ability[-1][1], want = x, None
            elif want == "list":
                ability, want = [list(y) for y in labelled(x)], None
                if any(not lab_ for lab_, _ in ability):
                    raise SystemExit(f"{name}: special abilities not read: {x[:80]!r}")
            else:
                cur.append(x)
        if not rules or not ability or want or set(parts) != {"Description", "Playing", "Vortex"} or bool(table) != bool(e.get("table")):
            raise SystemExit(f"{name}: not read: {rules and rules[:50]} {ability} {want} {list(parts)}")
        race = re.search(r"must be (?:an? )?(Chaos Space Marine|Human)s?\b", rules, re.I)[1].title()
        at = list(FIELD.finditer(rules))
        f = {{"Starting Trait": "Starting Traits", "Traits": "Starting Traits"}.get(m[1], m[1]): rules[m.end():n_.start() if n_ else len(rules)].strip().rstrip(".") for m, n_ in zip(at, at[1:] + [None])}
        if len(f) != len(at) or not {"Starting Skills", "Starting Talents", "Starting Gear", "Wounds"} <= set(f) or (race == "Human" or b != CORE) != ("Characteristic Bonus" in f):
            raise SystemExit(f"{name}: rules not read: {list(f)}")
        f = {h: re.sub(r" ,", ",", re.sub(r"(?<![\w)])\+ (?=\d)", "+", v)) for h, v in f.items()}                     # "+ 5 Fellowship", "Willpower , 15"
        f["Wounds"] = f["Wounds"].replace(" ", "")
        if not re.fullmatch(r"\d+\+1d5", f["Wounds"]):
            raise SystemExit(f"{name}: wounds {f['Wounds']!r}")
        al = ALIGN.search(ability[-1][1])
        if bool(al) != (b != CORE):
            raise SystemExit(f"{name}: starting alignment not read")
        e.update(race=race, f=f, align=al[1][0].upper() + al[1][1:] if al else "")

        title = f"{name} (BC)"
        out = front(title, slug(name), "bc-archetype", ["archetype"], ["bc"], [f"bc/{b} p{p}" for p in range(e["first"], e["last"] + 1)] + ([f"bc/{ERRATA}"] if e.get("errata") else []), today)
        out += [f"# {title}", "", f"Black Crusade [archetype]({FOLDER}.md).", "", "## Rules", "", f"**Race:** {race} ([starting abilities]({FOLDER}.md#{heading_anchor(race)}-starting-abilities))", ""]
        if b in advanced:
            out += [f"**Advanced archetype:** a character made with this archetype is roughly equivalent to a newly created {race} character who has received an additional {int(advanced[b][race].replace(',', '')):,} experience points. The GM is advised to grant no additional starting experience.", ""]
        for h in FIELDS:
            if h in f:
                v = talent(f[h]) if h == "Starting Talents" else trait(f[h]) if h == "Starting Traits" else f[h]
                out += [f"**{h}:** {v}" + (" _(changed by the errata, see below)_" if h in e.get("changed", []) else ""), ""]
        if al:
            out += [f"**Starting alignment:** {e['align']}", ""]
        out += ["## Special abilities", ""]
        for h, x in ability:
            out += [f"### {h}", "", x, ""]
        if table:
            t = e["table"]
            seen = key(" ".join(table))
            for r in t["rows"]:                              # the transcription against the scrambled text layer
                for w in re.findall(r"[A-Za-z]{4,}", r[1]):
                    if key(w) not in seen:
                        raise SystemExit(f"{name}: table: {w!r} is not in the text")
            out += [f"### {t['title']}", "", "| " + " | ".join(t["head"]) + " |", "|---|---|"] + [f"| {a} | {x} |" for a, x in t["rows"]] + [""]
        out += [cite(b, e["first"], e["last"]), ""]
        if e.get("errata"):
            out += ["## Errata and FAQ", ""] + corrections(e["errata"])
        out += ["## Description", "", quote, "", re.sub(r"^[–—]\s*", "–", who), ""] + spaced(join(parts["Description"]))
        a = "an" if name[0] in "AEIOU" else "a"
        out += [f"## Playing {a} {name}", ""] + spaced(join(parts["Playing"])) + ["## In the Screaming Vortex", ""]
        for x in join(parts["Vortex"]):
            for h, y in labelled(x):
                out += [f"**{h}:** {y}" if h else y, ""]
        pages[folder / f"{slug(name)}.md"] = out + [cite(b, e["first"], e["last"]), ""]

    # index: both groups, the starting abilities of each race, and the general text
    out = front("Archetypes (BC)", FOLDER, "index", ["archetype", "index"], ["bc"], [f"bc/{CORE} p{p}" for p in (49, 50, 51, 54)], today)
    out += ["# Archetypes (BC)", "", "A Black Crusade character has one race and one archetype. The archetype adds to the starting abilities of the race.", ""]
    for head, keep in (("Archetypes of the Core Rulebook", True), ("Advanced archetypes of the four Tomes", False)):
        out += [f"## {head}", ""]
        if not keep:
            out += ["These archetypes represent veterans of Chaos, so they start out stronger than other new characters. A Chaos Space Marine made with one of them is roughly equivalent to a newly created Chaos Space Marine who has received an additional 3,600 experience points. A Human made with one is roughly equivalent to a newly created Human who has received an additional 4,600. For this reason the books recommend that the GM grant these characters no additional starting experience. The GM may also limit the use of these archetypes.", ""]
        out += ["| Archetype | Race | Characteristic bonus | " + ("" if keep else "Starting alignment | ") + "Wounds | Special abilities | Source |", "|---|---|---|" + ("" if keep else "---|") + "---|---|---|"]
        for e in data["entries"]:
            if (e["book"] == CORE) == keep:
                own = re.findall(r"(?m)^### (?!Table)(.*)$", "\n".join(pages[folder / f"{slug(e['name'])}.md"]))
                bonus = re.sub(r"^(?:.*? gains? |Plague Marines )", "", e["f"].get("Characteristic Bonus", "—"))
                out.append(f"| [{e['name']}]({slug(e['name'])}.md) | {e['race']} | {bonus} | " + ("" if keep else e["align"] + " | ") + f"{e['f']['Wounds']} | {', '.join(own)} | {lab(e['book'])}, p. {e['first']} |")
        out += [""]

    def starting(page, start):
        x = next((x for p, x in paras(CORE) if p == page and x.startswith(start)), None)
        if not x:
            raise SystemExit(f"starting abilities not found: {start!r}")
        x = re.sub(r" THE QUICK AND THE DEAD$", "", x)
        at = list(re.finditer(r"(Starting (?:Skills|Talents|Traits?|Equipment)): ", x))
        rows = [f"**{m[1]}:** " + {"Starting Talents": talent, "Starting Traits": trait, "Starting Trait": trait}.get(m[1], str)(x[m.end():n.start() if n else len(x)].strip()) for m, n in zip(at, at[1:] + [None])]
        return spaced([x[:at[0].start()].strip()] + rows)
    out += ["## Chaos Space Marine starting abilities", ""] + starting(49, "All Chaos Space Marine characters begin play") + [cite(CORE, 49, 49), "", "**Errata:**", ""] + corrections(["Chaos Space Marine Starting Abilities"])
    out += ["### Chaos Space Marine implants", "", "| Implant | Effect |", "|---|---|"] + [f"| {a} | {x} |" for a, x in data["implants"]] + ["", cite(CORE, 50, 50), ""]
    out += ["## Human starting abilities", ""] + starting(51, "All human characters begin play") + [cite(CORE, 51, 51), ""]
    out += ["## General rules", ""]
    sec = [x for p, x in paras(CORE) if p == 54]
    i = next(i for i, x in enumerate(sec) if x.startswith("ictitious"))
    j = next(j for j, x in enumerate(sec) if key(x) == "archetypelist")
    out += spaced(join(["F" + sec[i]] + sec[i + 1:j])) + [cite(CORE, 54, 54), "", "**FAQ:**", ""] + corrections(["Question: Some Archetypes allow", "Question: Can a player’s starting Infamy"])
    pages[folder / f"{FOLDER}.md"] = out

    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)                # only now: a failed check leaves the old pages alone
    for f_, x in pages.items():
        write_page(f_, re.sub(r"\n{3,}", "\n\n", "\n".join(x)).rstrip() + "\n", previous.get(f_))
    print(f"{len(data['entries'])} archetypes and 1 index page")
    return 0


if __name__ == "__main__":
    sys.exit(main())
