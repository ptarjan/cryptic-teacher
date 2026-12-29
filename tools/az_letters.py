"""The A-Z letters of a string, accents folded: the one reading every layer takes."""
import functools
import re
import unicodedata

_NOT_AZ = re.compile(r"[^A-Z]")


@functools.lru_cache(maxsize=1 << 16)   # annotation.spaced asks it of every character of every answer
def _letters_of_str(s):
    return _NOT_AZ.sub("", unicodedata.normalize("NFD", s.upper()))


def letters(s):
    """The A-Z letters of a string, with accents folded rather than dropped.
    The one reading of an answer's, or a clue's, letters: wordplay.letters and
    annotation._letters are this function, and a reader that wants them takes it from here.

    A hidden word is checked against the clue's own letters, so a clue that
    spells the answer across an accented word must keep the accented letter:
    12422 23A hides PESTO in "canapés today", and dropping the É would put the
    answer outside the clue. The Independent and the Guardian both
    print accents (canapés, café, née), and a solver reads them as the plain
    letter — so the validator has to as well. NFD splits É into E plus a
    combining acute; the character class then keeps the E and drops the mark."""
    return _letters_of_str(str(s or ""))
