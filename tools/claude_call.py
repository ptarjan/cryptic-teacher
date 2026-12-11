"""What every tool-less one-shot `claude -p` call from a Python tool shares: the environment it runs
in and the reading of its JSON reply. Each caller keeps its own `claude -p` line (its model, prompt,
session flags: tests/test_session_ids.sh looks for the line)."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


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
