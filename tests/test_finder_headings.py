"""FINDER_HEADINGS: the close-ups' line finders walk a four-column page as printed yet give each line the list the reading order gives it
(headings across the first two columns, or none); a page read in print order is left as it is; the reread reason's due. On typed lines
(plain script)."""
import importlib.util
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import ocr_retry

assert _path.__file__


def line(y, text, x=0):
    return (y, y + 18, x, x + 200, text)


def found(cols, lid):
    return [ln[4] for ln in ocr_retry.clue_lines({"ch": cols}, lid)[0]]


GAP = 40
col0 = [line(0, "ACROSS"), line(20, "5 Aaa bbb (4)."), line(40, "10 Ccc ddd (4)."), line(60, "22 Eee fff (4)."), line(80 + GAP, "DOWN"),
        line(100 + GAP, "1 Ggg hhh (4)."), line(120 + GAP, "2 Iii jjj (4)."), line(140 + GAP, "3 Kkk lll (4).")]
col1 = [line(20, "23 Mmm nnn (4).", 300), line(40, "25 Ooo ppp (4).", 300), line(60, "36 Qqq rrr (4).", 300),
        line(100 + GAP, "6 Sss ttt (4).", 300), line(120 + GAP, "7 Uuu vvv (4).", 300)]
col2 = [line(20, "12 Www xxx (4).", 600), line(40, "13 Yyy zzz (4).", 600)]
col3 = [line(20, "26 Abc def (4).", 900), line(40, "28 Ghi jkl (4).", 900)]
lengths = {f"{n}-across": 4 for n in (5, 10, 22, 23, 25, 36)} | {f"{n}-down": 4 for n in (1, 2, 3, 6, 7, 12, 13, 26, 28)}

# the DOWN heading in the first column: the second column's lines over its height are ACROSS
page = [col0, col1, col2, col3]
assert not found(page, "23-across") and not fa.band_readers({"ch": page}, "23-across", lengths)
got = fa.finder_columns(page)
assert found(got, "23-across") == ["23 Mmm nnn (4)."] and fa.band_readers({"ch": got}, "23-across", lengths)
assert found(got, "25-across") == ["25 Ooo ppp (4)."] and fa.band_readers({"ch": got}, "25-across", lengths)
assert found(got, "10-across") == ["10 Ccc ddd (4)."] and found(got, "2-down") == ["2 Iii jjj (4)."]
assert found(got, "12-down") == ["12 Www xxx (4)."]
# the printed columns are kept: every line stays in its own column, only heading lines are added
assert len(got) == 4 and all([ln for ln in new if ln in old] == old for new, old in zip(got, page))
assert all(ln[4] in ("ACROSS", "DOWN") for new, old in zip(got, page) for ln in new if ln not in old)

# no heading at all
headless = [[ln for ln in col0 if ln[4] not in ("ACROSS", "DOWN")], col1, col2, col3]
assert not found(headless, "10-across")
got = fa.finder_columns(headless)
assert found(got, "10-across") == ["10 Ccc ddd (4)."] and found(got, "25-across") == ["25 Ooo ppp (4)."]
assert found(got, "2-down") == ["2 Iii jjj (4)."]

# a page read in the print's own order is left as it is
plain = [col0, col1[3:], col2, col3]
assert fa.finder_columns(plain) is plain
assert fa.finder_columns(plain[:3]) == plain[:3]

# the reread reason
spec = importlib.util.spec_from_file_location(
    "fh", Path(__file__).resolve().parent.parent / "tools" / "reasons" / "20261231_2359_zzzzzzzzzzzzzzzz_finder_headings.py")
fh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fh)
verdict = {"number": 1, "unfiled": {"path": "x"}, "window": "titlequarters", "blank": {"3-down": "no reading laid a clue on it"},
           "lostWhy": {"3-down": {"close-up": "no reader line"}}}
assert fa.finder_blind({"verdicts": [verdict]})
assert fa.finder_blind({"verdicts": [{**verdict, "lostWhy": {"3-down": {"close-up": "page not asked: no band for this light"}}}]})
assert not fa.finder_blind({"verdicts": [{**verdict, "window": "halves"}]})
assert not fa.finder_blind({"verdicts": [{**verdict, "unfiled": None}]})
assert not fa.finder_blind({"verdicts": [{**verdict, "lostWhy": {"3-down": {"close-up": "reply refused: x"}}}]})
assert not fa.finder_blind({"verdicts": [{**verdict, "blank": {f"{n}-down": "x" for n in range(1, 5)}}]})
row = {"edition": "GaleTelegraph1933UKEnglish/1900-01-01", "inputs": {}, "readAt": "2027-01-01T00:00:00+00:00", "verdicts": [verdict]}
assert not fh.due(row)  # read since the fix
assert not fh.due({"edition": "x"})
print("ok")
