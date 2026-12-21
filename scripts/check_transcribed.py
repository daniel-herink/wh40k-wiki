"""check_transcribed.py SLUG OCR_DIR -- compare data/transcribed_tables/SLUG.md with OCR output.

For every transcribed row, finds the OCR boxes on the row's line (located by the first word(s) of its name) and
reports each cell whose text isn't in them. OCR drops dashes and misreads daggers and slashes, so those are
normalised away: a reported cell needs a look at the page image, and dagger counts must be checked by eye.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_tables import load_transcribed  # noqa: E402


def norm(s: str) -> str:
    s = s.lower().replace("/-1-", "/-/-").replace("—", "-").replace("–", "-")
    return re.sub(r"[^a-z0-9+.%]", "", s)


def main() -> int:
    slug, ocr = sys.argv[1], Path(sys.argv[2]).expanduser()
    bad = cells_n = 0
    for t in load_transcribed(Path("data/transcribed_tables"), slug):
        boxes = json.loads((ocr / f"p{t['page']}.json").read_text())
        for r in t["rows"]:
            name = r["cells"]["Name"]
            words = norm(name)
            # name boxes: OCR boxes that are a prefix of the name (a wrapped name starts with its first line)
            starts = [b for b in boxes if len(norm(b["text"])) >= 3 and (words.startswith(norm(b["text"]))
                                                                        or norm(b["text"]).startswith(words))]
            best = None
            for s in starts:
                y = (s["y0"] + s["y1"]) / 2
                near = "|".join(norm(b["text"]) for b in boxes if y - 13 <= (b["y0"] + b["y1"]) / 2 <= y + 19)
                miss = [(c, v) for c, v in r["cells"].items() if c != "Name" and norm(v)
                        and not all(norm(p) in near for p in v.split(", "))]
                if best is None or len(miss) < len(best):
                    best = miss
            cells_n += len(r["cells"]) - 1
            if best is None:
                print(f"p{t['page']} {name}: NAME NOT FOUND")
                bad += 1
            for c, v in best or []:
                print(f"p{t['page']} {name}: {c} = {v!r} not in OCR")
                bad += 1
    print(f"{cells_n} cells checked, {bad} to review")
    return 0


if __name__ == "__main__":
    sys.exit(main())
