import sys
from pathlib import Path

import _calls

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import ocr_clues


def test_a_plural_s_after_a_blank_is_no_stray_letter():
    said = lambda text: [why for _, why in ocr_clues.strays(text)]
    assert "a stray letter" not in said("Two —— s I would possess")
    assert "a stray letter" in said("Two men s I would possess")


if __name__ == "__main__":
    _calls.run(globals())
