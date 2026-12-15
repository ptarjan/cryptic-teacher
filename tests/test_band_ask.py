"""BAND_ASK: garbled_lines reads the band of a light no reading laid a clue on when a reader holds its own lines tiled between its
neighbours' (fa.band_readers / fa.tiled), and takes the reread only when it equals an OCR reader's words (garbled_accept exact)."""
import importlib.util
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "tools"))
import file_archive_org_puzzles as fa

LOST = "no reading laid a clue on it"
lengths = {"5-down": 3, "6-down": 5, "7-down": 4}
col = [(0, 20, 0, 300, "DOWN"), (24, 44, 0, 300, "5 Earlier clue (3)"), (48, 68, 0, 300, "6 Small bird seen on river bank (5)"),
       (72, 92, 0, 300, "7 Next clue here (4)")]
cols = {"ch": [col], "en5": [col]}
# the lines between the neighbours' lines are the band
assert sorted(fa.band_readers(cols, "6-down", lengths)) == ["ch", "en5"]
# a line standing between (the clue's tail, a neighbour's words), or no neighbour's lines, is no band
gap = [col[0], col[1], (48, 68, 0, 300, "stray words"), (72, 92, 0, 300, "6 Small bird seen on river bank (5)"), (96, 116, 0, 300, "7 Next clue here (4)")]
assert fa.band_readers({"ch": [gap]}, "6-down", lengths) == {}
assert fa.band_readers({"ch": [[col[0], col[2], col[3]]]}, "6-down", lengths) == {}
# the ACROSS list's line is not the DOWN clue's
assert fa.band_readers({"ch": [[(0, 20, 0, 300, "ACROSS")] + col[1:]]}, "6-down", lengths) == {}
# a page whose blank has no band is not asked, whatever the other blanks hold
laid, blank, got = fa.garbled_lines(None, {"ch": [[col[0], col[2], col[3]]]}, {}, {"6-down": LOST}, lengths, {}, ask=False)
assert blank == {"6-down": LOST} and not got
# the reread and an OCR reader are the two readers: a word they differ on is refused (exact), a word-for-word reread is not turned away by it
readers = ["6 Small bird seen on river bunk (5)"]
assert fa.garbled_accept("6 Small bird seen on river bank (5)", "6-down", 5, (), readers[0], readers, None, True) is None
assert fa.garbled_accept("6 Large bird seen on river bank (5)", "6-down", 5, (), "6 Small bird seen on river bank (5)",
                         ["6 Small bird seen on river bank (5)"], None, True) is None
spec = importlib.util.spec_from_file_location("band_ask", os.path.join(here, "..", "tools", "reasons", "20261231_2359_band_ask.py"))
reason = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reason)
words = [(100, 100, 300, 120, "DOWN"), (100, 130, 300, 150, "6 Small bird (5)"), (400, 100, 600, 120, "ACROSS"), (400, 130, 600, 150, "6 Other clue (4)")]
assert reason.has_line(words, 6, "down") and reason.has_line(words, 6, "across") and not reason.has_line(words, 7, "down")
assert reason.way_of(words, words[3]) == "across"
assert reason.due({}) is False
print("ok")
