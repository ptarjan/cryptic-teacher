"""What a "$" in a clue is: a redacted word (Genius), or the sign of a printed amount.

One place for the test, because two checks (puzzle_integrity's clue-text SHAPE flag and
validate_annotations' redacted-leaf rules) each wrote their own and one could drift from the other:
"$1,000" is money, not a redacted word, in both."""
import re

#: A redacted word is a run of "$" (genius_puzzles.REDACTION).
REDACTION_RUN = re.compile(r"\$+")
#: A printed amount: "$1,000", "$5.50".
CURRENCY_AMOUNT = re.compile(r"\$\d[\d,.]*")


def without_amounts(text):
    """`text` with each printed amount cut out, so only redaction marks keep a "$"."""
    return CURRENCY_AMOUNT.sub("", text or "")


def has_redaction(text):
    """A redaction mark in `text`: a `$` that is not the sign of a printed amount ("$1,000" is money, not a redacted word)."""
    return "$" in without_amounts(text)
