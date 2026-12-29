"""What every tool-less one-shot `claude -p` call from a Python tool shares: the environment it runs
in and the reading of its JSON reply. Each caller keeps its own `claude -p` line (its model, prompt,
session flags: tests/test_session_ids.sh looks for the line)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: A `claude` on PATH that queues each run for a free slot reads LIMIT_VAR as the model's own seconds, counted
#: from the run's admission, and exits LIMIT_EXIT past them. QUEUE_S is how long the caller allows for the
#: queue on top, so its own deadline fires only on a hung launcher.
LIMIT_VAR, LIMIT_EXIT, QUEUE_S = "HOSTSLOTS_TIMEOUT", 124, 3600


def run(argv, prompt, *, env, cwd, timeout):
    """The finished `claude -p` run `argv` given `prompt`. `timeout` is the model's seconds, the wait for a
    slot not counted in it (one counted took 330 of a 600 s call); past it, subprocess.TimeoutExpired.

    A caller that writes puzzles has all of the writer loaded first (puzzle_write.load): the tree can move to
    newer code while the model thinks, and a module first imported after that failed against the older ones
    in memory, losing a reply already paid for."""
    if writer := sys.modules.get("puzzle_write"):
        writer.load()
    r =subprocess.run(argv, input=prompt, capture_output=True, text=True, cwd=cwd, check=False,
                       env={**env, LIMIT_VAR: str(timeout)}, timeout=timeout + QUEUE_S)
    if r.returncode == LIMIT_EXIT:
        raise subprocess.TimeoutExpired(argv, timeout)
    return r


def env(**extra):
    """The environment tools/claude_path.sh leaves (the CLI on PATH, the bridge's own claude variables
    gone), with `extra` added."""
    out = subprocess.run(["bash", "-c", ". tools/claude_path.sh; env -0"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    got = dict(kv.split("=", 1) for kv in out.split("\0") if "=" in kv)
    got.update(extra)
    return got


def quiet_env():
    """env() with the CLI's auto-memory and git instructions off: a call that is only a judge."""
    return env(CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS="1")


def json_reply(r):
    """(reply text, cost in dollars or None) of the finished `claude -p --output-format json` run `r`;
    raises RuntimeError when it exited non-zero."""
    if r.returncode:
        raise RuntimeError(f"claude exited {r.returncode}: {(r.stderr or r.stdout)[-300:]}")
    o = json.loads(r.stdout)
    return o["result"], o.get("total_cost_usd")
