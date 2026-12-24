"""An unnumbered prize box is numbered by date only when nine days before the page is a Saturday; otherwise by its printed number,
read from the heading over it (cited_prize_heading), or not at all."""
import datetime, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import file_archive_org_puzzles as fa

fri, mon = datetime.date(1935, 5, 24), datetime.date(1935, 5, 27)
assert not fa.cited_prize_dated(fri)  # nine days before is a Wednesday
assert fa.cited_prize_dated(mon)
fa.cited_neighbours = lambda d, day, paper: [(day - datetime.timedelta(days=9), 2994)]
assert fa.cited_evidence_number(None, fri, None, 3002, True) is None
assert fa.cited_evidence_number(None, mon, None, 3000, True) == 2994


def line(y, *words):
    x, out = 100, []
    for w in words:
        out.append((x, y, x + 8 * len(w), y + 16, w))
        x += 8 * len(w) + 8
    return out


grid = (100, 400, 400, 700)
words = line(100, "Prize", "Competition", "No.", "2,997") + line(200, "Mr.", "J.", "Smith,") + line(370, "SOLUTION", "OF", "PRIZE", "PUZZLE")
head = fa.cited_prize_heading(words, grid)
assert head == "Prize Competition No. 2,997", head
assert fa.cited_prize_heading(words[4:], grid) == ""
assert fa.cited_heading_number(["SOLUTION OF PRIZE PUZZLE", head], None, 3002, printed_only=True) == 2997
assert fa.cited_heading_number(["SOLUTION OF PRIZE PUZZLE"], 2994, 3002, printed_only=True) is None
print("ok")
