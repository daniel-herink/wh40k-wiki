#!/usr/bin/env python3
"""build_dh2_pages.py -- entities/{backgrounds,roles,elite-advances}/NAME-dh2.md: the character options of Dark Heresy 2nd edition.

One page per entry and one index page per type, from data/dh2_options.json. The rules box of an entry stands in the middle
of its running text in the books; it is taken out and put on top. Talents and powers an elite advance unlocks are listed
with links: their text is on their own pages. An unknown heading or an unread rule stops the build.

Usage: python scripts/build_dh2_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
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
from build_talent_pages import key  # noqa: E402
from page_io import snapshot, write_page  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FAQ, CORE = "dh2-dark-heresy-2nd-ed-faq-v12", "dh2-core-rulebook"
FOLDER = {"background": "backgrounds", "role": "roles", "elite-advance": "elite-advances"}
INDEX = {"background": "Backgrounds (DH2)", "role": "Roles (DH2)", "elite-advance": "Elite Advances (DH2)"}
RULES = {"background": ["Starting Skills", "Starting Talents", "Starting Traits", "Starting Trait", "Starting Corruption and Mutation", "Starting Malignancy", "Starting Equipment",
                        "Background Bonuses", "Background Bonus", "Background Aptitude", "Recommended Roles"],
         "role": ["Role Aptitudes", "Role Talent", "Role Bonus"],
         "elite-advance": ["Experience Cost", "Prerequisites", "Instant Changes", "Equipment", "Unlocked Advances"]}
NEED = {"background": {"Starting Skills", "Starting Talents", "Starting Equipment", "Background Aptitude", "Recommended Roles"}, "role": set(RULES["role"]),
        "elite-advance": {"Experience Cost", "Prerequisites", "Instant Changes", "Unlocked Advances"}}
FIELD = re.compile(r"(Tier|Prerequisites?|Aptitudes?|Effect): ")
ADVANCES = re.compile(r"\s*\b(Characteristics|Skills|Talents|Psychic Powers|Elite Advance): ")


def entries():
    return json.loads((ROOT / "data/dh2_options.json").read_text())["entries"]


def option_links(kind):
    """{name: link target} for the pages of other builders, seen from a folder next to this one."""
    return {e["name"]: f"../{FOLDER[kind]}/{slugify(e['name'])}-dh2.md" for e in entries() if e["kind"] == kind}


def commas(text):
    """Split at the commas outside brackets."""
    return [x.strip() for x in re.split(r",\s*(?![^()]*\))", text) if x.strip()]


def numerals(x):
    """"the awful st truths of the 41 Millennium": the raised letters come first in the text layer."""
    m = re.search(r"(?:^|(?<= ))(st|th) ", x)
    if m and re.search(r"\b(41 Millennium|Havarth 237)\b", x):
        x = x[:m.start()] + x[m.end():]
        x = re.sub(r"\b(41)(?= Millennium)|\b(Havarth 237)\b", lambda k: k[0] + m[1], x, count=1)
        x = re.sub(r"^he one", "The one", x)
    return x


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    from build_origin_pages import front, join, load, section, spaced
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    today, books, pages = dt.date.today().isoformat(), {}, {}
    every = entries()

    def paras(b):
        if b not in books:
            books[b] = [(p, numerals(x)) for p, x in load(args.raw_dir, meta[b])]
        return books[b]
    lab = lambda b: source_label({"slug": b, "line": meta[b]["line"]}, meta) + not_official({"slug": b}, meta)      # noqa: E731
    cite = lambda b, p, q: f"_Source: {lab(b)}, p. {p}" + (f"–{q}" if q != p else "") + "_"                          # noqa: E731
    slug = lambda n: slugify(n) + "-dh2"                                                                            # noqa: E731
    talent_pages, trait_pages, power_pages = (names(args.out / d) for d in ("talents", "traits", "psychic-powers"))
    talent_pages["Clues from the Crowd"] = talent_pages["Clues from the Crowds"]
    trait_pages["Dark-sight"] = trait_pages["Dark Sight"]
    trait_pages["Soul Bound"] = trait_pages["Soul-Bound"]
    for c in ("Agility", "Strength", "Toughness"):           # one page for all characteristics
        trait_pages[f"Unnatural {c}"] = trait_pages["Unnatural Characteristic"]
    by_key = {key(n): t for n, t in talent_pages.items()}
    power_key = {key(n): t for n, t in power_pages.items()}
    talent, trait = linker(talent_pages), linker(trait_pages)
    options = {k: option_links(k) for k in FOLDER}

    def listed(text, table):
        """A comma list with each entry linked by its name without the bracket."""
        out = []
        for x in commas(text):
            t = table.get(key(re.sub(r"\s*\(.*", "", x)))
            out.append(re.sub(r"^[^(]*[^( ]", lambda m: f"[{m[0]}]({t})", x) if t else x)
        return ", ".join(out)

    def by_words(text):
        """Link elite advances, then talents in clauses that say talent and traits in clauses that say trait."""
        for n, t in options["elite-advance"].items():
            text = re.sub(rf"(?<!\[)\b{n}(?= elite advance)", f"[{n}]({t})", text, count=1)
        for n, t in options["background"].items():
            text = re.sub(rf"(?<!\[)\b{n}(?= [Bb]ackground)", f"[{n}]({t})", text, count=1)
        return " ".join(talent(s) if re.search(r"\b[Tt]alents?\b", s) else trait(s) if re.search(r"\b[Tt]raits?\b", s) else s for s in re.split(r"(?<=[.!?•]) ", text))

    def label_of(x, kind):
        """(label, rest) when a paragraph is or starts with a rule label."""
        bare = x.lstrip("# ")
        for h in RULES[kind]:
            if key(bare) == key(h):
                return h, ""
            if not x.startswith("#") and kind != "elite-advance" and re.match(re.escape(h) + r"\b ", bare, re.I):
                return h, bare[len(h):].strip()
        return None

    role_names = [e["name"] for e in every if e["kind"] == "role"]
    roles_re = re.compile(rf"(?:(?:{'|'.join(role_names)})(?:, )?)+")
    advised = {}

    for e in every:
        kind, name, b = e["kind"], e["name"], e["book"]
        sec = [(p, x) for p, x in section(paras(b), e["first"], e["last"], e["start"], e.get("stop"))]
        for a, new in e.get("edit", []):
            a, hit = a.split("\n"), None
            for n in range(len(sec) - len(a) + 1):
                if all(sec[n + i][1] == y for i, y in enumerate(a[:-1])) and sec[n + len(a) - 1][1].startswith(a[-1]):
                    hit = n
            if hit is None:
                raise SystemExit(f"{name}: edit not found: {a}")
            tail = sec[hit + len(a) - 1][1][len(a[-1]):]
            sec[hit:hit + len(a)] = [(sec[hit][0], y) for y in (new + tail).split("\n")]
        first, last = e["first"], max(p for p, _ in sec)
        parts, rules, talents, powers, boxes = [["", []]], {}, [], [], {}
        cur, mode, field = parts[0][1], "text", None
        boxed = {key(k): v for k, v in e.get("boxes", {}).items()}
        for _, x in sec:
            hit = label_of(x, kind) if mode == "rules" else None
            if x.startswith("#") and re.fullmatch(rf"{key(name)}(special)?rules", key(x)):
                mode, back = "rules", cur
                field = None
            elif hit:
                field = hit[0]
                rules[field] = [hit[1]] if hit[1] else []
            elif x.startswith("#"):
                h, k = x.lstrip("# "), key(x)
                mode = "text"
                if kind == "elite-advance" and (k in by_key or k in power_key):
                    cur = []
                    (talents if k in by_key else powers).append((k, cur))
                elif k in boxed:
                    cur = boxes[boxed[k]] = []
                else:
                    cur = []
                    parts.append([h, cur])
            elif mode == "rules":
                if field is None:                            # "A character with this background applies the following benefits:"
                    if x.rstrip().endswith(":") or x == f"A character with the {name} background":
                        continue
                    raise SystemExit(f"{name}: text before the first rule: {x[:80]!r}")
                got = rules[field]
                done = got and (field == "Recommended Roles" and roles_re.fullmatch(got[-1]) or field == "Role Bonus" and re.search(r"[.!?]$", got[-1])
                                or field == "Background Aptitude")
                if done:                                     # the box is over: the running text goes on
                    mode, cur = "text", back
                    cur.append(x)
                elif got and (not re.search(r"[.!?:”]$", got[-1])):
                    got[-1] += ("" if re.search(r"[a-z]-$", got[-1]) else " ") + x
                else:
                    got.append(x)
            else:
                cur.append(x)
        lost = NEED[kind] - set(rules)
        if lost or any(not v for v in rules.values()):
            raise SystemExit(f"{name}: rules not read: {lost or rules}")
        if kind == "background" and not roles_re.fullmatch(" ".join(rules["Recommended Roles"])):
            raise SystemExit(f"{name}: recommended roles not read: {rules['Recommended Roles']}")

        title = f"{name} (DH2)"
        out = front(title, slug(name), f"dh2-{kind}", [kind], ["dh2"], [f"dh2/{b} p{p}" for p in range(first, last + 1)] + ([f"dh2/{FAQ}"] if e.get("faq") else []), today)
        out += [f"# {title}", "", f"Dark Heresy 2nd edition [{INDEX[kind].split(' (')[0].lower().rstrip('s')}]({FOLDER[kind]}.md).", ""]
        text = join(parts[0][1])
        quote = []
        if kind != "elite-advance":                          # summary “quote” –who
            m = re.match(r"([^“]+?) (“.+”)$", text[0])
            if not m or not text[1].startswith("–"):
                raise SystemExit(f"{name}: summary and quote not read: {text[:2]}")
            n = 2
            who = text[1]
            if who.endswith(","):
                who, n = who + " " + text[2], 3
            out += [m[1], ""]
            quote = [m[2], "", re.sub(r"^–\s*", "–", who), ""]
            text = text[n:]
        out += ["## Rules", ""]
        for h in RULES[kind]:
            if h not in rules:
                continue
            v = rules[h]
            if h == "Recommended Roles":
                advised[name] = commas(v[0])
                v = [", ".join(f"[{x}]({options['role'][x]})" for x in advised[name])]
            elif h in ("Starting Talents", "Role Talent"):
                v = [talent(x) for x in v]
            elif h.startswith("Starting Trait"):
                v = [trait(x) for x in v]
            elif "Bonus" in h:
                v = [by_words(re.sub(r"^([^:]{3,40}):", r"_\1:_", x)) for x in v]
            else:
                v = [by_words(x) for x in v]
            v = [re.sub(rf"\[{re.escape(name)}\]\([^)]*-dh2\.md\)", name, x) for x in v]      # not to itself
            if "•" in v[0]:
                out += [f"**{h}:**", ""] + ["- " + re.sub(r"^((?:\[[^\]]+\]\([^)]+\))?[^:.\[]{0,40}):", r"**\1:**", y.strip()) for y in v[0].split("•") if y.strip()] + spaced(v[1:]) + ([""] if len(v) == 1 else [])
            else:
                out += [f"**{h}:** {v[0]}", ""] + spaced(v[1:])
        e["rules"] = {h: " ".join(v) for h, v in rules.items()}
        if talents:
            out += ["## Talents", "", f"Only a character with the {name} elite advance can buy these.", "", "| Talent | Tier | Prerequisites | Aptitudes |", "|---|---|---|---|"]
            for k, x in talents:
                x = " ".join(x)
                at = list(FIELD.finditer(x))
                f = {m[1].rstrip("s"): x[m.end():n.start() if n else len(x)].strip() for m, n in zip(at, at[1:] + [None])}
                if not {"Tier", "Aptitude", "Effect"} <= set(f):
                    raise SystemExit(f"{name}: talent not read: {k} {f}")
                real = next(n for n in talent_pages if key(n) == k)
                out.append(f"| [{real}]({talent_pages[real]}) | {f['Tier']} | {listed(f.get('Prerequisite', '—'), by_key)} | {f['Aptitude']} |")
            out += [""]
        if powers:
            out += ["## Psychic powers", "", f"Only a character with the {name} elite advance can buy these.", ""]
            out += [f"- [{next(n for n in power_pages if key(n) == k)}]({power_key[k]})" for k, _ in powers] + [""]
        if e.get("faq"):
            got = []
            for a in e["faq"]:
                n = next((n for n, (_, x) in enumerate(paras(FAQ)) if x.startswith(a)), None)
                if n is None:
                    raise SystemExit(f"{name}: not in the FAQ: {a!r}")
                p, x = paras(FAQ)[n]
                got.append((p, re.sub(r"\s*\b(Question|Answer): ", lambda m: ("\n\n" if m.start() else "") + f"**{m[1]}:** ", x)))
            out += ["## Errata and FAQ", ""] + spaced([x for _, x in got]) + [f"_Source: {lab(FAQ)}, p. {', '.join(str(p) for p in sorted({p for p, _ in got}))}_", ""]
        out += ["## Description", ""] + quote + spaced(text)
        for h, xs in parts[1:]:
            k, xs = key(h), join(xs)
            if k.startswith("sample") and "background" in k or re.match(r"sample" + key(name), k):
                if not xs:
                    raise SystemExit(f"{name}: empty sample")
                who = re.sub(r"\b(Du|Of|The|Regimentum)\b", lambda m: m[1].lower() if m[1] != "Regimentum" else m[1], h.split(":", 1)[1].strip(" “”").title().replace("'S", "'s").replace("’S", "’s").replace("'Na", "'na").replace("'Se", "'se"))
                who = re.sub(r"(\d)(Rd|Th|St|Nd)\b", lambda m: m[1] + m[2].lower(), who)
                if h.split(":", 1)[1].strip(" “”")[:2] in who and not re.search(r"[a-z][A-Z]|\b[a-z]", h.split(":", 1)[1]):
                    who = h.split(":", 1)[1].strip(" “”")
                path1 = xs.pop() if kind == "role" else None                     # the last paragraph is the first sample path
                out += [f"## Sample {kind if kind == 'background' else 'character'}: {who[:1].upper() + who[1:]}", ""] + spaced(xs)
                if path1:
                    out += ["## Sample paths", "", path1, ""]
            elif k == "recommendedadvances":
                at = list(ADVANCES.finditer(" ".join(xs)))
                x = " ".join(xs)
                if not at or at[0].start():
                    raise SystemExit(f"{name}: recommended advances not read: {x[:80]!r}")
                out += ["**Recommended advances:**", ""]
                for m, n in zip(at, at[1:] + [None]):
                    v = x[m.end():n.start() if n else len(x)].strip()
                    if m[1] == "Elite Advance":
                        v = f"[{v}]({options['elite-advance'][v]})"
                    out.append(f"- **{m[1]}:** " + (listed(v, by_key) if m[1] == "Talents" else listed(v, power_key) if m[1] == "Psychic Powers" else v))
                out += [""]
            elif k == key(name) + "samplepaths":
                out += spaced(xs)
            elif k == "rolewithintheimperium":
                out += ["## Role within the Imperium", ""] + spaced(xs)
            elif k == "theroleofthe" + key(name):
                out += [f"## The role of the {name}", ""] + spaced(xs)
            elif k == key(name) + "characters":
                out += [f"## {name} characters", ""] + spaced(xs)
            elif re.fullmatch(rf"becominga?n?{key(name)}", k):
                out += [f"## Becoming a{'n' if name[0] in 'AEIU' else ''} {name}", ""] + spaced(xs)
            elif k in (key(name) + "talents", key(name) + "psychicpowers"):
                continue                                     # "The following talents are available only to ...": said above the list
            else:
                raise SystemExit(f"{name}: unexpected heading {h!r}")
        for h, xs in boxes.items():
            out += [f"## {h}", ""] + spaced(join(xs))
        out += [cite(b, first, last), ""]
        e["page"] = out
        pages[args.out / FOLDER[kind] / f"{slug(name)}.md"] = out

    for e in every:                                          # roles: who recommends them
        if e["kind"] == "role":
            back = [f"[{n}]({options['background'][n]})" for n in sorted(advised) if e["name"] in advised[n]]
            i = e["page"].index("## Description")
            e["page"][i:i] = [f"**Recommended for these backgrounds:** {', '.join(back) or '—'}", ""]

    # index pages: a table, then the general rules of the Core Rulebook
    def index(kind, first, last, start, stop, drop=(), cut=None):
        sec = [(p, x) for p, x in section(paras(CORE), first, last, start, stop)]
        notes, body, mode = [], [], "body"
        for p, x in sec:
            if x.startswith("### "):
                mode = "notes"
            elif x.startswith("#"):
                mode = "body"
                body.append("### " + {key(h): h for h in ("Using elite advances", "Narrative", "Instant changes", "Unlocked advances", "Gaining elite advances", "Prerequisites and restrictions",
                                                          "Working with the GM", "Free elite advances", "Elite advance descriptions")}[key(x)])
            elif mode == "notes":
                notes.append(x)
                mode = "body"                                # a sidebar is one paragraph
            else:
                body.append(x)
        body = [x for x in body if not any(x.startswith(a) for a in drop)]
        labels = "|".join(re.escape(h) for h in ("Starting Skills", "Starting Talents", "Starting Equipment", "Background Bonus", "Background Aptitude", "Recommended Roles", "Role Aptitudes", "Role Talents", "Role Special Ability"))
        lines = []
        for x in join(body):
            bits = re.split(rf" ?(?=\b(?:{labels}): )", x)
            for n, y in enumerate(bits):
                m = re.match(rf"({labels}): (.*)$", y)
                if m:                                        # the last definition runs into the text after it
                    a, *t = re.split(r"(?<=\.) (?=Each (?:player|role) )", m[2], maxsplit=1)
                    t = t[0] if t else ""
                    lines += [f"- **{m[1]}:** {a}"] + ([t] if t else [])
                elif y:
                    lines.append(y)
        text = []
        for n, y in enumerate(lines):
            text += [y] + ([] if y.startswith("- ") and n + 1 < len(lines) and lines[n + 1].startswith("- ") else [""])
        f = FOLDER[kind]
        out = front(INDEX[kind], f, "index", [kind, "index"], ["dh2"], [f"dh2/{CORE} p{p}" for p in range(first, last + 1)], today)
        out += [f"# {INDEX[kind]}", ""]
        mine = [e for e in every if e["kind"] == kind]
        link = lambda e: f"[{e['name']}]({slug(e['name'])}.md)"                                                    # noqa: E731
        src = lambda e: re.sub(r"^DH2 (?:Dark Heresy Second Edt?i?t?ion - )?", "", lab(e["book"])) + f", p. {e['first']}"          # noqa: E731
        head = lambda e, *hs: next((re.match(r"([^:]+):", e["rules"][h])[1] for h in hs if h in e["rules"]), "—")  # noqa: E731
        if kind == "background":
            out += ["| Background | Bonus | Aptitude | Recommended roles | Source |", "|---|---|---|---|---|"]
            out += [f"| {link(e)} | {head(e, 'Background Bonus', 'Background Bonuses')} | {e['rules']['Background Aptitude']} | {', '.join(advised[e['name']])} | {src(e)} |" for e in mine]
        elif kind == "role":
            out += ["| Role | Aptitudes | Talent | Bonus | Source |", "|---|---|---|---|---|"]
            out += [f"| {link(e)} | {e['rules']['Role Aptitudes']} | {e['rules']['Role Talent']} | {head(e, 'Role Bonus')} | {src(e)} |" for e in mine]
        else:
            out += ["| Elite advance | XP cost | Source |", "|---|---|---|"]
            out += [f"| {link(e)} | {e['rules']['Experience Cost']} | {src(e)} |" for e in mine]
        out += ["", "## General rules", ""] + [y for x in text for y in (re.split(r"(?<=”) (?=[–—])", x) if x else [""])]
        if notes and kind != "elite-advance":
            out += ["## Player notes", ""] + spaced(notes)
        pages[args.out / f / f"{f}.md"] = out + [cite(CORE, first, last), ""]

    index("background", 45, 46, "stage 2: Choose background", None)
    index("role", 61, 62, "stage 3: Choose role", None)
    index("elite-advance", 87, 88, "elite advances", None, drop=("set of habs on a nondescript world",))

    dirs = [args.out / f for f in FOLDER.values()]
    previous = snapshot(dirs)
    for d in dirs:
        shutil.rmtree(d, ignore_errors=True)                 # only now: a failed check leaves the old pages alone
    for f, x in pages.items():
        write_page(f, re.sub(r"\n{3,}", "\n\n", "\n".join(x)).rstrip() + "\n", previous.get(f))
    print(", ".join(f"{sum(e['kind'] == k for e in every)} {FOLDER[k]}" for k in FOLDER), "and 3 index pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
