#!/usr/bin/env python3
# A book's split can move (a clue page the reader missed is found): a held puzzle keeps its
# number, a newly split puzzle takes one nothing holds.
#
#     python3 tests/test_book_numbering.py
import _path  # puts tools/ on sys.path
import acquire_book

failed = []


def check(name, got, want):
    if got != want:
        failed.append(f"{name}: got {got!r}, want {want!r}")


def clues(tag):
    return [f"{tag} clue number {i} with its own words" for i in range(8)]


A, B, C, N = clues("alpha"), clues("bravo"), clues("charlie"), clues("novel")

# A puzzle found between two held ones: the later positions move, their numbers do not.
check("moved split", acquire_book.number_puzzles({1: A, 2: N, 3: B, 4: C}, {1: A, 2: B, 3: C}),
      {1: 1, 3: 2, 4: 3, 2: 5})

# A free position keeps its number.
check("free position", acquire_book.number_puzzles({1: A, 2: N}, {1: A}), {1: 1, 2: 2})

# A held list too damaged to match is paired with the puzzle at its own position.
check("damaged held", acquire_book.number_puzzles({1: A, 2: B}, {1: ["x", "y"], 2: B}), {1: 1, 2: 2})

# A number renamed away is not free, unless the puzzle there is that puzzle printed again.
check("renamed id is taken", acquire_book.number_puzzles({1: A, 2: N}, {1: A}, taken={2}), {1: 1, 2: 3})
check("reprint keeps its position", acquire_book.number_puzzles({1: A, 2: N}, {1: A}, taken={2},
                                                                reprint=lambda position: True), {1: 1, 2: 2})

# No two puzzles share a number, whatever the read.
got = acquire_book.number_puzzles({1: N, 2: A, 3: B, 4: C, 5: clues("delta")}, {1: A, 2: B, 3: C})
check("numbers are distinct", len(set(got.values())), 5)
check("held keep theirs", [got[2], got[3], got[4]], [1, 2, 3])
if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
