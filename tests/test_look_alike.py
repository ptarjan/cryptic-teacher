"""LOOK_ALIKE: a non-word one look-alike swap from a word is not the print's own on OCR agreement alone
(ocr_clues.ocr_alone, printed_alike's `seen`): the vision model's reading must spell it too."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ocr_clues as o

for word, right in (("animesity", "animosity"), ("suecinctly", "succinctly"), ("eentre", "centre"),
                    ("censervative", "conservative"), ("sueceed", "succeed"), ("charnber", "chamber"),
                    ("19th-eentury", "century")):
    assert right in o.look_alikes(word), word
    assert o.ocr_alone(word), word
    assert o.ocr_alone(word, [f"a {right} clue"]), word

# A word the model spells letter for letter stands; a word no swap makes a known one needs no model.
assert not o.ocr_alone("darkie", ["The apartment that upsets a darkie (4)"])
assert not o.look_alikes("ignis")

SLIP = "Visit Jordan, avoiding eentre, all of us"
assert o.printed_alike(SLIP, [SLIP, SLIP, SLIP], every=True, seen=[]) == []
assert o.printed_alike(SLIP, [SLIP, SLIP], seen=[SLIP.replace("eentre", "centre")]) == []
assert o.printed_alike(SLIP, [SLIP, SLIP], seen=[SLIP]) == ["eentre,"]
# The Listener's vote has no model to ask: judged on its readings, as before.
assert o.printed_alike(SLIP, [SLIP, SLIP]) == ["eentre,"]
