"""creature_categories.py -- one page per group of creatures (entities/creature-categories/): the books' general text about the
group and a list of its creatures. Called by build_creature_pages.py; the text to use is listed in data/creature_categories.json.
Descriptions of single weapons and gear are left out where their own page has them.
"""
import json
import re
from pathlib import Path

FOLDER = "creature-categories"
joined = []                                                  # capital letter after an unfinished paragraph: worth a look
UNFINISHED = re.compile(r"[^.!?:”\"…)]$")
SQUASH = lambda x: re.sub(r"[^a-z]", "", re.sub(r"\]\([^)]*\)", "]", x).lower())                                   # noqa: E731


def section(rows, sec, moves, apart, skip_text, maxim, nice, key):
    """-> [(heading, [paragraphs])], last page"""
    i = next((n for n, (p, x) in enumerate(rows) if p == sec["page"] and x.startswith("#") and key(x) == key(sec["start"])), None)
    if i is None:
        raise SystemExit(f"creature_categories: no heading {sec['start']!r} on p. {sec['page']} of {sec['book']}")
    rows = [(p, y) for p, x in rows for y in (re.split(r"(?<=[”.!-]) (?=–[A-Z][^.]{3,90}$)", x) if not x.startswith(("#", "|")) else [x])]
    i = next(n for n, (p, x) in enumerate(rows) if p == sec["page"] and x.startswith("#") and key(x) == key(sec["start"]))
    parts, last, saw_stop = [["", []]], sec["page"], "stop" not in sec
    heads = [n for n, (p, x) in enumerate(rows) if x.startswith("#")] + [len(rows)]
    own_page = set()                                         # weapons and gear whose whole text is on their own page
    for a, z in zip(heads, heads[1:]):
        body = [x for _, x in rows[a + 1:z] if not x.startswith("|") and len(x) > 60]
        if body and all(skip_text(x) for x in body):
            own_page.update(range(a, z))
    for n, (p, x) in enumerate(rows[i + 1:], i + 1):
        if p > sec.get("last", sec["page"] + 3):
            break
        if x.startswith("#") and "stop" in sec and key(x) == key(sec["stop"]):
            saw_stop = True
            break
        if n in own_page:
            continue
        if x.startswith("#"):
            h = x.lstrip("# ")
            if re.match(r"[–-]", h):                         # a signature set as a heading
                parts[-1][1].append("–" + h.lstrip("–- "))
            else:
                parts.append([nice(h.upper()) if re.search(r"[a-z][A-Z]", h) or h.isupper() or h.islower() else h, []])
            continue
        if x.startswith("|") or re.match(r"Table \d|[†‡]|\d+$", x) or maxim(x):
            continue
        last = max(last, p)
        to = parts[-1][1]
        m = next((m for m in moves if m[0] == sec["book"] and m[1] == p and x.startswith(m[2])), None)
        if m:
            to = next(q[1] for q in parts if key(q[0]) == key(m[3])) if key(m[3]) != key(sec["start"]) else parts[0][1]
        if to and (s := re.match(r"([–—].*) ([A-Z])$", to[-1])) and re.match(r"[a-z]", x):      # the big first letter, stuck to the signature before
            to[-1], x = s[1], s[2] + (" " if s[2] in "AI" else "") + x
        elif re.match(r"[a-z(]", x):
            hit = next((q[1] for q in reversed(parts) if q[1] and UNFINISHED.search(q[1][-1])), None)
            if not hit:
                raise SystemExit(f"creature_categories: loose end on p. {p} of {sec['book']}: {x[:80]!r}")
            hit[-1] += " " + x
            continue
        elif to and not any(a[0] == sec["book"] and a[1] == p and x.startswith(a[2]) for a in apart) and len(to[-1]) > 95 and UNFINISHED.search(to[-1]) and not re.match(r"[“–—-]", x) and not re.match(r"[–—]", to[-1]):
            joined.append((p, to[-1][-40:], x[:40]))
            to[-1] += " " + x
            continue
        to.append(x)
    if not saw_stop:
        raise SystemExit(f"creature_categories: {sec['book']} p. {sec['page']}: end heading {sec['stop']!r} not found")
    return [q for q in parts if q[1]], last


def pages(root, out, books, load_book, meta, by_title, maxims, drops, tools):
    """{path: lines}"""
    front, spaced, nice, key, slugify, cite, lines_names, order, today = tools

    def name_case(h):
        return re.sub(r"\bIv\b|\bNpcs\b|(?<=\d)(?:St|Nd|Rd|Th)\b", lambda m: {"Iv": "IV", "Npcs": "NPCs"}.get(m[0], m[0].lower()), re.sub(r"(?<=[’'])(?:gol|vath)\b", lambda m: m[0].capitalize(), nice(h)))
    data = json.loads((root / "data/creature_categories.json").read_text())
    cats = data["categories"]
    known = [SQUASH(p.read_text()) for d in ("weapons", "gear", "armour") for p in (out / d).glob("*.md")]
    known = "\n".join(known)
    groups = list(dict.fromkeys(es[0]["group"] for es in by_title.values()))
    unused = [g for c, v in cats.items() for g in [c, *v.get("covers", [])] if g not in groups and "covers" not in cats.get(g, {})]
    if unused:
        raise SystemExit(f"creature_categories: groups without creatures: {unused}")
    parent, result = {g: c for c, v in cats.items() for g in v.get("covers", [])}, {}
    for name in [c for c in cats if c not in groups] + groups:
        cat = cats.get(name, {})
        mine = [es for es in by_title.values() if es[0]["group"] == name]
        secs, text = cat.get("sections", []), []
        secs = sorted(secs, key=lambda s: order.index(meta[s["book"]]["line"]))
        lines = sorted({meta[s["book"]]["line"] for s in secs} | {meta[e["book"]]["line"] for es in mine for e in es}, key=order.index)
        src, shown = [], None
        for s in secs:
            b = s["book"]
            rows = load_book(b)
            for bk, p, a, new in data["edits"]:
                if bk == b and s["page"] <= p <= s.get("last", s["page"] + 3):
                    at = [n for n, (q, x) in enumerate(rows) if q == p and a in x]
                    if len(at) != 1:
                        raise SystemExit(f"creature_categories: edit found {len(at)} times on p. {p} of {b}: {a!r}")
                    rows[at[0]:at[0] + 1] = [(p, y) for y in rows[at[0]][1].replace(a, new).split("\n") if y]
            for bk, p, a, after in data["order"]:
                if bk == b and s["page"] <= p <= s.get("last", s["page"] + 3):
                    k = next(n for n, (q, x) in enumerate(rows) if q == p and x.startswith(a))
                    row = rows.pop(k)
                    rows.insert(next(n for n, (q, x) in enumerate(rows) if q == p and x.startswith(after)) + 1, row)
            skip = lambda x: len(x) > 150 and SQUASH(x[30:130]) in known                                           # noqa: E731
            maxim = lambda x: key(x) in maxims                                                                     # noqa: E731
            parts, last = section([(p, x) for p, x in rows if (b, p, x[:60]) not in drops], s, data["moves"], data["apart"], skip, maxim, name_case, key)
            if meta[b]["line"] != shown:
                shown = meta[b]["line"]
                text += [f"## {lines_names[shown]}", ""]
            own = name_case(s["start"].upper()) if re.search(r"[a-z][A-Z]", s["start"]) or s["start"].isupper() else s["start"]
            own = s.get("title") or re.sub(r"(?i)^chapter [ivx]+: ", "", own)
            text += [f"### {own[0].upper() + own[1:]}", ""]
            for h, ps in parts:
                text += ([f"#### {h}", ""] if h else []) + spaced([y for x in ps for y in re.split(r"(?<=[”.]) (?=[–—][A-Z])", x)])
            text += [cite(b, s["page"], last), ""]
            src += [f"{meta[b]['line']}/{b} p{p}" for p in range(s["page"], last + 1)]
        taken = slugify(name) in {es[0]["slug"] for es in by_title.values()}      # the group "Risen Dead" and the creature "Risen Dead"
        page = front(name, slugify(name) + ("-group" if taken else ""), "creature-category", ["creature-category"], lines, src or sorted({f"{meta[e['book']]['line']}/{e['book']}" for es in mine for e in es}), today)
        page += [f"# {name}", ""]
        if name in parent:
            page += [f"**Part of:** [{parent[name]}]({slugify(parent[name])}.md)", ""]
        if cat.get("covers"):
            page += ["## Groups", ""] + [f"- [{g}]({slugify(g)}.md)" for g in cat["covers"]] + [""]
        for kind, folder, head in (("creature", "creatures", "Creatures"), ("npc", "npcs", "Named characters")):
            of = sorted((es for es in mine if es[0]["kind"] == kind), key=lambda es: es[0]["title"])
            if of:
                page += [f"## {head}", ""] + [f"- [{es[0]['title']}](../{folder}/{es[0]['slug']}.md) ({', '.join(meta[e['book']]['line'].upper() for e in es)})" for es in of] + [""]
        result[out / FOLDER / f"{slugify(name)}.md"] = page + text
    return result
