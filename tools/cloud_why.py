"""Why a puzzle the cloud ran did not land, for the `why` of its not-landed row in tools/cloud_burn.py's log.jsonl,
and the cause tools/burn_cloud.py counts it under.

The first that exists: the run's own withdrawal, the refusal of its hints at home (apply_hints), the failure ledger's
reason, the discards log's line, why a GitHub runner left it to home, else the run's exit code and last log line. The
ledger and the discards log outlive a run, so only what they got since the puzzle was sent counts. They are home's, and
so is every not-landed row: what a runner does not publish (tools/cloud_landings.py) is judged again at home first.
"""
import contextlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import failed_inputs

MOST = 300   # the characters of a reason the log keeps


def _text(path):
    try:
        return " ".join(path.read_text(errors="replace").split())
    except OSError:
        return ""


def refused(folder, pid, why):
    """Keep why `pid`'s hints in the result `folder` were not written ("" drops an earlier landing's)."""
    path = Path(folder) / "refused" / f"{pid}.txt"
    if not why:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(exist_ok=True)
    path.write_text(why + "\n")


def _ledger(pid, since):
    """The failure ledger's reason for `pid`, read as it is: failed_inputs.load() would write to it."""
    try:
        data = json.loads(failed_inputs.LEDGER.read_text())
    except (OSError, ValueError):
        return ""
    for kind in failed_inputs.KINDS:
        rec = data.get(kind, {}).get(pid) or {}
        with contextlib.suppress(KeyError, ValueError, TypeError):
            then = datetime.fromisoformat(rec["date"])
            if (then if then.tzinfo else then.replace(tzinfo=UTC)).timestamp() >= since:
                return rec.get("reason") or ""
    return ""


def _discarded(path, pid, since):
    """The error of the last line tools/discard_alert.py wrote for `pid`: "<date> <time> <id> #<n> [class] error"."""
    found = ""
    with contextlib.suppress(OSError), open(path, errors="replace") as f:
        for line in f:
            words = line.split(None, 4)
            if len(words) == 5 and words[2] == pid:
                with contextlib.suppress(ValueError, OverflowError):
                    if time.mktime(time.strptime(f"{words[0]} {words[1]}", "%Y-%m-%d %H:%M:%S")) >= since:
                        found = words[4].rpartition("] ")[2].strip()
    return found


def why(folder, pid, since, discards_log):
    """One line on why `pid` of the result `folder`, sent at `since`, did not land."""
    folder = Path(folder)
    said = _text(folder / "withdrawn.txt") or _text(folder / "withdrawn" / f"{pid}.txt")
    if said:
        said = f"{failed_inputs.WITHDRAWN} {said}"
    else:
        refusal = _text(folder / "refused" / f"{pid}.txt")
        said = (f"hints refused: {refusal}" if refusal
                else _ledger(pid, since) or (discards_log and _discarded(discards_log, pid, since)))
    left = _text(folder / "left")
    if left and not said:
        said = f"left by the runner: {left}"
    if not said:
        lines = []
        with contextlib.suppress(OSError):
            lines = [ln for ln in (folder / "log").read_text(errors="replace").splitlines() if ln.strip()]
        said = f"exit {_text(folder / 'rc') or 'unknown'}: {lines[-1] if lines else 'no log'}"
    return " ".join(said.split())[:MOST]


def cause(said):
    """The class a not-landed row's `why` is counted under."""
    if not said:
        return "unknown"
    if said.startswith(failed_inputs.WITHDRAWN):
        return "the run withdrew its own work"
    return failed_inputs.reason_class(said)
