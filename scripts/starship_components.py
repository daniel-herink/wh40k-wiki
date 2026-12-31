"""starship_components.py -- reads starship Components from the official Rogue Trader books: rows(text) and sections(text).

rows: the lines of the component tables (name, hull types, Power, Space, SP), from the text layer. sections: heading -> description.
"""
import re

HULL = r"(?:Grand Cruisers?|Battlecruisers?|Light Cruisers?|Transports?|Raiders?|Frigates?|Cruisers?|crusiers)"
TYPES = rf"(?:All Ships|(?:Transports with 50\+ Space, ?)?{HULL}(?: ?, ?{HULL})*)"
ROW = re.compile(rf"(.*?)\s*({TYPES}) (\d+(?:[-–]\d+)?(?: generated)?|–) (\d+|–|-) ([+–-]?\d+|–|-|—)(?= |$)", re.I)
# book, page, caption, how the table is headed
TABLES = [("rt-corerulebook", 202, "8.3"), ("rt-corerulebook", 205, "8.5"), ("rt-corerulebook", 207, "8.6"), ("rt-corerulebook", 207, "8.7"), ("rt-intothestorm", 158, "4.1"), ("rt-intothestorm", 161, "4.3"), ("rt-intothestorm", 163, "4.4"),
          ("rt-battlefleetkoronus", 34, "1.8"), ("rt-battlefleetkoronus", 42, "1.10"), ("rt-battlefleetkoronus", 43, "1.11"), ("rt-hostileacquisitions", 71, "2.21"), ("rt-hostileacquisitions", 73, "2.22"),
          ("rt-hostileacquisitions", 74, "2.23"), ("rt-hostileacquisitions", 76, "2.24"), ("rt-lure-of-the-expanse", 140, "3.2")]
GROUPS = {"plasma drives?": "Plasma Drives", "warp (?:engines?|drives?)": "Warp Engines", "gell[ae]r fields?": "Gellar Fields", "void shields": "Void Shields", "ship.s bridge": "Ship’s Bridge", "life sustainers": "Life Sustainers",
          "crew quarters": "Crew Quarters", "aug[ue]r arrays": "Auger Arrays", "macrobatteries": "Macrobatteries", "lances": "Lances", "nova cannons": "Nova Cannons", "torpedo tubes": "Torpedo Tubes", "landing bays": "Landing Bays",
          "cargo (?:holds )?and passenger compartments": "Cargo and Passenger Compartments", "augments (?:and|&) enhancements": "Augments and Enhancements", "additional facilities": "Additional Facilities"}
GROUP = re.compile(rf"^(?:{'|'.join(GROUPS)})(?= |$)", re.I)
HEADER = re.compile(r"^(?:(?:Essential|Supplemental|Archeotech|Xeno-tech|Xenos-tech) Components?) Appropriate Hull Types? Power Space SP ", re.I)
RANGES = {"rt-corerulebook": (200, 209), "rt-intothestorm": (157, 165), "rt-battlefleetkoronus": (32, 43), "rt-hostileacquisitions": (70, 79)}
CAPTION = re.compile(r"^(?:#+ )?Table (\d+)\s*[–—-]\s*(\d+)")
FRAGMENT = re.compile(r"^(?:Crit Rating Range|(?:Supplemental Components )?Appropriate Hull Types|Components Availability|Supplemental Components costing|Archeotech Components Extremely Rare|Xenotech Components Near Unique|Raiders, Frigates, Light Gryphonne|2 6 1 4 – – –|Xenos-tech Components$|Upgrade Rarity|Gellar Fields$|†? ?This component may not)", re.I)


def group_of(s):
    s = s.strip("# ").lower()
    return next((g for k, g in GROUPS.items() if re.fullmatch(k, s)), None)


def rows(text):
    """[{book, page, table, group, name, once, hulls, power, space, sp}]"""
    out = []
    for book, page, cap in TABLES:
        xs = [x for p, x in text[book] if p == page]
        i = next(i for i, x in enumerate(xs) if (m := CAPTION.match(x.replace("Table 3-2", "Table 3-2"))) and f"{m[1]}.{m[2]}" == cap)
        t = []
        for x in xs[i + 1:]:
            if x.startswith("#") or CAPTION.match(x):
                break
            if ROW.search(x) or x.startswith(("Mezoa Macrocannons All Ships", "2 Excess Void Armour")) or HEADER.match(x + " ") or group_of(x) or t and re.fullmatch(r"[\d+ –-]+", x):
                t.append(x)
        t = " ".join(t)
        if cap == "4.1":                                     # the last line stands behind the descriptions
            t += " Light Cruisers, Cruisers 4 5 +1"
        # Table 4-3 has the Space of the Mezoa Macrocannons overprinted and unreadable; Table 4-2 has it
        t = re.sub(r"(Mezoa Macrocannons All Ships 4)(?= 1 )", r"\1 –", t).replace("transports 0 2 2 2 Excess Void Armour Light cruisers, crusiers 0 3 ", "transports 0 2 2 Excess Void Armour Light cruisers, crusiers 0 3 2 ")
        t = HEADER.sub("", re.sub(r" ?† This Component may not be .*$", "", t, flags=re.I))
        group = name = None
        pos = 0
        for m in ROW.finditer(t):
            if t[pos:m.start()].strip():
                raise SystemExit(f"{book} table {cap}: not read: {t[pos:m.start()]!r}")
            pos = m.end()
            n = m[1].strip()
            if g := GROUP.match(n):
                if n[g.end():].strip():
                    group, n = group_of(g[0]), n[g.end():].strip()
            once = "†" in n
            name = n.replace("†", "").strip() or name
            out.append(dict(book=book, page=page, table=cap, group=group, name=name, once=once, hulls=re.sub(r" ,", ",", m[2]), power=m[3], space=m[4], sp=m[5]))
        if t[pos:].strip():
            raise SystemExit(f"{book} table {cap}: end not read: {t[pos:]!r}")
    return out


def sections(text):
    """[{book, group, name, pages, text}] and the paragraphs left out"""
    out, left = [], []
    for book, (a, z) in RANGES.items():
        group, cur = None, None
        for p, x in text[book]:
            if not a <= p <= z:
                continue
            if x.startswith("#"):
                h = x.lstrip("# ").strip()
                if g := group_of(h):
                    group = g
                    cur = dict(book=book, group=g, name="", pages=[], text=[])
                elif re.search(r"(?i)^(?:ess?ential|supplemental|archeotech|xenos?-tech|additional) ?comp|^archeotech$|^xenos-tech$|^(?:ship )?upgrades$", h):
                    group = h.title()
                    cur = dict(book=book, group=group, name="", pages=[], text=[])
                else:
                    cur = dict(book=book, group=group, name=h, pages=[], text=[])
                out.append(cur)
            elif CAPTION.match(x) or ROW.search(x) and not re.search(r"[a-z]{4}\. ", x) or FRAGMENT.match(x) or re.search(r" \d+ \d+ \d+ \d+ \dd\d", x):
                left.append((book, p, x))
            elif cur is not None:
                cur["pages"].append(p)
                cur["text"].append(x)
    return out, left


# weapon tables: name | hull types | Power Space SP Strength Damage Crit Range. The numbers must stand on the page in this order, or the build stops.
WEAPONS = {
    ("rt-corerulebook", 203, "8.4"): """Thunderstrike Macrocannons|All Ships|2 2 1 3 1d10+1 6 4
Mars Pattern Macrocannons|All Ships|4 2 1 3 1d10+2 5 6
Mars Pattern Macrocannon Broadside|Light Cruisers, Cruisers|4 5 1 6 1d10+2 5 6
Sunsear Laser Battery|All Ships|6 4 1 4 1d10+2 4 9
Ryza Pattern Plasma Battery|All Ships|7 4 2 4 1d10+4 4 5
Starbreaker Lance Weapon|All Ships|6 4 2 1 1d10+2 3 5
Titanforge Lance Weapon|All Ships|9 4 2 1 1d10+4 3 6
Titanforge Lance Battery|All Ships|13 6 2 2 1d10+4 3 6""",
    ("rt-intothestorm", 160, "4.2"): """Jovian Missile Battery|All Ships|3 1 1 5 1d10+1 6 6
Lathe Grav-culverin Broadside|Light Cruisers, Cruisers|5 5 1 6 1d10+3 6 5
Mezoa Macrocannons|All Ships|4 4 1 4 1d10+3 5 5
Pyros Melta-cannons|All Ships|4 3 2 3 1d10+4 4 4
Sunsear Las-broadside|Light Cruisers, Cruisers|9 6 1 6 1d10+2 4 9
Sunhammer Lance|All Ships|9 4 2 1 1d10+3 3 9
Sunhammer Lance Battery|All Ships|13 6 2 2 1d10+3 3 9""",
    ("rt-intothestorm", 163, "4.5"): """Staravar Laser Macrobattery|All Ships|4 4 2 4 1d10+2 4 12
Star-flare Lance|Light Cruisers, Cruisers|12 6 3 3 1d10+3 3 7""",
    ("rt-battlefleetkoronus", 36, "1.9"): """Bombardment Cannons|Light Cruisers, Cruisers|5 5 3 3 1d10+6 2 4
Disruption Macrocannons|All Ships|4 2 2 3 1d10+1 – 5
Disruption Macrocannon Broadside|Light Cruisers, Cruisers|6 5 2 6 1d10+1 – 5
Hecutor-pattern Plasma Battery|Light Cruisers, Cruisers|8 3 2 3 1d10+2 4 11
Hecutor-pattern Plasma Broadside|Battlecruisers, Grand Cruisers|12 5 2 5 1d10+2 4 11
Stygies-pattern Macrocannons|All Ships|4 3 1 3 1d10+2 5 5
Godsbane Lance|Battlecruisers, Grand Cruisers|9 4 3 1 1d10+2 3 12
Godsbane Lance Battery|Battlecruisers, Grand Cruisers|13 6 3 2 1d10+2 3 12
Las-burner|All Ships|7 3 2 2 1d5+1 3 3
Mezoa Lance Weapon|All Ships|9 4 3 1 1d10+5 4 4
Mezoa Lance Battery|Light Cruisers, Cruisers|13 6 3 2 1d10+5 4 4
Voidsunder Lance Battery|Light Cruisers, Cruisers|15 8 3 1 1d10+4 3 6
Mars-pattern Nova Cannon|Cruisers|3 7 3 † 2d5+4 † 6–40
Ryza-pattern Nova Cannon|Cruisers|4 7 4 † 2d5+5 † 6–36
Fortis-pattern Torpedo Tubes|Light Cruisers, Cruisers|2 8 3 6 – – –
Gryphonne-pattern Torpedo Tubes|Raiders, Frigates, Light Cruisers, Cruisers|2 6 1 4 – – –
Mars-pattern Torpedo Tubes|Light Cruisers, Cruisers|2 8 2 6 – – –
Voss-pattern Torpedo Tubes|All Ships|1 5 1 2 – – –
Hold Landing Bay|Transports|1 – 2 2 – – –
Jovian-pattern Escort Bay|Light Cruisers, Cruisers|1 4 1 1
Jovian-pattern Landing Bay|Cruisers|1 6 2 2 – – –
Lathe-pattern Landing Bay|Cruisers|1 5 2 2 – – –""",
    ("rt-battlefleetkoronus", 43, "1.12"): """Jovian-pattern Nova Cannon|Cruisers|5 7 5 † 2d5+7 † 6–35
Plasma Accelerated Torpedo Tubes|All Ships|1 4 4 4 – – –""",
    ("rt-hostileacquisitions", 77, "2.25"): """Dark Cannon|All Ships|3 2 3 3 1d10+1 6 6
Energy Drain Matrix|All Ships|3 1 2 4 – – 4""",
}


def weapons(text):
    """(book, name) -> the row of the weapon table"""
    out = {}
    for (book, page, cap), block in WEAPONS.items():
        on = " ".join(x for p, x in text[book] if p == page)
        for line in block.split("\n"):
            name, hulls, nums = line.split("|")
            if nums not in on or not set(re.findall(r"[A-Za-z]+", name.lower())) <= set(re.findall(r"[a-z]+", on.lower())):
                raise SystemExit(f"{book} p. {page}: {name}: {nums!r} is not on the page")
            v = (nums.split() + ["–"] * 3)[:7]
            out[book, name] = dict(book=book, page=page, table=cap, name=name, hulls=hulls, power=v[0], space=v[1], sp=v[2], stats=v[3:])
    return out


# heading of the description -> name in the table, where they differ; "": no line in a table of the book
ALIAS = {
    ("rt-corerulebook", "Armoured bridge"): "Armoured Command Bridge", ("rt-corerulebook", "Mark 1.r Life Sustainer"): "M–1.r Life Sustainer", ("rt-corerulebook", "Mark–100 Auger Array"): "M–100 Auger Array",
    ("rt-corerulebook", "Mark–201.b Auger Array"): "M–201.b Auger Array", ("rt-corerulebook", "Compartmentalised Cargo Hold"): "Compartmentalized Cargo Hold", ("rt-corerulebook", "Modified Drive"): "Modified .+ Drive",
    ("rt-intothestorm", "Jovian-pattern Class 4.5 “Warcruiser” Drive"): "Jovian-pattern “Warcruiser” Drive", ("rt-intothestorm", "Mezoa-pattern Macrocannons"): "Mezoa Macrocannons", ("rt-intothestorm", "“Storm” Drop Pod Launch Bays"): "Drop Pod Launch Bays",
    ("rt-intothestorm", "Sunhammer Lance"): "Sunhammer Lance Weapon", ("rt-battlefleetkoronus", "Mezoa-pattern Theta-7 drive"): "", ("rt-battlefleetkoronus", "saturnine-pattern class 4a “ultra” drive"): "Saturine-pattern Class 4A “Ultra” Drive",
    ("rt-battlefleetkoronus", "saturnine-pattern class 5 drives"): "Saturine-pattern Class 5 Drive", ("rt-battlefleetkoronus", "Miloslav h-616.b Warp engine"): r"Miloslav [GH]-616\.b Warp Engine",
    ("rt-battlefleetkoronus", "stygies-pattern Bombardment cannons"): "Bombardment Cannon", ("rt-battlefleetkoronus", "stygies-pattern Macrocannon Battery"): "Stygies-pattern Macrocannons", ("rt-battlefleetkoronus", "Las-burners"): "Las-burner",
    ("rt-battlefleetkoronus", "Mezoa pattern hybrid Lance Weapon"): "Mezoa Lance Weapon", ("rt-battlefleetkoronus", "Mezoa pattern hybrid Lance Battery"): "Mezoa Lance Battery", ("rt-battlefleetkoronus", "Fire suppression systems"): "Fire Suppression System",
    ("rt-battlefleetkoronus", "hydraphurian KL-247 Jamming system"): "Hydraphuran Jamming System", ("rt-battlefleetkoronus", "pilot chambers"): "Pilot’s Chamber", ("rt-battlefleetkoronus", "cypra-pattern drives"): "Cypra-pattern Class .+ Drive",
    ("rt-battlefleetkoronus", "miNefields"): "", ("rt-hostileacquisitions", "null Bay"): "", ("rt-hostileacquisitions", "Warp disrupter"): "Warp Disruptor",
}
DROP = {"the shIP as a chaRacteR", "InterkerAtIC IMplAnts", "twItCh-MAsk", "shIP PoINts aNd comPoNeNt costs", "uPgRadINg aNd INstallINg NeW comPoNeNts IN staRshIPs"}      # rules, not components
RUN_IN = [("Crew QuArters ", "Crew Quarters", "slave Quarters"), ("CArgo And pAssenger CoMpArtMents ", "Cargo and Passenger Compartments", "evacuation Bay"), ("AugMents And enhAnCeMents ", "Augments and Enhancements", "Variable Figurehead")]
WEAPON_NAME = {"Drop Pod Launch Bays": None, "Bombardment Cannon": "Bombardment Cannons", "Sunhammer Lance Weapon": "Sunhammer Lance"}
PLACE = {"Archeotech Components": "Archeotech", "Archeotech": "Archeotech", "Xeno-Tech Components": "Xenos-tech", "Xenos-Tech": "Xenos-tech", "Ship Upgrades": "Upgrades", "Upgrades": "Upgrades"}
UPGRADES = [("rt-intothestorm", 165), ("rt-hostileacquisitions", 79)]
RARITY = "Near Unique|Extremely Rare|Very Rare|Average|Scarce|Rare"
LURE = "rt-lure-of-the-expanse"
key = lambda s: re.sub(r"[^a-z0-9]", "", s.lower().replace("pattern", ""))                                       # noqa: E731


def title(h):
    h = h.replace("VA ULTEDCEILINGS", "Vaulted Ceilings").replace("”Drive", "” Drive").lower()
    h = re.sub(r"(?:^|(?<=[ “/]))[a-z]", lambda m: m[0].upper(), h)
    h = re.sub(r"\b(Of|To|The|And)\b", lambda m: m[0].lower(), h)
    return re.sub(r"\b(Bg|Kl|M|Xed)-(?=\d)", lambda m: m[0].upper(), re.sub(r"Class (\d)a\b", r"Class \1a", h)).replace("H-616", "H-616")


def flow(xs):
    """Lines of one column that came out as paragraphs of their own -> whole paragraphs"""
    out = []
    for x in xs:
        if out and not re.search(r"[.!?:”)]$", out[-1]) and not re.match(r"[–—] ?[A-Z]", out[-1]):      # "–Name, on ..." under a quotation
            out[-1] += " " + x
        else:
            out.append(x)
    return out


def components(text):
    """-> intros {group: [(book, pages, paragraphs)]}, components [{group, name, book, pages, rows, once, text, rarity}]"""
    table, guns, (secs, _) = rows(text), weapons(text), sections(text)
    rarity = {}
    for book, page in UPGRADES:
        t = " ".join(x for p, x in text[book] if p == page)
        t = t[t.index("Upgrade Rarity ") + 15:]
        while m := re.match(rf"([A-Z][\w -]+?) ({RARITY})(?: |$)", t):
            rarity[book, key(m[1])] = m[2]
            t = t[m.end():]
    intros, out, used = {}, [], set()
    for s in secs:
        if s["name"] in DROP or not s["text"]:
            continue
        g = PLACE.get(s["group"], s["group"])
        for head, group, name in RUN_IN:
            if s["name"] == name:
                g = group
            if s["text"] and s["text"][-1].startswith(head):
                intros.setdefault(group, []).append((s["book"], s["pages"][-1:], [s["text"].pop()[len(head):]]))
        if s["name"].startswith("Voss “glimmer”") and s["text"][0].startswith("This array can be fitted to Cruisers"):      # printed with the name of the one before
            s["name"] = "Voss “glimmer”-pattern Multiple Void shield array"
        if s["name"] == "Single Void Shield Array":          # the next one has no heading in the text layer
            x = s["text"].pop()
            secs.append(dict(s, name="Multiple Void Shield Array", text=[x[len("Multiple Void Shield Array "):]], pages=s["pages"][-1:]))
        if s["name"] == "Ghost Field":                       # goes on behind the next heading, on p. 209
            rest = [(p, x) for p, x in text[s["book"]] if x.startswith("field’s powers create phantoms")]
            if len(rest) != 1:
                raise SystemExit("Ghost Field: second half not found")
            s["text"].append(rest[0][1])
            s["pages"].append(rest[0][0])
        if s["name"] == "salvage systems":                   # a letter printed in between
            s["text"] = [x for x in s["text"] if not x.startswith("Fleet Communiqué")]
        if not s["name"]:
            if g == "Gellar Fields" and s["text"] == ["Protects the vessel from the myriad dangers of the Immaterium."]:
                s["name"] = "Geller Field"
            else:
                intros.setdefault(g, []).append((s["book"], s["pages"], flow(s["text"])))
                continue
        alias = ALIAS.get((s["book"], s["name"]))
        mine = [r for r in table if r["book"] == s["book"] and (key(r["name"]) == key(s["name"]) if alias is None else bool(alias) and re.fullmatch(alias, r["name"]))]
        if s["name"].startswith("Lathe-pattern Class 2"):    # the second line has no name in the table (errata)
            both = [r for r in table if r["name"] == "Lathe-pattern 2a Drive"]
            mine = [both["b" == s["name"][21]]]
        up = rarity.get((s["book"], key(title(s["name"]).replace("Cherubim", "Cherubin")))) or (rarity.get((s["book"], key("Staravar Laser Macrobattery"))) if s["name"] == "STORM TROOPER DETACHMENT" else None)
        if not mine and alias != "" and not up:
            raise SystemExit(f"{s['book']}: {s['name']}: no line in a table")
        used.update(id(r) for r in mine)
        out.append(dict(group=g, name=title(s["name"]), book=s["book"], pages=sorted(set(s["pages"])), rows=mine, once=any(r["once"] for r in mine), text=flow(s["text"]), rarity=up if g == "Upgrades" else None))
    lost = [r["name"] for r in table if id(r) not in used and r["book"] != LURE]
    if lost:
        raise SystemExit(f"table lines without a component: {lost}")
    # Lure of the Expanse p. 140: headings run in
    t = " ".join(x for p, x in text[LURE] if p == 140)
    for name, group, a, z in (("Dragon’s Breath Lance Weapon", "Lances", "Dragon’s Breath Lance Weapon ", " Type Strength"), ("Excess Void Armour", "Augments and Enhancements", "Excess Void Armour ", " Gilded Hull "), ("Gilded Hull", "Augments and Enhancements", " Gilded Hull ", " Table 3-2")):
        i = t.index(a) + len(a)
        out.append(dict(group=group, name=name, book=LURE, pages=[140], rows=[r for r in table if r["book"] == LURE and r["name"] == name], once=False, text=[t[i:t.index(z, i)]], rarity=None))
    if "Lance 3 1d10+6 3 3" not in t:
        raise SystemExit("Dragon’s Breath: profile not found")
    guns[LURE, "Dragon’s Breath Lance Weapon"] = dict(out[-3]["rows"][0], stats=["3", "1d10+6", "3", "3"])
    seen = set()
    for c in out:                                            # weapon profile first; a second line where the general table of the book has other numbers
        lines = []
        for r in c["rows"]:
            w = guns.get((c["book"], WEAPON_NAME.get(r["name"], r["name"])))
            if w:
                seen.add((c["book"], WEAPON_NAME.get(r["name"], r["name"])))
                lines.append(w)
                if any(str(w[k]).lower() != str(r[k]).lower() for k in ("hulls", "power", "space", "sp")):
                    lines.append(dict(r, stats=["–"] * 4))
            else:
                lines.append(r)
        c["rows"] = lines
    if set(guns) - seen:
        raise SystemExit(f"weapon profiles without a component: {set(guns) - seen}")
    return intros, out
