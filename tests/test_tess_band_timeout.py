"""A Tesseract read that ran out of time is made again band by band; a band that runs out too leaves no reading kept."""
import subprocess
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ocr_clues  # noqa: E402


def timeout():
    return subprocess.TimeoutExpired(["tesseract"], 300)


def test_ordinary_read_is_raw_words(monkeypatch):
    monkeypatch.setattr(ocr_clues, "raw_words", lambda crop, which: [(1, 2, 3, 4, "a")])
    assert ocr_clues.raw_words_banded(Image.new("L", (50, 9000)), "times") == [(1, 2, 3, 4, "a")]


def test_timed_out_read_is_made_in_bands(monkeypatch):
    calls = []

    def fake(crop, which):
        calls.append(crop.size)
        if crop.height > ocr_clues.TESS_BAND_ROWS:
            raise timeout()
        return [(0, 100, 10, 120, f"w{len(calls)}"), (0, crop.height - 150, 10, crop.height - 130, "edge")]

    monkeypatch.setattr(ocr_clues, "raw_words", fake)
    words = ocr_clues.raw_words_banded(Image.new("L", (50, 7000)), "times")
    assert calls[0] == (50, 7000) and all(h <= ocr_clues.TESS_BAND_ROWS for _, h in calls[1:])
    assert len(calls) - 1 == 3 and words, calls
    ys = [w[1] for w in words]
    assert ys == sorted(ys) and all(0 <= w[1] < 7000 for w in words)


def test_band_that_times_out_raises_and_nothing_is_kept(monkeypatch, tmp_path):
    def fake(crop, which):
        raise timeout()

    monkeypatch.setattr(ocr_clues, "raw_words", fake)
    monkeypatch.setenv("CT_OCR_WORDS_CACHE", str(tmp_path))
    try:
        ocr_clues.read_words(Image.new("RGB", (60, 3000)), "times")
    except subprocess.TimeoutExpired:
        pass
    else:
        raise AssertionError("a reader that gave up must not read as empty")
    assert not list(tmp_path.rglob("*.json"))


def test_short_crop_raises_at_once(monkeypatch):
    monkeypatch.setattr(ocr_clues, "raw_words", lambda crop, which: (_ for _ in ()).throw(timeout()))
    try:
        ocr_clues.raw_words_banded(Image.new("L", (9000, 400)), "times")
    except subprocess.TimeoutExpired:
        return
    raise AssertionError
