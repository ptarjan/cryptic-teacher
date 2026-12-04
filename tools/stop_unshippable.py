#!/usr/bin/env python3
"""Stop pages.yml's build job once its run's annotation check has failed.

    bash tools/bg_job.sh start shipwatch python3 tools/stop_unshippable.py REPO RUN_ID ATTEMPT

A site ships only when the run's check passed (tools/wait_for_build.py), but the
build used to go on to its end either way, holding the "pages" group, and so the
next push's build, for up to half an hour (run 47250914204). This watches the
run's jobs beside the build's steps. When validate or an annotate shard has
failed it writes $RUNNER_TEMP/MARKER and ends the step that is running: the job
then fails, its other steps are skipped, and the group is free. The step "Say
why the build stopped" (which writes $RUNNER_TEMP/SAID first thing) reads the
marker, names the cause and fails the job; "Save the rows made before the stop"
follows it.

It ends the step rather than cancelling the run. A cancelled run is listed as
cancelled even when a shard failed (run 47251956828), which hides the red, and
it stops the other shards before they have named their own failures.

A step with continue-on-error (taking the annotate shards' rows) that is ended
does not fail the job, so the next step would run on. The watch therefore ends
the running step again every AGAIN seconds until SAID exists.

It never acts on what it cannot read: a failed read of the job list is looked
at again later. It stops watching once the build's site is ready (what is left
is the caches' saves, which the next build wants whatever the check said), once
a step of the build has failed on its own, and once SAID exists.
"""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from wait_for_build import run_jobs, verdict

#: How often it looks: one jobs API call, against the repository's GITHUB_TOKEN limit.
WATCH_SECONDS = 20
#: Written by the watch when it has decided to stop the build.
MARKER = "unshippable"
#: Written by the step that reports the stop, when it starts: the watch ends no more steps.
SAID = "unshippable.said"
#: Seconds between one ending of a step and the next, while the report has not started.
AGAIN = 5
#: The most it goes on ending steps: the report step has had every chance by then.
GIVE_UP = 600
#: The runner's process that starts each step of the job.
RUNNER = "Runner.Worker"
#: Job names, as the jobs API lists them ("annotate (3)" for a matrix copy).
CHECK_JOB = "validate"
SHARD_PREFIX = "annotate"
BUILD_JOB = "build"


def processes():
    """{pid: (parent pid, name)} of every process."""
    out = {}
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            head, tail = stat.read_text(encoding="utf-8", errors="replace").rsplit(")", 1)
        except OSError:     # it ended while we looked
            continue
        pid, name = head.split(" (", 1)
        out[int(pid)] = (int(tail.split()[1]), name)
    return out


def step_processes(procs, runner=RUNNER):
    """The pids of the running step, parents before children: everything under
    the runner's process. What an earlier step left in the background
    (tools/bg_job.sh, this watch too) is no longer under it."""
    found = [p for p, (_, name) in procs.items() if name == runner]
    roots = set(found)
    at = 0
    while at < len(found):
        found += [p for p, (parent, _) in procs.items() if parent == found[at]]
        at += 1
    return [p for p in found if p not in roots and p != os.getpid()]


def stop_step(runner=RUNNER):
    """End the running step. False when the job is between two steps."""
    pids = step_processes(processes(), runner)
    for pid in pids:        # the step's shell first, so it cannot carry on past a child's death
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    return bool(pids)


def check_failed(jobs):
    """Whether the run's check has failed, so its deploy can never ship: validate
    or an annotate shard ended without passing. A job still going has not
    failed. An incremental check skips the shards, and an idle tick skips
    validate: neither is a failure."""
    return any(j.get("status") == "completed"
               and j.get("conclusion") not in ("success", "skipped")
               and (j.get("name") == CHECK_JOB or j.get("name", "").startswith(SHARD_PREFIX))
               for j in jobs)


def decide(jobs):
    """"stop" (the check failed), "done" (the site is ready, the build ended or
    a step of it failed already, so what runs now is the job's own wind-down), or None."""
    build = next((j for j in jobs if j.get("name") == BUILD_JOB), None)
    if verdict(build) is not None:
        return "done"
    if any(s.get("conclusion") == "failure" for s in (build or {}).get("steps") or ()):
        return "done"
    return "stop" if check_failed(jobs) else None


def watch(argv, temp, read=run_jobs, sleep=time.sleep):
    """Look until the check has failed ("stop") or there is nothing to stop ("done")."""
    while True:
        if (temp / SAID).exists():
            return "done"
        try:
            got = decide(read(*argv))
        except (OSError, subprocess.SubprocessError, ValueError) as err:  # a blip of the API
            print(f"jobs API: {err!r}; looking again later", flush=True)
            got = None
        if got is not None:
            return got
        sleep(WATCH_SECONDS)


def stop(temp, stop_one=stop_step, sleep=time.sleep, clock=time.monotonic):
    """Write the marker, then end the running step until the report step has started."""
    (temp / MARKER).touch()
    end = clock() + GIVE_UP
    while not (temp / SAID).exists() and clock() < end:
        sleep(AGAIN if stop_one() else 0.2)


def main(argv):
    temp = Path(os.environ["RUNNER_TEMP"])
    if watch(argv, temp) == "stop":
        print("the run's check failed: stopping the build", flush=True)
        stop(temp)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
