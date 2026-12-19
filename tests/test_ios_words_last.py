"""The IOS_WORDS_LAST reason lists 29 Independent on Sunday ids, is due for none of an empty row, and the count of words parses to the total."""
import importlib.util
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "tools"))
spec = importlib.util.spec_from_file_location("ios_words_last", root / "tools" / "reasons" / "20261219_2359_ios_words_last.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
ids = mod.ids()
assert len(ids) == 29 and all(re.fullmatch(r"indysunday-\d+", i) for i in ids), ids
assert mod.REASON.text == mod.TEXT and mod.REASON.due is mod.due
assert mod.due(None) is False and mod.due({}) is False
import file_archive_org_puzzles as fa
for printed, total in (("(12, 2 words)", "12"), ("(7, 2 words)", "7"), ("(12, 3 words)", "12")):
    assert fa.IOS_WORDS_COUNT.sub(r"(\1)", f"Clue text {printed}") == f"Clue text ({total})", printed
print("ok")
