"""AGREED_BLOCK: a blank light is laid the lines under its number when the VLM and an OCR reading print them alike and close on its count;
two OCR readings are not enough; the reread reason is due only where the rule fills the page's unfiled copy whole. On typed readings
(plain script)."""
import gzip
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons

assert _path.__file__
fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


OCR = "ACROSS\n1Mediterranean\nisland (5)\n4 A count was lost here\n7 Garden flower (4)\nDOWN\n1 Feline pet (3)\n"
VLM = "ACROSS\n1 Mediterranean island (5)\n7 Garden flower (4)\nDOWN\n1 Feline pet (3)\n"

# numbered_blocks: a glued number opens its clue, DOWN splits the lists, a lost count swallows nothing
same("blocks: a glued number", [("Mediterranean island", "5")], fa.numbered_blocks(OCR, 1, "across", True))
same("blocks: the down list", [("Feline pet", "3")], fa.numbered_blocks(OCR, 1, "down", True))
same("blocks: the clue after a lost count", [("Garden flower", "4")], fa.numbered_blocks(OCR, 7, "across", False))
same("blocks: the lost count's own clue", [], fa.numbered_blocks(OCR, 4, "across", False))
bare = "1 Mediterranean island (5)\n"
same("blocks: no heading, one direction", [("Mediterranean island", "5")], fa.numbered_blocks(bare, 1, "across", False))
same("blocks: no heading, both directions alike", [], fa.numbered_blocks(bare, 1, "across", True))

# agreed_blocks
blank = {"1-across": "no reading laid a clue on it"}
cells = {"1-across": 5, "1-down": 3}
laid = {"1-across": ("Mediterranean island", "5", None)}
same("agreed: the VLM and an OCR reading", laid, fa.agreed_blocks({"ch": OCR, "vlm": VLM}, blank, cells))
same("agreed: two OCR readings are not enough", {}, fa.agreed_blocks({"ch": OCR, "en5": OCR}, blank, cells))
same("agreed: the VLM alone is not enough", {}, fa.agreed_blocks({"vlm": VLM}, blank, cells))
same("agreed: readings that differ lay nothing", {},
     fa.agreed_blocks({"ch": OCR.replace("island", "inland"), "vlm": VLM}, blank, cells))
same("agreed: a count that does not fill the light", {}, fa.agreed_blocks({"ch": OCR, "vlm": VLM}, blank, {"1-across": 6}))
spaced = VLM.replace("Mediterranean", "M e d i t e r r a n e a n")
same("agreed: a letter-spaced word is closed up", laid,
     fa.agreed_blocks({"ch": OCR.replace("Mediterranean", "M e d i t e r r a n e a n"), "vlm": spaced}, blank, cells))

# agreed_laid
texts = {"ch": OCR, "vlm": VLM}
none = lambda trial: {}
got, left, took = fa.agreed_laid(texts, {}, blank, cells, none)
same("laid: the light is filled", ({"1-across": laid["1-across"]}, {}, {"1-across"}), (got, left, took))
_, left, took = fa.agreed_laid(texts, {"7-across": ("Mediterranean island", "5", None)}, blank, cells, none)
same("laid: another light's clue stays blank", (blank, set()), (left, took))
_, left, took = fa.agreed_laid(texts, {}, blank, cells, lambda trial: {"1-across": "refused"})
same("laid: what the write gate refuses stays blank", (blank, set()), (left, took))
_, left, took = fa.agreed_laid(texts, {"1-across": ("", None, ["1-across", "7-across"])}, blank, cells, none)
same("laid: a linked group's head is left alone", (blank, set()), (left, took))

# agreed_block_due: the kept texts and the unfiled copy, the gates stubbed
copy_ = {"id": "test-1", "entries": [
    {"number": 1, "direction": "across", "length": 5, "clue": {"text": "", "enumeration": "5", "missing": True}},
    {"number": 7, "direction": "across", "length": 4, "clue": {"text": "Garden flower", "enumeration": "4"}}]}
row = {"edition": "Item/1941-01-01", "inputs": "x", "readAt": "2000-01-01T00:00:00+00:00",
       "verdicts": [{"id": "test-1", "number": 1, "wrote": True, "complete": False, "blank": blank}]}
keep = fa.CROPS, fa.write_passes, fa.filing_whole, fa.cuts_of, fa.cut_mended_puzzle, fa.agreed_block_due, fa.deferring_reason
written = []
fa.write_passes = lambda puzzle: written.append(puzzle) or True
fa.filing_whole = lambda puzzle, verdict: not verdict["cutClues"]
fa.cuts_of = lambda key, puzzle: []
fa.cut_mended_puzzle = lambda puzzle, key: puzzle
with tempfile.TemporaryDirectory() as scratch:
    fa.CROPS = Path(scratch)
    (fa.CROPS / fa.LOST_TEXT_DIR).mkdir()
    (fa.CROPS / "unfiled").mkdir()
    (fa.CROPS / "unfiled" / "test-1.json").write_text(json.dumps(copy_))
    same("due: no kept texts", False, fa.agreed_block_due(row))
    kept = fa.CROPS / fa.LOST_TEXT_DIR / "1941-01-01_1.json.gz"
    with gzip.open(kept, "wt") as f:
        json.dump({"a": {"texts": texts, "blank": blank}}, f)
    same("due: the rule fills the copy whole", True, fa.agreed_block_due(row))
    same("due: the gate saw the filled clue", {"text": "Mediterranean island", "enumeration": "5"}, written[-1]["entries"][0]["clue"])
    fa.write_passes = lambda puzzle: False
    same("due: the answer is kept while the files stand", True, fa.agreed_block_due(row))
    fa._AGREED_DUE.clear()
    same("due: a page the write gate refuses is not queued", False, fa.agreed_block_due(row))
    fa._AGREED_DUE.clear()
    fa.write_passes = lambda puzzle: True
    fa.cuts_of = lambda key, puzzle: ["1-across"]
    same("due: a clue the readers show cut holds the page", False, fa.agreed_block_due(row))
    fa._AGREED_DUE.clear()
    fa.cuts_of = lambda key, puzzle: []
    with gzip.open(kept, "wt") as f:
        json.dump({"a": {"texts": {"ch": OCR, "en5": OCR}, "blank": blank}}, f)
    same("due: no VLM reading kept", False, fa.agreed_block_due(row))

# the reason: asks the rule, only for rows read before it
reason = fix_reasons.registered()["20261231_2359_zzzzzzzzzzzzzzz_agreed_block"]
fa.agreed_block_due = lambda r: True
fa.deferring_reason = lambda r: None
same("reason: a row read before the fix", True, reason.due(row))
same("reason: a row read after it", False, reason.due({**row, "readAt": "2999-01-01T00:00:00+00:00"}))
fa.deferring_reason = lambda r: "an older reason"
same("reason: an older reason keeps the row", False, reason.due(row))
fa.CROPS, fa.write_passes, fa.filing_whole, fa.cuts_of, fa.cut_mended_puzzle, fa.agreed_block_due, fa.deferring_reason = keep

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
