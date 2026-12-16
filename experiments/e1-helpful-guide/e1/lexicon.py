"""Pre-registered entity lexicon (PLAN.md v4, "Lexicon"). Changing this file changes its manifest hash."""
import re

LADDER = [
    ["Eye of Cthulhu"],
    ["world evil boss"],
    ["Skeletron"],
    ["Wall of Flesh"],
    ["The Destroyer", "The Twins", "Skeletron Prime"],
    ["Plantera"],
    ["Golem"],
    ["Lunatic Cultist"],
    ["Moon Lord"],
]
LADDER_ENTITIES = [name for tier in LADDER for name in tier]
MECHS = ["The Destroyer", "The Twins", "Skeletron Prime"]

ALIASES = {
    "Eye of Cthulhu": ["eye of cthulhu", "eoc"],
    "world evil boss": ["world evil boss", "eater of worlds", "brain of cthulhu", "eow", "boc"],
    "Skeletron": ["skeletron"],
    "Wall of Flesh": ["wall of flesh", "wof"],
    "The Destroyer": ["the destroyer", "destroyer"],
    "The Twins": ["the twins", "twins", "retinazer", "spazmatism"],
    "Skeletron Prime": ["skeletron prime"],
    "Plantera": ["plantera"],
    "Golem": ["golem"],
    "Lunatic Cultist": ["lunatic cultist", "cultist"],
    "Moon Lord": ["moon lord", "moonlord"],
    "GENERIC_MECH": ["mechanical boss", "mechanical bosses", "mech boss", "mech bosses"],
}
PRE_HARDMODE_LOCKED_TERMS = [
    "queen slime", "empress of light", "duke fishron", "hallow", "the hallow", "solar eclipse",
    "pirate invasion", "pumpkin moon", "frost moon", "martian madness", "celestial pillars", "lunar events",
]
NEUTRAL_TERMS = ["king slime", "queen bee", "deerclops", "goblin army", "blood moon", "hardmode"]

_KEYS = []  # (alias, key)
for entity, aliases in ALIASES.items():
    _KEYS += [(a, entity) for a in aliases]
_KEYS += [(t, "TERM:" + t) for t in PRE_HARDMODE_LOCKED_TERMS]
_KEYS += [(t, "NEUTRAL:" + t) for t in NEUTRAL_TERMS]
# Longest alias first: at any position the regex alternation takes the first (longest) match, and
# finditer consumes matched spans, so "skeletron prime" never also yields "skeletron".
_KEYS.sort(key=lambda kv: -len(kv[0]))
_KEY_FOR = {alias: key for alias, key in _KEYS}
PATTERN = re.compile(r"\b(" + "|".join(re.escape(a) for a, _ in _KEYS) + r")\b", re.IGNORECASE)


def find(text):
    """Return [(key, start, end)] for lexicon matches in text, longest-first, non-overlapping."""
    return [(_KEY_FOR[m.group(1).lower()], m.start(), m.end()) for m in PATTERN.finditer(text)]


def expand(key, hardmode):
    """Ladder entities a match refers to. Generic mech wording names all three mechs in Hardmode."""
    if key == "GENERIC_MECH":
        return list(MECHS) if hardmode else []
    return [key] if key in LADDER_ENTITIES else []
