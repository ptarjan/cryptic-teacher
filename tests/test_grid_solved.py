"""GRID_SOLVED: a clue list that lost a number has it placed as a light of unknown length; a unique grid stands (plain script)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_trove_puzzles as ftp


def clue(n, enum):
    return {"tokens": [{n}], "text": "x", "enums": {enum} if enum else set(), "see": None}


parsed = {"across": [clue(1, "5"), clue(4, "3")], "down": [clue(1, "5"), clue(3, "3")]}
assert ftp.lost_numbers(parsed) == [2], ftp.lost_numbers(parsed)
more = ftp.with_lights(parsed, 2, ("across", "down"))
assert [next(iter(c["tokens"][0])) for c in more["across"]] == [1, 2, 4]
assert [next(iter(c["tokens"][0])) for c in more["down"]] == [1, 2, 3]
assert len(parsed["across"]) == 2, "parsed is not changed"
assert ftp.lost_lights({"across": [], "down": []}, [15]) is None
print("ok")
