"""Shared helper for page generators: write a page without churning its dates.

Generated pages carry `created:` / `updated:` in their frontmatter. A full rebuild (`--clean`) regenerates every
page, so stamping today's date on each one turns every rebuild into a 1,000+ file diff that hides the real
changes. write_page() keeps the existing page's `created`, and keeps its `updated` too unless the rest of the
page actually changed.
"""
import re
from pathlib import Path

DATE_RE = re.compile(r"^(created|updated): (\S+)$", re.M)


def _strip_dates(text: str) -> str:
    return DATE_RE.sub(r"\1: -", text)


def write_page(path: Path, text: str, old: str | None = None) -> bool:
    """Write text to path, preserving dates from `old` (the page's previous content; read from path if None).
    Returns True if the content (ignoring dates) changed."""
    if old is None and path.exists():
        old = path.read_text()
    if old:
        prev = dict(DATE_RE.findall(old))
        changed = _strip_dates(old) != _strip_dates(text)
        if "created" in prev:
            text = re.sub(r"^created: \S+$", f"created: {prev['created']}", text, count=1, flags=re.M)
        if not changed and "updated" in prev:
            text = re.sub(r"^updated: \S+$", f"updated: {prev['updated']}", text, count=1, flags=re.M)
    else:
        changed = True
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return changed


def snapshot(dirs: list[Path]) -> dict[Path, str]:
    """Read existing pages before a --clean wipe, so write_page can still see their dates."""
    out = {}
    for d in dirs:
        if d.exists():
            for f in d.rglob("*.md"):
                out[f] = f.read_text()
    return out
