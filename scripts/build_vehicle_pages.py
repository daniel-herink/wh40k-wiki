"""build_vehicle_pages.py -- entities/vehicles/: one page per vehicle, a section per game line, an index and a page per hull with variants.

Sources: the text of the books (fields by vehicle_profile.py), data/dh2_vehicles.json (DH2, read by position) and
data/vehicle_entries.json: per profile the book, page and number on that page; title, group, hull; "creature" = belongs on a creature page.
Layout approved by the user 2026-12-26, see docs/PLAN.md. --list-problems tries every entry and writes nothing.
"""
import argparse
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import slugify  # noqa: E402
from build_item_pages import source_label as book_label  # noqa: E402
from page_io import heading_anchor, page_title, snapshot, write_page  # noqa: E402
import vehicle_rules  # noqa: E402
from vehicle_profile import missing, parse, weapons  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
META = {}                                                    # the manifest by book, filled by main()


def source_label(ref):
    return book_label(ref, META)


LINES = {"dh1": "Dark Heresy (1st ed.)", "rt": "Rogue Trader", "dw": "Deathwatch", "bc": "Black Crusade", "ow": "Only War", "dh2": "Dark Heresy (2nd ed.)"}
SHORT = {k: k.upper() for k in LINES}
SPEED = re.compile(r"(?i)tactical speed:? ?(?:\d|[–—-]|special|n/?a|see)")
SUB = re.compile(r"(?i)^#+ (weapons(?: none\.?)?|options|special rules|dreadnought special rules|.*\bprofile|ws bs s t ag int per wp fel.*)$")
RULE = re.compile(r"(?:^|(?<=[.!?)*]) )†*(?=[A-Z][\w’'!,/() –—-]{2,48}: ?[A-Z(\d+])")
BARE = ["Super-heavy Walker", "Enhanced Auspex Arrays", "Reinforced Hull", "Fear", "Strikedown", "Invincible Behemoth", "Ion Shield", "Walker", "Skimmer", "Open-Topped", "Harlequin Holo-Fields", "Mirage Launchers", "Galvanic Traction Drive",
        "Flare Shield", "Blessed Autosimulacra", "Environmentally Sealed", "Searchlight", "Smoke Launchers", "Ground Vehicle", "Reliable", "Quantum Shielding", "Living Metal", "Ionic Flare Shield", "Overtaxed Reactor"]
BARE_RX = re.compile(r"(" + "|".join(sorted(map(re.escape, BARE), key=len, reverse=True)) + r")(?: |$)(?!:)")
AVAILABILITY = "Extremely Rare|Very Rare|Near Unique|Ubiquitous|Abundant|Plentiful|Common|Average|Scarce|Rare|Unique"
CHARACTERISTICS = re.compile(r"(?i)^#* ?ws bs s t ag int per wp fel$")
COLUMNS = ["Weapon", "Mounting", "Facing", "Class", "Range", "RoF", "Damage", "Pen", "Clip", "Reload", "Special"]


def split_rules(text):
    """"Walker: Walkers are ... Fear: The Knight ..." -> [(name, text)]; names printed without a text come first as one entry."""
    text, bare = re.sub(r"\b(bonus|Unwieldy) (?=Reinforced Hull:)", r"\1. ", text).strip(), []
    while m := BARE_RX.match(text):
        bare.append(m[1])
        text = text[m.end():].strip()
    out = [("Named without text", ", ".join(bare))] if bare else []
    at = [m.start() for m in RULE.finditer(text)]
    at = ([] if at and at[0] == 0 else [0]) + at
    for a, z in zip(at, at[1:] + [len(text)]):
        y = text[a:z].strip()
        m = re.match(r"†*([A-Z][^:.]{2,48}): ?(.*)$", y, re.S)
        if y:
            out.append((m[1], m[2]) if m else ("", y))
    return [x for x in out if x[1]]


def whole(xs):
    """Paragraphs the page layout cut in two are joined again."""
    out = []
    for x in (y for y in xs if y):
        if out and (not re.search(r"[.!?:…)”’]$", out[-1]) or re.match(r"[a-z]", x)):
            out[-1] += " " + x
        else:
            out.append(x)
    return out


def segments(rows):
    """Every profile of a book with the text in front of it and the sections behind it."""
    at, out, seen = [n for n, (_, x) in enumerate(rows) if SPEED.search(x)], [], {}
    for i, n in enumerate(at):
        page = rows[n][0]
        seen[page] = seen.get(page, 0) + 1
        h = next((m for m in range(n, max(-1, n - 16), -1) if rows[m][1].startswith("#") and not SUB.match(rows[m][1])), n)
        z = min([m for m in range(n + 1, len(rows)) if rows[m][1].startswith("#") and not SUB.match(rows[m][1])][:1] + at[i + 1:i + 2] + [len(rows)])
        body, now = {"": []}, ""
        for _, x in rows[n + 1:z]:
            if x.startswith("#"):
                now = re.sub(r"(?i)^.*(weapons|options|special rules).*$", lambda m: m[1].title(), x.lstrip("# "))
                body.setdefault(now, [])
            else:
                body[now].append(x)
        out.append({"page": page, "nth": seen[page], "head": rows[h][1].lstrip("# "), "first": rows[h][0], "last": rows[z - 1][0], "text": [x for _, x in rows[h:n] if not x.startswith("#")], "profile": rows[n][1], "body": body})
    return out


def read(seg):
    """-> (description, fields, weapons text, options text, rules)"""
    text = " ".join([seg["profile"], *seg["body"][""]])
    text = re.sub(r"\bWeapons? (?=(?:Pintle|Turret|Hull|Fixed|One|Two|Selected)[^:]*\()", "Weapons: ", text)
    text = re.sub(r"\bWeapon: ", "Weapons: ", re.sub(r"\bSpecial Rules (?=[A-Z])", "Special Rules: ", text))
    before, f = parse(text)
    before = re.sub(r"^(?:Movement:|Wounds:|[–—-]|\s)+$", "", before)
    w = " ".join([f.pop("Weapons", ""), *seg["body"].get("Weapons", [])]).strip()
    o = " ".join([f.pop("Options", ""), *seg["body"].get("Options", [])]).strip()
    r = " ".join([f.pop("Special Rules", ""), *seg["body"].get("Special Rules", [])]).strip()
    if m := re.search(r" ?\bSpecial Rules:? (.*)$", w):
        w, r = w[:m.start()], f"{m[1]} {r}".strip()
    if m := re.search(r" ?\bCarry(?:ing)? Capacity: (.*)$", w):
        f.setdefault("Carrying Capacity", m[1])
        w = w[:m.start()]
    for k in ("Availability", "Renown"):
        if m := re.search(rf" ?\b{k}: ({AVAILABILITY if k == 'Availability' else '[A-Z][a-z]+'})\b\.?", r):
            f.setdefault(k, m[1])
            r = (r[:m.start()] + r[m.end():]).strip()
    rules = []
    for k in ("Vehicle Traits", "Availability", "Crew", "Carrying Capacity"):      # a named rule printed right behind the field
        cut = [m for m in RULE.finditer(f.get(k, "")) if m.start()]
        if cut:
            rules.append(f[k][cut[0].start():].strip())
            f[k] = f[k][:cut[0].start()]
    cut = [m for m in RULE.finditer(w) if "(" not in w[m.start():m.start() + 60].split(":")[0] and not re.match(r"[^:]*(?:chosen|choose|weapon)", w[m.start():])]
    cut = [m for m in cut if m.start() > w.rfind("(") or not re.search(r"\d+ ?m\b", w[m.start():])]
    if cut:
        rules.append(w[cut[0].start():].strip())
        w = w[:cut[0].start()]
    rules.append(r)
    done = [y for x in rules if x for y in split_rules(x)]
    return whole(seg["text"] + ([before] if before else [])), {k: v.strip(" .") for k, v in f.items()}, w.strip(), o.strip(), done


def weapon_table(text, link):
    rows, rest = weapons(text)
    if not rows:
        return [], rest
    leads = list(dict.fromkeys(r["choice"] for r in rows if r["choice"]))
    used = [c for c in COLUMNS if c == "Weapon" or any(r.get(c) for r in rows)]
    out = ["| " + " | ".join(used) + " |", "|" + "---|" * len(used)]
    for r in rows:
        mark = (" " + "†" * (leads.index(r["choice"]) + 1)) if r["choice"] else ""
        out.append("| " + " | ".join((link(r["Weapon"]) + mark) if c == "Weapon" else (r.get(c) or "—").replace("–", "—") if c in ("Clip", "Reload") and r.get(c) in ("–", "-") else r.get(c) or "—" for c in used) + " |")
    out.append("")
    for n, x in enumerate(leads):
        out += ["†" * (n + 1) + " " + ("One of the weapons joined by “or”." if x == "or" else x[0].upper() + x[1:].rstrip(":") + "."), ""]
    return out, rest


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--list-problems", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    META.update(meta)
    data = json.loads((ROOT / "data/vehicle_entries.json").read_text())
    today, problems, done = datetime.date.today().isoformat(), [], []
    sq = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())                                                          # noqa: E731
    names = {}
    for p in (args.out / "weapons").glob("*.md"):
        names[sq(page_title(p.read_text()))] = f"../weapons/{p.name}"

    def link(name):
        k = sq(re.sub(r" \(.*", "", name))
        to = next((names[x] for x in (k, k.removesuffix("s"), k.replace("twinlinked", ""), k.replace("twinlinked", "").removesuffix("s")) if x in names), None)
        return f"[{name}]({to})" if to else name

    want = {(e["book"], e["page"], e["nth"]): e for e in data["entries"]}
    for b in dict.fromkeys(e["book"] for e in data["entries"]):
        rows = paragraphs(args.raw_dir, meta[b])
        for fix in (x for x in data["repairs"] if x["book"] == b):
            hit = [n for n, (p, x) in enumerate(rows) if p == fix["page"] and fix["old"] in x]
            if len(hit) != 1:
                problems.append(f"{b} p. {fix['page']}: repair found {len(hit)} times: {fix['old'][:60]!r}")
                continue
            rows[hit[0]:hit[0] + 1] = [(fix["page"], y) for y in rows[hit[0]][1].replace(fix["old"], fix["new"]).split("\n") if y]
        for seg in segments(rows):
            e = want.pop((b, seg["page"], seg["nth"]), None)
            where = f"{e['title'] if e else seg['head']} ({b} p. {seg['page']})"
            if not e:
                problems.append(f"{where}: no entry, number {seg['nth']} on the page")
                continue
            if e.get("creature") is True:      # nothing to add: the creature page has the whole profile
                continue
            if e.get("stop"):                                # text of another entry behind the profile
                for k, xs in seg["body"].items():
                    seg["body"][k] = xs[:next((n for n, x in enumerate(xs) if x.startswith(e["stop"])), len(xs))]
            for p, start in e.get("also_text", []):
                seg["text"] = [x for q, x in rows if q == p and x.startswith(start)] + seg["text"]
                seg["first"] = min(seg["first"], p)
            for p, start in e.get("also_rules", []):
                seg["body"].setdefault("Special Rules", []).extend(x for q, x in rows if q == p and x.startswith(start))
                seg["last"] = max(seg["last"], p)
            chars = None
            for parts in [seg["text"], *seg["body"].values()]:
                parts[:] = [x for x in parts if not CHARACTERISTICS.match(x)]
                for x in list(parts):
                    if re.fullmatch(r"(?:\(?\d+\)? )?(?:(?:\d\d|[–—*-]{1,2}) ?){9}", x):
                        chars = x
                        parts.remove(x)
            for k in [k for k in seg["body"] if CHARACTERISTICS.match(k) or k.lower().endswith(" profile")]:
                for x in seg["body"].pop(k):
                    if re.fullmatch(r"(?:\(?\d+\)? )?(?:(?:\d\d|[–—*-]{1,2}) ?){9}", x):
                        chars = x
                    else:
                        seg["body"][""].append(x)
            text, f, w, o, rules = read(seg)
            if meta[b]["line"] != "bc" and missing(f):
                problems.append(f"{where}: fields missing: {missing(f)}")
            for k, v in f.items():
                if len(v) > (330 if k in ("Crew", "Vehicle Traits", "Carrying Capacity", "Mounts", "Standard Armament") else 60):
                    problems.append(f"{where}: long {k}: {v[:90]!r}")
            table, rest = weapon_table(w, link)
            more, rest2 = weapon_table(o, link)
            notes = []
            for x in rest + rest2:                           # sentences stay as notes under the table; numbers of a weapon must not
                if re.search(r"\d+ ?m\b.*Pen|Pen \d|\b(?:Skills|Talents|Traits|Wounds):", x) or not re.search(r"[A-Za-z]{3}", x):
                    problems.append(f"{where}: weapon text left over: {x[:110]!r}")
                elif x != "None":
                    notes.append(x)
            for r in table[2:] + more[2:]:
                if r.startswith("|") and len(re.sub(r"\]\([^)]*\)", "]", r).split(" | ")[0]) > 52:
                    problems.append(f"{where}: weapon name: {r[:90]!r}")
            done.append({**e, "line": meta[b]["line"], "text": text, "f": f, "table": table, "options": more, "notes": notes, "chars": chars, "no_weapons": w.strip(" .") == "None", "rules": rules, "first": seg["first"], "last": seg["last"]})
    problems += [f"no profile for {k}" for k in want]
    if args.list_problems:
        print("\n".join(problems) or "no problems")
        print(len(done), "profiles read")
        return 0
    if problems:
        print("\n".join(problems))
    done += dh2(meta, data, link)
    done += variants(args, meta, data, link)
    engines = [e for e in done if e.get("creature")]         # also a creature page: the two link to each other
    for c in dict.fromkeys(e["creature"] for e in engines):
        es = [e for e in engines if e["creature"] == c]
        page = c if any(e["title"] == c for e in es) else es[0]["title"]
        for e in es:
            e["variant"], e["title"] = e["title"] if e["title"] != page else "", page
    pages = trait_page(args, meta, today)
    body, src = vehicle_rules.rules_page(lambda b: paragraphs(args.raw_dir, meta[b]), LINES, SHORT, lambda b, line, p: f"_Source: {source_label({'slug': b, 'line': line})}, p. {p}_")
    pages[args.out / RULES / "driving-and-vehicle-combat.md"] = front("Driving and vehicle combat", "driving-and-vehicle-combat", "vehicle-rules", ["vehicle-rules"], ["rt", "dw", "ow", "dh2"], src, today) + ["# Driving and vehicle combat", ""] + body
    body, src = vehicle_rules.rules_page(lambda b: paragraphs(args.raw_dir, meta[b]), LINES, SHORT, lambda b, line, p: f"_Source: {source_label({'slug': b, 'line': line})}, p. {p}_", mounts=True)
    pages[args.out / RULES / "mounts-and-mounted-combat.md"] = front("Mounts and mounted combat", "mounts-and-mounted-combat", "vehicle-rules", ["vehicle-rules"], ["bc"], src, today) + ["# Mounts and mounted combat", ""] + body
    traits = {re.sub(r"[^a-z0-9]", "", h.lower()): f"../vehicle-rules/vehicle-traits.md#{anchor(h)}" for h in re.findall(r"(?m)^### (.+)$", "\n".join(pages[args.out / RULES / "vehicle-traits.md"]))}
    by = {}
    for e in done:
        by.setdefault(e["title"], []).append(e)
    taken = {p.stem for p in args.out.rglob("*.md") if p.parent.name not in (FOLDER, RULES)}
    slug = {n: slugify(n) + ("-vehicle" if slugify(n) in taken else "") for n in by}
    hulls = {}
    for n, es in by.items():
        if h := next((e["hull"] for e in es if e.get("hull")), None):
            hulls.setdefault(h, []).append(n)
    hulls = {h: ns for h, ns in hulls.items() if len(ns) > 1}
    hull_slug = {h: slugify(h) + "-patterns" for h in hulls}
    order = list(LINES)
    fan = lambda b: meta[b]["authority"] not in ("official", "errata")                                         # noqa: E731
    general = {h: general_rules(args, meta, x) for h, x in data["hull_text"].items()}
    upgrades = upgrade_links(args.out / "gear/vehicle-upgrades.md")
    shared = shared_rules(done, general)
    named = {}                                               # rules a profile names without their text, as links where the text is known
    for e in done:
        for k, (a, x) in enumerate(e["rules"]):
            if a == "Named without text":
                known = {r: f"{hull_slug[e['hull']]}.md#{anchor(r)}" for r, _ in general[e["hull"]][0] if r} if e.get("hull") in general else {}
                known |= {u: to for (line, u), to in upgrades.items() if line == SHORT[e["line"]]}
                named[e["title"]] = ", ".join(f"[{r}]({known[r]})" if r in known else r for r in x.split(", "))
                e["rules"][k] = ("General rules" if e.get("hull") in general and not e.get("base") else "Named without text", named[e["title"]])
    for e in done:
        if e.get("hull") in general:
            if e.get("shares"):
                e["rules"].insert(0, ("Shared rules", ", ".join(f"[{r}]({hull_slug[e['hull']]}.md#{anchor(r)})" for r in e["shares"])))
            if e.get("base"):
                own = [a for b in done if b["title"] == e["base"] for a, _ in b["rules"] if a and a != "General rules"]
                items = named[e["base"]].split(", ") + [f"[{a}]({slug[e['base']]}.md#special-rules)" for a in own]
                lacks = re.findall(r"does NOT possess the ([\w ]+?) Special Rule", " ".join(e["notes"]))
                e["rules"].insert(0, (f"Rules of the {e['base']}", ", ".join(x for x in items if not any(x.startswith(f"[{y}]") for y in lacks))))
            e["rules"].insert(0, ("", f"The rules of every {e['hull'].removesuffix(' Frame')} stand under [General rules]({hull_slug[e['hull']]}.md#general-rules)."))
    for e in done:                                           # a rule that mentions a shared rule links to it
        for r in shared.get(e.get("hull"), {}):
            e["rules"] = [(k, x if f"[{r}]" in x else x.replace(r, f"[{r}]({hull_slug[e['hull']]}.md#{anchor(r)})", 1)) for k, x in e["rules"]]
    for n, es in by.items():
        es.sort(key=lambda e: (order.index(e["line"]), "core" not in e["book"], bool(e.get("variant"))))
        ls = [e["line"] for e in es]
        many = len(es) > 1
        name = lambda e: (SHORT[e["line"]] if ls.count(e["line"]) == 1 else source_label({"slug": e["book"], "line": e["line"]})) + (f", {e['variant']}" if e.get("variant") else "")  # noqa: E731
        src = [f"{e['line']}/{e['book']} p{p}" for e in es for p in range(e["first"], e["last"] + 1)]
        tags = ["vehicle", slugify(es[0]["group"])] + (["fan-made"] if any(fan(e["book"]) for e in es) else [])
        out = front(n, slug[n], "vehicle", tags, sorted(set(ls), key=order.index), src, today) + [f"# {n}", "", f"**Group:** {es[0]['group']}", ""]
        hull = next((h for h, ns in hulls.items() if n in ns), None)
        if hull:
            out += [f"**Patterns and variants:** [{hull}]({hull_slug[hull]}.md)", ""]
        if es[0].get("creature"):
            c = es[0]["creature"]
            out += [f"**See also:** [{c}](../creatures/{slugify(c)}.md), its profile as a creature", ""]
        full = [e for e in es if e["f"].get("Tactical Speed")]
        if len(full) > 1:
            out += ["## At a glance", "", "| Game line | Type | " + " | ".join(SPEEDS) + " | Armour (front / side / rear) |", "|" + "---|" * 8]
            out += ["| " + " | ".join([name(e), e["f"].get("Type") or "—"] + [e["f"].get(k) or "—" for k in SPEEDS] + [" / ".join(facings(e["f"]).values()) or e["f"].get("Armour", "—")]) + " |" for e in full] + [""]
        for e in es:
            out += section(e, "#" if many else "", LINES[e["line"]] + (f" – {e['variant']}" if e.get("variant") and ls.count(e["line"]) == 1 else "" if ls.count(e["line"]) == 1 else f" – {name(e).split(' ', 1)[1]}"), many, traits, by, slug, fan(e["book"]))
        pages[args.out / FOLDER / f"{slug[n]}.md"] = out
    for h, ns in hulls.items():
        es = [e for n in ns for e in by[n]]
        out = front(f"{h} patterns", hull_slug[h], "vehicle-hull", ["vehicle", "vehicle-hull"], sorted({e["line"] for e in es}, key=order.index), sorted({f"{e['line']}/{e['book']}" for e in es}), today)
        out += [f"# {h} patterns", "", f"Every pattern and variant of the {h} in the books. Each has a page of its own.", "", "| Vehicle | Game lines | Main weapons | Armour (front / side / rear) | Structural integrity |", "|---|---|---|---|---|"]
        for n in ns:
            e = next((x for x in by[n] if x["f"].get("Tactical Speed")), by[n][0])
            w = list(dict.fromkeys(re.sub(r" †+$", "", r.split(" | ")[0].strip("| ")) for r in e["table"][2:] if r.startswith("|")) or (re.sub(r"^- (?:\d )?(?:Arm-Mounted )?", "", r) for r in e["table"] if r.startswith("- ") and " from the following" not in r))[:3]
            f = e["f"] if e["f"].get("Tactical Speed") else {}
            out.append(f"| [{n}]({slug[n]}.md) | {', '.join(dict.fromkeys(SHORT[x['line']] for x in by[n]))} | {', '.join(w) or '—'} | {' / '.join(facings(f).values()) or (f'as {e['base']}' if e.get('base') else '—')} | {f.get('Structural Integrity', '—')} |")
        if h in general:
            rules, cite, b = general[h]
            out += ["", "## General rules", ""] + (["_Fan-made material._", ""] if fan(b) else [])
            out += [y for k, v in rules for y in ([f"### {k}", ""] if k else []) + [v, ""]] + [cite]
            if shared.get(h):
                out += ["", "## Shared rules", "", "Printed with one pattern and named by others.", ""]
            for r, (text, owner) in shared.get(h, {}).items():
                users = ", ".join(f"[{e['title']}]({slug[e['title']]}.md)" for e in done if e.get("hull") == h and r in e.get("shares", []))
                out += [f"### {r}", "", text, "", f"**Used by:** {users}", "", f"_Source: {source_label({'slug': owner['book'], 'line': owner['line']})}, p. {owner['page']}, under {owner['title']}_", ""]
        pages[args.out / FOLDER / f"{hull_slug[h]}.md"] = out + [""]
    out = front("Vehicles", FOLDER, "index", ["vehicle", "index"], [x for x in order if any(e["line"] == x for e in done)], sorted({f"{e['line']}/{e['book']}" for e in done}), today)
    out += ["# Vehicles", "", "Vehicles by group. Rules: [Vehicle traits](../vehicle-rules/vehicle-traits.md), [Driving and vehicle combat](../vehicle-rules/driving-and-vehicle-combat.md).", "", "**Hulls with several patterns:** " + ", ".join(f"[{h}]({hull_slug[h]}.md)" for h in sorted(hulls)), ""]
    for g in sorted({es[0]["group"] for es in by.values()}):
        out += [f"## {g}", "", "| Vehicle | Game line | Type | Structural integrity | Source |", "|---|---|---|---|---|"]
        out += [f"| [{n}]({slug[n]}.md){', ' + e['variant'] if e.get('variant') else ''} | {SHORT[e['line']]} | {e['f'].get('Type') or (f'variant of {e['base']}' if e.get('base') else '—')} | {e['f'].get('Structural Integrity') or '—'} | {source_label({'slug': e['book'], 'line': e['line']})}, p. {e['page']} |" for n, es in sorted(by.items()) if es[0]["group"] == g for e in es] + [""]
    pages[args.out / FOLDER / f"{FOLDER}.md"] = out
    old = snapshot([args.out / FOLDER, args.out / RULES])
    shutil.rmtree(args.out / FOLDER, ignore_errors=True)
    for p, x in pages.items():
        write_page(p, re.sub(r"\n{3,}", "\n\n", "\n".join(x)).rstrip() + "\n", old.get(p))
    for n in sorted({e["creature"] for e in engines}):
        to = next(e["title"] for e in engines if e["creature"] == n)
        on_creature_page(args.out / f"creatures/{slugify(n)}.md", f"[{to}](../{FOLDER}/{slug[to]}.md), its {"profile" if sum(e["creature"] == n for e in engines) == 1 else "profiles"} as a vehicle")
    print(f"{len({e['creature'] for e in engines})} vehicles linked with their creature pages")
    print(f"{len(by)} vehicles from {len(done)} profiles, {len(hulls)} hull pages: {', '.join(f'{h} {len(ns)}' for h, ns in hulls.items())}")
    print("renamed files:", [s for n, s in slug.items() if s != slugify(n)])
    return 0


FOLDER, RULES = "vehicles", "vehicle-rules"
TRAITS = ROOT / "entities/traits"
SPEEDS = ["Tactical Speed", "Cruising Speed", "Manoeuvrability", "Structural Integrity", "Size"]


def anchor(h):
    return re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-")


def front(title, slug, kind, tags, lines, sources, today):
    return ["---", f"title: {json.dumps(title, ensure_ascii=False)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]",
            "tags: [" + ", ".join(tags + [f"line-{x}" for x in lines]) + "]", "sources:"] + [f'  - "{s}"' for s in dict.fromkeys(sources)] + ["---", ""]


def facings(f):
    a = f.get("Armour", "")
    if m := re.fullmatch(r"(?i)all (\d+)", a.strip(". ")):
        return dict.fromkeys(("Front", "Side", "Rear"), m[1])
    got = {k: m[1] for k in ("Front", "Side", "Rear") if (m := re.search(rf"(?i)\b{k}s?:? (\d+)", a))}
    return got if len(got) == 3 and len(re.findall(r"\d+", a)) == 3 else {}


def section(e, deep, line, many, traits, by, slug, fan):
    f, out = e["f"], []
    if many:
        out += [f"## {line}", ""]
    if fan:
        out += ["_Fan-made material._", ""]
    if e.get("base"):
        b = e["base"]
        out += [f"**Base vehicle:** [{b}]({slug[b]}.md) – everything not given here is as on that page.", ""]
    out += [f"{deep}## Profile", ""]
    if f.get("Type"):
        out += [f"**Type:** {f['Type']}", ""]
    if any(f.get(k) for k in SPEEDS):
        out += ["| " + " | ".join(SPEEDS) + " |", "|" + "---|" * 5, "| " + " | ".join(f.get(k) or "—" for k in SPEEDS) + " |", ""]
    if a := facings(f):
        out += ["| Facing | Front | Side | Rear |", "|---|---|---|---|", f"| Armour | {a['Front']} | {a['Side']} | {a['Rear']} |", ""]
    elif f.get("Armour"):
        out += [f"**Armour:** {f['Armour']}", ""]
    if e.get("chars"):
        v = e["chars"].split()[-9:]
        v = ["—" if re.fullmatch("[–—-]+", x) else x for x in v]
        b = [x.strip("()") for x in e["chars"].split()[:-9]]
        if len(b) == 1:                                      # the one raised number stands over the Strength
            v[2] += f" ({b[0]})"
        out += ["| WS | BS | S | T | Ag | Int | Per | WP | Fel |", "|" + "---|" * 9, "| " + " | ".join(x.replace("*", "\\*") for x in v) + " |", ""]
    if f.get("Vehicle Traits"):
        ts = []
        for x in re.split(r", ?(?![^(\[]*[)\]])", f["Vehicle Traits"]):
            k = re.sub(r"[^a-z]", "", re.sub(r"[(\[].*", "", x).lower())
            k += "".join(re.findall(r"rudimentary|advanced", x.lower())) if k == "antiair" else ""
            k = {"reinforcedarmor": "reinforcedarmour", "tracked": "trackedvehicle", "wheeled": "wheeledvehicle", "enhancedmotivesystem": "enhancedmotivesystems"}.get(k, k)
            to = next((traits[c] for c in (k + e["line"], k + "x" + e["line"]) if c in traits), None)
            plain = slugify(re.sub(r"[(\[].*", "", x).strip())
            if not to and e["line"] == "bc" and plain and (TRAITS / f"{plain}.md").exists():
                to = f"../traits/{plain}.md"
            ts.append(f"[{x}]({to})" if to else x)
        out += [f"**Vehicle traits:** {', '.join(ts)}", ""]
    out += [y for k in ("Crew", "Carrying Capacity", "Payload Weight", "Mounts", "Standard Armament", "Renown", "Requisition", "Availability", "Threat") if f.get(k) for y in (f"**{k}:** {f[k]}", "")]
    if e["table"] or e.get("no_weapons") or e["notes"]:
        out += [f"{deep}### Weapons", ""] + (["None", ""] if e.get("no_weapons") and not e["table"] else []) + e["table"] + [y for x in e["notes"] for y in (x[0].upper() + x[1:] + ("" if x[-1] in ".:)" else "."), "")]
    if e["options"]:
        out += [f"{deep}### Options", ""] + e["options"]
    if e["rules"]:
        out += [f"{deep}### Special rules", ""] + [y for a, x in e["rules"] for y in (f"**{a}:** {x}" if a else x, "")]
    if e["text"]:
        out += [f"{deep}## Description", ""] + [y for x in e["text"] for y in (x, "")]
    pages = f"p. {e['first']}" + (f"–{e['last']}" if e["last"] > e["first"] else "")
    return out + [f"_Source: {source_label({'slug': e['book'], 'line': e['line']})}, {pages}_", ""]


def general_rules(args, meta, spec):
    """The rules every pattern of a hull has -> ([(name, text)], source line, book)"""
    b = spec["book"]
    rows = paragraphs(args.raw_dir, meta[b])
    a = next(i for i, (p, x) in enumerate(rows) if x.lstrip("# ") == spec["from"])
    z = next(i for i, (p, x) in enumerate(rows) if i > a and x.lstrip("# ") == spec["to"])
    xs = whole([x for _, x in rows[a + 1:z] if not x.startswith(("#", "“", "-", "–"))])
    return [y for x in xs for y in (split_rules(x) if RULE.match(x) else [("", x)])], f"_Source: {source_label({'slug': b, 'line': meta[b]['line']})}, p. {rows[a][0]}–{rows[z][0]}_", b


def shared_rules(done, general):
    """Rules one pattern prints in full and others only name -> {hull: {name: (text, entry that prints it)}}.
    They are taken out of the entries; "shares" of an entry lists those it has."""
    out = {}
    for h in general:
        mine = [e for e in done if e.get("hull") == h]
        texts = {a: (x, e) for e in reversed(mine) for a, x in e["rules"] if a and a != "Named without text"}
        bare = lambda e: [r for a, x in e["rules"] if a == "Named without text" for r in x.split(", ")]           # noqa: E731
        known = {r for r, _ in general[h][0]}
        out[h] = {r: texts[r] for r in dict.fromkeys(r for e in mine for r in bare(e)) if r in texts and r not in known}
        for e in mine:
            e["shares"] = [r for r in out[h] if r in bare(e) or any(a == r for a, _ in e["rules"])]
            left = ", ".join(r for r in bare(e) if r not in out[h])
            e["rules"] = [(a, left if a == "Named without text" else x) for a, x in e["rules"] if a not in out[h] and (a != "Named without text" or left)]
    return out


def upgrade_links(path):
    """{(game line, name): link} from the page of vehicle upgrades (build_item_pages.py)."""
    return {(m[2], m[1].removesuffix(" (Vehicle)")): f"../gear/{path.name}#{heading_anchor(m[1])}" for x in re.split(r"(?m)^(?=## )", path.read_text())[1:] if (m := re.match(r"## (.+)\n[\s\S]*?\n\|---.*\n\| (\w+) ", x))}


SEE = "**See also:** "


def on_creature_page(path, link):
    """Puts a link to the vehicle page under the group of the creature. Can be repeated."""
    if not path.exists():
        raise SystemExit(f"{path}: no such creature page")
    old = path.read_text()
    text = re.sub(rf"(?m)^{re.escape(SEE)}\[[^\]]*\]\(\.\./{FOLDER}/.*\n\n", "", old)
    new, n = re.subn(r"(?m)^(\*\*Group:\*\* .*\n\n)", lambda m: f"{m[1]}{SEE}{link}\n\n", text, count=1)
    if n != 1:
        raise SystemExit(f"{path}: no group line")
    write_page(path, new, old)


ABBR = {"UB": "Ubiquitous", "AB": "Abundant", "PL": "Plentiful", "CM": "Common", "AV": "Average", "SC": "Scarce", "RA": "Rare", "VR": "Very Rare", "ER": "Extremely Rare", "NU": "Near Unique", "UN": "Unique"}


def dh2(meta, data, link):
    """The figures of data/dh2_vehicles.json as entries of the same form."""
    out, given = [], {(e["book"], e["figure"]): e for e in data["dh2"]}
    title = lambda x: re.sub(r"(?<![’'])\b[a-z]", lambda m: m[0].upper(), x.lower())                           # noqa: E731
    for b, ps in json.loads((ROOT / "data/dh2_vehicles.json").read_text()).items():
        S = [(int(p), it) for p, its in sorted(ps.items(), key=lambda v: int(v[0])) for it in its]
        for n, (p, it) in enumerate(S):
            if it[0] != "vehicle" or (b, it[1]["title"]) not in given:
                continue
            e, v = given[b, it[1]["title"]], it[1]
            if e.get("creature") is True:
                continue
            h = next(m for m in range(n - 1, -1, -1) if S[m][1][0] == "h")
            joined_ = lambda x: re.sub(r"\s+", " ", re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", x)).strip()          # noqa: E731
            f = {"Type": v["type"].capitalize(), **{k: v[k].replace("Kph", "kph") for k in ("Tactical Speed", "Cruising Speed")}, "Tactical Speed": v["Tactical Speed"].lower(), "Manoeuvrability": v["Manoeuvrability"], "Structural Integrity": v["Integrity"], "Size": v["Size"].capitalize(),
                 "Armour": ", ".join(f"{k.capitalize()} {a}" for k, a in v["armour"].items()), "Vehicle Traits": title(v["traits"]), "Crew": v["crew"][:1].upper() + v["crew"][1:], "Carrying Capacity": v["Carrying Capacity"],
                 "Availability": ABBR.get(v["Avl"].upper(), v["Avl"]), "Threat": v["Threat"]}
            rows, rules, lead, last = [], [], None, p
            for q, x in S[n + 1:]:
                if x[0] == "vehicle" or x[0] == "h" and x[2] != "Weapons" or x[0] == "p" and re.match(r"\*\*(?:Skills|Talents|Traits):", x[1]):
                    break
                if x[0] == "weapon":
                    w = x[1]
                    g = lambda k: re.sub(r"^[–-]$", "—", w.get(k, "").strip()) or "—"                          # noqa: E731
                    rows.append({"Weapon": w["name"], "Class": g("class").capitalize(), "Range": g("rng"), "RoF": g("rof").upper(), "Damage": re.sub(r" ?\+ ?", "+", re.sub(r" ?\((\w)\)", lambda m: f" ({m[1].upper()})", g("dmg"))), "Pen": g("pen"), "Clip": g("clip"),
                                 "Reload": re.sub(r"(?i)\b(full|half)\b", lambda m: m[1].capitalize(), g("rld")), "Special": title(g("special")), "choice": lead})
                    last = q
                elif x[0] == "p":
                    y = joined_(x[1])
                    if q > last and re.match(r"[a-z]", y) and rules and re.search(r"[.!?)]$", rules[-1][1]):
                        break                              # the next chapter, its first letter a drop capital
                    last = q
                    if y.endswith(":"):
                        lead = y
                        continue
                    lead = None
                    if m := re.match(r"\*\*([^*]+):\*\* (.*)$", y) or re.match(r"([A-Z][^.:]{2,40}): (.*)$", y):
                        rules += split_rules(f"{m[1]}: {m[2]}")
                    elif rules and re.match(r"[a-z]", y):
                        rules[-1] = (rules[-1][0], rules[-1][1] + " " + y)
                    else:
                        rules.append(("", y))
            leads = list(dict.fromkeys(r["choice"] for r in rows if r["choice"]))
            used = [c for c in COLUMNS if c not in ("Mounting", "Facing")]
            table = ["| " + " | ".join(used) + " |", "|" + "---|" * len(used)] + ["| " + " | ".join(link(r["Weapon"]) + (" " + "†" * (leads.index(r["choice"]) + 1) if r["choice"] else "") if c == "Weapon" else r[c] for c in used) + " |" for r in rows] + [""] if rows else []
            for k, x in enumerate(leads):
                table += ["†" * (k + 1) + " " + x.rstrip(":") + ".", ""]
            out.append({**e, "line": "dh2", "page": p, "text": [joined_(x[1]) for q, x in S[h + 1:n] if x[0] == "p"], "f": f, "table": table, "options": [], "notes": [], "no_weapons": False, "rules": rules, "first": S[h][0], "last": last})
    return out


def variants(args, meta, data, link):
    """Variants printed as changes to a base vehicle: the text from their heading to the next one."""
    out = []
    for e in data["variants"]:
        rows = paragraphs(args.raw_dir, meta[e["book"]])
        if e["book"] == "rt-the-fringe-is-yours":            # this heading stands inside a paragraph; it also ends the Preceptor in front of it
            rows = [(p, y) for p, x in rows for y in (["#### KNIGHT MAGAERA", x.removeprefix("KNIGHT MAGAERA ")] if x.startswith("KNIGHT MAGAERA ") else [x])]
        n = next(i for i, (p, x) in enumerate(rows) if p == e["page"] and x.startswith("#") and x.lstrip("# ") == e["heading"])
        z = next(i for i in range(n + 1, len(rows)) if rows[i][1].startswith("#") and not SUB.match(rows[i][1]) and rows[i][1].lstrip("# ") != "Frame Type" or rows[i][1].startswith("Name Class"))
        text = " ".join(x if not x.startswith("#") else {"weapons": "Weapons:", "special rules": "Special Rules:"}.get(x.lstrip("# ").lower(), "Frame Type") for _, x in rows[n + 1:z])
        f, notes, table, rules = {}, [], [], []
        if m := re.search(r" ?\bAvailability: ((?:Near )?Unique)", text):
            f["Availability"], text = m[1], text[:m.start()] + text[m.end():]
        if m := re.search(r" ?Special Rules: ?(.*)$", text):
            text, r = text[:m.start()], m[1]
            rules += split_rules(r)
        if m := re.search(r" ?(?:Frame Type )?Frame Type (\w+ Frame(?: \(Mechanicum\))?) ?(.*?)(?= ?Weapons:)", text):
            notes += [m[2]] if m[2] else []
            text = text[:m.start()] + text[m.end():]
        desc, _, w = text.partition("Weapons:")
        if e["base"].endswith("Knight Frame"):
            items = re.split(r"(?<!OR)(?<!,) (?=\d (?:additional )?[A-Z])|(?<=Pulsar) (?=One Right)", w.strip())

            def arm(m):
                to = link(m[2])
                return m[1] + (to if to != m[2] else link(m[2].rstrip("s")).replace(f"[{m[2].rstrip('s')}]", f"[{m[2]}]"))
            table = ["- " + re.sub(r"((?:^|list: | or |, |with )(?:\d )?(?:additional )?(?:Arm-Mounted |Carapace )?)([A-Z][^,]*?)(?= or |, | with |$)", arm, re.sub(r"\bOR\b", "or", x)) for x in items] + [""]
        else:
            cut = re.search(r"Carrying Capacity: |Twin-linked lascannon \(Facing|The Land Raider Prometheus replaces", desc)
            if not cut:
                raise SystemExit(f"{e['title']}: no start of the weapons")
            desc, w = desc[:cut.start()], desc[cut.start():] + w
            if m := re.search(r"([A-Z][\w ]+): (?:The special|If four|Any Tech)", w):
                rules += split_rules(w[m.start(1):])
                w = w[:m.start()]
            if m := re.match(r"Carrying Capacity: (None|.*?equivalent cargo\.) ?", w):
                f["Carrying Capacity"], w = m[1].rstrip("."), w[m.end():]
            table, more = weapon_table(w, link)
            notes += more
        out.append({**e, "line": meta[e["book"]]["line"], "text": [desc.strip()], "f": f, "table": table, "options": [], "notes": notes, "rules": rules, "first": e["page"], "last": rows[z - 1][0]})
    return out


def trait_page(args, meta, today):
    out = ["# Vehicle traits", "", "The traits named in vehicle profiles. Rogue Trader and Deathwatch print the rules of a vehicle on its own page instead.", ""]
    src = []
    for b, a, z, head in (("bc-tome-of-blood", 49, 49, "New Traits for Mounts"), ("ow-core-rulebook", 213, 216, "VEHICLE TRAITS"), ("ow-shield-of-humanity", 136, 136, "New Vehicle Traits"), ("dh2-core-rulebook", 188, 191, "vehicle traits")):
        line, rows = meta[b]["line"], [r for r in paragraphs(args.raw_dir, meta[b]) if a <= r[0] <= z]
        n = next(i for i, (_, x) in enumerate(rows) if x.startswith("#") and x.lstrip("# ").lower() == head.lower())
        if f"## {LINES[line]}" not in out:
            out += [f"## {LINES[line]}", ""]
        for p, x in rows[n + 1:]:
            t = x.lstrip("# ")
            if x.startswith("#") and re.match(r"(?i)imperial guard vehicles|leman russ executioner|sample vehicles|creating new mounts", t):
                break
            src.append(f"{line}/{b} p{p}")
            if x.startswith("#"):
                out += [f"### {re.sub(r'(?<![-’])\bAnd\b', 'and', t.lower().title())} ({SHORT[line]})", ""]
            elif line == "bc":
                first, *items = re.split(r" ?• ", x)
                if first and "### " in "".join(out[-3:]):
                    out[-2] += " " + first
                elif first:
                    out += [first, ""]
                for y in items:
                    k, v = y.split(": ", 1)
                    out += [f"### {k} (BC)", "", v, ""]
            elif out[-2][:1].isalpha() and not re.search(r"[.!?:]$", out[-2]) or re.match(r"[a-z]", x) and not out[-2].startswith("#"):
                out[-2] += " " + x
            else:
                out += [x, ""]
        out += [f"_Source: {source_label({'slug': b, 'line': line})}, p. {a}–{z}_".replace(f"{a}–{a}_", f"{a}_"), ""]
    b = "dh2-enemies-without"
    first, items = [next(x for p, x in paragraphs(args.raw_dir, meta[b]) if p == 55 and x.startswith(s)) for s in ("New Vehicle Trait: Flyer ", "• Flyers must move")]
    out += ["### Flyer (DH2)", "", first.replace("New Vehicle Trait: Flyer ", ""), "", *("- " + y.strip() for y in items.split("•") if y.strip()), "", f"_Source: {source_label({'slug': b, 'line': 'dh2'})}, p. 55_", ""]
    src.append(f"dh2/{b} p55")
    return {args.out / RULES / "vehicle-traits.md": front("Vehicle traits", "vehicle-traits", "vehicle-rules", ["vehicle-rules"], ["bc", "ow", "dh2"], src, today) + out}


if __name__ == "__main__":
    sys.exit(main())
