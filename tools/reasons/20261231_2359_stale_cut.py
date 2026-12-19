"""STALE_CUT (merged_read: the verdict's cutClues are judged again on the merged puzzle's text, MERGED_CUTS; decide(): a whole clue of the stored copy
is never replaced by one the cached readers show cut, WHOLE_COPY_KEPT; read-time, no scan, solution or key reads either).
Fault (12-19): _read_puzzle reads a page with the readers, then asks the VLM and merged_read lays the VLM pass's clues over the readers' for the
lights asked. It returned the VLM pass's verdict, so its cutClues were judged on the VLM pass's text while the merged puzzle held the readers' words
for every light not taken: a light the VLM pass found cut but the readers' text holds whole stayed "cut" for ever and the page went to --out "0 blank,
unfiled" (telegraph-10462 23-across and 30-across: the stored reading, whole, shows no cut; the VLM pass's "Firing Ghent could habitants!" did).
Held-fileable's dry run judged the cuts on the stored reading, so it said whole where every live read said cut. Of 80 cut verdicts of 12-18/19, 27
named a light the stored text does not show cut.
Rule: a page whose last row holds an unfiled verdict (0 blank, no answers-only, no refusal) whose every cutClues light the cached readers do not show
cut on the page's stored reading (the text it filed to --out as read) whose freed clues each begin with a line a reader printed, and whose puzzle is not filed is read again and files; a light still cut stays
cut. Cached words only: one reading and a few cached lines a row with such a verdict. An older specific reason keeps its row and its rank."""
from fix_reasons import Reason

TEXT = "Page left unfiled with every clue read whose cut flags the cached readers do not show on its stored text (the verdict was judged on the VLM pass's words, the page filed the readers'), read again and filed"
REREAD = "2026-12-19T14:42:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def confirmed(fa, key, reading, lid):
    """Whether a reader's printed first line of clue `lid` (letters only) is the start of the stored clue's letters: the freed clue's words are
    the print's, not a misread the cut flag happened to hold (telegraph-9115's 7-down "eid army" for the print's "old", 10009's 24-down missing
    "appears")."""
    for e in reading["entries"]:
        if fa.entry_id(e) == lid:
            letters = "".join(fa._clue_letters(str((e.get("clue") or {}).get("text") or "")))
            lines = fa._cut_lines(fa.readers_of(key))
            seen = fa._cut_seen(lines, e["number"], letters)
            return any("".join(s[0]) and letters.startswith("".join(s[0])) for s in seen)
    return False


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row:
        return False
    rows = [v for v in row.get("verdicts") or ()
            if v.get("unfiled") == 0 and v.get("cutClues") and v.get("cutKey") and v.get("id") and v.get("number") is not None
            and not (v.get("refused") or v.get("skip") or v.get("answersOnly") or v.get("clipped"))]
    if not rows or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    series = fa.filing_series(fa.paper_of(row.get("edition") or ""))
    for v in rows:
        reading = fa.last_reading(v["id"])
        if not reading or fa.filed_state(series, v["number"]) is not None:
            continue
        shown = set(fa.cuts_of(v["cutKey"], reading))
        if set(v["cutClues"]) & shown:
            continue  # a clue the readers still show cut on the stored text: the page stays held
        if not all(confirmed(fa, v["cutKey"], reading, lid) for lid in v["cutClues"]):
            continue  # a freed clue no reader's printed line begins: its words are not shown to be the print's
        if fa.specific_fix_reason(row):
            return False  # an older, specific reason makes the row due: it keeps the row and its rank
        return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
