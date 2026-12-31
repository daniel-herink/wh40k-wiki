"""vehicle_profile.py -- the labelled fields of a vehicle profile: "Type: Walker Tactical Speed: 8m Cruising Speed: 10kph ...".

parse(text) -> (text in front of the profile, {field: value}). DH2 sets its profiles as figures and is not read here.
"""
import re

NAMES = {"Type": "Type", "Vehicle Type": "Type", "Tactical Speed": "Tactical Speed", "Cruising Speed": "Cruising Speed", "Manoeuvrability": "Manoeuvrability", "Maneuverability": "Manoeuvrability",
         "Structural Integrity": "Structural Integrity", "Size": "Size", "Armour": "Armour", "Armor": "Armour", "Vehicle Traits": "Vehicle Traits", "Traits": "Vehicle Traits", "Crew": "Crew",
         "Carrying Capacity": "Carrying Capacity", "Carry Capacity": "Carrying Capacity", "Renown": "Renown", "Requisition": "Requisition", "Availability": "Availability",
         "Payload Weight": "Payload Weight", "Mounts": "Mounts", "Standard Armament": "Standard Armament",      # flyers of OW Aces and Eagles
         "Weapons": "Weapons", "Options": "Options", "Special Rules": "Special Rules"}
LABEL = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, NAMES), key=len, reverse=True)) + r") ?: ?")
CORE = ["Tactical Speed", "Cruising Speed", "Manoeuvrability", "Structural Integrity", "Size", "Armour"]


def parse(text):
    cuts, seen = [], set()
    for m in LABEL.finditer(text):
        name = NAMES[m[1]]
        if name in seen:                                     # a later "Weapons:" or "Size:" stands inside a rule
            continue
        if not seen and name not in ("Type", "Tactical Speed"):
            continue
        seen.add(name)
        cuts.append((m.start(), m.end(), name))
    if not cuts:
        return text, {}
    ends = [c[0] for c in cuts[1:]] + [len(text)]
    return text[:cuts[0][0]].strip(), {name: text[b:z].strip() for (a, b, name), z in zip(cuts, ends)}


def missing(fields):
    return [k for k in CORE if not fields.get(k)]


# ---------- weapons
MOUNT = re.compile(r"(?i)\b(turret|hull|sponson|pintle|arm|chin|wing|tail|prow|front|co-?axial)[- ]?mount(?:ed)?\b|\b(fixed)\b(?: weapon mounting)?|\b(co-axial)\b")
CREW = re.compile(r"(?i)\b((?:co-)?pilot|gunner|driver|commander|passenger|rider|drone|grot|gun-slave|remote gunner)[-– ]operated\b[- ]?")
CHOICE = re.compile(r"(?i)choose|chosen from|one of two|selected at purchase|select one|following")
FACING = re.compile(r"(?i)^(?:facing:? *|fading, *)(.+)$|^(.+?)[- ]facing$|^((?:front|sides?|rear|left|right)(?: ?/ ?(?:front|sides?|rear|left|right))*)$")
DAMAGE = re.compile(r"(?i)^(?:dam(?:age)? )?(\d*d\d+(?: ?[+–-] ?\d+)?) ?([RIEX])?\*?$")


def stat_brackets(text):
    """[(start, end)] of the brackets that hold the numbers of a weapon; brackets inside them belong to them."""
    out, depth, start = [], 0, 0
    for n, c in enumerate(text):
        if c == "(":
            start = n if not depth else start
            depth += 1
        elif c == ")" and depth:
            depth -= 1
            if not depth and re.search(r"\d+ ?k?m\b|\d*[dD]\d+|Melee|S/[–\d-]", text[start:n]):
                out.append((start, n + 1))
    return out


def cells(inside):
    """"Front Facing; 150m; –/–/6; 1D10+8 X; Pen 5; ..." -> ({column: value}, [what is left for Special])."""
    c, special = {}, []
    inside = re.sub(r"(\d) ?/ ?(\d)", r"\1/\2", re.sub(r" ?/ ?(?=[–\d-])", "/", inside)).replace("−", "–")
    for x in (y.strip() for y in re.split(r"[;,](?![^(\[]*[)\]])", re.sub(r"(?i)^(facing \w+): ?", r"\1; ", inside))):
        x = x.strip(". ")
        if not x:
            continue
        if m := re.fullmatch(r"(?i)pen:? ?(.+)", x):
            k, v = "Pen", m[1]
        elif m := re.fullmatch(r"(?i)(?:clip|mag|shots):? ?(.+)", x):
            k, v = "Clip", m[1]
        elif m := re.fullmatch(r"(?i)(?:reload|rld):? ?(.+)", x) or re.fullmatch(r"(?i)((?:\d+ ?)?(?:full|half))", x):
            k, v = "Reload", re.sub(r"(\d)(?=[FH])", r"\1 ", m[1])
        elif re.fullmatch(r"(?:S|[–\d-]+)/[–\d-]+/[–\d-]*", x):
            k, v = "RoF", x.replace("-", "–")
        elif m := DAMAGE.fullmatch(x):
            k, v = "Damage", re.sub(r" ?([+–-]) ?", r"\1", m[1].lower()) + (f" {m[2].upper()}" if m[2] else "")
        elif m := re.fullmatch(r"(?i)(?:range )?([\d,–-]+ ?(?:km|m|metres)(?: \(\d+ AUs?\))?)", x):
            k, v = "Range", m[1]
        elif re.fullmatch(r"(?i)basic|heavy|pistol|melee|thrown", x):
            k, v = "Class", x.capitalize()
        elif m := FACING.fullmatch(x):
            k, v = "Facing", re.sub(r"(?i)[- ]facing", "", next(y for y in m.groups() if y))
        else:
            special.append(x)
            continue
        if k in c and k == "Facing":
            c[k] += ", " + v
        elif k in c:
            special.append(x)
        else:
            c[k] = v
    return c, special


def weapons(text):
    """(rows, left over text). A row: Weapon, Mounting, Facing, ... and "choice": the words that offer a choice, or None."""
    rows, rest, at, lead, fresh = [], [], 0, None, False     # fresh: no weapon yet since the words that offer a choice
    for a, z in stat_brackets(text):
        before = text[at:a].strip(" ,;.•")
        at = z
        parts = [y.strip(" ,;.•") for y in re.split(r"(?<=:)\s|(?<=[.)]) (?=[A-Z\d])|•", before) if y.strip(" ,;.•")]
        name = parts[-1] if parts else ""
        for y in parts[:-1]:
            if CHOICE.search(y):
                lead, fresh = y.rstrip(": "), True
            else:
                rest.append(y)
                lead = lead if fresh else None
        fresh = False
        joined = re.match(r"(?i)^(or|and|with)\s+", name)
        name = re.sub(r"(?i)^(?:or|and|with)\s+(?:an?\s+)?", "", name)
        c, special = cells(text[a + 1:z - 1])
        if re.search(r"\b(?:may|can|has|have|increases)\b", name) and (m := re.search(r"^.*\b(?:an?|two|single)\s+(.+)$", name)):      # a sentence that ends in the weapon
            rest.append(name)
            name = m[1]
        mounts = [next(y for y in m.groups() if y) for m in MOUNT.finditer(name)] or [next(y for y in m.groups() if y) for m in MOUNT.finditer(lead or "")]
        crew = [m[1] for m in CREW.finditer(name)] or [m[1] for m in CREW.finditer(lead or "")]
        short = re.sub(r"\s+", " ", CREW.sub("", MOUNT.sub("", name))).strip(" ,:-–")
        short = re.sub(r"(?i)^(?:\d+(?:–\d+)?|one|two|three|four|six)\s+", "", short)
        short = re.sub(r"(?i)^(?:forward|on an?|one)\s+| on an?$", "", short)
        if joined and joined[1].lower() == "or" and rows and not lead and not rows[-1]["choice"]:
            rows[-1]["choice"] = "or"                        # the first of "X or Y"
        rows.append({"Weapon": short[:1].upper() + short[1:], "Mounting": ", ".join([m.capitalize() for m in mounts] + [f"{x.capitalize()}-operated" for x in crew]), **c,
                     "Special": ", ".join(special), "choice": lead or ("or" if joined and joined[1].lower() == "or" else None)})
    tail = text[at:].strip(" ,;.•")
    return rows, rest + ([tail] if tail else [])
