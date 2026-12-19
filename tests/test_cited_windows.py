"""heading_tail: a "No. N ACROSS" heading at the end of a printed line the column before it ran into; cited_headings reads its figures against the
cited number; cited_windows_stale is False for a row with no scan, one cited_titled did not look over, one already stamped CITED_WINDOWS, one with a puzzle."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import clue_text
import file_archive_org_puzzles as fa

assert clue_text.heading_tail("strip and the Gulf of Akaba. Mr. No. 9711 ,acRoSs".split()) == (7, "9711")
assert clue_text.heading_tail("Industrial Correspondent No.7826 ACROSS".split()) == (2, "7826")
assert clue_text.heading_tail("ems. He is No. 10,545 ACROSS".split()) == (3, "10545")
assert clue_text.heading_tail(["No.", "10.586", "ACR0SS"]) == (0, "10586")
assert clue_text.heading_tail("a long news line with nothing to number it ACROSS".split()) is None
assert clue_text.heading_tail("No. 7 ACROSS".split()) is None  # one figure is no number


def line(y, *words):
    x, out = 100, []
    for w in words:
        out.append((x, y, x + 12 * len(w), y + 22, w))
        x += 12 * len(w) + 14
    return out


lines = [line(100, "strip", "and", "the", "Gulf", "of", "Akaba.", "Mr.", "No.", "9711", "ACROSS"), line(100, "DOWN")]
lines[1] = [(900, 100, 960, 122, "DOWN")]
found = fa.cited_headings(lines, 9711)
assert any(kind == "across" and agrees for _, kind, agrees in found), found
assert not any(agrees for _, _, agrees in fa.cited_headings(lines, 2345))
assert not any(agrees for _, _, agrees in fa.cited_headings(lines[:1], 9711))  # no DOWN line beside it: no heading
rel = "GaleTelegraph1957UKEnglish/1957-02-06"
assert not fa.cited_windows_stale({})
assert not fa.cited_windows_stale({"edition": rel, "scan": {"puzzles": []}})
assert not fa.cited_windows_stale({"edition": rel, "scan": {fa.CITED_READ: True, fa.CITED_WINDOWS: True, "puzzles": []}})
assert not fa.cited_windows_stale({"edition": rel, "scan": {fa.CITED_READ: True, "puzzles": [{"number": 1}]}})
print("ok")
