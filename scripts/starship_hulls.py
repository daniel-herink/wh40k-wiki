"""starship_hulls.py -- reads the hulls Explorers can buy from the Rogue Trader books: read(rows, book) -> [hull].

fan(rows, book) does the same for the Eldar Character Guide and Fear and Loathing; variants(rows) for the Lunar variants of Battlefleet Koronus.

A hull starts at "Dimensions:"; its name stands in the heading before, or, where the text layer runs two hulls together, at the end of the hull before.
A hull without a full profile stops the build.
"""
import re

BOOKS = {"rt-corerulebook": (195, 197, 8), "rt-intothestorm": (152, 154, 7), "rt-battlefleetkoronus": (21, 31, 21)}      # pages, number of hulls
STATS = ["Speed", "Manoeuvrability", "Detection", "Hull Integrity", "Armour", "Turret Rating", "Space", "SP", "Weapon Capacity"]
TYPES = ["Transport", "Raider", "Frigate", "Light Cruiser", "Cruiser", "Battlecruiser", "Grand Cruiser"]
NAME = r"[A-Za-z][\w’-]*(?: shrike)?-class [A-Za-z -]+?"
RUN_IN = re.compile(rf"(?:^|(?<=[.!?)”\d] )|(?<=Components ))({NAME})(?= Dimensions: ?)", re.I)
SLOT = r"(?:\d (?:Port|Starboard|Prow|Dorsal|Keel)|(?:Port|Starboard|Prow|Dorsal|Keel) \d)"
PROFILE = re.compile(r"Speed: ?(\d+) Manoeuvrability: ?([+–-]\d+) Detection: ?([+–-]\d+) Hull Integrity: ?(\d+) Armour: ?(\d+(?: \(\d+ prow\))?) Turret Rating: ?(\d+) Space: ?(\d+) SP: ?(\d+) "
                     rf"Weapon Capacity: ?({SLOT}(?:, {SLOT})*(?: \(of these slots,[^)]*\))?)\s*(.*)$", re.S)
SIZE = re.compile(r"Dimensions: ?(.+?) Mass: ?(.+?)(?: Crew: ?| (?=[\d,]+ crew))(.+?) (?:Accel: ?)?(\.?\d[\d.]* gravities max\.?(?: sustainable)?(?: acceleration)?\.?)\s*(.*)$", re.S | re.I)
RULE = re.compile(r"(?:^|(?<=[.)!s] ))((?:[A-Z][\w’-]+)(?: (?:[A-Z][\w’-]+|to|of|warship))*): (?=[A-Z])")


def title(h):
    h = re.sub(r"[ -]class\b", "-class", h, flags=re.I).lower()
    return re.sub(r"(?:^|(?<=[ -]))(?!class)[a-z]", lambda m: m[0].upper(), h).replace("Q-Ship", "Q-ship")


def group(h):
    h = h.lower().strip("# ")
    for k, t in (("grand cruiser", "Grand Cruiser"), ("battlecruiser", "Battlecruiser"), ("light cruiser", "Light Cruiser"), ("cruiser", "Cruiser"), ("frigate", "Frigate"), ("raider", "Raider"), ("transport", "Transport")):
        if re.fullmatch(rf"{k}s?(?: hulls)?", h):
            return t


def ordered(rows, book):
    """Battlefleet Koronus p. 25-26: the end of the Dictator stands behind the box on Lunar variants."""
    if book != "rt-battlefleetkoronus":
        return rows
    a = next(i for i, (p, x) in enumerate(rows) if p == 26 and "variants" in x.lower())
    b = next(i for i, (p, x) in enumerate(rows) if p == 26 and x.startswith("Dictator’s communications"))
    c = next(i for i, (p, x) in enumerate(rows) if p == 27)
    return rows[:a] + rows[b:c] + rows[a:b] + rows[c:]


def read(rows, book, intros=None):
    lo, hi, count = BOOKS[book]
    rows = ordered([(p, x) for p, x in rows if lo <= p <= hi], book)
    out, kind, cur, intro, box = [], None, None, {}, False
    for p, x in rows:
        if x.startswith("#"):
            h = x.lstrip("# ").strip()
            box = "variants" in h.lower()
            if group(h):
                kind, cur = group(h), None
            elif "class" in h.lower():
                cur = dict(name=title(h), type=kind, pages=[], text="")
                out.append(cur)
            elif h == "Ship Background":
                break
            else:
                cur = None if box else cur
            continue
        if box:
            continue
        if re.fullmatch(rf"{NAME}", x, re.I):                # caption of a picture
            continue
        if cur is None:
            intro.setdefault(kind, []).append(x)
            continue
        while m := RUN_IN.search(x):
            cur["text"] += " " + x[:m.start()]
            cur["pages"].append(p)
            cur = dict(name=title(m[1]), type=kind, pages=[], text="")
            out.append(cur)
            x = x[m.end():].strip()
        cur["text"] += " " + x
        cur["pages"].append(p)
    if intros is not None:
        intros[book] = {k: v for k, v in intro.items() if k}
    if len(out) != count:
        raise SystemExit(f"{book}: {len(out)} hulls, expected {count}: {[h['name'] for h in out]}")
    for h in out:
        t = h.pop("text").strip()
        a = SIZE.match(t)
        b = PROFILE.search(t)
        if not a or not b:
            raise SystemExit(f"{book}: {h['name']}: {'size' if not a else 'profile'} not read: {t[:160]!r} ... {t[-260:]!r}")
        h["size"] = [y.strip().rstrip(",") for y in a.groups()[:4]]
        h["stats"] = dict(zip(STATS, b.groups()[:9]))
        h["text"] = re.sub(r"\s+", " ", a[5][:len(a[5]) - len(b[0])]).strip()
        rest = re.sub(r"\s+", " ", b[10]).strip()
        at = list(RULE.finditer(rest))
        if rest and (not at or at[0].start()):
            raise SystemExit(f"{book}: {h['name']}: special rules not read: {rest[:160]!r}")
        h["rules"] = [(m[1], rest[m.end():n.start() if n else len(rest)].strip()) for m, n in zip(at, [*at[1:], None])]
    return out


GUIDE, LOATHING, NECRON = "rt-eldar-character-guide", "rt-fear-and-loathing-1-5-2", "rt-necron-character-guide-6-22-17"
FAN = {GUIDE: (75, 78, 11), LOATHING: (107, 118, 21), NECRON: (50, 52, 5)}
SPELT = {"Arconite": "Aconite", "Hellbore": "Hellebore"}                                 # Eldar Character Guide -> the other books
FAN_PROFILE = re.compile(r"Speed: ?(\d+) Man(?:oeuvre|euver): ?([+–-]\d+) Detection: ?([+–-]\d+) Hull Integrity: ?(\d+) Armor: ?(\d+) Turret Rating: ?(\d+) Space: ?(\d+) (?:SP|Ship Points): ?(\d+) "
                         rf"Weapon Capacity: ?({SLOT}(?:, {SLOT})*)\s*(.*)$", re.S)
BARE = ["Sailing on the Solar Winds", "Multiposition", "Grav Tethered", "Self Repair", "Dead Crew"]      # rules printed once for all ships of the race
RACE = lambda p: "Tau" if p < 111 else "Eldar" if p < 116 else "Necron"                  # noqa: E731  Fear and Loathing


def fan(rows, book):
    lo, hi, count = FAN[book]
    out, kind, cur = [], None, None
    for p, x in rows:
        if not lo <= p <= hi:
            continue
        if x.startswith("#"):
            h = x.lstrip("# ").strip()
            if book == NECRON and (m := re.fullmatch(r"(\w+) Class (.+)", h)):      # "Scythe" is the ship of Fear and Loathing
                cur = dict(name=f"{m[1]}-class {m[2]}" if m[1] == "Cairn" else m[1], printed=h, race="Necron", type=None, pages=[], text="")
                out.append(cur)
                continue
            if "COMPONENTS" in h.upper():
                kind = cur = None
            elif group(h):
                kind, cur = group(h), None
            continue
        if book == GUIDE:
            for y in re.split(r" ?-{10,} ?", x):
                y = re.sub(r"(?<=\d) 7[5-8]$", "", y.strip())
                m = re.fullmatch(r"([A-Z][a-z]+) Class ([A-Z][A-Za-z ]+)", y)
                if m and "Hull" not in y:
                    cur = dict(name=f"{SPELT.get(m[1], m[1])}-class {m[2]}", printed=y, race="Eldar", type=None, pages=[], text="")
                    out.append(cur)
                elif re.search(r"Ship Hulls$|Hulls$", y) or y.startswith("Craftworld Ships An Eldar"):
                    cur = None
                elif cur and y:
                    cur["text"] += " " + y
                    cur["pages"].append(p)
        elif book == NECRON:
            if cur:
                cur["text"] += " " + x
                cur["pages"].append(p)
        elif kind:
            if x.isupper() or re.fullmatch(r"[A-Z]+ \([A-Z’']+\)", x):
                cur = dict(name=re.sub(r"[a-z’]+", lambda m: m[0].capitalize(), x.lower()), printed=x, race="Dark Eldar" if x in ("CORSAIR ESCORT", "TORTURE CRUISER") else RACE(p), type=kind, pages=[], text="")
                out.append(cur)
            elif cur:
                cur["text"] += " " + x
                cur["pages"].append(p)
    if len(out) != count:
        raise SystemExit(f"{book}: {len(out)} hulls, expected {count}: {[h['name'] for h in out]}")
    for h in out:
        t, size = h.pop("text").strip(), []
        if book == GUIDE:
            m = re.match(r"Hull: (Frigate|Raider|Light Cruiser|Cruiser) Dimensions: (.+?) Mass: (.+?) Crew: Accel: (.+? Max Sustainable(?: \(Minimum\))?) (.*)$", t, re.S)
            if not m:
                raise SystemExit(f"{book}: {h['name']}: size not read: {t[:200]!r}")
            h["type"], size, t = m[1], [m[2], m[3], "", m[4]], m[5]
        if book == NECRON:
            m = re.match(r"Hull: (Raider|Light Cruiser|Cruiser|Grand Cruiser) \(Equivalent\) Dimensions: ?(.+?) Mass: ?(.+?) Crew: ?(.+?) Accel: ?(.+? Max Sustainable) (.*)$", t, re.S)
            if not m:
                raise SystemExit(f"{book}: {h['name']}: size not read: {t[:200]!r}")
            h["type"], size, t = m[1], [y if re.search(r"\d|GM", y) else "left blank in the book" for y in m.groups()[1:5]], m[6]
        b = FAN_PROFILE.search(t)
        if not b:
            raise SystemExit(f"{book}: {h['name']}: profile not read: {t[-300:]!r}")
        h["size"], h["stats"], h["text"], rest = size, dict(zip(STATS, b.groups()[:9])), t[:b.start()].strip(), b[10].strip()
        h["bare"] = [r for r in BARE if re.search(rf"\b{r}(?!:)", rest)]
        for r in h["bare"]:
            rest = re.sub(rf"\b{r}(?!:)", "", rest).strip()
        at = list(RULE.finditer(rest))
        if rest and (not at or at[0].start()):
            raise SystemExit(f"{book}: {h['name']}: special rules not read: {rest!r}")
        h["rules"] = [(m[1], rest[m.end():n.start() if n else len(rest)].strip()) for m, n in zip(at, [*at[1:], None])]
    return out


def variants(rows):
    """[(name, text)] and the text in front, Battlefleet Koronus p. 26."""
    xs = [x for p, x in rows if p == 26]
    i = next(i for i, x in enumerate(xs) if "variants" in x.lower())
    lead, a, b = xs[i + 1:i + 4]
    ends = [re.search(r" ([A-Za-z-]+-class cruiser)$", x, re.I) for x in (lead, a)]
    if not all(ends) or not b.startswith("The powerful Gothic"):
        raise SystemExit("Lunar variants not read")
    return lead[:ends[0].start()], [(title(ends[0][1]), a[:ends[1].start()]), (title(ends[1][1]), b)]
