# Overnight work plan (2026-12-17 → 18)

Agreed scope and decision rules for unattended work. Progress is logged in STATUS.md; anything deferred for the user goes under "Morning review" below.

## Order of work

1. Finish in-flight: write structured tables back into the prose markdown (5 core books). Verify no table rows lost or changed against the last commit, rebuild pages, lint, commit.
2. Table extraction on all official books (supplements). Run validate_tables.py; tune header variants and repair rules until the flagged rate is near the core-book level (~1%). Raster-image tables (Deathwatch armoury) go to surya OCR on LSF, as approved earlier.
3. Descriptions and item pages over all official books. Fan books last, tagged fan-made.
4. Weapon-quality glossary pages (Tearing, Reliable, Blast...) and links to them from the Special column.

## Decision rules

- Commit after each verified step (lint clean, no unexplained row/description losses). No push to any remote.
- Never auto-merge near-duplicate names; add them to logs/item_merge_review.txt. aliases.json only gets pure spelling variants (same item, same stats).
- Never delete source PDFs or anything outside wh40k-wiki/.
- Every extractor change is checked by diffing before/after (rows, descriptions, headings). A change that loses good data is reverted, not shipped.
- If a sub-problem resists ~3 attempts, log it under "Morning review" and move on.
- Deferred decisions stay deferred; current behaviour is kept.

## Decisions (user, 2026-12-17 evening)

- Pattern variants: build family pages (e.g. Hellgun → links to Hellgun (Lucius), (Ryza)...); variant pages stay, each linking back to its family.
- Diagrams: last, as an optional touch-up pass. Approach: crop the diagram from the page image and embed it in the markdown; refine later.

5. (after 1-4) Family pages for pattern variants.
6. (last, optional) Diagram touch-up: cropped images embedded in the prose markdown.

## Progress

- 2026-12-17 evening (interactive session): step 1 done, commit b70ee8f. Structured tables are written back into the prose markdown for the 5 core books: 89 tables, 0 table rows lost or changed, 0 descriptions lost. Item pages rebuilt, lint clean, validator 1/580 flagged.
- 2026-12-17 23:01-23:50: step 2, DH2 supplements (12 books). Tables found in Enemies Beyond/Within/Without (126 rows); the other 9 have none. Extractor fixes: larger-type section titles no longer glued to the first item name (16 names fixed, e.g. "Flame Weapons Brazier of Holy Fire"); "ProtectivaMelee††" split; "3xSB" range; dash-Dam/Pen split; Wt stuck in Special (also fixes 5 core rows: OW M34 Autocannon, Bow, Mortar; BC Stun Grenade, Nach'ra'ael). Core books: 0 rows lost/gained, only those 5 changed. Description linker: in-sentence "roll on Table N–M:" no longer truncates text (restores 4 core descriptions: DH1/RT Hallucinogen, DH1/DH2 Spook); 0 links lost. Validator 3/694 flagged (0.4%), lint 0 problems, 532 items from 8 books. Commit 34c42ed.
- 2026-12-18 00:01-01:05: step 2+3, BC and OW supplements (20 books). Tables in 9 books: BC Binding Contacts, Tome of Blood/Decay/Excess/Fate; OW GM Kit, Hammer of the Emperor, Salvaging Solace, Shield of Humanity. Extractor fixes: one-row-table pitch (wrapped "Hesh-pattern M38 MkII Bolt Pistol" was split into a section title), prose headings/sentences in larger type no longer leak into cells or add junk rows (Tube Charge Pen, Tome of Blood Krootox stat block), headers sharing a baseline with the other column's prose are found (Tome of Blood p44 armour, plus 4 tables previously missed: DH1 core p142 weapon upgrades, BC Excess p42 drugs, BC Fate p42 gear, OW GM Kit p40 armour), "Special†" and "Special + Daemonic Attributes" headers (Tome of Blood p84 Ork weapons, p43 Daemon weapons), trailing Special column no longer truncated (OW GM Kit p39 14 rows, BC Decay p74 4 rows), several cell-split repairs. Core + DH2 Enemies books: 0 rows lost or changed (DH1 core +10 from the p142 table). Totals: 1150 rows, validator 5/900 flagged (0.6%), description links 0 lost (DH1 +10), 891/1150 rows with own text, 736 items from 28 books, lint 0 problems. Commit a03c1f9.
- 2026-12-18 02:00-03:15: step 2+3, RT supplements (26 official books). Tables in 10: Edge of the Abyss, Faith and Coin, Hostile Acquisitions, Into the Storm, Lure of the Expanse, Tau Character Guide, Dark Kin, Navis Primer, Soul Reaver, Twilight Crusade (299 weapon/armour rows). Into the Storm's Times New Roman subset has an incomplete ToUnicode map, so MuPDF returned raw glyph ids ("S\x12±\x12±", "1d10\x0e3", "RiÀe", "9ery Rare"); new scripts/pdf_text.py translates unmapped Times New Roman glyph ids (mapping measured from every TNR font's ToUnicode in the corpus, only glyphs MuPDF reports as unmapped are touched). Into the Storm flagged rows 70/105 -> 10, prose garbles 208 -> 0. RoF|Dam|Pen-in-one-cell split fixes 20 rows (Hostile Acquisitions, Tau Character Guide, Twilight Crusade). Page builder: dash-only stat rows (Clone Field, Shimmershield, Shadow Field, Stasis Cage...) now go to gear pages (fixed a clone-field slug clash); em-dash table titles ("Table 3—2") recognised, so Into the Storm grenades are classed correctly and 14 descriptions lose a trailing caption. All 33 previously extracted books: 0 table rows lost/gained/changed, 0 description links lost. Totals: 1515 rows, validator 24/1199 flagged (2.0%; RT supplements 19/299), 1041 items from 54 books, lint 0 problems. Commit d60d7ed.

## Morning review

- DH2 Enemies Within: the PDF's text layer is missing ff/fi/ffi ligature glyphs ("sufers", "efects", "Diicult to ind", 82 hits in the prose). Not an extraction bug (the glyphs aren't there). A dictionary-based repair would fix it; not done, because it would rewrite source text. Your call.
- DH2 Enemies Without p49 Rokkit Launcha "150" and p53 Guldaniri Bile Projector "60": Range is printed without "m". Left as printed; these are 2 of the 3 rows the validator flags.
- OW Hammer of the Emperor p120 Flail Dam "1d10 I+1": printed that way in the PDF (damage type before the bonus). Left as printed; validator flags it.
- OW Game Master's Kit: 35 table rows, 0 descriptions. Expected: it is a GM-screen reference summary with no item text; its rows only add stat appearances to existing pages.
- Not yet checked (next run): OW Hammer of the Emperor gear tables p124 Unusual Ammunition, p125 Clothing and Worn Gear, p127 Cybernetics produced no rows (only p126 Tools, 4 rows). Shield of Humanity p130 ammunition / p132 cybernetics likewise. Probably gear-table header variants.

- RT validator flags still open (19/299, 6.4%, above the ~1% target): Into the Storm p114 RoF "1/–/5", "1/3/5", "1/–/–" (Assault Lasgun, Clovis Plasma Gun, Wrath Plasma Pistol: probably printed "1" for "S", not checked against the PDF); p118 Minefield/Starflare/Scatter Round Class and Range "†" (printed that way: footnote "varies with launcher"); p131 "Armour Thermal" AP "9 3" (two rows merged); p144-145 Ork weapons Wt has no unit, Grabba Stikk / Grotwhip Range "2"/"3" (printed reach, no "m"), Bomb Squig Range "3d10m". Hostile Acquisitions p50 Retribution RoF "S–/–" (printed). Faith and Coin p90 Witch Lance / Flying Claw Range "—/10m" (melee/thrown, printed), p95 Sabbat-pattern Helm row absorbed prose. Lure of the Expanse p133 Wraithcannon / Witchblade: a stat block in prose, not a table (2 junk rows; "witchblade-sy-powers-..." page). Soul Reaver p111 Liquifier Gun Pen "Special 2". Twilight Crusade p78 Smart Missile System Dam absorbed a rule sentence. Not fixed this run.
- Mis-encoded heading font (REQUIEM-Inquisitor, Type1 with a shifted encoding) in RT Navis Primer (43 hits), DW Honour the Chapter (44), DH1 Lathe Worlds (18): table section titles come out as "ERS]V\x11&¶$+..." (Navis Primer p124/p125/p132 weapon/armour section titles). Characters look like a constant offset of the real text; not attempted. These are section titles only, not cell values.
- RT Twilight Crusade (12 rows) and Dark Kin (3 rows): 0 descriptions linked. Not investigated.

(filled in during the night)
