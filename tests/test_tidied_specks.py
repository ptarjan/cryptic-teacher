"""TIDIED_SPECKS: margin specks before a clue number match as before, and a long run of spaces and marks with no number
fails fast (the marks class excludes whitespace, so no space has two readings: GitHub code scanning py/redos)."""
import re
import time

import _path  # puzzles tools/ on sys.path
import file_archive_org_puzzles as fa

#: The pattern before the fix, whose \W overlapped the \s+ separator (fine on short texts, exponential on long runs).
OLD = re.compile(r"(?:[A-Za-z]{1,2}\W*|\W+)(?:\s+(?:[A-Za-z]{1,2}\W*|\W+))*\s+(?=\d{1,2}\b)")

SAMPLES = ["e : 20 Leading lady (7)", "f 12 Odd", "dd , 3 Plain", "n. s 14 Words", ": : 9 Over", "ab 1 x", "a,b 12 x",
           "abc 12 x", "12 Clue (5)", "e : 200 x", "Clue (5)", ". 7 x", "s 1", "x' . - 21 y", "  e 5 x"]


def check(cond, what):
    if not cond:
        raise AssertionError(what)


def test_same_specks():
    for text in SAMPLES:
        new, old = fa.TIDIED_SPECKS.match(text), OLD.match(text)
        check((new and new.end()) == (old and old.end()), f"{text!r}: {new} vs {old}")


def test_long_run_fails_fast():
    for text in (" ," * 5000, "e : " * 3000 + "x", "a" + " " * 20000, ". " * 4000 + "abc 1"):
        start = time.process_time()
        check(fa.TIDIED_SPECKS.match(text) is None, f"matched {text[:20]!r}")
        check(time.process_time() - start < 1.0, f"slow on {text[:20]!r}")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
