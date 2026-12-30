"""vehicle_rules.py -- the tables of the rules for driving, vehicle combat, critical damage and repair, for build_vehicle_pages.py.

In the text of the books the numbers of these tables stand apart from their rows. Every table is given here by the first words of its rows;
each has to be found exactly once and in this order, or the build stops.
"""
import re

CRIT = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10+"]
WEAPON = ["A strong concussive hit", "A glancing blow", "The hit frazzles", "With the sound of grinding", "The gun’s ammo-hopper or power control system is", "The weapon’s targeting systems", "The gun’s ammo-hopper or power control systems are",
          "The weapon explodes", "As above, except", "The force of the attack"]
MOTIVE = ["A savage blow", "The vehicle is knocked violently", "One of the vehicle’s tracks", "The vehicle’s fuel or drive", "The driver finds", "The hit tears off", "The small internal explosion", "The vehicle’s motive systems are ripped",
          "The vehicle’s power systems or fuel tanks", "The hit smashes the vehicle’s drive shaft"]
TURRET = ["A strong concussive hit", "A heavy blow knocks the turret", "The hit frazzles", "With the sound of grinding", "The turret", "The turret’s targeting systems", "The hit tears through the turret", "Several areas of the turret", "As above, except",
          "A colossal explosion"]
HULL = ["The vehicle jolts", "An internal gas line", "A jarring blow", "Some electrical cabling", "Several hull plates", "A small explosion", "The hit tears through", "As (?:per the effect directly )?above, but", "A short, sharp explosion", "The vehicle’s ammo supply"]
ROLLS = ["1–2", "3", "4", "5", "6", "7", "8–9", "10+"]
CHART = ["Jarring Blow", "Staggered", "Weapon Destroyed", "Drive Damaged", "Penetrating Hit", "Fire ?:", "Destroyed ?:", "Explodes"]

# book, printed number, title, page, first words of the table, first words behind it (None: the next heading), column heads, labels, rows
TABLES = [
    ("rt-intothestorm", "5–2", "Vehicle Critical Hit Chart", 179, "Table 5-2", "a Critical Hit. Future damage", ("Roll", "Result"), ROLLS, CHART),
    ("dw-ritesofbattle", "4–2", "Vehicle Critical Hit Chart", 171, "Table 4– 2", None, ("Roll", "Result"), ROLLS, CHART),
    ("ow-core-rulebook", "8–25", "Weapon Critical Hit Chart", 277, "Table 8–25", None, ("Critical Damage", "Critical effect"), CRIT, WEAPON),
    ("ow-core-rulebook", "8–26", "Motive Systems Critical Hit Chart", 278, "Table 8–26", "The player then rolls 1d5", ("Critical Damage", "Critical effect"), CRIT, MOTIVE),
    ("ow-core-rulebook", "8–27", "Turret Critical Hit Chart", 279, "Table 8–27", "on their Facing.", ("Critical Damage", "Critical effect"), CRIT, TURRET),
    ("ow-core-rulebook", "8–28", "Hull Critical Hit Chart", 280, "Table 8–28", None, ("Critical Damage", "Critical effect"), CRIT, HULL),
    ("dh2-core-rulebook", "7–31", "Weapon Critical Hit Effects", 257, "### Table 7–31", None, ("Critical damage", "Critical effect"), CRIT, WEAPON),
    ("dh2-core-rulebook", "7–32", "Motive Systems Critical Hit Effects", 258, "### Table 7–32", None, ("Critical damage", "Critical effect"), CRIT, MOTIVE),
    ("dh2-core-rulebook", "7–33", "Turret Critical Hit Effects", 259, "### Table 7–33", None, ("Critical damage", "Critical effect"), CRIT, TURRET),
    ("dh2-core-rulebook", "7–34", "Hull Critical Hit Effects", 260, "### Table 7–34", None, ("Critical damage", "Critical effect"), CRIT, HULL),
]


def table(rows, spec):
    """-> (markdown lines, indices of the paragraphs used)"""
    book, number, title, page, start, end, head, labels, firsts = spec
    a = next(i for i, (p, x) in enumerate(rows) if p == page and x.startswith(start))
    z = next(i for i in range(a + 1, len(rows)) if (rows[i][1].startswith(end) if end else rows[i][1].startswith("#")))
    text = " ".join(x for _, x in rows[a + 1:z] if not re.fullmatch(r"[\d–+ -]+", x))
    at, pos = [], 0
    for f in firsts:
        m = re.search(rf"(?:^|(?<=[.!?)…] )|(?<= ))(?:\d+ )?{f}", text[pos:])
        if not m:
            raise SystemExit(f"Table {number} ({book}): row {f!r} not found")
        at.append(pos + m.start())
        pos += m.end()
    out = [f"| {head[0]} | {head[1]} |", "|---|---|"]
    for label, i, j in zip(labels, at, at[1:] + [len(text)]):
        x = re.sub(r"^\d+ (?=[A-Z])", "", text[i:j].strip())
        x = re.sub(r" \d+$", "", x)
        if label.isdigit():                                  # the row's number printed in the middle of its text
            x = re.sub(rf"(?<=[a-z]) {label} (?=(?:for 1 Round|the |Damage |may only|vehicle|Weapons|Systems|condition|a minor|262|weapon|Stunned|now jammed|crew |than |more |crewmember |Fatigue|suffers|gains|Weapon |portions|otherwise|of the crew|1d10))", " ", x)
        out.append(f"| {label} | {re.sub(r'(?<=[a-z]):(?=[A-Z])', ': ', x)} |")
    if len(out) != len(labels) + 2:
        raise SystemExit(f"Table {number} ({book}): {len(out) - 2} rows")
    return out, range(a, z)


# ---------- small tables: every cell is checked against the letters of its page
TERRAIN = ("Modifier", "Terrain")
SMALL = [
    ("rt-intothestorm", "5–1", "Difficult Terrain and Other Hazards", 173, TERRAIN, [
        ("+0", "Clear, paved roadway."), ("–5", "Rough gravel roadway, cleared dry field."),
        ("–10", "Deep mud or standing water less than 20 cm deep, drifting sand, dense undergrowth and brush (most wheeled vehicles are|unable to pass through this terrain at all, although military vehicles with tires and most treaded vehicles can do so)."),
        ("–15", "Flowing water approximately 1 metre deep, rocky and unstable terrain, thick forests or ruined cityscapes. (The above restrictions apply. In addition, failing a Drive Test by four or more degrees results in the vehicle becoming bogged down and stuck, and must be pried free before continuing).")]),
    ("dw-ritesofbattle", "4–1", "Difficult Terrain and Other Hazards", 167, TERRAIN, [
        ("+0", "Clear, paved roadway."), ("–5", "Rough gravel roadway, cleared dry field."),
        ("–10", "Deep mud or standing water less than 20 cm deep, drifting sand, dense undergrowth and brush (most wheeled vehicles are unable to pass through this terrain at all, although military vehicles with tires and most treaded vehicles are equipped to do so)."),
        ("–15", "Flowing water approximately 1 metre deep, rocky and unstable terrain, thick forests or ruined cityscapes. (The above restrictions apply. In addition, failing a Drive Test by four or more degrees results in the vehicle becoming bogged down and stuck, and it must be pried free before continuing).")]),
    ("ow-core-rulebook", "8–23", "Difficult Terrain and Other Hazards", 273, TERRAIN, [
        ("+0", "Clear, open ground, paved roadway."), ("–5", "Rough graven road, cleared dry field."), ("–10", "Deep mud or standing water less than 20 cm deep, drifting sand, dense undergrowth and brush."),
        ("–15", "Flowing water approximately 1 metre deep, rocky and unstable terrain, thick forests or ruined cityscapes (in addition, failing an Operate Test by four or more degrees results in the vehicle becoming bogged down and stuck, and it must be pried free before continuing).")]),
    ("ow-core-rulebook", "8–24", "Vehicle Hit Locations", 276, ("Roll", "Location"), [("01–20", "Motive|Systems"), ("21–60", "Hull"), ("61–80", "Weapon"), ("81–00", "Turret")]),
    ("ow-core-rulebook", "8–29", "Out of Control Direction", 281, ("Roll", "Direction"), [("1–2", "45 degrees to the vehicle’s left."), ("3", "Straight ahead."), ("4–5", "45 degrees to the vehicle’s right.")]),
    ("ow-core-rulebook", "8–30", "Repair Location and Conditions", 282, ("Repair Test difficulty", "Example"), [
        ("Easy +30", "Pristine Adeptus Mechanicus Forge World.|Well-stocked fortress or voidship repair facility."), ("Routine +20", "Field base or encampment with ample supplies.|Hive World with significant manufacturing capabilities."),
        ("Ordinary +10", "Well behind the front lines and free from artillery/air strike concerns. Field base or encampment with basic repair supplies. Hive World with standard manufacturing capabilities."),
        ("Challenging +0", "Required (but not excessive) tools and supplies.|Calm conditions away from the enemy or adverse weather."),
        ("Difficult –10", "Rudimentary or faulty repair equipment/tools. Close to the front lines/constant danger of incoming enemy fire. Abandoned or run-down Adeptus Mechanicus Forge World. In the open without access to a proper repair facility or a field base. Disruptive inclement weather."),
        ("Hard –20", "Ruined Adeptus Mechanicus Forge World. Monsoonal storms, blizzards or sandstorms. Pervasive and endless insect swarms. Under artillery or air bombardment. Local area contains primitive cultures incapable of supplying the required materiels for repairs."),
        ("Very Hard –30", "A featureless sun-scorched desert/endless ice sheet. Dense (and possibly carnivorous) jungle. Poorly supplied field base or encampment. In the thick of an ongoing battle. Under orbital bombardment. Behind enemy lines.")]),
    ("ow-core-rulebook", "8–32", "Vehicle Fire", 285, ("D10", "Effect"), [("1–9", "Roll again at the end of next Round."), ("10", "Something explosive catches fire and the vehicle suffers 8 Critical Damage (ignoring Armour).")]),
    ("dh2-core-rulebook", "7–27", "Difficult Terrain and Other Hazards", 252, TERRAIN, [
        ("+0", "Clear, open ground, paved roadway."), ("–5", "Rough graven road, cleared dry field."), ("–10", "Deep mud or standing water less than 20 cm deep,|drifting sand, dense undergrowth and brush."),
        ("–15", "Flowing water approximately 1 metre deep, rocky and unstable terrain, thick forests or ruined cityscapes. Failing an Operate test in such terrain by four or more degrees results in the vehicle becoming bogged down and stuck, and it must be pried free before continuing.")]),
    ("dh2-core-rulebook", "7–28", "Vehicle Combat Actions", 253, ("Action", "Type", "Subtypes", "Description"), [
        ("Evasive Manoeuvring", "Full", "Concentration, Movement", "Move Tactical Speed, enemies suffer –10 penalty to hit vehicle per DoS|for next round."),
        ("Floor It!", "Full", "Concentration, Movement", "Move double Tactical Speed plus an additional 5m per DoS, enemies get|–20 to shoot at vehicle for next round."),
        ("Hit & Run", "Full", "Attack, Melee, Movement", "Move Tactical Speed and attack with –10 bonus to WS. Then, move|Tactical Speed again."),
        ("Jink", "Reaction", "Movement", "Avoid incoming attack with penalty equal to vehicle's Size modifier."), ("Ram!", "Full", "Attack, Melee, Movement", "Must move at least Tactical Speed, deal damage equal to AP + 1d10."),
        ("Rearing Strike", "Half", "Attack, Concentration,|Movement", "Rider makes Hard (–20) Survival test with bonus equal to steed's WS/|BS to allow steed to inflict hit with its weapon."),
        ("Tactical Manoeuvring", "Varies", "Movement", "Move Tactical Speed (Half) or twice Tactical Speed (Full), and turn 90°.")]),
    ("dh2-core-rulebook", "7–29", "Vehicle Hit Locations", 255, ("D100", "Location"), [("01–20", "Motive|Systems"), ("21–60", "Hull"), ("61–80", "Weapon"), ("81–100", "Turret")]),
    ("dh2-core-rulebook", "7–30", "Out of Control Direction", 256, ("D10", "Direction"), [("1–4", "45° to the vehicle’s left."), ("5–6", "Straight ahead."), ("7–10", "45° to the vehicle’s right.")]),
    ("dh2-core-rulebook", "7–35", "Repair Location and Conditions", 261, ("Repair test modifier", "Example"), [
        ("+30", "Revered and ancient forge world.|Well-stocked repair facility."), ("+20", "Field base with ample supplies.|Hive world of superior manufacturing prowess."),
        ("+10", "Area free from any enemy fire.|Field encampment with basic repair supplies. Hive world of standard manufacturing prowess."), ("+0", "Required tools and supplies.|Calm weather or away from the enemy fire."),
        ("–10", "Rudimentary or faulty repair equipment/tools. Close to active battlefields or uprisings. Abandoned or run-down forge world. In the open without access to proper facilities. Disruptive, inclement weather."),
        ("–20", "Ruined forge world. Monsoonal storms, blizzards or sandstorms. Pervasive and endless insect swarms. Under artillery or air bombardment. Primitive locale lacking industrial base."),
        ("–30", "A blistering desert or endless ice sheet. Dense (and possibly carnivorous) jungle. Poorly-supplied field base or encampment. In the thick of an ongoing battle. Under orbital bombardment. Trapped in a cult-dominated region.")]),
    ("dh2-core-rulebook", "7–37", "Vehicle Fire", 264, ("D10", "Effect"), [("1–9", "Roll again at the end of next round."), ("10", "Something explosive ignites, and the vehicle suffers 8 Critical damage to the Hull (ignoring Armour).")]),
]
TIMES = [("ow-core-rulebook", "8–31", 283), ("dh2-core-rulebook", "7–36", 262)]
TIME_ROW = re.compile(r"((?:Up to|Over) [\w ]+?)\. (–\d+ \w+)\.? (\+\d+ \w+)\.?")
LOCATIONS = {"ow-core-rulebook": (276, ["These could be tracks", "The attack has hit the vehicle’s main hull", "The attack has hit one of the weapons", "The attack has hit the vehicle’s turret"]),
             "dh2-core-rulebook": (255, ["These could be tracks", "The attack has hit the vehicle’s main hull", "The attack has hit one of the weapons", "The attack has hit the vehicle’s turret"])}

# which pages; paragraphs left out (page, first words); paragraphs moved: (page, first words, page, first words of the one it goes behind)
BOOKS = [
    ("rt-intothestorm", [(171, 180)], [(171, "“"), (173, "Types of Terrain"), (173, "Flowing water"), (180, "SAMPLE VEHICLES"), (180, "The following pages contain"), (171, "Chapter V:")], [(180, "Non-combat damage", 179, "Repairing vehicles also restores")]),
    ("dw-ritesofbattle", [(165, 172)], [(167, "Types of Terrain"), (167, "Flowing water"), (171, "DROP POD"), (171, "While the Imperial Guard"), (172, "The landings are"), (172, "Weapons"), (172, "Storm bolter")],
     [(165, "There are a wide range", 165, "This chapter provides"), (168, "The basic move can be modified", 168, "Aerial combat is handled")]),
    ("bc-tome-of-blood", [(48, 49)], [(49, "New Traits for Mounts"), (49, "Many bikes and beasts"), (49, "• Jetbike")], []),
    # what it says in the words of the Tome of Blood is left out
    ("bc-tome-of-excess", [(45, 46)], [(45, "Evasive Riding"), (45, "Type: Full Action"), (45, "Hit & Run"), (45, "Combat"), (45, "Mounted Riders take"), (45, "Attacking a Mounted Rider"), (45, "Successful hits against"),
                                       (46, "New Traits for Mounts"), (46, "Many beasts have"), (46, "• Loyal"), (46, "Creating New Mounts"), (46, "Players and GMs can")], []),
    ("ow-core-rulebook", [(211, 213), (273, 287)], [(273, "Modifier Types of"), (273, "Deep mud"), (273, "Flowing water"), (276, "Roll Location"), (276, "Motive 01-20"), (276, "61-80"), (276, "81-00"), (281, "Roll Direction"), (282, "Repair Test Difficulty Ex"),
      (282, "Pristine Adeptus"), (282, "Field base or"), (282, "Well behind"), (282, "Ordinary +10"), (282, "Required (but"), (282, "Calm conditions"), (282, "Rudimentary or"), (282, "Difficult –10"), (282, "Ruined Adeptus"), (282, "Hard –20"), (282, "A featureless"),
      (282, "Very Hard –30"), (283, "Degrees of Failure"), (283, "Repair Time Required"), (283, "Degrees of Success (each")],
     [(274, "HIGH SPEED CHASES", 274, "Type: Half Action/Full Action"), (283, "Repair Success & Failure Time", 283, "Another important element")]),
    ("dh2-core-rulebook", [(186, 188), (251, 264)], [(252, "MODIFIER TYPES"), (252, "+0 Clear"), (252, "–5 Rough"), (252, "Deep mud"), (252, "Flowing water"), (253, "ACTION TYPE"), (253, "Move Tactical Speed, enem"), (253, "Move double"), (253, "Move Tactical Speed and"),
      (253, "Jink Reaction"), (253, "Ram! Full"), (253, "Attack, Concentration, Rider"), (253, "Tactical Manoeuvring Varies"), (255, "D100 ROLL"), (255, "Motive 01"), (255, "61–80"), (255, "81–100"), (256, "D10 ROLL"), (256, "1–4 45"), (256, "5–6 Str"), (256, "7–10 45"),
      (261, "REPAIR TEST MODIFIER"), (261, "Revered and"), (261, "Field base with"), (261, "Area free"), (261, "Required tools"), (261, "Rudimentary or"), (261, "Ruined forge"), (261, "A blistering"), (262, "DEGREES OF SUCCESS"), (264, "D10 ROLL"), (264, "1-9 Roll"), (264, "10 Something")], []),
    ("dh2-enemies-without", [(55, 55)], [], []),
]
START = {("ow-core-rulebook", 213): "VEHICLE TRAITS", ("dh2-core-rulebook", 188): "vehicle traits"}      # the first block of pages ends here: the traits have a page of their own
BEGIN = {"dh2-core-rulebook": [(186, "vehicles and mounts"), (251, "vehicle combat")], "dh2-enemies-without": [(55, "aircraft in dark heresy")], "bc-tome-of-excess": [(45, "living mounts")]}
INLINE = ["REPAIRING VEHICLES", "WEAPONS, WEAPON MOUNTING, AND FIRING ARCS", "OUT OF CONTROL (WHEELED & TRACKED VEHICLES)", "CRASHING (SKIMMERS)", "FALLING OVER (WALKERS)", "VEHICLES ON FIRE", "CREW INSIDE A FLAMING VEHICLE", "FLAMING CREW INSIDE VEHICLE",
          "WeaPons, WeaPon mounting, and firing arCs", "out of Control, Crashing, and falling over"]
DIAGRAM = re.compile(r"(?i)^#* ?(?:diagram \d.*|(?:front|left|right|rear)(?: (?:front|left|right|rear))*|\+?[–-]?\d+[+]?|\d+ ?[–-] ?\d+|•.* • .* •)$")
squeeze = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())                                                         # noqa: E731


def heading(x):
    x = x.lstrip("# ").strip().rstrip(":").lower().title().replace("’S", "’s").replace("'S", "'s")
    x = re.sub(r"(?<!^)\b(And|Of|Or|In|A|The|To|By|His|On|Vs)\b", lambda m: m[0].lower(), x)
    x = re.sub(r"^Chapter \w+: ", "", x)
    return {"Flying An Aircraft": "Flying an Aircraft", "Aerial Manoeuvre: Lock on": "Aerial Manoeuvre: Lock On", "Vehicles on Fire": "Vehicles on Fire", "Tacticaland Cruising Speed": "Tactical and Cruising Speed", "Attacking Inaerial Combat": "Attacking in Aerial Combat", "Vehicleacquisition": "Vehicle Acquisition"}.get(x, x).replace("&", "and")


INTRO = ("Rules for driving, vehicle combat, damage and repair in each game line. The traits in the profiles: [Vehicle traits](vehicle-traits.md). The vehicles: [Vehicles](../vehicles/vehicles.md). "
         "Bikes and riding animals: [Mounts and mounted combat](mounts-and-mounted-combat.md) (BC, OW).")
INTRO_MOUNTS = ("Rules for riding bikes and living mounts, and for making new ones. In Dark Heresy (2nd ed.) living steeds follow the rules for vehicles: see [Movement and Living Steeds](driving-and-vehicle-combat.md#movement-and-living-steeds-dh2) "
                "and [Rearing Strike](driving-and-vehicle-combat.md#rearing-strike-dh2).")
MOUNT_BOOKS = ("bc-tome-of-blood", "bc-tome-of-excess")      # riding: vehicle-rules/mounts-and-mounted-combat.md


def rules_page(load, lines, short, cite, mounts=False):
    """-> (body lines, sources). load(book) = [(page, paragraph)]"""
    out, sources = [INTRO_MOUNTS if mounts else INTRO, ""], []
    for book, spans, leave, move in BOOKS:
        if (book in MOUNT_BOOKS) != mounts:
            continue
        rows = [(p, y) for p, x in mend(book, load(book)) for y in split(x)]
        line = book.split("-")[0]
        charts, used = [], set()
        for spec in TABLES:
            if spec[0] == book:
                t, r = table(rows, spec)
                charts.append((spec[1], spec[2], t))
                used |= set(r)
        for b, number, title, page, head, body in SMALL:
            if b == book:
                text = squeeze(" ".join(x for p, x in load(book) if p == page))
                for row in body:
                    for c in row[1:]:
                        for part in c.split("|"):
                            if squeeze(part) not in text:
                                raise SystemExit(f"Table {number} ({book}): not in the text: {part!r}")
                body = [[c.replace("|", " ") for c in row] for row in body]
                if title == "Vehicle Hit Locations":
                    q, firsts = LOCATIONS[book]
                    head = (*head, "Description")
                    for row, f in zip(body, firsts):
                        i = next(i for i, (p, x) in enumerate(rows) if p == q and x.startswith(f))
                        used.add(i)
                        row.append(re.sub(r" (?:21-60|21–60) Hull(?= )", "", rows[i][1]))
                charts.append((number, title, ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in body]))
        for b, number, page in TIMES:
            if b == book:
                hits = [(i, m) for i, (p, x) in enumerate(rows) if p == page for m in TIME_ROW.finditer(x)]
                if len(hits) != 9:
                    raise SystemExit(f"Table {number}: {len(hits)} rows")
                used |= {i for i, _ in hits}
                charts.append((number, "Repair Success and Failure Time Modifiers", ["| Repair time required | Each additional degree of success | Each additional degree of failure |", "|---|---|---|"] + [f"| {m[1]} | {m[2]} | {m[3]} |" for _, m in hits]))
        keep = []
        for a, z in spans:
            begin = next((w for p, w in BEGIN.get(book, []) if p == a), None)
            part = [(i, p, x) for i, (p, x) in enumerate(rows) if a <= p <= z]
            if begin:
                part = part[next(n for n, (_, p, x) in enumerate(part) if x.startswith("#") and x.lstrip("# ").lower() == begin):]
            stop = START.get((book, z))
            if stop:
                part = part[:next(n for n, (_, p, x) in enumerate(part) if p == z and x.startswith("#") and x.lstrip("# ").lower() == stop.lower())]
            keep += part
        left = {k: 0 for k in leave}
        rest = []
        for i, p, x in keep:
            hit = [k for k in leave if k[0] == p and x.lstrip("# ").startswith(k[1])]
            for k in hit:
                left[k] += 1
            garbled = book == "rt-intothestorm" and (p == 176 and (x.startswith("### r ir") or garble and not x.startswith("#")))
            garble = garbled
            if i in used or hit or garbled or DIAGRAM.match(x) or x.startswith(("“", "–", "−")) and len(x) < 400 or re.match(r"(?i)#* ?Table \d", x):
                continue
            rest.append((p, x))
        for k, n in left.items():
            if n == 0 and not any(i in used and p == k[0] and x.lstrip("# ").startswith(k[1]) for i, p, x in keep):
                raise SystemExit(f"{book} p. {k[0]}: nothing starts with {k[1]!r}")
        for p, a, q, b in move:
            i = next(n for n, (r, x) in enumerate(rest) if r == p and x.lstrip("# ").startswith(a))
            one = rest.pop(i)
            j = next(n for n, (r, x) in enumerate(rest) if r == q and x.lstrip("# ").startswith(b))
            rest.insert(j + 1, one)
        if f"## {lines[line]}" not in out:
            out += [f"## {lines[line]}", ""]
        text = []
        for p, x in rest + [(0, "#### end")]:
            if x.startswith("#"):
                if not text and out[-1] == "" and out[-2].startswith("#### ") and x.startswith("## "):      # a heading printed twice, once without text
                    del out[-2:]
                for y in joined(text):
                    out += [*fields(y), ""]
                text = []
                if p:
                    out += [("###" if x.startswith("## ") else "####") + f" {heading(x)} ({short[line]})", ""]
            else:
                text.append(x)
        charts.sort(key=lambda c: [int(n) for n in c[0].split("–")])
        ids = {n: re.sub(r"[^\w\- ]", "", f"{title} (Table {n.replace('–', '-')})".lower()).replace(" ", "-") for n, title, _ in charts}
        first = max(i for i, x in enumerate(out) if x == f"## {lines[line]}")
        for i in range(first, len(out)):
            if not out[i].startswith("#"):
                out[i] = re.sub(r"\bTable (\d+) ?[–-] ?(\d+)(: ?(?:Vehicle Hit Locations|Out of Control Direction|Repair Success & Failure Time Modifiers))?", lambda m: f"[Table {m[1]}–{m[2]}](#{ids[f'{m[1]}–{m[2]}']})" if f"{m[1]}–{m[2]}" in ids else m[0], out[i])
        if charts:
            out += [f"### Tables ({short[line]})", ""]
        for n, title, t in charts:
            out += [f"#### {title} (Table {n.replace('–', '-')})", "", *t, ""]
        out += [cite(book, line, ", ".join(f"{a}–{z}" if z > a else str(a) for a, z in spans)), ""]
        sources += [f"{line}/{book} p{p}" for a, z in spans for p in range(a, z + 1)]
    return out, sources


def mend(book, rows):
    """RT Into the Storm p. 171: words of two paragraphs stand apart from them, and the kinds of vehicles come before their heading."""
    if book == "dh2-enemies-without":                        # a section of its own; the trait has its text on the page of the traits
        flyer = [i for i, (p, x) in enumerate(rows) if p == 55 and x.startswith(("New Vehicle Trait: Flyer", "• Flyers must move"))]
        if len(flyer) != 2:
            raise SystemExit(f"{book} p. 55: the Flyer trait has {len(flyer)} paragraphs")
        rows = [(p, "The new vehicle trait for aircraft: [Flyer](vehicle-traits.md#flyer-dh2)." if i == flyer[0] else x) for i, (p, x) in enumerate(rows) if i != flyer[1]]
        return [(p, x.replace("#### Aircraft in", "## Aircraft in")) for p, x in rows]
    if book == "bc-tome-of-excess":
        i = next(i for i, (p, x) in enumerate(rows) if p == 45 and x.startswith("A rider has special Movement Actions"))
        return rows[:i] + [(45, "_The special Actions Evasive Riding and Hit & Run, combat, attacks on a mounted rider and the creation of new mounts are as under Mounted Riders above; the traits are on [Vehicle Traits](vehicle-traits.md)._")] + rows[i + 1:]
    if book != "rt-intothestorm":
        return rows
    page = [x for p, x in rows if p == 171]

    def take(start):
        hit = [x for x in page if x.startswith(start)]
        if len(hit) != 1:
            raise SystemExit(f"{book} p. 171: {start!r} found {len(hit)} times")
        page.remove(hit[0])
        return hit[0]
    ground, walkers = take("Ground vehicles commonly"), take("Walkers are a subtype")
    for x in ("cheap. In the", "on two", "terrain that would", "be", "."):
        page.remove(x)
    for a, b in (("easy to manufacture, and Imperium", "easy to manufacture, and cheap. In the Imperium"), ("that rely or more", "that rely on two or more")):
        if (ground + walkers).count(a) != 1:
            raise SystemExit(f"{book} p. 171: {a!r}")
        ground, walkers = ground.replace(a, b), walkers.replace(a, b)
    walkers += " terrain that would be " + take("impassable to anything")
    kinds = [ground, walkers, take("Skimmer or hover"), take("Flyers are aircraft"), take("Spacecraft come in") + "."]
    first = next(i for i, (p, _) in enumerate(rows) if p == 171)
    return rows[:first] + [(171, x) for x in page + kinds] + [r for r in rows[first:] if r[0] != 171]


def split(x):
    """Headings printed inside a paragraph get a line of their own."""
    if x.startswith("#"):
        return [x]
    x = re.sub(r" ?TABLE 8-32: VEHICLE FIRE$", "", x)
    x = re.sub(r"^D10 Result Effect 1-9 Roll again.*?\(ignoring Armour\)\. ", "", x)
    for h in INLINE:
        x = re.sub(rf"(?:^|(?<=[.:?!)] )){re.escape(h)}(?= |$)", f"\n#### {h}\n", x)
    return [y.strip() for y in x.split("\n") if y.strip()]


def joined(xs):
    out = []
    for x in xs:
        if out and not x.startswith("•") and (re.search(r"Table 8-31:$", out[-1]) or not re.search(r"[.!?:…)”]$", out[-1]) or re.match(r"[a-z(]", x)):
            out[-1] += " " + x
        else:
            out.append(x)
    return out


def fields(x):
    sub = r"(?:Attack|Concentration|Melee|Movement)"
    if m := re.match(rf"Type: (.+?) Subtypes?: ({sub}(?:, {sub})*) (.*)$", x, re.S):
        return [f"**Type:** {m[1]}", "", f"**Subtype:** {m[2]}", "", m[3]]
    if x.startswith("Skill Requirements:"):
        return re.sub(r" ?\b(Skill Requirements|Repair Difficulty|Repair Time):", r"\n\n**\1:**", x).strip().split("\n")
    return [x]
