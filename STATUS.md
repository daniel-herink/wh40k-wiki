# Status

Last updated: 2026-12-31

What is built, what is open and what comes next. Decisions and page layouts are in docs/PLAN.md; the December 17-18 overnight log is docs/OVERNIGHT.md.

## At a glance

- 307 files in the manifest, 125 included (102 official, 6 errata, 17 fan).
- 6282 pages in entities/. Lint: 6282 pages checked, 0 problems.
- New fan documents: Aces and Eagles, The Traitor Legions, The Emperor's Angels, Legends of the Expanse and the Necron Character Guide are done. The Necron/Tau/Eldar overlap is done: overlapping careers link to each other (data/other_versions.json).
- GM tools (step 8): done.
- Vehicles: done (pages, hull pages, rules).

## Pages

| Category | Pages | Script | State |
|---|---|---|---|
| Weapons | 1114 | build_item_pages.py | done, official and fan books |
| Armour | 180 | build_item_pages.py, build_battlesuit_pages.py | done, official and fan books |
| Force fields | 32 | build_item_pages.py | done |
| Gear | 11 category pages, plus Services and Variant Equipment Patterns | build_item_pages.py | done, official and fan books; drugs, poisons and consumables are sorted by data/drug_pages.json, items described only in the text come from data/items_without_table.json |
| Talents | 978 | build_talent_pages.py | done |
| Traits | 336 | build_trait_pages.py | done, DH1 Ascended Traits included; home world traits stand on the home world pages |
| Careers | 65 | build_career_pages.py | done for DH1, RT and DW; Legends of the Expanse (fan) adds three RT careers and ranks 9–11 for 14 others, the Necron Character Guide (fan) one RT career with ranks 1–11 |
| Alternate ranks and packages | 228 | build_rank_pages.py | done |
| Campaign packages | 1 | build_rank_pages.py | done |
| Solo and Squad Mode abilities | 25, plus 9 of the Traitor Legions (fan) | build_mode_pages.py, build_traitor_legions.py | done; 2 abilities are flagged as cut short |
| Psychic powers | 562 | build_power_pages.py | done, official and fan books |
| Psychic disciplines | 58 | build_power_pages.py | done |
| Psychic rules | 9, plus an index | build_power_pages.py, build_psychic_rules_pages.py | using powers, Psychic Phenomena and Perils of the Warp, kinds of psyker (six game lines, with errata); Psychic Attacks, Psychic Familiars, Random Psychic Powers (tables for Spook and Wyrds) |
| Corruption and mutation | 9 | build_corruption_pages.py | mutations, malignancies, Corruption Points, Gifts of the Gods, Daemon Princes, Daemonic Gifts, Path of Damnation, Fear Tests, insanity |
| Home worlds | 33, plus trait index and DH1 random tables | build_origin_pages.py | done, official and fan books |
| DH2 backgrounds, roles, elite advances | 13, 12, 5, plus 3 indexes | build_dh2_pages.py | done |
| Archetypes (BC) | 26, plus an index with the starting abilities | build_archetype_pages.py | done |
| Regiments (OW) | 23, plus an index | build_regiment_pages.py | done; printed point totals checked against the options |
| Regiment creation (OW) | 8 pages: 9 officers, 19 regiment types, 45 doctrines, 19 drawbacks, kit, mixed regiments, rules | build_regiment_option_pages.py, build_flyer_rules.py | done |
| Specialities (OW) | 12, plus 22 advanced, 3 fan-made and an index | build_speciality_pages.py, build_flyer_rules.py | done |
| Creatures | 1015 from The Koronus Bestiary, Creatures Anathema, Mark of the Xenos, the DH1, RT, DW, BC and OW core rulebooks and the Black Crusade, Only War and Deathwatch supplements and adventures, plus an index; 129 span several game lines | build_creature_pages.py | layout approved, other books to follow |
| Named characters | 483 from the same books, plus an index (entities/npcs/) | build_creature_pages.py | other books to follow |
| Creature categories | 27: one per group, plus Xenos and Chaos (entities/creature-categories/) | creature_categories.py, run by build_creature_pages.py | text from the core rulebooks and bestiaries; the Only War supplements are included, the introductions in the Black Crusade supplements are still to be added; add each new book's introductions to data/creature_categories.json |
| Vehicles | 182, plus 10 hull pages and an index | build_vehicle_pages.py, build_legends_vehicles.py, build_necron_guide.py | six game lines, official and fan books; 8 daemon engines and mounts have a creature page too, linked both ways (run after build_creature_pages.py) |
| Weapon and armour qualities | 81, plus craftsmanship and an index | build_quality_pages.py, quality_links.py | six game lines, official and fan books; linked from Special columns and from text |
| Errata and FAQ | 6, plus an index (entities/errata/) | build_errata.py, errata_reader.py, errata_overlay.py | all 821 entries of the six official documents; 805 also stand on the pages they concern, 16 stay on the errata pages only (misprints, adventure text); 105 optional DW weapon profiles on the weapons' pages |
| Deeds (DW) | 41, plus an index (entities/deeds/) | build_deed_pages.py | Rites of Battle, two from The Achilus Assault, one from The Jericho Reach, with errata; ten fan-made training packages (build_emperors_angels.py) |
| Chapter Trappings (DW) | 1 page, 33 trappings of 20 Chapters (entities/chapter-trappings/) | build_deed_pages.py | Core Rulebook, Rites of Battle, First Founding, Honour the Chapter; with errata |
| Distinctions (DW) | 1 page, 27 Marks and 5 example Distinctions (entities/distinctions/) | build_deed_pages.py | Rites of Battle p. 90-98; with errata |
| Starship hulls (RT) | 65, plus an index (entities/starship-hulls/) | build_starship_pages.py, starship_hulls.py | 36 official (Core Rulebook, Into the Storm, Battlefleet Koronus), 29 fan-made, of these 5 from build_emperors_angels.py; with errata |
| Starship Components (RT) | 19, plus an index (entities/starship-components/) | build_starship_pages.py, starship_components.py | 212 official Components and upgrades, one page per type; with errata |
| Fan-made starship material (RT) | 2 (fan-made-components, fan-made-starship-rules) | build_starship_fan_pages.py | 33 Components and 11 attack craft; Eldar ship construction, abilities by race, custom ships |
| Starships, ready-made (RT) | 99, plus an index (entities/starships/) | build_starship_pages.py, starship_vessels.py, starship_vessel_pages.py | 101 entries from 13 official books; Aegis and Ordained Destiny are in two books each; linked to hulls and Components |
| Starship rules (RT) | 14, plus an index (entities/starship-rules/) | build_starship_rules.py, read_rule_tables.py | building, complications, combat, damage, torpedoes and attack craft, crew, travel and repairs, squadrons and NPC ships; one page each for Ork, Eldar, Stryxis, Rak'Gol, Chaos and Yu'vath ships; with errata |
| Ground wars (RT) | 5, plus an index (entities/ground-wars/) | build_campaign_rules.py, read_rule_tables.py | Battlefleet Koronus: reasons for war, raising an army, mercenaries, large-scale warfare, Warfare Endeavours; with errata |
| World Generator (RT) | 7, plus an index (entities/world-generator/) | build_campaign_rules.py, read_rule_tables.py | Stars of Inequity, chapter I: systems, planets, territories and landmarks, resources, native species, inhabitants |
| Planetside adventures (RT) | 5, plus an index (entities/planetside-adventures/) | build_campaign_rules.py, read_rule_tables.py | Stars of Inequity, chapter II: profit motives, encounter sites, local phenomena, complications, Treasure Generator; profiles and gear are on their own pages |
| Colonies (RT) | 7, plus an index (entities/colonies/) | build_campaign_rules.py, read_rule_tables.py | Stars of Inequity, chapter III: founding, Characteristics and types, leaders, upgrades, events, outsourcing; with errata |
| Character creation and advancement | 17, plus Traitor Marines (DW, fan) and an index (entities/character-creation/) | build_character_pages.py, build_chapter_creation.py, build_traitor_legions.py, read_rule_tables.py | Chapter creation and Trials of the Aspirant (DW, Rites of Battle p. 9-44); the six core rulebooks: creation and advancement per line, names of all lines, Demeanours (DW), Paths of the Dark Gods (BC); with errata; home worlds, careers, archetypes, specialities and elite advances are linked, not repeated |
| Further DH1 rules | 6 (rules/, character-creation/, gear/) and 12 additions to other pages | build_dh1_rules.py | Contacts and Alter Egos, Resources, the Power of Faith, Relics and Anointed Weapons, Ascended Characters, Poisons; Influence, investigations and passage in space are in rules/ |
| Further RT rules | 8 (5 in rules/, 2 in starship-rules/, 1 in character-creation/) and 21 additions to other pages | build_rt_rules.py | Social Encounters, Meta and Background Endeavours, Criminal Reputation, Ready-Made Endeavours, Custom Equipment (fan-made), Ship Roles, Dark Eldar Starships, Xenos Characters; wider Acquisition rules, mass combat, sorcery, Astropath and Navigator ship actions, Astropathic Choirs, special abilities of the fan-made careers, two relics that act as ship Components |
| Space Marine Chapters (DW) | 23, plus 9 Traitor Legions (fan) and an index (entities/chapters/) | build_chapter_pages.py, build_traitor_legions.py | 20 Chapters, Codex Chapters, smaller successors, Legion of the Damned: benefits, Demeanours, doctrine, Pasts, Curses, Oaths; histories, home worlds and notable members left out on purpose |
| Further DW rules | 6 (5 in rules/, 1 in armour/) and 10 additions to other pages | build_dw_rules.py | Renown and Honours, Support Assets, Heroic Legacies, Oaths, Followers, Power Armour History; Hordes, massed battles, Requisition, Solo and Squad Mode, conversion, salient Demeanours, implants, Titan critical hits |
| Further OW rules | 4 (3 in rules/, 1 in gear/) and 14 additions to other pages | build_ow_rules.py | Orders, Formations, Medals and Honours, Variant Equipment Patterns; mounts, Comrades, logistics, missions, massive battles, conversion, integrated weapons, Ork clans, Marks and Rewards of Chaos for enemies, crafting (OW, DH2); tables in data/ow_tables.json |
| Using Skills, Talents and armour | 3 (skills/, talents/, armour/) | build_using_rules.py | the general rules of the six core rulebooks, one section per line |
| General rules of the Armoury chapters, further DH2 rules | 4 (weapons/, force-fields/, traits/, gear/) and 43 additions to other pages | build_armoury_rules.py, read_dh2_supplements.py | using weapons, force fields and Traits, services; cybernetics, drugs, poisons, power armour, requisition, gravity, Reinforcement Characters, five Faith Talents; appearance, superstitions and mementos on the DH2 home world and background pages |
| Generators | 11, plus an index (entities/generators/) | build_generators.py | daemons, xenos, flora and fauna, space hulks, quick star systems, starship encounters, xenos remnants, sub-plots, adversary upgrades; 58 tables in data/generator_tables.json |
| Campaigns | 11, plus an index (entities/campaigns/) | build_campaigns.py | nemeses, launching a Black Crusade, experience awards, encounters, warp breaches, military campaigns, mission complications, 25 investigation templates, 13 Deathwatch missions; tables in data/campaign_tables.json |
| Additions of the GM tools | 8 additions to other pages | build_gm_additions.py | diseases, daemonic names, sacred numbers, Daemon Princes, returning daemons, warp routes, Hadex Anomaly, Eyes of Wrath |
| Variant rules | 5, plus an index (entities/variant-rules/) | build_variant_rules.py, build_flyer_rules.py, build_emperors_angels.py | fan rules that replace the official las and bolt weapons (swap tables in data/variant_rules.json), aerial combat for Only War, starships and house rules for Deathwatch |
| Front page | 1 (entities/index.md) | build_front_page.py | every folder by topic; stops if a folder is missing |
| Black Crusade rules | 9 (6 in rules/, 3 in dark-arts/) | build_black_crusade.py | Minions, Legacy Weapons, Daemon Engines, Compacts, Social Conflict, Seduction, Glorifying Acts, Mass Combat, conversion between game lines; the BC investigations and advanced Horde rules are in rules/ |
| Inquisition rules (DH2) | 7, plus an index (entities/inquisition/) | build_inquisition.py | Inquests, Explications, radical services, Profane Objects, Xenos Relics, creating cults, clues by Ordo |
| Dark arts | 9, plus an index (entities/dark-arts/) | build_dark_arts.py | DH1, BC and DH2: daemon weapons, Chaos rituals and 26 ready-made rituals and curses, sorcery, daemonhosts, possession and exorcism, True Names, Dark Pacts, unholy relics and wards; sacrificing Infamy is on rules/infamy.md |
| Navigators and warp travel (RT) | 8, plus an index (entities/navigators/) | build_navigator_pages.py | Core Rulebook chapter VII, Into the Storm, The Navis Primer: 28 powers, mutations, lineages and Houses, both sets of warp travel rules, routes, duels; with errata |
| General rules | 25, plus an index (entities/rules/) | build_rules_pages.py, read_rule_tables.py | the six core rulebooks: tests, Fate Points, movement, combat, injury, critical damage, Hordes, Comrades, Cohesion, missions, Profit Factor, Endeavours, Infamy, logistics, requisition, Influence and Subtlety, investigation, interaction and others; with errata; linked from running text |
| Skills | 58, plus Mastered Skills, Crafting, Pursuits and an index | build_skill_pages.py, skill_links.py | six game lines, with the uses and skill groups of 13 other books and the errata; linked from skill lists, advance tables and text |
| Vehicle rules | 3 | build_vehicle_pages.py, vehicle_rules.py | mounts and mounted combat (BC, OW); vehicle traits (BC, OW, DH2); driving, vehicle combat, critical damage and repair (RT, DW, BC, OW, DH2) |
| Ship and Warrant Path (RT) | 30 choices, 6 stage pages, 1 rules page | build_ship_path_pages.py | done |
| Background packages (DH1) | 64, plus an index | build_background_pages.py | done: 49 official, 15 fan |
| Rogue Trader Origin Path | 43 choices, 5 stage pages | build_origin_pages.py | done |

Build order: items, battlesuits, talents, traits, careers, ranks, modes, ranks again (for the links), powers, origins, background packages, ship and warrant path, DH2 options, BC archetypes, OW regiment options, regiments (link to the options) and specialities (read_tilted_notes.py first). Build the traits before the careers, which link to the Ascended Traits. scripts/rebuild_pages.sh runs all of this in order (--farm: as an LSF job, about 3 minutes) and is the check after every change to the prose. scripts/run_pipeline.sh covers only tables, prose, descriptions and item pages.

## Checks

- Item text: item text 3654/4588 (80%); item or category text 3872/4588 (logs/descriptions_report.txt, last full rebuild 2026-12-23).
- Table validator: 2921 rows, 0 flagged (2026-12-31). The 142 rows flagged earlier on 2026-12-23 were all in seven fan books: their own notation ("by magazine", class "Knight") or misprints in the book. Those forms are now listed per book in scripts/validate_tables.py (FAN_FORMS); official books keep the strict check. Known misprint left as printed: Fear and Loathing p81 Heavy Burst Cannon damage "210+5E", probably 2d10+5E.
- Internal links on the psychic pages: none broken.

## Psychic powers

All powers found in the official and fan books are in: 562 powers, 58 disciplines. Creature and villain powers are included and marked "Not for player characters"; powers printed inside a creature entry are listed in data/single_powers.json. The Eldar Character Guide repeats the Navis Primer powers, so it is cited as "Same text in". Left out: DH2 GM's Kit p25 (repeats Core p407).

## Next

1. GM tools, the Nemesis Path included: done.
2. Creatures and NPCs: surveyed (about 1,800 profiles); layout approved (decisions in docs/PLAN.md). The Koronus Bestiary (approved by the user), Creatures Anathema, Mark of the Xenos and the DH1, RT, DW, BC and OW core rulebooks are built. The eight Black Crusade supplements and adventures with profiles are built too (drafts from scripts/draft_creatures.py). The seven Only War supplements and adventures with profiles are built. Twelve Deathwatch supplements and adventures are built. The Game Master's Kit profiles are in too. Ten Rogue Trader adventures and supplements are built (Dark Frontier to Fallen Suns, The Soul Reaver, Twilight Crusade, Lure of the Expanse). Seven more RT supplements are built (Stars of Inequity, The Navis Primer, Edge of the Abyss, Faith and Coin, Hostile Acquisitions, Into the Storm, Game Master's Kit). The Fringe is Yours and the drones of the Tau Character Guide (p. 30) are built. Six DH1 books are built (Disciples of the Dark Gods, The Lathe Worlds, The Lost Dataslate, Haarlock's Legacy 1-3). Five more are built (Ascension, Blood of Martyrs, Book of Judgement, Daemon Hunter, The Radical's Handbook). The Apostasy Gambit 1-3, Purge the Unclean and Edge of Darkness are built. The Inquisitor's Handbook, the Game Master's Kit and Shattered Hope are built: all official DH1 books are done. The riding beasts of the fan book Apocrypha Vehicles are built. DH2 is built: 220 profiles from six books. Open in DH2: the books' general text about groups (category pages). The vehicles and the group texts of DH2 (32 sections on 16 category pages) are built. Vehicles get their own folder and layout after the creatures (approved; OW core rulebook p. 355-356, 362-363, 371-372: Blood Slaughterer, Defiler, Soul Grinder, Dark Eldar and Ork vehicles; Enemies of the Imperium p. 55-58, 94, 117-118: Killa Kan, Deff Dread, Dark Eldar vehicles, Hellbrute; No Surrender p. 135-136, 140-145: Imperial vehicles and daemon engines; Final Testament p. 139-140, 145; Rites of Battle p. 172-198; The Outer Reach p. 138-142; First Founding p. 41-42; Rising Tempest p. 133, 136; Game Master's Kit p. 24-25); The creatures that use the general Tyranid psychic powers link to them. Category pages without an introduction: Chaos Space Marines, Daemons (unaligned), Inquisition, Risen Dead, Sslyth; not every book was searched for one. scripts/survey_profiles.py is the first reader for the five older lines; DH2 boxes need their own.
3. Starships, ground wars, colonies, World Generator and planetside adventures: done. Item descriptions that broke off: done (data/description_ends.json). Next: the missing rule sections in docs/ERRATA_AND_GAPS_PLAN.md, in the order of its section 6: Navigators and warp travel (RT), character creation and advancement are done; availability, craftsmanship, Requisition (rules/availability.md, rules/requisition.md) and weapon profiles (rules/weapon-profiles.md) too; Deathwatch Chapter creation (character-creation/chapter-creation-dw.md) too; daemon weapons, rituals, sorcery, daemonhosts, possession and Dark Pacts (dark-arts/) too; DH2 Inquests, cults, relics and Explications (inquisition/) too; of the player-facing rules in its section 5, Black Crusade and DH1 are done and RT comes next, then DW, OW, DH2; GM generators and campaign tools after it; then the final clean-up pass. Small leftovers for it: "handto-hand" and "hand-tohand" on several older pages (Dodge, Boltgun, Sentry and others); 122 links to a heading with punctuation in it (Arrows/Quarrels and the like; mostly gear and starship component pages) do not match the heading's anchor; the Vox Tracker table runs together as text; two errata entries stand twice on regiment-creation/standard-kit.md.
4. Clean-up and beautify pass, at the very end. Indexes for the folders without one: done (scripts/build_index_pages.py; a folder without an index, or a page missing on its index, stops the build). What ammunition and upgrades fit, at the top of their pages: done (scripts/build_gear_fits.py, data/gear_fits.json). Lore: waiting for the user's review, docs/LORE_REVIEW.md, 3 questions. Still to do: review the lore paragraphs then: remove or improve set dressing such as the notes under "Note printed on p. N" on the Only War pages (kept for now, user is ambivalent).
   Also review the rules language we wrote ourselves (summaries, notes, index introductions, "Open to" lines and the like; most of it is in the scripts/build_*.py texts), as opposed to text quoted from the books. Each sentence must be clear on its own: no "one", "it" or "they" with an unclear referent, say who or what is compared, use the books' own terms, and check it against the source. Example that prompted this: "about as strong as a beginning one with 3,600 more experience points" in archetypes.md (fixed).

## Known gaps

- The Nemesis Path chart (Hostile Acquisitions p113) was read from the page image into data/campaign_tables.json. The Origin Path charts are in data/origin_path.json, the Ship and Warrant chart in data/ship_path.json.
- Origin Path, Hunter: Into the Storm's text (p22) and chart (p17) disagree on what it replaces; the page follows the chart and says so.
- Enemies of the Imperium p. 107 (OW) is a handout set at an angle; its text layer is scrambled, so it is not on the wiki.
- Secrets of the Expanse has handout pages with scattered text; low value, left as is.
- A small image holding text on a page with plenty of other text could still have been missed.

## Environment

- A single build step refuses to write to entities/ (guard() in scripts/page_io.py), because later steps add to the same pages. Use scripts/rebuild_pages.sh, or give --out a copy; dev_helpers.build() works on a copy.

- Interactive work: `scripts/dev_helpers.py` has the helpers (paras, outline, edit, build, show, missing, odd, check, commit). After a reset of the Python session, import it again as its docstring says; add new general helpers there, not in the session.
- Python: /proj/staq6cana0/design_azp_01/devel/c78636/pyve-3.12.13/bin/python (has PyMuPDF, surya, marker).
- LSF: `. /pkg/lsf/azp/conf/profile.lsf` before bsub. If the normal queue is full, `bswitch short JOBID`.
