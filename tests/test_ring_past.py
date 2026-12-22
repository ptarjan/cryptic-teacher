"""RING_PAST: a window the optional share or the VLM cap cuts off is passed over, not the end of the window loop, while a ringed
window stands behind it; with none behind it the loop ends there as before. Made-up reads, no page read.

Run: python tests/test_ring_past.py"""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
import fix_reasons

assert _path

REFUSED = {"refused": "no reading parses", "cause": "no-reading-parses"}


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


def test_the_ringed_window_behind_a_cut_window_is_read():
    alts = [("titlequarters", None), ("titlequartersheads", None), (fa.RING_ALT, None), ("lead", 7)]
    assert run(alts) == ["titlequarters", fa.RING_ALT], run(alts)


def test_without_one_the_loop_ends_at_the_cut_window():
    alts = [("titlequarters", None), ("titlequartersheads", None), ("lead", 7)]
    assert run(alts) == ["titlequarters"], run(alts)


def test_the_reason_is_due_only_for_a_page_refused_with_no_ringed_window_read():
    reason = fix_reasons.registered()["20261231_2359_zzzzzzzzzzzzzzz_ringed_past_share"]
    assert reason.text in fa.RANKS and reason.rank == 2
    row = {"edition": "GaleTelegraph1941UKEnglish/1941-02-07", "inputs": "x", "readAt": "2026-10-01T00:00:00+00:00"}
    ringed = {**REFUSED, "windowsRefused": {"titlequarters": "no-reading-parses", fa.RING_ALT: "no-reading-parses"}}
    assert not reason.due({**row, "verdicts": [ringed]})
    assert not reason.due({**row, "verdicts": [{**REFUSED, "windowsRefused": {"lead": "no-reading-parses"}}]})
    saved = fa.deferring_reason
    fa.deferring_reason = lambda r: None
    try:
        assert reason.due({**row, "verdicts": [{**REFUSED, "windowsRefused": {"titlequarters": "quick-set"}}]})
    finally:
        fa.deferring_reason = saved


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            print(name, fn() or "ok", flush=True)
