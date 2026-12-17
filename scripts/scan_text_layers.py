#!/usr/bin/env python3
"""
scan_text_layers.py — Categorize PDF text layer quality across a collection.

Usage:
    python scan_text_layers.py /path/to/collection [--output report.txt]

Categories:
    BORN-DIGITAL  — embedded vector fonts (Arial, Times, etc.) — perfect text, no OCR needed
    GOOD          — text layer with >200 chars/page avg — probably usable
    SPARSE        — text layer with 20-200 chars/page avg — partial (headers/captions only)
    NONE          — no text layer — must OCR
"""

import argparse
import concurrent.futures
import os
import sys
from pathlib import Path


def check_pdf(pdf_path: Path) -> dict:
    try:
        import fitz
        doc = fitz.open(str(pdf_path))

        # Check bookmarks
        has_bookmarks = len(doc.get_toc()) > 0

        # Check fonts on page 2 (skip cover) or first available
        page_idx = min(2, len(doc) - 1)
        fonts = doc.get_page_fonts(page_idx)

        # Detect born-digital: real named TrueType/Type1 fonts
        born_digital_font_names = {
            "arial", "times", "helvetica", "courier", "palatino",
            "garamond", "bookman", "verdana", "tahoma", "georgia",
            "calibri", "cambria", "minion", "myriad", "futura",
        }
        is_born_digital = False
        for f in fonts:
            font_name = f[3].lower() if f[3] else ""
            if any(bd in font_name for bd in born_digital_font_names):
                is_born_digital = True
                break

        # Sample up to 5 pages spread through the doc for char count
        page_count = len(doc)
        sample_indices = []
        if page_count <= 5:
            sample_indices = list(range(page_count))
        else:
            # Skip first and last pages (cover/index often blank or sparse)
            step = page_count // 5
            sample_indices = [step, step*2, step*3, step*4, page_count - step]

        total_chars = 0
        for i in sample_indices:
            total_chars += len(doc[i].get_text().strip())
        avg_chars = total_chars // len(sample_indices) if sample_indices else 0

        doc.close()

        # Categorize
        if is_born_digital and avg_chars > 200:
            category = "BORN-DIGITAL"
        elif avg_chars > 200:
            category = "GOOD"
        elif avg_chars > 20:
            category = "SPARSE"
        else:
            category = "NONE"

        # Determine edition from path
        path_str = str(pdf_path)
        if "2nd Edition" in path_str:
            edition = "2e"
        elif "1st Edition" in path_str:
            edition = "1e"
        elif "OD&D" in path_str:
            edition = "0e"
        elif "BECMI" in path_str or "Basic D&D" in path_str:
            edition = "basic"
        else:
            edition = "other"

        return {
            "path":          str(pdf_path),
            "name":          pdf_path.name,
            "category":      category,
            "avg_chars":     avg_chars,
            "has_bookmarks": has_bookmarks,
            "born_digital":  is_born_digital,
            "edition":       edition,
            "page_count":    page_count,
            "error":         None,
        }

    except Exception as e:
        return {
            "path":          str(pdf_path),
            "name":          pdf_path.name,
            "category":      "ERROR",
            "avg_chars":     0,
            "has_bookmarks": False,
            "born_digital":  False,
            "edition":       "?",
            "page_count":    0,
            "error":         str(e),
        }


def main():
    parser = argparse.ArgumentParser(description="Scan PDF collection for text layer quality")
    parser.add_argument("root", type=Path, help="Root directory to scan recursively")
    parser.add_argument("--output", type=Path, default=None,
                        help="Write report to this file (default: print to stdout)")
    parser.add_argument("--workers", type=int, default=8,
                        help="Parallel workers (default: 8)")
    args = parser.parse_args()

    pdfs = sorted(args.root.rglob("*.[Pp][Dd][Ff]"))
    print(f"Found {len(pdfs)} PDFs, scanning with {args.workers} workers...", flush=True)

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {ex.submit(check_pdf, p): p for p in pdfs}
        done = 0
        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())
            done += 1
            if done % 20 == 0:
                print(f"  {done}/{len(pdfs)}...", flush=True)

    # Sort by category priority then edition then name
    cat_order = {"BORN-DIGITAL": 0, "GOOD": 1, "SPARSE": 2, "NONE": 3, "ERROR": 4}
    results.sort(key=lambda r: (cat_order.get(r["category"], 9), r["edition"], r["name"]))

    # Build report
    lines = []
    lines.append(f"PDF Text Layer Quality Report")
    lines.append(f"Root: {args.root}")
    lines.append(f"Total PDFs: {len(results)}")
    lines.append("")

    # Summary counts
    from collections import Counter
    by_cat = Counter(r["category"] for r in results)
    by_cat_edition = Counter((r["category"], r["edition"]) for r in results)
    lines.append("Summary:")
    for cat in ["BORN-DIGITAL", "GOOD", "SPARSE", "NONE", "ERROR"]:
        count = by_cat.get(cat, 0)
        if count:
            lines.append(f"  {cat:14} {count:4} PDFs")
    lines.append("")

    # Per-edition breakdown
    lines.append("By edition:")
    editions = sorted({r["edition"] for r in results})
    for ed in editions:
        ed_results = [r for r in results if r["edition"] == ed]
        ed_cats = Counter(r["category"] for r in ed_results)
        parts = ", ".join(f"{cat}:{ed_cats[cat]}" for cat in ["BORN-DIGITAL","GOOD","SPARSE","NONE","ERROR"] if cat in ed_cats)
        lines.append(f"  [{ed:6}] {len(ed_results):3} PDFs — {parts}")
    lines.append("")

    # Detail
    lines.append(f"{'Category':14} {'Chars/pg':>8}  {'Bkmk':4}  {'Ed':6}  {'Pages':>5}  Name")
    lines.append("-" * 90)
    for r in results:
        bkmk = "yes" if r["has_bookmarks"] else "no"
        err = f"  ERROR: {r['error']}" if r["error"] else ""
        lines.append(
            f"{r['category']:14} {r['avg_chars']:>8}  {bkmk:4}  {r['edition']:6}  {r['page_count']:>5}  {r['name']}{err}"
        )

    report = "\n".join(lines)

    if args.output:
        args.output.write_text(report, encoding="utf-8")
        print(f"\nReport written to: {args.output}")
    else:
        print("\n" + report)


if __name__ == "__main__":
    main()
