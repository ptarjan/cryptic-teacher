#!/usr/bin/env python3
import _calls
import _path  # puts tools/ on sys.path


"""tools/file_typed_pages.py: what the paper misprinted stays as printed (an inner count, a misspelt word), a label's
misprinted number is matched to the one light that points back, and a pointer may bracket its direction."""
import sys

import enumeration
import file_trove_puzzles as trove
import file_typed_pages as ft
import repair_fetched


def puzzle(text, count):
    return {"id": "indysunday-1", "series": "indysunday", "entries": [
        {"number": 27, "direction": "across", "length": 10, "clue": {"text": text, "enumeration": count}}]}


def kept(text, count="10", alike=("27-across",)):
    """The clue's asPrinted, and its words after the write's mends."""
    p = puzzle(text, count)
    ft.keep_printed(p, set(alike))
    return p["entries"][0]["clue"].get("asPrinted"), \
        repair_fetched.mechanical(p, repair_fetched.ARCHIVE_FILER)[0]["entries"][0]["clue"]["text"]


INNER = "Little girl (10), outwardly brash and determined"
SPELT = "Moral courage shown by soneone in play"  # not the words of indysunday-181, which have a printed_letters.json row
CELLS = {"7-across": 8, "12-across": 14, "5-down": 10, "4-down": 10}
CLUES = {"7-across": ("(7, 12A, 15D) A message", "8,9,2,3,3,7"), "12-across": ("See 7 across", None),
         "5-down": ("See 7 across", None), "4-down": ("Another clue", "10")}


def test_a_printed_slip_stays():
    assert kept(INNER) == (["(10),"], INNER)
    assert kept(SPELT, "9") == (["soneone"], SPELT)
    assert kept(SPELT, "9", ())[0] is None  # one reading alone keeps nothing


def test_a_number_before_the_count_and_an_unlisted_word_stay():
    ends = "Initially a nursing organisation round about 51"
    assert kept(ends, "5", ()) == (["51"], ends)
    odd = 'Came mostly from other "thimble ninkers," \'tis said'
    assert kept(odd, "6") == (['ninkers,"'], odd)
    assert kept(odd, "6", ())[0] is None  # one reading alone keeps nothing


QUOTED = "\"'He had great fortitude of mind.' 'No, Sir, stark ----' (8)\""


def test_a_count_shut_in_the_closing_quote_stays():
    assert kept(QUOTED, "13") == (["(8)\""], QUOTED)
    assert kept(QUOTED, "13", ())[0] is None  # one reading alone keeps nothing
    assert kept(QUOTED, "8")[0] is None  # its own count, left on the words
    assert enumeration.quoted_count(QUOTED, None) == []  # no count of its own: this is it
    assert enumeration.quoted_count("Stark one (8)\"", "13") == []  # a stray mark, no quote opened


def test_a_scans_left_count_is_still_cut():
    assert enumeration.left_count(QUOTED) == QUOTED[:-len(" (8)\"")]
    assert enumeration.left_count(QUOTED, printed=["(8)\""]) is None
    assert enumeration.left_count("Stark (8)", printed=["(8)"]) == "Stark"


def test_a_heading_with_its_c_read_as_g_is_settled_by_the_clues():
    def page(clue):
        rows = lambda ns: "\n".join(f"{n} {clue} (7)" for n in ns)
        return f"CRYPTIG 287Q\nACROSS\n{rows(range(1, 29, 3))}\nDOWN\n{rows(range(2, 28, 3))}\n"
    what = lambda clue: [p[0] for p in trove.puzzles(page(clue), "CRYPTIC287C")]
    assert what("Sailor returns with a strange old parrot") == ["cryptic"]
    assert what("Stoppage") == ["quick"]


def test_a_labels_wrong_number_is_the_light_that_points_back():
    def tail(**other):
        return ft.misnamed_tail("7-across", {**CLUES, **{k.replace("_", "-"): v for k, v in other.items()}}, CELLS)
    assert tail() == ("5-down", 15)
    assert tail(**{"7_across": ("(7, 12A, 15D) A message", "8,9")}) is None  # the count does not fill the lights
    assert tail(**{"4_down": ("See 7 across", None)}) is None  # two lights point back
    assert tail(**{"7_across": ("(7, 12A, 23D) A message", "8,9,2,3,3,7")}) is None  # more than a digit off


def test_a_pointer_may_bracket_its_direction():
    assert ft.POINTER.fullmatch("See 2 (down)")
    assert not ft.POINTER.fullmatch("See 2 (down) in flames")


if __name__ == "__main__":
    _calls.run(globals())
