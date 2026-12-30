import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import file_typed_pages as typed


def test_most_readings_set_the_breathings():
    assert typed.greek_marks("σοὐστιν, hardly", ["σοὐστιν, hardly", "σὀυστιν, hardly", "σὀυστιν, hardly"]) == "σὀυστιν, hardly"


def test_a_tie_or_a_lone_reading_changes_nothing():
    assert typed.greek_marks("σοὐστιν", ["σοὐστιν", "σὀυστιν"]) == "σοὐστιν"
    assert typed.greek_marks("cafe", ["café", "café"]) == "cafe"


if __name__ == "__main__":
    _calls.run(globals())
