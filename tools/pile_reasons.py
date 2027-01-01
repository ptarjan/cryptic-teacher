#!/usr/bin/env python3
"""Why each puzzle of a waiting pile waits, from what the hint writer and the archive downloader keep, so that
tools/pile_track.py asks a room only about the puzzles no code can account for.

    python3 tools/pile_reasons.py ftcryptic answers   # each reason, and the ids under it

answers, hints: the newest judgement of the puzzles still to hint (tools/burn_facts.py, made on a runner, at most HOURS
old), the burn's queue, the failures on record, the hold list. download, unlisted: a row a missing puzzle
(coverage.write_piles, nightly), the request line, and what the archive answered since (note_gale). Neither opens the
puzzle set. A reason that says "soon" is taken for a time only (JOIN_MAX, READ_MAX), and only while that work moves.
"""
import collections
import datetime
import gzip
import json
import os
import sys
from pathlib import Path

import set_aside

HOME = Path.home()
HOUR = 3600
HINTS, PAGES = ("answers", "hints"), ("download", "unlisted")
MISSING = Path(os.environ.get("COVERAGE_STATE", HOME / ".cache" / "coverage_ledger")) / "missing.json"
INBOX = HOME / ".cache" / "gale_inbox"
#: A line an edition of Gale pages, each with what the search for its grid found.
EDITIONS = HOME / ".cryptic-teacher" / "media-manifest" / "gale-editions.jsonl"
#: What a kept lookup of a date the archive has no issue of says (gale_docs.lookup).
NO_ISSUE = "Gale has no issue that day"
#: Judgements, and a queue file, older than this say nothing about now.
OLD = 3 * HOUR
JOIN_MAX = 6 * HOUR      # how long "joins the queue when it is next made" explains one puzzle
READ_MAX = 48 * HOUR     # and "its page came and is to be read"
STILL = 48 * HOUR        # a pile that finished none for this long is not explained by its place in a line
HAND = 24 * HOUR         # a puzzle a room was asked about and answered for is not asked about again before this
#: A failure on record that says nothing of the puzzle.
NO_REASON = ("original reason lost", "API Error")

#: {kind: what the reason says of its puzzles}, in the order it names them.
SAYS = {
    "queue": "in the hint writer's queue",
    "join": "added lately, to join the hint writer's queue when it is next made afresh",
    "tried": "put aside with a recorded reason",
    "held": "held back until a set date while their clues are checked",
    "blank": "hinted but for an answer no clue explains, and not asked for again",
    "short": "hinted but for an answer whose clue we do not hold, or that the write-up it came from leaves out",
    "numbers": "number puzzles, which the hint writer does not take",
    "intro": "waiting for their printed introduction",
    "clueless": "with too few of their clues printed or held to be solved from them",
    "notready": "of a kind we do not solve",
    "copy": "a copy of a puzzle that has its answers",
    "misread": "a clue looks misread, page to be reread",
    "scan": "waiting for the scan reader to read their page again",
    "solution": "waiting for the scan reader to read their solution page again",
    "correct": "waiting for a clue to be corrected by hand from the page",
    "line": "in the archive download line",
    "came": "downloaded, to be read",
    "nogrid": "downloaded, but the page shows no grid, so the rest of the issue is looked through for it",
    "error": "found, but the archive answers with an error and is asked again",
    "nopage": "asked for, and the archive lists no crossword in that issue",
    "noissue": "printed on a date the archive holds no issue of, so waiting for another copy",
    "hand": "looked at by hand lately",
}
#: The kinds that hold only while their worker moves.
MOVING = {"queue", "join", "line"}


def kinds_left(left):
    """{id: kind} of `left`, {why the index row alone keeps a puzzle out of the queue (prereset_plan.row_hold): [ids]}.
    A quotation quiz is in no pile, as it is complete without hints (puzzle_io.hints_complete); so is a number puzzle
    once solved, which of_hints leaves out."""
    import prereset_plan as plan
    says = {plan.NUMERICAL: "numbers", plan.NO_PREAMBLE: "intro", plan.TOO_FEW_CLUES: "clueless"}
    return {i: says.get(why, "notready") for why, ids in left.items() if why != plan.QUIZ for i in ids}


def read_facts():
    """(when they were made, {id: fact}, {id: kind} of those whose index row alone holds them) of the newest judgement here."""
    import burn_facts
    with gzip.open(burn_facts._kept(), "rt", encoding="utf-8") as f:
        head = json.loads(f.readline())
        facts = {pid: json.loads(fact) for pid, _, fact in (line.partition("\t") for line in f)}
    whole = head["whole"]
    return head["at"], facts, {**kinds_left(whole["left"]), **dict.fromkeys(whole.get("blank", ()), "short")}


def queue_files():
    import gitio
    runs = gitio.live_checkout(Path(__file__).resolve().parent.parent) / ".ct-runs" / "prereset_backfill"
    return [p for p in (runs / ".queue", runs / ".rows_queued") if p.exists()]


def read_queue(now, paused=None):
    """The ids the burn has: queued, running or lent to the cloud. None when it wrote none of it in OLD, unless it is
    `paused` (pause): what it had then it has still."""
    files = [p for p in queue_files() if paused or now - p.stat().st_mtime < OLD]
    return {i for p in files for i in p.read_text(encoding="utf-8").split()} if files else None


def pause(state, now, plan=None, until=None, since=None):
    """(since, until) while the burn's own pacer holds it at no runs (tools/burn_pace.py): since its queue was last
    made, until the time the pacer wrote down for its next start. None when it does not, or wrote no such time: a burn
    that merely starts nothing is not paused. A pause that has reached its end holds an hour more, the hour any pile has
    to show work in. `plan`, `until`, `since` are read off the burn's files."""
    if plan is None:
        import burn_pace
        import footprint
        import gitio
        import mem_gate
        plan = mem_gate.burn_state(now=now) or {}
        if plan.get("need") == 0 and (footprint.disk_short() or footprint.closed()):
            plan = {}   # no runs for want of disk or by the machine's hours: not the pacer's doing
        home = gitio.live_checkout()
        until = burn_pace.fill_by(burn_pace._read(home / burn_pace.FILL_BY), now)
        natural = burn_pace._read(home / burn_pace.NATURAL_ONLY)
        if until is None and burn_pace.natural_only(natural, now):
            until = float(natural)
        since = max((p.stat().st_mtime for p in queue_files()), default=None)
    if plan.get("need") == 0 and until and since:
        state["pause"] = [since, until]
        return since, until
    since, until = state.get("pause") or (0, 0)
    if until <= now < until + HOUR:
        return since, until + HOUR
    if now >= until:
        state.pop("pause", None)
    return None


def is_solved(pid):
    import puzzle_io
    import puzzle_paths
    path = puzzle_paths.find_listed(pid)
    return bool(path and puzzle_io.puzzle_is_solved(json.loads(path.read_text(encoding="utf-8"))))


def of_rereads(facts):
    """{id: kind} of the puzzles of `facts` prereset_plan.plan_backlog leaves out for a page, by its own rules."""
    import burn_facts
    import clue_cutoff
    import prereset_plan as plan
    import scan_queue
    judged = burn_facts.Judged({"commit": None, "at": None, "whole": {}}, facts)
    rows, asked = judged.rows(), scan_queue.open_requests()
    out = dict.fromkeys({r["id"] for r in asked} - plan.redo_apart(asked, rows, judged=judged) - plan.clue_doubts(asked, rows), "scan")
    out |= dict.fromkeys(plan.reread_waiting(rows, plan.requested(rows), change=judged.may_change), "solution")
    return out | dict.fromkeys([*clue_cutoff.unfixable(), *scan_queue.by_hand(scan_queue.BY_HAND)], "correct")


def of_hints(state, now, facts=None, queue=None, failed=None, holds=None, solved=is_solved, rereads=None, paused=None):
    """({pile: {id: kind, None for no reason}}, when that was so), or None when what it goes by is missing or old.
    While the burn is `paused` (pause) its queue is not made again, so the time a puzzle has to join it stands still."""
    if facts is None:
        import failed_inputs
        import solutions_wanted
        facts, queue = read_facts(), read_queue(now, paused)
        failed, holds = failed_inputs.load(), solutions_wanted.hold_lines()[0]
    at, facts, left = facts
    if queue is None or now - at > OLD:
        return None
    if rereads is None:
        rereads = of_rereads(facts)
    stood = max(now - max(state.get("looked", 0), paused[0]), 0) if paused else 0
    today, joins = datetime.date.fromtimestamp(now), {}
    waits = {pid: min(t + stood, now) for pid, t in state.get("joining", {}).items()}

    def kind(pid, fact, pile):
        if pid in queue:
            return "queue"
        if pid in holds and holds[pid][0] >= today:
            return "held"
        rows = [failed.get(k, {}).get(pid) for k in (("annotate", "solve") if pile == "answers" else ("annotate",))]
        said = [r.get("reason") or "" for r in rows if r]
        if any(s and not s.startswith(NO_REASON) for s in said):
            return "tried"
        if said:
            return None
        if fact["row"].get("modelPartial") and not fact.get("again"):
            return "blank"
        if fact.get("like_of"):
            return "copy"
        if pid in rereads:
            return rereads[pid]
        cut = fact.get("cut") or {}
        if cut.get("found") or cut.get("spliced"):
            import clue_cutoff
            import prereset_plan
            # As clue_cutoff.gate says it. An answered puzzle with few doubtful clues is hinted all the same.
            why = {**cut.get("found", {}), **({"*": clue_cutoff.SPLICE} if cut.get("spliced") else {})}
            if prereset_plan.cut_holds(why, pile == "hints", fact.get("apart")):
                return "misread"
        joins[pid] = waits.get(pid, now)
        return "join" if now - joins[pid] < JOIN_MAX else None
    out, later = collections.defaultdict(dict), set_aside.load_later()
    for pid, fact in facts.items():
        row = fact.get("row", {})
        if "record" in fact:   # held as its clues alone: the grid pile's
            continue
        if set_aside.on_site(pid, row.get("hasSolutions"), row.get("annotated"), row.get("later"), later):
            continue   # set aside: in no pile
        pile = "hints" if fact["row"].get("hasSolutions") else "answers"
        out[f"{fact['row']['series']}/{pile}"][pid] = kind(pid, fact, pile)
    for pid, why in left.items():
        done = solved(pid)
        # Solved, a number puzzle is finished (puzzle_io.hints_complete); unsolved, it is set aside.
        if why != "numbers" and not set_aside.on_site(pid, done, False, None, later):
            out[f"{pid.rsplit('-', 1)[0]}/{'hints' if done else 'answers'}"][pid] = why
    state["joining"], state["looked"] = joins, now
    return dict(out), at


def note_gale(state, events):
    """Keep what the archive last answered for each date: {"paper/date": [none, found or came, when]}."""
    said = state.setdefault("gale", {})
    for ev in events:
        if ev.get("said") and ev.get("paper"):
            said[f"{ev['paper']}/{ev['key']}"] = [ev["said"], ev["at"]]


def requested(paper_of, path=None):
    """{"paper/date"} of the request line. `paper_of(product, date, kind)`: pile_track.gale_paper."""
    try:
        words = (path or INBOX / "requests.txt").read_text(encoding="utf-8").split()
    except OSError:
        return set()
    out = set()
    for word in words:
        head, _, day = word.lstrip("!").rpartition("/")
        prod, _, kind = head.partition("/")
        if kind != "contents":   # downloads no page
            out.add(f"{paper_of(prod or 'TTDA', day, kind or None)}/{day}")
    return out


def gridless(paper_of, path=None):
    """{"paper/date"} whose every page searched for its grid had none, by the downloader's own judgement (EDITIONS'
    "how_page", an edition's last line)."""
    pages = {}
    try:
        with (path or EDITIONS).open(encoding="utf-8") as lines:
            for line in lines:
                if '"no lattice on ' not in line and '"how_page"' not in line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:   # half written
                    continue
                pages[row["edition"]] = row["sources"]
    except OSError:
        return set()
    out, seen = set(), set()
    for s in (s for sources in pages.values() for s in sources if s.get("prod") and s.get("date")):
        name = f"{paper_of(s['prod'], s['date'], s.get('kind'))}/{s['date']}"
        (out if str(s.get("how_page") or "").startswith("no lattice on ") else seen).add(name)
    return out - seen


def cached(state, names, paper_of, docs=None, at=None):
    """{name: "noissue" or "nopage"} of those of `names` whose kept lookup found nothing. note_gale forgets an answer in
    time; the lookup cache does not, but it is big: a name is looked up in it once a count of the missing (`at`)."""
    kept = state.setdefault("cached", {})
    if at is None:
        at = MISSING.stat().st_mtime
    if kept.get("at") != at:
        kept.clear()
        kept.update(at=at, says={})
    if names - kept["says"].keys():
        if docs is None:
            import gale_docs
            docs = gale_docs.load()
        kept["says"].update(dict.fromkeys(names))
        for key, e in docs.items():
            head, _, day = key.rpartition("/")
            prod, _, kind = head.partition("/")
            if e and "why" in e and kind != "report" and (name := f"{paper_of(prod, day, kind or None)}/{day}") in names:
                kept["says"][name] = "noissue" if e["why"] == NO_ISSUE else "nopage"
    return {n: kept["says"][n] for n in names if kept["says"].get(n)}


def of_pages(state, now, where, paper_of, items=None, asked=None, parked=None, bare=None, docs=None):
    """of_hints for the download piles, of the nightly rows whose puzzle is in the same pile still (`where`:
    pile_track.index). None before the first count that writes the rows. `bare`: gridless; `docs`: the lookup cache."""
    at = None if items is None else 0
    if items is None:
        try:
            items = json.loads(MISSING.read_text(encoding="utf-8"))["items"]
        except (OSError, ValueError, KeyError):
            return None
        try:
            docs = json.loads((INBOX / "broken.json").read_text(encoding="utf-8")).get("docs", ())
        except (OSError, ValueError):
            docs = ()
        asked, parked = requested(paper_of), {f"{paper_of(d['prod'], d['day'])}/{d['day']}" for d in docs}
        bare, docs = gridless(paper_of), None
    out, unsaid = collections.defaultdict(dict), {}
    for series, key, pile, _, dates, guess in items:
        days = {str(key), *dates, *([guess] if guess else ())}
        if pile not in PAGES or any(where.get(series, {}).get(d, pile) != pile for d in days):
            continue
        names = {f"{series}/{d}" for d in days}
        said = [state.get("gale", {}).get(n) for n in names]
        if names & parked:
            why = "error"
        elif came := [at for what, at in filter(None, said) if what == "came"]:
            why = "nogrid" if names & (bare or set()) else "came" if now - max(came) < READ_MAX else None
        elif any(s and s[0] == "none" for s in said):
            why = "nopage"
        else:
            why = "line" if names & asked else None
        if why is None:
            unsaid[series, pile, key] = names
        out[f"{series}/{pile}"][f"{series}-{key}"] = why
    if unsaid:
        says = cached(state, set().union(*unsaid.values()), paper_of, docs, at)
        for (series, pile, key), names in unsaid.items():
            why = "nogrid" if names & (bare or set()) else next((says[n] for n in sorted(names) if n in says), None)
            out[f"{series}/{pile}"][f"{series}-{key}"] = why
    return dict(out), now


def sentence(kinds, now, until=None):
    """The reason in words, and how many puzzles it is of. `until`: when their paused worker starts again."""
    count = collections.Counter(kinds.values())

    def clock(t):
        return datetime.datetime.fromtimestamp(t).strftime("%-d %B %H:%M")
    return (f"{sum(count.values()):,} counted on {clock(now)}: " + "; ".join(f"{count[k]:,} {said}" for k, said in SAYS.items() if count[k])
            + "." + (f" The hint writer, paused to keep within its weekly limit, is due back by {clock(until)}." if until else ""))


def settle(state, now, names, found, moving, paused=None):
    """Give each pile of `names` that `found` (of_hints, of_pages) accounts for whole its reason, its check and its size.
    One with a puzzle left over keeps those ids in "open", for its room to be asked about them alone. `moving(name)`:
    whether that pile's worker finished or read anything lately. `paused` (pause): why it need not have, and the
    end of a reason that rests on it."""
    piles, at = found

    def sized(name, n):
        if n != state["piles"][name]["n"]:
            # Of the time it was counted: the next check, by a later count, does not add it again.
            state.setdefault("moves", []).append([at, name, n - state["piles"][name]["n"]])
            state["piles"][name]["n"] = n
    for name in names:
        kinds, pile = dict(piles.get(name, {})), state["piles"][name]
        pile.pop("open", None)
        since = sum(by for t, n, by in state.get("moves", ()) if n == name and t > at)
        if not kinds:
            if name.split("/", 1)[1] in HINTS:   # every puzzle of these is judged, so none is waiting
                sized(name, max(since, 0))
            continue
        for pid, until in pile.get("hand", {}).items():
            if pid in kinds and kinds[pid] is None and until > now:
                kinds[pid] = "hand"
        lines = MOVING & set(kinds.values())
        if lines and not paused and (not moving(name) or now - max(pile.get("done", 0), pile.get("fell", 0)) > STILL):
            continue   # a place in a line that does not move explains nothing
        if odd := sorted(pid for pid, why in kinds.items() if why is None):
            pile["open"] = odd
            continue
        sized(name, max(len(kinds) + since, 0))
        back = paused[1] if lines and paused else None
        ends = max(pile.get("until") or 0, back or now + OLD + HOUR)
        pile.update(sized=pile["n"], why=sentence(kinds, now, back), checked=now,
                    estimated=ends != back and (ends != pile.get("until") or bool(pile.get("estimated"))), until=ends)
        pile.pop("found", None)


def answered(pile, at):
    """The room answered for the puzzles it was asked about."""
    if pile.get("open"):
        pile["hand"] = dict.fromkeys(pile.pop("open"), max(at + HAND, pile.get("until") or 0))


def main(argv):
    import time

    import pile_track
    name, now = "/".join(argv), time.time()
    state = pile_track.load(pile_track.STATE, {"piles": {}})
    found = (of_hints(state, now, paused=pause(state, now)) if argv[1] in HINTS else
             of_pages(state, now, pile_track.index(state), pile_track.gale_paper))
    if not found:
        print("nothing here says why: the judgements, the queue or the nightly rows are missing or old")
        return 1
    by = collections.defaultdict(list)
    for pid, why in found[0].get(name, {}).items():
        by[why].append(pid)
    for why, ids in by.items():
        print(f"{len(ids):6,} {SAYS.get(why, 'NO REASON')}: {' '.join(sorted(ids))}")
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main(sys.argv[1:]))
