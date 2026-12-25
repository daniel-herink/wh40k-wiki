#!/usr/bin/env python3
"""build_creature_pages.py -- entities/creatures/NAME.md: creatures with their profiles, and an index by group.

From data/creatures.json. Reads profiles of the older game lines: a row of nine characteristics, the raised bonuses in brackets
in front of it, and one paragraph of labelled fields. Weapons become a table. Each profile is checked: every field present, each
bonus on a characteristic it fits, every word of the weapons on the page. Anything not recognised stops the build.

Usage: python scripts/build_creature_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_background_pages import names  # noqa: E402
from build_item_pages import not_official, slugify, source_label  # noqa: E402
from build_origin_pages import front, load, spaced  # noqa: E402
from build_talent_pages import key, title as nice  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FOLDER = "creatures"
CHARS = ["WS", "BS", "S", "T", "Ag", "Int", "Per", "WP", "Fel"]
LONG = {"Strength": "S", "Toughness": "T", "Agility": "Ag", "Intelligence": "Int", "Perception": "Per", "Willpower": "WP", "Fellowship": "Fel"}
STAT = re.compile(r"#+ WS BS S T Ag Int Per WP Fel$")
LABELS = r"Movement|Move|Wounds|Armour|Total TB|Skills|Talents|Psychic Powers \(Psy Rating \d+\)|Traits|Weapons|Gear"
FIELD = re.compile(rf"(?:^|(?<=\s))(?:(?P<label>{LABELS}) ?: ?|(?P<mark>†+) ?(?!(?:{LABELS}) ?:)(?P<note>[A-Z][^:†]{{2,45}}): )")
RULE = re.compile(r"(?:^|(?<=[.!?] ))((?:[A-Z][\w’'-]*!?)(?: (?:[A-Z][\w’'-]*!?|of|and|the|to|Nor)){0,5}): (?=[A-Z])")
UNFINISHED = re.compile(r"[^.!?:”\"…)]$")
NATURAL = {"claw", "claws", "teeth", "fangs", "fist", "fists", "bite", "hooves", "wings", "tendrils"}
SPELLED = {"naturalweapon": "naturalweapons", "improvednaturalweapon": "improvednaturalweapons", "bladmaster": "blademaster", "stuffofnightmares": "thestuffofnightmares", "autostabalised": "autostabilised", "autostabilized": "autostabilised", "assassinsstrike": "assassinstrike",
           "basicweaponstraining": "basicweapontraining", "masterchirugeon": "masterchirurgeon", "warpweapon": "warpweapons"}


def split_top(text, seps=","):
    """Split at separators outside brackets."""
    out, depth, cur = [], 0, ""
    for c in text:
        depth += (c == "(") - (c == ")")
        if c in seps and depth <= 0:
            out.append(cur)
            cur = ""
        else:
            cur += c
    return [x.strip() for x in out + [cur] if x.strip()]


def weapon_cells(name, inside):
    """"Slugga", "20m; S/3/-; 1d10+4 I; Pen 0; ..." -> cells of the table."""
    c = dict.fromkeys(("class", "range", "rof", "dam", "pen", "clip", "rld"), "")
    special = []
    for x in split_top(inside.replace("−", "–"), ";,"):
        if m := re.fullmatch(r"(?:Pen) (.+)", x):
            k, v = "pen", m[1]
        elif m := re.fullmatch(r"Clip (.+)", x):
            k, v = "clip", m[1]
        elif m := re.fullmatch(r"(?:Reload|Rld):? (.+)", x):
            k, v = "rld", m[1]
        elif re.fullmatch(r"(?:Range: )?(?:\d+m|special)", x):
            k, v = "range", x.removeprefix("Range: ")
        elif re.fullmatch(r"[S–—-] ?/ ?[\d–—-]+ ?/ ?[\d–—-]+", x):
            k, v = "rof", re.sub(r"[—-]", "–", x.replace(" ", ""))
        elif re.fullmatch(r"(?:each )?\d*[dD]\d+ ?(?:\+ ?\d+)? ?(?:[RIEX](?: or [RIEX])?)?|Damage Special", x):
            k, v = "dam", re.sub(r"(?<=\d)(?=[RIEX]$)", " ", re.sub(r" ?\+ ?", "+", x.removeprefix("Damage ").replace("D", "d") if x != "Damage Special" else "Special"))
        elif re.fullmatch(r"Basic|Pistol|Heavy|Melee|Thrown|Exotic Melee", x):
            k, v = "class", x
        else:
            special.append(x)
            continue
        if c[k]:
            raise SystemExit(f"weapon {name}: {k} twice in {inside!r}")
        c[k] = v
    return [name, *c.values(), ", ".join(special)]


def weapon_block(text, link):
    """Rows for "Name (numbers)", plain text for whole sentences between them."""
    out, rows = [], []

    def flush():
        if rows:
            used = [n for n in range(9) if n in (0, 4, 5) or any(r[n] for r in rows)]
            head = ["Weapon", "Class", "Range", "RoF", "Damage", "Pen", "Clip", "Reload", "Special"]
            out.extend(["| " + " | ".join(head[n] for n in used) + " |", "|" + "---|" * len(used)] + ["| " + " | ".join(r[n] or "—" for n in used) + " |" for r in rows] + [""])
            rows.clear()
    text = text.strip()
    while text:
        m = re.match(r"([A-Z][^.()]*(?:\([^()]*\)[^.()]*)*?(?: weapons?| options)?): (?=[A-Z])", text)
        if m and re.search(r"\b(?:may|can)\b", m[1]):              # "He may also take one of the following ranged weapons:"
            flush()
            out.extend([m[1] + ":", ""])
            text = text[m.end():]
            continue
        parts = split_top(text, ",;")
        head = parts[0]
        if "(" not in head and re.match(r"[A-Za-z]", head) and "†" not in head:      # "Bite, claws, tiny knives (2d10 R)": one attack
            k = next((k for k, y in enumerate(parts) if "(" in y), None)
            if k and all(re.match(r"[A-Za-z]", y) and "†" not in y for y in parts[:k]):
                head = text[:text.index(parts[k]) + len(parts[k])]
        # a sentence after the last weapon
        s = re.search(r"(?<=[)\w])\. (?=[A-Z])", head)
        rest = text[text.index(head) + len(head):].lstrip(" ,;")
        if s:
            rest, head = head[s.end():] + ((", " + rest) if rest else ""), head[:s.start()]
        for one in re.split(r"(?<=\)) (?=(?:or|and) )", head.rstrip(". ")):
            m = re.fullmatch(r"(.*?) ?\((.*)\)", one)
            if re.match(r"Many |He |The ", one) and not (m and re.search(r"\d", m[2])):
                flush()
                out.extend([head + ("; " + rest if rest else "") + ("" if (head + rest).endswith(".") else "."), ""])
                return out
            only = re.match(r"((?:or |and )?\([A-Z][a-z]+ only\)) (.*) \((.*)\)$", one)
            if only:
                rows.append(weapon_cells(f"{only[1]} {link(only[2])}", only[3]))
            elif m and (two := re.fullmatch(r"(.*\d*d\d.*?) or (\d+m; .*)", m[2])):         # one weapon, struck or shot with
                rows.append(weapon_cells(link(m[1]), two[1]))
                rows.append(weapon_cells("or, as a ranged attack", two[2]))
            elif m and "d" in m[2] or m and "Special" in m[2]:
                rows.append(weapon_cells(link(m[1]), m[2]))
            else:
                rows.append([link(one)] + [""] * 8)
        text = rest
    flush()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--review", type=Path, default=Path("logs/creature_review.txt"))
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    every = json.loads((ROOT / "data/creatures.json").read_text())["creatures"]
    notes = {(n["book"], n["page"]): n["text"] for n in json.loads((ROOT / "data/ow_notes.json").read_text())}
    today, folder, books, pages, review = dt.date.today().isoformat(), args.out / FOLDER, {}, {}, []
    lab = lambda b: source_label({"slug": b, "line": meta[b]["line"]}, meta) + not_official({"slug": b}, meta)      # noqa: E731
    cite = lambda b, p, q: f"_Source: {lab(b)}, p. {p}" + (f"–{q}" if q != p else "") + "_"                          # noqa: E731
    keys = lambda d: {key(re.sub(r" \((?:Trait|Talent)\)$", "", n)): t for n, t in names(args.out / d).items()}      # noqa: E731
    talents, traits, weapons = keys("talents"), keys("traits"), keys("weapons")
    taken = {p.stem: p for p in args.out.rglob("*.md") if p.parent != folder}
    sizes = {}

    def listed(text, first, second, noted, where):
        """Link each entry of a list of talents or traits; those explained on the page itself stay plain."""
        out = []
        for x in split_top(text.rstrip(". ")):
            m = re.match(r"([^(†]*?)\s*(\(.*|†.*|[+–]?\d+)?$", x)
            k = key(m[1])
            k = SPELLED.get(k, k)
            if k.startswith("unnatural") and k.removeprefix("unnatural") in {c.lower() for c in LONG}:
                k = "unnaturalcharacteristic"
            to = first.get(k) or second.get(k)
            if "†" in x or k in noted or x == "None":
                out.append(x)
            elif to:
                out.append(f"[{m[1]}]({to})" + (" " + m[2] if m[2] else ""))
            else:
                review.append(f"{where}: no page for {x!r}")
                out.append(x)
        return ", ".join(out)

    def weapon_link(name):
        m = re.fullmatch(r"((?:or |and |one |two |brace of |\d )*)(.*?)(†*)", name)
        if key(m[2]) in NATURAL:
            return name                                      # the creature's own claws, not the weapon of that name
        to = weapons.get(key(m[2])) or weapons.get(key(m[2]).removesuffix("s"))
        return f"{m[1]}[{m[2]}]({to}){m[3]}" if to and not m[3] else name

    def profile(e, nums, text, where):
        raised, vals = re.match(r"((?:\(\d+\) )*)(.*)$", nums).groups()
        raised, vals = [int(x) for x in re.findall(r"\d+", raised)], vals.split()
        if len(vals) != 9:
            raise SystemExit(f"{where}: characteristics not read: {nums!r}")
        f, own, hits = {}, [], list(FIELD.finditer(text))
        for m, z in zip(hits, hits[1:] + [None]):
            v = text[m.end():z.start() if z else len(text)].strip()
            if m["label"]:
                h = {"Move": "Movement"}.get(m["label"], m["label"])
                if h in f:
                    raise SystemExit(f"{where}: {h} twice")
                f[h] = v
            else:
                own.append((m["mark"], m["note"], v))
        if {"Movement", "Wounds", "Armour", "Total TB", "Skills", "Talents", "Traits", "Weapons"} - set(f) or text[:hits[0].start()].strip():
            raise SystemExit(f"{where}: fields not read: {list(f)}")
        # which characteristics the raised numbers belong to: those with an Unnatural trait, in order
        times = {LONG[a]: int(b) for a, b in re.findall(r"Unnatural (\w+) \(x(\d)\)", f["Traits"]) if a in LONG}
        bonus = e.get("bonus", {})
        if list(bonus.values()) != raised:
            raise SystemExit(f"{where}: raised numbers {raised}, data/creatures.json has {bonus}")
        for c, n in bonus.items():
            v = int(vals[CHARS.index(c)])
            if c in times and n != v // 10 * times[c]:
                review.append(f"{where}: {c} {v} (x{times[c]}) should give {v // 10 * times[c]}, printed {n}")
        tb = bonus.get("T", int(vals[3]) // 10)
        if str(tb) != f["Total TB"]:
            review.append(f"{where}: Total TB {f['Total TB']}, but the Toughness row gives {tb}")
        cells = [v.replace("––", "—").replace("–", "—") if not v.isdigit() else v + (f" ({bonus[c]})" if c in bonus else "") for c, v in zip(CHARS, vals)]
        noted = {key(n) for _, n, _ in own}
        out = ["| " + " | ".join(CHARS) + " |", "|" + "---|" * 9, "| " + " | ".join(cells) + " |", ""]
        for h, v in f.items():
            if h == "Weapons":
                continue
            if h == "Talents":
                v = listed(v, talents, traits, noted, where)
            elif h == "Traits":
                v = listed(v, traits, talents, noted, where)
            elif h in ("Armour", "Gear"):
                v = v.rstrip(". ")
            out += [f"**{h}:** {v.rstrip('. ') if h == 'Skills' else v}", ""]
        w = weapon_block(f["Weapons"], weapon_link)
        have = re.sub(r"[^a-z0-9]", "", re.sub(r"\]\([^)]*\)", "]", " ".join(w)).lower())
        for t in re.findall(r"[A-Za-z0-9]+", f["Weapons"]):
            if t.lower() not in have and t not in ("Reload", "Rld", "Clip", "Damage", "Range"):
                raise SystemExit(f"{where}: lost from the weapons: {t!r}")
        out += w
        sizes[e["name"]] = (f["Wounds"], f["Movement"])
        rules = [y for mark, n, v in own for y in [f"**{mark}{n}:** " + v.split(" • ")[0].split(" •")[0], ""] + ([*("- " + b for b in re.split(r" ?• ?", v)[1:]), ""] if "•" in v else [])]
        return out, rules

    for e in every:
        b = e["book"]
        if b not in books:
            books[b] = load(args.raw_dir, meta[b])
        P, name = books[b], e["name"]
        head = lambda text, a: next((n for n, (p, x) in enumerate(P) if n >= a and x.startswith("#") and key(x) == key(text)), None)      # noqa: E731
        i = head(e.get("start", name), next(n for n, (p, _) in enumerate(P) if p == e["page"]))
        j = head(e["stop"], i + 1)
        if i is None or j is None:
            raise SystemExit(f"{name}: start or stop not found")
        # the profile's own heading may repeat the name of the next section: only stop at the section itself
        rows = [(p, x) for p, x in P[i + 1:j] if p <= e.get("last", 10**6) and (b, p) not in notes]
        where = f"{name}, {lab(b)} p. {e['page']}"
        for a, new in e.get("edit", []):
            at = [n for n, (_, x) in enumerate(rows) if a in x]
            if len(at) != 1:
                raise SystemExit(f"{where}: edit found {len(at)} times: {a!r}")
            rows[at[0]] = (rows[at[0]][0], rows[at[0]][1].replace(a, new))
        first, last = P[i][0], rows[-1][0]
        parts, rules, prof, shared = [["", []]], [], None, []
        if "common" in e:
            c = head(e["common"][0], next(n for n, (p, _) in enumerate(P) if p == e["page"]))
            shared = [x for _, x in P[c + 1:head(e["common"][1], c + 1)]]
        for a in range(len(rows) - 1):                       # "–Name of the speaker I" + "have heard": the I opens the next paragraph
            if re.match(r"[–—-]", rows[a][1]) and rows[a][1].endswith(" I") and re.match(r"[a-z]", rows[a + 1][1]):
                rows[a], rows[a + 1] = (rows[a][0], rows[a][1][:-2]), (rows[a + 1][0], "I " + rows[a + 1][1])
        n, special = 0, False
        while n < len(rows):
            p, x = rows[n]
            nxt = rows[n + 1][1] if n + 1 < len(rows) else ""
            n += 1
            if x.startswith("#") and STAT.match(nxt):
                body, m = [], n + 2
                while m < len(rows) and not rows[m][1].startswith("#"):
                    body.append(rows[m][1])
                    m += 1
                if key(x) in {key(w) for w in e.get("without", [])}:
                    n = m
                    continue
                if key(x) != key(e.get("profile", name)) or prof:
                    raise SystemExit(f"{where}: unexpected profile {x!r}")
                prof, own = profile(e, rows[n + 1][1], " ".join(body), where)
                rules += own
                at, n = p, m
            elif x.startswith("#") and e.get("ship") and nxt.startswith("Hull: "):
                prof, at = [], p
                while not rows[n][1].startswith(("#", "†")):
                    a, v = rows[n][1].split(": ", 1)
                    prof += [f"**{a}:** {v}", ""]
                    sizes[name] = (f"{v} hull integrity" if a == "Hull Integrity" else sizes.get(name, ("—",))[0], "ship rules")
                    n += 1
                rules += [f"**{rows[n][1].split(': ', 1)[0]}:** {rows[n][1].split(': ', 1)[1]}", ""]
                n += 1
            elif x.startswith("#"):
                special = key(x) == "specialrules"
                if not special:
                    h = x.lstrip("# ")
                    parts.append([nice(h) if h.isupper() else h, []])
            elif special:
                at_ = list(RULE.finditer(x))
                if not at_ or at_[0].start():
                    raise SystemExit(f"{where}: special rules not read: {x[:80]!r}")
                for m, z in zip(at_, at_[1:] + [None]):
                    v, *bullets = re.split(r" ?• ?", x[m.end():z.start() if z else len(x)].strip())
                    rules += [f"**{m[1]}:** {v}", ""] + ([*("- " + y for y in bullets), ""] if bullets else [])
            else:
                to = parts[-1][1]
                if re.match(r"[a-z(]", x):                   # goes on where a page, column or box cut the text
                    if not (to and UNFINISHED.search(to[-1])):
                        to = next((q[1] for q in reversed(parts) if q[1] and UNFINISHED.search(q[1][-1])), None)
                    if to is None:
                        raise SystemExit(f"{where}: loose end: {x[:80]!r}")
                    to[-1] += " " + x
                elif to and UNFINISHED.search(to[-1]) and not re.match(r"[–—-]", to[-1]) and not re.match(r"[“–—-]", x):
                    to[-1] += " " + x                        # cut before a capital: "a seemingly crippled" + "Eldar ship"
                else:
                    to.append(x)
        if prof is None:
            raise SystemExit(f"{where}: no profile")
        title = e.get("title", name)
        slug = slugify(title)
        if slug in taken or folder / f"{slug}.md" in pages:
            raise SystemExit(f"{title}: file name taken by {taken.get(slug)}; give the entry another title")
        e["title"], e["slug"] = title, slug
        used = e.get("notes", [])
        out = front(title, slug, "creature", ["creature", slugify(e["group"])], [meta[b]["line"]], [f"{meta[b]['line']}/{b} p{p}" for p in sorted({*range(first, last + 1), *used})], today)
        out += [f"# {title}", "", f"[{e['group']}]({FOLDER}.md#{re.sub(r'[^a-z0-9 -]', '', e['group'].lower()).replace(' ', '-')}). Rogue Trader.", "", "## Profile", ""] + prof
        if e.get("ship"):
            out += ["_This creature is printed with a starship profile and uses the rules for starships._", ""]
        if rules:
            out += ["### Special rules", ""] + rules
        for t, h, body in e.get("tables", []):
            out += [f"### {t}", "", "| " + " | ".join(h) + " |", "|" + "---|" * len(h)] + ["| " + " | ".join(r) + " |" for r in body] + [""]
        out += [cite(b, at, at), "", "## Description", ""]
        parts[0][1][:0] = shared
        for h, ps in parts:
            if h and not ps:
                raise SystemExit(f"{where}: empty section {h!r}")
            out += ([f"### {h}", ""] if h else []) + spaced([y for x in ps for y in re.split(r"(?<=”) (?=[–—])", x)])
        for p in used:
            out += [f"### Note printed on p. {p}", ""] + [y for x in notes[b, p] for y in ("> " + x, ">")][:-1] + [""]
        pages[folder / f"{slug}.md"] = out + [cite(b, first, last), ""]

    groups = list(dict.fromkeys(e["group"] for e in every))
    out = front("Creatures", FOLDER, "index", ["creature", "index"], sorted({meta[e["book"]]["line"] for e in every}), sorted({f"{meta[e['book']]['line']}/{e['book']}" for e in every}), today)
    out += ["# Creatures", "", "Creatures and kinds of opponents, sorted by group.", ""]
    for g in groups:
        out += [f"## {g}", "", "| Creature | Game line | Wounds | Movement | Source |", "|---|---|---|---|---|"]
        out += [f"| [{e['title']}]({e['slug']}.md) | {meta[e['book']]['line'].upper()} | {sizes[e['name']][0]} | {sizes[e['name']][1]} | {lab(e['book'])}, p. {e['page']} |" for e in every if e["group"] == g] + [""]
    pages[folder / f"{FOLDER}.md"] = out

    previous = snapshot([folder])
    shutil.rmtree(folder, ignore_errors=True)                # only now: a failed check leaves the old pages alone
    for f_, x in pages.items():
        write_page(f_, re.sub(r"\n{3,}", "\n\n", "\n".join(x)).rstrip() + "\n", previous.get(f_))
    args.review.write_text("\n".join(review) + "\n")
    print(f"{len(every)} creatures and 1 index page; {len(review)} remarks -> {args.review}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
