#!/usr/bin/env python3
# Does tools/clue_direction.py tell a down's wordplay from an across's?
#
#     python3 tests/test_clue_direction.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import clue_direction as cd

GIVES = {"drink": {"LAGER", "TEA"}, "gold": {"AU", "OR"}, "ship": {"SS"}, "prime minister": {"PM"}}


def test_reversals():
    got = lambda clue, answer: cd.features(clue, answer, GIVES, {"up"}, set())
    assert got("Drink knocked up, fit for a king", "REGAL") == {"R:up:F", "Q:up:5r"}
    # Two letters of it backwards, beside "up"; and with nothing backwards.
    assert got("Prime minister up for a job", "EMPLOY") == {"R:up:2", "Q:up:2r"}
    assert got("Give up gold for flower", "TULIP") == {"R:up:0", "Q:up:0r"}
    assert got("Gold up in colour", "ORANGE") == {"R:up:0", "Q:up:0f"}
    # The clue's own letters, backwards.
    assert "R:up:F" in got("Part up, right?", "TRAP")
    assert got("Drink knocked back", "REGAL") == set()


def test_charades():
    got = lambda clue, answer: cd.features(clue, answer, GIVES, set(), {"on"})
    assert got("Gold on ship from down under", "AUSSIE") == {"C:on:LR:4"}
    assert got("Ship on gold from down under", "AUSSIE") == {"C:on:RL:4"}
    assert got("Gold on Sunday", "AUSSIE") == set()


def test_down():
    up, back = (cd.down(f"Drink knocked {w}, fit for a king", "REGAL", GIVES) for w in ("up", "back"))
    assert up > 1 > -1 > back, (up, back)
    assert cd.down("Fit for a king", "REGAL", GIVES) == 0
    fill = {(1, "across"): 0, (2, "down"): 1, (3, "down"): 2}
    assert cd.score(fill, [9.0, 2.0, -0.5]) == 1.5


def test_table():
    wordplay = {"op": "charade", "parts": [
        {"words": "Prime Minister", "gives": "P-M"},
        {"op": "reversal", "indicators": [{"text": "up"}], "parts": [{"words": "that woman's", "gives": "HER"}]},
        {"words": "routine"}, {"words": "one two three four five", "gives": "X"}]}
    assert cd.table([wordplay, []]) == {"prime minister": {"PM"}, "that woman's": {"HER"}}


if __name__ == "__main__":
    for name, test in sorted(globals().items()):
        if name.startswith("test_"):
            test()
    print("ok")
