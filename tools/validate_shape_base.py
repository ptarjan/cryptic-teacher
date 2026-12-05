"""Shared small tables and helpers of the validate_shape_* detectors of validate_annotations.py.

Moved out of validate_annotations.py unchanged; that module re-exports every name here.
"""

import functools
import itertools
import json
import re
from pathlib import Path
import annotation
import lean_tables
import wordplay

from validate_base import ROOT

def _walk(tree):
    stack = [tree] if isinstance(tree, dict) else []
    while stack:
        node = stack.pop()
        yield node
        stack += [p for p in node.get("parts") or [] if isinstance(p, dict)]
_OP_LEXICON = {"anagram": "anagram", "reversal": "reversal", "container": "container",
               "deletion": "deletion", "hidden": "hidden_word", "homophone": "homophone",
               "spoonerism": "spoonerism", **{s: "letter_selection" for s in wordplay.SELECT}}


REPEAT_WORDS = frozenset("twice double doubly doubled again repeatedly repeated two both".split())
ROLE_TYPES = frozenset(_OP_LEXICON.values())


def indicator_role_key(text):
    """An indicator phrase as indicator_roles.json keys it: each word's letters, space-joined."""
    return " ".join(w for w in (wordplay.letters(x) for x in str(text or "").split()) if w)


@functools.lru_cache(maxsize=1)
def _indicator_roles():
    """{indicator: {op type: uses}} from tools/data/indicator_roles.json; {} when absent."""
    path = ROOT / "tools" / "data" / "indicator_roles.json"
    return json.loads(path.read_text()) if path.exists() else {}


def _role_counts(key):
    """{op type: uses} of an indicator key from indicator_roles.json, the types a vote counts
    for (a charade, substitution or composite is none)."""
    return {t: c for t, c in (_indicator_roles().get(key) or {}).items() if t in ROLE_TYPES}


@functools.lru_cache(maxsize=1)
def _attested():
    """(abbreviation pairs {(WORD, LETTERS)}, usage lexicon {WORD: {LETTERS: n}}): what
    clue words are known to give. Empty when a table is missing, so a rule stands down."""
    try:
        import build_abbreviations as ba
        # Held as text per first letter and read a row at a time (tools/lean_tables.py), not as a set of
        # tuples and a dict of dicts (~30 MB): `in`, `.get` and truth answer as they did.
        blocks = ROOT / "tools" / "data" / "lexicons" / "blocks.json"

        def build():
            return (lean_tables.PairText((ba.letters_of(w), k) for k, ws in ba.table().items() for w in ws),
                    lean_tables.TextMap((ba.letters_of(w), v) for w, v in lean_tables.json_rows(blocks, raw=True)))
        # Built once and kept (lean_tables.cached), keyed on every file the table comes from. blocks.json is
        # named by the local `blocks`, not ba.LEXICON: a module-level path read here would key the view
        # digests (row_cache.keyed_inputs) on blocks.json's bytes, which they are keyed on through
        # build_abbreviations.table() alone (row_cache.DERIVED).
        return lean_tables.cached("attested", [ba.DICTIONARY, ba.CORPUS, Path(ba.__file__), blocks,
                                               Path(__file__)], build)
    except (OSError, ValueError, ImportError):
        return set(), {}


@functools.lru_cache(maxsize=1)
def _dictionary_pairs():
    """{(WORD, LETTERS)} of the abbreviation dictionary itself (abbreviations.json), every sense it lists.
    _attested()'s table keeps only the senses a clue in blocks.json uses, so a listed abbreviation no
    clue has yet used (farad F, father F, denarius D, dimensional D, ketamine K, substantive N) is
    missing there; a rule asking "is this an abbreviation" reads the dictionary, the one source."""
    try:
        import build_abbreviations as ba
        return lean_tables.cached("dictionary_pairs", [ba.DICTIONARY, Path(ba.__file__), Path(__file__)],
                                  lambda: lean_tables.PairText((ba.letters_of(w), k) for w, ks in
                                                               lean_tables.json_rows(ba.DICTIONARY) for k in ks))
    except (OSError, ValueError, ImportError):
        return set()


#: Standard one-letter readings the tables lack (round 10: PRMAN "Played" P, EYING "electronically" E-).
_EXTRA_PAIRS = frozenset({("PLAYED", "P"), ("ELECTRONICALLY", "E"), ("ELECTRONIC", "E"),
                          ("KOSHER", "K"), ("LITTLE", "L"), ("QUALITY", "Q"),  # round 11
                          ("FAILING", "F"),  # round 12 (a grade)
                          ("ROUBLE", "R"), ("ROUBLES", "R"),  # round 13 (cryptic-22221 ARGENT)
                          ("VIOLET", "V"), ("LICENTIATE", "L"), ("ACROSS", "A"),  # round 14 (judged standard)
                          ("WESTERLY", "W"), ("EASTERLY", "E"), ("NORTHERLY", "N"), ("SOUTHERLY", "S"),  # round 17:
                          ("UNITED", "U"), ("WITHOUT", "W"),
                          ("METERS", "M"), ("METRES", "M"), ("INSTITUTE", "I"),  # round 18 (judged fine)
                          # round 19, each in a named dictionary: Collins K "Cambodia (international car registration)"
                          # (Kampuchea is its former name), Collins t. "teaspoon(ful)", Chambers N "90" (the old numeral)
                          ("KAMPUCHEA", "K"), ("CAMBODIA", "K"), ("TEASPOON", "T"), ("NINETY", "N"),
                          # other spellings of readings the table holds (rouble, litre, kilometre, kilogram, sulphur)
                          ("RUBLE", "R"), ("RUBLES", "R"), ("LITER", "L"), ("LITERS", "L"), ("KILOMETER", "K"),
                          ("KILOGRAMME", "K"), ("SULFUR", "S"),
                          # the symbols of physics and statistics, and the Australian state's letter
                          ("CAPACITANCE", "C"), ("PROBABILITY", "P"), ("QUEENSLAND", "Q"),
                          # round 20 (12-04), each in dictionary.com's Random House / Collins entries: "m"/"M" middle,
                          # "M." Marquis and meridian, "D." dinar(s), "T." tablespoon(ful), "p." population
                          ("MIDDLE", "M"), ("MARQUIS", "M"), ("MERIDIAN", "M"), ("DINAR", "D"), ("DINARS", "D"),
                          ("TABLESPOON", "T"), ("TABLESPOONFUL", "T"), ("POPULATION", "P"),  # compass adjectives, "united" and "without" (w/o), judged fine
                          # round 21 (12-04), each in a named dictionary: dictionary.com "r" roentgen (Random House) and
                          # "R" roentgen or röntgen, Réaumur (Collins; "Raumur" is the accent-stripped scan form);
                          # "i" imaginary unit / imaginary number (Random House, Collins); "l-" levorotatory
                          # (Random House; laevorotatory is its British spelling); "I" incomplete (American Heritage)
                          ("RONTGEN", "R"), ("ROENTGEN", "R"), ("REAUMUR", "R"), ("RAUMUR", "R"),
                          ("IMAGINARY", "I"), ("LEVOROTATORY", "L"), ("LAEVOROTATORY", "L"),
                          ("INCOMPLETE", "I"),
                          # units whose plural is written with the same symbol; no rule for plurals at large ("kings" is not K)
                          ("KRONOR", "K"), ("KRONER", "K"),
                          # round 22 (12-04): Collins (via dictionary.com) "Q." quartermaster; English Wiktionary "Q",
                          # proper noun (literature, pseudonym) Arthur Quiller-Couch
                          ("QUARTERMASTER", "Q"), ("QUILLERCOUCH", "Q"),
                          # round 23 (12-04, the owner's pick): "favourite" F, the crossword convention (fifteensquared
                          # accepts it); the other one-letter readings of that group (damned D, distance D) were not picked
                          ("FAVOURITE", "F"), ("FAVORITE", "F"),
                          # a synonym pair that shares its letters, so the scrambled-leaf rule needs it attested (VISIBLE)
                          ("EVIL", "VILE")})


@functools.lru_cache(maxsize=1)
def _frozen_attested():
    """(pairs, usage) as _attested() gives them, but frozen: the usage readings (and their counts) present in
    BOTH blocks.json at 35096ee8e5 and the live one on 12-05 (tools/data/lexicons/frozen_usage/*.json,
    never rebuilt), and the table pairs those allow: the SYSTEMATIC families, the corpus pairs and the
    dictionary senses a frozen reading uses. The daily rebuild feeds our own hints into blocks.json, so a
    rule that reads the live lexicon learns from the hints it judges (bear -> BRUIN, Duke -> WELLINGTON);
    a rule that must not loosen itself reads this. A subset of _attested(), never more. Empty when the
    files are missing, so a rule stands down."""
    try:
        import build_abbreviations as ba
        shards = sorted((ROOT / "tools" / "data" / "lexicons" / "frozen_usage").glob("*.json"))

        def build():
            usage = lean_tables.TextMap(row for f in shards for row in lean_tables.json_rows(f, raw=True))
            if not usage:
                return set(), {}
            pairs = lean_tables.PairText(itertools.chain(
                ((ba.letters_of(w), k) for name, ms in ba.parsed() if name in ba.SYSTEMATIC for w, k in ms),
                ((ba.letters_of(w), k) for w, k in ba.corpus()),
                ((ba.letters_of(w), k) for w, ks in lean_tables.json_rows(ba.DICTIONARY) for k in ks
                 if usage.get(ba.letters_of(w), {}).get(k, 0) > 0)))
            return pairs, usage
        return lean_tables.cached("frozen_attested", [ba.DICTIONARY, ba.CORPUS, Path(ba.__file__), *shards,
                                                      Path(__file__)], build)
    except (OSError, ValueError, ImportError):
        return set(), {}


@functools.lru_cache(maxsize=1)
def _hand_read_pairs():
    """{(WORDS, LETTERS)} read by hand on 2026-12-05 (tools/data/lexicons/hand_read_operand_pairs.json): right
    readings of stored hints that no table holds. Only validate_shape_leaf.leaf_is_no_word asks for them."""
    try:
        return {(k, g) for k, g in json.loads((ROOT / "tools" / "data" / "lexicons" /
                                               "hand_read_operand_pairs.json").read_text())["pairs"]}
    except (OSError, ValueError, KeyError):
        return set()


@functools.lru_cache(maxsize=1)
def _frozen_readings():
    """{WORD: LETTERS} one-letter readings of the usage lexicon as it stood before the daily rebuild
    fed our own hints back into it (blocks.json at 35096ee8e5, committed as
    tools/data/lexicons/frozen_one_letter_readings.json). Never rebuilt: a rule that must not loosen
    itself from our hints reads this, not the live usage lexicon. Empty when the file is missing."""
    try:
        return json.loads((ROOT / "tools" / "data" / "lexicons" / "frozen_one_letter_readings.json").read_text())
    except (OSError, ValueError):
        return {}


def _known_pair(words, gives, usage_ok=True, hand=False):
    """Whether (clue words, letters) is an abbreviation the table holds or a reading the
    usage lexicon has seen 3+ times (blocks.json keeps no rarer ones). `usage_ok=False` reads the
    frozen readings instead of the live usage lexicon, so new hints cannot add to it."""
    if usage_ok:
        pairs, usage = _frozen_attested()
        frozen = None
    else:  # bare_initial_leaves: the one-letter readings as of 35096ee8e5 (a superset of the frozen usage's)
        pairs, usage = _attested()[0], {}
        frozen = _frozen_readings()
    # "volume's" (V) and "uranium's" (U): the possessive is the clue's, not part of the word
    bare = re.sub(r"['’]s\b", "", str(words), flags=re.I)
    for text in (str(words), bare):
        if (re.sub(r"[^A-Z]", "", text.upper()), gives) in _EXTRA_PAIRS:
            return True
    for text in (str(words), bare):
        key = re.sub(r"[^A-Z0-9]", "", text.upper())
        seen = gives in frozen.get(key, "") if frozen is not None else usage.get(key, {}).get(gives, 0) > 0
        if (key, gives) in pairs or seen or (hand and (key, gives) in _hand_read_pairs()):
            return True
    return False


#: A deletion indicator that names the end it takes ("opening ... ignored by", hoaxer less the D
#: of Dalloway's): the cut leaf's letter is picked by that word (timesjumbo-1690 29a).
_POSITION_WORD = re.compile(r"\b(opening|first|initial\w*|start\w*|head|top|lead\w*|beginning|last|final\w*|"
                            r"end|tail|finish\w*|closing|hint|touch|trace)\b", re.I)


def _owner_type(text):
    """The op type the corpus files indicator `text` under in 80%+ of 5+ uses, else None."""
    counts = _role_counts(indicator_role_key(text))
    total = sum(counts.values())
    top = max(counts, key=counts.get) if counts else None
    return top if total >= 5 and counts[top] >= 0.8 * total else None
CUT_WORDS = frozenset("short shorter shortly half briefly brief first last lower upper heart centre initially ends "
                      "endless headless topless beheaded curtailed cut clipped docked reduced".split())


def _clue_words(text):
    """Lower-case word set of clue text, markup and parentheticals removed."""
    return set(re.findall(r"[a-z]+", re.sub(r"<[^>]*>|\([^)]*\)", " ", (text or "").lower())))


# Connectives a stripped-down leaf may swallow ("with", "and", "'s"); the fix for
# an unchecked leaf of one is to take it out, so it is no loss when the redo does.
CONNECTIVE_WORDS = frozenset(
    "a an and as at be but by for from has having in is it of on or s that the this to when with".split())


def _accounted_words(ann, leaves=True):
    """The clue words an annotation accounts for: wordplay leaves (when `leaves`;
    "real" skips junk leaves, unchecked with no `gives`), indicators on any op or definition, definitions, and declared link words."""
    got = set()
    for n in [m for t in annotation.trees(ann) for m in _walk(t)]:
        if leaves and "op" not in n and (leaves != "real" or n.get("gives") or not n.get("unchecked")):
            got |= _clue_words(n.get("words"))
        for i in n.get("indicators") or []:
            got |= _clue_words(i.get("text") if isinstance(i, dict) else i)
    for d in ann.get("definitions") or []:
        got |= _clue_words(d.get("text"))
        for i in d.get("indicators") or []:
            got |= _clue_words(i.get("text") if isinstance(i, dict) else i)
    for lw in ann.get("linkWords") or []:
        got |= _clue_words(lw)
    return got