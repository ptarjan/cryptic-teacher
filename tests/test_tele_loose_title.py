"""TELE_LOOSE_TITLE: tele_loose_heading reads a torn solution heading's number; the reason is registered."""
import os, sys
os.environ.setdefault("HOME", "/tmp")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa


def line(*texts):
    return [(10 * i, 0, 10 * i + 9, 5, t) for i, t in enumerate(texts)]


assert fa.tele_loose_heading(line("Solution", "NO.13.715")) == 13715
assert fa.tele_loose_heading(line("1A", "parent", "Solution", "NO.13.721", "Botswana")) == 13721
assert fa.tele_loose_heading(line("SOLTONNO.18,115")) == 18115
assert fa.tele_loose_heading(line("SOLUTTON", "No,", "16,453")) == 16453
assert fa.tele_loose_heading(line("Sunday", "No.", "13,715")) is None
assert fa.tele_loose_heading(line("Quick", "Solution", "Rush", "motel")) is None
import fix_reasons
reason = fix_reasons.registered()["20261208_2359_tele_loose_title"]
assert not reason.due({"edition": "GaleTimes1971UKEnglish/1971-10-27", "inputs": "x"})
print("ok")
