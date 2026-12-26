"""rule_links.py -- links from any page to the rules in entities/corruption-and-mutation/. Used by write_page() in page_io.py.

Linked are the tables a text names ("Table 12-3: Minor Mutations", "Table 8-8: Malignancies") and the words "Minor Mutation" and
"Major Mutation", which only Dark Heresy (1st ed.) uses. The first mention in a paragraph is enough.
"""
import re

TO = "../corruption-and-mutation/"
TABLES = [(r"Table 12[–-] ?3:? ?(?:Minor Mutations?)?", "mutations.md#minor-mutations-dh1"), (r"Table 12[–-] ?4:? ?(?:Major Mutations?)?", "mutations.md#major-mutations-dh1"),
          (r"Table 14[–-] ?3: ?Mutations?", "mutations.md#mutations-rt"), (r"Table 8[–-]16: ?Mutations?", "mutations.md#mutations-dh2"),
          (r"Table 8[–-]8: ?Malignancies", "malignancies.md#malignancies-dh1"), (r"Table 10[–-]8: ?Malignancies", "malignancies.md#malignancies-rt"),
          (r"Table 9[–-]9: ?Malignancies", "malignancies.md#malignancies-ow"), (r"Table 8[–-]15: ?Malignancies", "malignancies.md#malignancies-dh2")]
WORDS = [(r"Minor Mutations?(?! Table)", "mutations.md#minor-mutations-dh1"), (r"Major Mutations?(?! Table)", "mutations.md#major-mutations-dh1"),
         (r"Minor or Major Mutations", "mutations.md#dh1"), (r"random mutation(?= \(see page 33[45] of)", "mutations.md#dh1"), (r"either of the lists in Dark Heresy", "mutations.md#dh1")]


def add(text, folder):
    if folder == "corruption-and-mutation" or not re.search(r"(?i)mutation|malignanc|lists in Dark Heresy", text):
        return text
    front = re.match(r"---\n.*?\n---\n", text, re.S)
    head, body = (front[0], text[front.end():]) if front else ("", text)
    dh1 = re.search(r"(?m)^lines: \[.*\bdh1\b", head)
    out = []
    for line in body.split("\n"):
        if not line.startswith(("#", "_Source")):
            for rx, to in TABLES + ([(WORDS[2])] + WORDS[:2] + WORDS[3:] if dh1 else []):
                if to in line:
                    continue
                # not inside a link that is there already
                parts = re.split(r"(\[[^\]]*\]\([^)]*\))", line)
                for n in range(0, len(parts), 2):
                    parts[n], hit = re.subn(rf"(?<![\w-]){rx}(?!\w)", lambda m: f"[{m[0].rstrip()}]({TO}{to})" + m[0][len(m[0].rstrip()):], parts[n], count=1)
                    if hit:
                        break
                line = "".join(parts)
        out.append(line)
    return head + "\n".join(out)
