#!/usr/bin/env python3
"""A Tesseract read that ran out of time is made again band by band; a band that runs out too leaves no reading kept."""
import os
import subprocess
import tempfile
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import ocr_clues
from PIL import Image

ROWS = ocr_clues.TESS_BAND_ROWS


def reader(fake):
    return mock.patch.object(ocr_clues, "raw_words", fake)


def out_of_time(crop, which):
    raise subprocess.TimeoutExpired(["tesseract"], 300)


def runs_out(read):
    try:
        read()
    except subprocess.TimeoutExpired:
        return True
    return False


# A read that ends in time is raw_words' own.
with reader(lambda crop, which: [(1, 2, 3, 4, "a")]):
    assert ocr_clues.raw_words_banded(Image.new("L", (50, 9000)), "times") == [(1, 2, 3, 4, "a")]

# One that runs out is made again in bands, its words put back at their place on the crop.
calls = []


def slow_when_tall(crop, which):
    calls.append(crop.size)
    if crop.height > ROWS:
        out_of_time(crop, which)
    return [(0, 100, 10, 120, f"w{len(calls)}"), (0, crop.height - 150, 10, crop.height - 130, "edge")]


with reader(slow_when_tall):
    words = ocr_clues.raw_words_banded(Image.new("L", (50, 7000)), "times")
assert calls[0] == (50, 7000) and all(h <= ROWS for _, h in calls[1:]), calls
assert len(calls) == 4 and words, calls
ys = [w[1] for w in words]
assert ys == sorted(ys) and all(0 <= y < 7000 for y in ys), ys

# A band that runs out too says so, and no empty reading is kept; so does a crop too short to cut.
with tempfile.TemporaryDirectory() as store, reader(out_of_time), \
        mock.patch.dict(os.environ, {"CT_OCR_WORDS_CACHE": store}):
    assert runs_out(lambda: ocr_clues.read_words(Image.new("RGB", (60, 3000)), "times"))
    assert not list(Path(store).rglob("*.json"))
    assert runs_out(lambda: ocr_clues.raw_words_banded(Image.new("L", (9000, 400)), "times"))
print("ok")
