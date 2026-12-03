"""INTERLEAVED_CLUES (fa.interleaved_clues in _read_page after tail_cut, glue_suspect's "glued", puzzle_integrity.check_new_interleaved
at the write gate; read-time, no scan key moves).
Fault (17 Gale Times 1931-39 files withdrawn for glued clues: times-632 9a "Rebellion: it would 23A boat, scene of final impossible
to settlement described, it except as 24To have done this with the enemy", times-2848 "a across the columns very dark horse",
times-976 "(two notice a food short words). age at the end"): the page's four narrow clue columns (~180 px wide, gutters 3-8 px) were
read as two, the readers' boxes ran across the gutters and the lines of neighbouring columns were laid as one clue. The four-column
windows ("quarters", "halves") cut such a page cleanly (cached lines of 1932-02-15 split at 2219/2407/2595 give 18a-26a whole) but
were tried only when a light stayed blank or the read was poor, and a glued read that laid every light satisfied both: nothing
in the filer saw the glue in the text itself.
Rule (general, no paper or year): a clue that holds another light's clue as a run of five words or more, a clue number inside its
text ("24To", "6'Match", "err. 3 A man", "23A boat"), words past its count or three words in a count's brackets, or a control
character or "across the columns", is two columns' lines laid as one. The read leaves it blank (verdict "glued"), the read is
glue_suspect (so the page's other windows are read and the better scored stands, a tie going to the unglued), and an OCR write
that brings such a clue is refused at puzzle_integrity's gate. Checked on the 17 held files (all flagged) and 60 clean Times
1950-2000 files (one flagged: 1955 times-7775 18d, whose text holds 20d's "wandering about in the piano", a glue too).
Due: a Gale Times row read before the cutoff that is in tools/data/column_glue_carried.json (times-575, 1931-12-08, was not: its
last row is the full read itself, written with a blank light (complete false), and the replay named only editions whose last row
is an answers-only row of an id an earlier row wrote complete from a glue_suspect read), or whose verdict holds "glued"."""
from fix_reasons import Reason

TEXT = "Gale Times page whose clue columns' lines were laid as one clue, such clues left blank and the page's other column windows tried since"
REREAD = "2026-12-03T16:28:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_EDITIONS = frozenset(f"GaleTimes{y}UKEnglish/{d}" for y, d in (
    (1939, "1939-04-06"), (1938, "1938-11-25"), (1937, "1937-10-21"), (1937, "1937-02-16"), (1937, "1937-01-18"),
    (1936, "1936-11-19"), (1935, "1935-09-28"), (1935, "1935-09-24"), (1935, "1935-02-21"), (1933, "1933-03-24"),
    (1932, "1932-10-13"), (1932, "1932-08-25"), (1931, "1931-03-19"), (1932, "1932-02-15"), (1932, "1932-09-17"),
    (1931, "1931-12-08"), (1931, "1931-10-30")))


def due(row):
    import file_archive_org_puzzles as fa
    edition = (row or {}).get("edition") or ""
    if not edition.startswith("GaleTimes") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.deferring_reason(row):
        return False  # an older, specific reason the plan keeps (not an answers-only one: fa.deferring_reason) makes the row due: it keeps the row and its rank
    return edition in _EDITIONS or any(v.get("glued") for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
