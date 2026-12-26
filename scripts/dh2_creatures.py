"""dh2_creatures.py -- creatures and named characters of Dark Heresy 2nd ed. for build_creature_pages.py.

Source: data/dh2_profiles.json (pages read by position, see read_dh2_profiles.py) and data/dh2_creature_entries.json (group, kind, title and
repairs per figure). Layout approved by the user 2026-12-26, see docs/PLAN.md.
"""
import json
import re

CHARS = ["WS", "BS", "S", "T", "Ag", "Int", "Per", "WP", "Fel", "Ifl"]
FIELDS = ["Skills", "Talents", "Traits", "Gear", "Psychic Powers", "Cybernetics", "Fate Points", "Psyker"]
FIRST = re.compile(r"\*\*(Skills|Talents|Traits):\*\*")
NAMED = re.compile(r"\*\*([^*]+?):\*\* ?(.*)$", re.S)
POWER = ["Action", "Focus Power", "Range", "Sustained", "Subtype", "Effect"]
LIGATURES = ("f", "fi", "fl", "ff", "ffi", "ffl")


def repair(text, book_text, ligatures):
    """Letters lost with a ligature ("ighting", "lesh") and words cut at the end of a line, both checked against the text of the book."""
    squeezed, words = book_text

    def cut(m):
        whole, dash = m[1] + m[2], f"{m[1]}-{m[2]}"
        return whole if whole in words and dash not in words else dash
    text = re.sub(r"([A-Za-z’']+)- ?\n([A-Za-z’']+)", cut, text).replace("\n", " ").replace("\t", " ")
    text = re.sub(r"\b([A-Za-z]+)- ([A-Za-z]+)", lambda m: f"{m[1]}-{m[2]}" if f"{m[1]}-{m[2]}" in words else m[1] + m[2] if m[1] + m[2] in words else m[0], text)
    text = re.sub(r"(?i)(dark heresy)(?=core)", r"\1 ", text)
    if not ligatures:
        return re.sub(r" {2,}", " ", text).strip()
    out = re.split(r"([A-Za-z’']+)", text)
    sq = lambda x: re.sub(r"[^a-z]", "", x.lower())                                                             # noqa: E731
    for n in range(1, len(out), 2):
        before, after = sq("".join(out[max(0, n - 6):n]))[-9:], sq("".join(out[n + 1:n + 7]))[:9]
        w = sq(out[n])
        if before + w in squeezed or w + after in squeezed:
            continue
        for k in range(len(out[n]) + 1):
            v = next((out[n][:k] + x + out[n][k:] for x in LIGATURES if before + sq(out[n][:k] + x + out[n][k:]) in squeezed and len(before) > 5), None)
            if v:
                out[n] = v
                break
    return re.sub(r" {2,}", " ", "".join(out)).strip()


def armour(fig):
    a, t = fig["armour"], fig["total"]
    a = {k: v if v is not None else "—" for k, v in a.items()}
    a = {k: "—" if re.fullmatch("[–—-]", v) else v for k, v in a.items()}
    t = {k: "—" if v is None else v for k, v in t.items()}
    if len(set(a.values())) == 1 and len(set(t.values())) == 1:
        one, total = a["Body"], t["Body"]
        return [f"**Armour:** {'none' if one == '—' else one + ' on all locations'}, total defence {total}", ""], f"{one} all"
    counts = {}
    for k, v in a.items():
        counts.setdefault(v, []).append(k)
    short = ", ".join(f"{v} {'/'.join(ks)}" for v, ks in counts.items()) if len(counts) > 1 else f"{a['Body']} all"
    short = short.replace("Right Arm/Left Arm", "Arms").replace("Right Leg/Left Leg", "Legs")
    return ["| Hit location | " + " | ".join(a) + " |", "|" + "---|" * 7, "| Armour | " + " | ".join(a.values()) + " |", "| Total defence | " + " | ".join(t.values()) + " |", ""], short


def weapons(fig, link):
    head = ["Weapon", "Class", "Range", "RoF", "Damage", "Pen", "Clip", "Reload", "Special"]
    rows = []
    for w in fig["weapons"]:
        name = re.sub(r" \((?:\d+|Pair)\)$", "", w["name"])
        g = lambda k: re.sub(r"^[–-]$", "—", w.get(k, "").strip()) or "—"                                      # noqa: E731
        small = lambda x: re.sub(r"\bfull\b", "Full", re.sub(r"\bhalf\b", "Half", x.lower())) if re.search("[a-z]", x) else x      # noqa: E731
        kind = g("class").capitalize()
        dam = re.sub(r" ?\(([a-z])\)", lambda m: f" ({m[1].upper()})", g("dmg").replace("D", "d"))
        rof = re.sub(r"[—-]", "–", g("rof").upper().replace(" ", "")) if "/" in g("rof") else g("rof")
        special = ", ".join(x[0].upper() + x[1:] for x in re.split(r", ?(?![^(]*\))", g("special")) if x) or "—"
        rows.append([link(name), kind, g("rng").lower().replace("sb", "SB"), rof, dam, g("pen"), g("clip"), small(g("rld")), special])
    used = [n for n in range(9) if n in (0, 4, 5) or any(r[n] != "—" for r in rows)]
    return ["| " + " | ".join(head[n] for n in used) + " |", "|" + "---|" * len(used)] + ["| " + " | ".join(r[n] for n in used) + " |" for r in rows] + [""]


def collect(root, texts):
    """[(entry data, figure, heading, description, run of fields and rules, first page, page of the figure)]"""
    items = json.loads((root / "data/dh2_profiles.json").read_text())
    data = json.loads((root / "data/dh2_creature_entries.json").read_text())
    todo, out, problems = {(e["book"], e["page"], e["figure"]): e for e in data["entries"]}, [], []
    for b in dict.fromkeys(e["book"] for e in data["entries"]):
        S = [(int(p), it) for p, its in sorted(items[b].items(), key=lambda v: int(v[0])) for it in its]
        fix = lambda x: repair(x, texts(b), b == "dh2-enemies-within")                                                                     # noqa: E731
        claimed = set()
        for n in [n for n, (_, it) in enumerate(S) if it[0] == "block"]:
            page, fig = S[n][0], S[n][1][1]
            e = todo.pop((b, page, fig["title"]), None)
            k = None if e and e.get("no_fields") else next((m for m in range(n + 1, min(n + 60, len(S))) if m not in claimed and S[m][1][0] == "p" and FIRST.match(S[m][1][1])), None)
            run = []
            if k is not None:
                for m in range(k, len(S)):
                    q, it = S[m]
                    if it[0] != "p" or m > k and it[1].startswith("**Skills:**"):
                        break
                    if e and any(it[1].startswith(x) for x in e.get("until", [])):
                        break
                    claimed.add(m)
                    run.append(fix(it[1]))
            if not e:
                continue
            h = next((m for m in range(n - 1, -1, -1) if S[m][1][0] == "h" and ("heading" not in e or S[m][1][2] == e["heading"])), None)
            if h is None:
                problems.append(f"{fig['title']} ({b} p. {page}): no heading {e.get('heading')!r}")
                continue
            text = [] if e.get("no_text") else [[x[0], fix(x[1] if x[0] == "p" else x[2])] for i, (q, x) in enumerate(S[h + 1:n], h + 1) if x[0] != "block" and i not in claimed and not any((x[1] if x[0] == "p" else x[2]).startswith(y) for y in e.get("drop", []))]
            if k is not None and e.get("behind"):            # a part of the description stands behind the figure
                text += [["p", fix(x[1])] for q, x in S[n + 1:k] if x[0] == "p"]
            if e.get("text_until"):
                text = text[:next((i for i, x in enumerate(text) if x[1].startswith(e["text_until"])), len(text))]
            if e.get("text_from"):                           # may stand inside a paragraph
                i = next((i for i, x in enumerate(text) if e["text_from"] in x[1]), None)
                if i is None:
                    problems.append(f"{fig['title']} ({b} p. {page}): no text {e['text_from']!r}")
                else:
                    text = [["p", text[i][1][text[i][1].index(e["text_from"]):]]] + text[i + 1:]
            if e.get("text_also"):                           # a paragraph about this one printed in the entry of another
                p2, start = e["text_also"]
                text = [["p", fix(NAMED.match(x[1])[2] if NAMED.match(x[1]) else x[1])] for q, x in S if q == p2 and x[0] == "p" and x[1].startswith(start)] + ([] if e.get("no_text") else text)
            for a, new in e.get("edit", []):
                hit = [i for i, x in enumerate(run) if a in x]
                if len(hit) != 1:
                    problems.append(f"{fig['title']} ({b} p. {page}): edit found {len(hit)} times: {a!r}")
                    continue
                run[hit[0]:hit[0] + 1] = [y for y in run[hit[0]].replace(a, new).split("\n") if y]
            out.append((e, fig, text, run, S[h][0], page))
    problems += [f"no figure for {k}" for k in todo]
    return out, problems


def entries(root, texts, tools):
    """The entries as build_creature_pages.py keeps them in `done`."""
    listed, talents, traits, weapon_link, link_names, gear_table, slugify, review = tools
    found, problems = collect(root, texts)
    done = []
    for e, fig, text, run, first, page in found:
        where = f"{e['title']}, {e['book']} p. {page}"
        fields, rules, last_ = {}, [], None
        for x in run:
            x = re.sub(r" ?(†+) ?(?=[A-Z][^.:]{2,40}: )", r" \1", x)
            x, *foot = re.split(r"(?<=[.):\w]) (?=†+ ?[A-Z][^.:]{12,}\s)", x)
            m = NAMED.match(x)
            name = m[1].lstrip("† ") if m else None
            if m and name in FIELDS and name not in fields:
                fields[name] = m[2].strip()
                last_ = ("f", name)
            elif m and name in POWER and rules:              # the lines of a psychic power printed in the profile
                rules[-1][1] += f"\n- **{name}:** {m[2].strip()}"
                last_ = ("r", None)
            elif m:
                rules.append([name, m[2].strip()])
                last_ = ("r", None)
            elif x.startswith("•") and (rules or last_):
                y = "\n- " + re.sub(r"^([^:.]{3,40}): ", r"**\1:** ", x.lstrip("• "))
                if rules:
                    rules[-1][1] += y
                else:
                    fields[last_[1]] += y
            elif last_ and last_[0] == "f" and not rules and not re.search(r"[.]$", fields[last_[1]]) or last_ and last_[0] == "f" and re.match(r"[a-z(+]", x):
                fields[last_[1]] += " " + x
            elif rules:
                rules[-1][1] += ("\n\n" if re.match(r"[A-Z]", x) and re.search(r"[.!?)”]$", rules[-1][1]) else " ") + x
            else:
                problems.append(f"{where}: loose text {x[:70]!r}")
            for y in foot:
                sign, y = re.match(r"(†+) ?(.*)$", y, re.S).groups()
                r = re.match(r"([A-Z][^.:]{2,40}): (.*)$", y, re.S)
                shown = any(re.search(rf"(?<!†){sign}(?!†)", str(v)) for w in fig["weapons"] + e.get("weapons", []) for v in w.values())
                rules.append([r[1], r[2]] if r else [f"Note {sign}" if shown else "Note", y])
        gaps = [k for g in ("chars",) for k, v in fig[g].items() if v is None] + [k for k in ("wounds",) if not fig[k]] + [k for k in ("total",) if None in fig[k].values()] + (["move"] if None in fig["move"] else [])
        if gaps:
            problems.append(f"{where}: not read: {gaps}")
        cells = []
        for c in CHARS:
            v = str(fig["chars"][c])
            v = "—" if re.fullmatch("[–—-]", v) else v
            cells.append(v + (f" ({fig['bonus'][c]})" if c in fig["bonus"] and v != "—" else ""))
        tier = m[1] if (m := re.search(r"\((Troop|Elite|Master)\)$", fig["title"])) else None
        move = "/".join(str(v) for v in fig["move"])
        lines, short = armour(fig)
        prof = ([f"**Type:** {tier}", ""] if tier else []) + ["| " + " | ".join(CHARS) + " |", "|" + "---|" * 10, "| " + " | ".join(cells) + " |", "", f"**Movement:** {move}", "", f"**Wounds:** {fig['wounds']}", ""]
        if fig["threat"]:
            prof += [f"**Threat:** {fig['threat']}", ""]
        prof += lines
        noted = {re.sub(r"[^a-z0-9]", "", a.lower()) for a, _ in rules}
        for name in FIELDS:
            v = fields.get(name)
            if v is None:
                continue
            v, *more = v.split("\n", 1)
            if name in ("Talents", "Traits"):
                v = listed(v, talents if name == "Talents" else traits, traits if name == "Talents" else talents, noted, where)
            elif name in ("Gear", "Cybernetics"):
                v = link_names(v.rstrip(". "), gear_table, "gear")
            y = f"**{name}:** {v.rstrip('. ') if name == 'Skills' else v}"
            prof += [y, ""] + (more[0].split("\n") + [""] if more else [])
        prof += weapons({"weapons": fig["weapons"] + e.get("weapons", [])}, weapon_link)
        out = []
        for a, v in rules:
            v, *more = v.split("\n", 1)
            out += [f"**{a}:** {v}".rstrip(), ""]
            for y in (more[0].split("\n") if more else []):
                if out[-1] == "" and y.startswith("- ") and out[-2].startswith("- "):
                    out.pop()
                if y:
                    out += [y, ""]
        body = []
        for kind, x in text:
            if kind == "h":
                body += [f"### {x}", ""]
            elif x.startswith("•"):
                if body and body[-1] == "" and body[-2].startswith("- "):
                    body.pop()
                body += ["- " + x.lstrip("• "), ""]
            elif m := re.match(r"(\*\*Influence Cost:\*\* \d+) (?:(.*? by \d+) )?([A-Z].*)$", x, re.S):
                body += [m[1], ""] + ([m[2] + ".", ""] if m[2] else []) + [m[3], ""]
            else:
                body += [x, ""]
        done.append({"title": e["title"], "book": e["book"], "page": page, "group": e["group"], "kind": e["kind"], "slug": slugify(e["title"]), "name": f"{e['book']}|{e['title']}", "first": min(first, page), "last": page, "at": page,
                     "row": cells[:9] + [fig["wounds"], move, short], "threat": ", ".join(x for x in (tier, fig["threat"]) if x) or "—", "body_prof": prof, "body_rules": out, "body_text": body})
    return done, problems
