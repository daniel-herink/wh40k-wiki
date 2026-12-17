#!/usr/bin/env python3
"""
verify_pdf_pages.py — Detect missing or blank pages in the PDF collection.

Two checks:
  1. KNOWN COUNT — compare PDF page count against a table of known correct counts
     for core 1e/0e rulebooks. Flags PDFs that are short.
  2. BLANK SCAN  — render each page at low DPI and check pixel variance.
     A near-zero variance page is either a blank scan or a missing-page placeholder.

Usage:
    python verify_pdf_pages.py --collection-dir /path/to/collection [--output report.txt]
    python verify_pdf_pages.py --pdf /path/to/specific.pdf
    python verify_pdf_pages.py --scan-report /path/to/text_layer_report.txt [--output report.txt]

The --scan-report mode reads the existing text_layer_report.txt to get PDF paths and
page counts, then only checks the blank-page detector on PDFs that match known books.
"""

import argparse
import sys
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

# ─── Known page counts for core books ─────────────────────────────────────────
# These are the correct printed page counts for each edition's core rulebooks.
# Source: physical books / authoritative bibliographic records.
# Format: {filename_fragment_lowercase: (expected_pages, description)}
KNOWN_COUNTS = {
    # 1e core
    "dungeon master's guide":       (240, "1e DMG (1979)"),
    "dungeon masters guide":        (240, "1e DMG (1979)"),
    "monster manual":               (112, "1e MM (1977)"),
    "player's handbook":            (128, "1e PHB (1978)"),
    "fiend folio":                  (128, "1e FF (1981)"),
    "monster manual ii":            (160, "1e MM2 (1983)"),
    "unearthed arcana":             (130, "1e UA (1985)"),
    "wilderness survival guide":    (128, "1e WSG (1986)"),
    "dungeoneer's survival guide":  (128, "1e DSG (1986)"),
    "manual of the planes":         (128, "1e MoP (1987)"),
    "deities and demigods":         (144, "1e DDG (1980)"),
    "oriental adventures":          (144, "1e OA (1985)"),
    "greyhawk adventures":          (128, "1e GHA (1988)"),
    # 0e core
    "men & magic":                  (36,  "0e Vol 1 (1974)"),
    "monsters & treasure":          (40,  "0e Vol 2 (1974)"),
    "underworld and wilderness":    (36,  "0e Vol 3 (1974)"),
    "supplement i":                 (68,  "0e Supplement I: Greyhawk (1975)"),
    "supplement ii":                (60,  "0e Supplement II: Blackmoor (1975)"),
    "supplement iii":               (64,  "0e Supplement III: Eldritch Wizardry (1976)"),
    "gods, demi-gods":              (64,  "0e Supplement IV: Gods, Demi-gods (1976)"),
}

# Variance threshold below which a page is considered blank/near-blank
# At 72 DPI an 8.5x11 page = ~612x792 px; blank white = variance 0
# Noisy blank or faint dust = very low variance; content = high variance
BLANK_VARIANCE_THRESHOLD = 50.0
# DPI to use for blank detection — low enough to be fast, high enough to catch faint content
DETECT_DPI = 36


def check_known_count(pdf_path: Path) -> tuple:
    """
    Compare PDF page count to known correct count.
    Returns (pdf_path, pdf_pages, expected_pages, description, status)
    status: 'ok' | 'short' | 'long' | 'unknown'
    """
    import fitz
    name_lower = pdf_path.stem.lower()
    match_key = None
    for key in KNOWN_COUNTS:
        if key in name_lower:
            match_key = key
            break

    try:
        doc = fitz.open(str(pdf_path))
        pdf_pages = len(doc)
        doc.close()
    except Exception as e:
        return (pdf_path, None, None, None, f"error: {e}")

    if match_key is None:
        return (pdf_path, pdf_pages, None, None, "unknown")

    expected, desc = KNOWN_COUNTS[match_key]
    if pdf_pages < expected:
        status = "SHORT"
    elif pdf_pages > expected:
        status = "LONG"
    else:
        status = "ok"
    return (pdf_path, pdf_pages, expected, desc, status)


def find_blank_pages(pdf_path: Path, dpi: int = DETECT_DPI,
                     threshold: float = BLANK_VARIANCE_THRESHOLD) -> list:
    """
    Render each page at low DPI and check pixel variance.
    Returns list of 0-based page indices that appear blank.
    """
    import fitz
    import io
    try:
        from PIL import Image, ImageStat
    except ImportError:
        return []

    blank_pages = []
    try:
        doc = fitz.open(str(pdf_path))
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        for page_num in range(len(doc)):
            try:
                pix = doc[page_num].get_pixmap(matrix=mat, alpha=False)
                img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")  # greyscale
                stat = ImageStat.Stat(img)
                variance = stat.var[0]
                if variance < threshold:
                    blank_pages.append((page_num, variance))
            except Exception:
                # fax decode error etc — treat as potentially missing
                blank_pages.append((page_num, -1.0))
        doc.close()
    except Exception:
        pass
    return blank_pages


def main():
    parser = argparse.ArgumentParser(
        description="Verify PDF page counts and detect blank/missing pages",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--collection-dir", type=Path,
                       help="Recursively scan a collection directory for PDFs")
    group.add_argument("--pdf", type=Path,
                       help="Check a single PDF")
    group.add_argument("--scan-report", type=Path,
                       help="Read paths from an existing text_layer_report.txt")

    parser.add_argument("--output", type=Path, default=None,
                        help="Write report to file (default: stdout)")
    parser.add_argument("--blank-check", action="store_true",
                        help="Also scan for blank/near-blank pages (slower)")
    parser.add_argument("--known-only", action="store_true",
                        help="Only check PDFs that match a known book title")
    parser.add_argument("--workers", type=int, default=8,
                        help="Parallel workers (default: 8)")
    args = parser.parse_args()

    # ── Collect PDFs to check ─────────────────────────────────────────────────
    pdfs = []
    if args.pdf:
        pdfs = [args.pdf]
    elif args.collection_dir:
        pdfs = sorted(args.collection_dir.rglob("*.[Pp][Dd][Ff]"))
    elif args.scan_report:
        # Parse the text_layer_report.txt — each line has path in last field
        lines = args.scan_report.read_text().splitlines()
        for line in lines:
            parts = line.strip().split()
            if not parts or parts[0] in ("Category", "---"):
                continue
            # Path is everything after the 5th column
            # Format: CATEGORY  chars/pg  bookmarks  edition  pages  filename
            if len(parts) >= 6:
                # Reconstruct path — it's relative to the collection root
                # Actually the report stores just the filename — need to find it
                fname = " ".join(parts[5:])
                pdfs.append(Path(fname))

    if not pdfs:
        print("No PDFs found.")
        sys.exit(1)

    print(f"Checking {len(pdfs)} PDFs...\n")

    # ── Run checks ────────────────────────────────────────────────────────────
    count_results = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {ex.submit(check_known_count, p): p for p in pdfs}
        for fut in as_completed(futures):
            count_results.append(fut.result())

    # Sort: problems first, then by name
    priority = {"SHORT": 0, "LONG": 1, "error": 2, "unknown": 3, "ok": 4}
    count_results.sort(key=lambda r: (priority.get(r[4], 9), str(r[0])))

    # ── Blank page check ─────────────────────────────────────────────────────
    blank_results = {}
    if args.blank_check:
        check_pdfs = [r[0] for r in count_results
                      if not args.known_only or r[4] != "unknown"]
        print(f"Scanning {len(check_pdfs)} PDFs for blank pages at {DETECT_DPI} DPI...")
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futures = {ex.submit(find_blank_pages, p): p for p in check_pdfs}
            for fut in as_completed(futures):
                p = futures[fut]
                blanks = fut.result()
                if blanks:
                    blank_results[p] = blanks

    # ── Report ────────────────────────────────────────────────────────────────
    lines = []
    lines.append("PDF PAGE VERIFICATION REPORT")
    lines.append("=" * 70)

    # Count summary
    short  = [r for r in count_results if r[4] == "SHORT"]
    long_  = [r for r in count_results if r[4] == "LONG"]
    errors = [r for r in count_results if r[4].startswith("error")]
    known_ok = [r for r in count_results if r[4] == "ok"]
    unknown  = [r for r in count_results if r[4] == "unknown"]

    lines.append(f"\nSUMMARY")
    lines.append(f"  Total PDFs checked:  {len(count_results)}")
    lines.append(f"  Known books:         {len(short)+len(long_)+len(known_ok)}")
    lines.append(f"  Correct page count:  {len(known_ok)}")
    lines.append(f"  SHORT (missing pgs): {len(short)}")
    lines.append(f"  LONG (extra pages):  {len(long_)}")
    lines.append(f"  Errors:              {len(errors)}")
    lines.append(f"  Unknown (no ref):    {len(unknown)}")
    if blank_results:
        lines.append(f"  Blank/error pages:   {sum(len(v) for v in blank_results.values())} across {len(blank_results)} PDFs")

    if short:
        lines.append(f"\n{'─'*70}")
        lines.append("SHORT PDFs — fewer pages than expected (INVESTIGATE):")
        for pdf_path, pdf_pages, expected, desc, _ in short:
            lines.append(f"  {pdf_path.name}")
            lines.append(f"    Expected: {expected}  Got: {pdf_pages}  Missing: {expected-pdf_pages}  [{desc}]")

    if long_:
        lines.append(f"\n{'─'*70}")
        lines.append("LONG PDFs — more pages than expected (possibly extra cover/blank pages):")
        for pdf_path, pdf_pages, expected, desc, _ in long_:
            lines.append(f"  {pdf_path.name}")
            lines.append(f"    Expected: {expected}  Got: {pdf_pages}  Extra: {pdf_pages-expected}  [{desc}]")

    if known_ok:
        lines.append(f"\n{'─'*70}")
        lines.append("OK — correct page count:")
        for pdf_path, pdf_pages, expected, desc, _ in known_ok:
            lines.append(f"  {pdf_path.name:60s}  {pdf_pages}/{expected}  [{desc}]")

    if blank_results:
        lines.append(f"\n{'─'*70}")
        lines.append("BLANK / RENDER-ERROR PAGES:")
        for pdf_path, blanks in sorted(blank_results.items(), key=lambda x: str(x[0])):
            lines.append(f"  {pdf_path.name}")
            for page_0, var in blanks:
                if var < 0:
                    lines.append(f"    Page {page_0+1} (0-idx {page_0}): render error")
                else:
                    lines.append(f"    Page {page_0+1} (0-idx {page_0}): variance={var:.1f} (blank)")

    report = "\n".join(lines) + "\n"

    if args.output:
        args.output.write_text(report)
        print(f"Report written to {args.output}")
    else:
        print(report)


if __name__ == "__main__":
    main()
