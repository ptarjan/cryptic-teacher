"""COUNT_SPLICED (fa.count_spliced in unfit_held and faults; merge-time, no scan key moves).
Fault (times-1319 31a "A blooming fire-iron (two words hood)", 1112 1a "In case you may see them (two words the dean)", 1360 1a "(two
respect)", 3555 23a "(three belief)"; 281 held Times files in all, 1931-41): the print spells a clue's word count in its own bracket
("(two words)") before the letter count, on a line of its own or ending the clue's last line. The cached words show the row's other
column between them: 1319 31a's lines "iron (two words)" and "(6, 5)." (y 3385, 3396) stand level with clue 14's last line "hood (6)." (y 3398,
x 2036, a column to the left): the reading ran clue 31 on into "hood" and closed it on 14's "(6)", so 14 lost its last word and 31 took it
(1112 1a: "(two words)" level with 18a's "the dean (7)."). Which code orders those lines was not found.
Rule (any paper, any year): a clue whose text closes on "(NUMBER words ...)" with another word inside the bracket, or on "(NUMBER word)"
where its count has as many parts as the number says and the bracket's "words" is another word, is another column's words laid in:
unfit_held refuses it as a new clue (the light is blank for the blank-clue re-read), faults() lists it so the held one is replaced
by the reread's clean clue (mend_held), and reread_clean never takes it.
Due: a row of an edition of tools/data/count_spliced_editions.json whose filed puzzle still holds such a clue ("spliced": edition to
file, read now), or one of the 5 "garbled" editions (times-184, 213, 879, 1082, 1357: held clues with a neighbouring column's words in them that
carry no spelled count, which the rule does not catch; one reread each), read before REREAD. It ends when the filed text is clean."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Times page whose held clue has a neighbouring column's words inside its spelled word count, read again since"
REREAD = "2026-12-05T02:30:00+00:00"  # past the push, so the new code does the reading
DATA = Path(__file__).resolve().parent.parent / "data" / "count_spliced_editions.json"


def data():
    if not hasattr(data, "got"):
        data.got = json.loads(DATA.read_text(encoding="utf-8"))
    return data.got


def still_spliced(rel):
    """Whether the filed puzzle at `rel` still holds a clue count_spliced refuses."""
    import file_archive_org_puzzles as fa
    path = fa.ROOT / rel
    if not path.exists():
        return False
    entries = json.loads(path.read_text(encoding="utf-8")).get("entries") or ()
    return any(fa.count_spliced((e.get("clue") or {}).get("text"), (e.get("clue") or {}).get("enumeration")) for e in entries)


def due(row):
    import file_archive_org_puzzles as fa
    edition = (row or {}).get("edition")
    if not edition or "inputs" not in row:
        return False
    rel = data()["spliced"].get(edition)
    if rel is None and edition not in data()["garbled"]:
        return False
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return rel is None or still_spliced(rel)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
