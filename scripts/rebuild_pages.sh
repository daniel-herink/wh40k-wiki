#!/usr/bin/env bash
# rebuild_pages.sh -- build every page in entities/ again from raw/ and data/, in the order the links need.
#
#   scripts/rebuild_pages.sh              on this machine
#   scripts/rebuild_pages.sh --farm       as an LSF job; waits for it
#
# Prose and tables are not extracted again (extract_prose.py, extract_tables.py). Stops at the first script that fails.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-/proj/staq6cana0/design_azp_01/devel/c78636/pyve-3.12.13/bin/python}
if [ "${1:-}" = --farm ]; then
  set +eu; . /pkg/lsf/azp/conf/profile.lsf; set -eu
  rm -f logs/rebuild_pages.log
  code=0; bsub -K -q short -n 4 -R "select[ostype==el9] span[hosts=1]" -o logs/rebuild_pages.log scripts/rebuild_pages.sh > /dev/null 2>&1 || code=$?
  for _ in $(seq 30); do [ -s logs/rebuild_pages.log ] && break; sleep 2; done      # the file system shows it late
  sed '/^Sender: LSF/,$d' logs/rebuild_pages.log
  exit $code
fi
export WIKI_REBUILD=1      # see guard() in page_io.py
IN="--manifest data/extraction_manifest.json --raw-dir raw"
step() { echo "== $1"; "$PY" scripts/"$@" 2>&1 | tail -4; }
step link_descriptions.py $IN --workers 4 --report logs/descriptions_report.txt
step extract_talents.py $IN
step extract_traits.py $IN
step build_item_pages.py $IN --out entities --clean
for s in battlesuit talent trait quality skill career rank mode rank power psychic_rules origin background ship_path dh2 archetype regiment_option regiment speciality corruption creature vehicle; do
  step build_${s}_pages.py $IN --out entities
done
step build_deed_pages.py $IN --out entities
step build_starship_pages.py $IN --out entities
step build_rules_pages.py $IN --out entities
step build_starship_rules.py $IN --out entities
step build_starship_fan_pages.py $IN --out entities
step build_campaign_rules.py $IN --out entities
step build_navigator_pages.py $IN --out entities
step build_character_pages.py $IN --out entities
step build_chapter_creation.py $IN --out entities
step build_chapter_pages.py $IN --out entities
step build_traitor_legions.py $IN --out entities
step build_dark_arts.py $IN --out entities
step build_inquisition.py $IN --out entities
step build_black_crusade.py $IN --out entities
step build_dh1_rules.py $IN --out entities
step build_rt_rules.py $IN --out entities
step build_dw_rules.py $IN --out entities
step build_ow_rules.py $IN --out entities
step build_using_rules.py $IN --out entities
step build_armoury_rules.py $IN --out entities
step build_generators.py $IN --out entities
step build_campaigns.py $IN --out entities
step build_gm_additions.py $IN --out entities
step build_variant_rules.py $IN --out entities
step build_flyer_rules.py $IN --out entities
step build_emperors_angels.py $IN --out entities
step build_legends_vehicles.py $IN --out entities
step build_necron_guide.py $IN --out entities
step build_errata.py $IN --out entities
step build_gear_fits.py --out entities
step build_index_pages.py --out entities
step build_front_page.py --out entities
step lint_item_pages.py --entities entities --bleed-report logs/description_bleed_review.txt
