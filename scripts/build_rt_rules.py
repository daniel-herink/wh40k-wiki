"""build_rt_rules.py -- further rules of Rogue Trader: social encounters, Background Endeavours, criminal reputation, ready-made Endeavours, custom equipment (fan)
in entities/rules/, ship roles and Dark Eldar ships in entities/starship-rules/, xenos characters in entities/character-creation/, and additions to pages of
other scripts (ADD), so it runs after those.

EXTRA is written by build_rules_pages.py. SPEC gives, for each page, the stretches of the books in page order; a line of text between them is printed as it is, and
"## Kroot" starts a part, whose name goes behind headings that repeat. Tables come from data/rt_tables.json and stand behind the paragraph named in TABLE_AT; their rows are
taken out of the running text. Every repair (TEXT, MOVE) has to fit exactly once, or the build stops. --check writes nothing and prints outline and leftovers.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_black_crusade import rows_of  # noqa: E402
from build_corruption_pages import paragraphs  # noqa: E402
from build_dark_arts import labelled  # noqa: E402
from build_dh1_rules import add  # noqa: E402
from build_inquisition import in_table  # noqa: E402
from build_item_pages import LINE_NAMES, not_official, source_label  # noqa: E402
from build_rules_pages import QUOTE, md, name_of, sq, stretch  # noqa: E402
from build_skill_pages import mended  # noqa: E402
from page_io import write_page  # noqa: E402

I, H, N, S, E, F, TC, C = "rt-intothestorm", "rt-hostileacquisitions", "rt-the-navis-primer", "rt-the-soul-reaver", "rt-edgeoftheabyss", "rt-faithandcoin", "rt-taucharacterguide", "rt-corerulebook"
FY, FL, EC = "rt-the-fringe-is-yours", "rt-fear-and-loathing-1-5-2", "rt-eldar-character-guide"
BOOKS = [C, I, H, N, S, E, F, TC, FY, FL, EC]
T = "../traits/"
FAN = "_Fan-made material._"
LABOURS = "labours"                                          # stands for the five Labours of Faith, cut to their rules
SPEC = {
    "social-encounters": ("rules", "Social Encounters", "Interaction and Lore Skills in social situations, dispositions, Interaction Challenges", [(I, 205, "Social Interaction Challenges", 208, "Meta and Background Endeavours")]),
    "background-endeavours": ("rules", "Meta and Background Endeavours", "Endeavours that span a campaign; Endeavours left to subordinates", [(I, 208, "Meta and Background Endeavours", 215, "Sample Meta")]),
    "criminal-reputation": ("rules", "Criminal Reputation", "five reputations and their Achievement Points, consequences of crimes, wanted criminals and Acquisition", [
        (H, 24, "The Criminal Reputation", 25, "Pirates of the Koronus Expanse"), (H, 26, "The Birth of a Legend", 30, None), (H, 102, "Mechanical Consequences", 103, "Criminal Endeavours"),
        (H, 109, "Wanted Criminals and Acquisition", 110, None)]),
    "ready-made-endeavours": ("rules", "Ready-Made Endeavours", "a Meta Endeavour, criminal Endeavours, Endeavours and components for factions of the Expanse, Labours of Faith", [
        "The Common Endeavours of the Core Rulebook are on [Endeavours](endeavours.md).",
        "## Meta Endeavour: Exploit Star Cluster SH-01-0151", (I, 215, "The Star Cluster", 222, None),
        "## Criminal Endeavours", (H, 103, "Criminal Endeavours", 109, "Wanted Criminals and Acquisition"),
        "## Factions of the Expanse", (E, 58, "Endeavour: Purge the Freebooterz from the Rephenid Cluster", 59, "The Eldar"), (E, 66, "Endeavour: Establish a Compact with the Children of Thorns", 67, "The Kroot"),
        "## Endeavour Components", (E, 92, "Endeavour Components", 92, "House Krin"), (E, 93, "Endeavour Component: Backing from House Krin", 94, "The Kasballica Mission"),
        (E, 94, "Endeavour Component: Contacts in the Kasballica", 95, "The Blessed Apostles of Saint Asceline"), (E, 96, "Endeavour Component: Ascelinite Pilgrims", 96, "The Inquisition"),
        (E, 96, "Endeavour Component: Inquisitorial Attentions", 97, None), (E, 98, "Endeavour Component: Commissioned by the Imperial Navy", 98, "Salvatorum Laborus"),
        (E, 99, "Endeavour Component: Hunt or Help the Salvatorum Laborus Cadre", 100, None),
        "## Labours of Faith", "Requirements, Objectives and rewards only; the book adds advice and a worked-out example to each.", LABOURS]),
    "custom-equipment-fan": ("rules", "Custom Equipment (Fan-Made)", "creating drones, weapons, armour, force fields and vehicles", [
        FAN, "Ships have rules of the same kind on [Fan-Made Starship Rules](../starship-rules/fan-made-starship-rules.md).",
        "## Drones", (FY, 110, "Custom Drone Creation", 114, None), "## Weapons, Armour and Force Fields", (FY, 138, "Custom Gear Creation", 143, None), "## Vehicles", (FY, 153, "Custom Vehicle Creation", 155, None)]),
    "ship-roles": ("starship-rules", "Ship Roles", "who does what aboard, from Lord-Captain to Ship's Steward: careers, Skills, benefits", [(I, 225, "Ship Roles", 234, None)]),
    "dark-eldar-starships": ("starship-rules", "Dark Eldar Starships", "shadowfields, mimic engines, weapons, special rules", [(S, 136, "Dark Eldar Voidships", 138, None)]),
    "xenos-characters-rt": ("character-creation", "Xenos Characters (RT)", "", [
        (I, 47, "Xenos Characters", 48, None),
        "## Kroot", f"Career: [Kroot Mercenary](../careers/kroot-mercenary-rt.md). Traits of all Kroot: [Eaters of the Dead]({T}eaters-of-the-dead.md), [Fieldcraft]({T}fieldcraft-trait.md), [Kroot Beak]({T}kroot-beak.md), [Kroot Physiology]({T}kroot-physiology.md).",
        (I, 49, "Alien Biology", 50, "Kroot Traits"), (I, 50, "Kroot Kindreds", 51, "Kroot Talents"),
        "## Orks", f"Careers: [Ork Freebooter](../careers/ork-freebooter-rt.md), [Ork Weirdboy](../careers/ork-weirdboy-rt.md). Traits of all Orks: [‘Ard]({T}ard.md), [Made Fer Fightin’]({T}made-fer-fightin.md), [Make It Work]({T}make-it-work.md), [Might Makes Right]({T}might-makes-right.md), [Mob Rule]({T}mob-rule.md).",
        (I, 58, "Alien Biology", 59, None), (I, 61, "Ork Player Characters", 61, "Traits and Abilities"), (I, 61, "Common Skills", 61, "‘Ard"), (I, 62, "An Alien Mind", 62, "Might Makes Right"), (I, 62, "Ork Origins: Da Klan", 64, "Skills and Talents"), (I, 64, "Ork Language", 64, "Literacy (Advanced)"),
        "## Ork Weirdboyz", "Weirdboyz use the rules for Orks above, with the following differences. The Characteristics, starting Wounds and Fate Points are the same.", (N, 50, "Weirdboyz in a Scrap", 51, "Training Vs. Instinct"), (N, 54, "Ork Origins: Clans", 54, "Speak Not Unto the Alien"),
        "## Dark Eldar", f"Careers: [Kabalite Warrior](../careers/kabalite-warrior-rt.md), [Wych](../careers/wych-rt.md). Traits of all Dark Eldar: [Keen Senses]({T}keen-senses.md), [Matchless Grace]({T}matchless-grace.md), [Soul’s Nemesis]({T}souls-nemesis.md), [Power Through Pain]({T}power-through-pain.md).",
        (S, 97, "Alien Biology", 98, "Traits and Abilities"), (S, 98, "Common Skills", 98, "Keen Senses"), (S, 99, "An Alien Mind", 99, "Speak Not Unto the Alien"), (S, 99, "Xenos Origins: Vile Pleasures", 101, None),
        "## Tau", "Career: [Fire Warrior](../careers/fire-warrior-rt.md).", "**Other versions:** [Tau](#tau-fan-made) (Fear and Loathing, fan); [T’au](#tau-fan-made-1) (The Fringe is Yours, fan)", (TC, 6, "Alien Physiology and Psychology", 7, None), (TC, 7, "Tau Explorers", 9, "Tau Skills"),
        "## Tau, fan-made", FAN, "Careers: [Cadre Fireblade](../careers/cadre-fireblade-rt.md), [Pathfinder](../careers/pathfinder-rt.md), [Combat Engineer](../careers/combat-engineer-rt.md).", "**Other versions:** [Tau](#tau) (Tau Character Guide, official); [T’au](#tau-fan-made-1) (The Fringe is Yours, fan)", (FL, 7, "Tau Family Line Origin", 8, "Tau Talents"),
        "## T’au, fan-made", FAN, "Careers: [Air Caste Sky Captain](../careers/air-caste-sky-captain-rt.md), [Water Caste Ambassador](../careers/water-caste-ambassador-rt.md).", "**Other versions:** [Tau](#tau) (Tau Character Guide, official); [Tau](#tau-fan-made) (Fear and Loathing, fan)", "The Fringe is Yours (p. 35) leaves the choice between two ways of creating a T’au character: the [method of the official Tau Character Guide](#tau) or the one below. They differ in Characteristics and Fate Points, and in the choice between Classified Competence and the family line and training options.", (FY, 36, "T’au Sept Origins", 39, "Air Caste Sky Captain Talents"),
        "## Eldar Corsairs", FAN, "Career: [Eldar Corsair](../careers/eldar-corsair-rt.md).", (FL, 25, "Craftworld Origin", 26, "Corsair Traits"),
        "## Eldar Outcasts", FAN, "Careers: [Path of the Outcast](../careers/path-of-the-outcast-rt.md), [Path of the Seer](../careers/path-of-the-seer-rt.md).", (EC, 24, "Chapter 3: Eldar Explorers", 27, None),
        "## Harlequins", FAN, "Career: [Aeldari Harlequin](../careers/aeldari-harlequin-rt.md).", (FY, 7, "The Saedaths", 8, "Harlequin Traits"),
        "## Necrons", FAN, "Careers: [Nemesor](../careers/nemesor-rt.md), [Cryptek](../careers/cryptek-rt.md), [Deathmark](../careers/deathmark-rt.md), [Vargard](../careers/vargard-rt.md), [Triarch Praetorian](../careers/triarch-praetorian-rt.md); with rules of its own for making a character, [Reawakened Necron](../careers/reawakened-necron-rt.md).", (FL, 34, "Dynasty Fealty", 35, "Necron Traits"),
        "## Old Slann", FAN, f"Careers: [Saurus Scar Veteran](../careers/saurus-scar-veteran-rt.md), [Skink Oracle](../careers/skink-oracle-rt.md). Traits: [Cold Blooded]({T}cold-blooded.md), [Scaly Skin]({T}scaly-skin.md).",
        (FY, 17, "Sacred Spawnings", 18, "Old Slann Traits"), (FY, 18, "Alien Biology, Alien Mind", 18, "Scar Veteran Talents"), (FY, 25, "Skink Oracle Characteristics", 25, "Old Slann Traits")]),
}
INDEX = {s: (t, c) for s, (f, t, c, _) in SPEC.items() if f == "rules"}
STARSHIP_INDEX = {s: (t, c) for s, (f, t, c, _) in SPEC.items() if f == "starship-rules"}
EXTRA = {"profit-factor-and-acquisition": [(I, 222, "Expanded Acquisition Rules", 225, "Ship Roles")]}
SEE = {
    "social-encounters": "[Interaction](interaction.md), [Social Conflict](social-conflict.md), [Exploration and Investigation](exploration-and-investigation.md)",
    "background-endeavours": "[Endeavours](endeavours.md), [Ready-Made Endeavours](ready-made-endeavours.md), [Profit Factor and Acquisition](profit-factor-and-acquisition.md)",
    "criminal-reputation": "[Endeavours](endeavours.md), [Criminal Endeavours](ready-made-endeavours.md#criminal-endeavours), [Profit Factor and Acquisition](profit-factor-and-acquisition.md)",
    "ready-made-endeavours": "[Endeavours](endeavours.md), [Meta and Background Endeavours](background-endeavours.md), [Criminal Reputation](criminal-reputation.md)",
    "custom-equipment-fan": "[Weapon Profiles](weapon-profiles.md)",
    "ship-roles": "[Starship Combat](starship-combat.md), [Crew Population and Morale](crew-population-and-morale.md)",
    "dark-eldar-starships": "[Eldar Starships](eldar-starships.md), [Starship Combat](starship-combat.md)",
    "xenos-characters-rt": f"[Character Creation (RT)](character-creation-rt.md), [Advancement (RT)](advancement-rt.md), [Non-Imperial]({T}non-imperial.md), [Speak Not Unto the Alien]({T}speak-not-unto-the-alien.md)",
}
CAREERS = {"cadre-fireblade": (FL, 59, "Cadre Fireblade"), "pathfinder": (FL, 59, "Pathfinder"), "combat-engineer": (FL, 59, "Combat Engineer"), "eldar-corsair": (FL, 59, "Eldar Corsair"), "nemesor": (FL, 59, "Necron Nemesor"),
           "cryptek": (FL, 60, "Necron Cryptek"), "deathmark": (FL, 60, "Necron Deathmark"), "vargard": (FL, 60, "Necron Vargard"), "triarch-praetorian": (FL, 60, "Triarch Praetorian"), "aeldari-harlequin": (FY, 52, "Harlequin"),
           "saurus-scar-veteran": (FY, 52, "Scar Veteran"), "skink-oracle": (FY, 52, "Skink Oracle"), "air-caste-sky-captain": (FY, 52, "Air Caste Sky Captain"), "water-caste-ambassador": (FY, 52, "Water Caste Ambassador")}


def after(career):
    """Where the special ability of a career ends: at the next one of the same book, or with the page."""
    names = list(CAREERS)
    b, p, _ = CAREERS[career]
    later = CAREERS.get(names[names.index(career) + 1]) if career != names[-1] else None
    return (later[1], later[2] + " Special Ability") if later and later[0] == b else (p + 1, None)


PAGE_END = r"\n<!-- errata -->\n\n## Errata|\Z"                 # not the errata of a single item
# relics that act as ship Components: (page, name, anchor, Power, Space, SP), for the comparison table and the index of Components
RELICS = [("additional-facilities", "The Grand Compendium", "the-grand-compendium", "1", "3", "N/A, Unique"), ("archeotech-components", "“Ubertas” Device", "ubertas-device", "3", "1", "N/A, Unique")]
# additions: (page, item heading or None for the whole page, what they stand in front of, heading of the addition, level of the headings in it, stretches)
ADD = [
    ("rules/mass-combat", None, r"\n## Black Crusade\n", "## Rogue Trader", 3, [(C, 293, "Mass Combats", 294, None)]),
    ("dark-arts/sorcery", None, None, "## Rogue Trader", 3, ["The Talents: [Sorcerer](../talents/sorcerer.md), [Master Sorcerer](../talents/master-sorcerer.md), [Sorcerous Power](../talents/sorcerous-power.md).",
     (E, 85, "The Dark Art of Sorcery", 86, "Sorcerer (Talent)"), (E, 87, "Universal Sorcery Rules", 87, "Saynay Sorcerer")]),
    ("navigators/duels-and-shipboard-actions", None, None, "## Astropaths and Navigators in Starship Combat", 3, [(I, 201, "Astropaths and Navigators in Starship Combat", 203, None), (N, 100, "New Astropath Shipboard Actions", 101, None)]),
    ("psychic-rules/using-psychic-powers", None, r"\n### Errata \(RT\)\n", "### Astropathic Choirs (RT)", 4, [(I, 200, "Astropathic Choirs", 201, "Astropaths and Navigators in Starship Combat")]),
    ("gear/other-gear", "Vial of Aleynikov's Bane", None, "#### The Grasping Rot", 5, [(F, 107, "The Grasping Rot", 107, "The Folio Languor")]),
    ("starship-components/additional-facilities", None, PAGE_END, "## The Grand Compendium", 4, [
        "| Source | Page | Hull types | Power | Space | SP |\n|---|---|---|---|---|---|\n| RT Faith and Coin | 106 | – | 1 | 3 | N/A, Unique |", (F, 108, "The Grand Compendium", 108, "The Contriver’s Signet")]),
    ("starship-components/archeotech-components", None, PAGE_END, "## “Ubertas” Device", 4, [
        "| Source | Page | Hull types | Power | Space | SP |\n|---|---|---|---|---|---|\n| RT Faith and Coin | 106 | – | 3 | 1 | N/A, Unique |", (F, 106, "“Ubertas” Device", 106, "The Relics of Nadine Aleynikov")]),
    *((f"careers/{c}-rt", None, r"\n## Characteristic advances\n", "## Special ability", 0, [(b, p, h + " Special Ability", *after(c))]) for c, (b, p, h) in CAREERS.items()),
]
# headings set in two or more lines: (book, page, the parts, the heading)
JOIN = [
    (I, 200, ["Astropathic", "Choirs"], "## Astropathic Choirs"), (I, 200, ["ASTROPATHBURN OUT (OPTIONAL)"], "#### Astropath Burn-Out (Optional)"), (I, 201, ["Astropaths and Navigators", "in Starship", "Combat"], "## Astropaths and Navigators in Starship Combat"),
    (I, 205, ["Social Interaction", "Challenges"], "## Social Interaction Challenges"), (I, 208, ["Meta and Background", "Endeavours"], "## Meta and Background Endeavours"), (I, 209, ["DESIGNING COMPONENT ENDEAVOURS", "AND OBJECTIVES"], "#### Designing Component Endeavours and Objectives"),
    (I, 210, ["RE SOLVING META ENDEAVOURS"], "#### Resolving Meta Endeavours"), (I, 214, ["REAPINGREWARDS AND DEALING WITH CONSEQUENCES"], "#### Reaping Rewards and Dealing With Consequences"),
    (I, 215, ["Endeavour: Exploit Star Cluster SH-01-"], "#### The Star Cluster"), (I, 218, ["Objective 2: Make Contacts WithinPowerful Organisations"], "#### Objective 2: Make Contacts Within Powerful Organisations"),
    (I, 219, ["SURVEY ASTEROID FIELDS, GAS CLOUDS", "AND OTHER NATURAL RESOURCES"], "#### Survey Asteroid Fields, Gas Clouds and Other Natural Resources"), (I, 219, ["SABOTAGE RIVALTRADE DYNASTY MAKING INROADS IN CLUSTER"], "#### Sabotage Rival Trade Dynasty Making Inroads in Cluster"),
    (I, 220, ["ESTABLISH TRADE ROUTES FROM SH- 01-0151 TO THE IMPERIUM"], "#### Establish Trade Routes from SH-01-0151 to the Imperium"), (I, 220, ["Objective 3: Commerce Raiding and Running theRivals Out"], "#### Objective 3: Commerce Raiding and Running the Rivals Out"),
    (I, 221, ["ESTABLISH A COLD TRADE IN NEWLY", "DISCOVERED XENOS ARTEFACTS"], "#### Establish a Cold Trade in Newly Discovered Xenos Artefacts"), (I, 222, ["Expanded Acquisition", "Rules"], "## Expanded Acquisition Rules"), (I, 61, ["TRAITS AND", "ABILITIES"], "#### Traits and Abilities"),
    (E, 58, ["ENDEAVOUR: PURGE THE FREEBOOTERZ", "FROM THE REPHENID CLUSTER"], "#### Endeavour: Purge the Freebooterz from the Rephenid Cluster"), (E, 66, ["ENDEAVOUR: ESTABLISH A COMPACT", "WITH THE CHILDREN OF THORNS"], "#### Endeavour: Establish a Compact with the Children of Thorns"),
    (E, 99, ["ENDEAVOUR COMPONENT: HUNT OR", "HELP THE SALVATORUM LABORUS CADRE"], "#### Endeavour Component: Hunt or Help the Salvatorum Laborus Cadre"),
    (FY, 110, ["Custom Drone", "Creation"], "## Custom Drone Creation"), (FY, 138, ["Custom Gear", "Creation"], "## Custom Gear Creation"), (FY, 153, ["Custom Vehicle", "Creation"], "## Custom Vehicle Creation"),
]
# text: (book, page, pattern, replacement); "\n" cuts, an empty paragraph goes
TEXT = [
    (I, 215, r"^0151 E$", ""), (I, 215, r"^ighteen months", "Eighteen months"), (I, 201, r"Void Un it", "Void Unit"), (I, 200, r"muchneeded", "much-needed"), (I, 210, r"Scope ofthe", "Scope of the"),
    (I, 225, r"^–Bosun Vor aboard the Bansidhe R$", ""), (I, 225, r"^les are positions of command responsibility upon the$", "Roles are positions of command responsibility upon the"), (I, 225, r"^o Rogue Trader’s vessel", "Rogue Trader’s vessel"),
    (I, 228, r"^Examples of Immediate Subordinates Helm", "#### Examples of Immediate Subordinates\nHelm"),
    (FY, 139, r"^Cannon DAMAGE ", "#### Damage\n"), (FY, 139, r"^.*Meltagun MAGAZINE ", "#### Magazine\n"), (FY, 139, r"^.*Heavy Bolter RELOAD ", "#### Reload\n"), (FY, 140, r"^.*Chain Fist (?=The astute)", ""),
    (FY, 142, r"^.*Shadowfield BURNOUT ", "#### Burnout\n"), (FY, 153, r"^.*Flyer MANEUVERABILITY ", "#### Maneuverability\n"), (FY, 153, r"^.*Flyer HULL INTEGRITY ", "#### Hull Integrity\n"), (FY, 154, r"^.*Strongpoint CREW AND CARRYING CAPACITY ", "#### Crew and Carrying Capacity\n"),
    (FY, 141, r"^Armor \*Some armors", "*Some armors"), (FY, 153, r"^C$", ""), (FY, 153, r"^reating new", "Creating new"), (FY, 110, r"^A$", ""), (FY, 110, r"^large variety", "A large variety"), (FY, 113, r"^## Alternate$", ""),
    (FY, 138, r"melee weapons th th are harder to extract, since 6 and 7 edition made changes to Melee weapons before the RPG could th catch up\. Even stranger is how 9 edition",
     "melee weapons are harder to extract, since 6th and 7th edition made changes to Melee weapons before the RPG could catch up. Even stranger is how 9th edition"),
    (FY, 37, r"^Farsight Enclaves ", "#### Farsight Enclaves\n"), (FY, 37, r"^THE HOUSE OF KORST'LA .*$", ""), (FY, 37, r"^-If your Primary", "• If your Primary"), (FY, 37, r" -If your Primary Trait is from Sector B", " • If your Primary Trait is from Sector B"),
    (FY, 37, r" -If your Primary Trait is from Sector D", " • If your Primary Trait is from Sector D"), *((FY, p, rf"^SECTOR {c} TRAITS ", f"#### Sector {c} Traits\n") for p, c in ((37, "A"), (38, "B"), (38, "C"), (38, "D"), (38, "E"))),
    (FY, 8, r"end of the encounter Malicious", "end of the encounter. Malicious"), (FY, 8, r"You stillmake", "You still make"), (FY, 17, r"coldblooded", "cold-blooded"), (FY, 17, r"oncelegendary", "once-legendary"),
    (FL, 59, r"next turn\. -Treat", "next turn.\n• Treat"), (FL, 59, r" -Reduce the enemy", " • Reduce the enemy"), (FL, 59, r" -Reduce vehicle", " • Reduce vehicle"), (FL, 60, r"^NECRON DEATHMARK SPECIAL ABILITY$", "#### Necron Deathmark Special Ability"),
    (FL, 60, r"^TRIARCH PRAETORIAN SPECIAL ABILITY$", "#### Triarch Praetorian Special Ability"), *((FL, 60, rf"^-Harbinger of {n} ", f"¶**Harbinger of {n}:** ") for n in ("Transmogrification", "the Storm", "Eternity", "Destruction", "Despair", "Harmonization")),
    (EC, 25, r"^## Paths of Ages Past:$", ""), (EC, 25, r"^Eldar embark upon", "#### Paths of Ages Past\nEldar embark upon"), (I, 49, r"previouslyunknown", "previously-unknown"), (I, 49, r"Tauadapted", "Tau-adapted"),
    (TC, 7, r"everdeveloping", "ever-developing"), (E, 66, r"agreedupon", "agreed-upon"), (E, 67, r"— i t is", "—it is"), (S, 97, r"humanmade drugs", "human-made drugs"), (S, 98, r"humanmade war", "human-made war"), (S, 100, r"carefullywrought", "carefully-wrought"),
    (TC, 8, r"^#### Tau Fire Warrior$", ""), (TC, 8, r"^#### WS BS S T Ag Int Per WP Fel$", ""), (TC, 8, r"^25 35 30 30 20 30 35 30 25$", ""), (TC, 8, r" Movement: 2/4/6/12", "\nTau Fire Warrior: WS 25, BS 35, S 30, T 30, Ag 20, Int 30, Per 35, WP 30, Fel 25. Movement: 2/4/6/12"),
    *((I, 58, rf"^{x}.*$", "") for x in ("that plague Imperial shipping", "Negotiating with Orks is", "For reasons few can guess")),      # the end of p. 57
    (S, 136, r"real pace raids", "realspace raids"), (FY, 138, r"^Well, gentlemen\? Are you ready to sign\?”$", ""), (FY, 139, r"highpenetration", "high-penetration"), (FY, 113, r"goodquality", "good-quality"), (FY, 37, r"Battlesuitmounted", "Battlesuit-mounted"),
    (I, 215, r"twobit", "two-bit"), (EC, 24, r" 2\. The player", "¶2. The player"), (EC, 24, r" 3\. Finally", "¶3. Finally"),
    (TC, 7, r"Subtypes: Concentration Until", "¶Subtypes: Concentration¶Until"), (TC, 7, r"Subtypes: Attack, Concentration, Ranged The", "¶Subtypes: Attack, Concentration, Ranged¶The"),
    (I, 222, r"^Frigate Litvyak$", ""), (E, 96, r"^Requirement: None$", "**Requirement:** None."), (E, 96, r"^Requirements: None$", "**Requirements:** None."), (H, 106, r"tradefocused", "trade-focused"),
    (E, 86, r"^#### BECOMING A SORCERER$", ""), (H, 105, r"^### –Nathin Tsanthos$", ""), (H, 24, r"^who turned to a life of piracy.*$", ""), (H, 25, r"^After a vicious, three-day.*$", ""), (H, 105, r"^Mister Tocara, I find myself.*$", ""),
]
# move: (book, page, first words, page, first words of the paragraph it goes behind; "+": it goes on in the middle of the sentence)
MOVE = [
    (H, 28, "deniability when it comes", 27, "+Some Rogue Traders who have taken"), (H, 28, "To gain a reputation as a Legitimate", 27, "Some Rogue Traders who have taken"), (H, 29, "A reputation as a Mercenary", 28, "Not all criminals are smooth"),
    (I, 63, "methods. Their name comes", 63, "+Tending to be primitive"), (I, 51, "#### STALKER", 50, "Certain Kindred of Kroot"), (I, 51, "The predecessors of these Kroot", 51, "#### STALKER"),
    (E, 86, "Sorcery Talents are available", 86, "In ROGUE TRADER, the powers"), (TC, 8, "The Tau Explorer has proven", 8, "#### Heightened Significance"), (TC, 8, "Once per encounter, a Tau", 8, "Although most large vehicles"), (TC, 8, "feared. Characters who prove", 8, "+Through some heroic feat"),
    (I, 209, "numerous random encounters", 209, "+as their primary requirements"), (I, 210, "page 278 of ROGUE TRADER", 210, "+Just as Common Endeavours require"), (I, 207, "needed can be similar", 207, "+As with exploration Challenges"),
    (I, 207, "When undertaking an interaction", 207, "As with exploration Challenges"), (I, 208, "of an interaction Challenge", 207, "+When undertaking an interaction"), (I, 208, "The difficulty of each individual", 207, "When undertaking an interaction"),
    (I, 226, "fate of thousands", 225, "+A void-ship is a mighty"), (I, 226, "#### WHY ROLES?", 225, "It is important to note"), (I, 226, "Separating Roles from Careers", 226, "#### WHY ROLES?"),
]
H3 = {"orkcharacteristics", "orkoriginsorkyknowwotz", "analienmind"}
UNTITLED = {(I, 201, "Astropaths and Navigators in Starship Combat"), (I, 225, "Ship Roles"), (I, 47, "Xenos Characters"), (H, 103, "Criminal Endeavours"), (E, 92, "Endeavour Components"), (S, 136, "Dark Eldar Voidships"), (I, 208, "Meta and Background Endeavours"), (H, 24, "The Criminal Reputation")}
SMALLCAPS = [(r"\bRogue TRadeR\b|\brogue trader(?= Core)", "Rogue Trader"), (r"InTo [Tt]he sToRm", "Into the Storm"), (r"baTTLefLeeT KoRonus", "Battlefleet Koronus")]
CAPS = re.compile(r"(?<=[.!?:]) ((?:[A-Z][A-Z’'-]+|A)(?: [A-Z’'-]+)*(?:\.{3})?)$")       # "... below. EATERS OF THE DEAD": the next heading
START = re.compile(r"((?:[A-Z][A-Z’'-]+ ){2,}[A-Z’'-]+\.{3}) (?=[A-Z][a-z])")               # "IF THE GLOVE FITS... The other matter"
# terms inside a paragraph that start one of their own; with a colon, or (LEAD) without
INLINE = {
    (FY, 7): ["Travelers", "Blaze of Light", "Player of the Light", "Capricious Reflections", "Winnowers", "Dark Deeds", "Player of the Dark", "Silken Knife", "Guardians", "Twilight Falls", "Player of the Twilight", "Malicious Frenzy"], (FY, 8): ["Malicious Frenzy", "Starting Wounds", "Starting Fate Points"],
    **{(FY, p): ["Characteristic Bonus", "Talent", "Coordinated Fire Arcs", "Focused Fire", "Strike Fast", "Hot-Blooded", "Masters of Urban Warfare", "Orbital Uplink", "Trading Partners", "Outflank", "Superior Craftsmanship", "Experimental Weaponry", "Devastating Counterstrike", "Drop Zone Clear",
                          "Strike Swiftly", "Play Their Part", "Adherents to the Teachings", "Calm Under Pressure", "Camouflage Experts", "Defensive Doctrines", "Blocking Tactics", "Fire Caste Marksmen", "Evasion Maneuvers", "Pinpoint Targeting", "Disengagement Protocols",
                          "Fire Saturation", "Reliable Weaponry", "Defenders of the Cause", "Reinforced Armor", "Hardened Warheads", "Turbojets", "Loyal to the End", "Rapid Retreat", "Enriched Reactors"] for p in (36, 37, 38)},
    **{(b, p): ["Benefits", "Starting Wounds", "Starting Fate Points"] for b, p in ((I, 51), (I, 64), (S, 100), (TC, 9), (FL, 8), (FL, 26), (FL, 35), (FY, 18), (FY, 25), (FY, 39))},
    (FL, 60): ["Skill", "Talent", "Trait", "Special", "Characteristics"], (N, 54): ["Bad Moons", "Blood Axes", "Death Skulls", "Evil Suns", "Goffs", "Snakebites"],
    (FL, 59): ["Volley Fire (Free)", "Supporting Fire (Reaction)", "Cover Fire (Free)", "Focus Fire (Free)"],
    **{(S, p): ["Master Starfarers", "Slave-takers", "Sharks of the Void", "Shadowfields", "Mimic Engines", "Arrogance and Spite", "Disintegrator Macrocannons", "Phantom Lance", "Attack Craft", "Torpedoes"] for p in (136, 137)},
}
LEAD = {
    (FL, 7): ["T’au", "Tau’n", "Bork’an", "Vior’la", "Fal’shia", "Dal’yth", "Sa’cea", "Bounty Hunter", "Hotshot Pilot", "Infiltrator", "Interrogator", "Sapper", "Spy"],
    (FL, 25): ["Alaitoc", "Biel-Tan", "Iyanden", "Saim-Hann", "Ulthwe", "Yme-Loc", "Raider", "Pathfinder", "Voidstorm Initiate", "Bladesworn Initiate", "Interpreter"],
    (FL, 34): ["Maynarkh Dynasty", "Nekthyst Dynasty", "Ogdobekh Dynasty", "Oruscar Dynasty", "Sautekh Dynasty", "The Archive of Solemnace", "Bodyguard", "Corpseman", "Noble", "Helmsman", "Triarch Agent", "War in Heaven Veteran"],
    (FY, 17): [f"Sacred Spawning of {n}" for n in ("Chotec", "Sotek", "Quetzl", "Tlazcotl", "Huanchi", "Tepok", "Itzl")],
    (EC, 25): ["Path of the Artisan", "Path of Awakening", "Path of Command", "Path of Dreaming", "Path of the Healer", "Path of the Mariner", "Path of the Scholar", "Path of the Seer", "Path of Service"], (EC, 26): ["Path of Shaping", "Path of the Thought Talker", "Path of the Warrior"],
}
# table -> first words of the paragraph it stands behind
TABLE_AT = {
    f"{I} 2-1": "As with human characters, Characteristics", f"{I} 2-2": "As with human characters, characteristics", f"{S} 4-1": "As with human characters, characteristics", f"{TC} 1-1": "As with human characters, Tau", f"{FL} 1-1": "Tau Explorers roll", f"{FL} 1-2": "Eldar Explorers roll",
    f"{FL} 1-3": "Necrons roll", f"{FY} 1-1": "Harlequin Explorers roll", f"{FY} 1-2": "Saurus Explorers roll", f"{FY} 1-3": "Skink Explorers roll", f"{FY} 1-4": "Air Caste Sky Captain and", f"{I} 7-1": "The difficulty for Interaction Tests", f"{I} 7-2": "The Interaction test difficulty is further",
    f"{I} 7-3": "While Interaction Skills can help", f"{I} 7-4": "Just as Common Endeavours require", f"{I} 7-5": "When attempting to acquire mercenaries", f"{I} 7-6": "Whether or not the Endeavour succeeds", f"{I} 7-7": "If the Endeavour has failed however", f"{I} 7-8": "Acquisition Tests aren’t used",
    f"{I} 7-9": "Similar to the increasing penalties", f"{H} 1-1": "Criminal reputations allow", f"{FY} drone": "Firmware upgrades to the drone", f"{FY} ranged-range": "How far a weapon", f"{FY} ranged-rate-of-fire": "At higher rates of fire", f"{FY} ranged-damage": "How hard a weapon hits. Damage scales",
    f"{FY} ranged-penetration": "The ease with which a weapon", f"{FY} ranged-magazine": "How much a weapon can", f"{FY} ranged-reload": "The speed at which a weapon", f"{FY} melee-damage": "How hard a weapon hits. Damage is", f"{FY} melee-penetration": "The ease with which a weapon",
    f"{FY} armour": "The defensive soak", f"{FY} field": "The chance a shield", f"{FY} vehicle-tactical-speed": "Vehicles have a Tactical", f"{FY} vehicle-cruising-speed": "Cruising Speed represents", f"{FY} vehicle-maneuverability": "The ease at which a vehicle", f"{FY} vehicle-hull-integrity": "Hull Integrity is how",
    f"{FY} vehicle-armor": "Slabs of defensive",
}
CAP = re.compile(r"(?:#+ )?Table \d+ ?[–—-] ?\d+\b(?!.*[a-z]\.$)")
DROP = re.compile(r"[—–-] ?[A-Z].{3,150}|[“\"].*[”\"] ?[—–-] ?.{3,60}|[“\"][^”\"]*[”\"]|\W*\d*\W*|\d[\d–-]+|\w|Characteristic (?:2d10|Weapon Skill).*|S/2/10 .*|Scale Achievement Points Needed .*|Weapon User .*|Tabletop.*")
KIND = re.compile(r"((?:Lesser|Greater|Grand) Endeavour)[:,]? ((?:\+\d Profit Factor|Profit Factor \+\d)(?:, [\d,]+ Achievement Points)?) ?")
THEME = r"(?:Trade|Military|Creed|Criminal|Exploration|Investigation|None)"
THEMES = re.compile(rf"(Themes|Keywords): ({THEME}(?:(?:, | or ){THEME})*) (?=[A-Z])")
ROLE = {"careerpreference": "Career Preference", "careerpreferences": "Career Preference", "examplesofimmediatesubordinates": "Examples of Immediate Subordinates", "importantskills": "Important Skills", "benefits": "Benefits"}


def repaired(rows, book):
    def at(page, start, what):
        n = [i for i, (p, x) in enumerate(rows) if p == page and x.startswith(start)]
        if len(n) != 1:
            raise SystemExit(f"{book} p. {page}: {what}: {start!r} found {len(n)} times")
        return n[0]
    for b, page, parts, new in JOIN:
        if b == book:
            n = [i for i in range(len(rows)) if rows[i][0] == page and [x.lstrip("# ") for _, x in rows[i:i + len(parts)]] == parts]
            if len(n) != 1:
                raise SystemExit(f"{book} p. {page}: heading {parts} found {len(n)} times")
            rows[n[0]:n[0] + len(parts)] = [(page, new)]
    for b, page, rx, new in TEXT:
        if b == book:
            n = [i for i, (p, x) in enumerate(rows) if p == page and re.search(rx, x)]
            if len(n) != 1:
                raise SystemExit(f"{book} p. {page}: {rx!r} found {len(n)} times")
            rows[n[0]:n[0] + 1] = [(page, y.strip()) for y in re.sub(rx, new, rows[n[0]][1]).split("\n") if y.strip()]
    for b, page, first, to, behind in MOVE:
        if b == book:
            _, x = rows.pop(at(page, first, "move"))
            k = at(to, behind.lstrip("+"), "behind")
            if behind[0] == "+":
                rows[k] = (rows[k][0], rows[k][1] + " " + x)
            else:
                rows.insert(k + 1, (page, x))
    out = []
    for p, x in rows:
        for a, new in SMALLCAPS:
            x = re.sub(a, new, x)
        if m := START.match(x):
            out.append((p, "#### " + m[1].capitalize()))
            x = x[m.end():]
        m = CAPS.search(x) if not x.startswith(("#", "|")) and len(x) > 60 else None
        if m and len(m[1]) > 5:
            out += [(p, x[:m.start()]), (p, "#### " + m[1])]
        else:
            out.append((p, x))
    return out


def paragraph(x, book, page):
    if "¶" in x:
        return [z for y in x.split("¶") if y.strip() for z in paragraph(y.strip(), book, page)]
    if (book, page) in ((FL, 59), (FL, 60), (FY, 52)):
        x = re.sub(r"^([A-Z][\w’ ]{3,40}?) ?– ?(?=[A-Z])", r"**\1:** ", x)
    if x.startswith("•"):
        return [re.sub(r"^- \*\*(Sorcerer):\*\*", r"- \1:", y) for y in labelled(x)]
    if x.startswith(("|", "**")) and not INLINE.get((book, page)):
        return [x]
    if m := KIND.match(x):
        return [f"**{m[1]}:** {m[2]}", *([x[m.end():]] if x[m.end():] else [])]
    if m := THEMES.match(x):
        return [f"**{m[1]}:** {m[2]}", x[m.end():]]
    for n in LEAD.get((book, page), []):
        if x.startswith(n + " "):
            return [f"**{n}:** {x[len(n) + 1:]}"]
    if names := INLINE.get((book, page)):
        rx = "|".join(map(re.escape, names))
        return [re.sub(rf"^({rx}): ", r"**\1:** ", y.strip()) for y in re.split(rf"(?<![\w*])(?=(?:{rx}): )", x) if y.strip()]
    return labelled(x)


def shown_table(key, t):
    num = key.split()[1]
    out = [f"**Table {num.replace('-', '–')}: {t['title']}**" if re.match(r"\d", num) else f"**{t['title']}**", ""]
    for _, head, rows in t["parts"]:
        out += md(head, rows)
    return out + [y for x in t["notes"] for y in (x, "")]


def heading(h):
    h = re.sub(r"\b(Sh-\d\d-\d+)", lambda m: m[0].upper(), name_of(h))
    h = re.sub(r"(?<=: )[a-z]", lambda m: m[0].upper(), h)
    for a, new in (("Sector a ", "Sector A "), ("Know -Wotz", "Know-Wotz"), ("Master-At-Arms", "Master-at-Arms"), ("Chapter 3: ", ""), ("T'au", "T’au"), ("r'la", "r’la"), ("a'cea", "a’cea"), ("l'yth", "l’yth"), ("k'an", "k’an")):
        h = h.replace(a, new)
    return h


def apart(body, level):
    """Headings that stand twice on a page get the name of the part they are in ("## " or "### ") behind them."""
    heads, part, out = [x.lstrip("# ") for x in body if x.startswith("###")], "", []
    for x in body:
        if x.startswith("#" * level + " "):
            part = x.lstrip("# ")
        if x.startswith("###") and heads.count(x.lstrip("# ")) > 1:
            x = f"{x} ({part})"
        out.append(x)
    again = [x for x in out if x.startswith("#") and out.count(x) > 1]
    if again:
        raise SystemExit(f"headings twice: {again}")
    return out


def section(rows, book, spec, tables, tag, used, left, base=3):
    body, seen, parts = [], [], []
    a, first, z, stop = spec
    suffix = f" ({tag})" if tag else ""
    for p, level, h, xs in stretch(rows, book, a, first, z, stop):
        s = sq(h)
        level = 3 if s in H3 else 4 if s.startswith("chartsh01") else level
        if parts and CAP.match(h):
            left.append((book, p, h))
            parts[-1][3].extend(xs)
        elif parts and s == "example":
            parts[-1][3].extend([(q, ("**Example:** " if i == 0 else "") + x) for i, (q, x) in enumerate(xs)])
        elif parts and book == I and 225 <= p <= 233 and s in ROLE:
            parts[-1][3].extend([(q, (f"**{ROLE[s]}:** " if i == 0 else "") + x) for i, (q, x) in enumerate(xs)])
        else:
            parts.append([p, level, h, list(xs)])
    for n, (p, level, h, xs) in enumerate(parts):
        keep, tabs = [], []
        for q, x in xs:
            if not x.startswith("**") and (x.startswith("|") or CAP.match(x) or QUOTE.fullmatch(x) or DROP.fullmatch(x) or in_table(x, tables, book, q) or rows_of(x, tables, book, q)):
                left.append((book, q, x))
                continue
            keep.append((q, x))
            seen.append(q)
            for k, s in TABLE_AT.items():
                if k.split()[0] == book and x.startswith(s) and k not in used + tabs and (tables[k]["page"] in (q, q + 1) or book == H):
                    tabs.append(k)
                    break
        title = heading(h)
        if m := re.match(r"Objective \d: .*", title):          # a line of its own, not a heading: they repeat in every Endeavour
            body += [f"**{title.rstrip('.')}**", ""]
            title = None
        if title and base and not (n == 0 and (base > 3 or (book, a, first) in UNTITLED)):
            body += [f"{'#' * (base if n == 0 or level < 4 or base > 3 else base + 1)} {title}{suffix}", ""]
        of = dict((x, q) for q, x in keep)
        whole = mended([x for _, x in keep])
        whole = [y for x in whole for y in re.split(r"(?<=^\*\*Requirement:\*\* None\.) |(?<=^\*\*Requirements:\*\* None\.) ", x)]
        for x in whole:
            q = next((q for y, q in of.items() if x.startswith(y)), p)
            body += [z_ for y in paragraph(x, book, q) for z_ in (y, "")]
            for k in [k for k in tabs if x.startswith(TABLE_AT[k])]:
                tabs.remove(k)
                used.append(k)
                seen.append(tables[k]["page"])
                body += shown_table(k, tables[k])
        for k in tabs:
            used.append(k)
            seen.append(tables[k]["page"])
            body += shown_table(k, tables[k])
    return body, seen


def cited(book, seen, meta):
    pages = sorted(set(seen))
    spans = [[pages[0], pages[0]]]
    for p in pages[1:]:
        if p - spans[-1][1] <= 1:
            spans[-1][1] = p
        else:
            spans.append([p, p])
    return f"_Source: {source_label({'slug': book, 'line': 'rt'}, meta)}{not_official({'slug': book}, meta)}, p. " + ", ".join(f"{a}–{z}" if z > a else str(a) for a, z in spans) + "_"


MORE = [r"^The missionary must make a choice", r"grant \+5 or \+10 bonuses", r"receive an additional 2 Profit Factor", r"purging heretics from one’s own ship"]       # rules outside the Objectives


def labours(rows):
    """The five Labours of Faith (Faith and Coin p. 41-61): requirements, size, Objectives with their themes and what completes them, special rewards."""
    body, name, want, more = [], None, False, [*MORE]
    objectives = 0
    text = []
    for p, x in rows:
        if 41 <= p <= 61:
            if text and not x.startswith("#") and not text[-1][1].startswith("#") and not re.search(r"[.!?:”)]$", text[-1][1]):
                text[-1] = (text[-1][0], text[-1][1] + " " + x)   # cut by a column or a page
            else:
                text.append((p, x))
    names = {"Reclaim a Lost Population", "Recover a Sacred Artefact", "Destroy a Xenos Threat", "Establish a Pilgrimage Route", "Root Out Heresy"}
    general = False
    for n, (p, x) in enumerate(text):
        h = x.lstrip("# ")
        if x.startswith("#"):
            general = False
            if h in names:
                name = h
                body += [f"### {h}", ""]
            elif re.match(r"(Lesser|Greater) Endeavour, ", h):
                head = text[n - 1][1].lstrip("# ").rstrip("!")
                body += [f"#### {name_of(head)}", "", f"**{h.split(', ')[0]}:** {h.split(', ')[1].replace('profit factor', 'Profit Factor')}", ""]
            elif m := re.match(r"OBJECT(?:IVE)? (\d): (.*)", h):
                body += [f"**Objective {m[1]}: {name_of(m[2])}**", ""]
                objectives += 1
                general = True
            continue
        if "•" in x and (want or re.search(r"(?i)example requirements: ", x)):
            items = re.split(r" ?• ?", x[x.index("•"):])[1:]
            body += ["**Example Requirements:**", "", *("- " + y.strip() for y in items), ""]
        want = bool(re.search(r"(?i)example requirements:$", x))
        if general and (m := THEMES.match(x)):
            body += [f"**Themes:** {m[2]}", ""]
        for y in re.split(r"(?<=[.!?]) (?=[A-Z“])", x):
            if y.startswith("Sample Objective"):
                general = False
            done = general and re.search(r"can be considered (?:complete|once)", y)
            special = next((r for r in more if re.search(r, y)), None)
            if special:
                more.remove(special)
            if done or special:
                body += [y, ""]
    if objectives != 15 or more or sum("can be considered" in y for y in body) != 14:      # the book has no such sentence for "Establish the Imperial Faith"
        raise SystemExit(f"Labours of Faith: {objectives} Objectives, {sum('can be considered' in y for y in body)} with an end, without a place: {more}")
    return body, list(range(41, 62))


def written(spec, text, tables, meta, used, left, tag="RT", base=3):
    body, src, run = [], [], []
    for i, s in enumerate(spec):
        if isinstance(s, str) and s != LABOURS:
            body += [s, ""]
            continue
        book = F if s == LABOURS else s[0]
        part, seen = labours(text[F]) if s == LABOURS else section(text[book], book, s[1:], tables, tag, used, left, base)
        body += part
        run += seen
        src += [f'  - "rt/{book} p{p}"' for p in sorted(set(seen))]
        later = spec[i + 1] if i + 1 < len(spec) else None
        if later is None or isinstance(later, str) or later[0] != book:
            body += [cited(book, run, meta), ""]
            run = []
    return body, src


def load(raw_dir, meta, data):
    return {b: repaired(paragraphs(raw_dir, meta[b]), b) for b in BOOKS}, json.loads((data / "rt_tables.json").read_text())


def extra_rules(slug, raw_dir, meta, data):
    """The further RT part of a page of general rules, for build_rules_pages.py -> (lines, source lines)"""
    text, tables = load(raw_dir, meta, data)
    body, src = written(EXTRA[slug], text, tables, meta, [], [])
    return body, list(dict.fromkeys(src))


def with_sources(path, src, line="rt"):
    """Name the books of an addition in the front matter; add the line where the page has it not."""
    t = path.read_text()
    head, rest = t.split("\n---\n", 1)
    new = [x for x in dict.fromkeys(src) if x not in head]
    head += "".join("\n" + x for x in new)
    order = list(LINE_NAMES)
    m = re.search(r"(?m)^lines: \[(.*)\]$", head)
    lines = [x.strip() for x in m[1].split(",")]
    if line not in lines:
        lines = sorted([*lines, line], key=order.index)
        head = head.replace(m[0], f"lines: [{', '.join(lines)}]")
        head = re.sub(r"(?m)^(tags: \[.*)\]$", rf"\1, line-{line}]", head)
    write_page(path, head + "\n---\n" + rest)


def listed(folder):
    """Name the relics in the comparison table of their page and in the index of Components."""
    index = folder / "starship-components.md"
    for page, name, anchor, power, space, sp in RELICS:
        path = folder / f"{page}.md"
        lines = path.read_text().split("\n")
        row = f"| [{name}](#{anchor}) | – | {power} | {space} | {sp} | "
        if not any(x.startswith(row) for x in lines):
            a = lines.index("## Comparison") + 2
            z = next(i for i in range(a, len(lines)) if not lines[i].startswith("|"))
            lines.insert(z, row + "– | " * (lines[a].count("|") - 7) + "RT Faith and Coin, p. 106 |")
            write_page(path, "\n".join(lines))
        lines = index.read_text().split("\n")
        at = [i for i, x in enumerate(lines) if x.startswith("| [") and f"]({page}.md) |" in x]
        if len(at) != 1:
            raise SystemExit(f"index of Components: {len(at)} rows for {page}")
        link = f"[{name}]({page}.md#{anchor})"
        if link not in lines[at[0]]:
            lines[at[0]] = lines[at[0]].removesuffix(" |") + f", {link} |"
            write_page(index, "\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", type=Path, help="write the pages into this folder instead, and print outline and leftovers")
    args = ap.parse_args()
    meta = {r["slug"]: r for r in json.loads(args.manifest.read_text())}
    text, tables = load(args.raw_dir, meta, args.manifest.parent)
    today, used, left, pages = datetime.date.today().isoformat(), [], [], {}
    for slug, (folder, title, _, spec) in SPEC.items():
        body, src = written(spec, text, tables, meta, used, left, "RT" if folder == "rules" and "fan" not in slug and slug != "ready-made-endeavours" else "")
        body = apart(body, 3 if slug == "custom-equipment-fan" else 2)
        fan = ", fan-made" if slug.endswith("-fan") else ""
        parted = any(x.startswith("## ") for x in body)
        pages[f"{folder}/{slug}"] = ["---", f"title: {json.dumps(title)}", f"slug: {slug}", "type: rules", f"created: {today}", f"updated: {today}", "lines: [rt]", f"tags: [rules, line-rt{fan}]", *(["authority: fan"] if fan else []), "sources:", *dict.fromkeys(src), "---", "",
                                     f"# {title}", "", f"**See also:** {SEE[slug]}", "", *([] if parted else [f"## {LINE_NAMES['rt']}", ""]), *body]
    extra = {f"extra-{s}": written(spec, text, tables, meta, used, left)[0] for s, spec in EXTRA.items()}
    blocks = []
    for page, item, front_of, head, base, spec in ADD:
        body, src = written(spec, text, tables, meta, used, left, "RT" if "rules/" in page or "dark-arts" in page else "", base)
        while body and not body[-1]:
            body.pop()
        blocks.append((page, item, front_of, [head, "", *body], src))
    if sorted(used) != sorted(tables):
        raise SystemExit(f"tables without a place, or placed twice: {sorted(set(tables) ^ set(used))} {[k for k in used if used.count(k) > 1]}")
    if args.check:
        args.check.mkdir(parents=True, exist_ok=True)
        for s, ls in {**pages, **extra, **{f"add-{p}-{(i or '')[:4]}": b for p, i, _, b, _ in blocks}}.items():
            t = re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n"
            (args.check / (s.replace("/", "_") + ".md")).write_text(t)
            print(f"\n## {s} {len(t)} | " + " | ".join(re.findall(r"(?m)^#{2,5} .*", t)))
        print("\nLEFT OUT", *(f"{b[3:]} {p} {x[:110]}" for b, p, x in left), sep="\n")
    else:
        for s, ls in pages.items():
            write_page(args.out / f"{s}.md", re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).rstrip() + "\n")
        for page, item, front_of, b, src in blocks:
            add(args.out / f"{page}.md", item, front_of, b)
            with_sources(args.out / f"{page}.md", src)
        listed(args.out / "starship-components")
    print(f"{len(pages)} pages of further RT rules, {len(blocks)} additions, {len(tables)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
