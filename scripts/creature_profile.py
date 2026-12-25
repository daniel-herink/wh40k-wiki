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

SAME = {"Move": "Movement", "Speed": "Movement", "Weapon": "Weapons", "Amour": "Armour"}
LABELS = ["Psychic Powers", "Psy Rating", "Corruption Points", "Insanity Points", "Movement", "Move", "Speed", "Wounds", "Armour", "Amour", "Total TB", "Skills", "Talents", "Traits", "Mutations", "Malignancies",
          "Disorders", "Weapons", "Weapon", "Gear", "Threat Rating", "Retinue"]
BARE = ["Daemonic Presence", "Horde", "Biomorphs", "Mob Rule"]           # rules printed without a dagger
MARK = r"(?:†+ ?)"
FIELD = re.compile(rf"(?:^|(?<=\s)){MARK}*(?P<label>{'|'.join(LABELS)})(?: \((?P<extra>Psy Rating \d+)\))? ?: ?"
                   rf"|(?:^|(?<=\s)){MARK}+(?P<rule>(?!(?:{'|'.join(LABELS)}) ?:)[A-Z][^:†.;()]{{2,45}}): "
                   rf"|(?:^|(?<=[.)] )){MARK}*(?P<bare>{'|'.join(BARE)}): ")
NOTE = re.compile(r"†+ ?(Includes? Strength Bonus|See page [^.]*)\.?")


def clean(x):
    x = re.sub(r"\s*†+\s*", " ", x)
    return re.sub(r"\s+([,.;)])", r"\1", re.sub(r"\s+", " ", x)).strip()


def parse(text):
    notes = []

    def note(m):
        notes.append(m[1] + ".")
        return " "
    text = NOTE.sub(note, text)
    hits = list(FIELD.finditer(text))
    fields, rules = {}, []
    for m, z in zip(hits, hits[1:] + [None]):
        v = clean(text[m.end():z.start() if z else len(text)])
        if m["label"]:
            h = SAME.get(m["label"], m["label"])
            if h in fields and v.rstrip(".") != "None":
                raise ValueError(f"{h} twice")
            fields.setdefault(h, f"({m['extra']}) {v}" if m["extra"] else v)
        else:
            rules.append((m["rule"] or m["bare"], v))
    return fields, rules, list(dict.fromkeys(notes)), clean(text[:hits[0].start()]) if hits else clean(text)


END = re.compile(r"Threat Rating: ?[A-Z]\w+ [A-Z]\w+\.?")
OPEN = re.compile(r"[^.!?:”\"…)]$")
GOES_ON = re.compile(rf"[a-z(†]|(?:{'|'.join(LABELS)}) ?: ")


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
        if GOES_ON.match(x) and (line == "dh1" or near) or near and OPEN.search(text) and len(x) > 80:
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
