#!/usr/bin/env python3
"""The order of the planner's queue: what is pinned at its head (indicator cover, first issues, small and priority
series, requests, tags, redo tails), and which cold solves wait."""
import datetime as dt
import json
from pathlib import Path
import sys
import time

import _path  # puts tools/ on sys.path
from _check import report, wrong
from _planner import _dated, _row
import prereset_plan as pp

A, B = ("anagram", "UPSIDEDOWN"), ("reversal", "UP")
# queue, {puzzle: pairs its blog gives}, {unlinked pair: clues}, pinned -> order
COVERS = [
    # a puzzle covering an unlinked indicator jumps the queue
    (["new", "mid", "old"], {"old": {A}}, {A: 5}, (), ["old", "new", "mid"]),
    # once annotated the pair is linked, so it no longer counts: nothing jumps
    (["new", "mid", "old2"], {"old2": {A}}, {}, (), ["new", "mid", "old2"]),
    # one common indicator beats two rare ones
    (["a", "b", "c"], {"b": {A}, "c": {B, ("hidden_word", "IN")}},
     {A: 10, B: 1, ("hidden_word", "IN"): 1}, (), ["b", "c", "a"]),
    # a pair counts once: the second puzzle giving only it stays in place
    (["a", "b", "c"], {"b": {A}, "c": {A}}, {A: 5}, (), ["b", "a", "c"]),
    # ties keep queue order (newest first)
    (["a", "b", "c"], {"b": {A}, "c": {B}}, {A: 3, B: 3}, (), ["b", "c", "a"]),
    # puzzles a lockout cut off still resume first
    (["r", "a", "b"], {"b": {A}}, {A: 5}, ("r", "gone"), ["r", "b", "a"]),
]


def cover_self_test():
    """covers' cases, and the key both sides of the match are spelled in."""
    import indicator_cover
    from indicator_keys import indicator_key
    for queue, pairs_of, weight, pinned, want in COVERS:
        got, _ = indicator_cover.order(queue, pairs_of, weight, pinned)
        if wrong(got != want):
            print(f"FAIL cover {queue} with {pairs_of}: {got} (want {want})", file=sys.stderr)
    # indicators.json keys "upside-down" as one word; so must the lookup
    for phrase, want in [("upside-down", "UPSIDEDOWN"), ("So-called", "SOCALLED"),
                         ("it’s off", "ITS OFF")]:
        if wrong(indicator_key(phrase) != want):
            print(f"FAIL indicator_key({phrase!r}) = {indicator_key(phrase)!r} (want {want!r})",
                  file=sys.stderr)


# (queue, pinned) -> pinned after first_issues()
FIRST_CASES = [
    # a series' No 1 goes ahead of newer puzzles, behind a cut-off resume
    (["cryptic-30000", "everyman-1", "quiptic-2"], ["r"], ["r", "everyman-1"]),
    # the declared first issue counts, a 1 under a renumbering does not
    (["timesclub-1", "timesclub-20000"], [], ["timesclub-20000"]),
    # no first issue where the number is a date, a reprint or a book position
    (["metro-9516", "globeandmail-1", "book-1001", "book-1"], [], []),
    # pinned once, not twice
    (["listener-1"], ["listener-1"], ["listener-1"]),
]


def first_self_test():
    # each series' 10 oldest go first, oldest first behind pinned, so 1967
    # outranks 2026; the 11th oldest keeps its queue place, as does the undated
    rows = [_dated(f"times-{i}", f"1974-01-{i:02}") for i in range(1, 12)]
    rows += [_dated("canberra-3", "1967-02-01"), _dated("cryptic-30000", "2026-09-01")]
    queue = ["cryptic-30000", "nodate-1"] + [f"times-{i}" for i in range(11, 0, -1)] + ["canberra-3"]
    got = pp.oldest_per_series(queue, ["r"], rows)
    want = ["r", "canberra-3"] + [f"times-{i}" for i in range(1, 11)] + ["cryptic-30000"]
    if wrong(got != want):
        print(f"FAIL oldest_per_series = {got} (want {want})", file=sys.stderr)
    # The 10 are the series' oldest on file, not the oldest left in the queue:
    # annotating times-1..3 must not pull times-11 up, else the burn walks
    # every series oldest-first, 10 at a time.
    done = [dict(r, annotated=r["id"] in ("times-1", "times-2", "times-3")) for r in rows]
    got = pp.oldest_per_series([q for q in queue if q not in ("times-1", "times-2", "times-3")],
                            [], done)
    want = ["canberra-3"] + [f"times-{i}" for i in range(4, 11)] + ["cryptic-30000"]
    if wrong(got != want):
        print(f"FAIL oldest_per_series slides as the oldest are annotated: {got} (want {want})",
              file=sys.stderr)
    # a row the burn cannot take (no answers, clues unreadable) is not among the n
    blank = [dict(r, hasSolutions=False, clues={"present": 1, "total": 30})
             if r["id"] == "times-1" else r for r in rows]
    if wrong("times-11" not in pp.oldest_per_series(queue, [], blank)):
        print("FAIL oldest_per_series counts an untakeable puzzle among the n", file=sys.stderr)
    for queue, pinned, want in FIRST_CASES:
        got = pp.first_issues(queue, list(pinned))
        if wrong(got != want):
            print(f"FAIL first_issues({queue}, {pinned}) = {got} (want {want})", file=sys.stderr)


# cut-offs, showcase, No 1, 10 oldest, notable tags, then
# the rest round-robin newest first, whatever order the queue came in.
_HEAD_ROWS = ([_dated(f"cryptic-{22640 + i}", f"2002-{1 + i // 28:02}-{1 + i % 28:02}")
               for i in range(40)]
              + [_dated(f"times-{28780 + i}", f"2024-01-{1 + i:02}") for i in range(5)]
              + [_dated("quiptic-1", "1999-01-01"), _dated("cryptic-30128", "2026-09-30"),
                 _dated("everyman-4000", "2026-09-28")])


def head_self_test():
    # the queue as a re-plan hands it over: ascending, newly eligible at the back
    queue = sorted((r["id"] for r in _HEAD_ROWS), key=lambda i: int(i.rsplit("-", 1)[1]))
    queue.remove("cryptic-30128")
    queue.append("cryptic-30128")
    ordered, pinned, _ = pp.head_of_queue(queue, ["cryptic-22700"], _HEAD_ROWS,
                                       {"times-28782"}, {"cryptic-22670": ["unclued"]})
    oldest = [f"cryptic-{22640 + i}" for i in range(10)]
    want_pins = (["cryptic-22700", "times-28782", "quiptic-1"] + oldest
                 + [f"times-{28780 + i}" for i in (0, 1, 3, 4)] + ["everyman-4000", "cryptic-22670"])
    # oldest first across series: the cryptic's 2002 ten, the Times' 2024 four,
    # the everyman's only one
    if wrong(pinned != want_pins):
        print(f"FAIL head_of_queue pins {pinned} (want {want_pins})", file=sys.stderr)
    rest = [i for i in ordered if i not in pinned]
    if wrong(rest[:3] != ["cryptic-30128", "cryptic-22679", "cryptic-22678"]):
        print(f"FAIL head_of_queue's rest is not newest first: {rest[:3]}", file=sys.stderr)
    if wrong(sorted(ordered) != sorted(queue)):
        print("FAIL head_of_queue lost or added ids", file=sys.stderr)
    # an id the index lacks keeps its place at the back; a duplicate is kept
    got = pp.newest_first(["zz-1", "cryptic-22640", "cryptic-22641", "cryptic-22640"], _HEAD_ROWS)
    if wrong(got != ["cryptic-22641", "cryptic-22640", "cryptic-22640", "zz-1"]):
        print(f"FAIL newest_first = {got}", file=sys.stderr)


def requests_self_test():
    """The hand-request list: its queued ids go first, after a lockout's pins; an id
    drops once its puzzle is fully annotated, one partly hinted stays."""
    import tempfile
    rows = [_row("cryptic-1", "2026-01-01"), _row("cryptic-2", "2026-01-02"),
            _row("cryptic-3", "2026-01-03"), _row("cryptic-4", "2026-01-04", annotated=True),
            _row("cryptic-5", "2026-01-05", annotated=True, unannotated=2)]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "burn_requests.json"
        path.write_text('["cryptic-1", "cryptic-4", "cryptic-5", "cryptic-9"]')
        want = pp.requested(rows, path)
        if wrong(want != ["cryptic-1", "cryptic-5", "cryptic-9"]):
            print(f"FAIL requested = {want} (a fully annotated id drops, an unknown stays)", file=sys.stderr)
        queue = ["cryptic-1", "cryptic-2", "cryptic-3", "cryptic-5"]
        _, pinned, stages = pp.head_of_queue(queue, ["cryptic-3"], rows, asked=want)
        if wrong(pinned[:3] != ["cryptic-3", "cryptic-1", "cryptic-5"] or stages[5] != 2):
            print(f"FAIL head_of_queue with requests pins {pinned} at {stages} "
                  "(want lockout pin, then the requests in list order)", file=sys.stderr)
        path.write_text("not json")
        if wrong(pp.requested(rows, path)):
            print("FAIL an unreadable request list is not empty", file=sys.stderr)


def reread_pending_self_test():
    """A cold solve listed in reread_pending.txt goes after every other cold solve, an answered one stays, and a stale
    or missing file lists nothing."""
    import tempfile
    rows = [_row("cryptic-1", "2025-01-01", solved=False), _row("cryptic-2", "2025-01-02", solved=False),
            _row("cryptic-3", "2025-01-03"), _row("cryptic-4", "2025-01-04", solved=False)]
    ids = [r["id"] for r in rows]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "reread_pending.txt"
        path.write_text("cryptic-4\ncryptic-3\n", encoding="utf-8")
        listed = pp.reread_pending(str(path))
        if wrong(listed != {"cryptic-4", "cryptic-3"}):
            print(f"FAIL reread_pending read {sorted(listed)}", file=sys.stderr)
        plain = pp.head_of_queue(ids, [], rows)[0]
        got = pp.head_of_queue(ids, [], rows, pending=listed)[0]
        want = [i for i in plain if i not in ("cryptic-4",)] + ["cryptic-4"]
        if wrong(got != want or got[0] != "cryptic-3" or plain[0] != "cryptic-3"):
            print(f"FAIL head_of_queue pending {got} (want {want}: listed cold last, listed answered unmoved)",
                  file=sys.stderr)
        if wrong(pp.reread_pending(str(path), now=time.time() + pp.REREAD_PENDING_MAX_AGE + 60)):
            print("FAIL reread_pending read a file over 6 hours old", file=sys.stderr)
        if wrong(pp.reread_pending(str(Path(tmp) / "none.txt"))):
            print("FAIL reread_pending read a missing file", file=sys.stderr)


def mostly_order_self_test():
    """Among the cold solves, a recent puzzle keeps its lead, then come those released with most of their answers filed
    (`mostly`), a pending one of them too, then the rest in their order."""
    # _planner sets TODAY to 1950 so no fixture counts as recent; this one needs a recent puzzle.
    saved, pp.TODAY = pp.TODAY, dt.date(2026, 12, 1)
    try:
        return _mostly_order_failures()
    finally:
        pp.TODAY = saved


def _mostly_order_failures():
    rows = [_row(f"cryptic-{n}", day, solved=False)
            for n, day in ((1, "2020-01-01"), (2, "2020-01-02"), (3, "2020-01-03"), (4, pp.TODAY.isoformat()),
                           (5, "2020-01-05"))]
    ids = [r["id"] for r in rows]
    plain = pp.head_of_queue(ids, [], rows)[0]
    for mostly, pending in ((("cryptic-1",), ()), (("cryptic-1",), ("cryptic-1",)), (("cryptic-4", "cryptic-1"), ())):
        got = pp.head_of_queue(ids, [], rows, mostly=mostly, pending=pending)[0]
        want = ["cryptic-4", "cryptic-1"] + [i for i in plain if i not in ("cryptic-4", "cryptic-1")]
        if wrong(got != want or plain[0] != "cryptic-4"):
            print(f"FAIL head_of_queue mostly={mostly} pending={pending}: {got} (want {want}: the recent one, the mostly "
                  "answered, then the rest)", file=sys.stderr)


def cold_hold_self_test():
    """While cold solves are held, an answered puzzle is no cold start, a puzzle without answers is (clues-only,
    partly keyed or a model's partial solve), a hand request is not held, and a model's partial solve whose
    retry the solve ledger holds out is hinted round its blanks, not solved again. The re-plan drops the held ids
    but never a pin or a request. A puzzle on no hold list is free though no refresh has judged it."""
    import tempfile
    import solutions_wanted
    rows = [{"id": "a-1", "hasSolutions": True}, {"id": "a-2", "hasSolutions": False},
            {"id": "a-3", "hasSolutions": False, "partial": 2}, {"id": "a-4", "hasSolutions": False, "modelPartial": True},
            {"id": "a-5", "hasSolutions": False, "modelPartial": True}, {"id": "a-6", "hasSolutions": False},
            {"id": "a-9", "hasSolutions": False}]
    saved = solutions_wanted.COLD_HOLD
    with tempfile.TemporaryDirectory() as t:
        solutions_wanted.COLD_HOLD = Path(t) / "hold.tsv"
        solutions_wanted.COLD_HOLD.write_text("".join(f"a-{n}\t9999-01-01\twhy\n" for n in range(1, 7)), encoding="utf-8")
        try:
            got = pp.cold_hold(rows, ("a-6",), ("a-5",))
            # The launch's window (--cold-held-many): the same ids as the gate, a hand request let through, an id the
            # rows do not name judged on its own file.
            many = pp.cold_held_many(["a-1", "a-2", "a-6", "a-7", "a-8", "a-9"], rows, asked=("a-6",),
                                  unknown=lambda i: i == "a-7", solve=())
        finally:
            solutions_wanted.COLD_HOLD = saved
    if wrong(got != {"a-2", "a-3", "a-4"}):
        print(f"FAIL cold_hold {sorted(got)} (want a-2 a-3 a-4: a-1 answered, a-5 retry held out, a-6 asked, a-9 on no "
              "hold list and never judged by a refresh)", file=sys.stderr)
    rows = rows[:-1]
    free = pp.cold_let_go(rows, {"a-2"}, ("a-5",))
    if wrong(free != {"a-3", "a-4", "a-6"}):
        print(f"FAIL cold_let_go {sorted(free)} (want a-3 a-4 a-6: a-1 answered, a-2 held, a-5 retry held out)", file=sys.stderr)
    held = {}
    got = pp.waiting_ids(["a-1", "a-2", "a-3", "a-6"], ("a-3",), ("a-6",), held, cold=got | {"a-6"})
    if wrong(got != ["a-2"]):
        print(f"FAIL waiting_ids with cold {got} (want [a-2]: a-3 is a pin, a-6 a request, a-1 answered)", file=sys.stderr)
    if wrong(many != ["a-2", "a-7"]):
        print(f"FAIL cold_held_many {many} (want a-2 a-7: a-1 answered, a-6 asked, a-8 unknown but not held, a-9 unlisted)",
              file=sys.stderr)


def reread_waiting_self_test():
    """A puzzle listed for a solution reread is put off until its edition's ledger row is read after the fix, then
    back by itself; an unlisted one, a hand request and one with no ledger row are never put off."""
    ids = sorted(json.loads((pp.REPO / "tools" / "data" / "wrong_answers_unsure.json").read_text()))
    a, b = ids[0], ids[1]
    rows = [{"id": i} for i in (a, b, "nobody-1", "nobody-2")]
    old, new = {"readAt": "2000-01-01T00:00:00+00:00"}, {"readAt": "2099-01-01T00:00:00+00:00"}
    held = {a: ("archive", "e1", old), b: ("archive", "e2", old), "nobody-1": ("archive", "e3", old)}
    def read(pid):
        return dict(printed, id=pid)

    printed = {"solutions": {"origin": "published"}, "entries": [
        {"number": 1, "direction": "across", "solution": "TREACLE"}, {"number": 2, "direction": "down", "solution": "PASHA"}]}
    got = pp.reread_waiting(rows, (b,), held, read)
    if wrong(got != {a}):
        print(f"FAIL reread_waiting {sorted(got)} (want only {a}: {b} is a hand request, nobody-* unlisted or unread)",
              file=sys.stderr)
    # the re-plan's own cut: queued ids waiting on a reread leave, a pin and a request stay
    got = pp.waiting_ids([a, b, a, "nobody-1"], (a,), (), held, read=read)
    if wrong(got != [b]):
        print(f"FAIL waiting_ids {got} (want [{b}]: {a} is a pinned cut-off, a duplicate counts once)", file=sys.stderr)
    if wrong(pp.waiting_ids([a, b], (), (b,), held, read=read) != [a]):
        print("FAIL waiting_ids took a hand request off the queue", file=sys.stderr)
    # a cold solve let go waits on no reread; one still held does
    if wrong(pp.waiting_ids([a, b], (), (), held, read=read, free=(a,)) != [b] or pp.waiting_ids([a, b], (), (), held, read=read, cold=(a,), free=(b,)) != [a]):
        print("FAIL waiting_ids: a cold solve let go waited on a reread, or a held one did not wait", file=sys.stderr)
    held[a] = ("archive", "e1", new)
    if wrong(pp.reread_waiting(rows, (), held, read=read) != {b}):
        print(f"FAIL reread_waiting after {a}'s edition was read: {sorted(pp.reread_waiting(rows, (), held, read=read))} (want [{b}])",
              file=sys.stderr)
    # the hold ends where no answer is the printed grid's: the reread could change none of them
    model = {"origin": "model", "model": "opus", "date": "2026-12-05", "check": "2 entries"}
    for name, solutions, want in (
            ("a published grid", {"origin": "published"}, True),
            ("a published grid with one light read by hand", {"origin": "published", "hand": {"1-across": "2026-12-10"}}, True),
            ("a published grid all read by hand",
             {"origin": "published", "hand": {"1-across": "2026-12-10", "2-down": "2026-12-10"}}, False),
            ("a model's solve that kept a printed answer", dict(model, printed={"1-across": "TREACLE"}), True),
            ("a model's solve of every light", model, False),
            ("a write-up's answers", {"origin": "writeup", "blog": "fifteensquared", "url": "https://fifteensquared.net/x/",
                                      "date": "2014-01-03", "check": "2 entries"}, False)):
        got = pp.reread_waiting([{"id": b}], (), held, lambda pid, s=solutions: dict(printed, id=pid, solutions=s)) == {b}
        if wrong(got != want):
            print(f"FAIL reread_waiting: {name} {'waits' if got else 'does not wait'}", file=sys.stderr)
    # nor where the puzzle's own hints prove the printed answers: by wordplay, by two definitions, or by the letters crossed
    def grid(*notes):
        lights = [("across", y, w) for y, w in ((0, "TREACLE"), (2, "ELASTIC"))] + [("down", 0, "TEE")]
        return {"id": b, "solutions": {"origin": "published"}, "entries": [
            {"number": n, "direction": d, "length": len(w), "solution": w, "position": {"x": 0, "y": y},
             **({"annotation": note} if note else {})} for n, ((d, y, w), note) in enumerate(zip(lights, notes, strict=True), 1)]}
    parsed, twice, once = {"wordplay": {"op": "x"}}, {"definitions": [{}, {}]}, {"definitions": [{}]}
    for name, notes, want in (("every answer proved, one by its crossings", (parsed, twice, None), False),
                              ("a light one crossing checks", (parsed, None, parsed), True),
                              ("a hint of one definition proves nothing", (parsed, once, parsed), True),
                              ("no hint", (None, None, None), True)):
        if wrong((pp.reread_waiting([{"id": b}], (), held, lambda pid, p=grid(*notes): p) == {b}) != want):
            print(f"FAIL reread_waiting: {name}", file=sys.stderr)
    if wrong(pp.reread_waiting([{"id": b}], (), held, lambda pid: None) != {b}):
        print("FAIL reread_waiting let go a puzzle whose file it could not read", file=sys.stderr)
    if wrong(pp.newest_read(held) != new["readAt"] or pp.newest_read({}) != "never"):
        print("FAIL newest_read", file=sys.stderr)


def recent_self_test():
    today = dt.date(2026, 10, 20)
    rows = [_dated("a-1", "2026-10-01", True), _dated("a-2", "2026-09-01"),
            _dated("a-3", "2026-10-10"), _dated("a-4", "2025-10-19"),
            _dated("a-5", "2025-10-21", True), _dated("a-6", "2026-10-15"), _dated("a-7", "2026-11-30")]
    queue = ["a-1", "a-3", "a-2", "a-5", "a-6", "a-4", "a-7"]
    got = pp.recent_first(queue, ["a-6"], rows, today)
    # a hinted puzzle (a-1, a-5) is redo work, pinned earlier by redo_first
    want = (["a-6", "a-3", "a-2"], 2)
    if wrong(got != want):
        print(f"FAIL recent_first = {got} (want {want})", file=sys.stderr)


# known, acquired, filed, solved, hinted; an older day that must not be read
_SMALL_DAYS = {
    "2026-10-10": {"times": [10, 10, 10, 10, 0]},
    "2026-10-11": {"genius": [279, 40, 40, 40, 40],        # nothing left to hint
                   "timesclub": [280, 98, 131, 126, 130],  # nearly done, fewest left
                   "quiptic": [1403, 1600, 1600, 1600, 1500],  # nearly done though big
                   "nation": [3529, 429, 257, 190, 167],   # small, fewer left, not near
                   "dimmy": [300, 50, 50, 50, 10],         # known under 500
                   "tls": [1183, 48, 48, 40, 45],
                   "book": [4181, 2737, 1100, 225, 215],
                   "everyman": [4173, 1207, 1207, 1206, 1065],
                   "metro": [None, None, 76, 76, 70],      # no ledger: filed decides
                   "canberra": [4454, 458, 458, 213, 204],  # LAST stays last
                   "toughie": [3772, 3606, 3606, 3567, 651],
                   "times": [29893, 8760, 9714, 4463, 2261]},
}


def small_self_test():
    want = ["timesclub", "tls", "metro", "quiptic", "everyman", "dimmy", "nation", "book"]
    if wrong(pp.small_series(_SMALL_DAYS) != want):
        print(f"FAIL small_series = {pp.small_series(_SMALL_DAYS)} (want {want})", file=sys.stderr)
    if wrong(pp.small_series({}) != []):
        print("FAIL small_series with no history is not empty", file=sys.stderr)
    # finish-off (owner 10-22): under FINISH_OFF unhinted, fewest first; none
    # left, LAST and the big ones stay out
    want = ["timesclub", "tls", "metro", "dimmy", "nation", "quiptic", "everyman"]
    if wrong(pp.finish_off_series(_SMALL_DAYS) != want or pp.finish_off_series({}) != []):
        print(f"FAIL finish_off_series = {pp.finish_off_series(_SMALL_DAYS)} (want {want})",
              file=sys.stderr)
    # those series lead the recent tier: after the lockout pin and a hand
    # request, before a recent cryptic, and counted in stages[9]
    frows = [_dated("cryptic-1", "2026-10-01"), _dated("tls-5", "2020-01-01"),
             _dated("tls-6", "2021-01-01"), _dated("book-7", "1990-01-01")]
    _, pinned, stages = pp.head_of_queue(["cryptic-1", "tls-5", "tls-6", "book-7"], ["r"], frows,
                                      asked=["book-7"], finish=["tls"])
    want = ["r", "book-7", "tls-6", "tls-5", "cryptic-1"]
    if wrong(pinned != want or stages[9] != 2):
        print(f"FAIL head_of_queue finish off pins {pinned} at {stages} (want {want})",
              file=sys.stderr)
    # owner 10-22: a finish-off puzzle on the failure ledger (tls-6) or without
    # answers (tls-4) is not lifted; it stays where the normal ordering puts it
    xf = frows + [_dated("tls-4", "2019-01-01")]
    xf[-1]["hasSolutions"] = False
    _, pinned, stages = pp.head_of_queue(["cryptic-1", "tls-5", "tls-6", "book-7", "tls-4"], [], xf,
                                      finish=["tls"], tried={"tls-6"})
    if wrong(pinned[:1] != ["tls-5"] or stages[9] != 1 or "tls-4" in pinned[:1] or "tls-6" in pinned[:1]):
        print(f"FAIL head_of_queue finish off lifts {pinned} at {stages} (want tls-5 only)",
              file=sys.stderr)
    # the priority series' newest answered puzzles (PRIORITY_SERIES) lead everything
    # but the lockout pin and hand requests, newest first, ahead of the finish-off
    # and recent tiers; the window is the newest N answered, annotated rows included
    mrows = [dict(_dated(f"metro-{n}", f"2026-03-{n:02d}"), series="metro", hasSolutions=True)
             for n in range(1, 6)]
    mrows[4]["annotated"] = True
    mrows[0]["hasSolutions"] = False
    orows = frows + mrows
    ids = [r["id"] for r in orows if r["id"] != "metro-5"]
    _, pinned, stages = pp.head_of_queue(ids, ["r"], orows, asked=["book-7"], finish=["tls"])
    if wrong(pp.priority_ids(orows, {"metro": 3}) != ["metro-5", "metro-4", "metro-3"]):
        print(f"FAIL priority_ids = {pp.priority_ids(orows, {'metro': 3})}", file=sys.stderr)
    want = ["r", "book-7", "metro-4", "metro-3", "metro-2", "tls-6", "tls-5"]
    if wrong(pinned[:7] != want or stages[10] != 3 or stages[9] != 2 or "metro-1" in pinned):
        print(f"FAIL head_of_queue priority series pins {pinned} at {stages} (want {want} first)",
              file=sys.stderr)
    # the small series go right behind the cut-offs, ahead of showcase and the
    # 10 oldest, series by series, newest first inside each
    rows = [_dated("cryptic-1", "2026-01-01"), _dated("cryptic-2", "2026-01-02"),
            _dated("tls-5", "2020-01-01"), _dated("tls-6", "2021-01-01"),
            _dated("book-7", "1990-01-01")]
    _, pinned, stages = pp.head_of_queue(["cryptic-1", "cryptic-2", "tls-5", "tls-6", "book-7"], ["r"], rows,
                                      {"cryptic-2"}, small=["tls", "book"])
    want = ["r", "tls-6", "tls-5", "book-7", "cryptic-2", "cryptic-1"]
    if wrong(pinned != want or stages[0] != 4):
        print(f"FAIL head_of_queue with small series pins {pinned} at {stages} (want {want})",
              file=sys.stderr)
    # partly hinted puzzles go right behind the cut-offs, ahead of the small
    # series, fewest clues missing first (owner 10-15)
    prows = [dict(r, unannotated={"cryptic-1": 5, "book-7": 2}.get(r["id"], 0)) for r in rows]
    _, pinned, stages = pp.head_of_queue(["cryptic-1", "cryptic-2", "tls-5", "tls-6", "book-7"], ["r"], prows,
                                      {"cryptic-2"}, small=["tls", "book"])
    want = ["r", "book-7", "cryptic-1", "tls-6", "tls-5", "cryptic-2"]
    if wrong(pinned != want or stages[4] != 0 or stages[6] != 2):  # both are tails: counted there
        print(f"FAIL head_of_queue with partly hinted pins {pinned} at {stages} (want {want})",
              file=sys.stderr)
    # tails (a bag leader and its members) lead the partly hinted: a 1-missing
    # puzzle awaiting a preamble and an 11-missing one (past clue_bag.MAX_DUE) are not tails, so they
    # follow the 5-, 4- and 3-missing tails (in queue order); a pin stays ahead of all
    miss = {"cryptic-1": 11, "cryptic-2": 1, "tls-5": 5, "tls-6": 4, "book-7": 3}
    trows = [dict(r, unannotated=miss[r["id"]], awaitsPreamble=r["id"] == "cryptic-2")
             for r in rows]
    _, pinned, stages = pp.head_of_queue(["cryptic-1", "cryptic-2", "tls-5", "tls-6", "book-7"], ["r"],
                                      trows)
    want = ["r", "book-7", "tls-6", "tls-5", "cryptic-2", "cryptic-1"]
    if wrong(pinned != want or stages[6] != 3):
        print(f"FAIL head_of_queue tails first pins {pinned} (want {want})", file=sys.stderr)
    # answered first (owner 10-21): a cold solve in the pinned head drops behind
    # the whole queue; the lockout pin and a hand request stay in front
    arows = [dict(r, hasSolutions=r["id"] not in ("tls-6", "cryptic-1", "cryptic-2")) for r in rows]
    ordered, pinned, _ = pp.head_of_queue(["cryptic-1", "cryptic-2", "tls-5", "tls-6", "book-7"], ["tls-6"],
                                       arows, small=["tls", "book"], asked=["cryptic-1"])
    if wrong(pinned[:2] != ["tls-6", "cryptic-1"] or "cryptic-2" in pinned or ordered[-1] != "cryptic-2"):
        print(f"FAIL head_of_queue answered first pins {pinned}, queue {ordered}", file=sys.stderr)
    # the round-robin rest too: an unpinned cold solve drops behind every
    # answered puzzle
    xrows = arows + [_dated("extra-1", "2025-01-01"), dict(_dated("extra-2", "2025-01-02"), hasSolutions=False)]
    ordered, _, _ = pp.head_of_queue(["cryptic-1", "cryptic-2", "tls-5", "tls-6", "book-7", "extra-1", "extra-2"],
                                  ["tls-6"], xrows, small=["tls", "book"], asked=["cryptic-1"])
    cold_ids = {"cryptic-2", "extra-2"}
    if wrong(set(ordered[-2:]) != cold_ids or cold_ids & set(ordered[:-2]) or len(ordered) != 7):
        print(f"FAIL head_of_queue cold rest last: {ordered}", file=sys.stderr)


def reannotate_self_test():
    """The shape re-annotation tier stays LAST in backlog(), behind un-hinted
    puzzles; head_of_queue pins its redo tails (a few clues due) at the head."""
    import tempfile

    import shape_queue
    real = shape_queue.PATH
    rows = [_row("times-100", "2026-09-30", annotated=True),     # listed, newest of all
            _row("times-90", "2026-09-01"),
            _row("quiptic-5", "2026-08-01", annotated=True),     # listed
            _row("azed-7", "2020-01-01"),
            _row("times-95", "2026-09-15", annotated=True),      # hinted, not listed
            _row("times-99", "2026-09-29", annotated=True, unannotated=2)]
    rows[-1]["annotated"] = False                                # partly hinted
    with tempfile.TemporaryDirectory() as tmp:
        shape_queue.PATH = Path(tmp) / "shape_reannotate.json"
        shape_queue.PATH.write_text(json.dumps([
            {"id": "times-100#1a", "reason": "x"}, {"id": "quiptic-5#2d", "reason": "y"},
            {"id": "quiptic-5#3d", "reason": "z", "tried": True}]))
        try:
            got = [p["id"] for p in pp.backlog(rows)]
            if wrong(set(got[-2:]) != {"times-100", "quiptic-5"} or set(got[:-2]) != {"times-90", "azed-7", "times-99"}):
                print(f"FAIL backlog tier = {got} (want the listed puzzles last)", file=sys.stderr)
            if wrong("times-95" in got):
                print("FAIL backlog queued a hinted puzzle that is not listed", file=sys.stderr)
            shuffled = ["quiptic-5", "times-100", "azed-7", "times-90", "times-99"]
            got, pinned, _ = pp.head_of_queue(shuffled, [], rows, tagged=["times-100"], small=["quiptic"])
            # owner 10-17: a listed puzzle with a few clues due is a redo tail, so it
            # is pinned at the head (bagged); backlog() above still queues it last.
            if wrong(sorted(got) != sorted(shuffled) or not {"times-100", "quiptic-5"} <= set(pinned)):
                print(f"FAIL head_of_queue tier = {got}, pinned {pinned} (the listed redo tails are pinned)",
                      file=sys.stderr)
            # owner 12-04: the redo puzzles lead, the partly hinted
            # (merely missing) times-99 follows them
            if wrong(set(pinned[:2]) != {"times-100", "quiptic-5"} or pinned[2:3] != ["times-99"]):
                print(f"FAIL redo tails not first: {pinned}", file=sys.stderr)
            # a lockout's pin still resumes first
            if wrong(pp.head_of_queue(shuffled, ["times-100"], rows)[1][:1] != ["times-100"]):
                print("FAIL a lockout-pinned listed puzzle did not resume first", file=sys.stderr)
        finally:
            shape_queue.PATH = real


def redo_pin_self_test():
    """redo_first: the redo puzzles, tails or not, go right after the
    cut-offs and requests."""
    import shape_queue
    real = shape_queue.PATH
    import tempfile
    rows = ([_row(f"n-{i}", "2026-01-01") for i in range(12)]
            + [_row(f"s-{i}", "2026-01-01", annotated=True) for i in range(3)])
    rows[-1]["clues"] = {"present": 27, "total": 28}    # s-2 is no bag tail
    rows.append(dict(_row("s-9", "2026-01-01", annotated=True), style=True))
    ordered = [f"n-{i}" for i in range(12)] + [f"s-{i}" for i in range(3)] + ["s-9"]
    with tempfile.TemporaryDirectory() as tmp:
        shape_queue.PATH = Path(tmp) / "shape_reannotate.json"
        shape_queue.PATH.write_text(json.dumps(
            [{"id": f"s-{i}#1a", "reason": "x"} for i in (0, 1, 2, 9)]))
        try:
            # owner 12-04: redo puzzles, tails or not, follow the lockout pin and
            # the request and lead every new hint; a `style` one stays out
            _, pinned, stages = pp.head_of_queue(ordered, ["n-5"], rows, asked=["n-7"])
            if wrong(pinned[:5] != ["n-5", "n-7", "s-0", "s-1", "s-2"] or stages[8] != 3 \
                    or "s-9" in pinned):
                print(f"FAIL redo puzzles not pinned right after the requests: {pinned} at {stages}",
                      file=sys.stderr)
        finally:
            shape_queue.PATH = real


# (queue, pinned, {id: notable tags}) -> pinned after promote()
TAG_CASES = [
    (["a", "b", "c"], [], {"c": ["special-rules"]}, ["c"]),
    # queue order among the tagged, behind what was already pinned
    (["a", "b", "c", "d"], ["r"], {"d": ["unclued"], "b": ["triple-pangram"]}, ["r", "b", "d"]),
    # pinned once, not twice
    (["a", "b"], ["b"], {"b": ["alphabetical"]}, ["b"]),
    # a tagged puzzle not in the queue (already annotated) is not queued
    (["a"], [], {"z": ["asymmetric"]}, []),
]


def tag_self_test():
    """promote()'s cases, and tagged_puzzles() reading tags off an index:
    common tags dropped, unlisted rows read, a missing index read as none."""
    import tempfile
    for queue, pinned, tagged, want in TAG_CASES:
        got = pp.promote(queue, list(pinned), tagged)
        if wrong(got != want):
            print(f"FAIL promote({queue}, {pinned}, {tagged}) = {got} (want {want})", file=sys.stderr)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "index.json")
        path.write_text(json.dumps({"puzzles": [
            {"id": "p", "tags": ["pangram"]}, {"id": "b", "tags": ["barred"]},
            {"id": "d", "tags": ["double-pangram", "barred"]}, {"id": "n"}],
            "unlisted": [{"id": "u", "tags": ["unclued"]}]}))
        got = pp.tagged_puzzles(path)
        want = {"d": ["double-pangram"], "u": ["unclued"]}
        if wrong(got != want):
            print(f"FAIL tagged_puzzles = {got} (want {want})", file=sys.stderr)
        if wrong(pp.tagged_puzzles(Path(tmp, "missing.json")) != {}):
            print("FAIL tagged_puzzles of a missing index is not empty", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(report("planner queue", globals()))
