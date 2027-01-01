"""What a preamble counts of the lights no numbered clue is for: those left unclued, and those the answers of clue lines
tied to no light (`looseClues`) go in "where they fit". Read by the filer of typed pages (file_typed_pages) and by the
write gate (puzzle_integrity), so a page is filed and held on one reading of its words."""

import re
from collections import Counter

import enumeration

_UNITS = "one two three four five six seven eight nine".split()
NUMBER_WORDS = {w: n for n, w in enumerate(
    _UNITS + "ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 1)}
NUMBER_WORDS.update({f"{ten}{sep}{unit}".rstrip("- "): t + u for t, ten in ((20, "twenty"), (30, "thirty"), (40, "forty"), (50, "fifty"))
                     for u, unit in enumerate(["", *_UNITS]) for sep in ("-", " ")})
COUNT = rf"(\d{{1,2}}|{'|'.join(sorted(NUMBER_WORDS, key=len, reverse=True))})"
LIGHTS = r"(?:lights?|words?|entry|entries|answers?)"
#: A quotation mark a preamble may put round its word for a light ("two-letter 'words'").
QUOTE = """['"\u2018\u2019\u201c\u201d]"""
#: A count of lights said to have no clue ("the twelve unclued lights", "Six lights are unclued", "Two further grid
#: entries are unclued").
UNCLUED_COUNT = re.compile(rf"\b{COUNT}\s+(?:(?:other|remaining|thematic|symmetric(?:al)?|symmetrically[\s-]+"
                           rf"(?:placed|disposed|arranged|located))\s+)*(?:un-?clued|blank)\s+(?:radial\s+)?"
                           rf"(?:(?:two|three|four|\d{{1,2}})-letter\s+)?{QUOTE}?{LIGHTS}\b{QUOTE}?|"
                           rf"\b{COUNT}\s+(?:(?:further|other|remaining|grid)\s+)*{LIGHTS}\s+(?:is\s+|are\s+|ha(?:s|ve)\s+been\s+left\s+|ha(?:s|ve)\s+)?(?:un-?clued\b|not\s+clued\b|no\s+clues?\b)",
                           re.IGNORECASE)
#: A count of one direction's unclued lights ("the eight unclued Across lights").
WAY_COUNT = re.compile(rf"\b{COUNT}\s+un-?clued\s+(across|down)\b", re.IGNORECASE)


#: The one unclued light a text speaks of, with its direction or none ("The unclued across entry", Listener 4031).
THE_UNCLUED = re.compile(r"\bthe\s+(?:(?:one|single|sole|only)\s+)?un-?clued\s+(?:(across|down)\s+)?(?:light|entry|word|answer)\b", re.IGNORECASE)


def the_unclued(text):
    """[the direction, or None] of each unclued light `text` speaks of as the only one, where every "unclued" it says is of
    such a light: one with no direction, or one across, one down or both. [] where it says "unclued" of any other."""
    said = [m.group(1) and m.group(1).lower() for m in THE_UNCLUED.finditer(text)]
    ways = sorted(set(said) - {None})
    return (ways or said[:1]) if len(said) == len(re.findall(r"\bun-?clued\b", text, re.IGNORECASE)) else []


#: A grid in sections that each leave as many lights unclued ("in each section one appropriate 7-letter entry is unclued",
#: "one of the three 7×7 sections", Listener 4231): how many in each, and how many sections of what size.
UNCLUED_IN_EACH = re.compile(rf"\bin\s+each\s+section,?\s+{COUNT}\s+(?:[\w-]+\s+){{0,3}}?{LIGHTS}\s+(?:is|are)\s+un-?clued\b", re.IGNORECASE)
SECTIONS = re.compile(rf"\b{COUNT}\s+(\d+)\s*[×x]\s*\d+\s+sections\b", re.IGNORECASE)
#: A count that is of the end of the unclued lights, not of them all ("The last two unclued entries", Listener 4050).
LAST_OF_THEM = re.compile(r"\b(?:last|first|final)\s+$", re.IGNORECASE)
#: Answers that go in more than one light, split where the page says ("Splits appear at hyphens and where two separate
#: words are formed", Listener 3409), and the count of the clues beside it ("There are 31 clues").
SPLIT_ANSWERS = re.compile(r"\bsplits?\s+appears?\b", re.IGNORECASE)
CLUES_SAID = re.compile(rf"\bthere\s+are\s+{COUNT}\s+clues\b", re.IGNORECASE)
#: A chain of words of which every other one has a clue, each entered at a light ("Clues are given to alternate words only
#: in the chain. The first four letters of each chain-word are to be entered across", Listener 1314).
ALTERNATE = re.compile(rf"\bclues\s+are\s+given\s+(?:only\s+)?to\s+alternate\s+{LIGHTS}\b", re.IGNORECASE)
FIRST_LETTERS = re.compile(rf"\bfirst\s+{COUNT}\s+letters\s+of\s+each\b", re.IGNORECASE)
UNCOUNTED = "the preamble speaks of unclued lights and does not count them"


def number(word):
    return int(word) if word.isdigit() else NUMBER_WORDS[word.lower()]


def unclued_matches(text):
    """The matches of UNCLUED_COUNT in `text` that count its unclued lights, of both ways and not only the last few."""
    return [m for m in UNCLUED_COUNT.finditer(text) if not WAY_COUNT.match(text, m.start()) and not LAST_OF_THEM.search(text[:m.start()])]


def counted_in_parts(text):
    """The sum of the unclued lights `text` counts a part at a time, or None: "Each of six unclued entries ... Three
    other unclued entries ... the remaining two unclued entries" (Listener 4094). The parts end at "the remaining"; a
    count after it speaks of a light already counted."""
    total = 0
    for i, m in enumerate(unclued_matches(text)):
        word = next(g for g in m.groups() if g)
        total += number(word)
        if re.search(r"\bthe\s+remaining\s+$", text[:m.start()], re.IGNORECASE):
            return total if i else None
    return None


#: A preamble whose every loose clue gives several answers of one length ("seven-letter words that can be split up into
#: two three-letter words plus an extra letter ... to be entered in the grid where they fit", Listener 3923).
SPLIT_LINES = re.compile(rf"\binto\s+{COUNT}\s+{COUNT}-letter\s+words\b", re.IGNORECASE)


#: Lights left with no clue by their length ("including those of two and three letters, which are not clued", Listener 1115).
UNCLUED_LONG = re.compile(rf"\b(?:those|{LIGHTS})\s+of\s+{COUNT}(?:,\s+{COUNT})?(?:,?\s+(?:and|or)\s+{COUNT})?\s+letters,?\s+(?:which\s+)?(?:are\s+)?"
                          r"(?:not\s+clued|un-?clued)\b", re.IGNORECASE)


#: So many unclued lights in each of a run of parts ("Each segment I-XII contains one unclued thematic entry", Listener 3371).
IN_EACH = re.compile(rf"\beach\s+(?:segment|sector)\s+I\s*[-\u2013]\s*([IVX]+)\s+contains\s+{COUNT}\s+un-?clued\s+(?:thematic\s+)?{LIGHTS}\b", re.IGNORECASE)
ROMAN = dict(zip("I II III IV V VI VII VIII IX X XI XII".split(), range(1, 13)))

#: A row and a column of the grid that only name its squares, so neither has a clue ("The indexing row and column (shaded)
#: comprise the 26 letters of the alphabet in an order to be determined", Listener 4263).
INDEX_LIGHTS = re.compile(r"\bthe\s+indexing\s+row\s+and\s+column\s+(?:\([^()]*\)\s+)?comprise\b", re.IGNORECASE)

#: The columns at the grid's two sides, which no clue is for ("the film's main star (S) and director (D) placed in the
#: unclued columns constituting the film clip's edges", Listener 3361).
EDGE_COLUMNS = re.compile(r"\bthe\s+un-?clued\s+columns\s+(?:constituting|forming)\s+(?:[^\s.;,]+\s+){1,4}edges\b", re.IGNORECASE)


#: Radii that share a paragraph, some of them unclued: "groups of three radial entries contain, in no particular order, one
#: unclued member of a set reading inwards and the jumbled answers to two clues" (Listener 3995).
GROUPS = re.compile(rf"\bgroups\s+of\s+{COUNT}\s+radial\s+{LIGHTS}\s+contain\b[^.;]{{0,40}}?\b{COUNT}\s+un-?clued\b"
                    rf"[^.;]{{0,60}}?\banswers\s+to\s+{COUNT}\s+clues\b", re.IGNORECASE)


def groups_said(text):
    """(how many radii each group has, how many of them are unclued, how many its paragraph clues) by the preamble
    `text`, or None where it does not say so once or its two parts are not the whole."""
    said = [tuple(map(number, m.groups())) for m in GROUPS.finditer(text or "")]
    return said[0] if len(said) == 1 and said[0][0] == said[0][1] + said[0][2] else None


#: What the columns of each of several grids take, and that the page leaves which to the solver ("In each of grids 1-6, solvers must
#: determine in which columns to enter two thematic words and the four clued answers", Listener 3605).
GRIDS = re.compile(rf"\bIn\s+each\s+of\s+grids\s+1\s*[-\u2013]\s*{COUNT},\s+solvers\s+must\s+determine\s+in\s+which\s+columns\s+to\s+enter\s+"
                   rf"{COUNT}\s+thematic\s+words?\s+and\s+the\s+{COUNT}\s+clued\s+answers\b", re.IGNORECASE)


def grids_said(text):
    """(how many grids, how many columns each has, how many of them no clue is for, how many are clued) by a GRIDS preamble, or None."""
    said = [tuple(map(number, m.groups())) for m in GRIDS.finditer(text or "")]
    return (said[0][0], said[0][1] + said[0][2], *said[0][1:]) if len(said) == 1 else None


#: Unclued entries run round the edge, whose sides the page prints no number for, and others that stand among its numbered
#: lights ("six unclued entries in the clockwise perimeter, together with the three other unclued entries", Listener 3612).
PERIMETER_BESIDE = re.compile(rf"\b{COUNT}\s+un-?clued\s+{LIGHTS}\s+in\s+the\s+(?:clockwise\s+)?perimeter,?\s+together\s+with\s+(?:the\s+)?"
                              rf"{COUNT}\s+other\s+un-?clued\s+{LIGHTS}\b", re.IGNORECASE)


def beside_perimeter(preamble):
    """How many of its numbered lights a PERIMETER_BESIDE `preamble` leaves unclued, or None."""
    said = PERIMETER_BESIDE.search(" ".join(str(preamble or "").split()))
    return number(said[2]) if said else None


def unclued_said(text):
    """(how many lights `text` says are unclued, None), or (None, why) where it says it two ways or gives no count."""
    if (total := counted_in_parts(text)) is not None:
        return total, None
    if (beside := beside_perimeter(text)) is not None:
        return beside, None
    counts = {number(next(g for g in m.groups() if g)) for m in unclued_matches(text)}
    if not counts and (ways := {m.group(2).lower(): number(m.group(1)) for m in WAY_COUNT.finditer(text)}):
        counts = {sum(ways.values())}
    if len(counts) > 1:
        return None, f"the preamble counts unclued lights as {sorted(counts)}"
    if not counts and (m := IN_EACH.search(text)) and m[1].upper() in ROMAN:
        counts = {ROMAN[m[1].upper()] * number(m[2])}
    if not counts and (one := the_unclued(text)):
        return len(one), None
    if not counts and EDGE_COLUMNS.search(text):
        return 2, None
    if not counts and re.search(r"\bun-?clued\b", text, re.IGNORECASE):
        return None, UNCOUNTED
    if not counts and INDEX_LIGHTS.search(text):
        return 2, None
    return counts.pop() if counts else 0, None


def lines_said(text, headings):
    """{how many clue lines `text` counts}: its "unnumbered clues" (Listener 4245), or clues it calls by the title the
    list is printed under ("eight definition-only clues", under DEFINITION-ONLY)."""
    names = {"unnumbered", *(re.sub(r"s$", "", h.strip().lower()) for h in headings)}
    name = "|".join(sorted(map(re.escape, filter(None, names))))
    quote = "[\"'\u2018-\u201d]?"
    said = re.finditer(rf"\b{COUNT}\s+{quote}(?:{name}){quote}\s+clues\b", text, re.IGNORECASE)
    return {number(m.group(1)) for m in said}


def unclaimed_sizes(puzzle):
    """The lengths of the lights a page of loose clue lines has no clue for at a number: each `unnumbered` one, and each
    whose number is printed with no clue, but for a linked answer's further lights, which its leader's clue is for. A
    light of `halvedLights` is two lines' lights and a square between them. Where the sides of the grid are what has no
    number (beside_perimeter), they are its numbered lights."""
    if beside_perimeter(puzzle.get("preamble")) is not None:
        return [e["length"] for e in puzzle["entries"] if "unnumbered" not in e]
    tails = {k for e in puzzle["entries"] for k in e.get("group") or ()}
    halves = set(puzzle.get("halvedLights") or ())
    return [part for e in puzzle["entries"] if "unnumbered" in e or (e.get("clue") or {}).get("missing")
            and f"{e['number']}-{e['direction']}" not in tails
            for part in ([e["length"] // 2] * 2 if f"{e['number']}-{e['direction']}" in halves else [e["length"]])]


def in_sections(text, sizes):
    """(how many of the lights `sizes` have no clue, None) on a page whose `text` says how many each section of its grid
    leaves unclued (UNCLUED_IN_EACH), or None. A light longer than a section is wide runs on through the next, where the
    page prints no bar between them, and is no section's to clue."""
    each, parts = UNCLUED_IN_EACH.search(text), SECTIONS.search(text)
    return number(each[1]) * number(parts[1]) + sum(size > int(parts[2]) for size in sizes) if each and parts else None


def unentered(preamble, lines, sizes):
    """Whether no light can be meant for the clue `lines`: the preamble speaks of unclued lights and does not count them,
    and the lines' own counts, one on every line, are not all lengths of the lights with no clue, `sizes` (the
    ingredients of Listener 4050, which make what its unclued lights hold)."""
    counts = [sum(enumeration.counts((line.get("clue") or {}).get("enumeration") or "")) for line in lines]
    return unclued_said(" ".join(str(preamble or "").split()))[1] == UNCOUNTED and bool(counts) and all(counts) \
        and bool(Counter(counts) - Counter(sizes))


#: One light more than the clue lines give, said by its place among them: "reveal a phrase of two words (one of which
#: also appears as a 12th unnumbered entry)", over eleven clue lines (Listener 3591).
ONE_MORE = re.compile(rf"\balso\s+appears\s+as\s+an?\s+(\d+)(?:st|nd|rd|th)\s+(?:unnumbered|un-?clued)\s+{LIGHTS}\b", re.IGNORECASE)

#: Each clue line but those of the perimeter's four lights gives two answers, and a phrase the solver completes stands at
#: numbered lights no line clues: "The perimeter entries (each of two words) are clued normally; ... Every other clue is
#: really two clues ... complete the six-word phrase at 24 across, 12 down" (Listener 3535).
TWO_BUT_ROUND = re.compile(r"\bperimeter\s+entries\b[^.;]*\bare\s+clued\s+normally\b.*\bevery\s+other\s+clue\s+is\s+really\s+two\s+clues\b", re.IGNORECASE)
PHRASE_AT = re.compile(r"\bcomplete\s+the\s+\w+-word\s+phrase\s+at\s+((?:(?:,|and|\s)*\d+\s+(?:across|down)\b)+)", re.IGNORECASE)
#: The four sides are a quotation, and its author goes in lights named by letters: "The perimeter quotation (whose author should
#: be entered in X and Y across)"; the clues that print no count are to answers of one length, "a hidden jumble of a
#: four-letter solution" (Listener 3615).
ROUND_QUOTED = re.compile(r"\bperimeter\s+quotation\s+\(whose\s+author\s+should\s+be\s+entered\s+in\s+([A-Z](?:(?:,\s*|\s+and\s+)[A-Z])*)\s+(?:across|down)\)")
UNPRINTED_SIZE = re.compile(rf"\bthese\s+clues\s+contain\s+a\s+hidden\s+jumble\s+of\s+an?\s+{COUNT}-letter\s+solution\b", re.IGNORECASE)
#: Clues torn in two and pasted to halves of others: "giving thirty-two new 'scrambled' clues ... The numerals give the length of
#: the word as originally clued" (Listeners 1612, 1741). Each line prints the lengths of two words, and each word is in two lines.
TORN = re.compile(rf"\bthe\s+fragments\s+were\s+then\s+pasted\s+together\b.*\bgiving\s+{COUNT}\s+new\s+\W?scrambled\W?\s+clues\b", re.IGNORECASE)
#: Clue lines whose answers go in one square each, which is no light: "answers to two further clues must be replaced by a
#: single-letter grid entry" (Listener 3655).
ONE_SQUARE = re.compile(rf"\banswers\s+to\s+{COUNT}\s+(?:further\s+)?clues\s+must\s+be\s+replaced\s+by\s+a\s+single-letter\s+grid\s+entry\b", re.IGNORECASE)

#: The words a line clues are not those entered, and its count is of the word clued: "leads to a business name whose partner
#: is to be inserted ... Numbers in brackets refer to the clued words" (Listener 1727)
OTHER_ENTERED = re.compile(r"\bwhose\s+\w+\s+(?:is|are)\s+to\s+be\s+(?:inserted|entered)\b", re.IGNORECASE)
COUNTS_THE_CLUED = re.compile(r"\b(?:numbers|figures)\s+in\s+brackets\s+refer\s+to\s+the\s+clued\s+words\b", re.IGNORECASE)


#: Chains that run through lettered squares of the grid, each by its own route: "Six 'chains' join the top left corner of
#: the diagram to the bottom right ... the six routes are via the squares ADM, ACLM, ..., and AJM" (Listener 2349). The
#: chains share lights and turn from one into the next, so a clue line stands for a route and not for a light.
CHAIN_ROUTES = re.compile(r"\bchains?\b.*\b(\w+)\s+routes\s+are\s+via\s+the\s+squares\s+((?:(?:and\s+)?[A-Z]{2,}\b,?\s*){2,})")


def by_routes(text, lines, sizes):
    """Whether each of the clue `lines` is a chain's, by the routes `text` names (CHAIN_ROUTES): as many lines as routes and
    as the count it gives of them, and no more lights with no clue (`sizes`) than the routes have legs."""
    if not (said := CHAIN_ROUTES.search(text)):
        return False
    routes = re.findall(r"\b[A-Z]{2,}\b", said[2])
    legs = {pair for route in routes for pair in zip(route, route[1:])}
    return len(set(routes)) == len(lines) == number(said[1]) and 0 < len(sizes) <= len(legs)


#: "EACH of the sixteen clues below is really two clues ... leading to an across light and a down light respectively" (Listener 3259)
ACROSS_AND_DOWN = re.compile(rf"\beach\s+of\s+the\s+{COUNT}\s+clues\s+(?:below\s+)?is\s+(?:really\s+)?two\s+clues\b[^.]*?\bto\s+an\s+across\s+"
                             rf"{LIGHTS}\s+and\s+a\s+down\s+{LIGHTS}\b", re.IGNORECASE)
#: "The following statements about the numbers 1 to 50 are also true about their associated lights" (Listener 3277)
TRUE_OF_LIGHTS = re.compile(rf"\bstatements\s+about\s+the\s+numbers\s+1\s+to\s+(\d+)\s+are\s+also\s+true\s+(?:about|of)\s+their\s+(?:associated\s+)?{LIGHTS}\b",
                            re.IGNORECASE)

#: "Each clue is actually an across clue and a down clue side by side, in either order" (Listener 4260)
SIDE_BY_SIDE = re.compile(r"\beach\s+clue\s+is\s+(?:actually\s+|really\s+)?an\s+across\s+clue\s+and\s+a\s+down\s+clue\s+side\s+by\s+side\b", re.IGNORECASE)
#: "the answers are clued in numerically successive pairs. Each clue comprises non-overlapping definitions of each word in the pair (either
#: coming first), plus an anagram of the two words combined" (Listener 3575)
SUCCESSIVE_PAIRS = re.compile(r"\banswers\s+are\s+clued\s+in\s+(?:numerically\s+)?successive\s+pairs\.\s+each\s+clue\s+comprises\b[^.]*?\bdefinitions\s+of\s+each"
                              r"\s+word\s+in\s+the\s+pair\b", re.IGNORECASE)
#: "Each of the 26 clues contains ... a definition of a six-letter word, definitions of two five-letter words, and a complete anagram
#: of those three words after a letter common to each has been removed" (Listener 2495)
THREE_LESS_ONE = re.compile(rf"\beach\s+of\s+the\s+{COUNT}\s+clues\s+contains\b[^.]*?\ba\s+definition\s+of\s+an?\s+{COUNT}-letter\s+word,\s+definitions\s+"
                            rf"of\s+two\s+{COUNT}-letter\s+words\b[^.]*?\bafter\s+a\s+letter\s+common\s+to\s+each\s+has\s+been\s+removed\b", re.IGNORECASE)
#: "nine word-squares, four of four-letter words, four of five-letter words, and one of six-letter words" (the count of Listeners 1068, 1119,
#: 1171 and 1224), or "nine four-letter word squares" (Listener 1004)
WORD_SQUARES = re.compile(rf"\b{COUNT}\s+(?:{COUNT}-letter\s+)?word[\s-]squares\b((?:,?\s+(?:and\s+)?{COUNT}\s+of\s+{COUNT}-letter\s+words)*)", re.IGNORECASE)
SQUARES_OF = re.compile(rf"\b{COUNT}\s+of\s+{COUNT}-letter\s+words", re.IGNORECASE)


#: A diagram that is one word square, whose size is the grid's (Listeners 1064, 1236).
SINGLE_SQUARE = re.compile(r"\bThe\s+diagram\s+represents\s+a\s+single\s+word[\s-]square\b", re.IGNORECASE)
#: Words named by the numbers in their two end squares, which is all the page says of their lengths (916, 997).
NAMED_BY_ENDS = re.compile(r"\bindicated\s+by\s+two\s+numbers\s+\(showing\s+the\s+beginning\s+and\s+the\s+end\s+of\s+the\s+word\b", re.IGNORECASE)


def word_squares(preamble):
    """{letters: words read each way} in the word squares `preamble` counts by size, or None. A word square's words read the same
    across and down, so each goes in two lights."""
    if not (said := WORD_SQUARES.search(" ".join(str(preamble or "").split()))):
        return None
    sizes = [(number(said[2]), number(said[1]))] if said[2] else [(number(m[2]), number(m[1])) for m in SQUARES_OF.finditer(said[3])]
    if not sizes or sum(squares for _, squares in sizes) != number(said[1]):
        return None
    return Counter({size: size * squares for size, squares in sizes})


def squares_misfit(preamble, lines, sizes):
    """Why lights of `sizes` and the clue `lines` are not those of the word squares `preamble` counts (word_squares): each word
    twice, and a line for each word, printing its count, or a line for each square."""
    words = word_squares(preamble)
    if Counter(sizes) != Counter({size: 2 * n for size, n in words.items()}):
        return f"{len(sizes)} lights, where the word squares the preamble counts have {2 * sum(words.values())} of other lengths or number"
    counts = [enumeration.counts((line.get("clue") or {}).get("enumeration") or "") for line in lines]
    if all(line.get("bothWays") for line in lines) and Counter(c[0] for c in counts if len(c or ()) == 1) == words:
        return None
    if all(line.get("bothWays") for line in lines) and not any(counts) and len(lines) == sum(words.values()) and NAMED_BY_ENDS.search(" ".join(str(preamble).split())):
        return None
    if all(line.get("noAnswer") for line in lines) and len(lines) == sum(n // size for size, n in words.items()):
        return None
    return "the clue lines are not one for each word of the word squares, each with its count, nor one for each square"


#: A preamble whose every clue line is two clues or more, for the lights its label names (several): "All lights which follow directly on
#: one another after a bar or bars are given a composite clue" (Listener 1063); "the clues to each set of four corresponding lights are
#: embedded ... in one Proverb" (1036); "the across and down clues have been linked together" (2610); "Clues are presented in pairs,
#: 12A with 1D" (2456); "Each verse contains both a definition ... of three required words" (2144).
COMPOSITE = re.compile(r"\blights\s+which\s+follow\s+directly\s+on\s+one\s+another\s+after\s+a\s+bar\s+or\s+bars\s+are\s+given\s+a\s+composite\s+clue\b", re.IGNORECASE)
SET_OF = re.compile(rf"\bclues\s+to\s+each\s+set\s+of\s+{COUNT}\s+corresponding\s+lights\s+are\s+embedded\b", re.IGNORECASE)
LINKED_TWO = re.compile(r"\bacross\s+and\s+down\s+clues\s+have\s+been\s+linked\s+together\b|\bclues\s+are\s+presented\s+in\s+pairs,\s+\d+A\s+with\s+\d+D\b",
                        re.IGNORECASE)
VERSE_OF = re.compile(rf"\beach\s+verse\s+contains\s+both\s+a\s+definition\b[^.]*?\bof\s+{COUNT}\s+required\s+words\b", re.IGNORECASE)
NOT_THEIR_ORDER = re.compile(r"\border\s+of\s+the\s+clues\s+is\s+not\s+necessarily\s+that\s+of\s+the\s+lights\b", re.IGNORECASE)
#: "The letters of the unclued lights 18 and 27A" (Listener 1036), and a setter who never wrote the clues of one way: "when he awoke to
#: complete the Downs he found that Ximenes had solved the puzzle without them" (2144).
UNCLUED_NAMED = re.compile(r"\bunclued\s+lights\s+(\d{1,2}[AD]?(?:(?:,\s*|\s+and\s+)\d{1,2}[AD]?)*)\b", re.IGNORECASE)
WITHOUT_THE_DOWNS = re.compile(r"\bto\s+complete\s+the\s+Downs\s+he\s+found\s+that\s+\w+\s+had\s+solved\s+the\s+puzzle\s+without\s+them\b", re.IGNORECASE)
#: "their names ... will appear in the 42 letters of the perimeter" (Listener 2456)
PERIMETER = re.compile(r"\bwill\s+appear\s+in\s+the\s+(\d{1,3})\s+letters\s+of\s+the\s+perimeter\b", re.IGNORECASE)
#: "to commemorate the 5 of 20A, 23D" (2456): the three lights that no line names
COMMEMORATED = re.compile(r"\bto\s+commemorate\s+the\s+(\d{1,2})\s+of\s+(\d{1,2}[AD](?:,\s*\d{1,2}[AD])*)", re.IGNORECASE)
#: Lines whose own words name the lights that fill their gaps: a poem with some of its words cut out, "nineteen [lines] of his own, each
#: preceded by its omitted names in their proper order" (Listener 468), and a page that only says what its letters mean (964).
OMITTED_NAMES = re.compile(r"\beach\s+preceded\s+by\s+its\s+omitted\s+names\s+in\s+their\s+proper\s+order\b", re.IGNORECASE)
FOUR_WAYS = re.compile(r"\bA\s?=\s?Across\W+B\s?=\s?Back\W+D\s?=\s?Down\W+U\s?=\s?Up\b")
NAME_IN_TEXT = re.compile(r"(\d{1,2})\*?([adu])")
COUNTED_NAMES = re.compile(r"((?:\b\d{1,2}[ABDU]?\s+)+)\((\d{1,2}(?:,\s*\d{1,2})*)\)")
NAME_OF_LIGHT = re.compile(r"(\d{1,2})([AD]?)", re.IGNORECASE)


def several(preamble):
    """What `preamble` says of clue lines that are each two clues or more for the lights their label names, or None: {"many": how many
    a line has, None where it does not say; "ways": whether the label is a number across and then one down; "either": whether which
    clue is whose is left to the solver}, with "within": "gaps" or "counts" where the words of the line name lights too (named_within)."""
    text = " ".join(str(preamble or "").split())
    if within := "gaps" if OMITTED_NAMES.search(text) else "counts" if FOUR_WAYS.search(text) else None:
        return {"many": None, "ways": False, "either": False, "within": within}
    if COMPOSITE.search(text):
        return {"many": None, "ways": False, "either": bool(NOT_THEIR_ORDER.search(text))}
    if said := SET_OF.search(text) or VERSE_OF.search(text):
        return {"many": number(said[1]), "ways": False, "either": False}
    return {"many": 2, "ways": True, "either": False} if LINKED_TWO.search(text) else None


def several_named(label, rule):
    """[(number, letter)] the lights that the `label` of a line names under the `several` `rule`, "1, 6", "10D, 1A, 46, 20D", or "12 1",
    whose letters are then "a" and "d", as the page prints none; or None."""
    found = [NAME_OF_LIGHT.fullmatch(piece) for piece in re.split(r",\s*|\s+", (label or "").strip(" ."))]
    if len(found) < 2 or not all(found) or rule["many"] not in (None, len(found)):
        return None
    return [(int(m[1]), letter if rule["ways"] else m[2].upper()) for m, letter in zip(found, "ad" if rule["ways"] else found)]


def named_within(line, rule):
    """([[(number, letter)] the lights an answer of `line` fills], [how many letters the page counts in each, or None]) for a line
    whose words name lights (`rule`, several's "within"), the lights its label names first; or None. "gaps": label "26a-8a, 24a", a name over
    two lights and one in a third, and "D51dTIN7dRTO" the letters cut out at 51 and 7 down. "counts": "30 52 (3, 5) and 3 (5)", each
    name that a count follows, where "As he was known to 30 52: 40 (3)" only names 40."""
    clue = line.get("clue") or {}
    if rule["within"] == "gaps":
        label = [[NAME_IN_TEXT.fullmatch(piece) for piece in part.split("-")] for part in re.split(r",\s*", (line.get("label") or "").strip(" ."))]
        if not all(map(all, label)):
            return None
        return ([[(int(m[1]), m[2].upper()) for m in part] for part in label]
                + [[(int(n), way.upper())] for n, way in NAME_IN_TEXT.findall(clue.get("text") or "")]), None
    names, sizes = [], []
    for said, counts in COUNTED_NAMES.findall(f"{clue.get('text') or ''} ({clue.get('enumeration') or ''})"):
        names += [[(int(n), way)] for n, way in re.findall(r"(\d+)([ABDU]?)", said)]
        sizes += map(int, counts.split(","))
    return (names, sizes) if names and len(names) == len(sizes) else None


def said_unclued(preamble, lights):
    """The ids of `lights` ("18-down") that `preamble` names as unclued, or as the way its setter never clued (WITHOUT_THE_DOWNS)."""
    text, out = " ".join(str(preamble or "").split()), set()
    if said := UNCLUED_NAMED.search(text) or COMMEMORATED.search(text):
        for n, letter in NAME_OF_LIGHT.findall(" ".join(said.groups())):
            out |= {light for light in lights if light.split("-")[0] == n and light.split("-")[1][0].upper() in (letter.upper() or "AD")}
    return out | {light for light in lights if light.endswith("-down") and WITHOUT_THE_DOWNS.search(text)}


def round_the_edge(preamble, rows, lights):
    """The names among `lights` ({name: its (y, x) squares}) of those whose squares are all on the edge of the grid `rows`, where the
    `preamble` has as many letters "of the perimeter" filled by what no clue is for (Listener 2456) as the edge has open squares."""
    said = PERIMETER.search(" ".join(str(preamble or "").split()))
    edge = {(y, x) for y, row in enumerate(rows) for x, c in enumerate(row) if c != "#" and (y in (0, len(rows) - 1) or x in (0, len(row) - 1))}
    return {k for k, cells in lights.items() if set(cells) <= edge} if said and int(said[1]) == len(edge) else set()


def as_said(preamble, lines):
    """`lines` with `answers: 2` on each, where the preamble says each of as many clues is an across light's and a down
    light's (ACROSS_AND_DOWN, SIDE_BY_SIDE) or a pair of answers' (SUCCESSIVE_PAIRS), `answers: 3`, where it has three (THREE_LESS_ONE), `bothWays`, where its word is one of a
    word square (word_squares), or `noAnswer`, where they are statements true of the lights (TRUE_OF_LIGHTS); else as they are."""
    text = " ".join(str(preamble or "").split())
    if TRUE_OF_LIGHTS.search(text):
        return [{**{k: v for k, v in line.items() if k != "clue"}, "noAnswer": True, "clue": line["clue"]} for line in lines]
    if any({"noAnswer", "answers"} & set(line) for line in lines):
        return lines
    if words := word_squares(text):
        said = {"bothWays": True} if len(lines) == sum(words.values()) else \
            {"noAnswer": True} if len(lines) == sum(n // size for size, n in words.items()) else {}
    elif three := THREE_LESS_ONE.search(text):
        said = {"answers": 3} if number(three[1]) == len(lines) else {}
    else:
        each = ACROSS_AND_DOWN.search(text)
        said = {"answers": 2} if each and number(each[1]) == len(lines) or SIDE_BY_SIDE.search(text) \
            or SUCCESSIVE_PAIRS.search(text) else {}
    return [{**{k: v for k, v in line.items() if k != "clue"}, **said, "clue": line["clue"]} for line in lines] if said else lines


#: The heading of a section of clue lines whose answers are all of one length ("7-LETTER WORDS", Listener 1190).
HEADED_LONG = re.compile(rf"{COUNT}[\s-]+letter\s+words?\W*", re.IGNORECASE)


def headed_sizes(lines):
    """The length each of the clue `lines` has by the heading it stands under (HEADED_LONG), or [] where a line prints a
    count of its own or stands under no such heading."""
    out, size = [], None
    for line in lines:
        if line.get("heading"):
            size = (said := HEADED_LONG.fullmatch(line["heading"].strip())) and number(said[1])
        if not size or enumeration.counts((line.get("clue") or {}).get("enumeration") or ""):
            return []
        out.append(size)
    return out


def one_change(altered):
    """How many letters every light is longer than the count printed for it, by the page's counts_altered row, where that
    is one number for all of them (two fewer on Listener 3729); else None."""
    rules = {rule for way in ("across", "down") for rule in altered[way]} if altered and altered["changed"] is altered["most"] is None else set()
    return rules.pop() if len(rules) == 1 and isinstance(next(iter(rules)), int) else None


def spare_twos(preamble, lines):
    """Whether a page may leave its runs of two squares with no clue and say nothing of them, so that its clue `lines` are
    to account for every longer light: each line prints a count, or has one by its heading, and none is 2, or the preamble counts the lights left
    unclued by the columns at the grid's sides (EDGE_COLUMNS) and no line prints a count."""
    counts = headed_sizes(lines) or [sum(enumeration.counts((line.get("clue") or {}).get("enumeration") or "")) for line in lines]
    return all(counts) and 2 not in counts or not any(counts) and bool(EDGE_COLUMNS.search(" ".join(str(preamble or "").split())))


def untallied(preamble, lines, lights):
    """Why the page itself does not bear out the `lights` ([(number, way, length)]) of a grid that no clue is numbered for,
    or None. It does where it says how many lights it has and the grid has them, each way or under each number; or where
    every one of the clue `lines` prints a count, and the counts are the lengths of the lights; or where its words and the
    longer words they make are the lights (words_make_longer); or where it leaves the columns at its two sides unclued
    (EDGE_COLUMNS), two lights down longer than any other, and every other light is a line's."""
    text = " ".join(str(preamble or "").split())
    if said := ACROSS_AND_DOWN.search(text):
        ways = [sum(way == each for _, way, _ in lights) for each in ("across", "down")]
        return None if ways == [number(said[1])] * 2 and len(lines) == ways[0] else \
            f"{ways[0]} across lights and {ways[1]} down, where the preamble has {said[1]} of each and the page {len(lines)} clues"
    sizes = [size for _, _, size in lights]
    if SIDE_BY_SIDE.search(text):
        ways = [sum(way == each for _, way, _ in lights) for each in ("across", "down")]
        return None if ways == [len(lines)] * 2 else f"{ways[0]} across lights and {ways[1]} down, where the page has {len(lines)} clues for one of each"
    if said := THREE_LESS_ONE.search(text):
        want = Counter({number(said[2]) - 1: len(lines), number(said[3]) - 1: 2 * len(lines)})
        return None if number(said[1]) == len(lines) and Counter(sizes) == want else \
            f"{len(lights)} lights, where {said[1]} clues give {dict(want)} of each length"
    if word_squares(text):
        ways = [Counter(size for _, way, size in lights if way == each) for each in ("across", "down")]
        return squares_misfit(text, as_said(text, lines), sizes) if ways[0] == ways[1] else "its lights across and down are not alike, as a word square's are"
    if said := TRUE_OF_LIGHTS.search(text):
        return None if sorted(n for n, _, _ in lights) == list(range(1, int(said[1]) + 1)) else \
            f"its numbers are not 1 to {said[1]}, each of one light, as the preamble has them"
    counts = [enumeration.counts((line.get("clue") or {}).get("enumeration") or "") for line in lines]
    if counts and all(counts):
        return loose_misfit(preamble, lines, [size for _, _, size in lights])
    if words_make_longer(text, len(lines), [size for _, _, size in lights]):
        return None
    if EDGE_COLUMNS.search(text):
        down = [size for _, way, size in lights if way == "down"]
        return loose_misfit(preamble, lines, [size for size in sizes if size != 2 or not spare_twos(preamble, lines)]) if down.count(max(down, default=0)) == 2 else \
            "its two side columns are not its two longest lights down, where the preamble leaves them unclued"
    return "no clue has a light's number, and nothing the page says counts its lights"


#: "forty-six five-letter words": the words a page's clue lines answer, each of one length.
WORDS_OF = re.compile(rf"\b{COUNT}\s+(?:different\s+)?{COUNT}-letter\s+words\b", re.I)
#: "two ten-letter, two nine-letter and one (urbanised Italianate) thirteen-letter words": the longer words those make.
LONGER = re.compile(rf"\b{COUNT}\s+(?:\([^)]*\)\s+)?{COUNT}-letter\b", re.I)


def words_make_longer(text, clued, sizes):
    """The lights are those of `clued` words of one length the preamble counts, some run together into the longer words it
    names, end to end or sharing a letter: a light of two or three words has one number and two or three clues (Listeners
    1753, 1763 and 1803)."""
    if not (said := WORDS_OF.search(text)) or number(said[1]) != clued:
        return False
    short = number(said[2])
    longer = Counter()
    for m in LONGER.finditer(text, said.end()):
        if number(m[2]) > short:
            longer[number(m[2])] += number(m[1])
    if not longer or Counter(size for size in sizes if size != short) != longer:
        return False
    total = 0
    for size in sizes:
        if size % short == 0:
            total += size // short
        elif (size - 1) % (short - 1) == 0:
            total += (size - 1) // (short - 1)
        else:
            return False
    return total == clued


#: A word ladder whose rungs are told apart by the words' letters (Listeners 529, 551): every light is a rung, a line that
#: starts with a light's name places its word there, and a line with none is a rung the diagram does not hold.
RUNG_LADDER = re.compile(r"\brungs?\b.{0,60}?\b(?:\w+)\s+of\s+its\s+(\w+)\s+letters\s+in\s+common\s+with\s+the\s+next\b", re.I)
#: The same said after the ladder's own length ("In a six-letter word ladder each rung has five of its letters",
#: Listener 2212).
RUNG_SIZED = re.compile(r"\b(\w+)-letter\s+word\s+ladder\s+each\s+rung\s+has\s+\w+\s+of\s+its\s+letters\s+in\s+common"
                        r"\s+with\s+the\s+next\b", re.I)
#: The same with the words' length left out, which is then a letter more ("each rung has five of its letters", Listener 664).
RUNG_SHORT = re.compile(r"\beach\s+rung\s+has\s+(\w+)\s+of\s+its\s+letters\s+in\s+common\s+with\s+the\s+next\b", re.I)
#: The same told backwards ("each 'rung' having five letters in common with its predecessor", Listener 252), a letter more too.
RUNG_BACK = re.compile(r"\beach\s+['‘’\"“”]?rung['‘’\"“”]?\s+having\s+(\w+)\s+letters\s+in\s+common\s+with\s+its\s+predecessor\b", re.I)
#: A ladder printed as a numbered series (Listener 885): only its odd-numbered lines say where a word is entered, the
#: first and last being one word. Read with RUNG_WORDS, the words' length, and RUNG_ENTERED, how many the diagram holds.
RUNG_SERIES = re.compile(r"\bseries\s+of\s+(\d+)\s+clues,\s+the\s+even-numbered\s+lead\s+to\s+answers\s+that\s+are\s+not\s+"
                         r"to\s+be\s+entered\b.{0,200}?\bfollowing\s+the\s+odd\s+serial-numbers\b"
                         r".{0,80}?\bfirst\s+and\s+last\s+words\s+in\s+the\s+series\b.{0,30}?\bare\s+the\s+same\b", re.I)
RUNG_WORDS = re.compile(r"\ball\s+the\s+words\s+are\s+(\w+)-lettered\b", re.I)
RUNG_ENTERED = re.compile(r"\bthe\s+(\d+)\s+answers\s+that\s+must\s+be\s+entered\b", re.I)
#: How many rungs the diagram holds and how many of those are clued, where the preamble says.
RUNGS_HELD = re.compile(r"\bof\s+the\s+([\w-]+)\s+in\s+the\s+diagram,\s+clues\s+are\s+given\s+for\s+the\s+([\w-]+)\b", re.I)
#: The light a ladder's line names first: "1d.", "26A.", "12 ac."; in a series the number alone may name it ("13:").
RUNG_PLACE = re.compile(r"^\s*(\d{1,2})\s*(ac|dn|[ad])\b\.?", re.I)
#: A rung's own number and its light bracketed as one name: "[(3) 26a] How Theseus wished" (Listener 664). On such a page a light
#: that a clue's words begin with ("[(64)] 50A was ...") is cited, not its place.
RUNG_TAGGED = re.compile(r"\(\d+\)\s+(\d{1,2})\s*(ac|dn|[ad])\.?", re.I)
#: A line that gives its one word to two lights and says no more: "23D or 25d." (Listener 252).
RUNG_EITHER = re.compile(r"\s*(\d{1,2})\s*([ad])\s+or\s+(\d{1,2})\s*([ad])\s*\.?\s*", re.I)
#: The heading of the notes printed under a ladder, each of which cites a rung by its number and is no rung (Listener 252).
RUNG_NOTES = re.compile(r"\s*notes\s*[.:]?\s*", re.I)
SERIES_PLACE = re.compile(r"^\s*(\d{1,2})(?:\s*(ac|dn|[ad])\b)?\s*(?:[.:]|$)", re.I)


def ladder_of(preamble):
    """(letters a rung has, whether the ladder is a numbered series) for a preamble that tells a word ladder whose every
    light is a rung; else None."""
    text = " ".join((preamble or "").split())
    if RUNG_SERIES.search(text):
        words = RUNG_WORDS.search(text)
        return (number(words[1]), True) if words and number(words[1]) and RUNG_ENTERED.search(text) else None
    m = RUNG_LADDER.search(text) or RUNG_SIZED.search(text)
    if not m and (m := RUNG_SHORT.search(text) or RUNG_BACK.search(text)) and number(m[1]):
        return number(m[1]) + 1, False
    return (number(m[1]), False) if m and (number(m[1]) or 0) > 2 else None


def rung_place(line, series=False, tagged=False):
    """(number, "across", "down" or, in a series, None) of the light a ladder's `line` starts by naming, and whether that
    name is all it says; None where it names none. `tagged`: the page's names are RUNG_TAGGED's."""
    text = (line.get("clue") or {}).get("text") or ""
    if tagged:
        m = RUNG_TAGGED.fullmatch(line.get("label") or text)
        return ((int(m[1]), {"a": "across", "d": "down"}[m[2][0].lower()]), "label" not in line) if m else None
    if not (m := (SERIES_PLACE if series else RUNG_PLACE).match(text)):
        return None
    way = {"a": "across", "d": "down"}[m[2][0].lower()] if m[2] else None
    return (int(m[1]), way), not text[m.end():].strip()


def split_notes(lines):
    """A ladder's `lines` as (its rungs, the notes under them: RUNG_NOTES)."""
    at = next((k for k, line in enumerate(lines) if k and RUNG_NOTES.fullmatch(line.get("heading") or "")), len(lines))
    return lines[:at], lines[at:]


def notes_misfit(lines):
    """Why the notes under a ladder do not each cite one of its rungs, in the rungs' order, or None."""
    rungs, notes = split_notes(lines)
    if not notes:
        return None
    if [str(line.get("label") or "").strip("()") for line in rungs] != [str(k) for k in range(1, len(rungs) + 1)]:
        return "the ladder has notes to its rungs, which are not numbered through"
    cited = [str(line.get("label") or "").strip("()") for line in notes]
    if not all(c.isdigit() and 0 < int(c) <= len(rungs) for c in cited):
        return "a note under the ladder cites no rung of it"
    if sorted({int(c) for c in cited}) != [int(c) for c in cited]:
        return "the notes under the ladder are not in the order of its rungs"
    return None


def ladder_marks(series, lines):
    """[(the lights each of a ladder's `lines` names, its noAnswer, its notEntered)]; None where a series is not
    numbered 1 to its end, or an odd-numbered line of one names no light. A note to a rung has no answer of its own."""
    lines, notes = split_notes(lines)
    if series and [line.get("label") for line in lines] != [str(k) for k in range(1, len(lines) + 1)]:
        return None
    tagged = not series and any(RUNG_TAGGED.fullmatch(line.get("label") or "") for line in lines)
    out = []
    for k, line in enumerate(lines, 1):
        place = None if series and not k % 2 else rung_place(line, series, tagged)
        if series and k % 2 and not place:
            return None
        if not (series or tagged) and (two := RUNG_EITHER.fullmatch((line.get("clue") or {}).get("text") or "")):
            way = {"a": "across", "d": "down"}
            out.append((((int(two[1]), way[two[2].lower()]), (int(two[3]), way[two[4].lower()])), True, False))
            continue
        out.append((place[:1] if place else (), bool(place and place[1]), place is None))
    return out + [((), True, False)] * len(notes)


def ladder_misfit(text, lines, sizes):
    """Why `lines` and the lights (`sizes`) are not the ladder the preamble `text` tells (ladder_of), or None: every line
    is a rung; each light is named by one line, and has the letters of a rung; a line that only names its light has no
    answer of its own, and one that names none is not entered."""
    letters, series = ladder_of(text)
    if odd := sorted({size for size in sizes if size != letters}):
        return f"a light of {odd[0]} letters, where a rung has {letters}"
    if (marks := ladder_marks(series, lines)) is None:
        return "the ladder's series is not numbered through, or an odd-numbered line of it names no light"
    for line, (_, bare, out) in zip(lines, marks):
        if (bool(line.get("noAnswer")), bool(line.get("notEntered"))) != (bare, out):
            return f"the ladder's line {line['clue']['text']!r} is marked otherwise than its words say"
    if why := notes_misfit(lines):
        return why
    named = [place for places, _, _ in marks for place in places]
    if series:
        said = RUNG_SERIES.search(text)
        if len(lines) != int(said[1]) or int(RUNG_ENTERED.search(text)[1]) != len(sizes):
            return f"{len(lines)} lines and {len(sizes)} lights, where the preamble says otherwise"
        if named[0] == named[-1]:   # the first word is the last, entered once
            named.pop()
    if len(named) != len(sizes) or len(set(named)) != len(named):
        return f"{len(sizes)} lights, where the ladder names {len(set(named))} in {len(named)} lines"
    if said := RUNGS_HELD.search(text):
        clued = sum(1 for places, bare, _ in marks if places and not bare)
        if (number(said[1]), number(said[2])) != (len(named), clued):
            return f"{len(named)} rungs placed, {clued} of them clued, where the preamble says {said[1]} and {said[2]}"
    return None


def ladder_unplaced(preamble, lines, lights):
    """Why the lines of the ladder `preamble` tells do not name just the `lights` {(number, direction)}, or None. A
    number alone names the only light printed at it."""
    marks = ladder_marks(ladder_of(preamble)[1], lines)
    if marks is None:
        return "the ladder's series is not numbered through, or an odd-numbered line of it names no light"
    named = set()
    for place in (place for places, _, _ in marks for place in places):
        at = [light for light in lights if light[0] == place[0] and place[1] in (None, light[1])]
        if len(at) != 1:
            return f"the ladder's line names {place[0]} {place[1] or ''}, which is not one light"
        named.add(at[0])
    if wrong := sorted(set(lights) - named):
        return f"the ladder's lines and the lights differ at {wrong[0][0]} {wrong[0][1]}"
    return None


#: A preamble whose unclued lights are the words left out of verses it prints: "The unclued lights are the blanks in
#: limericks 1, 2 and 3" (Listener 3496).
ARE_BLANKS = re.compile(r"\bun-?clued\s+(?:lights|entries|answers)\s+are\s+the\s+(?:blanks|gaps)\s+in\b", re.IGNORECASE)


def blanks_said(preamble, lines):
    """How many lights are the blanks ("_____") of the clue `lines` with no answer of their own, where `preamble` says its
    unclued lights are those (ARE_BLANKS); else 0."""
    if not ARE_BLANKS.search(" ".join(str(preamble or "").split())):
        return 0
    return sum(len(re.findall(r"_{2,}", (line.get("clue") or {}).get("text") or "")) for line in lines if line.get("noAnswer"))


def inwards_misfit(lines, rows, cols):
    """Why the answers of the clue `lines` of an `inwards` page (open_grid.OPTIONS) are not one for each end of each of its `rows`
    and `cols`, or None: every row and column takes an answer from either end, so the 52 cards of a bridge hand fill a diagram of
    thirteen squares a side (Listeners 3185, 3376), whose lights, taken as whole rows and columns, are half as many."""
    want = 2 * (rows + cols)
    got = sum(line.get("answers", 1) for line in lines if not line.get("noAnswer") and not line.get("notEntered"))
    return None if got == want else f"{got} answers that read inwards, where {rows} rows and {cols} columns have {want} ends"


#: A preamble whose loose answers go in whole or in halves, which is which not said: "fitted into the diagram jigsaw-wise,
#: wherever they will go, some into one space and some into two" (ftcryptic-6655).
ONE_OR_TWO = re.compile(r"\bsome in(?:to)? one (?:space|light|slot)s?,? and some in(?:to)? two\b", re.I)


def one_or_two_misfit(lines, sizes):
    """Why the lights with no clue (`sizes`) are not the clue `lines`' answers, each in one light or run on over two
    (ONE_OR_TWO), or None: every line prints its count, every light is taken once, and some lines take one and some two."""
    counts = [sum(enumeration.counts((line.get("clue") or {}).get("enumeration") or "")) for line in lines]
    if not all(counts):
        return "some answers go into one light and some into two, and a clue line prints no count"
    if not len(lines) < len(sizes) < 2 * len(lines):
        return f"{len(sizes)} lights with no clue, for {len(lines)} clue lines some of one light and some of two"

    def fits(wanted, left):
        if not wanted:
            return not left
        size, rest = wanted[0], wanted[1:]
        ways = [(size,), *((a, size - a) for a in sorted(left) if 2 * a <= size)]
        return any(not (need := Counter(way)) - left and fits(rest, left - need) for way in ways)
    return None if fits(sorted(counts, reverse=True), Counter(sizes)) else \
        "the lights with no clue are not the counts of the clue lines, some in one light and some in two"


def loose_misfit(preamble, lines, sizes, altered=None):
    """Why the lights with no clue at a number (`sizes`, their lengths) are not those the clue `lines` (`offGrid` items)
    and `preamble` make, or None: one light for each line's answer, or as many as the preamble says each line gives, and
    one for each unclued light it counts; a count it gives of the lines is theirs; and each line's own count, printed on
    every line or on none, is the length of a light, all the lights where none is unclued, unless the preamble says it counts
    the word clued and another is entered (COUNTS_THE_CLUED). Where it speaks of unclued
    lights and gives no number, they are those left over, which the lines' own counts, each the length of a light, bear
    out. `altered`, the page's counts_altered row, says how many of those counts are not their light's, or by how much
    every one of them is off it (one_change)."""
    words = [line for line in lines if "cells" not in line]   # a diagonal, or a row of several words, is no word square's word
    if words and SINGLE_SQUARE.search(str(preamble or "")) and all(line.get("bothWays") for line in words):
        return None if [*sizes] == [len(words)] * 2 * len(words) else f"{len(words)} words of one word square, and lights of {sorted(sizes)}"
    if len(words) < len(lines) and word_squares(preamble) and words:
        return loose_misfit(preamble, words, sizes, altered)
    if lines and word_squares(preamble) and (all(line.get("bothWays") for line in lines) or all(line.get("noAnswer") for line in lines)):
        return squares_misfit(preamble, lines, sizes)
    if lines and all(line.get("noAnswer") for line in lines):
        return None  # the paragraphs of a running text, which does not say how many clues it holds
    text = " ".join(str(preamble or "").split())
    if ladder_of(text):
        return ladder_misfit(text, lines, sizes)
    if ONE_OR_TWO.search(text) and lines:
        return one_or_two_misfit(lines, sizes)
    if by_routes(text, lines, sizes):
        return None
    if (told := [line for line in lines if "lights" in line]) and len(told) < len(lines):
        # lines whose labels name their lights, beside others that leave theirs to be found (Listener 3496)
        taken = Counter(n for line in told for n in enumeration.counts((line.get("clue") or {}).get("enumeration") or ""))
        if taken - Counter(sizes) or sum(taken.values()) != sum(line.get("answers", 1) for line in told):
            return "the lines whose labels name their lights do not print the lengths of as many lights"
        lines, sizes = [line for line in lines if "lights" not in line], [*(Counter(sizes) - taken).elements()]
    answers = [line for line in lines if not line.get("noAnswer") and not line.get("notEntered")]
    if not answers and any(line.get("notEntered") for line in lines) and any(line.get("noAnswer") for line in lines):
        # a ladder: its words between are not entered, and a line that is a light's name alone stands for that light
        # (Listener 2883), once or, where the ladder comes round to it, at both ends
        named = {(line.get("clue") or {}).get("text", "").strip(" .:") for line in lines if line.get("noAnswer")}
        return None if len(named) == len(sizes) else f"{len(sizes)} lights, where the ladder names {len(named)}"
    if all(line.get("notEntered") for line in lines) and unentered(preamble, lines, sizes):
        return None
    if long := {number(g) for m in UNCLUED_LONG.finditer(text) for g in m.groups() if g}:
        # these lengths have no clue at all, so no line's count may be one of them
        unclued, sizes = 0, [size for size in sizes if size not in long]
    elif (unclued := in_sections(text, sizes)) is None:
        unclued, why = unclued_said(text)
        if why == UNCOUNTED and (blanks := blanks_said(text, lines)):
            unclued, why = blanks, None
        if why == UNCOUNTED and answers and all(enumeration.counts((line.get("clue") or {}).get("enumeration") or "") for line in answers):
            unclued = len(sizes) - len(answers)
            why = why if unclued <= 0 else None
        if why:
            return why
    if not unclued and (more := ONE_MORE.search(text)) and int(more[1]) == len(answers) + 1:
        unclued = 1
    printed = [bool(enumeration.counts((line.get("clue") or {}).get("enumeration") or "")) for line in answers]
    if not unclued and (torn := TORN.search(text)):
        said = [sum(map(int, re.findall(r"\d+", part))) for line in answers
                for part in re.split(r"(?<![,\s])\s+", ((line.get("clue") or {}).get("enumeration") or "").strip())]
        return None if len(answers) == len(sizes) == number(torn[1]) and Counter(said) == Counter([*sizes, *sizes]) else \
            "the two lengths each torn clue prints are not those of every light twice"
    if not unclued and not any(printed) and words_make_longer(text, len(answers), sizes):
        return None
    if TWO_BUT_ROUND.search(text) and (at := PHRASE_AT.search(text)) and not any(printed):
        want = 2 * len(answers) - 4 + len(re.findall(r"\d+", at[1]))
        return None if len(sizes) == want else f"{len(sizes)} lights with no clue, where the double clues, the perimeter and the phrase make {want}"
    if not any(printed) and (single := ONE_SQUARE.search(text)):
        want = len(answers) - number(single[1]) + unclued
        return None if len(sizes) == want else f"{len(sizes)} lights with no clue, where the clue lines and preamble make {want}"
    if not unclued and (quoted := ROUND_QUOTED.search(text)) and (unprinted := UNPRINTED_SIZE.search(text)):
        want = Counter(sum(enumeration.counts((line.get("clue") or {}).get("enumeration") or "")) or number(unprinted[1]) for line in answers)
        spare = len(sizes) - 4 - len(re.findall(r"\b[A-Z]\b", quoted[1]))
        return None if spare == len(answers) and not want - Counter(sizes) else \
            "the lights with no clue are not those of the clue lines, the perimeter and its author"
    if ALTERNATE.search(text):
        if unclued:
            return "a chain clued at alternate words, beside a count of unclued lights"
        unclued = len(answers)
        # a run of two squares the page numbers and clues nowhere is no chain word's (eight in Listener 1314)
        if part := FIRST_LETTERS.search(text):
            sizes = [size for size in sizes if size != 2 or number(part[1]) == 2]
            if set(sizes) - {number(part[1])}:
                return f"a light with no clue is not the {part[1]} letters each word of the chain enters"
    if (said := lines_said(text, [line.get("heading") or "" for line in lines])) and said != {len(answers)}:
        return f"{len(answers)} clue lines, where the preamble counts {sorted(said)}"
    split = {(number(m.group(1)), number(m.group(2))) for m in SPLIT_LINES.finditer(text)}
    if len(split) > 1:
        return "the preamble splits the answers of its clue lines two ways"
    each, size = split.pop() if split else (1, None)
    if any("answers" in line for line in answers):
        # each line says how many answers it is clue to (`answers`)
        if split or any((line.get("clue") or {}).get("enumeration") for line in answers):
            return "clue lines with `answers`, beside a count they print or one the preamble gives"
        want = sum(line.get("answers", 1) for line in answers) + unclued
        return None if len(sizes) == want else f"{len(sizes)} lights with no clue, where the clue lines and preamble make {want}"
    if SPLIT_ANSWERS.search(text) and (told := CLUES_SAID.search(text)) and not unclued \
            and not any((line.get("clue") or {}).get("enumeration") for line in answers):
        fits = number(told[1]) == len(answers) <= len(sizes) <= 2 * len(answers)
        return None if fits else f"{len(sizes)} lights, for the split answers of {len(answers)} clue lines"
    if len(sizes) != len(answers) * each + unclued:
        return (f"{len(sizes)} lights with no clue, where {len(answers)} clue lines of {each} answer{'s' * (each > 1)} "
                f"and {unclued} unclued lights make {len(answers) * each + unclued}")
    # a count that withholds its breaks, "(7, two words)", stays in the text (enumeration.worded)
    counts = [sum(enumeration.counts(line["clue"].get("enumeration") or ""))
              or (enumeration.worded(line["clue"].get("text")) or (0,))[0] for line in answers]
    if any(counts) and (size or not all(counts)):
        return "some clue lines print a count and some none, or beside one the preamble gives"
    if not size and OTHER_ENTERED.search(text) and COUNTS_THE_CLUED.search(text):
        return None
    if not size and not any(counts):
        counts = headed_sizes(lines) if len(lines) == len(answers) else []
    if counts and (change := one_change(altered)):
        counts, altered = [count + change for count in counts], None
    wanted = Counter([size] * (len(answers) * each) if size else filter(None, counts))
    if (odd := (wanted - Counter(sizes)).total()) and not (altered and odd <= (altered["changed"] or altered["most"] or len(answers))):
        return "the lengths of the lights with no clue are not the counts of the clue lines"
    return None
