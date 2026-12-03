"""TIDIED_SPECKS: margin specks before a clue number match as before, and a long run of spaces and marks with no number
fails fast (the marks class excludes whitespace, so no space has two readings: GitHub code scanning py/redos)."""
import time

import _path  # puzzles tools/ on sys.path
import file_archive_org_puzzles as fa

#: Where the pattern before the fix (whose \W overlapped the \s+ separator, exponential on long runs) ended its match on each
#: sample; recorded once from it, so the slow pattern itself is not kept in the repo for code scanning to flag.
EXPECTED = {"e : 20 Leading lady (7)": 4, "f 12 Odd": 2, "dd , 3 Plain": 5, "n. s 14 Words": 5, ": : 9 Over": 4, "ab 1 x": 3,
            "a,b 12 x": None, "abc 12 x": None, "12 Clue (5)": None, "e : 200 x": None, "Clue (5)": None, ". 7 x": 2,
            "s 1": 2, "x' . - 21 y": 7, "  e 5 x": 4}


def check(cond, what):
    if not cond:
        raise AssertionError(what)


def test_same_specks():
    for text, end in EXPECTED.items():
        new = fa.TIDIED_SPECKS.match(text)
        check((new and new.end()) == end, f"{text!r}: {new} vs end {end}")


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
