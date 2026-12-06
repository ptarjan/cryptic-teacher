"""The registry of reread "fix reasons": add one by creating ONE new file, touching no shared list.

A fix reason (a reader fix landed, so some pages are read again for it) used to be spread over a
dozen shared lines: file_archive_org_puzzles.RANKS, BLANKET_PASSES / SOLUTION_FIXES, the fix_reason()
chain, and edition_queue's UNFILED_FIRST, NEWEST_LANDED, FIX_LANDED and evidence_reason. Two fix
branches always conflicted there. Those lists now end `+ fix_reasons.of("...")` (RANKS
`| fix_reasons.ranks()`), so a registered reason is appended after the existing ones, in file order.

How to add a new fix reason: create tools/reasons/<YYYYMMDD_HHMM>_<name>.py (the name sorts the
registry: a later name is a newer fix, so it lands last in UNFILED_FIRST, which is the newest-first
end) holding:

    from fix_reasons import Reason

    def due(row):                      # True when ledger `row` is due this reread
        import file_archive_org_puzzles as fa     # import inside: fa loads this registry first
        return fa.some_due(row)

    REASON = Reason("my fix text", rank=2, unfiled_first=True, solution_fix=True, due=due)

`rank` is its RANKS entry. The flags put its text on a list: unfiled_first (edition_queue.UNFILED_FIRST,
which evidence_reason keeps too), newest_landed (NEWEST_LANDED), fix_landed (FIX_LANDED), blanket
(BLANKET_PASSES), solution_fix (SOLUTION_FIXES, an answers-only reread), kept (evidence_reason keeps
it though it is on no other list; implied by unfiled_first). Two flags only steer the queue's order: solution
(its read links or reads answers a puzzle lacks) and corrects (its reread only corrects answers the puzzle
already holds, so it goes behind the other fixes; edition_queue.CORRECTS_HELD). `due` is asked by fix_reason() first of
all, in file order; leave it None for a reason another function names. tests/test_fix_reasons.py
checks the lists against a frozen copy of the pre-registry values, and each registered reason's list
membership. Keys: a registered module is not reached by a scan, so no scan or solution key moves.
"""
import datetime
import functools
import importlib.util
from pathlib import Path
from typing import Callable, NamedTuple, Optional

DIR = Path(__file__).resolve().parent / "reasons"
FLAGS = ("unfiled_first", "newest_landed", "fix_landed", "blanket", "solution_fix", "kept", "solution", "corrects")


class Reason(NamedTuple):
    text: str
    rank: int
    unfiled_first: bool = False
    newest_landed: bool = False
    fix_landed: bool = False
    blanket: bool = False
    solution_fix: bool = False
    kept: bool = False
    # solution: its read links or reads the answers of a filed puzzle lacking them (a solution heading or winners read, a
    # grid read again); edition_queue.solution_unit leads the queue with such rereads and no cap holds them
    solution: bool = False
    # corrects: its reread only corrects answers the puzzle already holds (wrong, doubted, or read off another puzzle's grid);
    # it supplies none that are missing, so edition_queue.solution_unit does not lead the queue with it (Paul 12-06: scan reading
    # is for getting solutions, not for correcting held ones). Leave it False for a reread of a puzzle with answers blank or short.
    corrects: bool = False
    due: Optional[Callable] = None
    rescan: Optional[Callable] = None  # True: the row's stored scan is stale, scanned again (scan_current is False)
    # waits(pid, row): True while puzzle `pid` is listed for this reread and its source edition's ledger row (the slim
    # row of scan_queue.sources(): "readAt", no "inputs") was last read before the fix. The hint writer puts it off.
    waits: Optional[Callable] = None


#: {text: its module's REREAD stamp (None: the module names none)} of the registered reasons, filled by registered().
STAMPS = {}


@functools.lru_cache(maxsize=None)
def registered():
    """{file stem: Reason} of tools/reasons/*.py in name order."""
    out = {}
    for path in sorted(DIR.glob("*.py")):
        spec = importlib.util.spec_from_file_location(f"reasons_{path.stem}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        out[path.stem] = mod.REASON
        STAMPS[mod.REASON.text] = getattr(mod, "REREAD", None)
    return out


def _utc(stamp):
    """`stamp` (an ISO time, "Z" or an offset; none given: UTC) as a datetime, or None when it is not one."""
    try:
        t = datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)


def answered_since(reason, row):
    """Whether `reason` (an answers-only fix: solution_fix) has been answered for `row`, a full_row copy of a row whose last
    read was answers-only ("answersOnlyAt": when). That read ran the reason's code over the row's solution grid, which is all
    the reason asks of a page, so the row's last FULL read (which the copy shows, read before the stamp) no longer makes the
    reason due. 12-06, 06:00-09:30 UTC: 43 of the 179 editions read for "held puzzle's blank lights" came back for a second
    read, a whole one (an answers-only read that finds nothing falls to the full read), and 2 of the 44 such repeats from
    08:00 UTC wrote an answer.
    Not for a row that is its own last read (no "answersOnlyAt") nor for a reason that is not an answers-only one: its read
    is a full one, which a later answers-only read does not stand in for."""
    if not reason.solution_fix or not row.get("answersOnlyAt"):
        return False
    registered()  # fills STAMPS
    at, stamp = _utc(row["answersOnlyAt"]), _utc(STAMPS.get(reason.text))
    return at is not None and stamp is not None and at >= stamp


def of(flag):
    """The texts of the registered reasons with `flag` set (one of FLAGS), in order."""
    if flag not in FLAGS:
        raise KeyError(flag)
    return tuple(r.text for r in registered().values() if getattr(r, flag) or (flag == "kept" and r.unfiled_first))


def ranks():
    """{text: rank} of every registered reason."""
    return {r.text: r.rank for r in registered().values()}


def due(row):
    """The text of the first registered reason whose `due(row)` holds, or None. Of the row as given: a row whose last
    read kept the held clues (answers-only, held-whole) is also asked as of its last full read by
    file_archive_org_puzzles.fix_reason (edition_commit.full_row), which calls this twice; the second time an answers-only
    reason whose answers-only read already ran since its stamp (answered_since) is not asked again."""
    for r in registered().values():
        if r.due is not None and not answered_since(r, row) and r.due(row):
            return r.text
    return None


def rescans(row):
    """Whether a registered reason's `rescan(row)` holds: the row's scan is read again (file_archive_org_puzzles.scan_current)."""
    return any(r.rescan is not None and r.rescan(row) for r in registered().values())


def waiting(pid, row):
    """The text of the first registered reason whose `waits(pid, row)` holds, or None: puzzle `pid` is listed for a reread
    its source edition's ledger `row` (scan_queue.sources(): readAt only, cheap) has not had yet. Done the moment the
    edition's row is read after the reason's REREAD stamp, the same test as its `due`."""
    for r in registered().values():
        if r.waits is not None and r.waits(pid, row):
            return r.text
    return None
