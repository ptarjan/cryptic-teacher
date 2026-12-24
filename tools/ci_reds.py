#!/usr/bin/env python3
"""Which pushes turn master's workflows red: the failed runs of the last days, grouped into streaks per cause.

    python3 tools/ci_reds.py [--days 7] [--jobs 16] [--cache DIR] [--runs]

A cause is what a failed job's log names: a test script, a smoke check's line, a committed-file check and its
finding, or an annotation rule. A streak is one cause's red runs with no green run of the same workflow on a
commit between them. Its pusher is read from the commits since that workflow's last green commit before it
(hint burn, scan room, room worker or bot, by subject and files; "unknown" where they could be several).
"Check the burn push" sees only a push's changed puzzles, so its greens end no streak of another workflow.
--runs also lists every red run; --cache keeps the job lists and logs for another reading.
"""
import argparse
import collections
import datetime
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = "repos/ptarjan/cryptic-teacher"
SKIP = {"CI lab"}  # hand-dispatched experiments, not a push's verdict
#: The log lines that name a cause, past each line's timestamp.
NAMING = re.compile(r"^\S+Z (?:\x1b\[0m)?(##\[error\].*|\s+- .*|[A-Z][A-Z_]{3,}\s{2,}[a-z]+-\d+.*|\s*ERROR: .*)$", re.MULTILINE)
SCAN_FILES = re.compile(r"tools/.*(ocr|scan|archive_org|gale|trove|book|grid|page|edition|column|crop|preamble_read|"
                        r"reasons/|cut_short|look_alike|run_on)", re.IGNORECASE)
BURN_SUBJECT = re.compile(r"^(Annotate|Second look|Reopen|Read the preamble)\b")
FILE_SUBJECT = re.compile(r"^(File \S|OCR\b)")


def gh(*args, timeout=120):
    for attempt in (1, 2):
        try:
            done = subprocess.run(["gh", *args], check=False, capture_output=True, text=True, errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            continue
        if done.returncode == 0:
            return done.stdout
    print(f"ci_reds: gh {' '.join(args[:3])} failed", file=sys.stderr)
    return ""


def run_list(pool, since, status, workflow=None):
    """master's runs of one status, newest first, the pages asked side by side (GitHub lists 1000 at most)."""
    where = f"workflows/{workflow}/runs" if workflow else "runs"

    def page(number):
        out = gh("api", "-X", "GET", f"{REPO}/actions/{where}", "-f", "branch=master", "-f", f"status={status}",
                 "-f", f"created=>={since}", "-f", "per_page=100", "-f", f"page={number}", "-f",
                 "exclude_pull_requests=true", timeout=40)
        if not out:
            sys.exit("ci_reds: GitHub did not list the runs; a tally from part of them would be wrong")
        return json.loads(out)

    first = page(1)
    pages = range(2, (min(first["total_count"], 1000) + 99) // 100 + 1)
    runs = first["workflow_runs"] + [r for p in pool.map(page, pages) for r in p["workflow_runs"]]
    return [{"databaseId": r["id"], "workflowName": r["name"], "workflowId": r["workflow_id"],
             "headSha": r["head_sha"], "createdAt": r["created_at"]} for r in runs]


def cached(cache, name, fetch):
    path = cache / name if cache else None
    if path and path.exists():
        return path.read_text()
    text = fetch()
    if path and text:
        path.write_text(text)
    return text


def rule_of(message):
    """An annotation error with its clue, quotes and numbers taken out, so one rule reads as one cause."""
    message = re.sub(r"^\d+[AD](/\d+[AD])*: ", "", message)
    message = re.sub(r"\"[^\"]*\"|'[^']*'|`[^`]*`", "_", message)
    return re.sub(r"\d+", "N", message)[:70].strip()


def causes_of(log, step):
    """(causes, named): what one failed job's log names, or else its failed step with named False."""
    lines = NAMING.findall(log)
    found = set()
    for line in lines:
        if m := re.match(r"##\[error\]((?:tests|tools)/[\w./-]+)", line):
            found.add(m[1])
        elif m := re.match(r"\s+- \d+x (\w+\.js:\d+),", line):
            found.add(f"smoke {m[1]}")
    if "integrity" in step.lower() or "  - integrity" in lines:
        found |= {f"integrity {m[1]}" for line in lines if (m := re.match(r"([A-Z][A-Z_]{3,})\s{2,}[a-z]+-\d+", line))}
    if "annotation" in step.lower():
        found |= {f"annotation rule: {rule_of(m[1])}" for line in lines if (m := re.match(r"\s*ERROR: (.*)", line))}
    if found:
        return found, True
    return {f"{step}: {line[4:]}" for line in lines if re.match(r"  - (?!\d)", line)} or {f"step: {step}"}, False


def read_run(run, cache):
    rid = run["databaseId"]
    out = cached(cache, f"jobs-{rid}.json", lambda: gh("api", f"{REPO}/actions/runs/{rid}/jobs?per_page=100"))
    named, unnamed = set(), set()
    for job in json.loads(out or '{"jobs":[]}')["jobs"]:
        if job["conclusion"] not in ("failure", "timed_out"):
            continue
        step = ",".join(s["name"] for s in job["steps"] if s["conclusion"] in ("failure", "timed_out"))
        log = cached(cache, f"log-{job['id']}.txt",
                     lambda i=job["id"]: gh("api", "--allow-escape-sequences", f"{REPO}/actions/jobs/{i}/logs"))
        found, is_named = causes_of(log, step or f"{job['name']} (no step failed)")
        (named if is_named else unnamed).update(found)
    # The job that only waits for the others names nothing of its own.
    return named or unnamed or {"no job failed (cancelled or never started)"}


def git_log(since, *more):
    return subprocess.run(["git", "log", "-n", "30000", f"--since={since}", *more, "origin/master"],
                          capture_output=True, text=True, check=True, timeout=180).stdout


def commits(since, names):
    """master's commits, oldest first: (sha, subject, author, co-author, files); files only with `names`
    (the slow part, so it is read while the job logs are)."""
    more = ["--name-only", "--no-renames"] if names else []
    out = git_log(since, *more,
                  "--format=%x01%H%x02%s%x02%an%x02%(trailers:key=Co-Authored-By,separator=,valueonly)")
    rows = []
    for block in out.split("\x01")[1:]:
        head, _, files = block.partition("\n")
        sha, subject, author, co = head.split("\x02")
        rows.append((sha, subject, author, co, files.split()))
    return rows[::-1]


def pusher_of(commit):
    _, subject, author, co, files = commit
    if author.startswith("github-actions"):
        return "scheduled workflow"
    if BURN_SUBJECT.match(subject):
        return "hint burn"
    if FILE_SUBJECT.match(subject) or any(SCAN_FILES.match(f) for f in files):
        return "scan room"
    code = [f for f in files if f.startswith(("tools/", "tests/", ".github/", "docs/", "index", "js/", "css/"))
            and not f.startswith("tools/data/")]
    return "room worker" if co and code else "unknown"


def blame(cause, span):
    """One pusher class for the commits since the last green, else "unknown". For a test script, the commits
    that changed it or a module its name points at are asked first."""
    stem = Path(cause).stem.removeprefix("test_")
    if cause.startswith(("tests/", "tools/")):
        near = [c for c in span if any(f == cause or Path(f).stem == stem for f in c[4])]
        span = near or [c for c in span if not all(f.startswith(("puzzles/", "tools/data/")) for f in c[4])] or span
    who = {pusher_of(c) for c in span}
    if len(who) == 1:
        return who.pop()
    return "unknown" + (f" ({'/'.join(sorted(who - {'unknown'}))})" if len(who - {"unknown"}) == 2 else "")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--jobs", type=int, default=32)
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--runs", action="store_true")
    args = ap.parse_args()
    if args.cache:
        args.cache.mkdir(parents=True, exist_ok=True)
    today = datetime.datetime.now(datetime.UTC).date()
    since = str(today - datetime.timedelta(days=args.days))
    subprocess.run(["git", "fetch", "-q", "origin", "master"], check=False, timeout=60)
    start = str(today - datetime.timedelta(days=args.days + 2))
    log = commits(start, names=False)
    at = {c[0]: n for n, c in enumerate(log)}
    with ThreadPoolExecutor(args.jobs) as pool, ThreadPoolExecutor(8) as pages:
        reds = [r for r in run_list(pages, since, "failure") if r["workflowName"] not in SKIP and r["headSha"] in at]
        ids = {r["workflowName"]: r["workflowId"] for r in reds}
        greens = {n: pool.submit(run_list, pages, since, "success", i) for n, i in ids.items()}
        with_files = pages.submit(commits, start, True)
        causes = list(pool.map(lambda r: read_run(r, args.cache), reds))
        files = {c[0]: c[4] for c in with_files.result()}
        log = [(*c[:4], files.get(c[0], [])) for c in log]
        green = {n: sorted(at[r["headSha"]] for r in got.result() if r["headSha"] in at) for n, got in greens.items()}
    by_cause = collections.defaultdict(list)
    for run, found in zip(reds, causes):
        for cause in found:
            by_cause[cause].append(run)
    table = []
    for cause, runs in by_cause.items():
        runs.sort(key=lambda r: (at[r["headSha"]], r["createdAt"]))
        streaks = []
        for run in runs:
            here = at[run["headSha"]]
            last = streaks[-1][-1] if streaks else None
            if last and not any(at[last["headSha"]] < g < here for g in green.get(last["workflowName"], [])
                                if last["workflowName"] != "Check the burn push"):
                streaks[-1].append(run)
            else:
                streaks.append([run])
        rows = []
        for streak in streaks:
            first = streak[0]
            here = at[first["headSha"]]
            before = [g for g in green.get(first["workflowName"], []) if g < here]
            span = log[(before[-1] + 1 if before else here):here + 1]
            rows.append((first, len(streak), blame(cause, span or [log[here]])))
        table.append((cause, len(runs), rows))
    table.sort(key=lambda t: (-len(t[2]), -t[1], t[0]))
    print(f"{len(reds)} red runs on master since {since}; {len(table)} causes, "
          f"{sum(len(t[2]) for t in table)} streaks")
    print("streaks  red runs  cause  [pushers]")
    for cause, count, rows in table:
        who = collections.Counter(row[2] for row in rows)
        print(f"{len(rows):7}  {count:8}  {cause}  [{', '.join(f'{k} {v}' for k, v in who.most_common())}]")
        for first, length, pusher in rows:
            print(f"{'':19}{first['createdAt'][5:16]}  {first['headSha'][:10]}  x{length}  {first['databaseId']}  "
                  f"{first['workflowName']}  ({pusher})")
    if args.runs:
        for run, found in sorted(zip(reds, causes), key=lambda p: p[0]["createdAt"]):
            print(run["createdAt"], run["workflowName"], run["databaseId"], run["headSha"][:10], "; ".join(sorted(found)))


if __name__ == "__main__":
    main()
