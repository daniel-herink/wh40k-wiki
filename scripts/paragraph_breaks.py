"""Paragraph breaks that a book marks only by indenting the first line.

The text in raw/ runs such paragraphs together, and the page builders find their entries by those paragraphs. So raw/ stays
as it is, and page_io.write_page() puts the breaks in when a page is written. A break is known by the letters around it.

data/paragraph_breaks.json is made from two extractions of all books, without and with the indents:
    extract_prose.py ... --output-dir A --overwrite
    extract_prose.py ... --output-dir B --overwrite --indent-breaks
    python scripts/paragraph_breaks.py A B
"""
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data/paragraph_breaks.json"
N = 24                                                          # letters compared on each side
LEAST = 8                                                       # fewer letters than this before a break are not enough
LINK = re.compile(r"\]\([^)\s]*\)|<!--.*?-->")
END = re.compile(r"[.!?:”\"’)…][*_]*(?:\]\([^)\s]*\))? +(?=[*_\[]*[“\"‘'(]?[A-Z0-9])")
_known = None


def letters(x: str) -> str:
    return "".join(c for c in LINK.sub("", x).lower() if c.isalnum())


def known() -> dict[str, list[str]]:
    global _known
    if _known is None:
        _known = {}
        for a, b in json.loads(DATA.read_text()) if DATA.exists() else []:
            _known.setdefault(b, []).append(a)
    return _known


def cut(line: str) -> list[str]:
    """The paragraphs of one line of a page."""
    out, start = [], 0
    for m in END.finditer(line):
        before, after = letters(line[:m.end()])[-N:], letters(line[m.end():])[:N]
        if len(before) < LEAST or line[start:m.end()].count("**") % 2:
            continue
        if any(before.endswith(a) or len(before) < N and a.endswith(before) for a in known().get(after, ())):
            out.append(line[start:m.end()].rstrip())
            start = m.end()
    return [*out, line[start:]]


def add(text: str) -> str:
    out, front = [], text.startswith("---")
    for i, line in enumerate(text.split("\n")):
        if front or len(line) < 40 or line.startswith(("|", "#", "_Source", "<!--")):
            front = front and not (line == "---" and i)
            out.append(line)
            continue
        quote = re.match(r"(?:> ?)*", line)[0]
        item = re.match(r" *(?:[-*]|\d+\.) +", line[len(quote):])
        pad = " " * len(item[0]) if item else ""
        first, *rest = cut(line)
        out.append(first)
        for x in rest:
            out += [quote.rstrip(), quote + pad + x]
    return "\n".join(out)


def main() -> int:
    a, b = Path(sys.argv[1]), Path(sys.argv[2])
    pages = lambda f: re.split(r"<!-- page \d+ -->", f.read_text())                 # noqa: E731
    found = set()
    for f in sorted(a.rglob("*-full.md")):
        for x, y in zip(pages(f), pages(b / f.relative_to(a)), strict=True):
            new = [q for q in y.split("\n\n") if q.strip()]
            for q in (q for q in x.split("\n\n") if q.strip()):
                whole, n = letters(q), 0
                while n < len(whole) or not whole:
                    n += len(letters(new.pop(0)))
                    if not whole:
                        break
                    if n < len(whole) and n >= LEAST and len(whole) - n >= LEAST:
                        found.add((whole[max(0, n - N):n], whole[n:n + N]))
                if n != len(whole):
                    raise SystemExit(f"{f.name}: the two extractions differ in more than breaks: {q[:80]}")
    DATA.write_text("[\n" + ",\n".join(json.dumps(p, ensure_ascii=False) for p in sorted(found)) + "\n]\n")
    print(len(found), "paragraph breaks ->", DATA.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
