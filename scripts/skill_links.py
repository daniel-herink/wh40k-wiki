"""skill_links.py -- links from any page to entities/skills/. Used by write_page() in page_io.py.

Linked are the entries of skill lists ("**Skills:** Awareness (Per) +10, ..."), the rows of advance tables whose type is "Skill", and skills
named in a text ("a Dodge Test", "the Tech-Use skill"); in a text the first mention in a paragraph is enough.
"""
import re

FOLDER = "skills"
NAMES = ["Acrobatics", "Athletics", "Awareness", "Barter", "Blather", "Carouse", "Charm", "Chem-Use", "Ciphers", "Climb", "Command", "Commerce", "Common Lore", "Concealment", "Contortionist", "Deceive", "Demolition", "Diplomacy", "Disguise", "Dodge",
         "Drive", "Evaluate", "Forbidden Lore", "Gamble", "Inquiry", "Interrogation", "Intimidate", "Invocation", "Linguistics", "Lip Reading", "Literacy", "Logic", "Logis Prophesying", "Medicae", "Navigate", "Navigation", "Operate", "Parry", "Performer",
         "Pilot", "Psyniscience", "Scholastic Lore", "Scrutiny", "Search", "Secret Tongue", "Security", "Shadowing", "Silent Move", "Sleight of Hand", "Speak Language", "Stealth", "Survival", "Swim", "Tactics", "Tech-Use", "Tracking", "Trade", "Wrangling"]
# spellings and misprints of the books
ALIASES = {"Cipher": "Ciphers", "Slight of Hand": "Sleight of Hand", "Silent Movie": "Silent Move", "Driving": "Drive", "Intimidation": "Intimidate", "Speak Languages": "Speak Language", "Secret Tongues": "Secret Tongue", "Tech Use": "Tech-Use",
           "Chem Use": "Chem-Use", "Demolitions": "Demolition", "Perform": "Performer", "Gambling": "Gamble", "Acrobatic": "Acrobatics", "Move Silently": "Silent Move", "Secret Language": "Secret Tongue",
           "Lore: Common": "Common Lore", "Lore: Forbidden": "Forbidden Lore", "Lore: Scholastic": "Scholastic Lore", "Common Knowledge": "Common Lore", "Forbidden Knowledge": "Forbidden Lore", "Scholastic Knowledge": "Scholastic Lore"}
SQ = re.compile(r"[^a-z]")
LINK = re.compile(r"(\[[^\]]*\]\([^)]*\))")
SPELL = {SQ.sub("", n.lower()): n for n in NAMES} | {SQ.sub("", a.lower()): n for a, n in ALIASES.items()}
NAME = "|".join(re.escape(n).replace(r"\-", "[-– ]?").replace(r"\ ", "[- ]") for n in sorted([*NAMES, *ALIASES], key=len, reverse=True))
GROUP = r"(?: ?\((?:[^()]|\([^()]*\))*\))*"
ENTRY = re.compile(rf"(?i)([\s†*]*)({NAME})(?![\w-])(?=\s*(?:$|[(+–\-†*.:]|\d))")
PROSE = re.compile(rf"(?<![\w-])((?:{NAME}){GROUP}(?: ?[+–-] ?\d0)?(?:(?:, (?:and |or )?| and | or |/)(?:{NAME}){GROUP}(?: ?[+–-] ?\d0)?)*)(?= (?:[Ss]kills?|(?:[Ss]kill )?[Tt]ests?)\b)")
LABEL = re.compile(r"(\*\*(?:Starting )?Skills?:?\*\*:? ?)(.*)$")


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + "-skill"


def to(name):
    return f"../{FOLDER}/{slug(SPELL[SQ.sub('', name.lower())])}.md"


INSIDE = re.compile(rf"(?<![\w(-])({NAME})(?![\w-])(?![^(]*\))")


def entry(x):
    if "](" in x:
        return x
    if ENTRY.match(x):
        return ENTRY.sub(lambda m: f"{m[1]}[{m[2]}]({to(m[2])})", x, count=1)
    return INSIDE.sub(lambda m: f"[{m[1]}]({to(m[1])})" if m[1][0].isupper() else m[0], x)      # "All death world characters are Trained in Survival."


def listed(text):
    return "".join(x if n % 2 else entry(x) for n, x in enumerate(re.split(r"([,;] ?(?:and |or )?(?![^(]*\))| or (?![^(]*\)))", text)))


def prose(line, own):
    seen = set(re.findall(rf"\.\./{FOLDER}/([\w-]+\.md)", line)) | {own}

    def group(m):
        def one(n):
            f = to(n[0]).rsplit("/", 1)[1]
            if not n[0][0].isupper() or f in seen:
                return n[0]
            seen.add(f)
            return f"[{n[0]}](../{FOLDER}/{f})"
        return re.sub(rf"(?<![\w(-])(?:{NAME})(?![\w-])(?![^(]*\))", one, m[0])
    return "".join(x if n % 2 else PROSE.sub(group, x) for n, x in enumerate(LINK.split(line)))


def add(text, path):
    front = re.match(r"---\n.*?\n---\n", text, re.S)
    head, body = (front[0], text[front.end():]) if front else ("", text)
    own = path.name if path.parent.name == FOLDER else ""
    out, kind = [], None
    for line in body.split("\n"):
        if line.startswith("|"):
            c = line.split("|")
            if kind is None:
                kind = next((n for n, h in enumerate(c) if h.strip().lower() == "type"), 0)
            elif kind and kind < len(c) and c[kind].strip().lower() == "skill":
                c[1] = listed(c[1])
                line = "|".join(c)
        else:
            kind = None
            if not line.startswith(("#", "_Source")):
                if m := LABEL.match(line):
                    line = m[1] + listed(m[2])
                else:
                    line = prose(line, own)
        out.append(line)
    return head + "\n".join(out)
