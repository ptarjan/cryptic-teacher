"""Where each of an annotation's definitions sits in its clue.

An annotation's `definitions` is a list of {text, at, note}: `text` the clue
words verbatim, `at` their offset in the clue's `text` (its words; the
enumeration is kept apart) in Unicode code points, so that
clue[at:at + len(text)] == text. Writers give `text`; `place` fills `at`.

Most definitions occur once in their clue. When one occurs more than once,
`at` is the occurrence that, in order:

  1. stands as whole words (the "art" of "man's art", not of "Part"),
  2. does not overlap another definition of the same clue (a double
     definition's "Down" is not the one inside "as in Watership Down?"),
  3. touches the clue's start or end, with only spaces and punctuation
     between, since a definition sits at one end of a cryptic clue.

A text these leave ambiguous needs `at` written by hand; `place` refuses to
guess.
"""
import re
import groups
import preamble_grants
import damaged_print
from groups import entry_id
from unclued_counts import COUNT, NUMBER_WORDS


#: A preamble whose clues each hold a short definition of their own entry but belong, as a
#: whole, to another entry (Azed's "misplaced definition" specials): "Each clue contains a
#: one-word definition of the word required at the number where it stands but belongs as a
#: whole to a word of the same length elsewhere". The Listener calls the entry a light (1385), and may say
#: only where the definition's light stands and that the clue's answer goes elsewhere, reversed (2062). Or that "Across clues
#: contain a one-word clue to the light ..., but belong as a whole to" a longer word (2998), or "a clue, of one or more words,
#: to the light" (2729).
MISPLACED_DEFINITION = re.compile(
    r"(?is)\b(?:definition\s+of|one-word\s+clue\s+to|clue,?\s+of\s+one\s+or\s+more\s+words,?\s+to)\s+the\s+(?:word|answer|solution|entry|light)\b.{0,80}?\bbut\s+belongs?\s+as\s+a\s+whole\s+to\b"
    r"|\bclue\b.{0,60}?\bbelongs?\s+as\s+a\s+whole\s+to\s+(?:a|another)\s+(?:word|answer|entry|solution|light)\b"
    r"|\bdefinition\s+of\s+the\s+(?:word|answer|solution|light)\s+required\s+at\s+the\s+number\s+where\s+it\s+stands\b"
    r".{0,200}?\bin\s+the\s+diagram\s+elsewhere\b")

#: ...whose stray definition may be a phrase: "contains a word or phrase which defines the light required", "a clue, of one
#: or more words, to the light".
DEFINING_PHRASE = re.compile(r"(?i)\bwords?\s+or\s+phrases?\s+(?:which|that)\s+defines?\b"
                             r"|\bclue,?\s+of\s+one\s+or\s+more\s+words,?\s+to\b")


#: A preamble whose clues are running text (a "mini-review", a "couplet") that holds, for each of several
#: answers named by the clue numbers, a definition and a mixture of letters, with every other word filler
#: (Azed's mini-reviews and couplets): "Each 'mini-review' contains both a definition (one word or more) and
#: a mixture or reversal of the letters ... of the three answers indicated by the clue numbers". The
#: words between those indications are no link, so linkVocab has nothing to judge there. Or a joke or verse that
#: does so for its own answer alone (Listener 2273's crackers): "Each numbered clue contains both a definition (one
#: or two words) and the jumbled letters of the answer", or so for a run of neighbouring letters
#: (_CONSECUTIVE: Listener 3361's film reviews).
_CONSECUTIVE = r"\beach\s+contains?\s+a\s+definition\s+and\s+a\s+consecutive\s+letter\s+mixture\s+of\s+the\s+answer\b"
RUNNING_TEXT_DEVICE = re.compile(
    r"(?is)\bcontains?\s+both\s+a\s+definition\b(?:.{0,200}?\b(?:mixtures?|reversals?|anagrams?|jumbles?)\b"
    r".{0,160}?\bof\s+(?:the\s+)?(?:two|three|four|five|six|\d+)\s+answers\b"
    r"|[^.]{0,60}?\band\s+the\s+jumbled\s+letters\s+of\s+the\s+answer\b)"
    r"|" + _CONSECUTIVE)


def running_text_device(puzzle):
    """Whether the puzzle's preamble says each clue is running text hiding a definition and a letter mixture
    of every answer it names (RUNNING_TEXT_DEVICE). Only then are the clue's unfiled words no link words."""
    return bool(RUNNING_TEXT_DEVICE.search((puzzle or {}).get("preamble") or ""))


def consecutive_mixture_fault(puzzle, tree):
    """What is wrong with a clue's wordplay `tree` where the preamble says every clue holds a consecutive letter mixture of its
    answer (_CONSECUTIVE), or None. Its filler is judged by nothing else, so the mixture has to be shown: an anagram of
    one hidden run of the clue's letters and of no other piece."""
    if not re.search("(?i)" + _CONSECUTIVE, (puzzle or {}).get("preamble") or ""):
        return None
    parts = tree.get("parts") or [] if isinstance(tree, dict) and tree.get("op") == "anagram" else []
    if len(parts) == 1 and parts[0].get("op") == "hidden" and len(parts[0].get("parts") or ()) == 1:
        return None
    return ("the preamble says each clue holds a consecutive letter mixture of the answer, so the wordplay is an anagram of one "
            "hidden run of the clue's letters: ana(hid([its words]THERUN))")


#: "Half the remaining clues each contain a definition and a letter mixture" (Listeners 3146, 3322): the two sit
#: in a sentence whose other words are surface. It says so of some clues, which their grant names. Listener 2002 says between
#: the two how long a definition may be ("include a definition which consists mostly of one word, but may have up to six
#: consecutive words, and a mixture of the letters of the light"), and 1644 in brackets ("include a definition (generally of
#: two or more words) and a 'hidden mixture'").
MIXTURE_CLUE = re.compile(r"(?i)\b(?:contains?|includes?)\s+a\s+definition\s+(?:(?:\([^()]{1,60}\)\s+)?and\s+a\s+(?:letter|['‘\"“]?hidden)\s+mixture\b"
                          r"|which\b[^.;:]{1,120},\s+and\s+a\s+mixture\s+of\s+the\s+letters\s+of\s+the\s+(?:light|answer)\b)")


def mixture_clue(puzzle, eid):
    """Whether a grant of clue `eid` quotes the preamble saying it holds a definition and a letter mixture
    (MIXTURE_CLUE). Only then are that clue's unfiled words no link words."""
    return any(MIXTURE_CLUE.search(g.get("words") or "") for g in preamble_grants.of_entry(puzzle or {}, eid))


#: How the sentence that says so opens where it speaks of one list only: "Across clues contain a one-word definition of the
#: light to be entered at that number, but belong as a whole to ... Down clues are normal" (Listener 3293).
ONE_LIST = re.compile(r"(?i)\s*(?:(?:all|the)\s+)*(across|down)\s+clues?\b")


def misplaced_definitions(puzzle, eid=None):
    """Whether the puzzle's preamble says each clue's definition of its own entry is a stray
    word inside a clue that belongs to another entry. Such a definition is not at an end of
    its clue: the clue's own definition and wordplay build a different answer (the entry's
    `wordplaySource`), and the entry's own definition is the one word the setter put in.
    With `eid`, whether it says so of that entry's clue: a preamble may say it of the across clues alone.
    A puzzle whose hints are filed by the other reading of such a preamble (Listener 2386: each whole clue taken from the
    number it is printed at, annotation.whole_source) is judged by that one."""
    preamble = (puzzle or {}).get("preamble") or ""
    if not (m := MISPLACED_DEFINITION.search(preamble)):
        return False
    if any(e.get("wordplaySource") and e.get("wordplaySource") == e.get("definitionSource") for e in puzzle.get("entries") or ()):
        return False
    said = ONE_LIST.match(preamble, preamble.rfind(".", 0, m.start()) + 1)
    return eid is None or not said or eid.endswith("-" + said[1].lower())


def misplaced_phrases(puzzle):
    """Whether a misplaced_definitions() preamble lets the stray definition be a phrase, not one word."""
    return misplaced_definitions(puzzle) and bool(DEFINING_PHRASE.search(puzzle["preamble"]))


def misplaced_beside(puzzle):
    """How many clues a misplaced_definitions() preamble leaves normal, where it counts the ones it speaks of (Listener 3602: "Twenty-six
    of the entries ... The clues to these entries contain a one-word definition"), else 0. The count is its `definitionAnywhere` grant's."""
    counts = [g["count"] for g in puzzle.get("preambleGrants") or () if preamble_grants.DEFINITION_ANYWHERE in (g.get("grants") or ()) and g.get("count")]
    return len(puzzle["entries"]) - sum(counts) if counts and misplaced_definitions(puzzle) else 0


def misplaced_owed(puzzle):
    """What a misplaced_definitions() puzzle's solve owes as a definition, for its packet and its refusals."""
    phrases = misplaced_phrases(puzzle)
    grown = re.search(r"(?i)\b(?:longer|augmented)\b", puzzle["preamble"])
    return (f"definition: the {'word or words' if phrases else 'one word'} in this light's own printed clue that "
            f"define{'' if phrases else 's'} the light; "
            + ("the longer word is defined by another across clue" if grown else "the clue as a whole is another light's"))


#: A preamble whose clues are running text holding a definition and a jumble of the answer's letters, the two
#: in no fixed order (Genius 99, "Each clue, presented in the form of a 10, contains a definition and a jumble
#: of the letters of the solution"; Listener 4066, "a definition of the answer and a consecutive jumble of its
#: letters"; Canberra 900703, "a definition (one word or more) and a mixture of the letters of the required
#: answer"): the definition may stand anywhere in the clue, not at an end. Or one that says
#: the clue to the entry "may appear at any point in the clue-sentence, even in the middle of one of the other
#: clues" (Listener 2284): the same licence, worded as a position.
DEFINITION_ANYWHERE = re.compile(
    r"(?is)\bcontains?\s+(?:a\s+definition|definitions)\s+(?:\([^()]{1,40}\)\s+)?(?:of\s+(?:the|their|its)\s+(?:solutions?|answers?)\s+)?and\s+"
    r"(?:a\s+)?(?:(?:consecutive|hidden)\s+)?(?:jumble|mixture|scramble)s?\s+of\s+"
    r"(?:(?:the\s+letters\s+of\s+)?(?:the|their)\s+(?:required\s+)?(?:solution|answer)s?|its\s+letters)\b"
    r"|\bmay\s+(?:appear|occur|come|stand|sit|be\s+found)\s+(?:at\s+|in\s+)?any\s+(?:point|place|position)\s+"
    r"(?:in|within)\s+the\s+clue(?:[-\s]+sentence)?\b")


#: A preamble whose clues are themselves anagrams (Listener 495: "The original clues have, with the exception of a few words been
#: turned into anagrams"): the printed words are out of their order, so the place of a definition among them says nothing. Not one
#: whose clues hold a jumbled word, or are anagrams of their answers: those clues still read in order.
CLUES_JUMBLED = re.compile(
    r"(?is)\bclues\s+(?:have|had|were|are)\b[^.;]{0,60}?\b(?:been\s+)?(?:turned|made|converted|changed|transformed)\s+into\s+anagrams\b(?!\s+of\b)"
    r"|\bclues\s+(?:have\s+(?:all\s+)?been|are\s+all|were\s+all)\s+anagrammed\b")


def definition_anywhere(puzzle, eid):
    """Whether the definition of the clue `eid` is not held to an end of it: the preamble says each clue holds its
    definition and a jumble of the answer's letters in running text (DEFINITION_ANYWHERE), or that the clues are
    themselves anagrams (CLUES_JUMBLED), or `preambleGrants`
    gives the entry `definitionAnywhere`, or `partnerClue`: a text that is two clues run together has its own
    definition ending where the partner's clue begins (Listener 2629)."""
    preamble = (puzzle or {}).get("preamble") or ""
    return bool(DEFINITION_ANYWHERE.search(preamble) or CLUES_JUMBLED.search(preamble)) \
        or preamble_grants.allows(puzzle, preamble_grants.DEFINITION_ANYWHERE, eid) \
        or preamble_grants.allows(puzzle, preamble_grants.PARTNER_CLUE, eid)


#: A preamble that puts a clue's definition in another clue's sentence while the wordplay stays home (Listener 2310:
#: "the subsidiary indications lead to the answer to be entered at the clue-number, but the definition belongs to
#: another word of the same length elsewhere in the diagram"): the mirror of a wordplay swap. Only such a preamble lets
#: an entry file a `definitionSource` (puzzle_integrity.check_definition_sources, validate_annotations).
DEFINITION_ELSEWHERE = re.compile(
    r"(?is)\bdefinitions?\b[^.;]{0,40}?\b(?:belongs?|refers?|relates?)\s+to\s+(?:another|a\s+different)\s+"
    r"(?:word|answer|clue|light)\b")

#: A preamble whose clues hold the definition of one other entry and the wordplay of a third (Listener 3105: "Each clue
#: contains a definition and a subsidiary indication, but these are both misplaced and relate to two other entries
#: elsewhere"). An entry there names two different clues in `definitionSource` and `wordplaySource`, of any length.
BOTH_ELSEWHERE = re.compile(
    r"(?is)\bdefinition\b[^.;]{0,80}?\bboth\s+misplaced\b[^.;]{0,40}?\btwo\s+(?:other|different)\s+(?:entries|answers|lights|words|clues)\b")


#: A preamble whose definitions have each moved on by one clue: "The definition in 29 of the clues has fallen down to the next clue in
#: that set (with 1 following 34). The answer for each of these must be entered with one letter misprinted" (Listener 3816). The set is the
#: 29, so a definition passes over the other clues, which have none, and the last goes round to the first.
FALLEN = re.compile(rf"\bdefinitions?\s+(?:in|of|from)\s+{COUNT}\s+(?:of\s+the\s+)?clues\b[^.;]{{0,30}}?\b(?:fallen|dropped|slipped|slid|moved)\s+"
                    r"(?:down\s+|on\s+)?(?:in)?to\s+the\s+(?:next|following)\s+clue\s+in\s+that\s+set\b", re.I)
#: What tells that set in a solved grid: "The answer for each of these must be entered with one letter misprinted".
EACH_MISPRINTED = re.compile(r"\b(?:answers?|solutions?)\s+(?:for|to|of|in)\s+(?:each|all)\s+of\s+these\b[^.;]{0,30}?\bentered\s+with\s+(?:one|a)\s+letter\s+misprinted\b", re.I)


def fallen(puzzle):
    """How many clues' definitions the puzzle's preamble says have fallen to the next clue of their set (FALLEN), or None."""
    said = FALLEN.search(preamble_grants.stated(puzzle or {}))
    return said and (int(said[1]) if said[1].isdigit() else NUMBER_WORDS[said[1].lower()])


def fallen_near(puzzle, eid):
    """The clues that may hold the fallen definition of `eid`, before the set is known: the next in the page's order, round to
    the first, past as many as the clues that are not of the set."""
    listed = [entry_id(e) for e in groups.page_order(puzzle)]
    at = listed.index(eid)
    return [listed[(at + k) % len(listed)] for k in range(1, len(listed) - fallen(puzzle) + 2) if k % len(listed)]


def fallen_faults(puzzle):
    """[(entry id, what is wrong)] on a solved page of FALLEN: the answers misprinted in one letter are as many as the preamble
    says, and each one's `definitionSource` is the clue of the next of them, which no other clue's is."""
    import hidden_messages    # it imports this module's readers
    count = fallen(puzzle)
    if not count or not EACH_MISPRINTED.search(preamble_grants.stated(puzzle)) or not all(e.get("solution") for e in puzzle["entries"]):
        return []
    listed = groups.page_order(puzzle)
    fell = [entry_id(e) for e in listed if hidden_messages.altered_square(e)]
    if len(fell) != count:
        return [(fell[0] if fell else entry_id(listed[0]), f"{len(fell)} answers are entered with one letter misprinted, and the preamble says {count}")]
    follow, out = dict(zip(fell, fell[1:] + fell[:1])), []
    for e in listed:
        eid, src = entry_id(e), e.get("definitionSource")
        if src and src != follow.get(eid):
            out.append((eid, f"definitionSource {src}, but by the preamble " + (
                f"its definition has fallen to the next clue of the {count}, {follow[eid]}" if eid in follow else
                "a clue whose answer is not misprinted in one letter has no definition anywhere: it is definedByPreamble")))
        elif eid in follow and not src and e.get("annotation"):
            out.append((eid, f"no definitionSource, but by the preamble its definition has fallen to the next clue of the {count}: "
                             f"quote it from {follow[eid]}'s clue and name that clue"))
    return out


def both_elsewhere(puzzle):
    """Whether the puzzle's preamble says some clues' definition and wordplay belong to two other entries (BOTH_ELSEWHERE)."""
    return bool(BOTH_ELSEWHERE.search((puzzle or {}).get("preamble") or ""))


def definition_elsewhere(puzzle):
    """Whether the puzzle's preamble says some clue's definition belongs to another entry
    (DEFINITION_ELSEWHERE, BOTH_ELSEWHERE, FALLEN), or a person read that in it (`definitionSwapped`), so that definition is not words of
    the entry's own clue."""
    return bool(DEFINITION_ELSEWHERE.search((puzzle or {}).get("preamble") or "")) or both_elsewhere(puzzle) or bool(fallen(puzzle)) \
        or any(preamble_grants.DEFINITION_SWAPPED in g["grants"] for g in (puzzle or {}).get("preambleGrants") or [])


def swap_pairs(partners):
    """{entry id: the one it swaps definitions with}, the clues in pairs so that none is left over, or None where no way of
    pairing takes them all. `partners`: {entry id: the clues whose definition may be its and whose answer its clue may define}."""
    if not partners:
        return {}
    one = min(partners, key=lambda i: len(partners[i]))
    for other in partners[one]:
        rest = swap_pairs({i: at - {one, other} for i, at in partners.items() if i not in (one, other)})
        if rest is not None:
            return {one: other, other: one, **rest}
    return None


#: A preamble that says a word of the clue (each clue, each across clue, a number of clues) is redundant:
#: "there is a redundant word", "a word that must be removed before solving". That word is no definition,
#: leaf, indicator or link, so an annotation files it as `removedWord`. Or in two sentences: "one word ...
#: When this is deleted" (Listener 3243); or "an extraneous word ..., the deletion of which leaves a normal clue" (3432).
#: Or the surplus is called a part, a phrase or a definition ("a redundant one-word definition", Listener 3786), is said
#: after the word ("a word superfluous to the definition or wordplay", Genius 155), or is something the setter put into the
#: clue ("has been added to the across clue which ...", Listener 2748). A word taken out of the ANSWER is none (Genius 57).
_SURPLUS = r"(?:redundant|superfluous|surplus|extraneous)"
REMOVED_WORD = re.compile(
    r"(?is)\b(?:redundant|superfluous|surplus|extra|extraneous|unwanted)\s+words?\b"
    rf"|\b{_SURPLUS}\s+(?:[\w-]+\s+)?(?:words?|phrases?|parts?|definitions?)\b"
    rf"|\bwords?\b[^.]{{0,30}}?\b{_SURPLUS}\s+to\b"
    r"|\b(?:words?|phrases?)\b[^.]{0,40}?\botherwise\s+(?:redundant|irrelevant|superfluous)\b"
    r"|\bfound\s+redundant\s+in\b[^.]{0,30}?\bclues?\b"
    r"|\bwords?\s+removed\s+before\s+solving\b"
    r"|\bwords?\s+(?:must|has\s+to|have\s+to|should|is|are)\s+(?:to\s+)?be\s+omitted\s+from\b[^.]{0,40}?\bclues?\b"
    r"|\badded,?\s+superfluously,?\s+to\b[^.]{0,40}?\bclues?\b"
    r"|\bdefinition\b[^.]{0,80}?\b(?:has|have)\s+been\s+added\s+to\s+the\s+(?:\w+\s+)?clues?\b"
    r"|\binserted\s+(?:\w+\s+)?into\s+(?:the|a)\s+clues?\s+and\s+must\s+be\s+removed\b"
    r"|\bwords?\b[^.]{0,60}?\bthe\s+(?:deletion|removal|omission)\s+of\s+which\s+leaves\b"
    r"|\b(?:one|a)\s+word\b[^.]{0,90}\.\s+When\s+(?:this|it)\s+is\s+(?:deleted|removed)\b"
    r"|\bwords?\b[^.]{0,60}?\b(?:must|has\s+to|have\s+to|should|to)\s+be\s+(?:removed|deleted|ignored|discarded|disregarded)\b"
    r"(?!\s+from\s+(?:the|each|its|their|every)\s+answers?\b)"
    r"|\bclues?\s+contains?\s+(?:one|a)\s+word\b[^.]{0,60}?\bcan\b[^.,;]{0,30}?\bbe\s+(?:ignored|disregarded)\b"
    # "A THIRD of the clues have each been augmented by one word" (Listener 3322)
    r"|\bclues\b[^.]{0,40}?\b(?:augmented|lengthened|padded)\s+(?:by|with)\s+(?:one|a|an)\s+(?:(?:extra|additional|unwanted)\s+)?word\b")


def removed_word_device(puzzle, eid):
    """Whether the clue `eid` may hold a word to be removed before solving: the puzzle's preamble, or the report of it
    where that is all we hold (preamble_grants.stated), says some clues do (Genius's redundant-word specials), or
    `preambleGrants` gives the entry `removedWord`. Only then may an annotation file a `removedWord`."""
    return bool(REMOVED_WORD.search(preamble_grants.stated(puzzle or {}))) \
        or preamble_grants.allows(puzzle, preamble_grants.REMOVED_WORD, eid)


def removed_word_span(ann, clue):
    """(at, text) of the clue word an annotation's `removedWord` names: its first whole-word occurrence
    (any case) outside the definitions, else the first that a definition runs across ("With one drawing room", less
    "drawing"); None when it names none or the clue lacks it, or has it only at an end of a definition, which should
    leave it out."""
    word = (ann or {}).get("removedWord")
    if not isinstance(word, str) or not word.strip() or not clue:
        return None
    word = word.strip()
    taken = [(d["at"], d["at"] + len(d["text"])) for d in (ann.get("definitions") or [])
             if isinstance(d, dict) and isinstance(d.get("at"), int) and d.get("text")]
    across = None
    for m in re.finditer(r"(?<!\w)" + re.escape(word) + r"(?!\w)", clue, re.I):
        over = [span for span in taken if span[0] < m.end() and m.start() < span[1]]
        if not over:
            return m.start(), m.group(0)
        if across is None and all(_runs_across(clue, *span, m.start(), m.end()) for span in over):
            across = m.start(), m.group(0)
    return across


def _runs_across(clue, a, b, start, end):
    """Whether the quote clue[a:b] has words of its own on both sides of clue[start:end]."""
    return bool(re.search(r"\w", clue[a:max(a, start)]) and re.search(r"\w", clue[min(b, end):b]))


def extra_word_span(ann, clue):
    """(at, text) of the clue word a `hiddenLetter` of kind `clue` reads its letter off (a preamble's "each
    clue contains an extra word"): that word is no link word, the preamble claims it. The whole word holding
    the offset `at`; None for any other annotation."""
    hl = (ann or {}).get("hiddenLetter")
    if not isinstance(hl, dict) or hl.get("kind") != "clue" or not clue:
        return None
    at = hl.get("at")
    if not isinstance(at, int) or isinstance(at, bool) or not 0 <= at < len(clue):
        return None
    for m in re.finditer(r"[^\W_][\w'’]*", clue):
        if m.start() <= at < m.end():
            return m.start(), m.group(0)
    return None


def wordplay_builds_entry(puzzle, eid):
    """Whether the puzzle's preamble says the wordplay of clue `eid` builds the form entered in the
    grid (preamble_grants), not the full answer the definition and enumeration refer to. Only then
    does an entry's alteration carry `builds: entered`; otherwise the wordplay builds `from`."""
    return preamble_grants.allows(puzzle, preamble_grants.BUILDS_ENTRY, eid)


def span_ok(d, clue):
    at = d.get("at")
    return (isinstance(at, int) and not isinstance(at, bool) and at >= 0
            and clue[at:at + len(d.get("text") or "")] == d.get("text"))


def _found(text, hay):
    out, i = [], hay.find(text)
    while i >= 0:
        out.append(i)
        i = hay.find(text, i + 1)
    return out


def candidates(text, clue):
    """Offsets of `text` in `clue`, narrowed by rule 1 where that leaves any."""
    found = _found(text, clue)

    def whole(i):
        j = i + len(text)
        return not ((i and clue[i - 1].isalnum() and text[0].isalnum())
                    or (j < len(clue) and clue[j].isalnum() and text[-1].isalnum()))
    return [i for i in found if whole(i)] or found


# Characters that print alike and compare unequal: Guardian clues use curly
# quotes and en dashes, the Independent's straight ones and hyphens, and a model
# retyping clue words writes whichever it prefers. Each maps one code point to
# one, so a folded match sits at the same offsets in the real clue.
LOOKALIKES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"',
                            "\u201d": '"', "\u2013": "-", "\u2014": "-"})
WORD = re.compile(r"[^\W_]+")
# The enumeration the clue is shown with, "(5,8)" or "(2-3, 4)", which a model copies
# onto a definition although the clue's `text` keeps it apart.
ENUM_TAIL = re.compile(r"\s*\(\d+(?:\s*[,\-]\s*\d+)*\)\s*$")


def respell(text, clue):
    """`text` spelt as `clue` prints it: the clue's own characters for the same
    run of clue words, when the two differ only in quote marks and dashes, in
    case, or in the spaces and punctuation between the words ("Type of shirt"
    for "type of shirt", "that, Parisian" for "that Parisian"). `text` itself
    when it is in the clue already, or names no single run of clue words. A
    dash or ellipsis is spelt as the clue spells it first (dashes.quote): a
    link word "-" for the clue's " — " is "—", not the hyphen in "Non-U"."""
    import dashes  # lazy: dashes imports enumeration, which this module's users import
    if isinstance(text, str) and isinstance(clue, str):
        text = dashes.quote(text, clue)
    if not isinstance(text, str) or not text or text in clue:
        return text
    bare = ENUM_TAIL.sub("", text)
    if bare and bare != text:
        spelt = respell(bare, clue)
        if spelt in clue:
            return spelt
    i = clue.translate(LOOKALIKES).find(text.translate(LOOKALIKES))
    if i >= 0:
        return clue[i:i + len(text)]
    want = [w.casefold() for w in WORD.findall(text.translate(LOOKALIKES))]
    words = list(WORD.finditer(clue))
    n = len(want)
    found = {_with_edges(text, clue, words[k].start(), words[k + n - 1].end())
             for k in range(len(words) - n + 1)
             if [w.group().casefold() for w in words[k:k + n]] == want} if n else set()
    if len(found) == 1:
        return found.pop()
    return damaged_run(text, clue, misread=False) or text


def _fold_accents(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


# A last word the clue prints whole but for one of these endings is the model's inflection, not a cut.
INFLECTIONS = {"s", "es", "d", "ed", "ing", "ly", "er", "ers", "est", "y"}


def damaged_run(text, clue, misread=True):
    """The clue's one run that `text` quotes when the clue is scan-damaged (the
    refusals' commonest cause: the model quotes the clue as printed, the stored
    clue has the scan's debris): a word broken by a hyphen or spaces ('dis,
    patched'), a stray capital or 'Check tod' banner between or inside words, a
    final word cut short ('a br' for 'a bribe'), an accent the quote dropped
    ('Bronte' for 'Brontë'). The clue's own characters for the run, or None
    when no run or more than one fits (that stays refused). `misread` also takes a
    run a letter or two off the quote's (the scan read a letter wrong: apply's
    mend; a committed fragment that far from its clue wants a printedClue)."""
    if not isinstance(text, str) or not isinstance(clue, str):
        return None
    want = [w.casefold() for w in WORD.findall(_fold_accents(text.translate(LOOKALIKES)))]
    toks = [(m.group(), m.start(), m.end()) for m in WORD.finditer(clue)]
    if not want or not toks:
        return None
    low = [_fold_accents(t[0]).casefold() for t in toks]
    # a lone capital, or a short all-capital string the quote does not use, is the scan's
    # stray print ('stan- AI. hard', 'sum LOHEN'); a real word the quote skips is not.
    junk = [bool(re.fullmatch(r"[A-HJ-Z]", t[0]))
            or bool(re.fullmatch(r"[A-Z]{2,4}", t[0]) and not any(w.startswith(low[k]) or w.endswith(low[k]) for w in want))
            for k, t in enumerate(toks)]
    for k in range(len(toks) - 1):
        if toks[k][0] == "Check" and low[k + 1] in ("tod", "toc"):
            junk[k] = junk[k + 1] = True
    for k, t in enumerate(toks):
        # the start of the next word the scan printed first, which the quote does not use
        # ('this vol volume', 'per- performers'); a lone 'I' stays a word ('Dog I saw')
        if k + 1 < len(toks) and t[0].isalpha() and 2 <= len(low[k]) < len(low[k + 1]) \
                and low[k + 1].startswith(low[k]) and low[k] not in want and low[k] not in _SKIPPABLE:
            junk[k] = True
    runs = set()

    def word(qi, ci, first):
        """Ends (clue token index after, last used) matching want[qi] from token ci."""
        q, got, out = want[qi], "", []
        j = ci
        while j < len(toks):
            if junk[j]:
                if got == "" and first:
                    return out        # no debris at the run's edge
                j += 1
                continue
            got += low[j]
            if got == q:
                out.append(j)
            if not q.startswith(got):
                # the last word of the quote may be longer than the clue's cut-short end
                break
            j += 1
        if qi == len(want) - 1 and got and q.startswith(got) and got != q and len(got) >= 2 \
                and j == len(toks) and q[len(got):] not in INFLECTIONS:
            out.append(j - 1)
        return out

    def walk(qi, ci, start):
        for last in word(qi, ci, qi == 0):
            if qi == len(want) - 1:
                runs.add((start if start is not None else toks[ci][1], toks[last][2]))
            else:
                walk(qi + 1, last + 1, start if start is not None else toks[ci][1])

    for ci in range(len(toks)):
        if not junk[ci]:
            walk(0, ci, None)
    if not runs and misread:
        runs = _misread_runs(want, toks, low, junk)
    if not runs and misread:
        runs = _one_word_off(want, toks)
    if not runs and misread:
        # the model dropped one interior function word ('No stopping for animal?' for the
        # clue's 'No stopping for this animal?'): the clue's run with the word is the quote
        gap = _dropped_word_runs(want, toks, low)
        if len(gap) == 1:
            return _with_edges(text, clue, *gap.pop())
    if not runs and misread:
        # the model's own typo of a clue word ('balme' for the clue's 'blame'): never the
        # other way round, a real quote word against a clue word that is no word
        runs = _typo_runs(want, toks, low)
    if not runs and misread and len(want) >= 4:
        # the scan dropped a lone 'I' the quote has inside the run ('Mary and I go out' for
        # the stored 'Mary and go out'): the quote minus that word is the clue's one run
        alts = {damaged_run(" ".join(want[:k] + want[k + 1:]), clue, misread=False)
                for k in range(1, len(want) - 1) if want[k] == "i"} - {None}
        return alts.pop() if len(alts) == 1 else None
    if len(runs) != 1:
        return None
    a, b = runs.pop()
    return clue[a:b]


# Letters a scan reads for one another: a quote that differs from the clue by one letter
# or by two of these pairs is the scan's misreading, not the model's.
_CONFUSED = {frozenset(p) for p in ("ce", "co", "eo", "ct", "et", "il", "it", "lt", "1l", "1i",
                                    "0o", "nu", "hb", "hl", "ao", "ft", "fl")}


def _lev(a, b):
    """Edit distance of a and b, a swap of two confusable letters costing half."""
    prev = [float(i) for i in range(len(b) + 1)]
    for i, ca in enumerate(a, 1):
        cur = [float(i)]
        for j, cb in enumerate(b, 1):
            swap = 0 if ca == cb else 0.5 if frozenset((ca, cb)) in _CONFUSED else 1
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + swap))
        prev = cur
    return prev[-1]


def _cut_short(q, parts):
    """True when the clue's word pieces `parts` (a window's tokens) spell the quote `q`
    but for one or two letters dropped from the inside or end of a word, as a scan
    cuts them ('unexpect' for 'unexpected', 'matin' for 'matinee', 'Th' for 'That'):
    never the start of a word, which would turn 'steadily' into 'unsteadily'."""
    got = "".join(parts)
    gap = len(q) - len(got)
    if not 1 <= gap <= 2 or len(got) < 3:
        return False
    starts = {sum(map(len, parts[:k])) for k in range(len(parts))}
    for k in range(1, len(got) + 1):
        if k not in starts and q == got[:k] + q[k:k + gap] + got[k:]:
            return True
    return False


def _word_bounds(want):
    """(start, end) of each word of the quote's letters run together."""
    out, at = [], 0
    for w in want:
        out.append((at, at + len(w)))
        at += len(w)
    return out


def _misread_runs(want, toks, low, junk):
    """{(start, end)} of the clue's run of words whose letters, run together, are the
    quote's letters give or take the scan's misreading: a letter read wrong or
    dropped ('Oil' for 'Coil', 'show' for 'snow'), confusable letters
    ('set-end' for 'second'), a word cut short ('caf' for 'cafes') or split with a
    letter misread ('Ec ward' for 'Edward'). Only the closest fit counts, and only
    when it is the one: two equally close runs, or a quote under four letters (but for
    a three-letter word with one letter swapped), mend nothing."""
    q = "".join(want)
    short = len(q) == 3 and len(want) == 1   # 'hut' for the scan's 'but': one letter swapped, a word of the same length
    if len(q) < 4 and not short:
        return set()
    idx = [i for i in range(len(toks)) if not junk[i]]
    best, found = None, set()
    for a in range(len(idx)):
        got = ""
        for b in range(a, min(len(idx), a + len(want) + 3)):
            got += low[idx[b]]
            if short and (len(got) != 3 or b > a):
                continue
            if abs(len(got) - len(q)) > 2:
                if len(got) > len(q):
                    break
                continue
            if q.startswith(got) and q[len(got):] in INFLECTIONS \
                    or got.startswith(q) and got[len(q):] in INFLECTIONS:
                continue          # the model's own inflection of the clue's word, not a misreading
            cut = _cut_short(q, [low[k] for k in idx[a:b + 1]])
            if not cut and any(_lev(q[:x] + q[y:], got) <= _lev(q, got) for x, y in _word_bounds(want)):
                continue          # the fit only drops a whole word of the quote ('a step' for 'step')
            edges = {x for x, _ in _word_bounds(want)} | {len(q)}
            if b > a and not cut and any(
                    (x in edges or x == 0 or y == len(got)) and _lev(q, got[:x] + got[y:]) <= _lev(q, got)
                    for x, y in _word_bounds([low[k] for k in idx[a:b + 1]])):
                continue          # a whole clue word the quote leaves out ('keep a' for 'keeps', 'Dog I saw');
                                  # one inside a quote's word ('avail a able') is the scan's split
            d = len(q) - len(got) if cut else _lev(q, got)
            if d <= 1 or (d <= 2 and cut):
                rank = (d, abs(b - a + 1 - len(want)))
                if best is None or rank < best:
                    best, found = rank, set()
                if rank == best:
                    found.add((toks[idx[a]][1], toks[idx[b]][2]))
    return found


def _affixed(a, b):
    """True when one word is the other with letters added only at the start or the end
    ('unsteadily' for 'steadily'): a different word, not a misread one."""
    s, l = sorted((a, b), key=len)
    return l.startswith(s) or l.endswith(s)


def _one_word_off(want, toks):
    """{(start, end)} of the clue's one run of as many words as the quote (two or more)
    that matches it word for word but for one word of four letters or more that is up to two
    edits off (a two-word quote: four-letter words one edit off) ('Part of door' for the scan's 'Pan of door', 'corner' for 'comer'): the
    scan's misreading of a word the model read correctly. Every clue token counts here,
    a lone capital too ('A post-natal ...'). Two such runs, or none, mend nothing."""
    n = len(want)
    if n < 2:
        return set()
    low = [_fold_accents(t[0]).casefold() for t in toks]
    runs = set()
    for k in range(len(toks) - n + 1):
        diff = [(w, c) for w, c in zip(want, low[k:k + n]) if w != c]
        # a two-word quote is mended only for a word of four letters or more, two edits off
        # only when one of the two is five letters or more ('Make clear' for 'Make dear')
        if len(diff) == 1 and max(map(len, diff[0])) >= 4 and min(map(len, diff[0])) >= (4 if n == 2 else 3) \
                and _lev(*diff[0]) <= (2 if n > 2 or max(map(len, diff[0])) >= 5 else 1) \
                and not (n == 2 and _lev(*diff[0]) == 2 and _affixed(*diff[0])):
            runs.add((toks[k][1], toks[k + n - 1][2]))
    return runs if len(runs) == 1 else set()


# The one clue words a quote may skip inside its run: determiners and small link words.
_SKIPPABLE = {"this", "that", "these", "those", "the", "a", "an", "his", "her", "its", "their",
              "our", "your", "my", "some", "any", "of", "to", "in", "on", "at", "for", "by", "with"}


def _dropped_word_runs(want, toks, low):
    """{(start, end)} of the clue's runs that are the quote's words with exactly one extra
    function word (_SKIPPABLE) or crossref number between them, never first or last ('No stopping
    for animal' for 'No stopping for this animal', 'to match down' for 'to match 1 down'). Callers mend only when there is one such run
    and the quote's own words are in no clue run as they are."""
    n = len(want)
    if n < 2:
        return set()
    runs = set()
    for k in range(len(toks) - n):
        window = low[k:k + n + 1]
        for j in range(1, n):
            if (window[j] in _SKIPPABLE or window[j].isdigit()) and window[:j] + window[j + 1:] == want:
                runs.add((toks[k][1], toks[k + n][2]))
    return runs


def _typo_runs(want, toks, low):
    """{(start, end)} of the clue's one run of as many words as the quote that matches it
    word for word but for one word of four letters or more that is a slip of the clue's
    word (one letter changed, dropped, added or two swapped: _one_edit) where the QUOTE's
    word is no word and the clue's is. The model's typo ('balme' for 'blame'); a quote
    that is a word ('sort' for 'sought') is the model's reading, not a slip, and is
    refused. Two such runs, or none, mend nothing."""
    import ocr_clues
    n = len(want)
    runs = set()
    for k in range(len(toks) - n + 1):
        diff = [(w, c) for w, c in zip(want, low[k:k + n]) if w != c]
        if len(diff) == 1:
            q, c = diff[0]
            if min(len(q), len(c)) >= 4 and _one_edit(q, c) and q.isalpha() and c.isalpha() \
                    and not ocr_clues.is_word(q) and ocr_clues.is_word(c):
                runs.add((toks[k][1], toks[k + n - 1][2]))
    return runs if len(runs) == 1 else set()


def _one_edit(a, b):
    """True when `a` and `b` differ by one letter: swapped, dropped, added or changed."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        d = [i for i in range(len(a)) if a[i] != b[i]]
        return len(d) == 1 or (len(d) == 2 and d[1] == d[0] + 1
                               and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]])
    s, l = sorted((a, b), key=len)
    return any(l[:i] + l[i + 1:] == s for i in range(len(l)))


def nearest_span(text, clue):
    """The clue's run of words (as many as `text` has, give or take one) most like `text`, as the
    clue prints it, when it is close enough to be the words the quote meant (a scan's stray 'I'
    or a cut word between them); else None. Only a hint for the refusal."""
    import difflib
    want = [_fold_accents(w).casefold() for w in WORD.findall(str(text).translate(LOOKALIKES))]
    toks = [(m.start(), m.end(), _fold_accents(m.group()).casefold()) for m in WORD.finditer(clue or "")]
    best = (0.0, None)
    for n in {len(want) - 1, len(want), len(want) + 1}:
        for k in range(len(toks) - n + 1 if n > 0 else 0):
            ratio = difflib.SequenceMatcher(None, " ".join(want), " ".join(t[2] for t in toks[k:k + n])).ratio()
            if ratio > best[0]:
                best = (ratio, clue[toks[k][0]:toks[k + n - 1][1]])
    return best[1] if best[0] >= 0.7 and best[1] != text else None


def near_run(text, clue):
    """The clue's one run of as many words as `text` that reads the same but for one
    word a letter off (four letters or more), as the clue prints it; else None.
    Only ever a hint for the refusal: whether the quote or the clue is the one that
    slipped (a scan's cut word, or the model's own typo) is not decidable here."""
    if not isinstance(text, str) or not isinstance(clue, str):
        return None
    want = [_fold_accents(w).casefold() for w in WORD.findall(text.translate(LOOKALIKES))]
    toks = [(m.start(), m.end(), _fold_accents(m.group()).casefold()) for m in WORD.finditer(clue)]
    n = len(want)
    runs = set()
    for k in range(len(toks) - n + 1 if n else 0):
        diff = [(w, t[2]) for w, t in zip(want, toks[k:k + n]) if w != t[2]]
        if len(diff) == 1 and min(map(len, diff[0])) >= 4 and _one_edit(*diff[0]):
            runs.add((toks[k][0], toks[k + n - 1][1]))
    if len(runs) != 1:
        return None
    a, b = runs.pop()
    return clue[a:b]


def _with_edges(text, clue, start, end):
    """clue[start:end], widened over the punctuation `text` has before its
    first word and after its last where the clue prints the same marks."""
    folded = clue.translate(LOOKALIKES)
    lead = re.match(r"\W*", text.translate(LOOKALIKES)).group()
    trail = re.search(r"\W*$", text.translate(LOOKALIKES)).group()
    for ch in reversed(lead):
        if start and folded[start - 1] == ch and not ch.isspace():
            start -= 1
        else:
            break
    for ch in trail:
        if end < len(clue) and folded[end] == ch and not ch.isspace():
            end += 1
        else:
            break
    return clue[start:end]


def _at_an_end(clue, i, n):
    return not re.search(r"\w", clue[:i]) or not re.search(r"\w", clue[i + n:])


def place(definitions, clue):
    """`definitions` with every `at` filled and the list in clue order.

    An `at` that already points at its text is kept. Raises ValueError naming
    each text that is not in the clue or that the rules leave ambiguous."""
    defs = [dict(d) for d in definitions]
    for d in defs:
        if isinstance(d.get("text"), str):
            d["text"] = respell(d["text"], clue)
            if d["text"] not in clue and "#" not in d["text"]:
                d["text"] = damaged_run(d["text"], clue) or d["text"]
            m = re.fullmatch(r"(.+?)#(\d+)", d["text"]) if "#" in d["text"] else None
            if m and d["text"] not in clue and "at" not in d:
                # 'talk#2' as in a wordplay quote: the nth copy of the words; the
                # only copy when the clue prints them once.
                base, n = respell(m.group(1), clue), int(m.group(2))
                found = candidates(base, clue)
                if found and base in clue:
                    d["text"] = base
                    d["at"] = found[n - 1] if len(found) >= n else found[0] if len(found) == 1 else None
                    if d["at"] is None:
                        del d["at"]
    todo = {k: candidates(d.get("text") or "", clue)
            for k, d in enumerate(defs) if not span_ok(d, clue)}
    for k in todo:
        defs[k].pop("at", None)
    progress = True
    while todo and progress:
        progress = False
        spans = [(d["at"], d["at"] + len(d["text"])) for d in defs if "at" in d]
        for k, found in list(todo.items()):
            n = len(defs[k]["text"])
            free = [i for i in found if not any(i < b and a < i + n for a, b in spans)] or found
            ends = [i for i in free if _at_an_end(clue, i, n)]
            pick = free if len(free) == 1 else ends if len(ends) == 1 else None
            if pick:
                defs[k]["at"] = pick[0]
                del todo[k]
                progress = True
                break
    if todo:
        why = []
        for k, found in todo.items():
            text = defs[k].get("text")
            if not found:
                near = near_run(text, clue)
                span = None if near else nearest_span(text, clue)
                why.append(f"definition {text!r} is not in the clue {clue!r}"
                           + (f": the clue as given reads {near!r} there, a letter off; quote the "
                              f"clue's own words" if near else
                              f": the nearest words in the clue are {span!r}; if that is what you mean, "
                              f"the scan has debris there: quote the clue's own words, or give the "
                              f"clue as printed as printedClue" if span else ""))
            else:
                why.append(f"definition {text!r} occurs {len(found)} times in {clue!r} "
                           f"(at {', '.join(map(str, found))}) and the rules in "
                           f"tools/definitions.py do not pick one: give its `at`")
        raise ValueError("; ".join(why))
    return in_schema_order(sorted(defs, key=lambda d: d["at"]))


def in_schema_order(definitions):
    """`definitions` with each one's keys in the schema's order (puzzle_schema.order), so an `at` put
    back after its other keys (place pops it and sets it again) is written where the schema has it
    and not at the end: a file whose definitions are out of order fails validation."""
    import puzzle_schema
    return puzzle_schema.order({"entries": [{"annotation": {"definitions": definitions}}]}
                               )["entries"][0]["annotation"]["definitions"]


def held_clues(puzzle):
    """(entry id, holder, clue text) for each clue of `puzzle` that carries an annotation of
    definitions: an entry, each further clue of its light (groups.further), and each
    answer entered off the grid. The text is the clue the definitions are quoted from
    (annotation.definition_clue): the holder's own, or the one its `definitionSource` names.
    Raises ValueError for a `definitionSource` the puzzle does not hold."""
    import annotation
    held = [(entry_id(e), h) for e in puzzle.get("entries", []) for h in (
        groups.clue_entries([e]) if groups.shares_light(e) else groups.clues_of(e))]
    held += [(cid, item if "clue" in item else groups.line_entry(puzzle, cid)) for cid, item in groups.line_clues(puzzle)]
    for eid, h in held:
        ann = h.get("annotation")
        if not isinstance(ann, dict) or not isinstance(ann.get("definitions"), list):
            continue
        if not all(isinstance(d, dict) for d in ann["definitions"]):
            continue
        clue = annotation.definition_clue(h, puzzle)
        if not clue.strip():
            continue   # a blank clue (an OCR read left it empty) has no words to place a definition in
        yield eid, h, clue


def place_puzzle(puzzle):
    """`puzzle` with every annotation's definitions placed; raises ValueError,
    naming the entry, for one `place` cannot place."""
    for eid, h, clue in held_clues(puzzle):
        ann = h["annotation"]
        try:
            ann["definitions"] = place(ann["definitions"], clue)
        except ValueError as err:
            raise ValueError(f"{puzzle.get('id')} {eid}: {err}") from None
    return puzzle


def mend_stale_offsets(puzzle):
    """([clues mended], [clues refused]) for the definitions of `puzzle` whose
    `at` does not point at their text (span_ok). A text that occurs exactly once
    in its clue has its `at` set to that place, in `puzzle`; one that occurs
    several times (or not at all) is refused and left, for a person to say which."""
    mended, refused = [], []
    for eid, h, clue in held_clues(puzzle):
        for d in h["annotation"]["definitions"]:
            text = d.get("text")
            if not isinstance(text, str) or not text or span_ok(d, clue):
                continue
            found = _found(text, clue)
            if len(found) == 1:
                d["at"] = found[0]
                mended.append(f"{eid} {text!r} at {found[0]}")
            else:
                refused.append(f"{eid} {text!r} is not at {d.get('at')!r} in {clue!r}; it occurs "
                               + (f"at {', '.join(map(str, found))}" if found else "nowhere in it"))
    return mended, refused


#: What may join a removed word to the definition it stands at an end of, and goes with it ("recoil, disgusted").
_REMOVED_JOIN = r"[\s,;:/\u2013\u2014-]*"


def without_removed_end(d, word):
    """The definition `d` ({text, at}) as (text, at) less the removed `word` at one end of it; None when it does not
    stand there once, or nothing would be left."""
    text, word = d.get("text") or "", (word or "").strip()
    whole = r"(?<!\w)" + re.escape(word) + r"(?!\w)"
    if not word or len(re.findall(whole, text, re.IGNORECASE)) != 1:
        return None
    lead = re.match(whole + _REMOVED_JOIN, text, re.IGNORECASE)
    tail = re.search(_REMOVED_JOIN + whole + r"$", text, re.IGNORECASE)
    a, b = lead.end() if lead else 0, tail.start() if tail else len(text)
    if (a, b) == (0, len(text)) or not re.search(r"\w", text[a:b]):
        return None
    return text[a:b], d.get("at", 0) + a


def mend_removed_word_ends(puzzle):
    """([clues mended], []) for each clue of `puzzle` whose `removedWord` stands in its clue only at an end of a definition
    ("cyst ruptures", less "ruptures"): the hint itself says the word is no part of the clue, so the definition is cut to
    the rest. Only where the puzzle lets the clue hold such a word (removed_word_device)."""
    mended = []
    for eid, h, clue in held_clues(puzzle):
        ann = h["annotation"]
        word = ann.get("removedWord")
        if not isinstance(word, str) or not removed_word_device(puzzle, eid) or removed_word_span(ann, clue):
            continue
        for d in ann["definitions"]:
            cut = without_removed_end(d, word) if span_ok(d, clue) else None
            if cut:
                mended.append(f"{eid} {d['text']!r} to {cut[0]!r}")
                d["text"], d["at"] = cut
    return mended, []


def _carried(ann, old, text):
    """[(item, new `at`)] for each located span of `ann` outside its definitions
    (a wordplay indicator or part's words, in the first route and in each
    `alsoWordplay`, and a definition's own indicators), carried from `old` to
    `text` by an alignment of the two (difflib), so a repeated word keeps the
    copy it was on. Raises ValueError naming the span whose words are not, whole
    and in one piece, in `text`. A span not at its words in `old` is left."""
    import difflib
    import annotation
    import wordplay
    to = {}
    for a, b, n in difflib.SequenceMatcher(None, old, text, autojunk=False).get_matching_blocks():
        to.update((a + k, b + k) for k in range(n))
    items = [(s, k) for tree in annotation.trees(ann) for s, k in wordplay._spans(tree)]
    items += [(i, "text") for d in ann.get("definitions") or () if isinstance(d, dict)
              for i in d.get("indicators") or () if isinstance(i, dict)]
    out = []
    for s, k in items:
        at, words = s.get("at"), s.get(k)
        if not isinstance(at, int) or not isinstance(words, str) or not words or old[at:at + len(words)] != words:
            continue
        new = to.get(at)
        if new is None or text[new:new + len(words)] != words or any(
                to.get(at + j) != new + j for j in range(len(words))):
            raise ValueError(f"{words!r} (at {at}) is not in the clue")
        out.append((s, new))
    return out


def set_clue_text(holder, text, label=""):
    """Give `holder` (an entry, or an alsoLeads item: the dict carrying a clue and
    its annotation) the clue `text`, and move everything that points into the
    text with it: each italic span follows its words (dropped when the new text
    lacks them), every definition `at` is placed again by `place`, and every
    other located span of the annotation (wordplay indicators and parts, in each
    route, and a definition's indicators) is carried to its place in the new text
    by an alignment of old and new. The one way a stored clue's text changes, so
    no offset outlives the words it indexes. Whether the text changed. Raises
    ValueError naming `label` (the clue) when a definition no longer occurs
    exactly once or a span's words are no longer there; nothing is changed then. A
    features.misdirectedWord the new text does not hold is dropped
    (drop_unheld_misdirected_word); definitions come back in the schema's key order.

    A holder with a `definitionSource` keeps its definitions as they are: they are another clue's
    words, not this text's. The other way round, a definition another entry quotes from this clue
    is placed again when the puzzle is written (place_puzzle), which refuses one the new text lost.

    The text is stored in the house dash and ellipsis spelling (dashes.normal), whatever the caller read."""
    import annotation
    import dashes  # lazy: dashes imports enumeration, which this module's users import
    text = dashes.normal(text)
    clue = holder["clue"]
    old = clue.get("text") or ""
    if text == old:
        return False
    ann = holder.get("annotation")
    placed = None
    carried = []
    try:
        if whole := bool(isinstance(ann, dict) and (annotation.whole_source(holder) or annotation.reads_otherwise(holder))):
            pass    # none of its annotation quotes this text: it is solved from other words (annotation.as_read)
        elif (isinstance(ann, dict) and isinstance(ann.get("definitions"), list) and not holder.get("definitionSource")
                and all(isinstance(d, dict) for d in ann["definitions"]) and text.strip()):
            placed = place(ann["definitions"], text)
        if isinstance(ann, dict) and not whole and text.strip():
            carried = _carried(ann, old, text)
    except ValueError as err:
        raise ValueError(f"{label or 'clue'}: new clue text {text!r} breaks its annotation: {err}") from None
    italics = []
    for r in clue.get("italics") or []:
        span = old[r["at"]:r["at"] + r["length"]]
        at = text.find(span) if span else -1
        if at >= 0:
            italics.append({**r, "at": at, "length": len(span)})
    clue["text"] = text
    clue.pop("italics", None)
    if italics:
        clue["italics"] = italics
    import enumeration  # lazy, as dashes is
    if breaks := enumeration.moved_breaks(clue.pop("breaks", ()), old, text):
        clue["breaks"] = breaks
    if "damaged" in clue and damaged_print.lost_in(text) != damaged_print.lost_in(old):
        del clue["damaged"]     # the new words show what the old print lost
    if placed is not None:
        ann["definitions"] = placed
    for s, at in carried:
        s["at"] = at
    if not whole:
        drop_unheld_misdirected_word(ann, text)
    return True


def drop_unheld_misdirected_word(ann, text):
    """Take `features.misdirectedWord` out of `ann` when the clue `text` no longer holds that word
    (validate_features.word_in_clue): it quotes the clue, and a word the mend dropped or ran into
    its neighbour ("handers" in "backhanders") fails validation. The pick was the annotator's
    judgement of the old clue, so it is dropped, not guessed again. Whether it was dropped."""
    feats = ann.get("features") if isinstance(ann, dict) else None
    word = feats.get("misdirectedWord") if isinstance(feats, dict) else None
    if not isinstance(word, str) or not text.strip():
        return False
    import validate_features
    if validate_features.word_in_clue(word, text):
        return False
    del feats["misdirectedWord"]
    return True


def _misused_links(holder):
    """What validate_shape_warn.link_vocab_misuse says of `holder`'s annotation under its clue text ("" when
    clean, or when it has no annotation): link words that are really words the hint files nowhere."""
    ann = holder.get("annotation")
    if not isinstance(ann, dict):
        return ""
    import validate_shape_warn
    return validate_shape_warn.link_vocab_misuse(ann.get("wordplay"), ann, (holder.get("clue") or {}).get("text") or "")


def _inserted_spans(old, new):
    """[(start, end)] in `new` of each run of words `new` holds that `old` does not (difflib over the words)."""
    import difflib
    import re
    found = [(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+", new)]
    before = old.split()
    out = []
    for tag, _, _, j1, j2 in difflib.SequenceMatcher(None, before, [w for _, _, w in found], autojunk=False).get_opcodes():
        if tag in ("insert", "replace") and j2 > j1:
            out.append((found[j1][0], found[j2 - 1][1]))
    return out


def settle_new_words(holder, was):
    """After set_clue_text gave `holder` words its annotation did not hold, make sure the words are filed: "kept"
    (nothing to do: no new link-word misuse), "extended" (a definition grew over the inserted words touching its
    edge, which cleared it) or "dropped" (nothing cleared it, so the annotation is deleted and the clue is
    annotated again, rather than the hint filing "afternoon" as a link word and the deploy failing).
    `was` is the entry before set_clue_text. A hint that already misused links before the change is left as it
    is: its words are no worse. A holder with a definitionSource has definitions that are another clue's words,
    so it is never extended."""
    ann = holder.get("annotation")
    if not isinstance(ann, dict) or not _misused_links(holder) or _misused_links(was):
        return "kept"
    text = holder["clue"]["text"]
    defs = ann.get("definitions")
    if isinstance(defs, list) and not holder.get("definitionSource"):
        spans = _inserted_spans((was.get("clue") or {}).get("text") or "", text)
        for i, d in enumerate(defs):
            at, words = d.get("at") if isinstance(d, dict) else None, d.get("text") if isinstance(d, dict) else None
            if not isinstance(at, int) or not isinstance(words, str) or text[at:at + len(words)] != words:
                continue
            lo, hi = at, at + len(words)
            grown = True
            while grown:
                grown = False
                for a, b in spans:
                    if (b <= lo and not text[b:lo].strip()) or (a >= hi and not text[hi:a].strip()):
                        lo, hi, grown = min(lo, a), max(hi, b), True
            if (lo, hi) == (at, at + len(words)):
                continue
            wide = text[lo:hi].rstrip(".,;:!?")
            if not wide or text.count(wide) != 1:
                continue
            kept = dict(d)
            d["text"], d["at"] = wide, lo
            if not _misused_links(holder):
                return "extended"
            defs[i].clear()
            defs[i].update(kept)
    del holder["annotation"]
    return "dropped"


def carry_changed_texts(old, puzzle):
    """`puzzle` with each entry that keeps `old`'s annotation word for word, under a clue
    text that differs from `old`'s, given that annotation moved to the new text
    (set_clue_text on a copy of the old entry), so a writer that changes the text and keeps
    the annotation (a reread adding " — ") does not leave the wordplay's offsets on the
    old text. An entry whose spans cannot be carried is left as it is. Itself when nothing
    changes, else a copy. An entry whose whole clue is printed at another number (annotation.as_read) is
    carried by that clue's text, whose words its annotation quotes."""
    import annotation
    import copy
    ids = ({entry_id(e) for e in (old or {}).get("entries") or ()}, {entry_id(e) for e in puzzle.get("entries") or ()})
    was = {entry_id(e): e for e in (old or {}).get("entries") or ()}
    out = None
    for i, e in enumerate(puzzle.get("entries") or ()):
        h = was.get(entry_id(e))
        if h is not None and (sid := annotation.whole_source(e)) and sid == annotation.whole_source(h) \
                and all(sid in held for held in ids):
            e, h = annotation.as_read(e, puzzle), annotation.as_read(h, old)
        elif h is not None and annotation.reads_otherwise(e) and annotation.reads_otherwise(h):
            e, h = annotation.as_read(e, puzzle), annotation.as_read(h, old)
        text = (e.get("clue") or {}).get("text")
        if (h is None or not isinstance(e.get("annotation"), dict) or not isinstance(text, str)
                or e["annotation"] != h.get("annotation") or text == (h.get("clue") or {}).get("text")):
            continue
        moved = copy.deepcopy(h)
        try:
            set_clue_text(moved, text)
        except ValueError:
            continue
        settle_new_words(moved, h)
        if out is None:
            out = copy.deepcopy(puzzle)
        if "annotation" in moved:
            out["entries"][i]["annotation"] = moved["annotation"]
        else:
            del out["entries"][i]["annotation"]
    return puzzle if out is None else out


def texts(ann):
    """The definition texts of an annotation, in clue order."""
    return [d["text"] for d in (ann or {}).get("definitions") or [] if d.get("text")]
