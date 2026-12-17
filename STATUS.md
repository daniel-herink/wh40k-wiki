# Status

Last updated: 2026-12-17

## Pipeline

| Step | Script | Output | State |
|---|---|---|---|
| Manifest | scripts/build_manifest.py | data/extraction_manifest.json (+ .summary.txt) | done: 302 files, 126 included |
| Prose | scripts/extract_prose.py | raw/<line>/<slug>/<slug>-full.md | done: 125 text-layer books, ~4.5 min on login VM |
| Prose QA | scripts/qa_prose.py | logs/qa_prose.txt | runs; flags listed below |
| OCR | scripts/surya_ocr_pages.py (LSF) | raw/ocr/<slug>/ | done: OW Uplifting Primer (49 p) |
| Tables | scripts/extract_tables.py | raw/<line>/<slug>/tables/<slug>-tables.json | 5 core books (DH1, DH2, RT, BC, OW) |
| Table QA | scripts/validate_tables.py | stdout | 580 weapon/armour rows, 1 flagged |

Python: /proj/staq6cana0/design_azp_01/devel/c78636/pyve-3.12.13/bin/python (has PyMuPDF, surya, marker).
LSF: `. /pkg/lsf/azp/conf/profile.lsf` before bsub (no /etc/lsf.conf on this VM).

## Known issues / next

- Deathwatch core armoury tables (p146 Table 5-5 ranged, p163 armour) are raster images: need OCR (surya on LSF).
  Check the other DW books for the same.
- qa_prose "stutter" flags on stat-block pages are characteristic rows ("30 30 30"), and "o o o o" are
  pre-gen character-sheet checkbox grids; not extraction bugs.
- rt-secrets-of-the-expanse: 18% fragments. In-universe handout pages with rotated/scattered text; low value.
- OW core p185 Mole Mortar: table row with blank Range (verify against PDF).
- Primer OCR has interleaved columns (form layout); usable for gear only.
- Entity generation (weapons/armour pages with per-line stat tables) not started.
