"""skill_reader.py -- the skill chapters of the six core rulebooks as entries, for build_skill_pages.py.

read(book, rows) -> [{"name", "page", "last", "kind", "characteristic", "aptitudes", "groups", "use", "text", "uses", "modifiers"}]
uses: [(name, [paragraphs])], the special uses; modifiers: [("+30", text)].
Sidebars ("Special uses for Logic") can stand before their skill or inside another one: they are filed by the name in their heading.
"""
import re

RANGE = {"dh1-core-rulebook": (99, 109), "rt-corerulebook": (78, 89), "dw-corerulebook": (95, 107), "bc-core-rulebook": (94, 112), "ow-core-rulebook": (117, 135), "dh2-core-rulebook": (99, 119)}
OLD = ["Acrobatics", "Awareness", "Barter", "Blather", "Carouse", "Charm", "Chem-Use", "Ciphers", "Climb", "Command", "Commerce", "Common Lore", "Concealment", "Contortionist", "Deceive", "Demolition", "Disguise", "Dodge", "Drive", "Evaluate",
       "Forbidden Lore", "Gamble", "Inquiry", "Interrogation", "Intimidate", "Invocation", "Lip Reading", "Literacy", "Logic", "Medicae", "Navigation", "Performer", "Pilot", "Psyniscience", "Scholastic Lore", "Scrutiny", "Search", "Secret Tongue",
       "Security", "Shadowing", "Silent Move", "Sleight of Hand", "Speak Language", "Survival", "Swim", "Tactics", "Tech-Use", "Tracking", "Trade", "Wrangling"]
NEW = ["Acrobatics", "Athletics", "Awareness", "Charm", "Command", "Commerce", "Common Lore", "Deceive", "Dodge", "Forbidden Lore", "Inquiry", "Interrogation", "Intimidate", "Linguistics", "Logic", "Medicae", "Navigate", "Operate", "Parry", "Psyniscience",
       "Scholastic Lore", "Scrutiny", "Security", "Sleight of Hand", "Stealth", "Survival", "Tech-Use", "Trade"]
CHARS = "Weapon Skill|Ballistic Skill|Strength|Toughness|Agility|Intelligence|Perception|Willpower|Fellowship|Various"
USE = ["Contortionist", "Manoeuvring", "Jumping", "Endurance", "Heft", "Lip Reading", "Inspire", "Terrify", "Barter", "Evaluate", "Disguise", "Gambling", "Ciphers and Decoding", "First Aid", "Extended Care", "Diagnose", "Chem Use", "Chem-Use", "Traps", "Shadowing",
       "Crafting", "Tracking", "Wrangling", "Demolitions", "Dive for Cover"]
UPPER = re.compile(r"(?:^|(?<=[.:] ))(" + "|".join(sorted((u.upper() for u in USE), key=len, reverse=True)) + r")$")
SIGN = re.compile(r"(?<![\w(–+-])([+–-] ?[123]0|\+0):?(?= |$)")

# Paragraphs that sidebars and page breaks put under the wrong heading: (book, page, first words) -> (skill, part); part: "text", "mods", "skip" or
# the name of a special use. Each has to be found exactly once.
B, O, D = "bc-core-rulebook", "ow-core-rulebook", "dh2-core-rulebook"
PLACE = {
    (B, 95, "It is possible with the right"): ("", "skip"), (B, 95, "There are three different kinds"): ("", "skip"), (B, 95, "When creating an item a character"): ("", "skip"), (B, 95, "Creating an item takes time"): ("", "skip"),
    (B, 95, "Type of Item Time"): ("", "skip"), (B, 95, "†Note in the case"): ("", "skip"),
    (B, 97, "In general, Awareness is used"): ("Awareness", "text"), (B, 99, "healthy profit. Commerce"): ("Commerce", "text"), (B, 103, "each piece fits together"): ("Logic", "text"),
    (B, 104, "There are many different languages"): ("Linguistics", "text"), (B, 107, "of vehicle or machine. No test"): ("Operate", "Surface"), (B, 108, "Operate (Voidship) covers"): ("Operate", "Voidship"),
    (B, 108, "excess hits not discounted"): ("Parry", "text"), (B, 111, "Stealth can be used to shadow"): ("Stealth", "Shadowing"), (B, 111, "basic clothing. Survival"): ("Survival", "text"), (B, 112, "though they might not understand"): ("Tech-Use", "text"),
    (O, 117, "The GM can call on a player to use the Acrobatics"): ("Acrobatics", "text"), (O, 118, "Table 4-3: Skill List"): ("", "skip"), (O, 118, "Name Aptitude 1"): ("", "skip"),
    (O, 133, "Survival can be used to make"): ("Survival", "Crafting"), (O, 134, "The GM can call a player to use the Survival"): ("Survival", "text"),
    (O, 134, "Tech-Use can be used to make"): ("Tech-Use", "Crafting"), (O, 134, "an understanding of the Blessing"): ("Tech-Use", "text"),
    (D, 99, "or cartwheel away from foes"): ("Acrobatics", "text"), (D, 104, "Deceive measures a character"): ("Deceive", "text"), (D, 105, "Daemonology: Terrible knowledge"): ("Forbidden Lore", "text"),
    (D, 106, "Officio Assassinorum: This"): ("Forbidden Lore", "text"), (D, 107, "+30: Opponent is obviously"): ("Intimidate", "mods"), (D, 108, "There are many different languages"): ("Linguistics", "text"),
    (D, 108, "Imperial Codes: Both"): ("Linguistics", "text"), (D, 108, "All characters have some inherent"): ("Logic", "text"), (D, 109, "The GM can call on a player to use the Logic"): ("Logic", "text"),
    (D, 111, "+30: Navigating familiar or well-travelled"): ("Navigate", "mods Surface"), (D, 111, "+30: Navigating a well"): ("Navigate", "mods Stellar"), (D, 111, "+30: Navigating familiar or well–travelled"): ("Navigate", "mods Warp"),
    (D, 112, "All characters who come from worlds"): ("Operate", "text"), (D, 112, "+30: Driving a standard"): ("Operate", "mods Surface"), (D, 112, "+30: Flying in calm"): ("Operate", "mods Aeronautica"), (D, 113, "+30: Piloting a voidship"): ("Operate", "mods Voidship"),
    (D, 117, "When Stealth is used against"): ("Stealth", "text"), (D, 117, "These are some of the special uses of the Survival"): ("", "skip"), (D, 117, "Survival can be used to make"): ("Survival", "Crafting"),
    (D, 117, "A character can use the Survival skill to follow"): ("Survival", "Tracking"), (D, 117, "might attempt to conceal"): ("Survival", "Tracking"), (D, 118, "The difficulty for a Survival test"): ("Survival", "text"),
    (D, 118, "basic or complex technical devices"): ("Tech-Use", "text"), (D, 118, "–30: Finding potable water"): ("Survival", "mods"), (D, 118, "These are some of the special uses of the Tech-Use"): ("", "skip"),
    (D, 118, "+30: Swapping out"): ("Tech-Use", "mods"), (D, 118, "not know this until the time"): ("Tech-Use", "Demolitions"),
}
# words of a heading that landed inside a sentence, and one row whose numbers were torn off
MEND = [(D, 107, " INTIMIDATE EXAMPLE MODIFIERS limited", " limited"), (D, 118, " it is an st actual knowledge", " it is an actual knowledge"), (D, 118, "in the 41 Millennium", "in the 41st Millennium")]
# Result tables whose numbers stand apart from their rows: every cell is checked against the letters of its page.
PSY = ["Awareness of Immaterium disruption or number of entities present.", "Approximate direction of the phenomena or creatures.", "Rough location of the Warp creatures or beings affecting the Immaterium.", "Exact position of the creatures or psykers present."]
RESULTS = {
    ("dh1-core-rulebook", "Psyniscience", 106): [("Standard success", "Awareness that the immaterium is being disrupted."), ("One", "General location from where the phenomena emanates."), ("Two+", "Exact location of the individual channelling or blocking the immaterium.")],
    ("dh1-core-rulebook", "Scholastic Lore", 106): [("Standard success", "Reveals basic information known to people of your training."), ("One", "Reveals uncommonly known information, even among your peers."),
                                                     ("Two", "Reveals obscure information about the subject. Such information is known to but a few scholars."), ("Three+", "Reveals extremely obscure information, known only to a handful of experts.")],
    ("rt-corerulebook", "Psyniscience", 85): list(zip(["Standard success", "One", "Two", "Three+"], PSY)),
    ("rt-corerulebook", "Scholastic Lore", 86): [("Standard success", "Reveals basic information known to scholars on the topic."), ("One", "Reveals uncommon information, known to few dedicated academics."),
                                                   ("Two", "Reveals obscure information, known to only serious scholars."), ("Three+", "Reveals extremely rare information, known only to true experts in the field.")],
    ("bc-core-rulebook", "Psyniscience", 108): list(zip(["One", "Two", "Three", "Four"], PSY)), ("ow-core-rulebook", "Psyniscience", 130): list(zip(["One", "Two", "Three", "Four"], PSY)),
    ("dh2-core-rulebook", "Psyniscience", 114): [("One", PSY[0]), ("Two", "Approximate direction of the Warp phenomena or creatures."), ("Three", PSY[2]), ("Four+", "Exact position of the unnatural creatures or psykers present.")],
}
ROW = re.compile(r"(?i)^(?:#* ?table [34][–-] ?4: psyniscience.*|degrees(?: of success result.*)?|of success result|dos result|standard (?:awareness|reveals).*|awareness of immaterium.*|approximate direction of.*|rough location of.*|exact position of.*|reveals (?:basic|uncommon|obscure|extremely).*)$")
sq = lambda x: re.sub(r"[^a-z]", "", x.lower())                                                                 # noqa: E731


def modifiers(xs):
    """"Swimming in +30 perfectly calm water." -> ("+30", "Swimming in perfectly calm water."): the first number of a paragraph can stand inside its sentence."""
    out, order = [], ["+30", "+20", "+10", "+0", "–10", "–20", "–30"]
    for x in xs:
        at = list(SIGN.finditer(x))
        if at and SIGN.fullmatch(x.strip()):                 # a number torn off its row: the row gets it by its place in the list
            continue
        if not at and out and out[-1][0] in order[:-1] and x[:1].isupper():
            out.append([order[order.index(out[-1][0]) + 1], x])
            continue
        if not at:
            if out:
                out[-1][1] = f"{out[-1][1]} {x}".strip()
            else:
                out.append(["", x])
            continue
        head = x[:at[0].start()].strip()
        for n, m in enumerate(at):
            body = x[m.end():at[n + 1].start() if n + 1 < len(at) else len(x)].strip()
            out.append([m[1].replace("-", "–").replace(" ", ""), f"{head} {body}".strip() if n == 0 else body])
    return [tuple(x) for x in out]


def split(rows, names):
    """Headings printed inside a paragraph get a line of their own."""
    out = []
    for p, x in rows:
        if x.startswith("#"):
            out.append((p, x))
            continue
        if m := re.match(rf"((?:Logic|Pilot|Psyniscience) \((?:Basic|Advanced)[^)]*\)(?: (?:{CHARS}))?) ?(.*)$", x, re.S):
            out += [(p, "#### " + m[1])] + ([(p, m[2])] if m[2] else [])
            continue
        if re.match(rf"#* ?(?:{'|'.join(map(re.escape, names))}).* EXAMPLE MODIFIERS$", x, re.I):
            out.append((p, "#### " + x))
            continue
        if m := UPPER.search(x):
            out += [(p, x[:m.start()].strip())] if x[:m.start()].strip() else []
            out.append((p, "#### USE " + m[1]))
            continue
        out.append((p, x))
    return out


def read(book, rows):
    line, (a, z) = book.split("-")[0], RANGE[book]
    names = OLD if line in ("dh1", "rt", "dw") else NEW
    rows = [r for r in rows if a <= r[0] <= z]
    for b, page, old, new in MEND:
        if b == book:
            hit = [n for n, (p, x) in enumerate(rows) if p == page and old in x]
            if len(hit) != 1:
                raise SystemExit(f"{book} p. {page}: {old!r} found {len(hit)} times")
            rows[hit[0]] = (page, rows[hit[0]][1].replace(old, new))
    rows = split(rows, names)
    found = {k: 0 for k in PLACE if k[0] == book}
    known, uses = {sq(n): n for n in names}, {sq(u): u for u in USE}
    i = next(n for n, (p, x) in enumerate(rows) if x.startswith("#") and sq(x) == "skilldescriptions")
    out, by, now, main, part, quote = [], {}, None, None, None, False

    def entry(name, page):
        if name not in by:
            by[name] = {"name": name, "page": page, "last": page, "kind": "", "characteristic": "", "text": [], "uses": [], "mods": [], "other": []}
            out.append(by[name])
        return by[name]
    for p, x in rows[i + 1:]:
        if x.startswith("#"):
            h = x.lstrip("# ").strip()
            base = h.split("(")[0].strip()
            lore = re.match(r"(?i)lore: (\w+)", h)
            n = known.get(sq(f"{lore[1]} lore")) if lore else known.get(sq(base))
            if n and ("(" in h or n == "Scrutiny" and h.isupper()):
                now = main = entry(n, p)                     # main: its text runs on around a sidebar
                part = "text"
                inside = re.findall(r"\(([^)]*)\)", h)
                if line in ("dh1", "rt", "dw"):
                    now["kind"] = inside[0].title()
                    now["characteristic"] = h[h.rindex(")") + 1:].strip().title()
                else:
                    now["characteristic"] = "Perception" if not inside else now["characteristic"] or inside[-1].title()      # BC prints Scrutiny without it; its Table 3-2 has it
                    if len(inside) > 1:
                        part = ("use", inside[0].title())
                        now["uses"].append((inside[0].title(), []))
            elif m := re.match(r"(?i)special uses? (?:for|of) (.+)$", h):
                now, part = entry(known[sq(m[1])], p), "lead"
            elif m := re.match(r"(?i)(.+?)(?: \((\w+)\))? example modifiers$", h):
                now, part = entry(known[sq(m[1])], p), "mods"      # the box can stand in front of its skill
                now["mods"].append((m[2].title() if m[2] else "", []))
            elif re.match(r"(?i)example modifiers$", h):
                part, now = "mods", main                     # modifiers and the Skill Use line are never part of a sidebar
                now["mods"].append((now["uses"][-1][0] if now["name"] in ("Navigate", "Operate") and now["uses"] else "", []))
            elif re.match(r"(?i)special uses$", h):
                part = "lead"
            elif m := re.match(r"(?i)special use: (.+)$", h):
                now["uses"].append((m[1].title(), []))
                part = "use"
            elif h.startswith("USE ") or sq(h) in uses or line == "dw" and part in ("lead", "use") or now and now["name"] in ("Navigate", "Operate") and sq(h) in ("surface", "stellar", "warp", "aeronautica", "voidship"):
                now["uses"].append((uses.get(sq(h.removeprefix("USE ")), h.title()), []))
                part = "use"
            elif h.lower() == "intelligence":
                now["characteristic"] = "Intelligence"
            elif h.lower() == "example":
                now["other"].append(("Example", p, []))
                part = "other"
            else:
                now["other"].append((h, p, []))
                part = "other"
            continue
        if now is None:
            continue
        quote = quote or x.startswith("“") and part != "text"
        if quote:
            quote = "”" not in x
            continue
        put = next((k for k in found if k[1] == p and x.startswith(k[2])), None)
        if put:
            found[put] += 1
            skill, where = PLACE[put]
            if where == "skip":
                continue
            e = entry(known[sq(skill)], p)
            e["last"] = max(e["last"], p)
            if where == "text":
                e["text"].append(x)
            elif where.startswith("mods"):
                w = where.removeprefix("mods").strip()
                box = next((m for m in e["mods"] if m[0] == w), None)
                if not box:
                    box = (w, [])
                    e["mods"].append(box)
                box[1].append(x)
            else:
                use = next((u for u in e["uses"] if u[0] == where), None)
                if not use:
                    use = (where, [])
                    e["uses"].append(use)
                use[1].append(x)
            continue
        now["last"] = max(now["last"], p)
        if re.match(r"(?i)skill use:", x) and line in ("bc", "ow"):
            now, part = main, "text"
        if part == "text":
            now["text"].append(x)
        elif part == "mods":
            now["mods"][-1][1].append(x)
        elif part == "other":
            now["other"][-1][2].append(x)
        elif part == "lead":
            now["text"].append("<<LEAD>> " + x)
        else:
            now["uses"][-1][1].append(x)
    if wrong := [k for k, n in found.items() if n != 1]:
        raise SystemExit(f"not found exactly once: {wrong}")
    # DH1: the sidebar on vehicles stands in the middle of Forbidden Lore and belongs to Drive and Pilot
    if line == "dh1":
        lore = by["Forbidden Lore"]
        cut = next(n for n, (h, _, _) in enumerate(lore["other"]) if h == "Aquila Lander")
        lore["text"] += lore["other"][cut][2][1:]
        del lore["other"][cut][2][1:]
        by["Drive"]["other"] += lore["other"]
        lore["other"] = []
    for e in out:                                            # DW: the table of Psyniscience stands under Scrutiny
        if line == "dw" and e["name"] == "Scrutiny":
            i = next(n for n, x in enumerate(e["text"]) if x.startswith("Table 3–4"))
            by["Psyniscience"]["text"].append(e["text"][i + 1])
            del e["text"][i:i + 2]
        e["text"] = [x for x in e["text"] if not re.fullmatch(r"Table \d[–-] ?\d: [\w ]+", x)]
        e["tables"] = []
    if line == "dh2":                                        # the end of this paragraph is printed at the top of its page
        t = by["Tech-Use"]["text"]
        end = t.pop(next(n for n, x in enumerate(t) if x.startswith("basic or complex technical")))
        n = next(n for n, x in enumerate(t) if x.endswith("used to build"))
        t[n] += " " + end
    for (b, skill, page), cells in RESULTS.items():
        if b != book:
            continue
        letters = [w for p, x in rows if p == page for w in re.findall(r"[a-z]+", x.lower())]
        for _, c in cells:
            if gone := [w for w in re.findall(r"[a-z]+", c.lower()) if w not in letters]:
                raise SystemExit(f"{book} p. {page}, {skill}: not on the page: {gone}")
        for e in out:
            e["text"] = [x for x in e["text"] if not ROW.match(x)] if e["name"] in (skill, "Parry") else e["text"]
        by[skill]["other"] = [o for o in by[skill]["other"] if not ROW.match(o[0])]
        by[skill]["tables"].append(cells)
    for e in out:
        e["other"] = [o for o in e["other"] if o[2] and not re.match(r"(?i)table", o[0])]
        first = re.match(rf"({CHARS}) (?=[A-Z])", e["text"][0])
        if not e["characteristic"] and first:
            e["characteristic"] = first[1]
            e["text"][0] = e["text"][0][first.end():]
        e["uses"] = [(u, xs) for u, xs in e["uses"] if xs]
        e["mods"] = [(w, xs) for w, xs in e["mods"] if xs]
        e["modifiers"] = [(w, modifiers(xs)) for w, xs in e.pop("mods")]
    return out
