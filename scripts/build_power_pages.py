#!/usr/bin/env python3
"""build_power_pages.py -- entities/psychic-powers/SLUG.md (one page per psychic power, all game lines on it) and
entities/psychic-disciplines/SLUG.md (one index page per discipline).

DISCIPLINES says where each book prints a discipline. A power is a heading followed by its stat line. Tables that the page
layout tore apart are typed in data/power_tables.json; the torn pieces are skipped (JUNK, SKIP).

Usage: python scripts/build_power_pages.py --manifest data/extraction_manifest.json --raw-dir raw --out entities
"""
import argparse
import datetime as dt
import difflib
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_item_pages import LINE_NAMES, LINE_ORDER, LINE_SHORT, md_cell, not_official, slugify, source_label  # noqa: E402
from build_talent_pages import key as plain_key, title as nice, whole_sentences  # noqa: E402
from page_io import heading_anchor, page_title, snapshot, write_page  # noqa: E402
import familiar_rules  # noqa: E402
from build_corruption_pages import between, by_starts, paragraphs as load  # noqa: E402
from rule_links import talents_and_traits  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def disc_slug(name):
    """Major Arcana and Soul Ward are talents too: the discipline's page name says what it is."""
    return slugify(name) + ("-discipline" if name in ("Major Arcana", "Minor Arcana", "Soul Ward", "Exorcism") else "")


def ascii_(name):
    """Déjà Vu -> Deja Vu, Æther Worm -> Aether Worm."""
    return unicodedata.normalize("NFKD", name.replace("Æ", "Ae").replace("æ", "ae").replace("’", "'").replace("‘", "'")).encode("ascii", "ignore").decode()


def key(name):
    return plain_key(ascii_(name))


# discipline -> [(book, first page, heading it starts at, last page, heading it ends before)]
DISCIPLINES = {
    "Telepathy": [("dh1-core-rulebook", 179, "telepathy", 181, None),
                  ("rt-corerulebook", 163, "thetelepathydiscipline", 168, None),
                  ("dw-corerulebook", 191, "telepathypowers", 192, None),
                  ("bc-core-rulebook", 224, "telepathy", 226, "telekinesis"),
                  ("ow-core-rulebook", 238, "telepathy", 239, None),
                  ("dh2-core-rulebook", 213, "telepathy", 215, None)],
    "Biomancy": [("dh1-core-rulebook", 170, "biomancy", 171, None),
                 ("ow-core-rulebook", 231, "biomancy", 232, "divination"),
                 ("dh2-core-rulebook", 201, "biomancy", 203, None)],
    "Divination": [("dh1-core-rulebook", 172, "divination", 174, None),
                   ("rt-corerulebook", 169, "thedivinationdiscipline", 171, None),
                   ("dw-corerulebook", 193, "divinationpowers", 194, None),
                   ("bc-core-rulebook", 227, "divination", 229, "ritesandrituals"),
                   ("ow-core-rulebook", 232, "divination", 234, "pyromancy"),
                   ("dh2-core-rulebook", 204, "divination", 206, None)],
    "Pyromancy": [("dh1-core-rulebook", 175, "pyromancy", 176, None),
                  ("ow-core-rulebook", 234, "pyromancy", 235, "telekinesis"),
                  ("dh2-core-rulebook", 207, "pyromancy", 209, None)],
    "Telekinesis": [("dh1-core-rulebook", 177, "telekinetics", 178, None),
                    ("rt-corerulebook", 172, "thetelekinesisdiscipline", 173, None),
                    ("bc-core-rulebook", 226, "telekinesis", 227, "divination"),
                    ("ow-core-rulebook", 235, "telekinesis", 237, None),
                    ("dh2-core-rulebook", 210, "telekinesis", 212, None)],
    "Minor Psychic Powers": [("dh1-core-rulebook", 166, "minorpowers", 169, None)],
    "Codex Powers": [("dw-corerulebook", 195, "codexpowers", 196, None)],
    "Blood Angels Powers": [("dw-corerulebook", 197, "bloodangelspowers", 197, None)],
    "Dark Angels Powers": [("dw-corerulebook", 198, "darkangelspowers", 198, None)],
    "Space Wolves Powers": [("dw-corerulebook", 199, "spacewolvespowers", 199, None)],
    "Storm Wardens Powers": [("dw-corerulebook", 200, "stormwardenspowers", 200, None)],
    "Ultramarines Powers": [("dw-corerulebook", 201, "ultramarinespowers", 201, None)],
    "Unaligned Powers": [("bc-core-rulebook", 214, "unalignedpowers", 216, "nurglepowers")],
    "Nurgle Powers": [("bc-core-rulebook", 216, "nurglepowers", 217, None)],
    "Slaanesh Powers": [("bc-core-rulebook", 218, "slaaneshpowers", 219, "tzeentchpowers")],
    "Tzeentch Powers": [("bc-core-rulebook", 219, "tzeentchpowers", 221, "exaltedpowers")],
    "Exalted Powers": [("bc-core-rulebook", 221, "exaltedpowers", 222, None)],
    "Sanctic Daemonology": [("dh2-enemies-beyond", 55, "sancticdaemonology", 57, None)],
    "Malefic Daemonology": [("dh2-enemies-beyond", 58, "maleficdaemonology", 59, None)],
}
# the official supplements, added to the disciplines above or as disciplines of their own
for _disc, _books in {
    "Telepathy": [("dw-ritesofbattle", 117, "newpsychicpowers", 117, None), ("dh1-disciples-of-the-dark-gods", 31, "newtelepathypowers", 31, None), ("dh1-creatures-anathema", 72, "newmajorpsychicpowertelepathydiscipline", 72, None), ("rt-intothestorm", 194, "telepathydiscipline", 195, "divinationdiscipline")],
    "Biomancy": [("dh1-disciples-of-the-dark-gods", 30, "newbiomancypowers", 30, "newpyromancypower"), ("bc-tome-of-fate", 57, "biomancypowers", 60, None)],
    "Divination": [("rt-intothestorm", 195, "divinationdiscipline", 196, "telekinesisdiscipline")],
    "Pyromancy": [("dh1-disciples-of-the-dark-gods", 30, "newpyromancypower", 30, "newtelekineticspower"), ("bc-tome-of-fate", 61, "pyromancypowers", 63, None)],
    "Telekinesis": [("dh1-disciples-of-the-dark-gods", 30, "newtelekineticspower", 30, None), ("rt-intothestorm", 196, "telekinesisdiscipline", 197, None)],
    "Minor Psychic Powers": [("dh1-disciples-of-the-dark-gods", 28, "newminorpowers", 29, "untouchablespecialtrait"), ("dh1-the-radical-s-handbook", 149, "minorpowers", 151, None), ("dh1-creatures-anathema", 72, "newminorpsychicpower", 72, "newmajorpsychicpowertelepathydiscipline"), ("dh2-enemies-within", 60, "minorpsychicpowers", 62, None)],
    "Codex Powers": [("dw-honourthechapter", 103, "codexpsychicpowers", 103, None)],
    "Unaligned Powers": [("bc-tome-of-fate", 45, "unalignedpowers", 48, "nurglepowers")],
    "Nurgle Powers": [("bc-tome-of-fate", 48, "nurglepowers", 50, "slaaneshpowers")],
    "Slaanesh Powers": [("bc-tome-of-fate", 50, "slaaneshpowers", 52, None)],
    "Tzeentch Powers": [("bc-tome-of-fate", 53, "tzeentchpowers", 56, "exaltedpowers")],
    "Exalted Powers": [("bc-tome-of-fate", 56, "exaltedpowers", 57, "biomancypowers")],
    "Iron Hands Powers": [("dw-firstfounding", 14, "ironhandspsychicpowers", 14, "ironhandschaptertrappings")],
    "Raven Guard Powers": [("dw-firstfounding", 19, "ravenguardpsychicpowers", 20, "ravenguardchaptertrappings")],
    "Salamanders Powers": [("dw-firstfounding", 26, "salamanderspsychicpowers", 27, "salamanderschaptertrappings")],
    "White Scars Powers": [("dw-firstfounding", 34, "whitescarspsychicpowers", 35, "whitescarschaptertrappings")],
    "Imperial Fists Powers": [("dw-ritesofbattle", 51, "imperialfistspsychicpowers", 52, "imperialfistschaptertrappings")],
    "Blood Ravens Powers": [("dw-honourthechapter", 34, "bloodravenpsychicpowers", 34, "bloodraventrappings")],
    "Red Scorpions Powers": [("dw-honourthechapter", 42, "redscorpionspsychicpowers", 42, "redscorpionstrappings")],
    "Marines Errant Powers": [("dw-honourthechapter", 49, "marineserrantpsychicpowers", 50, "marineserranttrappings")],
    "Flesh Tearers Powers": [("dw-honourthechapter", 57, "fleshtearerspsychicpowers", 58, "fleshtearerstrappings")],
    "Crimson Fists Powers": [("dw-honourthechapter", 65, "crimsonfistpsychicpowers", 66, "crimsonfiststrappings")],
    "Howling Griffons Powers": [("dw-honourthechapter", 74, "howlinggriffonpsychicpowers", 74, "howlinggriffonstrappings")],
    "Novamarines Powers": [("dw-honourthechapter", 82, "novamarinespsychicpowers", 82, "novamarinestrappings")],
    "Raptors Powers": [("dw-honourthechapter", 88, "raptorspsychicpowers", 89, "raptorstrappings")],
    "Carcharodons Powers": [("dw-honourthechapter", 97, "carcharodonspsychicpowers", 97, "carcharodonschaptertrappings")],
    "Ascended Powers": [("dh1-ascension", 127, "specialrulesofascendedpsychicpowers", 135, None)],
    "Major Arcana": [("dh1-the-radical-s-handbook", 171, "majorarcana", 174, None)],
    "Grey Knight Powers": [("dh1-daemon-hunter", 129, "greyknightpsychicdiscipline", 130, None), ("dh1-daemon-hunter", 125, "astralaim", 125, None), ("dh1-daemon-hunter", 127, "cleansingflame", 127, "specialtraits")],
    "Astropath Powers": [("dh2-enemies-beyond", 38, "astropathpsychicpowers", 38, None)],
    "Psykana Malifica": [("rt-edgeoftheabyss", 83, "psykanamalifica", 85, "thedarkartofsorcery")],
    "Theosophamy": [("rt-intothestorm", 198, "theosophamy", 200, "astropathic")],
    "Voidfrost": [("rt-the-navis-primer", 93, "voidfrost", 96, None)],
    "Soul Ward": [("rt-the-navis-primer", 97, "soulward", 99, None)],
    "Renegade Psyker Techniques": [("rt-the-navis-primer", 101, "renegadepsykertechniques", 104, None)],
    "Weirdboy Waaagh!": [("rt-the-navis-primer", 105, "orkpsychictechniques", 108, None)],
    "Eldar Farseer": [("rt-lure-of-the-expanse", 134, "farseerpsychicpowers", 134, "warlock"), ("rt-the-navis-primer", 127, "eldarfarseerdiscipline", 128, None)],
    "Eldar Warlock": [("rt-the-navis-primer", 122, "eldarwarlockdiscipline", 123, None)],
    "Eldar Void Dreamer": [("rt-the-navis-primer", 129, "eldarvoiddreamerdiscipline", 130, None)],
    "Eldar Voidsinger": [("dw-outerreach", 60, "voidsingerspsychicpowers", 60, None)],
    "Rak'Gol Powers": [("rt-the-navis-primer", 135, "rakgolpowers", 136, None)],
    "Daemon Techniques": [("rt-the-navis-primer", 141, "daemontechniques", 143, None)],
    "Tyranid Powers": [("dw-jerichoreach", 192, "psychicpowers", 192, None)],
}.items():
    DISCIPLINES.setdefault(_disc, []).extend(_books)
# powers of creatures and villains printed as a set, and the fan books
for _disc, _books in {
    "Tyranid Powers": [("dw-markofthexenos", 35, "tyranidpsychicpowers", 36, "carnifex")],
    "Chaos Psychic Powers": [("dw-markofthexenos", 128, "chaospsychicpowers", 128, None)],
    "Minor Arcana": [("dh1-disciples-of-the-dark-gods", 118, "theminorarcana", 119, "themajorarcana")],
    "Major Arcana": [("dh1-disciples-of-the-dark-gods", 119, "themajorarcana", 120, "maleficwitchesandwarptaintedpsykers")],
    "Exorcism": [("dh1-exorcism-discipline", 1, "exorcism", 6, None)],
    "Divination": [("rt-converted-dark-heresy-psychic-powers", 1, "thedivinationdiscipline", 3, "thetelepathydiscipline")],
    "Telepathy": [("rt-converted-dark-heresy-psychic-powers", 3, "thetelepathydiscipline", 6, "thetelekinesisdiscipline")],
    "Telekinesis": [("rt-converted-dark-heresy-psychic-powers", 6, "thetelekinesisdiscipline", 7, "thepyromancydiscipline")],
    "Pyromancy": [("rt-converted-dark-heresy-psychic-powers", 7, "thepyromancydiscipline", 10, "biomancydiscipline")],
    "Biomancy": [("rt-converted-dark-heresy-psychic-powers", 10, "biomancydiscipline", 13, None)],
    "High Psykana": [("rt-the-fringe-is-yours", 32, "highpsykana", 34, None)],
    "Phantasmancy": [("rt-the-fringe-is-yours", 63, "phantasmancy", 64, None)],
}.items():
    DISCIPLINES.setdefault(_disc, []).extend(_books)
# single powers inside creature and villain entries, cut out by their first and last words
SINGLE = json.loads((ROOT / "data/single_powers.json").read_text())
for _x in SINGLE:
    DISCIPLINES.setdefault(_x["discipline"], [])
# books whose discipline paragraphs (Power Scale and what follows) go on the discipline page
SCALE_ON_PAGE = ("rt-converted-dark-heresy-psychic-powers", "rt-the-fringe-is-yours")
# RT Eldar Character Guide p. 56-62 repeats the Navis Primer powers word for word (compared 2026-12-23) and adds a price
GUIDE, GUIDE_OF = "rt-eldar-character-guide", "rt-the-navis-primer"
GUIDE_PAGES = {56: ["Fortune", "Battle Fate", "Force of Asuryan"], 57: ["Crystal Seer", "Eldritch Storm", "Phoenix Spirit", "Temporal Exile"], 58: ["Doom"],
               59: ["Empyrean Hunter", "Shearing Light", "Soul Scry", "Spirit Shield"], 60: ["Withering Radiance"], 61: ["Destructor", "Embolden"],
               62: ["Conceal", "Enhance", "Executioner"]}
POWER_STARTS = ("astralaim", "cleansingflame")                # sections that start at a power, not at a discipline heading
CHAPTERS = ("Blood Angels", "Dark Angels", "Space Wolves", "Storm Wardens", "Ultramarines")
GODS = ("Nurgle", "Slaanesh", "Tzeentch")
# where a book describes the discipline elsewhere than under the heading above: [(page, heading, name to print or None)]
ABOUT = {("dw-corerulebook", "Telepathy"): [(190, "telepathydiscipline", None)],
         ("dw-corerulebook", "Divination"): [(190, "divinationdiscipline", None)],
         ("dw-corerulebook", "Codex Powers"): [(190, "codexdiscipline", None)],
         **{("dw-corerulebook", f"{c} Powers"): [(190, "chapterdisciplines", None)] for c in CHAPTERS},
         **{("bc-core-rulebook", d): [(213, key(d), None)] for d in ("Telepathy", "Telekinesis", "Divination", "Unaligned Powers", "Exalted Powers")},
         **{("bc-core-rulebook", f"{g} Powers"): [(213, f"{g.lower()}powers", None), (213, "alignedpowers", "Aligned Powers")] for g in GODS},
         ("dh1-disciples-of-the-dark-gods", "Major Arcana"): [(119, "malediction", "Malediction")],
         ("dh2-enemies-beyond", "Sanctic Daemonology"): [(55, "thedaemonologydisciplines", None)],
         ("dh2-enemies-beyond", "Malefic Daemonology"): [(55, "thedaemonologydisciplines", None), (55, "toinvitecorruption", "To Invite Corruption")]}
# who may take the powers: (book, discipline or None for all) -> text. Taken from the book's own psychic powers chapter.
ACCESS = {
    "dh1-core-rulebook": "Psykers who know the {d} Discipline. Each [Psychic Power](../talents/psychic-power.md) advance gives one power (p. 122).",
    "rt-corerulebook": "Psykers with the {d} Discipline. Each [Psychic Technique](../talents/psychic-technique.md) advance gives one technique of equal or lower xp value (p. 160).",
    "dw-corerulebook": "Librarians of any Chapter (p. 190).",
    "bc-core-rulebook": "Any psyker, whatever his species or allegiance (p. 213).",
    "ow-core-rulebook": "Sanctioned Psykers only (p. 224).",
    "dh2-core-rulebook": "Any character with a psy rating of 1 or higher who can reach the power in the {d} tree (p. 200).",
}
ACCESS |= {
    ("dh1-core-rulebook", "Minor Psychic Powers"): "Any Psyker. Each [Minor Psychic Power](../talents/minor-psychic-power.md) advance gives one minor power (p. 165).",
    **{("dw-corerulebook", f"{c} Powers"): f"{c} Librarians only (p. {p})." for c, p in zip(CHAPTERS, range(197, 202))},
    ("dw-corerulebook", "Space Wolves Powers"): "Space Wolves Librarians (Rune Priests) only (p. 199).",
    ("bc-core-rulebook", "Unaligned Powers"): "Any Chaos sorcerer, aligned to a god or not (p. 213).",
    ("bc-core-rulebook", "Exalted Powers"): "Heretics who are not aligned to any Chaos God (p. 221).",
    **{("bc-core-rulebook", f"{g} Powers"): f"Heretics Aligned to {g}; a psyker who stops being Aligned keeps the power but cannot use it (p. 213)." for g in GODS},
    ("dh2-enemies-beyond", "Sanctic Daemonology"): "Any character with a psy rating of 1 or higher who can reach the power in the {d} tree (p. 55).",
    ("dh2-enemies-beyond", "Malefic Daemonology"): "Any character with a psy rating of 1 or higher who can reach the power in the {d} tree, with an in-game reason for knowing it: "
                                                   "to the Imperium it is the gravest heresy (p. 55).",
}
ACCESS |= {
    ("dw-firstfounding", "Iron Hands Powers"): "Iron Hands Librarians only (p. 14).",
    ("dw-firstfounding", "Raven Guard Powers"): "Raven Guard Librarians only (p. 19).",
    ("dw-firstfounding", "Salamanders Powers"): "Salamanders Librarians only (p. 26).",
    ("dw-firstfounding", "White Scars Powers"): "White Scars Librarians only (p. 34).",
    ("dw-ritesofbattle", "Imperial Fists Powers"): "Imperial Fists Librarians only (p. 51).",
    ("dw-honourthechapter", "Blood Ravens Powers"): "Blood Ravens Librarians only (p. 34).",
    ("dw-honourthechapter", "Red Scorpions Powers"): "Red Scorpions Librarians only (p. 42).",
    ("dw-honourthechapter", "Marines Errant Powers"): "Marines Errant Librarians only (p. 49).",
    ("dw-honourthechapter", "Flesh Tearers Powers"): "Flesh Tearers Librarians only (p. 57).",
    ("dw-honourthechapter", "Crimson Fists Powers"): "Crimson Fists Librarians only (p. 65).",
    ("dw-honourthechapter", "Howling Griffons Powers"): "Howling Griffons Librarians only (p. 74).",
    ("dw-honourthechapter", "Novamarines Powers"): "Novamarines Librarians only (p. 82).",
    ("dw-honourthechapter", "Raptors Powers"): "Raptors Librarians only (p. 88).",
    ("dw-honourthechapter", "Carcharodons Powers"): "Carcharodons Librarians only (p. 97).",
    ("dw-honourthechapter", "Codex Powers"): "Librarians of a Codex Chapter made with this book's rules (p. 103).",
    ("dw-ritesofbattle", "Telepathy"): "Librarians with the Epistolary advanced speciality only (p. 117).",
    ("dh1-disciples-of-the-dark-gods", "Minor Psychic Powers"): "Any psyker, when learning a new power (p. 28).",
    ("dh1-disciples-of-the-dark-gods", "Telepathy"): "Psykers who know the {d} Discipline, when learning a new power (p. 28).",
    ("dh1-disciples-of-the-dark-gods", "Biomancy"): "Psykers who know the {d} Discipline, when learning a new power (p. 28).",
    ("dh1-disciples-of-the-dark-gods", "Pyromancy"): "Psykers who know the {d} Discipline, when learning a new power (p. 28).",
    ("dh1-disciples-of-the-dark-gods", "Telekinesis"): "Psykers who know the {d} Discipline, when learning a new power (p. 28).",
    ("dh1-the-radical-s-handbook", "Minor Psychic Powers"): "Any psyker (p. 149).",
    ("dh1-the-radical-s-handbook", "Major Arcana"): "Characters with the [Sorcerer](../talents/sorcerer.md) talent. A psyker who has it may take Major Arcana as a Psychic Discipline (p. 171).",
    ("dh1-creatures-anathema", "Minor Psychic Powers"): "Printed as a new minor psychic power; the Verminspeaker rank buys it as an advance (p. 71).",
    ("dh1-creatures-anathema", "Telepathy"): "Printed as a new Telepathy power; the Verminspeaker rank buys it as an advance (p. 71).",
    ("dh1-ascension", "Ascended Powers"): "Psykers of Rank 9 or higher with the [Ascended Psychic Power](../talents/ascended-psychic-power.md) talent for that power (p. 126). The talent gives the first ability; the other two are bought with xp (p. 127).",
    ("dh1-daemon-hunter", "Grey Knight Powers"): "Grey Knights; with the GM's care also Ordo Malleus Inquisitors and Primaris Psykers (p. 129).",
    ("bc-tome-of-fate", "Unaligned Powers"): "Any Chaos sorcerer, aligned to a god or not (p. 45).",
    ("bc-tome-of-fate", "Exalted Powers"): "Unaligned Heretics only (p. 56).",
    ("bc-tome-of-fate", "Biomancy"): "Any psyker, devoted to Chaos or not (p. 45).",
    ("bc-tome-of-fate", "Pyromancy"): "Any psyker, devoted to Chaos or not (p. 45).",
    ("bc-tome-of-fate", "Nurgle Powers"): "Heretics devoted to Nurgle who meet the prerequisites (p. 45).",
    ("bc-tome-of-fate", "Slaanesh Powers"): "Heretics devoted to Slaanesh who meet the prerequisites (p. 45).",
    ("bc-tome-of-fate", "Tzeentch Powers"): "Heretics devoted to Tzeentch who meet the prerequisites (p. 45).",
    ("dh2-enemies-within", "Minor Psychic Powers"): "Any character with a psy rating of 1 or higher; these powers are in no discipline tree (p. 60).",
    ("dh2-enemies-beyond", "Astropath Powers"): "Astropaths only; these powers are in no discipline tree (p. 38).",
    ("rt-edgeoftheabyss", "Psykana Malifica"): "Explorers with the Wyrdling mutation, or with psychic powers from their Origin Path or from Sorcery talents. Astropaths only as an elite advance, if the GM allows it (p. 83).",
    ("rt-intothestorm", "Telepathy"): "Astropaths; other psykers with the GM's permission (p. 194).",
    ("rt-intothestorm", "Divination"): "Astropaths; other psykers with the GM's permission (p. 194).",
    ("rt-intothestorm", "Telekinesis"): "Astropaths; other psykers with the GM's permission (p. 194).",
    ("rt-intothestorm", "Theosophamy"): "Astropaths (p. 198).",
    ("rt-the-navis-primer", "Voidfrost"): "Astropaths (p. 93).",
    ("rt-the-navis-primer", "Soul Ward"): "Astropaths (p. 93).",
    ("rt-the-navis-primer", "Renegade Psyker Techniques"): "Explorers with a Psy Rating, if the GM allows it. There is no discipline to buy first (p. 101).",
    ("rt-the-navis-primer", "Weirdboy Waaagh!"): "Ork Weirdboyz (p. 105).",
    ("rt-lure-of-the-expanse", "Eldar Farseer"): "Not for player characters: Eldar Farseers (p. 134).",
    ("rt-the-navis-primer", "Eldar Farseer"): "Not for player characters: Eldar Farseers (p. 127).",
    ("rt-the-navis-primer", "Eldar Warlock"): "Not for player characters: Eldar Warlocks (p. 122).",
    ("rt-the-navis-primer", "Eldar Void Dreamer"): "Not for player characters: Eldar Corsair Void Dreamers (p. 129).",
    ("dw-outerreach", "Eldar Voidsinger"): "Not for player characters: the Farseer Erandel Voidsinger (p. 60).",
    ("rt-the-navis-primer", "Rak'Gol Powers"): "Not for player characters: Rak'Gol Techno-Shamans (p. 135).",
    ("rt-the-navis-primer", "Daemon Techniques"): "Not for player characters: Daemons (p. 141).",
    ("dw-jerichoreach", "Tyranid Powers"): "Not for player characters: Tyranid psykers such as the Tervigon (p. 192), the Malanthrope (p. 196) and “What Lies Beneath” (p. 207).",
}
ACCESS |= {
    ("dw-markofthexenos", "Tyranid Powers"): "Not for player characters: Tyranid psykers such as the Hive Tyrant, Broodlord and Zoanthrope (p. 35).",
    ("dw-corerulebook", "Tyranid Powers"): "Not for player characters: the Hive Tyrant (p. 371).",
    ("dw-markofthexenos", "Chaos Psychic Powers"): "Not for player characters: Chaos Space Marine Sorcerers (p. 128).",
    ("rt-lure-of-the-expanse", "Eldar Warlock"): "Not for player characters: Eldar Warlocks (p. 134).",
    ("dw-emperorschosen", "Chaos Psychic Powers"): "Not for player characters: the Chaos sorcerer described there (p. 142).",
    ("dw-achilusassault", "Chaos Psychic Powers"): "Not for player characters: the Daemon Prince Mephidast the Plaguereaver (p. 98).",
    ("dw-the-traitor-legions-2-9-18", "Chaos Psychic Powers"): "Traitor Marine Sorcerers; see [Traitor Marines (DW)](../character-creation/traitor-marines-dw.md) (p. 63).",
    ("dw-firstfounding", "Chaos Psychic Powers"): "Not for player characters: Chaos Space Marine sorcerers such as Ussax and Atum Sun (p. 86).",
    ("dh1-disciples-of-the-dark-gods", "Minor Arcana"): "Characters with the [Sorcerer](../talents/sorcerer.md) talent (p. 118).",
    ("dh1-disciples-of-the-dark-gods", "Major Arcana"): "Characters with the [Sorcerer](../talents/sorcerer.md) talent; a Major power counts as two (p. 118).",
    ("dh1-disciples-of-the-dark-gods", "Unique Powers"): "Not for player characters: a Maiden of Pain (p. 128).",
    ("dh1-daemon-hunter", "Sorcery of Tzeentch"): "Daemons of Tzeentch. A psyker who wants to learn them must treat them as a Discipline of their own (p. 102).",
    ("dh1-ascension", "Tzeentch Powers"): "Not for player characters: the greatest Daemons of Tzeentch (p. 207).",
    ("dh2-core-rulebook", "Nurgle Powers"): "Not for player characters: a psyker of a Nurgle cult (p. 407).",
    ("dh2-core-rulebook", "Eldar Warlock"): "Not for player characters: the Eldar Warlock (p. 415).",
    ("dh2-enemies-without", "Eldar Warlock"): "Not for player characters: the Eldar Spiritseer (p. 111).",
    ("dh2-enemies-without", "Eldar Harlequin"): "Not for player characters: the Harlequin Shadowseer (p. 127).",
    ("dw-outerreach", "Eldar Harlequin"): "Not for player characters: Ailill Nuada (p. 64).",
    ("dw-fallingstar", "Eldar Farseer"): "Not for player characters: the Eldar Farseer (p. 18).",
    ("rt-warpstorm-3-fallen-suns", "Eldar Farseer"): "Not for player characters: Eldar Farseers (p. 64).",
    ("ow-core-rulebook", "Weirdboy Waaagh!"): "Not for player characters: Ork Weirdboyz (p. 370). They roll on [Perils of the Waaagh!](../creatures/weirdboy.md#perils-of-the-waaagh-table-11-1) instead of Perils of the Warp.",
    ("bc-broken-chains-additional-characters-high-res", "Unaligned Powers"): "The ready-made character Kastala; simplified rules (p. 2).",
    ("bc-broken-chains-additional-characters-high-res", "Divination"): "The ready-made character Kastala; simplified rules (p. 2).",
    ("dh1-exorcism-discipline", "Exorcism"): "The article does not say who may take the {d} Discipline.",
    ("rt-the-fringe-is-yours", "High Psykana"): "Skink Oracles. Other psykers only if an Oracle teaches them, with the GM's agreement (p. 32).",
    ("rt-the-fringe-is-yours", "Phantasmancy"): "Harlequin Shadowseers. Other psykers only if a Harlequin teaches them, with the GM's agreement (p. 63).",
    ("rt-converted-dark-heresy-psychic-powers", "Divination"): "Rogue Trader psykers who know the {d} Discipline (p. 1).",
    ("rt-converted-dark-heresy-psychic-powers", "Telepathy"): "Rogue Trader psykers who know the {d} Discipline (p. 1).",
    ("rt-converted-dark-heresy-psychic-powers", "Telekinesis"): "Rogue Trader psykers who know the {d} Discipline (p. 1).",
    ("rt-converted-dark-heresy-psychic-powers", "Pyromancy"): "Rogue Trader psykers who know the {d} Discipline (p. 1).",
    ("rt-converted-dark-heresy-psychic-powers", "Biomancy"): "Rogue Trader psykers who know the {d} Discipline (p. 1).",
    ("rt-eldar-character-guide", "Eldar Farseer"): "Eldar Seers with this discipline, through the Eldar Psychic Power talent (p. 55).",
    ("rt-eldar-character-guide", "Eldar Void Dreamer"): "Eldar Seers with this discipline, through the Eldar Psychic Power talent (p. 55).",
    ("rt-eldar-character-guide", "Eldar Warlock"): "Eldar Seers with this discipline, through the Eldar Psychic Power talent (p. 55).",
}
ACCESS_POWER = {("rt-corerulebook", "Astral Telepathy"): "Astropaths only (soul-bound to the Emperor); free (p. 163).",
                ("dh1-daemon-hunter", "Astral Aim"): "Purgation Squad Grey Knights, who know it from the start (p. 125).",
                ("dh1-daemon-hunter", "Cleansing Flame"): "Grey Knight Purifiers, who know it from the start (p. 127)."}
# text put right before it is read: book -> [(page, text as extracted, text as it should be)]
FIX = {
    "rt-converted-dark-heresy-psychic-powers": [(5, "\n\nMutable Features\n\n", "\n\n#### Mutable Features\n\n"), (11, "\n\nBio-Lightning\n\n", "\n\n#### Bio-Lightning\n\n")],
    "dh1-creatures-anathema": [(72, "Verminspeaking\n\nThreshold", "#### Verminspeaking\n\nThreshold"), (72, "Bestial Ally\n\nThreshold", "#### Bestial Ally\n\nThreshold")],
    "dh1-ascension": [(127, "#### Unnatural Willpower and\n\n#### Ascended", "#### Unnatural Willpower and Ascended")],
    "bc-tome-of-fate": [(63, "At least four other\n\npyromancy powers Action", "At least four other pyromancy powers\n\nAction")],
    "rt-lure-of-the-expanse": [(134, "Willlpower", "Willpower")],
    "dw-the-traitor-legions-2-9-18": [(63, "Battlerother", "Battle-Brother"), (63, "initially-hosen", "initially-chosen")],      # letters lost at line ends
    "dw-ritesofbattle": [(52, "Sustained: x ", "Sustained: not given (the book prints “x”) ")],
}
# headings in a font without a letter map: (book, page) -> (how the heading starts, what it says)
UNWRAP = {("rt-intothestorm", 198)}                          # every line came out as a paragraph
# boxes inside a power: they stay with the power above them
INSIDE = {"example", "worminfestation", "charmersgaze", "lashofwarpflame"}
# paragraphs that belong to no power: pieces of tables and of the DH2 discipline tree
JUNK = re.compile(r"(?:#+ )?Table \d+\s*[–—-]\s*\d+\s*:|hic Powers$|Power XP|Degrees of Success (?:Results?|Protection)|<!--|Name (?:Threshold|Focus)|Time$|[\w’' -]*?\d+ (?:(?:Half|Full|Free) Action|Reaction) (?:Yes|No)\b|Name Focus|Rounds of Contact|"
                  r"Degrees of Effect|Astrotelepathy Range$|Degrees? of Success Result|Rounds Result|(?i:DoS Result)$|\d+(?:\+|[–-]\d+)?$")
SKIP = {
    "dh1-disciples-of-the-dark-gods": {119: ["#### Malediction", "Certain antithetical"]},      # sidebar, shown with Daemon Wrack's discipline
    "dh1-exorcism-discipline": {1: ["Contributed by"], 6: ["Written by", "*Power borrowed"]},
    "dh1-ascension": {128: [""]},                             # a table of all Ascended Powers; every value is in the entries too
    "dh1-the-radical-s-handbook": {171: ["Distance Diff", "10m-", "101m-", "Anywhere "]},
    "dw-honourthechapter": {97: ["Concealment +10, From"]},
    "bc-tome-of-fate": {55: ["Difficulty Fam"]},
    "rt-edgeoftheabyss": {84: ["41 n,"]},                     # a handwritten journal page
    "rt-intothestorm": {195: ["Any psychic attack that", "Psychic attacks that attack"],
                        196: ["The psyker is able to detect", "The psyker can determine", "The psyker can detect", "The psyker can now discern"]},
    "rt-the-navis-primer": {94: ["The psyker senses the", "Success", "direction and approx", "distance to the", "The psyker detects the rough", "number of living", "a reasonable margin",
                                 "but no specifics", "The psyker is able to identify", "the species of", "senses, even", "with that species"],
                            97: ["Chorus of the Half", "Strength of Truth Half", "Glory of the Just Full"], 102: ["Incite Rage Half"],
                            105: ["1d100 Roll", "Anticlimactic", "Waaagh! Overload"], 122: ["Em Conc"],
                            142: ["#### PLAGUEBEARER", "#### Plaguebearer Profile", "#### WS BS", "(8) (15)", "Movement: 3/6", "These servants of Nurgle"], 143: ["Psy Rating Extent"]},
    "dh1-core-rulebook": {172: ["Precognitive", "Preternatural"], 173: ["10 You sense"], 174: ["dominant colours", "tides of", "impressions of", "0 Doom"],
                          177: ["Catch Projectiles", "Precision Telekinesis", "Telekinetic Shield"]},
    "ow-core-rulebook": {234: ["Single Threat", "Troop ", "Commander’s Plans"]},
    "dh2-core-rulebook": {205: ["Single Threat", "Enemy "]},
    "rt-corerulebook": {169: ["The psyker gains", "The psyker gets"],
                        170: ["Opposition:", "Fears:", "negative forces", "number of these", "Hopes:", "greatest advantage", "Outcome:", "sentence of", "0 Opposition", "the Psy Rating used",
                              "4 Hopes"],
                        171: ["The psyker knows", "The psyker can", "The psyker gets", "The psyker is able", "The psyker discovers"],
                        173: ["#### PsYchIc", "Rogue TRadeR", "The psychic powers rules presented here"],      # sidebar on mixing RT and DH1 psychic rules
                        164: ["† ††", "Instant Orbit", "† This is", "†† This", "effect this."],
                        165: ["The psyker makes initial", "Round ", "Now the psyker", "The psyker can now", "The psyker now gains", "The psyker may plunder"],
                        167: ["The psyker can shroud", "The psyker can now", "4 (Sculpt", "In addition to his other"]},
    "bc-core-rulebook": {215: ["#### PSY RATING", "Unless specifically"],                      # sidebar on Psy Rating
                         227: ["Doom:", "Malign Influences:", "Benign Factors:", "Fate:"],
                         228: ["Roll Effect", "Mocked:", "Struck Down:", "Weapon Quality.", "Assailed:", "warp entity", "91-100", "was to summon", "Possessed:", "attempts to overthrow",
                               "101-120", "Devoured:"],
                         224: ["The psyker makes initial", "The psyker can now sense", "The psyker can now sort", "Three –", "Four –", "The psyker gains detailed",
                               "The psyker may plunder"]},
}
# a page with a drawn tree: only these paragraphs are text
ONLY = {("dh2-core-rulebook", 214): ["#### PsyChiC shriek", "Drawing a deep", "Prerequisite: Psy rating 3", "Action: Half Action", "Focus Power: Challenging"],
        ("dh2-core-rulebook", 202): ["#### life leeCh", "The psyker latches", "Prerequisite:", "Action:", "Effect:"],
        ("dh2-core-rulebook", 206): ["#### Winding fate", "By touching", "Prerequisite:", "Action:", "Focus Power:"],
        ("dh2-core-rulebook", 208): ["#### inferno", "Focussing his", "Prerequisite:", "Action:", "Range:"],
        ("dh2-core-rulebook", 211): ["#### shoCkWave", "The psyker uses", "Prerequisite:", "Action:", "Sustained:"],
        ("dh2-enemies-beyond", 56): ["#### Exorcism", "Many psykers", "Prerequisite:", "Action:", "#### Hammerhand", "Imbuing his"],
        ("dh2-enemies-beyond", 59): ["#### Sacrifice", "The psyker uses", "Prerequisite:", "Action:", "#### Summoning", "Drawing on his"]}
# a paragraph printed under the wrong heading: (book, page, start) -> heading it belongs to
MOVE = {("dw-markofthexenos", 36, "(which may be a Horde)"): "leechessence",
        ("bc-tome-of-fate", 51, "Willpower Damage, gains"): "pangsofmisery",
        ("dh1-ascension", 129, "Area Attack:"): "specialrulesofascendedpsychicpowers",
        ("rt-intothestorm", 194, "determine how far away"): "beacon",
        ("rt-the-navis-primer", 122, "Test to unleash"): "destructor",
        ("rt-the-navis-primer", 122, "The Eldar are a race"): "eldritchmasterytrait",
        ("rt-corerulebook", 164, "Astropathic relays are"): "astropathicrelays",
        ("rt-corerulebook", 173, "This technique is an elegant"): "forceshards",
        ("dw-corerulebook", 193, "As with all forms of divination"): "augury",
        ("dw-corerulebook", 193, "The majority of the powers"): "npcandenemypsykers",
        ("dh1-core-rulebook", 174, "you cut the time"): "psychometry",
        ("dh1-core-rulebook", 174, "When this power is manifested"): "soulsight",
        ("dh1-core-rulebook", 178, "only produces a gentle"): "telekineticshield",
        ("dh1-core-rulebook", 178, "Overbleed: For every 10 points by which you exceed the power’s Threshold, you increase the Armour"): "telekineticshield"}
RENAME = {"quiCKsliVer": "Quicksilver",                       # misprint in the heading; the table has it right
          "Basic Technique: Thought Sending": "Thought Sending", "Special Power: Astral Telepathy": "Astral Telepathy",
          "Basic Technique: Aura Reading": "Aura Reading", "basic Technique: Mind over Matter": "Mind over Matter", "THE GATE OF INFINITY": "Gate of Infinity"}
# names the general title rule gets wrong
NAMES = {"Up An' at 'Em!": "Up an' at 'Em!", "Smash Da Gitz": "Smash da Gitz", "Warptime": "Warp Time", "'Ead to 'Ead": "'Ead to 'Ead"}
# other spellings used in prerequisites -> key of the power
SPELLINGS = {"disistakintoolong": "disiztakintoolong", "upanatem": "upanatem", "mindsourge": "mindscourge"}
LABELS = [("alias", r"Alternate Names?"), ("value", r"Value|Cost"), ("prerequisites", r"Prerequisites?"), ("threshold", r"Threshold"),
          ("action", r"Focus Power Time|Focus Time|Activation Time|Action"), ("test", r"Focus Power Test|Focus Power"), ("opposed", r"Opposed"),
          ("range", r"Range"), ("sustained", r"Sustained|Sustain|Maintainable"), ("subtype", r"Subtype"), ("scale", r"Power Scale"),
          ("trees", r"Technique Trees"), ("text", r"Description|Effects?")]
LABEL_RE = re.compile(r"(?<![\w])(?:" + "|".join(f"(?P<{n}>{p})" for n, p in LABELS) + r"):\s*")
# the value of the last label runs into the text: what a value can look like
LAST = {"range": r"(?:You|Self|Unlimited|Personal|Touch|Earshot|Special|Line of Sight|10 metre radius extending from the Maiden of Pain|\(5 \+ Willpower Bonus\) radius in Metres|10 Metre Radius from the Psyker\."
                 r"|(?:up to )?\d+(?:d10)? ?(?:k?m|[Mm]etres?|VU)(?: radius)?(?:\s*[/×x]\s*(?:Willpower Bonus|Psy Rating))?(?: radius)?)"
                 r"(?: \((?:see text|You|1m x Psy Rating)\))?(?=\s+[A-Z])", "test": r"(?:None|No|(?:Opposed )?Willpower)(?=\s+[A-Z])",
        "action": r"(?:Half|Full|Free) Action", "sustained": r"(?:Yes|No)"}


# the four attack types: book -> page of the rule. They get a page of their own, which attack boxes and rules text link to.
ATTACK_RULES = {"bc-core-rulebook": 210, "ow-core-rulebook": 227, "dh2-core-rulebook": 199}
ATTACK_PAGE = "../psychic-rules/psychic-attacks.md"
BOX = "\n\n| Attack type |"                                 # how an attack box is told from other paragraphs
BOX_NAMES = {"vortexexplosion": "Vortex Explosion"}          # boxes whose name is not that of a power


def attack_rules(paras, page):
    """{"Psychic Bolt": [paragraphs], "Psychic Barrage": ..., ...} from a book's rules page."""
    at = next(n for n, (p, x) in enumerate(paras) if p == page and x.startswith("#") and key(x) == "psychicbolts")
    body = []
    for _, x in paras[at + 1:]:
        if x.startswith("#"):
            if key(x) not in ("psychicbarrage", "pyschicbarrage", "psychicstorm", "psychicblast"):
                break
            continue
        body.append(x)
    text = " ".join(body)
    starts = {"Psychic Bolt": 0, "Psychic Barrage": text.index("A Psychic Barrage is"), "Psychic Storm": re.search(r"A Psychic Storm (?:is|comprises)", text).start(),
              "Psychic Blast": text.index("A Psychic Blast detonates")}
    ends = list(starts.values())[1:] + [len(text)]
    out = {k: [text[a:b].strip()] for (k, a), b in zip(starts.items(), ends)}
    blast, dodge = re.match(r"(?s)(.*?)( Psychic Bolts of all kinds .*)?$", out["Psychic Blast"][0]).groups()
    if dodge:                                                # BC prints the dodge rule last; it is about all four
        out["Psychic Blast"] = [blast]
        out["Psychic Bolt"].append(dodge.strip())
    return out


PROFILE_RE = re.compile(r"(?i)^psychic (bolt|barrage|blast|storm) ")


def profiles(paras):
    """DH2 attack boxes ("psyChiC bolT ... / rng ... dMg ... pen ... / speCial: ...") -> one paragraph: the box's name, then a table
    whose first column is the attack type ("Psychic Blast")."""
    names = {key(x): nice(x.lstrip("# ")) for _, x in paras if x.startswith("#")} | BOX_NAMES
    out, n = [], 0
    while n < len(paras):
        p, x = paras[n]
        m = PROFILE_RE.match(x)
        v = n + 1 < len(paras) and re.match(r"(?i)rng (.+?) dmg (.+?) pen (.+)$", paras[n + 1][1])
        if not m or not v:
            out.append((p, x))
            n += 1
            continue
        sp = re.match(r"(?i)#* ?special: ?(.+)$", paras[n + 2][1])
        fix = lambda t: re.sub(r"(?i)\bself\b", "Self", re.sub(r"(?i)(?<=[\dm])\s*x\s*pr\b", " x PR", re.sub(r"(?i)\bpr\b(?!\w)", "PR", t))).replace("(i)", "(I)")      # noqa: E731
        cells = [fix(v[1]), fix(v[2]), fix(v[3]), fix(sp[1])]
        cells[3] = re.sub(r"†.*", "† Pen = current vortex radius", cells[3])
        cells[3] = ", ".join(t[:1].upper() + t[1:] for t in cells[3].split(", "))
        name = names[key(x[m.end():])]
        kind = f"Psychic {m[1].capitalize()}"
        out.append((p, f"**{name}**{BOX} Range | Damage | Pen | Special |\n|---|---|---|---|---|\n| [{kind}]({ATTACK_PAGE}#{heading_anchor(kind)}-dh2) | " + " | ".join(cells) + " |"))
        n += 3
    return out


def paragraphs(raw, rec):
    md = (raw / rec["line"] / rec["slug"] / f"{rec['slug']}-full.md").read_text()
    for page, a, b in FIX.get(rec["slug"], []):
        i, j = md.index(f"<!-- page {page} -->"), md.find(f"<!-- page {page + 1} -->")
        if a not in md[i:j]:
            raise SystemExit(f"FIX {rec['slug']} p{page}: text not found: {a[:40]!r}")
        md = md[:i] + md[i:j].replace(a, b) + md[j:]
    out = [(int(p), x.strip()) for p, b in re.findall(r"(?s)<!-- page (\d+) -->(.*?)(?=<!-- page \d+ -->|\Z)", md) for x in b.split("\n\n") if x.strip()]
    if any(b == rec["slug"] for b, _ in UNWRAP):
        joined = []
        for p, x in out:
            if (rec["slug"], p) in UNWRAP and len(x) < 90 and not x.startswith("#") and joined and joined[-1][0] == p and not joined[-1][1].startswith("#"):
                joined[-1] = (p, joined[-1][1] + " " + x)
            else:
                joined.append((p, x))
        out = joined
    if rec["slug"] == "dh1-exorcism-discipline":              # a web article: site lines out, "*Banishment* Threshold: 18" is heading and stat line
        clean = []
        for p, x in out:
            x = x.replace("&rsquo;", "’").replace("&ldquo;", "“").replace("&rdquo;", "”").replace("Ú", "†")
            if x.startswith(("Dark Reign |", "http://")):
                continue
            m = re.match(r"\*?([A-Z][A-Za-z ]+?)\*? (?=Threshold:)", x)
            clean += [(p, "#### " + m[1]), (p, x[m.end():])] if m else [(p, x)]
        out = clean
    if rec["slug"] == "dh1-core-rulebook":                    # colons missing in print
        out = [(p, re.sub(r"\bFocus Time (?=Half|Full)", "Focus Time: ", re.sub(r"^Threshold (?=\d)", "Threshold: ", x))) for p, x in out]
    return profiles(out)


def section(paras, slug, first, start, last, stop):
    """The discipline's paragraphs, junk and torn tables taken out, misplaced paragraphs moved."""
    out, on, moved = [], False, []
    for p, x in paras:
        if p < first or p > last:
            continue
        head = key(x) if x.startswith("#") else None
        if not on:
            on = head == start
            if not on:
                continue
        elif stop and head == stop:
            break
        only = ONLY.get((slug, p))
        if only is not None and not any(x.startswith(s) for s in only) and BOX not in x or JUNK.match(x) or x.startswith("|") \
                or any(x.startswith(s) for s in SKIP.get(slug, {}).get(p, [])):
            continue
        to = next((h for (b, q, s), h in MOVE.items() if (b, q) == (slug, p) and x.startswith(s)), None)
        moved.append((to, p, x)) if to else out.append((p, x))
    for to, p, x in moved:
        n = next(n for n, (_, y) in enumerate(out) if y.startswith("#") and key(y) == to)
        n = next((k for k in range(n + 1, len(out)) if out[k][1].startswith("#")), len(out))
        out.insert(n, (p, x))
    return [(p, f"**{nice(x.lstrip('# '))}:**") if x.startswith("#") and key(x) in INSIDE else (p, x) for p, x in out]


def parse(body):
    """(fields, [text paragraphs]) of one entry, or None if there is no stat line in it."""
    fields, text = {}, []
    for x in body:
        ms = [m for m in LABEL_RE.finditer(x)]
        if "text" in fields or not ms or not fields and not re.search(r"(?i)(?:range|sustain\w*|focus power(?: test)?|value|action|prerequisites?):", x):
            text.append(x)
            continue
        if "range" in fields and ms[0].start() > 0:           # a colon inside the running text
            text.append(x)
            continue
        names = [m.lastgroup for m in ms]                     # a label that comes twice is running text the second time
        ms = ms[:next((i for i, n in enumerate(names) if n in names[:i]), len(ms))]
        if ms[0].start() > 0:                                 # DH2: a sentence of colour, then "Value: 200 xp"
            text.append(x[:ms[0].start()].strip())
        for m, n in zip(ms, ms[1:] + [None]):
            name, v = m.lastgroup, x[m.end():n.start() if n else len(x)].strip()
            if name == "text":
                text.append(x[m.end():].strip())
                fields["text"] = True
                break
            if n is None and name in LAST:
                k = re.match(LAST[name], v)
                if k and v[k.end():].strip():
                    text.append(v[k.end():].strip())
                    v = k[0]
            fields[name] = v.rstrip(".").strip().replace("Psy raging", "Psy rating").replace("Willpoower", "Willpower")       # misprints
    return ({k: v for k, v in fields.items() if k != "text"}, text) if len(set(fields) - {"text"}) >= 2 else None


# a list the two-column layout ran together: (book, heading) -> its text
RETYPED = {("dw-corerulebook", "Starting Psychic Powers"): [
    "A Rank 1 Librarian begins play with any three Psychic Powers chosen from the following list:", "- Augury", "- Avenger", "- Inspire", "- Iron Arm", "- Reading",
    "- Short-Range Telepathy", "- Smite", "These powers are gained as part of character creation and do not the cost the Librarian any Experience Points to acquire."]}
# powers with a similar name and purpose that keep pages of their own (user decision 2026-12-23)
SEE_ALSO = [("Astral Telepathy", "Astrotelepathy"), ("Psychic Scream", "Psychic Shriek"), ("Telekinetic Shield", "Telekine Shield"),
            ("Regeneration", "Regenerate"), ("Shroud of Sorrow", "Veil of Sorrow"), ("Crystal Prophet", "Crystal Seer"), ("Decree of Doom", "Doom"), ("Wind of Chaos", "Stream of Corruption")]


def opened_by(tree, name):
    """The powers that open this one; any one of them is enough. DH2 p. 200: trace a line "from the top-most power down to the
    desired power" through powers the character has. So a line is followed down or sideways (same row), never up."""
    y = tree["height"]
    down = lambda a, b: y[b] > y[a] - 40                                                    # noqa: E731
    seen, todo = {name}, [tree["top"]]
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.add(n)
            todo += [m for a, b in tree["links"] if n in (a, b) for m in (a, b) if m != n and down(n, m)]
    near = [b if a == name else a for a, b in tree["links"] if name in (a, b)]
    return [n for n in near if n in seen and down(n, name)] if name != tree["top"] else []


PROFILE = r"Activation Time|Maintainable|Range|Sustained|Focus Power Test|Power Scale|Technique Trees|Special"
PROFILE_NOTE = {("rt-the-fringe-is-yours", "Phantasmancy"): [
    "_Note: the paragraph above is printed this way. \u201cHigh Psykana\u201d is carried over from that Discipline and means Phantasmancy; \u201cVeil of Tears\u201d is the power the book itself heads Veil of Sorrow._"]}


NAVIS = "rt-the-navis-primer"
MASTERY = "Eldritch Mastery (Trait)"                         # printed once, in the entry of the Warlock; the Farseer and the Void Dreamer have it too
MASTERY_OF = ("Eldar Farseer", "Eldar Void Dreamer", "Eldar Warlock")
MASTERY_TEXT = ["Eldar Farseers, Void Dreamers and Warlocks have the Trait [Eldritch Mastery](../traits/eldritch-mastery.md), which changes how they make Focus Power Tests. In short; the full rules are on the page of the Trait:",
                "- **Fettered:** half the Psy Rating (rounded up), but the Test succeeds without a roll, with Degrees of Success equal to the Psy Rating minus 1d5 (minimum 0).",
                "- **Unfettered:** the full Psy Rating; doubles or a failed Test mean a roll on Psychic Phenomena.",
                "- **Push:** up to +4 Psy Rating; doubles or a failed Test mean a roll on Perils of the Warp, at +15 per point added."]
# lines under the title of a discipline page
DISC_NOTE = {
    "Eldar Farseer": "See also: [Eldar Voidsinger](eldar-voidsinger.md), the personal powers of one Farseer in Deathwatch.",
    "Eldar Voidsinger": "These are the personal powers of one Farseer, [Erandel Voidsinger](../npcs/erandel-voidsinger.md). Crystal Prophet and Decree of Doom are her versions of Crystal Seer and Doom in the discipline "
                        "[Eldar Farseer](eldar-farseer.md); Twist Fate has no counterpart there."}
POWER_NOTE = {("dw-outerreach", "Crystal Prophet"): "_Note: “Crystal Seer” in this text is printed that way; it means Crystal Prophet itself. Crystal Seer is the Farseer power of The Navis Primer._"}


def profile_lines(text):
    """A discipline's own stat line, run together in one paragraph: a list item per label."""
    out = []
    for t in text:
        if t.startswith("Activation Time:"):
            out += [re.sub(rf"^({PROFILE}):", r"- **\1:**", x) for x in re.split(rf" (?=(?:{PROFILE}): )", t)]
        else:
            out.append(t)
    return out


def spaced(text):
    """Blank line after each paragraph, none between list items."""
    out = []
    for n, t in enumerate(text):
        out.append(t)
        if not (t.startswith("- ") and n + 1 < len(text) and text[n + 1].startswith("- ")):
            out.append("")
    return out


def rounds(text):
    """'Round 1 (Contact) Information: ...', '• Thought Reading: ...', 'One Success: ...' on lines of their own."""
    out = []
    for t in text:
        if BOX in t:
            out.append(t)
            continue
        t = re.sub(r"(?<=[–-]\d0) (?=If the [Pp]syker (?:passes|successfully))", "\n", t)
        t = re.sub(r"\s*(Round \d) \(([^)]*)\)\s*(?:Information: )?", r"\n- **\1 (\2):** ", t)
        t = re.sub(r"\s*• ?([A-Z][\w ]+): (?![+–-])", r"\n- **\1:** ", t)
        t = re.sub(r"\s*• ?(?=[A-Z])", "\n- ", t)               # any other bullet
        t = re.sub(r"(?<=\.) (?=If the psyker fails the Willpower [Tt]est to sustain the vortex)", "\n", t)     # text after the list
        t = re.sub(r"\s*((?:One|Two|Three|Four or More) Success(?:es)?): ", r"\n- **\1:** ", t)
        t = re.sub(r"(?<=[.!?)”]) (?=Overbleed: )", "\n", t)
        t = re.sub(r"^(Overbleed|Major Reprogramming|Psychic Phenomena):", r"**\1:**", t)
        t = re.sub(r" (The Danger of Paradox):", r"\n\n**\1:**", t)
        t = re.sub(r" (?=Untouchables, mindless creatures)", "\n", t) if "\n- **" in t else t      # RT Mind Scan: general text after the list
        for z in (z.strip() for z in t.split("\n")):
            if z.startswith("Information: ") and out and re.fullmatch(r"- \*\*Round .*:\*\*", out[-1]):
                out[-1] += " " + z.removeprefix("Information: ")
            elif z:
                out.append(z)
    return out


def dw_tables(paras, first, last):
    """DW Core: ({power: xp cost and prerequisites}, {power: results table}) from the tables on the discipline's pages."""
    facts, results, caption = {}, {}, ""
    for p, x in paras:
        if not first <= p <= last:
            continue
        if x.startswith("Table "):
            caption = x
        elif x.startswith("|"):
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in x.split("\n")]
            if rows[0][0] == "Power":
                facts |= {re.sub("^the", "", key(r[0])): {"value": r[1], "prerequisites": r[2].replace("—", "")} for r in rows[2:]}
            else:
                results[key(caption.split(":", 1)[-1])] = {"caption": caption, "header": rows[0], "rows": rows[2:]}
    return facts, results


def collect(args, meta, tables):
    powers, about, extra, seen_tables = {}, {}, {}, set()
    for disc, books in DISCIPLINES.items():
        for slug, first, start, last, stop in books:
            rec = meta[slug]
            paras = paragraphs(args.raw_dir, rec)
            sec = section(paras, slug, first, start, last, stop)
            heads = [n for n, (_, x) in enumerate(sec) if x.startswith("#")] + [len(sec)]
            basic, group = None, None
            facts_dw, tables_dw = dw_tables(paras, first, last) if slug == "dw-corerulebook" else ({}, {})
            for a, b in zip(heads, heads[1:]):
                page, name = sec[a][0], nice(RENAME.get(sec[a][1].lstrip("# "), sec[a][1].lstrip("# ")))
                name = RENAME.get(name, name)
                body = [x for _, x in sec[a + 1:b]]
                name, tag = re.subn(r"\s*\[corruption\]", "", name, flags=re.I)
                name = re.sub(r"(?i)^basic technique\s*:\s*", "", name)
                rank = re.match(r"Rank (\d): (.*)", name)          # DH1 Ascension: three abilities under each Ascended Power
                name = NAMES.get(name, name[:1].upper() + name[1:])
                if rank:
                    name = NAMES.get(nice(rank[2]), nice(rank[2]))
                elif sec[a][1].startswith("## "):
                    group = name
                first_ = parse(body)
                if first_ and "scale" in first_[0]:            # RT: a discipline's own stat line is that of its basic technique
                    basic = first_[0]
                    if slug in SCALE_ON_PAGE:
                        extra.setdefault(disc, []).append((slug, page, f"The {disc} Discipline", profile_lines(whole(body)) + PROFILE_NOTE.get((slug, disc), [])))
                    continue
                got = parse(whole(body)) if a or start in POWER_STARTS else None
                if a == 0 and not got or key(sec[a][1]) == start and not got:
                    if body:
                        about.setdefault(disc, []).append((slug, page, whole(body)))
                    continue
                if sec[a][1].lstrip("# ").lower().replace(" :", ":").startswith("basic technique:"):
                    got = ({k: v for k, v in basic.items() if k != "trees"}, whole(body))
                    got[1].append("**Power Scale:** " + got[0].pop("scale") + ".")
                    got[0]["value"] = "with the Discipline"
                if not got and slug == "rt-converted-dark-heresy-psychic-powers" and any("identical to RT entry" in x or x.startswith("Overbleed") for x in body):
                    got = ({}, whole(body))                   # an addition to a power of the RT core book
                if not got:
                    if body:
                        extra.setdefault(disc, []).append((slug, page, name, RETYPED.get((slug, name)) or rounds(whole(body))))
                    continue
                f, text = got
                if rank:
                    f["prerequisites"] = f"Ascended Psychic Power ({group})"
                    f.setdefault("value", "with the Talent")
                if tag:
                    text.append("The book marks this power [Corruption].")
                f |= {k: v for k, v in facts_dw.get(re.sub("^the", "", key(name)), {}).items() if v}
                app = {"line": rec["line"], "slug": slug, "page": page, "authority": rec["authority"], "priority": rec["priority"], "printed": name,
                       "discipline": disc, "text": rounds(whole_sentences(text)), "tables": [], **f}
                for k, t in tables.items():
                    if k == f"{slug}|{name}":
                        seen_tables.add(k)
                        app["tables"] = t
                if not app["tables"] and key(name) in tables_dw:
                    app["tables"] = [tables_dw[key(name)]]
                powers.setdefault(key(name), {"name": name, "apps": []})["apps"].append(app)
            for page, h, shown in ABOUT.get((slug, disc), []):
                n = next(n for n, (p, x) in enumerate(paras) if p == page and x.startswith("#") and key(x) == h)
                body = []
                while n + 1 < len(paras) and not paras[n + 1][1].startswith("#"):
                    n += 1
                    body.append(paras[n][1])
                if shown:
                    extra.setdefault(disc, []).append((slug, page, shown, whole(body)))
                else:
                    about.setdefault(disc, []).append((slug, page, whole(body)))
    old = [x for x in extra["Eldar Warlock"] if x[2] == MASTERY]
    if len(old) != 1:
        raise SystemExit(f"{MASTERY}: found {len(old)} times")
    extra["Eldar Warlock"].remove(old[0])
    for d in MASTERY_OF:
        extra.setdefault(d, []).append((NAVIS, old[0][1], MASTERY, MASTERY_TEXT))
    for (b, n), note in POWER_NOTE.items():
        next(a for a in powers[key(n)]["apps"] if a["slug"] == b)["text"].append(note)
    for x in SINGLE:
        rec = meta[x["book"]]
        run = " ".join(t for p, t in paragraphs(args.raw_dir, rec) if x["page"] <= p <= x["page"] + 1 and not t.startswith(("#", "|", "<!--")))
        i = run.find(x["first"])
        j = run.find(x["last"], i)
        if i < 0 or j < 0:
            raise SystemExit(f"single_powers.json: {x['book']} p{x['page']} {x['name']}: {'first' if i < 0 else 'last'} words not found")
        chunk = run[i:j + len(x["last"])]
        f, text = parse([chunk]) or ({}, [chunk])
        if x.get("intro"):
            text.insert(0, x["intro"])
        text += x.get("add", [])
        app = {"line": rec["line"], "slug": x["book"], "page": x["page"], "authority": rec["authority"], "priority": rec["priority"], "printed": x["name"],
               "discipline": x["discipline"], "text": rounds(text), "tables": [], **f, **x.get("set", {})}
        powers.setdefault(key(x["name"]), {"name": x["name"], "apps": []})["apps"].append(app)
    for page, names in GUIDE_PAGES.items():
        for n in names:
            a = next(a for a in powers[key(n)]["apps"] if a["slug"] == GUIDE_OF)
            powers[key(n)]["apps"].append(a | {"slug": GUIDE, "page": page, "authority": meta[GUIDE]["authority"], "priority": meta[GUIDE]["priority"], "value": "500 xp",
                                               "text": list(a["text"])})
    left = {k for k in tables if k != "_comment" and "|" in k and not k.endswith("|*")} - seen_tables
    if left:
        raise SystemExit(f"power_tables.json: no such power: {sorted(left)}")
    return powers, about, extra


def whole(body):
    """Rejoin sentences cut by a column or page break; label lines stay apart."""
    out = []
    for x in body:
        if BOX in x or out and re.match(r"[–—-] ?[A-Z]", out[-1]) and len(out[-1]) < 120 and re.match(r"[A-Z]", x):      # who said the quote above; the text starts here
            out.append(x)
            continue
        if out and not re.search(r"[.!?:;)”’\"|]$", out[-1]) and not LABEL_RE.match(x) and not LABEL_RE.match(out[-1]):
            out[-1] += " " + x
        elif out and not re.search(r"[.!?:;)|]$", out[-1]) and re.match(r"[a-z]", x):
            out[-1] += " " + x
        else:
            out.append(x)
    return out


def fill(app, facts, used):
    """Values a book prints in its overview table and not in the entry. A "note" goes under the text."""
    k0 = f"{app['slug']}|{app['printed']}"
    used.add(k0)
    for k, v in facts.get(k0, {}).items():
        if k == "note":
            app["text"].append(v)
        else:
            app.setdefault(k, v)


def same_text(a, b):
    """Reprint: same words but for misprints, and every number the same."""
    ta, tb = (re.sub(r"[^a-z0-9 ]", "", " ".join(x["text"]).lower()) for x in (a, b))
    return re.findall(r"\d+", ta) == re.findall(r"\d+", tb) and difflib.SequenceMatcher(None, ta, tb, autojunk=False).ratio() > 0.985


def table_md(t):
    return [f"**{t['caption']}**", "", "| " + " | ".join(t["header"]) + " |", "|" + "---|" * len(t["header"])] \
        + ["| " + " | ".join(r) + " |" for r in t["rows"]] + [""] + [x for n in t.get("notes", []) for x in (n, "")]


class Linker:
    def __init__(self, out, powers):
        self.t = {}
        for f in sorted((out / "talents").glob("*.md")):
            self.t[key(page_title(f.read_text()))] = f"../talents/{f.name}"
        self.t |= {k: f"{p['slug']}.md" for k, p in powers.items()}

    def __call__(self, v):
        def one(s):
            if re.search(r" (?:OR|AND) ", s):
                return "".join(x if x in (" OR ", " AND ") else one(x) for x in re.split(r"( (?:OR|AND) )", s))
            for k in (key(s), SPELLINGS.get(key(s)), key(re.sub(r"\s*\(.*", "", s))):
                if k in self.t and not re.search(r"\d", s):
                    return f"[{s}]({self.t[k]})"
            return s
        return ", ".join(one(x.strip()) for x in v.split(",")) if v else "—"


def test_of(a):
    if a.get("threshold"):
        return f"Threshold {a['threshold']}"
    if a.get("opposed"):
        return {"Yes": "Opposed", "No": "Not opposed"}[a["opposed"]]
    return re.sub(r"\b(Test|test)\b", "", a.get("test", "—")).replace(" ;", ";").strip() or "—"


def cost_of(a):
    v = re.sub(r"\s*xp$", "", a.get("value", ""), flags=re.I)
    return v if v.startswith("Free (") else v.split(" (")[0] if v else "—"      # "Free (300 xp)": free for some, a price for others


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    data = json.loads((ROOT / "data/power_tables.json").read_text())
    tables, facts = data["tables"], data["facts"]
    trees = json.loads((ROOT / "data/power_trees.json").read_text())
    for books in DISCIPLINES.values():
        books.sort(key=lambda b: (LINE_ORDER.index(meta[b[0]]["line"]), meta[b[0]]["priority"]))
    powers, about, extra = collect(args, meta, tables)
    dirs = [args.out / "psychic-powers", args.out / "psychic-disciplines", args.out / "psychic-rules"]
    previous = snapshot(dirs)
    taken = {f.stem for f in args.out.rglob("*.md") if f.parent not in dirs} | {disc_slug(d) for d in DISCIPLINES}
    today, used = dt.date.today().isoformat(), set()
    for p in powers.values():
        plain = slugify(ascii_(p["name"]))       # Déjà Vu -> deja-vu
        p["slug"] = plain + ("-power" if plain in taken else "")
        for a in p["apps"]:
            fill(a, facts, used)
        p["apps"].sort(key=lambda a: (LINE_ORDER.index(a["line"]), a["priority"], a["page"]))
    if set(facts) - used:
        raise SystemExit(f"power_tables.json facts: no such power: {sorted(set(facts) - used)}")
    for d in dirs[:2]:                                       # only now: a failed check leaves the old pages alone
        shutil.rmtree(d, ignore_errors=True)
    for n in ("psychic-attacks", familiar_rules.PAGE):       # the other pages there belong to build_psychic_rules_pages.py
        (dirs[2] / f"{n}.md").unlink(missing_ok=True)
    link = Linker(args.out, powers)
    lab = lambda a: source_label(a, meta) + not_official(a, meta)                                                   # noqa: E731
    book = lambda t, slug: re.sub(r"\((p\. \d+)\)", lambda m: f"({lab({'slug': slug, 'line': meta[slug]['line']})}, {m[1]})", t)      # noqa: E731
    access = lambda a: book(ACCESS_POWER.get((a["slug"], a["printed"])) or ACCESS.get((a["slug"], a["discipline"]), ACCESS.get(a["slug"], "")).format(d=a["discipline"]), a["slug"])      # noqa: E731
    page_of = lambda n: f"[{n}]({powers[key(n)]['slug']}.md)"                                # noqa: E731

    def needs(a):
        """Prerequisites cell; for DH2 with the powers that open this one in the discipline tree."""
        own = link(re.sub(r"^None$", "", a.get("prerequisites", "")))
        tree = trees.get(a["discipline"])
        if not tree or tree["book"] != a["slug"]:
            return own
        by = opened_by(tree, a["printed"])
        if not by and a["printed"] != tree["top"]:
            raise SystemExit(f"{a['printed']}: not in the {a['discipline']} tree")
        way = "top of the tree, no power needed" if not by else ("one of: " if len(by) > 1 else "") + ", ".join(page_of(n) for n in by)
        return way if own == "—" else f"{own}; {way}"

    for p in powers.values():
        apps = p["apps"]
        lines = [x for x in LINE_ORDER if any(a["line"] == x for a in apps)]
        discs = list(dict.fromkeys(a["discipline"] for a in apps))
        fan = all(a["authority"] == "fan" for a in apps)
        alias = list(dict.fromkeys(n.strip() for a in apps for n in a.get("alias", "").split(",") if n.strip()))
        out = ["---", f"title: {json.dumps(p['name'], ensure_ascii=False)}", f"slug: {p['slug']}", "type: psychic-power", f"created: {today}", f"updated: {today}",
               f"lines: [{', '.join(lines)}]", f"tags: [{', '.join(['psychic-power'] + [slugify(d) for d in discs] + ['line-' + x for x in lines] + (['fan-made'] if fan else []))}]", "sources:"]
        out += [f'  - "{a["line"]}/{a["slug"]} p{a["page"]}"' for a in apps]
        if alias:
            out.append("aliases: [" + ", ".join(json.dumps(x, ensure_ascii=False) for x in alias) + "]")
        out += ["---", "", f"# {p['name']}", ""]
        if fan:
            out += [f"> **Fan-made:** this power is not from an official rulebook. It appears only in {' and '.join(dict.fromkeys(source_label(a, meta) for a in apps))}.", ""]
        out += ["Discipline: " + ", ".join(f"[{d}](../psychic-disciplines/{disc_slug(d)}.md)" for d in discs), ""]
        out += ["## Stats by game line", "", "| Source | Page | Authority | XP cost | Prerequisites | Action | Focus Power | Range | Sustained | Subtype |", "|" + "---|" * 10]
        for a in apps:
            cells = [source_label(a, meta), str(a["page"]), a["authority"], cost_of(a), needs(a), a.get("action", "—"), test_of(a),
                     a.get("range", "—"), a.get("sustained", "—"), a.get("subtype", "—")]
            out.append("| " + " | ".join(md_cell(c) for c in cells) + " |")
        out += ["", "## Who can take it", ""] + list(dict.fromkeys(f"- **{LINE_SHORT[a['line']]}:** {access(a)}" for a in apps)) + ["", "## Rules text", ""]
        shown = []                                            # reprints are named under the entry they repeat
        for a in apps:
            first = next((b for b in shown if b["line"] == a["line"] and same_text(a, b)), None)
            if first:
                first["also"].append(a)
            else:
                a["also"] = []
                shown.append(a)
        for a in shown:
            twice = sum(b["line"] == a["line"] for b in shown) > 1      # two books of one line: say which
            out += [f"### {LINE_NAMES[a['line']]}" + (f": {lab(a).removeprefix(LINE_SHORT[a['line']] + ' ')}" if twice else ""), ""]
            text, linked = [], a["slug"] not in ATTACK_RULES and a["line"] not in ("bc", "ow", "dh2")
            for t in a["text"]:
                if not linked and BOX not in t and re.search(r"\bPsychic (?:Bolt|Barrage|Storm|Blast)\b", t):
                    t = re.sub(r"\bPsychic (?:Bolt|Barrage|Storm|Blast)\b", lambda m: f"[{m[0]}]({ATTACK_PAGE}#{heading_anchor(m[0])}-{a['line']})", t, count=1)
                    linked = True
                text.append(t)
            out += spaced(text)
            for t in a["tables"]:
                out += table_md(t)
            if a.get("alias"):
                out += [f"Also known as: {a['alias']}.", ""]
            out += [f"_Source: {lab(a)}, p. {a['page']}_", ""]
            if a["also"]:
                out += ["Same text in: " + "; ".join(f"{lab(b)}, p. {b['page']}" for b in a["also"]) + ".", ""]
        also = [y if x == p["name"] else x for x, y in SEE_ALSO if p["name"] in (x, y)]
        if also:
            out += ["## See also", ""] + [f"- {page_of(n)}" for n in also]
        f = dirs[0] / f"{p['slug']}.md"
        write_page(f, "\n".join(out).rstrip() + "\n", previous.get(f))
    for disc, books in DISCIPLINES.items():
        listed = {b[0] for b in books}
        more = {}
        for p in powers.values():
            for a in p["apps"]:
                if a["discipline"] == disc and a["slug"] not in listed:
                    more[a["slug"]] = min(a["page"], more.get(a["slug"], 9999))
        books = sorted(books + [(b, q, None, q, None) for b, q in more.items()], key=lambda b: (LINE_ORDER.index(meta[b[0]]["line"]), meta[b[0]]["priority"]))
        fan = all(meta[b[0]]["authority"] == "fan" for b in books)
        mine = sorted((p for p in powers.values() if any(a["discipline"] == disc for a in p["apps"])), key=lambda p: p["name"])
        lines = [x for x in LINE_ORDER if any(a["line"] == x and a["discipline"] == disc for p in mine for a in p["apps"])]
        slug = disc_slug(disc)
        out = ["---", f"title: {json.dumps(disc)}", f"slug: {slug}", "type: psychic-discipline", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]",
               f"tags: [{', '.join(['psychic-discipline'] + ['line-' + x for x in lines] + (['fan-made'] if fan else []))}]", "sources:"] + [f'  - "{meta[b[0]]["line"]}/{b[0]} p{b[1]}"' for b in books]
        out += ["---", "", f"# {disc}", ""] + ([f"> **Fan-made:** this discipline is not from an official rulebook. It appears only in {' and '.join(dict.fromkeys(source_label({'slug': b[0], 'line': meta[b[0]]['line']}, meta) for b in books))}.", ""] if fan else [])
        out += [f"{len(mine)} power{'s' if len(mine) != 1 else ''} in {len(lines)} game line{'s' if len(lines) > 1 else ''}."
                + (" A number is the xp cost." if lines != ["dh1"] else "") + (" DH1 has no cost per power, so its column gives the Threshold (T)." if "dh1" in lines else ""), "",
                *([DISC_NOTE[disc], ""] if disc in DISC_NOTE else []), "## Powers", "", "| Power | " + " | ".join(LINE_SHORT[x] for x in lines) + " |", "|" + "---|" * (len(lines) + 1)]
        for p in mine:
            row = []
            for x in lines:
                a = next((a for a in p["apps"] if a["line"] == x and a["discipline"] == disc), None)
                mark = " (fan)" if a and a["authority"] == "fan" and not fan else ""
                row.append("" if not a else f"T {a['threshold']}" if a.get("threshold") else cost_of(a) if cost_of(a)[0].isdigit() else {"with the Discipline": "basic"}.get(a.get("value"), cost_of(a).lower()))
                row[-1] += mark
            out.append(f"| [{p['name']}](../psychic-powers/{p['slug']}.md) | " + " | ".join(row) + " |")
        out += ["", "## Who can take them", ""] + list(dict.fromkeys(f"- **{LINE_SHORT[meta[b[0]]['line']]}:** {book(ACCESS.get((b[0], disc), ACCESS.get(b[0], '')).format(d=disc), b[0])}" for b in books)) + [""]
        tree = trees.get(disc)
        if tree and any(b[0] == tree["book"] for b in books):
            src = lab({"slug": tree["book"], "line": meta[tree["book"]]["line"]})
            to = lambda n: f"[{n}](../psychic-powers/{powers[key(n)]['slug']}.md)"           # noqa: E731
            out += ["## Discipline tree (DH2)", "", "A power is open once you have any one of the powers beside it, and meet its other prerequisites. At a fork, the power above opens every power below it.", "",
                    "| Power | Needs one of |", "|---|---|"]
            order = [tree["top"]]
            for n in order:
                order += [m for a, b in tree["links"] if n in (a, b) for m in (a, b) if m not in order]
            out += [f"| {to(n)} | {', '.join(to(m) for m in opened_by(tree, n)) or 'Nothing: top of the tree'} |" for n in order]
            out += ["", f"_Source: {src}, p. {tree['page']}. The book only draws the tree; this list was read from the lines of the drawing._", ""]
        # everything a book says about the discipline stands together, books in line order
        parts = [(b2, page, None, body) for b2, page, body in about.get(disc, [])] + extra.get(disc, [])
        out += ["## What each book says", ""]
        for b2 in dict.fromkeys(b[0] for b in books):
            src = lab({"slug": b2, "line": meta[b2]["line"]})
            mine_ = sorted((t for t in parts if t[0] == b2), key=lambda t: (t[2] is not None, t[1]))
            out += [f"### {src}", ""] if mine_ else []
            for _, page, name, body in mine_:
                out += ([f"#### {name}", ""] if name else []) + spaced(body)
                for t in tables.get(f"{b2}|{name}|*", []):
                    out += table_md(t)
                out += [f"_Source: {src}, p. {page}_", ""]
        f = dirs[1] / f"{slug}.md"
        write_page(f, "\n".join(out).rstrip() + "\n", previous.get(f))
    title = "Psychic Attacks"
    out = ["---", f"title: {json.dumps(title)}", "slug: psychic-attacks", "type: psychic-rules", f"created: {today}", f"updated: {today}", "lines: [bc, ow, dh2]",
           "tags: [psychic-rules, line-bc, line-ow, line-dh2]", "sources:"] + [f'  - "{meta[b]["line"]}/{b} p{p}"' for b, p in ATTACK_RULES.items()]
    out += ["---", "", f"# {title}", "", "Many attack powers are one of four types: Psychic Bolt, Barrage, Storm or Blast. The type says how many hits the power makes and who is hit.", ""]
    for b, page in ATTACK_RULES.items():
        src = lab({"slug": b, "line": meta[b]["line"]})
        out += [f"## {src}", ""]
        for kind, body in attack_rules(paragraphs(args.raw_dir, meta[b]), page).items():
            out += [f"### {kind} ({LINE_SHORT[meta[b]['line']]})", ""] + spaced(body)
        out += [f"_Source: {src}, p. {page}_", ""]
    f = dirs[2] / "psychic-attacks.md"
    write_page(f, "\n".join(out).rstrip() + "\n", previous.get(f))
    b = familiar_rules.BOOK
    src = lab({"slug": b, "line": meta[b]["line"]})
    out = ["---", 'title: "Psychic Familiars"', f"slug: {familiar_rules.PAGE}", "type: psychic-rules", f"created: {today}", f"updated: {today}", "lines: [rt]", "tags: [psychic-rules, line-rt]", "sources:"]
    out += [f'  - "rt/{b} p{p}"' for p in range(109, 114)] + ["---", "", "# Psychic Familiars", ""]
    out += familiar_rules.body(load(args.raw_dir, meta[b]), between, by_starts, talents_and_traits) + [f"_Source: {src}, p. 109–113_"]
    f = dirs[2] / f"{familiar_rules.PAGE}.md"
    write_page(f, "\n".join(out).rstrip() + "\n", previous.get(f))
    print(f"{len(powers)} power pages from {sum(len(p['apps']) for p in powers.values())} entries, {len(DISCIPLINES)} discipline pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
