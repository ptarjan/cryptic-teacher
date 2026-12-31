#!/usr/bin/env python3
"""Every burn checkpoint measures its own annotate cost; the room is woken when it drifts.

    python3 tools/annotate_ledger.py record            # audit since the last row, append one
    python3 tools/annotate_ledger.py record --since 2026-10-20T10:00:00+00:00 --dry-run
    python3 tools/annotate_ledger.py decide [--dry-run]  # the wake rule over the ledger
    python3 tools/annotate_ledger.py reprice [--since ISO] [--dry-run]  # fill in rows of unknown cost
    python3 tools/annotate_ledger.py --no-lever "<cause key or label>"  # investigated, no lever

Paul 10-20: "check each run and hill climb on the cost" (target $0.022/clue, the
pre-bag level). tools/prereset_backfill.sh calls `record` (niced, time-boxed,
never failing the burn) about hourly and at the end of the burn. `record` runs
tools/annotate_audit.py's window audit over [end of the last ledger row, now),
appends one JSON line to ~/.cache/annotate_cost_ledger.jsonl, then applies the
wake rule. No model call anywhere: it is arithmetic over the CLI's transcripts.

12-15: a row counts each session once, when it has FINISHED. Windows are partitioned by a
session's END (its last record) and hold only finished sessions (annotate_audit.finished: the
CLI's idle marker plus a short grace, or half an hour of silence for a killed run). A row's end is
`now`, or the last record of the earliest session still running, whichever is first, so a running
session is left out and the next row (which starts there) takes it whole. Before this the window was
partitioned by START: a run still going at `record` time put its minutes so far and no clues in one
row, and no later row ever counted the rest (the 12-15 07:28 row: 28 clues over 7.21 min of mostly
in-flight cold solves, a false +87% alarm). Rows written this way carry `"basis": "end"`; the first
one after older rows counts only sessions that started after the last old row's end, so nothing
an old row counted is counted again.

A window with fewer than MIN_SESSIONS sessions writes no row, and the next one
reaches back to the same start (at most MAX_WINDOW_H), so thin runs accumulate.

Paul 10-22: "Also analyze more often to fix cost per annotate". So the rule judges
the newest row alone, so one bad hour (10-22 00:51: $0.157/clue, 2.0 turns/clue)
is not averaged away. A row under MIN_CLUES clues is merged with the rows before
it (up to ROLL) and, if still thin, is noise and never wakes.

The wake rule (should_wake), in code, queued quietly (wake.sh -q) to the room:
  (a) payback: the #1 first-check-failure cause's $/clue after the check (its cost over the
      clues of the recent rows listing it) x clues still to annotate ((filed - hinted) +
      filing inflow until the /progress/ hinted ETA, capped at 12 months; x mean
      clues/puzzle) x SUCCESS_RATE (0.5) exceeds FIX_COST (~$6, one Sonnet worker),
      whatever the $/clue; or
  (b) regression: the latest window took longer than runs like it: its wall time against what the
      FIT_ROWS rows before it say its sessions, puzzles and clues take (expected_wall), by more
      than 10% and than those rows' own scatter; held while under FIT_MIN of them can say.
      Rows without wall time: pooled $/clue against the best level since the last commit
      touching annotate code, by more than 10% and the levels' noise (noise_band);
at most once per COOLDOWN_H (1) hours. The wake text carries the payback numbers.

11-19: the room was woken hourly about a cause it had settled as a genuine model error
(investigated 5 times). Now: a no-lever record (tools/data/annotate_no_lever.json, tracked)
holds until the cause's $/clue passes NO_LEVER_RISE x the recorded or NO_LEVER_DAYS pass,
whatever code commits land; each re-mark counts an investigation, which adds $6 to that
cause's assumed fix cost; the payback horizon is the clues the burn does in PAYBACK_DAYS; and
only a wake (real, not -q) is sent when should_wake fires. Every other line stays in the log.

A --no-lever run never edits the tracked file in the main checkout (that dirty file blocked the
scheduled jobs' fast-forward): there it writes only the pending cache and says so. A run from a
worktree writes the tracked file with the record plus every newer pending one folded in.

Paul 10-23: "why aren't you doing cost fixing more often?" - at $0.015-0.021/clue the
old fixed $0.022 target never woke, even with one retry cause burning dollars an hour.
Then: "Lower the goal. I want to spend inference fixing the per clue as long as it pays
off in saved other inference." Hence the payback gate instead of a target.

Paul 10-23: "I think the savings is over many months. How far does progress say before we
are done annotating". backlog_burndown.py said 18,976 puzzles left (~26 days), but Paul
corrected it: /progress/ says hinted finishes in ~8 months, with 40,088 filed puzzles still
to annotate, filing adding ~800-1,350 puzzles a day and hinting ~620-715. So the saving is
counted per clue over the clues still to annotate, not per hour over a fixed 7 days, and
the counts are the page's own recorded nights (tools/progress.py), not a scrape.
"""
import argparse
import contextlib
import datetime
import itertools
import json
import os
import pathlib
import subprocess
import sys
import statistics
import time
from typing import NamedTuple

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import annotate_audit as audit
import gitlog_cache
import token_prices
import wake_room

REPO = pathlib.Path(__file__).resolve().parent.parent
CACHE = pathlib.Path(os.environ.get("ANNOTATE_CACHE", pathlib.Path.home() / ".cache"))
LEDGER = pathlib.Path(os.environ.get("ANNOTATE_LEDGER", CACHE / "annotate_cost_ledger.jsonl"))
STATE = pathlib.Path(os.environ.get("ANNOTATE_WAKE_STATE", CACHE / "annotate_cost_wake.json"))
# The no-lever book is tracked repo data (11-19): the room's settled causes survive a cache wipe.
NO_LEVER = pathlib.Path(os.environ.get("ANNOTATE_NO_LEVER", REPO / "tools" / "data" / "annotate_no_lever.json"))
# A --no-lever run edits the repo file of whichever checkout it ran in, but the burn reads its own
# worktree, which is reset to origin/master on every commit: until that edit is pushed, the burn
# never sees it. Every record is also kept here, outside any checkout, and read with the repo book.
PENDING_NO_LEVER = pathlib.Path(os.environ.get("ANNOTATE_NO_LEVER_PENDING", CACHE / "annotate_no_lever_pending.json"))


def in_main_checkout(repo=REPO):
    """True when repo is the main checkout (git-dir == git-common-dir), not a linked worktree."""
    try:
        out = subprocess.run(["git", "-C", str(repo), "rev-parse", "--path-format=absolute",
                              "--git-dir", "--git-common-dir"], capture_output=True, text=True, check=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        return False
    return len(out) == 2 and out[0] == out[1]


NO_LEVER_RISE = 1.5   # a no-lever cause wakes again when its $/clue passes this x the recorded
NO_LEVER_DAYS = 14    # ...or when this many days have passed since the record's date
FIX_COST_PER_INVESTIGATION = 6.0   # each earlier look at a cause adds this to its assumed fix cost
PAYBACK_DAYS = 30     # the saving counts the clues the burn does in this many days, no more
WAKE_ROOM = os.environ.get("ANNOTATE_WAKE_ROOM", "web.cryptic-crosswords")
MIN_SESSIONS = 5
MAX_WINDOW_H = 12
FIRST_WINDOW_H = 2
ROLL = 3              # max rows merged to reach MIN_CLUES (was: always the last 3)
MIN_CLUES = 50        # a window thinner than this is noise: never wakes
AFTER_COMMIT_ROWS = 2  # re-judge this many rows after an annotate-code commit (was 3)
REGRESS = 0.10
SMALL_SESSIONS = 0.5  # a window whose sessions hold under this x the usual clues (redo of a few hints a puzzle)
                      # pays the fixed start-up of a session over fewer clues: its s/clue says nothing of the code
UNBAGGED_SESSIONS = 20  # a row of at least this many sessions...
UNBAGGED_CLUES = 5      # ...writing under this many clues each wakes the room (unbagged)
UNBAGGED_AGAIN_H = 3    # and again after this long if it goes on
USUAL_ROWS = 20      # the rows whose median clues/session is "usual"
NOISE_SIGMAS = 2      # the best of a noisy series is biased low: a rise must also clear 2 sigma of the rolling levels
NOISE_ROWS = 6        # levels it takes for their spread to be the noise; with fewer it is unknown and nothing fires
FIT_ROWS = 40         # earlier rows the expected wall time is fitted on (about two days)
FIT_MIN = 5           # ...and the fewest that can say anything
FIT_SIGMAS = 3        # a run is slow when it is over what the fit expects by more than this many sigma of the fit's
                      # own scatter: replayed on the 71 rows of 16-22 Dec, 2 also fired on +34% and +39%
FIT_FLOOR = 0.05      # the least scatter a fit is credited with
COOLDOWN_H = 1        # was 4
# Payback gate: wake when fixing the top cause is expected to save more than the fix costs.
# Paul 10-23: "I think the savings is over many months" - so the horizon is the clues still
# to annotate (filed less hinted, plus the filing inflow until the page's hinted ETA, x mean
# clues/puzzle), not a fixed 7 days. The counts are /progress/'s own recorded nights.
MAX_HORIZON_DAYS = 365  # the horizon is the page's hinted ETA, capped at 12 months
PACE_DAYS = 7           # the page's 7-day pace
DEFAULT_CLUES_PER_PUZZLE = 28
SUCCESS_RATE = 0.5    # a fix is assumed to work half the time
FIX_MIN = 30.0        # agent-minutes for one Sonnet fix worker (11-21: judged in time, not dollars)
FIX_MIN_PER_INVESTIGATION = 15.0   # each earlier look at a cause adds this to its assumed fix time
FIX_COST = 6.0        # one Sonnet cost-fix worker, in dollars (estimate, not measured)
MIN_CAUSE_SESSIONS = 3  # the top cause must show in this many sessions over RATE_ROWS rows
                        # before its payback wakes the room: 11-20 one session's $0.21 was
                        # projected over 1.1M clues into a "$127 saving" wake
RATE_ROWS = 6         # recent rows averaged for the cause's $/h (never fewer than 3)
# What "annotate code" means for the best-level baseline.
CODE_PATHS = ["tools/annotate*", "tools/validate_annotations.py", "tools/validate_*.py", ":(exclude)tools/validate_scope.py", "tools/puzzle_worker.sh",
              "tools/clue_bag.py", "tools/annotate_prompt.md", "tools/annotate_bag_prompt.md",
              # the modules an annotate run's checks and apply step import: a fix there is
              # an annotate fix (wordplay_check.py holds the "does not give the answer" refusal)
              "tools/wordplay.py", "tools/wordplay_parse.py", "tools/wordplay_values.py", "tools/wordplay_check.py",
              "tools/apply_annotations.py", "tools/annotation.py",
              "tools/clue_types.py", "tools/corroborate.py", "tools/definitions.py",
              "tools/groups.py", "tools/find_answer_leaks.py", "tools/find_renarration.py",
              "tools/hidden_mechanical.py", "tools/tree_normalize.py", "tools/code_checks.py"]
# The ledger and its test match tools/annotate* but do not change what an annotate run costs:
# a commit to them must not reset the best level or lift a no-lever record.
LEDGER_FILES = [":(exclude)tools/annotate_ledger.py", ":(exclude)tests/test_annotate_ledger.py",
                ":(exclude)tools/annotate_audit.py"]


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc)


parse = audit.parse_ts


HINT = "hint"   # the row field `kind` of a hint-backfill row; annotation rows carry none (or "annotate")


def row_kind(r):
    return r.get("kind") or "annotate"


def read_ledger(path=None, kind="annotate"):
    """The ledger's rows of one kind (default: annotation, which every wake rule judges, so a
    hint-backfill row never lifts or dilutes the annotation $/clue); kind=None reads all."""
    return [r for r in read_all(path) if kind is None or row_kind(r) == kind]


def read_all(path=None):
    if path is None:
        return audit.read_jsonl_incremental(LEDGER)
    rows = []
    try:
        for line in path.read_text().splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    except OSError:
        pass
    return rows


def pooled(rows):
    """$/clue over rows: total cost over total clues, so a thin row weighs by its work.
    None when any row's cost is unknown (null: a model with no price)."""
    clues = sum(r.get("clues") or 0 for r in rows)
    return sum(r["cost"] for r in rows) / clues if clues and all(r.get("cost") is not None for r in rows) else None


def usd(x, places=3):
    """Dollars as text; an unknown cost says so."""
    return "$ unknown" if x is None else f"${x:.{places}f}"


def window(rows):
    """The newest row, merged back with earlier rows (at most ROLL) until it holds
    MIN_CLUES clues; [] when even that is too thin to judge (so noise never wakes)."""
    out, clues = [], 0
    for r in reversed(rows[-ROLL:]):
        out.insert(0, r)
        clues += r.get("clues") or 0
        if clues >= MIN_CLUES:
            return out
    return []


def code_commit(repo=REPO, skip=()):
    """(sha, ISO committer time, subject) of the last commit touching annotate code,
    less the paths in `skip` (shape_queue.REARM_SKIP)."""
    # cached per HEAD: this walk re-read the tools history on every burn loop
    try:
        out = gitlog_cache.log(["-1", "--format=%h%x09%cI%x09%s", "--"] + CODE_PATHS + LEDGER_FILES
                               + [f":(exclude){x}" for x in skip], cwd=repo).strip()
    except (subprocess.CalledProcessError, OSError):
        out = ""
    parts = out.split("\t")
    return tuple(parts) if len(parts) == 3 else (None, None, None)


def master_sha(repo=REPO):
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo, capture_output=True,
                          text=True, check=False).stdout.strip()


def make_row(res, sha, kind="annotate"):
    row = {"start": res["since"], "end": res["until"], "sha": sha, "sessions": res["sessions"],
            "puzzles": res["puzzles"], "clues": res["clues"], "cost": res["cost"],
            "cost_per_clue": res["cost_per_clue"], "turns_per_clue": res["turns_per_clue"],
            "first_fail": res["first_fail"],
            "top_causes": [{k: c[k] for k in ("key", "label", "sessions", "cost_after_check",
                                              "wall_after_check_min") if k in c}
                           for c in res["causes"][:3]]}
    if res.get("unpriced"):
        row["unpriced"] = res["unpriced"]   # the models with no price: cost is null, unknown
    if res.get("wall_min") is not None:   # 11-21: wall time is the headline; older rows lack it
        row["wall_min"] = res["wall_min"]
        row["wall_s_per_clue"] = res.get("wall_s_per_clue")
    row["basis"] = "end"      # sessions counted when finished, partitioned by end (older rows: by start)
    if kind != "annotate":
        row["kind"] = kind    # annotation rows stay as they were: no field
        row["top_causes"] = []
    return row


def report(rows=None):
    """$ per clue by kind over `rows` (default the whole ledger): what the daily burn-log review
    reads. {kind: {rows, sessions, puzzles, clues, cost, cost_per_clue}}; hint is never in annotate's.
    cost and cost_per_clue are of the priced rows, whose clues are priced_clues."""
    out = {}
    for r in rows if rows is not None else read_all():
        d = out.setdefault(row_kind(r), {"rows": 0, "sessions": 0, "puzzles": 0, "clues": 0, "cost": 0.0, "priced_clues": 0})
        d["rows"] += 1
        for k in ("sessions", "puzzles", "clues"):
            d[k] += r.get(k) or 0
        if r.get("cost") is not None:
            d["cost"] += r["cost"]
            d["priced_clues"] += r.get("clues") or 0
    for d in out.values():
        d["cost"] = round(d["cost"], 4)
        d["cost_per_clue"] = d["cost"] / d["priced_clues"] if d["priced_clues"] else None
    return out


def read_no_lever():
    """{cause key: {label, date, per_clue, commit, commit_time, count}} the room marked
    investigated: the repo book, with every newer pending record folded in."""
    try:
        book = json.loads(NO_LEVER.read_text())
    except (OSError, ValueError):
        book = {}
    try:
        pending = json.loads(PENDING_NO_LEVER.read_text())
    except (OSError, ValueError):
        pending = {}
    for key, rec in pending.items():
        # The newer record wins: a pushed re-investigation must not be undone by an older pending one.
        if isinstance(rec, dict) and (rec.get("date") or "") >= ((book.get(key) or {}).get("date") or ""):
            book[key] = rec
    return book


def muted(rec, per_clue, now=None, wall=None):
    """True while a no-lever record holds: the cause's wall s/clue (its $/clue when the record or
    the rows lack wall time) is under NO_LEVER_RISE x the recorded one and the record is under
    NO_LEVER_DAYS old. An annotate-code commit no longer
    lifts it (11-19: the same genuine model error was re-investigated five times)."""
    if not rec:
        return False
    if wall is not None and rec.get("wall_s_per_clue"):
        if wall >= rec["wall_s_per_clue"] * NO_LEVER_RISE:
            return False
    elif per_clue is not None and per_clue >= (rec.get("per_clue") or 0) * NO_LEVER_RISE:
        return False
    if rec.get("date"):
        now = now or now_utc()
        age = now.date() - datetime.date.fromisoformat(rec["date"])
        if age > datetime.timedelta(days=NO_LEVER_DAYS):
            return False
    return True


def investigated(rec):
    """'investigated N times, last <date>' for a cause the room has settled, else ''."""
    if not rec:
        return ""
    n = rec.get("count") or 1
    return f"investigated {n} time{'s' if n != 1 else ''}, last {rec.get('date') or '?'}"


def mark_no_lever(cause, rows, commit, now=None):
    """Record a cause as investigated with no lever; returns the stored record (None if the
    cause is in no row). cause matches a top cause's key or label."""
    now = now or now_utc()
    if commit[1]:
        rows = [r for r in rows if parse(r["end"]) >= parse(commit[1])]
    for r in reversed(rows):
        for c in r.get("top_causes") or []:
            if cause in (c.get("key"), c.get("label")):
                key = c["key"]
                per_clue, _ = cause_per_clue(rows, key)
                rec = {"label": c.get("label"), "date": now.date().isoformat(),
                       "per_clue": None if per_clue is None else round(per_clue, 6), "commit": commit[0], "commit_time": commit[1]}
                wall_s = cause_wall(rows, key)[0]
                if wall_s:
                    rec["wall_s_per_clue"] = round(wall_s, 4)
                book = read_no_lever()
                rec["count"] = (book.get(key, {}).get("count") or (1 if key in book else 0)) + 1
                book[key] = rec   # read_no_lever already folded in every newer pending record
                try:
                    pending = json.loads(PENDING_NO_LEVER.read_text())
                except (OSError, ValueError):
                    pending = {}
                pending[key] = rec
                with contextlib.suppress(OSError):
                    PENDING_NO_LEVER.parent.mkdir(parents=True, exist_ok=True)
                    PENDING_NO_LEVER.write_text(json.dumps(pending, indent=1) + "\n")
                if in_main_checkout():
                    # An uncommitted edit here would block the scheduled jobs' fast-forward of
                    # the main checkout: only the pending cache is written.
                    print(f"no-lever record for {key!r} is pending (~/.cache); it is folded into "
                          f"{NO_LEVER.name} on the next --no-lever run from a worktree.")
                else:
                    NO_LEVER.parent.mkdir(parents=True, exist_ok=True)
                    NO_LEVER.write_text(json.dumps(book, indent=1) + "\n")
                return dict(rec, key=key)
    return None


def should_wake(rows, since_commit, state, now, no_lever=None):
    """(reason, facts) when the room should be woken, else (None, why not).

    rows: ledger rows, oldest first; since_commit: ISO time of the last annotate-code
    commit (None = all rows count); state: {woken, top} of the previous wake;
    no_lever: {cause key: record} of causes investigated with no lever (see muted).

    Paul 11-21: "Price isn't the thing to optimized. It is wall time". Rows that carry wall
    time (wall_min, and wall_after_check_min per cause) are judged in wall time: the level is
    wall s/clue, the payback burn-hours saved vs agent-minutes to fix. Older rows fall back to
    dollars."""
    usual = statistics.median([per_session([r]) for r in rows[-USUAL_ROWS:]] or [0])
    every = rows
    if since_commit:
        rows = [r for r in rows if parse(r["end"]) >= parse(since_commit)]
    need = AFTER_COMMIT_ROWS if since_commit else 1
    if len(rows) < need:
        return None, f"only {len(rows)} rows since the last annotate-code commit"
    last = window(rows)
    if not last:
        return None, f"under {MIN_CLUES} clues in the last {ROLL} rows - too thin to judge"
    cur = pooled(last)
    rolls = [pooled(window(rows[:i + 1])) for i in range(len(rows))]
    best = min((x for x in rolls if x is not None), default=None)
    cur_wall = wall_level(last)
    slow = None if cur_wall is None else slowness(last, every[:len(every) - len(last)])
    top_cause = (rows[-1].get("top_causes") or [{}])[0]
    per_clue, mean_clues = cause_per_clue(rows, top_cause.get("key"))
    key = top_cause.get("key")
    rec = (no_lever or {}).get(key)
    left = min(clues_left(mean_clues), burn_clues_per_day(rows) * PAYBACK_DAYS)
    n_inv = (rec or {}).get("count") or (1 if rec else 0)
    fix_cost = FIX_COST + FIX_COST_PER_INVESTIGATION * n_inv
    fix_min = FIX_MIN + FIX_MIN_PER_INVESTIGATION * n_inv
    saving = (per_clue or 0) * left * SUCCESS_RATE
    rate = cause_rate(rows, key)
    wall_s, wall_rate, wall_share = cause_wall(rows, key)
    timed = wall_s > 0
    saving_h = wall_s * left * SUCCESS_RATE / 3600
    seen, all_sessions, n_rows = cause_evidence(rows, key)
    facts = {"seen": seen, "all_sessions": all_sessions, "n_rows": n_rows,
             "thin": seen < MIN_CAUSE_SESSIONS, "cur": cur, "best": best, "rate": rate, "saving": saving, "left": left,
             "per_clue": per_clue, "key": key, "fix_cost": fix_cost,
             "investigated": investigated(rec), "timed": timed, "cur_wall": cur_wall,
             "slow": slow, "wall_s": wall_s, "wall_rate": wall_rate,
             "wall_share": wall_share, "saving_h": saving_h, "fix_min": fix_min}
    woken = state.get("woken")
    if woken and (now - parse(woken)).total_seconds() < COOLDOWN_H * 3600:
        return None, f"woken {woken}, inside the {COOLDOWN_H}h cooldown"
    if timed:
        pay = (f"top cause `{key}` ({wall_s:.1f} s/clue after check, {wall_rate:.1f} min/h, "
               f"{wall_share:.0%} of sessions, {usd(per_clue, 4)}/clue): est. saving {saving_h:.1f} burn-h "
               f"over the next ~{left:,.0f} clues vs ~{fix_min:.0f} agent-min fix")
        pays = saving_h * 60 > fix_min
    else:
        pay = (f"top cause `{key}` ({usd(per_clue, 4)}/clue after check, ${rate:.2f}/h): "
               f"est. saving ${saving:.0f} over the next ~{left:,.0f} clues vs ~${fix_cost:.0f} fix cost")
        pays = saving > fix_cost
    if key is None:
        pay, pays = "no first-check failure", False
    elif per_clue is None and not timed:
        pay, pays = f"top cause `{key}`: its cost is unknown (a model with no price)", False
    if pays and facts["thin"]:
        pay += f" - seen in only {seen} session(s), under {MIN_CAUSE_SESSIONS}: too thin to project"
    elif pays:
        if muted(rec, per_clue, now, wall_s if timed else None):
            return None, f"{pay} - marked no-lever ({investigated(rec)}), under {NO_LEVER_RISE}x and {NO_LEVER_DAYS} days"
        return pay, facts
    if cur_wall is not None:
        if slow is None:
            return None, (f"{cur_wall:.1f} s/clue, but under {FIT_MIN} earlier runs to say what its mix should take; "
                          f"{pay} - not worth a fix")
        mix = (f"{cur_wall:.1f} s/clue, {slow.ratio:.2f}x what earlier runs say {slow.mix} take "
               f"(they scatter ±{slow.noise:.0%})")
        if slow.ratio > 1 + max(REGRESS, slow.noise):
            told = state.get("slow")
            if told and state.get("commit") == since_commit and slow.ratio <= told * (1 + REGRESS):
                return None, (f"{mix}: the room was already told of {told:.2f}x since this annotate-code commit; "
                              f"{pay} - not worth a fix")
            return f"slow: {mix}; {pay}", facts
        return None, f"{mix}; {pay} - not worth a fix"
    if cur is None or best is None:
        return None, f"cost unknown and no wall time to judge by; {pay} - not worth a fix"
    if per_session(last) < SMALL_SESSIONS * usual:
        return None, (f"{per_session(last):.1f} clues a session against the usual {usual:.1f}: "
                      f"small redo sessions, not comparable; {pay} - not worth a fix")
    if cur > best * (1 + REGRESS):
        noise = noise_band([x for x in rolls if x is not None])
        if regressed(cur, best, noise):
            return (f"latest ${cur:.3f}/clue is {cur / best - 1:+.0%} over the best level "
                    f"${best:.3f} since the last annotate-code commit (run-to-run noise ±${noise:.3f}); {pay}"), facts
        return None, (f"${cur:.3f}/clue is {cur / best - 1:+.0%} over best ${best:.3f} but "
                      f"{held_by(cur, best, noise, '.3f')}; {pay} - not worth a fix")
    return None, f"${cur:.3f}/clue within 10% of best ${best:.3f}; {pay} - not worth a fix"


def per_session(rows):
    """Clues per session over rows; 0 without sessions."""
    n = sum(r.get("sessions") or 0 for r in rows)
    return sum(r.get("clues") or 0 for r in rows) / n if n else 0.0


def noise_band(levels):
    """NOISE_SIGMAS x the population std dev of the rolling levels, None (unknown) under NOISE_ROWS:
    the rise itself is most of so few levels' spread."""
    return NOISE_SIGMAS * statistics.pstdev(levels) if len(levels) >= NOISE_ROWS else None


class Slow(NamedTuple):
    ratio: float   # wall time over the expected
    noise: float   # FIT_SIGMAS of the fit's scatter, as a share of the expected
    mix: str       # what was done, in words


def work(row):
    """What a row's wall time goes on. A session has its start-up, a puzzle its fixed read and a clue
    its writing, so s/clue says nothing across mixes: 12-22 00:34 read 20.1 s/clue (5 sessions, 123
    puzzles, 91 clues) and woke the room over the 7.2 of 20 sessions, 100 puzzles, 567 clues."""
    return tuple(row.get(k) or 0 for k in ("sessions", "puzzles", "clues"))


def slowness(last, earlier):
    """The Slow of the rows `last` by the `earlier` ones, oldest first; None when too few can say."""
    fit = expected_wall([r for r in earlier if r.get("wall_min") and r.get("clues")][-FIT_ROWS:])
    done = [sum(x) for x in zip(*map(work, last))]
    expected = sum(a * b for a, b in zip(fit[0], done)) if fit else 0
    if not expected:
        return None
    return Slow(sum(r["wall_min"] for r in last) / expected, FIT_SIGMAS * fit[1],
                "{:,} sessions, {:,} puzzles and {:,} clues".format(*done))


def expected_wall(rows):
    """((minutes a session, a puzzle, a clue), scatter as a share of the expected): the least-squares
    fit of the rows' relative errors, no part negative, a row far off the rest weighing little (a
    stalled run must not raise what the next is expected to take). None under FIT_MIN rows."""
    if len(rows) < FIT_MIN:
        return None
    xs, ys = [work(r) for r in rows], [r["wall_min"] for r in rows]
    weights = [1 / y ** 2 for y in ys]
    for _ in range(8):   # settles in a few rounds
        coef = least_squares(xs, ys, weights)
        if coef is None:
            return None
        want = [sum(a * b for a, b in zip(coef, x)) or 1e-9 for x in xs]
        off = [abs(y / w - 1) for y, w in zip(ys, want)]
        scatter = max(FIT_FLOOR, statistics.median(off) / 0.6745)   # the median error of a normal one
        weights = [min(1, 1.5 * scatter / o if o else 1) / w ** 2 for o, w in zip(off, want)]
    return coef, scatter


def least_squares(xs, ys, weights):
    """The non-negative coefficients with the least weighted squared error: the best of every
    subset of the columns solved alone (there are three), or None."""
    best, n = None, len(xs[0])
    dot = lambda i, j: sum(w * x[i] * x[j] for x, w in zip(xs, weights))
    for keep in itertools.chain.from_iterable(itertools.combinations(range(n), k) for k in range(1, n + 1)):
        rows = [[dot(i, j) for j in keep] + [sum(w * x[i] * y for x, y, w in zip(xs, ys, weights))] for i in keep]
        solved = solve(rows)
        if solved is None or min(solved) < 0:
            continue
        coef = [0.0] * n
        for i, c in zip(keep, solved):
            coef[i] = c
        err = sum(w * (y - sum(a * b for a, b in zip(coef, x))) ** 2 for x, y, w in zip(xs, ys, weights))
        if best is None or err < best[0] * (1 - 1e-9):
            best = err, coef
    return best and best[1]


def solve(rows):
    """The solution of the linear equations `rows` ([coefficients..., value]); None when they do not
    settle one (columns that move together)."""
    size = [abs(row[i]) for i, row in enumerate(rows)]
    for i in range(len(rows)):
        p = max(range(i, len(rows)), key=lambda k: abs(rows[k][i]))
        if abs(rows[p][i]) <= 1e-9 * size[i]:
            return None
        rows[i], rows[p] = rows[p], rows[i]
        for k, row in enumerate(rows):
            if k != i:
                rows[k] = [a - row[i] / rows[i][i] * b for a, b in zip(row, rows[i])]
    return [row[-1] / row[i] for i, row in enumerate(rows)]


def regressed(cur, best, noise):
    """True when cur beats best by more than both REGRESS and the run-to-run noise; never
    while the noise is unknown (None)."""
    return noise is not None and cur > best * (1 + REGRESS) and cur - best > noise


def held_by(cur, best, noise, fmt):
    """Why a rise did not wake: under REGRESS, the noise unknown, or inside its band."""
    if cur <= best * (1 + REGRESS):
        return f"under the {REGRESS:.0%} threshold"
    if noise is None:
        return f"the run-to-run noise is unknown: under {NOISE_ROWS} runs since the last annotate-code commit"
    return f"within the run-to-run noise ±{format(noise, fmt)}"


def wall_level(rows):
    """Wall seconds per clue over rows (session wall time over clues); None unless every row
    carries wall_min (a window mixing pre-11-21 rows is judged in dollars)."""
    if not rows or any(r.get("wall_min") is None for r in rows):
        return None
    clues = sum(r.get("clues") or 0 for r in rows)
    return sum(r["wall_min"] for r in rows) * 60 / clues if clues else None


def cause_wall(rows, key):
    """(wall s/clue after the check, wall min per burn hour, share of sessions) the cause adds,
    over the recent rows (the last RATE_ROWS) that list it; zeros when none does or none has wall."""
    wall = clues = hours = sess = total = 0.0
    for r in rows[-RATE_ROWS:]:
        for c in r.get("top_causes") or []:
            if c.get("key") == key and c.get("wall_after_check_min") is not None:
                wall += c["wall_after_check_min"]
                clues += r.get("clues") or 0
                hours += (parse(r["end"]) - parse(r["start"])).total_seconds() / 3600
                sess += c.get("sessions") or 0
                total += r.get("sessions") or 0
    return ((wall * 60 / clues) if clues else 0.0, (wall / hours) if hours else 0.0,
            (sess / total) if total else 0.0)


def burn_clues_per_day(rows):
    """Clues the burn does a day, from the recent rows' clues over their hours (0 with none)."""
    clues = hours = 0.0
    for r in rows[-RATE_ROWS:]:
        clues += r.get("clues") or 0
        hours += (parse(r["end"]) - parse(r["start"])).total_seconds() / 3600
    return clues / hours * 24 if hours > 0 else 0.0


def cause_rate(rows, key):
    """$/hour the cause spends after the check: its cost over the hours of the recent rows
    (the last RATE_ROWS, so at least 3) that list it; 0 when none does."""
    cost = hours = 0.0
    for r in rows[-RATE_ROWS:]:
        for c in r.get("top_causes") or []:
            if c.get("key") == key:
                cost += c.get("cost_after_check") or 0
                hours += (parse(r["end"]) - parse(r["start"])).total_seconds() / 3600
    return cost / hours if hours > 0 else 0.0


def cause_sessions(rows, key):
    """Sessions that failed the first check on the cause, over the last RATE_ROWS rows."""
    return sum(c.get("sessions") or 0 for r in rows[-RATE_ROWS:]
               for c in r.get("top_causes") or [] if c.get("key") == key)


def cause_evidence(rows, key):
    """(sessions that hit the cause, all sessions, rows) over the last RATE_ROWS rows: the
    window every cause share and payback figure is computed on."""
    recent = rows[-RATE_ROWS:]
    return (cause_sessions(rows, key), sum(r.get("sessions") or 0 for r in recent), len(recent))


def cause_per_clue(rows, key):
    """(the cause's $/clue after the check, mean clues per puzzle), over the last RATE_ROWS
    rows: cost over the clues of the rows that list the cause and have a price; 0 when none
    lists it, None (unknown) when those that do have none."""
    cost = clues = 0.0
    unknown = False
    for r in rows[-RATE_ROWS:]:
        for c in r.get("top_causes") or []:
            if c.get("key") == key and c.get("cost_after_check") is None:
                unknown = True
            elif c.get("key") == key:
                cost += c["cost_after_check"]
                clues += r.get("clues") or 0
    recent = rows[-RATE_ROWS:]
    puzzles = sum(r.get("puzzles") or 0 for r in recent)
    mean = sum(r.get("clues") or 0 for r in recent) / puzzles if puzzles else DEFAULT_CLUES_PER_PUZZLE
    return (cost / clues if clues else None if unknown else 0.0), mean


def backlog_counts(days=None):
    """(puzzles to annotate, filing inflow a day, horizon in days) from the nightly counts
    /progress/ draws (tools/data/progress.json via tools/progress.py): to annotate = filed
    less hinted; inflow = filed's 7-day pace; horizon = the page's hinted ETA, (known less
    hinted) over hinted's 7-day pace, capped at MAX_HORIZON_DAYS. (0, 0, 0) with no history."""
    import progress
    days = progress.load() if days is None else days
    if not days:
        return 0, 0.0, 0
    # By name: the chain grew a sixth link on 12-10, and an unpacking of five stopped the alert.
    now = dict(zip(progress.FUNNEL, progress.nested_totals(days[max(days)])))
    known, filed, hinted = now["known"], now["filed"], now["hinted"]
    per_hint = progress.rate(progress.funnel_series(days, 4), PACE_DAYS) or 0
    inflow = max(progress.rate(progress.funnel_series(days, 2), PACE_DAYS) or 0, 0.0)
    horizon = (known - hinted) / per_hint if per_hint > 0 else MAX_HORIZON_DAYS
    horizon = min(horizon, MAX_HORIZON_DAYS)
    back = max(filed - hinted, 0)
    if horizon > 0:  # filing cannot outrun the corpus: backlog + inflow <= known less hinted
        inflow = min(inflow, max(known - hinted - back, 0) / horizon)
    return back, inflow, horizon


def clues_left(mean_clues, days=None):
    """Clues still to annotate: (filed less hinted + filing inflow over the horizon) x mean
    clues/puzzle."""
    back, inflow, horizon = backlog_counts(days)
    return (back + inflow * horizon) * mean_clues


def work_order(reason, facts, rows, commit):
    """The wake text: facts a human reads at a glance first (wall time and trend, top cause with
    its payback in time, the next action), the agent's instructions in a separate trailing block.
    Dollars are a secondary column (Paul 11-21: wall time is the thing to optimise)."""
    last = rows[-ROLL:]
    cur, best = facts["cur"], facts["best"]
    cw, slow = facts.get("cur_wall"), facts.get("slow")
    first = last[0].get("cost_per_clue") if last else None
    tpc = last[-1].get("turns_per_clue") if last else None
    trend = ""
    if cw is None and first and cur and len(last) > 1:
        trend = f", {cur / first - 1:+.0%} over the last {len(last)} runs"
    if cw is not None:
        lines = [f"Annotate wall time: {cw:.1f} s/clue"
                 + (f", {tpc:.2f} turns/clue" if tpc is not None else "")
                 + (f", {slow.ratio:.2f}x what earlier runs say its {slow.mix} take (they scatter ±{slow.noise:.0%})"
                    if slow else "") + f"; {usd(cur)}/clue."]
    else:
        lines = [f"Annotate cost: ${cur:.3f}/clue now (best since the last code change ${best:.3f}{trend})."]
    top = (last[-1].get("top_causes") or [None])[0]
    saving = facts.get("saving")
    timed = bool(facts.get("timed"))
    thin = bool(facts.get("thin"))
    if top and thin:
        lines.append(f"No recurring cause: the top first-check failure ({top['label']}) hit "
                     f"{facts['seen']} of {facts['all_sessions']} sessions over the last {facts['n_rows']} runs, "
                     f"under {MIN_CAUSE_SESSIONS}, so no payback is projected from it.")
    elif top:
        pc = facts.get("per_clue")
        spent = f"{usd(pc, 4)}/clue" if pc is not None else f"{usd(top.get('cost_after_check'), 2)} total"
        if timed:
            lines.append(f"Top cause: {top['label']} - {facts['wall_share']:.0%} of sessions "
                         f"({facts['seen']} of {facts['all_sessions']} over the last {facts['n_rows']} runs), "
                         f"{facts['wall_s']:.1f} s/clue and {facts['wall_rate']:.1f} min per burn hour "
                         f"spent after the check ({spent}).")
        else:
            lines.append(f"Top cause: {top['label']} - {top['sessions']} sessions, {spent} spent after the check"
                         + (f", ${facts['rate']:.2f}/h." if facts.get("rate") is not None else "."))
    if thin:
        worth = False
    elif timed:
        worth = facts["saving_h"] * 60 > facts["fix_min"]
        lines.append(f"Payback: saves ~{facts['saving_h']:.1f} burn hours over the next ~{facts['left']:,.0f} clues "
                     f"vs ~{facts['fix_min']:.0f} agent-min to fix - {'worth fixing' if worth else 'not worth a fix'}.")
    elif saving is not None:
        fix_cost = facts.get("fix_cost", FIX_COST)
        worth = saving > fix_cost
        lines.append(f"Payback: saves ~${saving:,.0f} over the next ~{facts['left']:,.0f} clues "
                     f"vs ~${fix_cost:.0f} to fix - {'worth fixing' if worth else 'not worth a fix'}.")
    else:
        worth = True
        lines.append(f"Why: {reason}.")
    if facts.get("investigated") and not thin and (timed or saving is not None):
        lines.append(f"This cause: {facts['investigated']}.")
    lines.append("Next: find a fix already landed for this cause; if none, have one Sonnet worker fix it."
                 if worth else "Next: nothing to fix for this cause; check what changed in the last code commit.")
    lines.append("Recent runs (end, sessions, puzzles, clues, s/clue, turns/clue, $/clue):")
    for r in last:
        pc, tc, w = r.get("cost_per_clue"), r.get("turns_per_clue"), wall_level([r])
        lines.append(f"  {r['end'][:16]}  {r['sessions']} sess, {r.get('puzzles', 0)} puzzles, {r.get('clues', 0)} clues, "
                     + (f"{w:.1f} s, " if w is not None else "") + f"{tc or 0:.2f} turns, {usd(pc)}")
    lines.append("Last code change: %s %s" % (commit[0] or "?", commit[2] or ""))
    lines.append("--- Instructions for the agent ---")
    tail = ("Optimise WALL TIME, not dollars (Paul 11-21: \"Price isn't the thing to optimized. It is wall "
            "time and because of that efficiency\"): a fix that cuts retries or turns is worth a few dollars. "
            "`python3 tools/annotate_audit.py --since <ISO> --json` re-audits a window.")
    if worth:
        tail += (" Check git log for a fix already landed for this cause; if none, spawn ONE Sonnet worker in "
                 "a sparse worktree, code-side if possible, and have it judge whether tools/annotate_prompt.md "
                 "could steer the model better (Paul 10-30).")
    tail += (" If you investigate and judge the cause ambiguous or a genuine model error, acknowledge it: "
             "`python3 tools/annotate_ledger.py --no-lever \"<cause key>\"` (dated; it stays quiet until its "
             f"wall s/clue rises {NO_LEVER_RISE}x or {NO_LEVER_DAYS} days pass). Do not leave it to re-alert.")
    lines.append(tail)
    return "\n".join(lines)[:2400]


def unbagged(rows, state, now):
    """The wake text when the newest row's sessions wrote a few clues each, else None. A bag holds
    ~30 clues and a whole puzzle as many, so such a row means tails are running one a session:
    12-21 that went on for six hours at four times the cost a clue, and should_wake called it
    "small redo sessions, not comparable". Needs no baseline, so a code commit never resets it."""
    row = rows[-1] if rows else {}
    n = row.get("sessions") or 0
    if n < UNBAGGED_SESSIONS or per_session([row]) >= UNBAGGED_CLUES:
        return None
    told = state.get("unbagged")
    if told and (now - parse(told)).total_seconds() < UNBAGGED_AGAIN_H * 3600:
        return None
    return (f"The burn is not bagging: its last {n} sessions wrote {row.get('clues')} clues, "
            f"{per_session([row]):.1f} each against ~30 in a bag, at {usd(row.get('cost_per_clue'))}/clue.\n"
            "Find why the puzzles it is running are not bagged (tools/clue_bag.py --tails and --due on ids "
            "from .prereset.log, in the burn's own tree) and fix it now; do not wait to be asked.")


def unpriced(rows, state):
    """(the wake text, the models told of so far) when the newest row ran a model with no price
    row that the room was not told of; (None, those) otherwise. One alarm a model."""
    told = state.get("unpriced") or []
    new = [m for m in (rows[-1].get("unpriced") if rows else None) or [] if m not in told]
    if not new:
        return None, told
    names = ", ".join(new)
    return (f"No price for {names}: the burn's costs are recorded as unknown until it has one.\n"
            f"Add its row to tools/token_prices.py from {token_prices.SOURCE} (never a guess), update CURRENT if it is "
            "its family's newest, push, then `python3 tools/annotate_ledger.py reprice` fills the rows in."), told + new


def alarms(rows, state, now):
    """(wake text, what to note in the state, a few words) of each alarm that needs no baseline."""
    text, told = unpriced(rows, state)
    if text:
        yield text, {"unpriced": told}, "a model with no price"
    text = unbagged(rows, state, now)
    if text:
        yield text, {"unbagged": now.isoformat(timespec="seconds")}, "sessions of a few clues each"


def decide_cloud(kinds, dry_run, now, usual=None):
    """should_wake over each cloud series of `kinds`, each with its own memory of what the room was told.

    A cloud series is whatever papers went out, and a Mephisto clue costs half as much again as a Telegraph one,
    so the best level is only ever the cheapest mix. `usual` (burn_cloud.like_for_like's answer for the last hours,
    None when it cannot say) decides: a rise it puts down to the mix wakes nobody (12-31: +34% on a batch of
    Mephistos, on a night whose hints cost 0.90 of their usual price)."""
    commit = code_commit()
    for kind in sorted(kinds):
        try:
            state = json.loads(STATE.read_text())
        except (OSError, ValueError):
            state = {}
        rows = read_ledger(kind=kind)
        note = None
        text, told = unpriced(rows, state)
        if text:
            note = {"unpriced": told}
        else:
            reason, facts = should_wake(rows, commit[1], (state.get("cloud") or {}).get(kind, {}), now)
            if not reason:
                print(f"annotate ledger: {kind}: no wake - {facts}")
                continue
            if usual and usual["ratio"] <= 1 + REGRESS:
                print(f"annotate ledger: {kind}: no wake - {reason}, but the same kinds of puzzle usually cost as much "
                      f"({usual['ratio']:.2f}x over {usual['clues']:,} clues): another mix of papers")
                continue
            if usual:
                reason += f"; {usual['ratio']:.2f}x what the same kinds of puzzle usually cost"
            text = (f"Cloud hint batches cost more per hinted clue ({kind}; tools/annotate_ledger.py, rows with "
                    f"\"batch\"): {reason}\nLast batches: {', '.join(r['batch'] for r in window(rows))}. Find what "
                    "costs more in their usage and fix it.")
            note = {"cloud": {**(state.get("cloud") or {}), kind: {
                "woken": now.isoformat(timespec="seconds"), "commit": commit[1]}}}
        if dry_run:
            print("annotate ledger: WOULD WAKE (dry run)\n" + text)
            continue
        rc = wake_room.wake(text, WAKE_ROOM, quiet=False)
        if rc:
            print(f"annotate ledger: wake.sh exited {rc}; nothing recorded")
            return rc
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps({**state, **note}, indent=1) + "\n")
        print(f"annotate ledger: woke the room ({kind})")
    return 0


def decide(dry_run=False, now=None):
    now = now or now_utc()
    rows = read_ledger()
    commit = code_commit()
    state = {}
    try:
        state = json.loads(STATE.read_text())
    except (OSError, ValueError):
        pass
    for text, note, what in alarms(rows, state, now):
        if dry_run:
            print("annotate ledger: WOULD WAKE (dry run)\n" + text)
            return 0
        rc = wake_room.wake(text, WAKE_ROOM, quiet=False)
        if rc:
            print(f"annotate ledger: wake.sh exited {rc}; nothing recorded")
            return rc
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps({**state, **note}, indent=1) + "\n")
        print(f"annotate ledger: woke the room ({what})")
        return 0
    reason, facts = should_wake(rows, commit[1], state, now, read_no_lever())
    if not reason:
        print(f"annotate ledger: no wake - {facts}")
        return 0
    since = [r for r in rows if not commit[1] or parse(r["end"]) >= parse(commit[1])]
    text = work_order(reason, facts, since, commit)
    if dry_run:
        print("annotate ledger: WOULD WAKE (dry run)\n" + text)
        return 0
    # A real wake, not -q: should_wake only fires on a regression or an unmuted cause worth
    # fixing, and a quiet wake rode onto the next message (11-19). Every other hourly line
    # stays in the burn log (stdout above, .prereset.debug.log) and never wakes the room.
    rc = wake_room.wake(text, WAKE_ROOM, quiet=False)
    if rc:
        print(f"annotate ledger: wake.sh exited {rc}; nothing recorded")
        return rc
    top = (since[-1].get("top_causes") or [{}])[0].get("key")
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"woken": now.isoformat(timespec="seconds"), "top": top,
                                 "reason": reason, "commit": commit[1],
                                 "slow": facts["slow"] and facts["slow"].ratio,
                                 **{k: state[k] for k in ("unbagged", "unpriced", "cloud") if k in state}}, indent=1) + "\n")
    print(f"annotate ledger: woke the room ({reason})")
    return 0


RECORD_EVERY_S = 600   # the burn calls `record` at every checkpoint; each call loads the 80 MB audit cache
RECORD_STAMP = audit._CACHE_DIR / "ledger-record.stamp"


def record(since=None, until=None, dry_run=False):
    """One audit lock hold for both windows: the session cache is read once, not twice."""
    now = until or now_utc()
    if since is None and until is None and not dry_run:
        try:
            if time.time() - RECORD_STAMP.stat().st_mtime < RECORD_EVERY_S:
                return None  # the window since the last row only grows: a later call covers it
        except OSError:
            pass
        try:
            RECORD_STAMP.parent.mkdir(parents=True, exist_ok=True)
            RECORD_STAMP.touch()
        except OSError:
            pass
    with audit._exclusive():
        return _record(now, since, until, dry_run)


def _record(now, since, until, dry_run, clock=None):
    rows = read_ledger()
    min_start = None
    if since is None:
        floor = now - datetime.timedelta(hours=MAX_WINDOW_H)
        since = max(parse(rows[-1]["end"]), floor) if rows else now - datetime.timedelta(hours=FIRST_WINDOW_H)
        if rows and rows[-1].get("basis") != "end":
            # The last row was partitioned by start: it already counted every session that started
            # before its end (a running one for its minutes so far). Those are not counted again.
            min_start = parse(rows[-1]["end"])
    # `now` bounds the window when --until is given, but "finished" is judged at the real time
    clock = clock or now_utc()
    end = audit.settled_until(since, now, clock, min_start)
    if end <= since:
        print(f"annotate ledger: nothing has finished since {since.isoformat()} - no row")
        return None
    res = audit.window_audit(since, end, now=clock, min_start=min_start)
    if res["sessions"] < MIN_SESSIONS:
        print(f"annotate ledger: {res['sessions']} finished sessions since {since.isoformat()}, under "
              f"{MIN_SESSIONS} - no row")
        return None
    row = make_row(res, master_sha())
    print("annotate ledger row: " + json.dumps(row))
    # The same window's hint-backfill sessions: one row of their own, so the review reports
    # their $/clue apart from annotation's (none when no backfill ran).
    hint = audit.window_audit(since, end, HINT, now=clock, min_start=min_start)
    hint_row = make_row(hint, row["sha"], HINT) if hint["sessions"] else None
    if hint_row:
        print("annotate ledger hint row: " + json.dumps(hint_row))
    if not dry_run:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a") as fh:
            for r in (row, hint_row):
                if r:
                    fh.write(json.dumps(r) + "\n")
    return row


# Cloud batches (tools/cloud_burn.py) write most hints and no transcript here, so their rows come from the usage
# each batch reports (tools/burn_cloud.py `ledger` appends them). A cold solve costs more by nature, and so does a Listener: each is a series of its own,
# judged by should_wake like the home rows.
CLOUD_KINDS = {(False, False): "cloud", (False, True): "cloud-listener",   # {(cold, listener): the row's kind}
               (True, False): "cloud-cold", (True, True): "cloud-cold-listener"}
CLOUD_ADD_H = 24     # a batch whose report is older than this is no longer added
CLOUD_SETTLE_H = 6   # a puzzle not yet landed or refused this long after its batch's report counts as delivered
CLOUD_FIT_DAYS = 7   # the batches whose totals say what a clue of each kind costs


def cloud_settled(b, now_s):
    return bool(b["usage"]) and (now_s - b["at"] >= CLOUD_SETTLE_H * 3600
                                 or all(p["outcome"] != "pending" for p in b["puzzles"].values()))


def cloud_rows(batches, kinds, records, sha, have, now):
    """The ledger rows of the settled batches not in `have`, oldest first: one a batch and kind.
    `batches` as burn_cloud.batches gives them, `kinds` {batch: {pid: (cold, listener)}}.

    A batch reports one total for all its runs. It is split over its kinds by the clues each attempted times what a
    clue of that kind costs, fitted to the totals of the last CLOUD_FIT_DAYS days' batches."""
    now_s = now.timestamp()
    keys = list(CLOUD_KINDS)
    fit = [(n, b) for n, b in batches.items() if kinds.get(n) and b["usd"] and now_s - b["at"] < CLOUD_FIT_DAYS * 86400]
    seen = {k: [p["clues"] for n, b in fit for pid, p in b["puzzles"].items() if kinds[n][pid] == k and p["clues"]]
            for k in keys}
    mean = {k: statistics.mean(v) if v else DEFAULT_CLUES_PER_PUZZLE for k, v in seen.items()}

    def attempted(name, b):
        """{kind: clues attempted}; a run that brought nothing back attempted its kind's mean."""
        out = dict.fromkeys(keys, 0.0)
        for pid, p in b["puzzles"].items():
            out[kinds[name][pid]] += p["clues"] or mean[kinds[name][pid]]
        return out

    xs = [[attempted(n, b)[k] for k in keys] for n, b in fit]
    coef = least_squares(xs, [b["usd"] for _, b in fit], [1 / b["usd"] ** 2 for _, b in fit]) if fit else None
    total = sum(map(sum, xs))
    flat = sum(b["usd"] for _, b in fit) / total if total else 1.0
    rate = {k: (coef[i] if coef else 0) or flat for i, k in enumerate(keys)}   # a kind the fit cannot price: flat

    iso = lambda s: datetime.datetime.fromtimestamp(s, datetime.timezone.utc).isoformat(timespec="seconds")
    rows = []
    for name, b in sorted(batches.items(), key=lambda kv: kv[1]["at"] or 0):
        if name in have or not kinds.get(name) or not cloud_settled(b, now_s) or now_s - b["at"] > CLOUD_ADD_H * 3600:
            continue
        share = {k: rate[k] * n for k, n in attempted(name, b).items()}
        withheld = records.get(name) or {}
        unpriced = sorted({u["model"] for u in b["usage"] if token_prices.price(u["model"]) is None})
        for k in keys:
            mine = {pid: p for pid, p in b["puzzles"].items() if kinds[name][pid] == k}
            if not mine:
                continue
            landed = [pid for pid, p in mine.items() if p["outcome"] in ("landed", "pending")]
            gained = sum(mine[pid]["clues"] - withheld.get(pid, 0) for pid in landed)
            cost = None if b["usd"] is None else round(b["usd"] * share[k] / sum(share.values()), 4)
            row = {"start": iso(b["sent"]), "end": iso(b["at"]), "sha": sha, "kind": CLOUD_KINDS[k], "batch": name,
                   "sessions": len(mine), "puzzles": len(mine), "clues": gained,
                   "clues_without": sum(p["clues"] for p in mine.values()) - gained,
                   "lost": len(mine) - len(landed), "cost": cost,
                   "cost_per_clue": cost / gained if cost is not None and gained else None,
                   "turns_per_clue": None, "first_fail": None, "top_causes": [], "basis": "end"}
            if unpriced:
                row["unpriced"] = unpriced
            rows.append(row)
    return rows


REPRICE_DAYS = 3   # reprice looks this far back without --since: a new model's price is due within a day, and
                   # each row's audit reads every transcript written since it (all of 2026's took over 10 min)


def reprice(since=None, dry_run=False, now=None):
    """Fill in the rows of unknown cost (null, or the $0 written before 12-22) that end at or after
    `since` (default REPRICE_DAYS ago) from their sessions' transcripts at today's prices. A row is left alone when
    the audit of its window no longer finds the same sessions and clues, or a model still has no
    price. The audit lock is let go between rows, so the burn's own `record` is not held up.
    Returns the rows filled in."""
    now = now or now_utc()
    since = since or now - datetime.timedelta(days=REPRICE_DAYS)
    due = lambda r: (not r.get("cost") and r.get("sessions") and r.get("clues") and parse(r["end"]) >= since
                     and row_kind(r) in ("annotate", HINT))   # a cloud row has no transcripts here
    name = lambda r: (r["start"], r["end"], row_kind(r))
    priced = {}
    for row in filter(due, read_all(LEDGER)):
        res = audit.window_audit(parse(row["start"]), parse(row["end"]), row_kind(row), now=now)
        same = all(res[k] == row[k] for k in ("sessions", "puzzles", "clues"))
        if not same or res["cost"] is None:
            print(f"{row['end'][:16]} left as it is: "
                  + (f"no price for {', '.join(res['unpriced'])}" if same else "its transcripts have moved"))
            continue
        priced[name(row)] = res
        print(f"{row['end'][:16]} {row_kind(row)} {row['clues']} clues: {usd(res['cost'], 2)}, {usd(res['cost_per_clue'])}/clue")
    if priced and not dry_run:
        with audit._exclusive():   # `record` appends under it: no row is lost to the rewrite
            lines = LEDGER.read_text().splitlines(keepends=True)
            for i, line in enumerate(lines):
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                res = priced.get(name(row)) if due(row) else None
                if res is None:
                    continue
                row.update(cost=res["cost"], cost_per_clue=res["cost_per_clue"])
                row.pop("unpriced", None)
                spent = {c["key"]: c["cost_after_check"] for c in res["causes"]}
                for c in row.get("top_causes") or []:
                    c["cost_after_check"] = spent.get(c["key"], c.get("cost_after_check"))
                lines[i] = json.dumps(row) + "\n"
            tmp = LEDGER.with_name(LEDGER.name + ".tmp")
            tmp.write_text("".join(lines))
            tmp.replace(LEDGER)   # a new inode: read_jsonl_incremental reads it whole again
    print(f"annotate ledger: {len(priced)} row(s) {'would be ' if dry_run else ''}repriced")
    return len(priced)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", nargs="?", choices=["record", "decide", "report", "reprice"])
    ap.add_argument("--no-lever", metavar="CAUSE",
                    help="mark a top cause (its key or label) investigated with no lever: the alert "
                    "stays quiet until its wall s/clue (else $/clue) passes 1.5x the recorded or 14 days pass")
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--dry-run", action="store_true",
                    help="record: print the row, append nothing; decide: print the wake, send nothing")
    args = ap.parse_args(argv)
    try:
        if args.no_lever:
            rec = mark_no_lever(args.no_lever, read_ledger(), code_commit())
            print(f"annotate ledger: no-lever recorded {rec}" if rec else
                  f"annotate ledger: no top cause matches {args.no_lever!r} since the last code commit")
            return 0 if rec else 1
        if not args.cmd:
            ap.error("a command (record, decide) or --no-lever is required")
        if args.cmd == "report":
            for kind, d in report().items():
                pc = d["cost_per_clue"]
                print(f"{kind}: {d['rows']} rows, {d['clues']} clues, ${d['cost']:.2f}, "
                      + f"{usd(pc, 4)}/clue"
                      + (f" ({d['clues'] - d['priced_clues']} clues of unknown cost left out)"
                         if d["clues"] > d["priced_clues"] else ""))
            return 0
        if args.cmd == "reprice":
            reprice(audit.parse_time(args.since) if args.since else None, args.dry_run)
            return 0
        if args.cmd == "decide":
            return decide(args.dry_run) or decide_cloud(CLOUD_KINDS.values(), args.dry_run, now_utc())
        row = record(audit.parse_time(args.since) if args.since else None,
                     audit.parse_time(args.until) if args.until else None, args.dry_run)
        return decide(args.dry_run) if row else 0
    except Exception as e:  # never fail the burn
        print(f"annotate ledger: skipped, {type(e).__name__}: {e}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
