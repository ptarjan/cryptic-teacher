"""TELE_WORDS_LABEL (fa._read_window_routed, read-time only, outside scan(): scan keys and solution_key unchanged).
Cause (Gale Telegraph 1940s, 98 unfiled first reads with blank lights since line 276000 of ocr_readable.log, 107 verdicts incl. 36 refused
"no reading parses"; 57 of the incomplete ones have 1-3 blanks, 42 of those read from the "ringed" window): a phrase's count printed with its label,
"(two words-5,4)", reaches the parse as "(two words-5.4)", "words+-5,4)" (bracket lost), "(t wo words-8.5)" or over two lines. clue_text knows the
label only as "(6, two words)"; the parse ends no clue at this one (enums empty) and the clue was read but never laid ("no reading laid a clue on it").
Rule (any paper whose reading texts hold the label, no year gate): the label's figures are the count, "(5,4)", as the Independent on Sunday's
"(12, 2 words)" already is (IOS_WORDS_COUNT); fa.TELE_WORDS_LABEL / words_label_count, applied to every reading's text before the parse.
Cached words (opener line and the lines under it down to the next opener of its column, ch reader): 17 blank lights on 16 pages whose clue text
holds the label gain a count the parse reads (enums empty before: 4-3 for 5-across 1941-12-02 "What steeplejack charges?", 5,4 for 9-down
1944-07-25, 4,4 for 13-across 1944-08-10 "The summit of short-sighted song?", 5,7 for 10-down 1941-04-09, 3,4 for 5-down 1944-07-20, ...). Page whole on
those lights alone: none in the sample (every page had another blank besides), so the gain is lights, not yet pages; one light on 1943-06-09
holds two counts (a clue's number lost) and is not helped.
Due (cached words, verdicts first): a row read before the stamp, no older specific reason, with a light blank for "no reading laid a clue on it"
and a cached window of a reader holding the label."""
import json
import re

from fix_reasons import Reason

TEXT = "page with a light no reading laid whose clue ends in a word-count label, read since with the label's figures as its count"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time


def due(row):
    import file_archive_org_puzzles as fa
    if not row or fa.specific_fix_reason(row) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    rel = row.get("edition") or ""
    for v in row.get("verdicts") or ():
        if v.get("refused") or v.get("skip") or v.get("complete") or not isinstance(v.get("blank"), dict):
            continue
        if not any(str(why).startswith("no reading laid a clue on it") for why in v["blank"].values()):
            continue
        for which in fa.PAGE_READERS:
            try:
                held = json.loads((fa.CROPS / "rapid" / f"{rel.rsplit('/', 1)[-1]}_{v.get('number')}.{fa.reader_key(which)}.json").read_text())
                words = [str(w[4]) for o in [held, *(held.get("more") or ())] for w in o.get("words") or () if len(w) == 5]
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                continue
            if any(re.search(r"w[o0]rds?\W{0,3}\d", t, re.IGNORECASE) and fa.TELE_WORDS_LABEL.search(t) or re.search(r"\(\s*[a-z]{2,5}\s+w[o0]rds?\W{0,3}$", t, re.IGNORECASE)
                   for t in words):
                return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
