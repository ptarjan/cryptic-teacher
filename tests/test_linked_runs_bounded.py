"""linked_runs settles in clues x lights steps (memoised), however many numberless clues and free lights there are."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import file_archive_org_puzzles as fa


def main():
    n = 40
    lights = {(i, "across"): [0] * 3 for i in range(1, 2 * n + 1)}
    clues = [{"enums": ["(3)", "(6)"]} for _ in range(n)]
    fa.linked_runs(clues, [list(range(1, 2 * n + 1))], lights, "across")  # many ways: must return, not run for ever
    lights = {(i, "across"): [0] * 3 for i in range(1, 5)}
    assert fa.linked_runs([{"enums": ["(6)"]}, {"enums": ["(3)"]}, {"enums": ["(3)"]}], [[1, 2, 3, 4]], lights, "across") \
        == [[1, 2], [3], [4]]
    print("ok")


main()
