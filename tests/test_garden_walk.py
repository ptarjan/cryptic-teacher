#!/usr/bin/env python3
"""A queen's walk and her dog's round a garden (garden_walk): the answers of each list, one after another, are the letters of one closed walk beside
trees that hold no letter. The garden is one of six by six with four trees, its two walks and its letters made up."""
import sys

import _path  # puts tools/ on sys.path
import garden_walk
import open_grid
from _check import want_got_args as check, fails

SAID = ("A queen who always moves vertically or horizontally, takes a walk in her garden accompanied by her dog, each visiting each available square once only, "
        "consecutively spelling out the answers to their respective clues, starting at 1:1 and finishing one move from their starts. The dog, dashing about like a "
        "joyful knight, thoroughly examines each of the four trees before moving on to the next, a plan of his outing giving 180 degrees symmetry to the halves of "
        "the grid. A plan of the queen's walk would have mirror symmetry.")


def pairs(text):
    """The squares written as two digits each."""
    return [(int(text[k]), int(text[k + 1])) for k in range(0, len(text), 2)]


QUEEN = pairs("0001021213030405152524232221313233343545555453434252515040302010")
DOG = pairs("0021021022305132405231504254354355345345332504231503240513012012")
TREES = {(x, y) for x in (1, 4) for y in (1, 4)}
LETTERS = dict(zip(QUEEN, "THEROSEGARDENWALKSBYAQUIETPONDIN"))     # made up, as the two walks are
LENGTHS = 7, 6, 11, 8


def page():
    """The solved page of the small garden."""
    lists = []
    for name, walk, label in (("Queen", QUEEN, "{}:"), ("Dog", DOG, ":{}")):
        step = 0
        for k, length in enumerate(LENGTHS, 1):
            run = walk[step:step + length]
            lists.append(({"heading": name} if k == 1 else {}) | {
                "label": label.format(k), "clue": {"text": "Made up", "enumeration": str(length)},
                "solution": "".join(LETTERS[sq] for sq in run), "path": " ".join(f"{x},{y}" for x, y in run)})
            step += length
    marked = [{"x": x, "y": y, "text": "\u273f"} for x, y in sorted(TREES)] + [{"x": 0, "y": 0, "text": "1:1"}]
    for k in (2, 3, 4):
        x, y = DOG[sum(LENGTHS[:k - 1])]
        marked.append({"x": x, "y": y, "text": f":{k}"})
    entries = []
    for y in range(6):
        row = [LETTERS.get((x, y), "") for x in range(6)]
        entries.append({"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 6, "clue": {"lines": []}, "solution": "".join(row)}
                       | ({"split": "/".join(row)} if "" in row else {}))
    return {"id": "listener-1", "number": 1, "preamble": SAID, "preambleGrants": [], "looseClues": True, "lightPaths": "line", "openGrid": {"ownNames": True},
            "squareLabels": [[""] * 6 for _ in range(6)], "dimensions": {"cols": 6, "rows": 6}, "marked": marked, "entries": entries, "offGrid": lists,
            "fullSquares": [{"x": x, "y": y, "empty": True} for y, x in sorted((y, x) for x, y in TREES)]}


def lay(letters=LETTERS, **other):
    """garden_walk.lay() of the page with its answers, those of `other` ("_3": ANSWER) in place of its own."""
    told = {f"{k}-offgrid": item["solution"] for k, item in enumerate(page()["offGrid"], 1)}
    return garden_walk.lay(page(), letters, told | {f"{name[1:]}-offgrid": said for name, said in other.items()})


def refused(change):
    """Whether the solved page is refused once `change` has been made to it."""
    spoilt = page()
    change(spoilt)
    return bool(open_grid.faults(spoilt))


def moved(item, k):
    """A change that moves step `k` of line `item` to another square."""
    def change(puzzle):
        path = puzzle["offGrid"][item]["path"].split()
        x, y = map(int, path[k].split(","))
        path[k] = f"{(x + 2) % 6},{(y + 1) % 6}"
        puzzle["offGrid"][item]["path"] = " ".join(path)
    return change


def altered(item, k):
    """A change that writes X for letter `k` of line `item`."""
    def change(puzzle):
        line = puzzle["offGrid"][item]
        line["solution"] = line["solution"][:k] + "X" + line["solution"][k + 1:]
    return change


def other_square(puzzle):
    """The dog's last number printed one square along."""
    puzzle["marked"][-1]["x"] = (puzzle["marked"][-1]["x"] + 1) % 6


own = {f"{k}-offgrid": item["path"] for k, item in enumerate(page()["offGrid"], 1)}
steps = [(item, k) for item in range(8) for k in range(LENGTHS[item % 4])]
check("the preamble switches the form on", garden_walk.stated(page()), True)
check("a page that says nothing of a dog has no garden", garden_walk.stated(page() | {"preamble": "A queen takes a walk."}), False)
check("the solved page is accepted", open_grid.faults(page()), [])
check("the answers give back both walks", lay(), (own, None))
check("one altered letter of the grid is refused", lay(LETTERS | {(2, 3): "X"})[0], None)
check("one altered letter of an answer is refused", lay(_6="X" + page()["offGrid"][5]["solution"][1:])[0], None)
check("a letter in a tree is refused", lay(LETTERS | {(1, 1): "X"}), (None, "row 2 column 2 is a tree, and holds a letter"))
check("a square without a letter is refused", lay({sq: ch for sq, ch in LETTERS.items() if sq != (2, 3)}), (None, "row 4 column 3 holds no letter, and is no tree"))
check("an answer one letter short is refused", lay(_1=page()["offGrid"][0]["solution"][1:]), (None, "the answers of the Queen have 31 letters, and the grid 32 squares"))
check("every moved step is refused", [at for at in steps if not refused(moved(*at))], [])
check("every altered letter of a line is refused", [at for at in steps if not refused(altered(*at))], [])
for words in ("always moves vertically or horizontally", "each visiting each available square once only", "finishing one move from their starts",
              "180 degrees symmetry", "mirror symmetry"):
    check(f"a preamble without {words!r} is refused", refused(lambda puzzle, words=words: puzzle.update(preamble=SAID.replace(words, ""))), True)
check("a tree too few is refused", refused(lambda puzzle: puzzle["marked"].pop(0)), True)
check("a dog's number on another square is refused", refused(other_square), True)
sys.exit(1 if fails else 0)
