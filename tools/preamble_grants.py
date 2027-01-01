"""What a puzzle's preamble lets its clues leave out, read once and kept on the puzzle.

A themed puzzle's preamble may say that some clues have no definition, that it signs an anagram
no clue word does, that the wordplay drops a letter, or that it builds the altered form entered.
Each such statement is one item of the puzzle's `preambleGrants`:

    {"grants": ["noDefinition"], "clues": ["across"], "count": 7, "words": "Seven across ..."}

`words` is the preamble's own phrase, verbatim (problems() refuses any other). `clues` names the
clues it covers (an entry id, "across" or "down"; absent: any clue) and `count` the most of them
it can cover, for a preamble that counts its clues and does not say which. Every other clue keeps
the strict rules. `[]` is a preamble that was read and grants nothing; no key is one not read yet,
which grants nothing either.

A puzzle that prints no preamble but names the clue stating its theme (`themeClue`) may carry grants
too, filed by hand (a row of tools/data/preambles.json). A clue only hints at its theme, so these are
held tighter: `words` are the theme clue's own, `clues` lists by id every clue covered, never a whole
direction or none, and `noDefinition` is all it can grant.

The readings are made apart from the hints: tools/read_preamble.py asks a run of its own before
the first hint is written, apply_annotations refuses the key in a run's answers, and
validate_committed.check_hand_filed_unchanged refuses a run that edits it. They stay on the puzzle,
not in a table of their own, so one new reading remakes that puzzle's cached rows and no other's.
"""
import re
from collections import Counter

import groups
import lettered
import see_clue
from groups import entry_id
from unclued_counts import COUNT, NUMBER_WORDS

#: What can be granted besides a wordplay op (tools/wordplay.py), whose name means "this op needs
#: no indicator of its own".
NO_DEFINITION, LETTER_STEP, BUILDS_ENTRY = "noDefinition", "letterStep", "buildsEntry"
#: The one op whose grant is held to the answers (regular_faults), and the longest step such a clue may take.
REGULAR, MOST_STEP = "regular", 7
#: "Clues to the pairs of across answers have been run together": one entry's printed text holds its partner's clue too.
PARTNER_CLUE = "partnerClue"
#: "All clues to words of six and seven letters are wrongly numbered" (Listener 1470, 1591, 1694): the whole clue of a
#: covered entry is printed at another covered entry's number, which its annotation names (annotation.whole_source).
CLUE_ELSEWHERE = "clueElsewhere"
#: "All Down clues are encoded" (Listener 1503), "taken the tail-pieces out of the galley, and replaced ... in different
#: positions" (Listener 779): a covered clue is not solved from the words printed at its number (tools/clue_reads.py).
CLUE_READS = "clueReads"
#: "Figures must be substituted for any of the following Roman numerals" (Listener 1313): a covered entry may be altered
#: by a `numeral` step, its Roman numerals written as figures.
NUMERALS_AS_FIGURES = "numeralsAsFigures"
#: "Every numbered clue contains a clue to the light itself and clues to two anagrams of it, though not necessarily in
#: this order" (Listener 1246): a covered clue's definition may sit in the middle of it.
DEFINITION_ANYWHERE = "definitionAnywhere"

#: "Which are to be replaced in the diagram by other words" (Listener 1597), "entered as the other member of the
#: partnership": a covered entry may be another whole word than the answer clued, a `replacement` step.
REPLACED_WORD = "replacedWord"
#: "These lights are to be completed with the remainder of other abbreviations" (Listener 2814): part of a covered
#: answer gives way to other letters, a `deletion` then an `insertion`.
REPLACED_PART = "replacedPart"
#: "Into the diagram should be entered the numerical equivalents of the letters" (Listener 834): a covered entry is
#: one digit for each letter of its answer, a `letterValue` step.
LETTERS_AS_DIGITS = "lettersAsDigits"
#: A covered clue holds a word to take out before it is read (`removedWord`), where the preamble's own words do not say so
#: (definitions.REMOVED_WORD reads those that do) and a person found it: Listener 3366's "I did write a preamble but
#: somehow it got misplaced", whose words are the surplus ones, a word of each clue.
REMOVED_WORD = "removedWord"
#: {alteration op: the one grant that lets a covered entry take it}.
STEP_GRANTS = {"numeral": NUMERALS_AS_FIGURES, "letterValue": LETTERS_AS_DIGITS, "replacement": REPLACED_WORD}

#: "Where letters clash, enter both" (Beelzebub 1190): squares take several letters, `count` of them where the preamble
#: says how many. A fact of the grid, not of a clue (tools/full_squares.py).
#: The preamble may leave it to the message the clues spell ("Fourteen squares must be filled ...", Listener 3404): this
#: grant alone may quote the text of one of the puzzle's `messages` instead, which each clue's own letter bears out.
FULL_SQUARES = "fullSquares"
#: "20 squares where crossing words clash ... should be left blank in the final grid" (Listener 3569): both answers are entered there, so
#: the square takes two letters, though neither stays. The words and their count are read by code (with_squares_read), as a
#: reader took "left blank" for a square that no letter goes in. Not one blank only at first, which ends with one of the two (Listener 4199).
BLANK_CLASHES = re.compile(rf"\b{COUNT} (?:squares|cells) (?:where|in which)\b[^.;]{{0,60}}?\b(?:clash|clashes|disagree|conflict)\b[^.;]{{0,100}}?"
                           r"\b(?:left|leave them|remain) (?:blank|empty)\b(?! (?:initially|at first|for now|until))", re.I)
#: "A dot must be placed in the centre of 25 squares where letters clash, conceptually numbered by the separation in alphabetical
#: positions of the clashing letters" (Listener 3808): both letters stand in each, and the separations are 1 to 25, each once.
DOTTED_CLASHES = re.compile(rf"\ba dot must be placed in the cent(?:re|er) of {COUNT} (?:squares|cells) where letters clash, "
                            r"(?:conceptually )?numbered by the separation in alphabetical positions\b", re.I)
#: "Fourteen of the squares do not contribute letters to any of the answers" (Listener 3129): each is left empty, and the answers jump it.
NO_LETTERS = re.compile(rf"\b{COUNT} of the (?:squares|cells) (?:do not|don't) contribute (?:a letter|letters|any letters?) to any (?:of the )?"
                        r"(?:answers?|entry|entries|lights?)\b", re.I)
#: "The entry method for many answers exhibits the theme: affected cells (all of which are checked) must be highlighted" (Listener 3994):
#: answers go in some way of the theme's that is a fact of single squares, and every one of those is crossed. The words do not say that it is
#: several letters to a square, so the grant they make takes only a fill whose crossings prove it (full_squares._shown_unproved).
SHOWN_BY_ENTRY = re.compile(r"\b(?:entry method|method of entry)\b[^.]{0,80}?\b(?:affected|such|these) (?:squares|cells)\b[^.;\w]{0,3}"
                            r"(?:all (?:of (?:which|them) )?(?:are )?|every one (?:is )?)(?:cross-?)?checked\b", re.I)
#: "On each disc some spaces are left blank" (Listener 1556), "three cells will remain empty" (4175), "will have seven blank cells"
#: (4252), "must shade 56 empty squares" (3768): on an `openGrid` page these are squares no line fills, so the grant, by code, as a reader is told that a square left empty
#: where nothing clashes is none. A square blank only at first ends with a letter.
LEFT_EMPTY = re.compile(rf"\b(?:(?P<some>some)|{COUNT}) (?:squares|cells|spaces) (?:are|(?:will|must|should) (?:be|remain)|remain)(?: left)? "
                        r"(?:blank|empty)\b(?! (?:initially|at first|for now|until))"
                        rf"|\b(?:has|have|includes|contains) {COUNT} (?:blank|empty) (?:squares|cells|spaces)\b"
                        rf"|\b(?:must|should|to) shade {COUNT} empty (?:squares|cells|spaces)\b", re.I)
#: "will have seven blank cells and three cells containing clashes" (Listener 4252): what follows LEFT_EMPTY there, so that the count is of
#: both kinds. An `edge` page counts the clashes apart (`clashes`, open_grid.clash_faults).
AND_CLASHES = re.compile(rf" and {COUNT} (?:squares|cells|spaces) (?:containing|with|that contain) clashes\b", re.I)
#: "27 'haves' and 31 'have-nots'; the solver must make the necessary adjustment to a 'have' before entering it" (Listener 1599): the
#: answers that hold a group of letters, TH for "A Thorny Problem", put it in one square. Which group is the solver's to find; the page
#: counts the answers that have it (full_squares._haves_unproved).
HAVES = re.compile(r"\b(\d{1,3}) \W?haves\W? and (\d{1,3}) \W?have-nots\b[^.]{0,60}\badjustment to a \W?have\W? before enter(?:ing|ed)\b", re.I)
#: "Two protagonists have been wound up and there are clashes" (Listener 4150, whose clashes are battles): words that speak of a clash and
#: not of what clashes are no grant that squares take several letters.
CLASH = re.compile(r"\bclash", re.I)
OF_LETTERS = re.compile(r"\b(?:letters?|characters?|squares?|cells?|answers?|entry|entries|lights?|words?|solutions?|across|down|crossing|intersect\w*)\b", re.I)
#: "In the completed grid, every instance of certain letters must be moved ... to share a cell with another letter, leaving its
#: original cell blank" (Listener 4272): a step taken once every answer is in, a letter a square, so no answer is entered with
#: two letters in a square, and words inside it grant no `fullSquares`.
MOVED_AFTER = re.compile(r"\bin the (?:completed|finished) (?:grid|diagram)\b[^.]{0,200}?\bmoved\b[^.]{0,120}?"
                         r"\bto share (?:a|the same) (?:cell|square)\b[^.]*", re.I)
#: What such a grant has as its `why`, in place of `words`, where the preamble says nothing of it and the page's counts do
#: (Listener 1678): {"grants": ["fullSquares"], "why": "counts", "lights": {"22-down": 10, ...}}, each light whose printed
#: count is over its squares, with that count (counted_problems). Two readers of the page name the lights
#: (file_typed_pages.lay_counted). `preambleUnread` beside it: the puzzle prints instructions nobody has read for grants yet.
BY_COUNTS = "counts"
#: One light over its count alone may be a misprint.
MOST_MISPRINTS = 1

#: "The clues for the eight six-letter words in the grid each include a definition and a letter mixture which begins at the
#: beginning or ends at the ending of a word in the clue" (Listener 3146): the mixture is placed, not the definition, which
#: may then sit in the middle. The words of that length say which clues they are, where there are as many as counted.
MIXED_CLUES = re.compile(rf"\bThe clues for the {COUNT} (?P<length>[a-z]+)-letter (?:words|answers)\b[^.]{{0,40}}?"
                         r"\beach include a definition and a letter mixture\b", re.I)

#: "Surprises are in store" (Listener 4268): a covered clue prints letters to be struck out before it is read, a
#: `hiddenLetter` of kind `spare`. A person files it where the preamble leaves that to the solver; one that says so in words
#: needs no grant (hidden_messages.device_kinds), and the reader is not asked for it.
SPARE_LETTERS = "spareLetters"
#: "Each clue contains either a single letter or a group of consecutive letters that must be removed before solving" (Listener 4189): every
#: clue prints such letters, in words hidden_messages.device_kinds does not read, as only the first of each group spells anything.
#: "characters must be exiled from clues (alternately in pairs and singly) before they can be solved" (Listener 3498) says the same.
SPARE_STATED = re.compile(r"\bEach clue contains (?:either )?a single letter or (?:a )?group of consecutive letters (?:that|which) must be removed before solving\b"
                          r"|\b(?:letters|characters) must be (?:exiled|removed) from (?:the )?clues\b[^.]{0,80}?\bbefore they can be solved\b", re.I)

#: "Ten clues have no definitions" (Listener 3298), "Seven clues lack a definition" (4311): so many clues, which it does not say. A
#: reader left the sentence out of 3298's reading, so code grants it where the reading has no `noDefinition` of its own.
COUNTED_UNDEFINED = re.compile(rf"\b{COUNT} (?:(?P<way>across|down) )?clues (?:have no|lack an?|are without an?|contain no) definitions?\b(?! of (?!the(?:ir)? answers?\b))", re.I)

#: "The treasure at 55. All of the treasure should be marked with one X" (Listener 3298): on an `openGrid` page whose lines state
#: their paths, one line's whole answer is one square, which takes a sign and keeps the letter its crossing answers give it. The
#: `words` name its number, AT_NUMBER, which is all that says which square (open_grid.marked_faults). A person files it.
MARKED_SQUARE = "markedSquare"
AT_NUMBER = re.compile(r"\bat (\d+)\b")

#: "The clue number, its associated length, wordplay, and grid entry relate to each other throughout" (Listener 3886), which leaves
#: the definition out: every clue it covers defines another one's answer, of as many letters, and that one defines its own
#: (swapped). No code reads that in such words, so a person files it, and it is held tighter than a preamble that says it
#: outright (definitions.DEFINITION_ELSEWHERE): no clue keeps its own definition, and the clues go in pairs.
DEFINITION_SWAPPED = "definitionSwapped"

#: "SWINGS ENTERED AS ANAGRAMS ROUNDABOUTS BACK TO FRONT" (Listener 3519, a message its clues spell and its preamble only points to):
#: each covered answer is altered twice before entry, by one of the grant's `chains` of ops and no other. A person files it, with the
#: `count` of the answers so altered, which a solved puzzle has to hold exactly (two_step_faults).
TWO_STEPS = "twoSteps"
#: A chain of three is two steps and then the answer turned about, and only where the preamble has entries run the other way
#: (Listener 3007: "Thirty-eight radial solutions run from the rim inwards, the other ten vice versa").
TURNED_ABOUT = re.compile(r"(?i)\bvice versa\b|\bbackwards?\b|\brevers(?:e|ed|al)\b|\bcentre (?:to|towards) (?:the )?(?:circumference|rim|perimeter)\b"
                          r"|\b(?:from the centre|centre outwards)\b")
#: The same said of a round grid's radial lights alone (Listener 2892: "radially outwards or inwards").
EITHER_WAY = re.compile(TURNED_ABOUT.pattern + r"|\b(?:outwards?\s+or\s+inwards?|inwards?\s+or\s+outwards?)\b")
#: A `solutionNote` by which each answer is entered as its odd letters and then its last one, so one of odd length has that letter
#: twice (Listener 3769, "Miscellaneous Pieces": ONYCHIA goes in as OYHAA).
ODD_THEN_LAST = re.compile(r"\bentered using only their odd letters and their final letter\b", re.I)

#: Every Down clue leads to two answers, PARTISAN and BARTISAN, one with a P or a Q the other lacks (canberra-840213, whose 16 across is
#: MIND YOUR PS AND QS): these letters, on a grant of LOST_OR_CHANGED that names its clues by id. A person files it, and each hinted
#: clue it covers has to print two counts and make its answer from the other one by that single letter (other_answer_faults).
OTHER_ANSWER = "otherAnswer"
LOST_OR_CHANGED = frozenset({"deletion", "substitution"})

GROUPS = ("across", "down")


def chain_of(puzzle, eid, fits):
    """The chain of ops that a `twoSteps` grant gives the light `eid`, whose steps may be any of `fits`, a list of ops for each; or None."""
    return next((chain for g in of_entry(puzzle, eid) if TWO_STEPS in g["grants"] for chain in g.get("chains") or []
                 if len(chain) == len(fits) and all(op in fit for op, fit in zip(chain, fits))), None)


def other_answer_faults(puzzle):
    """What is wrong with the clues a grant with OTHER_ANSWER covers: it is no such grant, a clue does not print two counts, or its hint
    does not make the answer entered from another word by dropping or changing one of the letters."""
    out = []
    for g in puzzle.get("preambleGrants") or []:
        if OTHER_ANSWER not in g:
            continue
        if not set(g["grants"]) <= LOST_OR_CHANGED or not g.get("clues") or set(g["clues"]) & set(GROUPS):
            out.append(f"preambleGrants: `{OTHER_ANSWER}` goes with {' and '.join(sorted(LOST_OR_CHANGED))} alone, on clues named by id")
            continue
        for e in puzzle.get("entries") or []:
            eid, ann = entry_id(e), e.get("annotation")
            if eid not in g["clues"]:
                continue
            if not (e.get("clue") or {}).get("pairedCount"):
                out.append(f"preambleGrants: {eid} prints one count, so nothing says it leads to two answers")
            elif ann and not any(one_letter_off(way, e.get("solution"), g[OTHER_ANSWER])
                                 for way in [ann.get("wordplay") or {}, *(ann.get("alsoWordplay") or [])]):
                out.append(f"{eid}: no wordplay makes the answer from its other answer by one {' or '.join(g[OTHER_ANSWER])} dropped or changed")
    return out


def one_letter_off(way, solution, letters):
    """Whether the wordplay `way` is one deletion or substitution, with no indicator, from a clue's word that is `solution` but for one
    of `letters`, dropped or changed."""
    if way.get("op") not in LOST_OR_CHANGED or way.get("indicators") or not way.get("parts"):
        return False
    word, solution = (re.sub(r"[^A-Z]", "", str(s or "").upper()) for s in (way["parts"][0].get("gives"), solution))
    # KIPPS parts from KIPS after its first P: the letter there is a P either way
    at = next((i for i, (a, b) in enumerate(zip(word, solution)) if a != b), len(solution))
    rest = solution[at + (len(word) == len(solution)):]
    return word[at:at + 1] in tuple(letters) and word[at + 1:] == rest


def quoted_note(puzzle, grant):
    """Whether a `twoSteps` grant quotes the rule of entry that the paper printed only with the solution (`solutionNote`)."""
    return grant["grants"] == [TWO_STEPS] and grant["words"] in ((puzzle.get("solutionNote") or {}).get("text") or "")


def odd_then_last_faults(puzzle):
    """The altered answers of a puzzle that are not the odd letters of the whole answer and then its last one (ODD_THEN_LAST)."""
    out = []
    for e in puzzle.get("entries") or []:
        whole = re.sub(r"[^A-Z]", "", ((e.get("alteration") or {}).get("from") or "").upper())
        if not whole or e.get("solution") != whole[::2] + whole[-1]:
            out.append(f"{entry_id(e)}: {e.get('solution')} is not the odd letters and the last one of {whole or 'any answer'}, as solutionNote says")
    return out


def two_step_faults(puzzle):
    """What is wrong with the answers of a solved puzzle that a `twoSteps` grant covers: as many are altered by its chains as it counts,
    and where some lose letters and some gain them, those that one loses are those that another gains ("What you lose on the swings
    you gain on the roundabouts": MASSEUR less USE, CAROLS with USE). A grant with a chain that both loses and gains trades no letters
    between answers, each one's letters being replaced within it (Listener 3017: BERLINE, drawn to BRIE, and two more words). By a
    rule of the paper's own `solutionNote` (quoted_note) every answer of the puzzle has to follow that rule instead. The answers are
    those of the lights and of the clue lines entered off them (offGrid) that hold a clue's words."""
    grants = [g for g in (puzzle or {}).get("preambleGrants") or [] if TWO_STEPS in g["grants"]]
    clued = [(cid, x) for cid, x in groups.clue_holders(puzzle) if (x.get("clue") or {}).get("text") or x.get("alteration")] if grants else []
    if not clued or not all(x.get("solution") for _, x in clued):
        return []
    out = []
    for g in grants:
        lost, gained, made = [], [], []
        for cid, e in clued:
            steps = (e.get("alteration") or {}).get("steps") or []
            if [s["op"] for s in steps] not in g["chains"]:
                continue
            made.append(cid)
            before = e["alteration"]["from"]
            for s in steps:
                after = s.get("gives") or e["solution"]
                if s["op"] in ("deletion", "insertion"):
                    longer, shorter = Counter(max(before, after, key=len)), Counter(min(before, after, key=len))
                    (lost if s["op"] == "deletion" else gained).append("".join(sorted((longer - shorter).elements())))
                before = after
        if len(made) != g["count"]:
            out.append(f"{len(made)} answers are altered by the two steps of {g['words']!r}, not {g['count']}: {', '.join(made)}")
        if quoted_note(puzzle, g):
            out += odd_then_last_faults(puzzle)
        elif (lost and gained and sorted(lost) != sorted(gained)
              and not any({"deletion", "insertion"} <= set(chain) for chain in g["chains"])):
            out.append(f"the letters lost ({', '.join(sorted(lost))}) are not those gained ({', '.join(sorted(gained))}), by {g['words']!r}")
    return out


def swapped(puzzle):
    """{entry id: entry} of the clues whose definitions a `definitionSwapped` grant puts in one another. A clue that only points
    at the preamble, or that the page prints none for, defines nothing."""
    return {entry_id(e): e for e in (puzzle or {}).get("entries") or [] if allows(puzzle, DEFINITION_SWAPPED, entry_id(e))
            and (text := (e.get("clue") or {}).get("text")) and not only_points(text)}


def marked_number(puzzle):
    """The number of the light whose whole answer a `markedSquare` grant puts in one square, or None."""
    return next((int(m[1]) for g in (puzzle or {}).get("preambleGrants") or [] if MARKED_SQUARE in g["grants"]
                 and (m := AT_NUMBER.search(g.get("words") or ""))), None)

#: Preambles that say clues were run together (cryptic-21783: "clues to the pairs of across answers have been run together"):
#: read again for `partnerClue` by tools/read_preamble.py --again, though an earlier reading granted nothing.
#: "One kind consists of two clues joined together consecutively" (Listener 1644) says the same.
TWO_CLUES = re.compile(r"\btwo\s+clues,?\s+(?:side\s+by\s+side|joined\s+together\s+consecutively)\b", re.I)
#: "clues, the first line of which refers to the light to be inserted, the second line containing a clue to the next light"
#: (Listener 1430): the first line of each clue is its own, the second the next answer's.
NEXT_LINE = re.compile(r"\bfirst\s+(line|sentence|half)\b[^.;]*\bsecond\s+(?:\1\b)?[^.;]*\bclue\s+to\s+the\s+next\b", re.I)
RUN_TOGETHER = re.compile(r"\brun[- ]together\b|\bruns? together\b|" + TWO_CLUES.pattern, re.I)


def stated(puzzle):
    """The special instructions held for the puzzle, spaces collapsed: the printed `preamble`, else the text of
    its `preambleReport`, else "". A report that is `beside` the printed preamble follows it."""
    report = puzzle.get("preambleReport") or {}
    said = [puzzle.get("preamble"), report.get("text")] if report.get("beside") else [puzzle.get("preamble") or report.get("text")]
    return " ".join(" ".join(str(text) for text in said if text).split())


def drop_replaced(puzzle):
    """Take the `preambleReport` off `puzzle` where the printed `preamble` it stood for is now held. One that is `beside` says what
    the printed preamble does not, so it stays."""
    if puzzle.get("preamble") and not (puzzle.get("preambleReport") or {}).get("beside"):
        puzzle.pop("preambleReport", None)


#: How a pointer may print the answer's length: "(7)", "(two words)", "(12, three words)", "(11, hyphenated)".
_SHAPE = r"(?:\d+(?:[,-]\d+)*|(?:\d+|two|three|four|five|six|seven|eight|nine|ten)\s+words|hyphenated)"
#: A clue that, whole, only sends the solver to the preamble: "See preamble", "[See special instructions]",
#: "See heading" (telegraph-16914), "Unclued — see preamble", or "Unclued" alone. A thematic puzzle prints it on each light it leaves unclued (Listener No 3144's 1, 5 and
#: 10 Down), so it holds no definition and no wordplay, and the same words on two lights lose no clue.
POINTER = re.compile(r"[\s\[(*]*(?:(?:unclued\W+)?see\s+(?:the\s+)?(?:special\s+)?(?:preamble|introduction|instructions|rubric|heading)\b|unclued\b)"
                     rf"[\s.,;:]*(?:\({_SHAPE}(?:,\s*{_SHAPE})?\))?[\s.…\])]*", re.IGNORECASE)


def only_points(text):
    """Whether a clue's whole printed `text` points at the preamble or says only that it is unclued (POINTER). The one test of it: a clue with any
    words of its own beside the pointer ("[see preamble] \"In Trump I reside\"") is a clue like any other."""
    return bool(POINTER.fullmatch(text or ""))


#: A clue line that prints its answer's length and nothing else: "(7)", "(four words)".
_LENGTH_ALONE = re.compile(rf"\s*(?:\(\s*{_SHAPE}(?:\s*[,;]\s*{_SHAPE})*\s*\))?\s*", re.IGNORECASE)


def only_length(entry):
    """Whether `entry`'s clue prints its answer's length and no word. A clue lost in filing (`missing`, or nothing
    held at all) is not one."""
    clue = entry.get("clue") or {}
    text = clue.get("text") or ""
    return (not clue.get("missing") and bool(text.strip() or clue.get("enumeration"))
            and bool(_LENGTH_ALONE.fullmatch(text)))


def no_words(text):
    """Whether a clue's printed `text`, by itself, holds no word to work: a pointer at the preamble or at another
    light, or a length alone."""
    text = text or ""
    return only_points(text) or groups.is_pointer(text, counted=True) or bool(
        text.strip() and _LENGTH_ALONE.fullmatch(text))


def pointed_at(puzzle, entry):
    """Whether `entry`'s clue gives the solver no word to work, so its hint may be definedByPreamble with no wordplay,
    granted or not. It only points at special instructions the puzzle holds; or, in a puzzle with instructions or a
    `themeClue`, it prints only its length, or is "See N" at the one light that states the theme or prints only its
    length. A "See N" at a clue with words of its own is not one: that is a split answer's link, or see_clue's."""
    theme = puzzle.get("themeClue")
    if stated(puzzle) and only_points((entry.get("clue") or {}).get("text")):
        return True
    if not (stated(puzzle) or theme):
        return False
    if only_length(entry):
        return True
    ptr = see_clue.pointer(entry)
    if ptr is None:
        return False
    number, said = ptr
    at = [e for e in puzzle.get("entries") or [] if e is not entry and lettered.place(e) == number
          and (said is None or e["direction"] == said)]
    return len(at) == 1 and (only_length(at[0]) or entry_id(at[0]) == theme)


#: What a run is told to write for such a clue: in its copy of the puzzle, in the check that refuses it withheld, and
#: beside a clue due again.
POINTER_HOW = ("its clue gives no words to work (it only points at the preamble or at another light, says only that it "
               "is unclued, or prints only its length), so it has no definition and no wordplay to give and is not withheld for that: write "
               "`\"definedByPreamble\": true` with no `def` and no `wp`, and a `definitionFit` that says what the preamble, "
               "or the theme clue's answer, says of this light and how the answer fits it, with what the grid leaves out "
               "where it holds the answer altered")


#: What a run is told a `preambleReport` is, per its `from`.
REPORT_NOTE = {
    "blog": "a solver's blog description of the special instructions, in our words, NOT the printed wording: "
            "never call or quote it as the paper's words",
    "answers": "the special instructions as worked out from the answers, in our words, NOT the printed wording: "
               "never present it as printed",
}


def wants_partner(puzzle):
    """Whether the puzzle's preamble says clues are run together and its reading does not yet grant partnerClue."""
    return bool(RUN_TOGETHER.search(stated(puzzle))) and "preambleGrants" in puzzle \
        and not any(PARTNER_CLUE in g["grants"] for g in puzzle["preambleGrants"])


#: Printer's Devilry: the printer deleted the answer from each passage, so no clue word signals the deletion either.
DEVILRY = re.compile(r"\bprinter[’']s devilry\b|\bprinter\b[^.]{0,40}\b(?:removed|omitted|deleted)\b", re.I)


#: A clue that also holds an indication of what its answer loses (Listener 3207: "subsidiary indications to the word removed
#: and to the residue to be entered in the diagram"): its wordplay builds the piece taken out too, and no word says "take out".
REMOVED_CLUED = re.compile(r"\b(?:indications?|clues?|wordplay|definitions?)\b[^.]{0,40}\b(?:to|of|for)\b[^.]{0,30}"
                           r"\b(?:words?|parts?|portions?|pieces?|letters) (?:(?:that|which) (?:is|are|was|were) )?(?:to be )?"
                           r"(?:removed|omitted|extracted|deleted|excised|(?:taken|cut) out)\b", re.I)


def _unsigned_deletions(puzzle, kind, says, why):
    """Problems of the items granting `kind` in a sentence that `says` something was deleted, where the clues they reach
    have no `deletion`."""
    said = [s for s in re.split(r"(?<=\.)\s+", stated(puzzle)) if says.search(s)]
    out = []
    for g in puzzle.get("preambleGrants") or []:
        words = " ".join(str(g.get("words") or "").split())
        if kind not in g["grants"] or not (says.search(words) or any(words in s for s in said)):
            continue
        lacking = [entry_id(e) for e in puzzle.get("entries") or []
                   if covers(g, entry_id(e)) and not allows(puzzle, "deletion", entry_id(e))]
        if lacking:
            out.append(f"preambleGrants: {g['words']!r} is {why}: grant \"deletion\" as well as \"{kind}\" for "
                       f"{', '.join(lacking)}")
    return out


def devilry_problems(puzzle):
    """Problems of a fresh reading only (read_preamble.ask), never of a committed one: words saying the printer
    deleted the answer sign `noDefinition` for a clue and not `deletion`."""
    return _unsigned_deletions(puzzle, NO_DEFINITION, DEVILRY,
                               "Printer's Devilry, where the answer is what the printer deleted")


def removed_clued_problems(puzzle):
    """Problems of a fresh reading only, as devilry_problems': words saying the clue also indicates what is removed
    (REMOVED_CLUED) sign `buildsEntry` for a clue and not `deletion`."""
    return _unsigned_deletions(puzzle, BUILDS_ENTRY, REMOVED_CLUED,
                               "a clue that also indicates what is removed, which its wordplay builds and then takes out")


#: What the run's copy of such a puzzle says, under REMOVED_KEY (removed_clued).
REMOVED_KEY = "removedPieceClued"
REMOVED_HOW = ("the preamble says each of these clues also indicates the piece that is removed. Its wordplay builds the entry "
               "and the removed piece side by side and takes the piece out, with no indicator: "
               "`del(<the entry's pieces> + <the removed piece's pieces>, REMOVED)`, as in "
               "`del([vehicle]CAR + [favourite]PET, PET)` for CAR, made from CARPET. Leave no clue word of either out")


def removed_clued(puzzle, eids):
    """Those of the clues `eids` whose wordplay also builds the piece their answer loses: the words of the `buildsEntry`
    grant that reaches them say so, and the preamble signs their `deletion`."""
    return [i for i in eids if allows(puzzle, "deletion", i)
            and any(BUILDS_ENTRY in g["grants"] and REMOVED_CLUED.search(" ".join(str(g.get("words") or "").split()))
                    for g in of_entry(puzzle, i))]


def misplaced_problems(puzzle):
    """Problems of a fresh reading only (read_preamble.refused), as devilry_problems': clues that hold a one-word definition
    of their own light but belong as a whole to another (definitions.misplaced_definitions) are not wrongly numbered, as
    `clueElsewhere` would have it: the definition is at its own number, and only the wordplay is another clue's."""
    import definitions    # it imports this module
    moved = [i for i in misnumbered(puzzle) if definitions.misplaced_definitions(puzzle, i)]
    return [f"preambleGrants: each of {', '.join(moved)} holds the definition of its own light, by the preamble, so its whole "
            f"clue is not at another number: do not grant \"{CLUE_ELSEWHERE}\" (a hint names the clue of its wordplay in "
            f"`wordplaySource`, which needs no grant)"] if moved else []


def without_misplaced(puzzle):
    """(`puzzle`, what was dropped): a fresh reading less each `clueElsewhere` that every clue it covers makes a mistake
    (misplaced_problems), its other grants kept: that one grant is never on offer there, so it is no reason to refuse the
    rest. One that also covers clues the preamble does not speak so of is left, for misplaced_problems to refuse."""
    import definitions    # it imports this module
    ids, kept, dropped = [entry_id(e) for e in puzzle.get("entries") or []], [], []
    for g in puzzle.get("preambleGrants") or []:
        reached = [i for i in ids if covers(g, i)] if CLUE_ELSEWHERE in g["grants"] else []
        if not reached or not all(definitions.misplaced_definitions(puzzle, i) for i in reached):
            kept.append(g)
            continue
        dropped.append(g["words"])
        if rest := [k for k in g["grants"] if k != CLUE_ELSEWHERE]:
            kept.append({**g, "grants": rest})
    return ({**puzzle, "preambleGrants": kept} if dropped else puzzle), dropped


def unread(puzzle):
    """Whether the puzzle holds special instructions nobody has read for grants."""
    return bool(stated(puzzle)) and ("preambleGrants" not in puzzle or any("preambleUnread" in g for g in puzzle["preambleGrants"]))


def by_counts(puzzle):
    """{light: its printed count} of the lights a `fullSquares` grant takes from the page's counts (BY_COUNTS)."""
    return {light: count for g in (puzzle or {}).get("preambleGrants") or [] if g.get("why") == BY_COUNTS
            for light, count in g["lights"].items()}


#: "The eight clues listed first are normal" (Listener 1935): clues told apart by their place in the printed list, which a
#: puzzle's file does not keep, so the ids a reader gives for them are a guess.
LISTED_APART = re.compile(r"\bclues?\s+(?:(?:that|which)\s+)?(?:are\s+)?(?:listed|printed|given|placed)\s+(?:first|last)\b", re.I)


def by_place(puzzle, grants):
    """The reading `grants` with each `definitionAnywhere` that names clues by id under a preamble of LISTED_APART held to
    how many they are, not which: 1935's reader named 12-down for 5-down, whose right definition was then refused."""
    if not LISTED_APART.search(stated(puzzle)):
        return grants
    return [{**{k: v for k, v in g.items() if k != "clues"}, "count": len(set(g["clues"]))}
            if g.get("grants") == [DEFINITION_ANYWHERE] and g.get("clues") and "count" not in g and not set(g["clues"]) & set(GROUPS) else g
            for g in grants]


def with_counted(puzzle, grants):
    """The reading `grants` of the puzzle's preamble beside the grant its counts gave it, now that the preamble is read."""
    kept = [{k: v for k, v in g.items() if k != "preambleUnread"} for g in puzzle.get("preambleGrants") or [] if g.get("why") == BY_COUNTS]
    return kept + grants if isinstance(grants, list) else grants


#: "their clues (which are partial), grouped in chronological order, are:— 16ac(A), 17(B), 19(B), 6(B) 26(B)" (Guardian 20740): the
#: clues with no definition, by the numbers printed in two diagrams. The page's own labels (an entry's `label`, "16A A") say which
#: light each is; a reader matched sixteen of them to the lights that happen to be stored under those numbers. Labels with only a
#: space between are one linked answer's ("15(B) 2(A)"), whose `group` tells 15 down from 15 across.
PARTIAL_LIST = re.compile(r"(?i)\bclues\s*\(which\s+are\s+partial\)[^:.]*:[\s—–-]*(?P<list>[^.:]+)\.")
PRINTED_LABEL = re.compile(r"(?<!\d)(\d+)\s*(ac|d)?\s*\(([A-Z])\)")


def listed_partial(puzzle):
    """The `noDefinition` grant of the clues PARTIAL_LIST prints by label, or None: where one of them is no light's label, or two
    lights', the list is not understood and nothing is read."""
    said = PARTIAL_LIST.search(stated(puzzle))
    if not said:
        return None
    lights = {}
    for e in puzzle.get("entries") or []:
        if got := re.fullmatch(r"(\d+)([AD]) ([A-Z])", str(e.get("label") or "")):
            lights.setdefault((got[1], got[3]), {})[got[2]] = entry_id(e)
    groups_of = {entry_id(e): e.get("group") or [] for e in puzzle["entries"]} if lights else {}
    clues = []
    for answer in re.split(r"[,;]|\band\b", said["list"]):
        found = []
        for number, way, part in PRINTED_LABEL.findall(answer):
            here = lights.get((number, part)) or {}
            found.append([here[w] for w in here if w == (way[0].upper() if way else w)])
        # of two lights of one number and diagram, the one linked to the answer's other lights
        found = [[i for i in some if len(some) == 1 or any(set(groups_of[i]) & set(more) for more in found if more is not some)]
                 for some in found]
        if any(len(some) != 1 for some in found):
            return None
        clues += [some[0] for some in found]
    return {"grants": [NO_DEFINITION], "clues": list(dict.fromkeys(clues)), "words": said[0][:-1]} if clues else None


def _of_list(grant, listed):
    """Whether `grant` is a reader's own `noDefinition` for the clues the preamble lists (`listed`)."""
    words = " ".join(str(grant.get("words") or "").split())
    return grant.get("grants") == [NO_DEFINITION] and bool(words) and (words in listed["words"] or listed["words"] in words)


def regular_faults(puzzle, grant):
    """What is wrong with a grant of `regular`: clues whose letters, taken at one step from the first, spell their lights with nothing
    in the words to say so (Listener 1644's "entirely otiose" clues, every fifth letter). The preamble leaves the step to the solver,
    so a person files it, naming each clue; every solved light of them has to be spelled so, at one step for all, and no other may be."""
    import az_letters
    import clue_reads
    if not grant.get("clues") or set(grant["clues"]) & set(GROUPS):
        return [f"preambleGrants: `{REGULAR}` names by id every clue it covers"]
    steps, lights = [], {entry_id(e): e for e in puzzle.get("entries") or []}
    for eid, e in lights.items():
        if not e.get("solution"):
            continue
        word, text = az_letters.letters((e.get("alteration") or {}).get("from") or e["solution"]), az_letters.letters(clue_reads.text_of(e))
        steps.append((eid, {n for n in range(2, MOST_STEP + 1) if text[::n] == word}))
    out = []
    shared = set.intersection(*(got for eid, got in steps if eid in grant["clues"])) if any(eid in grant["clues"] for eid, _ in steps) else set()
    if any(eid in grant["clues"] for eid, _ in steps) and not shared:
        bad = [eid for eid, got in steps if eid in grant["clues"] and not got]
        out.append(f"preambleGrants: `{REGULAR}` covers clues whose letters at one step from the first do not spell the light"
                   + (f": {', '.join(bad)}" if bad else ", at no step they share"))
    if left := [eid for eid, got in steps if eid not in grant["clues"] and got & shared]:
        out.append(f"preambleGrants: `{REGULAR}` leaves out {', '.join(left)}, whose letters at the same step spell the light")
    return out


def blank_clashes(puzzle):
    """The `fullSquares` grant the preamble's own words make by BLANK_CLASHES, DOTTED_CLASHES or NO_LETTERS, with the count they give, or None."""
    said = next(filter(None, (rule.search(stated(puzzle)) for rule in (BLANK_CLASHES, DOTTED_CLASHES, NO_LETTERS))), None)
    count = said and (int(said[1]) if said[1].isdigit() else NUMBER_WORDS.get(said[1].lower()))
    return {"grants": [FULL_SQUARES], "count": count, "words": said[0]} if count else None


def shown_by_entry(puzzle):
    """The words of the puzzle's preamble that make the grant of SHOWN_BY_ENTRY, or None."""
    said = SHOWN_BY_ENTRY.search(stated(puzzle))
    return said and said[0]


#: "The grid represents Dipper's rockery, which has spaces for five rocks of equal size but different shapes" (Listener 4255): the
#: rocks are empty squares, which no line fills. The words count the shapes, not the squares, and full_squares holds the squares
#: a fill leaves empty to them (`shapes` on the grant, set by code alone).
SHAPED_EMPTY = re.compile(rf"\bspaces for {COUNT} [a-z]+ of equal size but different shapes\b", re.I)


#: "In each cell where crossing entries clash, both letters are to be entered, in either order; the two letters specify the cell's
#: grid coordinates. The indexing row and column (shaded) comprise the 26 letters of the alphabet" (Listener 4263): the clashes are
#: not counted, and need not be, as each names its own square (`coordinates` on the grant, set by code alone; full_squares proves them).
COORDINATES = re.compile(r"\bwhere crossing entries clash, both letters are to be entered, in either order; the two letters specify the "
                         r"cell['\u2019]s grid coordinates\. The indexing row and column (?:\(shaded\) )?comprise the 26 letters of the alphabet\b", re.I)


def coordinates(puzzle):
    """The `fullSquares` grant that the preamble's own words make by COORDINATES, or None."""
    said = COORDINATES.search(stated(puzzle))
    return {"grants": [FULL_SQUARES], "coordinates": True, "words": said[0]} if said else None


def empty_squares(puzzle):
    """The `fullSquares` grant that the preamble of an `openGrid` page makes by LEFT_EMPTY, with the count it gives, or None. The
    count takes in the squares with clashes that the same words count (AND_CLASHES). Or by SHAPED_EMPTY, with its count of shapes."""
    shaped = SHAPED_EMPTY.search(stated(puzzle)) if "openGrid" in puzzle and "blocksToAdd" not in puzzle else None
    count = shaped and (int(shaped[1]) if shaped[1].isdigit() else NUMBER_WORDS.get(shaped[1].lower()))
    if count:
        return {"grants": [FULL_SQUARES], "shapes": count, "words": shaped[0]}
    said = LEFT_EMPTY.search(stated(puzzle)) if "openGrid" in puzzle and "blocksToAdd" not in puzzle else None
    if not said:
        return None
    number = next((g for g in said.groups() if g and g != said["some"]), None)
    count = number and (int(number) if number.isdigit() else NUMBER_WORDS.get(number.lower()))
    clashes = and_clashes(stated(puzzle), said.end()) if count else None
    if clashes:
        return {"grants": [FULL_SQUARES], "count": count + clashes[0], "words": said[0] + clashes[1]}
    return {"grants": [FULL_SQUARES], **({"count": count} if count else {}), "words": said[0]} if count or said["some"] else None


def and_clashes(text, at=0):
    """(how many squares with clashes, the words) that `text` says straight on from `at` (AND_CLASHES), or None."""
    said = AND_CLASHES.match(text, at)
    count = said and (int(said[1]) if said[1].isdigit() else NUMBER_WORDS.get(said[1].lower()))
    return (count, said[0]) if count else None


def counted_undefined(puzzle):
    """The `noDefinition` grant that the preamble's own words make by COUNTED_UNDEFINED, with the count they give, or None."""
    said = COUNTED_UNDEFINED.search(stated(puzzle))
    count = said and (int(said[1]) if said[1].isdigit() else NUMBER_WORDS.get(said[1].lower()))
    return {"grants": [NO_DEFINITION], **({"clues": [said["way"].lower()]} if said["way"] else {}), "count": count, "words": said[0]} if count else None


#: "The words to be inserted in the diagram sound the same as the answers to the clues, but are spelt differently (and, of course,
#: have different meanings)" (Listener 758): every light is another word than its clue's answer, so no clue defines its light.
#: Said of all the words, and with the different meaning: a preamble of homophones, or of some entries, says neither.
SOUND_ENTERED = re.compile(r"(?:^|[.!?]\s+)((?:all )?the words to be (?:inserted|entered)\b[^.!?]{0,40}?\bsounds? (?:the same as|like) the answers to "
                           r"the clues\b[^.!?]{0,80}?\bdifferent meanings\b\)?)", re.I)


def sound_entered(puzzle):
    """The `noDefinition` grant that the preamble's own words make by SOUND_ENTERED, or None."""
    said = SOUND_ENTERED.search(stated(puzzle))
    return said and {"grants": [NO_DEFINITION], "words": said[1]}


def mixed_clues(puzzle):
    """The `definitionAnywhere` grant that the preamble's own words make by MIXED_CLUES, naming the lights of the length
    they give, or None where those are not as many as counted."""
    said = MIXED_CLUES.search(stated(puzzle))
    if not said:
        return None
    count, length = (int(w) if w.isdigit() else NUMBER_WORDS.get(w.lower()) for w in (said[1], said["length"]))
    ids = [entry_id(e) for e in puzzle.get("entries") or [] if e.get("length") == length]
    return {"grants": [DEFINITION_ANYWHERE], "clues": ids, "words": said[0]} if ids and len(ids) == count else None


def haves(puzzle):
    """(how many answers have the group of letters that takes one square, how many have not) by the preamble (HAVES), or None."""
    said = HAVES.search(stated(puzzle))
    return said and (int(said[1]), int(said[2]))


def bare_clash(grant):
    """Whether `grant` has squares take several letters on words that say there are clashes and not of what (CLASH, OF_LETTERS)."""
    words = str(grant.get("words") or "")
    return grant.get("grants") == [FULL_SQUARES] and bool(CLASH.search(words)) and not OF_LETTERS.search(words)


def moved_after(puzzle, grant):
    """Whether `grant`'s words are of a move made in the completed grid (MOVED_AFTER), so no `fullSquares`."""
    words = str(grant.get("words") or "")
    return grant.get("grants") == [FULL_SQUARES] and bool(words) and any(words in m[0] for m in MOVED_AFTER.finditer(stated(puzzle)))


#: "There are two solutions; the 'design' is the same for each solution" (Listener 1486, 1530, 1571).
TWO_SOLUTIONS = re.compile(r"\bthere\s+are\s+two\s+solutions\b", re.I)


def two_solutions(puzzle):
    """The `partnerClue` grant that a preamble of two solutions makes (TWO_SOLUTIONS), for the clue lines where each prints
    the clues of two answers, one of each solution (`offGrid` with `answers` 2), or None."""
    said = TWO_SOLUTIONS.search(stated(puzzle))
    ids = [cid for cid, item in groups.off_grid(puzzle) if item.get("answers") == 2]
    return {"grants": [PARTNER_CLUE], "clues": ids, "words": said[0]} if said and ids else None


def with_squares_read(puzzle, grants):
    """The reading `grants` of the puzzle's preamble with the grant of blank_clashes, left_blank, shown_by_entry, empty_squares or HAVES, in place of any `fullSquares` of the reader's own;
    and with none where each square is entered by one method, so as one letter (entry_method), nor on a bare clash (bare_clash)
    or a move made in the completed grid (moved_after).
    A `definitionAnywhere` of clues told apart by their place in the list is counted (by_place).
    Beside them, `definitionAnywhere` for the clues of mixed_clues where the reader granted it to none, `spareLetters` where the preamble says it of every clue (SPARE_STATED), and `noDefinition` where it counts the
    clues with none (counted_undefined) and the reader granted that to no clue; and `partnerClue` for the lines of two_solutions."""
    import entry_method    # both import this module
    import left_blank
    said = blank_clashes(puzzle) or ((words := left_blank.words_of(puzzle) or shown_by_entry(puzzle)) and {"grants": [FULL_SQUARES], "words": words}) or empty_squares(puzzle) or coordinates(puzzle) \
        or ((have := HAVES.search(stated(puzzle))) and {"grants": [FULL_SQUARES], "words": have[0]})
    if not isinstance(grants, list) or not all(isinstance(g, dict) for g in grants):
        return grants
    grants = by_place(puzzle, [g for g in grants if not (bare_clash(g) or moved_after(puzzle, g))])
    if (spare := SPARE_STATED.search(stated(puzzle))) and not any(SPARE_LETTERS in (g.get("grants") or ()) for g in grants):
        grants.append({"grants": [SPARE_LETTERS], "words": spare[0]})
    if (mixed := mixed_clues(puzzle)) and not any(DEFINITION_ANYWHERE in (g.get("grants") or ()) for g in grants):
        grants.append(mixed)
    if (none := counted_undefined(puzzle)) and not any(NO_DEFINITION in (g.get("grants") or ()) for g in grants):
        grants.append(none)
    if (heard := sound_entered(puzzle)) and not any(NO_DEFINITION in (g.get("grants") or ()) for g in grants):
        grants.append(heard)
    if (pairs := two_solutions(puzzle)) and not any(PARTNER_CLUE in (g.get("grants") or ()) for g in grants):
        grants.append(pairs)
    if listed := listed_partial(puzzle):
        grants = [g for g in grants if not _of_list(g, listed)] + [listed]
    if not (said or entry_method.stated(puzzle)):
        return grants
    return [g for g in grants if g.get("grants") != [FULL_SQUARES]] + ([said] if said else [])


def behind(puzzle):
    """The grants the code reads in the puzzle's preamble by itself (with_squares_read) of kinds its stored reading holds nowhere: that
    reading was made before the code knew the words (Listener 3498's "characters must be exiled from clues")."""
    grants = puzzle.get("preambleGrants")
    if not grants and grants != [] or not stated(puzzle):
        return []
    held = {kind for g in grants for kind in g["grants"]}
    return [g for g in with_squares_read(puzzle, grants) if not held & set(g["grants"])]


def counted_problems(puzzle, grant):
    """What is wrong with a `fullSquares` grant that rests on the page's counts: more lights than a misprint accounts for, each
    with fewer squares than the count the page prints for it, at its clue or where the running text cites it, and every other
    counted light of its own just as many. A solved light has its count's letters, or those of the count meant where the paper's is a slip on
    record (source_rows.printed_count_wrong)."""
    import enumeration
    import source_rows    # it imports provenance, which imports this module
    by_id = {entry_id(e): e for e in puzzle.get("entries") or []}
    text = " ".join(str((line.get("clue") or {}).get("text") or "") for line in puzzle.get("offGrid") or [])
    out, lights = [], grant["lights"]
    if grant["grants"] != [FULL_SQUARES] or {"words", "clues", "count", "halves"} & set(grant):
        out.append(f"a grant by `why` is `{FULL_SQUARES}` alone, with its `lights` and nothing else")
    if len(lights) <= MOST_MISPRINTS:
        out.append("one light over its squares may be a misprinted count: two or more are needed")
    for light, count in lights.items():
        e = by_id.get(light)
        said = sum(enumeration.counts(((e or {}).get("clue") or {}).get("enumeration")))
        if e is None:
            out.append(f"{light} is no light of this puzzle")
        elif said != count and (said or not re.search(rf"(?<!\d){e['number']}(?!\d)[^()\d]{{0,12}}\({count}\)", text)):
            out.append(f"the page prints no count of {count} for {light}")
        elif count <= e["length"]:
            out.append(f"{light} has {e['length']} squares for its count of {count}")
        elif e.get("solution") and len((e.get("alteration") or {}).get("from") or e["solution"]) != sum(enumeration.counts(
                source_rows.printed_count_wrong(puzzle.get("id"), light, e["clue"].get("enumeration")) or str(count))):
            out.append(f"{light} is solved with other than the {count} letters it counts")
    for light, e in by_id.items():
        said = 0 if e.get("group") else sum(enumeration.counts((e.get("clue") or {}).get("enumeration")))
        if said and light not in lights and said != e.get("length"):
            out.append(f"{light} counts {said} over {e.get('length')} squares and is not among the lights")
    return [f"preambleGrants: {FULL_SQUARES} by the page's counts: {why}" for why in out]


def quoted_message(puzzle, grant):
    """Whether `grant`, the squares of several letters alone or the two steps of an answer alone, quotes the text of one of the
    puzzle's `messages`."""
    words = " ".join(str(grant.get("words") or "").split())
    return grant["grants"] in ([FULL_SQUARES], [TWO_STEPS]) and any(words in m["text"] for m in puzzle.get("messages") or [])


def covers(grant, eid):
    clues = grant.get("clues")
    return clues is None or eid in clues or eid.rpartition("-")[2] in clues


def names_of(puzzle, eid):
    """The ids a grant may name the clue `eid` by. A light's is its own. A clue line ("7-offgrid") is also each light that
    names it and, where the page leaves its lights open (`openGrid`), a clue of the list it is printed in: "Six across
    entries ... have clues consisting of wordplay only" (Listener 4243) is said of the lines under Across."""
    line, _, kind = eid.partition("/")[0].rpartition("-")
    lines = (puzzle or {}).get("offGrid") or []
    if kind != groups.OFF_GRID or not line.isdigit() or not 1 <= int(line) <= len(lines):
        return [eid]
    lights = [entry_id(e) for e in groups.line_lights(puzzle).get(int(line)) or []]
    if "openGrid" in puzzle:
        import open_grid    # it imports what imports this module
        way = open_grid.headings(puzzle)[int(line) - 1][1]
        lights += [f"{eid}-{way}"] if way else []
    return [f"{line}-{kind}", *lights]


def of_entry(puzzle, eid):
    """The grants that reach the clue `eid` ("7-down", or "7-offgrid" for a clue line)."""
    names = names_of(puzzle, eid)
    return [g for g in (puzzle or {}).get("preambleGrants") or [] if any(covers(g, name) for name in names)]


def allows(puzzle, kind, eid):
    return any(kind in g["grants"] for g in of_entry(puzzle, eid))


#: What the run's copy of the puzzle says beside a `noDefinition` grant, under FIT_OWED_KEY: a run read
#: "no definition" as wordplayOnly, which owes no definitionFit, and wrote null there on every such clue.
FIT_OWED_KEY = "definedByPreambleOwes"
FIT_OWED = ("a clue preambleGrants gives noDefinition is not wordplayOnly: beside definedByPreamble its row "
            "still holds a definitionFit (the sixth value), never null: one sentence on what the answer is and how "
            "that fits the preamble or theme (\"Teal is a small dabbling duck\"), or, where you cannot tell the "
            "theme, what the answer is. Saying that no word defines it is not that sentence.")


def fit_owed(puzzle, eids):
    """FIT_OWED when a grant of `noDefinition` reaches one of the clues `eids` the run writes, else None."""
    return FIT_OWED if any(allows(puzzle, NO_DEFINITION, eid) for eid in eids) else None


def partner_spans(puzzle, eid):
    """[(at, text)] in clue `eid`'s printed text that a run-together partner files: when the puzzle grants `partnerClue`
    for `eid`, the definitions, indicators and leaves of every entry whose `wordplaySource` is `eid`, and of the other answers
    of the same clue line (`alsoAnswers`), each kept only
    where the clue prints those very letters there. These words are the partner's, so they are no link words of
    this clue; any other stray word of it stays a link word. `eid` of a line's second answer is "3-offgrid/2"
    (groups.answer_id)."""
    answer, eid = eid, eid.partition("/")[0]
    if not allows(puzzle, PARTNER_CLUE, eid):
        return []
    entries, lines = puzzle.get("entries") or [], groups.source_lines(puzzle)
    # A clue of no light (`offGrid`) files its partner the same way; an `alone` copy of one has a made-up id for it.
    names = {eid}
    if puzzle.get(groups.LINE_ID) and entries and entry_id(entries[0]) == eid:
        names.add(puzzle[groups.LINE_ID])
    held = next((e for e in entries if entry_id(e) == eid), lines.get(eid) or {})
    clue = (held.get("clue") or {}).get("text") or ""
    flat = "".join(ch for ch in clue.lower() if ch.isalnum())

    def key(s):
        return "".join(ch for ch in str(s).lower() if ch.isalnum())
    out = []
    partners = [e for e in [*entries, *lines.values()] if e.get("wordplaySource") in names and entry_id(e) not in names]
    # A clue line that leads to several answers (`alsoAnswers`, Listener 1486) is each one's partner clue: no source is named.
    line, _, nth = str(puzzle.get(groups.LINE_ID) or answer).partition("/")
    if also := (lines.get(line) or {}).get("alsoAnswers"):
        partners += [x for n, x in enumerate([lines[line], *also], 1) if n != int(nth or 1)]
    for e in partners:
        ann = e.get("annotation") or {}
        found = [(d.get("at"), d.get("text")) for d in ann.get("definitions") or [] if isinstance(d, dict)]
        stack = [ann.get("wordplay")]
        while stack:
            n = stack.pop()
            if not isinstance(n, dict):
                continue
            found += [(i.get("at"), i.get("text")) for i in n.get("indicators") or [] if isinstance(i, dict)]
            if "words" in n:
                found.append((n.get("at"), n["words"]))
            stack += list(n.get("parts") or [])
        for at, text in found:
            if isinstance(at, int) and text and key(clue[at:at + len(str(text))]) == key(text):
                out.append((at, text))
    return out


def partner_marks(puzzle, eid):
    """What the link-word rule (validate_shape_warn.stored_link_words) is told of clue `eid`'s partner: {"_partnerSpans":
    partner_spans} where an entry files it, {"_partnerUnfiled": True} where none does and the preamble says each clue is
    two clues side by side, only one of them for the grid (Listener 4081); {"_partnerLine": True} beside either where it
    says each clue's second line is the next answer's (NEXT_LINE); {} for any other clue. `eid`: see partner_spans."""
    answer, eid = eid, eid.partition("/")[0]
    if allows(puzzle, PARTNER_CLUE, eid) and NEXT_LINE.search(stated(puzzle)):
        spans = partner_spans(puzzle, answer)
        return {"_partnerLine": True, **({"_partnerSpans": spans} if spans else {})}
    if spans := partner_spans(puzzle, answer):
        return {"_partnerSpans": spans}
    if allows(puzzle, PARTNER_CLUE, eid) and TWO_CLUES.search(stated(puzzle)) \
            and not any(e.get("wordplaySource") == eid for e in puzzle.get("entries") or []):
        return {"_partnerUnfiled": True}
    return {}


def misnumbered(puzzle):
    """{entry id: entry} of the clues the preamble says are wrongly numbered (clueElsewhere)."""
    return {entry_id(e): e for e in (puzzle or {}).get("entries") or [] if allows(puzzle, CLUE_ELSEWHERE, entry_id(e))}


#: "In group B, clues appear at the wrong number, and with the wrong entry length" (Listener 4078): a wrongly numbered clue prints the
#: count of the light it stands at, not of its answer's.
WRONG_LENGTH = re.compile(r"\bclues?\b[^.;]*\bwrong\s+(?:entry\s+|answer\s+|word\s+)?(?:lengths?|enumerations?|letter[- ]counts?)\b", re.I)


def lengths_wrong(puzzle):
    """Whether the preamble says that the clues printed at the wrong number print the wrong length too (WRONG_LENGTH)."""
    return bool(WRONG_LENGTH.search(stated(puzzle or {})))


def clue_fits(entry, source, whole=None, wrong=False):
    """Whether the letter count printed with `source`'s clue can be `entry`'s: a clue printed at the wrong number keeps
    its own count. True where none is printed, or the entry is linked or altered (its count is not its light's). `whole`:
    the answer a fill says the entry was altered from, before the file holds the alteration: the count is then its own.
    `wrong` (lengths_wrong): the count is said to be wrong, so it fits only an answer of another length."""
    count = sum(int(n) for n in re.findall(r"\d+", str((source.get("clue") or {}).get("enumeration") or "")))
    if wrong:
        own = len(whole or (entry.get("alteration") or {}).get("from") or "") or entry.get("length")
        return not count or bool(entry.get("group")) or count != own
    if whole:
        return not count or bool(entry.get("group")) or count == len(whole)
    return not count or bool(entry.get("group") or entry.get("alteration")) or count == entry.get("length", count)


def clue_source_problems(puzzle):
    """[(entry id, what is wrong)] for the entries whose whole clue is filed as printed at another number
    (annotation.whole_source): only where the preamble grants clueElsewhere, from one clue it covers to another,
    with that clue's own letter count (or another, where the preamble says the lengths are wrong too), and each printed clue solved to one answer only (an annotated entry with no
    source uses its own)."""
    import annotation
    ids = {entry_id(e): e for e in puzzle.get("entries") or []}
    sources = {i: s for i, e in ids.items() if (s := annotation.whole_source(e))}
    out, covered, wrong = [], misnumbered(puzzle) if sources else {}, lengths_wrong(puzzle)
    used = {i: i for i, e in ids.items() if sources and e.get("annotation") and not e.get("wordplaySource")}
    for i, src in sources.items():
        says = "wordplaySource and definitionSource both name " + repr(src)
        if i not in covered:
            out.append((i, f"{says}, but the puzzle's preamble, as read in preambleGrants, does not say this entry's clue "
                           f"is wrongly numbered (clueElsewhere): the clue is the one printed at its own number"))
        elif src == i:
            out.append((i, f"{says}, the entry itself: leave both fields out"))
        elif src not in ids:
            out.append((i, f"{says}, which is no entry of the puzzle"))
        elif src not in covered:
            out.append((i, f"{says}, whose clue the preamble does not say is wrongly numbered"))
        elif not (ids[src].get("clue") or {}).get("text"):
            out.append((i, f"{says}, which has no clue words"))
        elif not clue_fits(ids[i], ids[src], wrong=wrong):
            out.append((i, f"{says}, whose clue is for ({ids[src]['clue']['enumeration']}), " + (
                "this entry's own length, and the preamble says such a clue prints the wrong one" if wrong else
                f"not {ids[i].get('length')} letters")))
        elif src in used:
            out.append((i, f"{says}, whose clue is also {used[src]}'s: each printed clue is one answer's"))
        used.setdefault(src, i)
    return out


def _device_kinds(node, granted_ops):
    """The grants a wordplay tree's preamble-signed ops draw on."""
    if not isinstance(node, dict):
        return
    if node.get("op") and node.get("device"):
        yield node["op"] if node["op"] in granted_ops else LETTER_STEP
    for part in node.get("parts") or []:
        yield from _device_kinds(part, granted_ops)


def used(puzzle, entry):
    """The grants `entry`'s stored hint and alteration draw on."""
    import clue_reads
    ann = entry.get("annotation") or {}
    ops = {k for g in of_entry(puzzle, entry_id(entry)) for k in g["grants"]}
    out = {k for tree in [ann.get("wordplay"), *(ann.get("alsoWordplay") or [])] for k in _device_kinds(tree, ops)}
    if ann.get("definedByPreamble") is True and not pointed_at(puzzle, entry):    # which needs no grant, so uses none up
        out.add(NO_DEFINITION)
    if (entry.get("alteration") or {}).get("builds"):
        out.add(BUILDS_ENTRY)
    if ann.get("removedWord"):
        out.add(REMOVED_WORD)
    if entry.get("definitionSource") and not entry.get("wordplaySource"):
        out.add(DEFINITION_SWAPPED)
    if (ann.get("hiddenLetter") or {}).get("kind") == "spare":
        out.add(SPARE_LETTERS)
    if entry.get("wordplaySource") and entry.get("wordplaySource") == entry.get("definitionSource"):
        out.add(CLUE_ELSEWHERE)
    out |= {STEP_GRANTS[step["op"]] for step in (entry.get("alteration") or {}).get("steps") or []
            if step.get("op") in STEP_GRANTS}
    if chain_of(puzzle, entry_id(entry), [[s.get("op")] for s in (entry.get("alteration") or {}).get("steps") or []]):
        out.add(TWO_STEPS)
    if "reads" in (entry.get("clue") or {}):
        out.add(CLUE_READS)
    clue = clue_reads.text_of(entry)
    if any(re.search(r"\w", clue[:d["at"]]) and re.search(r"\w", clue[d["at"] + len(d["text"]):])
           for d in ann.get("definitions") or [] if "at" in d):
        out.add(DEFINITION_ANYWHERE)
    return out


def _uncovered(puzzle, ids, grants):
    """How many of `ids` are left when each grant takes at most its `count`: a matching, since two
    grants can reach one clue."""
    slots = [g.get("count", len(ids)) for g in grants]
    held = [[] for _ in grants]
    names = {eid: names_of(puzzle, eid) for eid in ids}

    def place(eid, seen):
        for i, g in enumerate(grants):
            if i in seen or not any(covers(g, name) for name in names[eid]):
                continue
            seen.add(i)
            if len(held[i]) < slots[i]:
                held[i].append(eid)
                return True
            for other in list(held[i]):
                if place(other, seen):
                    held[i].remove(other)
                    held[i].append(eid)
                    return True
        return False

    return sum(not place(eid, set()) for eid in ids)


def over_count(puzzle):
    """over() for the stored hints of `puzzle`. A clue no grant reaches is its own check's business."""
    by_kind = {}
    if any("count" in g for g in puzzle.get("preambleGrants") or []):
        # the clue lines of an `openGrid` too, which no light holds
        lines = [groups.as_entry(puzzle, cid) for cid, _ in groups.off_grid(puzzle)] if "openGrid" in puzzle else []
        for e in [*(puzzle.get("entries") or []), *lines]:
            for kind in used(puzzle, e):
                if allows(puzzle, kind, entry_id(e)):
                    by_kind.setdefault(kind, []).append(entry_id(e))
    return over(puzzle, by_kind)


def over(puzzle, by_kind):
    """Problems: more clues ({grant: [entry id]}) draw on a grant than the preamble counts."""
    out = []
    for kind, ids in sorted(by_kind.items()):
        mine = [g for g in puzzle.get("preambleGrants") or [] if kind in g["grants"]]
        extra = _uncovered(puzzle, ids, mine)
        if extra:
            out.append(f"{len(ids)} clues use the preamble's {kind} ({', '.join(ids)}), {extra} more than it "
                       f"allows: {' / '.join(repr(g['words']) for g in mine)}")
    return out


def theme_problems(puzzle):
    """What is wrong with grants that quote the clue `themeClue` names, on a puzzle with no preamble."""
    theme = puzzle["themeClue"]
    ids = {entry_id(e): e for e in puzzle.get("entries") or []}
    text = " ".join(str((ids.get(theme, {}).get("clue") or {}).get("text") or "").split())
    out = []
    for g in puzzle["preambleGrants"]:
        words = " ".join(str(g.get("words") or "").split())
        if len(words) < 8 or words not in text:
            out.append(f"preambleGrants: {g.get('words')!r} is not words of the theme clue {theme}; quote it verbatim")
        if g["grants"] != [NO_DEFINITION]:
            out.append(f"preambleGrants: a theme clue grants {NO_DEFINITION} and nothing else, not {', '.join(g['grants'])}")
        if not g.get("clues"):
            out.append("preambleGrants: a grant quoting a theme clue names by id every clue it covers")
        out += [f"preambleGrants: {c} is no clue a theme clue can cover: name each by its id"
                for c in g.get("clues") or [] if c not in ids]
    return out


def problems(puzzle):
    """What is wrong with the reading itself: words the preamble does not print, a clue the puzzle
    does not have, grants with neither a preamble nor a theme clue to quote."""
    grants = puzzle.get("preambleGrants")
    if grants is None:
        return []
    counted = [g for g in grants if g.get("why") == BY_COUNTS]
    if counted:
        rest = [g for g in grants if g not in counted]
        return [why for g in counted for why in counted_problems(puzzle, g)] \
            + (problems({**puzzle, "preambleGrants": rest}) if rest else [])
    preamble = stated(puzzle)
    if not preamble and puzzle.get("themeClue"):
        return theme_problems(puzzle)
    if not preamble:
        return ["preambleGrants, but the puzzle has no preamble"]
    import entry_method    # it imports this module
    ids = {cid for cid, _ in groups.clue_holders(puzzle)}
    out = []
    for g in grants:
        words = " ".join(str(g.get("words") or "").split())
        if len(words) < 8 or words not in preamble and not quoted_message(puzzle, g) and not (
                quoted_note(puzzle, g) and ODD_THEN_LAST.search(words)):
            out.append(f"preambleGrants: {g.get('words')!r} is not words of the preamble; quote it verbatim")
        out += [f"preambleGrants: {c} is no clue of this puzzle"
                for c in g.get("clues") or [] if c not in ids and c not in GROUPS]
        if FULL_SQUARES in g["grants"] and (len(g["grants"]) > 1 or "clues" in g):
            out.append(f"preambleGrants: `{FULL_SQUARES}` is about squares, not clues: an item of its own, with no `clues`")
        if FULL_SQUARES in g["grants"] and entry_method.stated(puzzle):
            out.append(f"preambleGrants: the preamble has one method of entry for every square, so none takes several letters: no `{FULL_SQUARES}`")
        if MARKED_SQUARE in g["grants"] and (len(g["grants"]) > 1 or "clues" in g or len(AT_NUMBER.findall(words)) != 1 or "openGrid" not in puzzle):
            out.append(f"preambleGrants: `{MARKED_SQUARE}` is one line's of an openGrid: an item of its own, with no `clues`, whose words say at "
                       f"which one number (\"at 55\")")
        if "shapes" in g and g != empty_squares(puzzle):
            out.append("preambleGrants: `shapes` is read by code from the preamble's own words (preamble_grants.SHAPED_EMPTY), and "
                       "this is not that reading")
        if "coordinates" in g and g != coordinates(puzzle):
            out.append("preambleGrants: `coordinates` is read by code from the preamble's own words (preamble_grants.COORDINATES), and "
                       "this is not that reading")
        if "halves" in g and FULL_SQUARES not in g["grants"]:
            out.append(f"preambleGrants: `halves` says how squares come to take two letters, and this grants no `{FULL_SQUARES}`")
        if TWO_STEPS in g["grants"] and (len(g["grants"]) > 1 or "clues" in g or not {"count", "chains"} <= set(g)):
            out.append(f"preambleGrants: `{TWO_STEPS}` is an item of its own, with `chains` and their `count`, and no `clues`")
        if any(len(c) == 3 and (c[-1] != "reversal" or not TURNED_ABOUT.search(stated(puzzle))) for c in g.get("chains") or []):
            out.append("preambleGrants: a chain of three steps ends in `reversal`, where the preamble has entries run the other way")
        if "chains" in g and TWO_STEPS not in g["grants"]:
            out.append(f"preambleGrants: `chains` says how answers are altered twice, and this grants no `{TWO_STEPS}`")
        if REGULAR in g["grants"]:
            out += regular_faults(puzzle, g)
        if (listed := listed_partial(puzzle)) and _of_list(g, listed) and g.get("clues") != listed["clues"]:
            out.append("preambleGrants: the preamble lists its partial clues by the labels printed on the page, which are the lights "
                       + ", ".join(listed["clues"]))
        if "letters" in g and LETTER_STEP not in g["grants"]:
            out.append("preambleGrants: `letters` says which letters a letterStep moves, and this grants none")
    out += [f"preambleGrants: the stored reading lacks `{g['grants'][0]}`, which the code reads in {g['words']!r}; write the file again "
            "(puzzle_write.prepared adds it)" for g in behind(puzzle)]
    return out + (two_step_faults(puzzle) + other_answer_faults(puzzle) if not out else [])
