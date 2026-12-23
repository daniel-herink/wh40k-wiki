# Warhammer 40k RPG Wiki — Plan

Collection: code/Warhammer_40k/ (302 files; about 110 real books across DH1, DH2, RT, DW, BC, OW).
Goal: extract everything usable: weapons and armour (priority 1), then talents/traits, careers/classes, creatures, psychic powers, and more.

## Extraction approach (decided by probes, 2026-12-17)

- The books are InDesign exports with real text layers, so we need no OCR.
- marker is a poor fit here. It would be used only for layout, since the text is already embedded, and on the login VM a one-page test hit the 25-minute timeout without even finishing loading its models. It would need a GPU pod to be practical, and it still guesses at table structure.
- pymupdf4llm and fitz find_tables() both fail on the weapon tables. The tables have no ruling lines, so find_tables finds 0 tables and pymupdf4llm turns each row into one `<br>`-joined cell.
- What works is assigning columns by coordinates using fitz character bboxes. The header row (Name/Class/Range/RoF/Dam/Pen/Clip/Rld/Special/Wt/Cost/Availability) gives the x-positions of the columns. A prototype in scripts/proto_weapon_table.py found every row, section heading and continuation line on DH1 core p132.
  - Known fixes still to make: (a) RoF/Dam and Rld/Special have no gap between them, so split them with value patterns (`S/x/x`, `\d+d10`, `Full|Half|\d+Full|—`) instead of pure x-cuts. (b) Merge continuation lines (Special-only rows such as "Inaccurate") into the row above. (c) Handle footnote lines and repeated sub-headers (Grenades has no RoF/Clip/Rld columns).
- Two-tier extraction:
  1. Prose: fitz text → raw/<line>/<book>/<book>-full.md with page markers, column-ordered blocks, de-hyphenation, ligature repair ("inﬂ ict"), and the chapter-tab junk ("XI: Adver | ver") removed.
  2. Tables: a coordinate-based table extractor → raw/<line>/<book>/tables/*.json (cell-level, with page and bbox), which the entity ingesters read directly.

## Phases

0. Set up the repo: code/wh40k-wiki (git), using the adnd-wiki layout. Copy scan_text_layers, verify_pdf_pages, wiki_lint, build_slug_index.
1. Inventory and manifest: run scan_text_layers over everything. extraction_manifest.json records line, book type, authority (official/errata/fan) and priority. Skip sheets, tools, handouts and fillable duplicates. The user approves it.
2. Prose extraction (all books, minutes of CPU) plus QA: page counts and junk scan.
3. Weapons and armour (priority):
   - A table extractor that handles header variants per line (DH2 adds Wt/Avail, RT/DW/BC/OW differ: Cost vs Availability vs Requisition/Renown, Craftsmanship).
   - Entities: weapons/<slug>.md with per-line variant sections (stats differ across lines), linked to their prose description and the weapon-quality glossary.
   - Also covers: armour (AP by location, Wt, Avail), ammunition, upgrades/attachments, weapon qualities (glossary pages).
   - Validation: every row has Class and Damage; Pen and Clip are numeric or "—"; row counts match a hand count for one table per book.
4. Talents and traits: talent tables (Name/Prerequisites/Benefit) plus descriptions, one glossary page each, with per-line variants. Talents: done 2026-12-22 (scripts/extract_talents.py, scripts/build_talent_pages.py -> entities/talents/); a talent taken in groups (Resistance (Cold)) is one page listing its specialisations (user decision). Shortened NPC versions of talents (Sister of Battle faith talents: DW Rising Tempest p126, DH2 Core p297) belong on the NPC stat blocks when those are ingested, not on the talent pages (user decision). Traits: done 2026-12-22 (scripts/extract_traits.py, scripts/build_trait_pages.py -> entities/traits/). A trait with a value or variable part (Fear (X), Unnatural Characteristic (X), Size) is one page (user decision). Traits of vehicles, mounts, Hordes, Minions and Daemon Engines are tagged by kind (`vehicle-trait` ...) and get their own page when a creature trait has the same name but other rules (Amphibious (Vehicle)). Home world traits and DH1 Ascended Traits are left for the careers/origins phase. RT Eldar Character Guide p45 "New Traits" is a pasted image (Eldritch Mastery), typed into data/ocr_text/. Its other image tables are read too: armoury (p54) in data/transcribed_tables/, career tables (p30-33, 37-40, 83, 85, 87) and starship components (p79) in data/ocr_tables/, boxes (p50 Witch-Edge, p72 Holofields) in data/ocr_text/. Image-only text in official books: checked 2026-12-23 by OCR of 822 pages (pages with under 300 characters of text, plus pages with a large picture that might hold text); a small image on a page with plenty of text could still be missed. Found and added: Koronus Bestiary weapon tables (p71, p88), generator tables and Void Kraken (p38), DW core Rank 1-2 speciality advances; hand-checked tables are in data/ocr_tables/SLUG-extra.md. For the careers phase: the origin path charts are images (RT core p17, Into the Storm p17 and p35, Hostile Acquisitions p113); career tables in DH1 The Lathe Worlds and DW Honour the Chapter are run-together text with scrambled titles. Bullets read as a letter s: fixed 2026-12-23 in scripts/pdf_text.py (font named "ColumbusMT-Identity-H"; DW Honour the Chapter, RT Navis Primer, RT Koronus Bestiary). Headings such as "sPeCial rules" in other books are small caps with mixed case, not bullets.
5. Careers/classes: DH1 career ranks/advance tables (the cost-column layout), DH2 roles/backgrounds/homeworlds, RT/DW/BC/OW equivalents. Advance tables: read 2026-12-23 by scripts/extract_advances.py -> raw/LINE/BOOK/tables/BOOK-advances.json (DH1, RT, DW; BC, OW and DH2 have no such tables). Grey Knight tables in DH1 Daemon Hunter have a garbled text layer and come from OCR (data/ocr_tables/dh1-daemon-hunter-extra.md). Advances printed without a cost are kept with "—". Career, origin, home world, background, role, archetype, regiment and speciality pages: not built yet.
6. Creatures and NPCs: "<Name> Profile" stat blocks (WS..Fel with Unnatural bonus), Move, Wounds, Skills/Talents/Traits linked to glossaries, Armour, Weapons linked to the weapon pages. Start with the bestiaries.
7. Psychic powers, skills, gear and cybernetics, then RT ships and components.
8. Errata overlay: data/errata_ledger.json (basis_hash, --check) using the XP-ledger pattern, from the DH1 v3.0, RT 1.4, DW, BC, OW and DH2 FAQ docs.

## Decisions (user, 2026-12-17)
- Repo location: /proj/staq7cana0/design_azp_01/devel/c78636/code/wh40k-wiki (git), next to Warhammer_40k/.
- Fan-made material is included, tagged `authority: fan` plus a `fan-made` tag, and processed last. Expect messier extraction from it. Every page names the authority of each source (official/fan) in its table and marks fan citations "(fan)"; a page with only fan sources opens with a "Fan-made" note (user decision). Done for talents, traits and item pages.
- Duplicates get one page per item, talent, creature etc. Differences between game lines go in tables or addendums within that one page:
  - Shared description prose comes from the earliest official source, with the source cited.
  - A "Stats by game line" table has one row per line/book, with page citations.
  - Rule differences go in per-line addendum subsections ("### Deathwatch", ...) only where the rules text actually differs.
  - Frontmatter `sources:` lists every (line, book, page) appearance.
- Name aliasing: data/aliases.json maps variant names to one slug (e.g. "Godwyn-De'az Pattern Bolter" → bolter). Unmatched near-duplicates go into a review report; they are never auto-merged.
