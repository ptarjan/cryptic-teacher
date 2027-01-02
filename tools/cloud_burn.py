#!/usr/bin/env python3
"""The hint burn's cloud batches: who holds which puzzle, and what a batch brought back.

The burn (tools/prereset_backfill.sh, its cloud lane tools/cloud_lane.sh) can lend puzzles of its queue to
Claude Code cloud sessions. Those run them with the burn's own worker (tools/cloud_run.sh) and push what each
run left to a branch of their own, claude/burn-<batch>, never master. Home lands them. The protocol a session
follows is docs/cloud-workers.md.

A session reads master, and master moves: a result whose puzzles master has already answered or hinted is not landed
(there). Each poll fetches master, into no ref, and notes its commit in the file `master` of the state folder.

THE JOBS of a batch are the runs the burn itself would start: a cold solve; the hints of a puzzle whose
answers are held; or a bag, several puzzles with a few clues due in one session (tools/clue_bag.py chooses
them, as at home). A bag is leased, sent, brought home and landed as one, under its first puzzle's id.

THE SETTING is one file, ~/.cryptic-teacher/cloud/batches: "N [SIZE]", how many batches are kept out at
once and how many puzzles each takes (DEFAULT_SIZE; a bag is never cut, so the last one may pass it). No file, or 0, is off: nothing new is sent, and
what is out still comes home.

    python3 tools/cloud_burn.py batches [N [SIZE]]   # print the setting, or write it
    python3 tools/cloud_burn.py land [home|cloud]    # who checks and publishes the results first (cloud_landings.py)
    python3 tools/cloud_burn.py land-again MOST      # that many results waiting here are the runner's again (offer_again)

WHOSE A PUZZLE IS is decided here and nowhere else (class Whose): a pick, the burn's launch gate and `count` all ask
it. With batches set, home starts a run only on what a cloud run cannot do: something it needs is stored only at home
(home_only), its conversation among that. What the burn's launch checks refuse goes to home too, for the record and
not for a run. Everything else waits for a batch, hand requests first, and what fails on the way is tried again in the
cloud: a session that would not start (rest), a push, a run cut off, a result that did not land. A puzzle sent TRIES
times in a week with nothing landed rests a day between tries, until its file changes or it is cleared by hand
(Whose.resting).

HOME TAKES EVERYTHING only while the setting is 0. That the cloud takes no work (not_taking) is said in the status, and
the burn's alarm rings for an idle cloud with puzzles waiting.

THE CLOUD'S WIDTH is the setting and, beside it, the batches that take up what the quota pace allows, to MOST_TIMES
the setting at most: the file `extra`, written by cloud_lane.sh cloud_width (wanted).

THE SESSION'S MODEL is a file beside it, `session`: "MODEL [once]", the model of a batch's own session, which only
starts the runs, waits and reports (the runs name theirs). With `once` the next batch sent has it and the file is
gone. No file is off: the session has the account's default.

    python3 tools/cloud_burn.py session [off | MODEL [once]]   # print the setting, or write it

PAGE PICTURES. A puzzle whose run reads its page is home's, unless the file `pictures` names it, or says all: it is
then lent with the cut pictures of that page, in a private repository (cloud_pictures.py).

    python3 tools/cloud_burn.py pictures [off | all | ID...]   # print the setting, or write it
    ids | python3 tools/cloud_burn.py cut                      # cut those of a queue ahead of the pick (cut_pictures)

ONE HOLDER. A puzzle lent out has a lease, the file lease/<id> in the same folder ("<epoch it ends> <batch>
<the id its result comes under>"), made with O_EXCL under one lock, so two batches never hold one puzzle. Whoever starts a run at home asks
first: the burn's launch and its bags (cloud_lane.sh cloud_leased, cloud_unleased), the nightly
(tools/daily_update.sh). A pick leases first and looks at the nightly's own lock after; the nightly takes that
lock first and looks for a lease after; so one of the two always sees the other. A result is taken only while the
puzzle's lease names its batch: once the lease has ended and the puzzle is back in the queue, a late result is
left on its branch. One taken is landed only when the puzzle's file is still as the run read it
(cloud_lane.sh cloud_land).

    ids | cloud_burn.py pick BATCH        # lease the first SIZE ids a cloud run can do; print them
    ids | cloud_burn.py pick BATCH MOST   # the same for up to MOST batches at once: "<batch> <id>" lines (pick_many)
    cloud_burn.py send BATCH ID...        # start the session for them (a failed start frees them)
    cloud_burn.py poll                    # fetch what the batches pushed; free what will not come
    cloud_burn.py free BATCH ID...        # give ids back
    cloud_burn.py settle OUTCOME ID...    # their results were landed or judged: their leases end
    cloud_burn.py hints DIR ID...         # put the hints of the result in DIR on the committed puzzles (apply_hints)
    cloud_burn.py readings DIR ID...      # file the preamble readings of the result in DIR (file_readings); print the ids
    cloud_burn.py read-since BASE ID      # exit 0 when a preamble reading is all that changed on ID since BASE
    cloud_burn.py outdated KIND BASE NOW ID...   # exit 0 when master changed a job's every puzzle since BASE
    cloud_burn.py still-about DIR ID      # exit 0 when the result in DIR still fits ID, whose file changed meanwhile
    cloud_burn.py there KIND BASE ID...   # of a result's puzzles, settle and print those master has already (there)
    ids | cloud_burn.py home              # of a queue, what is home's: "all WHY", or "own UNREAD" and the ids (KINDS)
    ids | cloud_burn.py posts             # of a queue, file the answers cached blog posts give (file_posts); print the ids
    ids | cloud_burn.py cut               # of a queue, cut the page pictures to be lent (cut_pictures)
    ids | cloud_burn.py count             # of a queue, how many the cloud can do, and how many stay home for what
    cloud_burn.py leased ID               # exit 0 while ID is lent out, 3 when it is free (an ended lease is removed)
    cloud_burn.py status                  # the width log's words; nothing when no batch was out lately
    cloud_burn.py keep-readings DIR BASE ID...   # in the cloud: the readings committed since BASE, a file each in DIR
    cloud_burn.py pack DIR ID...          # in the cloud: trim what a run leaves to what home takes

A result is data and is read as a stranger's (read_result): only the files such a run leaves, of plain type
and bounded size, tables that parse, and never the puzzle's own file or tools/source_rows.py. Home applies it
to the committed puzzle with the checks a local run's work gets: a fill and its annotations in puzzle_worker.sh
worker_apply, hints on answers already held in apply_hints, and then both in worker_finish.
"""
import argparse
import collections
import contextlib
import fcntl
import functools
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import gitio

REPO = Path(__file__).resolve().parent.parent
BRANCH = "claude/burn-"
REF = "refs/cloud-burn/"
#: Puzzles a batch takes when the setting names no size: a session costs its own reading once
#: whatever the size, and has HOURS for all of them.
DEFAULT_SIZE = 60
#: Reports a puzzle's weight is averaged over (owed).
OWED_BATCHES = 20
#: Runs a batch's session has at once (tools/cloud_run.sh asks: `width`), so the cloud's capacity in the daily
#: review is the batches wanted times this.
RUN_WIDTH = 6
#: The batches out at once, at most, as times the setting. The quota pace can ask for hundreds near a reset, while
#: the setting is what the sessions, GitHub and the landings here have been seen to take.
MOST_TIMES = 2
#: How long a batch has. Its puzzles are free again after that, whatever became of it.
HOURS = 3.0
#: A batch leased but never sent (the burn was stopped between the two) is given back after this.
UNSENT_S = 900
#: Puzzles read for one pick, and the seconds it may take. An id whose answer is remembered is no look, so
#: a pick goes on past what earlier ones ruled out, however long that stretch is. One with less than half a batch
#: by then has LONGEST_S, inside the time its leases hold while it picks (twice UNSENT_S).
LOOK, LOOK_S, LONGEST_S = 900, 240, 600
#: Batches one pick may fill: they are sent in turn, a minute each or more on a busy disk.
PICK_MOST = 5
#: Ids of the queue ahead a pick asks the cold hold about at a time.
COLD_ASK = 300
#: Fewer puzzles than this wait for more, unless the setting asks for so few; but no longer than FEW_S.
LEAST, FEW_S = 5, 900
#: A puzzle sent this many times in WEEK_S with nothing landed goes once in REST_DAY_S from then on. (What failed for a
#: reason of its own is kept out of the queue by the failure ledger, as after a run at home.)
TRIES, WEEK_S, REST_DAY_S = 3, 7 * 86400, 86400
#: The reasons _give_back is given.
CUT_OFF, UNREPORTED, SILENT, TIME_UP = ("its run was cut off", "not in the batch's report", "its session fell silent", "its lease ended")
#: A batch whose branch has not moved for this long has stopped: its session ended (a usage limit) and reported nothing.
SILENT_S = 3600
#: Nothing is picked for this long after a session that would not start, twice as long after the next, to REST_S.
RETRY_S, REST_S = 300, 1800
#: Whose a puzzle is is not asked again for this long; nor one the launch checks refused, for this.
MEMO_S, REFUSED_S = 86400, 3600
#: Reasons why a puzzle is home's that are no need of a run here: they are asked again at its launch (cloud_lane.sh
#: cloud_only). TOO_FEW is an older one, still in home_only.json: such a puzzle is the cloud's.
REFUSES, NO_COLD = "the burn's own launch checks refuse it", "no cold solve of it is started now"
BEGUN, TOO_FEW = "its conversation is at home", "too few are left for a batch"
#: Of one whose answers the cached post gives and no run has filed yet (apply_blog_answers.would_file).
#: The runner that judges the queue files them (tools/file_posts.sh); `posts` files here what it could not.
POST_GIVES = "its blog post gives answers that are not filed yet"
#: Of one `posts` could not file though the post gives them: a run here takes it.
POST_UNFILED = "its blog post gives answers that could not be filed"
#: Of one that needs this tree's file, or a copy git does not hold here, while the file here is not the one the runner
#: judged (`judged`). Not remembered: the tree catches up at its next push or reload, and no step of the lane's own
#: hurries it, so whatever can be told from the judged copy is not held up by it.
BEHIND = "home's copy of its file is not yet the one the runner judged"
#: Of one with a blog post whose cloud result did not pass, or with kept work (push_kept): a session has no post to mend
#: its answers by, so another would give the same ones again.
POST_HOME = "what was made of it did not pass, and the blog post it is mended by is at home"
#: One that reads its page is the cloud's where the setting `pictures` lends its pictures (lends_picture), but not when
#: they could not be cut or sent.
PAGE, NO_PICTURE = "it has a page image to read", "its page pictures could not be cut or sent for a cloud run"
#: Such a one until `cut` has cut them: a batch that cut its own took 17 minutes to go, with every later pick behind it.
NOT_CUT = "its page pictures are not cut yet"
#: Seconds one `cut` starts new ones for. The next takes the queue as it is by then. CUT_WIDTH are cut side by side: a cut
#: is 5 s of work and a minute of waits for the media disk and for its turn on a busy machine.
CUT_S, CUT_WIDTH = 600, 3
#: Seconds one answer to the launch gate may read puzzles for. What it did not reach is the cloud's until the next.
HOME_S = 60
#: A batch has brought nothing when SLOW times the slowest first result of the last JUDGED batches is past (12-24: 3
#: minutes as a rule, 5 at worst in 50), or, with fewer than FIRSTS to go by, when its time is up.
SLOW, JUDGED, FIRSTS = 3, 50, 5
#: A closed batch's branch is deleted after this: the session's report has been read by then.
KEEP_BRANCH_S = 6 * 3600
#: The seconds between the tries of a push that times out (push).
PUSH_WAITS = (10, 30)
#: What reading a puzzle, or a stranger's annotations of one, ends with when it cannot be done.
UNREAD = (SystemExit, OSError, ValueError, LookupError, TypeError, AttributeError, subprocess.CalledProcessError)
#: Where the burn keeps the note a stopped conversation is resumed with (ct-prereset-<id>.resume).
RESUME_DIR = Path("/tmp")
#: The batch that holds a puzzle a GitHub runner published (cloud_landings.py), until this tree has it or for this long:
#: its file here is still the old one, and would be queued again.
LANDED, LANDED_S = "landed", 86400
MOST_BYTES = 2_000_000
MOST_FILES = 40   # a puzzle


def root():
    """The state folder, beside the trees (~/.cryptic-teacher), which every tree of the repo shares."""
    said = os.environ.get("CT_CLOUD_DIR")
    return Path(said) if said else Path(os.environ.get("CT_WORKTREE_ROOT") or Path.home() / ".cryptic-teacher") / "cloud"


def setting():
    """(batches, puzzles a batch); 0 batches, off, when the file is absent or does not read."""
    try:
        words = [int(w) for w in (root() / "batches").read_text().split()]
        return max(0, words[0]), max(1, words[1] if len(words) > 1 else DEFAULT_SIZE)
    except (OSError, ValueError, IndexError):
        return 0, DEFAULT_SIZE


def wanted():
    """How many batches are to be out: the setting's, and those that take up what home gives up (`extra`)."""
    n = setting()[0]
    try:
        return n and n + max(0, int((root() / "extra").read_text()))
    except (OSError, ValueError):
        return n


def session_model():
    """(the model a batch's own session is started on, whether for one batch only); ("", False) when off."""
    try:
        words = (root() / "session").read_text().split()
    except OSError:
        return "", False
    return (words[0], words[1:] == ["once"]) if words else ("", False)


@contextlib.contextmanager
def locked():
    root().mkdir(parents=True, exist_ok=True)
    with open(root() / "lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def _replace(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f".{path.name}.{os.getpid()}")
    part.write_text(text)
    part.replace(path)


# --- leases ---------------------------------------------------------------------

def _lease_path(pid):
    if not re.fullmatch(r"[a-z][a-z0-9]*-\d+", pid):
        raise ValueError(f"{pid!r} is no puzzle id")
    return root() / "lease" / pid


def lease_of(pid):
    """(epoch it ends, batch) of `pid`'s lease, or None. One that will not read is held, by no batch."""
    try:
        words = _lease_path(pid).read_text().split()
    except FileNotFoundError:
        return None
    try:
        return int(words[0]), words[1]
    except (ValueError, IndexError):
        return int(time.time()) + 60, ""


def lead_of(pid):
    """The id `pid`'s result comes under: its bag's first, or its own."""
    try:
        words = _lease_path(pid).read_text().split()
    except FileNotFoundError:
        return pid
    return words[2] if len(words) > 2 else pid


def holds(pid, batch):
    held = lease_of(pid)
    return held is not None and held[1] == batch


def leased(pid, now=None):
    """Whether `pid` is lent out: its lease runs, or its result is home and waits to be landed."""
    held = lease_of(pid)
    return held is not None and (held[0] > (now or time.time()) or (root() / "in" / lead_of(pid)).is_dir())


def _take(pid, batch, until, now=None):
    """Lease `pid`; False when anyone holds it. The caller has the lock."""
    if leased(pid, now):
        return False
    path = _lease_path(pid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w") as f:
        f.write(f"{int(until)} {batch}\n")
    return True


def _write_lease(pid, batch, until, lead=""):
    """Give `pid`'s standing lease a new end. The caller has the lock."""
    _replace(_lease_path(pid), f"{int(until)} {batch} {lead}".rstrip() + "\n")


def _drop(pid, batch):
    """End `pid`'s lease when `batch` holds it. The caller has the lock."""
    if not holds(pid, batch):
        return False
    _lease_path(pid).unlink()
    return True


def end_expired(pid):
    """Remove a lease whose time is up and whose result never came. True when `pid` is free."""
    with locked():
        if leased(pid):
            return False
        _lease_path(pid).unlink(missing_ok=True)
        return True


# --- the records: one file a batch, and a log of what became of each puzzle ------

def _batch_path(batch):
    if not re.fullmatch(r"[a-z0-9-]{4,40}", batch):
        raise ValueError(f"{batch!r} is no batch name")
    return root() / "batch" / f"{batch}.json"


def batches():
    """{batch: record}, the closed ones whose branch still stands included."""
    out = {}
    for path in sorted((root() / "batch").glob("[a-z0-9]*.json")):
        with contextlib.suppress(OSError, ValueError):
            out[path.stem] = json.loads(path.read_text())
    return out


def _save(batch, rec):
    _replace(_batch_path(batch), json.dumps(rec) + "\n")


def log(event, batch, pid="", **more):
    with open(root() / "log.jsonl", "a") as f:
        f.write(json.dumps({"at": int(time.time()), "event": event, "batch": batch, "id": pid, **more}) + "\n")


def log_rows():
    out = []
    with contextlib.suppress(OSError):
        for line in (root() / "log.jsonl").read_text().splitlines():
            with contextlib.suppress(ValueError):
                out.append(json.loads(line))
    return out


def _give_back(batch, pids, why):
    """Free `pids` of `batch` and name them for the burn's queue (cloud_lane.sh cloud_requeue). Under the lock."""
    freed = [p for p in pids if _drop(p, batch)]
    if freed:
        with open(root() / "again", "a") as f:   # for a burn on older code: they are the cloud's again
            f.writelines(p + "\n" for p in freed)
        with open(root() / "freed", "a") as f:
            f.writelines(p + "\n" for p in freed)
        for p in freed:
            log("freed", batch, p, why=why)
    return freed


# --- which puzzles --------------------------------------------------------------

#: The one reason of home_only that ends by itself, minutes after another run or a hand has read it.
UNREAD_PREAMBLE = "its preamble is to be read a second time, which a run that withdrew here asked for"


def page_unasked(puzzle):
    """Whether `puzzle`, which has a page image, has nothing yet that asks for a look at it: no clue is withheld for its
    text or until its page is read, blank or set aside as misread, and none looks cut short or garbled. One hinted in
    part is mostly a solve sent back for an answer. A clue the run withholds for its text all the same is due again at
    home (due_again). So a puzzle still to be solved whole goes with its damaged clues, which its packet names
    (solve_packet.damaged): the page would mend those few, and the rest is most of the work."""
    import clue_cutoff
    import groups
    import provenance
    import puzzle_io

    entries = puzzle.get("entries") or []
    items = [*entries, *(groups.item_entry(entries[i], k) for _, i, k, _ in groups.also_clues(entries))]
    whole = not any(e.get("solution") or e.get("annotation") is not None for e in entries)
    return (bool(entries) and len(puzzle_io.clued(entries)) == len(entries) and not provenance.set_aside(puzzle)
            and (whole or not any(map(clue_cutoff.asks_for_page, items)) and not clue_cutoff.suspects(puzzle)))


#: {id: what a runner answered of it} (burn_facts.load) for the ids asked about, once use_facts has them. None: this
#: machine reads the puzzles itself.
FACTS = None


def use_facts(ids, new=False):
    """Go by the runner's facts of `ids` from here on, when there are any; `new`: look for newer ones first."""
    global FACTS
    import burn_facts
    root().mkdir(parents=True, exist_ok=True)
    if new:
        try:
            burn_facts.fetch()
        except (OSError, ValueError, subprocess.CalledProcessError) as e:   # those at hand, while they are not old
            print(f"cloud: the newest facts did not come: {e!r}", file=sys.stderr)
    FACTS = burn_facts.load(ids)


def fact(pid):
    return (FACTS or {}).get(pid)


def ledgers_own(pid):
    """Whether what a run on `pid` does hangs on the failure ledger here, which the runner does not have: a model's
    partial solve is solved again or hinted round by it."""
    return bool((fact(pid) or {}).get("partial"))


def home_only(pid):
    """Why `pid` must be hinted at home, or None when a cloud run has all that a home run would: the repo."""
    import annotate_check
    import corroborate
    import puzzle_paths
    import read_preamble
    from puzzle_io import read_puzzle_file

    import clues_only
    said = fact(pid)
    path = None if said else puzzle_paths.find(pid)
    if said and "record" in said:
        if not said["record"]:
            return "held as clues alone, and its grid is made from a page kept at home"
    elif said:
        if read_preamble.ask_path(pid).exists():
            return UNREAD_PREAMBLE
    elif path is None:
        # Held as its clues alone: the record is all its solve reads, and the grid search runs where the solve does.
        # Its preamble is read once the solve has given it clue numbers (puzzle_worker.sh worker_read_filed), at home.
        puzzle = clues_only.read(pid)
        if puzzle is None:
            return "no file"
        if not clues_only.from_the_record(puzzle):
            return "held as clues alone, and its grid is made from a page kept at home"
    else:
        puzzle = read_puzzle_file(path)
        if read_preamble.ask_path(pid).exists():   # one never read is read by the batch, before its hints
            return UNREAD_PREAMBLE
    # One with a post goes without it: its result is compared with the post here, before it lands (send, "post").
    if corroborate.may_have_post(pid):
        if not corroborate.has_post(pid):
            return "the index of the blog posts its answers are compared with does not read"
        # The reader of the posts is tried on it, by the runner where it has the post, else here: one that lacks answers
        # the post does not give is a solve like any other. A clue record has no file for the reader to fill.
        if said and "post" in said:
            if said["post"]:
                return BEHIND if behind(pid) else POST_GIVES
        elif solves(pid) and puzzle_paths.find(pid):
            if said and (puzzle := judged(pid)) is None:
                return BEHIND
            import apply_blog_answers
            if apply_blog_answers.would_file(puzzle):
                return BEHIND if behind(pid) else POST_GIVES
    if said:
        if said.get("page_unasked", True) or not said["scan"]:
            return None
        puzzle = judged(pid)
        if puzzle is None:
            return BEHIND
    # The image is looked for on the share: last.
    if not page_unasked(puzzle) and (page_held(pid, puzzle) or not annotate_check.no_page_image(puzzle)):
        return PAGE
    return None


def page_held(pid, puzzle):
    """Whether the page `pid`, filed off a scan, came from is on disk: found by its name alone, for most. no_page_image
    opens it and reads the filing ledgers to cut it (40 puzzles: 28 s and 127 MB, against 8 s and 69 MB), so a pick
    asks that only when this finds none."""
    import edition_commit
    import scan_crop
    if not (edition_commit.off_a_scan(puzzle) or scan_crop.has_gale_doc(puzzle)):
        return False
    try:
        scan_crop.held_page(pid, puzzle)
    except (scan_crop.NoCrop, OSError, ValueError):
        return False
    return True


def has_page_image(pid):
    """Whether home has a page image of `pid`, which a run it is lent to is told it cannot open."""
    import annotate_check
    import puzzle_paths
    from puzzle_io import read_puzzle_file
    path = puzzle_paths.find(pid)   # one held as its clues alone is lent only without (page_unasked)
    return path is not None and not annotate_check.no_page_image(read_puzzle_file(path))


def picture_setting():
    """Whose page pictures are lent (cloud_pictures.py), as written in the file `pictures`: ids, "all", or none."""
    try:
        return set((root() / "pictures").read_text().split())
    except OSError:
        return set()


def cut_files():
    """{id: the files of its cut page pictures}, as cut_pictures left them. One may have been cleared away since."""
    try:
        return json.loads((root() / "cut.json").read_text())
    except (OSError, ValueError):
        return {}


def file_posts(queue):
    """Write the answers the cached blog posts give into all that `queue` holds that waits for them: the start of this is
    most of its cost. Yields each id once it is written, for the caller to commit."""
    whose = Whose()
    for pid in whose.those(queue, POST_GIVES):
        if leased(pid):
            continue
        import apply_blog_answers   # half a minute on a busy disk: only when there is something to file
        try:
            wrote = apply_blog_answers.file_cached([pid], log=lambda line: print(line, file=sys.stderr))
        except UNREAD as e:
            print(f"{pid}: its post's answers could not be filed: {type(e).__name__}: {e}", file=sys.stderr)
            wrote = []
        if wrote:
            yield pid
        else:
            whose.note([pid], POST_UNFILED, MEMO_S)
            whose.save()


def _cut(pid):
    """One cut, in a process of cut_pictures' own."""
    import cloud_pictures
    return cloud_pictures.pictures(pid)


def cut_pictures(queue):
    """Cut the page pictures of what `queue` holds to be lent with them, in its order, ahead of the pick that takes it.
    Returns how many were cut."""
    import multiprocessing
    from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait

    whose, end, n = Whose(), time.monotonic() + CUT_S, 0
    todo = list(whose.those(queue, NOT_CUT))
    if not todo:
        return 0
    todo.reverse()
    # Processes, as MuPDF draws in one thread only; forked, before anything of the cutting is loaded.
    with ProcessPoolExecutor(CUT_WIDTH, mp_context=multiprocessing.get_context("fork")) as pool:
        out = {}
        while True:
            while todo and len(out) < CUT_WIDTH and time.monotonic() < end:
                if not leased(pid := todo.pop()):
                    out[pool.submit(_cut, pid)] = pid
            if not out:
                break
            for done in wait(out, return_when=FIRST_COMPLETED).done:
                pid = out.pop(done)
                if files := done.result():
                    whose.cut[pid] = [str(f) for f in files]
                    _replace(root() / "cut.json", json.dumps({p: f for p, f in whose.cut.items() if os.path.exists(f[0])}))
                    n += 1
                else:
                    whose.note([pid], NO_PICTURE, MEMO_S)
                    whose.save()
    return n


def solves(pid):
    """Whether the run on `pid` solves it cold first, as the burn's launch asks (needs_solve)."""
    if fact(pid) and not ledgers_own(pid):
        return fact(pid)["solves"]
    import prereset_plan
    return prereset_plan.unsolved(pid)


def cold_held(ids):
    """The ids of `ids` whose cold solve the burn starts none of now (its cold hold). What it costs is the ids'
    own rows and a second to start, so a pick asks for COLD_ASK of them at a time. One held as clues alone is
    judged by its record, as at the burn's launch."""
    import prereset_plan
    import puzzle_paths

    import clues_only
    if FACTS is not None:   # one without a fact is not lent now
        ids = [i for i in ids if fact(i)]
        return set(prereset_plan.cold_held_many(ids, [fact(i)["row"] for i in ids]))
    return set(prereset_plan.cold_held_many([i for i in ids if puzzle_paths.find_listed(i) or clues_only.find(i)]))


#: The commits that wait for the next push of this machine (tools/push_puzzle_commit.sh BATCH_REF).
PUSH_BATCH = "refs/push-batch/tip"


def unpushed():
    """The ids whose file is committed here and not on master yet. A session reads master's: an answer sent back
    for a second solve, still in the burn's waiting push (up to half an hour), had its whole puzzle solved again
    off the old file, and that result was dropped here because the puzzle had changed (12-24: 16 of 19 dropped).
    The waiting push is asked too (push_puzzle_commit.sh's batch): a tree reset while it waits no longer has its
    commits, and hints landed at 22:38 were lent again at 22:43 and written twice (2026-12-31)."""
    def names(*args):
        return {Path(line).stem for line in git(*args, "--name-only", "--no-renames", "--", "puzzles", "clues_only").split()}
    try:   # a commit the push has replayed onto master stays in the range until the tree moves: its files are the same
        out = names("log", "--format=", "origin/master..HEAD") & names("diff", "origin/master", "HEAD")
    except subprocess.CalledProcessError:
        return set()   # a tree with no origin/master has nothing waiting to be pushed there
    with contextlib.suppress(subprocess.CalledProcessError):   # no batch waits
        out |= names("log", "--format=", f"origin/master..{PUSH_BATCH}") & names("diff", "origin/master", PUSH_BATCH)
    return out


def refused_at_home(ids):
    """The ids of `ids` the burn's own launch would not start: tools/launch_checks.py, and one with nothing due."""
    import annotate_check
    import launch_checks
    if FACTS is not None:
        import solutions_wanted
        import unit_queue
        held, daily = solutions_wanted.full_held(), unit_queue.Ledger("daily")
        return {p for p in ids if fact(p)["refused"] or p in held or daily.running(f"annotate:{p}")
                or (annotate_check.nothing_due_id(p) if ledgers_own(p) else fact(p).get("done"))}
    bad = {pid for pid, kind, _ in launch_checks.lines_for(ids) if kind != "path"}
    return bad | {pid for pid in ids if pid not in bad and annotate_check.nothing_due_id(pid)}


def nightly(ids, burn):
    """The ids of `ids` the nightly still runs itself: not one with nothing due, and with the burn running (`burn`)
    and the cloud taking work, not one that is lent out or that waits in the burn's queue for the cloud."""
    import annotate_check
    due = []
    for p in ids:
        if annotate_check.nothing_due_id(p):
            print(f"{p}: no clue a run could write; not run", file=sys.stderr)
        else:
            due.append(p)
    if not burn or not_taking():
        return due
    runs = gitio.live_checkout(REPO) / ".ct-runs" / "prereset_backfill"
    try:
        queued = set((runs / ".queue").read_text().split())
    except OSError:
        queued = set()
    os.environ.setdefault("CT_BURN_RUNS", str(runs))   # a run begun there stays where its conversation is
    whose, mine = Whose(), []
    for p in due:
        why = whose.known(p) if p in queued else None
        if why is None and p in queued:
            why = whose.ask(p)   # not saved: the burn asks for itself, in its own tree
        if leased(p) or (why == "" and not whose.resting(p)):
            print(f"{p}: the burn's, for the cloud; not run here", file=sys.stderr)
        else:
            mine.append(p)
    return mine


def bagger(runs, queue):
    """bag(lead, rest, fit): (`lead` and the puzzles of `rest` (ids, in the queue's order) that share its session, as
    the burn's launch bags them (prereset_backfill.sh pool_bag, clue_bag.py): [lead] when it is no tail; whether
    that bag waits for more tails, clue_bag.held_back). `fit` says of an id whether it may be lent. `queue` is
    every id it is asked about."""
    import clue_bag
    rows = clue_bag.rows_now(queue) if FACTS is None else {p: fact(p)["row"] for p in queue if fact(p)}
    skipped = clue_bag.ledger_skipped(queue) | clue_bag.held_in_bags(runs)
    asked = clue_bag.asked_for(rows)

    def bag(lead, rest, fit):
        def due(pid, row, runs, resume_dir):
            # The index first: a queue holds thousands that are no tail, and `fit` reads the puzzle.
            if not (clue_bag.row_is_tail(row) or clue_bag.row_outdated(row)):
                return None
            if pid != lead and (pid in skipped or not fit(pid)):
                return None
            if not fact(pid) or ledgers_own(pid):
                return clue_bag.tail_due(pid, row, runs, resume_dir)
            if (runs / f"{pid}.sid").exists() or (resume_dir / f"ct-prereset-{pid}.resume").exists():
                return None   # as tail_due has it: a run already holds it
            return fact(pid).get("due")
        counts = {}
        ids = clue_bag.bag_of(lead, rest, rows, runs, RESUME_DIR, due=due, counts=counts)
        blank = None if FACTS is None else lambda pid: (fact(pid) or {}).get("blank", False)
        return ids, clue_bag.held_back(ids, counts, rest, rows, asked, blank)
    return bag


#: Raised when home_only's answer changes for a puzzle: what was remembered under another rule is asked again. A
#: change to the code that reads the posts does so by itself, so a puzzle it can now fill is home's again.
RULE = "12-" + hashlib.sha256(b"".join(Path(__file__).with_name(f"{name}.py").read_bytes()
                                       for name in ("apply_blog_answers", "corroborate"))).hexdigest()[:8]


def file_mark(pid):
    """git's blob id of `pid`'s file, as its fact names it or as this tree has it: "" for none."""
    if FACTS is not None:
        return (fact(pid) or {}).get("blob", "")
    return blob_here(pid)


def behind(pid):
    """Whether `pid` has a fact of a file other than the one this tree has."""
    named = (fact(pid) or {}).get("blob")
    return bool(named) and named != blob_here(pid)


def judged(pid):
    """`pid`'s puzzle as its fact judged it: this tree's file, or, while that is another, the copy git holds. None when
    the tree has no file of it, or git has not that copy."""
    import puzzle_paths
    from puzzle_io import read_puzzle_file
    path = puzzle_paths.find(pid)
    if path is None:
        return None
    if not behind(pid):
        return read_puzzle_file(path)
    try:
        return json.loads(git("cat-file", "blob", fact(pid)["blob"]))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def blob_here(pid):
    """git's blob id of `pid`'s file as this tree has it, "" for none."""
    import hashlib

    import clues_only
    import puzzle_paths
    try:
        data = (puzzle_paths.find_listed(pid) or clues_only.path_for(pid)).read_bytes()
    except UNREAD:
        return ""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class Whose:
    """Whose each puzzle of the queue is: the one rule the picks, the burn's launch gate and `count` share.
    What home_only said is remembered in home_only.json, {id: [until, why, RULE, file_mark]}, "" for the cloud's: it
    holds while the file is as it was when asked."""

    def __init__(self, now=None):
        self.now = now or time.time()
        self.runs = Path(os.environ.get("CT_BURN_RUNS") or os.devnull)
        self.memo, self.new = self._read(), {}
        self.pictures, self.cut = picture_setting(), cut_files()
        self.tries = {}   # {id: [(when, its file's mark then or None) of each send since it last landed or moved]}
        self.refused = set()   # the ids whose last result did not pass here
        self.taken_back = withdrawals()
        import failed_inputs
        self.cleared = failed_inputs.cleared()
        for r in log_rows():
            if self.now - r["at"] < WEEK_S:
                if r["event"] == "sent":
                    self.tries.setdefault(r["id"], []).append((r["at"], r.get("mark")))
                elif r["event"] in ("landed", "moved"):
                    self.tries.pop(r["id"], None)
                    self.refused.discard(r["id"])
                elif r["event"] == "not-landed":
                    self.refused.add(r["id"])

    def resting(self, pid):
        """Whether the cloud has had `pid` so often for nothing that it is not sent again today. A try made before
        it was cleared by hand (failed_inputs.cleared), or on another file than it has now, does not count."""
        sent = self.tries.get(pid, ())
        if len(sent) < TRIES:
            return False   # and its file is not read: most of the queue
        # The runner's fact and this tree's file may differ for a while, and `send` marks the latter.
        marks = {None, "", file_mark(pid), blob_here(pid)}
        counted = [at for at, mark in sent if at > self.cleared.get(pid, 0) and mark in marks]
        return len(counted) >= TRIES and self.now - counted[-1] < REST_DAY_S

    def withdrew(self, pid):
        """Whether the last run on `pid` took its own work back, or had its output blocked, and nothing has changed
        since (failed_inputs.due). The
        plan leaves such a one out of a new queue, but a batch's puzzles stay in the queue they were lent from: 87 were
        sent again unchanged in the two days to 2027-01-01, and 70 of them were withdrawn again."""
        if pid not in self.taken_back:
            return False
        import failed_inputs
        return not failed_inputs.due("annotate", pid, self.taken_back[pid])

    def _read(self):
        try:
            return {k: v for k, v in json.loads((root() / "home_only.json").read_text()).items() if v[0] > self.now and v[2:3] == [RULE] and v[1] != TOO_FEW}
        except (OSError, ValueError):
            return {}

    def known(self, pid):
        """Why `pid` is home's, "" when it is the cloud's, None when its file must be read to tell."""
        # A run at home that was stopped has its record here, and its conversation is resumed there.
        if (self.runs / f"{pid}.sid").exists() or (RESUME_DIR / f"ct-prereset-{pid}.resume").exists():
            return BEGUN
        if self.withdrew(pid):
            return WITHDREW
        import corroborate
        import kept_fill
        if (pid in self.refused or kept_fill.kept(pid)) and corroborate.may_have_post(pid):
            return POST_HOME
        if pid in self.memo and self.memo[pid][3:] != [file_mark(pid)]:
            del self.memo[pid]
        return self._told(pid) if pid in self.memo else None

    def those(self, queue, why):
        """The ids of `queue` whose known() is `why`, POST_GIVES or NOT_CUT: only those remembered for it are judged. To
        tell that a memo still holds reads the puzzle's file, and `posts` and `cut`, each once a minute, read 999 files
        of 1,114 queued to find none of theirs (2026-12-29)."""
        noted = PAGE if why == NOT_CUT else why
        return (pid for pid in dict.fromkeys(queue) if self.memo.get(pid, (0, ""))[1] == noted and self.known(pid) == why)

    def _told(self, pid):
        """What is remembered of `pid`, but for one lent with its pictures: "" once those are cut."""
        if not self.lends_picture(pid):
            return self.memo[pid][1]
        files = self.cut.get(pid)
        return "" if files and all(os.path.exists(f) for f in files) else NOT_CUT

    def lends_picture(self, pid):
        """Whether `pid`, home's for the page its run reads, is lent with the pictures of it."""
        return self.memo.get(pid, (0, ""))[1] == PAGE and bool(self.pictures & {pid, "all"})

    def ask(self, pid):
        """home_only's answer, "" for the cloud's, asked now and remembered."""
        mark = file_mark(pid)   # before the read: a file written meanwhile is asked about again
        try:
            why = home_only(pid) or ""
        except UNREAD as e:
            why = f"unread: {type(e).__name__}"
        self.note([pid], why, 0 if why == BEHIND else REFUSED_S if why == UNREAD_PREAMBLE else MEMO_S, mark)
        return self._told(pid)

    def note(self, pids, why, secs, mark=None):
        for pid in pids:
            self.memo[pid] = self.new[pid] = [int(self.now + secs), why, RULE, file_mark(pid) if mark is None else mark]

    def save(self):
        if self.new:
            with locked():   # a pick and the gate's answer may write side by side
                _replace(root() / "home_only.json", json.dumps({**self._read(), **self.new}))


def withdrawals():
    """{id: its record} of the failure ledger's withdrawn runs and blocked outputs (failed_inputs.REFUSAL), read as they are: failed_inputs.load() would write to it."""
    import failed_inputs
    try:
        records = json.loads(failed_inputs.LEDGER.read_text()).get("annotate", {})
        return {pid: rec for pid, rec in records.items()
                if "puzzle" in rec and (failed_inputs.withdrawn("annotate", rec) or rec.get("reason") == failed_inputs.REFUSAL)}
    except (OSError, ValueError, AttributeError):
        return {}


def resting(now):
    """Whether the next session waits: the last ones asked for would not start (RETRY_S)."""
    failed, at = [], 0
    for r in log_rows():
        if r["event"] == "sent":
            failed = []
        elif r["event"] == "freed" and r.get("why") == "not sent":
            at = r["at"]
            if r["batch"] not in failed:
                failed.append(r["batch"])
    return bool(failed) and now - at < min(REST_S, RETRY_S * 2 ** (len(failed) - 1))


def waited(few):
    """Whether what is too few for a batch has waited FEW_S for more, by the mark in the file `few`; not `few`: there
    are enough, or none."""
    mark = root() / "few"
    if not few:
        mark.unlink(missing_ok=True)
        return True
    try:
        since = float(mark.read_text())
    except (OSError, ValueError):
        since = time.time()
        _replace(mark, f"{since}\n")
    if time.time() - since < FEW_S:
        return False
    mark.unlink()
    return True


def pick(batch, size, queue, now=None):
    """Lease to `batch` the first jobs of `queue`, in its order, that the cloud can do, to `size` puzzles.
    Returns their ids; the batch's record says which are one bag. A bag that waits for more tails is not
    leased: its puzzles stay in the burn's queue."""
    now = now or time.time()
    if resting(now):
        return []
    whose = Whose(now)
    until, spent = now + 2 * UNSENT_S, 0.0
    fits, mine, jobs, looked, cut, bag = set(), set(), [], 0, False, None
    cold, judged = set(), set()
    waiting = set()
    ahead = unpushed()   # not remembered as home's: the cloud's once the push is done
    begun = time.monotonic()

    def fit(pid):
        """Whether the cloud can do `pid`. No for the rest once this pick has read its share."""
        nonlocal looked, cut, spent
        if pid in mine or pid in ahead:
            return False
        if pid in fits:
            return True
        if FACTS is not None and not fact(pid):
            return False   # master changed it since, or the runner did not judge it: the next facts tell
        if whose.known(pid) or whose.resting(pid) or leased(pid, now):
            return False
        # Out of time with less than half a batch it reads on, to LONGEST_S: with too few all it read would go for
        # nothing, and a small batch fills a place of the setting as a whole one does (2026-12-27: five in place of 40).
        # Only the reading counts: the ledgers and git took ten minutes of a busy disk, and one puzzle was looked at.
        enough = sum(len(j["ids"]) for j in jobs) >= max(size / 2, min(LEAST, size))
        if looked >= LOOK or spent > (LOOK_S if enough else LONGEST_S):
            cut = True
            return False
        looked += 1   # one remembered as the cloud's is read again before it is lent
        since = time.monotonic()
        why = whose.ask(pid)
        spent += time.monotonic() - since
        if why:
            return False
        fits.add(pid)
        return True

    def save():
        # On record with its first lease, so a stop from here on ends in poll, not in a lost puzzle.
        _save(batch, {"ids": [p for j in jobs for p in j["ids"]], "jobs": jobs, "at": int(now), "until": int(until)})

    queue, at = list(dict.fromkeys(queue)), 0
    while True:
        new = []
        while at < len(queue) and sum(len(j["ids"]) for j in jobs) < size:
            pid = queue[at]
            at += 1
            if pid in waiting or not fit(pid):
                continue
            solve = solves(pid)   # but not one a bag takes, its answer sent back and asked of the hint
            if solve:
                if pid not in judged:
                    ask = [p for p in queue[at - 1:] if p not in judged
                           and not whose.known(p)][:COLD_ASK]
                    cold |= cold_held(ask)
                    judged.update(ask)
                if pid in cold:
                    whose.note([pid], NO_COLD, REFUSED_S)
                    continue
            if bag is None:
                bag = bagger(whose.runs, queue)
            ids, waits = bag(pid, queue[at:], fit)
            if waits:
                waiting.update(ids)
                continue
            with locked():
                ids = [p for p in ids if _take(p, batch, until, now)]   # a bag's all under the one lock
                mine.update(ids)
                if ids:
                    jobs.append({"ids": ids, "solve": len(ids) == 1 and solves(ids[0])})
                    new += ids
                    save()
        if not new:
            break
        # Asked with the leases standing (the module's docstring: the nightly's lock). What it refuses is
        # made up from further down the queue, and not asked again at once: the same ids stand first next time.
        bad = refused_at_home(new)
        whose.note(bad, REFUSES, REFUSED_S)
        with locked():
            # Still in the burn's queue, so not named in freed: cloud_lane.sh takes out only what is printed here.
            for p in bad:
                _drop(p, batch)
            jobs = [{**j, "ids": left, "solve": j["solve"] or (len(left) < len(j["ids"]) and len(left) == 1
                                                               and solves(left[0]))}
                    for j in jobs if (left := [p for p in j["ids"] if p not in bad])]
            save()
        if not bad:
            break
    keep = [p for j in jobs for p in j["ids"]]
    if FACTS is not None:
        print(f"cloud: pick {batch} goes by the runner's facts, which {sum(1 for p in queue if not fact(p))} of {len(queue)} "
              f"queued do not have; {len(keep)} picked in {time.monotonic() - begun:.0f}s, {spent:.0f}s of it reading {looked} at home",
              file=sys.stderr)
    few = len(keep) < min(LEAST, size)
    if not cut or not few:   # one cut short does not know how many there are
        few = not waited(few and bool(keep)) or not keep
    whose.save()
    until = time.time() + UNSENT_S
    with locked():
        if few:
            for p in keep:
                _drop(p, batch)
            _batch_path(batch).unlink(missing_ok=True)
            print(f"cloud: pick {batch} sends nothing: {len(keep)} found, {looked} of {len(queue)} queued read in "
                  f"{time.monotonic() - begun:.0f}s" + (", cut short" if cut else ""), file=sys.stderr)
            return []
        for p in keep:
            _write_lease(p, batch, until)
        save()
    return keep


def pick_many(batch, most, size, queue):
    """[(batch, its ids)] for up to `most` batches of `size` out of one pick, which reads the ledgers, git and the queue
    once for them all. The first is `batch`, the others `batch`-b, -c and so on; the last may be a short one."""
    most = max(1, min(most, PICK_MOST))
    keep = pick(batch, size * most, queue)
    if not keep:
        return []
    parts = [[]]
    for job in jobs_of(batches()[batch]):
        if len(parts) < most and sum(len(j["ids"]) for j in parts[-1]) >= size:
            parts.append([])
        parts[-1].append(job)
    until, out = time.time() + UNSENT_S * len(parts), []   # they are sent one after another
    with locked():
        for n, jobs in enumerate(parts):
            name, ids = batch + (f"-{'abcdefgh'[n]}" if n else ""), [p for j in jobs for p in j["ids"]]
            for p in ids:
                _write_lease(p, name, until)
            _save(name, {"ids": ids, "jobs": jobs, "at": int(time.time()), "until": int(until)})
            out.append((name, ids))
    return out


RESTING = f"sent {TRIES} times or more this week with nothing landed: the cloud's again a day after the last"
WITHDREW = "its last run withdrew its work or had its output blocked, and the puzzle is as it was: queued again when it changes or is cleared"


def count(queue):
    """{why: how many} of the ids of `queue`, "" for the cloud's. Reads what is not remembered, changes nothing."""
    whose, out = Whose(), {}
    for pid in dict.fromkeys(queue):
        why = whose.known(pid)
        if why is None:
            why = whose.ask(pid)
        why = why or (RESTING if whose.resting(pid) else "")
        out[why] = out.get(why, 0) + 1
    return out


def said_why(own, queued, unread):
    """The log's line of what is home's of the queue and why, once an hour; "" between."""
    mark = root() / "home-why"
    if mark.exists() and time.time() - mark.stat().st_mtime < 3600:
        return ""
    whys = collections.Counter(w for w in own.values() if w not in (RESTING, WITHDREW))
    _replace(mark, "")
    return (f"cloud: {sum(whys.values())} of {queued} ready puzzles are home's" + (f", {unread} not read yet" if unread else "")
            + "".join(f"; {n}: {why}" for why, n in whys.most_common()))


def whole(ids):
    """Those of `ids` that take a session each. The rest have a clue or a few due and share one, some twenty puzzles
    to a session, so home starts them first. None of them when the index cannot tell. The rows are the runner's facts,
    where they hold one: reading them here took 370 MB."""
    import clue_bag
    rows = {p: fact(p)["row"] for p in ids if fact(p)}
    if lack := [p for p in ids if p not in rows]:
        import prereset_plan
        rows.update(prereset_plan.fresh_rows_of(lack))
    return {p for p in ids if p in rows and not (clue_bag.row_is_tail(rows[p]) or clue_bag.row_outdated(rows[p]))}


def not_taking(now=None):
    """Why the cloud takes no work, by what is on record of it, or "" while it does. Said, and no more: what waits for the
    cloud goes on waiting, and is tried again."""
    if not setting()[0]:
        return "the cloud's setting is 0"
    refused, sent, first, there = False, {}, {}, {}
    for r in log_rows():
        batch = r["batch"]
        if r["event"] == "sent":
            refused = False
            sent.setdefault(batch, r["at"])
            there[batch] = there.get(batch, 0) + 1
        elif r["event"] == "home":
            first.setdefault(batch, r["at"])
        elif r["event"] == "freed":
            refused = refused or r.get("why") == "not sent"
            there[batch] = there.get(batch, 0) - 1
        elif r["event"] == "pick-failed":
            refused = True
    if refused:
        return "the last cloud batch asked for would not start"
    order = sorted(sent, key=sent.get)
    took = [first[b] - sent[b] for b in order if b in first][-JUDGED:]
    slow = min(SLOW * max(took), HOURS * 3600) if len(took) >= FIRSTS else HOURS * 3600
    try:   # when the branches were last read, and when that was last tried (note_poll)
        read, tried = map(int, (root() / "polled").read_text().split())
    except (OSError, ValueError):
        read = tried = 0
    if tried - read > slow:
        return f"the cloud's branches could not be read for {(tried - read) // 60} min"
    for b in reversed(order):   # the newest that can be judged says how the cloud stands
        if b in first:
            return ""
        # Silence counts once a look at the branches has heard it: a burn that was paused looked at none.
        if there[b] <= 0 or read - sent[b] > slow:
            return f"cloud batch {b} brought nothing back"
    return ""


def home(queue, now=None):
    """What home may start of `queue`: ("all", why, {}) for everything, or ("own", how many are not read yet, {id: why})."""
    if not setting()[0]:
        return "all", "the cloud's setting is 0", {}
    whose = Whose(now)
    end, own, unread = time.monotonic() + HOME_S, {}, 0
    for pid in dict.fromkeys(queue):
        why = whose.known(pid)
        if why is None:
            if time.monotonic() > end:
                unread += 1
                continue
            why = whose.ask(pid)
        if why or whose.resting(pid):
            own[pid] = why or RESTING
    whose.save()
    return "own", unread, own


#: The word beside an id that is home's (cloud_lane.sh cloud_answered). One with no such reason that takes a session to
#: itself is "whole". What rests leaves the burn's queue: a burn on older code starts it here, as it did.
#: "waits": a step of the lane's own (`posts`, `cut`) makes it ready, for the cloud as a rule, so no run is spent on it here.
KINDS = {REFUSES: "refused", NO_COLD: "refused", BEGUN: "begun", RESTING: "resting", WITHDREW: "resting", POST_GIVES: "waits", NOT_CUT: "waits", BEHIND: "waits"}


# --- sending --------------------------------------------------------------------

#: The word of the task that names the blog-series puzzles the session checks without a post (cloud_run.sh start).
NO_POST_ARG = "no-post:"
SCAN_ARG = "scan:"
#: The word that names those whose page pictures are in the sources clone beside the session's (cloud_pictures.py).
PICTURE_ARG = "picture:"
#: Where a routine with two sources puts this one's clone: its session starts in the folder above.
IN_CLOUD = "/home/user/cryptic-teacher"
#: The word that says branch KEPT + batch holds what earlier runs left of some of its puzzles (push_kept).
KEPT_ARG, KEPT = "kept", "claude/kept-"

BRIEF = """Hint batch {batch}: {n} crossword puzzles.

The repository is cloned at {repo}. Follow the section "A hint batch" of {repo}/docs/cloud-workers.md. This batch lands
nothing on the default branch: that replaces what is said above about landing and about the report commit. Its only
pushes are the ones {repo}/tools/cloud_run.sh makes, to the branch {branch}. Solve, hint and mend nothing yourself.

1. {repo}/tools/cloud_run.sh start {batch} RUN {model} {effort} {ids}
   where RUN is the id on the Cloud-Run line above.
2. {repo}/tools/cloud_run.sh wait {batch}
   with a 600000 ms timeout, again and again until it prints "all done".
3. Save the Cloud-Usage lines (as described above) to /tmp/cloud-usage.txt; an empty file when there are none.
4. {repo}/tools/cloud_run.sh report {batch} /tmp/cloud-usage.txt
   It pushes the report commit. When it prints "reported", stop.
"""


def jobs_of(rec, ids=None):
    """The jobs of a batch's record, those of `ids` when given: [{"ids": [...], "solve": bool}]."""
    jobs = rec.get("jobs") or [{"ids": [p], "solve": True} for p in rec["ids"]]
    return [{**j, "ids": left} for j in jobs if (left := [p for p in j["ids"] if ids is None or p in ids])]


def brief(batch, jobs, model, effort, kept=False):
    """The session's task. A cold solve is named by its id, hints on held answers as hint:ID[,ID...], a bag's together;
    before them NO_POST_ARG and the ids of the jobs' "nopost" (home has no post) and "post" (home has one, and compares
    the result with it), then SCAN_ARG and those of their "scan", then PICTURE_ARG and those of their "picture".
    KEPT_ARG is first, when `kept`."""
    words = [j["ids"][0] if j["solve"] else "hint:" + ",".join(j["ids"]) for j in jobs]
    for arg, keys in ((PICTURE_ARG, ("picture",)), (SCAN_ARG, ("scan",)), (NO_POST_ARG, ("nopost", "post"))):
        if named := [p for j in jobs for key in keys for p in j.get(key, ())]:
            words.insert(0, arg + ",".join(named))
    if kept:
        words.insert(0, KEPT_ARG)
    return BRIEF.format(batch=batch, n=sum(len(j["ids"]) for j in jobs), branch=BRANCH + batch, model=model, effort=effort,
                        ids=" ".join(words), repo=IN_CLOUD)


def push_kept(batch, ids):
    """Push the fills and hints earlier runs were paid for on `ids` (kept_fill.files) as the one commit of the branch
    KEPT + `batch`, for its session to start from. False when there are none. Raises when they could not go.
    The branch is public, and work on one with a blog post may quote it: that stays here."""
    import corroborate
    import kept_fill
    rows = [f"100644 blob {git('hash-object', '-w', '--no-filters', str(f)).strip()}\t{f.name}\n"
            for p in ids if not corroborate.may_have_post(p) for f in kept_fill.files(p)]
    if not rows:
        return False
    tree = gitio.out("mktree", repo=REPO, input="".join(rows), timeout=300).strip()
    commit = git("-c", "user.name=Hint batch", "-c", "user.email=noreply@anthropic.com", "-c", "commit.gpgsign=false",
                 "commit-tree", tree, "-m", f"Kept for hint batch {batch}").strip()
    push(f"+{commit}:refs/heads/{KEPT}{batch}")
    return True


def with_pictures(batch, ids):
    """Those of `ids` to lend with their page pictures. One whose pictures cannot be cut is given back, and is home's."""
    import cloud_pictures
    whose = Whose()
    asked = [p for p in ids if whose.lends_picture(p)]
    without = [p for p in asked if not cloud_pictures.pictures(p)]
    if without:
        whose.note(without, NO_PICTURE, MEMO_S)
        whose.save()
        with locked():
            for p in without:
                _drop(p, batch)
        print(f"cloud: {' '.join(without)}: {NO_PICTURE}")
    return set(asked) - set(without)


def wait_for_pictures(batch, ids, lent, why):
    """`batch` does not go, for the pictures of `lent` could not be sent (`why`). Those are home's for an hour, the others
    the next pick's."""
    whose = Whose()
    whose.note(lent, NO_PICTURE, REFUSED_S)
    whose.save()
    wait_for_kept(batch, ids, why, "the page pictures of some could not be sent")


def trim_pictures():
    """Take the pictures of what is no longer out from the sources repository."""
    import cloud_pictures
    try:
        cloud_pictures.sync()
    except (cloud_pictures.NotPrivate, OSError, subprocess.SubprocessError) as e:
        print(f"cloud: the lent page pictures could not be brought up to date: {type(e).__name__}: {e}")


def wait_for_kept(batch, ids, why, what="what is kept of them could not be pushed"):
    """`batch` does not go, for what is kept of its puzzles could not be pushed (`why`) and without it they are paid for
    again. They are still in the burn's queue, so the next pick has them. No "not sent": the cloud refused nothing."""
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        drop_kept(batch)   # a push that was not waited out may have got there
    with locked():
        for p in ids:
            _drop(p, batch)
        _batch_path(batch).unlink(missing_ok=True)
    print(f"cloud: batch {batch} waits, its {len(ids)} puzzles free for the next pick: {what}: "
          f"{type(why).__name__}: {why}")


def drop_kept(batch):
    """Delete the branch push_kept made for `batch`, whose session no longer needs it. Home has the files."""
    try:
        push(f":refs/heads/{KEPT}{batch}")
    except subprocess.CalledProcessError:   # there is none
        pass
    except subprocess.TimeoutExpired as e:
        print(f"cloud: batch {batch}: the branch of its kept work could not be deleted: {e}")


def send(batch, ids, run=subprocess.run):
    """Start the cloud session of `batch` for `ids`, already leased to it. True when it is out."""
    import cloud_landings
    import corroborate
    now = time.time()
    until = now + HOURS * 3600
    # Asked here, where the posts' index is, and carried with each job to the session and the landing runner.
    posts, lent = {p for p in ids if corroborate.may_have_post(p)}, with_pictures(batch, ids)
    told = {"nopost": {p for p in ids if corroborate.needs_posts(p) and p not in posts}, "post": posts, "picture": lent,
            "scan": {p for p in ids if p not in lent and has_page_image(p)}}
    land = {"land": "cloud"} if cloud_landings.at_cloud() else {}
    try:
        kept = {"kept": True} if push_kept(batch, ids) else {}
    except (*UNREAD, subprocess.TimeoutExpired) as e:
        wait_for_kept(batch, ids, e)
        return False
    with locked():
        ids = [p for p in ids if holds(p, batch)]
        jobs = jobs_of(batches().get(batch) or {"ids": ids}, set(ids))
        ids = [p for j in jobs for p in j["ids"]]
        jobs = [{**j, **{key: named for key, those in told.items() if (named := [p for p in j["ids"] if p in those])}} for j in jobs]
        for j in jobs:
            for p in j["ids"]:
                _write_lease(p, batch, until, j["ids"][0])
        if not ids:
            _batch_path(batch).unlink(missing_ok=True)
            if kept:
                drop_kept(batch)
            return False
        # Written before the start, so a stop in the middle leaves the leases to run out, not a second sender.
        outer, once = session_model()
        if once:
            (root() / "session").unlink()   # under the lock, and before the start: one trial, whatever becomes of it
        _save(batch, {"ids": ids, "jobs": jobs, "at": int(now), "until": int(until), **({"session": outer} if outer else {}), **land, **kept})
    if lent := lent & set(ids):
        import cloud_pictures
        try:   # after the record, by which a poll beside this knows what is out; before the session, which clones them
            cloud_pictures.sync()
        except (cloud_pictures.NotPrivate, OSError, subprocess.SubprocessError) as e:
            wait_for_pictures(batch, ids, lent, e)
            return False
    path = root() / f"brief-{batch}.txt"
    path.write_text(brief(batch, jobs, os.environ.get("CT_CLOUD_MODEL") or "opus", os.environ.get("CT_CLOUD_EFFORT") or "medium", bool(kept)))
    try:
        tool = os.environ.get("CT_CLOUD_WORKER")
        if not tool:
            import local_config
            tool = local_config.path("household_dir") + "/tools/cloud_worker.py"
        got = run([tool, "send", "--repo", str(gitio.live_checkout(REPO)), "--label",
                   f"Hint batch: {len(ids)} puzzles", "--hours", f"{HOURS:g}",
                   # Every hint batch installs the push guard (`cloud_run.sh start`), so its routine may clone the
                   # pictures' repository beside this one.
                   *(["--model", outer] if outer else []), "--guarded", str(path)],
                  capture_output=True, text=True, timeout=900)
        said, out = (got.stdout or "") + (got.stderr or ""), got.returncode == 0
    except subprocess.TimeoutExpired:
        said, out = "cloud_worker.py did not answer", True   # it may be out: the leases stand until they end
    except (OSError, SystemExit, TypeError) as e:
        said, out = str(e), False
    path.unlink(missing_ok=True)
    if kept and not out:
        drop_kept(batch)
    with locked():
        if not out:
            _give_back(batch, ids, "not sent")
            _batch_path(batch).unlink(missing_ok=True)
            print(f"cloud: batch {batch} did not start, its {len(ids)} puzzles are back: {said.strip()[-300:]}")
            return False
        cold = {p for j in jobs if j["solve"] for p in j["ids"]}
        for p in ids:
            log("sent", batch, p, solve=p in cold, mark=file_mark(p))
    if land:
        cloud_landings.offer(batch, jobs, until)
    print(f"cloud: batch {batch} is out with {len(ids)} puzzles, due back within {HOURS:g} h"
          + (f", its session on {outer}" if outer else ""))
    return True


# --- what comes back --------------------------------------------------------------

def git(*args, text=True):
    return gitio.out(*args, repo=REPO, text=text, timeout=300)


def push(ref, *options):
    """Push `ref` to origin: every small push of the cloud lane from home. One that times out is made again after each
    of PUSH_WAITS seconds, and only the last timeout is raised; what git refuses is raised at once."""
    for wait in (*PUSH_WAITS, None):
        try:
            return git("push", "-q", "--no-verify", *options, "origin", ref)
        except subprocess.TimeoutExpired:
            if wait is None:
                raise
            time.sleep(wait)
    raise AssertionError("not reached")


def have(commit):
    """Whether this repo holds `commit`."""
    return not gitio.run("cat-file", "-e", commit + "^{commit}", repo=REPO).returncode


def commits_here(shas, ask=None):
    """Those of `shas` that are commits this repo holds. `ask`: git as another folder of refs has it."""
    said = (ask or functools.partial(gitio.out, repo=REPO, timeout=60))(
        "cat-file", "--batch-check=%(objectname) %(objecttype)", input="".join(sha + "\n" for sha in shas))
    return {line.split()[0] for line in said.splitlines() if line.endswith(" commit")}


def note_master(commit):
    """Keep master as origin has it at `commit`, objects and all, for there(). No ref of this repo moves."""
    import cloud_landings
    try:
        if not have(commit):
            git("fetch", "-q", "--no-write-fetch-head", "--no-tags", "--refmap=", "origin", "refs/heads/master")
        _replace(root() / "master", commit + "\n")
    except cloud_landings.UNSAID as e:
        cloud_landings.unsaid("master could not be fetched", e)


def _rel(pid, commit):
    """The path of `pid`'s puzzle file: as this tree has it, else as `commit` does (a puzzle this tree holds as its
    clues alone, filed there meanwhile). IndexError when neither has one. The folder is asked, not git, which reads its
    whole index to list one file."""
    series = pid.rpartition("-")[0]
    return ([str(p.relative_to(REPO)) for p in (REPO / "puzzles" / series).glob(f"*/{pid}.json")]
            or [p for p in git("ls-tree", "-r", "--name-only", commit, f"puzzles/{series}/").split()
                if p.endswith(f"/{pid}.json")])[0]


def there(kind, base, pids):
    """{puzzle: "landed" or "moved"} of those of a result's puzzles that master, at the last poll, already has what the
    result would add to: nothing of it is to be landed, and nothing to run again. `kind` is the result's, `base` the
    commit its run read. A solve's is there when no answer is owed: "landed" when a model's solve answered it, "moved"
    when another source did. Hints are there, "landed", when the file changed since `base` and nothing on it is due."""
    import annotate_check
    import prereset_plan
    import provenance
    try:
        master = (root() / "master").read_text().strip()
    except OSError:
        return {}
    out = {}
    for pid in pids:
        try:
            rel = _rel(pid, master)
            puzzle = json.loads(git("show", f"{master}:{rel}"))
            if kind == "solve":
                if not prereset_plan.solve_owed(puzzle):
                    out[pid] = "landed" if "model" in provenance.solution_detail(puzzle) else "moved"
            elif git("rev-parse", f"{master}:{rel}") != git("rev-parse", f"{base}:{rel}") and annotate_check.nothing_due(puzzle):
                out[pid] = "landed"
        except UNREAD:   # not to be told: the landing's own checks judge it
            pass
    return out


def _letters(answer):
    return re.sub(r"[^A-Z0-9]", "", (answer or "").upper())


def usable_hints(ann, fill, read, puzzle):
    """Of a solve's hints `ann`, those that still explain `puzzle`: the clue is as in `read`, the file the run read,
    and `fill` answered it with the letters `puzzle` holds. The others are left out, so they stay due."""
    was, now = ({f"{e['number']}-{e['direction']}": e for e in p["entries"]} for p in (read, puzzle))
    out = {}
    for eid, hint in ann.items():
        lights = (now.get(eid) or {}).get("group") or [eid]
        if not isinstance(hint, dict) or any(i not in now or i not in was for i in lights):
            continue
        if any(was[i].get(k) != now[i].get(k) for i in lights for k in ("clue", "length", "position", "group")):
            continue
        held = "".join(_letters(now[i].get("solution")) for i in lights)
        # A linked answer is filled whole on its leader, or light by light.
        if held and held in (_letters(fill.get(eid)), "".join(_letters(fill.get(i)) for i in lights)):
            out[eid] = hint
    return out


def mend(folder, pid):
    """A solve whose puzzle was answered from another source while it was out: its hints are still good where the
    answers agree, and throwing them away buys them again. "" makes the result one of hints (kind bag, `mended`),
    judged as any run's hints are (put_hints); "waits" when master has the answers and this tree not yet; else why not."""
    import annotate_check
    import apply_solution
    import prereset_plan
    try:
        if (folder / "rc").read_text().strip() != "0" or (folder / "withdrawn.txt").exists():
            return "its run did not finish"
        rel = git("ls-files", "--", f"puzzles/{pid.rpartition('-')[0]}/*/{pid}.json").split()[0]
        ann = json.loads((folder / "ann.json").read_text())
        fill, _ = apply_solution.split_fill(apply_solution.read_fill((folder / "fill.json").read_text()))
        read = json.loads(git("show", f"{(folder / 'base').read_text().strip()}:{rel}"))
        for commit in ("HEAD", (root() / "master").read_text().strip()):
            puzzle = json.loads(git("show", f"{commit}:{rel}"))
            if not prereset_plan.solve_owed(puzzle):
                break
        if annotate_check.nothing_due(puzzle):
            return "nothing is due on it"
        good = usable_hints(ann, fill, read, puzzle)
        if len(good) * 2 < len(ann):   # another puzzle, or another grid
            return f"{len(good)} of its {len(ann)} hints explain the answers held"
        if commit != "HEAD":
            return "waits"
    except UNREAD as e:
        return f"it does not read: {type(e).__name__}"
    (folder / "ann").mkdir(exist_ok=True)
    (folder / "ann" / f"{pid}.json").write_text(json.dumps(good, ensure_ascii=False))
    (folder / "mended").write_text(f"{len(good)} of {len(ann)}\n")
    _replace(folder / "kind", "bag\n")
    return ""


class Refused(Exception):
    """Why a result is not taken home."""


#: The one-line files of a result, and what each holds. `by` is the exact model id its hints are signed with.
SMALL = {"rc": r"\d{1,3}", "sid": r"[0-9a-f-]{36}", "by": r"claude-[a-z]+(-\d+)+", "model": r"[a-z][a-z0-9.-]{0,60}",
         "effort": r"[a-z]{1,10}", "base": r"[0-9a-f]{40}"}
#: Taken as they are: worker_apply reads a fill or annotations that do not parse as it reads a local run's.
#: `asked` is the replies to its second look's calls (second_look.py --ask), judged at home as home's own are.
PLAIN = ("log", "asked", "fill.json", "ann.json", "withdrawn.txt", "withdrawn.grant")


def own_shards(*pids):
    """The keyed tables' and the shape list's shards that hold `pids`' rows, as a result names them."""
    import own_rows
    return {f"rows/{rel}" for pid in pids for rel in (*own_rows.data_rels(pid), *own_rows.list_rels(pid))}


def plain_files(job):
    """The files a run of `job` leaves besides the one-line ones and the tables. One on held answers has no fill."""
    read = {f"grants/{pid}.json" for pid in job["ids"]}
    if job["solve"]:
        return set(PLAIN) | read
    return {"log", "asked"} | read | {f"{d}/{pid}.{ext}" for pid in job["ids"]
                      for d, ext in (("ann", "json"), ("withdrawn", "txt"), ("withdrawn", "grant"))}


def read_result(job, files):
    """`files` ({path under results/<the job's first id>/: (mode, bytes)}) checked, as {path: bytes}. Refused says
    what is wrong."""
    rows, plain = own_shards(*job["ids"]), plain_files(job)
    if len(files) > MOST_FILES * len(job["ids"]):
        raise Refused(f"{len(files)} files")
    out = {}
    for rel, (mode, data) in files.items():
        if mode not in ("100644", "100755"):
            raise Refused(f"{rel} is no plain file")
        if len(data) > MOST_BYTES:
            raise Refused(f"{rel} is {len(data)} bytes")
        if rel in SMALL:
            if not re.fullmatch(SMALL[rel], data.decode("utf-8", "replace").strip()):
                raise Refused(f"{rel} does not read")
        elif rel in rows:
            try:
                json.loads(data)
            except ValueError:
                raise Refused(f"{rel} is not JSON") from None
        elif rel not in plain:
            raise Refused(f"{rel} is not a file a run leaves")
        out[rel] = data
    missing = [k for k in ("rc", "sid", "model", "effort", "base") if k not in out]
    if missing:
        raise Refused(f"no {', '.join(missing)}")
    if "by" not in out and any(k.startswith("ann") for k in out):
        raise Refused("no author for its hints")
    return out


def due_again(data, clues):
    """The annotations `data` (an ann file) with each clue they withhold for its text (clue_cutoff.blames_text;
    `clues` is {clue id: text}) marked due once more: the run could not open the page image home has, and home's next
    run is told to (annotate_check.recheck_view). One withheld for its wordplay or definition stays so, as at home."""
    import puzzle_io
    import clue_cutoff
    try:
        ann = json.loads(data)
    except ValueError:
        return data   # what it is worth is the landing's to say
    if not isinstance(ann, dict):
        return data
    for cid, value in ann.items():
        if isinstance(value, dict) and clue_cutoff.blames_text(str(value.get("withheld") or ""), clues.get(cid) or ""):
            value[puzzle_io.RECHECK] = puzzle_io.RECHECK_SCAN
    return json.dumps(ann, ensure_ascii=False).encode()


def clue_texts(pid):
    """{clue id: its text} of `pid` as filed here, {} when it is not."""
    import puzzle_io
    import puzzle_paths
    path = puzzle_paths.find(pid)
    return {cid: (e.get("clue") or {}).get("text") for cid, e in puzzle_io.clues_by_id(puzzle_io.read_puzzle_file(path))} if path else {}


def store(job, files):
    """A checked result where the burn lands it from, in/<the job's first id>: whole, or not there at all.
    `ids` there is the puzzles still to land, `kind` what the run was: solve, hint or bag, `nopost` and
    `scan` the job's (brief), which the landing runner reads."""
    pid = job["ids"][0]
    dest, part = root() / "in" / pid, root() / "in" / f".{pid}.part"
    shutil.rmtree(part, ignore_errors=True)
    files = {**files, "ids": "".join(p + "\n" for p in job["ids"]).encode(),
             "nopost": "".join(p + "\n" for p in job.get("nopost", ())).encode(),
             "scan": "".join(p + "\n" for p in job.get("scan", ())).encode(),
             "kind": b"solve\n" if job["solve"] else b"bag\n" if len(job["ids"]) > 1 else b"hint\n"}
    for p in job.get("scan", ()):
        rel = "ann.json" if job["solve"] else f"ann/{p}.json"
        if rel in files:
            files[rel] = due_again(files[rel], clue_texts(p))
    for rel, data in files.items():
        (part / rel).parent.mkdir(parents=True, exist_ok=True)
        (part / rel).write_bytes(data)
    shutil.rmtree(dest, ignore_errors=True)
    part.rename(dest)


def bring(heads, burnt=()):
    """Bring what a poll wants of origin, `heads` ({ref: its commit}, master's among them), in one fetch, objects and all,
    and set REF + each batch of `burnt` to its branch's commit. Returns the refs whose commit is here now: what is not among
    them is fetched by itself, and says itself why it cannot be.
    A fetch reads the commit of each ref of the clone it runs in, hundreds that all its trees share, and offers origin
    all their history, of which a batch's branch shares none: 64 MB for one branch of a few files (2026-12-29), once a
    batch, for the ledger and for master. So it runs, as push_checked.sh's does, in a git folder of its own over the same
    objects, which holds master and the batches that are out."""
    common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir").strip())
    if not heads or (common / "shallow").exists():   # a runner's clone, with nothing in it to save
        return set()
    store, url = root() / "refs.git", git("remote", "get-url", "origin").strip()

    def inside(*args, **how):
        env = {**os.environ, "GIT_DIR": str(store), "GIT_OBJECT_DIRECTORY": str(common / "objects")}
        return gitio.out("-c", "gc.auto=0", "-c", "maintenance.auto=false", *args, env=env, timeout=300, **how)
    if not (store / "HEAD").exists():
        gitio.out("init", "-q", "--bare", "--template=", str(store), timeout=60)
    # Its refs are what a fetch starts from: master as the clone has it, and each batch as last fetched. Set anew each
    # time: one left of a batch long over may name what the clone has cleared away.
    ours = {"refs/heads/master": "refs/remotes/origin/master", **{f"refs/heads/{BRANCH}{b}": REF + b for b in burnt}}
    named = dict(row.split() for row in git("for-each-ref", "--format=%(refname) %(objectname)",
                                            "refs/remotes/origin/master", REF).splitlines())
    held = inside("for-each-ref", "--format=%(refname)").split()
    inside("update-ref", "--stdin", input="".join([f"delete {r}\n" for r in held if ours.get(r) not in named]
                                                 + [f"update {r} {named[o]}\n" for r, o in ours.items() if o in named]))
    if re.match(r"https?:", url):   # fetch-pack does not speak it
        inside("fetch", "-q", "--no-write-fetch-head", "--no-tags", "--refmap=", url, *heads)
    else:   # without the walk of every tree that came
        inside("fetch-pack", "-q", "--thin", "--no-progress", url, *heads)
    # One moved since it was listed may have come as its new commit alone.
    came = commits_here(heads.values(), inside)
    got = {ref for ref, sha in heads.items() if sha in came}
    if new := [b for b in burnt if f"refs/heads/{BRANCH}{b}" in got]:
        gitio.out("update-ref", "--stdin", repo=REPO, timeout=60,
                  input="".join(f"update {REF}{b} {heads[f'refs/heads/{BRANCH}{b}']}\n" for b in new))
    return got


def tips():
    """{batch: (the commit REF + batch names, its message)} of all the clone has."""
    said = git("for-each-ref", "--format=%(refname)%00%(objectname)%00%(contents)%00", REF).split("\0")
    return {name.strip().removeprefix(REF): (sha, text) for name, sha, text in zip(said[::3], said[1::3], said[2::3])}


def results(ref):
    """{pid: {path: (mode, blob)}} of the results a batch's branch holds."""
    out = {}
    for row in git("ls-tree", "-r", "-z", ref, "results/").split("\0"):
        meta, _, path = row.partition("\t")
        parts = path.split("/", 2)
        if len(parts) == 3:
            mode, _kind, blob = meta.split()
            out.setdefault(parts[1], {})[parts[2]] = (mode, blob)
    return out


#: What a run leaves that was paid for: the name it comes under, and what it is kept as (kept_fill.keep).
PAID = {"fill.json": ".json", "ann.json": ".ann.json", "withdrawn.txt": ".withdrawn.txt"}


def keep_unlanded(batch, ref):
    """Before a spent branch goes: the fill, hints and withdrawal note of each result that did not land, kept in
    the main checkout's .failed_fills."""
    import kept_fill
    landed = {r.get("id") for r in log_rows() if r.get("batch") == batch and r.get("event") == "landed"}
    home = gitio.live_checkout(REPO) / ".failed_fills"
    for lead, listed in results(ref).items():
        for rel, (mode, blob) in listed.items():
            bag = re.fullmatch(r"(ann|withdrawn)/([a-z0-9-]+)\.(json|txt)", rel)
            pid, suffix = (bag[2], PAID[f"{bag[1]}.{bag[3]}"]) if bag else (lead, PAID.get(rel))
            if suffix and pid not in landed and mode.startswith("100") and re.fullmatch(r"[a-z0-9-]+", pid):
                kept_fill.keep(home, pid, suffix, git("cat-file", "blob", blob, text=False))
                if suffix.endswith(".json"):
                    kept_fill.mark(pid, home=home)   # the next run starts from it


def keep_cut_off(job, files):
    """Keep the fill and hints that a run a limit ended had written, at once: its puzzles go out again within the hour,
    and that run starts from them. Marked with the clues of the commit this one read."""
    import kept_fill
    home = gitio.live_checkout(REPO) / ".failed_fills"
    base = files["base"].decode("ascii", "replace").strip()
    for pid in job["ids"]:
        left = [(files.get(f"ann/{pid}.json"), ".ann.json")]
        if job["solve"]:
            left = [(files.get(name), PAID[name]) for name in ("fill.json", "ann.json")]
        left = [(data, suffix) for data, suffix in left if data and data.strip() not in (b"", b"{}")]
        if not left:
            continue
        try:
            said = kept_fill.digest(_at(base, _rel(pid, base)))
        except UNREAD:   # held as its clues alone
            said = ""
        for data, suffix in left:
            kept_fill.keep(home, pid, suffix, data)
        kept_fill.mark(pid, home=home, said=said)


USAGE = re.compile(r"^Cloud-Usage: (\S+) input=(\d+) cache_read=(\d+) cache_5m=(\d+) cache_1h=(\d+) output=(\d+)", re.M)
USAGE_KEYS = ("input", "cache_read", "cache_5m", "cache_1h", "output")


def batch_report(ref):
    """What the report commit at `ref` says the session cost, and the clues each of its results hints:
    {"at": its time, "usage": [{model, input, cache_read, cache_5m, cache_1h, output}], "clues": {pid: n}}.
    None when there is no such ref or its tip is no report."""
    try:
        at, _, message = git("log", "-1", "--format=%ct%n%B", ref, "--").partition("\n")
        if "\nCloud-Report: " not in message:
            return None
        anns = []   # (pid, blob): a solo run's ann.json, a bag's ann/<pid>.json
        for lead, listed in results(ref).items():
            for rel, (_mode, blob) in listed.items():
                if rel == "ann.json":
                    anns.append((lead, blob))
                elif rel.startswith("ann/") and rel.endswith(".json"):
                    anns.append((rel[4:-5], blob))
        got = gitio.blobs([blob for _, blob in anns], repo=REPO, timeout=300)
    except subprocess.CalledProcessError:
        return None
    clues, withheld = {}, {}
    for (pid, _), data in zip(anns, got):
        with contextlib.suppress(ValueError, AttributeError):
            entries = [v for v in json.loads(data).values() if isinstance(v, dict)]
            clues[pid] = len(entries)
            if kept := sum("withheld" in v for v in entries):
                withheld[pid] = kept
    usage = [{"model": m[1], **dict(zip(USAGE_KEYS, map(int, m.groups()[1:])))} for m in USAGE.finditer(message)]
    return {"at": int(at), "usage": usage, "clues": clues, "withheld": withheld}


def record_usage(batch, last=False):
    """The report of `batch` into the log, which outlives its branch (tools/burn_cloud.py reads it). True when
    there was one. One without usage is not taken before `last`: the script sends it when its runs are cut off
    (tools/cloud_run.sh), and the session's own, with the usage, may follow."""
    report = batch_report(REF + batch)
    if report and not report["usage"] and not last:
        return False
    if report:
        log("usage", batch, **report)
    return bool(report)


def as_usage(row):
    """One model's row of a report's usage as a transcript's `usage`, which token_prices reads."""
    return {"input_tokens": row["input"], "output_tokens": row["output"], "cache_read_input_tokens": row["cache_read"],
            "cache_creation": {"ephemeral_5m_input_tokens": row["cache_5m"], "ephemeral_1h_input_tokens": row["cache_1h"]}}


def spend(start, end):
    """[(token weight, epoch)] of what the batches spent in [start, end], from the usage they reported: each batch's
    weight spread evenly, a mark a minute, from its start to its report. A batch with no report yet is not in it."""
    import token_prices
    sent, said = {}, {}
    for r in log_rows():
        if r.get("event") == "sent":
            sent.setdefault(r["batch"], r["at"])
        elif r.get("event") == "usage":
            said[r["batch"]] = r
    out = []
    for batch, r in said.items():
        begun, done = sent.get(batch, r["at"]), r["at"]
        if done < start or begun > end:
            continue
        weight = sum(token_prices.total_weight(u["model"], as_usage(u)) for u in r["usage"])
        n = max(1, round((done - begun) / 60))
        out += [(weight / n, at) for i in range(n)
                if start <= (at := begun + (i + 0.5) * (done - begun) / n) <= end]
    return out


def owed(now=None):
    """The token weight the batches out have still to spend: their puzzles not home yet, each at the mean weight a
    puzzle of the last OWED_BATCHES reports. A batch past its lease, or with its report in, has none to come; 0 too
    with no report to go by."""
    import token_prices
    now = now or time.time()
    out = sum(len(set(r["ids"]) - set(r.get("got", ()))) for r in batches().values()
              if not r.get("closed") and not r.get("usage") and now <= r["until"])
    if not out:
        return 0.0
    sent, said = collections.Counter(), {}
    for r in log_rows():
        if r.get("event") == "sent":
            sent[r["batch"]] += 1
        elif r.get("event") == "usage" and sent[r["batch"]]:
            said[r["batch"]] = r
    last = list(said.items())[-OWED_BATCHES:]
    puzzles = sum(sent[b] for b, _ in last)
    weight = sum(token_prices.total_weight(u["model"], as_usage(u)) for _, r in last for u in r["usage"])
    return out * weight / puzzles if puzzles else 0.0


def landed_there(batch, job, listed, said, read):
    """A result a GitHub runner has published (cloud_landings.py): on the log, what the home burn does for a puzzle it
    commits left to its shell (cloud_lane.sh cloud_published), and its lease held until this tree has it. `said` is
    the ledger's word on it, `read` what gives a blob's bytes."""
    import cloud_landings
    import kept_fill
    import solve_misses
    blobs = {rel: read(listed[rel][1]).decode() for rel in ("base", "log") if rel in listed}
    if job["solve"]:
        kept = root() / f".log-{job['ids'][0]}"
        kept.write_text(blobs.get("log", ""))
        solve_misses.keep_log(job["ids"][0], kept)
        kept.unlink()
    try:
        cloud_landings.request_rereads(said.get("reread", {}), blobs["base"].strip())
    except UNREAD as e:   # as at home, where a request that fails holds nothing up
        print(f"cloud: [{job['ids'][0]}] its scan is not asked for again: {type(e).__name__}: {e}")
    with locked():
        waits = _landed_waits()
        for pid in job["ids"]:
            log("landed", batch, pid, by="cloud")
            kept_fill.spent(pid, gitio.live_checkout(REPO) / ".failed_fills")
            if holds(pid, batch):
                _write_lease(pid, LANDED, time.time() + LANDED_S)
                waits[pid] = blobs["base"].strip()
        _replace(root() / "landed.json", json.dumps(waits))
        with open(root() / "published", "a") as f:
            f.writelines(pid + (" reopened" if said.get("reopened") else "") + "\n" for pid in job["ids"])


def _landed_waits():
    """{pid: the commit its run read} of the puzzles whose published file this tree did not have when last asked."""
    try:
        return json.loads((root() / "landed.json").read_text())
    except (OSError, ValueError):
        return {}


def release_landed():
    """End the leases of the published puzzles this tree's HEAD now has: their file is no longer as the run read it, by
    more than the reading of its preamble, which the runner publishes a commit ahead of the hints."""
    waits = _landed_waits()
    if not waits:
        return
    # What this HEAD was seen not to have it lacks for good: each start of the commit a run read is compared once a HEAD.
    looked, head = root() / "landed-looked.json", git("rev-parse", "HEAD").strip()
    try:
        seen = json.loads(looked.read_text())
        seen = seen["not"] if seen["head"] == head else {}
    except (OSError, ValueError, KeyError, TypeError):
        seen = {}
    here = {}
    for base in {base for p, base in waits.items() if seen.get(p) != base}:
        with contextlib.suppress(subprocess.CalledProcessError):
            here[base] = {Path(p).stem for p in git("diff-tree", "-r", "--name-only", "--no-renames", base, "HEAD", "--", "puzzles").split()}
    # Git is asked before the lock is taken, and once for them all: with 200 waiting a pick stood at the lock for minutes.
    moved = [(base, p) for p, base in waits.items() if p in here.get(base, ())]
    came = {(p, base) for (base, p), read in zip(moved, read_since_many(moved), strict=True) if not read}
    with locked():
        waits = _landed_waits()
        for pid in [p for p, base in waits.items() if (p, base) in came or not holds(p, LANDED)]:
            _drop(pid, LANDED)
            del waits[pid]
        _replace(root() / "landed.json", json.dumps(waits))
    _replace(looked, json.dumps({"head": head, "not": {p: b for p, b in waits.items() if b in here or seen.get(p) == b}}))


def fetch_batch(batch):
    # --refmap= : the commit a session cloned is fetched without moving this repo's origin/master.
    git("fetch", "-q", "--no-write-fetch-head", "--refmap=", "origin",
        f"+refs/heads/{BRANCH}{batch}:{REF + batch}", "refs/heads/master")


def record_blocked(pid):
    """The ledger row a run at home leaves for a run whose output the content filter blocked
    (prereset_backfill.sh drop_failed): under annotate, and for a bag under its first puzzle alone."""
    import failed_inputs
    # stdout is a pick's ids. An exit is record's refusal to charge the puzzle (the media disk is gone).
    with contextlib.redirect_stdout(sys.stderr), contextlib.suppress(SystemExit):
        failed_inputs.cmd_record(argparse.Namespace(kind="annotate", id=pid, reason=failed_inputs.BLOCKED.pattern,
                                                    judged=False, hold=False, withdrawn=False))


def take_result(batch, job, listed, read, left=None):
    """One pushed result home, or its puzzles back in the queue. Returns what became of it. `left` is why a GitHub
    runner left it to home ("" when it never looked): it is on the log as back since the runner was given it. `read` gives a blob's bytes."""
    import failed_inputs
    ids = job["ids"]
    if not all(holds(p, batch) for p in ids):
        return "late: its lease had ended"
    files, why = {}, ""
    try:
        if len(listed) > MOST_FILES * len(ids):
            raise Refused(f"{len(listed)} files")
        files = read_result(job, {rel: (mode, read(blob) if mode.startswith("100") else b"")
                                  for rel, (mode, blob) in listed.items()})
        if files["rc"].strip() != b"0":
            output = files.get("log", b"").decode("utf-8", "replace")
            # The run's last words, kept here: its branch, with its log, is deleted hours later.
            log("ended", batch, ids[0], rc=files["rc"].decode("ascii", "replace").strip(),
                said="\n".join([line for line in output.splitlines() if line.strip()][-8:])[-1500:])
            # Blocked output is the item's and would be blocked again. Else a limit or the network ended the
            # run: no verdict on the puzzle.
            if failed_inputs.BLOCKED.search(output):
                why = failed_inputs.REFUSAL
            elif failed_inputs.TRANSIENT.search(output):
                why = CUT_OFF
    except Refused as e:
        why = f"refused: {e}"
    with locked():
        if not all(holds(p, batch) for p in ids):
            return "late: its lease had ended"
        if why:
            if why == failed_inputs.REFUSAL:
                record_blocked(ids[0])
            if why in (CUT_OFF, failed_inputs.REFUSAL):
                keep_cut_off(job, files)
            _give_back(batch, ids, why)
            return why
        store(job, {**files, "left": left.encode()} if left else files)
        for p in ids if left is None else ():
            log("home", batch, p)
    return "home"


def poll(now=None):
    """Bring home what the open batches pushed, close the finished and the overdue, delete spent branches."""
    blobs = gitio.Blobs(REPO)   # one git for all that is read: each one started reads the clone's pack lists again

    def read(blob):
        data = blobs.get(blob)
        if data is None:
            raise OSError(f"git has no blob {blob}")
        return data
    try:
        _poll(now or time.time(), read)
    finally:
        blobs.close()


def _poll(now, read):
    import cloud_landings
    release_landed()
    recs = batches()
    if not recs:
        return
    ledger, over, landings = {}, [], f"refs/heads/{cloud_landings.BRANCH}"
    runners = any(r.get("land") and (r.get("again") or not r.get("closed")) for r in recs.values())
    listed = {}
    for row in git("ls-remote", "origin", f"refs/heads/{BRANCH}*", "refs/heads/master", landings).splitlines():
        sha, _, ref = row.partition("\t")
        listed[ref] = sha
    heads = {ref.removeprefix("refs/heads/" + BRANCH): sha for ref, sha in listed.items() if ref.startswith("refs/heads/" + BRANCH)}
    here = tips()

    def lacks(batch):
        """Whether what a batch's branch holds is wanted now, and not here."""
        rec = recs[batch]
        spent = rec.get("closed") and not rec.get("again")
        return (batch in heads and heads[batch] != here.get(batch, ("",))[0]
                and (now - rec["closed"] > KEEP_BRANCH_S if spent else heads[batch] != rec.get("sha")))
    burnt, noted = [b for b in recs if lacks(b)], "refs/heads/master"
    others = [ref for ref in (noted, *([landings] if runners else ())) if ref in listed]
    held = commits_here([listed[ref] for ref in others])
    got = {ref for ref in others if listed[ref] in held}
    try:
        got |= bring({ref: listed[ref] for ref in [*(r for r in others if r not in got), *(f"refs/heads/{BRANCH}{b}" for b in burnt)]}, burnt)
    except (OSError, subprocess.SubprocessError) as e:
        cloud_landings.unsaid("what is new could not be fetched in one go, so each is asked for", e)
        # A poll killed in a fetch leaves its ref locks, which fail every fetch after it.
        for folder in ("", root() / "refs.git"):
            gitio.clear_ref_locks(REPO, folder)
    here = tips()
    if runners:
        try:
            ledger = cloud_landings.at(listed[landings]) if landings in got else cloud_landings.read()[0]
        except cloud_landings.UNSAID as e:
            cloud_landings.unsaid("the landing ledger could not be read, the runner's results wait", e)
            ledger = None
    if noted in listed:
        note_master(listed[noted])

    def fetched(batch):
        """The batch's branch, brought here as listed: by itself when it was not among the others."""
        if here.get(batch, ("",))[0] != heads[batch]:
            fetch_batch(batch)
            here.update(tips())
    if ledger is not None and cloud_landings.at_cloud():
        for batch, rec in recs.items():
            # Sent as the runner's to land, but the offer did not get through: made again before home would land any.
            if rec.get("land") and not rec.get("closed") and heads.get(batch) and batch not in ledger and now < rec["until"]:
                jobs = [j for j in jobs_of(rec) if not set(j["ids"]) & set(rec.get("got", ()))]
                written = cloud_landings.offer(batch, jobs, rec["until"])
                if written is None:
                    break   # the next poll tries them all: each has waited out its tries
                ledger = written
    for batch, rec in recs.items():
        sha, ref = heads.get(batch), REF + batch
        if rec.get("closed") and not rec.get("again"):   # again: some of it is the runner's once more (cloud_landings.offer_again)
            if sha and sha != rec.get("sha") and not rec.get("usage"):   # the session's own report, after the script's
                fetched(batch)
                said = record_usage(batch)
                with locked():
                    if (rec := batches().get(batch)) is None:
                        continue
                    rec.update(sha=sha, **({"usage": True} if said else {}))
                    _save(batch, rec)
            if now - rec["closed"] > KEEP_BRANCH_S:
                if not rec.get("usage"):   # a report that came after the batch was closed
                    with contextlib.suppress(subprocess.CalledProcessError):
                        if sha:
                            fetched(batch)
                        record_usage(batch, last=True)
                if sha:
                    try:
                        fetched(batch)
                        keep_unlanded(batch, ref)
                    except (OSError, subprocess.CalledProcessError) as e:
                        print(f"cloud: batch {batch}: what it left is not kept yet, so its branch stays: {e}")
                        continue
                    try:
                        push(f":refs/heads/{BRANCH}{batch}")
                    except subprocess.TimeoutExpired as e:
                        print(f"cloud: batch {batch}: its branch could not be deleted yet: {e}")
                        continue
                if rec.get("kept"):
                    drop_kept(batch)
                gitio.run("update-ref", "-d", ref, repo=REPO)
                _batch_path(batch).unlink(missing_ok=True)
            continue
        got, waiting, notes = set(rec.get("got", ())), 0, {}
        fresh = sha and sha != rec.get("sha")
        if fresh or (sha and rec.get("land")):
            fetched(batch)   # a sha the record has seen says nothing of the ref: a copied clone may lack it
            lent = {j["ids"][0]: j for j in jobs_of(rec)}
            pushed = {pid: listed for pid, listed in results(ref).items() if pid in lent and pid not in got}
            mine = dict.fromkeys(pushed)
            if rec.get("land"):
                with locked():   # back, whoever lands it: what says the cloud answers (not_taking) reads this
                    for p in [p for pid in pushed if pid not in rec.get("seen", ()) for p in lent[pid]["ids"]]:
                        log("home", batch, p)
                there, mine, waiting = cloud_landings.sort_out(batch, rec, pushed, ledger, now)
                notes = {k: rec[k] for k in ("seen", "nudged") if k in rec}
                for pid, said in there.items():
                    landed_there(batch, lent[pid], pushed[pid], said, read)
                    got.update(lent[pid]["ids"])
            for pid, left in mine.items():
                what = take_result(batch, lent[pid], pushed[pid], read, left)
                got.update(lent[pid]["ids"])
                if what != "home":
                    print(f"cloud: [{' '.join(lent[pid]['ids'])}] of batch {batch} is not taken: {what}")
        moved = int(now) if fresh or "moved" not in rec else rec["moved"]
        done = bool(sha) and "\nCloud-Report: " in here.get(batch, ("", ""))[1]
        recorded = done and not rec.get("usage") and record_usage(batch)
        with locked():
            # Read again: a pick or a send may have written it since.
            rec = batches().get(batch)
            if rec is None:
                continue
            rec.update(sha=sha, got=sorted(got), moved=moved, **notes)
            if recorded:
                rec["usage"] = True
            silent = now - moved > SILENT_S
            if (done or silent or now > rec["until"]) and not waiting:
                freed = _give_back(batch, [p for p in rec["ids"] if p not in got],
                                   UNREPORTED if done else TIME_UP if now > rec["until"] else SILENT)
                rec["closed"] = int(now)
                rec.pop("again", None)
                over += [batch] if rec.get("land") else []
                print(f"cloud: batch {batch} {'reported' if done else 'ran out of time' if now > rec['until'] else 'fell silent'}: "
                      f"{len(got)} of {len(rec['ids'])} came back, {len(freed)} are the queue's again")
            _save(batch, rec)
    if over:
        cloud_landings.forget(over)


def note_poll(ok, at):
    """Put on record that the branches were looked at: "<when they were last read> <when that was last tried>"."""
    try:
        read = int((root() / "polled").read_text().split()[0])
    except (OSError, ValueError, IndexError):
        read = int(at)
    _replace(root() / "polled", f"{int(at) if ok else read} {int(at)}\n")


def keep_result(folder, pid, mark):
    """Keep what the result in `folder` holds of `pid`, which is about to be removed without having landed."""
    import kept_fill
    home = gitio.live_checkout(REPO) / ".failed_fills"
    held = False
    for name, suffix in PAID.items():
        stem, _, ext = name.partition(".")
        for path in (folder / name, folder / stem / f"{pid}.{ext}"):
            # The files at the top are a solve's, which is its own lead.
            if path.is_file() and (path.parent != folder or folder.name == pid):
                kept_fill.keep(home, pid, suffix, path.read_bytes())
                held = True
    if held and mark:
        kept_fill.mark(pid, home=home)


def settle(outcome, pids):
    """The results of `pids` were landed or judged: their leases end, and a result goes with its last puzzle.
    A not-landed row says why (tools/cloud_why.py)."""
    import cloud_why
    import kept_fill
    with locked():
        for pid in pids:
            held, home = lease_of(pid), root() / "in" / lead_of(pid)
            more = {}
            if outcome == "not-landed":
                sent = max((r["at"] for r in log_rows() if r.get("event") == "sent" and r.get("id") == pid), default=0)
                more["why"] = cloud_why.why(home, pid, sent, discards_log())
            if outcome != "landed":
                # A puzzle that moved has other clues now: its work is kept, not marked for reuse.
                keep_result(home, pid, outcome == "not-landed")
            else:
                kept_fill.spent(pid, gitio.live_checkout(REPO) / ".failed_fills")
            _lease_path(pid).unlink(missing_ok=True)
            left = [p for p in (home / "ids").read_text().split() if p != pid] if (home / "ids").exists() else []
            if left:
                _replace(home / "ids", "".join(p + "\n" for p in left))
            else:
                shutil.rmtree(home, ignore_errors=True)
            log(outcome, held[1] if held else "", pid, **more)


def discards_log():
    """Where the burn's workers write what they discard (puzzle_worker.sh worker_runs_root), None with no repo."""
    try:
        common = git("rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return Path(common).parent / ".ct-runs" / "discards" / "discards.log"


# --- the preambles read before the hints --------------------------------------------

def _at(commit, rel):
    return json.loads(git("show", f"{commit}:{rel}"))


def _preamble_waits(puzzle):
    """Whether the file `puzzle` holds no reading of its preamble: no `preambleGrants`, or one its counts alone gave it."""
    return "preambleGrants" not in puzzle or any(isinstance(g, dict) and "preambleUnread" in g
                                                 for g in puzzle["preambleGrants"])


def keep_readings(folder, base, pids):
    """In the cloud: write the `preambleGrants` that a reading committed there since `base` gave each of `pids` to
    `folder`/<id>.json. Taken before the hint run starts, and from the commit, so nothing that run does is in it."""
    for pid in pids:
        try:
            rel = _rel(pid, "HEAD")
            was, now = _at(base, rel), _at("HEAD", rel)
        except UNREAD:   # held as its clues alone: there is nothing to read yet
            continue
        if _preamble_waits(was) and not _preamble_waits(now):
            _replace(Path(folder) / f"{pid}.json", json.dumps(now["preambleGrants"], ensure_ascii=False) + "\n")


def file_readings(folder, pids):
    """Put the preamble readings of the result `folder` on the files of `pids`, each through the checks a reading made
    here gets (read_preamble.refused), for cloud_lane.sh to commit before the hints are applied: the hints are then
    judged by it, and a hint that changes it is refused, as at home. A puzzle that has a reading by now keeps it.
    Returns (the ids written, whether every reading brought was filed or not needed)."""
    import cloud_why
    import preamble_grants
    import puzzle_paths
    import puzzle_schema
    import read_preamble
    from puzzle_io import read_puzzle_file
    from puzzle_write import write_puzzle_file
    written, ok = [], True
    for pid in pids:
        brought = Path(folder) / "grants" / f"{pid}.json"
        if not brought.exists():
            continue
        try:
            path = puzzle_paths.find(pid)
            puzzle = read_puzzle_file(path)
            if not preamble_grants.unread(puzzle):
                continue
            new = puzzle_schema.order({**puzzle, "preambleGrants": json.loads(brought.read_text())})
            wrong = "; ".join(read_preamble.refused(new))
            if not wrong:
                write_puzzle_file(path, new)
                written.append(pid)
        except UNREAD as e:
            wrong = f"{type(e).__name__}: {e}"
        if wrong:
            ok = False
            why = f"the cloud's reading of its preamble is refused: {' '.join(wrong.split())}"
            cloud_why.refused(folder, pid, why[:cloud_why.MOST])
            print(f"read_preamble: {pid}: {why}", file=sys.stderr)
    return written, ok


def read_since(base, pid):
    """Whether all that changed on `pid`'s file from `base` to HEAD is that its preamble has been read: then what a run
    wrote on it since `base` is still about this puzzle, and is judged by the reading that stands."""
    return read_since_many([(base, pid)])[0]


def read_since_many(pairs):
    """read_since() of each (base, pid) of `pairs`, their files read by one git."""
    rels = []
    for _, pid in pairs:
        try:
            rels.append(_rel(pid, "HEAD"))
        except UNREAD:
            rels.append(None)
    data = iter(gitio.blobs([f"{rev}:{rel}" for (base, _), rel in zip(pairs, rels, strict=True) if rel for rev in (base, "HEAD")],
                            repo=REPO, timeout=300))
    return [bool(rel) and _read_alone(next(data), next(data)) for rel in rels]


#: What a hint is on a clue, wherever its file keeps it: written, or withheld with why.
HINT_KEYS = ("annotation", "annotationWithheld")


def _unhinted(data):
    """The puzzle file's bytes `data` with no hint on any clue and no word of who wrote them; None when it does not read."""
    def bare(x):
        if isinstance(x, dict):
            return {k: bare(v) for k, v in x.items() if k not in HINT_KEYS}
        return [bare(v) for v in x] if isinstance(x, list) else x
    try:
        puzzle = json.loads(data)
    except (TypeError, ValueError):
        return None
    puzzle.pop("annotatedBy", None)
    return bare(puzzle)


def still_about(folder, pid):
    """Whether the result `folder` is still about `pid`, whose file changed since the commit its run read: nothing but
    its preamble's reading is new, which the result brings too, or, for hints on held answers, nothing but other hints.
    A script that wrote one hint on each of 4,974 puzzles had 47 of these runs thrown away whole (2026-12-31). What they
    wrote is judged on the file as it is now, and a clue hinted meanwhile keeps that hint (_put_hints)."""
    folder = Path(folder)
    base, read = (folder / "base").read_text().strip(), (folder / "grants" / f"{pid}.json").exists()
    if read and read_since(base, pid):
        return True
    try:
        if (folder / "kind").read_text().strip() == "solve":
            return False
        was, now = (_unhinted(git("show", f"{rev}:{_rel(pid, 'HEAD')}")) for rev in (base, "HEAD"))
    except UNREAD:
        return False
    if was is None or now is None:
        return False
    return was == now or read and _read_alone(json.dumps(was), json.dumps(now))


def outdated(kind, base, now, pids):
    """Whether master, at commit `now`, has changed every one of a job's puzzles since `base`, the commit its run would
    read, by more than what still_about lets stand: what the run wrote would be thrown away at home."""
    def gone(pid):
        try:
            rel = _rel(pid, now)
            new = git("show", f"{now}:{rel}")
        except UNREAD:   # held as its clues alone: nothing was filed for it
            return False
        try:
            old = git("show", f"{base}:{rel}")
        except subprocess.CalledProcessError:
            return True   # filed since
        if old == new or _read_alone(old, new):
            return False
        return kind == "solve" or _unhinted(old) != _unhinted(new)
    return all(gone(pid) for pid in pids)


def _read_alone(was, now):
    """Whether a puzzle file's bytes `now` are `was`, None for no file, with nothing more than its preamble read."""
    try:
        was, now = json.loads(was), json.loads(now)
    except (TypeError, ValueError):
        return False
    if now.get("fullSquares") == [] and "fullSquares" not in was:   # what a reading that grants it leaves (full_squares.carry)
        del now["fullSquares"]
    if not _preamble_waits(was) or _preamble_waits(now):
        return False
    return {k: v for k, v in was.items() if k != "preambleGrants"} == {k: v for k, v in now.items() if k != "preambleGrants"}


# --- hints on held answers, put on the committed puzzle ---------------------------

def filed_there(pid, folder):
    """{entry id: {field: value}}: what the run of the result `folder` filed in the shared tables for `pid`, as the
    fields of an _ann file that annotate_check.file_rows files. A row its commit already had is not the run's."""
    import annotate_check
    import own_rows
    import sharded_table
    base, out = (folder / "base").read_text().strip(), {}
    for rel in own_rows.data_rels(pid):
        field = next((f for f, (table, *_) in annotate_check.FILED.items() if table == sharded_table.table_of(rel)), None)
        copy = folder / "rows" / rel
        if field in (None, "blogDisagree") or not copy.is_file():
            continue
        try:
            had = json.loads(git("show", f"{base}:{rel}"))
        except subprocess.CalledProcessError:   # its commit has no such shard
            had = {}
        for key, row in json.loads(copy.read_text()).items():
            owner, _, eid = key.partition("/")
            if owner == pid and row != had.get(key):
                # The first cell is what was shown or printed, which file_rows reads for itself.
                out.setdefault(eid, {})[field] = row if field == "setterError" else row[1:]
    return out


def not_due_now(path, puzzle, ann):
    """The clues of `ann`, a run's hints for `puzzle`, that its view at `path` does not let a run write now: hinted by
    another or mended in code while the run was out, or withheld for good. What master says of them stands and the rest
    of `ann` lands. apply_annotations refuses the whole file for one of them, and 11 clues mended in code during a
    batch lost the 28 other hints of eight puzzles (2027-01-01). One the run corrects the source of is left to that
    correction's own checks."""
    import annotate_check
    import apply_annotations
    import puzzle_io
    only = apply_annotations.annotate_only(path)
    if only is None:   # the whole puzzle is due
        return set()
    clues = {cid for cid, _ in puzzle_io.clues_by_id(puzzle)}
    return {cid for cid, hint in ann.items() if cid in clues and cid not in only
            and not (isinstance(hint, dict) and set(hint) & set(annotate_check.FILED))}


def put_hints(pid, folder, by, partial):
    """_put_hints, with no page picture cut for the views its checks write: the run is over and no model reads them."""
    import annotate_check
    pictures, annotate_check.PICTURES = annotate_check.PICTURES, False
    try:
        return _put_hints(pid, folder, by, partial)
    finally:
        annotate_check.PICTURES = pictures


def _put_hints(pid, folder, by, partial):
    """annotate_check, as the run itself called it, on `pid`'s committed file with the hints of the result `folder`.
    What the run may write is read from that file (its view's annotateOnly), so a hint with nothing wrong on
    record is not the run's to touch. Its corrections of the source are filed again, through their own checks,
    and not copied. Returns why nothing was written, or ""."""
    import annotate_check
    import apply_annotations
    from fetch_puzzle import resolve_puzzle
    from puzzle_io import read_puzzle_file
    path = resolve_puzzle(pid)
    pending, ann = annotate_check.default_input(path), folder / "ann" / f"{pid}.json"
    if not ann.exists():
        return "the run wrote none"
    puzzle = read_puzzle_file(path)
    if annotate_check.nothing_due(puzzle):
        return "nothing is due on it any more"
    pending.unlink(missing_ok=True)
    apply_annotations.view_path(path).unlink(missing_ok=True)
    annotate_check.write_view(path)
    filed = filed_there(pid, folder)
    if filed:
        held = json.loads(ann.read_text())
        # Beside their hints: a corrected answer and a setter's slip are judged with them.
        both = {k: dict(v) for k, v in held.items() if isinstance(v, dict)}
        for eid, fields in filed.items():
            both.setdefault(eid, {}).update(fields)
        again = pending.with_name(f"_refile_{pid}.json")
        again.write_text(json.dumps(both, ensure_ascii=False))
        _, wrong = annotate_check.file_rows(path, again)
        again.unlink()
        if wrong:
            return f"a correction it filed is refused: {wrong}"
    shutil.copyfile(ann, pending)
    with contextlib.suppress(ValueError, AttributeError):   # one that does not parse is annotate_check's to refuse
        wrote = json.loads(ann.read_text())
        if stands := not_due_now(path, puzzle, wrote):
            pending.write_text(json.dumps({k: v for k, v in wrote.items() if k not in stands}, ensure_ascii=False))
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        rc = annotate_check.main([pid, *(["--partial"] if partial else []), "--by", by])
    if rc in (0, 1):   # written; worker_finish validates the file and acts on what fails
        return ""
    lines = [ln.strip() for ln in said.getvalue().splitlines() if ln.strip()]
    at = next((i for i, ln in enumerate(lines) if re.match(r"apply_annotations|\w*(Error|Exit)\b", ln)), len(lines) - 1)
    return " ".join(lines[at:at + 2]) or f"annotate_check ended with {rc}"


def apply_hints(folder, pids):
    """The hints of the result `folder` on the committed files of `pids`, each on its own: one that is refused leaves
    its file as committed, and the burn's worker_finish judges every file after, as it does a local run's."""
    import cloud_why
    folder = Path(folder)
    by = (folder / "by").read_text().strip() if (folder / "by").exists() else ""
    partial = (folder / "kind").read_text().strip() == "bag"   # as annotate_bag.run_one calls it
    for pid in pids:
        if (folder / "withdrawn" / f"{pid}.txt").exists():
            continue   # worker_finish reads the mark and puts the puzzle on record
        try:
            why = put_hints(pid, folder, by, partial)
        except UNREAD as e:   # one result that does not read costs its own puzzle only
            why = f"{type(e).__name__}: {e}"
        cloud_why.refused(folder, pid, " ".join(why.split())[:cloud_why.MOST])
        if why:
            print(f"  [{pid}] the cloud's hints were not written: {' '.join(why.split())[:300]}", flush=True)


#: status()'s words when no more batches may be out, which tools/burn_log.py reads.
AT_MOST = "the most the setting allows"


def status(now=None):
    """The width log's words on the cloud, "" when nothing was out in the last hour."""
    now = now or time.time()
    want = wanted()
    out = {b: r for b, r in batches().items() if not r.get("closed")}
    last = [r["event"] for r in log_rows() if now - r["at"] < 3600]
    if not (want or out or last):
        return ""
    running = sum(1 for r in out.values() for p in r["ids"] if p not in r.get("got", ()))
    bits = [f"{len(out)} of {want} batches out", f"{running} puzzles there", f"{last.count('home')} back/h",
            f"{last.count('landed')} landed/h"]
    bits += [f"{last.count(k)} {words}/h" for k, words in (("not-landed", "not landed at home"), ("moved", "changed meanwhile"),
                                                          ("freed", "given back")) if k in last]
    if want and want >= setting()[0] * MOST_TIMES:
        bits.append(AT_MOST)
    why = want and not_taking()
    if why:
        bits.append(f"the cloud takes no work: {why}")
    return ", ".join(bits)


def pack(folder, *pids):
    """In the cloud: drop from `folder` (a run's result) every table file that is not a shard of `pids`' own."""
    folder, rows = Path(folder), own_shards(*pids)
    for path in [p for p in (folder / "rows").rglob("*") if p.is_file()]:
        if path.relative_to(folder).as_posix() not in rows:
            path.unlink()


def main(argv):
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd == "batches" and len(args) <= 2:
        if args:
            _replace(root() / "batches", " ".join(str(int(a)) for a in args) + "\n")
        print("{} batches at once, {} puzzles each".format(*setting()))
    elif cmd == "session" and (len(args) <= 1 or args[1:] == ["once"]):
        if args == ["off"]:
            (root() / "session").unlink(missing_ok=True)
        elif args and re.fullmatch(r"claude-[a-z0-9-]+", args[0]):
            _replace(root() / "session", " ".join(args) + "\n")
        elif args:
            print(f"{args[0]!r} is no model id (claude-...)", file=sys.stderr)
            return 2
        model, once = session_model()
        print(f"a batch's own session runs on {model or 'the default model'}" + (", the next batch only" if once else ""))
    elif cmd == "pictures":
        if args:
            _replace(root() / "pictures", " ".join([] if args == ["off"] else args) + "\n")
        print("lent with their page pictures: " + (" ".join(sorted(picture_setting())) or "none"))
    elif cmd == "posts" and not args:
        for pid in file_posts(sys.stdin.read().split()):
            print(pid, flush=True)
    elif cmd == "cut" and not args:
        with open(root() / "cut.lock", "a") as f:   # one at a time, also past a reload of the burn
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return 0
            since = time.monotonic()
            if n := cut_pictures(sys.stdin.read().split()):
                print(f"cloud: the page pictures of {n} puzzles were cut in {time.monotonic() - since:.0f} s")
    elif cmd == "land" and len(args) <= 1:
        import cloud_landings
        if args:
            cloud_landings.set_land(args[0])
        print("results are landed by " + ("a GitHub runner, and at home when it does not" if cloud_landings.at_cloud() else "home"))
    elif cmd == "land-again" and len(args) == 1:
        import cloud_landings
        with open(root() / "poll.lock", "a") as f:   # a poll writes back the batches it read when it began
            fcntl.flock(f, fcntl.LOCK_EX)
            leads = cloud_landings.offer_again(int(args[0]))
        print(f"{len(leads)} results are the landing workflow's again: {' '.join(leads)}")
    elif cmd == "nightly":   # [--burn] ids: those the nightly runs itself (daily_update.sh)
        print(*nightly([a for a in args if a != "--burn"], "--burn" in args))
    elif cmd == "sizes" and not args:   # cloud_lane.sh cloud_width's figures
        print(RUN_WIDTH, MOST_TIMES, DEFAULT_SIZE)
    elif cmd == "width" and not args:
        print(RUN_WIDTH)
    elif cmd == "pick" and len(args) in (1, 2):
        import puzzle_paths
        import shape_queue
        # One list for the pick: asked again for every puzzle looked at, whether it had changed was half of its work.
        with shape_queue.steady(), puzzle_paths.listed_once():
            queue = sys.stdin.read().split()
            use_facts(queue, new=True)
            if len(args) == 2:
                picked = pick_many(args[0], int(args[1]), setting()[1], queue)
            else:
                picked = [("", pick(args[0], setting()[1], queue))]
        print("".join(f"{name} {pid}\n".lstrip() for name, ids in picked for pid in ids), end="")
    elif cmd == "pick-failed" and len(args) == 1:   # it ended without an answer (cloud_lane.sh cloud_pick)
        log("pick-failed", args[0])
    elif cmd == "send" and len(args) >= 2:
        return 0 if send(args[0], args[1:]) else 1
    elif cmd == "poll" and not args:
        root().mkdir(parents=True, exist_ok=True)
        with open(root() / "poll.lock", "a") as f:   # one at a time; a second has nothing to add
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return 0
            at, ok = time.time(), False
            why = gitio.index_packs(gitio.live_checkout(REPO))   # before the pushes, which look for objects in every pack
            if why:
                print(f"cloud: the clone's packs could not be indexed together: {why}", flush=True)
            try:
                poll()
                ok = True
            finally:
                note_poll(ok, at)
                trim_pictures()
    elif cmd == "free" and args:
        with locked():
            for p in args[1:]:
                _drop(p, args[0])
            # One never sent and now empty holds no place of the setting: its record goes.
            rec = batches().get(args[0])
            if rec and not any(holds(p, args[0]) for p in rec["ids"]) and not any(
                    r["event"] == "sent" and r["batch"] == args[0] for r in log_rows()):
                _batch_path(args[0]).unlink(missing_ok=True)
    elif cmd == "settle" and len(args) >= 2:
        settle(args[0], args[1:])
    elif cmd == "hints" and len(args) >= 2:
        apply_hints(args[0], args[1:])
    elif cmd == "readings" and len(args) >= 2:
        written, ok = file_readings(args[0], args[1:])
        print("\n".join(written))
        return 0 if ok else 1
    elif cmd == "keep-readings" and len(args) >= 3:
        keep_readings(args[0], args[1], args[2:])
    elif cmd == "read-since" and len(args) == 2:
        return 0 if read_since(*args) else 1
    elif cmd == "outdated" and len(args) > 3:
        return 0 if outdated(*args[:3], args[3:]) else 1
    elif cmd == "still-about" and len(args) == 2:
        return 0 if still_about(*args) else 1
    elif cmd == "there" and len(args) >= 3:
        for pid, outcome in there(args[0], args[1], args[2:]).items():
            folder = root() / "in" / lead_of(pid)
            why = mend(folder, pid) if args[0] == "solve" else "its hints are there"
            if why == "waits":
                _replace(folder / "waits", git("rev-parse", "HEAD"))
            elif why:
                settle(outcome, [pid])
                print(pid, why)
    elif cmd == "home" and not args:
        queue = sys.stdin.read().split()
        use_facts(queue)
        what, word, own = home(queue)
        print(what, word)
        alone = whole([p for p, why in own.items() if why not in KINDS])
        for pid, why in own.items():
            print(pid, *([KINDS[why]] if why in KINDS else ["whole"] if pid in alone else []))
        if what == "own" and (line := said_why(own, len(queue), word)):
            print(line, file=sys.stderr)
    elif cmd == "count" and not args:
        for why, n in sorted(count(sys.stdin.read().split()).items(), key=lambda r: -r[1]):
            print(f"{n}\t{why or 'can go to the cloud'}")
    elif cmd == "leased" and len(args) == 1:
        return 3 if end_expired(args[0]) else 0
    elif cmd == "status" and not args:
        line = status()
        if line:
            print(line)
    elif cmd == "pack" and len(args) >= 2:
        pack(*args)
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main(sys.argv[1:]))
