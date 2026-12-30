# Deathwatch: remaining player-facing rules, proposed layout

Step 7 of docs/ERRATA_AND_GAPS_PLAN.md, fourth line. Approved by the user, with the suggestions in section 7; being built. This file is removed once the pages are built.

Core = Deathwatch Core Rulebook, RoB = Rites of Battle, FF = First Founding, HtC = Honour the Chapter, EC = The Emperor's Chosen, JR = The Jericho Reach, OR = The Outer Reach, MoX = Mark of the Xenos, AA = The Achilus Assault, NI = The Nemesis Incident. Page numbers are PDF pages, as elsewhere in the wiki.
"New" marks sections that the plan does not list. They were found by comparing every page of every Deathwatch book with the wiki.
Folders are by topic; there is no Deathwatch folder.

## 1. The Chapters (new, the largest gap)

The wiki has the advances, Solo and Squad Mode abilities, psychic powers and trappings of the Chapters, but no page for a Chapter itself. Missing are what a character gets from his Chapter (Characteristic bonuses, restrictions, starting gear), the Chapter's Demeanour, and most of the Primarch's Curses and Pasts.

Proposal: a new folder `chapters/` with an index.

| Page | Contents | Source |
|---|---|---|
| 20 pages, one per Chapter | benefits and restrictions, Demeanour, combat doctrine, Pasts, Primarch's Curse, and links to the Chapter's advances, mode abilities, powers, trappings and Advanced Specialities | see below |
| `chapters/codex-chapters.md` | rules for a character of any Codex Chapter, four Codex Demeanours, the Codex Primarch's Curse | HtC p. 100-103 |
| `chapters/successor-chapters.md` | rules for creating a successor character; 30 smaller Chapters, grouped by progenitor | RoB p. 53-69; HtC p. 104-119 |

- Core p. 39-55: Black Templars, Blood Angels, Dark Angels, Space Wolves, Storm Wardens, Ultramarines.
- RoB p. 45-52: Imperial Fists.
- FF p. 8-33: Iron Hands, Raven Guard, Salamanders, White Scars.
- HtC p. 27-96: Blood Ravens, Red Scorpions, Marines Errant, Flesh Tearers, Crimson Fists, Howling Griffons, Novamarines, Raptors, Carcharodons.

The Novamarines, Flesh Tearers and Crimson Fists have older, shorter rules in RoB (p. 57, 64, 68). These go on the same page as a separate section.
All Primarch's Curses go on the Chapter pages: the 15 that are missing today, and the six of the Core Chapters, which move there from `corruption-and-mutation/insanity.md`. That page keeps the general rule (when a Curse sets in, and its levels) and gets a list of links to every Chapter's Curse.
The Pasts are handled the same way: those of the six Core Chapters move from `character-creation/character-creation-dw.md` to the Chapter pages, together with the additional ones from FF and HtC (FF p. 46, 53, 66, 75; HtC p. 16, 26). The step in character creation stays and links to them.

## 2. Other new pages

| Page | Contents | Source |
|---|---|---|
| `rules/renown-and-honours.md` (new) | earning, losing and using Renown; what Honours are; the 12 Honours, from the Aquila Token to the Skull and Motto; creating new ones | RoB p. 201-212 |
| `rules/support-assets.md` | Navy, Guard, Inquisition and Astartes assets; the assets of the three salients | RoB p. 215-225; JR p. 32-33, 90-91, 169-170 |
| `rules/heroic-legacies.md` | buying and using a Legacy, the Oath of Legacy, 18 squad Roles, 12 Manoeuvres, 8 packages | EC p. 79-97, 101-107 |
| `rules/oaths.md` (new) | the 12 Oaths of the salients and the 2 of the Dead Cabal in full; a linked list of every Oath. The 7 Oaths of single Chapters go on the Chapter pages; those of the Core Rulebook stay on `rules/missions.md` | JR p. 30-31, 88-89, 150-151; OR p. 34; for the Chapter pages FF p. 46, 54, 57, 67, 75 and HtC p. 17, 26 |
| `rules/followers.md` | background and frontline followers, creating, improving and replacing them, Hordes of followers | FF p. 106-113 |
| `armour/power-armour-history.md` (new) | rolling the Mark of a suit, the three new history tables, going without a helmet, older Marks in play | RoB p. 153-155 |

## 3. Additions to existing pages

- `rules/hordes.md`: splitting, regrouping, cover, massive, psychic and endless Hordes, Horde against Horde (MoX p. 131-134). The new Horde Traits (p. 134-137) have pages already.
- `rules/mass-combat.md`: Massed Battles, with the abstract and the detailed methods and turning points (MoX p. 138-143; JR p. 45-48, only what differs).
- `rules/requisition.md`: boosting, Reserve Requisition and regenerating it, Requisition as influence (RoB p. 213-214). New.
- `rules/cohesion-and-modes.md`: active and passive abilities, fostering teamwork, learning Squad Mode abilities of other Chapters (RoB p. 226-227). New.
- `character-creation/demeanours-dw.md`: 17 Demeanours of the salients and the Spectre of Death (JR p. 23-24, 81-83, 143-145; OR p. 35). New.
- `character-creation/character-creation-dw.md`: starting Skills and Talents, and the effects of the implants (Core p. 37). New.
- `rules/conversion-between-game-lines.md`: Deathwatch with Dark Heresy and Rogue Trader (RoB p. 70-73). New.
- `rules/missions.md`: the Chapter Mystery complication (NI p. 5). New.
- `vehicle-rules/driving-and-vehicle-combat.md`: the Titan critical hit chart (RoB p. 189). New.

## 4. The Legion of the Damned (question 3)

HtC p. 120-122: a player whose Battle-Brother has died can take over a Legionnaire for the rest of the battle. It is a character option with its own profile, not a normal Chapter. Proposal: `chapters/legion-of-the-damned.md`.

## 5. Left for step 8 (GM tools)

- Space hulk mission generator (Ark of Lost Souls p. 93-117).
- Mission building blocks (Game Master's Kit p. 28-31), Game Master chapter (Core p. 265-277).
- Salient and Dead Cabal campaigns, with their mission complications (JR p. 34-54, 92-109, 152-168; OR p. 39-47).
- Chapter campaigns, rivalries and conflicts of interest (FF p. 115-121; HtC p. 139-145).
- Local rules: psykers near the Hadex Anomaly (AA p. 84), the Eyes of Wrath (AA p. 107).

## 6. Not included

Adventures (The Emperor Protects, Rising Tempest, Ark of Lost Souls chapters I-III, Oblivion's Edge, Falling Star, Final Sanction, Extraction, The Longest Watch, Traitor's Dawn) and their ready-made characters. Background without rules: the Achilus Crusade, worlds of the Jericho Reach, histories of the Chapters and Traitor Legions, Watch Fortress Erioch, Deathwatch veterans and fallen heroes (EC p. 7-77; their relics have pages).

## 7. Questions

1. **One page per Chapter for the 20 with full rules, and one shared page for the 30 smaller successors?** Suggestion: yes. Most of the 30 have only a few paragraphs of rules.
2. **How much background on the Chapter pages?** Suggestion: the rules, the Demeanour and the combat doctrine in full, but not the histories, home worlds and notable members.
3. **The Legion of the Damned now, as in section 4?** Suggestion: yes.
