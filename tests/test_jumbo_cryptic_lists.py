"""LIST_FIX of tools/gale_jumbo_read.py: a direction's lines cut at the clue numbers' restarts, the Concise's runs left out
(plain script, no OCR, pure functions on lines). The lines are those of timesjumbo-378's page block, whose DOWN section ran on
from the cryptic's 64 clues into the Concise's across (1-70) and down (1-70) lists with no heading between."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_jumbo_read as gj

CRYPTIC = "Presentable girl going to clubs picked up and assaulted"
CONCISE = "Dusk drink"


def lines(first, last, text, y=0):
    return [(y + i * 40, y + i * 40 + 30, 50, 500, f"{n} {text} ({n % 9 + 3})") for i, n in enumerate(range(first, last + 1))]


cryptic_down = lines(2, 64, CRYPTIC)
concise_across = lines(1, 70, CONCISE, 5000)
concise_down = lines(1, 70, CONCISE, 9000)
section = cryptic_down + concise_across + concise_down

runs = gj.list_runs(section)
assert [len(r) for r in runs] == [63, 70, 70], [len(r) for r in runs]
assert gj.run_words(runs[0]) > 7 > 2 >= gj.run_words(runs[1])  # counts and clue numbers are no words
assert gj.cryptic_lines(section) == cryptic_down
# the Concise's run first on the page (a title-less cut taking the nearest heading pair): the cryptic's is the one kept
assert gj.cryptic_lines(concise_across + cryptic_down) == cryptic_down
# one run, or two runs of alike length, are left as read (a list's own two halves, a page with two cryptic lists)
assert gj.cryptic_lines(cryptic_down) == cryptic_down
two = lines(1, 30, CRYPTIC) + lines(1, 30, CRYPTIC + " again", 5000)
assert gj.cryptic_lines(two) == two
# one misread number ("11" read "1") is no restart: the number after it goes on from 11, not from 1
broken = lines(1, 10, CRYPTIC) + [(500, 530, 50, 500, f"1 {CRYPTIC} (6)")] + lines(12, 40, CRYPTIC, 600)
assert len(gj.list_runs(broken)) == 1
# continuation lines (no number) stay with their run
wrapped = [*lines(1, 20, CRYPTIC), (900, 930, 50, 500, "over the top (7)"), *lines(1, 20, CONCISE, 5000)]
assert gj.cryptic_lines(wrapped) == wrapped[:21]

# the wrapper: page_columns' result cut per direction, once however often it is wrapped
page = lambda words: [lines(1, 30, CRYPTIC), section]
wrapped_cols = gj.cryptic_columns(page)
assert gj.cryptic_columns(wrapped_cols) is wrapped_cols
got = wrapped_cols(None)
assert [len(g) for g in got] == [30, 63]
assert gj.cryptic_columns(lambda words: None)(None) is None

# the stamp: a listed page or one with clues outnumbering its lights is due until it carries listFix, and a read page is not
assert gj.list_due({"file": "x.pdf", "lights": 60, "clues": 86, "version": gj.VERSION})
assert not gj.list_due({"file": "x.pdf", "lights": 60, "clues": 61, "version": gj.VERSION})
assert not gj.list_due({"file": "x.pdf", "lights": 60, "clues": 86, "listFix": gj.LIST_FIX, "version": gj.VERSION})
assert gj.list_due({"file": "GALE_IF0501469026.pdf", "lights": 76, "clues": 70, "maskFix": 1, "version": gj.VERSION})
assert not gj.read_done({"file": "GALE_IF0501469026.pdf", "lights": 76, "clues": 70, "maskFix": 1, "version": gj.VERSION})


# a reread REPLACES the held clues of a partial mix (no run of ten): other_clue, not "already held"
def entry(n, way, text):
    return {"number": n, "direction": way, "length": 7, "clue": {"text": text, "enumeration": "7"},
            "annotationWithheld": {"why": "misplaced clue"}}


def puzzle(downs):
    return {"entries": [entry(i + 1, "down", t) for i, t in enumerate(downs)]}


LONG = ["Presentable girl going to clubs picked up and assaulted", "Ten depending on a wall for bottle green",
        "Observe a make out"]
SHORT = ["Dusk drink", "Laundry maid", "Peru mountains", "Of the moon", "Quick look"]
held = puzzle([LONG[0], LONG[2]] + SHORT)
fresh = puzzle([LONG[0], LONG[2] + "s"] + [LONG[1]] * 5)
assert not gj.concise_run(held)
fixed = gj.held_replaced(held, fresh)
assert fixed == {f"{n}-down": LONG[1] for n in range(3, 8)}, fixed  # the same clue read differently (alike) stays
assert "annotationWithheld" not in held["entries"][2] and "annotationWithheld" in held["entries"][0]
# one clue apart is no Concise list: it stays (a misread, or a clue corrected by hand)
assert gj.held_replaced(puzzle([LONG[0], SHORT[0]]), puzzle([LONG[0], LONG[1]])) == {}
# a held file on other lights is left alone
assert gj.held_replaced(puzzle(["a b c d e f", "x"]), puzzle(["a b c d e f g h"])) == {}
print("ok")
