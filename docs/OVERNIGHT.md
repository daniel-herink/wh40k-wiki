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

## Morning review

- DH2 Enemies Within: the PDF's text layer is missing ff/fi/ffi ligature glyphs ("sufers", "efects", "Diicult to ind", 82 hits in the prose). Not an extraction bug (the glyphs aren't there). A dictionary-based repair would fix it; not done, because it would rewrite source text. Your call.
- DH2 Enemies Without p49 Rokkit Launcha "150" and p53 Guldaniri Bile Projector "60": Range is printed without "m". Left as printed; these are 2 of the 3 rows the validator flags.
- OW Hammer of the Emperor p120 Flail Dam "1d10 I+1": printed that way in the PDF (damage type before the bonus). Left as printed; validator flags it.
- OW Game Master's Kit: 35 table rows, 0 descriptions. Expected: it is a GM-screen reference summary with no item text; its rows only add stat appearances to existing pages.
- Not yet checked (next run): OW Hammer of the Emperor gear tables p124 Unusual Ammunition, p125 Clothing and Worn Gear, p127 Cybernetics produced no rows (only p126 Tools, 4 rows). Shield of Humanity p130 ammunition / p132 cybernetics likewise. Probably gear-table header variants.

(filled in during the night)
