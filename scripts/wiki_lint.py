#!/usr/bin/env python3
"""
wiki_lint.py — Structural lint pass over the AD&D wiki.

Checks:
  1. Required frontmatter fields present on every page
  2. Wikilinks ([[slug]]) resolve to an actual .md file
  3. No confidence: low pages remain
  4. No authority violations (BECMI/2e data in primary position)
  5. source_book / source_edition values are known
  6. Monster pages: stat table has no stray '?' fields beyond known gaps

Usage:
    python wiki_lint.py --wiki /path/to/adnd-wiki
"""

import argparse
import re
import sys
from pathlib import Path
from collections import defaultdict

# ─── Known valid values ───────────────────────────────────────────────────────

VALID_EDITIONS   = {"0e", "1e", "becmi", "2e"}
VALID_SOURCES    = {"MM", "FF", "MM2", "DMG", "PHB",
                    "OD&D-LBB", "OD&D-GRAY", "OD&D-BLACK", "OD&D-EW", "OD&D-GD",
                    "BECMI-B", "BECMI-E", "BECMI-C", "BECMI-M", "BECMI-I", "BECMI-RC"}
REFERENTIAL_EDITIONS = {"becmi", "2e"}

# Required frontmatter keys per page type
REQUIRED_FIELDS = {
    "monster":         {"title", "slug", "type", "source_book", "source_edition", "confidence"},
    "monster-section": {"title", "slug", "type", "source_book", "source_edition"},
    "encounter-table": {"title", "slug", "type", "source_book", "source_edition"},
    "table":           {"title", "slug", "type"},
    "concept":         {"title", "slug", "type"},
}

FRONTMATTER_RE = re.compile(r'^---\n(.*?)\n---', re.DOTALL)
WIKILINK_RE    = re.compile(r'\[\[([^\]|]+?)(?:\|[^\]]+)?\]\]')
YAML_KEY_RE    = re.compile(r'^([a-z_]+):\s*(.*)$')


# ─── Helpers ──────────────────────────────────────────────────────────────────

def parse_frontmatter(text: str) -> dict:
    """Extract frontmatter key-value pairs from a markdown page."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}
    result = {}
    for line in m.group(1).splitlines():
        km = YAML_KEY_RE.match(line.strip())
        if km:
            result[km.group(1)] = km.group(2).strip().strip('"\'')
    return result


def collect_slugs(wiki_root: Path) -> set:
    """Return the set of all slugs (stems) across entities/ and tables/."""
    slugs = set()
    for md in wiki_root.rglob("*.md"):
        slugs.add(md.stem)
    return slugs


def scan_pages(wiki_root: Path):
    """Yield (path, frontmatter_dict, body_text) for every .md in wiki."""
    for md in sorted(wiki_root.rglob("*.md")):
        text = md.read_text(encoding="utf-8")
        fm   = parse_frontmatter(text)
        body = FRONTMATTER_RE.sub("", text, count=1).strip()
        yield md, fm, body


# ─── Checks ───────────────────────────────────────────────────────────────────

def check_frontmatter(path, fm, issues):
    """Check required frontmatter fields are present and values are valid."""
    page_type = fm.get("type", "")
    required  = REQUIRED_FIELDS.get(page_type, {"title", "slug", "type"})
    for field in required:
        if field not in fm:
            issues["missing_frontmatter"].append(f"{path.relative_to(path.parent.parent.parent)}: missing '{field}'")

    edition = fm.get("source_edition", "")
    if edition and edition not in VALID_EDITIONS:
        issues["bad_edition"].append(f"{path.name}: unknown source_edition '{edition}'")

    source = fm.get("source_book", "")
    if source and source not in VALID_SOURCES:
        # Module codes are also valid — check if it looks like one
        if not re.match(r'^[A-Z]{1,3}\d+', source):
            issues["bad_source"].append(f"{path.name}: unknown source_book '{source}'")


def check_confidence(path, fm, issues):
    """Flag any remaining confidence: low pages."""
    if fm.get("confidence") == "low":
        issues["low_confidence"].append(path.name)


def check_authority(path, fm, issues):
    """Flag BECMI/2e data appearing in a primary (type: monster) page position."""
    edition = fm.get("source_edition", "")
    if fm.get("type") == "monster" and edition in REFERENTIAL_EDITIONS:
        issues["authority_violation"].append(
            f"{path.name}: referential edition '{edition}' in primary monster page"
        )


def check_wikilinks(path, body, all_slugs, issues):
    """Check all [[wikilinks]] resolve to known slugs."""
    for link in WIKILINK_RE.findall(body):
        slug = link.strip().lower().replace(" ", "-")
        if slug not in all_slugs:
            issues["broken_links"].append(f"{path.name}: [[{link}]]")


def check_stat_table(path, fm, body, issues):
    """Check monster stat tables for unexpected '?' values."""
    if fm.get("type") != "monster":
        return
    source_gaps = fm.get("source_gaps", "")
    # Find all '| Field | ? |' rows
    for m in re.finditer(r'^\| ([^|]+) \| \? \|', body, re.MULTILINE):
        field = m.group(1).strip()
        if field not in source_gaps:
            issues["stray_question_marks"].append(f"{path.name}: '?' in field '{field}'")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Lint the AD&D wiki")
    parser.add_argument("--wiki", type=Path,
                        default=Path("/proj/staq6cana0/design_azp_01/devel/c78636/cool/adnd-wiki"))
    parser.add_argument("--dirs", nargs="+",
                        default=["entities", "tables"],
                        help="Subdirectories to scan")
    args = parser.parse_args()

    issues: dict = defaultdict(list)
    total_pages  = 0

    # Collect all known slugs across the whole wiki for link resolution
    all_slugs = collect_slugs(args.wiki)

    for subdir in args.dirs:
        scan_root = args.wiki / subdir
        if not scan_root.exists():
            print(f"WARN: {scan_root} does not exist, skipping")
            continue

        for path, fm, body in scan_pages(scan_root):
            total_pages += 1
            if not fm:
                issues["no_frontmatter"].append(str(path.relative_to(args.wiki)))
                continue
            check_frontmatter(path, fm, issues)
            check_confidence(path, fm, issues)
            check_authority(path, fm, issues)
            check_wikilinks(path, body, all_slugs, issues)
            check_stat_table(path, fm, body, issues)

    # ── Report ────────────────────────────────────────────────────────────────
    print(f"\nWiki lint — {total_pages} pages scanned\n{'='*50}")

    labels = {
        "no_frontmatter":       "Pages with no frontmatter",
        "missing_frontmatter":  "Missing required frontmatter fields",
        "bad_edition":          "Unknown source_edition values",
        "bad_source":           "Unknown source_book values",
        "low_confidence":       "confidence: low pages",
        "authority_violation":  "Authority violations (referential in primary position)",
        "broken_links":         "Broken wikilinks",
        "stray_question_marks": "Stray '?' in stat tables (not in source_gaps)",
    }

    any_issues = False
    for key, label in labels.items():
        items = issues.get(key, [])
        if items:
            any_issues = True
            print(f"\n{label} ({len(items)}):")
            for item in sorted(items)[:30]:
                print(f"  {item}")
            if len(items) > 30:
                print(f"  ... and {len(items) - 30} more")

    if not any_issues:
        print("\n✓ No issues found.")

    # Summary counts
    print(f"\nSummary:")
    for key, label in labels.items():
        n = len(issues.get(key, []))
        if n:
            print(f"  {n:4d}  {label}")

    return 1 if any_issues else 0


if __name__ == "__main__":
    sys.exit(main())
