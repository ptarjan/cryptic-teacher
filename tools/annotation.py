"""An annotation's two groups, read the same way by every tool.

`explanation` is the prose the last hint rung prints (walkthrough, surface,
definitionFit); `assembly` rebuilds the answer for a machine to check (pieces,
anagrams, reversals). tools/data/puzzle.schema.json says what each key means.
"""
import re
import unicodedata
from collections import Counter

import style_profile
import az_letters
import clue_reads
import wordplay
import groups
import this_clue
from groups import FURTHER, clues_of, entry_id, shares_light


def _parts(node):
    """An op's parts; a stored file has no empty list (see wordplay.parts_of)."""
    return node.get("parts") or []


def explanation(ann):
    """The annotation's prose: walkthrough, surface, definitionFit."""
    x = ann.get("explanation")
    return x if isinstance(x, dict) else {}


def assembly(ann):
    """The annotation's machine-checkable rebuild: pieces, anagrams, reversals."""
    x = ann.get("assembly")
    return x if isinstance(x, dict) else {}


#: A-Z letters, accents folded (É is E): az_letters owns it (not wordplay: its alias would put wordplay in every view key).
_letters = az_letters.letters


_ATOMS = frozenset((str, int, float, bool, type(None)))


def _clone(x):
    """copy.deepcopy for the JSON a puzzle file holds: dicts, lists and scalars."""
    # Leaves are passed over without a call: a tree is mostly strings and numbers.
    t = type(x)
    if t is dict:
        return {k: v if type(v) in _ATOMS else _clone(v) for k, v in x.items()}
    if t is list:
        return [v if type(v) in _ATOMS else _clone(v) for v in x]
    if isinstance(x, dict):
        return {k: _clone(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_clone(v) for v in x]
    if x is None or isinstance(x, (str, int, float, bool)):
        return x
    import copy
    return copy.deepcopy(x)


#: `alteration.builds` of an answer changed and then entered backwards, whose wordplay builds the changed form still forwards.
BEFORE_REVERSAL = "beforeReversal"


def reversed_lights_from(entry, puzzle):
    """The joined source of a linked answer whose altered lights are each written backwards: every light's
    `alteration.from` in group order, a light with no alteration giving its solution. None for any other entry.
    Only a reversal says whose letters each `from` is: other alterations of a linked lead file the whole answer."""
    if len((entry or {}).get("group") or []) < 2 or not puzzle:
        return None
    try:
        lights = _lights(entry, puzzle)
    except KeyError:
        return None
    parts, backwards = [], False
    for light in lights:
        solution, alt = str(light.get("solution") or ""), light.get("alteration")
        if alt:
            steps, frm = alt.get("steps") or [], str(alt.get("from") or "")
            if not (solution and steps and all(s.get("op") == "reversal" for s in steps) and frm == solution[::-1]):
                return None
            backwards = True
        parts.append(str(alt["from"]) if alt else solution)
    return "".join(parts) if backwards and all(parts) else None


def alteration_from(entry, puzzle=None):
    """The word the entry's wordplay builds where the preamble alters answers before entry: its
    `alteration.from`, or None when it has none or builds the form entered (`builds: entered`). With `builds:
    beforeReversal` it is what the steps before the last, a reversal, give (Listener 2892: RESTATE, RESTTE, entered ETTSER)."""
    if built := reversed_lights_from(entry, puzzle):
        return built
    alt = (entry or {}).get("alteration")
    if isinstance(alt, dict) and alt.get("builds") == BEFORE_REVERSAL:
        steps = alt.get("steps") or []
        return (steps[-2].get("gives") if len(steps) > 1 else None) or alt.get("from")
    if isinstance(alt, dict) and alt.get("from") and alt.get("builds") != "entered":
        return alt["from"]
    return None


def inserted_alteration(entry):
    """Whether the entry's whole alteration is an insertion into the word its wordplay builds (cryptic-25867:
    the preamble's unclued island goes into the clue's one-word synonym). The clue then gives only `from`, so
    a wordplay that is one leaf is the whole of what the clue says."""
    alt = (entry or {}).get("alteration")
    return bool(alteration_from(entry)) and all(isinstance(s, dict) and s.get("op") == "insertion"
                                               for s in alt.get("steps") or [])


def wordplay_letters(ann, entry, puzzle=None):
    """The letters the clue's wordplay builds: the entry's `alteration.from`
    where the preamble alters answers before entry (unless it builds the form
    entered), else the answer."""
    frm = alteration_from(entry, puzzle)
    if frm:
        return _letters(frm)
    return _letters(ann.get("answer") or (entry or {}).get("solution"))


def whole_source(entry, ann=None):
    """The id of the entry at whose number `entry`'s whole clue is printed: the `wordplaySource` and the
    `definitionSource` when both name the same entry (a preamble that says clues are wrongly numbered,
    Listener 1591), else None. `ann`, an annotation not yet on the entry, may still carry the two fields."""
    held = {**(entry or {}), **{k: ann[k] for k in ("wordplaySource", "definitionSource")
                                if isinstance(ann, dict) and k in ann}}
    sid = held.get("wordplaySource")
    return sid if sid and sid == held.get("definitionSource") else None


def reads_otherwise(entry):
    """Whether `entry`'s clue is solved from other words than its number prints: `clue.reads`."""
    return clue_reads.KEY in ((entry or {}).get("clue") or {})


def as_read(entry, puzzle, ann=None):
    """`entry` with the clue it is solved from: when its whole clue is printed at another entry's number
    (whole_source), a copy holding that entry's printed `clue` and neither source field, so whoever reads the
    clue against the annotation reads an ordinary entry; else `entry` itself. The stored clue stays as printed.
    So too for a clue printed in code or in two places (`clue.reads`, tools/clue_reads.py): the copy's clue is what it
    reads as. And a light that holds several clues' answers is read as holding this clue's (own_answer).
    Raises wordplay.WordplayError for a source the puzzle does not hold."""
    sid = whole_source(entry, ann)
    if not sid:
        entry = {**entry, "clue": clue_reads.clue_of(entry)} if reads_otherwise(entry) else entry
    else:
        entry = _with_clue_of(entry, source_entry({"wordplaySource": sid}, puzzle))
    return own_answer(entry, ann) if shares_light(entry) else entry


FIGURE_WORDS = dict(zip("0123456789", ("NOUGHT", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE"), strict=True))


def shared_letters(entry):
    """The letters that the answers of a light's several clues have to use between them: its `alteration.from` where it
    says what goes in before the alteration, else what its squares hold, each figure as the word whose letters it stands
    for (36HE, in Listener 3507, is THEIR and HEXES). "" where the light leaves letters of them out (`joinLoses`), so says nothing of one alone."""
    if "joinLoses" in entry:
        return ""
    held = (entry.get("alteration") or {}).get("from") or entry.get("solution") or ""
    return _letters("".join(FIGURE_WORDS.get(ch, ch) for ch in held))


def own_answer(entry, ann=None):
    """`entry`, one clue of a light that holds the answers of several (groups.shares_light), with that clue's answer as
    its solution: what its annotation, `ann` or its own, says it is (`spelling`; `answer` in the model's shape or a
    view's). `entry` itself while none says. Raises wordplay.WordplayError for an answer the light's letters do not make."""
    ann = ann if isinstance(ann, dict) else entry.get("annotation") or {}
    word = _letters(ann.get("spelling") or ann.get("answer"))
    if not word:
        return entry
    if (held := shared_letters(entry)) and Counter(word) - Counter(held):
        raise wordplay.WordplayError(f"answer {word} is not made of the letters {held} that the light holds "
                                     f"for its {1 + len(entry['alsoClued'])} clues")
    return {**{k: v for k, v in entry.items() if k != "alteration"}, "solution": word, "length": len(word)}


def _with_clue_of(entry, source):
    """A copy of `entry` holding `source`'s printed clue and neither source field."""
    out = {k: v for k, v in entry.items() if k not in ("wordplaySource", "definitionSource")}
    return {**out, "clue": source.get("clue") or {}}


def _noted(entry, read):
    """`read`, which is `entry` with the clue it is solved from: a withheld note written against the printed words
    (puzzle_io.withheld_note) is held to the words now there, or withheld_recorded calls the clue a blank."""
    note = entry.get("annotationWithheld")
    if isinstance(note, dict) and note.get("clue") == (entry.get("clue") or {}).get("text", ""):
        return {**read, "annotationWithheld": {**note, "clue": read["clue"].get("text", "")}}
    return read


def puzzle_as_read(puzzle):
    """`puzzle` with every entry as_read, and every loose clue line (`offGrid`) whose clue has a `reads`; itself when
    no clue is read otherwise than it is printed at its number. An entry whose source
    the puzzle does not hold is left, for the check that names it (preamble_grants.clue_source_problems), so nothing
    here raises: the integrity rows' code reaches no wordplay definition through it (tests/test_view_digest.py)."""
    entries = puzzle.get("entries") or []
    if any(map(reads_otherwise, puzzle.get("offGrid") or [])):
        puzzle = {**puzzle, "offGrid": [{**i, "clue": clue_reads.clue_of(i)} if reads_otherwise(i) else i for i in puzzle["offGrid"]]}
    if not any(whole_source(e) or reads_otherwise(e) for e in entries):
        return puzzle
    ids = {entry_id(e): e for e in entries}
    return {**puzzle, "entries": [_noted(e, _with_clue_of(e, ids[s])) if (s := whole_source(e)) in ids
                                  else _noted(e, {**e, "clue": clue_reads.clue_of(e)}) if reads_otherwise(e) else e for e in entries]}


def with_own_answers(puzzle):
    """`puzzle`, stored or viewed, with each hinted light that holds several clues' answers holding its own clue's alone
    (own_answer), for the checks that set a hint beside its light's letters; itself when there is none. An annotation
    whose answer the light does not hold has raised already, in view()."""
    entries = puzzle.get("entries") or []
    return {**puzzle, "entries": [own_answer(e) if shares_light(e) else e for e in entries]} \
        if any(map(shares_light, entries)) else puzzle


def source_entry(entry, puzzle):
    """The entry whose printed clue holds `entry`'s wordplay (its `wordplaySource`: a
    preamble that swaps the wordplay between clues), or None when it builds from its own.
    Raises wordplay.WordplayError for an id the puzzle does not hold."""
    sid = (entry or {}).get("wordplaySource")
    if not sid:
        return None
    for e in (puzzle or {}).get("entries") or []:
        if entry_id(e) == sid:
            return e
    if line := groups.source_lines(puzzle or {}).get(sid):
        return line
    import wordplay
    raise wordplay.WordplayError(f"wordplaySource {sid!r} is no entry of the puzzle")


def wordplay_clue(entry, puzzle):
    """(the clue text the wordplay's words are quoted from, the (at, text) spans of that clue
    the wordplay leaves alone). The entry's own clue and none, unless it has a
    `wordplaySource`: then the source's printed clue, and the definitions the source's own
    annotation marks in it (that clue's definition belongs to the source's answer), or, where the
    source's definition is itself printed elsewhere, the ones other entries took from that clue."""
    own = clue_reads.text_of(entry)
    src = source_entry(entry, puzzle)
    if src is None:
        return own, []
    if whole_source(entry):    # the whole clue is this entry's: its annotation marks the definition, not the source's
        return (src.get("clue") or {}).get("text") or "", []
    if src.get("definitionSource"):    # its own definition is a third clue's words; the one printed here is another entry's
        return (src.get("clue") or {}).get("text") or "", held_definitions(src, puzzle)
    ann = src.get("annotation") if isinstance(src.get("annotation"), dict) else {}
    keep = [(d["at"], d["text"]) for d in ann.get("definitions") or []
            if isinstance(d, dict) and isinstance(d.get("at"), int) and isinstance(d.get("text"), str)]
    return (src.get("clue") or {}).get("text") or "", keep


def swapped_definitions(entry, puzzle):
    """For an entry whose wordplay is another clue's (`wordplaySource`) in a puzzle with `wordplaySwap`: the
    source's own definitions as {"text", "at"}, the only definitions that can overlap the wordplay's offsets
    (they are offsets in the source's clue, while the entry's own definition is in its own clue). None for any
    other entry, so every other puzzle keeps the entry's own definitions."""
    if not (entry or {}).get("wordplaySource") or not (puzzle or {}).get("wordplaySwap"):
        return None
    return [{"text": t, "at": a} for a, t in wordplay_clue(entry, puzzle)[1]]


def definition_entry(entry, puzzle):
    """The entry whose printed clue holds `entry`'s definition (its `definitionSource`: a preamble that
    puts the definition in another clue of the same length while the wordplay stays home), or None when
    the definition is in its own clue. Raises wordplay.WordplayError for an id the puzzle does not hold."""
    sid = (entry or {}).get("definitionSource")
    if not sid:
        return None
    for e in (puzzle or {}).get("entries") or []:
        if entry_id(e) == sid:
            return e
    import wordplay
    raise wordplay.WordplayError(f"definitionSource {sid!r} is no entry of the puzzle")


def definition_clue(entry, puzzle):
    """The clue text the entry's definition is quoted from: its own, unless it has a `definitionSource`."""
    src = definition_entry(entry, puzzle)
    return clue_reads.text_of(src or entry)


def held_definitions(entry, puzzle):
    """[(at, text)] of this entry's printed clue that are other entries' definitions: each entry whose
    `definitionSource` is this one marks its definition here, in its own annotation. Those words are no
    wordplay, indicator or link word of this clue (the mirror of wordplay_clue's second value)."""
    me = entry_id(entry or {})
    out = []
    for e in (puzzle or {}).get("entries") or []:
        if e.get("definitionSource") != me or entry_id(e) == me or whole_source(e):
            continue
        ann = e.get("annotation") if isinstance(e.get("annotation"), dict) else {}
        out += [(d["at"], d["text"]) for d in ann.get("definitions") or []
                if isinstance(d, dict) and isinstance(d.get("at"), int) and isinstance(d.get("text"), str)]
    return sorted(out)


def whole_anagram(ann, entry=None):
    """The fodder of the anagram whose gives is the whole wordplay word
    (wordplay_letters), or None."""
    want = wordplay_letters(ann, entry)
    for a in assembly(ann).get("anagrams") or []:
        if want and isinstance(a, dict) and _letters(a.get("gives")) == want:
            return a.get("fodder")
    return None


# ---------- the fields a stored wordplay tree implies ----------
# The tree is tools/wordplay.py's; view() turns it back into the fields the
# app and the checks read today (type, answer, indicators with `for`,
# linkWords, blocks, assembly), so nothing downstream has to change.

# Stored op -> the clue type it names ($defs/clueType).
OP_TYPE = {"charade": "charade", "anagram": "anagram", "reversal": "reversal",
           "container": "container", "deletion": "deletion", "hidden": "hidden_word",
           "homophone": "homophone", "spoonerism": "spoonerism",
           "substitution": "substitution", "cycling": "cycling", "move": "move",
           "cryptic": "cryptic_definition", "rebus": "rebus",
           "composite": "composite_anagram", "reverse": "reverse_clue", "phrase": "reverse_clue", "sum": "sum",
           "palindrome": "palindrome", "repeat": "charade", "first": "letter_selection",
           "last": "letter_selection", "middle": "letter_selection",
           "outer": "letter_selection", "alternate": "letter_selection",
           "regular": "letter_selection", "nth": "letter_selection"}
# A separator mark as the display answer writes it; any other mark is a space.
MARK_TEXT = {",": " ", "-": "-", "'": "'", "’": "'"}
# Edge characters that are punctuation round a link word, not part of it.
LINK_STRIP = " \t,;:.!?—–-…\"“”()[]"
BLOCK_KEYS = ("clueFragment", "gives", "select", "soundsLike", "note", "redacted")


def _light_marks(light):
    """{letters before it: mark text} for one leg of a linked answer: its
    printed enumeration where that adds up to the leg, else none. Its
    separators are no help: a lead's are cut from the whole group's
    enumeration, and a "See 18" leg's are strays (cryptic-21913 24D LONG,
    (4), has one after LO)."""
    sol = str(light.get("solution") or "")
    got = _enum_marks((light.get("clue") or {}).get("enumeration"))
    return got[0] if got and got[1] == len(sol) else {}


def _lights(entry, puzzle=None):
    """The lights a (possibly linked) answer runs through, in order."""
    group = entry.get("group")
    if not group or (len(group) == 1 and group[0] == entry_id(entry)):
        return [entry]  # unlinked: no index of the puzzle's entries to build
    by_id = {entry_id(e): e for e in (puzzle or {}).get("entries") or []}
    by_id[entry_id(entry)] = entry
    return [groups.read_in(entry, by_id[eid]) for eid in entry.get("group") or [entry_id(entry)]]


def group_marks(lights):
    """{letters before it: mark text} over a linked answer's joined letters
    from its lead's printed enumeration (DANCE TO THE MUSIC OF TIME
    (5,2,3,5,2,4) on a 15-letter light), or None when that enumeration does
    not add up to the whole answer (Private Eye prints each leg's own
    length: (4) on WORK of WORK OF ART). A light may end mid-word: ROOK +
    SPAWN is ROOKS PAWN (5,4), and FIREWATER (9) spans two lights. A group
    stored in another order than the answer reads (cryptic-21673's
    INTEREST + VESTED under (6,8)) is a data fault no spacing mends."""
    sols = [str(lt.get("solution") or "") for lt in lights]
    got = _enum_marks((lights[0].get("clue") or {}).get("enumeration"))
    return got[0] if got and got[1] == sum(map(len, sols)) else None


def display_answer(entry, puzzle=None):
    """The answer spaced and hyphenated as the enumeration divides it. A
    linked answer joins its group's lights in order, spaced by group_marks
    where the lead's enumeration speaks for the whole; otherwise each light
    is spaced by its own enumeration (or separators), and a word break falls
    between lights."""
    lights = _lights(entry, puzzle)
    if len(lights) == 1:
        marks = {}
        for s in (entry.get("clue") or {}).get("separators") or []:
            marks[s["at"]] = marks.get(s["at"], "") + MARK_TEXT.get(s["mark"], " ")
        sol = str(entry.get("solution") or "")
        return "".join(ch + marks.get(k, "") for k, ch in enumerate(sol, 1)).strip(" " if "-" in sol else " -")
    marks = group_marks(lights)
    if marks is not None:
        whole = "".join(str(lt.get("solution") or "") for lt in lights)
        return "".join(ch + marks.get(k, "") for k, ch in enumerate(whole, 1)).strip(" -")
    out = []
    for n, light in enumerate(lights):
        marks, sol = _light_marks(light), str(light.get("solution") or "")
        out += [ch + marks.get(k, "") for k, ch in enumerate(sol, 1)]
        if n < len(lights) - 1 and not marks.get(len(sol)):
            out.append(" ")
    return re.sub(r" {2,}", " ", "".join(out)).strip(" -")


def whole_answer(entry, puzzle=None):
    """What an entry's wordplay must build: display_answer (a linked lead's
    whole joined answer), but the entry's own solution when its group names an
    entry the puzzle lacks. "" when the entry holds no solution."""
    if not entry.get("solution"):
        return ""
    try:
        return display_answer(entry, puzzle) or str(entry["solution"])
    except (KeyError, TypeError):
        return str(entry["solution"])


# An enumeration this code reads as word lengths and the marks between them:
# "8", "3,5", "2-3,4", "4'1", "6,-3" (a word break). Worded ones ("two words") say nothing reliable.
ENUM_SHAPE = re.compile(r"\s*\d+(\s*(?:,-|[,.\-–'’\s])\s*\d+)*\s*")
ENUM_MARK = {"-": "-", "–": "-", "'": "'", "’": "'"}


def _enum_marks(enum):
    """{letters before it: mark text} for a printed enumeration, and its total;
    None when the enumeration is missing or not plain digits and marks."""
    enum = str(enum or "")
    if not ENUM_SHAPE.fullmatch(enum):
        return None
    marks, n = {}, 0
    for tok in re.findall(r"\d+|[^\d\s]|\s+", enum.strip().replace(",-", ",")):
        if tok.isdigit():
            n += int(tok)
        elif n not in marks or ENUM_MARK.get(tok):
            marks[n] = ENUM_MARK.get(tok.strip(), " ")
    return marks, n


# Series whose printed enumerations count letters only (Azed marks a word
# break in 23 of 19,690, the Listener in none): their answers' spacing is a
# fact the enumeration can't give, kept as `spelling`.
# Mephisto prints "(10, two words)" where Chambers has two words (filed as
# 6,4 with separators) and a bare count for one word or a hyphenated one:
# USED-UP (6), LOG-HOUSE (8), L-PLATES (7); hyphens in 2 of 15,459.
#
# The set is data now: tools/data/style_profiles.json, band "letter-count-enumeration"
# (rule enumeration.words off), read through style_profile.


def answer_marks(entry, puzzle=None):
    """Where the setter breaks the answer: {letters before it: " ", "-" or "'"}
    and the answer's letter count, read from the light's separators where it
    has them, else from its printed enumeration (whose word lengths must add
    up to the answer). None when nothing printed says, so the stored spacing
    stands (a Listener's bare clue), and for a linked answer: its first leg
    prints the whole group's enumeration, so no one light's marks place the
    group's breaks (validate_annotations skips it for the same reason)."""
    if len(entry.get("group") or []) > 1:
        return None
    clue = entry.get("clue") or {}
    if not clue.get("separators") and style_profile.of(puzzle).level("enumeration.words") == "off":
        # Its enumeration counts letters, not words: (8) says nothing about
        # LOVE-FEAT's hyphen (azed-1907), so the stored spelling stands.
        return None
    if clue.get("separators"):
        if not entry.get("solution"):
            return None
        marks = {}
        for s in clue["separators"]:
            marks[s["at"]] = marks.get(s["at"], "") + MARK_TEXT.get(s["mark"], " ")
        return marks, len(_letters(entry["solution"])) + sum(c in _symbols(entry["solution"])
                                                             for c in str(entry["solution"]))
    return _enum_marks(clue.get("enumeration"))


def _symbols(*solutions):
    """The printed symbols and figures those solutions hold in squares of their own (`symbols: true`,
    fetch_puzzle SYMBOL_NAMES; `digits: true`): counted as squares, and never a word break. Empty for any answer
    of letters."""
    return {c for s in solutions for c in str(s or "") if not c.isalpha() and not c.isspace()}


def spaced(text, entry, puzzle=None):
    """`text` (an answer) with its word breaks and hyphens taken from the
    setter's enumeration, never from whoever spelled it: (8) makes WAR PAINT
    WARPAINT, (3,5) makes WARPAINT WAR PAINT, (3-5) WAR-PAINT. The text's own
    letters, accents and apostrophes stay. Unchanged when no enumeration
    speaks or its lengths do not add up to the text's letters."""
    got = answer_marks(entry, puzzle)
    if not text or got is None:
        return text
    marks, total = got
    held = _symbols((entry or {}).get("solution"))
    if len(_letters(text)) + sum(c in held for c in str(text)) != total:
        return text
    out, n = [], 0
    for ch in str(text):
        if ch in " -–—" and ch not in held:
            continue
        if _letters(ch) or ch in held:
            if n in marks and n:
                mark = marks[n]
                out.append(mark if not (mark == "'" and out and out[-1] in "'’") else "")
            n += 1
        out.append(ch)
    return "".join(out).strip(" " if "-" in held else " -")


def _walk(node, parent=None):
    """(node, parent) for every node, its parts before the op joining them."""
    out = []

    def go(n, parent):  # a list, not a generator: nested yields cost per level
        for p in n.get("parts") or ():
            go(p, n)
        out.append((n, parent))
    go(node, parent)
    return out


def _types(tree):
    """Every op's clue type, in the order applied."""
    import wordplay
    out = []
    for node, parent in _walk(tree):
        op = node.get("op")
        # An anagram's fodder is one heap of letters, not a charade, unless
        # the join has an indicator of its own (its `for` names the charade).
        # Its pieces are the anagram's own parts now; this reads the charades
        # filed under one before that (the wordplay.anagramCharade allowance).
        if not op or (op == "charade" and parent and parent.get("op") == "anagram"
                      and not node.get("indicators")):
            continue
        # Nor is a join of one lettered part and notes riding along (blocks
        # that give nothing): everyman-3002 12A, R AND Y named by
        # "outskirts of Rugby", filed its "characters" as such a block and is
        # one letter selection.
        if op == "charade" and not node.get("indicators") and len(wordplay.lettered(_parts(node))) < 2:
            continue
        if OP_TYPE[op] not in out:
            out.append(OP_TYPE[op])
    # A wordplay that is one leaf (a single block) is a charade of one part.
    return out or (["charade"] if tree.get("op") in (None, "charade") else [])


def _block(**kw):
    return {k: kw[k] for k in BLOCK_KEYS if kw.get(k) not in (None, "")}


# ---------- abbreviation glosses: derived from the table, never stored ----------
# A leaf whose clue words -> letters pair is in tools/build_abbreviations.table()
# (the dictionary-backed table the site's glossary prints) needs no note: view()
# shows ABBREVIATION_GLOSS. A stored note that says only that is derivable, so
# the validator refuses it and from_model drops it (restates_abbreviation).
ABBREVIATION_GLOSS = "{gives} is a standard abbreviation for {words}"
_ABBR_PAIRS = None
#: The (clue word, letters) pairs is_abbreviation() looked up, while a caller
#: records them (a set): tools/page_cache.py re-checks a stored page's against
#: abbreviation_pairs() instead of keying every page on the table's lexicons.
ABBR_ASKED = None


def _abbr_key(s):
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def abbreviation_pairs():
    """{(clue word as capitals, letters)}: every sense the table holds."""
    global _ABBR_PAIRS
    if _ABBR_PAIRS is None:
        import build_abbreviations
        _ABBR_PAIRS = frozenset((_abbr_key(w), k) for k, ws in build_abbreviations.table().items()
                                for w in ws)
    return _ABBR_PAIRS


def is_abbreviation(leaf):
    """Whether a leaf's words give its letters by a sense the table holds."""
    if not isinstance(leaf, dict) or "op" in leaf or not leaf.get("words") or not leaf.get("gives"):
        return False
    pair = (_abbr_key(leaf["words"]), leaf["gives"])
    if ABBR_ASKED is not None:
        ABBR_ASKED.add(pair)
    return pair in abbreviation_pairs()


def abbreviation_gloss(leaf):
    """The note view() shows on a leaf the table explains, or None. A clue's
    capitalised first word reads in lower case ("With" -> with)."""
    if not is_abbreviation(leaf):
        return None
    words = leaf["words"]
    if leaf.get("at") == 0 and words[:1].isupper() and words[1:2].islower():
        words = words[0].lower() + words[1:]
    return ABBREVIATION_GLOSS.format(gives=leaf["gives"], words=words)


# Qualifiers that add nothing to "an abbreviation": the table already is the
# dictionary's record. A domain ("the cricket abbreviation", "as on taps", "the
# Roman numeral") is information the table does not hold, and stays.
_BARE_ADJ = (r"(?:standard|usual|common|commonest|recorded|conventional|familiar|accepted|"
             r"recogni[sz]ed|regular|established|normal|ordinary|everyday|customary|"
             r"well-known|frequent|simple|basic|dictionary|crossword|common crossword|"
             r"standard crossword|usual crossword)\s+")
_ABBR_WORD = r"(?:abbreviation|abbrev\.?|short form|shortening)"
_ART = r"(?:(?:the|a|an)\s+)?"
_RESTATE = (
    # [G is] [the] [standard] abbreviation [for|of [the] W]
    rf"(?:{{G}}\s+(?:is|=)\s+)?{_ART}(?:{_BARE_ADJ})?{_ABBR_WORD}(?:\s+(?:for|of)\s+{_ART}{{W}})?",
    # G abbreviates W, G is short for W, G stands for W, G = W, G for W
    rf"{{G}}\s+(?:abbreviates|is\s+short\s+for|stands\s+for|=|for|is\s+an?\s+abbreviation\s+of)\s+{_ART}{{W}}",
    # short for W, abbreviates W, stands for W
    rf"(?:short\s+for|abbreviates|stands\s+for)\s+{_ART}{{W}}",
    # W is abbreviated [to|as] G, W = G
    rf"{_ART}{{W}}\s+(?:is\s+)?(?:abbreviated|shortened)(?:\s+(?:to|as)\s+{{G}})?",
    rf"{_ART}{{W}}\s*(?:=|->|→)\s*{{G}}",
    rf"{{G}}\s*(?:->|→)\s*{_ART}{{W}}",
)


def _restate_re(gives, words):
    g = r"\W?".join(re.escape(c) for c in gives) + r"\.?"
    w = re.escape(words.strip())
    return re.compile(r"(?i)^(?:" + "|".join(
        p.replace("{G}", f"[\"'‘“]?{g}[\"'’”]?").replace("{W}", f"[\"'‘“]?{w}[\"'’”]?")
        for p in _RESTATE) + r")$")


_RESTATE_CACHE = {}
#: The same forms with any letters and any words: what this does not match, no pair's own pattern matches.
_RESTATE_ANY = re.compile(r"(?i)^(?:" + "|".join(p.replace("{G}", ".*").replace("{W}", ".*") for p in _RESTATE) + r")$")


def restates_abbreviation(leaf):
    """Whether a leaf's stored note says nothing but that its letters are an
    abbreviation of its words, a pair the table holds ("W is the standard
    abbreviation for with", "standard abbreviation"). Such a note is
    derivable: view() shows abbreviation_gloss() instead. A note that adds
    anything (a domain, a source, a second step) is not."""
    note = leaf.get("note") if isinstance(leaf, dict) else None
    if not note or not is_abbreviation(leaf):
        return False
    text = re.sub(r"\s+", " ", note).strip().rstrip(".!;:").strip()
    if not _RESTATE_ANY.match(text):
        return False  # most notes: a pair's own pattern takes ~2 ms to compile
    key = (leaf["gives"], leaf["words"])
    if key not in _RESTATE_CACHE:
        _RESTATE_CACHE[key] = _restate_re(*key)
    return bool(_RESTATE_CACHE[key].match(text))


def strip_abbreviation_notes(tree):
    """Drop every restates_abbreviation note from a wordplay tree, in place.
    Returns (words, gives, note) of each one dropped."""
    out, stack = [], [tree] if isinstance(tree, dict) else []
    while stack:
        node = stack.pop()
        if restates_abbreviation(node):
            out.append((node["words"], node["gives"], node.pop("note")))
        stack += [p for p in node.get("parts") or [] if isinstance(p, dict)]
    return out


# ---------- selection and hidden-word block notes: derived from the op, never stored ----------
# A block that keeps some letters of its words has said why by its op, and the
# tree check has already proved the letters: the model need not write "first
# letter of X". The words are the block's clueFragment, so the note names none.
# A leaf's own note, when it has one, wins.
SELECT_NOTE = {"first": "first {letter}", "last": "last {letter}",
               "middle": "middle {letter}", "outer": "outer {letter} (first and last of each word)",
               "alternate": "alternate {letter}", "regular": "{letter} at regular intervals"}
HIDDEN_NOTE = "hidden inside these words"


def _folded(s):
    """A-Z with accents folded (PLATANOS from plátanos), as wordplay.letters reads them."""
    return letters_only(unicodedata.normalize("NFD", s or ""))


def pick_count(op, gives, words=None, source=None):
    """How a first or last pick of more than one letter is said, read off the
    letters it gives and what it picks from (`source`, the letters a synonym
    leaf gives; else the clue `words`), never off a "half" in the clue:
    ("each",) one from each word, ("some words",) one from each of some of
    them in order (a link word skipped: CT from "coins and tenners"), ("half",)
    half the letters (TH of THIS, BES of BESIDE; an odd length rounds either
    way), ("n", k) a stretch of k, or None when the letters are none of those
    readings of what they come from, so no count can be said truthfully."""
    g = _folded(gives).upper()
    raw = re.split(r"[\s\-–—/]+", words or "")
    if source is None:
        ws = [w for w in (_folded(w).upper() for w in raw) if w]
        ends = [w[0] if op == "first" else w[-1] for w in ws]
        if len(ws) > 1 and "".join(ends) == g:
            return ("each",)
        if 1 < len(g) < len(ws) and _in_order(g, ends):
            return ("some words",)
        # The words without, then with, a possessive 's, as wordplay.values reads them.
        srcs = [_folded("".join(re.sub(r"['’]s$", "", w) for w in raw)).upper(), "".join(ws)]
    else:
        srcs = [_folded(source).upper()]
    for s in srcs:
        if s != g and (s.startswith(g) if op == "first" else s.endswith(g)):
            return ("half",) if len(g) in (len(s) // 2, (len(s) + 1) // 2) else ("n", len(g))
    return None


def _in_order(g, ends):
    """Whether the letters of `g` are each one of `ends`, in order, none twice."""
    it = iter(ends)
    return all(c in it for c in g)


def pick_source(leaf):
    """The letters a pick over `leaf` picks from when they are not its clue
    words: what a synonym leaf gives ("nearby" giving BESIDE). None for bare
    words, or a leaf naming its own pick (select), which picks from its words."""
    own = letters_only(leaf.get("gives")).upper()
    return leaf["gives"] if own and not leaf.get("select") \
        and own != letters_only(leaf.get("words")).upper() else None


def select_note(op, n, gives, words=None, source=None):
    """The note a one-leaf letter selection gets: what it keeps, from its op.
    A first or last pick says how many it keeps (pick_count): "first letter",
    "first letter of each word", "first letters" (of some of the words),
    "first half" (TH from "this"), "first 3 letters", or only "some letters"
    when what it gives is no such reading of what it picks from."""
    g = letters_only(gives)
    letter = "letter" if len(g) == 1 else "letters"
    if op in ("first", "last") and len(g) > 1:
        c = pick_count(op, gives, words, source)
        return (f"{op} letter of each word" if c == ("each",) else f"{op} letters" if c == ("some words",)
                else f"{op} half" if c == ("half",) else f"{op} {c[1]} letters" if c else "some letters")
    if op == "nth":
        return f"letter number {n} of each word" if isinstance(n, int) else f"the nth {letter} of each word"
    text = SELECT_NOTE.get(op)
    return text.format(letter=letter) if text else None


def article_gloss(leaf):
    """The note for the indefinite article "a" / "an" giving A, or None."""
    if "op" not in leaf and letters_only(leaf.get("words")).lower() in ("a", "an") \
            and leaf.get("gives") == "A" and not leaf.get("unchecked"):
        return "the indefinite article, A"
    return None


def letters_only(s):
    return re.sub(r"[^A-Za-z]", "", s or "")


#: The private mark _blocks leaves on a block under an anagram: the ids of the
#: anagram nodes it is fodder for, innermost first. view() turns it into each
#: listed anagram's `blocks` and takes it off again.
_FODDER_OF = "_fodderOf"


def _blocks(node, got):
    """The app's blocks: one per run of clue words (or supplied letters), in
    tree order, `gives` the letters before any op joins them to others; a
    selection or homophone of one leaf is one block with `select` or
    `soundsLike`. Every block an anagram's subtree gives is that anagram's
    fodder, and carries the mark _FODDER_OF says."""
    out = _node_blocks(node, got)
    if node.get("op") == "anagram":
        for b in out or ():
            b.setdefault(_FODDER_OF, []).append(id(node))
    return out


def _node_blocks(node, got):
    """_blocks for one node, before an anagram marks its fodder."""
    import wordplay
    op = node.get("op")
    if op is None:
        # An unchecked leaf keeps the select or soundsLike it was filed with.
        # An unchecked leaf without gives gives no letters (wordplay.match).
        gives = None if node.get("unchecked") and "gives" not in node else wordplay.leaf_letters(node)
        # A leaf the abbreviation table explains stores no note; its gloss is derived.
        return [_block(clueFragment=node.get("words"), gives=gives,
                       select=node.get("select"), soundsLike=node.get("soundsLike"),
                       redacted=node.get("redacted"),
                       note=node.get("note") or abbreviation_gloss(node) or article_gloss(node))]
    parts = _parts(node)
    if node.get("unchecked"):
        # An unchecked step taken as filed shows its parts' blocks as they were.
        return [b for p in parts for b in _blocks(p, got)]
    if op == "cryptic":
        return [_block(clueFragment=p.get("words"), note=p.get("note")) for p in parts]
    if op == "rebus":
        # The picture and how it reads; its letters are the whole answer, so none.
        return [_block(clueFragment=parts[0].get("words"),
                       note="; ".join(x for x in (node.get("reading"), parts[0].get("note")) if x))]
    if op == "sum":
        # The equation too, but where it has the answer's own squares in it and no "?" (Listener 4023).
        return [_block(clueFragment=parts[0].get("words"),
                       note="; ".join(x for x in (node.get("reading") if "?" in (node.get("reading") or "") else None, parts[0].get("note")) if x))]
    if op in ("reverse", "phrase"):
        # The clue words that read as wordplay. The pieces of the answer they
        # would build, or the words it is cut into (`reading`), are the walkthrough's to say, not a block's.
        return [_block(clueFragment=parts[0].get("words"), note=parts[0].get("note"))]
    one = len(parts) == 1 and "op" not in parts[0] and "words" in parts[0]
    if OP_TYPE[op] == "letter_selection" and one:
        b = _blocks(parts[0], got)[0]
        gives = got.get(id(node)) or min(wordplay.values(node), key=lambda v: (len(v), v), default=None)
        return [_block(**{**b, "gives": gives, "select": node["n"] if op == "nth" else op,
                          "note": b.get("note") or select_note(op, node.get("n"), gives, b.get("clueFragment"),
                                                               pick_source(parts[0]))})]
    if OP_TYPE[op] == "letter_selection" and len(parts) > 1 \
            and all("op" not in p and "words" in p for p in parts):
        # one selection over a list: a block per leaf, each with its own pick
        import itertools
        want = got.get(id(node))
        per = [sorted(wordplay.values({**node, "parts": [p]}), key=lambda v: (len(v), v)) for p in parts]
        picks = next((c for c in itertools.product(*per) if "".join(c) == want), None)
        if picks is None and want and op == "alternate":
            # alternate letters run along the joined words as one string (wordplay.values):
            # each word gives the letters of its own stretch of the picked positions
            ws = [_letters(p["words"]) for p in parts]
            for off in (0, 1):
                start, cand = 0, []
                for w in ws:
                    cand.append("".join(c for i, c in enumerate(w, start) if i % 2 == off))
                    start += len(w)
                if "".join(cand) == want:
                    picks = tuple(cand)
                    break
        picks = picks or tuple(v[0] if v else None for v in per)
        out = []
        for p, pick in zip(parts, picks):
            b = _blocks(p, got)[0]
            out.append(_block(**{**b, "gives": pick, "select": node["n"] if op == "nth" else op,
                                 "note": b.get("note") or select_note(op, node.get("n"), pick, b.get("clueFragment"),
                                                                      pick_source(p))}))
        return out
    if op == "hidden" and one:
        b = _blocks(parts[0], got)[0]
        return [_block(**{**b, "gives": got.get(id(node)) or wordplay.leaf_letters(parts[0]),
                          "note": b.get("note") or HIDDEN_NOTE})]
    if op == "homophone" and one:
        b = _blocks(parts[0], got)[0]
        return [_block(**{**b, "gives": node["spelt"], "soundsLike": b.get("gives")})]
    if op == "homophone" and len(parts) == 1 and parts[0].get("op") in SELECTION_OPS + ("hidden",) \
            and not parts[0].get("unchecked") and len(_parts(parts[0])) == 1 and "op" not in _parts(parts[0])[0]:
        # sound(first(leaf), ESS), sound(hid(leaf), SPELT): the letters the pick
        # or the hidden word gives are what is said, so the one block keeps its
        # select and says them as soundsLike.
        b = _blocks(parts[0], got)[0]
        return [_block(**{**b, "gives": node["spelt"], "soundsLike": b.get("gives")})]
    if op in ("deletion", "substitution", "move"):
        # Letters an indicator names have no clue words and are no block.
        parts = [parts[0]] + [p for p in parts[1:] if "op" in p or "words" in p]
    return [b for p in parts for b in _blocks(p, got)]


def repeat_copy_letters(tree, answer=None, got=None):
    """The letters of the second copy every `repeat` step in `tree` writes out.
    The view shows a repeat's one copy as its blocks (the app says "twice" in
    the indicator), so the blocks fall one copy short of the answer by design:
    PAWPAW's blocks give PA + W. This is the missing copy, for a check that adds
    the blocks' letters up to the answer."""
    import wordplay
    out = ""
    if got is None:
        # With the answer, the letters a selection really picked (the last of
        # diplomacy's is Y, not the S of the printed 's) steer the blocks.
        try:
            got = wordplay.evaluate(tree, answer) if tree and answer else {}
        except wordplay.WordplayError:
            got = {}
    for n, _ in _walk(tree or {}):
        if n.get("op") == "repeat" and not n.get("unchecked"):
            try:
                # A repeat of a repeat (rep<again>(rep<copied>([note]TE)), TETETETE)
                # copies the inner repeat's whole output, its own second copy too.
                out += "".join(_letters(b.get("gives")) for p in _parts(n) for b in _blocks(p, got))
                out += "".join(repeat_copy_letters(p, answer, got) for p in _parts(n))
            except wordplay.WordplayError:
                pass
    return out


SELECTION_OPS = wordplay.SELECT


def selection_over_built(tree, answer):
    """(removed, added): the letters a selection over a BUILT value takes out of
    the answer's blocks and the pre-selection letters its parts' blocks give
    instead. middle<show>(rep<again>([atoms]ATOM)) is TOMATO, but its one block
    gives ATOM; middle<core of>(rev<rising>([taproot])) is ORP while its block
    gives TAPROOT. A selection of leaves gives a block per pick (_blocks), so
    only a selection with an op part counts."""
    import wordplay
    removed = added = ""
    if not (tree and answer):
        return removed, added
    try:
        got = wordplay.evaluate(tree, answer)
    except wordplay.WordplayError:
        return removed, added
    for n, _ in _walk(tree):
        if n.get("op") in SELECTION_OPS and not n.get("unchecked") \
                and any("op" in p for p in _parts(n)) \
                and id(n) in got and all(id(p) in got for p in _parts(n)):
            removed += _letters(got[id(n)])
            added += "".join(_letters(got[id(p)]) for p in _parts(n))
    return removed, added


def _cut(pieces, at):
    """`pieces` split at letter offset `at`, a piece cut in two if need be."""
    before, after, seen = [], [], 0
    for p in pieces:
        if seen + len(p) <= at:
            before.append(p)
        elif seen >= at:
            after.append(p)
        else:
            before.append(p[:at - seen])
            after.append(p[at - seen:])
        seen += len(p)
    return before, after


def container_split(outer, inner, whole):
    """Where `inner` goes into `outer` to make `whole`: the letter offset in
    `outer`, computed from the three strings and never stored. When the inner
    fits at several gaps it is the first, the gap tools/wordplay.py's
    _match_container takes, so the evaluator, the pieces line on a puzzle page
    and the check that the pieces add up all read one split. Raises
    StopIteration when no gap makes `whole` (a scattered inner)."""
    return next(k for k in range(1, len(outer)) if outer[:k] + inner + outer[k:] == whole)


def scatter_positions(outer, inner, whole):
    """The offsets in `whole` (ascending, never an end) where the letters of
    `inner` sit one by one so that the rest spells `outer`: the scattered
    inner of a container (BOULDER with L and Z in is BULLDOZER). The first
    such set, or None."""
    if len(outer) + len(inner) != len(whole) or len(inner) < 2:
        return None

    def walk(w, o, i, acc):
        if i == len(inner):
            return acc if "".join(whole[j] for j in range(len(whole)) if j not in acc) == outer else None
        for j in range(w, len(whole) - 1):
            if whole[j] == inner[i]:
                got = walk(j + 1, o, i + 1, acc + [j])
                if got is not None:
                    return got
        return None
    return walk(1, outer, 0, [])


def _scattered_pieces(outer_pieces, outer, inner, whole):
    """The outer's pieces with each letter of a scattered inner between them,
    where scatter_positions puts it."""
    pos = scatter_positions(outer, inner, whole)
    if pos is None:
        raise StopIteration
    out, rest = [], outer_pieces
    used = 0
    for j, at in enumerate(pos):
        head, rest = _cut(rest, at - j - used)
        out += head + [whole[at]]
        used = at - j
    return out + rest


def _pieces(node, got):
    """The answer in the chunks the tree builds, in answer order."""
    import wordplay
    op = node.get("op")
    if node.get("unchecked"):
        return [got[id(node)]]
    if op == "charade" or (op == "palindrome" and wordplay.lettered(_parts(node))):
        return [x for p in _parts(node) for x in _pieces(p, got) if x]
    if op == "reversal":
        child = _parts(node)[0]
        inner = _pieces(child, got)
        if child.get("op") == "charade" and not child.get("unchecked") and id(node) in got:
            # one reversal over a charade may turn each piece round where it stands (PAM + PER)
            if "".join(p[::-1] for p in inner) == got[id(node)] != "".join(p[::-1] for p in reversed(inner)):
                return [p[::-1] for p in inner]
        return [p[::-1] for p in reversed(inner)]
    if op == "container":
        outer, inner = _parts(node)
        o, i, r = got[id(outer)], got[id(inner)], got[id(node)]
        try:
            k = container_split(o, i, r)
        except StopIteration:
            return _scattered_pieces(_pieces(outer, got), o, i, r)
        head, tail = _cut(_pieces(outer, got), k)
        return head + _pieces(inner, got) + tail
    return [got[id(node)]]


def _first_at(node):
    """Where the node's first clue word starts, or None when it has none."""
    ats = [n["at"] for n, _ in _walk(node) if "at" in n]
    return min(ats) if ats else None


def _fodder_pieces(node):
    """An anagram's fodder pieces: its parts, or the parts of the one charade
    filed under it before an anagram could hold several (validate_annotations
    allows those only up to a puzzle's wordplay.anagramCharade allowance)."""
    parts = _parts(node)
    child = parts[0] if len(parts) == 1 else None
    if child is not None and child.get("op") == "charade" and not child.get("unchecked"):
        return _parts(child)
    return parts


def _fodder_letters(node, got):
    """The fodder's letters in stored order, or None when a piece's are unknown."""
    parts = _parts(node)
    if len(parts) == 1:
        return got.get(id(parts[0]))
    if not parts or not all(id(p) in got for p in parts):
        return None
    return "".join(got[id(p)] for p in parts)


def _fodder(node, got):
    """An anagram's fodder letters as the clue prints them. Its fodder is one
    heap, so its pieces may be filed in any order; the letters are read off
    them in clue order, so the app deals the same tiles and the fodder it
    shows reads like the clue. A piece with no clue words (supplied letters)
    keeps the tree order."""
    whole = _fodder_letters(node, got)
    if whole is None:
        return "".join(sorted(got[id(node)]))
    parts = _fodder_pieces(node)
    if len(parts) < 2 or not all(id(p) in got for p in parts):
        return whole
    ats = [_first_at(p) for p in parts]
    if None in ats:
        return whole
    return "".join(got[id(p)] for _, p in sorted(zip(ats, parts), key=lambda it: it[0]))


#: The letters a setter's slip may cost an anagram, extra and missing together
#: (validate_annotations.SETTER_ERROR_LETTERS reads this).
SLIP_LETTERS = 2


def _slip_size(fodder, gives):
    from collections import Counter
    a, b = Counter(_letters(fodder)), Counter(_letters(gives))
    return sum(((a - b) + (b - a)).values())


def _assembly(tree, got, fodder_of=()):
    """Pieces, anagrams and reversals. `fodder_of` is, per view block, the ids
    of the anagram nodes it is fodder for (_FODDER_OF); each anagram lists the
    indexes of its fodder's blocks as `blocks`, so a reader tells which blocks
    feed it from the tree and never from their letters."""
    if tree.get("op") in ("cryptic", "rebus", "reverse", "phrase", "sum"):
        return {}
    out = {}
    pieces = [p for p in _pieces(tree, got) if p]
    if len(pieces) > 1:
        out["pieces"] = pieces
    # An unchecked anagram (a setter's slip, or a step taken as filed)
    # is listed too when its fodder's letters are known and are a slip's
    # reach from what it gives, so the ring deals them and
    # validate_annotations holds a slip to tools/data/setter_error.json.
    # Further out it is a structure the tree does not hold (cryptic-22514
    # 13A: a linked answer's 17 letters of fodder filed against one light's
    # SLEEPING), and listing it would misstate it.
    listed = [n for n, _ in _walk(tree) if n.get("op") == "anagram" and id(n) in got
              and (not n.get("unchecked") or (len(_parts(n)) == 1 and id(_parts(n)[0]) in got
                                              and _slip_size(got[id(_parts(n)[0])], got[id(n)]) <= SLIP_LETTERS))]
    anas = []
    for n in listed:
        ana = {"fodder": _fodder(n, got) or "".join(sorted(got[id(n)])), "gives": got[id(n)]}
        feeds = [i for i, of in enumerate(fodder_of) if id(n) in of]
        if feeds:
            ana["blocks"] = feeds
        anas.append(ana)
    revs = [{"from": got[id(_parts(n)[0])], "to": got[id(n)]}
            for n, _ in _walk(tree) if n.get("op") == "reversal" and id(_parts(n)[0]) in got
            and not n.get("unchecked")
            # A reversal of a named stretch (wordplay._span_flips) is no whole-word
            # reversal: the list says from -> to read backwards, so it is left out.
            and _letters(got[id(_parts(n)[0])])[::-1] == _letters(got[id(n)])]
    if anas:
        out["anagrams"] = anas
    if revs:
        out["reversals"] = revs
    return out


def link_spans(clue, spans):
    """[(at, run)]: the clue's runs of words no (at, text) span covers, punctuation trimmed,
    each with the offset it sits at."""
    # The uncovered gaps between the spans' merged intervals.
    n, out, pos = len(clue), [], 0

    def gap(a, b):
        raw = clue[a:b]
        run = raw.strip(LINK_STRIP)
        if run:
            out.append((a + len(raw) - len(raw.lstrip(LINK_STRIP)), run))
    for at, end in sorted((at, min(n, at + len(text))) for at, text in spans if 0 <= at < n and text):
        if at > pos:
            gap(pos, at)
        pos = max(pos, end)
    if pos < n:
        gap(pos, n)
    return out


def link_words(clue, spans):
    """The clue's runs of words no (at, text) span covers, punctuation trimmed."""
    return [run for _, run in link_spans(clue, spans)]


#: The stored key for the clue's further complete wordplays: a list of one or two located trees.
ALSO = "alsoWordplay"


def trees(ann):
    """The wordplay trees of `ann`: the first route, then each of its `alsoWordplay`."""
    first = (ann or {}).get("wordplay")
    return ([first] if isinstance(first, dict) else []) + [
        t for t in (ann or {}).get(ALSO) or () if isinstance(t, dict)]


def tree_spans(tree):
    """[(at, text)] of every located leaf's words and indicator of `tree`."""
    import wordplay
    return [(s["at"], s[k]) for s, k in wordplay._spans(tree) if isinstance(s.get("at"), int)]


def also_spans(ann):
    """[(at, text)] of every leaf and indicator of the clue's further routes (`alsoWordplay`)."""
    return [s for t in (ann or {}).get(ALSO) or () if isinstance(t, dict) for s in tree_spans(t)]


def _root_indicators(tree):
    """The (at, text) of an anagram root's own indicators, else an empty set."""
    if tree.get("op") != "anagram":
        return frozenset()
    return frozenset((i["at"], i["text"]) for i in tree.get("indicators") or []
                     if isinstance(i, dict) and isinstance(i.get("at"), int))


def shared_indicators(a, b):
    """The (at, text) indicators two routes carry in common, when both are anagrams at the root:
    the one case where two routes may use the same indicator span ("Permit Oslo or Rome to slip
    badly": one "badly", two fodders). Empty for any other pair."""
    return _root_indicators(a) & _root_indicators(b)


def routes(ann):
    """One annotation per complete wordplay of `ann`: the stored `wordplay`, then each `alsoWordplay`
    tree, each a copy of `ann` with that tree as its `wordplay`, no `alsoWordplay`, and
    `_otherSpans`: the (at, text) spans of the other routes (so a rule that reads a clue's uncovered
    words does not take them for link words). `_sharedWith` lists the spans of a route sharing its
    anagram indicator, the only other-route words a gap between indicator and fodder may hold.
    A clue with one route comes back as it is, in a list."""
    extra = [t for t in (ann or {}).get(ALSO) or () if isinstance(t, dict)]
    if not extra or not isinstance(ann.get("wordplay"), dict):
        return [ann]
    ts = trees(ann)
    out = []
    for i, t in enumerate(ts):
        r = {k: v for k, v in ann.items() if k != ALSO}
        r["wordplay"] = t
        r["_otherSpans"] = [s for j, o in enumerate(ts) if j != i for s in tree_spans(o)]
        shared = [s for j, o in enumerate(ts) if j != i and shared_indicators(t, o) for s in tree_spans(o)]
        if shared:
            r["_sharedWith"] = shared
        out.append(r)
    return out


def indicator_list(tree):
    """[{"text", "for", "note"?}] for the indicators of `tree`, as view() lists them for the first route."""
    nodes = [n for n, _ in _walk(tree)]
    inds = sorted([(i, OP_TYPE[n["op"]]) for n in nodes if n.get("op") for i in n.get("indicators") or []],
                  key=lambda it: it[0].get("at", 0))
    return [{"text": i["text"], "for": t, **({"note": i["note"]} if "note" in i else {})} for i, t in inds]


def definition_indicator_type(ann):
    """What an indicator on a definition signals: a second meaning when the
    clue has two definitions or more, else the whole clue read as one (&lit).
    These steer how the definitions read, not the letters, so they hang on a
    definition rather than on a wordplay op."""
    return "double_definition" if len(ann.get("definitions") or []) > 1 else "and_lit"


def see_clue_view(ann, entry, puzzle):
    """The view of a `seeClue` annotation (tools/see_clue.py): the printed words of the clue that
    names this light and where they name it, plus this light's own answer. Never the source's
    solution or hint. Raises wordplay.WordplayError when the stamp no longer holds."""
    import see_clue
    import wordplay
    # The stored annotation is the one key; a view of it (view_puzzle(view_puzzle(p))) carries the rest.
    extra = set(ann) - {"seeClue", "type", "answer", "blocks", "seeClueText", "seeAt"}
    if extra:
        raise wordplay.WordplayError(f"seeClue is the whole annotation, but it also has {sorted(extra)}")
    held = (puzzle or {}).get("entries") or [entry]
    try:
        found = see_clue.view_fields(held, entry)
    except ValueError as why:
        raise wordplay.WordplayError(f"seeClue: {why}; re-run tools/see_clue.py --write <file>")
    if ann["seeClue"] != found["seeClue"]:
        raise wordplay.WordplayError(
            f"seeClue {ann['seeClue']!r} is not the clue that names this light ({found['seeClue']!r})")
    return {"type": [], "answer": display_answer(entry, puzzle), "blocks": [], **found}


def view(ann, entry, puzzle=None):
    """A stored annotation (definitions, wordplay tree, explanation, ...)
    with the fields it implies, in the shape the app and the checks read: type,
    answer, indicators with `for`, linkWords, blocks and assembly. Two
    definitions make a double definition, with or without wordplay beside
    them. Raises wordplay.WordplayError when the tree does not give the
    answer, or names words the clue does not have."""

    import wordplay
    if "seeClue" in ann:
        return see_clue_view(ann, entry, puzzle)
    entry = as_read(entry, puzzle)    # a whole clue printed at another number is read as this entry's own
    if shares_light(entry):
        entry = own_answer(entry, ann)
    clue = ((entry or {}).get("clue") or {}).get("text") or ""
    # A wordplay quotes the clue `wordplaySource` names, its definition this entry's own.
    wclue, kept = wordplay_clue(entry, puzzle)
    sourced = bool((entry or {}).get("wordplaySource"))
    # Its definition is the clue `definitionSource` names: the definitions' offsets are that clue's, and this
    # clue's own words hold the wordplay and other entries' definitions (held_definitions), which are no link words.
    dsrc = bool((entry or {}).get("definitionSource"))
    definition_entry(entry, puzzle)    # a source the puzzle does not hold raises
    held_here = held_definitions(entry, puzzle) if entry and puzzle else []
    defs = ann.get("definitions") or []
    tree = _clone(ann.get("wordplay"))
    # The setter's enumeration spaces the answer, whatever a spelling says.
    answer = spaced(ann.get("spelling") or display_answer(entry, puzzle), entry, puzzle)
    got, lost, types = {}, [], (["double_definition"] if len(defs) > 1 else [])
    def_spans = [(d["at"], d["at"] + len(d["text"])) for d in defs if "at" in d]
    # What this clue's wordplay must leave alone: its own definitions, unless they are another clue's
    # words, and the definitions of the entries that took theirs from this clue.
    avoid = ([] if dsrc else def_spans) + [(at, at + len(t)) for at, t in held_here]
    def_inds = [_clone(i) for d in defs for i in d.get("indicators") or []]
    if def_inds and dsrc:
        raise wordplay.WordplayError("a definition printed in another clue (`definitionSource`) takes no "
                                     "indicator of its own: leave the definition's indicators out")
    if def_inds:
        wordplay.locate({"indicators": def_inds}, clue, def_spans)
    if tree:
        if sourced:
            wordplay.locate(tree, wclue, [(at, at + len(t)) for at, t in kept])
        else:
            wordplay.locate(tree, clue, avoid + [(i["at"], i["at"] + len(i["text"])) for i in def_inds])
        got = wordplay.evaluate(tree, alteration_from(entry, puzzle) or answer)
        # An answer that loses letters (this_clue): the join that puts them back is a deletion to the reader.
        lost = this_clue.lost_parts({**ann, "wordplay": tree})
        stays = [p for p in _parts(tree) if not any(p is q for q in lost)] if lost else []
        read = (["deletion"] + [t for p in stays if p.get("op") for t in _types(p)] + ["charade"] * (len(stays) > 1)
                if lost else _types(tree))
        types += [t for t in dict.fromkeys(read) if t not in types]
    if ann.get("andLit"):
        types.append("and_lit")
    out = {"type": types, "answer": answer}
    if "definitions" in ann:
        # `meaning` is shown as the definition's block note.
        out["definitions"] = [{k: v for k, v in d.items() if k not in ("indicators", "meaning")}
                              for d in ann["definitions"]]
    if "definedByPreamble" in ann:
        out["definedByPreamble"] = ann["definedByPreamble"]
    if "wordplayOnly" in ann:
        out["wordplayOnly"] = ann["wordplayOnly"]
    nodes = [n for n, _ in _walk(tree)] if tree else []
    dtype = definition_indicator_type(ann)
    inds = sorted([(i, "deletion" if lost and n is tree else OP_TYPE[n["op"]]) for n in nodes for i in n.get("indicators") or []] +
                  [(i, dtype) for i in def_inds], key=lambda it: it[0]["at"])
    if inds:
        out["indicators"] = [{"text": i["text"], "for": t, **({"note": i["note"]} if "note" in i else {})}
                             for i, t in inds]
    spans = ([] if dsrc else [(d["at"], d["text"]) for d in defs if "at" in d]) + list(held_here)
    spans += [(i["at"], i["text"]) for i, _ in inds] + [(n["at"], n["words"]) for n in nodes if "words" in n]
    import definitions
    if removed := definitions.removed_word_span(ann, clue):    # the preamble's redundant word is no link word
        spans.append(removed)
    if extra := definitions.extra_word_span(ann, clue):    # a preamble's extra word, read off by letter
        spans.append(extra)
    # A second complete wordplay's words are covered, though never listed with the first route's
    # indicators and blocks (every rung keeps showing the first route): located here, its
    # letters proved, its spans kept out of the link words.
    also = []
    for t in ann.get(ALSO) or []:
        t = _clone(t)
        wordplay.locate(t, clue, avoid)
        stamp_yields(t, wordplay.evaluate(t, alteration_from(entry, puzzle) or answer))
        also.append(t)
        spans += [(at, text) for at, text in tree_spans(t)]
    if sourced:
        # Own clue: only the definition's words matter. Source clue: the wordplay's spans, and
        # the source's definition (another answer's, so not a link word either).
        links = link_words(wclue, [(i["at"], i["text"]) for i, _ in inds if not any(i is d for d in def_inds)]
                           + [(n["at"], n["words"]) for n in nodes if "words" in n] + kept)
    else:
        found = link_spans(clue, spans)
        if not defs and not tree and ann.get("definedByPreamble") is True:
            found = []      # "See preamble" is the whole clue: it joins nothing
        links = [run for _, run in found]
        # Where the page lights each indicator and link word: the located tree's own offsets, in the
        # order of `indicators` and `linkWords`. A word the clue prints twice has one true place here,
        # where the app could only search for it (marks.js placedFragments reads these).
        out["markAt"] = {"indicators": [i["at"] for i, _ in inds], "linkWords": [a for a, _ in found]}
    if links:
        out["linkWords"] = links
    # A double definition's blocks say what each definition means: `meaning`.
    # A definition's `note` is the definitions rung's, never a block's: that
    # rung comes later, so a note may say what a block may not (times-29410
    # 26A named FLY BY NIGHT in one).
    dd_blocks = [_block(clueFragment=d["text"], note=d.get("meaning")) for d in defs]
    # A tree that gives no block (a palindrome of the whole answer) leaves a
    # double definition its definitions' blocks.
    tree_blocks = _blocks(tree, got) if tree else []
    if lost:    # a bare letter the answer loses is no block: it would hand a letter of the answer out early
        tree_blocks = [b for b in tree_blocks if "clueFragment" in b]
    # Taken off before anything copies the blocks; the copies keep the order.
    fodder_of = [b.pop(_FODDER_OF, []) for b in tree_blocks or ()]
    out["blocks"] = (tree_blocks or (dd_blocks if len(defs) > 1 else [])) if tree else dd_blocks
    out["blocks"] = name_repeated_pieces(out["blocks"])
    out["blocks"] = name_empty_piece(out["blocks"], tree)
    out["blocks"] = unname_derived_block_text(out["blocks"], tree, answer)
    name_clue_words_in_indicator_notes(out)
    if tree and (asm := _assembly(tree, got, fodder_of)):
        if lost:
            asm.pop("pieces", None)
        if asm:
            out["assembly"] = asm
    if tree:
        # The located tree itself: the walkthrough rung steps through it (app.js wordplaySteps).
        stamp_yields(tree, got)
        out["wordplay"] = tree
    if also:
        out[ALSO] = also
    for key in ("explanation", "features", "hiddenLetter", "answerIsThis"):   # the page words its rungs on the last
        if key in ann:
            out[key] = ann[key]
    return out


def stamp_yields(tree, got):
    """Write on every op node below the root the letters the check found it
    gives (`yields`), so the app's formula can say what each step makes
    ("anagram of (CORPS − P → CORS) → CROS") without re-deriving it: an
    anagram's order, or a pick from a word, is known only against the answer,
    which wordplay.evaluate has already matched. A node that stores its own
    `gives`, an unchecked step and a whole-clue op are left as filed."""
    for node, parent in _walk(tree):
        if parent is None or "op" not in node or "gives" in node or node.get("unchecked") \
                or node["op"] in ("cryptic", "rebus", "reverse", "phrase", "sum"):
            continue
        letters = got.get(id(node))
        if isinstance(letters, str) and letters:
            node["yields"] = letters


def name_repeated_pieces(blocks):
    """A bare piece with no note whose letters an earlier block already gave
    is that block's letters used again (ins(del([new]N, ...), N): the N taken
    out goes back in). It is shown against the clue words that gave them the
    first time, which the first check's 'a block with no clueFragment' would
    otherwise refuse and send the run to write them out. A piece that has a
    note of its own (a theme's letters, a connective) is left as filed."""
    out, seen = [], {}
    for b in blocks:
        b = dict(b)
        key = _letters(b.get("gives"))
        if (not str(b.get("clueFragment") or "").strip() and key and not b.get("note")
                and not b.get("select") and not b.get("soundsLike") and key in seen):
            b["clueFragment"] = seen[key]
            b["note"] = f"{b['gives']} again: the letters {seen[key]!r} gave, used a second time"
        elif str(b.get("clueFragment") or "").strip() and key and key not in seen:
            seen[key] = b["clueFragment"]
        out.append(b)
    return out


#: Indicators that say a container is emptied: "Empty spot" is SPOT with nothing, O, in it.
EMPTYING_WORDS = frozenset({"empty", "vacant", "hollow", "hollowed", "hollowed out", "emptied", "voided"})


def name_empty_piece(blocks, tree):
    """`ins<Empty>([spot]SPOT, O)`: the one word "Empty" is both the sign that O goes inside and the
    source of the O (nothing), so the bare O has no clue words of its own, which the first check's
    'a block with no clueFragment' would refuse and send the run to hide the O in a merged leaf.
    The O's block is shown against the indicator's word, with its own note or a built one, when the container has an
    emptying indicator directly beside the container's own words and a bare O as its inserted piece,
    and no other block is bare. Anything else is left as filed."""
    bare = [b for b in blocks if not str(b.get("clueFragment") or "").strip()]
    if len(bare) != 1 or _letters(bare[0].get("gives")) != "O" \
            or bare[0].get("select") or bare[0].get("soundsLike") or not tree:
        return blocks
    found = []
    for node, _ in _walk(tree):
        parts = node.get("parts") or []
        inds = node.get("indicators") or []
        if node.get("op") != "container" or len(parts) != 2 or len(inds) != 1:
            continue
        ind = inds[0]
        o, host = (parts[1], parts[0]) if _is_bare_o(parts[1]) else (parts[0], parts[1])
        if not _is_bare_o(o) or "op" in host or not host.get("words") or "at" not in host or "at" not in ind \
                or str(ind.get("text") or "").lower() not in EMPTYING_WORDS:
            continue
        ind_end, host_end = ind["at"] + len(ind["text"]), host["at"] + len(host["words"])
        if 0 <= host["at"] - ind_end <= 1 or 0 <= ind["at"] - host_end <= 1:
            found.append((ind, host))
    if len(found) != 1:
        return blocks
    ind, host = found[0]
    out = []
    for b in blocks:
        if b is bare[0]:
            b = dict(b, clueFragment=ind["text"],
                     note=b.get("note") or f"{ind['text']} says the {host['words']} has nothing in it: O, the zero, "
                                           "is nothing, put inside")
        out.append(b)
    return out


def _is_bare_o(leaf):
    """Whether `leaf` is the letter O with no clue words of its own."""
    return "op" not in leaf and "words" not in leaf and not leaf.get("unchecked") and leaf.get("gives") == "O"


#: The wording of an abbreviation gloss that cannot name an answer: none of its
#: fixed words ("standard", "abbreviation") is in it.
ABBREVIATION_GLOSS_PLAIN = "{gives} stands for {words}"


def unname_derived_block_text(blocks, tree, answer):
    """Blocks whose DERIVED abbreviation gloss names the answer, with the gloss
    reworded: text the run never wrote, so the first check's 'block note names
    the answer' would send it to rewrite something it cannot see. "ST is a
    standard abbreviation for street" on a clue whose answer is STANDARD (or
    ABBREVIATION) becomes "ST stands for street" (annotate audit 10-24/25: 3 of
    9 refusals that survived the note mend). A note the run wrote is left to
    the check."""
    if not tree or not answer:
        return blocks
    from find_answer_leaks import says
    glosses = {}
    for node, _ in _walk(tree):
        if "op" not in node and not node.get("note") and (g := abbreviation_gloss(node)):
            glosses[g] = ABBREVIATION_GLOSS_PLAIN.format(
                gives=node["gives"], words=g.split(" abbreviation for ", 1)[1])
    out = []
    for b in blocks:
        note = b.get("note")
        if note in glosses and says(note, answer) and not says(glosses[note], answer):
            b = {**b, "note": glosses[note]}
        out.append(b)
    return out


def name_clue_words_in_indicator_notes(v):
    """An indicator note may point at a block's clue words but never its
    letters (the indicators rung comes first): "the other letters go around
    the H" becomes "... around the “hospital”". Each capitalised word of a note
    that spells a block's letters is swapped, in the view, for the clue words
    that block parses, so the first check's 'gives away the letters' does not
    send the run back to reword it. Letters of the answer have no block to
    point at and are left for the check to name."""
    import validate_annotations as V
    for ind in v.get("indicators") or []:
        note = ind.get("note")
        if not note:
            continue
        for w in dict.fromkeys(V.letters_given_in(note, v)):
            frag = next((b["clueFragment"] for b in v.get("blocks") or []
                         if _letters(b.get("gives")).upper() == w and b.get("clueFragment")), None)
            if frag:
                note = re.sub(rf"\b{w}\b", lambda m: f"“{frag}”", note)
        ind["note"] = note


def view_puzzle(puzzle, problems=None):
    """The puzzle as every reader takes it: `series` and `name` derived,
    `prize`/`title`/`label` folded into the name, and each annotation
    replaced by view(). An annotation whose tree does not give its answer is
    left out, and (where, message) appended to `problems` when given. A view
    comes back as it is (it has `series`, which a file never stores), so
    view_puzzle(view_puzzle(p)) is view_puzzle(p)."""
    import puzzle_schema
    import series
    import wordplay
    if "series" in puzzle:
        return puzzle

    def viewed(where, held, ann):
        try:
            return view(ann, held, puzzle)
        except (wordplay.WordplayError, KeyError, TypeError, ValueError, StopIteration) as e:
            if problems is not None:
                problems.append((where, f"{type(e).__name__}: {e}" if not isinstance(
                    e, wordplay.WordplayError) else str(e)))
            return None
    seen = {where: viewed(where, held, ann) for where, held, ann in puzzle_schema.annotations(puzzle)}

    def holder(h, where):
        if "annotation" not in h:
            return h
        out = {k: v for k, v in h.items() if k != "annotation"}
        if seen.get(where) is not None:
            out["annotation"] = seen[where]
        return out
    out = {}
    for k, v in puzzle.items():
        if k in puzzle_schema.NAME_KEYS:
            continue
        out[k] = v
        if k == "number":
            out["series"] = series.parse_id(puzzle["id"])[0]
            out["name"] = series.display_name(puzzle)
    entries = []
    for i, e in enumerate(puzzle.get("entries") or []):
        x = dict(holder(e, f"$.entries[{i}].annotation"))
        for key in FURTHER:
            if e.get(key):
                x[key] = [holder(h, f"$.entries[{i}].{key}[{k}].annotation") for k, h in enumerate(e[key])]
        entries.append(x)
    out["entries"] = entries
    if puzzle.get("offGrid"):
        out["offGrid"] = [holder(h, f"$.offGrid[{k}].annotation") for k, h in enumerate(puzzle["offGrid"])]
        for k, h in enumerate(out["offGrid"]):
            if h.get("alsoAnswers"):
                out["offGrid"][k] = {**h, "alsoAnswers": [holder(x, f"$.offGrid[{k}].alsoAnswers[{n}].annotation")
                                                          for n, x in enumerate(h["alsoAnswers"])]}
    return out


# ---------- the model's shape: what an annotate run writes ----------
# A run writes one line of wordplay per clue, not the stored tree: `def` (the
# definition's clue words, or a list of two for a double definition), `wp`
# (tools/wordplay.py's expression; left out for a double definition) and
# `notes` keyed by the words of any span: a definition, an indicator, a leaf
# (`#2` for a repeat, a bare piece's letters for a piece with no words).
# from_model() turns it into the stored annotation, checking the letters.

# Keys the model shape passes through as they are (the stored annotation's own).
MODEL_PASS = ("definedByPreamble", "wordplayOnly", "andLit", "explanation", "features", "hiddenLetter", "alteration",
              "wordplaySource", "definitionSource", "removedWord", "answerIsThis")
MODEL_KEYS = ("def", "wp", "notes", "answer") + MODEL_PASS
# The `features` flags from_model writes in as false when the model left them out.
FEATURE_DEFAULTS = {"aptDefinition": False}
# A flag no longer asked or stored (nothing reads it; its values from 2026-11-04 were wrong). A run
# mid-flight may still write it: nest() drops it, and drop_retired_flags() takes it from a puzzle
# being written, so a file loses it the next time it is rewritten.
RETIRED_FLAGS = ("answerInScene",)
# The flags a run answers on every clue, a no too (annotate_check.unflagged asks for one left out).
# From 2026-11-04 to 12-08 the prompt said to leave out a no, to save output: the
# question stopped being asked, and witty clues flagged fell by half to two thirds.
ASKED_FLAGS = ("joke", "aptDefinition")
NO_JOKE = "none"      # how a run writes "no joke"; stored as no `joke` key
# The model writes the explanation's sentences and the feature flags in the
# clue object itself, one level less to write (~42 characters a clue, 7% of
# an annotation write); nest() files them under the stored blocks. A clue
# still nesting them (a run mid-flight, an old bag) is taken as it is.
# The optional ones are answered on every clue, `"none"` for a no, and a "none" is not stored: while
# a no could be left out (from 2026-11-04) the yeses went missing with it.
NONE_KEYS = ("walkthrough", "misdirectedWord")
NESTED = {"explanation": ("surface", "walkthrough", "definitionFit"),
          "features": ("misdirectedWord", "joke", "aptDefinition")}


def nest(m):
    """Model clue `m` with its flat sentences and flags moved under
    `explanation` and `features` (a flat key wins over the same key nested)."""
    out = {k: v for k, v in m.items()
           if k not in RETIRED_FLAGS and not any(k in ks for ks in NESTED.values())}
    if isinstance(out.get("features"), dict):
        out["features"] = {k: v for k, v in out["features"].items() if k not in RETIRED_FLAGS}
    for block, ks in NESTED.items():
        flat = {k: m[k] for k in ks if k in m}
        # A double definition's model writes one definitionFit sentence per def, as a list of
        # strings (annotate audit 11-16: 6 clues in one session refused by the schema): join them.
        if isinstance(flat.get("definitionFit"), list) and flat["definitionFit"] \
                and all(isinstance(s, str) and s.strip() for s in flat["definitionFit"]):
            flat["definitionFit"] = " ".join(s.strip() for s in flat["definitionFit"])
        if flat and (out.get(block) is None or isinstance(out[block], dict)):
            out[block] = {**(out.get(block) or {}), **flat}
        for k in NONE_KEYS:
            said = out[block].get(k) if isinstance(out.get(block), dict) else None
            if isinstance(said, str) and said.strip().rstrip(".").lower() == "none":
                out[block] = {k2: v for k2, v in out[block].items() if k2 != k}
    return out


def drop_retired_flags(puzzle):
    """`puzzle` with every RETIRED_FLAGS key taken out of each clue's `features` (and each
    further clue's of a light), in place; how many keys went. The one place a write drops them."""
    n = 0
    for e in puzzle.get("entries") or ():
        for h in clues_of(e):
            a = h.get("annotation") if isinstance(h, dict) else None
            f = a.get("features") if isinstance(a, dict) else None
            if isinstance(f, dict):
                for k in RETIRED_FLAGS:
                    if k in f:
                        del f[k]
                        n += 1
    return n


def flatten(m):
    """Model clue (or patch) `m` with `explanation` and `features` lifted into
    it, as the run writes it; a block holding a key of neither stays nested."""
    out = dict(m)
    for block, ks in NESTED.items():
        inner = out.get(block)
        if isinstance(inner, dict) and set(inner) <= set(ks):
            del out[block]
            out.update({k: v for k, v in inner.items() if k not in m})
    return out
# Keys a model-shape clue may not carry: view() derives them from `wp`.
DERIVED_KEYS = ("type", "blocks", "definitions", "indicators", "linkWords", "assembly", "markAt")


def is_model(ann):
    """Whether `ann` is in the model's shape, not a stored annotation: it has
    `def` or `wp` (which a stored one never has), or has neither a stored
    tree nor any derived key. A model clue with a stray derived key stays
    the model's, so from_model names it."""
    if not isinstance(ann, dict):
        return False
    if "def" in ann or "wp" in ann:
        return True
    return (not any(k in ann for k in DERIVED_KEYS + ("wordplay",))
            and any(k in ann for k in ("definedByPreamble", "wordplayOnly", "notes")))


def cryptic_wp_for_bare_def(m, clue):
    """The model clue `m` with the `wp` it left out written in, when it is a cryptic definition:
    ONE `def`, the clue's every word, and no `wp`. The one reading of that shape: a double
    definition has two `def`s, and a clue whose single def is the whole clue has no wordplay to
    be missing ("Nice place to keep cars?"). The run wrote the definition and its note and
    forgot the `cd([...])` leaf the prompt asks for; 48 of 48 'no `wp`: only a double definition'
    refusals of 12-12/13 were this (17 sessions a day). The note keyed by the def's words stays
    keyed so, and is now the leaf's. An `andLit` the clue carried is dropped: a clue with no
    wordplay is not &lit. None when the clue is not that shape (the apply names what is wrong):
    two defs, a def of part of the clue, another clue's wordplay, a preamble or a flag, or
    words the leaf would not parse."""
    if not isinstance(m, dict) or m.get("wp") not in (None, "", []):
        return None
    if any(m.get(k) for k in ("wordplaySource", "wordplayOnly", "definedByPreamble", "alteration")):
        return None
    raw = m.get("def")
    raw = raw if isinstance(raw, list) else [raw]
    if len(raw) != 1:
        return None
    text = raw[0].get("text") if isinstance(raw[0], dict) else raw[0]
    if (not isinstance(text, str) or not text or text != text.strip() or not clue
            or _letters(text) != _letters(clue) or re.search(r"[\[\]]|#\d+$", text)):
        return None
    try:
        wordplay.parse(f"cd([{text}])", clue)
    except wordplay.WordplayError:
        return None
    out = {k: v for k, v in m.items() if k != "wp"}
    out["wp"] = f"cd([{text}])"
    out.pop("andLit", None)
    return out


#: Words that make a note talk about the wordplay or the reading, or comment on the def, not say what
#: the words mean: such a note is not reused as the note of a definition.
_META_NOTE = re.compile(r"\b(?:phrases?|read|reads|reading|cut|cuts|split|divide[sd]?|clues?|says?|said|"
                        r"wordplay|letters?|described|describes|two (?:short )?words)\b", re.I)


def double_def_for_phrase_recut(m, clue, enumeration, answer=None):
    """The model clue `m` with a `phrase` reading that cuts the answer where the enumeration does
    (validate_shape_ops.phrase_recut) written as the double definition the refusal asks for: `def` a
    list of the one def and the phrase's clue words, in clue order, `wp` dropped, each with a note the
    submission already gives (nothing written). The phrase words keep their own note; the def, with no
    note of its own, takes the clue's `definitionFit` (how that def means the answer), which stays where
    it is. A note that talks about the wordplay or the reading (_META_NOTE) or names the answer is not
    reused. None unless the shape is unambiguous: the whole `wp` is that one phrase with no indicator,
    one plain `def`, both stretches found once in the clue and apart. Else the refusal stands."""
    if not isinstance(m, dict) or not isinstance(m.get("wp"), str) or not isinstance(clue, str):
        return None
    if any(m.get(k) for k in ("wordplaySource", "wordplayOnly", "definedByPreamble", "alteration")):
        return None
    try:
        tree = wordplay.parse(m["wp"], clue)
    except wordplay.WordplayError:
        return None
    counts = [int(n) for n in re.findall(r"\d+", str(enumeration or ""))]
    if (tree.get("op") != "phrase" or tree.get("unchecked") or tree.get("indicators") or not counts
            or [len(x) for x in str(tree.get("reading") or "").split()] != counts):
        return None
    raw = m.get("def")
    raw = raw[0] if isinstance(raw, list) and len(raw) == 1 else raw
    d = raw.get("text") if isinstance(raw, dict) else raw
    words = (tree.get("parts") or [{}])[0].get("words")
    notes = m.get("notes")
    if not (isinstance(d, str) and isinstance(words, str) and isinstance(notes, dict)) \
            or _letters(d) == _letters(words):
        return None
    low = clue.lower()
    spans = []
    for text in (d, words):
        core = text.lower().strip(" ?!.,")
        i = low.find(core)
        if i < 0 or low.count(core) != 1:
            return None
        spans.append((i, i + len(core), text))
    spans.sort()
    if spans[0][1] > spans[1][0]:
        return None

    def usable(note):
        return (isinstance(note, str) and note.strip() and not _META_NOTE.search(note)
                and not (answer and re.search(r"\b" + r"\W*".join(map(re.escape, _letters(answer).lower())) + r"\b",
                                              note.lower())))

    def note_of(text):
        found = [v for k, v in notes.items() if _letters(k) == _letters(text) and v]
        return found[0] if len(found) == 1 else None

    gloss = m.get("definitionFit")
    kept = {words: note_of(words), d: note_of(d) or (gloss if isinstance(gloss, str) else None)}
    if not all(usable(v) for v in kept.values()):
        return None
    out = {k: v for k, v in m.items() if k not in ("wp", "andLit")}
    out["def"] = [t for _, _, t in spans]
    out["notes"] = {t: kept[t] for _, _, t in spans}
    return out


def from_model(m, entry, puzzle=None):
    """The stored annotation for one clue in the model's shape, its
    wordplay evaluated against the answer (the entry's `alteration.from`
    where the preamble alters it). Raises wordplay.WordplayError, worded for
    the run to act on: a word not in the clue, a note naming no span, an
    unknown key, a parse whose letters are not the answer (naming the node)."""
    import definitions as D
    import wordplay
    m = nest(m)
    unknown = sorted(set(m) - set(MODEL_KEYS))
    if unknown:
        hint = ""
        if set(unknown) & set(DERIVED_KEYS):
            hint = (": write `def`, `wp` and `notes` (annotate_prompt.md's Schema); the clue "
                    "type, link words, indicators' `for`, blocks and assembly are worked out from `wp`")
        raise wordplay.WordplayError(f"unknown key{'s' if len(unknown) > 1 else ''} "
                                     f"{', '.join(unknown)}{hint}")
    entry = dict(entry or {})
    if isinstance(m.get("alteration"), dict):
        entry["alteration"] = m["alteration"]
    if isinstance(m.get("wordplaySource"), str) and m["wordplaySource"]:
        entry["wordplaySource"] = m["wordplaySource"]
    elif "wordplaySource" in m:
        raise wordplay.WordplayError("`wordplaySource` is the id of the entry whose printed clue holds "
                                     "this clue's wordplay (\"14-across\"), a string")
    if isinstance(m.get("definitionSource"), str) and m["definitionSource"]:
        entry["definitionSource"] = m["definitionSource"]
    elif "definitionSource" in m:
        raise wordplay.WordplayError("`definitionSource` is the id of the entry whose printed clue holds "
                                     "this clue's definition (\"14-across\"), a string")
    if shares_light(entry) and not _letters(m.get("answer")):
        raise wordplay.WordplayError(f"the light holds the answers of {1 + len(entry['alsoClued'])} clues together: give "
                                     f"this clue's own as `answer`")
    entry = as_read(entry, puzzle, m)    # both sources one entry: the whole clue is printed there
    clue = ((entry or {}).get("clue") or {}).get("text") or ""
    if entry.get("definitionSource") and entry.get("wordplaySource") and not D.both_elsewhere(puzzle):
        raise wordplay.WordplayError("an entry with a `definitionSource` builds its wordplay from its own clue: "
                                     "leave out `wordplaySource` (or, where the preamble says clues are wrongly "
                                     "numbered, name in both the one entry whose number the whole clue is printed at)")
    wclue, kept = wordplay_clue(entry, puzzle)
    dclue = definition_clue(entry, puzzle)
    held_here = held_definitions(entry, puzzle) if puzzle else []
    if not entry.get("wordplaySource") and not entry.get("definitionSource"):
        m = cryptic_wp_for_bare_def(m, clue) or m
    raw_defs = m.get("def")
    raw_defs = [] if raw_defs is None else raw_defs if isinstance(raw_defs, list) else [raw_defs]
    defs = [dict(d) if isinstance(d, dict) else {"text": d} for d in raw_defs]
    if any(not isinstance(d.get("text"), str) or not d["text"] for d in defs):
        raise wordplay.WordplayError("`def` is the definition's clue words, a string (or a list "
                                     "of two for a double definition)")
    for d in defs:
        d["_raw"] = d["text"]      # as the model wrote it: place() may respell it to the clue's run
    if defs:
        try:
            defs = D.place(defs, dclue)
        except ValueError as e:
            raise wordplay.WordplayError(f"{e}; write that def as {{\"text\": ..., \"at\": <offset>}}") from None
    if not isinstance(m.get("notes", {}), dict):
        raise wordplay.WordplayError("`notes` is an object keyed by span words")
    notes = dict(m.get("notes") or {})
    wps = m.get("wp")
    if isinstance(wps, list):
        if not wps or not all(isinstance(w, str) and w.strip() for w in wps):
            raise wordplay.WordplayError("`wp` is one expression, or a list of expressions when the clue "
                                         "builds the answer twice from different words (each a string)")
        # Four only where a preamble makes each clue three clues and this one has no definition
        # (validate_shape_ops.also_route_errors, which knows the puzzle's grants, holds the rest to three).
        if len(wps) > (4 if m.get("definedByPreamble") is True else 3):
            raise wordplay.WordplayError("`wp` as a list holds at most three expressions, one per way the "
                                         "clue builds the answer")
    else:
        wps = [wps]
    # a charade's order word written as `+ +<after>` or a prefix `+<after>(a, b)`:
    # said the way the parser takes it, when that parses (translate still checks it)
    wps = [mend_charade_order(w) for w in wps]
    wp = wps[0]
    if len(wps) > 1 and entry.get("wordplaySource"):
        raise wordplay.WordplayError("`wp` is a list, but this clue's wordplay is another clue's "
                                     "(`wordplaySource`): write one expression")
    names = set()
    for w in wps:
        if w:
            names |= {re.sub(r"#\d+$", "", s[k]) for s, k in wordplay._spans(wordplay.parse(w), True)}
    for d in defs:
        raw = d.pop("_raw", d["text"])
        if raw != d["text"] and raw in notes and raw not in names and d["text"] not in notes:
            # the model keyed the note by the def as it wrote it; place() has since put the
            # clue's own run there (a stray mark or OCR slip in the clue: "Some. American
            # Indians"), so the note is keyed by the words the def now has
            notes[d["text"]] = notes.pop(raw)
        if d["text"] in notes and d["text"] not in names:
            d["meaning" if len(defs) > 1 else "note"] = notes.pop(d["text"])
        elif not wp:
            # no wordplay to key a note to: a key that is a def's text up to case and
            # edge punctuation ("Bread," for "bread") is that def's note
            norm = lambda s: re.sub(r"^\W+|\W+$", "", s).casefold()
            hit = [k for k in notes if norm(k) == norm(d["text"])]
            if len(hit) == 1:
                d["meaning" if len(defs) > 1 else "note"] = notes.pop(hit[0])
    if not wp:
        mend_def_notes(defs, notes)
    out = {}
    if defs:
        out["definitions"] = defs
    for k in ("definedByPreamble", "wordplayOnly", "andLit", "answerIsThis"):
        if k in m:
            out[k] = m[k]
    display = display_answer(entry, puzzle) if entry.get("solution") else None
    if m.get("answer"):
        if display is not None and _letters(m["answer"]) != _letters(display):
            raise wordplay.WordplayError(f"answer {m['answer']!r} is not the grid's {display!r}; "
                                         f"leave `answer` out unless it corrects a (MODEL) answer "
                                         f"or spells one with an apostrophe or accent")
        # Word breaks and hyphens are the enumeration's, never the model's: a
        # model's WAR PAINT against a printed (8) is WARPAINT, and is no spelling.
        said = spaced(m["answer"], entry, puzzle)
        if shares_light(entry) or display is None or said.casefold() != spaced(display, entry, puzzle).casefold():
            out["spelling"] = said
    if wp:
        want = alteration_from(entry, puzzle) or out.get("spelling") or display
        if entry.get("wordplaySource"):
            # the wordplay's words are the source clue's: its definition is off limits, ours is not
            taken = [(at, at + len(t)) for at, t in kept]
        else:
            taken = [(d["at"], d["at"] + len(d["text"])) for d in defs if not entry.get("definitionSource")]
            taken += [(at, at + len(t)) for at, t in held_here]
        per_route = route_notes(wps, notes)
        out["wordplay"] = wordplay.translate({"wp": wp, "notes": per_route[0]}, wclue, want, taken, D.respell, lost=bool(m.get("answerIsThis")))
        # A note that only says the table's abbreviation is derivable: dropped,
        # not refused, since view() shows the same gloss from the table.
        strip_abbreviation_notes(out["wordplay"])
        if not entry.get("wordplaySource") and not entry.get("definitionSource"):
            fill_palindrome_fodder(out["wordplay"], defs, want)
        drop_vacuous_sound(out["wordplay"])
        merge_sounded_charade(out["wordplay"], wclue)
        hear_the_clue_word(out["wordplay"])
        # A second way the clue builds the answer, from words the first route does not use: each
        # route is placed beside the earlier routes' words, so a word in both takes another copy.
        # (An indicator two anagram routes share has only one copy to take; the retry places it
        # there, and the validator holds the pair to the one shape that allows it.)
        for w, route_note in zip(wps[1:], per_route[1:]):
            used = list(taken) + [(at, at + len(t)) for tr in trees(out) for at, t in tree_spans(tr)]
            try:
                tree = wordplay.translate({"wp": w, "notes": route_note}, wclue, want, used, D.respell)
            except wordplay.WordplayError:
                tree = wordplay.translate({"wp": w, "notes": route_note}, wclue, want, taken, D.respell)
            strip_abbreviation_notes(tree)
            drop_vacuous_sound(tree)
            merge_sounded_charade(tree, wclue)
            hear_the_clue_word(tree)
            out.setdefault(ALSO, []).append(tree)
    elif notes:
        raise wordplay.WordplayError(
            f"notes {sorted(notes)} name no definition, and there is no `wp`: a note is keyed by "
            f"a `def`'s exact text ({[d['text'] for d in defs]}) or by a span of `wp`; "
            f"re-key each note to a def's text, or write the `wp` the notes belong to")
    elif len(defs) < 2 and not m.get("definedByPreamble"):
        raise wordplay.WordplayError(
            f"no `wp`: only a double definition (two `def`s) has no wordplay, and this clue has "
            f"{'one `def`' if defs else 'no `def`'}. Write its `wp`, or a second `def` if it is a double "
            f"definition; a cryptic definition is `def` the whole clue ({clue!r}) with `wp` "
            f"`cd([<the clue's words>])` and a note")
    for k in ("explanation", "features", "hiddenLetter", "alteration", "wordplaySource", "definitionSource", "removedWord"):
        if k in m:
            out[k] = m[k]
    if "explanation" in out and "features" not in out:
        out["features"] = {}    # a written clue with every flag null or false, all left out
    if isinstance(out.get("features"), dict):
        w = out["features"].get("misdirectedWord")
        if isinstance(w, str) and re.search(r"#\d+$", w.strip()):
            # "just#2": the model numbered the word's occurrence; the word is what is stored
            out["features"] = {**out["features"], "misdirectedWord": re.sub(r"#\d+$", "", w.strip())}
        joke = out["features"].get("joke")
        if joke is False or isinstance(joke, str) and joke.strip().lower() in (NO_JOKE, "no", "false", ""):
            out["features"] = {k: v for k, v in out["features"].items() if k != "joke"}
        elif joke is True:
            out["features"] = {**out["features"], "joke": "pun"}    # a yes with no kind: nearly all are puns
        # The stored block keeps every flag (validate_features: missing != false).
        out["features"] = {**out["features"], **{k: v for k, v in FEATURE_DEFAULTS.items()
                                                 if k not in out["features"]}}
    return out


def refuse_bare_repeated_indicator(ann, entry, puzzle=None):
    """For a FRESH annotation only (a model's `wp` just translated; never a stored or mechanically
    repaired tree, which from_model and the fixers still accept): raise wordplay.WordplayError when a
    repeated indicator was written bare and another copy sits better beside its fodder. The run names
    the copy (`<in#1>`, `<in#2>`); either answer passes, nothing is moved for it."""
    import indicator_doubt
    import wordplay
    entry = as_read(entry, puzzle, ann)
    if not isinstance(ann, dict) or not ann.get("wordplay") or entry.get("wordplaySource"):
        return
    entry = {**entry, **{k: ann[k] for k in ("definitionSource",) if k in ann and not whole_source(ann)}}    # a fresh annotation still carries it
    wclue = wordplay_clue(entry, puzzle)[0]
    taken = [(d["at"], d["at"] + len(d["text"])) for d in ann.get("definitions") or []
             if "at" in d and not entry.get("definitionSource")] + [(at, at + len(t)) for at, t in held_definitions(entry, puzzle)]
    if why := indicator_doubt.choice_message(ann["wordplay"], wclue, taken):
        raise wordplay.WordplayError(why)


def mend_charade_order(wp):
    """`wp` with a charade's order word said the way the parser takes it (`+ +<after>`, or a prefix
    `+<after>(a, b)`), when that parses; translate still checks it. Anything else comes back as it was."""
    import wordplay
    if isinstance(wp, str) and "+" in wp:
        try:
            wordplay.parse(wp)
        except wordplay.WordplayError:
            mended = wordplay.mend_charade_indicator(wp)
            if mended:
                try:
                    wordplay.parse(mended)
                    return mended
                except wordplay.WordplayError:
                    pass
    return wp


def route_notes(wps, notes):
    """`notes` divided between the clue's routes, one dict a route, each keyed as that route's own
    expression repeats words. The model writes one `notes` for the clue, a repeated word's second
    copy `word#2` whichever route it is in; a note naming no route's span stays with the first,
    where translate refuses it. Pops what it gives out of `notes`."""
    import wordplay
    if len(wps) == 1:
        return [notes]
    per = [{} for _ in wps]
    overall = {}
    for r, w in enumerate(wps):
        local = {}
        for span, key in wordplay._spans(wordplay.parse(w), True):
            base = re.sub(r"#\d+$", "", span[key])
            overall[base] = overall.get(base, 0) + 1
            local[base] = local.get(base, 0) + 1
            for k in (span[key], base if overall[base] == 1 else f"{base}#{overall[base]}"):
                if k in notes:
                    per[r][base if local[base] == 1 else f"{base}#{local[base]}"] = notes.pop(k)
                    break
    per[0].update(notes)
    return per


def mend_def_notes(defs, notes):
    """Notes left over on a clue with no `wp`, mended in place when only one reading fits
    (the 'name no definition' refusals, annotate audit 11-19: 27 sessions).

    `word#2` is the second def reading `word` (a double definition that repeats a word);
    and once every def has its own note, what is left is stale (a patch that dropped the
    `wp` leaves its span notes in the merge) and adds nothing, so it is dropped."""
    key = "meaning" if len(defs) > 1 else "note"
    for k in [k for k in notes if re.fullmatch(r".+#\d+", k)]:
        base, n = k.rsplit("#", 1)
        same = [x for x in defs if x["text"].casefold() == base.casefold()]
        if len(same) >= int(n) and key not in same[int(n) - 1]:
            same[int(n) - 1][key] = notes.pop(k)
    if notes and defs and all(key in d for d in defs):
        notes.clear()


def fill_palindrome_fodder(tree, defs, want):
    """pal<ind>() over a clue with one definition: the definition's own words are the
    palindrome ("Bread, either way" NAAN; the clue's two halves are the same words), the
    one shape validate_annotations.in_definition allows a leaf to share. The empty pal()
    gives no block, so the check called the clue missing its blocks (16 of the 66
    'missing annotation field' refusals in the annotate audit 10-24/25). Its one part
    becomes that leaf, in place; the answer was already proved a palindrome."""
    if (isinstance(tree, dict) and tree.get("op") == "palindrome" and not tree.get("parts")
            and len(defs) == 1 and "at" in defs[0] and want):
        import wordplay
        leaf = {"words": defs[0]["text"], "at": defs[0]["at"], "gives": wordplay.letters(want)}
        if defs[0].get("note"):
            leaf["note"] = defs[0]["note"]
        tree["parts"] = [leaf]


def drop_vacuous_sound(tree):
    """spoon(sound([head]HAIR, HAIR), b) swaps onsets in written letters, so
    the sound() beside it hears nothing (HEARD equals SPELT): the run added it
    to satisfy the sound check, which then failed it as 'nothing was heard'.
    Replaced by its leaf, in place, when the spoon names no SPELT of its own.
    The taught forms are spoon(a, b) and spoon(a, b, SPELT), neither with a
    sound() round a leaf; a spoon that names its SPELT keeps its sound()."""
    if not isinstance(tree, dict):
        return
    parts = tree.get("parts") or []
    for i, p in enumerate(parts):
        if (tree.get("op") == "spoonerism" and "spelt" not in tree
                and isinstance(p, dict) and p.get("op") == "homophone"
                and len(p.get("parts") or []) == 1 and not p.get("indicators")):
            leaf = p["parts"][0]
            import wordplay
            if "op" not in leaf and _letters(wordplay.leaf_letters(leaf)) == _letters(p.get("spelt")):
                parts[i] = leaf
                continue
        drop_vacuous_sound(p)


def hear_the_clue_word(tree):
    """sound<ind>([Philip]FILIP, FILIP): a leaf whose clue words are ONE word and
    whose `gives` repeats the spelt answer has put the answer where the word said
    aloud belongs (annotate audit 11-22: 'soundsLike and gives are the same letters').
    The word heard is the clue's own word, so the leaf's `gives` becomes its
    letters ([Philip]PHILIP, FILIP). Several words, or a word already equal to
    the spelling, are left alone: nothing says what was heard there."""
    import wordplay
    if not isinstance(tree, dict):
        return
    parts = tree.get("parts") or []
    if tree.get("op") == "homophone" and tree.get("spelt") and len(parts) == 1:
        leaf = parts[0]
        words = leaf.get("words")
        if ("op" not in leaf and isinstance(words, str) and re.fullmatch(r"[^\W\d_]+['’]?s?", words.strip())
                and _letters(wordplay.leaf_letters(leaf)) == _letters(tree["spelt"])
                and _letters(words) != _letters(tree["spelt"]) and len(_letters(words)) > 2):
            leaf["gives"] = _letters(words)
        return
    for p in parts:
        hear_the_clue_word(p)


SOUND_LINK_WORDS = frozenset((
    "has", "have", "had", "to", "and", "with", "is", "are", "a", "an", "the", "of",
    "for", "gets", "get", "takes", "given", "plus", "then", "by"))


def merge_sounded_charade(tree, clue):
    """sound(A + B, SPELT) over leaves that sit side by side in the clue is
    one sound of the joined words: the single leaf [A B]ABGIVES the sound
    rung wants (soundsLike is a block field, and a charade has no one block to
    carry it). Merged in place, with a note joining the leaves' notes, so the
    run is not sent back to write what it already wrote. A charade with an
    indicator, a non-leaf part or a content word between them is left alone."""
    import wordplay
    if not isinstance(tree, dict):
        return
    parts = tree.get("parts") or []
    if tree.get("op") == "homophone" and len(parts) == 1 and parts[0].get("op") == "charade":
        leaves = parts[0].get("parts") or []
        ok = (len(leaves) > 1 and not parts[0].get("indicators")
              and all(isinstance(x, dict) and "op" not in x and x.get("words") and "at" in x
                      and not x.get("unchecked") and not x.get("select") for x in leaves))
        if ok:
            # Only spaces and punctuation between them ("Move silently, forbidden",
            # "solver, 'A stinker"): a clue word between is not the sound's.
            # A dash or colon is as little the sound's as a comma ("salary — very
            # little"); so is a bare link word ("clergyman has to raise voice"),
            # which the run's own fix spanned both times.
            ok = all(b["at"] >= a["at"] + len(a["words"])
                     and not [w for w in re.findall(
                         r"[^\W_]+", clue[a["at"] + len(a["words"]):b["at"]])
                         if w.lower() not in SOUND_LINK_WORDS]
                     for a, b in zip(leaves, leaves[1:]))
        if ok:
            first, last = leaves[0], leaves[-1]
            words = clue[first["at"]:last["at"] + len(last["words"])]
            gives = "".join(wordplay.leaf_letters(x) for x in leaves)
            notes = [x.get("note") or abbreviation_gloss(x) or article_gloss(x)
                     or f"{x['words']} gives {wordplay.leaf_letters(x)}" for x in leaves]
            parts[0] = {"words": words, "at": first["at"], "gives": gives,
                        "note": "; ".join(n.rstrip(". ") for n in notes)}
        return
    for p in parts:
        merge_sounded_charade(p, clue)


def to_model(ann):
    """A stored annotation in the model's shape (the prompt's worked
    examples, a run's existingAnnotations). Indicators on a definition and a
    double definition's `note` beside its `meaning` have no model form and
    are left out; an unchecked step renders as `?op(...)=LETTERS`."""
    import wordplay
    defs = ann.get("definitions") or []
    out = {}
    if defs:
        out["def"] = defs[0]["text"] if len(defs) == 1 else [d["text"] for d in defs]
    tree = ann.get("wordplay")
    if tree:
        out["wp"] = wordplay.render(tree)
        if ann.get(ALSO):    # a second way: `wp` is a list, one expression a route
            out["wp"] = [out["wp"]] + [wordplay.render(t) for t in ann[ALSO]]
    if ann.get("spelling"):
        out["answer"] = ann["spelling"]
    for k in ("definedByPreamble", "wordplayOnly", "andLit", "answerIsThis"):
        if k in ann:
            out[k] = ann[k]
    notes = {}
    for d in defs:
        n = d.get("meaning", d.get("note")) if len(defs) > 1 else d.get("note")
        if n:
            notes[d["text"]] = n
    if tree:
        seen = {}
        for one in trees(ann):      # one count over every route: route_notes divides it again
            for span, key in wordplay._spans(one, True):
                name = span[key]
                seen[name] = seen.get(name, 0) + 1
                # A note that only restates the abbreviation table is not one to copy.
                if span.get("note") and not restates_abbreviation(span):
                    notes[name if seen[name] == 1 else f"{name}#{seen[name]}"] = span["note"]
    if notes:
        out["notes"] = notes
    for k in ("explanation", "features", "hiddenLetter", "removedWord"):
        if k in ann:
            out[k] = ann[k]
    if isinstance(out.get("features"), dict):
        # Shown as the run writes it: the asked flags always, another default left out (from_model puts it back).
        out["features"] = {k: v for k, v in out["features"].items()
                           if k not in RETIRED_FLAGS
                           and (k in ASKED_FLAGS or not (k in FEATURE_DEFAULTS and v == FEATURE_DEFAULTS[k]))}
        out["features"].setdefault("joke", NO_JOKE)
    return flatten(out)
