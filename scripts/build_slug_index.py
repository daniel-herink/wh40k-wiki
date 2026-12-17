#!/usr/bin/env python3
"""
build_slug_index.py — Build a master slug index for the AD&D wiki.

Scans all entity directories and writes wiki/slug-index.json mapping
slug → entry with path, source info, and (for monsters) extracted combat
features used for XP calibration and similar-monster lookup.

Monster combat features extracted:
  - hit_dice, hit_dice_numeric (e.g. "6+6" → 6.75)
  - armor_class (integer)
  - special_attacks, special_defenses, magic_resistance (raw strings)
  - magic_resistance_numeric (percent, None if "Standard"/"Nil")
  - xp_value (raw string), xp_level, xp_base, xp_per_hp (parsed)
  - effective_level (from "fights as Nth level" description patterns)
  - features (list of keyword tags for similarity matching)

Usage:
    python build_slug_index.py [--wiki path/to/wiki] [--output slug-index.json]
    python build_slug_index.py --stats   # print summary only
"""

import argparse
import json
import re
import sys
from pathlib import Path
from datetime import date

WIKI_DEFAULT = Path(__file__).parent.parent

# ── Authority ordering ────────────────────────────────────────────────────────

AUTHORITY_ORDER = {
    "MM": 100, "FF": 100, "MM2": 100, "PHB": 100, "DMG": 100,
    "A1": 50, "A2": 50, "A3": 50, "A4": 50,
    "C1": 50, "C2": 50, "C3": 50,
    "D1": 50, "D2": 50, "D3": 50,
    "EX1": 50, "EX2": 50,
    "G1": 50, "G2": 50, "G3": 50,
    "GDQ": 50, "I1": 50, "I2": 50, "I3": 50, "I4": 50,
    "I5": 50, "I6": 50, "I7": 50, "I8": 50,
    "I9": 50, "I10": 50, "I11": 50, "I12": 50,
    "L1": 50, "L2": 50, "L3": 50,
    "N1": 50, "N2": 50, "N3": 50, "N4": 50,
    "Q1": 50, "S1": 50, "S2": 50, "S3": 50, "S4": 50,
    "T1": 50, "U1": 50, "U2": 50, "U3": 50,
    "UK1": 50, "UK2": 50, "UK3": 50, "UK4": 50,
    "UK5": 50, "UK6": 50, "UK7": 50,
    "WG4": 50, "WG5": 50, "WG6": 50, "WG7": 50,
}

CORE_SOURCES = {"MM", "FF", "MM2", "PHB", "DMG"}


def authority_for(source_book: str, authority_field: str = "") -> int:
    sb = source_book.upper().strip()
    if sb in AUTHORITY_ORDER:
        return AUTHORITY_ORDER[sb]
    for key, val in AUTHORITY_ORDER.items():
        if sb.startswith(key):
            return val
    if authority_field == "canonical":
        return 50
    return 10


# ── Frontmatter parser ────────────────────────────────────────────────────────

def read_frontmatter(text: str) -> dict:
    fm = {}
    if not text.startswith("---"):
        return fm
    end = text.find("---", 3)
    if end == -1:
        return fm
    for line in text[3:end].splitlines():
        m = re.match(r'^(\w+):\s*(.+)$', line.strip())
        if m:
            fm[m.group(1)] = m.group(2).strip()
    return fm


def read_stat_table(text: str) -> dict:
    """Extract stat values from the markdown stat table in a monster page."""
    stats = {}
    # Match "| Field Name | value |" rows
    for m in re.finditer(r'^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|', text, re.MULTILINE):
        key = m.group(1).strip().lower()
        val = m.group(2).strip()
        if val in ('?', ''):
            continue
        stats[key] = val
    return stats


def read_description(text: str) -> str:
    """Extract the description section of a monster page."""
    m = re.search(r'^## Description\s*\n(.*?)(?=^##|\Z)', text, re.MULTILINE | re.DOTALL)
    return m.group(1).strip() if m else ""


# ── Hit dice parsing ──────────────────────────────────────────────────────────

def parse_hit_dice(hd_str: str) -> float | None:
    """
    Convert hit dice string to a numeric value for comparison.
    "6+6" → 6.75, "4+3" → 4.375, "3" → 3.0, "2-4" → 3.0 (average),
    "50 hp" → estimated HD, "½" → 0.5
    """
    if not hd_str or hd_str in ('?', 'Varies', 'varies', 'Special', 'special'):
        return None
    s = hd_str.strip().lower()
    # "50 hp and special" → estimate ~6 HD
    hp_m = re.match(r'^(\d+)\s*hp', s)
    if hp_m:
        return round(int(hp_m.group(1)) / 8, 2)
    # "½" or "1/2"
    if s in ('½', '1/2', '0.5'):
        return 0.5
    # "6+6" or "4+3"
    plus_m = re.match(r'^(\d+)\+(\d+)', s)
    if plus_m:
        return int(plus_m.group(1)) + int(plus_m.group(2)) / 8
    # "2-4" range → average
    range_m = re.match(r'^(\d+)-(\d+)$', s)
    if range_m:
        return (int(range_m.group(1)) + int(range_m.group(2))) / 2
    # plain number, possibly with d notation "3d4"
    plain_m = re.match(r'^(\d+)', s)
    if plain_m:
        return float(plain_m.group(1))
    return None


# ── Magic resistance parsing ──────────────────────────────────────────────────

def parse_magic_resistance(mr_str: str) -> int | None:
    """Return numeric MR percent, or None for Standard/Nil."""
    if not mr_str:
        return None
    m = re.search(r'(\d+)\s*%', mr_str)
    return int(m.group(1)) if m else None


# ── XP value parsing ──────────────────────────────────────────────────────────

# Roman numeral level → integer
_ROMAN = {'I': 1, 'II': 2, 'III': 3, 'IV': 4, 'V': 5,
          'VI': 6, 'VII': 7, 'VIII': 8, 'IX': 9, 'X': 10,
          'XI': 11, 'XII': 12, 'XIII': 13}


def parse_xp_value(xp_str: str) -> tuple:
    """
    Parse "V/400 + 6/hp" → (5, 400, 6).
    Returns (xp_level, xp_base, xp_per_hp) or (None, None, None).
    """
    if not xp_str or xp_str in ('?', 'Varies', 'varies', 'Variable', 'variable'):
        return None, None, None
    # "V/400 + 6/hp" or "III/65+2/hp"
    m = re.match(
        r'^([IVX]+)\s*/\s*(\d[\d,]*)\s*\+?\s*(\d+)?\s*(?:/hp|per hp)?',
        xp_str.strip(), re.IGNORECASE
    )
    if m:
        level_str = m.group(1).upper()
        level = _ROMAN.get(level_str)
        base  = int(m.group(2).replace(',', ''))
        per_hp = int(m.group(3)) if m.group(3) else 0
        return level, base, per_hp
    # Just a number "85" or "85 + 2/hp"
    m2 = re.match(r'^(\d[\d,]*)\s*\+?\s*(\d+)?', xp_str.strip())
    if m2:
        base   = int(m2.group(1).replace(',', ''))
        per_hp = int(m2.group(2)) if m2.group(2) else 0
        return None, base, per_hp
    return None, None, None


# ── Feature extraction ────────────────────────────────────────────────────────

# Patterns for each feature tag — checked against stat fields and description
_FEATURE_PATTERNS = [
    # Weapon immunity
    ("weapon_immunity_1",  r'\+1 or better\b|\+1 magic weapon\b'),
    ("weapon_immunity_2",  r'\+2 or better\b|\+2 magic weapon\b'),
    ("weapon_immunity_3",  r'\+3 or better\b|\+3 magic weapon\b'),
    ("silver_weapon",      r'\bsilver\b.{0,20}\bhit\b|\bhit\b.{0,20}\bsilver\b'),
    ("iron_weapon",        r'\biron\b.{0,20}\bhit\b'),
    # Energy/level drain
    ("level_drain",        r'level drain|drain.*level|age[sd]? \d+ year|energy drain'),
    ("strength_drain",     r'strength drain|str(ength)? drain'),
    ("hp_drain",           r'hit point drain|blood drain|hp drain|drain.*hit point'),
    # Paralysis/hold
    ("paralysis",          r'paralysi|paralyz|hold (person|monster|mammal)'),
    # Poison
    ("poison",             r'\bpoison\b|\bvenom\b'),
    # Petrification/gaze
    ("petrification",      r'petri|turn.*stone|stone.*gaze|gaze.{0,30}petr'),
    # Breath weapon
    ("breath_weapon",      r'breath weapon|\bbreathes?\b.{0,30}\b(fire|cold|acid|lightning|gas)\b'),
    # Spellcasting
    ("spellcasting",       r'cast[s ]? spell|spell use|magic.?user|as a \d+.{0,10}level.{0,15}(cleric|magic|druid|illusionist)|spell abilit'),
    # Fear
    ("fear",               r'\bfear\b.{0,20}(causes?|radiates?|aura|gaze)|(causes?|radiates?).{0,20}\bfear\b'),
    # Charm
    ("charm",              r'\bcharm\b'),
    # Disease
    ("disease",            r'\bdisease\b|\bdiseas'),
    # Regeneration
    ("regeneration",       r'\bregenerat'),
    # Swallow
    ("swallow_whole",      r'swallow'),
    # Acid
    ("acid",               r'\bacid\b|\bdissolv\b|\bcorrode\b'),
    # Immunity to damage types
    ("immune_fire",        r'immun.{0,10}fire|fire.{0,10}immun'),
    ("immune_cold",        r'immun.{0,10}cold|cold.{0,10}immun'),
    ("immune_lightning",   r'immun.{0,10}(lightning|electricity)|electrical.{0,10}immun'),
    ("immune_normal_weapons", r'immun.{0,15}normal weapon|normal weapon.{0,10}(no effect|useless)'),
    # Invisibility
    ("invisibility",       r'\binvisib'),
    # Surprise bonus
    ("surprise",           r'surprise'),
    # Confusion
    ("confusion",          r'\bconfus'),
    # Curse
    ("curse",              r'\bcurse\b|\bcursed\b'),
]

# Patterns for "effective level" in description text
_EFFECTIVE_LEVEL_RE = re.compile(
    r'(?:fights?|attacks?|combat|hits?|strikes?|acts?)\s+as\s+(?:a\s+)?'
    r'(\d+)(?:st|nd|rd|th)[\s-]level|'
    r'(?:fights?|attacks?|combat|hits?)\s+as\s+(\d+)[\s-](?:HD|hit\s*dice)|'
    r'(\d+)[\s-]HD\s+(?:monster|creature)\s+(?:for|when|in)',
    re.IGNORECASE
)


def extract_features(special_attacks: str, special_defenses: str,
                     description: str) -> list:
    """Return list of feature tags present in the monster's stats/description."""
    # Combine fields for scanning — weight stat fields higher but check description too
    stat_text = f"{special_attacks} {special_defenses}"
    full_text = f"{stat_text} {description}"

    features = []
    for tag, pattern in _FEATURE_PATTERNS:
        # Check stat fields first (more reliable)
        if re.search(pattern, stat_text, re.IGNORECASE):
            features.append(tag)
        # Also check description for things not in stat fields
        elif re.search(pattern, description, re.IGNORECASE):
            features.append(tag + ":desc")   # mark as description-only

    return features


def extract_effective_level(description: str) -> int | None:
    """Extract 'fights as Nth level fighter' from description."""
    m = _EFFECTIVE_LEVEL_RE.search(description)
    if m:
        val = m.group(1) or m.group(2) or m.group(3)
        return int(val) if val else None
    return None


# ── Entity directory scanner ─────────────────────────────────────────────────

def scan_entity_dir(entity_dir: Path, wiki_root: Path) -> list:
    entries = []
    for p in sorted(entity_dir.glob("*.md")):
        text = p.read_text(encoding="utf-8")
        fm   = read_frontmatter(text)
        if not fm:
            continue

        slug         = fm.get("slug") or p.stem
        title        = fm.get("title", slug)
        source_book  = fm.get("source_book", "")
        entity_type  = fm.get("type", "monster")
        authority_fm = fm.get("authority", "")
        auth_score   = authority_for(source_book, authority_fm)
        rel_path     = str(p.relative_to(wiki_root))

        entry = {
            "slug":            slug,
            "title":           title,
            "path":            rel_path,
            "source_book":     source_book,
            "type":            entity_type,
            "authority_score": auth_score,
        }

        # Extended combat features for monster pages
        if entity_type in ("monster", "monster-section"):
            stats = read_stat_table(text)
            desc  = read_description(text)

            # Core stat fields
            hd_raw = stats.get("hit dice", stats.get("hit die", ""))
            sa_raw = stats.get("special attacks", stats.get("special attack", ""))
            sd_raw = stats.get("special defenses", stats.get("special defense",
                     stats.get("special defences", "")))
            mr_raw = stats.get("magic resistance", "")
            xp_raw = fm.get("xp_value") or stats.get("level/x.p. value",
                     stats.get("level/xp value", stats.get("xp value",
                     stats.get("xp", ""))))
            ac_raw = stats.get("armor class", stats.get("armour class", ""))

            # Parse
            hd_numeric = parse_hit_dice(hd_raw)
            mr_numeric = parse_magic_resistance(mr_raw)
            xp_level, xp_base, xp_per_hp = parse_xp_value(xp_raw)

            # AC — take first number
            ac_m = re.match(r'-?\d+', ac_raw.replace('−', '-'))
            ac_numeric = int(ac_m.group()) if ac_m else None

            # Feature extraction
            features = extract_features(sa_raw, sd_raw, desc)
            eff_level = extract_effective_level(desc)

            # Source gaps
            source_gaps_raw = fm.get("source_gaps", "")
            has_xp = bool(xp_raw and xp_raw not in ('?', ''))

            entry.update({
                "hit_dice":           hd_raw or None,
                "hit_dice_numeric":   hd_numeric,
                "armor_class":        ac_numeric,
                "special_attacks":    sa_raw or None,
                "special_defenses":   sd_raw or None,
                "magic_resistance":   mr_raw or None,
                "magic_resistance_pct": mr_numeric,
                "xp_value":           xp_raw or None,
                "xp_level":           xp_level,
                "xp_base":            xp_base,
                "xp_per_hp":          xp_per_hp,
                "has_xp":             has_xp,
                "effective_level":    eff_level,
                "features":           features,
            })

        entries.append(entry)
    return entries


# ── Index builder ─────────────────────────────────────────────────────────────

def build_index(wiki_root: Path) -> dict:
    entity_dirs = [
        wiki_root / "entities" / "monsters",
        wiki_root / "entities" / "ff-monsters",
        wiki_root / "entities" / "mm2-monsters",
        wiki_root / "entities" / "adventure-monsters",
        wiki_root / "entities" / "classes",
        wiki_root / "entities" / "spells",
        wiki_root / "entities" / "magic-items",
    ]
    entities_root = wiki_root / "entities"
    if entities_root.exists():
        for d in sorted(entities_root.iterdir()):
            if d.is_dir() and d not in entity_dirs:
                entity_dirs.append(d)

    all_entries = []
    for d in entity_dirs:
        if d.exists():
            all_entries.extend(scan_entity_dir(d, wiki_root))

    index = {}
    for entry in all_entries:
        slug = entry["slug"]
        if slug not in index:
            index[slug] = dict(entry)
            index[slug]["all_locations"] = [entry["path"]]
        else:
            existing = index[slug]
            if entry["path"] not in existing["all_locations"]:
                existing["all_locations"].append(entry["path"])
            if entry["authority_score"] > existing["authority_score"]:
                kept_locations = existing["all_locations"]
                index[slug] = dict(entry)
                index[slug]["all_locations"] = kept_locations

    for entry in index.values():
        entry.pop("authority_score", None)

    return index


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Build master slug index for the AD&D wiki"
    )
    parser.add_argument("--wiki",   type=Path, default=WIKI_DEFAULT)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--stats",  action="store_true",
                        help="Print summary only, don't write")
    args = parser.parse_args()

    wiki_root = args.wiki.resolve()
    out_path  = args.output or (wiki_root / "slug-index.json")

    print(f"Scanning {wiki_root} ...")
    index = build_index(wiki_root)

    # ── Stats ──────────────────────────────────────────────────────────────
    by_type = {}
    monsters_with_xp = monsters_without_xp = 0
    feature_counts = {}
    effective_level_count = 0
    duplicates = []

    for slug, entry in index.items():
        t = entry.get("type", "unknown")
        by_type[t] = by_type.get(t, 0) + 1
        if t == "monster":
            if entry.get("has_xp"):
                monsters_with_xp += 1
            else:
                monsters_without_xp += 1
            for f in entry.get("features", []):
                feature_counts[f] = feature_counts.get(f, 0) + 1
            if entry.get("effective_level"):
                effective_level_count += 1
        if len(entry.get("all_locations", [])) > 1:
            duplicates.append((slug, entry["source_book"],
                               entry["all_locations"]))

    print(f"\nSlug index: {len(index)} entries")
    for t, n in sorted(by_type.items(), key=lambda x: -x[1]):
        print(f"  {n:4d}  {t}")

    print(f"\nMonster XP coverage:")
    print(f"  {monsters_with_xp:4d}  have XP value")
    print(f"  {monsters_without_xp:4d}  missing XP (candidates for suggestion)")

    print(f"\nTop features extracted:")
    for feat, cnt in sorted(feature_counts.items(), key=lambda x: -x[1])[:15]:
        print(f"  {cnt:4d}  {feat}")

    if effective_level_count:
        print(f"\n  {effective_level_count} monsters with 'fights as Nth level' in description")

    if duplicates:
        print(f"\nDuplicates: {len(duplicates)} slugs in multiple locations")

    if args.stats:
        return

    output = {
        "_meta": {
            "built":       date.today().isoformat(),
            "total_slugs": len(index),
            "wiki_root":   str(wiki_root),
        },
        "slugs": index,
    }
    out_path.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    print(f"\nWritten: {out_path}")


if __name__ == "__main__":
    main()
