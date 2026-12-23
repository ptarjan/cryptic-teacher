"""VOTE_WORDS (ocr_clues.vote and reconcile: split_joined, cited_back, number_glued, a stray "&", "=" for a line-end hyphen).
Fault (audit of 16 new Telegraphs, 2026-12-23): the vote itself made clues wrong: "a part" voted "part" against "apart", one of
two run-together words lost, a cited number ("to 31 across") dropped where the laid reading garbled it, "it's &as you were".
Due: the held Telegraph pages whose cached ch and en5 words show one of those between them: a "&" glued to a word, a number
before "across" or "down" one reading prints and the other does not, or a word one prints that the other prints as two."""
import json
import re

from fix_reasons import Reason

TEXT = "Telegraph page whose readings differ where the vote lost a word, a cited number or kept a stray mark: voted again"
REREAD = "2026-12-23T22:20:00+00:00"  # the lander stamps the push minute (UTC)
READERS = ("ch", "en5")
AMP = re.compile(r"(?<![A-Za-z&])&(?![c\W\d_])[A-Za-z]|[a-z]&(?![A-Za-z])")
CITE = re.compile(r"\b([a-z]+) (\d{1,2}) ?(across|down)\b")
PAIR = re.compile(r"(?<![a-z'])(?=([a-z]+) ([a-z]+)(?![a-z']))")


def differs(one, other):
    """Whether the reading `one` (a window's text) shows a fault this fix mends against `other`."""
    if AMP.search(one):
        return True
    a, b = one.lower(), other.lower()
    for before, number, way in CITE.findall(a):
        if re.search(rf"\b{before}\b", b) and not re.search(rf"\b{before} {number} ?{way}\b", b):
            return True
    words = set(re.findall(r"[a-z']+", b))
    mine = set(re.findall(r"[a-z']+", a))
    return any(x + y in words and x + y not in mine for x, y in PAIR.findall(a) if len(x + y) >= 4)


def cached(fa, key):
    """{reader: the cached words of the page's first window, joined}."""
    out = {}
    for which in READERS:
        try:
            held = json.loads((fa.CROPS / "rapid" / f"{key}.{which}.json").read_text())
            out[which] = " ".join(str(w[4]) for w in held["words"])
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            return {}
    return out


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or "Telegraph" not in str(row.get("edition")) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    date = str(row.get("edition")).rsplit("/", 1)[-1]
    for v in row.get("verdicts") or ():
        if not (isinstance(v, dict) and v.get("number") and v.get("wrote")) or v.get("refused") or v.get("skip"):
            continue
        texts = cached(fa, f"{date}_{v['number']}")
        if texts and (differs(texts["ch"], texts["en5"]) or differs(texts["en5"], texts["ch"])):
            return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
