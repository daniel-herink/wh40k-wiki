"""creature_profile.py -- split the profile paragraph of the older game lines into fields and special rules.

parse(text) -> (fields, rules, notes, rest)
  fields  {label: text}, labels unified (Move/Speed -> Movement, Weapon -> Weapons)
  rules   [(name, text)] special rules explained inside the profile
  notes   ["Includes Strength Bonus."] footnotes without a name
  rest    text in front of the first field; should be empty
The extraction puts the raised daggers on wrong places ("Fear 1, Find †††† the Flesh"), so they are only used to recognise the
start of a rule and then dropped: a rule is found again by its name.
"""
import re

SAME = {"Other Skills": "Skills", "Psychic Disciplines": "Disciplines", "Psy Powers": "Psychic Powers", "Tactical Speed": "Movement", "Traits and Gifts": "Traits", "Total Armour": "Armour", "Move": "Movement", "Speed": "Movement", "Weapon": "Weapons", "Amour": "Armour", "Armour (Machine)": "Armour", "Equipment": "Gear", "Pyschic Techniques": "Psychic Techniques", "Important Skills": "Skills"}
LABELS = ["Mastered Skills", "Other Skills", "Paragon Talents", "Influence", "Psychic Disciplines", "Profit Factor", "Psy Powers", "Mutations and Malignancies", "Gifts of the Gods", "Crew", "Passenger Capacity", "Tactical Speed", "Traits and Gifts", "Availability", "Total Armour", "Psychic Powers", "Psy Rating", "Corruption Points", "Insanity Points", "Movement", "Move", "Speed", "Wounds", "Armour", "Amour", "Total TB", "Skills", "Talents", "Traits", "Mutations", "Malignancies",
          "Disorders", "Weapons", "Weapon", "Gear", "Threat Rating", "Retinue", "Distinctions", "Loyalty", "Fate Points", "Infamy Points", "Cybernetics", "Magnitude", "Implants", "Disciplines", "Psychic Techniques", "Pyschic Techniques", "Equipment", "Important Skills", "Demeanours"]
BARE = ["Networked Machine Intelligence", "Stealth Field Generator", "Daemonic Presence", "Horde", "Biomorphs", "Mob Rule"]           # rules printed without a dagger
MARK = r"(?:†+ ?)"
FIELD = re.compile(rf"(?:^|(?<=\s))(?<!following ){MARK}*(?P<label>{'|'.join(LABELS)})(?: \((?:(?P<extra>Psy Rating \d+(?:; \w+)?|Telepathy|Primitive)|Machine)\))? ?: ?"
                   rf"|(?:^|(?<=\s)){MARK}+(?P<rule>(?!(?:{'|'.join(LABELS)}) ?:)[A-Z‘][^:†.;()]{{2,45}}): "
                   rf"|(?:^|(?<=[.)] )){MARK}*(?P<bare>{'|'.join(BARE)}): ")
NOTE = re.compile(r"†+ ?(Includes? Strength (?:and Augmetic )?Bonus(?: for active mode)?|See page [^.]*)\.?")


def clean(x):
    x = re.sub(r"\s*†+\s*", " ", x)
    return re.sub(r"\s+([,.;)])", r"\1", re.sub(r"\s+", " ", x)).strip()


def parse(text, loose=False):
    """loose: Black Crusade and Only War, where rules have no dagger and footnotes no name."""
    notes = []

    def note(m):
        notes.append(m[1] + ".")
        return " "
    text = re.sub(r"[‡¥]", "†", text)                       # second and third footnote signs
    text = NOTE.sub(note, text)
    if loose == "dw":                                        # "*Name: ...", "Special Rules Name: ...", "Special† New Trait"
        text = re.sub(r"\*+(?=[A-Z])", "† ", text)
        text = re.sub(r"(?<!† )\bSpecial Rules:? (?=[A-Z“])", "† ", text)
    text = re.sub(r" ?†+ ?New Trait, see sidebar on page ?\d+\.", "", text)       # the trait links to its page
    text = re.sub(r"Gifts of the Gods \(([^()]*)\): ", r"Gifts of the Gods: \1. ", text)
    if loose:
        text = re.sub(r"\b(Talents|Skills|Traits): \1:", r"\1:", text)
        if m := re.search(r"† ?((?:The|This|Note|Strength) [^†]*)$", text):
            notes.append(clean(m[1]))
            text = text[:m.start()]
        names = "|".join(LABELS)
        text = re.sub(rf"(?<=[.)\]] )†* ?(?!(?:{names}|Possible Traits are) ?:|(?:Finally|If|When|Standard|These|This|The following|Table)\b[^:]*:)([A-Z‘][^.:;()†]{{2,45}}): (?=[A-Z])", r"† \1: ", text)
    text = re.sub(r"Armour, Weapons (?:&|and) Gear: None\.?", "Armour: None. Weapons: None. Gear: None.", text)
    t = re.search(r"(?:^|\s)Traits ?: ?", text)
    if t:                                                    # "Traits: ..., Lesser Contagion. ... Lesser Contagion: Touching ..."
        def mark(m):
            name = m[1]
            before = text[t.end():t.end() + m.start()]
            return f"† {name}: " if name not in LABELS and name in before else m[0]
        text = text[:t.end()] + re.sub(r"(?<=[.!)] )([A-Z][\w’'!-]*(?: [\w’'!-]+){0,5}): (?=[A-Z])", mark, text[t.end():])
    hits = [m for m in FIELD.finditer(text) if not (m["label"] in ("Insanity Points", "Corruption Points") and t and m.start() > t.start())]
    fields, rules = {}, []
    for m, z in zip(hits, hits[1:] + [None]):
        v = clean(text[m.end():z.start() if z else len(text)]).rstrip(";")
        if m["label"]:
            h = SAME.get(m["label"], m["label"])
            if h == "Armour" and h in fields:                # "6 All" in the first line, "Blood-caked plate (6 All)" at the end
                if not v.startswith("None"):
                    fields[h] = v
                continue
            if h in fields and v.rstrip(".") != "None":
                raise ValueError(f"{h} twice")
            fields.setdefault(h, f"({m['extra']}) {v}" if m["extra"] else v)
        else:
            rules.append((m["rule"] or m["bare"], v))
    return fields, rules, list(dict.fromkeys(notes)), clean(text[:hits[0].start()]) if hits else clean(text)


END = re.compile(r"Threat Rating: ?[A-Z]\w+ [A-Z]\w+\.?")
OPEN = re.compile(r"[^.!?:”\"…)]$")
GOES_ON = re.compile(rf"[a-z(†]|(?:{'|'.join(LABELS)}) ?: ")


RULE_ROW = re.compile(r"†* ?(?!Table )([A-Z‘][^.:;()†]{2,45}): (?=[A-Z])")


HEAD_ROW = re.compile(r"(?i)^(#+ )?(WS BS S T Ag Int Per WP Fel) (?=[\d(–—-])(.*)$")
NUMBERS = re.compile(r"[\do()_*–—\- ]{15,}")


def split_rows(rows):
    """Characteristics printed in the line of their headings, raised numbers in a line of their own, digits set apart ("3 o")."""
    out = []
    for p, x in rows:
        if m := HEAD_ROW.match(x):
            out += [(p, (m[1] or "#### ") + m[2]), (p, m[3])]
        elif re.fullmatch(r"(?:\(\d+\) ?)+", x) and out and NUMBERS.fullmatch(out[-1][1]):
            out[-1] = (p, x.strip() + " " + out[-1][1])
        else:
            out.append((p, x))
    for n, (p, x) in enumerate(out):
        if NUMBERS.fullmatch(x):
            x = re.sub(r"(?<=\b\d) ?o\b", "0", x)
            x = re.sub(r"[–—] [–—]$", "––", x)
            if len(re.sub(r"\(\d+\)", "", x).split()) > 9:
                x = re.sub(r"(?<![\d(])(\d) (\d)(?![\d)])", r"\1\2", x)
            out[n] = (p, x)
    return out


def assemble(rows, line):
    """rows: [(page, paragraph)] after the row of characteristics, up to the end of the entry.
    -> (text of the profile, the other rows). A box or page break can put the rest of a profile behind other paragraphs."""
    text, used = rows[0][1], {0}
    for n in range(1, len(rows)):
        x, whole = rows[n][1], END.search(text) if line == "dh1" else None
        if whole:
            break
        if x.startswith(("#", "|")):
            if line != "dh1":
                break
            continue
        near = all(k in used for k in range(n))
        if near and line in ("bc", "ow") and (r := RULE_ROW.match(x)) and r[1] not in LABELS:      # the rules stand in a paragraph of their own
            text += " " + x
            used.add(n)
            continue
        if GOES_ON.match(x) and (line == "dh1" or near) or near and OPEN.search(text) and (len(x) > 80 or line == "ow"):
            text += " " + x
            used.add(n)
    if line == "dh1" and not END.search(text):               # the end stands behind other text and starts with a capital: "Rending damage ..."
        tail = [n for n in range(1, len(rows)) if n not in used and not rows[n][1].startswith("#") and END.search(rows[n][1])]
        if len(tail) == 1:
            text += " " + rows[tail[0]][1]
            used.add(tail[0])
    m = END.search(text) if line == "dh1" else None
    rest = [r for n, r in enumerate(rows) if n not in used]
    if m and text[m.end():].strip():                         # flavour text run on behind the profile
        rest.insert(0, (rows[max(used)][0], text[m.end():].strip()))
        text = text[:m.end()]
    return text, rest
