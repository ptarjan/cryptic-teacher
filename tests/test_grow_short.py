"""GROW_WIDE_LEFT: a window whose print runs to its left edge is grown its own width; BASE_BOTH: the retries' allowance is fixed once, after
the page's base reads both; the reason is due only for rows whose cached windows show the cut edge."""
from unittest import mock

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons
from _check import plain as check, fails


words = [(1000, 1002, 1300, 1030, "Spirit of the age and more"), (1000, 1040, 1300, 1068, "20 Get furious because"),
         (1000, 1078, 1300, 1106, "at the bank so there")]
box = (1000, 900, 1400, 1200)
check("print at the left edge touches L", "L" in fa.window_touch(box, words))
grown, room = fa.window_grown(box, words, (3000, 3000), 1)
check("the grown box is its own width further left", box[0] - grown[0] >= box[2] - box[0])
check("the page's left edge clamps", fa.window_grown((300, 900, 700, 1200), [(300, 1002, 600, 1030, "a b c d e"), (300, 1040, 600, 1068, "f g h i j")], (3000, 3000), 1)[0][0] == 0)
check("the left edge moves no less than a number and its space", box[0] - grown[0] >= fa.window_measure(words)[2])


def order(first):
    """The page's reads and the fixing of the retries' allowance, in order: the window `first` poor, the default read after it whole."""
    ran = []

    def read(d, found, hit, solutions, vlm_for, alt, alts, lent=None, defer=False):
        ran.append(alt)
        return {"weak": alt is not None}, None
    never = {n: lambda *a, **k: False for n in ("hang_blank", "grow_blank", "quarter_plain_short", "first_clue_cut", "indy_blank_clue", "glue_suspect")}
    with mock.patch.multiple(fa, _read_page=read, base_read_done=lambda: ran.append("allowance"), furniture_runs=lambda p: None, **never), \
            mock.patch.multiple(fa.crop_window, poor=lambda v, **k: v["weak"], score=lambda v, p: (0, 0)), \
            mock.patch.object(fa.vlm, "unanswered", lambda: 0):
        fa._read_best_windows(None, {}, {}, [], vlm_for=False, first=first)
    return ran


check("one allowance for both base reads, fixed after them", order(("plain", None)) == [("plain", None), None, "allowance"])
check("and for the default read alone", order(None) == [None, "allowance"])
reason = fix_reasons.registered()["20261231_2359_grow_short"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
check("a row with no cached reading is not due", not fa.grow_short_due(
    {"edition": "GaleSundayTimes1951UKEnglish/1951-01-14", "verdicts": [{"number": 1, "blank": {"1-down": "no reading laid a clue on it"}}]}))
raise SystemExit(1 if fails else 0)
