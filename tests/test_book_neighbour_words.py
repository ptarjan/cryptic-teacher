#!/usr/bin/env python3
# A held list that ran on into the next puzzle's clue page loses no words of its own when a
# re-read drops them: they are the neighbour's.
#
#     python3 tests/test_book_neighbour_words.py
import _path  # puts tools/ on sys.path
import clues_only

failed = []


def check(name, got, want):
    if got != want:
        failed.append(f"{name}: got {got!r}, want {want!r}")


def lights(*texts):
    return [{"clue": {"text": t}} for t in texts]


held = {"id": "book-1", "clues": {"across": lights("Bankrupt collapsed suddenly", "Restless when bills unpaid"),
                                  "down": lights("Famous ship finding")}}
new = {"across": lights("Restless when bills unpaid"), "down": lights()}
neighbour = {"across": lights("Bankrupt collapsed suddenly"), "down": lights("Famous ship finding")}
check("lost without neighbour", clues_only.words_lost(held, new) > 0, True)
check("none lost with neighbour", clues_only.words_lost(held, new, [neighbour]), 0)
if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
