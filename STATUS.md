# Status

Last updated: 2026-12-18 (overnight)

## Pipeline

| Step | Script | Output | State |
|---|---|---|---|
| Manifest | scripts/build_manifest.py | data/extraction_manifest.json (+ .summary.txt) | done: 302 files, 125 included |
| Prose | scripts/extract_prose.py | raw/<line>/<slug>/<slug>-full.md | done: 125 text-layer books, ~4.5 min on login VM |
| Prose QA | scripts/qa_prose.py | logs/qa_prose.txt | runs; flags listed below |
| OCR | scripts/surya_ocr_pages.py (LSF) | raw/ocr/<slug>/ | tool ready; no book needs it yet (Primer skipped: lore only) |
| Tables | scripts/extract_tables.py | raw/<line>/<slug>/tables/<slug>-tables.json | 5 core books + all official DH2, BC and OW books. With tables: DH2 Enemies Beyond/Within/Without; BC Binding Contacts, Tome of Blood/Decay/Excess/Fate; OW GM Kit, Hammer of the Emperor, Salvaging Solace, Shield of Humanity. The other DH2/BC/OW books have none (NPC stat blocks, adventures, errata). RT supplements (26 official books, tables in 10: Edge of the Abyss, Faith and Coin, Hostile Acquisitions, Into the Storm, Lure of the Expanse, Tau Character Guide, Dark Kin, Navis Primer, Soul Reaver, Twilight Crusade). DH1 supplements (26 official books, tables in 11; Inquisitor's Handbook 465 rows). DW supplements (21 official books, tables in 11, 206 weapon/armour rows; Rites of Battle letter-spaced, mostly undetected). Gear lists in right-hand columns, Name | Availability lists and OW special-issue ammunition (Name Dam Pen Special Wt Availability) are extracted too (+603 rows). Not yet run: DW core armoury (raster, OCR); fan books |
| Table QA | scripts/validate_tables.py | logs/validate_tables.txt | 3061 rows (2003 weapon/armour), 84 flagged (4.2%; RT supplements 19, DH1 supplements 38, DW 23, see docs/OVERNIGHT.md Morning review) |
| Pages | scripts/build_item_pages.py, scripts/lint_item_pages.py | entities/{weapons,armour,force-fields}/<slug>.md, entities/gear/<category>.md | 101 books: 2040 items — 1060 weapons, 137 armour, 10 force fields, 833 gear items on 8 category pages (incl. ammunition); 1215 pages; lint clean. Same name in two page groups: the item with more sources keeps the plain slug, the other gets -<group> (refractor-field-armour). Rows with a dash in every stat column go to gear |
| Descriptions | scripts/link_descriptions.py | raw/<line>/<slug>/tables/<slug>-descriptions.json, logs/descriptions_report.txt | 3061 rows: 1995 have their own text (65%), 2276 (74%) own or category text (DH1 Inquisitor's Handbook only 24%; DW GM Kit / Living Errata are summaries with ~no item text). OW GM Kit (35 rows) is a reference summary with no item text |

Python: /proj/staq6cana0/design_azp_01/devel/c78636/pyve-3.12.13/bin/python (has PyMuPDF, surya, marker).
LSF: `. /pkg/lsf/azp/conf/profile.lsf` before bsub (no /etc/lsf.conf on this VM).

## Known issues / next

- scripts/pdf_text.py page_rawdict(): used by extract_tables/extract_prose; repairs Times New Roman (RT Into the Storm) and ColumbusMT (DH1 Book of Judgement, Lathe Worlds, Blood of Martyrs, Black Sepulchre) Identity-H subsets with incomplete ToUnicode, using glyph maps measured across the corpus. REQUIEM-Inquisitor heading font in Navis Primer / Honour the Chapter / Lathe Worlds is still garbled (section titles).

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
