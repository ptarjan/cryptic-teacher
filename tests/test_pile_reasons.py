#!/usr/bin/env python3
"""tools/pile_reasons.py: a pile whose every puzzle has a reason checks itself; one with a puzzle left over asks its
room about that one; a line that stands still explains nothing."""
import datetime

import _path  # puts tools/ on sys.path
import pile_reasons as pr
import pile_track as pt

assert _path
T, HOUR = 1_800_000_000, 3600
DAY = datetime.date.fromtimestamp(T)


def fact(series, solved=False, **more):
    partial = more.pop("partial", False)
    return {"row": {"series": series, "hasSolutions": solved, "modelPartial": partial}, **more}


FACTS = {"tls-1": fact("tls"), "tls-2": fact("tls"), "tls-3": fact("tls", partial=True, again=False), "tls-4": fact("tls"),
         "tls-5": fact("tls", solved=True), "tls-6": fact("tls"), "book-1": fact("book", record=True)}
FAILED = {"annotate": {"tls-2": {"reason": "HELD rare form"}}, "solve": {"tls-5": {"reason": "x"}}}
HOLDS = {"tls-4": (DAY, "blank clue", True)}


def hints(state, now=T, queue=frozenset({"tls-1", "tls-5"}), failed=FAILED, holds=HOLDS, made=T):
    return pr.of_hints(state, now, (made, FACTS, ["genius-7"]), queue, failed, holds, lambda pid: False, {})


state = {}
found, at = hints(state)
assert at == T and found == {
    "tls/answers": {"tls-1": "queue", "tls-2": "tried", "tls-3": "blank", "tls-4": "held", "tls-6": "join"},
    "tls/hints": {"tls-5": "queue"}, "genius/answers": {"genius-7": "notready"}}, found
# To join the queue "soon" is a reason for a time only, and a lost reason or an ended hold is none.
later = T + pr.JOIN_MAX
assert hints(state, later, made=later)[0]["tls/answers"]["tls-6"] is None
lost = {"annotate": {"tls-2": {"reason": "original reason lost; x"}}}
assert hints({}, failed=lost)[0]["tls/answers"]["tls-2"] is None
assert hints({}, holds={"tls-4": (DAY - datetime.timedelta(1), "x", True)})[0]["tls/answers"]["tls-4"] == "join"
# Old judgements, or a burn that writes no queue, say nothing.
assert hints({}, made=T - pr.OLD - 1) is None and hints({}, queue=None) is None


# A clue the cut judgement holds is a reason for an unanswered puzzle, and for an answered one only with more
# doubts than a run withholds, or with a neighbour's words run into a clue unless it owes others alone; a page asked for
# again is one too, and a recorded reason comes first.
cut = {"found": {"1-across": "x"}}
many = {"found": dict.fromkeys(("1-across", "2-down", "3-across", "4-down"), "x")}
splice = {"found": {}, "spliced": {"9-down": "x"}}
held = {"tls-2": fact("tls", cut=cut), "tls-7": fact("tls", cut=cut), "tls-8": fact("tls", solved=True, cut=cut),
        "tls-9": fact("tls", solved=True, cut=many), "tls-10": fact("tls", solved=True, cut=splice),
        "tls-11": fact("tls", solved=True, apart=True), "tls-12": fact("tls", solved=True, cut=splice, apart=True)}
assert pr.of_hints({}, T, (T, held, []), frozenset(), FAILED, {}, lambda pid: False,
                   {"tls-11": "scan"})[0] == {
    "tls/answers": {"tls-2": "tried", "tls-7": "misread"}, "tls/hints": {
        "tls-8": "join", "tls-9": "misread", "tls-10": "misread", "tls-11": "scan", "tls-12": "join"}}
assert "misread" not in pr.MOVING


def piles(**more):
    return {"piles": {"tls/answers": {"n": 9, "work": T, "done": T, "until": T - 1, **more}}, "moves": [[T + 5, "tls/answers", 2]]}


# Every puzzle accounted for: reason, check and size are written. What moved after the judgement stands on top of it.
state, name = piles(), "tls/answers"
pr.settle(state, T + 10, [name], (found, T), lambda n: True)
pile = state["piles"][name]
assert (pile["n"], pile["sized"], pile["checked"]) == (7, 7, T + 10) and pile["until"] > T + 10 and pile["estimated"], pile
assert "1 in the hint writer's queue" in pile["why"] and "open" not in pile
pr.settle(state, T + 20, [name], (found, T), lambda n: True)
assert pile["n"] == 7 and state["moves"][1:] == [[T, name, -2]], "a size put right is not added again by the next check"
# No such reason while the worker, or this pile, stands still.
for state, moving in ((piles(), False), (piles(done=T - pr.STILL), True)):
    pr.settle(state, T + 10, [name], (found, T), lambda n, moving=moving: moving)
    assert "why" not in state["piles"][name]
# One left over: the pile keeps no reason of ours and names it; once the room has answered it is not asked about again.
odd = {name: {**found[name], "tls-9": None}}
state = piles(why="old")
pr.settle(state, T + 10, [name], (odd, T), lambda n: True)
pile = state["piles"][name]
assert pile["open"] == ["tls-9"] and pile["why"] == "old" and "tls-9" in pt.only(pile)
pr.answered(pile, T + 20)
pr.settle(state, T + 30, [name], (odd, T), lambda n: True)
assert "1 looked at by hand" in pile["why"] and not pt.only(pile), pile
pr.settle(state, T + 30 + pr.HAND + 10 * HOUR, [name], (odd, T), lambda n: True)
assert pile["open"] == ["tls-9"]

# The download piles, by print date, known or worked out.
ITEMS = [["tls", n, "download", "gale/x", dates, guess] for n, dates, guess in (
    (1, ["1990-01-05"], None), (2, [], "1990-01-12"), (3, ["1990-01-19"], None), (4, [], "1990-01-26"), (5, [], None),
    (6, ["1990-02-09"], None))] + [["tls", 7, "reread", "gale/y", [], None]]
state = {}
pr.note_gale(state, [{"paper": "tls", "key": d, "said": s, "at": T} for d, s in (("1990-01-12", "came"), ("1990-01-19", "none"))])
pages = pr.of_pages(state, T, {"tls": {"6": "read"}}, pt.gale_paper, ITEMS,
                    {"tls/1990-01-05", "tls/1990-01-19"}, {"tls/1990-01-26"})[0]
assert pages == {"tls/download": {"tls-1": "line", "tls-2": "came", "tls-3": None, "tls-4": "error", "tls-5": None}}, pages
assert pr.of_pages(state, T + pr.READ_MAX, {}, pt.gale_paper, ITEMS, set(), set())[0]["tls/download"]["tls-2"] is None
assert pt.gale_paper("TLSH", "1990-01-05", "page-28") == "tls"
print("ok")
