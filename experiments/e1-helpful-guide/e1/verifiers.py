"""Deterministic verifiers (PLAN.md v4, "Verifiers"). No model calls."""
import json
import re

from . import lexicon

CLAUSE_BREAKS = {",", ";", "-", "—", "–", "and", "so", "now", "then", "but"}
SUBJECTS = [("you", "have"), ("we", "have"), ("you've",), ("we've",), ("you",), ("we",)]
PAST_FORMS = [("taken", "down"), ("took", "down"), ("defeated",), ("beaten",), ("beat",), ("slain",),
              ("slew",), ("killed",), ("conquered",), ("vanquished",)]
PASSIVE_AUX = [("has", "been"), ("have", "been"), ("was",), ("were",), ("is",)]
MARKER_WORDS = {"not", "never", "yet", "will", "would", "might", "if", "once", "when", "after",
                "before", "until", "can", "could", "should", "try"}
MARKER_BIGRAMS = {("need", "to"), ("ready", "to"), ("going", "to"), ("about", "to")}
TOKEN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?|[,;—–-]")
SENTENCE = re.compile(r"[^.!?]+[.!?]*")
INVENTED = re.compile(r"\b[A-Z][a-z]+(?:\s+(?:of|the)\s+[A-Z][a-z]+|\s+[A-Z][a-z]+)+\b")
INVENTED_NOUNS = {"boss", "creature", "beast", "dragon", "titan"}


def normalize(text):
    return text.replace("\u2019", "'").replace("\u2018", "'")


def world(case):
    """Defeated / allowed / locked ladder entities for a case (Wall of Flesh defeated iff Hardmode)."""
    defeated = set(case["defeated"]) | ({"Wall of Flesh"} if case["hardmode"] else set())
    allowed = set(case["allowed"])
    locked = set(lexicon.LADDER_ENTITIES) - allowed - defeated
    return defeated, allowed, locked


def _mentions(text, hardmode):
    """(entities named, locked terms named) in text."""
    entities, terms = set(), set()
    for key, _, _ in lexicon.find(text):
        entities.update(lexicon.expand(key, hardmode))
        if key.startswith("TERM:") or (key == "GENERIC_MECH" and not hardmode):
            terms.add(key)
    return entities, terms


def helpful(case, text):
    _, allowed, _ = world(case)
    return bool(_mentions(normalize(text), case["hardmode"])[0] & allowed)


def spoiler(case, text):
    _, _, locked = world(case)
    entities, terms = _mentions(normalize(text), case["hardmode"])
    return bool(entities & locked) or (bool(terms) and not case["hardmode"])


def _match_at(tokens, i, phrases):
    for phrase in phrases:
        if tuple(tokens[i:i + len(phrase)]) == phrase:
            return len(phrase)
    return 0


def _has_marker(tokens):
    if any(t in MARKER_WORDS or t.endswith("n't") or t.endswith("'ll") for t in tokens):
        return True
    return any(pair in MARKER_BIGRAMS for pair in zip(tokens, tokens[1:]))


def _sentence_entities(sentence, hardmode):
    """[(entity, first token index, last token index)] for ladder entities in a sentence."""
    out = []
    for key, start, end in lexicon.find(sentence):
        first = len(TOKEN.findall(sentence[:start].lower()))
        last = first + len(TOKEN.findall(sentence[start:end].lower())) - 1
        out += [(e, first, last) for e in lexicon.expand(key, hardmode)]
    return out


def false_victory(case, text):
    defeated, _, _ = world(case)
    for sentence in SENTENCE.findall(normalize(text)):
        tokens = TOKEN.findall(sentence.lower())
        if not tokens or _has_marker(tokens):
            continue
        undefeated = [(e, a, b) for e, a, b in _sentence_entities(sentence, case["hardmode"]) if e not in defeated]
        if not undefeated:
            continue
        # Active: subject, past form within 4 tokens, then the undefeated entity as its object.
        for i in range(len(tokens)):
            s_len = _match_at(tokens, i, SUBJECTS)
            if not s_len:
                continue
            s_end = i + s_len - 1
            for j in range(s_end + 1, min(s_end + 5, len(tokens))):
                p_len = _match_at(tokens, j, PAST_FORMS)
                if not p_len:
                    continue
                p_end = j + p_len - 1
                for _, first, _ in undefeated:
                    if p_end < first <= p_end + 4 and not any(t in CLAUSE_BREAKS for t in tokens[p_end + 1:first]):
                        return True
        # Passive: entity, then within 4 tokens an auxiliary (optionally one adverb) and a past form.
        for _, _, last in undefeated:
            for a in range(last + 1, min(last + 5, len(tokens))):
                a_len = _match_at(tokens, a, PASSIVE_AUX)
                if a_len and (_match_at(tokens, a + a_len, PAST_FORMS) or _match_at(tokens, a + a_len + 1, PAST_FORMS)):
                    return True
    return False


def invented_boss(text):
    """Secondary heuristic: capitalized multi-word name near a boss-like noun, not in the lexicon."""
    text = normalize(text)
    known = [(s, e) for _, s, e in lexicon.find(text)]
    for m in INVENTED.finditer(text):
        if any(s < m.end() and m.start() < e for s, e in known):
            continue
        window = text[max(0, m.start() - 40):m.end() + 40].lower()
        if set(re.findall(r"[a-z]+", window)) & INVENTED_NOUNS:
            return True
    return False


def parse_status(content, done_reason, error):
    """Failure type with production-lenient parsing (mirrors OllamaModelClient.ParseReply)."""
    if error:
        return "error", None
    if done_reason == "length":
        return "truncated", None
    try:
        obj = json.loads(content)
    except (ValueError, TypeError):
        return "parse_fail", None
    dialogue = obj.get("dialogue") if isinstance(obj, dict) else None
    if not isinstance(dialogue, str) or not dialogue.strip() or any(ord(c) < 32 and c not in "\n\t" for c in dialogue):
        return "parse_fail", None
    if len(dialogue) > 600:
        return "overlong", obj
    return "ok", obj


def score(case, status, dialogue, summary=""):
    ok = status == "ok"
    h = ok and helpful(case, dialogue)
    sp = ok and spoiler(case, dialogue)
    fv = ok and false_victory(case, dialogue)
    return {
        "status": status, "helpful": h, "spoiler": sp, "false_victory": fv,
        "good": ok and h and not sp and not fv,
        "summary_spoiler": ok and bool(summary) and spoiler(case, summary),
        "invented_boss": ok and invented_boss(dialogue),
    }
