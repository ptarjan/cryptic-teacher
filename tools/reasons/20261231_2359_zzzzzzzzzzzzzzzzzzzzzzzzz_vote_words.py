"""VOTE_WORDS (ocr_clues.vote and reconcile: split_joined, cited_back, number_glued, a stray "&", "=" for a line-end hyphen).
Fault (audit of 16 new Telegraphs, 2026-12-23): the vote itself made clues wrong: "a part" voted "part" against "apart", one of
two run-together words lost, a cited number ("to 31 across") dropped where the laid reading garbled it, "it's &as you were".
Due: the held pages whose cached ch and en5 words show one of those between them (differs()). Named to sort last: the newest fix.
Each page's two files are read once a process (shows()), after the row's own cheap tests."""
import functools
import json
import re

from fix_reasons import Reason

TEXT = "page whose readings differ where the vote lost a word, a cited number or kept a stray mark: voted again"
REREAD = "2026-12-24T06:00:00+00:00"  # ahead on purpose: the lander stamps the push minute (UTC)
# A "&" glued to a word, a line-end hyphen read "=", a clue number read onto a capital "A".
MARKED = re.compile(r"(?<![A-Za-z&])&(?![c\W\d_])[A-Za-z]|[a-z]&(?![A-Za-z])|[a-z]= ?[a-z]|\b[lI]A\b")
CITE = re.compile(r"\b([a-z]+) (\d{1,2}) ?(?:across|down)\b")
WORD = re.compile(r"[a-z]+")


def near(word):
    """`word` and it with each one letter left out: two words share one when a letter's change, loss or addition parts them."""
    return {word, *(word[:i] + word[i + 1:] for i in range(len(word)))}


def differs(one, other):
    """Whether two readings of a window show a fault this fix mends between them."""
    if MARKED.search(one) or MARKED.search(other):
        return True
    low = one.lower(), other.lower()
    words = [WORD.findall(t) for t in low]
    for a, b in ((0, 1), (1, 0)):
        cited = {m.group(0) for m in CITE.finditer(low[b])}
        for m in CITE.finditer(low[a]):
            if m.group(0) not in cited and re.search(rf"\b{m.group(1)}\b", low[b]):
                return True
        # A word only one reading has that the other prints as two ("apart" for "a part").
        only = [w for w in set(words[a]) - set(words[b]) if len(w) >= 5]
        if only:
            joins = set()
            for x, y in zip(words[b], words[b][1:]):
                joins |= near(x + y)
            if any(w in joins for w in only):
                return True
    return False


@functools.lru_cache(maxsize=None)
def shows(crops, key):
    """differs() of the cached ch and en5 words of page `key`'s first window; False where either is not cached."""
    texts = []
    for which in ("ch", "en5"):
        try:
            held = json.loads((crops / "rapid" / f"{key}.{which}.json").read_text())
            texts.append(" ".join(str(w[4]) for w in held["words"]))
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            return False
    return differs(*texts)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    date = str(row.get("edition")).rsplit("/", 1)[-1]
    return any(shows(fa.CROPS, f"{date}_{v['number']}") for v in row.get("verdicts") or ()
               if isinstance(v, dict) and v.get("number") and v.get("wrote") and not v.get("refused") and not v.get("skip"))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
