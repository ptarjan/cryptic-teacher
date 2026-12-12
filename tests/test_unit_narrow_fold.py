"""A unit's ledger reads: ledger_row finds an edition's last row without folding the ledger, the narrow fold keeps only UNIT_ROW_FIELDS,
and dir_cache.appended folds in chunks to the same acc as one read."""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import dir_cache
import file_archive_org_puzzles as fa

tmp = Path(tempfile.mkdtemp())
rows = [{"edition": "A/1", "scan": {"puzzles": [1]}, "scanKey": "k1", "verdicts": [{"n": 1}]},
        {"edition": "B/2", "scan": {"puzzles": []}, "scanKey": "k1", "verdicts": [{"n": 2}], "hash": "h"},
        {"edition": "A/1", "scan": {"puzzles": [2]}, "scanKey": "k2", "verdicts": [{"n": 3}], "solOnly": {"v": 1}}]
ledger = tmp / "filed.jsonl"
ledger.write_text("".join(json.dumps(r) + "\n" for r in rows) + '{"edition": "C/3", "scan": {}')  # a torn last line is no row
assert fa.ledger_row(ledger, "A/1") == rows[2]
assert fa.ledger_row(ledger, "B/2")["inputs"] is None and "hash" not in fa.ledger_row(ledger, "B/2")
assert fa.ledger_row(ledger, "C/3") is None and fa.ledger_row(ledger, "Z/9") is None
assert fa.ledger_row(tmp / "none.jsonl", "A/1") is None
fa.LEDGER_ROW_CHUNK = 37  # lines span chunks
assert fa.ledger_row(ledger, "A/1") == rows[2]
whole = {}
for line in ledger.read_bytes().split(b"\n")[:-1]:
    fa._fold_scans(whole, line)
assert whole["A/1"] == {k: rows[2][k] for k in ("edition", "scan", "scanKey", "solOnly")} and "verdicts" not in whole["B/2"]
dir_cache.READ_CHUNK = 50
got = dir_cache.appended(ledger, dict, fa._fold_scans)
assert got == whole, got
print("ok")
