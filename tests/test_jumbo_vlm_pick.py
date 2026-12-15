"""VLM_PICK_FIX of tools/gale_jumbo_read.py: the VLM's clue under a number is told from the Concise's (vlm_concise) and from
its own repeated copy (vlm_distinct) in vlm_laid; vlm_pick_due (plain script over made-up replies, no OCR, no VLM)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_jumbo_read as gj

fails = []


def check(label, want, got):
    if want != got:
        fails.append(f"{label}: wanted {want!r}, got {got!r}")


# a cryptic list of 12 long clues (numbers 1-12, counts 5) then the Concise's of 12 short ones on the same numbers and counts
cryptic = [(n, "Long cryptic clue number %d with many words" % n, "5") for n in range(1, 13)]
concise = [(n, "Short one %d" % n, "5") for n in range(1, 13)]
clues = cryptic + concise
marked = gj.vlm_concise(clues)
check("the Concise's clues are marked", set(range(12, 24)), marked)
check("a cryptic list alone is not marked", set(), gj.vlm_concise(cryptic))
# a cryptic clue next to the Concise's first (the last of a list) is not taken in by the window
check("the cryptic's last clue next to the Concise's stays cryptic", False, 11 in marked)

# distinct: a column read twice gives one clue, two different clues stay two
twice = [(3, "Wrongly evaluate sound girl's bar", "10"), (9, "Wrongly evaluate sound girl's bar", "10")]
check("copies alike are one", 1, len(gj.vlm_distinct(twice)))
other = [(3, "Wrongly evaluate sound girl's bar", "10"), (9, "Provide entertainment for army", "10")]
check("different clues are two", 2, len(gj.vlm_distinct(other)))

# vlm_laid: 4 down is blank; the reply holds the cryptic's and the Concise's clue 4 (same count 4)
texts_clues = ["ACROSS"] + ["%d %s (5)" % (n, "Long cryptic clue number %d with many words" % n) for n in range(1, 13)]
texts_clues += ["DOWN"] + ["%d %s (%s)" % (n, "Deer the Spanish king shot for a start" if n == 4 else "Another long cryptic clue %d with words" % n, 4 if n == 4 else 5) for n in range(1, 13)]
texts_clues += ["%d %s (%s)" % (n, "Hurry; marsh plant" if n == 4 else "Short %d" % n, 4 if n == 4 else 5) for n in range(1, 13)]
vlm = "\n".join(texts_clues)
page = "Deer the Spanish king shot for a start Hurry marsh plant"
lengths = {"4-down": 4, "4-across": 5}
laid, left = gj.vlm_laid({"vlm": vlm, "page1": page}, {}, {"4-down": gj.UNLAID}, lengths, {})
check("the cryptic's clue is laid", "Deer the Spanish king shot for a start", (laid.get("4-down") or ("",))[0])
check("the light is no longer blank", {}, left)

# the same reply read twice: the clue is laid
laid, left = gj.vlm_laid({"vlm": vlm + "\n" + vlm, "page1": page}, {}, {"4-down": gj.UNLAID}, lengths, {})
check("a reply holding the page twice still lays it", "Deer the Spanish king shot for a start", (laid.get("4-down") or ("",))[0])

# due
row = {"file": "x", "version": gj.VERSION, "vlmColumns": 2, "agreed": 57, "lights": 60, "blank": ["4-down"], "why": {"4-down": gj.UNLAID}}
check("measured row due", True, gj.vlm_pick_due(row))
check("stamped row not due", False, gj.vlm_pick_due({**row, "vlmPickFix": gj.VLM_PICK_FIX}))
check("whole row not due", False, gj.vlm_pick_due({**row, "whole": True}))
check("no VLM asked not due", False, gj.vlm_pick_due({**row, "vlmColumns": 0}))
check("lists not found not due", False, gj.vlm_pick_due({**row, "agreed": 10}))
check("count-short blank not due", False, gj.vlm_pick_due({**row, "why": {"4-down": "its count (4) is short of the light's 6"}}))
check("read_done sees it due", False, gj.read_done(row))
check("read_done once stamped", True, gj.read_done({**row, "vlmPickFix": gj.VLM_PICK_FIX, "lostFix": 1, "lostMany": 1, "disputeFix": 1,
                                                    "lostShort": 1, "vlmAllFix": 1, "printedFix": 1, "opensFix": 1, "resumeFix": 1,
                                                    "hangFix": 1, "answerFix": 1, "maskFix": 1, "listFix": 1, "pickFix": 1, "headsFix": 1,
                                                    "titleFix": 1, "columnFix": 1, "windowRead": 1, "stripFix": gj.STRIP_FIX}))
if fails:
    print("\n".join(fails))
    sys.exit(1)
print("ok")
