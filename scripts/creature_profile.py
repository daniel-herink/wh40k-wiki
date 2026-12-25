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
LABELS = ["Corruption Points", "Insanity Points", "Movement", "Move", "Speed", "Wounds", "Armour", "Amour", "Total TB", "Skills", "Talents", "Traits", "Mutations", "Malignancies",
          "Disorders", "Weapons", "Weapon", "Gear", "Threat Rating", "Retinue"]
BARE = ["Daemonic Presence", "Horde", "Biomorphs", "Mob Rule"]           # rules printed without a dagger
MARK = r"(?:†+ ?)"
FIELD = re.compile(rf"(?:^|(?<=\s)){MARK}*(?P<label>{'|'.join(LABELS)}) ?: ?"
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
            fields.setdefault(h, v)
        else:
            rules.append((m["rule"] or m["bare"], v))
    return fields, rules, list(dict.fromkeys(notes)), clean(text[:hits[0].start()]) if hits else clean(text)
