"""NUMBERED_PAST: the window on the heading row over the title is reached past the optional share while no window gives a puzzle.
Made-up reads, no page read.

Run: python tests/test_numbered_past.py"""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
import fix_reasons

assert _path

REFUSED = {"refused": "no reading parses", "cause": "no-reading-parses"}
NUMBERED = ("numbered", None)


def run(alt_list, spent_after=1):
    """The window kinds read, in order, for a page offered `alt_list` whose share is gone after `spent_after` windows."""
    read = []

    def fake_read(d, found, hit, solutions, vlm_for, alt, alts, lent=None, defer=False):
        if alts is not None:
            alts.extend(alt_list)
        else:
            read.append(alt[0])
        return {**REFUSED}, None

    names = ("_read_page", "hang_blank", "quarter_plain_short", "first_clue_cut", "indy_blank_clue", "glue_suspect",
             "ring_refused", "optional_spent")
    saved = {n: getattr(fa, n) for n in names}
    unanswered = fa.vlm.unanswered
    fa._read_page = fake_read
    fa.hang_blank = fa.quarter_plain_short = fa.first_clue_cut = fa.indy_blank_clue = fa.glue_suspect = fa.ring_refused = \
        lambda *a, **k: False
    fa.optional_spent = lambda grown=False: len(read) >= spent_after
    fa.vlm.unanswered = lambda: 0
    try:
        fa._read_best_windows(None, {}, {}, [], vlm_for=False)
    finally:
        for n, f in saved.items():
            setattr(fa, n, f)
        fa.vlm.unanswered = unanswered
    return read


def test_the_numbered_window_behind_cut_windows_is_read():
    assert run([("lead", 7), ("neargrid", None), NUMBERED]) == ["lead", "numbered"]


def test_the_reason_is_due_only_with_no_lists_and_no_numbered_window():
    reason = fix_reasons.registered()["20261231_2359_zzzzzzzzzzzzzzzzz_numbered_past"]
    assert reason.text in fa.RANKS
    row = {"edition": "GaleTelegraph1964UKEnglish/1964-04-02", "inputs": "x", "readAt": "2026-10-01T00:00:00+00:00"}
    lost = {**REFUSED, "unparsed": {"ch": "no ACROSS and DOWN lists under the grid"}, "windowsRefused": {"lead": "quick-set"}}
    saved = fa.deferring_reason
    fa.deferring_reason = lambda r: None
    try:
        assert reason.due({**row, "verdicts": [lost]})
        assert not reason.due({**row, "verdicts": [{**lost, "windowsRefused": {"numbered": "quick-set"}}]})
        assert not reason.due({**row, "verdicts": [REFUSED]})
    finally:
        fa.deferring_reason = saved


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            print(name, fn() or "ok", flush=True)
