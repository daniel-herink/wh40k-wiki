"""vehicle_profile.py -- the labelled fields of a vehicle profile: "Type: Walker Tactical Speed: 8m Cruising Speed: 10kph ...".

parse(text) -> (text in front of the profile, {field: value}). DH2 sets its profiles as figures and is not read here.
"""
import re

NAMES = {"Type": "Type", "Vehicle Type": "Type", "Tactical Speed": "Tactical Speed", "Cruising Speed": "Cruising Speed", "Manoeuvrability": "Manoeuvrability", "Maneuverability": "Manoeuvrability",
         "Structural Integrity": "Structural Integrity", "Size": "Size", "Armour": "Armour", "Armor": "Armour", "Vehicle Traits": "Vehicle Traits", "Traits": "Vehicle Traits", "Crew": "Crew",
         "Carrying Capacity": "Carrying Capacity", "Carry Capacity": "Carrying Capacity", "Renown": "Renown", "Requisition": "Requisition", "Availability": "Availability",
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
