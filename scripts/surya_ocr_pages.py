#!/usr/bin/env python3
"""surya_ocr_pages.py — OCR an image-only PDF page by page with surya, CPU-friendly and resumable.

Each page is written to <output-dir>/<slug>/page_NNN.md as soon as it finishes, so a killed job can be
resubmitted and will skip pages already done (pass --overwrite to redo). After all pages finish,
<output-dir>/<slug>/<slug>-full.md is assembled with page markers.

Models load once per process. Lines are emitted in surya's reading order (sort_lines=True).

Usage:
  python scripts/surya_ocr_pages.py --pdf <file.pdf> --slug <slug> --output-dir raw/ocr [--dpi 200]
         [--pages 1-5] [--threads N] [--overwrite]
"""

import argparse
import os
import sys
import time
from pathlib import Path


def parse_pages(spec: str | None, n: int) -> list[int]:
    if not spec:
        return list(range(n))
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out.extend(range(int(a) - 1, int(b or a)))
    return [p for p in out if 0 <= p < n]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pdf", type=Path, required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--pages", default=None, help="1-based, e.g. 1-5,9")
    ap.add_argument("--threads", type=int, default=None, help="torch threads (default: LSB_DJOB_NUMPROC or all)")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()

    threads = args.threads or int(os.environ.get("LSB_DJOB_NUMPROC", 0)) or os.cpu_count()
    import torch
    torch.set_num_threads(threads)
    import fitz
    from PIL import Image
    from surya.detection import DetectionPredictor
    from surya.foundation import FoundationPredictor
    from surya.recognition import RecognitionPredictor

    out_dir = args.output_dir / args.slug
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(str(args.pdf))
    pages = parse_pages(args.pages, doc.page_count)
    todo = [p for p in pages if args.overwrite or not (out_dir / f"page_{p + 1:03d}.md").exists()]
    print(f"{args.pdf.name}: {doc.page_count} pages, {len(todo)} to OCR, threads={threads}, dpi={args.dpi}", flush=True)
    if todo:
        t0 = time.time()
        det = DetectionPredictor()
        rec = RecognitionPredictor(FoundationPredictor())
        print(f"models loaded in {time.time() - t0:.0f}s", flush=True)
    for p in todo:
        t1 = time.time()
        pix = doc[p].get_pixmap(dpi=args.dpi)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        result = rec([img], det_predictor=det, sort_lines=True)[0]
        lines = [ln.text for ln in result.text_lines if ln.text.strip()]
        (out_dir / f"page_{p + 1:03d}.md").write_text("\n".join(lines) + "\n")
        print(f"  page {p + 1}: {len(lines)} lines in {time.time() - t1:.0f}s", flush=True)

    done = sorted(out_dir.glob("page_*.md"))
    if len(done) == doc.page_count:
        full = out_dir / f"{args.slug}-full.md"
        parts = [f"---\nsource_pdf: {args.pdf.name}\nextraction: surya-ocr (CPU, {args.dpi} dpi)\n---\n"]
        for f in done:
            parts.append(f"\n<!-- page {int(f.stem.split('_')[1])} -->\n\n{f.read_text()}")
        full.write_text("".join(parts))
        print(f"assembled {full}", flush=True)
    else:
        print(f"{len(done)}/{doc.page_count} pages done; full.md not assembled yet", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
