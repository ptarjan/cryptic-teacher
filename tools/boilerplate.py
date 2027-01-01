"""A preamble's publishing boilerplate is not something a solver needs.

The note above the clues on a paper's page carries, besides a puzzle's
instructions, text about the paper itself: prize and postal-entry blurbs,
closing dates, charity cheque addresses, links to a print or PDF copy or to
clues held elsewhere, notes for the paper's own interactive grid, "not
available online", bonus-puzzle adverts, CMS identifiers and test strings.
None of it can be acted on from our page. strip() takes each such sentence (or
clause) out; what is left is the preamble, none left means no preamble. A scan's
reading can also take clue lines for the note (scraps()): none of that text is a
preamble, so strip() leaves nothing of it. find()
is the write gate's test that no stored preamble still holds one
(puzzle_integrity.check_preamble).

A tribute, an anniversary, a title or a theme hint stays: it is the setter
talking to the solver, not the paper talking about its edition."""

import re

#: A sentence that is wholly the paper's: matched anywhere in the sentence.
SENTENCE = re.compile("|".join([
    # Prize, postal entry and closing date.
    r"\bbook tokens\b", r"\bcorrect solutions opened\b", r"\bpostmarked\b", r"\bPO Box\b",
    r"\bwinners will be (?:published|announced)\b", r"\bextra time for solvers\b",
    r"\bDeadline for (?:this|the) puzzle\b", r"\bclosing date\b",
    # The same rubric off a scan, whose column window cuts each line and runs words together: "Send solutions addressed
    # ... Two novels ... to the senders of the first five correct solutions ... Readers in Scotland are precluded".
    r"senders\s*of\s*th[eo]\s*first", r"\bScotland\s*a[rn][eo]\s*preclud", r"\bsend\s+solutions?\s+addressed\b",
    r"\bprecluded\s+from\s+(?:taking\s+part|competing|entering)\b", r"\bfirst\s+(?:\w+\s+)?correct\s+solutions?\b",
    # A charity appeal's cheque and address.
    r"\bplease send a cheque\b", r"\bcheques?\b[^.]*\b(?:payable|made out)\b",
    # A link to the print/PDF copy or to clues held elsewhere.
    r"\bclick(?:ing)? here\b", r"\b(?:found|available|clues) here\b", r"\bSee here\b",
    r"\bfollow(?:ing)? (?:this|the) link\b", r"\bto go back to the (?:prize )?crossword\b", r"\bthis pdf\b", r"\bpdf of\b",
    r"\bprin?table\b", r"\bpritable\b", r"^For the annotated solution\b",
    # The paper's own interactive grid.
    r"\binteractive grid\b", r"\bclick on the grid\b", r"\bReveal All\W{1,3}button\b",
    # Not on the web page, or a bonus in the print edition.
    r"\bcannot be (?:posted|published) online\b", r"\bnot available online\b",
    r"\bbonus (?:jumbo|puzzle)\b",
    # A CMS test string.
    r"\btest instructions\b",
    # What a removed link leaves behind: a bare "And".
    r"^(?:And|Or)\W*$",
    # A web page's chrome read in above the clues: the share bar with its
    # byline and dates, the issue line, newsletter, subscription and donation
    # blurbs, and the standing "how to solve" promo (The Nation's site; 151
    # nation puzzles carried it until fetch_nation.preamble_of was fixed).
    r"\bShare Copy Link\b", r"\bThis article appears in the\b",
    r"\bSubscribe (?:to The Nation|now for as little)\b", r"\b(?:weekly|monthly) newsletter\b",
    r"\bPrivacy Policy\b", r"\bagree to receive occasional promotional offers\b",
    r"^Thank you for signing up\b", r"\bcheck out our latest issue\b", r"^The best of the week\.?$",
    r"\bis reader supported\b", r"\bWine Club\b", r"\bsupport The Nation by\b",
    r"^Puzzled\?$", r"^No more cross words!?$", r"\bSolving The Nation[’']s Cryptic Puzzles\b",
    r"^Or watch this video\.?$", r"^(?:ACROSS|DOWN)$",
]), re.IGNORECASE)

#: A clause that is the paper's inside a sentence that is not.
CLAUSE = re.compile(
    r",\s*(?:the second part of )?which (?:can|may) be found here(?:,(?= and))?"
    r"|\b(?:To see|For) the clues(?: (?:for|to) this crossword)?,? please click here\b\.?\s*"
    r"|\bgdn\.[\w.]+(?:\(\d*\))?", re.IGNORECASE)


#: A clue's opening inside running text: its number, no stop, then its first word, capitalised ("followers of a 29 7 A
#: condition of"; "29 7A condition", the space lost). "1 across", "8 Down", their abbreviations ("does not give 29 Ac.
#: or the form used at 47 Ac.", listener-1815), a date ("24 April") and a grid's size ("a 10 by 10 Double Latin Square",
#: listener-3671) are a note's own words.
OPENING = re.compile(
    r"(?:^|(?<=[a-z,] )|(?<=(?<![\d.,])\d )|(?<=(?<![\d.,])\d\d ))(?<!\d by )[1-9]\d?"
    r"(?:\s+(?!(?i:across|acr|ac|down|dn|january|february|march|april|may|june|july|august|september|october|november|december)\b)"
    r"(?=[A-Z][a-z]|[AI] [a-z])|(?<=\d \d)(?=A [a-z])|(?<=\d \d\d)(?=A [a-z]))")
#: A list that counts its kinds ("of which 3 are French, 2 Hungarian, 1 American, 4 British", listener-1112; "contained 2 Spades,
#: 2 Hearts and 1 Diamond", listener-2504): no number in it opens a clue.
COUNTED = re.compile(r"\b(?:of (?:which|these|whom),? \d+ (?:are|is)|contain(?:s|ed|ing)? \d+) \w+(?:,? (?:and )?\d+ [A-Z]\w+)+(?! [a-z])")
#: The moves of a chess game, three in a row or more ("2 c4 g5 3 Bd3 dxe4 4 Bxe4 Bg7", Listener 3486): no number in it opens a clue.
MOVES = re.compile(r"(?:(?<![\w.,])[1-9]\d?(?: [KQRBN]?[a-h]?x?[a-h]?[1-8]\+?){1,2}(?:\s+|$)){3,}")
#: A clue's count, "(7)" or "(3,4)".
COUNT = re.compile(r"\(\d{1,2}(?:\s?[,–-]\s?\d{1,2})*\)")


def scraps(text):
    """Whether `text` holds clue lines, not a note: a clue's opening, and a second one or a clue's count beside it. A note
    naming clues ("7, 12 and 23 are of a kind", "at 29 Across") opens none."""
    text = MOVES.sub(" ", COUNTED.sub(" ", text or ""))
    openings = len(OPENING.findall(text))
    return bool(openings) and openings + len(COUNT.findall(text)) >= 2


def _sentences(text):
    # a stop glued to the next capital ends a sentence, but not an initial's ("E.C.4" is filed as printed)
    return [s for s in re.split(r"(?<=[.!?])(?:\s+|(?<!\b[A-Z]\.))(?=[A-Z])", text) if s.strip()]


def find(preamble):
    """The boilerplate a preamble still holds, as text; [] when it has none."""
    text = preamble or ""
    if scraps(text):
        return [text]
    found = [m.group(0) for m in CLAUSE.finditer(text)]
    found += [s.strip() for s in _sentences(CLAUSE.sub("", text)) if SENTENCE.search(s.strip())]
    return found


def strip(preamble):
    """The preamble without its boilerplate, or None when nothing is left."""
    if not preamble or not find(preamble):
        return preamble
    if scraps(preamble):
        return None
    text = CLAUSE.sub("", preamble)
    kept = [s.strip() for s in _sentences(text)
            if not SENTENCE.search(s.strip())]
    rest = " ".join(" ".join(kept).split())
    return rest if re.search(r"\w\w", rest) else None


def apply(puzzle):
    """Take the boilerplate out of `puzzle`'s preamble (in place); the
    preamble goes when nothing is left."""
    text = puzzle.get("preamble")
    rest = strip(text)
    if rest == text:
        return
    if rest:
        puzzle["preamble"] = rest
    else:
        puzzle.pop("preamble", None)
