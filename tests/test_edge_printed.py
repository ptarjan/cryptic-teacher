"""EDGE_PRINTED: a clue's asPrinted keeps only tokens its text holds, once each, through edge_extended (a cut line laid whole),
scan_queue.file_puzzle (any other rewrite) and build(); the reason's due(). No OCR: stub cached windows, temp dirs."""
import importlib.util
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import file_archive_org_puzzles as fa
import ocr_clues
import scan_queue

# ocr_clues.printed_in
assert ocr_clues.printed_in("Yet this sort of speech is cutting", ["speec", "sort"]) == ["sort"]
assert ocr_clues.printed_in("a b a", ["a", "a", "b"]) == ["a", "b"]
assert ocr_clues.printed_in("whatever", None) == [] and ocr_clues.printed_in(None, ["x"]) == []

# edge_extended carries the tokens: "tyres" laid whole drops "ty", a token the text still holds stays
with tempfile.TemporaryDirectory() as tmp:
    fa.CROPS = Path(tmp)
    (fa.CROPS / "rapid").mkdir()
    d = types.SimpleNamespace(name="ed")
    for which in fa.READERS:
        (fa.CROPS / "rapid" / f"ed_7363.{fa.reader_key(which)}.json").write_text('{"box": [0, 0, 100, 100], "words": [[0, 0, 1, 1, "x"]]}')
    fa.edge_pairs = lambda windows, short=False: [] if short else [(["for", "ty"], ["tyres", "but"])]
    clue = {"text": "May be desirable for ty", "enumeration": "4", "asPrinted": ["ty", "desirable"]}
    puzzle = {"entries": [{"number": 27, "direction": "across", "clue": dict(clue)},
                          {"number": 1, "direction": "down", "clue": {"text": "Other clue", "asPrinted": ["Other"]}}]}
    got, n = fa.edge_extended(d, {"number": 7363}, puzzle)
    first = got["entries"][0]["clue"]
    assert n == 1 and first["text"] == "May be desirable for tyres but", first
    assert first["asPrinted"] == ["desirable"], first
    assert got["entries"][1]["clue"]["asPrinted"] == ["Other"]
    fa.edge_pairs = lambda windows, short=False: [] if short else [(["for", "ty"], ["tyres"])]
    only = {"entries": [{"number": 27, "direction": "across", "clue": {"text": "Spoil for ty", "asPrinted": ["ty"]}}]}
    got, n = fa.edge_extended(d, {"number": 7363}, only)
    assert n == 1 and "asPrinted" not in got["entries"][0]["clue"], got

# file_puzzle drops a stale token, names the light, and writes the rest
puzzle = {"id": "x-1", "entries": [
    {"number": 7, "direction": "down", "clue": {"text": "A wise drinker keeps his first", "asPrinted": ["h", "wise", "wise"]}},
    {"number": 8, "direction": "down", "clue": {"text": "Everything in a small drink", "asPrinted": ["d"]}},
    {"number": 9, "direction": "down", "clue": {"text": "Fine", "asPrinted": ["Fine"]}}]}
wrote, v = [], {}
scan_queue.file_puzzle(lambda p, pz, generator: wrote.append(pz), "t", "p", puzzle, v)
by = {e["number"]: e["clue"] for e in wrote[0]["entries"]}
assert by[7]["asPrinted"] == ["wise"] and "asPrinted" not in by[8] and by[9]["asPrinted"] == ["Fine"], by
assert v["printedDropped"] == ["7-down", "8-down"], v

# the reason: a refused, unheld row read before the cutoff is due; another refusal, or a row read after, is not
spec = importlib.util.spec_from_file_location("edge_printed", ROOT / "tools/reasons/20261215_2359_edge_printed.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
fa.specific_fix_reason = lambda r: None
fa.filed_state = lambda series, number: None
msg = ("refusing to write telegraph-7437: SHAPE 1-down: clue.asPrinted ['speec'] is no token of the clue text "
       "'Yet this sort of speech is ofu cutting': it keeps the print's own spelling")
row = {"edition": "GaleTelegraph1949UKEnglish/1949-09-12", "inputs": "x", "readAt": "2026-12-15T14:19:10+00:00",
       "verdicts": [{"id": "telegraph-7437", "number": 7437, "refusedWrite": msg}]}
assert mod.due(row)
assert mod.due({**row, "verdicts": [{"id": "times-8105", "refusedWrite": "refusing to write times-8105: SCHEMA $.entries[25].clue.asPrinted: repeats an item"}]})
assert not mod.due({**row, "readAt": "2026-12-16T01:00:00+00:00"})
assert not mod.due({**row, "verdicts": [{"id": "telegraph-7437", "refusedWrite": "refusing to write telegraph-7437: DATE out of order"}]})
fa.filed_state = lambda series, number: (False, True)
assert not mod.due(row)
print("test_edge_printed: all passed")
