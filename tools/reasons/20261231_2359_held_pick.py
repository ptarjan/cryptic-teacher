"""HELD_PICK (ocr_clues.held on the VLM's pick; read-time, no scan, solution or key reads it).
Fault (12-19, near1219 replay of 15 one-blank unfiled pages with the pick's stored reply; unfiled_rounds/rightrefused_NOTES.md): held() took the readers' word over the
pick's in two ways that are no vote of two readings: (a) a word every reader printed a letter off, though that word is a stray letter or the pick's
word differs only by the apostrophe a reader loses (sundaytimes-2968 17 down: the pick's "no bound" became the readers' "n bound", refused "a stray
letter"); (b) a letter-spaced word the pick printed ("A l l o w Henry", telegraph-3670 32 across) failed the stray-letter test though a reader
printed its letters ("A110W"), so the pick was refused whole.
Rule (any paper, any year): the pick's word stands against a reader's one-letter variant that suspect() flags or that differs only by an apostrophe;
a letter-spaced word of the pick (spaced_runs) is closed up when a reader prints a token that is that word but for lookalike letters.
Replay: of the 8 lights with a stored pick reply in the replayed pages whose held() output changed, 3 change now (the two above and telegraph-13387 1
across's "piper's", count still off); the pages sundaytimes-2968 and telegraph-3670 have no other bad light and the pick passes unfit_blanked.
Due: a row whose verdict is a listed puzzle (tools/data/held_pick_ids.tsv) still blank, read before the stamp, no older specific reason due."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "page left unfiled with one blank clue the VLM's stored pick reads right, which held() overrode with a reader's stray letter or refused for its letter-spaced word"
REREAD = "2026-12-19T21:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_IDS = None


def ids():
    """The listed puzzle ids (tools/data/held_pick_ids.tsv: id, what the replay found)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "held_pick_ids.tsv"
        try:
            _IDS = {line.split("\t")[0] for line in path.read_text().splitlines()[1:] if line.strip()}
        except OSError:
            _IDS = set()
    return _IDS


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in ids() and v.get("blank") and not v.get("refused") and not v.get("complete")
               for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
