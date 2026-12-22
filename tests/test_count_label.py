"""LABELLED_COUNT: a count's words label ("(two words-8, 5)") is no word of the clue, in the close-up's reread and in a reader's line
alike; other brackets and the gate's tests are as they were; the reread reason is due only where the gate takes a kept reply. On typed
readings (plain script)."""
import gzip
import json
import os
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

assert _path.__file__

assert fa.unlabelled("a delta (two\nwords\u20148, 5)") == "a delta (8, 5)"
assert fa.unlabelled("perhaps (three words-3, 2, 5)") == "perhaps (3, 2, 5)"
assert fa.unlabelled("(Shakespeare: 2 Henry VI) (8)") == "(Shakespeare: 2 Henry VI) (8)"
assert fa.unlabelled("in other words (5)") == "in other words (5)"
assert fa.CROP_END.search("the farm (two words\u20145, 5)").group(1) == "5, 5"

REPLY = "16 The material of\na delta (two\nwords\u20148, 5)"
READER = "16 The material of a delta (two words-8, 5)"
assert fa.garbled_accept(REPLY, "16-across", 13, (), READER, [READER], None, True) == ("The material of a delta", "8,5")
refused = []
assert fa.garbled_accept(REPLY, "16-across", 12, (), READER, [READER], None, True, refused) is None  # the count still has to fill
assert refused == ["its count does not fill the light"]
other = "16 The material of a river (8, 5)"
assert fa.garbled_accept(REPLY, "16-across", 13, (), other, [other], None, True) is None  # the words still have to agree

# the due rule: the kept reply, judged by the gate against the kept readers' lines
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    fa.CROPS, fa.vlm.CACHE = root, root / "vlm"
    fa.vlm.CACHE.mkdir()
    (fa.vlm.CACHE / ("0123456789ab" + "0" * 28 + ".txt")).write_text(REPLY)
    os.environ["CT_VLM_ASK_LOG"] = str(root / "asks.log")
    (root / "asks.log").write_text("10:00:00 vlm ask telegraph/GaleX/1943-08-06 read 0123456789ab why=garbled:16-across q=1.0\n")
    (root / fa.LOST_TEXT_DIR).mkdir()
    with gzip.open(root / fa.LOST_TEXT_DIR / "1943-08-06_1.json.gz", "wt") as f:
        json.dump({"None": {"texts": {"ch": "ACROSS\n" + READER}, "lengths": {"16-across": 13}}}, f)
    verdict = {"number": 1, "unfiled": 1, "blank": {"16-across": "no reading laid a clue on it"},
               "lostWhy": {"16-across": {"close-up": "reply refused: no count, and two readers' lines do not end as it does"}}}
    row = {"edition": "GaleX/1943-08-06", "verdicts": [verdict]}
    assert fa.label_due(row)
    assert not fa.label_due({**row, "edition": "GaleY/1943-08-06"})  # another paper's page of the day
    assert not fa.label_due({**row, "verdicts": [{**verdict, "unfiled": 0}]})
    assert not fa.label_due({**row, "verdicts": [{**verdict, "lostWhy": {}}]})
print("ok")
