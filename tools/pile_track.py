#!/usr/bin/env python3
"""When each pile of /progress/ (tools/coverage_plans.py) was last worked on, and a wake for its owner after an
hour in which nothing was, or after three in which nobody checked why it waits.

    python3 tools/pile_track.py tick [--alarm] [--publish]   # the cryptic-pile-track plugin, every five minutes
    python3 tools/pile_track.py show                         # every pile as the state has it, and what would alarm
    python3 tools/pile_track.py note azed copy [--action read|refused|ruled_out] [--key 1763]
    python3 tools/pile_track.py wait azed copy --until 2026-12-27T09:00 --why "reader fix is being tested" [--of 57] [--size 57]
    python3 tools/pile_track.py checked azed copy [PAPER PILE ...] --found "what was looked at"

A tick reads only what was added since the last one: new lines of the logs below, from the byte it stopped at, and the
new commits of origin/master as this machine already fetched it. It recounts nothing and reads nothing off the
media disk. The nightly count (progress_counts.json) resets the piles' sizes; times are never reset.

  commits      a puzzle added (its pile shrinks, "answers" or "hints" grows), answered, or hinted
  FETCHED      tools/gale_fetch.py's downloads; DOCS, its lookups
  EDITIONS     the pages laid out from archive.org (tools/fetch_nation_scans.py, fetch_archive_org_editions.py)
  FT_ATTEMPTS  tools/ft_pdf_puzzles.py's reads (a line carries no time: the file's is taken)
  BOOK_PAGES   tools/acquire_book.py's pages that print a held puzzle; BOOK_READS, committed after each book
  NOTES        tools/pile_notes.py's lines, from a tool or a worker whose work leaves no other record
  FEED         the desktop reader's own events, a file a day, copied by sftp from local.json's pile_feed folder

A puzzle's pile is the one the nightly ledger had it in (coverage.write_piles); one it does not name is
taken from the likeliest of DEFAULTS. Any lookup, read or refusal is work; a puzzle filed, ruled out or moved to the next
pile also finishes one.

status() is "idle" only where a record of the work reaches here. Without one the pile is "dark", and only a day
with nothing finished alarms. A desktop feed that is down, or that never wrote, makes its piles dark and alarms none
of them; a feed that stopped is told once. A pile whose worker is busy on another paper is "turn" for TURN_MAX, one
with a time to wait for "wait", until it is well past the size its reason was given at (outgrown()).
"""
import argparse
import collections
import datetime
import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import coverage_plans
import local_config
import pile_notes
import pile_reasons
import progress
import series as series_meta
import set_aside
import wake_room
from coverage_plans import SCANS, SITE
from pile_notes import NOTES, STORE

ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()
STATE, FEED = STORE / "state.json", STORE / "feed"
#: {"at", "keys": {series: {pile: [print date or number]}}}: coverage.write_piles, nightly.
PILES = Path(os.environ.get("COVERAGE_STATE", HOME / ".cache" / "coverage_ledger")) / "piles.json"
FETCHED = HOME / ".cache" / "gale_inbox" / "fetched.json"
DOCS = HOME / ".cache" / "gale_inbox" / "docs.json"
FT_ATTEMPTS = HOME / ".cryptic-teacher" / "media-manifest" / "ft-pdf-attempts.jsonl"
EDITIONS = FT_ATTEMPTS.with_name("archiveorg-editions.jsonl")
BOOK_PAGES = FT_ATTEMPTS.with_name("book-reprints.jsonl")
BOOK_READS = "tools/data/book_reads.json"
MASTER = "refs/remotes/origin/master"
#: The one-commit branch /progress/ reads LIVE from; no workflow runs on it, since it holds no workflow.
BRANCH, LIVE = "live-status", "piles.json"

HOUR = 3600
IDLE = HOUR              # no work for this long alarms
AGAIN = 3 * HOUR         # and the same spell again after this
ROOM_GAP = HOUR          # a room is woken at most this often
RELAY_CAP = 7500         # characters of a wake another room passes on: the bridge cuts one past 8000
RECHECK = 3 * HOUR       # a wait nobody has checked for this long is asked about, and a room at most this often
ACCOUNT_GAP = HOUR / 2   # code looks for the reasons itself (account) at most this often
GREW = 10                # a pile at more than twice the size its wait's reason was given at, and this many over, has outgrown it
LEDGER_BY = "14:45"      # the last try at the day's ledger starts at 13:50 and is stopped 30 minutes on
LISTED = 15              # piles a wake gives a line each; the rest it names
TURN_MAX = 3 * HOUR      # how long "its worker is busy on another paper" excuses a pile
DARK_IDLE = 24 * HOUR    # nothing finished for this long, where no record of the work reaches here
FEED_STALE = HOUR        # the desktop feed is down: its newest line is older (it writes one every ten minutes)
GALE_KEPT = 10 * 24 * HOUR  # how long the archive's answer for a date is kept
COUNT_HOUR = 6           # the nightly count's hour
#: A first run reads this much of each log's end, and this far back in the commits.
FIRST_BYTES, FIRST_AGE = 8_000_000, 24 * HOUR
#: Piles nobody is asked to hurry: special forms are built one by one, by hand; "unsorted" is the next count's.
NO_ALARM = {"form", "unsorted"}

#: The Gale archives' papers by product code: (weekday paper, Sunday paper). A lookup of a KIND names its own.
GALE = {"TTDA": ("times", None), "LSNR": ("listener", "listener"), "TGRH": ("telegraph", "sundaytel"),
        "FTHA": ("ftcryptic", None), "INDA": ("independent", "beelzebub"), "STHA": (None, "sundaytimes"),
        "TLSH": ("tls", "tls")}
#: The first word of a lookup's kind (gale_docs.KINDS), "inda-prize" whole.
KINDS = {"inda-prize": "indysunday", "beelzebub": "beelzebub","mephisto": "mephisto", "jumbo": "timesjumbo", "listener": "listener"}
#: The desktop reader's names of papers, where they are not the series'.
FEED_PAPERS = {"ft": "ftcryptic", "guardian": "cryptic", "sunday-times": "sundaytimes", "sunday-telegraph": "sundaytel",
               "independent-on-sunday": "beelzebub", "times-jumbo": "timesjumbo"}
#: How an archive.org edition's item starts, for each paper laid out from there.
ITEMS = {"NationScans": "nation", "FinancialTimes": "ftcryptic", "TheGuardian": "cryptic", "per_times": "times", "NewsUK": "times",
         "TheDailyTelegraph": "telegraph", "SundayTelegraph": "sundaytel"}
FETCH_PAPERS = {p for pair in GALE.values() for p in pair if p} | set(KINDS.values())
#: Where a puzzle the nightly map does not name is taken from: the unread pages, else the largest of these piles.
FETCH = ("download", "unlisted", "wrong-page")
READ = ("read", "reread", "wrong-page", "mismatch", "clue-checks", "landing", "reprint", "clue-list")
FILED = (*READ, "found", "copy", "own-page", "blog", "book", "grid", "form", "download", "unlisted", "unsorted")
DEFAULTS = {"lookup": FETCH, "download": FETCH, "filed": FILED}


#: What a command may name.
PAPERS = sorted({*series_meta.SERIES, "canberra"})


def epoch(text):
    """Seconds of an ISO time or a number, None for neither."""
    if isinstance(text, (int, float)):
        return float(text)
    try:
        return datetime.datetime.fromisoformat(text).timestamp()
    except (TypeError, ValueError):
        return None


def local(t):
    return datetime.datetime.fromtimestamp(t).strftime("%-d %b %H:%M") if t else "never seen"


def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


# -------------------------------------------------------------- reading what is new

def new_lines(path, marks):
    """The JSON lines added to `path` since marks[path.name], which moves past them. A half-written last line is
    left for the next tick; a file that shrank was rewritten, and is read from FIRST_BYTES before its end."""
    try:
        size = path.stat().st_size
    except OSError:
        return []
    start = marks.get(path.name)
    first = start is None or start > size
    if first:
        start = max(size - FIRST_BYTES, 0)
    with path.open("rb") as f:
        f.seek(start)
        data = f.read(size - start)
    end = data.rfind(b"\n") + 1
    marks[path.name] = start + end
    rows = []
    for line in data[:end].splitlines()[1 if first and start else 0:]:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def gale_paper(prod, date, kind=None):
    """The series of a page of product `prod` printed on `date`, None when it is none of ours."""
    if kind and not kind.startswith("page-"):
        return KINDS.get(kind) or KINDS.get(kind.split("-")[0])
    weekday, sunday = GALE.get(prod, (None, None))
    try:
        return sunday if datetime.date.fromisoformat(date).weekday() == 6 else weekday
    except (TypeError, ValueError):
        return None


def gale_events(marks, kinds):
    """The lookups and downloads of tools/gale_fetch.py. `kinds` keeps {document: kind} between ticks, since the
    download of a page only names its document, and one Sunday paper prints two crosswords."""
    out = []
    for row in new_lines(DOCS, marks):
        val, parts = row.get("_val"), str(row.get("_key")).split("/")
        if isinstance(val, dict) and len(parts) in (2, 3) and epoch(val.get("at")):
            kind = val.get("kind") or (parts[1] if len(parts) == 3 else None)
            if val.get("doc") and kind:
                kinds[val["doc"].upper()] = kind
            out.append({"at": epoch(val["at"]), "paper": gale_paper(parts[0], parts[-1], kind), "key": parts[-1],
                        "action": "lookup", "said": "found" if val.get("doc") else "none"})
    for row in new_lines(FETCHED, marks):
        val = row.get("_val")
        if isinstance(val, dict) and epoch(val.get("at")):
            kind = kinds.pop(str(row.get("_key")).upper(), None)
            out.append({"at": epoch(val["at"]), "paper": gale_paper(val.get("prod"), val.get("date"), kind),
                        "key": val.get("date"), "action": "download", "said": "came"})
    return out


def edition_events(marks):
    """The pages laid out from archive.org."""
    out = []
    for row in new_lines(EDITIONS, marks):
        item, _, day = str(row.get("edition")).partition("/")
        paper = next((p for start, p in ITEMS.items() if item.startswith(start)), None)
        if paper and epoch(row.get("at")):
            out.append({"at": row["at"], "paper": paper, "key": day[:10], "action": "download"})
    return out


def ft_events(marks):
    """One read of the FT's own pages when tools/ft_pdf_puzzles.py added any, at the file's own time."""
    if not new_lines(FT_ATTEMPTS, marks):
        return []
    return [{"at": FT_ATTEMPTS.stat().st_mtime, "paper": "ftcryptic", "pile": "own-page", "action": "read"}]


def book_events(marks):
    """The book pages found to print a held puzzle; each read of a whole book is a commit (commit_events)."""
    return [{"at": row["at"], "paper": "book", "pile": "book", "action": "read"} for row in new_lines(BOOK_PAGES, marks)
            if epoch(row.get("at"))]


def noted_events(marks):
    """NOTES' rows, as pile_notes.add writes them."""
    return [{**row, "at": epoch(row.get("at")), "noted": True} for row in new_lines(NOTES, marks)
            if epoch(row.get("at")) and row.get("paper")]


def feed_events(marks):
    """The desktop reader's rows: a page it read, and its queue. What it filed is counted when the commit lands."""
    out = []
    for path in sorted(FEED.glob("events-*.jsonl")):
        for row in new_lines(path, marks):
            at = epoch(row.get("at"))
            if not at or not row.get("paper"):
                continue
            ev = {"at": at, "paper": FEED_PAPERS.get(row["paper"], row["paper"]), "feed": True}
            if row.get("kind") == "queue":
                out.append({**ev, "action": "queue", "until": epoch(row.get("starts")),
                            "estimated": bool(row.get("estimated"))})
            elif row.get("kind") == "page":
                action = row.get("action")
                out.append({**ev, "key": row.get("date") or row.get("number"), "cause": row.get("cause"),
                            "action": "read" if action == "filed" else action})
    return out


def git(*args, stdin=None):
    return subprocess.run(["git", "-C", str(ROOT), *args], input=stdin, check=True, capture_output=True, timeout=600).stdout


def blobs(shas):
    """{sha: puzzle} of git's blobs."""
    shas = list(dict.fromkeys(shas))
    if not shas:
        return {}
    data, out, i = git("cat-file", "--batch", stdin="\n".join(shas).encode() + b"\n"), {}, 0
    for sha in shas:
        end = data.index(b"\n", i)
        size = int(data[i:end].split()[2])
        out[sha] = json.loads(data[end + 1:end + 1 + size])
        i = end + size + 2
    return out


def commits(old, new):
    """[(time, {puzzle id: (old blob or None, new blob)}, {clues-only ids dropped}, whether a book was read)] of
    old..new, oldest first."""
    text = git("log", "--reverse", "--format=%x00%ct", "--raw", "--no-abbrev", "--no-renames", "--no-merges",
               f"{old}..{new}", "--", "puzzles", "clues_only", BOOK_READS).decode()
    out = []
    for block in text.split("\0")[1:]:
        lines = block.splitlines()
        was, now, dropped, book = {}, {}, set(), False
        for line in lines[1:]:
            if not line.startswith(":") or not line.endswith(".json"):
                continue
            meta, path = line.split("\t", 1)
            _, _, before, after, _ = meta.split()
            pid = Path(path).stem
            book = book or path == BOOK_READS
            if path.startswith("clues_only/"):
                if not after.strip("0"):
                    dropped.add(pid)
            elif path.count("/") == 3:  # puzzles/<series>/<year>/<id>.json (tools/puzzle_paths.py)
                if before.strip("0"):
                    was[pid] = before
                if after.strip("0"):
                    now[pid] = after
        out.append((int(lines[0]), {p: (was.get(p), sha) for p, sha in now.items()}, dropped, book))
    return out


def stage(puzzle, later):
    """(answers, hints, solved, hinted, aside): how many a puzzle has of each, the index's own word on whether that is
    all, and whether it is set aside (set_aside.on_site, `later` its hand list): then it is in no pile."""
    import puzzle_io  # slow, so only where commits came
    entries, solved = puzzle["entries"], puzzle_io.puzzle_is_solved(puzzle)
    hinted = solved and puzzle_io.hints_complete(puzzle)
    return (sum(bool(e.get("solution")) for e in entries), sum(bool(e.get("annotation")) for e in entries), solved,
            hinted, bool(set_aside.on_site(puzzle.get("id"), solved, hinted, puzzle_io.stuck_unsolved(puzzle), later)))


def commit_events(old, new):
    out, later = [], set_aside.load_later()
    for at, files, dropped, book in commits(old, new):
        if book:
            out.append({"at": at, "paper": "book", "pile": "book", "action": "read"})
        held = blobs([s for pair in files.values() for s in pair if s])
        for pid, (before, after) in files.items():
            puzzle, (series, number) = held[after], series_meta.parse_id(pid)
            answers, hints, solved, hinted, aside = stage(puzzle, later)
            ev = {"at": at, "paper": series}
            if before is None:
                out.append({**ev, "action": "filed", "key": puzzle.get("date"), "number": number,
                            **({"pile": "grid"} if pid in dropped else {}),
                            "to": None if hinted or aside else "hints" if solved else "answers"})
                continue
            had = stage(held[before], later)
            if solved and not had[2] and not had[4]:
                out.append({**ev, "pile": "answers", "action": "filed", "to": None if hinted or aside else "hints"})
            elif aside and not had[4]:  # it leaves its pile, neither finished nor on to another
                out.append({**ev, "pile": "hints" if solved else "answers", "action": "filed"})
            elif answers > had[0]:
                out.append({**ev, "pile": "answers", "action": "read"})
            if hinted and not had[3] and not had[4]:
                out.append({**ev, "pile": "hints", "action": "filed"})
            elif hints > had[1] and not hinted and not aside:
                out.append({**ev, "pile": "hints", "action": "read"})
    return out


# -------------------------------------------------------------- the state

def row_at():
    """When the newest day's row of tools/data/progress.json was counted: the commit that brought it here. 0: git cannot say."""
    try:
        return int(git("log", "-1", "--format=%ct", "--", "tools/data/progress.json") or 0)
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


def resize(state, name, by, at):
    """Move a pile's size by an event of time `at`, kept for the next count to stand on (counted)."""
    pile = state["piles"].setdefault(name, {"n": 0})
    pile["n"] = max(pile["n"] + by, 0)
    state.setdefault("moves", []).append([at, name, by])


def count_at(state, name):
    """The time a pile's last count is of. The answers and hints piles are counted by the site's row, the others by the
    nightly ledger: by the ledger's later time, what was solved and hinted between the two would wait again."""
    at = state.get("counted_at", 0)
    return state.get("site_at", at) if name.split("/", 1)[1] in pile_reasons.HINTS else at


def caught_up(c, gridless):
    """The history row `c` with the files its count has and it has not: a row is older than the night's count until the
    day's own is recorded, and what was filed between read as puzzles no bucket explained (01-02: 188 of Canberra's).
    They count as finished, so no pile grows by them. The count's `acquired` holds the `gridless` clue lists too,
    which no row files."""
    filed, solved, hinted = c[progress.FILED:progress.HINTED + 1]
    new = max((c[progress.ACQUIRED] or 0) - gridless - filed, 0)
    return [*c[:progress.FILED], filed + new, solved + new, hinted + new, *c[progress.HINTED + 1:]]


def counted(state, now):
    """Set each pile's size from the newest nightly count, once a count; the times stay. A row counted at noon and read
    at four knows nothing of what moved between, so those moves are put on top of it (12-27: without them Nation's 40
    hinted that afternoon waited for hints again, and 400 Canberra puzzles filed since were none)."""
    counts, days = progress.load_counts(), progress.load()
    day = max(days)
    row, piles = progress.with_counts(days[day], counts), counts.get("piles", {})
    # The day's row is counted again after the night's: with the piles' own totals alone here the morning's sizes stood all
    # day (12-27: 16 puzzles "waiting for hints" that had them, and 16 of Mephisto's held ones not counted).
    site = [sum(c[i] or 0 for c in row.values()) for i in (progress.FILED, progress.SOLVED, progress.HINTED)]
    # The counting code is part of the stamp: with the data alone a mended count left the old sizes up (01-02).
    code = [Path(f).stat().st_mtime_ns for f in (__file__, progress.__file__)]
    stamp = f"{day} {counts.get('at')} {sum(sum(b.values()) for b in piles.values())} {site} {code}"
    if state.get("counted") == stamp:
        return
    lists, aside = progress.clue_lists(), progress.aside_clue_lists()
    sizes = {f"{s}/{key}": n for s, c in row.items()
             for key, n in progress.split(caught_up(c, lists[s]), piles.get(s, {}), lists[s], aside[s]).piles.items()}
    fell = {**{f"{s}/{key}": d for s, keys in counts.get("moved", {}).items() for key, d in keys.items()},
            **{f"{s}/{key}": d for (s, key), (_, d) in progress.site_piles(days).items()}}
    site_at = row_at()
    since = max(epoch(load(PILES, {}).get("at")) or 0, site_at)
    state["counted_at"], state["site_at"] = since or now, site_at or since or now
    state["moves"] = [m for m in state.get("moves", ()) if m[0] > count_at(state, m[1])]
    moved = collections.Counter()
    for _, name, by in state["moves"]:
        moved[name] += by
    for name in sizes.keys() | state["piles"].keys():
        pile = state["piles"].setdefault(name, {})
        pile["n"] = max(sizes.get(name, 0) + moved[name], 0)
        if name in fell:  # the pile shrank before that morning's count: a bound for a pile no event has reached
            pile["fell"] = epoch(fell[name]) + COUNT_HOUR * HOUR
    state["counted"] = stamp


def index(state):
    """{series: {key: pile}} of the nightly map, with the moves seen since (state "moved") on top."""
    held = load(PILES, {})
    if state.get("map_at") != held.get("at"):
        state["map_at"], state["moved"] = held.get("at"), {}
    out = {}
    for part in ("keys", "dates"):  # each puzzle under its own key, and under its page's date
        for s, piles in held.get(part, {}).items():
            out.setdefault(s, {}).update({str(k): pile for pile, keys in piles.items() for k in keys})
    for name, pile in state.setdefault("moved", {}).items():
        s, key = name.split("/", 1)
        out.setdefault(s, {})[key] = pile
    return out


def names(ev):
    """What the nightly map may call an event's puzzle: its print date, its number, or (the Canberra Times's) its id."""
    return str(ev.get("key")), str(ev.get("number")), f"{ev.get('paper')}-{ev.get('number')}"


def pile_of(state, known, ev):
    """The pile an event belongs to, or None: its own word, the nightly map's (`known`, the paper's), or
    a guess."""
    if ev.get("pile"):
        return ev["pile"]
    for k in names(ev):
        if k in known:
            return known[k]
    if known and ev["action"] in ("lookup", "download"):
        return None  # asked for a puzzle that is filed already, or outside the target
    sizes = {k: state["piles"].get(f"{ev['paper']}/{k}", {}).get("n", 0) for k in DEFAULTS.get(ev["action"], READ)}
    return "read" if sizes.get("read") else max((k for k in sizes if sizes[k]), key=sizes.get, default=None)


def next_pile(ev, pile):
    """Where an event sends its puzzle, or None for off the piles."""
    if ev["action"] == "download":
        return "read"
    if ev["action"] in ("read", "reread", "refused") and ev.get("cause"):
        to = coverage_plans.plan_key("gale", ev["cause"])
        return to if to in coverage_plans.PLANS else pile
    return ev.get("to") if ev["action"] in ("filed", "ruled_out") else pile


def record(state, where, ev):
    """Take one event onto its pile."""
    s, action, at, piles = ev.get("paper"), ev.get("action"), ev["at"], state["piles"]
    if not s:
        return
    if ev.get("feed"):
        if at - last_word(state) >= FEED_STALE:  # it wrote nothing before this: what was read till now is not known
            state["feed_since"] = at
        papers = state.setdefault("feed_papers", {})
        papers[s] = max(papers.get(s, 0), at)
    if action == "queue":
        for key in READ:
            pile = piles.get(f"{s}/{key}")
            if pile is None or not ev.get("until") or pile.get("why") and pile["until"] > at:
                continue  # an owner's own `wait` stands until it ends
            # The queue gives a new start each time it slips: the first one given since the pile was worked on stands.
            if pile.get("given", -1) < last_touch(pile) or ev["until"] < pile["until"]:
                pile.update(until=ev["until"], given=at, checked=at, estimated=ev.get("estimated"))
                pile.pop("why", None)  # an ended `wait`'s reason is not this start's
                pile.pop("found", None)
        return
    if action in ("wait", "checked") and ev.get("size") is not None:  # counted by hand, until the next count
        name = f"{s}/{ev['pile']}"
        resize(state, name, ev["size"] - piles.get(name, {}).get("n", 0), at)
    if action == "wait":
        row = piles.setdefault(f"{s}/{ev['pile']}", {"n": 0})
        row.update(until=epoch(ev.get("until")), why=ev.get("why"), noted=at, checked=at, estimated=False, sized=ev.get("of") or row["n"])
        row.pop("found", None)
        pile_reasons.answered(row, at)
        return
    if action == "checked":  # a look at why it waits: no work on the pile, and no later end
        row = piles.get(f"{s}/{ev['pile']}")
        if row is not None:
            row.update(checked=at, found=ev.get("found"), sized=row["n"])
            pile_reasons.answered(row, at)
        return
    known = where.setdefault(s, {})
    pile = pile_of(state, known, ev)
    if not pile:
        return
    row = piles.setdefault(f"{s}/{pile}", {"n": 0})
    row["work"] = max(row.get("work", 0), at)
    # With no map of the paper there is no telling apart the piles one worker takes: none of them is idle.
    guess = () if known or ev.get("pile") or action == "filed" else FETCH if action in ("lookup", "download") else READ
    for key in guess:
        if f"{s}/{key}" in piles:
            piles[f"{s}/{key}"]["maybe"] = max(piles[f"{s}/{key}"].get("maybe", 0), at)
    if ev.get("noted"):
        row["noted"] = at
    to = next_pile(ev, pile)
    if to == pile:
        return
    row["done"] = max(row.get("done", 0), at)
    hour = str(int(at // HOUR))
    row.setdefault("hours", {})[hour] = row.setdefault("hours", {}).get(hour, 0) + 1
    for key, by in ((pile, -1), (to, 1)):
        if key and at >= count_at(state, f"{s}/{key}"):
            resize(state, f"{s}/{key}", by, at)
    for k in names(ev):
        if k in known:
            known[k] = state["moved"][f"{s}/{k}"] = to


def update(state, now):
    """Take in everything new; how many events that was."""
    state.setdefault("piles", {})
    marks = state.setdefault("marks", {})
    counted(state, now)
    where = index(state)
    new = git("rev-parse", MASTER).decode().strip()
    old = state.get("commit") or git("rev-list", "-1", f"--before={int(now - FIRST_AGE)}", new).decode().strip()
    events = [*gale_events(marks, state.setdefault("kinds", {})), *edition_events(marks), *ft_events(marks), *book_events(marks),
              *noted_events(marks), *feed_events(marks), *(commit_events(old, new) if old != new else ())]
    if "gale" not in state:  # what the archive said before this was kept
        pile_reasons.note_gale(state, gale_events({}, {}))
    pile_reasons.note_gale(state, events)
    state["gale"] = {k: v for k, v in state["gale"].items() if now - v[1] < GALE_KEPT}
    state["commit"] = new
    for ev in sorted(events, key=lambda e: e["at"]):
        record(state, where, ev)
    day_ago = int(now // HOUR) - 24
    for pile in state["piles"].values():
        if "hours" in pile:
            pile["hours"] = {h: n for h, n in pile["hours"].items() if int(h) > day_ago}
    state["at"] = now
    return len(events)


# -------------------------------------------------------------- what stands still

def worker(name):
    """The shared worker of a pile, which takes one paper at a time: the archive fetcher, the scan reader, the hints,
    the answers. None: no such worker."""
    s, key = name.split("/", 1)
    if key in ("hints", "answers"):
        return key
    if key in READ:
        return "reader"
    return "fetch" if key in ("download", "unlisted") and s in FETCH_PAPERS else None


def last_word(state):
    """When the desktop feed's newest line was written; 0 when it never wrote one."""
    return max(state.get("feed_papers", {}).values(), default=0)


def recorded(state, name, now):
    """Whether a record of the work on this pile reaches here, so that silence means nobody is at it."""
    s, key = name.split("/", 1)
    if key not in READ and worker(name) or name in ("ftcryptic/own-page", "book/book", "nation/download") or state["piles"][name].get("noted"):
        return True
    return key in READ and s in state.get("feed_papers", {}) and now - last_word(state) < FEED_STALE


def last_done(pile):
    return max(pile.get("done", 0), pile.get("fell", 0))


def last_touch(pile):
    return max(pile.get("work", 0), pile.get("maybe", 0), last_done(pile))


def outgrown(pile):
    """Whether the pile is well past the size its wait's reason was given or last checked at: the reason was of those
    puzzles, not of what came since (12-27: 513 Financial Times puzzles stood behind a reason for 3), so it holds no more.
    A wait with no size on record (0: given before the first count) is not judged."""
    sized = pile.get("sized") or 0
    return bool(pile.get("why") and sized and pile["n"] > 2 * sized and pile["n"] - sized >= GREW)


def statuses(state, now):
    """{pile: working, wait, turn, dark or idle} of the target's piles with puzzles in them. A wait whose pile has
    outgrown its reason is none."""
    busy = collections.Counter()
    for name, pile in state["piles"].items():
        busy[worker(name)] = max(busy[worker(name)], pile.get("work", 0))
    del busy[None]

    def status(name, pile):
        seen = state.get("feed_since", 0) if name.split("/", 1)[1] in READ else 0
        still = now - max(last_touch(pile), seen)
        if now - last_touch(pile) < IDLE:
            return "working"
        if (pile.get("until") or 0) > now and not outgrown(pile):
            return "wait"
        if not recorded(state, name, now):
            return "dark"
        if still < IDLE:
            return "dark"  # its record began less than an hour ago
        return "turn" if still < TURN_MAX and now - busy[worker(name)] < IDLE else "idle"
    return {name: status(name, pile) for name, pile in state["piles"].items()
            if pile.get("n") and name.split("/", 1)[1] in coverage_plans.PLANS}


def only(pile):
    """What a wake adds for a pile account() explained but for a few."""
    ids = pile.get("open") or ()
    more = f" and {len(ids) - LISTED} more" if len(ids) > LISTED else ""
    return f" Code accounts for all but {len(ids)} of them, so look at these alone: {' '.join(ids[:LISTED])}{more}." if ids else ""


def account(state, now):
    """Give each pile about to be asked about its reason where code can say why every puzzle in it waits (pile_reasons).
    Within ACCOUNT_GAP again only for a pile not looked at then, or whose size a count has changed since."""
    due = {name for rows in (*alarms(state, now).values(), *unchecked(state, now).values()) for name, _ in rows}
    due = {k: [n for n in due if n.split("/", 1)[1] in k] for k in (pile_reasons.HINTS, pile_reasons.PAGES)}
    asked = [name for rows in due.values() for name in rows]
    lately = now - state.get("accounted", 0) < ACCOUNT_GAP
    tried = state.get("tried", {}) if lately else {}
    if all(name in tried and tried[name] == state["piles"][name]["n"] for name in asked):
        return
    if not lately:
        state["accounted"] = now
    busy = collections.Counter()
    for name, pile in state["piles"].items():
        kind = worker(name) and ("hints" if name.split("/", 1)[1] in pile_reasons.HINTS else worker(name))
        busy[kind] = max(busy[kind], pile.get("work", 0))

    def moving(name):
        return now - busy["hints" if name.split("/", 1)[1] in pile_reasons.HINTS else worker(name)] < RECHECK
    for kind, rows in due.items():
        try:
            paused = pile_reasons.pause(state, now) if rows and kind is pile_reasons.HINTS else None
            found = rows and (pile_reasons.of_hints(state, now, paused=paused) if kind is pile_reasons.HINTS else
                              pile_reasons.of_pages(state, now, index(state), gale_paper))
        except (OSError, EOFError, ValueError, KeyError) as err:
            print(f"no reasons for {', '.join(kind)}: {err!r}", file=sys.stderr)
            continue
        if found:
            pile_reasons.settle(state, now, rows, found, moving, paused)
    state["tried"] = {**tried, **{name: state["piles"][name]["n"] for name in asked}}


def alarms(state, now):
    """{room: [(pile, line)]} of the piles to alarm about, the largest first."""
    out = collections.defaultdict(list)
    for name, at in sorted(statuses(state, now).items(), key=lambda kv: -state["piles"][kv[0]]["n"]):
        s, key = name.split("/", 1)
        pile, plan = state["piles"][name], coverage_plans.plan(s, key)
        if key in NO_ALARM:
            continue
        if at == "idle":
            line = (f"last worked on {local(max(pile.get('work', 0), pile.get('done', 0)))}" if pile.get("work") else
                    f"no work seen; it shrank before the count of {local(pile['fell'])}" if pile.get("fell") else
                    "no work seen on it yet")
            if outgrown(pile):
                line += f"; its wait was given for {pile['sized']:,} of them"
            elif pile.get("until"):
                line += f"; it was to start by {local(pile['until'])}"
        elif at == "dark" and now - last_done(pile) >= DARK_IDLE and (
                plan.owner == SITE or now - last_word(state) < FEED_STALE <= now - state.get("feed_since", now)):
            line = f"last finished one {local(last_done(pile))}; no record of the work between reaches the tracker"
        else:
            continue
        out[plan.owner].append((name, f"- {s} {key}: {pile['n']:,} puzzles, {line}.{only(pile)}"))
    return dict(out)


def unchecked(state, now):
    """{room: [(pile, line)]} of the waiting piles whose reason nobody checked in RECHECK, and of those that outgrew
    theirs, whatever is being done on them and however lately it was checked; the largest first."""
    out = collections.defaultdict(list)
    for name, at in sorted(statuses(state, now).items(), key=lambda kv: -state["piles"][kv[0]]["n"]):
        s, key = name.split("/", 1)
        pile = state["piles"][name]
        over = outgrown(pile) and (pile.get("until") or 0) > now
        if key in NO_ALARM or not over and (at != "wait" or now - pile.get("checked", 0) < RECHECK):
            continue
        why = pile.get("why") or ("none given: the start is the desktop reader's queue's"
                                  + (", an estimate" if pile.get("estimated") else ""))
        checked = local(pile["checked"]) if pile.get("checked") else "never"
        out[coverage_plans.plan(s, key).owner].append(
            (name, f"- {s} {key}: {pile['n']:,} puzzles, waits until {local(pile['until'])}, last checked {checked}. "
                   + (f"It has outgrown its reason, given for {pile['sized']:,}, and no longer counts as waiting. " if over else "")
                   + f"Reason: {why}{only(pile)}"))
    return dict(out)


def sent(rc):
    """Whether a wake is done with: taken, or refused for good."""
    return rc in (0, wake_room.REFUSED)


def fit(text):
    """`text` within RELAY_CAP: the last rows that do not fit are named without their lines."""
    lines, dropped = text.split("\n"), []
    rows = [i for i, line in enumerate(lines) if line.startswith("- ")]

    def joined():
        more = f"\nWithout their lines here (`python3 tools/pile_track.py show`): {', '.join(dropped)}." if dropped else ""
        return "\n".join(lines) + more
    while rows and len(joined()) > RELAY_CAP:
        dropped.insert(0, lines.pop(rows.pop())[2:].split(":")[0])
    return joined()


def pass_on(state, now, held, tell):
    """One wake for each room another passes words on to (wake_room.RELAY), its alarms and rechecks together, at most
    one in ROOM_GAP. `held`: {owner: [(text, mark)]}; each mark is made once the wake is sent."""
    relayed = state.setdefault("relayed", {})
    for room, parts in held.items():
        if now - relayed.get(room, 0) >= ROOM_GAP and sent(tell(fit("\n\n".join(t for t, _ in parts)), room, quiet=False)):
            relayed[room] = now
            for _, mark in parts:
                mark()


def recheck(state, now, tell, held):
    """Ask each owner to prove its unchecked waits: one wake naming all, at most one in RECHECK."""
    rooms = state.setdefault("rechecked", {})
    for room, rows in unchecked(state, now).items():
        if now - rooms.get(room, 0) < RECHECK:
            continue
        text = ("Pile tracker (tools/pile_track.py): these piles of yours are waiting, and their reasons have not been "
                "checked for 3 hours or more, or were given when the pile was under half its size. Prove "
                "that each reason still holds (look now, do not assume), and start whatever can go. Then answer with `python3 tools/pile_track.py checked PAPER PILE [PAPER PILE ...] "
                "--found TEXT`, TEXT being what you looked at. That does not move an end time. Where a reason no longer "
                "holds, give the pile its new one with `wait`, its --until now if nothing holds it.\n"
                + "\n".join(line for _, line in rows))

        def mark(room=room):
            rooms[room] = now
        if room in wake_room.RELAY:
            held[room].append((text, mark))
        elif sent(tell(text, room, quiet=False)):
            mark()


def wake(state, now, tell=wake_room.wake):
    """Wake each owner with a pile that stands still and was not told of this spell in AGAIN: one wake, naming all.
    Then recheck() the waits."""
    account(state, now)
    rooms = state.setdefault("rooms", {})
    held = collections.defaultdict(list)

    def told(name):
        at = state["piles"][name].get("alarmed", 0)
        return at >= last_touch(state["piles"][name]) and now - at < AGAIN
    for room, rows in alarms(state, now).items():
        if all(told(name) for name, _ in rows) or now - rooms.get(room, 0) < ROOM_GAP:
            continue
        small = [name.replace("/", " ") for name, _ in rows[LISTED:]]
        rest = f"\nAnd {len(small)} smaller: {', '.join(small)}." if small else ""
        text = ("Pile tracker (tools/pile_track.py): nothing has worked on these piles of yours for an hour or more. Get "
                "each moving, or say what it waits for: `python3 tools/pile_track.py wait PAPER PILE --until TIME --why "
                "TEXT`. Work that no log shows is recorded with `note PAPER PILE`.\n" + "\n".join(line for _, line in rows[:LISTED]) + rest)
        if room == SCANS:
            text += ("\nThe reader's record names a page only when something is found, filed or ruled out, so a pile that is "
                     "only being scanned looks idle here: say so with `wait`.")

        def mark(room=room, rows=rows):
            rooms[room] = now
            for name, _ in rows:
                state["piles"][name]["alarmed"] = now
        if room in wake_room.RELAY:
            held[room].append((text, mark))
        elif sent(tell(text, room, quiet=False)):
            mark()
    recheck(state, now, tell, held)
    pass_on(state, now, held, tell)
    down = last_word(state)
    if down and now - down >= FEED_STALE and state.get("feed_told") != down:
        text = ("Pile tracker (tools/pile_track.py): the desktop reader's record of its work has said nothing since "
                f"{local(down)}, so whether its piles move is unknown. {state.get('feed_error') or ''}")
        if sent(tell(text, SITE, quiet=False)):
            state["feed_told"] = down


def ledger_missing(state, now, tell=wake_room.wake):
    """Wake the site's room, once a day, when the day's coverage ledger is not saved though its last try is over:
    skipped for want of memory, stopped at its limit or crashed, the piles and /progress/ stand on an old count."""
    day, at = time.strftime("%Y-%m-%d %H:%M", time.localtime(now)).split()
    if at < LEDGER_BY or state.get("ledger_told") == day or PILES.with_name(f"{day}.json").exists():
        return
    text = (f"Pile tracker (tools/pile_track.py): no coverage ledger was saved today ({day}), and the last try is over, so "
            "/progress/ has no count for the day. The end of .coverage.log says how each try ended; "
            "`tools/coverage_try.sh daily` tries again.")
    if sent(tell(text, SITE, quiet=False)):
        state["ledger_told"] = day


# -------------------------------------------------------------- the desktop's files, and the site's

def pull_feed(state, now):
    """Append to FEED what the desktop's files gained since the last good pull: a day before it to a day after now,
    since the desktop names each file by its own date. A file it does not have yet is no error; a desktop that does
    not answer leaves FEED as it was."""
    folder = local_config.get("pile_feed")
    if not folder:
        return
    import desktop_hosts
    FEED.mkdir(parents=True, exist_ok=True)
    first = datetime.datetime.fromtimestamp(state.get("feed_pulled", now) - 24 * HOUR).date()
    last = datetime.datetime.fromtimestamp(now + 24 * HOUR).date()
    names = [f"events-{first + datetime.timedelta(days=i)}.jsonl" for i in range((last - first).days + 1)]
    host = next(iter(desktop_hosts.ranked(desktop_hosts.SSH_PORT)), None)
    state["feed_error"] = "No address of the desktop answers." if not host else None
    if not host:
        return
    try:
        got = subprocess.run(["sftp", "-q", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-b", "-",
                              f"{desktop_hosts.USER}@{host}"], check=False, timeout=60, text=True, capture_output=True,
                             input="".join(f'-reget "{folder}/{n}" "{FEED / n}"\n' for n in names))
    except (OSError, subprocess.TimeoutExpired) as e:
        state["feed_error"] = str(e)[:300]
        return
    if got.returncode:
        state["feed_error"] = got.stderr.strip()[-300:]
        return
    state["feed_pulled"] = now
    for old in FEED.glob("events-*.jsonl"):
        if old.name < names[0]:
            old.unlink()
            state["marks"].pop(old.name, None)


def public(state, now):
    """What /progress/ shows: times and sizes only. Public: no room, machine, path or free text."""
    out = collections.defaultdict(dict)
    for name, at in sorted(statuses(state, now).items()):
        s, key = name.split("/", 1)
        pile = state["piles"][name]
        if at == "wait" and pile.get("estimated"):  # the reader's guess in today's order of its queue: no forecast of ours
            at = "turn"
        row = {"work": int(pile.get("work", 0)), "done": int(pile.get("done", 0)), "today": sum(pile.get("hours", {}).values()),
               "until": int(pile["until"]) if at == "wait" else 0}
        out[s][key] = {"is": at, **{k: v for k, v in row.items() if v}}
    return {"at": int(now), "piles": out}


def publish(state, now):
    """Put public() on BRANCH as its only commit, from a small repository of its own, so the shared one gathers none
    of these commits."""
    repo = STORE / "publish.git"

    def run(*args, stdin=None):
        return subprocess.run(["git", "-C", str(repo), *args], input=stdin, check=True, capture_output=True, text=True,
                              timeout=120).stdout.strip()
    if not repo.exists():
        subprocess.run(["git", "init", "-q", "--bare", str(repo)], check=True, timeout=60)
    blob = run("hash-object", "-w", "--stdin", stdin=json.dumps(public(state, now), sort_keys=True, separators=(",", ":")) + "\n")
    tree = run("mktree", stdin=f"100644 blob {blob}\t{LIVE}\n")
    who = [arg for k in ("user.name", "user.email") for arg in ("-c", f"{k}={git('config', k).decode().strip()}")]
    commit = run(*who, "commit-tree", tree, "-m", "Live pile times")
    run("push", "-q", "--force", git("remote", "get-url", "origin").decode().strip(), f"{commit}:refs/heads/{BRANCH}")
    run("gc", "--auto", "-q")


def show(state, now):
    for name, at in sorted(statuses(state, now).items(), key=lambda kv: (kv[1], kv[0])):
        pile = state["piles"][name]
        why = pile.get("why") or ""
        if (pile.get("until") or 0) > now:
            checked = local(pile["checked"]) if pile.get("checked") else "never"
            found = f" (found: {pile['found']})" if pile.get("found") else ""
            over = f", OUTGROWN: the reason is of {pile['sized']:,}" if outgrown(pile) else ""
            why = f" until {local(pile['until'])}, checked {checked}{found}{over}. {why}"
        print(f"{at:8} {name:26} {pile['n']:6,}  worked {local(pile.get('work')):16} finished {local(pile.get('done')):16}"
              f" {sum(pile.get('hours', {}).values())} in a day {why}")
    for room, rows in alarms(state, now).items():
        print(f"\nwould wake {room}:\n" + "\n".join(line for _, line in rows))
    for room, rows in unchecked(state, now).items():
        print(f"\ndue for a recheck by {room}:\n" + "\n".join(line for _, line in rows))
    print(f"\ndesktop feed: last line {local(last_word(state))}. {state.get('feed_error') or ''}")


def tick(alarm, to_site):
    STORE.mkdir(parents=True, exist_ok=True)
    with (STORE / "lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("another tick is running")
            return
        state, now = load(STATE, {"marks": {}}), time.time()
        pull_feed(state, now)
        seen = update(state, now)
        if alarm:
            wake(state, now)
            ledger_missing(state, now)
        save(STATE, state)
        print(f"{local(now)}: {seen} events, {dict(collections.Counter(statuses(state, now).values()))}")
        if to_site:
            publish(state, now)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("tick")
    p.add_argument("--alarm", action="store_true", help="wake the owners")
    p.add_argument("--publish", action="store_true", help="push the times /progress/ shows")
    sub.add_parser("show")
    for cmd in ("note", "wait"):
        p = sub.add_parser(cmd)
        p.add_argument("paper", choices=PAPERS, metavar="paper")
        p.add_argument("pile", choices=sorted(coverage_plans.PLANS), metavar="pile")
        if cmd == "wait":
            p.add_argument("--until", required=True, help="ISO time")
            p.add_argument("--why", required=True)
            p.add_argument("--of", type=int, help="how many puzzles the reason is of (default: the pile's size)")
            p.add_argument("--size", type=int, help="how many the pile holds, counted now: shown until the next count")
        else:
            p.add_argument("--action", default="read", choices=("read", "refused", "ruled_out"))
            p.add_argument("--key", help="print date or number")
    p = sub.add_parser("checked")
    p.add_argument("piles", nargs="+", metavar="PAPER PILE")
    p.add_argument("--found", required=True, help="what was looked at")
    p.add_argument("--size", type=int, help="how many the pile holds, counted now: shown until the next count (one pile)")
    args = ap.parse_args(argv)
    if args.cmd == "tick":
        tick(args.alarm, args.publish)
    elif args.cmd == "show":
        show(load(STATE, {"piles": {}}), time.time())
    else:
        if args.cmd == "checked":
            named = list(zip(args.piles[::2], args.piles[1::2]))
            if len(args.piles) % 2 or any(s not in PAPERS or k not in coverage_plans.PLANS for s, k in named):
                ap.error("name each pile as PAPER PILE, as `show` prints them")
            if not args.found.strip():
                ap.error("--found is empty")
            if args.size is not None and len(named) > 1:
                ap.error("--size is one pile's")
            action, more = "checked", {"found": args.found, "size": args.size}
        else:
            named = [(args.paper, args.pile)]
            if args.cmd == "wait" and not epoch(args.until):
                ap.error("--until is not an ISO time")
            action = args.action if args.cmd == "note" else "wait"
            more = {"key": args.key} if args.cmd == "note" else {"until": args.until, "why": args.why, "of": args.of, "size": args.size}
        if not all(pile_notes.add(s, k, action, **more) for s, k in named):
            print(f"nothing recorded: no pile tracker store here ({pile_notes.STORE}); run it on the home server "
                  "or ask #cryptic-crosswords to", file=sys.stderr)
            return 1


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
