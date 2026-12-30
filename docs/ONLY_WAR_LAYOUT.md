# Only War: remaining player-facing rules, proposed layout

Step 7 of docs/ERRATA_AND_GAPS_PLAN.md, fifth line. For review; nothing is built yet. This file is removed once the pages are built.

Core = Only War Core Rulebook, HotE = Hammer of the Emperor, SoH = Shield of Humanity, EotI = Enemies of the Imperium, GMK = Game Master's Kit. Page numbers are PDF pages, as elsewhere in the wiki.
"New" marks sections that the plan does not list. They were found by comparing every page of the Only War books with the wiki.
Folders are by topic; there is no Only War folder.

## 1. New pages

| Page | Contents | Source |
|---|---|---|
| `rules/orders.md` | what Orders cost, Sweeping Orders, Attack Orders; 13 Orders for everyone, and those for Enginseers, Priests, Ogryns, Ratlings and Servitors (28), with overview tables | HotE p. 107-110; SoH p. 111-119 |
| `rules/formations.md` | enemy squads that act as one unit: composition, staying in rank, attacking and breaking them, 10 generic Commands, and the Commands of five factions (Severan Dominate and Imperial Guard, Orks, Dark Eldar, Kroot, Chaos) | EotI p. 125-135 |
| `rules/medals-and-honours.md` (new) | Imperial and campaign honours with their Squad bonuses, Kill Markers, the medals of the Spinward Front, creating regimental awards | Core p. 295-296; EotI p. 136, 140-144 |
| `vehicle-rules/mounts-and-mounted-combat.md` | riding, the Mounted Special Actions, fighting from the saddle, wounding Mounts and the critical table, care and encumbrance, creating new Mounts | HotE p. 133-137, 143 |
| `gear/variant-equipment-patterns.md` (new) | designing a regiment's own pattern of a weapon or other equipment, with all tables | HotE p. 128-132 |

The Mounts themselves and their Traits have pages already (HotE p. 138-142), and so do the Veteran Talents (EotI p. 137-139). The new pages link to them.

## 2. Additions to existing pages

- `rules/comrades.md` (new): creating, losing and replacing Comrades (Core p. 111); Ogryn, Ratling and Servitor Comrades with their Demeanours and Quirks, the Servitor Patterns and the Praetorian chassis (SoH p. 119-125).
- `rules/logistics.md` (new): Mission Assignment Gear, its modifiers and results, Random Issue Gear (Core p. 166-168); ranks and what they command (GMK p. 29-31).
- `rules/missions.md` (new): Only War section with briefing, orders, objectives, kinds of mission, complications and debriefing (Core p. 297-299).
- `rules/mass-combat.md` (new): Battle Events, Battlefield Awareness and Battlefield Manoeuvres (Core p. 302-303).
- `rules/conversion-between-game-lines.md` (new): Only War with the other four lines (Core p. 311-313).
- `gear/other-gear.md`, Integrated Weapon Components (new): the Only War rules for creating, disconnecting and reconnecting integrated weapons (SoH p. 126).
- `creature-categories/orks.md`, Only War section (new): the six Ork clans, with the bonus and the tactics of each (EotI p. 61-67).
- `creature-categories/chaos.md`, Only War section (new): the four Marks of Chaos for enemies, with the tactics of their worshippers, and the table of Chaos Rewards (EotI p. 121-123). The Marks and Gifts for player characters stay on `corruption-and-mutation/gifts-of-the-gods.md` and `character-creation/advancement-bc.md`; the pages link to each other.
- `skills/crafting.md` (new): sections for Only War and Dark Heresy 2 (OW Core p. 116; DH2 p. 98).

## 3. A gap in all six game lines (question 1)

The comparison also showed that the general rules at the start of the Skills and Talents chapters are missing for every line, not only for Only War: untrained use, Specialist Skills, Skill descriptors, using another Characteristic, Talent groups and prerequisites. The rule for mixing armour is missing too, for the five lines that have one; a text search of the Deathwatch Core Rulebook found none.

| Page | Contents | Source |
|---|---|---|
| `skills/using-skills.md` | one section per line | DH1 p. 97; RT p. 75-77; DW p. 93-95; BC p. 91-93; OW p. 113-115; DH2 p. 95-98 |
| `talents/using-talents.md` | one section per line | DH1 p. 111; RT p. 91; DW p. 109; BC p. 115-118; OW p. 137-140; DH2 p. 120-121 |
| `armour/using-armour.md` | mixing armour, and the short general introduction to armour of each book | DH1 p. 145; RT p. 138; BC p. 174; OW p. 196; DH2 p. 169 |

Agreed with the user: one section per line in the words of the book; XP costs stay on the advancement pages and general Test rules on `rules/tests.md`, with links; the long summary tables of Talents are left out, since every Talent has a page.

## 4. Left for step 8 (GM tools)

- Game Master chapter: running the game, designing campaigns (Core p. 289-293, 300-302).
- Imperial Guard campaigns, tactical options, running Comrades (GMK p. 26-28).

## 5. Not included

- **Vehicle squadrons (Core p. 382-384).** The plan lists them as rules. They are sidebars of the adventure Against the Savages that say how to change its scenes for a vehicle regiment.
- Adventures (Final Testament, No Surrender, Eleventh Hour, Salvaging Solace, Old Soldiers, Against the Savages) and their ready-made characters.
- Background without rules: the Imperial Guard, the Spinward Front and its worlds and factions (Core p. 9-27, 315-349; EotI p. 7-48, 70-77, 96-97, 108-112; SoH p. 6-13).
- The reference sheets of the Game Master's Kit (p. 37-40), which repeat the Core Rulebook.

## 6. Questions

1. **Build section 3 now, for all six lines at once?** Answered: yes. The chapters are parallel, so one builder can do all six, and doing Only War alone would leave the same gap five times.
2. **Move the Black Crusade rules for riders and living mounts to the new page on mounts?** They stand in `vehicle-rules/driving-and-vehicle-combat.md` today. Suggestion: yes, so that all rules for riding are in one place; the old page gets a link.
3. **Formations, Ork clans, Marks of Chaos and Chaos Rewards now?** They are used by the GM, for enemies, not by players. Suggestion: yes. They are complete rules that change how enemies fight, not generators or advice, and the creature pages are where one looks for them. Places: Formations on their own page in `rules/`, listed beside Hordes; the clans on the page of the Orks; Marks and Rewards on the page of Chaos (section 2).
