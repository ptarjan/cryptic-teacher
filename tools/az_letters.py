"""The letters of a string, accents folded: the one reading every layer takes. A-Z, or another alphabet's where the string
is written in its capitals alone (ALPHABETS)."""
import functools
import re
import unicodedata

_NOT_AZ = re.compile(r"[^A-Z]")

#: The alphabets other than English a puzzle's answers may be written in (`alphabet`, Listener 508): each one's capitals, as a
#: regex class. web/app/text.js ALPHABETS is the app's copy (tests/test_alphabet.py holds the two together).
ALPHABETS = {"greek": "\u0391-\u03a1\u03a3-\u03a9"}
#: The alphabets some of a puzzle's answers may be in while the rest are English (`alphabet`: {"some": "russian"}, Listener
#: 3126): the capitals that look like no Latin one, as a regex class. One that does (\u0412 is B, \u041d is H) is held as that
#: letter, so a square where a Russian answer crosses an English one holds the one shape both print. web/app/text.js MIXED is
#: the app's copy (tests/test_mixed_alphabet.py).
MIXED = {"russian": "\u0411\u0413\u0414\u0416-\u0419\u041b\u041f\u0424\u0426-\u042f"}
_LOOKS_LATIN = str.maketrans("\u0410\u0412\u0415\u0401\u041a\u041c\u041d\u041e\u0420\u0421\u0422\u0423\u0425", "ABEEKMHOPCTYX")


def as_printed(text):
    """`text` in capitals, each letter of a MIXED alphabet that looks like a Latin one as that letter. A letter of such an
    alphabet keeps its mark (\u0419 is no \u0418), all but \u0401, which its own crosswords enter as \u0415."""
    return unicodedata.normalize("NFC", str(text or "")).upper().translate(_LOOKS_LATIN)


#: The capitals a wordplay may write its letters in, as a regex class.
CAPITALS = "A-Z" + "".join(ALPHABETS.values())
_OWN = [(re.compile(f"[{own}]"), re.compile(f"[^{own}]")) for own in ALPHABETS.values()]


@functools.lru_cache(maxsize=1 << 16)   # annotation.spaced asks it of every character of every answer
def _letters_of_str(s):
    folded = unicodedata.normalize("NFD", s.upper())
    if (az := _NOT_AZ.sub("", folded)) or s.isascii():
        return az
    printed = unicodedata.normalize("NFD", s)
    return next((others.sub("", folded) for one, others in _OWN if one.search(printed)), "")


def own_letters(s):
    """The letters of `s` in another alphabet's capitals, whatever case it prints them in ("ἰτόν" is ΙΤΟΝ), "" for none: for a
    text known to quote an answer in that alphabet, where letters() asks for capitals."""
    folded = unicodedata.normalize("NFD", str(s or "").upper())
    return next((got for _, others in _OWN if (got := others.sub("", folded))), "")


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
    combining acute; the character class then keeps the E and drops the mark.

    An answer, or a piece of one, in another alphabet is read in that: ΠΟΛΙΟΣ is its six letters. Only capitals say so,
    and only with no A-Z letter beside them: a symbol in an English clue ("3π", "ω") is no letter of an answer."""
    return _letters_of_str(str(s or ""))
