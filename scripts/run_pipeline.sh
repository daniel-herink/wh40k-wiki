#!/usr/bin/env bash
# run_pipeline.sh — full rebuild (tables -> prose -> descriptions -> item pages -> lint/validate) into OUT,
# with per-stage wall-clock timings. Used to benchmark login VM vs LSF farm runs.
#
#   scripts/run_pipeline.sh OUT [WORKERS]
#
# OUT gets raw/ (tables + prose), entities/ and logs/. The repo's own raw/ and entities/ are not touched.
# WORKERS: parallel processes for prose (and for tables, one process per book). WORKERS=1 tables = serial,
# matching the plain `extract_tables.py --only <all books>` command.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=$(realpath -m "$1"); W=${2:-8}; TW=${TABLE_WORKERS:-$W}
PY=${PY:-/proj/staq6cana0/design_azp_01/devel/c78636/pyve-3.12.13/bin/python}
M=data/extraction_manifest.json; C=../Warhammer_40k
mkdir -p "$OUT/raw" "$OUT/logs"
BOOKS=$(git ls-files 'raw/*-tables.json' | cut -d/ -f3 | tr '\n' ' ')
echo "host $(hostname) cores $(nproc) workers $W table_workers $TW books $(echo $BOOKS | wc -w)"
t() { local s=$SECONDS; "$@"; echo "  [$(printf '%4d' $((SECONDS - s)))s] $STAGE"; }
STAGE=tables
if [ "$TW" -le 1 ]; then
  t bash -c "$PY scripts/extract_tables.py --manifest $M --collection-dir $C --output-dir $OUT/raw --only $BOOKS --overwrite 2>&1 | grep -v FT_New | tail -1"
else
  t bash -c "echo $BOOKS | tr ' ' '\n' | xargs -P $TW -I{} sh -c '$PY scripts/extract_tables.py --manifest $M --collection-dir $C --output-dir $OUT/raw --only {} --overwrite > /dev/null 2>&1'"
fi
STAGE=prose
t bash -c "$PY scripts/extract_prose.py --manifest $M --collection-dir $C --output-dir $OUT/raw --only $BOOKS --overwrite --workers $W 2>&1 | grep -v FT_New | tail -2"
STAGE=descriptions
t bash -c "$PY scripts/link_descriptions.py --manifest $M --raw-dir $OUT/raw --workers $W --report $OUT/logs/descriptions_report.txt | tail -1"
STAGE=pages
t bash -c "$PY scripts/build_item_pages.py --manifest $M --raw-dir $OUT/raw --out $OUT/entities --clean --review $OUT/logs/item_merge_review.txt > $OUT/logs/build_item_pages.txt; head -1 $OUT/logs/build_item_pages.txt; $PY scripts/build_battlesuit_pages.py --manifest $M --raw-dir $OUT/raw --out $OUT/entities"
STAGE=lint+validate
t bash -c "$PY scripts/lint_item_pages.py --entities $OUT/entities --bleed-report $OUT/logs/description_bleed_review.txt | head -1; $PY scripts/validate_tables.py --raw-dir $OUT/raw 2>&1 | grep TOTAL"
echo "TOTAL ${SECONDS}s"
