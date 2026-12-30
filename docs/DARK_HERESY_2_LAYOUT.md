# Dark Heresy (2nd ed.): remaining player-facing rules

Step 7 of docs/ERRATA_AND_GAPS_PLAN.md, last line. For review; nothing is built yet.

There are 5 questions, in section 7. Reply "all defaults", or for example "1 yes, 2 no, 3 yes, 4 yes, 5 yes".

Folders are by topic; there is no Dark Heresy folder.

## 1. What the survey found

Every DH2 book was compared with the wiki, paragraph by paragraph. The large subsystems are already in: combat, psychic powers, Influence and Subtlety, Requisition, Inquests, Explications, daemon weapons, Reinforcement Characters. What is left for players is one real block (the character creation supplements) and many short general rules.

| Book | Missing, for players | Missing, for the GM or background only |
|---|---|---|
| Character Creation Supplement (15 p.) and those for Enemies Within, Without and Beyond (8 p. each) | nearly everything: appearance, superstitions and mementos | one short story |
| Core Rulebook | short rules on p. 135, 144, 149-185, 251, 297, 404 | the Imperium and Askellon (p. 301-350), Game Master chapter (p. 351-379), building encounters (p. 380-384), Dark Pursuits (p. 419-437) |
| Enemies Within | none found | history of the Ordo, worlds, 8 investigation templates, sub-plots, mysteries |
| Enemies Without | xenos equipment (p. 43-44, 88, 125), Yanthian drugs (p. 102-103) | history of the Ordo, worlds, 8 investigation templates, space travel, xenos remnants |
| Enemies Beyond | Rites of Sanctity (p. 48), the drug Snake (p. 88) | history of the Ordo, worlds, 9 investigation templates, Warp Phenomena, daemonic names |
| Forgotten Gods | the drug Mindshade (p. 84) | the adventure |
| Game Master's Kit | none found | the adventure, Nemeses |

The home world bonuses of the named worlds (Hrax, Kalto, Thaur and so on) are already on the home world pages.

The comparison skips very short paragraphs, and it cannot judge tables well. While building, each page is checked against the book again.

**A gap in all six lines.** The general rules at the start of the sections in the Armoury chapters (weapons, ammunition, force fields, cybernetics) are mostly missing for every line, not only for DH2. It is the same kind of gap as the Skills, Talents and armour rules built with Only War. See section 3.

## 2. Character creation supplements

15 home worlds and 13 backgrounds have tables of their own. Proposed place: on the page of the home world or background, under its Dark Heresy (2nd ed.) section, so that a player finds everything for a feral worlder in one place. This follows the Pasts on the Chapter pages.

| Page | New |
|---|---|
| 15 pages in `home-worlds/` | Build, Age, Colouration, Physical Quirks, superstitions, mementos |
| 13 pages in `backgrounds/` | Background Mementos |
| `character-creation/character-creation-dh2.md` | the introductions, and links to the pages above from Stage 5 |

The same kind of tables for DH1 are in `character-creation/character-creation-dh1.md`, from Appearance on; the new ones will look like those.

## 3. General rules of the Armoury chapters

New pages have one section per line, in the words of the book, like `armour/using-armour.md`. Page numbers are those the survey found; the build may find a few more.

| Page | Content | Where |
|---|---|---|
| `weapons/using-weapons.md` (new) | using weapons without the Talent; recharging power packs; duds and fumbled grenades; standard and custom ammunition; weapon noise; combi-weapons; fitting, removing and reusing upgrades; Ork weapons in other hands, xenos weapons and their repair | DH1 p. 131, 142; RT p. 117-118, 127; DW p. 152, 159-160; BC p. 149, 161, 170-173; OW p. 185, 191, 193; DH2 Core p. 149-166; Enemies Without p. 44, 88 |
| `force-fields/using-force-fields.md` (new) | what a field does, one field at a time | DW p. 167; BC p. 179; OW p. 197; DH2 p. 169 |
| `gear/cybernetics.md` | general rules at the top: craftsmanship, attaching | DH1 p. 154; RT p. 148, 153; DW p. 177; BC p. 189-190; OW p. 205, 210; DH2 p. 181, 185 |
| `gear/drugs.md` (section 5) | general rules at the top, one section per line (only DH1 is there now): excessive use (RT, the same rule as DH1); excessive use and addiction (BC, OW, DH2); Astartes drugs used on normal humans (DW) | RT p. 143; DW p. 173; BC p. 183; OW p. 200; DH2 p. 174 |
| `armour/using-armour.md` | damaged power armour; customising power armour | DW p. 164; BC p. 176-177 |
| `traits/using-traits.md` (new) | how a character gets Traits, and what they cost | DW p. 131; BC p. 140; OW p. 155; DH2 p. 135 |

## 4. Other rules of Dark Heresy (2nd ed.)

| Page | New | Where |
|---|---|---|
| `gear/services.md` (new) | lodging, food and transport; finding a ship; medical care (also DH1 p. 153); Sanctification and Purified Construction | Core p. 179-180; Enemies Beyond p. 48 |
| `rules/requisition.md` | location modifiers, trading in items, help from Commerce | Core p. 144 |
| `rules/movement.md` | low, high and zero gravity (every other line is there) | Core p. 251 |
| `rules/reinforcement-characters.md` | a table of all ready-made characters with Influence minimum and cost; new for the Kroot, Ork, Sslyth, Eldar Ranger and Rogue Trader | Core p. 297-300; Within p. 41-42; Without p. 42-43; Beyond p. 39-40 |
| `gear/drugs.md` (section 5) | Snake, Mindshade, and the four Yanthian drugs with the rules for making them | Beyond p. 88; Forgotten Gods p. 84; Without p. 102-103 |
| `gear/clothing-and-personal-items.md` | five kinds of clothing (Core p. 172) and the Harlequin Mask (Without p. 125) | |
| `gear/diseases.md` | mind-mould | Core p. 404 |
| `creature-categories/beasts-and-monsters.md` | boneweed, a plant with Toughness, wounds and a Threat Level | Core p. 404 |
| four Faith Talents in `talents/` | the DH2 version, as an addendum | Core p. 297 |

The Faith Talents are [Holy Light](../entities/talents/holy-light.md), [Seal of Purity](../entities/talents/seal-of-purity.md), [Hand of the Emperor](../entities/talents/hand-of-the-emperor.md) and [The Unforgiving Blade](../entities/talents/the-unforgiving-blade.md). Those pages have only the DH1 version so far.

## 5. Splitting the page of drugs and consumables

`gear/drugs-and-consumables.md` has 115 items in one alphabetical list. It becomes three pages, sorted by the heading or label in the books. Where a book has one heading for everything, the text of the item decides. An item in several books is placed by the clearest label.

| Page | Items from the old page | At the top |
|---|---|---|
| `gear/drugs.md` (new) | 69 | the general rules for drugs of every line (section 3); a table with a short effect and whether a book calls the drug addictive |
| `gear/poisons.md` | 14 | the rules for poisons, as now |
| `gear/consumables.md` (new) | 32 | a note that some lines treat alcohol, recaf and lho-sticks as drugs, with a link |

The old page goes away; links, errata and the sorting in the scripts are changed to the new pages.

**Drugs**

| Why | Items |
|---|---|
| labelled "(Drug)" | Attention Spanner, Barkweed Juice, Barrage, Blue Fire, Cold Fire, D-dust, De-Tox, Dryas (per dose), Final Kiss, Frenzon, Geist, Glimmerdust, Haze, Manic, Mortis, Obscura, Plas, Rez, Rose, Satrophine, Scab, Slaught, Spook, Spur, Stimm, Sweep, White Void, Wideawake |
| under a heading for drugs only (The Inquisitor's Handbook p. 130-131, The Radical's Handbook p. 160-161, Book of Judgement p. 71-72, The Soul Reaver p. 117-118) | Accelerai, Binary Agents, Clear, Corpse Obmulen, Eazille, Eviscerine, Explication Serum, Holdfast, Hyperexia, Karrikian Red-Eye, Leatherwort, Lho, Murder's Boon, Night Dust, Panimmune, Phetamote, Sandstone, Scav-Glysten, Scraper-Ripper, Shudderstep, Sisk-Ash, Slam, Somna, Soul Echo, Truth Revealed, Verita, Zumthorian Greyve |
| mixed heading; placed by what it does | Aletheias Root, Azure Cap, Counterseptic Drugs, Cursewine, Deadfall, Desoleum Fungus, Ghostfire Extract, Glimmer, Halo, Kick, Pain Suppressant, Rainbow, Resuscitex, Rhodopis Juice |

**Poisons**

| Why | Items |
|---|---|
| labelled "(Poison)" or "(Toxin)" | Burnscour Rain, Deadlock (Toxin), Delay Agent (Toxin), Genophage (Toxin), Silver Anathema, Spinebark Sap |
| under "The Toxic Spectrum" (The Soul Reaver p. 118-119) | Essence of Perfect Vitriol, Final Breath, Heartfire, Liquid Agony, Nightmare Philtre, Sanguine Exodus, Vitae Rebellion |
| mixed heading; it sprays poison | Tox-Mister |

**Consumables**

| Kind | Items |
|---|---|
| alcohol | Alcohol, Amasec, Blush, Gorsk White Gyn, Kataline Malmsey, Quaddis Wine (Golden Tokay), Quaddis Wine (Sorrowful Vintage), Raenka, Rotgut Booze, Spirit Tonic, Thosophist's Philtre, Tranq |
| food, other drink, smokes | Belly-Churn, Coral Paste, High Provender, Lho Sticks, Ration Grubs, Ration Pack, Recaf, Styger Milk, Sweetmeats |
| medical supplies | Cast Spray, Medicus Ministorum, Medikit (Advanced), Narthecium, Synth-Skin, Toxin Wands |
| oils and materials | Ligature Oils, Polygum, Repair Cement, Sacred Machine Oil, Sacred Unguents |

**From other pages**

| Item | Now on | Goes to |
|---|---|---|
| Torpor (Drug), Deluvial Tincture (dose) | `gear/other-gear.md` | drugs |
| Dreamjuice, Imperium's Fervour | `gear/tools.md` | drugs |
| Sleep Dust | `gear/other-gear.md` | poisons: it is stirred into a victim's food, and works like a sedative poison |
| Plaguewort Venom | `gear/tools.md` | poisons |
| Ploin Juice | `gear/other-gear.md` | consumables; Into the Storm p. 135 has it under Drugs and Consumables |
| Medi-kit | `gear/tools.md` | consumables, beside Medikit (Advanced); DH1 and RT list it under Drugs and Consumables |

**Worth a look**

- Final Kiss: Tome of Excess labels it a drug, but it counts as alcohol. Placed with the drugs, by its label.
- Cursewine: placed with the drugs (decided by the user), since it is taken for its effect: +30 to performing a Curse, at the price of Toxic (3) damage. Tome of Excess does not label it a drug.
- Lho: the injected form from The Radical's Handbook, with rules for addiction. Placed with the drugs; Lho Sticks go to the consumables, and the two link to each other.
- Delay Agent and Binary Agents change how a drug or a poison works. Each stays where its book has it, with a link from the other page.

## 6. Left out, or left for step 8

- **Step 8 (GM tools):** what the plan lists already, and new to it: the 25 investigation templates, building an Inquisitor (Core p. 355-357), daemons with Fate points (Core p. 418), and using Daemon Princes in a campaign (Enemies Beyond p. 128-129).
- **Left out:** history and background of the Imperium, the Ordos and the worlds of Askellon; the text of the adventures, with hazards that belong to one scene, such as the glass storm in Forgotten Gods.

## 7. Questions

1. **Put the appearance, superstition and memento tables on the home world and background pages?** Suggestion: yes. The other way is one long page with all of them, which is better for browsing but separates them from the home world they belong to.
2. **Build section 3 now, for all six lines at once?** Suggestion: yes. The chapters are parallel, and doing DH2 alone would leave five gaps of the same kind.
3. **Include the two sheets with random rolls for background and role, marked as fan material?** They are "Character Creation Tables" and "Random Character Background Tables", one page each. The project lists them as official, but they carry no publisher credits and were made in Writer and Word, and the DH2 books have no such roll. Suggestion: yes, on `backgrounds/backgrounds.md` and `roles/roles.md`, with the fan tag, and correct their entry in the list of sources.
4. **Leave the 25 investigation templates for step 8?** Suggestion: yes. They are outlines for adventures, so they belong with the GM tools.
5. **Is the sorting in section 5 right?** The split itself is agreed. Suggestion: yes, as listed; name any item that should go elsewhere.
