"""TWO_PLACED_FLAGGED (tools/reasons/20261231_2359_two_placed_flagged.py): a blank a close-up may vouch for (a lost light, a capital inside a
word, a letter lost from a name) on a page whose two readers' cached words hold the light's lines at one place, to a count that fills it, in
the same words, is due; other flags, other words, one reader, or a count that does not fit are not."""
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "tools"))
sys.path.insert(0, os.path.join(here, "..", "tools", "reasons"))
import file_archive_org_puzzles as fa

reasons = Path(here, "..", "tools", "reasons")


def load(name):
    spec = importlib.util.spec_from_file_location("t_" + name, reasons / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


flagged = load("20261231_2359_two_placed_flagged")
placed = flagged.placed()
band = placed.band_ask()

# the flags a close-up may stand against, and those it may not
assert flagged.askable(fa, "no reading laid a clue on it")
assert flagged.askable(fa, "'PhD,': a capital inside a word")
assert flagged.askable(fa, "'Esq.': a letter lost from a name")
assert flagged.askable(fa, "'IQ=150': a digit inside a word")
assert not flagged.askable(fa, "'Upcountry(?)in': a stray mark inside a word")
assert not flagged.askable(fa, "the same clue as 13-across")


def words(text, y=40):
    return {"words": [[0, 0, 300, 20, "DOWN"], [0, y, 300, y + 20, text]], "more": []}


with tempfile.TemporaryDirectory() as tmp:
    saved = fa.CROPS
    fa.CROPS = Path(tmp)
    try:
        (Path(tmp) / "rapid").mkdir()

        def put(ch, en5, number=7):
            for which, text in (("ch", ch), ("en5", en5)):
                file = Path(tmp) / "rapid" / f"2000-01-01_{number}.{fa.reader_key(which)}.json"
                file.unlink(missing_ok=True)  # None is a reader with no words, not the last case's
                if text is not None:
                    file.write_text(json.dumps(words(text)))

        def held(same=True):
            return placed.held("Item/2000-01-01", 7, 6, "down", 5, band, fa, same=same)

        put("6 Small bird seen on river bank (5)", "6 Small bird seen on river bank. (5)")
        assert held() and held(same=False)
        put("6 Small bird seen on river bank (5)", "6 Smell bird seen on river bank (5)")  # two readings: same place, other words
        assert held(same=False) and not held()
        put("6 Small bird seen on river bank (5)", None)  # one reader alone
        assert not held(same=False)
        put("6 Small bird (5)", "6 Small bird (4)")  # a count that does not fit one of them
        assert not held(same=False)
        put("6 Sob (5)", "6 Sob (5)")  # a clue is two words of two letters or more
        assert not held()
    finally:
        fa.CROPS = saved
print("ok")
