"""EDGE_CUT_WINDOW (every paper whose page reads a clue window right of the grid): a page read before crop_window.cut_edge's widening
landed (2026-11-20) kept the window right_columns set, and a column wider than that window was cut through its lines ("Found in the
family tr but not cage", "Lasted a long time bu about an old city", "Paid and decided the m"). Gale Telegraph No 7427 (1949-08-31):
window x 2913-3688, the down column's text to x 3771 and a clear gap 3772-3778 before the rule at 3779; read 11-11, so the widening
step never ran, and the 12-02 reread was an answers-only held read, which never re-reads a window. The widening is in the read since
(cut_edge gives 3775 on that page's cached words), so no code change: only the reread is owed.
Due: a row read before the cutoff, no specific fix due, with a verdict that has a puzzle number and is not whole (not complete) whose
cached ch and en5 clue windows both end CUT or more words at their right edge (the window cut its own column) and for which cut_edge
finds the column's far edge on the leaf. Measured, not dated: a window that cuts nothing, or whose edge has no gap, is not due.
A filed page cannot read worse: the read since keeps the window the layout's own when no far edge is found."""
import functools
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose clue window cut its own column's lines through their last words (read before cut_edge's widening), read from the column's far edge since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


@functools.lru_cache(maxsize=8192)
def window_cut(rel, key, leaf):
    """Whether the cached ch and en5 readings of window `key` (CROPS/rapid, "{date}_{number}") both end CUT or more words at
    the window's right edge and crop_window.cut_edge finds a far edge past it on leaf `leaf` of edition `rel`."""
    import crop_window
    import file_archive_org_puzzles as fa
    found = None
    for which in ("ch", "en5"):
        try:
            held = json.loads((fa.CROPS / "rapid" / f"{key}.{fa.reader_key(which)}.json").read_text())
            words = [(float(w[0]), float(w[1]), float(w[2]), float(w[3]), str(w[4])) for w in held["words"]]
            box = tuple(int(v) for v in held["box"])
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
            return False
        if sum(1 for w in words if w[2] >= box[2] - crop_window.EDGE and w[0] < box[2] - crop_window.EDGE) < crop_window.CUT:
            return False
        found = (words, box)
    try:
        from PIL import Image
        with Image.open(fa.CACHE / rel / f"leaf_{int(leaf or 0):04d}.jpg") as img:
            return crop_window.cut_edge(img, found[0], found[1]) is not None
    except (OSError, ValueError):
        return False


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    name = Path(rel).name
    return any(v.get("number") is not None and not v.get("complete") and not v.get("refused") and not v.get("skip")
               and window_cut(rel, f"{name}_{v['number']}", v.get("leaf"))
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
