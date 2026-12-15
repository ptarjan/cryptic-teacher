"""NAMED_DAY: heading_names_day proves a caption heading ("Yesterday's solution") belongs to the puzzle filed for the day it names
(plain script, no pytest)."""
import datetime
import json
import tempfile
from pathlib import Path

import _path
import file_archive_org_puzzles as fa

assert _path.__file__
D = datetime.date
fri, sat = D(1993, 7, 9), D(1993, 7, 10)  # a Friday and the Saturday after
# the day a caption names, as clean and as the readers garble it
assert fa.caption_day("Yesterday's Solution", sat) == fri
assert fa.caption_day("Yestarday's solutlon", sat) == fri
assert fa.caption_day("Yesterday'sSolution", sat) == fri
assert fa.caption_day("Drink producing cry of Tuesday's Solution", D(1994, 9, 28)) == D(1994, 9, 27)
assert fa.caption_day("Friday's Solution", sat) == fri
assert fa.caption_day("Last Saturday's solution", sat) == D(1993, 7, 3)
assert fa.caption_day("Last Seturday's solution", sat) == D(1993, 7, 3)
# no caption, a winners heading, a number heading and a plural (the Concise's) name no day
for text in ("Solution to Puzzle No. 954", "Solution COMPETITION", "Yesterday's solutions and winners", "24 Starte with a cocktail (5)", ""):
    assert fa.caption_day(text, sat) is None, text
# a read two days' captions fit alike names none (Tuesday / Thursday torn)
assert fa.caption_day("Tuhsday's Solution", D(1994, 9, 30)) is None

with tempfile.TemporaryDirectory() as tmp:
    crops = Path(tmp)
    (crops / "titles").mkdir()
    edition = Path("/x/GaleIndependent1993UKEnglish/1993-07-10")
    box = [673, 4543, 860, 4574]

    def page(reader, text, tail=".gf"):
        words = [[673, 4543, 860, 4574, text], [100, 100, 200, 130, "unrelated"]]
        (crops / "titles" / f"GaleIndependent1993UKEnglish_1993-07-10_0_page.{fa.reader_key(reader)}{tail}.json").write_text(
            json.dumps({"words": words}))

    held = fa.Held({2096: fri, 2097: D(1993, 7, 8), 2090: D(1993, 7, 1), 2091: D(1993, 7, 1)})
    saved = fa.CROPS, fa.held_dates
    fa.CROPS, fa.held_dates = crops, lambda series: held
    try:
        sol = {"dir": edition, "number": 2096, "leaf": 0, "box": box}
        assert not fa.heading_names_day(sol)  # no page read cached
        page("ch", "Yesterday's Solution")
        assert fa.heading_names_day(sol)  # the puzzle dated the day before
        assert not fa.heading_names_day({**sol, "number": 2097})  # the day before that
        assert not fa.heading_names_day({**sol, "number": 2095})  # not dated
        page("en5", "Last Saturday's solution")
        assert not fa.heading_names_day(sol)  # a reader that makes out another day's caption forbids it
        page("en5", "Yesterday's solution")
        assert fa.heading_names_day(sol) and fa.heading_pairs(sol)
        # two puzzles filed for the one day prove nothing
        held2 = fa.Held({2096: fri, 2099: fri})
        fa.held_dates = lambda series: held2
        assert not fa.heading_names_day(sol)
    finally:
        fa.CROPS, fa.held_dates = saved
print("ok")
