# Status

Last updated: 2026-12-17 (overnight)

## Pipeline

| Step | Script | Output | State |
|---|---|---|---|
| Manifest | scripts/build_manifest.py | data/extraction_manifest.json (+ .summary.txt) | done: 302 files, 125 included |
| Prose | scripts/extract_prose.py | raw/<line>/<slug>/<slug>-full.md | done: 125 text-layer books, ~4.5 min on login VM |
| Prose QA | scripts/qa_prose.py | logs/qa_prose.txt | runs; flags listed below |
| OCR | scripts/surya_ocr_pages.py (LSF) | raw/ocr/<slug>/ | tool ready; no book needs it yet (Primer skipped: lore only) |
| Tables | scripts/extract_tables.py | raw/<line>/<slug>/tables/<slug>-tables.json | 5 core books (DH1, DH2, RT, BC, OW) + DH2 supplements (Enemies Beyond/Within/Without have tables; the other 9 DH2 books have none — NPC stat blocks only) |
| Table QA | scripts/validate_tables.py | logs/validate_tables.txt | 694 weapon/armour rows, 3 flagged (0.4%) |
| Pages | scripts/build_item_pages.py, scripts/lint_item_pages.py | entities/{weapons,armour,force-fields}/<slug>.md, entities/gear/<category>.md | 8 books (5 core + 3 DH2 Enemies): 532 items — 313 weapons, 55 armour, 5 force fields, gear on 7 category pages; lint clean |
| Descriptions | scripts/link_descriptions.py | raw/<line>/<slug>/tables/<slug>-descriptions.json, logs/descriptions_report.txt | 8 books: 723/902 rows have their own text (80%), 861/902 (95%) have own or category text |

Python: /proj/staq6cana0/design_azp_01/devel/c78636/pyve-3.12.13/bin/python (has PyMuPDF, surya, marker).
LSF: `. /pkg/lsf/azp/conf/profile.lsf` before bsub (no /etc/lsf.conf on this VM).

## Known issues / next

- Deathwatch core armoury tables (p146 Table 5-5 ranged, p163 armour) are raster images: need OCR (surya on LSF).
  Check the other DW books for the same.
- qa_prose "stutter" flags on stat-block pages are characteristic rows ("30 30 30"), and "o o o o" are
  pre-gen character-sheet checkbox grids; not extraction bugs.
- rt-secrets-of-the-expanse: 18% fragments. In-universe handout pages with rotated/scattered text; low value.
- OW core p185 Mole Mortar: table row with blank Range (verify against PDF).
- DH2 Enemies Without p49 Rokkit Launcha Range "150" and p53 Guldaniri Bile Projector Range "60": printed without "m" in the PDF (source typo, validator flags them; left as printed).
- DH2 Enemies Within prose has dropped ff/fi/ffi ligatures in the text layer itself ("sufers", "efects", "Diicult to ind"; 82 hits). The glyphs are missing from the PDF, not split; would need a dictionary repair pass. Other DH2 books are clean.
- DH2 supplement weapons without own text (logs/descriptions_report.txt): quoted-name headings ("“Snapper” Repeating Rifle", "Selvanus-Pattern “Castigator” Heavy Crossbow") and per-mode rows ("Burna (Melee)", "Quillgun (Ataractic)") don't match yet.
- Armour items mostly have only category text (FFG describes "Flak Armour", not each flak piece); stored as
  category_text, never as the item's own description.
- 32 rows with no text at all (logs/descriptions_report.txt UNMATCHED without "category:"). Some are real gaps
  in the book (DH1 Stub Automatic is described inside the Stub Revolver paragraph), others are RT xenos/digi
  weapons under a group heading the matcher doesn't cover yet.
- RT core "Clothing and Adornment" table (p142) extracts badly (variants in parentheses split across rows).
- data/aliases.json merges spelling variants (reviewed by hand from logs/item_merge_review.txt; nothing is
  auto-merged). Remaining review pairs: Light Flak Cloak vs Light Flak Coat (different items in DH1).
- Pattern variants stay separate pages ("Hellgun (Lucius)" RT vs no "Hellgun" elsewhere yet); revisit once
  more books are in (may want a family page linking variants).
- Next: run tables + descriptions + pages over all supplements; weapon-quality glossary pages to link Special.
