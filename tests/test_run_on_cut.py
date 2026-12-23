"""A clue that runs on into the next light's own clue keeps its own words (file_archive_org_puzzles.run_on_heads)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import file_archive_org_puzzles as fa  # noqa: E402


def test_next_clue_cut_off_with_its_misread_number():
    texts = {"7-down": "Often seen in the courts of law. S. This doesn't sound suitable for kennels.",
             "8-down": "This doesn't sound suitable for kennels."}
    assert fa.run_on_heads(texts) == {"7-down": "Often seen in the courts of law."}


def test_next_clue_cut_off_with_no_number_left():
    texts = {"3-down": "Weapon to rob. Swore in less good form.", "4-down": "Swore in less good form."}
    assert fa.run_on_heads(texts) == {"3-down": "Weapon to rob."}


def test_a_later_clue_than_the_next_is_left():
    texts = {"12-down": "Give Jack half a bottle. 5. Goods on it may not always meet with it.",
             "13-down": "Another clue altogether.", "14-down": "Goods on it may not always meet with it."}
    assert fa.run_on_heads(texts) == {}


def test_one_clue_on_two_lights_is_left():
    texts = {"9-across": "The old drummer looks black about the drill.",
             "10-across": "The old drummer looks black about the drill."}
    assert fa.run_on_heads(texts) == {}
