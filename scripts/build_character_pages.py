"""build_character_pages.py -- character creation and advancement of all six lines: entities/character-creation/ with an index.

From the character creation and career chapters of the core rulebooks. The sections stay in the order of the book; SWITCH says where another wiki page starts.
Sections that already have a page of their own (home worlds, careers, archetypes, specialities, elite advances) are in DROP. Every entry of the tables
below has to fit, or the build stops. --check writes nothing and prints the outline, what is left out, and paragraphs that look cut.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_chapter_creation import BOOK as ROB, codex_demeanours  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_item_pages import slugify, source_label  # noqa: E402
from build_rules_pages import QUOTE, md, name_of, sq, table_md, unrolled  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import write_page  # noqa: E402

DH1, RT, DW, BC, OW, DH2 = BOOKS = ["dh1-core-rulebook", "rt-corerulebook", "dw-corerulebook", "bc-core-rulebook", "ow-core-rulebook", "dh2-core-rulebook"]
LINE = {b: b.split("-")[0] for b in BOOKS}
LONG = {"dh1": "Dark Heresy (1st ed.)", "rt": "Rogue Trader", "dw": "Deathwatch", "bc": "Black Crusade", "ow": "Only War", "dh2": "Dark Heresy (2nd ed.)"}
RANGES = {DH1: [(13, 14), (23, 25), (29, 38), (41, 44)], RT: [(13, 16), (31, 35), (37, 39)], DW: [(23, 35), (57, 60)], BC: [(47, 54), (71, 79), (83, 89)],
          OW: [(73, 76), (101, 110)], DH2: [(28, 32), (79, 88)]}

# (book, page, heading as extracted) -> title, with "## " for a main heading; None: the text goes on under the heading before
RENAME = {
    (DH1, 13, "Chapter 1:"): None, (DH1, 13, "Character"): None, (DH1, 13, "Creation"): None, (DH1, 13, "Creating your"): "## Creating Your Acolyte", (DH1, 13, "Acolyte I"): None, (RT, 13, "Creating your Explorer"): "## Creating Your Explorer",
    (DH1, 14, "Homeworld"): "## Stage One: Home World", (DH1, 14, "Stage One:"): None,
    (DH1, 23, "Stage Two"): None, (DH1, 23, "Generate Characteristics"): "## Stage Two: Generate Characteristics", (DH1, 24, "Generating Charactersitics"): None,
    (DH1, 25, "Stage Three:"): None, (DH1, 25, "Determine Career Path"): "## Stage Three: Determine Career Path",
    (DH1, 29, "Stage Four:Spend"): "## Stage Four: Spend Experience Points, Buy Equipment", (DH1, 29, "Experience Points,"): None, (DH1, 29, "Buy Equipment"): None,
    (DH1, 29, "Fate Points"): None, (DH1, 29, "Movement"): None, (DH1, 29, "Starting Wealth, Monthly Income & O Buying Equip&t"): None, (DH1, 29, "Wounds"): None, (DH1, 29, "Monthly Income"): None,
    (DH1, 29, "STARTING WEALTH, MONTHLY INCOME & BUYING EQUIPMENT"): "Starting Wealth and Buying Equipment",
    (DH1, 30, "EEqQUuIiPpMmEeNnTt"): None, (DH1, 30, "Starting Experience"): None, (DH1, 30, "Quick Play Characters"): None, (DH1, 30, "Adept"): None, (DH1, 30, "Cleric"): None,
    (DH1, 31, "Stage Five Bringing your Character to Life"): "## Stage Five: Bringing Your Character to Life", (DH1, 31, "Gender"): None, (DH1, 31, "T Appearance"): None,
    (DH1, 32, "The Past"): None, (DH1, 32, "—Imperial World— —Void Born—"): None, (DH1, 36, "Nature NATURE"): "Nature",
    (DH1, 36, "What Does the Inquisition Mean"): "What Does the Inquisition Mean to You?", (DH1, 36, "to You?"): None,
    (DH1, 37, "NNAaMmEe"): "Names", (DH1, 37, "TYPES OF NAME"): "Types of Name", (DH1, 38, "Stage Six Play the Game"): "## Stage Six: Play the Game",
    (DH1, 41, "Chapter II:"): None, (DH1, 41, "Getting"): None, (DH1, 41, "Career Paths"): "## Career Paths", (DH1, 41, "ETTING G TARTED S"): "Getting Started",
    (DH1, 42, "Characteristic CAREER PATH FORMAT Advance"): None, (DH1, 42, "Character Advancements"): "## Character Advancements", (DH1, 42, "CHARACTERISTIC ADVANCE"): "Characteristic Advances",
    (DH1, 42, "Ranks"): None, (DH1, 43, "Ranks"): None, (DH1, 43, "Skill and"): None, (DH1, 43, "Yalent Advances"): None, (DH1, 43, "Buying An Advance"): None, (DH1, 43, "BUYING AN ADVANCE"): "Buying an Advance",
    (RT, 14, "stage 5: PRofIt factoR"): "Stage 5: Profit Factor and Ship Points", (RT, 14, "aNd shIP PoINts"): None,
    (RT, 33, "WhY aRe You a leadeR aBoaRd a Rogue tRadeR Vessel?"): "Why Are You a Leader Aboard a Rogue Trader Vessel?", (RT, 35, "daRk heResY chaRacteRs aNd Rogue tRadeR"): "Dark Heresy Characters and Rogue Trader",
    (RT, 37, "Chapter II: Career Paths"): "## Career Paths", (RT, 38, "CHARACTER ADVANCEMENTS"): "## Character Advancements", (RT, 38, "chaRacteRIstIc adVaNce"): "Characteristic Advances",
    (RT, 38, "Rogue Trader Characteristic Advance Scheme"): None,
    (DW, 23, "Creating your Deathwatch Space Marine"): "## Creating Your Deathwatch Space Marine", (DW, 24, "OTHER CHAPTERS"): "Other Chapters and Custom Chapters", (DW, 24, "AND CUSTOM CHAPTERS"): None,
    (DW, 25, "STAGE 4: MOVEMENT, WOUNDS, FATE,"): "Stage 4: Movement, Wounds, Fate, and Experience Points", (DW, 25, "AND EXPERIENCE POINTS"): None,
    (DW, 28, "STAGE 4: MOVEMENT, WOUNDS, FATE,"): "## Stage 4: Movement, Wounds, Fate, and Experience Points", (DW, 28, "AND EXPERIENCE POINTS"): None, (DW, 33, "Demeanours"): "## Demeanours",
    (DW, 57, "Chapter II: Specialities"): "## Specialities", (DW, 58, "CHARACTER ADVANCEMENTS"): "## Character Advancements", (DW, 58, "CHARACTERISTIC ADVANCE"): "Characteristic Advances",
    (DW, 58, "Deathwatch Tactical Marine Advance Scheme"): None,
    (BC, 47, "CREATING A HERETIC"): "## Creating a Heretic", (BC, 50, "Chaos Space Marine Impla"): "Chaos Space Marine Implants", (BC, 54, "Stage 3: Select an Archetype F"): "## Stage 3: Select an Archetype",
    (BC, 75, "THE FIVE ALIGNMENTS"): "## The Five Alignments", (BC, 79, "MARKS OF CHAOS"): "## Marks of Chaos", (BC, 85, "KHORNE"): "## Khorne", (BC, 86, "NURGLE"): "## Nurgle", (BC, 87, "SLAANESH"): "## Slaanesh",
    (BC, 87, "TZEENTCH"): "## Tzeentch", (BC, 88, "UNALIGNED"): "## Unaligned",
    (OW, 73, "CREATING A GUARDSMAN"): "## Creating a Guardsman", (OW, 101, "APTITUDES"): "## Aptitudes", (OW, 103, "CHARACTERISTIC ADVANCES"): "## Characteristic Advances", (OW, 103, "SKILL ADVANCES"): "## Skill Advances",
    (OW, 104, "TALENT ADVANCES"): "## Talent Advances",
    (DH2, 29, "Creating an aColyte"): "## Creating an Acolyte", (DH2, 80, "aPtitudes"): "## Aptitudes", (DH2, 81, "CharaCteristiC advanCes"): "## Characteristic Advances", (DH2, 81, "skill advanCes"): "## Skill Advances",
    (DH2, 81, "CHARACTERISTIC APTITUDE 1 APTITUDE 2"): None, (DH2, 82, "SKILL APTITUDE 1 APTITUDE 2 PAGE"): None, (DH2, 82, "MATCHING APTITUDES TIER ONE TIER TWO TIER THREE"): None,
    (DH2, 82, "talent PurChases"): "## Talent Purchases", (DH2, 82, "elite advanCes"): "## Elite Advances", (DH2, 87, "establishing the Warband and inquisitor"): "## Establishing the Warband and Inquisitor",
}
LETTERS = {(DH1, p) for p in (13, 14, 23, 25, 29, 31, 38, 41, 42)}     # DH1 repeats its display headings with the letters out of order: ": tage ne S O ome World H"
GARBLED = re.compile(r"^(?::|tage |reating our|colyte A|enerate |etermine |xperience oints|uy quipment|HARACTER C )")
OVERVIEW = {DH1: (14, "Stage One: Home World", "Stage Six: Play Dark Heresy"), RT: (14, "", ""), DW: (24, "", ""), BC: (48, "", ""), OW: (74, "", ""), DH2: (29, "", "")}
LABEL_PAGES = {(RT, 14), (DW, 24), (DW, 25), (BC, 48), (OW, 74), (OW, 102), (DH2, 80)}        # every heading of the page is a label in the running text
LABEL = {(DH1, 42, t) for t in ("Description", "Rank Chart", "Characteristic Advance Scheme", "Rank Advance Scheme")} | {(RT, p, t) for p in (37, 38) for t in ("Description", "Rank Chart", "Characteristic Advance Scheme", "Rank Advance Scheme")} \
    | {(DW, 57, t) for t in ("Description", "Rank Chart", "Characteristic Advance Scheme", "Rank Advance Scheme")}
ABBR = re.compile(r"\((?:WS|BS|S|T|Ag|Int|Per|WP|Fel|Inf)\)$", re.I)
INLINE = re.compile(r"^(Strength \(S\)|Agility \(Ag\)|AGILITY \(AG\)|STAGE 3: MOVEMENT, WOUNDS, FATE, AND SPENDING EXPERIENCE) (.+)")
# a heading that ends up at the end or in the middle of a paragraph: (book, page, words) -> title of what follows
SPLIT = {(RT, 35, " a matteR of PRofIt"): "A Matter of Profit", (DW, 34, " IN YOUR HANDS"): "In Your Hands", (DW, 35, " REQUISITION & WARHAMMER 40,000 ROLEPLAY"): "Requisition & Warhammer 40,000 Roleplay",
         (BC, 51, " THE QUICK AND THE DEAD"): "The Quick and the Dead", (DH2, 83, " gender, aPPearanCe, and Personal details st"): "Gender, Appearance, and Personal Details"}
# (book, page, first words) -> (page, title) of the section the paragraph belongs to
MOVE = {
    (DH1, 29, "Once you have determined your Career Path"): (29, "Stage Four: Spend Experience Points, Buy Equipment"), (DH1, 31, "he numbers and words"): (31, "Stage Five: Bringing Your Character to Life"),
    (RT, 16, "As each player makes"): (16, "Stage 2: The Origin Path"), (RT, 16, "on, until all the players"): (16, "Stage 2: The Origin Path"), (RT, 16, "Each Intersection provides"): (16, "Intersections"),
    (DW, 24, "• When you choose your character’s Chapter"): (24, "Stage 2: Select Chapter"), (DW, 25, "• Consider your character’s appearance"): (25, "Stage 6: Giving Characters Life"),
    (DW, 34, "roleplaying the Demeanour. Alternatively"): (34, "Improvements"),
    (BC, 49, "have continued to garner"): (49, "Chaos Space Marines"), (BC, 50, "attracted an army"): (49, "Chaos Space Marines"), (BC, 50, "Marine seldom wants"): (49, "Chaos Space Marines"),
    (BC, 51, "worlds trapped in"): (50, "Chaos Space Marines in Black Crusade"), (BC, 51, "the powers and knowledge"): (51, "Disciples of Chaos"), (BC, 52, "he might have successfully"): (51, "Disciples of Chaos"),
    (BC, 53, "Follow this procedure once"): (53, "Generating Characteristics"), (BC, 74, "Other Heretics show"): (73, "Name"), (BC, 76, "character may have earned"): (75, "The Five Alignments"),
    (BC, 78, "raise Fellowship"): (76, "Characteristic Advances"), (BC, 78, "Please refer to Chapter III"): (78, "Skill Advances"), (BC, 79, "more information on Psychic"): (78, "Talent Advances"),
    (BC, 79, "some Talents are more powerful"): (78, "Talent Advances"), (BC, 85, "For more information regarding Talent"): (84, "Selecting a Path"),
    (OW, 104, "Refer to Chapter IV"): (103, "Skill Advances"), (DH2, 87, "Along with character creation"): (87, "Establishing the Warband and Inquisitor"),
}
EXAMPLE_AT = {(DH1, 30): (30, "Starting Experience")}
# sections that stand in the way of the one before: (book, page, title) goes in front of (page, title)
ORDER = [(DW, 27, "Allocating Points", 27, "Stage 2: Select Chapter"), (DW, 26, "Kill-Teams?", 27, "Stage 2: Select Chapter"), (DW, 26, "Handedness", 27, "Stage 2: Select Chapter"), (BC, 71, "Height and Weight", 71, "Personality"),
         (BC, 76, "Matching Black Crusade Characters with Other Game Lines", 83, "Stage 6: Equipment and Corruption")]
# on pages of their own already
DROP = {(DH1, 23, "Ill-Omened"), (DH1, 23, "Shipwise"), (DH1, 23, "Void Accustomed"), (DH1, 25, "Adept"), (DH1, 25, "ADEPT"), (DH1, 25, "Arbitrator"), (DH1, 25, "ARBITRATOR"), (RT, 31, "PRestIge"),
        (OW, 76, "GUARDSMEN"), (OW, 76, "SUPPORT SPECIALISTS"), (DH2, 87, "elite advanCes"), (DH2, 87, "using elite advanCes"), (DH2, 87, "narrative"),
        *((DH2, 88, h) for h in ("instant Changes", "unloCked advanCes", "gaining elite advanCes", "Prerequisites and restriCtions", "Working With the gm", "free elite advanCes", "elite advanCe desCriPtions"))}
# paragraphs left out: tables that are set from data/rule_tables.json or below, repeats, ornaments
SKIP = {
    (DH1, 14): ("th — Catechism", "Roll Result (D100)", "and tough—perfect", "21–45 Hive", "thinking individuals", "46–90 Imp", "from all sorts", "91–00 Void", "strong willed—"),
    (DH1, 24): ("Characteristic Dice Roll", "“As each warrior", "altar of battle", "we shall count"), (DH1, 25): ("“As the mind", "as death to", "immortal, such", "—Home World—"),
    (DH1, 29): ("Dice Roll 1–4", "Home World Base", "— from The Rhyme"),
    (DH1, 30): ("Players receive all", "Intelligence Advance", "Ballistic Skill Advance", "Weapon Skill Advance", "Fellowship Advance", "Willpower Advance", "Toughness Advance"),
    (DH1, 41): ("Page Career", "Adept Knowledgeable"), (DH1, 42): ("— The Gunmetallicus",),
    (DH1, 43): ("Conscript", "XP Level", "Guard XP", "Armsman XP", "Sergeant XP", "Veteran XP", "Assault Veteran", "Lieutenant XP", "Scout XP", "Captain Shock", "Marksman XP", "Comamnder XP", "Storm Trooper XP", "Sniper XP"),
    (RT, 31): ("1d100 Item", "Archeotech Laspistol", "Angevin Era", "Ancestral Seal", "Saint-blessed", "Reliquary of", "01–20", "21–40", "41–60", "61–80", "81–00"),
    (BC, 54): ("ictitious characters", "situations that spotlight"), (OW, 76): ("Specialities are unique roles",), (DH2, 28): ("27 No maN",), (DH2, 82): ("†Indicates",), (DH2, 87): ("external stimuli",), (DH2, 86): ("Ignorance is a 60\u2013", "Suffering is an 72",),
}
# the wiki page a section goes to; it holds until the next entry
CREATION, ADVANCE, NAMES, DEMEANOUR, PATHS = "creation", "advancement", "names", "demeanours", "paths"
SWITCH = {(DH1, 37, "Names"): NAMES, (DH1, 38, "Stage Six: Play the Game"): CREATION, (DH1, 41, "Career Paths"): ADVANCE, (RT, 32, "Name"): NAMES, (RT, 33, "Nature"): CREATION, (RT, 37, "Career Paths"): ADVANCE,
          (DW, 33, "Demeanours"): DEMEANOUR, (DW, 35, "Name"): NAMES, (DW, 35, "Other Warhammer 40,000 Roleplay Characters and Deathwatch"): CREATION, (DW, 57, "Specialities"): ADVANCE,
          (BC, 73, "Name"): NAMES, (BC, 73, "History"): CREATION, (BC, 75, "The Five Alignments"): ADVANCE, (BC, 76, "Matching Black Crusade Characters with Other Game Lines"): CREATION, (BC, 85, "Khorne"): PATHS,
          (OW, 101, "Aptitudes"): ADVANCE, (OW, 105, "Stage 4: Giving Characters Life"): CREATION, (OW, 105, "Name"): NAMES, (OW, 106, "Gender and Appearance"): CREATION,
          (DH2, 80, "Aptitudes"): ADVANCE, (DH2, 82, "Equip Acolyte"): CREATION, (DH2, 84, "Name"): NAMES, (DH2, 85, "Twist of Destiny"): CREATION}
# table -> (page, title) of its section
AT = {
    DH1: {"1-2": (24, "Characteristic Bonuses"), "1-3": (24, "Generating Characteristics"), "1-4": (25, "Stage Three: Determine Career Path"), "1-6": (29, "Wounds"), "1-7": (29, "Fate Points"), "1-8": (29, "Movement"),
          "1-9": (29, "Starting Wealth and Buying Equipment"), "1-10": (31, "Appearance"), "1-11": (31, "Appearance"), "1-12": (31, "Appearance"), "1-13": (31, "Appearance"), "1-14": (33, "Feral World: Tribal Taboos"),
          "1-15": (33, "Hive World: Hive Class"), "1-16": (34, "Imperial World: Birth Planet"), "1-17": (34, "Void Born: Ship Tradition"), "1-18": (35, "Divination"), "1-19": (37, "Types of Name"), "1-20": (37, "Types of Name")},
    RT: {"1-3": (32, "Types of Names"), "1-4": (32, "Types of Names"), "1-5": (34, "Stage 5: Profit Factor and Ship Points"), "2-1": (37, "Getting Started"), "2-2": (39, "Gaining Ranks")},
    DW: {"1-1": (27, "Stage 3: Select Speciality"), "1-2": (28, "Fate Points"), "1-3": (28, "Movement"), **{f"1-{n}": (29, "Past Events") for n in range(4, 10)}, "1-10": (33, "Demeanours"), "1-11": (35, "Name"), "2-2": (58, "Gaining Ranks")},
    BC: {"2-1": (74, "Failings"), "2-2": (74, "Failings"), "2-3": (75, "Motivations"), "2-4": (75, "The Five Alignments"), "2-5": (75, "The Five Alignments"), "2-6": (76, "Characteristic Advances"), "2-7": (78, "Skill Advances"),
         "2-8": (78, "Skill Advances"), "2-9": (78, "Talent Advances")},
    OW: {"3-13": (101, "Fate Points"), "3-14": (103, "Characteristic Advances"), "3-15": (103, "Characteristic Advances"), "3-16": (103, "Skill Advances"), "3-17": (103, "Skill Advances"), "3-18": (104, "Talent Advances"),
         "3-19": (105, "Types of Names"), "3-20": (105, "Types of Names"), "3-21": (107, "What Is the Character’s Demeanour?")},
    DH2: {"2-1": (30, "Stage 1: Choose Home World"), "2-2": (81, "Characteristic Advances"), "2-3": (81, "Characteristic Advances"), "2-4": (81, "Skill Advances"), "2-5": (81, "Skill Advances"), "2-6": (82, "Talent Purchases"),
          "2-7": (84, "Types of Names"), "2-8": (84, "Types of Names"), "2-9": (85, "Twist of Destiny")},
}
NOTES = {
    (DH1, 14, "Stage One: Home World"): "The roll for a random home world is on [Random Home World](../home-worlds/random-home-world-dark-heresy.md), the four home worlds are [Feral World](../home-worlds/feral-world.md), [Hive World](../home-worlds/hive-world.md), [Imperial World](../home-worlds/imperial-world.md) and [Void Born](../home-worlds/void-born.md).",
    (DH1, 25, "Stage Three: Determine Career Path"): "Starting Skills, Talents and Gear stand on the page of each career: [Adept](../careers/adept-dh1.md), [Arbitrator](../careers/arbitrator-dh1.md), [Assassin](../careers/assassin-dh1.md), [Cleric](../careers/cleric-dh1.md), [Guardsman](../careers/guardsman-dh1.md), [Imperial Psyker](../careers/imperial-psyker-dh1.md), [Scum](../careers/scum-dh1.md) and [Tech-Priest](../careers/tech-priest-dh1.md).",
    (RT, 16, "Stage 2: The Origin Path"): "The options after the home world are listed under [Birthright](../origin-path/birthright.md), [Lure of the Void](../origin-path/lure-of-the-void.md), [Trials and Travails](../origin-path/trials-and-travails.md) and [Motivation](../origin-path/motivation.md); [Lineage](../origin-path/lineage.md) is an optional addition from Into the Storm.",
    (RT, 34, "Stage 5: Profit Factor and Ship Points"): "Another way to set up ship and dynasty is the [Ship and Warrant Path](../ship-and-warrant-path/ship-and-warrant-path.md).",
    (BC, 54, "Stage 3: Select an Archetype"): "General rules and all archetypes are under [Archetypes](../archetypes/archetypes.md).",
    (OW, 76, "Stage 2: Choose Speciality"): "Guardsman and Support Specialist Specialities are under [Specialities](../specialities/specialities.md); the regiment comes first, see [Regiment Creation](../regiment-creation/regiment-creation.md).",
    (DH2, 32, "Characteristic Modifiers"): "Stage 2 is under [Backgrounds](../backgrounds/backgrounds.md), Stage 3 under [Roles](../roles/roles.md).",
    (DH2, 82, "Elite Advances"): "The full rules are under [Elite Advances](../elite-advances/elite-advances.md).",
}
FIX = [("he numbers and words that you have written down so far are the nuts and bolts that define your character’s capabilities. They say", "The numbers and words that you have written down so far are the nuts and bolts that define your character’s capabilities. They say"),
       ("character’s characteristics, home world, background, and role define", "A character’s characteristics, home world, background, and role define"), ("Chapter VII: Playing the Game", "Chapter VII: Playing the Game."), ("so- forth)", "so-forth)"), ("layers in DARK HERESY take on", "Players in DARK HERESY take on"), ("The war-torn worlds of the 41 Millennium", "The war-torn worlds of the 41st Millennium"), ("longabandoned", "long-abandoned"),
       ("newlycrafted", "newly-crafted"), ("(www.fantasyflightgames. com)", "(www.fantasyflightgames.com)"), ("themerelated", "theme-related"), ("startingout", "starting-out"), ("righthanded", "right-handed"),
       ("handto-hand", "hand-to-hand"), ("hand-tohand", "hand-to-hand"), ("squadmates", "squad-mates")]
LINE_NAMES = [(r"daRk HeResy", "Dark Heresy"), (r"Rogue TRadeR", "Rogue Trader"), (r"\bROGUE TRADER\b", "Rogue Trader"), (r"\bDARK HERESY\b", "Dark Heresy"), (r"\bDEATHWATCH\b", "Deathwatch"), (r"\bBLACK CRUSADE\b", "Black Crusade"),
              (r"\bONLY WAR\b", "Only War"), (r"\bASCENSION\b", "Ascension")]
GROUPS = [
    ["Bilious", "Cardinal", "Choleric", "Fixed", "Melancholic", "Mutable", "Phlegmatic", "Sanguine", "Supine"], ["Simple", "Intermediate", "Trained", "Expert"],
    ["Primitive", "Low Gothic", "High Gothic", "Archaic", "Informal"],
    ["Characteristic Modifiers", "Fate Threshold", "Home World Bonus", "Home World Aptitude", "Wounds", "Recommended Backgrounds"], ["+ Characteristic", "– Characteristic"],
    ["Starting Skills", "Starting Talents", "Starting Traits", "Starting Trait", "Starting Equipment"], ["Skills", "Talents", "Gear"],
    [f"The {n}" for n in ("Champion (Chaos Space Marine)", "Chosen (Chaos Space Marine)", "Forsaken (Chaos Space Marine)", "Sorcerer (Chaos Space Marine)", "Apostate (Human)", "Renegade (Human)", "Heretek (Human)", "Psyker (Human)")]]
# where a list ends and the text goes on
TAIL = re.compile(r"(?<=[.!)”?s]) (?=(?:As you set about|As players set about|As the players set about|When improving a|Inquisitors do not choose|You may decide that|A player might decide|Characters can spend|Starting Experience Points may|As you undertake|"
                  r"In addition to the Advances|Your GM may decide|These points|Note that you must still|Steve also has|This stage is also))")
QUICK = {"Adept": ["Intelligence Advance Simple (+5)", "Drive (Ground Vehicle)", "Common Lore (Administratum)", "Sound Constitution"], "Arbitrator": ["Ballistic Skill Advance Simple (+5)", "Awareness", "Scrutiny", "Sound Constitution"],
         "Assassin": ["Weapon Skill Advance Simple (+5)", "Inquiry", "Heightened Senses (Sight)", "Sound Constitution"], "Cleric": ["Fellowship Advance Simple (+5)", "Awareness", "Inquiry", "Sound Constitution"],
         "Guardsman": ["Weapon Skill Advance Simple (+5)", "Ballistic Skill Advance Simple (+5)", "Pistol Training (SP)", "Sound Constitution"],
         "Imperial Psyker": ["Willpower Advance Simple (+5)", "Forbidden Lore (The Warp)", "Common Lore (Imperium)", "Sound Constitution"],
         "Scum": ["Ballistic Skill Advance Simple (+5)", "Agility Advance Simple (+5)", "Fellowship Advance Simple (+5)", "Sound Constitution"], "Tech-Priest": ["Toughness Advance Simple (+5)", "Logic", "Feedback Screech", "Technical Knock"]}
CAREERS = [("Adept", "Knowledgeable scholars and logisters", "44"), ("Arbitrator", "Investigators and lawmen", "50"), ("Assassin", "Skilled killers", "56"), ("Cleric", "Priests, diplomats and leaders of men", "62"),
           ("Guardsman", "Warriors, soldiers and brawlers", "68"), ("Imperial Psyker", "Practitioners of psychic disciplines", "74"), ("Scum", "Thieves, outcasts and, well, scum", "82"), ("Tech-Priest", "Keepers of mysterious technology", "88")]
RANKS = [("0–499", "Conscript"), ("500–999", "Guard"), ("1,000–1,999", "Armsman"), ("2,000–2,999", "Sergeant"), ("3,000–5,999", "Veteran"), ("6,000–7,999", "Lieutenant, Assault Veteran or Scout"),
         ("8,000–9,999", "Captain (from Lieutenant), Shock Trooper (from Assault Veteran) or Marksman (from Scout)"), ("10,000–14,999", "Commander (from Captain), Storm Trooper (from Shock Trooper) or Sniper (from Marksman)")]
IMPLANTS = """Like the Space Marines of the Imperium, Chaos Space Marines also have a series of special organs and modifications implanted into their bodies. This section briefly describes the in-game effects of each upon the Chaos Space Marine character. The Traits and Talents provided by these implants are listed in the Chaos Space Marine’s starting Talents and Traits above.
Secondary Heart: This organ contributes to the Unnatural Strength and Toughness Traits.
Ossmodula: This implant contributes to the Unnatural Toughness Trait.
Biscopea: This implant contributes to the Unnatural Strength Trait.
Haemastamen: This organ contributes to the Unnatural Strength and Toughness Traits.
Larraman’s Organ: The Chaos Space Marine only has a 5 percent chance of dying each round from Blood Loss, rather than the normal 10 percent.
Catalepsean Node: Chaos Space Marines suffer no penalties to Perception-based Tests (such as Awareness) when awake for long periods of time.
Preomnor: This implant contributes to the Resistance (Poisons) Trait.
Omophagea: By devouring a portion of an enemy, a Chaos Space Marine can gain access to certain information from the foe’s memories. The information he can access is at the GM’s discretion, keeping in mind what may have been known by the enemy in the first place.
Multi-lung: This organ provides the Amphibious Trait.
Occulobe: This implant grants the Heightened Senses (Sight) Talent.
Lyman’s Ear: This implant grants the Heightened Senses (Hearing) Talent.
Sus-an Membrane: The Chaos Space Marine may voluntarily enter a form of suspended animation. To do so, the character must meditate for 1d5 Rounds. This organ automatically activates if the character is knocked unconscious by Critical Damage. While in suspended animation, the Chaos Space Marine’s wounds will not deteriorate or heal. It requires chemical therapy, auto-suggestion techniques, and a successful Hard (–20) Medicae Test to revive a character from suspended animation.
Melanchromic Organ: This organ contributes to the Unnatural Toughness Trait.
Oolitic Kidney: This organ contributes to the Resistance (Poisons) Trait.
Neuroglottis: This implant contributes to the Resistance (Poisons) Trait.
Mucranoid: The organ contributes to the Resistance (Heat, Cold) Traits.
Betcher’s Gland: The Chaos Space Marine may spit acid at his foes. This acts as a ranged weapon with the following profile: (Range: 3m; Damage: 1d5; Pen: 4; Toxic). If the character rolls three or more Degrees of Success on his Ballistic Skill Test, he may also blind the opponent for 1d5 Rounds.
Progenoids: Implanted in a regular human, these glands may change his body into that of a Space Marine, or they may overwhelm his physique and destroy him. The loyalist Adeptus Astartes place great stock in recovering the Progenoid glands from their fallen brethren to create new Space Marines. However, many Chaos Space Marines are less concerned with this. This gland has no in-game effect, though certain individuals may be interested in obtaining them for nefarious purposes (such as creating more Space Marines!).
Black Carapace: This implant gives the Chaos Space Marine exceptional control over his power armour. Although a Space Marine in power armour has the Size (Hulking) Trait, his enemies gain no bonus to hit him thanks to the Black Carapace.""".split("\n")


def titled_heading(h):
    t = re.sub(r"\((Ws|Bs|Wp)\)$", lambda m: m[0].upper(), name_of(h))
    return re.sub(r"\b(is|it)\b", lambda m: m[0].capitalize(), re.sub(r"(?<=: )[a-z]", lambda m: m[0].upper(), t))


def words(xs):
    return sorted(re.findall(r"[a-z0-9]", " ".join(xs).lower()))


def same(what, mine, layer, slack=0):
    """Text or tables written here against the letters of the text layer."""
    a, b = words(mine), words(layer)
    n = sum(abs(a.count(c) - b.count(c)) for c in set(a + b))
    if n > slack:
        raise SystemExit(f"{what}: {n} letters differ from the text layer: {({c: a.count(c) - b.count(c) for c in set(a + b) if a.count(c) != b.count(c)})}")


def sections(book, raw, tabs, used, left):
    """[[page, level, title, paragraphs, examples]] in the order of the wiki pages; level 0 is a label in the running text."""
    out, moves, example, target = [[RANGES[book][0][0], 2, "", [], []]], [], False, 0
    skipped = {}
    rows = [(p, x) for a, z in RANGES[book] for p, x in raw if a <= p <= z]
    named, runs = {}, {}
    trio = lambda ws: set(zip(ws, ws[1:], ws[2:]))           # noqa: E731
    for k, t in tabs.items():
        if k.startswith(book + " "):
            for q in (t["page"], t["page"] + 1):
                runs.setdefault(q, set()).update(*(trio(re.findall(r"\w+", c.lower())) for s, h, rs in t["parts"] for r in rs for c in r))
                named.setdefault(q, set()).update(re.findall(r"\w+", " ".join([t["title"], *t["notes"], *(c for s, h, rs in t["parts"] for r in [[s], h, *rs] for c in r)]).lower()))
    dropped, pending = False, None

    def start(p, level, title):
        nonlocal example, dropped
        out.append([p, level, title, [], []])
        example = dropped = False

    for i, (p, x) in enumerate(rows):
        if x.startswith("#"):
            h = x.lstrip("# ")
            key = (book, p, h)
            if key in DROP:
                used.add(key)
                dropped = True
            elif re.match(r"Table ?\d", h) or (book, p) in LETTERS and GARBLED.match(h):
                continue
            elif key in RENAME:
                used.add(key)
                if (t := RENAME[key]) is not None:
                    start(p, 0 if (book, p) in LABEL_PAGES and not t.startswith("#") else 2 if t.startswith("## ") else 3, t.removeprefix("## "))
            elif book == BC and p == 50 and out[-1][2] == "Chaos Space Marine Implants":
                skipped.setdefault("implants", []).append(h)
            elif h.lower() == "example":
                example, dropped = True, False
            else:
                t = titled_heading(h)
                stage = re.match(r"Stage (?:\d|One|Two|Three|Four|Five|Six)", t)
                label = (book, p) in LABEL_PAGES or (book, p, t) in LABEL or ABBR.search(t) or book == DH1 and p == 14 or book == DH2 and p == 29
                if re.match(r"(?i)chapter [ivx]+: ", h):
                    continue
                start(p, 0 if label else 2 if stage else 3, t)
            continue
        if x.startswith("|") or re.match(r"Table ?\d+[–-]\d+:", x):
            continue
        hit = next((s for s in SKIP.get((book, p), ()) if x.startswith(s)), None)
        if hit:
            used.add((book, p, hit))
            skipped.setdefault((p, "skip"), []).append(x)
            continue
        if dropped:
            continue
        ws = re.findall(r"\w+", x.lower())
        if len(x) < 4 or QUOTE.fullmatch(x) or re.match(r"[–—] ?[A-Z]", x) and len(x) < 140 or re.fullmatch(r"[“”‘].*[”’]", x) and x.count("“") + x.count("”") <= 3 or x.upper() == x and len(x) > 25 \
                or named.get(p) and sum(w in named[p] for w in ws) >= 0.97 * len(ws) and (not re.search(r"[.!?:]$", x) or len(trio(ws) & runs[p]) >= 0.5 * max(1, len(trio(ws)))):
            left.append((book, p, x))
            continue
        if book == BC and p == 50 and out[-1][2] == "Chaos Space Marine Implants" and x[:12] not in ("attracted an", "Marine seldo"):
            skipped.setdefault("implants", []).append(x)
            continue
        cut = next((k for k in SPLIT if k[:2] == (book, p) and k[2] in x), None)
        rest = None
        if cut:
            used.add(cut)
            x, rest = x.split(cut[2], 1)
        if m := INLINE.match(x):
            start(p, 0, titled_heading(m[1]))
            x = m[2]
        to = next((k for k in MOVE if k[:2] == (book, p) and x.startswith(k[2])), None)
        if to:
            used.add(to)
            moves.append((MOVE[to], p, x))
        elif example:
            at = EXAMPLE_AT.get((book, p))
            s = next(s for s in reversed(out) if s[1] and (not at or (s[0], s[2]) == at))
            s[4].append((p, x))
        else:
            out[-1][3].append((p, x))
        if cut:
            start(p, 3, SPLIT[cut])
            if rest.strip():
                out[-1][3].append((p, rest.strip()))
    for (q, title), p, x in moves:
        s = [s for s in out if (s[0], s[2]) == (q, title)]
        s = [t for t in s if t[1]] or s                      # a main heading before a label of the same name
        if len(s) != 1:
            raise SystemExit(f"{book} p. {p}: section {title!r} (p. {q}) found {len(s)} times")
        later = next((n for n, (r, _) in enumerate(s[0][3]) if r > p or x.startswith("Along with")), len(s[0][3]))
        s[0][3].insert(later, (p, x))
    for b, p, t, q, u in ORDER:
        if b == book:
            s = next(s for s in out if (s[0], s[2]) == (p, t))
            out.remove(s)
            out.insert(next(n for n, s in enumerate(out) if (s[0], s[2]) == (q, u)), s)
    return [s for s in out if s[2] or s[3]], skipped


def profile(x):
    """The numbers of an example, set in one line -> a table, and the text after it."""
    if m := re.match(r"(?:Characteristic ){1,2}2d10 Roll Total (?:Characteristic )?Bonus ", x):
        rx = re.compile(r"([A-Z][a-z]+(?: [A-Z][a-z]+)?) (\d+) ?(\(\+\d+\)) (\d+) (\d+)(?: |$)")
        head = ["Characteristic", "2d10 Roll", "Total", "Characteristic Bonus"]
        rows, i = [], m.end()
        while q := rx.match(x, i):
            rows.append([q[1], f"{q[2]} {q[3]}", q[4], q[5]])
            i = q.end()
    elif re.match(r"Weapon Skill \(WS\) 2d10", x):
        rows = [list(q) for q in re.findall(r"([A-Z][a-z]+(?: [A-Z][a-z]+)? \(\w+\)) (2d10\+20) (\d+) (\d+ ?\(\w+\))", x)]
        head, i = ["Characteristic", "Dice", "Roll", "Total"], len(x)
        rows = [[*r[:3], re.sub(r"(?<=\d)\(", " (", r[3])] for r in rows]
    elif m := re.match(r"WS BS S T Ag Int Per WP Fel ((?:\d+ ?){9})$", x):
        head, rows, i = "WS BS S T Ag Int Per WP Fel".split(), [m[1].split()], len(x)
    elif m := re.match(r"(?:Arbitrator Characteristic Advance Scheme )?Characteristic Simple Intermediate Trained Expert (\w+) ((?:[\d,]+ xp ?){4})$", x):
        head, rows, i = ["Characteristic", "Simple", "Intermediate", "Trained", "Expert"], [[m[1], *re.findall(r"[\d,]+ xp", m[2])]], len(x)
    else:
        return None
    if len(rows) not in (1, 9, 10):
        raise SystemExit(f"example table with {len(rows)} rows: {x[:120]}")
    return ["\n".join(md(head, rows)).strip(), *([x[i:].strip()] if x[i:].strip() else [])]


def listed(x):
    for a, b in FIX:
        x = x.replace(a, b)
    for a, b in LINE_NAMES:
        x = re.sub(a, b, x)
    if t := profile(x):
        return t
    if re.match(r"\d\) ", x):
        x, *tail = TAIL.split(x, maxsplit=1)
        return [x.replace(") ", ". ", 1), *tail]
    a, *bs = re.split(r"\s*•\s*", x)
    tail = []
    if not bs:
        g = next((g for g in GROUPS if sum(f"{n}: " in x for n in g) > 1), None)
        if g is None:
            return [x]
        a, *bs = re.split(rf"(?:^|(?<=[.!?:)a-z]) )(?=(?:{'|'.join(map(re.escape, g))}): )", x)
    if len(q := TAIL.split(bs[-1], maxsplit=1)) > 1:
        bs[-1], tail = q[0], [q[1]]
    return ([a.strip()] if a.strip() else []) + ["\n".join("- " + re.sub(r"^([^:.“]{3,60}): (?=\S)", r"**\1:** ", b.strip()) for b in bs)] + tail


def prose(xs):
    parts, hold = [], []
    for _, x in xs:                                          # an example's numbers are not joined to the text around them
        if re.match(r"(?:Arbitrator )?Characteristic (?:Advance Scheme|Simple|2d10|Characteristic)", x) or x.startswith(("WS BS S", "Weapon Skill (WS) 2d10")):
            parts += [*mended(hold), x]
            hold = []
        else:
            hold.append(x)
    out = [y for x in parts + mended(hold) for y in listed(x)]
    n = 0
    while n + 1 < len(out):                                  # numbered steps and lists stand together
        if re.match(r"\d\. |- ", out[n]) and re.match(r"\d\. |- ", out[n + 1]) and out[n][0].isdigit() == out[n + 1][0].isdigit():
            out[n] += "\n" + out.pop(n + 1)
        else:
            n += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    tabs = json.loads((Path(__file__).resolve().parent.parent / "data/rule_tables.json").read_text())
    today, used, left, odd = datetime.date.today().isoformat(), set(), [], []
    label = {b: source_label({"slug": b, "line": LINE[b]}, meta) for b in BOOKS}
    span = lambda ps: f"{min(ps)}" if len(set(ps)) == 1 else f"{min(ps)}–{max(ps)}"          # noqa: E731
    pages, cited = {}, {}

    for book in BOOKS:
        raw, ln = paragraphs(args.raw_dir, meta[book]), LINE[book]
        secs, skipped = sections(book, raw, tabs, used, left)
        if book == BC:
            same("Chaos Space Marine Implants", IMPLANTS, skipped["implants"] + ["Chaos Space Marine Implants"][:0], 40)
            next(s for s in secs if s[2] == "Chaos Space Marine Implants")[3] = [(50, IMPLANTS[0]), (50, "• " + " • ".join(IMPLANTS[1:]))]
        if book == DH1:
            pack = [x for x in skipped[30, "skip"] if not x.startswith("Players receive")]
            same("Quick Play Characters", [y for k, v in QUICK.items() for y in [*(f"{a} 100" for a in v), k]], [*pack, "Adept", "Cleric"])
            same("Table 2-1: Careers", [y for r in CAREERS for y in r], [x for x in skipped[41, "skip"] if x.startswith("Adept")])
        own = {k.split()[1]: ("\n".join(table_md(k.split()[1], v)).strip(), v["page"]) for k, v in tabs.items() if k.startswith(book + " ") and k.split()[1] in AT[book]}
        if book == DW:
            for i, (p, x) in enumerate(raw):
                if (m := re.match(r"Table (\d+)[–-](\d+): (.+)", x)) and any(a <= p <= z for a, z in RANGES[DW]) and raw[i + 1][1].startswith("|"):
                    rows = [re.sub(r"\| ([A-Z][^|:.]{3,45}!?): ", r"| **\1:** ", r) for r in unrolled(raw[i + 1][1])]
                    own[f"{m[1]}-{m[2]}"] = (f"**Table {m[1]}–{m[2]}: {m[3]}**\n\n" + "\n".join(rows), p)
        if set(own) != set(AT[book]):
            raise SystemExit(f"{book}: tables {set(own) ^ set(AT[book])}")
        if book == DW:                                       # the Pasts stand on the pages of the Chapters
            from build_chapter_pages import CHAPTERS, slug as chapter_slug
            links = ", ".join(f"[{n}](../chapters/{chapter_slug(n)}.md#pasts)" for n in sorted(CHAPTERS))
            for n in range(4, 10):
                own[f"1-{n}"] = (f"The tables of Pasts are on the pages of the Chapters: {links}. For all others there are the [Codex Chapter Pasts](../chapters/codex-chapters.md#pasts)." if n == 4 else "", own[f"1-{n}"][1])
        extra = {(DH1, 41, "Getting Started"): "**Table 2–1: Careers**\n\n" + "\n".join(md(["Career", "Description", "Page"], CAREERS)).strip(),
                 (DH1, 42, "Ranks"): "**Guardsman Ranks**\n\n" + "\n".join(md(["XP Level", "Rank"], RANKS)).strip(),
                 (DH1, 30, "Quick Play Characters"): "\n".join(md(["Career", "Advances (100 xp each)"], [[k, ", ".join(v)] for k, v in QUICK.items()])).strip()}
        keys = [(s[0], s[2]) for s in secs if s[1]]
        if lost := [t for t in AT[book].values() if keys.count(t) != 1] + [k for k in (*NOTES, *extra, *SWITCH) if k[0] == book and keys.count(k[1:]) != 1]:
            raise SystemExit(f"{book}: no such section, or more than one: {lost}\n{keys}")
        page, run = CREATION, []
        for n, (p, level, title, xs, exs) in enumerate(secs):
            page = SWITCH.get((book, p, title), page) if level else page
            slug = {CREATION: f"character-creation-{ln}", ADVANCE: f"advancement-{ln}", NAMES: "names", DEMEANOUR: "demeanours-dw", PATHS: "paths-of-the-dark-gods-bc"}[page]
            if slug not in pages:
                pages[slug], cited[slug] = [], set()
            body = pages[slug]
            text = prose(xs)
            odd += [(slug, p, title, x) for x in text if x[0].islower() or not re.search(r"[.!?:”)|…]$", x) and not x.startswith("- ")]
            if not level:
                body += [f"**{title}:** {text[0]}" if text and not text[0].startswith("- ") else f"**{title}:**", "", *(y for x in text[1:] for y in (x, ""))]
            else:
                shown = title
                if page == NAMES:
                    if title in ("Name", "Names"):
                        shown = f"## {LONG[ln]}"
                    else:
                        shown = f"### {title} ({ln.upper()})"
                elif title:
                    shown = "#" * level + " " + title
                body += ([shown, ""] if shown else []) + [y for x in text for y in (x, "")]
            for num, at in AT[book].items():
                if level and at == (p, title):
                    body += [own[num][0], ""]
                    run.append(own[num][1])
            if level and (book, p, title) in extra:
                body += [extra[book, p, title], ""]
            ex = prose(exs)
            odd += [(slug, p, "EXAMPLE " + title, x) for x in ex if x[0].islower() or not re.search(r"[.!?:”)|…]$", x)]
            body += [y for i, x in enumerate(ex) for y in (("**Example:** " if not i else "") + x, "")]
            if level and (book, p, title) in NOTES:
                body += [f"**Note:** {NOTES[book, p, title]}", ""]
            run += [p, *(q for q, _ in xs + exs)]
            nxt = secs[n + 1] if n + 1 < len(secs) else None
            if not nxt or nxt[1] == 2 or nxt[1] and SWITCH.get((book, nxt[0], nxt[2]), page) != page:
                body += [f"_Source: {label[book]}, p. {span(run)}_", ""]
                cited[slug] |= {(book, q) for q in run}
                run = []
    want = set(RENAME) | DROP | set(MOVE) | set(SPLIT) | {(b, p, s) for (b, p), ss in SKIP.items() for s in ss}
    if want - used:
        raise SystemExit("does not fit: " + "\n".join(map(str, sorted(want - used))))

    def titled(slug):
        if slug == "names":
            return "Character Names"
        if slug.startswith("paths"):
            return "Paths of the Dark Gods (BC)"
        if slug.startswith("demeanours"):
            return "Demeanours (DW)"
        return f"{'Character Creation' if slug.startswith('character') else 'Advancement'} ({slug.split('-')[-1].upper()})"

    def front(title, slug, kind, lines, src):
        return ["---", f"title: {json.dumps(title, ensure_ascii=False)}", f"slug: {slug}", f"type: {kind}", f"created: {today}", f"updated: {today}", f"lines: [{', '.join(lines)}]",
                f"tags: [rules, character-creation{', index' if kind == 'index' else ''}, {', '.join('line-' + x for x in lines)}]", "sources:", *src, "---", "", f"# {title}", ""]

    done = {}
    for slug, body in pages.items():
        more, more_pages = codex_demeanours(args.raw_dir, meta) if slug == "demeanours-dw" else ([], [])
        body += more
        src = sorted(cited[slug], key=lambda s: (BOOKS.index(s[0]), s[1]))
        lines = list(dict.fromkeys(LINE[b] for b, _ in src))
        heads = [slugify(x.lstrip("# ")) for x in body if x.startswith("#")]
        if twice := {h for h in heads if heads.count(h) > 1}:
            raise SystemExit(f"{slug}: headings twice: {twice}")
        see = []
        if slug.startswith("character"):
            see = [f"See also: [Advancement ({lines[0].upper()})](advancement-{lines[0]}.md), [Character Names](names.md)" + (", [Demeanours (DW)](demeanours-dw.md), [Chapter Creation (DW)](chapter-creation-dw.md), [Trials of the Aspirant (DW)](trials-of-the-aspirant-dw.md)" if lines == ["dw"] else ", [Paths of the Dark Gods (BC)](paths-of-the-dark-gods-bc.md)" if lines == ["bc"] else "") + ".", ""]
        done[slug] = [*front(titled(slug), slug, "rules", lines, [f'  - "{LINE[b]}/{b} p{p}"' for b, p in src] + [f'  - "dw/{ROB} p{p}"' for p in more_pages]), *see, *body]
    rows = []
    for ln in LONG:
        more = {"dh1": "[Ascended Characters](ascended-characters-dh1.md)", "dw": "[Demeanours](demeanours-dw.md), [Chapter Creation](chapter-creation-dw.md), [Trials of the Aspirant](trials-of-the-aspirant-dw.md)", "bc": "[Paths of the Dark Gods](paths-of-the-dark-gods-bc.md)", "rt": "[Xenos Characters](xenos-characters-rt.md)"}.get(ln, "")
        rows.append([LONG[ln], f"[Character Creation](character-creation-{ln}.md)", f"[Advancement](advancement-{ln}.md)", more])
    done["character-creation"] = [*front("Character Creation and Advancement", "character-creation", "index", list(LONG), [f'  - "{LINE[b]}/{b}"' for b in BOOKS]),
                                  *md(["Line", "Creation", "Advancement", "More"], rows), "", "Name tables of all lines: [Character Names](names.md)."]
    if args.check:
        for slug, ls in done.items():
            print(f"\n## {slug} {len(chr(10).join(ls))} | " + " | ".join(x for x in ls if x.startswith("#")))
        print("\nLOOKS CUT", *(f"{s} p{q} [{h[:26]}] {x[:80]} … {x[-60:]}" for s, q, h, x in odd), sep="\n")
        print("\nLEFT OUT", *(f"{b[:3]} p{q} {x[:110]}" for b, q, x in left), sep="\n")
    else:
        for slug, ls in done.items():
            write_page(args.out / "character-creation" / f"{slug}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n")
    print(f"{len(done) - 1} pages on character creation and advancement, and an index")
    return 0


if __name__ == "__main__":
    sys.exit(main())
