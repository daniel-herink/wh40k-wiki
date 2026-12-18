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

## Morning review

(filled in during the night)
