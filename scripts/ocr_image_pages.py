"""ocr_image_pages.py --slug SLUG --out DIR [--pages 146,163] -- OCR the pages of a book that have no text layer.

Some pages (DW core rulebook weapon tables, combat chapter) are drawn as image fragments with only a page number as
text. Each such page is rendered and OCRed with RapidOCR; the text boxes are written to DIR/pNNN.json in PDF points
(same coordinate space as extract_tables.py) with the OCR confidence. This is raw OCR output: nothing here writes
to raw/ or entities/.

Needs the rapidocr package: run with pyve-3.14.4, not the pipeline's pyve-3.12.13.
"""
import argparse
import json
from pathlib import Path

import fitz


def image_only_pages(doc) -> list[int]:
    return [i + 1 for i, p in enumerate(doc) if len(p.get_text().strip()) < 60 and len(p.get_images()) > 40]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", type=Path, default=Path("data/extraction_manifest.json"))
    ap.add_argument("--pdf-root", type=Path, default=Path("../Warhammer_40k"))
    ap.add_argument("--slug", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pages", help="comma-separated PDF pages (default: every image-only page)")
    ap.add_argument("--dpi", type=int, default=250)
    args = ap.parse_args()

    from rapidocr import RapidOCR

    rec = next(r for r in json.loads(args.manifest.read_text()) if r["slug"] == args.slug)
    doc = fitz.open(args.pdf_root / rec["path"])
    pages = [int(x) for x in args.pages.split(",")] if args.pages else image_only_pages(doc)
    args.out.mkdir(parents=True, exist_ok=True)
    engine = RapidOCR()
    scale = 72 / args.dpi
    for page in pages:
        png = args.out / f"p{page}.png"
        doc[page - 1].get_pixmap(dpi=args.dpi).save(png)
        res = engine(str(png))
        boxes = []
        if res.txts:
            for b, t, s in zip(res.boxes, res.txts, res.scores):
                xs, ys = [float(q[0]) * scale for q in b], [float(q[1]) * scale for q in b]
                boxes.append({"x0": round(min(xs), 1), "y0": round(min(ys), 1), "x1": round(max(xs), 1),
                              "y1": round(max(ys), 1), "text": t, "score": round(float(s), 3)})
        (args.out / f"p{page}.json").write_text(json.dumps(boxes, indent=1, ensure_ascii=False) + "\n")
        low = sum(b["score"] < 0.9 for b in boxes)
        print(f"p{page}: {len(boxes)} boxes, {low} below 0.9 confidence", flush=True)


if __name__ == "__main__":
    main()
