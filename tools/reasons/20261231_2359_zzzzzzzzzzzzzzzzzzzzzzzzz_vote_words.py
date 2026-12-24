"""VOTE_WORDS (ocr_clues.vote and reconcile: split_joined, cited_back, number_glued, a stray "&", "=" for a line-end hyphen).
Fault (audit of 16 new Telegraphs, 2026-12-23): the vote itself made clues wrong: "a part" voted "part" against "apart", one of
two run-together words lost, a cited number ("to 31 across") dropped where the laid reading garbled it, "it's &as you were".
Due: a filed puzzle with one of those marks in a clue (marked()), or one listed in tools/data/vote_words_due.tsv (id, light,
held text, the text a replay of its cached words voted). A lost word or number leaves no mark, so the list holds them: the
changes of a replay (182 audited Telegraphs, 171 lost-text and 170 cached pages) judged better and still missing from the held
clue. A wider test (a cached reading printing a word between two the clue prints side by side) made 17,686 units due for about
1 in 4 changed. Named to sort last: the newest fix. A puzzle is read once a process, after the row's own cheap tests."""
import functools
import json
import re
from pathlib import Path

from fix_reasons import Reason

TEXT = "held puzzle with a clue short of a word or cited number its readings print, or a stray mark: voted again"
REREAD = "2026-12-24T06:00:00+00:00"  # ahead on purpose: the lander stamps the push minute (UTC)
# A "&" glued to one word, a clue number read onto a capital "A", a line-end hyphen read "=".
MARKED = re.compile(r"(?<![A-Za-z&])&(?!c\b)[A-Za-z]|[a-z]&(?![A-Za-z])|^LA |[a-z]= ")
LIST = Path(__file__).resolve().parent.parent / "data" / "vote_words_due.tsv"


@functools.cache
def listed():
    """The listed puzzle ids (tools/data/vote_words_due.tsv: id, light, old text, new text)."""
    return frozenset(line.split("\t")[0] for line in LIST.read_text(encoding="utf-8").splitlines()[1:])


@functools.cache
def marked(pid):
    """Whether a clue of held puzzle `pid` shows one of the marks; False where it is not held."""
    import puzzle_paths
    path = puzzle_paths.find(pid)
    if not path:
        return False
    try:
        return any(MARKED.search((e.get("clue") or {}).get("text") or "") for e in json.loads(path.read_text())["entries"])
    except (OSError, ValueError, KeyError, TypeError):
        return False


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v["id"] in listed() or marked(v["id"]) for v in row.get("verdicts") or ()
               if isinstance(v, dict) and v.get("id") and v.get("wrote") and not v.get("refused") and not v.get("skip"))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
