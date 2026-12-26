"""draft_creatures.py -- draft entries for data/creature_entries.json from the profiles of one book; to be reviewed by hand.

draft(book, measured) -> [entry]: title, page, start (heading of the section), profile (its own heading), tier, chars, bonus, infamy.
An entry that needs a decision carries "check": [reasons]. Group and kind (creature or npc) are always decided by hand.
"""
import re

STAT = re.compile(r"(?i)^#* ?\W*WS\W+BS\W+S\W+T\W+Ag\W+Int\W+Per\W+WP\W+Fel")
CHARS = "WS BS S T Ag Int Per WP Fel".split()


def norm(x):
    x = x.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬃ", "ffi").replace("ﬀ", "ff")
    return re.sub(r"[^a-z0-9]", "", re.sub(r"(?i)\bprofile\b|\([^)]*\)", "", x).lower())


def draft(book, rows, measured):
    out, mine = [], [r for r in measured if r["book"] == book]
    stats = [n for n, (_, x) in enumerate(rows) if STAT.match(x)]
    for k, n in enumerate(stats):
        page, name = rows[n][0], rows[n - 1][1].lstrip("# ").strip()
        check, floor = [], stats[k - 1] if k else -1
        if not rows[n - 1][1].startswith("#"):
            check.append("name is no heading")
        heads = [(p, x.lstrip("# ")) for p, x in rows[floor + 1:n - 1] if x.startswith("#")]
        stem = lambda x: {re.sub(r"(men|man|s)$", "", w) for w in re.findall(r"[a-z’']{4,}", x.lower())}           # noqa: E731
        same = [h for h in heads if norm(h[1]) and (norm(h[1]) in norm(name) or norm(name) in norm(h[1]))]
        same = same or [h for h in heads[-1:] if stem(re.sub(r"\(.*", "", name)) & stem(h[1])]
        start = same[0] if same else (page, name)
        if not same and not heads and k:
            pass                                             # follows directly on another profile: starts at its own heading
        elif not same:
            check.append(f"no section heading; headings before it: {[h[1][:40] for h in heads[-3:]]}")
        hit = [r for r in mine if r["page"] == page and norm(name) and norm(name) in norm(r["title"])]
        text_row = re.sub(r"\D", "", rows[n + 1][1]) if n + 1 < len(rows) else ""
        # Deathwatch prints the Wounds in a box beside the table: a "bonus" above Fel that the row in the text does not have
        lead = re.findall(r"\d+", rows[n + 1][1])[:-9] if n + 1 < len(rows) and len(re.findall(r"\d+|[–—-]+", rows[n + 1][1])) > 9 else []
        hit = [{**r, "bon": [*r["bon"][:8], ""]} if re.sub(r"\D", "", r["bon"][8]) and re.sub(r"\D", "", r["bon"][8]) not in lead else r for r in hit]
        digits_of = lambda r: "".join(re.sub(r"\D", "", v) for v in [*r["bon"], *r["val"]])                       # noqa: E731
        if len(hit) > 1:                                     # two profiles side by side share a title: the row in the text decides
            hit = [r for r in hit if text_row.startswith(digits_of(r))] or hit
        if len(hit) != 1:
            check.append(f"{len(hit)} measured rows")
        e = {"title": re.sub(r"(?i)\s*(\([^)]*\)|profile)", "", name).strip(), "book": book, "page": start[0], "start": start[1], "profile": re.sub(r"(?i)\s*(\([^)]*\)|profile)", "", name).strip()}
        if t := re.search(r"\((Troops?|Elite|Master|Minion|Handler)\)", name):
            e["tier"] = t[1]
        if hit:
            e["chars"] = ["–" if re.fullmatch(r"[–—\- ]+", v) else v for v in hit[0]["val"]]
            e["bonus"] = {h: int(re.sub(r"\D", "", v)) for h, v in zip(CHARS, hit[0]["bon"]) if re.sub(r"\D", "", v)}
            row = re.sub(r"\D", "", rows[n + 1][1]) if n + 1 < len(rows) else ""
            digits = "".join(str(v) for v in e["bonus"].values()) + "".join(re.sub(r"\D", "", v) for v in e["chars"])
            if row.startswith(digits) and row != digits:
                e["infamy"] = row[len(digits):]
            elif row != digits:
                check.append(f"row in the text differs: {rows[n + 1][1][:50]!r}")
        if check:
            e["check"] = check
        out.append(e)
    return out
