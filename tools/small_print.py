"""The page's competition small print is not part of a clue.

A scanned newspaper page sets the puzzle's small print in the clue columns: the
note under the last clue ("The Chambers Dictionary, 1993, is the reference for
all solutions except proper nouns"), the entry form ("... to Mephisto 1955, The
Sunday Times, correct solutions opened win £20"), the page footer ("The editor's
decision is final in all cases. Competition winners' names may be found ..."). A
reader that takes the column whole reads it into whichever clue ends or wraps
beside it, with the scan's misspellings ("declslon", "Siinday", "Mechisto").

find(text)    the small print a clue's text still holds ([] when none)
cut(text)     the text without it
mapper(text)  cut() as a rewrite_entry mapper, so italics and annotations move with it
mend(puzzle)  `puzzle` with every clue cut, annotations kept (fetch_puzzle.write_puzzle_file)

fetch_puzzle.write_puzzle_file cuts it on every write; puzzle_integrity.check_new_small_print
refuses a clue it still holds. Every phrase is one the page prints as a whole, so a clue
that only mentions an editor or a dictionary ("also seen in Chambers") is not a hit.
Measured on Mephisto, Azed, Listener, Everyman, Sunday Times, Sunday Telegraph, Times, TLS,
Telegraph and FT clue texts."""
import re

_DECISION = r"\bThe\s+editor.?s\s+dec\w{3,6}\s+(?:is|1s|ls)\s+final(?:\s+in\s+all\s+cases)?[.,]?"
#: What follows the editor's decision on a page footer, running on into the last clue
#: ("... cases. Compt"): cut to the end of the text.
_FOOTER = _DECISION + r"\s*Comp[a-z]*\W*(?:winners.*)?$"
_CHAMBERS = (r"\b(?:The\s+)?Chambers\s+Dictionary(?:\s*,?\s*(?:19|20)\d\d,?)?"
             r"\s+is\s+the\s+(?:recommended\s+)?reference\s+for\s+all\s+solutions(?:\s+except\s+proper\s+nouns)?[.,]?")
_WORDS_USED = (r"\bAll\s+words\s+used\s+are\s+in,\s+or\s+are\s+regularly\s+derived\s+from,\s+entries\s+in\s+"
               r"Chambers\s+Dictionary(?:,\s*\d{4})?[.,]?")
#: The note torn off at its first words, at a clue's end, in lower case as a scan reads the print's small capitals.
_NOTE_TORN = r"\bThe\??\s+(?-i:chambers)\s+dictionary,?\s*$"
_FORM = (r",?\s*\bto\s+Me\w{4,8}\s+\d{3,4}[.,]?\s+The\s+S\w{2,6}\s+Times,?"
         r"(?:\s*(?:correct\s+)?solutions?[\s-]+opened)?(?:\s+win)?(?:\s+£\d+\.?)?")

#: The heading of the solution panel under the column ("Mephisto Crossword No 594"), run on at a clue's end.
_PANEL = r"\s*\bMephisto\s+Crossword\s+No\.?(?:\s*\d+)?\s*$"

#: The heading over last week's solution grid ("Solution to No 3318", "SOLUTION TO CROSSWORD128"), and a Times
#: page's "The solution to Saturday's Prize" note, set beside a clue.
_SOLUTION_HEAD = (r"\bSolution\s+to\s+(?:No\.?\s*|Crossword\s*)?\d{3,5}\b|\bThe\s+solution\s+to\s+Saturday.s\s+Prize\b")
#: A Listener page's "CROSSWORD No" running head and a TLS page's subscription coupon, run on at a clue's end.
_PAGE_END = (r"\s*(?-i:CROSSWORD)\s+No\.?\s*$|\s*\bI\s+would\s+like\s+to\s+subscribe\s+to\s+the\s+TLS\b.*$")

SMALL_PRINT = re.compile("|".join([_FOOTER, _DECISION, _CHAMBERS, _WORDS_USED, _NOTE_TORN, _FORM, _PANEL,
                                   _SOLUTION_HEAD, _PAGE_END]), re.IGNORECASE)


def find(text):
    """The small print `text` holds, as a list of strings."""
    return [m.group(0).strip() for m in SMALL_PRINT.finditer(text or "")]


def mapper(text):
    """(text without its small print, the new offset of each old offset 0..len(text)): a
    rewrite_entry mapper."""
    gone = set()
    for m in SMALL_PRINT.finditer(text):
        gone.update(range(m.start(), m.end()))
    out, at = [], []
    for i, ch in enumerate(text):
        at.append(len(out))
        if i in gone or (ch == " " and (not out or out[-1] == " ")):
            continue
        out.append(ch)
    at.append(len(out))
    while out and out[-1] in " ,;":  # the marks the cut left hanging
        out.pop()
    return "".join(out), [min(a, len(out)) for a in at]


def cut(text):
    """`text` without its small print."""
    return mapper(text)[0] if find(text) else text


def mend(puzzle):
    """`puzzle` with the small print cut from every clue that holds some (in place); the
    clues cut."""
    import enumeration
    done = []
    for e in puzzle.get("entries") or []:
        clue = e.get("clue")
        if isinstance(clue, dict) and find(clue.get("text")) and enumeration.rewrite_entry(e, mapper):
            done.append(e)
    return done
