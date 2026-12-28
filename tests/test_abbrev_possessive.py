#!/usr/bin/env python3
"""A clue prints the possessive of a stopped abbreviation or regnal number ("vet.'s", "VIII.'s"): no OCR mark."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ocr_clues

for text in ("A vet.'s idea enables one to wander from the point",
             "You may see this animal in a footer game when the ref.\u2019s not looking!",
             "Henry VIII.'s favourite fish?"):
    assert ocr_clues.suspect(text) == [], (text, ocr_clues.suspect(text))
for text in ("A wor.'s idea", "A ref.'t idea", "Henry VIIl.'s fish"):
    assert ocr_clues.suspect(text), text
print("ok")
