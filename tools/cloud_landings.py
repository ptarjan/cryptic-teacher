#!/usr/bin/env python3
"""Who lands a cloud batch's results, when a GitHub runner may: the ledger both sides write.

A session's results (tools/cloud_burn.py) can be checked and published by a GitHub runner
(.github/workflows/cloud-landings.yml, tools/cloud_publish.sh) in place of the home burn. The runner has master's own code and
makes the checks home makes; what it does not publish whole, for whatever reason, is home's, which judges it again as if
the runner had never looked.

THE SETTING is one file, ~/.cryptic-teacher/cloud/land: "cloud", or no file for home. It is read at every send and poll,
so back to home takes effect at the next poll, for what is out as well.

    python3 tools/cloud_burn.py land [home|cloud]

THE LEDGER is one commit without a parent on the branch BRANCH, holding FILE: {batch: {"jobs": [{ids, solve}], "until":
epoch, "done": {a job's first id: {"what": "landed" or "home", "why", "reread", "at": when the runner said it,
"reopened": true when it went out with a doubted answer blanked}}}}. Home writes a batch in as it sends
it, with the jobs it lent, so nothing else a session pushes is looked at. A job is settled by the first "what" written, and every
write names the ledger it was made from (git's --force-with-lease), so of two at once one is refused and reads again. The
runner writes "landed" in the same atomic push as the puzzles (tools/push_puzzle_commit.sh PUSH_WITH): a result is on
master exactly when the ledger says so. Home writes "home" for one that has waited WAIT_S with no verdict of the runner's
on any result meanwhile (the workflow is down; a busy one keeps its queue), or that the runner takes no more, and lands
it only once that stands. So no result lands twice, whoever stops when.

A LEDGER HOME CANNOT READ OR WRITE settles nothing: its results wait, the runner's still, until a later poll can, and
home says why in one line. Reading it writes no ref, since a send and a poll read it at once.

The runner takes no result after its batch's `until`, MARGIN_S before the leases at home end. A published puzzle stays
leased at home (cloud_burn.LANDED) until the tree there holds it, so it is not queued again before that.

On the runner (CT_CLOUD_DIR is a scratch folder there):

    cloud_landings.py claim MOST          # up to MOST results to land, stored as cloud_burn.store does: their first ids. 4: nothing is out
    cloud_landings.py replay BATCH...     # the same for all a batch pushed, asked of its branch alone and never published
    cloud_landings.py needs FILE OUT ID...  # why home must land these puzzles, checked and not committed; FILE is the
                                          # second look's replies. OUT gets what home is to ask of their scans after
    cloud_landings.py verdicts DIR        # the ledger with DIR/passed/<first id> landed (DIR/reread/<first id>: needs' OUT)
                                          # and DIR/left/<first id> (why) home's:
                                          # "<new> <branch> <old>", for PUSH_WITH; nothing when all are settled already
    cloud_landings.py settled ID...       # those of these first ids the ledger has settled
"""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import cloud_burn as cb
import gitio

BRANCH = "burn-landings"
FILE = "landings.json"
WORKFLOW = "cloud-landings.yml"
#: How long a result waits for a runner that says nothing before home takes it back: several of the runner's turns.
WAIT_S = 1500
#: The runner takes nothing so shortly before a batch's leases end.
MARGIN_S = 900
#: The workflow is started again when a result has waited this long, and not more often.
NUDGE_S = 420
#: Of the results at home, how many offer_again leaves to the pool.
SPARE = 5
TRIES = 6
#: What reading or writing the ledger ends with when it cannot be done.
UNSAID = (subprocess.SubprocessError, OSError, ValueError)


def at_cloud():
    """Whether results are the runner's to land first."""
    with contextlib.suppress(OSError):
        return (cb.root() / "land").read_text().strip() == "cloud"
    return False


def set_land(where):
    if where not in ("home", "cloud"):
        raise ValueError(f"{where!r} is neither home nor cloud")
    cb._replace(cb.root() / "land", where + "\n")


# --- the ledger -----------------------------------------------------------------

def read():
    """(the ledger, its commit); ({}, "") when there is no branch. The commit is fetched into no ref: of two fetches
    into one ref at once, git refuses one ("cannot lock ref")."""
    for _ in range(TRIES):
        said = cb.git("ls-remote", "origin", f"refs/heads/{BRANCH}").split()
        if not said:
            return {}, ""
        cb.git("fetch", "-q", "--no-write-fetch-head", "--no-tags", "--refmap=", "origin", f"refs/heads/{BRANCH}")
        if cb.have(said[0]):   # else it was written between the two, and the fetch brought the new one alone
            return at(said[0]), said[0]
    raise ValueError(f"the branch {BRANCH} moved at each of {TRIES} looks")


def at(commit):
    """The ledger as `commit`, which is here, has it."""
    return json.loads(cb.git("show", f"{commit}:{FILE}"))


def unsaid(what, e):
    """One line for the log: `what` could not be done, and what git said."""
    said = getattr(e, "stderr", None) or str(e)
    if isinstance(said, bytes):
        said = said.decode("utf-8", "replace")
    print(f"cloud: {what}: {' '.join(said.split())[-500:]}", flush=True)


def _piped(args, text, **env):
    return subprocess.run(["git", "-C", str(cb.REPO), *args], input=text, capture_output=True, text=True, check=True,
                          timeout=60, env={**os.environ, **env}).stdout.strip()


def commit(ledger):
    """The commit that holds `ledger`, on no branch yet."""
    blob = _piped(["hash-object", "-w", "--stdin"], json.dumps(ledger, indent=0, sort_keys=True) + "\n")
    tree = _piped(["mktree"], f"100644 blob {blob}\t{FILE}\n")
    who = {f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "Hint batch"), ("EMAIL", "noreply@anthropic.com"))}
    return _piped(["commit-tree", tree, "-m", "Who lands which cloud result"], "", **who)


def change(edit):
    """Have `edit` alter the ledger in place, and push it; tried again on a fresh one when someone else's write came
    first. Returns the ledger as it stands."""
    for turn in range(TRIES):
        ledger, was = read()
        before = json.dumps(ledger, sort_keys=True)
        edit(ledger)
        if json.dumps(ledger, sort_keys=True) == before:
            return ledger
        try:
            # One that timed out may have got there: the next try is then refused, and a fresh look finds it written.
            cb.push(f"{commit(ledger)}:refs/heads/{BRANCH}", f"--force-with-lease=refs/heads/{BRANCH}:{was}")
            return ledger
        except subprocess.CalledProcessError as e:
            if turn == TRIES - 1 or not any(w in e.stderr for w in ("stale info", "rejected", "cannot lock ref")):
                raise
            time.sleep(turn)
    raise AssertionError("not reached")


def settle(ledger, batch, lead, what, why="", reread=None, at=None, reopened=False):
    """Write what became of a job, unless that stands already. A batch the ledger lacks cannot be landed by the runner."""
    if batch in ledger:
        ledger[batch]["done"].setdefault(lead, {"what": what, **({"why": why[:300]} if why else {}),
                                                **({"reread": reread} if reread else {}), **({"at": at} if at else {}),
                                                **({"reopened": True} if reopened else {})})


# --- home -----------------------------------------------------------------------

def start_workflow():
    """Have the workflow run. One that runs already goes on, and the one started waits for it to end."""
    why = gitio.start_workflow(WORKFLOW, cb.REPO)
    if why:
        print(f"cloud: the landing workflow did not start: {why}")
    return not why


def offer(batch, jobs, until):
    """A batch sent is the runner's to land. Returns the ledger, or None after saying why it could not be written: the
    poll offers the batch again (cloud_burn.poll), until home has waited WAIT_S for the runner."""
    try:
        ledger = change(lambda ledger: ledger.setdefault(batch, {"jobs": jobs, "until": int(until) - MARGIN_S, "done": {}}))
    except UNSAID as e:
        unsaid(f"batch {batch} could not be offered to the landing workflow", e)
        return None
    start_workflow()
    return ledger


def offer_again(most, now=None):
    """Up to `most` results that wait here to be landed are the runner's to judge once more, as if it had never looked:
    for when what it may land has changed. The last to come home go first, and the SPARE that came first stay, as the
    pool may be taking them up (cloud_lane.sh cloud_tick, the longest home first). Returns their first ids.
    The caller holds poll.lock."""
    now = now or time.time()
    until, chosen = int(now + cb.HOURS * 3600), {}
    with cb.locked():
        recs = cb.batches()
        waits = sorted((cb.root() / "in").glob("[a-z]*/base"), key=lambda p: p.stat().st_mtime, reverse=True)
        for home in [p.parent for p in waits][:-SPARE]:
            ids, (_, batch) = (home / "ids").read_text().split(), cb.lease_of(home.name) or (0, "")
            job = next((j for j in cb.jobs_of(recs.get(batch, {"ids": []})) if j["ids"] == ids), None)
            if sum(map(len, chosen.values())) >= most or not job or not recs[batch].get("closed") or \
                    any((home / f).exists() for f in ("landing", "mended", "waits")):
                continue
            for pid in ids:   # held by its lease alone from here on
                cb._write_lease(pid, batch, until, ids[0])
            home.rename(home.with_name(f".again.{home.name}"))
            chosen.setdefault(batch, []).append(job)
    if not chosen:
        return []

    def edit(ledger):
        for batch, jobs in chosen.items():
            ledger[batch] = {"jobs": jobs, "until": until - MARGIN_S, "done": {}}
    try:
        change(edit)
    except UNSAID as e:
        unsaid("no result could be offered to the landing workflow again", e)
        for jobs in chosen.values():
            for job in jobs:
                kept = cb.root() / "in" / f".again.{job['ids'][0]}"
                kept.rename(kept.with_name(job["ids"][0]))
        return []
    leads = []
    with cb.locked():
        recs = cb.batches()
        for batch, jobs in chosen.items():
            rec, back = recs[batch], {p for j in jobs for p in j["ids"]}
            leads += [j["ids"][0] for j in jobs]
            rec.update(again=True, until=until, got=sorted(set(rec.get("got", ())) - back))
            rec.setdefault("seen", {}).update({j["ids"][0]: int(now) for j in jobs})
            cb._save(batch, rec)
        for lead in leads:
            shutil.rmtree(cb.root() / "in" / f".again.{lead}", ignore_errors=True)
    start_workflow()
    return leads


def take_back(batch, leads):
    """Home lands `leads` from here on, but for those published meanwhile: the ledger's word for each."""
    def edit(ledger):
        for lead in leads:
            settle(ledger, batch, lead, "home")
    done = change(edit).get(batch, {}).get("done", {})
    return {lead: done.get(lead, {"what": "home"}) for lead in leads}


def sort_out(batch, rec, pushed, ledger, now):
    """What to do with the results a batch has pushed and home has not dealt with ({first id: its files}):
    ({first id the runner published: the ledger's word on it}, {first id home lands: why the runner left it, or ""},
    how many still wait for the runner). `rec` is the batch's record, where it is noted since when each has waited.
    A `ledger` of None could not be read: they all wait."""
    seen = rec.setdefault("seen", {})
    for lead in pushed:
        seen.setdefault(lead, int(now))
    if ledger is None:
        return {}, {}, len(pushed)
    done = dict(ledger.get(batch, {}).get("done", {}))
    open_ = [lead for lead in pushed if lead not in done]
    # A runner behind with its work has the rest of the leases to come to these, and what home
    # takes from it home checks itself, about 360 MB a puzzle.
    heard = max((said.get("at", 0) for r in ledger.values() for said in r.get("done", {}).values()), default=0)
    late = [lead for lead in open_ if not at_cloud() or now - max(seen[lead], heard) > WAIT_S
            or now > rec["until"] - MARGIN_S]
    if late:
        try:
            done.update(take_back(batch, late))
        except UNSAID as e:   # nothing is home's until the ledger says so
            unsaid(f"{len(late)} results of batch {batch} could not be taken back from the landing workflow", e)
    elif open_ and now - max(rec.get("nudged", 0), min(seen[lead] for lead in open_)) > NUDGE_S:
        rec["nudged"] = int(now)
        start_workflow()
    return ({lead: done[lead] for lead in pushed if done.get(lead, {}).get("what") == "landed"},
            {lead: done[lead].get("why", "") for lead in pushed if done.get(lead, {}).get("what") == "home"},
            sum(lead not in done for lead in pushed))


def forget(batches):
    """Batches home has closed leave the ledger, and any whose time ended a day ago. One that stays for want of a write
    goes with a later one of those."""
    old = time.time() - 86400

    def edit(ledger):
        for batch in [b for b, r in ledger.items() if b in batches or r["until"] < old]:
            del ledger[batch]
    try:
        change(edit)
    except UNSAID as e:
        unsaid("closed batches could not be struck off the ledger", e)


# --- the runner -----------------------------------------------------------------

def _files(listed):
    return {rel: (mode, cb.git("cat-file", "blob", blob, text=False) if mode.startswith("100") else b"")
            for rel, (mode, blob) in listed.items()}


def bring(job, listed):
    """One pushed result checked and stored where it is landed from. Returns why it is home's to judge, or ""."""
    if job.get("post"):   # no post is outside home, and nothing lands without the comparison
        return "its answers are compared with a blog post at home"
    if job.get("picture"):
        return "it was read with its page picture, which home has"
    try:
        if len(listed) > cb.MOST_FILES * len(job["ids"]):
            raise cb.Refused(f"{len(listed)} files")
        files = cb.read_result(job, _files(listed))
    except cb.Refused as e:
        return f"refused: {e}"
    if files["rc"].strip() != b"0":
        return "its run did not end well"
    if any(rel.startswith("withdrawn") for rel in files):
        return "its run took its work back"
    cb.store(job, files)
    return ""


def _leave(lead, why):
    left = cb.root().parent / "left"
    left.mkdir(parents=True, exist_ok=True)
    (left / lead).write_text(why + "\n")


def _fetch_bases(leads):
    """The commits these results were made from: a shallow clone lacks them, and what changed since is asked of them."""
    bases = {(cb.root() / "in" / lead / "base").read_text().strip() for lead in leads}
    for base in sorted(bases):
        for turn in range(3):   # one fetch that failed left ten good results to home (2026-12-27)
            if subprocess.run(["git", "-C", str(cb.REPO), "cat-file", "-e", base + "^{commit}"], capture_output=True, check=False).returncode == 0:
                break
            time.sleep(5 * turn)
            try:   # without it the result is home's (cloud_publish.sh)
                cb.git("fetch", "-q", "--no-tags", "--no-write-fetch-head", *gitio.thin(cb.REPO), "origin", base)
            except subprocess.SubprocessError as e:
                print(f"cloud: {base[:10]} could not be fetched: {(getattr(e, 'stderr', '') or str(e)).strip()[-300:]}", file=sys.stderr)


def claim(most, now=None):
    """The first ids of up to `most` results to land, the longest sent first, or None when no batch is out."""
    now = now or time.time()
    ledger, _ = read()
    out = {b: r for b, r in ledger.items() if now < r["until"] and any(j["ids"][0] not in r["done"] for j in r["jobs"])}
    if not out:
        return None
    heads = {row.split("\t")[1] for row in cb.git("ls-remote", "origin", f"refs/heads/{cb.BRANCH}*").splitlines()}
    leads, taken = [], 0
    for batch in sorted(out, key=lambda b: out[b]["until"]):
        if f"refs/heads/{cb.BRANCH}{batch}" not in heads or taken >= most:
            continue
        cb.fetch_batch(batch)
        pushed = cb.results(cb.REF + batch)
        for job in out[batch]["jobs"]:
            lead = job["ids"][0]
            if lead not in pushed or lead in out[batch]["done"] or taken >= most:
                continue
            taken += len(job["ids"])
            leads.append(lead)
            why = bring(job, pushed[lead])
            if why:
                _leave(lead, why)
    leads = [lead for lead in leads if (cb.root() / "in" / lead).is_dir()]
    _fetch_bases(leads)
    return leads


def job_of(lead, listed):
    """The job a result was, read off its files: only for a replay, which publishes nothing."""
    ids = {rel.split("/")[1].rsplit(".", 1)[0] for rel in listed if rel.startswith(("ann/", "withdrawn/"))}
    return {"ids": [lead, *sorted(ids - {lead})], "solve": not ids}


def replay(batches):
    """The first ids of all these batches pushed, stored as claim does, with the tables as each run read them in
    then/<first id> beside the state folder."""
    leads = []
    for batch in batches:
        cb.fetch_batch(batch)
        for lead, listed in cb.results(cb.REF + batch).items():
            why = bring(job_of(lead, listed), listed)
            if why:
                _leave(lead, why)
            else:
                leads.append(lead)
    _fetch_bases(leads)
    for lead in leads:
        home = cb.root() / "in" / lead
        base, ids = (home / "base").read_text().strip(), (home / "ids").read_text().split()
        for rel in sorted(r.removeprefix("rows/") for r in cb.own_shards(*ids)):
            to = cb.root().parent / "then" / lead / rel
            to.parent.mkdir(parents=True, exist_ok=True)
            try:
                to.write_text(cb.git("show", f"{base}:{rel}"))
            except subprocess.CalledProcessError:   # no such shard then
                to.write_text("{}\n")
    return leads


def needs(asked, pids):
    """([why home must land these puzzles], {puzzle: why its scan is to be read again}), their hints in the tree and
    passed so far. Home's is one with a call of the second look not among the replies in `asked`: only home can make it.
    The request to read a scan again holds no puzzle at home either: home files it once it learns that this was
    published (request_rereads), by the clues of the committed puzzle, so one that is not committed yet is home's too."""
    import annotate_check
    import provenance
    import second_look
    import validate_annotations
    from fetch_puzzle import resolve_puzzle
    from puzzle_io import read_puzzle_file
    made = {text for text, call in second_look.made_calls(asked).items() if isinstance(call.get("reply"), str)}
    out, reread = [], {}
    for pid in pids:
        path = resolve_puzzle(pid)
        puzzle = read_puzzle_file(path)
        settled = second_look.settle(puzzle)[0]
        lights = second_look.definition_lights(settled)
        if lights and second_look.prompt_text(settled, lights) not in made:
            out.append(f"{pid}: its second look is not made")
        if (puzzle.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS:
            why = annotate_check.misread(path)[1]
            if why and validate_annotations.committed_entries(path) is None:
                out.append(f"{pid}: its scan is to be read again ({', '.join(why)}), and it is not committed yet")
            elif why:
                reread[pid] = why
    return out, reread


def request_rereads(reread, base):
    """File at home what annotate_check.reread files before a commit here: `reread` is needs' {puzzle: why}, and the
    clues are those of the commit `base`, which the run read."""
    import enumeration
    import scan_queue
    from groups import entry_id
    for pid, why in reread.items():
        rel = next((p for p in cb.git("ls-tree", "-r", "--name-only", base, f"puzzles/{pid.rpartition('-')[0]}/").split()
                    if p.endswith(f"/{pid}.json")), None)
        if rel is None:
            print(f"cloud: [{pid}] its scan is not asked for again: no file at {base[:10]}")
            continue
        puzzle = json.loads(cb.git("show", f"{base}:{rel}"))
        clues = [(entry_id(e), enumeration.printed(e["clue"])) for e in puzzle["entries"]]
        if scan_queue.request_reread(puzzle, clues, why, one=True):
            print(f"{pid}: queued an OCR re-read ({', '.join(why)})")


def verdicts(folder):
    """The ledger commit that says what `folder` found, and the one it replaces: "<new> <branch> <old>", or ""."""
    ledger, was = read()
    before = json.dumps(ledger, sort_keys=True)
    batch_of = {j["ids"][0]: b for b, r in ledger.items() for j in r["jobs"] if j["ids"][0] not in r["done"]}
    for what, sub in (("landed", "passed"), ("home", "left")):
        for path in sorted((Path(folder) / sub).glob("[a-z]*")):
            if path.name in batch_of:
                asks = Path(folder) / "reread" / path.name
                settle(ledger, batch_of[path.name], path.name, what, path.read_text().strip() if what == "home" else "",
                       json.loads(asks.read_text()) if what == "landed" and asks.exists() else None, at=int(time.time()),
                       reopened=what == "landed" and (Path(folder) / "reopened" / path.name).exists())
    return "" if json.dumps(ledger, sort_keys=True) == before else f"{commit(ledger)} {BRANCH} {was}"


def settled(leads):
    ledger, _ = read()
    open_ = {j["ids"][0] for r in ledger.values() for j in r["jobs"] if j["ids"][0] not in r["done"]}
    return [lead for lead in leads if lead not in open_]


def main(argv):
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd == "claim" and len(args) == 1:
        leads = claim(int(args[0]))
        if leads is None:
            return 4
        print("\n".join(leads))
    elif cmd == "replay" and args:
        print("\n".join(replay(args)))
    elif cmd == "needs" and len(args) >= 3:
        out, reread = needs(args[0], args[2:])
        if reread:
            Path(args[1]).write_text(json.dumps(reread))
        print("\n".join(out))
    elif cmd == "verdicts" and len(args) == 1:
        print(verdicts(args[0]))
    elif cmd == "settled":
        print("\n".join(settled(args)))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
