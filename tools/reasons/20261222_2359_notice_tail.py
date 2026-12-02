"""NOTICE_TAIL (read-time alternate in file_archive_org_puzzles._read_best, columns(); scan keys and solution_key unchanged): a clue
column right of the grid that opens on print that is no clue (the prize winners' notice, the solutions-line box), then white
space, then not a numbered clue but the carried tail of the clue the column before ended in, was ended at the notice by the gap
(GUARDIAN_NOTICE only restarted it on a numbered line), so its numbered clues were laid on no light. Guardian 1998-03-02 No 21,211:
the third column holds the winners' notice (y 3459-3640), "uprising, whatever people think (8)" at 3757, then 20, 21, 23 down:
"no reading laid a clue on it" on each. The r357 census holds 52 Guardian 1995-98 pages left blank or refused; the due test (a notice line in the cached windows) picks those of this shape.
Rule (every paper, whichever page measures a competition notice among its clue lines): a poor read that met that layout is read
again with the column restarted at the first line after the gap when a numbered clue follows it, and that read is kept only if it
scores better (crop_window.score); a page that reads whole, or shows no such column, is never read twice, a filed page cannot
read worse.
Due: a row read before the cutoff with a verdict not refused-for-another-reason, not skipped, with a light "no reading laid a
clue on it" or no parse, its number unfiled, whose cached windows hold such a notice line, and no specific fix due."""
import glob
import json
import re
from pathlib import Path

from fix_reasons import Reason

TEXT = "page with lights no reading laid a clue on, whose clue column opened on a prize notice then the tail of a clue, read again from the line after the notice, for every paper"
REREAD = "2026-12-02T07:30:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
NOTICE_LINE = re.compile(r"28\s*days|winners|solut|competition|prize", re.IGNORECASE)


def notice_cached(crops, name, number):
    """Whether a cached window of page `name`'s puzzle `number` under `crops` holds a notice line (NOTICE_LINE)."""
    for f in sorted(glob.glob(str(Path(crops) / "rapid" / f"{name}_{number}.*.json"))):
        if f.endswith(".third.json") or ".times" in f:
            continue
        try:
            held = json.loads(Path(f).read_text())
            for win in [held] + list(held.get("more") or ()):
                if any(NOTICE_LINE.search(str(w[4])) for w in win.get("words") or ()):
                    return True
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            continue
    return False


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    series = fa.filing_series(fa.paper_of(Path(rel)))
    for v in row.get("verdicts") or ():
        if v.get("skip") or v.get("number") is None:
            continue
        lost = v.get("refused") == "no reading parses" or any(
            str(why).startswith("no reading laid a clue on it") for why in (v.get("blank") or {}).values())
        if lost and fa.filed_state(series, v.get("number")) is None \
                and notice_cached(fa.CROPS, Path(rel).name, v.get("number")):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
