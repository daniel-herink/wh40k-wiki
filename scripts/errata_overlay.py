"""errata_overlay.py -- puts the official errata and FAQ on the pages they concern. Used by write_page() in page_io.py.

data/errata.json is written by build_errata.py: {"folder/page": [{"item", "line", "text", "cite", "source"}]}. The printed rules stay as they are;
the corrections stand in a block of their own, at the end of the page or (list pages) at the end of the item's section.
What a page already quotes is left out. Adding twice changes nothing.

data/errata_changes.json has the values the errata change in tables and profiles. Each gets a corrected row or line under the printed one, and the block
starts with a list of them, old and new. "same": the wiki's edition of the book already prints the corrected value. A change that does not fit its
page stops the build.
"""
import json
import re
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "data/errata.json"
START, END = "<!-- errata -->", "<!-- /errata -->"
NOTE = "**Errata:** official corrections or answers for this page stand [at its end](#errata-and-faq)."
CHANGES = FILE.with_name("errata_changes.json")
MARK = "<!--corrected-->"
LINES = {"dh1": "Dark Heresy (1st ed.)", "rt": "Rogue Trader", "dw": "Deathwatch", "bc": "Black Crusade", "ow": "Only War", "dh2": "Dark Heresy (2nd ed.)"}
_data = _changes = None


def plain(s):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\]\([^)]*\)", "]", s).lower())


def data():
    global _data
    if _data is None:
        _data = json.loads(FILE.read_text()) if FILE.exists() else {}
    return _data


def changes(page):
    global _changes
    if _changes is None:
        _changes = {}
        for c in json.loads(CHANGES.read_text()):
            _changes.setdefault(c["page"], []).append(c)
    return _changes.get(page, [])


def unlinked(s):
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)


def cells(line):
    return [c.strip() for c in unlinked(line).strip().strip("|").split("|")]


def linked(new, printed):
    """The links of the printed line, put on the same names in the corrected text."""
    for name, to in dict(re.findall(r"\[([^\]]+)\]\(([^)]*)\)", printed)).items():
        new = re.sub(rf"(?<![\w\[]){re.escape(name)}(?![\w\]])", lambda m: f"[{name}]({to})", new, count=1)
    return new


def correct(text, c, cite):
    """One change -> (text with the corrected row or line, [(what, old, new)])"""
    where = f"errata: {c['page']}, {c['find']}"
    a, z = 0, len(text)
    head = c.get("in") or c["item"] or c.get("sec") or LINES[c["line"]]
    m = re.search(rf"(?ms)^## {re.escape(head)}{'' if c['item'] or c.get('sec') else '[^\n]*'}$.*?(?=^## |\Z)", text)
    if not m and (c.get("in") or c["item"]):                 # a rule on a page of general rules
        m = re.search(rf"(?ms)^#{{3,5}} {re.escape(head)}$.*?(?=^#+ |^_Source: |\Z)", text)
    if m:
        a, z = m.span()
    elif c["item"] or c.get("sec"):
        raise SystemExit(f"{where}: no heading {head!r}")
    ls = text[a:z].split("\n")
    at = [n for n, x in enumerate(ls) if re.search(c["find"], unlinked(x))]
    if not at or len(at) > 1 and not c.get("same"):
        raise SystemExit(f"{where}: {len(at)} lines found")
    n = at[0]
    if "value" in c:
        name, old = re.match(r"(?:- )?\*\*(.+?):\*\* (.*)", unlinked(ls[n])).groups()
        new = c["value"]
        if new.startswith("@"):
            x, y = new[1:].split(">")
            if old.count(x) != 1:
                raise SystemExit(f"{where}: {x!r} is not in {old!r}")
            new = old.replace(x, y)
        diff = [(name, old, new)] if old != new else []
        ls[n + 1:n + 1] = ["", f"**{name} (errata):** {linked(new, ls[n])}{MARK}"]
    else:
        top = n
        while ls[top - 1].startswith("|"):
            top -= 1
        cols, old = cells(ls[top]), cells(ls[n])
        new = list(old)
        for k, v in c["set"].items():
            new[cols.index(k)] = v
        diff = [(k, old[cols.index(k)], v) for k, v in c["set"].items() if old[cols.index(k)] != v]
        raw = [x.strip() for x in ls[n].strip().strip("|").split("|")]
        shown = [f"**{y}**" if x != y else r for x, y, r in zip(old, new, raw)]
        if cols[0] == "Source":
            book, page = re.match(r"_Source: (.*), p\. (.*)_$", cite).groups()
            shown[:3] = [f"{old[0]}, corrected by {book}", page, "errata" if cols[2] in ("Authority", "Characteristics") else shown[2]]
        elif cols[0] in ("Weapon", "Game line", "Hit location", "Action", "Critical Damage", "d5 Roll", "Component", "Colony Type"):
            shown[0] = f"{raw[0] if old[0] == new[0] else new[0]} (errata)"
        else:                                                # characteristics, vehicle speeds: no column for a name
            end = n
            while end + 1 < len(ls) and ls[end + 1].startswith("|"):
                end += 1
            shown, n = None, end
            ls[n + 1:n + 1] = ["", f"**{', '.join(k for k, _, _ in diff)} (errata):** {', '.join(v for _, _, v in diff)}{MARK}"]
        if shown:
            shown[0] += MARK
            ls.insert(n + 1, "| " + " | ".join(shown) + " |")
        if cols[0] in ("Weapon", "Action"):
            diff = [(f"{old[0].rstrip(' †')}, {k}", x, y) for k, x, y in diff]
        elif m and c.get("sec") and cols[0] == "Source":
            diff = [(f"{head}, {k}", x, y) for k, x, y in diff]
    if bool(c.get("same")) == bool(diff):
        raise SystemExit(f"{where}: {'differs from' if diff else 'already'} the printed value {diff}")
    return (text if c.get("same") else text[:a] + "\n".join(ls) + text[z:]), diff


def summary(done):
    """[(change, differences)] -> the list at the start of the block"""
    out = []
    for c, diff in done:
        if c.get("quiet"):
            continue
        out += [f"- {c['note']}"] if c.get("note") else [f"- {k}: {x} → {y}" for k, x, y in diff]
    out = ["**What changes:**", "", *dict.fromkeys(out), ""] if out else []
    if done and any(c.get("same") for c, _ in done):
        out += ["The profile or table above already has the corrected values; the edition of the book used here prints them." if len(out) == 0 else "Other corrected values are already in the printed tables above.", ""]
    return out


def strip(text):
    text = re.sub(rf"\n\n\*\*[^\n]*{MARK}", "", text)
    text = re.sub(rf"(?m)^\|[^\n]*{MARK}[^\n]*\n", "", text)
    text = re.sub(rf"\n*{START}.*?{END}\n*", "\n\n", text, flags=re.S)
    return text.replace(NOTE + "\n\n", "")


def block(es, level, first=()):
    out = list(first)
    for n, e in enumerate(es):
        doc = re.match(r"_Source: \S+ (.*?), p\.", e["cite"])[1]                    # each document under a heading that names the line
        if not n or (e["line"], doc) != before:
            head = f"{LINES[e['line']]} – {doc}"
            out += [f"{'#' * (level + 1)} {head}" if level < 6 else f"**{head}**", ""]
        before = e["line"], doc
        out += [e["text"], ""]
        if n + 1 == len(es) or es[n + 1]["cite"] != e["cite"]:
            out += [e["cite"], ""]
    return "\n".join([START, "", f"{'#' * level} Errata and FAQ", "", *out, END])


def add(text, path):
    page = f"{path.parent.name}/{path.stem}"
    es = data().get(page)
    if not es:
        return text
    text = strip(text).rstrip() + "\n"
    have, all_, done = plain(text), es, {}
    es = [e for e in es if plain(e["key"]) not in have]
    for c in changes(page):
        e = next((e for e in all_ if e["item"] == c["item"] and e["line"] == c["line"] and not e["text"].startswith(("**Optional", "**Question"))), None)
        if not e:
            raise SystemExit(f"errata: {page}: no {c['line']} entry for the change {c['find']}")
        text, diff = correct(text, c, e["cite"])
        done.setdefault(c["item"], []).append((c, diff))
        if e not in es:                                      # the page quotes the entry in its own text
            es.append(e)
    if not es:
        return text
    for item in dict.fromkeys(e["item"] for e in es if e["item"]):
        m = re.search(rf"(?ms)^## {re.escape(item)}\s*$.*?(?=^## |\Z)", text)
        rule = None if m else re.search(rf"(?ms)^(###+) {re.escape(item)}\s*$.*?(?=^#+ |^_Source: |\Z)", text)      # a rule on a page of general rules
        m = m or rule
        if not m:
            raise SystemExit(f"errata: no heading {item!r} on {path}")
        text = text[:m.end()].rstrip() + "\n\n" + block([e for e in es if e["item"] == item], len(rule[1]) + 1 if rule else 3, summary(done.get(item, []))) + "\n\n" + text[m.end():]
    whole = [e for e in es if not e["item"]]
    if whole:
        text = text.rstrip() + "\n\n" + block(whole, 2, summary(done.get("", []))) + "\n"
        text = re.sub(r"(?m)^(# .+)\n\n?", lambda m: f"{m[1]}\n\n{NOTE}\n\n", text, count=1)
    new = [s for s in dict.fromkeys(e["source"] for e in es) if f'"{s}"' not in text]
    if new:
        text = re.sub(r'(?m)^(sources:\n(?:  - .*\n)+)', lambda m: m[1] + "".join(f'  - "{s}"\n' for s in new), text, count=1)
    return text.rstrip() + "\n"
