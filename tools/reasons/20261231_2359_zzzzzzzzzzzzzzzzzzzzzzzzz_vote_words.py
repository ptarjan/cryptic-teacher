"""VOTE_WORDS (ocr_clues.vote and reconcile: split_joined, cited_back, number_glued, a stray "&", "=" for a line-end hyphen).
Fault (audit of 16 new Telegraphs, 2026-12-23): the vote itself made clues wrong: "a part" voted "part" against "apart", one of
two run-together words lost, a cited number ("to 31 across") dropped where the laid reading garbled it, "it's &as you were".
Due: the held puzzles that show it (shows()): a filed clue with one of those marks, or a cached ch or en5 reading of the page's
first window printing a word or a cited number between two words the filed clue prints side by side. Two readings of a page
differ everywhere, so the filed clue, not the readings' disagreement, is what says a word was lost.
Named to sort last: the newest fix. A puzzle and its page's two files are read once a process, after the row's own cheap tests."""
import functools
import itertools
import json
import re

from fix_reasons import Reason

TEXT = "held puzzle with a clue short of a word or cited number its readings print, or a stray mark: voted again"
REREAD = "2026-12-24T06:00:00+00:00"  # ahead on purpose: the lander stamps the push minute (UTC)
# A "&" glued to one word, a clue number read onto a capital "A", a line-end hyphen read "=".
MARKED = re.compile(r"(?<![A-Za-z&])&(?!c\b)[A-Za-z]|[a-z]&(?![A-Za-z])|^LA |[a-z]= ")
TOKEN = re.compile(r"[a-z]+(?:'[a-z]+)?|\d+")


def between(pairs, reading):
    """Whether `reading` prints a word, or a light's number before its direction, between two words of `pairs`."""
    import ocr_clues
    toks = TOKEN.findall(reading.lower())
    for x, y, z in zip(toks, toks[1:], toks[2:]):
        if (x, z) not in pairs or (x, y) in pairs:
            continue
        if y.isdigit():
            if z in ("across", "down"):
                return True
        elif (len(y) > 1 or y in "ai") and ocr_clues.is_word(y):
            return True
    return False


@functools.cache
def shows(crops, key, pid):
    """Whether held puzzle `pid`, read off page `key`, shows the fault; False where it is not held."""
    import puzzle_paths
    path = puzzle_paths.find(pid)
    if not path:
        return False
    try:
        texts = [(e.get("clue") or {}).get("text") or "" for e in json.loads(path.read_text())["entries"]]
    except (OSError, ValueError, KeyError, TypeError):
        return False
    if any(MARKED.search(t) for t in texts):
        return True
    pairs = {p for t in texts for p in itertools.pairwise(TOKEN.findall(t.lower()))}
    for which in ("ch", "en5"):
        try:
            held = json.loads((crops / "rapid" / f"{key}.{which}.json").read_text())
            if between(pairs, " ".join(str(w[4]) for w in held["words"])):
                return True
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            continue
    return False


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    date = str(row.get("edition")).rsplit("/", 1)[-1]
    return any(shows(fa.CROPS, f"{date}_{v['number']}", v["id"]) for v in row.get("verdicts") or ()
               if isinstance(v, dict) and v.get("number") and v.get("id") and v.get("wrote")
               and not v.get("refused") and not v.get("skip"))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
