"""FT_PARSE_STALE reason's due() (plain script, no pytest)."""
import importlib.util
import os

import _path  # puts tools/ on sys.path

spec = importlib.util.spec_from_file_location(
    "ft_parse_stale", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261130_2359_ft_parse_stale.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
msg = "across clues do not parse: cannot find a clue number at: 'and26 13 Hypnotises'"
row = {"edition": "GaleFT2008UKEnglish/2008-11-12", "inputs": "x", "readAt": "2026-11-15T15:20:27+00:00",
       "verdicts": [{"number": 12923, "refused": "no reading parses", "unparsed": {"ch": msg, "vlm": msg}}]}
assert mod.due(row)
# read after the push (placeholder cutoff): not due
assert not mod.due({**row, "readAt": "2999-01-01T00:00:00+00:00"})
# one reader parsed otherwise / another refusal shape: not this reason's
other = {**row, "verdicts": [{"number": 12923, "refused": "no reading parses",
                              "unparsed": {"ch": msg, "vlm": "no ACROSS and DOWN lists under the grid"}}]}
assert not mod.due(other)
assert not mod.due({**row, "edition": "GaleTimes1990UKEnglish/1990-01-01"})
print("ok")
