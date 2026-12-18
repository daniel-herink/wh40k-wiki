"""Check table write-back: every word removed from the prose must reappear inside a rendered table.
Usage: tables_writeback_check.py <before.md> <after.md>"""
import re
import sys
from collections import Counter

before = open(sys.argv[1]).read()
after = open(sys.argv[2]).read()
tbl_lines = [l for l in after.splitlines() if l.startswith("|")]
prose_after = "\n".join(l for l in after.splitlines() if not l.startswith("|"))
w = lambda s: Counter(re.findall(r"[A-Za-z0-9]+", s.lower()))
b, pa, ta = w(before), w(prose_after), w("\n".join(tbl_lines))
removed = b - pa                     # words that left the prose
unexplained = removed - ta            # ... and are not in any table either
tot = sum(removed.values())
print(f"words removed from prose: {tot}; not found in tables: {sum(unexplained.values())}")
print("  top unexplained:", unexplained.most_common(25))
